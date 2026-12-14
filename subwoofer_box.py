# -*- coding: utf-8 -*-
"""
Короб сабвуфера — фазоинвертор с Г-образным щелевым портом, МДФ 18 мм.

Генерирует (в папке скрипта):
    subwoofer_box.dxf          — AutoCAD 2013+, обложка + 5 листов A3 в пространстве модели
    subwoofer_box.pdf          — черновое превью (ezdxf + matplotlib)
    docs/preview_sheet0..5.png — PNG-превью листов (0 — обложка)
    docs/response.png          — расчётная АЧХ
    check_report.txt           — арифметические проверки и проверка наложений
  с ключом --acad (нужен AutoCAD 2027, accoreconsole.exe):
    subwoofer_box_SP255.dwg    — DWG 2013 (AUDIT)
    subwoofer_box_autocad.pdf  — печать всех листов из AutoCAD (monochrome.ctb)

Запуск:  py subwoofer_box.py [--acad] [--no-render]
Все размеры в мм. Меняйте параметры в блоке ПАРАМЕТРЫ — всё остальное пересчитывается
(крепёж, раскрой, размеры, проверки).

Организация листов: геометрия в натуральную величину (1 ед. = 1 мм), каждый лист —
рамка A3, увеличенная в k раз (k = знаменатель масштаба). Высота текста размеров 3.5 мм
на листе (DIMSCALE = k). Печать: окно по рамке листа, масштаб 1:k.
"""
import math
import os
import sys
from dataclasses import dataclass, field

import ezdxf
from ezdxf import bbox as ezbbox
from ezdxf.enums import TextEntityAlignment as TA

HERE = os.path.dirname(os.path.abspath(__file__))
BASENAME = "subwoofer_box"

# ============================== ПАРАМЕТРЫ ==============================
T = 18.0                     # толщина МДФ
W, H, D = 576.0, 336.0, 366.0  # наружные габариты X × Z × Y
SLOT = 40.0                  # ширина щели порта
B_PASS = 250.0               # проход между торцом перегородки B и правой боковиной
CHAMFER = 25.0               # катет бруска-скоса

# Динамик Voice SP-255 D2 (splaudio.com.ua): Ø229 / глубина 147 / фланец Ø262 — подтверждено
SPK_HOLE_D = 229.0           # посадочное отверстие
SPK_DEPTH = 147.0            # монтажная глубина (от плоскости фланца)
SPK_FLANGE_D = 262.0         # наружный Ø фланца (только для изображения)
SPK_FLANGE_H = 12.0
SPK_MAGNET_D = 160.0
SPK_MAGNET_H = 55.0
SPK_PCD = 246.0              # Ø окружности центров крепёжных отверстий (нет в паспорте — по месту)
SPK_N = 8                    # кол-во крепёжных отверстий (по корзине)
SPK_ANG0 = 22.5              # угол первого отверстия, град
SPK_SCREW_HOLE = 3.0         # Ø сверления под саморез 4.2×25
SPK_DISPL_L = 2.5            # вытеснение динамиком, л (оценка)
MIN_SPK_CLEAR = 50.0         # мин. зазор от магнита до перегородки B

# Параметры Тиля-Смолла (паспорт Voice SP-255 D2, splaudio.com.ua)
SPK_MODEL = "Voice SP-255 D2 (10\", 2+2 Ом)"
TS = dict(Fs=33.41, Qts=0.594, Qes=0.641, Qms=8.039, Vas=17.89, Sd=326.85, Xmax=16.0,
          Re=0.90, BL=7.53, Prms=500, Pmax=1000, SPL=82.0)
QL = 7.0                     # добротность потерь короба (типовая)

# Ввод провода на задней стенке
TERM_TYPE = "hole"           # "hole" — отверстие под кабельный ввод; "cup" — терминальная чашка
TERM_D = 16.0
TERM_CUP = (60.0, 60.0)      # вырез под чашку (ш × в) [УТОЧНИТЬ]

# Крепёж
SCREW = "4×45"
SCREW_LEN = 45.0
FACE_HOLE_D = 4.5            # сквозное в лицевой детали
CSK_D = 9.0                  # зенковка под потай
PILOT_D = 3.0                # пилотное в торце сопрягаемой детали
PILOT_DEPTH = SCREW_LEN - T + 3.0   # = 30: саморез входит в торец на 27 мм, +3 мм запас
END_MIN, END_MAX, END_PREF = 40.0, 50.0, 45.0
PITCH_MIN, PITCH_MAX = 100.0, 120.0
BAR_SCREW = "3.5×30"
BAR_SCREW_LEN = 30.0
BAR_FACE_HOLE_D, BAR_CSK_D, BAR_PILOT_D = 4.0, 8.0, 2.0
BAR_SCREW_INSET = 75.0       # от торцов бруска

# Раскрой
KERF = 4.0
TRIM = 10.0                  # отступ от кромки листа
STOCK = [(2070.0, 930.0), (2800.0, 2070.0)]

SOUND_C = 343.0
DATE = "14.12.2026"
TITLE = "Короб сабвуфера (ФИ)"

# ============================ ПРОИЗВОДНЫЕ ============================
XA0 = T + SLOT               # 58  перегородка A
XA1 = XA0 + T                # 76
YA1 = D - T - SLOT           # 308
XB0, XB1 = XA1, W - T - B_PASS   # 76..308  перегородка B
YB1 = YA1
YB0 = YB1 - T                # 290
XF0, XF1 = XA1, W - T        # передняя стенка 76..558
SPK_X, SPK_Z = (XF0 + XF1) / 2, H / 2
SPK_R = SPK_HOLE_D / 2
TERM_X, TERM_Z = (XB1 + W - T) / 2, H / 2
BAR_PTS = [(T, D - T - CHAMFER), (T, D - T), (T + CHAMFER, D - T)]
BAR_SCREW_Y = D - T - 0.4 * CHAMFER   # 338: толщина бруска здесь 15 мм

REPORT = []


def rep(line=""):
    REPORT.append(line)
    print(line)


def fmt(v):
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def fmts(vals):
    return "; ".join(fmt(v) for v in vals)


# ============================== ДЕТАЛИ ==============================
@dataclass
class Part:
    num: int
    name: str
    short: str
    box: tuple
    au: int
    av: int
    ou: float
    ov: float
    view: str
    csk_side: str
    csk_visible: bool
    qty: int = 1
    material: str = "МДФ 18 мм"
    rows: list = field(default_factory=list)

    @property
    def size(self):
        return (self.box[2 * self.au + 1] - self.box[2 * self.au],
                self.box[2 * self.av + 1] - self.box[2 * self.av])

    @property
    def thin(self):
        return min(range(3), key=lambda a: self.box[2 * a + 1] - self.box[2 * a])

    def uv(self, p):
        return (p[self.au] - self.ou, p[self.av] - self.ov)


PARTS = [
    Part(1, "Дно", "дно", (0, W, 0, D, 0, T), 0, 1, 0, 0,
         "вид сверху, лицевая сторона снизу", "снизу (наружная пласть)", False),
    Part(2, "Крышка", "крышка", (0, W, 0, D, H - T, H), 0, 1, 0, 0,
         "вид сверху, лицевая сторона снизу", "сверху (наружная пласть)", True),
    Part(3, "Боковина левая", "бок. лев.", (0, T, 0, D, T, H - T), 1, 2, 0, T,
         "вид изнутри короба", "снаружи", False),
    Part(4, "Боковина правая", "бок. прав.", (W - T, W, 0, D, T, H - T), 1, 2, 0, T,
         "вид снаружи (справа)", "снаружи", True),
    Part(5, "Задняя стенка", "задн. ст.", (T, W - T, D - T, D, T, H - T), 0, 2, T, T,
         "вид спереди (изнутри короба)", "—", True),
    Part(6, "Передняя стенка", "передн. ст.", (XF0, XF1, 0, T, T, H - T), 0, 2, XF0, T,
         "вид спереди (снаружи); * — PCD по месту", "—", True),
    Part(7, "Перегородка A", "перегор. A", (XA0, XA1, 0, YA1, T, H - T), 1, 2, 0, T,
         "вид со стороны камеры", "со стороны порта", False),
    Part(8, "Перегородка B", "перегор. B", (XB0, XB1, YB0, YB1, T, H - T), 0, 2, XB0, T,
         "вид спереди", "—", True),
]
PBYNUM = {p.num: p for p in PARTS}
CYR = "абвгдежиклмнпрстуфхцчшэюя"

SCREWS3D = []   # (p0, p1, label)


def screw_positions(a, b):
    """Позиции саморезов: крайние 40–50 мм от концов, шаг ≤120 (по возм. 100–120)."""
    L = b - a
    best = None
    for n in range(2, 40):
        e = END_MIN
        while e <= END_MAX + 1e-9:
            p = (L - 2 * e) / (n - 1)
            if p > 0:
                score = (p > PITCH_MAX + 1e-9, not (PITCH_MIN - 1e-9 <= p <= PITCH_MAX + 1e-9),
                         abs(e - END_PREF), n)
                if best is None or score < best[0]:
                    best = (score, n, e, p)
            e += 0.5
    _, n, e, p = best
    return [a + e + i * p for i in range(n)], e, p


def build_joints():
    joints = []
    for F in PARTS:
        fn = F.thin
        for M in PARTS:
            if M is F:
                continue
            for side in (0, 1):
                plane = F.box[2 * fn + side]
                if abs(plane - M.box[2 * fn + (1 - side)]) > 1e-6:
                    continue
                other = [a for a in range(3) if a != fn]
                ov = {a: (max(F.box[2 * a], M.box[2 * a]), min(F.box[2 * a + 1], M.box[2 * a + 1]))
                      for a in other}
                if not all(ov[a][1] - ov[a][0] > 1e-6 for a in other):
                    continue
                mt = M.thin
                if mt == fn:
                    continue
                la = [a for a in other if a != mt][0]
                pos, e, pitch = screw_positions(*ov[la])
                sgn = 1 if side == 1 else -1     # направление закручивания
                outer = F.box[2 * fn + (1 - side)]
                pts = []
                for s in pos:
                    p = [0.0, 0.0, 0.0]
                    p[fn] = plane
                    p[mt] = (M.box[2 * mt] + M.box[2 * mt + 1]) / 2
                    p[la] = s
                    pts.append(tuple(p))
                    p0 = list(p); p0[fn] = outer
                    p1 = list(p); p1[fn] = outer + sgn * SCREW_LEN
                    SCREWS3D.append((tuple(p0), tuple(p1), f"{F.short}→{M.short}"))
                joints.append(dict(F=F, M=M, fn=fn, sgn=sgn, pts=pts, e=e, pitch=pitch,
                                   L=ov[la][1] - ov[la][0]))
    return joints


JOINTS = build_joints()


def add_rows():
    for j in JOINTS:
        F, M = j["F"], j["M"]
        F.rows.append(dict(kind="face", holes=[F.uv(p) for p in j["pts"]], d=FACE_HOLE_D,
                           csk=CSK_D, what=f"→ торец: {M.short} ({M.num})", j=j))
        dirs = []
        for p in j["pts"]:
            u, v = M.uv(p)
            du = dv = 0
            if j["fn"] == M.au:
                du = j["sgn"]
            else:
                dv = j["sgn"]
            dirs.append((u, v, du, dv))
        M.rows.append(dict(kind="pilot", holes=dirs, d=PILOT_D, depth=PILOT_DEPTH,
                           what=f"от: {F.short} ({F.num})", j=j))
    # брусок-скос: 2 самореза через левую боковину
    L = PBYNUM[3]
    zs = [T + BAR_SCREW_INSET, H - T - BAR_SCREW_INSET]
    L.rows.append(dict(kind="face", holes=[L.uv((0, BAR_SCREW_Y, z)) for z in zs],
                       d=BAR_FACE_HOLE_D, csk=BAR_CSK_D, what="→ брусок (9), " + BAR_SCREW, j=None))
    for z in zs:
        SCREWS3D.append(((0, BAR_SCREW_Y, z), (BAR_SCREW_LEN, BAR_SCREW_Y, z), "бок. лев.→брусок"))
    # порядок строк: сначала сквозные, затем пилотные; присвоение обозначений
    for P in PARTS:
        P.rows.sort(key=lambda r: (r["kind"] != "face", r["what"]))
        for i, r in enumerate(P.rows):
            r["tag"] = CYR[i]


add_rows()


# ============================ ДОКУМЕНТ DXF ============================
doc = ezdxf.new("R2013", setup=True, units=4)
doc.header["$INSUNITS"] = 4
doc.header["$MEASUREMENT"] = 1
doc.header["$LWDISPLAY"] = 1
doc.header["$LTSCALE"] = 1.0
doc.header["$PSLTSCALE"] = 0
try:
    doc.set_wipeout_variables(frame=0)
except Exception:
    pass
msp = doc.modelspace()

doc.styles.new("RU", dxfattribs={"font": "arial.ttf"})
doc.styles.get("Standard").dxf.font = "arial.ttf"
doc.linetypes.add("ESKD_HIDDEN", pattern=[6.0, 4.0, -2.0], description="Штриховая ____ ____ ____")
doc.linetypes.add("ESKD_AXIS", pattern=[22.0, 16.0, -2.5, 1.0, -2.5],
                  description="Штрихпунктирная ______ . ______ .")

LAYERS = {
    "CONTOUR": (7, 50, "Continuous"),
    "HIDDEN": (4, 25, "ESKD_HIDDEN"),
    "AXIS": (1, 18, "ESKD_AXIS"),
    "HOLES": (6, 35, "Continuous"),
    "DIMENSIONS": (3, 18, "Continuous"),
    "TEXT": (7, 25, "Continuous"),
    "HATCH": (8, 13, "Continuous"),
    "FRAME": (7, 50, "Continuous"),
}
for name, (col, lw, lt) in LAYERS.items():
    doc.layers.add(name, color=col, lineweight=lw, linetype=lt)


def make_dimstyle(k):
    name = f"ESKD_1_{k:g}"
    if name in doc.dimstyles:
        return name
    doc.dimstyles.new(name, dxfattribs=dict(
        dimtxsty="RU", dimtxt=3.5, dimasz=2.5, dimscale=k, dimexo=0.0, dimexe=2.0,
        dimgap=1.0, dimtad=1, dimtih=0, dimtoh=0, dimdec=1, dimzin=8, dimdsep=ord(","),
        dimlunit=2, dimclrd=256, dimclre=256, dimclrt=256, dimtmove=2, dimatfit=3,
        dimlwd=-2, dimlwe=-2,
    ))
    return name


# --------- сбор сущностей по группам (для проверки наложений) ---------
GROUPS = {}          # name -> [entities]
_CUR = [None]
OWNER = {}           # handle -> owner id (для исключений в проверке)
_owner_counter = [0]


def new_owner(kind="o"):
    _owner_counter[0] += 1
    return f"{kind}{_owner_counter[0]}"


def _reg(e, owner=None):
    if _CUR[0] is not None:
        GROUPS.setdefault(_CUR[0], []).append(e)
    OWNER[e.dxf.handle] = owner or e.dxf.handle
    return e


def group(name):
    _CUR[0] = name


def _attr(layer, k, kw):
    a = {"layer": layer}
    if layer in ("HIDDEN", "AXIS"):
        a["ltscale"] = k
    a.update(kw)
    return a


def LINE(p1, p2, layer="CONTOUR", k=1, owner=None, **kw):
    return _reg(msp.add_line(p1, p2, dxfattribs=_attr(layer, k, kw)), owner)


def PL(pts, layer="CONTOUR", k=1, close=False, owner=None, **kw):
    return _reg(msp.add_lwpolyline(pts, close=close, dxfattribs=_attr(layer, k, kw)), owner)


def RECT(x0, y0, x1, y1, layer="CONTOUR", k=1, owner=None, **kw):
    return PL([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, k, True, owner, **kw)


def CIRC(c, r, layer="CONTOUR", k=1, owner=None, **kw):
    return _reg(msp.add_circle(c, r, dxfattribs=_attr(layer, k, kw)), owner)


def TXT(s, p, h_mm, k, align=TA.BOTTOM_LEFT, layer="TEXT", rot=0.0, owner=None):
    e = msp.add_text(s, height=h_mm * k, dxfattribs={"layer": layer, "style": "RU", "rotation": rot})
    e.set_placement(p, align=align)
    return _reg(e, owner)


def HATCH(pts, k, angle=0.0):
    h = msp.add_hatch(dxfattribs={"layer": "HATCH"})
    h.set_pattern_fill("ANSI31", scale=0.8 * k, angle=angle)
    h.paths.add_polyline_path(pts, is_closed=True)
    return _reg(h)


def SOLID3(pts, layer="TEXT", owner=None):
    return _reg(msp.add_solid(pts, dxfattribs={"layer": layer}), owner)


def text_w(s, h):
    return len(s) * 0.6 * h


def DIM(p1, p2, base, angle, k, text=None, side=None, tpos=None, lfac=None):
    ds = make_dimstyle(k)
    ov = {}
    ax = 0 if angle == 0 else 1
    if p1[ax] > p2[ax]:
        p1, p2 = p2, p1
    span = abs(p2[0] - p1[0]) if angle == 0 else abs(p2[1] - p1[1])
    val = span * (lfac or 1.0)
    shown = fmt(val) if not text else text.replace("<>", fmt(val))
    tw = text_w(shown, 3.5)
    sp = span / k
    if sp < tw + 2 * 2.5 + 1.5:
        ov["dimblk"] = "OBLIQUE"
    if lfac:
        ov["dimlfac"] = lfac
    loc = None
    off = (1.0 + 1.75) * k
    if sp < tw + 2.0:
        side = side or "r"
        along = (tw / 2 + 2.0) * k
        if angle == 0:
            a, b = sorted([p1[0], p2[0]])
            loc = (b + along if side == "r" else a - along, base[1] + off)
        else:
            a, b = sorted([p1[1], p2[1]])
            loc = (base[0] - off, b + along if side in ("r", "u") else a - along)
    elif tpos is not None:
        if angle == 0:
            a, b = sorted([p1[0], p2[0]])
            loc = (a + (b - a) * tpos, base[1] + off)
        else:
            a, b = sorted([p1[1], p2[1]])
            loc = (base[0] - off, a + (b - a) * tpos)
    d = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle=ds, override=ov,
                           text=text or "<>", dxfattribs={"layer": "DIMENSIONS"})
    if loc:
        d.set_location(loc, leader=False, relative=False)
    d.render()
    return _reg(d.dimension)


def DIAM(c, r, ang, k, text="<>", trad=None):
    """Диаметр; текст внутри окружности на радиусе trad (по умолчанию 0.5·r)."""
    ds = make_dimstyle(k)
    a = math.radians(ang)
    tr = trad if trad is not None else 0.5 * r
    loc = (c[0] + tr * math.cos(a), c[1] + tr * math.sin(a))
    d = msp.add_diameter_dim(center=c, radius=r, angle=ang, location=loc, dimstyle=ds, text=text,
                             override={"dimtmove": 2, "dimtix": 1}, dxfattribs={"layer": "DIMENSIONS"})
    d.render()
    return _reg(d.dimension)


def ARROW(p, direction, k, size=3.0, layer="TEXT", owner=None):
    """Залитая стрелка с вершиной в p, направление direction (dx,dy)."""
    dx, dy = direction
    n = math.hypot(dx, dy)
    dx, dy = dx / n, dy / n
    L, Wd = size * k, size * k * 0.33
    bx, by = p[0] - dx * L, p[1] - dy * L
    return SOLID3([p, (bx - dy * Wd, by + dx * Wd), (bx + dy * Wd, by - dx * Wd)], layer, owner)


def NOTE(p_from, p_text, lines, k, h=2.5, right=True):
    """Выноска: линия от точки к полке, текст над полкой."""
    o = new_owner()
    tw = max(text_w(s, h) for s in lines) * k + 2 * k
    LINE(p_from, p_text, "TEXT", k, owner=o)
    x2 = p_text[0] + tw if right else p_text[0] - tw
    LINE(p_text, (x2, p_text[1]), "TEXT", k, owner=o)
    x = min(p_text[0], x2) + 1 * k
    for i, s in enumerate(reversed(lines)):
        TXT(s, (x, p_text[1] + 1 * k + i * (h + 1.5) * k), h, k, owner=o)
    CIRC(p_from, 0.6 * k, "TEXT", k, owner=o)


def SECTION_MARK(p_stroke0, p_stroke1, arrow_dir, letter, k, letter_side=1):
    """Разомкнутая линия сечения: штрих + стрелка взгляда + буква."""
    o = new_owner()
    LINE(p_stroke0, p_stroke1, "CONTOUR", k, owner=o, lineweight=70)
    # стрелка у наружного конца штриха (p_stroke1 — наружный)
    sx, sy = p_stroke1[0] - p_stroke0[0], p_stroke1[1] - p_stroke0[1]
    n = math.hypot(sx, sy)
    ux, uy = sx / n, sy / n
    base = (p_stroke1[0] - ux * 2.5 * k, p_stroke1[1] - uy * 2.5 * k)
    tip = (base[0] + arrow_dir[0] * 9 * k, base[1] + arrow_dir[1] * 9 * k)
    LINE(base, tip, "TEXT", k, owner=o)
    ARROW(tip, arrow_dir, k, 3.5, owner=o)
    lp = (tip[0] + ux * 3.5 * k * letter_side - arrow_dir[0] * 2 * k,
          tip[1] + uy * 3.5 * k * letter_side - arrow_dir[1] * 2 * k)
    TXT(letter, lp, 5, k, align=TA.MIDDLE_CENTER, owner=o)


def TABLE(x, ytop, widths, rows, k, row_h=7.0, th=2.5):
    """rows: список; элемент — list[str] (ячейки) либо ('span', str) либо ('head', list)."""
    o = new_owner("T")
    Wt = sum(widths) * k
    y = ytop
    LINE((x, y), (x + Wt, y), "TEXT", k, owner=o, lineweight=50)
    for row in rows:
        rh = row_h * k
        yb = y - rh
        if isinstance(row, tuple) and row[0] == "span":
            TXT(row[1], (x + 1.5 * k, y - rh / 2), th, k, TA.MIDDLE_LEFT, owner=o)
            LINE((x, y), (x, yb), "TEXT", k, owner=o, lineweight=50)
            LINE((x + Wt, y), (x + Wt, yb), "TEXT", k, owner=o, lineweight=50)
        else:
            head = isinstance(row, tuple) and row[0] == "head"
            cells = row[1] if head else row
            cx = x
            for i, (w, s) in enumerate(zip(widths, cells)):
                lw = 50 if i == 0 else 25
                LINE((cx, y), (cx, yb), "TEXT", k, owner=o, lineweight=lw)
                if s:
                    if head:
                        TXT(s, (cx + w * k / 2, y - rh / 2), th, k, TA.MIDDLE_CENTER, owner=o)
                    else:
                        TXT(s, (cx + 1.2 * k, y - rh / 2), th, k, TA.MIDDLE_LEFT, owner=o)
                cx += w * k
            LINE((x + Wt, y), (x + Wt, yb), "TEXT", k, owner=o, lineweight=50)
        lw = 50 if (isinstance(row, tuple) and row[0] == "head") else 25
        LINE((x, yb), (x + Wt, yb), "TEXT", k, owner=o, lineweight=lw)
        y = yb
    LINE((x, y), (x + Wt, y), "TEXT", k, owner=o, lineweight=50)
    return y


# ============================== ЛИСТЫ ==============================
class Sheet:
    def __init__(self, num, k, x0, name, scale_txt, cover=False):
        self.num, self.k, self.x0, self.name, self.scale_txt = num, k, x0, name, scale_txt
        self.cover = cover
        self.ix, self.iy = x0 + 20 * k, 5 * k
        self.iw, self.ih = 395 * k, 287 * k
        self.tb = (self.ix + self.iw - 185 * k, self.iy, self.ix + self.iw, self.iy + 55 * k)
        if cover:                      # без основной надписи
            self.tb = (-1e9, -1e9, -1e9 + 1, -1e9 + 1)

    def frame(self, total):
        k = self.k
        group(f"S{self.num}:frame")
        RECT(self.x0, 0, self.x0 + 420 * k, 297 * k, "FRAME", k, lineweight=18)
        RECT(self.ix, self.iy, self.ix + self.iw, self.iy + self.ih, "FRAME", k)
        if self.cover:
            group(None)
            return
        x0, y0, x1, y1 = self.tb
        o = new_owner("T")
        RECT(x0, y0, x1, y1, "FRAME", k, owner=o)

        def L(a, b, c, d, lw=25):
            LINE((x0 + a * k, y0 + b * k), (x0 + c * k, y0 + d * k), "FRAME", k, owner=o, lineweight=lw)

        def Tt(s, a, b, h, al=TA.MIDDLE_LEFT):
            TXT(s, (x0 + a * k, y0 + b * k), h, k, al, owner=o)
        L(65, 0, 65, 55, 50)
        L(135, 0, 135, 55, 50)
        for i in range(1, 5):
            L(0, i * 11, 65, i * 11)
        L(17, 0, 17, 55)
        L(45, 0, 45, 55)
        labels = ["Утв.", "Н.контр.", "Т.контр.", "Пров.", "Разраб."]
        for i, s in enumerate(labels):
            Tt(s, 1.2, i * 11 + 5.5, 2.5)
        Tt(DATE, 46.5, 4 * 11 + 5.5, 2.5)
        L(65, 18, 135, 18, 50)
        Tt(TITLE, 100, 42, 3.5, TA.MIDDLE_CENTER)
        Tt(f"Г-порт {fmt(SLOT)}×{fmt(H - 2 * T)};  ≈{VNET:.0f} л;  Fb ≈ {FB:.0f} Гц", 100, 33, 2.5, TA.MIDDLE_CENTER)
        Tt(self.name, 100, 24, 3.5, TA.MIDDLE_CENTER)
        Tt("МДФ 18 мм", 100, 9, 3.5, TA.MIDDLE_CENTER)
        L(135, 40, 185, 40, 50)
        L(135, 47, 185, 47)
        L(160, 40, 160, 55)
        Tt("Масштаб", 147.5, 51, 2.5, TA.MIDDLE_CENTER)
        Tt("Формат", 172.5, 51, 2.5, TA.MIDDLE_CENTER)
        Tt(self.scale_txt, 147.5, 43.5, 3.5, TA.MIDDLE_CENTER)
        Tt("A3", 172.5, 43.5, 3.5, TA.MIDDLE_CENTER)
        L(135, 33, 185, 33, 50)
        L(160, 33, 160, 40)
        Tt(f"Лист {self.num}", 147.5, 36.5, 2.5, TA.MIDDLE_CENTER)
        Tt(f"Листов {total}", 172.5, 36.5, 2.5, TA.MIDDLE_CENTER)
        Tt("Единицы: мм", 160, 24, 3.5, TA.MIDDLE_CENTER)
        Tt("Масса: —", 160, 12, 3.5, TA.MIDDLE_CENTER)
        group(None)


# ========================= РАСЧЁТЫ / ПРОВЕРКИ =========================
def check_eq(label, lhs_terms, rhs):
    s = sum(lhs_terms)
    ok = abs(s - rhs) < 1e-6
    rep(f"[{'OK' if ok else 'FAIL'}] {label}: {' + '.join(fmt(t) for t in lhs_terms)} = {fmt(s)} (нужно {fmt(rhs)})")
    return ok


rep("=" * 78)
rep("АРИФМЕТИКА РАЗМЕРОВ")
rep("=" * 78)
check_eq("Ширина: бок + щель + A + передн. стенка + бок", [T, SLOT, T, XF1 - XF0, T], W)
check_eq("Перегородка B: X начала (A) + длина B", [XB0, XB1 - XB0], XB1)
check_eq("B + проход = внутр. грань правой боковины", [XB1, B_PASS], W - T)
check_eq("Перегородка A + задний зазор = внутр. грань задней стенки", [YA1, SLOT], D - T)
check_eq("Глубина по A: A + зазор + задняя", [YA1, SLOT, T], D)
check_eq("Глубина справа: перед. + камера + B + щель + задняя", [T, YB0 - T, T, SLOT, T], D)
check_eq("Высота: дно + стенки + крышка", [T, H - 2 * T, T], H)
check_eq("Центр динамика X = край передн. стенки + половина", [XF0, (XF1 - XF0) / 2], SPK_X)
check_eq("Центр терминала X", [XB1, (W - T - XB1) / 2], TERM_X)
rep(f"[OK] Внутр. брутто: {fmt(W - 2 * T)} × {fmt(H - 2 * T)} × {fmt(D - 2 * T)}")

Vgross = (W - 2 * T) * (H - 2 * T) * (D - 2 * T) / 1e6
hz = H - 2 * T
Vch = ((XF1 - XF0) * (YB0 - T) + (W - T - XB1) * (D - T - YB0)) * hz / 1e6
Vleg1 = SLOT * (D - 2 * T) * hz / 1e6
Vleg2 = (XB1 - XA0) * SLOT * hz / 1e6
Vbar = CHAMFER ** 2 / 2 * hz / 1e6
VA = T * (YA1 - T) * hz / 1e6
VB = T * (XB1 - XB0) * hz / 1e6
Vport = Vleg1 + Vleg2 - Vbar
VNET = Vch - SPK_DISPL_L
rep("")
rep("ОБЪЁМЫ (л)")
rep(f"  брутто {Vgross:.3f}; камера {Vch:.3f}; порт (воздух) {Vport:.3f}; скос {Vbar:.3f}; A {VA:.3f}; B {VB:.3f}")
ok = abs(Vch + Vport + Vbar + VA + VB - Vgross) < 1e-6
rep(f"[{'OK' if ok else 'FAIL'}] камера + порт + скос + A + B = {Vch + Vport + Vbar + VA + VB:.3f} = брутто {Vgross:.3f}")
rep(f"  нетто камеры = {Vch:.2f} − динамик {SPK_DISPL_L} = {VNET:.2f} л  (цель ≈ 41)")
Lport = (D - T - SLOT / 2) + (XB1 - (T + SLOT / 2))
S_PORT = SLOT * hz / 1e6
r_eq = math.sqrt(S_PORT / math.pi)
Leff = Lport / 1000 + 1.45 * r_eq
FB = SOUND_C / (2 * math.pi) * math.sqrt(S_PORT / (VNET / 1000 * Leff))
rep(f"  порт: S = {SLOT:g}×{hz:g} = {S_PORT * 1e4:.0f} см²; L по ср. линии = {fmt(D - T - SLOT / 2)} + {fmt(XB1 - (T + SLOT / 2))} = {fmt(Lport)} мм")
rep(f"  Lэфф = L + 1.45·r_экв ({r_eq * 1000:.1f}) = {Leff * 1000:.0f} мм → Fb ≈ {FB:.1f} Гц (цель ≈ 36)")


# ============================ ЛИСТ 1: ОБЩИЙ ВИД ============================
SHEETS = [
    Sheet(1, 5, 0, "Общий вид", "1:5"),
    Sheet(2, 5, 2600, "Деталировка: поз. 1–4, 9", "1:5"),
    Sheet(3, 5, 5200, "Деталировка: поз. 5–8", "1:5"),
    Sheet(4, 10, 7800, "Раскрой и крепёж", "1:10"),
    Sheet(5, 1, 12400, "Акустический расчёт", "—"),
]
COVER = Sheet(0, 1, -500, "Обложка", "—", cover=True)
ALL_SHEETS = [COVER] + SHEETS


def speaker_profile(to2d, k, axis_from=-15, axis_to=None):
    """Профиль динамика (пунктир) в плоскости, проходящей через ось. to2d(y_depth, r) → точка."""
    o = new_owner()
    rf, rh, rm = SPK_FLANGE_D / 2, SPK_R, SPK_MAGNET_D / 2
    ym = SPK_DEPTH - SPK_MAGNET_H
    PL([to2d(-SPK_FLANGE_H, -rf), to2d(0, -rf), to2d(0, rf), to2d(-SPK_FLANGE_H, rf)], "HIDDEN", k, True, owner=o)
    LINE(to2d(0, rh), to2d(ym, 60), "HIDDEN", k, owner=o)
    LINE(to2d(0, -rh), to2d(ym, -60), "HIDDEN", k, owner=o)
    PL([to2d(ym, -rm), to2d(SPK_DEPTH, -rm), to2d(SPK_DEPTH, rm), to2d(ym, rm)], "HIDDEN", k, True, owner=o)
    LINE(to2d(axis_from, 0), to2d(axis_to if axis_to is not None else SPK_DEPTH + 15, 0), "AXIS", k)


def center_mark(c, r, k, ext=4.0):
    LINE((c[0] - r - ext * k, c[1]), (c[0] + r + ext * k, c[1]), "AXIS", k)
    LINE((c[0], c[1] - r - ext * k), (c[0], c[1] + r + ext * k), "AXIS", k)


def iso_drawing(ox, oy, sc, k):
    """Изометрия без крышки: художник + WIPEOUT (удаление невидимых линий)."""
    s2, s6 = math.sqrt(2), math.sqrt(6)

    def pr(p):
        x, y, z = p
        return (ox + sc * (x - y) / s2, oy + sc * (x + y + 2 * z) / s6)

    solids = []
    for P in PARTS:
        if P.num == 2:
            continue
        x0, x1, y0, y1, z0, z1 = P.box
        faces = [
            [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],   # -X
            [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],   # -Y
            [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],   # +Z
        ]
        solids.append((P.box, faces, P.num))
    (bx0, by0), (bx1, by1), (bx2, by2) = BAR_PTS
    z0, z1 = T, H - T
    bar_faces = [[(bx0, by0, z0), (bx1, by1, z0), (bx1, by1, z1), (bx0, by0, z1)],
                 [(bx0, by0, z1), (bx1, by1, z1), (bx2, by2, z1)]]
    solids.append(((T, T + CHAMFER, D - T - CHAMFER, D - T, z0, z1), bar_faces, 9))

    def proj_bb(b):
        pts = [pr((x, y, z)) for x in b[0:2] for y in b[2:4] for z in b[4:6]]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def behind(a, b):   # a дальше от наблюдателя (-X,-Y,+Z), чем b
        return a[0] >= b[1] - 1e-9 or a[2] >= b[3] - 1e-9 or a[5] <= b[4] + 1e-9

    n = len(solids)
    bbs = [proj_bb(s[0]) for s in solids]
    edges = {i: set() for i in range(n)}
    indeg = [0] * n
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            A, B = bbs[i], bbs[j]
            if A[2] <= B[0] or B[2] <= A[0] or A[3] <= B[1] or B[3] <= A[1]:
                continue
            if behind(solids[i][0], solids[j][0]) and not behind(solids[j][0], solids[i][0]):
                if j not in edges[i]:
                    edges[i].add(j)
                    indeg[j] += 1
    order, ready = [], [i for i in range(n) if indeg[i] == 0]
    while ready:
        ready.sort(key=lambda i: -(sum(solids[i][0][0:2]) + sum(solids[i][0][2:4]) - sum(solids[i][0][4:6])))
        i = ready.pop(0)
        order.append(i)
        for j in edges[i]:
            indeg[j] -= 1
            if indeg[j] == 0:
                ready.append(j)
    if len(order) != n:
        rep("[WARN] изометрия: цикл в порядке отрисовки")
        order += [i for i in range(n) if i not in order]
    from shapely.geometry import Polygon, LineString
    from shapely.ops import unary_union
    seq = []    # (полигон грани, [ломаные контура]) в порядке «от дальних к ближним»
    for i in order:
        box, faces, num = solids[i]
        for fi, f in enumerate(faces):
            pts = [pr(p) for p in f]
            lines = [pts + [pts[0]]]
            if num == 6 and fi == 1:     # отверстие под динамик на лицевой грани
                hole = [pr((SPK_X + SPK_R * math.cos(t), 0, SPK_Z + SPK_R * math.sin(t)))
                        for t in [i2 * 2 * math.pi / 72 for i2 in range(73)]]
                lines.append(hole)
            seq.append((Polygon(pts).buffer(0), lines))
    for i, (poly, lines) in enumerate(seq):
        cover = unary_union([q for q, _ in seq[i + 1:]]) if i + 1 < len(seq) else None
        for ln in lines:
            g = LineString(ln)
            if cover is not None and not cover.is_empty:
                g = g.difference(cover.buffer(0.01))
            parts = [g] if g.geom_type == "LineString" else list(getattr(g, "geoms", []))
            for part in parts:
                if part.geom_type == "LineString" and part.length > 0.5:
                    PL(list(part.coords), "CONTOUR", k, lineweight=35)
    return pr


def draw_sheet1():
    S = SHEETS[0]
    k = S.k
    ix, iy = S.ix, S.iy
    # ---------------- вид спереди ----------------
    group("S1:front")
    fx, fz = ix + 130, iy + 960

    def F(x, z):
        return (fx + x, fz + z)
    RECT(*F(0, 0), *F(W, H), "CONTOUR", k)
    LINE(F(0, T), F(W, T)); LINE(F(0, H - T), F(W, H - T))
    for x in (T, XA0, XA1, XF1):
        LINE(F(x, T), F(x, H - T))
    TXT("УСТЬЕ ПОРТА 40×300".replace("40", fmt(SLOT)).replace("300", fmt(hz)),
        F((T + XA0) / 2, H / 2), 2.5, k, TA.MIDDLE_CENTER, rot=90)
    CIRC(F(SPK_X, SPK_Z), SPK_R, "CONTOUR", k)
    center_mark(F(SPK_X, SPK_Z), SPK_R, k, 3)
    CIRC(F(SPK_X, SPK_Z), SPK_PCD / 2, "AXIS", k)
    for i in range(SPK_N):
        a = math.radians(SPK_ANG0 + i * 360 / SPK_N)
        CIRC(F(SPK_X + SPK_PCD / 2 * math.cos(a), SPK_Z + SPK_PCD / 2 * math.sin(a)), SPK_SCREW_HOLE / 2, "HOLES", k)
    # размеры X (сверху)
    xs = [0, T, XA0, XA1, XF1, W]
    sides = ["l", None, "r", None, "r"]
    for (a, b), sd in zip(zip(xs, xs[1:]), sides):
        DIM(F(a, H), F(b, H), (0, fz + H + 12 * k), 0, k, side=sd)
    DIM(F(0, H), F(W, H), (0, fz + H + 20 * k), 0, k)
    # размеры Z (слева)
    zs = [0, T, H - T, H]
    for (a, b), sd in zip(zip(zs, zs[1:]), ["u", None, "u"]):
        DIM(F(0, a), F(0, b), (fx - 12 * k, 0), 90, k, side=sd)
    DIM(F(0, 0), F(0, H), (fx - 20 * k, 0), 90, k)
    # привязка динамика (внутри вида)
    DIM(F(0, T + 7), F(SPK_X, SPK_Z), (0, fz + T + 7), 0, k, tpos=0.45)
    DIM(F(W, 0), F(SPK_X, SPK_Z), (fx + 518, 0), 90, k, tpos=0.55)
    DIAM(F(SPK_X, SPK_Z), SPK_R, 35, k, text="<>", trad=70)
    DIAM(F(SPK_X, SPK_Z), SPK_PCD / 2, 160, k, text="PCD <>*", trad=SPK_PCD / 2 + 52)
    TXT(f"* сверлить по месту по корзине; {SPK_N} отв. Ø{fmt(SPK_SCREW_HOLE)} на PCD", F(XF1 - 4, H - T - 3), 2.5, k, TA.TOP_RIGHT)

    # ---------------- разрез Б-Б (план, Z = SPK_Z) ----------------
    group("S1:plan")
    px, py = fx, iy + 870

    def P(x, y):
        return (px + x, py - y)
    cut = [
        [(0, 0), (T, 0), (T, D), (0, D)],
        [(W - T, 0), (W, 0), (W, D), (W - T, D)],
        [(XA0, 0), (XA1, 0), (XA1, YA1), (XA0, YA1)],
        [(XB0, YB0), (XB1, YB0), (XB1, YB1), (XB0, YB1)],
        [(XF0, 0), (SPK_X - SPK_R, 0), (SPK_X - SPK_R, T), (XF0, T)],
        [(SPK_X + SPK_R, 0), (XF1, 0), (XF1, T), (SPK_X + SPK_R, T)],
        BAR_PTS,
    ]
    th = TERM_D / 2 if TERM_TYPE == "hole" else TERM_CUP[0] / 2
    cut += [[(T, D - T), (TERM_X - th, D - T), (TERM_X - th, D), (T, D)],
            [(TERM_X + th, D - T), (W - T, D - T), (W - T, D), (TERM_X + th, D)]]
    for i, poly in enumerate(cut):
        pts = [P(*p) for p in poly]
        PL(pts, "CONTOUR", k, True)
        HATCH(pts, k, 0 if i % 2 == 0 else 90)
    LINE(P(TERM_X, D - T - 12), P(TERM_X, D + 12), "AXIS", k)
    speaker_profile(lambda yy, rr: P(SPK_X + rr, yy), k)
    # путь воздуха
    o = new_owner()
    yl2 = YB1 + 12
    xl1 = T + 14
    path = [P(TERM_X - 45, 150), P(TERM_X - 45, yl2), P(xl1, yl2), P(xl1, -22)]
    PL(path, "TEXT", k, owner=o, lineweight=35)
    ARROW(path[-1], (0, 1), k, 4, owner=o)
    ARROW(P(TERM_X - 45, (150 + yl2) / 2), (0, -1), k, 3.5, owner=o)
    ARROW(P(200, yl2), (-1, 0), k, 3.5, owner=o)
    ARROW(P(xl1, 150), (0, 1), k, 3.5, owner=o)
    TXT("КАМЕРА", P(190, 225), 3.5, k, TA.MIDDLE_CENTER)
    TXT(f"Vнетто ≈ {VNET:.0f} л".replace(".", ","), P(190, 195), 2.5, k, TA.MIDDLE_CENTER)
    TXT(f"ПОРТ {fmt(SLOT)}×{fmt(hz)}, L ≈ {fmt(Lport)} по ср. линии", P(185, YB1 + 30), 2.5, k, TA.MIDDLE_CENTER)
    TXT("путь воздуха", P(TERM_X - 45 + 8, 280), 2.5, k, TA.MIDDLE_LEFT, rot=90)
    TXT("лицевая сторона", (px + 470, py + 40), 2.5, k, TA.MIDDLE_CENTER)
    # размеры плана
    xs = [0, T, XA0, XA1, XB1, XF1, W]
    for (a, b), sd in zip(zip(xs, xs[1:]), ["l", None, "r", None, None, "r"]):
        DIM(P(a, D), P(b, D), (0, py - D - 18 * k), 0, k, side=sd)
    DIM(P(0, D), P(W, D), (0, py - D - 26 * k), 0, k)
    ys = [0, YA1, D - T, D]
    for (a, b), sd in zip(zip(ys, ys[1:]), [None, None, "d"]):
        DIM(P(0, a), P(0, b), (px - 12 * k, 0), 90, k, side=sd)
    DIM(P(0, 0), P(0, D), (px - 20 * k, 0), 90, k)
    ys = [0, T, YB0, YB1, D - T, D]
    for (a, b), sd in zip(zip(ys, ys[1:]), ["u", None, "u", None, "d"]):
        DIM(P(W, a), P(W, b), (px + W + 12 * k, 0), 90, k, side=sd)
    DIM(P(W, 0), P(W, D), (px + W + 20 * k, 0), 90, k)
    # линия сечения А-А (X = SPK_X), взгляд в сторону -X
    SECTION_MARK(P(SPK_X, -4 * k), P(SPK_X, -12 * k), (-1, 0), "А", k, letter_side=-1)
    SECTION_MARK(P(SPK_X, D + 4 * k), P(SPK_X, D + 12 * k), (-1, 0), "А", k, letter_side=-1)
    TXT("Б–Б", (px + 150, py + 8 * k), 5, k, TA.BOTTOM_CENTER)
    TXT(f"(Z = {fmt(SPK_Z)})", (px + 190, py + 8 * k), 2.5, k, TA.BOTTOM_LEFT)

    # ---------------- разрез А-А (X = SPK_X), вид в сторону -X ----------------
    group("S1:section")
    sx, sz = ix + 900, fz

    def Sx(y, z):
        return (sx + y, sz + z)
    rr = SPK_R
    secs = [
        [(0, 0), (D, 0), (D, T), (0, T)],
        [(0, H - T), (D, H - T), (D, H), (0, H)],
        [(D - T, T), (D, T), (D, H - T), (D - T, H - T)],
        [(0, T), (T, T), (T, SPK_Z - rr), (0, SPK_Z - rr)],
        [(0, SPK_Z + rr), (T, SPK_Z + rr), (T, H - T), (0, H - T)],
    ]
    for i, poly in enumerate(secs):
        pts = [Sx(*p) for p in poly]
        PL(pts, "CONTOUR", k, True)
        HATCH(pts, k, 90 if i % 2 == 0 else 0)
    RECT(*Sx(YB0, T), *Sx(YB1, H - T), "CONTOUR", k)     # торец перегородки B (за плоскостью)
    LINE(Sx(D - T - CHAMFER, T), Sx(D - T - CHAMFER, H - T), "CONTOUR", k, lineweight=25)  # скос
    speaker_profile(lambda yy, r2: Sx(yy, SPK_Z + r2), k, axis_from=-12, axis_to=SPK_DEPTH + 12)
    mag_top = SPK_Z + SPK_MAGNET_D / 2
    zdim = H - T - 48
    DIM(Sx(0, zdim), Sx(SPK_DEPTH, mag_top), (0, sz + zdim), 0, k, text="<>")
    clear = YB0 - SPK_DEPTH
    DIM(Sx(SPK_DEPTH, mag_top), Sx(YB0, zdim), (0, sz + zdim), 0, k, text="<> (≥" + fmt(MIN_SPK_CLEAR) + ")")
    ys = [0, T, YB0, YB1, D - T, D]
    for (a, b), sd in zip(zip(ys, ys[1:]), ["l", None, "l", None, "r"]):
        DIM(Sx(a, 0), Sx(b, 0), (0, sz - 12 * k), 0, k, side=sd)
    DIM(Sx(0, 0), Sx(D, 0), (0, sz - 20 * k), 0, k)
    zs = [0, T, H - T, H]
    for (a, b), sd in zip(zip(zs, zs[1:]), ["d", None, "u"]):
        DIM(Sx(D, a), Sx(D, b), (sx + D + 18 * k, 0), 90, k, side=sd, tpos=0.78 if sd is None else None)
    DIM(Sx(D, 0), Sx(D, H), (sx + D + 26 * k, 0), 90, k, tpos=0.78)
    SECTION_MARK(Sx(-4 * k, SPK_Z), Sx(-12 * k, SPK_Z), (0, -1), "Б", k, letter_side=1)
    SECTION_MARK(Sx(D + 4 * k, SPK_Z), Sx(D + 12 * k, SPK_Z), (0, -1), "Б", k, letter_side=1)
    TXT("А–А", (sx + D / 2, sz + H + 8 * k), 5, k, TA.BOTTOM_CENTER)
    TXT(f"(X = {fmt(SPK_X)}, вид в сторону порта; динамик — штриховой)", (sx + D / 2, sz + H + 3 * k), 2.5, k, TA.BOTTOM_CENTER)

    # ---------------- изометрия ----------------
    group("S1:iso")
    sc = 0.625
    ox = ix + 1480 + sc * D / math.sqrt(2)
    oy = iy + 880
    iso_drawing(ox, oy, sc, k)
    TXT("Изометрия без крышки (М 1:8)", (ix + 1680, iy + 1395), 3.5, k, TA.BOTTOM_CENTER)

    # ---------------- текст: ТТ + порядок сборки ----------------
    group("S1:notes")
    lines = [
        ("h", "ТЕХНИЧЕСКИЕ ТРЕБОВАНИЯ"),
        ("t", f"1. МДФ {fmt(T)} мм; клей ПВА D3 (или ПУ) + саморезы {SCREW}."),
        ("t", f"2. Лицевая деталь: Ø{fmt(FACE_HOLE_D)} + зенковка Ø{fmt(CSK_D)}; торец сопрягаемой —"),
        ("t", f"    пилотное Ø{fmt(PILOT_D)}, глуб. {fmt(PILOT_DEPTH)} (саморез входит на {fmt(SCREW_LEN - T)} мм)."),
        ("t", f"3. Ось самореза — по середине толщины сопрягаемой детали ({fmt(T / 2)} мм)."),
        ("t", f"4. Шаг {fmt(PITCH_MIN)}–{fmt(PITCH_MAX)}, крайние {fmt(END_MIN)}–{fmt(END_MAX)} мм от концов (см. листы 2–3)."),
        ("t", "5. Все внутренние швы — герметик. Динамик Voice SP-255 D2."),
        ("t", f"6. Ввод провода — только в зоне камеры (X {fmt(XB1)}–{fmt(W - T)})."),
        ("h", "ПОРЯДОК СБОРКИ"),
        ("t", "1. Дно (поз. 1) — базовая деталь."),
        ("t", "2. Перегородка A (поз. 7) — к дну."),
        ("t", "3. Перегородка B (поз. 8) — саморезы через A со стороны порта."),
        ("t", "4. Передняя стенка (поз. 6) — саморезы через A со стороны порта."),
        ("t", "5. Правая боковина (поз. 4)."),
        ("t", "6. Задняя стенка (поз. 5)."),
        ("t", f"7. Брусок-скос (поз. 9) — клей; 2 самореза {BAR_SCREW} через лев. боковину."),
        ("t", "8. Левая боковина (поз. 3)."),
        ("t", "9. Герметик всех внутренних швов (камера и порт)."),
        ("t", "10. Крышка (поз. 2) — последней, на клей и герметик."),
        ("h", "РАСЧЁТ"),
        ("t", f"Vбрутто {Vgross:.2f} л; камера {Vch:.2f} л − динамик {SPK_DISPL_L:g} л = {VNET:.1f} л".replace(".", ",")),
        ("t", f"Порт {fmt(SLOT)}×{fmt(hz)} = {S_PORT * 1e4:.0f} см², L = {fmt(Lport)} мм, Fb ≈ {FB:.1f} Гц".replace(".", ",", 1)),
        ("t", f"Зазор магнит — перегородка B: {fmt(clear)} мм (≥ {fmt(MIN_SPK_CLEAR)})"),
    ]
    x, y = ix + 1300, iy + 850
    for kind, s in lines:
        if kind == "h":
            y -= 6 * k
            TXT(s, (x, y), 3.5, k)
            y -= 2 * k
        else:
            y -= 4.4 * k
            TXT(s, (x, y), 2.5, k)

    # ---------------- спецификация деталей ----------------
    group("S1:parts")
    rows = [("head", ["Поз.", "Наименование", "Размер, мм", "Кол.", "Материал"])]
    for P_ in PARTS:
        w_, h_ = P_.size
        rows.append([str(P_.num), P_.name, f"{fmt(w_)} × {fmt(h_)}", str(P_.qty), P_.material])
    rows.append(["9", "Брусок-скос", f"{fmt(CHAMFER)}×{fmt(CHAMFER)}×{fmt(hz)}", "1", "МДФ/сосна"])
    TABLE(ix + 30, iy + 330, [12, 48, 32, 12, 30], rows, k, row_h=6.0)


# ============================ ДЕТАЛИРОВКА ============================
def draw_part(S, P_, ox, oy, extra=None):
    k = S.k
    group(f"S{S.num}:part{P_.num}")
    w_, h_ = P_.size
    RECT(ox, oy, ox + w_, oy + h_, "CONTOUR", k)
    for r in P_.rows:
        if r["kind"] == "face":
            for (u, v) in r["holes"]:
                CIRC((ox + u, oy + v), r["d"] / 2, "HOLES", k)
                CIRC((ox + u, oy + v), r["csk"] / 2, "HOLES" if P_.csk_visible else "HIDDEN", k, lineweight=18)
        else:
            for (u, v, du, dv) in r["holes"]:
                dd, rr = r["depth"], r["d"] / 2
                if du:
                    x0, x1 = sorted([u, u + du * dd])
                    RECT(ox + x0, oy + v - rr, ox + x1, oy + v + rr, "HIDDEN", k)
                else:
                    y0, y1 = sorted([v, v + dv * dd])
                    RECT(ox + u - rr, oy + y0, ox + u + rr, oy + y1, "HIDDEN", k)
    # обозначения рядов
    for r in P_.rows:
        hs = r["holes"]
        i = len(hs) // 2
        if r["kind"] == "face":
            (u1, v1), (u2, v2) = hs[i - 1], hs[i]
            um, vm = (u1 + u2) / 2, (v1 + v2) / 2
            # смещение внутрь детали, перпендикулярно ряду
            if abs(u1 - u2) < 1e-6:     # вертикальный ряд
                du = 1 if um < w_ / 2 else -1
                pos = (um + du * 14, vm)
            else:
                dv = 1 if vm < h_ / 2 else -1
                pos = (um, vm + dv * 14)
        else:
            (u1, v1, du, dv), (u2, v2, _, _) = hs[i - 1], hs[i]
            um, vm = (u1 + u2) / 2, (v1 + v2) / 2
            pos = (um + du * 15, vm + dv * 15)
        TXT(r["tag"], (ox + pos[0], oy + pos[1]), 3.5, k, TA.MIDDLE_CENTER)
    # габариты
    DIM((ox, oy), (ox + w_, oy), (0, oy - 10 * k), 0, k, tpos=0.25 if P_.num == 6 else None)
    DIM((ox, oy), (ox, oy + h_), (ox - 10 * k, 0), 90, k)
    if extra:
        extra(ox, oy, k)
    # подпись
    TXT(f"Поз. {P_.num} — {P_.name}" if P_.num != 1 else "Поз. 1 — Дно,  поз. 2 — Крышка (одинаковые)",
        (ox, oy + h_ + 12 * k), 3.5, k)
    qty = "по 1 шт. (всего 2)" if P_.num == 1 else f"{P_.qty} шт."
    TXT(f"{fmt(w_)} × {fmt(h_)} × {fmt(T)} мм, {P_.material}, {qty}", (ox, oy + h_ + 7 * k), 2.5, k)
    csk = f"; зенковка {P_.csk_side}" if any(r["kind"] == "face" for r in P_.rows) else ""
    TXT(f"{P_.view}{csk}", (ox, oy + h_ + 3 * k), 2.5, k)


def front_extra(ox, oy, k):
    cu, cv = SPK_X - XF0, SPK_Z - T
    CIRC((ox + cu, oy + cv), SPK_R, "CONTOUR", k)
    center_mark((ox + cu, oy + cv), SPK_R, k, 4)
    CIRC((ox + cu, oy + cv), SPK_PCD / 2, "AXIS", k)
    for i in range(SPK_N):
        a = math.radians(SPK_ANG0 + i * 360 / SPK_N)
        CIRC((ox + cu + SPK_PCD / 2 * math.cos(a), oy + cv + SPK_PCD / 2 * math.sin(a)), SPK_SCREW_HOLE / 2, "HOLES", k)
    w_, h_ = PBYNUM[6].size
    LINE((ox + cu, oy - 3 * k), (ox + cu, oy + cv - SPK_R - 4 * k), "AXIS", k)
    LINE((ox + cu + SPK_R + 4 * k, oy + cv), (ox + w_ + 3 * k, oy + cv), "AXIS", k)
    DIM((ox, oy), (ox + cu, oy - 3 * k), (0, oy - 18 * k), 0, k)
    DIM((ox + w_, oy), (ox + w_ + 3 * k, oy + cv), (ox + w_ + 10 * k, 0), 90, k)
    DIAM((ox + cu, oy + cv), SPK_R, 35, k, text="<>", trad=70)
    DIAM((ox + cu, oy + cv), SPK_PCD / 2, 160, k, text="PCD <>*", trad=SPK_PCD / 2 + 52)


def back_extra(ox, oy, k):
    cu, cv = TERM_X - T, TERM_Z - T
    if TERM_TYPE == "hole":
        CIRC((ox + cu, oy + cv), TERM_D / 2, "CONTOUR", k)
        center_mark((ox + cu, oy + cv), TERM_D / 2, k, 3)
        a = math.radians(45)
        NOTE((ox + cu + TERM_D / 2 * math.cos(a), oy + cv + TERM_D / 2 * math.sin(a)),
             (ox + cu - 30, oy + cv + 45), [f"Ø{fmt(TERM_D)} скв.", "кабельный ввод"], k, right=False)
    else:
        a, b = TERM_CUP
        RECT(ox + cu - a / 2, oy + cv - b / 2, ox + cu + a / 2, oy + cv + b / 2, "CONTOUR", k)
        center_mark((ox + cu, oy + cv), max(a, b) / 2, k, 3)
    w_, h_ = PBYNUM[5].size
    LINE((ox + cu, oy - 3 * k), (ox + cu, oy + cv - 6 * k), "AXIS", k)
    LINE((ox + cu + 6 * k, oy + cv), (ox + w_ + 3 * k, oy + cv), "AXIS", k)
    DIM((ox, oy), (ox + cu, oy - 3 * k), (0, oy - 18 * k), 0, k)
    DIM((ox + w_, oy), (ox + w_ + 3 * k, oy + cv), (ox + w_ + 10 * k, 0), 90, k)


def bar_drawing(S, ox, oy):
    """Поз. 9: вид на грань, прилегающую к боковине (М 1:5) + сечение (М 1:1)."""
    k = S.k
    group(f"S{S.num}:part9")
    L_ = hz
    RECT(ox, oy, ox + L_, oy + CHAMFER, "CONTOUR", k)
    hv = BAR_SCREW_Y - (D - T - CHAMFER)   # 15 от острой кромки
    for z in (BAR_SCREW_INSET, L_ - BAR_SCREW_INSET):
        CIRC((ox + z, oy + hv), BAR_PILOT_D / 2, "HOLES", k)
        LINE((ox + z, oy + hv - 3 * k), (ox + z, oy + CHAMFER + 3 * k), "AXIS", k)
    LINE((ox + L_ - BAR_SCREW_INSET - 3 * k, oy + hv), (ox + L_ + 3 * k, oy + hv), "AXIS", k)
    DIM((ox, oy + CHAMFER), (ox + L_, oy + CHAMFER), (0, oy + CHAMFER + 16 * k), 0, k)
    DIM((ox, oy + CHAMFER), (ox + BAR_SCREW_INSET, oy + CHAMFER + 3 * k), (0, oy + CHAMFER + 8 * k), 0, k)
    DIM((ox + L_ - BAR_SCREW_INSET, oy + CHAMFER + 3 * k), (ox + L_, oy + CHAMFER), (0, oy + CHAMFER + 8 * k), 0, k)
    DIM((ox, oy), (ox, oy + CHAMFER), (ox - 8 * k, 0), 90, k, side="u")
    DIM((ox + L_, oy), (ox + L_ + 3 * k, oy + hv), (ox + L_ + 10 * k, 0), 90, k, side="d")
    TXT("Поз. 9 — Брусок-скос, 1 шт., МДФ или сосна", (ox, oy + CHAMFER + 31 * k), 3.5, k)
    TXT(f"вид на грань, прилегающую к лев. боковине; 2 отв. Ø{fmt(BAR_PILOT_D)} гл. {fmt(BAR_SCREW_LEN - T + 2)} под {BAR_SCREW}",
        (ox, oy + CHAMFER + 25 * k), 2.5, k)
    # сечение 1:1 на листе 1:5 → геометрия ×5, DIMLFAC = 0.2
    m = 5.0
    sx0, sy0 = ox + L_ + 45 * k, oy - 70
    tri = [(sx0, sy0), (sx0 + CHAMFER * m, sy0), (sx0, sy0 + CHAMFER * m)]
    PL(tri, "CONTOUR", k, True)
    HATCH(tri, k, 0)
    DIM(tri[0], tri[1], (0, sy0 - 8 * k), 0, k, lfac=1 / m)
    DIM(tri[0], tri[2], (sx0 - 8 * k, 0), 90, k, lfac=1 / m)
    TXT("Сечение (М 1:1)", (sx0, sy0 + CHAMFER * m + 4 * k), 3.5, k)


def hole_table_rows(P_):
    rows = []
    title = "Поз. 1, 2 — Дно / Крышка" if P_.num == 1 else f"Поз. {P_.num} — {P_.name}"
    rows.append(("span", f"{title};  зенковка {P_.csk_side}" if any(r['kind'] == 'face' for r in P_.rows) else title))
    for r in P_.rows:
        if r["kind"] == "face":
            pts = r["holes"]
            desc = f"Ø{fmt(r['d'])} скв., зенк. Ø{fmt(r['csk'])}"
        else:
            pts = [(u, v) for (u, v, _, _) in r["holes"]]
            du, dv = r["holes"][0][2], r["holes"][0][3]
            edge = ("лев." if du > 0 else "прав.") if du else ("нижн." if dv > 0 else "верхн.")
            desc = f"Ø{fmt(r['d'])} гл. {fmt(r['depth'])}, {edge} торец"
        us = sorted(set(round(p[0], 3) for p in pts))
        vs = sorted(set(round(p[1], 3) for p in pts))
        rows.append([r["tag"], str(len(pts)), desc, fmts(us), fmts(vs), r["what"]])
    return rows


TABLE_W = [9, 8, 40, 46, 36, 46]
TABLE_HEAD = ("head", ["Ряд", "Кол.", "Отверстие", "x, мм", "y, мм", "Назначение"])


def draw_sheet2():
    S = SHEETS[1]
    k, ix, iy = S.k, S.ix, S.iy
    draw_part(S, PBYNUM[1], ix + 110, iy + 959)
    draw_part(S, PBYNUM[3], ix + 110, iy + 430)
    draw_part(S, PBYNUM[4], ix + 640, iy + 430)
    bar_drawing(S, ix + 110, iy + 120)
    # "ПЕРЕД" маркеры (в группы своих деталей)
    group("S2:part1")
    TXT("▼ лицевая сторона (перед)", (ix + 110 + W / 2, iy + 959 - 19 * k), 2.5, k, TA.TOP_CENTER)
    for ox, g in ((ix + 110, "S2:part3"), (ix + 640, "S2:part4")):
        group(g)
        TXT("перед", (ox - 15 * k, iy + 430 + 2), 2.5, k, TA.BOTTOM_LEFT, rot=90)
    group("S2:table")
    rows = [TABLE_HEAD]
    for P_ in (PBYNUM[1], PBYNUM[3], PBYNUM[4]):
        rows += hole_table_rows(P_)
    rows.append(("span", f"Поз. 9 — брусок: 2 отв. Ø{fmt(BAR_PILOT_D)} — см. вид поз. 9"))
    TXT("ТАБЛИЦА ОТВЕРСТИЙ (координаты центров от левого нижнего угла детали на виде)",
        (ix + 1050, iy + 1420), 2.5, k, TA.TOP_LEFT)
    TABLE(ix + 1050, iy + 1395, TABLE_W, rows, k)


def draw_sheet3():
    S = SHEETS[2]
    k, ix, iy = S.k, S.ix, S.iy
    draw_part(S, PBYNUM[5], ix + 110, iy + 1050, back_extra)
    draw_part(S, PBYNUM[6], ix + 110, iy + 554, front_extra)
    draw_part(S, PBYNUM[8], ix + 640, iy + 62)
    draw_part(S, PBYNUM[7], ix + 110, iy + 62)
    TXT("перед", (ix + 110 - 15 * k, iy + 62 + 2), 2.5, k, TA.BOTTOM_LEFT, rot=90)
    group("S3:table")
    rows = [TABLE_HEAD]
    for n in (5, 6, 7, 8):
        rows += hole_table_rows(PBYNUM[n])
    cu, cv = SPK_X - XF0, SPK_Z - T
    rows.insert([i for i, r in enumerate(rows) if isinstance(r, tuple) and r[0] == "span" and "Поз. 7" in r[1]][0],
                ["—", str(SPK_N), f"Ø{fmt(SPK_SCREW_HOLE)} на PCD {fmt(SPK_PCD)}*", f"центр {fmt(cu)}", f"центр {fmt(cv)}",
                 "крепёж динамика*"])
    rows.insert([i for i, r in enumerate(rows) if isinstance(r, tuple) and r[0] == "span" and "Поз. 7" in r[1]][0],
                ["—", "1", f"Ø{fmt(SPK_HOLE_D)} скв.", fmt(cu), fmt(cv), "под динамик"])
    tu, tv = TERM_X - T, TERM_Z - T
    tdesc = f"Ø{fmt(TERM_D)} скв." if TERM_TYPE == "hole" else f"вырез {fmt(TERM_CUP[0])}×{fmt(TERM_CUP[1])}"
    rows.insert([i for i, r in enumerate(rows) if isinstance(r, tuple) and r[0] == "span" and "Поз. 6" in r[1]][0],
                ["—", "1", tdesc, fmt(tu), fmt(tv), "ввод провода"])
    TXT("ТАБЛИЦА ОТВЕРСТИЙ (координаты центров от левого нижнего угла детали на виде)",
        (ix + 1050, iy + 1420), 2.5, k, TA.TOP_LEFT)
    TABLE(ix + 1050, iy + 1395, TABLE_W, rows, k)


# ============================== РАСКРОЙ ==============================
def nest(pieces, SW, SH):
    """Колонками: деталь кладётся «плашмя» (меньшая сторона по высоте колонки)."""
    avail = SH - 2 * TRIM
    cols = []   # dict(x, w, used, items)
    placed = []
    for (num, a, b) in sorted(pieces, key=lambda p: -p[1] * p[2]):
        best = None
        for c in cols:
            for (w_, h_) in ((a, b), (b, a)):
                if w_ <= c["w"] + 1e-9 and c["used"] + KERF + h_ <= avail + 1e-9:
                    waste = c["w"] - w_
                    if best is None or waste < best[0]:
                        best = (waste, c, w_, h_)
        if best:
            _, c, w_, h_ = best
            y = TRIM + c["used"] + KERF
            c["used"] += KERF + h_
        else:
            w_, h_ = (max(a, b), min(a, b))
            if h_ > avail:
                return None
            x = TRIM if not cols else cols[-1]["x"] + cols[-1]["w"] + KERF
            c = dict(x=x, w=w_, used=h_)
            cols.append(c)
            y = TRIM
        placed.append((num, c["x"], y, w_, h_))
    if cols and cols[-1]["x"] + cols[-1]["w"] > SW - TRIM + 1e-9:
        return None
    return placed


def draw_sheet4():
    S = SHEETS[3]
    k, ix, iy = S.k, S.ix, S.iy
    group("S4:cut_table")
    rows = [("head", ["№", "Наименование", "Размер, мм", "Кол.", "Площадь, м²"])]
    total = 0.0
    pieces = []
    for P_ in PARTS:
        a, b = P_.size
        area = a * b * P_.qty / 1e6
        total += area
        rows.append([str(P_.num), P_.name, f"{fmt(a)} × {fmt(b)}", str(P_.qty), f"{area:.4f}".replace(".", ",")])
        for _ in range(P_.qty):
            pieces.append((P_.num, a, b))
    rows.append(["9", "Брусок-скос (не из листа)", f"{fmt(CHAMFER)}×{fmt(CHAMFER)}×{fmt(hz)}", "1", "—"])
    rows.append(["", "ИТОГО МДФ 18 мм", "", str(sum(p.qty for p in PARTS)), f"{total:.4f}".replace(".", ",")])
    TXT("ТАБЛИЦА РАСКРОЯ", (ix + 100, iy + 2800), 5, k)
    TABLE(ix + 100, iy + 2760, [12, 62, 36, 14, 34], rows, k, row_h=8.0, th=3.5)
    rep("")
    rep("РАСКРОЙ")
    rep(f"  площадь деталей МДФ: {total:.4f} м² (≈ 1.11)")
    placed, stock = None, None
    for (SW, SH) in STOCK:
        placed = nest(pieces, SW, SH)
        if placed:
            stock = (SW, SH)
            break
    if not placed:
        rep("[FAIL] детали не помещаются ни на один лист")
        return total
    SW, SH = stock
    rep(f"[OK] все детали на листе {fmt(SW)} × {fmt(SH)}; пропил {fmt(KERF)}, отступ {fmt(TRIM)}")
    # проверка непересечения с учётом пропила
    okn = True
    for i in range(len(placed)):
        n1, x1, y1, w1, h1 = placed[i]
        if x1 < TRIM - 1e-9 or y1 < TRIM - 1e-9 or x1 + w1 > SW - TRIM + 1e-9 or y1 + h1 > SH - TRIM + 1e-9:
            okn = False
        for j in range(i + 1, len(placed)):
            n2, x2, y2, w2, h2 = placed[j]
            sep = (x1 + w1 + KERF <= x2 + 1e-9 or x2 + w2 + KERF <= x1 + 1e-9 or
                   y1 + h1 + KERF <= y2 + 1e-9 or y2 + h2 + KERF <= y1 + 1e-9)
            if not sep:
                okn = False
    rep(f"[{'OK' if okn else 'FAIL'}] раскрой: детали не пересекаются, между ними ≥ {fmt(KERF)} мм")
    used_x = max(x + w_ for _, x, _, w_, _ in placed)
    util = total / (SW * SH / 1e6) * 100
    rep(f"  занято по длине {fmt(used_x)} из {fmt(SW)}; использование листа {util:.1f} %")
    group("S4:nest")
    nx, ny = ix + 260, iy + 700
    RECT(nx, ny, nx + SW, ny + SH, "CONTOUR", k)
    for (num, x, y, w_, h_) in placed:
        RECT(nx + x, ny + y, nx + x + w_, ny + y + h_, "CONTOUR", k, lineweight=35)
        TXT(f"поз. {num}", (nx + x + w_ / 2, ny + y + h_ / 2 + 3 * k), 3.5, k, TA.MIDDLE_CENTER)
        TXT(f"{fmt(w_)}×{fmt(h_)}", (nx + x + w_ / 2, ny + y + h_ / 2 - 3 * k), 2.5, k, TA.MIDDLE_CENTER)
    rest = [(nx + used_x + KERF, ny), (nx + SW, ny), (nx + SW, ny + SH), (nx + used_x + KERF, ny + SH)]
    s_rest = f"остаток {fmt(SW - used_x - KERF)}×{fmt(SH)}"
    cxr = (rest[0][0] + rest[1][0]) / 2
    hb = msp.add_hatch(dxfattribs={"layer": "HATCH"})
    hb.set_pattern_fill("ANSI31", scale=1.6 * k, angle=0)
    hb.paths.add_polyline_path(rest, is_closed=True)
    tw2 = (text_w(s_rest, 3.5) / 2 + 5) * k
    hb.paths.add_polyline_path([(cxr - tw2, ny + SH / 2 - 6 * k), (cxr + tw2, ny + SH / 2 - 6 * k),
                                (cxr + tw2, ny + SH / 2 + 6 * k), (cxr - tw2, ny + SH / 2 + 6 * k)], is_closed=True)
    _reg(hb)
    TXT(s_rest, (cxr, ny + SH / 2), 3.5, k, TA.MIDDLE_CENTER)
    DIM((nx, ny), (nx + SW, ny), (0, ny - 10 * k), 0, k)
    DIM((nx, ny), (nx, ny + SH), (nx - 10 * k, 0), 90, k)
    TXT(f"СХЕМА РАСКРОЯ: лист МДФ {fmt(SW)} × {fmt(SH)} × {fmt(T)}", (nx, ny + SH + 14 * k), 5, k)
    TXT(f"пропил {fmt(KERF)} мм, отступ от кромок {fmt(TRIM)} мм; использование {util:.0f} %; размеры деталей — чистовые",
        (nx, ny + SH + 6 * k), 3.5, k)
    # ведомость крепежа
    group("S4:fasteners")
    n_main = sum(len(j["pts"]) for j in JOINTS)
    rows = [("head", ["Наименование", "Кол.", "Примечание"]),
            [f"Саморез по дереву {SCREW}, потай", str(n_main), f"+10 % запас → {math.ceil(n_main * 1.1)}"],
            [f"Саморез {BAR_SCREW}, потай", "2", "брусок-скос через бок. лев."],
            [f"Саморез 4.2×25 (динамик)", str(SPK_N), "или болт М5 + врезная гайка"],
            ["Клей ПВА D3 (или ПУ)", "≈0,3 кг", "все соединения"],
            ["Герметик", "1 туба", "все внутренние швы"],
            ["Кабельный ввод / терминал", "1", f"Ø{fmt(TERM_D)}" if TERM_TYPE == "hole" else "чашка"],
            ]
    TXT("ВЕДОМОСТЬ КРЕПЕЖА И МАТЕРИАЛОВ", (ix + 2050, iy + 2800), 5, k)
    TABLE(ix + 2050, iy + 2760, [80, 22, 70], rows, k, row_h=8.0, th=3.5)
    return total


# ============================ ОБЛОЖКА ============================
def draw_cover():
    S = COVER
    k, ix, iy = S.k, S.ix, S.iy
    xl = ix + 16                       # левая колонка текста
    C30 = math.cos(math.radians(30))
    sc = 0.2
    ox = ix + 222 + D * C30 * sc
    oy = iy + 78

    def Pi(x, y, z):                   # изометрия: вид спереди-слева-сверху
        return (ox + sc * (x - y) * C30, oy + sc * (z + (x + y) * 0.5))

    def Fz(x, z):                      # точка на лицевой плоскости (Y = 0)
        return Pi(x, 0, z)

    # ---------- заголовок ----------
    group("S0:title")
    o = new_owner()
    TXT("ИНСТРУКЦИЯ ПО ИЗГОТОВЛЕНИЮ И СБОРКЕ", (xl, iy + 262), 4, k, owner=o)
    TXT("КОРОБ САБВУФЕРА", (xl, iy + 240), 13, k, owner=o)
    TXT("Фазоинвертор с Г-образным щелевым портом", (xl, iy + 227), 5, k, owner=o)
    LINE((xl, iy + 221), (xl + 185, iy + 221), "CONTOUR", k, owner=o, lineweight=70)
    group(None)

    # ---------- штамп «для чайников» ----------
    group("S0:stamp")
    o = new_owner()
    sx0, sy0, sx1, sy1 = xl, iy + 176, xl + 178, iy + 210
    RECT(sx0, sy0, sx1, sy1, "CONTOUR", k, owner=o, lineweight=70)
    RECT(sx0 + 2, sy0 + 2, sx1 - 2, sy1 - 2, "CONTOUR", k, owner=o, lineweight=25)
    TXT("ИНСТРУКЦИЯ ДЛЯ ЧАЙНИКОВ", ((sx0 + sx1) / 2, sy0 + 20.5), 7, k, TA.MIDDLE_CENTER, owner=o)
    TXT("пошагово  ·  с картинками  ·  без опыта", ((sx0 + sx1) / 2, sy0 + 8.5), 3.5, k, TA.MIDDLE_CENTER, owner=o)
    group(None)

    # ---------- характеристики ----------
    group("S0:specs")
    o = new_owner()
    specs = [("Динамик", 'Voice SP-255 D2, 10" (2+2 Ом)'),
             ("Объём нетто", f"{c(VNET, 1)} л"),
             ("Настройка порта", f"Fb ≈ {c(FB, 1)} Гц"),
             ("Порт", f"щель {fmt(SLOT)} × {fmt(H - 2 * T)} мм, Г-образный"),
             ("Материал", "МДФ 18 мм, саморезы 4×45, клей, герметик")]
    y = iy + 162
    for lab, val in specs:
        TXT(lab, (xl, y), 4, k, owner=o)
        TXT(val, (xl + 48, y), 4, k, owner=o)
        y -= 9
    group(None)

    # ---------- содержание ----------
    group("S0:contents")
    o = new_owner()
    bx0, by1 = xl, iy + 108
    rows = [f"Лист {S_.num} — {S_.name}" for S_ in SHEETS]
    by0 = by1 - 10 - 7 * len(rows)
    RECT(bx0, by0, bx0 + 120, by1, "CONTOUR", k, owner=o, lineweight=35)
    TXT("СОДЕРЖАНИЕ", (bx0 + 4, by1 - 6.5), 4, k, owner=o)
    for i, r in enumerate(rows):
        TXT(r, (bx0 + 4, by1 - 15 - 7 * i), 3.5, k, owner=o)
    group(None)

    group("S0:footer")
    TXT(f"Формат A3  ·  чертежи М 1:5 и 1:10  ·  размеры в мм  ·  {DATE}", (xl, iy + 12), 3, k)
    group(None)

    # ---------- изображение короба (геометрия проекта, без размеров) ----------
    group("S0:image")
    o = new_owner()
    faces = [[(0, 0, 0), (W, 0, 0), (W, 0, H), (0, 0, H)],
             [(0, 0, 0), (0, D, 0), (0, D, H), (0, 0, H)],
             [(0, 0, H), (W, 0, H), (W, D, H), (0, D, H)]]
    for f_ in faces:
        PL([Pi(*p) for p in f_], "CONTOUR", k, True, owner=o, lineweight=50)
    # торцы панелей на лицевой стороне (как в проекте)
    for z in (T, H - T):
        LINE(Fz(0, z), Fz(W, z), "CONTOUR", k, owner=o, lineweight=18)
    for x in (T, T + SLOT, XF0, XF1):
        LINE(Fz(x, T), Fz(x, H - T), "CONTOUR", k, owner=o, lineweight=18)
    # щель порта — тёмная
    hs = msp.add_hatch(color=7, dxfattribs={"layer": "HATCH"})
    hs.set_solid_fill(color=7)
    hs.paths.add_polyline_path([Fz(T, T), Fz(T + SLOT, T), Fz(T + SLOT, H - T), Fz(T, H - T)], is_closed=True)
    _reg(hs, o)

    def ring(r, n=96):
        return [Fz(SPK_X + r * math.cos(2 * math.pi * i / n), SPK_Z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    PL(ring(SPK_FLANGE_D / 2), "CONTOUR", k, True, owner=o, lineweight=50)       # фланец
    PL(ring(SPK_HOLE_D / 2), "CONTOUR", k, True, owner=o, lineweight=35)         # край подвеса
    PL(ring(SPK_HOLE_D / 2 - 14), "CONTOUR", k, True, owner=o, lineweight=25)    # подвес/диффузор
    PL(ring(52), "CONTOUR", k, True, owner=o, lineweight=35)                     # пылезащитный колпак
    PL(ring(46), "CONTOUR", k, True, owner=o, lineweight=13)
    for i in range(SPK_N):
        a = math.radians(SPK_ANG0 + i * 360 / SPK_N)
        PL([Fz(SPK_X + SPK_PCD / 2 * math.cos(a) + 4 * math.cos(t * math.pi / 6),
               SPK_Z + SPK_PCD / 2 * math.sin(a) + 4 * math.sin(t * math.pi / 6)) for t in range(12)],
           "CONTOUR", k, True, owner=o, lineweight=25)
    TXT(f"Voice SP-255 D2 в коробе {c(VNET, 0)} л", (ox + sc * (W - D) * C30 / 2, oy - 12), 3.5, k, TA.MIDDLE_CENTER, owner=o)
    group(None)


# ======================= ЛИСТ 5: АКУСТИЧЕСКИЙ РАСЧЁТ =======================
def vented_response(Vb, Fb, f):
    """АЧХ ФИ (Small, 4-й порядок, Ql), дБ."""
    Fs, Qts, Vas = TS["Fs"], TS["Qts"], TS["Vas"]
    h, al, q = Fb / Fs, Vas / Vb, math.sqrt(Fb / Fs)
    T0 = 1 / (2 * math.pi * math.sqrt(Fs * Fb))
    a1 = q / QL + 1 / (q * Qts)
    a2 = (al + 1) / h + h + 1 / (QL * Qts)
    a3 = 1 / (QL * q) + q / Qts
    out = []
    for fr in f:
        x = 2j * math.pi * fr * T0
        out.append(20 * math.log10(abs(x ** 4 / (x ** 4 + a1 * x ** 3 + a2 * x ** 2 + a3 * x + 1))))
    return out


def resp_stats(Vb, Fb):
    f = [10 + 0.25 * i for i in range(800)]
    Hs = vented_response(Vb, Fb, f)
    pk = max(Hs)
    fpk = f[Hs.index(pk)]

    def fcut(lv):
        return next(fr for fr, hv in zip(f, Hs) if hv > lv)
    return dict(F3=fcut(-3), F6=fcut(-6), F10=fcut(-10), pk=pk, fpk=fpk)


def L_for_fb(Fb, Vb_l):
    Leff = SOUND_C ** 2 * S_PORT / (4 * math.pi ** 2 * Fb ** 2 * (Vb_l / 1000))
    return Leff * 1000, (Leff - 1.45 * r_eq) * 1000


def c(v, d=1):
    """число с запятой."""
    return f"{v:.{d}f}".replace(".", ",")


def draw_sheet5():
    S = SHEETS[4]
    k, ix, iy = S.k, S.ix, S.iy
    top = iy + S.ih
    LH = 4.3          # шаг строк, мм
    Fs, Qts, Qes, Vas, Sd, Xmax = TS["Fs"], TS["Qts"], TS["Qes"], TS["Vas"], TS["Sd"], TS["Xmax"]
    st = resp_stats(VNET, FB)
    al, h = Vas / VNET, FB / Fs

    def block(x, y, lines, gname):
        group(gname)
        o = new_owner()
        for ln in lines:
            if isinstance(ln, tuple):           # заголовок
                y -= 6.5
                TXT(ln[0], (x, y), 3.5, k, owner=o)
                y -= 2.0
            else:
                y -= LH
                if ln:
                    TXT(ln, (x, y), 2.5, k, owner=o)
        group(None)
        return y

    # ---------------- колонка A ----------------
    xa = ix + 4
    group("S5:ts_table")
    TXT(f"1. ИСХОДНЫЕ ДАННЫЕ: {SPK_MODEL}", (xa, top - 8.5), 3.5, k)
    rows = [("head", ["Параметр", "Обозн.", "Значение"]),
            ["Резонансная частота", "Fs", f"{c(Fs, 2)} Гц"],
            ["Полная добротность", "Qts", c(Qts, 3)],
            ["Электрическая добротность", "Qes", c(Qes, 3)],
            ["Механическая добротность", "Qms", c(TS['Qms'], 3)],
            ["Эквивалентный объём", "Vas", f"{c(Vas, 2)} л"],
            ["Площадь диффузора", "Sd", f"{c(Sd, 2)} см²"],
            ["Линейный ход (в одну сторону)", "Xmax", f"{c(Xmax, 0)} мм"],
            ["Сопротивление катушки", "Re", f"{c(TS['Re'], 2)} Ом"],
            ["Сила привода", "BL", f"{c(TS['BL'], 2)} Т·м"],
            ["Мощность RMS / макс.", "P", f"{TS['Prms']} / {TS['Pmax']} Вт"],
            ["Чувствительность", "SPL", f"{c(TS['SPL'], 0)} дБ"],
            ["Посадочный Ø / глубина", "—", f"{fmt(SPK_HOLE_D)} / {fmt(SPK_DEPTH)} мм"]]
    yb = TABLE(xa, top - 12, [58, 18, 50], rows, k, row_h=5.6, th=2.5)
    group(None)
    ebp = Fs / Qes
    y = block(xa, yb - 1, [
        f"EBP = Fs / Qes = {c(Fs, 2)} / {c(Qes, 3)} = {c(ebp, 1)}   (> 50 → динамик для ФИ подходит)",
    ], "S5:ebp")

    i_w, i_h, i_d = W - 2 * T, H - 2 * T, D - 2 * T
    a_ch, b_ch = XF1 - XF0, YB0 - T
    c_ch, d_ch = W - T - XB1, D - T - YB0
    y = block(xa, y, [
        ("2. ОБЪЁМ КОРОБА",),
        f"Внутренние размеры: {fmt(i_w)} × {fmt(i_h)} × {fmt(i_d)} мм",
        f"Vбрутто = {fmt(i_w)} · {fmt(i_h)} · {fmt(i_d)} / 10⁶ = {c(Vgross, 2)} л",
        f"Vкамеры = ({fmt(a_ch)}·{fmt(b_ch)} + {fmt(c_ch)}·{fmt(d_ch)}) · {fmt(hz)} / 10⁶ = {c(Vch, 2)} л",
        f"Vпорта (воздух) = {c(Vport, 2)} л;  перегородки A + B = {c(VA, 2)} + {c(VB, 2)} л;  брусок {c(Vbar, 2)} л",
        f"Проверка: {c(Vch, 2)} + {c(Vport, 2)} + {c(VA + VB, 2)} + {c(Vbar, 2)} = {c(Vch + Vport + VA + VB + Vbar, 2)} л = Vбрутто",
        f"Vнетто = Vкамеры − Vдинамика = {c(Vch, 2)} − {c(SPK_DISPL_L, 1)} = {c(VNET, 1)} л",
        f"α = Vas / Vb = {c(Vas, 2)} / {c(VNET, 1)} = {c(al, 3)}",
        ("3. ПОРТ И ЧАСТОТА НАСТРОЙКИ Fb",),
        f"Sп = {fmt(SLOT)} × {fmt(hz)} = {fmt(SLOT * hz)} мм² = {c(S_PORT * 1e4, 0)} см²   (Sп / Sd = {c(S_PORT * 1e4 / Sd, 2)})",
        f"L по средней линии = {fmt(D - T - SLOT / 2)} + {fmt(XB1 - (T + SLOT / 2))} = {fmt(Lport)} мм",
        f"rэкв = √(Sп / π) = √({c(S_PORT * 1e4, 0)} / π) = {c(r_eq * 100, 2)} см",
        f"Lэфф = L + 1,45 · rэкв = {fmt(Lport)} + {c(1.45 * r_eq * 1000, 0)} = {c(Leff * 1000, 0)} мм",
        "   (концевые поправки: 0,85·r — фланцевый конец, 0,6·r — свободный)",
        "Fb = c / (2π) · √( Sп / (Vb · Lэфф) ),   c = 343 м/с",
        f"Fb = 343 / (2π) · √( {S_PORT:.4f} / ({VNET / 1000:.4f} · {Leff:.3f}) ) = {c(FB, 1)} Гц".replace(".", ","),
        f"h = Fb / Fs = {c(FB, 1)} / {c(Fs, 2)} = {c(h, 3)}",
        "Длина под другую Fb:  Lэфф = c² · Sп / (4π² · Fb² · Vb)",
    ], "S5:calc")

    # ---------------- колонка B: АЧХ ----------------
    xb = ix + 140
    gx0, gx1 = xb + 12, xb + 128
    gy1 = top - 16
    gy0 = gy1 - 72
    fmin, fmax, dbmin, dbmax = 15.0, 250.0, -24.0, 9.0

    def GX(fr):
        return gx0 + (math.log10(fr) - math.log10(fmin)) / (math.log10(fmax) - math.log10(fmin)) * (gx1 - gx0)

    def GY(db):
        return gy0 + (db - dbmin) / (dbmax - dbmin) * (gy1 - gy0)
    group("S5:graph")
    o = new_owner()
    TXT("4. РАСЧЁТНАЯ АЧХ (в свободном поле, без салона)", (xb, top - 8.5), 3.5, k, owner=o)
    RECT(gx0, gy0, gx1, gy1, "CONTOUR", k, owner=o, lineweight=35)
    for fr in [20, 30, 50, 100, 200]:
        LINE((GX(fr), gy0), (GX(fr), gy1), "HATCH", k, owner=o)
    for fr in [20, 30, 50, 100, 200]:
        TXT(str(fr), (GX(fr), gy0 - 1.5), 2.5, k, TA.TOP_CENTER, owner=o)
    TXT("Гц", (gx1 + 1, gy0 - 1.5), 2.5, k, TA.TOP_LEFT, owner=o)
    for db in range(-24, 10, 3):
        LINE((gx0, GY(db)), (gx1, GY(db)), "HATCH", k, owner=o, lineweight=35 if db == 0 else 13)
        if db % 6 == 0:
            TXT(f"{db:+d}" if db else "0", (gx0 - 1.2, GY(db)), 2.5, k, TA.MIDDLE_RIGHT, owner=o)
    TXT("дБ", (gx0 - 1.2, gy1 + 1.2), 2.5, k, TA.BOTTOM_RIGHT, owner=o)
    fr_list = [fmin * (fmax / fmin) ** (i / 300) for i in range(301)]
    Hs = vented_response(VNET, FB, fr_list)
    PL([(GX(fr), GY(max(dbmin, min(dbmax, hv)))) for fr, hv in zip(fr_list, Hs)], "CONTOUR", k, owner=o, lineweight=50)
    # Fb и F3
    LINE((GX(FB), gy0), (GX(FB), gy1), "AXIS", k, owner=o, lineweight=25)
    TXT(f"Fb = {c(FB, 1)}", (GX(FB) + 1, gy0 + 2), 2.5, k, owner=o)
    LINE((GX(st['F3']), GY(-3)), (GX(st['F3']), gy0), "HIDDEN", k, owner=o)
    CIRC((GX(st['F3']), GY(-3)), 0.8, "CONTOUR", k, owner=o)
    TXT(f"F3={c(st['F3'], 1)}", (GX(st['F3']) - 1.5, GY(-3)), 2.5, k, TA.MIDDLE_RIGHT, owner=o)
    TXT(f"пик +{c(st['pk'], 1)} дБ @ {st['fpk']:.0f} Гц", (GX(52), GY(6) + 1.6), 2.5, k, owner=o)
    group(None)

    y = block(xb, gy0 - 5, [
        "H(s) = x⁴ / (x⁴ + a1·x³ + a2·x² + a3·x + 1),  x = s·T0,  T0 = 1 / (2π·√(Fs·Fb))",
        "a1 = √h / Ql + 1 / (√h·Qts);   a2 = (α + 1) / h + h + 1 / (Ql·Qts)",
        f"a3 = 1 / (Ql·√h) + √h / Qts;   Ql = {c(QL, 0)} (потери короба), α = {c(al, 3)}, h = {c(h, 3)}",
        f"Итог: F3 = {c(st['F3'], 1)} Гц, F6 = {c(st['F6'], 1)} Гц, F10 = {c(st['F10'], 1)} Гц;  подъём +{c(st['pk'], 1)} дБ на {st['fpk']:.0f} Гц",
        f"Подъём — из-за Qts = {c(Qts, 2)}; в салоне авто он сглаживается.",
        ("5. СКОРОСТЬ ВОЗДУХА В ПОРТУ",),
        f"Vd = Sd · Xmax = {c(Sd, 2)} см² · {c(Xmax / 10, 1)} см = {c(Sd * Xmax / 10, 0)} см³",
        f"vmax ≈ Vd · 2π·Fb / Sп = {Sd * Xmax * 1e-7:.6f} · 2π · {c(FB, 1)} / {S_PORT:.4f} = {c(Sd * Xmax * 1e-7 * 2 * math.pi * FB / S_PORT, 1)} м/с".replace(".", ","),
        "< 17 м/с (≈ 5 % от c) — порт не будет «дуть» и шуметь",
        ("6. РЕЗОНАНС ТРУБЫ ПОРТА",),
        f"Fтр = c / (2 · Lэфф) = 343 / (2 · {c(Leff, 3)}) = {c(SOUND_C / (2 * Leff), 0)} Гц   (> ФНЧ 80 Гц — не мешает)",
    ], "S5:formulas")
    S._yb = y

    # ---------------- колонка C ----------------
    xc = ix + 280
    group("S5:tune_table")
    TXT("7. ДЛИНА ПОРТА ↔ НАСТРОЙКА", (xc, top - 8.5), 3.5, k)
    TXT(f"(Vb = {c(VNET, 1)} л, Sп = {c(S_PORT * 1e4, 0)} см²)", (xc, top - 13), 2.5, k)
    rows = [("head", ["Fb, Гц", "Lэфф", "L ср.л.", "F3, Гц", "Подъём"])]
    for fb in [30, 32, 35.5, 38, 40]:
        le, l = L_for_fb(fb, VNET)
        s2 = resp_stats(VNET, fb)
        rows.append([c(fb, 1), f"{le:.0f}", f"{l:.0f}", c(s2['F3'], 1), f"+{c(s2['pk'], 1)} дБ"])
    yb = TABLE(xc, top - 16, [21, 22, 22, 22, 24], rows, k, row_h=5.6, th=2.5)
    TXT(f"Принято: Fb = {c(FB, 1)} Гц, L = {fmt(Lport)} мм (длиннее порт → ниже Fb)", (xc, yb - 4.5), 2.5, k)
    group(None)
    block(xc, yb - 6, [
        ("8. НАСТРОЙКА УСИЛИТЕЛЯ",),
        f"Сабсоник (HPF): 25–28 Гц  (≈ 0,75 · Fb = {c(0.75 * FB, 0)} Гц)",
        "  ниже Fb порт не держит диффузор — ход растёт",
        "ФНЧ (LPF): 70–80 Гц, 24 дБ/окт",
        "Фаза 0° / 180° — на слух с места водителя",
        "Катушки 2 + 2 Ом: параллельно → 1 Ом,",
        "  последовательно → 4 Ом",
        f"Мощность: до {TS['Prms']} Вт RMS; Gain — по сигналу",
        "  магнитолы, без клиппинга",
        ("9. ИТОГ",),
        f"ФИ {c(VNET, 1)} л нетто, Fb ≈ {c(FB, 1)} Гц, F3 ≈ {c(st['F3'], 0)} Гц",
        f"Порт {fmt(SLOT)}×{fmt(hz)}, L = {fmt(Lport)} мм, v ≈ {c(Sd * Xmax * 1e-7 * 2 * math.pi * FB / S_PORT, 1)} м/с",
    ], "S5:recommend")


# ============================ ПРОВЕРКИ КРЕПЕЖА ============================
def seg_dist(p1, p2, q1, q2):
    """Мин. расстояние между отрезками в 3D (дискретно, достаточно для проверки)."""
    best = 1e9
    for i in range(21):
        a = [p1[t] + (p2[t] - p1[t]) * i / 20 for t in range(3)]
        for j in range(21):
            b = [q1[t] + (q2[t] - q1[t]) * j / 20 for t in range(3)]
            best = min(best, math.dist(a, b))
    return best


def check_fasteners():
    rep("")
    rep("КРЕПЁЖ")
    allok = True
    for j in JOINTS:
        ok = (END_MIN - 1e-9 <= j["e"] <= END_MAX + 1e-9) and j["pitch"] <= PITCH_MAX + 1e-9
        inrange = PITCH_MIN - 1e-9 <= j["pitch"] <= PITCH_MAX + 1e-9
        note = "" if inrange else f" (шаг < {fmt(PITCH_MIN)}: иначе > {fmt(PITCH_MAX)} — оставлен меньший)"
        rep(f"[{'OK' if ok else 'FAIL'}] {j['F'].short:>15} → {j['M'].short:<15} L={fmt(j['L']):>4}: "
            f"{len(j['pts'])} шт, край {fmt(j['e'])}, шаг {fmt(j['pitch'])}{note}")
        allok &= ok
    # 3D пересечения саморезов
    mind, pair = 1e9, None
    for i in range(len(SCREWS3D)):
        for jx in range(i + 1, len(SCREWS3D)):
            a, b = SCREWS3D[i], SCREWS3D[jx]
            d = seg_dist(a[0], a[1], b[0], b[1])
            if d < mind:
                mind, pair = d, (a[2], b[2])
    ok = mind >= 8.0
    rep(f"[{'OK' if ok else 'FAIL'}] мин. расстояние между осями саморезов в 3D: {mind:.1f} мм ({pair[0]} / {pair[1]})")
    # 2D: отверстия внутри деталей, пилотные не задевают другие отверстия
    for P_ in PARTS:
        w_, h_ = P_.size
        circles, rects = [], []
        for r in P_.rows:
            if r["kind"] == "face":
                for (u, v) in r["holes"]:
                    circles.append((u, v, r["csk"] / 2, r["tag"]))
            else:
                for (u, v, du, dv) in r["holes"]:
                    dd, rr = r["depth"], r["d"] / 2
                    if du:
                        x0, x1 = sorted([u, u + du * dd]); rects.append((x0, v - rr, x1, v + rr, r["tag"]))
                    else:
                        y0, y1 = sorted([v, v + dv * dd]); rects.append((u - rr, y0, u + rr, y1, r["tag"]))
        if P_.num == 6:
            cu, cv = SPK_X - XF0, SPK_Z - T
            circles.append((cu, cv, SPK_R, "динамик"))
            for i in range(SPK_N):
                a = math.radians(SPK_ANG0 + i * 360 / SPK_N)
                circles.append((cu + SPK_PCD / 2 * math.cos(a), cv + SPK_PCD / 2 * math.sin(a), SPK_SCREW_HOLE / 2, "PCD"))
        if P_.num == 5:
            circles.append((TERM_X - T, TERM_Z - T, TERM_D / 2 if TERM_TYPE == "hole" else max(TERM_CUP) / 2, "ввод"))
        bad = []
        for (u, v, r, t) in circles:
            if u - r < 0 or v - r < 0 or u + r > w_ or v + r > h_:
                bad.append(f"{t} выходит за деталь")
        for i in range(len(circles)):
            for jx in range(i + 1, len(circles)):
                a, b = circles[i], circles[jx]
                if a[3] in ("динамик",) and b[3] == "PCD" or b[3] == "динамик" and a[3] == "PCD":
                    continue
                if math.hypot(a[0] - b[0], a[1] - b[1]) < a[2] + b[2] + 3:
                    bad.append(f"{a[3]}/{b[3]} близко")
        gap_min = 1e9
        for (x0, y0, x1, y1, t) in rects:
            for (u, v, r, t2) in circles:
                cx, cy = min(max(u, x0), x1), min(max(v, y0), y1)
                g = math.hypot(u - cx, v - cy) - r
                gap_min = min(gap_min, g)
                if g < 3:
                    bad.append(f"пилот {t} / {t2}: зазор {g:.1f}")
        ok = not bad
        allok &= ok
        extra = f", мин. зазор пилот–отверстие {gap_min:.1f} мм" if gap_min < 1e8 else ""
        rep(f"[{'OK' if ok else 'FAIL'}] поз. {P_.num} {P_.name}: отверстий {sum(len(r['holes']) for r in P_.rows)}"
            f"{extra}{'; ' + '; '.join(bad) if bad else ''}")
    rep(f"  пилотное: глубина {fmt(PILOT_DEPTH)} = {fmt(SCREW_LEN)} − {fmt(T)} + 3 (в ТЗ 35 мм; при 35 у передней стенки "
        f"до отверстия динамика осталось бы {fmt(SPK_Z - T - SPK_R - 35)} мм)")
    # динамик
    clear = YB0 - SPK_DEPTH
    rep(f"[{'OK' if clear >= MIN_SPK_CLEAR else 'FAIL'}] зазор магнит – перегородка B: {fmt(YB0)} − {fmt(SPK_DEPTH)} = {fmt(clear)} мм (≥ {fmt(MIN_SPK_CLEAR)})")
    fl = SPK_FLANGE_D / 2
    okf = SPK_X - fl >= XF0 and SPK_X + fl <= XF1 and SPK_Z - fl >= T and SPK_Z + fl <= H - T
    rep(f"[{'OK' if okf else 'FAIL'}] фланец Ø{fmt(SPK_FLANGE_D)} в пределах передней стенки: X {fmt(SPK_X - fl)}…{fmt(SPK_X + fl)}, Z {fmt(SPK_Z - fl)}…{fmt(SPK_Z + fl)}")
    okt = XB1 <= TERM_X - TERM_D / 2 and TERM_X + TERM_D / 2 <= W - T
    rep(f"[{'OK' if okt else 'FAIL'}] ввод провода в зоне камеры: X={fmt(TERM_X)} ∈ ({fmt(XB1)}…{fmt(W - T)})")
    return allok


# ============================ ПРОВЕРКА НАЛОЖЕНИЙ ============================
def _rect_of(e):
    try:
        b = ezbbox.extents([e], fast=False)
        if not b.has_data:
            return None
        return (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
    except Exception:
        return None


def _segs_of(e):
    t = e.dxftype()
    if t == "LINE":
        return [((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y))]
    if t == "LWPOLYLINE":
        pts = [(p[0], p[1]) for p in e.get_points()]
        if e.closed:
            pts.append(pts[0])
        return list(zip(pts, pts[1:]))
    if t == "CIRCLE":
        c, r = e.dxf.center, e.dxf.radius
        pts = [(c.x + r * math.cos(a * math.pi / 18), c.y + r * math.sin(a * math.pi / 18)) for a in range(37)]
        return list(zip(pts, pts[1:]))
    return []


def _seg_hits_rect(p, q, R):
    x0, y0, x1, y1 = R
    # Лианг–Барски
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq < 0:
                return False
        else:
            t = qq / pp
            if pp < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def check_overlaps():
    rep("")
    rep("НАЛОЖЕНИЯ НА ЛИСТАХ")
    texts, segs = [], []
    for e in msp:
        t = e.dxftype()
        own = OWNER.get(e.dxf.handle, e.dxf.handle)
        if t in ("TEXT", "MTEXT"):
            r = _rect_of(e)
            if r:
                texts.append((r, own, e.dxf.text if t == "TEXT" else e.text, e.dxf.layer))
        elif t == "DIMENSION":
            blk = doc.blocks.get(e.dxf.geometry)
            for be in blk:
                bt = be.dxftype()
                if bt in ("TEXT", "MTEXT"):
                    r = _rect_of(be)
                    if r:
                        texts.append((r, own, "размер " + (be.text if bt == "MTEXT" else be.dxf.text), "DIM"))
                else:
                    for s in _segs_of(be):
                        segs.append((s, own, "DIM"))
        elif t in ("LINE", "LWPOLYLINE", "CIRCLE"):
            for s in _segs_of(e):
                segs.append((s, own, e.dxf.layer))
    problems = []

    def shrink(r, m):
        return (r[0] + m, r[1] + m, r[2] - m, r[3] - m)
    for i in range(len(texts)):
        ri, oi, si, _ = texts[i]
        hm = min(ri[3] - ri[1], ri[2] - ri[0]) * 0.12
        a = shrink(ri, hm)
        for jx in range(i + 1, len(texts)):
            rj, oj, sj, _ = texts[jx]
            b = shrink(rj, min(rj[3] - rj[1], rj[2] - rj[0]) * 0.12)
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                problems.append(f"текст/текст: «{si}» × «{sj}» @({a[0]:.0f},{a[1]:.0f})")
        for (p, q), os_, lay in segs:
            if os_ == oi and not str(oi).startswith("T"):
                continue
            if _seg_hits_rect(p, q, a):
                problems.append(f"текст/линия[{lay}]: «{si}» @({a[0]:.0f},{a[1]:.0f})")
                break
    # группы видов
    for S in ALL_SHEETS:
        x0, y0 = S.ix, S.iy
        x1, y1 = S.ix + S.iw, S.iy + S.ih
        boxes = {}
        for gname, ents in GROUPS.items():
            if not gname.startswith(f"S{S.num}:") or gname.endswith(":frame"):
                continue
            b = ezbbox.extents(ents, fast=False)
            if b.has_data:
                boxes[gname] = (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
        for gname, r in boxes.items():
            if r[0] < x0 or r[1] < y0 or r[2] > x1 or r[3] > y1:
                problems.append(f"{gname}: выходит за рамку листа {S.num} ({r[0]:.0f},{r[1]:.0f},{r[2]:.0f},{r[3]:.0f})")
            tb = S.tb
            if r[0] < tb[2] and tb[0] < r[2] and r[1] < tb[3] and tb[1] < r[3]:
                problems.append(f"{gname}: заходит на штамп листа {S.num}")
        names = list(boxes)
        for i in range(len(names)):
            for jx in range(i + 1, len(names)):
                a, b = boxes[names[i]], boxes[names[jx]]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    problems.append(f"габариты групп пересекаются: {names[i]} × {names[jx]}")
    if problems:
        for p in problems:
            rep("[FAIL] " + p)
    else:
        rep("[OK] тексты не пересекаются друг с другом и с линиями; виды не пересекаются, всё в рамках")
    return not problems


# ============================== ВЫВОД ==============================
def render(dxf_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, ColorPolicy, BackgroundPolicy

    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    cfg = Configuration(color_policy=ColorPolicy.BLACK, background_policy=BackgroundPolicy.WHITE,
                        lineweight_scaling=1.0)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp, finalize=False)
    ax.set_aspect("equal")
    pdf_path = os.path.join(HERE, BASENAME + ".pdf")
    os.makedirs(os.path.join(HERE, "docs"), exist_ok=True)
    with PdfPages(pdf_path) as pdf:
        for S in ALL_SHEETS:
            ax.set_xlim(S.x0, S.x0 + 420 * S.k)
            ax.set_ylim(0, 297 * S.k)
            fig.savefig(os.path.join(HERE, "docs", f"preview_sheet{S.num}.png"), dpi=200, facecolor="white")
            pdf.savefig(fig, facecolor="white")
    plt.close(fig)
    return pdf_path


def plot_response():
    """docs/response.png — расчётная АЧХ для трёх длин порта (выбранная — толще, с подписью)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid = "#1f1f1f", "#6b6b6b", "#e6e6e6"
    f = [15 * (200 / 15) ** (i / 400) for i in range(401)]
    series = [(32.0, "#257de0", 1.6), (FB, "#f47230", 2.6), (38.0, "#00b894", 1.6)]
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=160)
    fig.patch.set_facecolor("white")
    for fb, col, lw in series:
        L_eff, L_ = L_for_fb(fb, VNET)
        lab = f"Fb {c(fb, 1)} Гц — порт {L_:.0f} мм" + ("  (этот проект)" if fb == FB else "")
        ax.plot(f, vented_response(VNET, fb, f), color=col, lw=lw, label=lab, solid_capstyle="round")
    st = resp_stats(VNET, FB)
    ax.annotate(f"−3 дБ на {c(st['F3'], 1)} Гц", xy=(st["F3"], -3), xytext=(st["F3"] * 1.3, -11),
                color=ink, fontsize=10, arrowprops=dict(arrowstyle="-", color=ink2, lw=0.8))
    ax.annotate(f"+{c(st['pk'], 1)} дБ на {st['fpk']:.0f} Гц", xy=(st["fpk"], st["pk"]), xytext=(st["fpk"] * 1.5, 7.2),
                color=ink, fontsize=10, arrowprops=dict(arrowstyle="-", color=ink2, lw=0.8))
    ax.set_xscale("log")
    ax.set_xlim(15, 200)
    ax.set_ylim(-24, 9)
    ax.set_xticks([20, 30, 40, 50, 70, 100, 150, 200])
    ax.set_xticklabels(["20", "30", "40", "50", "70", "100", "150", "200"])
    ax.minorticks_off()
    ax.set_yticks(range(-24, 10, 6))
    ax.axhline(0, color=ink2, lw=0.8)
    ax.grid(True, color=grid, lw=0.8)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(colors=ink2, length=0, labelsize=10)
    ax.set_xlabel("Частота, Гц", color=ink2, fontsize=10)
    ax.set_ylabel("Уровень, дБ", color=ink2, fontsize=10)
    ax.set_title(f"{SPK_MODEL} в ФИ {c(VNET, 1)} л — расчётная АЧХ (без салона)", color=ink, fontsize=12, loc="left")
    leg = ax.legend(loc="lower right", frameon=False, fontsize=10)
    for t in leg.get_texts():
        t.set_color(ink)
    fig.tight_layout()
    out = os.path.join(HERE, "docs", "response.png")
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    return out


ACCORE = r"C:\Program Files\Autodesk\AutoCAD 2027\accoreconsole.exe"


def autocad_export(dxf_path):
    """AutoCAD (accoreconsole): AUDIT, сохранение DWG 2013, печать листов в PDF (DWG To PDF, monochrome.ctb)."""
    import subprocess
    dwg = os.path.join(HERE, BASENAME + "_SP255.dwg")
    try:
        if os.path.exists(dwg):
            open(dwg, "r+b").close()
    except OSError:
        dwg = os.path.join(HERE, BASENAME + "_new.dwg")
        rep(f"[!] {BASENAME}_SP255.dwg открыт в AutoCAD — DWG сохраняется как {os.path.basename(dwg)}")
    lines = ["FILEDIA", "0", "CMDDIA", "0", "EXPERT", "5", "_.AUDIT", "_Y",
             "_.SAVEAS", "2013", f'"{dwg}"']
    pdfs = []
    for S in ALL_SHEETS:
        pdf = os.path.join(HERE, f"_acad_sheet{S.num}.pdf")
        pdfs.append(pdf)
        lines += ["_.-PLOT", "_Y", "Model", "DWG To PDF.pc3", "ISO full bleed A3 (420.00 x 297.00 MM)",
                  "_M", "_L", "_N", "_W", f"{S.x0:g},0", f"{S.x0 + 420 * S.k:g},{297 * S.k:g}",
                  f"1:{S.k:g}", "0,0", "_Y", "monochrome.ctb", "_Y", "_A", f'"{pdf}"', "_N", "_Y"]
    lines.append("_.QSAVE")
    scr = os.path.join(HERE, "acad_export.scr")
    with open(scr, "w", encoding="ascii") as f:
        f.write("\n".join(lines) + "\n")
    out = subprocess.run([ACCORE, "/i", dxf_path, "/s", scr, "/l", "ru-RU"], capture_output=True, timeout=400)
    log = out.stdout.decode("utf-16-le", "ignore") if out.stdout[:2] != b"" else ""
    audit = [l.strip() for l in log.replace("\x00", "").splitlines() if "Total errors found" in l]
    rep(f"AutoCAD AUDIT: {audit[0] if audit else 'нет данных'}")
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        for p in pdfs:
            w.append(p)
        merged = os.path.join(HERE, BASENAME + "_autocad.pdf")
        w.write(merged)
        for p in pdfs:
            os.remove(p)
        rep(f"PDF (AutoCAD): {merged}")
    except Exception as ex:
        rep(f"PDF (AutoCAD) по листам: {pdfs} ({ex})")
    rep(f"DWG: {dwg}")


def main():
    draw_sheet1()
    draw_sheet2()
    draw_sheet3()
    draw_sheet4()
    draw_sheet5()
    draw_cover()
    for S in ALL_SHEETS:
        S.frame(len(SHEETS))
    ok1 = check_fasteners()
    ok2 = check_overlaps()
    dxf_path = os.path.join(HERE, BASENAME + ".dxf")
    doc.saveas(dxf_path, encoding="utf-8")
    rep("")
    rep(f"DXF: {dxf_path}")
    # окна печати листов (для AutoCAD)
    with open(os.path.join(HERE, "sheets.txt"), "w", encoding="utf-8") as f:
        for S in ALL_SHEETS:
            f.write(f"{S.num} {S.x0:g} 0 {S.x0 + 420 * S.k:g} {297 * S.k:g} {S.k:g}\n")
    if "--no-render" not in sys.argv:
        rep(f"PDF: {render(dxf_path)}")
        rep(f"АЧХ: {plot_response()}")
    if "--acad" in sys.argv:
        autocad_export(dxf_path)
    fails = sum(1 for line in REPORT if line.startswith("[FAIL]"))
    rep(f"ИТОГО: ошибок {fails}")
    with open(os.path.join(HERE, "check_report.txt"), "w", encoding="utf-8-sig") as f:
        f.write("\n".join(REPORT) + "\n")


if __name__ == "__main__":
    main()
