#!/usr/bin/env python3
"""News-image 20261127 V5 - high-contrast broadsheet, 4-across leads.

Renders a 1024x1024 newspaper front page (37 stories, 10 regions)
to a deterministic PNG. Stdlib only. Run under python3 -P -s; the
output goes to $MAKEFUN_OUTPUT_DIR/entry.png (or ./output/entry.png).
"""
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import font_data as fd

W, H = 1024, 1024
SS = 2  # supersampling factor
W2, H2 = W * SS, H * SS
L, R = 36, 988          # content left / right
CW = R - L              # 952

PAPER = (250, 244, 230)
INK = (20, 18, 16)
RED = (178, 34, 28)
GOLD = (176, 132, 40)
NAVY = (16, 28, 52)
SEA = (14, 42, 68)
TEAL = (18, 90, 86)
GREY = (90, 86, 80)
LGREY = (210, 204, 192)
WHITE = (255, 255, 255)
CREAM = (238, 230, 214)
GREEN = (34, 120, 60)

TOP_STRIP_Y = 30
MAST_Y0, MAST_Y1 = 54, 146
STRIP_Y0, STRIP_Y1 = 146, 150
DECK_BASE = 172
KPI_Y0, KPI_Y1 = 184, 232
TIME_BASE = 252
LEAD_Y0 = 268
LEAD_SCENE_H = 104
LEAD_H = 176
CARD_Y0 = 452
CARD_ROW_H = 88
CARD_GUT = 6
BAND_Y0 = 736
MAP_X0, MAP_X1 = 36, 336
BRIEF_X0 = 348
DC_Y0 = 940
FOOT_Y0 = 984


class Canvas:
    def __init__(self):
        self.buf = bytearray(W2 * H2 * 3)
        self.fill_rect(0, 0, W, H, PAPER)

    def fill_rect(self, x0, y0, x1, y1, color):
        X0 = max(0, int(round(x0 * SS)))
        Y0 = max(0, int(round(y0 * SS)))
        X1 = min(W2, int(round(x1 * SS)))
        Y1 = min(H2, int(round(y1 * SS)))
        if X1 <= X0 or Y1 <= Y0:
            return
        row = bytes(color) * (X1 - X0)
        for y in range(Y0, Y1):
            s = (y * W2 + X0) * 3
            self.buf[s:s + (X1 - X0) * 3] = row

    def fill_poly(self, pts, color):
        p2 = [(x * SS, y * SS) for x, y in pts]
        self._fill_poly_2x(p2, color)

    def _fill_poly_2x(self, pts, color):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        ymin = max(0, int(min(ys)))
        ymax = min(H2, int(max(ys)) + 1)
        n = len(pts)
        cb = bytes(color)
        for y in range(ymin, ymax):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    t = (yc - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            if len(xs) < 2:
                continue
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[k]))
                xb = min(W2, int(xs[k + 1]) + 1)
                if xb <= xa:
                    continue
                s = (y * W2 + xa) * 3
                self.buf[s:s + (xb - xa) * 3] = cb * (xb - xa)

    def fill_polys(self, polys, color):
        """Fill several polygons together (even-odd across contours),
        so a glyph counter (e.g. the hole in O) stays open."""
        p2 = [[(x * SS, y * SS) for x, y in pts] for pts in polys]
        self._fill_polys_2x(p2, color)

    def _fill_polys_2x(self, polys, color):
        all_ys = [p[1] for poly in polys for p in poly]
        if not all_ys:
            return
        ymin = max(0, int(min(all_ys)))
        ymax = min(H2, int(max(all_ys)) + 1)
        cb = bytes(color)
        for y in range(ymin, ymax):
            yc = y + 0.5
            xs = []
            for pts in polys:
                n = len(pts)
                if n < 3:
                    continue
                for i in range(n):
                    x0, y0 = pts[i]
                    x1, y1 = pts[(i + 1) % n]
                    if (y0 <= yc < y1) or (y1 <= yc < y0):
                        t = (yc - y0) / (y1 - y0)
                        xs.append(x0 + t * (x1 - x0))
            xs.sort()
            if len(xs) < 2:
                continue
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[k]))
                xb = min(W2, int(xs[k + 1]) + 1)
                if xb <= xa:
                    continue
                s = (y * W2 + xa) * 3
                self.buf[s:s + (xb - xa) * 3] = cb * (xb - xa)

    def circle(self, cx, cy, r, color, n=28):
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.fill_poly(pts, color)

    def line(self, x0, y0, x1, y1, color, w=1.0):
        dx, dy = x1 - x0, y1 - y0
        ln = (dx * dx + dy * dy) ** 0.5
        if ln == 0:
            return
        px, py = -dy / ln * w / 2, dx / ln * w / 2
        self.fill_poly([(x0 + px, y0 + py), (x1 + px, y1 + py),
                        (x1 - px, y1 - py), (x0 - px, y0 - py)], color)

    def downsample(self):
        out = bytearray(W * H * 3)
        buf = self.buf
        for oy in range(H):
            r0 = (2 * oy) * W2 * 3
            r1 = (2 * oy + 1) * W2 * 3
            o = oy * W * 3
            for ox in range(W):
                i0 = r0 + (2 * ox) * 3
                i1 = r1 + (2 * ox) * 3
                out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) // 4
                out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) // 4
                out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) // 4
                o += 3
        return bytes(out)


def _chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return c


def write_png(path, rgb, w=W, h=H):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 6)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", comp)
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)

BOXES = []
RULES = []


def record_text(x0, y0, x1, y1, label):
    BOXES.append((x0, y0, x1, y1, label))


def record_rule(x0, y0, x1, y1, label):
    RULES.append((x0, y0, x1, y1, label))


def check_chars(text):
    for ch in text:
        if ch not in fd.GLYPHS:
            raise ValueError("char not in font: %r (U+%04X)" % (ch, ord(ch)))


def draw_text(cv, x, y, text, weight, size, color, align="l", label=""):
    """Draw text with its baseline at (x, y). align: l/c/r around x."""
    s = size / fd.CAP
    w = fd.text_width(text, weight, size)
    if align == "c":
        x0 = x - w / 2
    elif align == "r":
        x0 = x - w
    else:
        x0 = x
    pen = x0
    prev = None
    for ch in text:
        g = fd.GLYPHS.get(ch, {}).get(weight)
        if g is None:
            g = fd.GLYPHS.get(ch, {}).get("R")
        if g is None:
            raise ValueError("missing glyph: %r" % ch)
        if prev is not None:
            pen += fd.KERN.get((prev, ch, weight), 0.0) * s
        polys = [[(pen + px * s, y - py * s) for px, py in contour]
                 for contour in g["c"]]
        cv.fill_polys(polys, color)
        pen += g["adv"] * s
        prev = ch
    if any(c in text for c in "gjpqy"):
        desc = size * 0.25
    elif any(c in text for c in ",;"):
        desc = size * 0.2
    else:
        desc = 0
    record_text(x0, y - size, pen, y + desc, label or text[:24])
    return pen


def wrap_text(text, weight, size, maxw):
    """Greedy word wrap; returns a list of lines."""
    words = text.split(" ")
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if fd.text_width(trial, weight, size) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_rule(cv, x0, y0, x1, y1, color, label=""):
    cv.fill_rect(x0, y0, x1, y1, color)
    record_rule(x0, y0, x1, y1, label)


def draw_dot(cv, cx, cy, r, color):
    cv.circle(cx, cy, r, color)

# ---------------- story data (all verified in the V4 reports) ----------------

LEADS = [
    {"n": 1, "headline": "KUWAIT DRONE KILLS 2", "tag": "CONFIRMED",
     "source": "REUTERS · DPA", "region": "MIDDLE EAST",
     "why": "2 ITALIANS DEAD, IRAN DENIES ROLE", "big": "2 DEAD",
     "scene": "kuwait"},
    {"n": 2, "headline": "CHINA STOCKS SOAR +12%", "tag": "OFFICIAL",
     "source": "XINHUA · REUTERS", "region": "EAST ASIA",
     "why": "STAR 50 +12%, SHANGHAI +3%", "big": "+12%",
     "scene": "china"},
    {"n": 3, "headline": "IRAN SAYS 2 TANKERS HIT", "tag": "CLAIM",
     "source": "REUTERS · UKMTO", "region": "MIDDLE EAST",
     "why": "MINES NEAR KHASAB, 2M BARRELS", "big": "2 TANKERS",
     "scene": "iran"},
    {"n": 4, "headline": "EBOLA: 12,021 CASES", "tag": "CONFIRMED",
     "source": "GOVT", "region": "AFRICA",
     "why": "5,904 DEAD IN CONGO", "big": "12,021",
     "scene": "ebola"},
]

CARDS = [
    {"n": 5, "headline": "SAUDI REFINERY HIT", "tag": "CONFIRMED",
     "source": "REUTERS", "region": "MIDDLE EAST",
     "why": "1 DEAD, 400K BPD", "big": "1 DEAD", "pic": "saudi"},
    {"n": 6, "headline": "ECB: DE COS TO LEAD", "tag": "OFFICIAL",
     "source": "XINHUA", "region": "EUROPE",
     "why": "LAGARDE OUT 2027", "big": "DE COS", "pic": "ecb"},
    {"n": 7, "headline": "NVIDIA HALTS SERVERS", "tag": "REPORTED",
     "source": "FT", "region": "SE ASIA",
     "why": "4 SE ASIA NATIONS", "big": "4 NATIONS", "pic": "nvidia"},
    {"n": 8, "headline": "TRUMP URGES PUTIN", "tag": "REPORTED",
     "source": "KYIV IND.", "region": "EUROPE",
     "why": "7 HURT IN KYIV", "big": "PULL BACK", "pic": "trump"},
    {"n": 9, "headline": "KATZ: 1M MAY BE MOVED", "tag": "CLAIM",
     "source": "AFP", "region": "MIDDLE EAST",
     "why": "HAMAS REFUSES", "big": "1M", "pic": "katz"},
    {"n": 10, "headline": "EU DEFERS 45BN LOAN", "tag": "CONFIRMED",
     "source": "EU", "region": "EUROPE",
     "why": "24 OF 27 BACK IT", "big": "45BN", "pic": "eu"},
    {"n": 11, "headline": "NIGER: 13 KILLED", "tag": "CONFIRMED",
     "source": "DEF MIN.", "region": "AFRICA",
     "why": "20 HURT IN SANAM", "big": "13 DEAD", "pic": "niger"},
    {"n": 12, "headline": "GUKESH HOLDS DRAW", "tag": "CONFIRMED",
     "source": "MYKHEL", "region": "S ASIA",
     "why": "GAME 3, 1.5-1.5", "big": "1.5-1.5", "pic": "gukesh"},
    {"n": 13, "headline": "NZ 1 SEAT SHORT", "tag": "CONFIRMED",
     "source": "REUTERS", "region": "OCEANIA",
     "why": "65 OF 130 SEATS", "big": "65/130", "pic": "nz"},
]

BRIEFS = [
    (14, "N KOREA HALTS SOME RUSSIA AID", "EAST ASIA"), (15, "WEST BANK: 50 STRUCTURES RAZED", "MIDDLE EAST"),
    (16, "US PARTNERS REJECT TARIFF CASE", "N AMERICA"), (17, "INDIA-US TRADE DEAL NEAR DONE", "S ASIA"),
    (18, "MECCA PACT: ISLAMABAD 27-28", "S ASIA"), (19, "RUSSIA SABOTAGE EUROPE UP 16%", "EUROPE"),
    (20, "DRONE IN LATVIAN AIRSPACE", "EUROPE"), (21, "CHINA TAIWAN LANDING DRILLS", "EAST ASIA"),
    (22, "AUST SANCTIONS IRAN AGENTS", "OCEANIA"), (23, "VIETNAM BRACES 400MM RAIN", "SE ASIA"),
    (24, "UN: FAMINE RISKS RISE", "GLOBAL"), (25, "PAO: PARM CLIMATE CASH FALLING", "GLOBAL"),
    (26, "KURDS PROTEST IN IRBIL", "MIDDLE EAST"), (27, "ARGENTINA BARS MONEY PRINTING", "S AMERICA"),
    (28, "BOURNEMOUTH, MILAN WIN", "EUROPE"), (29, "DUTERTE: QUITTING RULED OUT", "SE ASIA"),
    (30, "INDIA VOTER DATA FLAW FIXED", "S ASIA"), (31, "FRANCE IN RECESSION, Q3 -0.2%", "EUROPE"),
    (32, "US STORM: 1M WITHOUT POWER", "N AMERICA"), (33, "HASINA SETS 16 DEC RETURN", "S ASIA"),
    (34, "155 DRONES FIRED AT UKRAINE", "EUROPE"), (35, "US AIR FORCE CLOUD HACKED", "N AMERICA"),
    (36, "GAZA STRIKES KILL 10, HAMAS AIDE", "MIDDLE EAST"), (37, "KARACHI: 7 DEAD, 14 MISSING", "S ASIA"),
]

KPI = [
    ("2", "DEAD IN KUWAIT"), ("+12%", "STAR 50 JUMP"),
    ("12,021", "EBOLA CASES"), ("24/27", "EU BACK LOAN"),
    ("65/130", "NZ SEATS"), ("1M", "GAZANS AT RISK"),
]

TIMELINE = [
    ("00:00", "KUWAIT DRONE"), ("00:47", "HASINA"), ("01:07", "AFP HIT"),
    ("01:41", "NZ SHORT"), ("02:14", "ZELENSKYY WARNS"), ("04:06", "NIGER ATTACK"),
    ("04:34", "STORM TOLL"),
]

LEFT_OUT = ["COP31 CLOSE 22 NOV", "SHENZHOU-24 DOCKED 25 NOV",
            "KOSPI -6.2% 25 NOV", "DHAKA PAY RISE 25 NOV",
            "EBOLA 11,000 MARK 11-15 NOV", "FAA STOP 13 NOV",
            "PARADE MOVE 25 NOV", "STORM 26 NOV", "TRUMP CARRIER TALK 26 NOV"]
NOT_YET = ["HASINA 16 DEC", "LAGARDE OUT 7 FEB 2027", "ECB DECISION DEC"]
ALL_DATED = "ALL 37 DATED FRI 27 NOV 2026"
SOURCES = "SOURCES: REUTERS · AP · AFP · DPA · XINHUA · DAILY SUMMARY OF WORLD · MYKHEL · NDTV · TUOI TRE"
LEGEND = "CONFIRMED 2+ OUTLETS · OFFICIAL ON THE RECORD · REPORTED ONE OUTLET · CLAIM ONE SIDE'S ACCOUNT"

# pins: (story num, lon, lat, jitter dx, jitter dy) in map px
PINS = [
    (1, 47.5, 29.3, 11, -7), (2, 121.5, 31.2, 0, 0), (3, 56.2, 26.2, 22, -2),
    (4, 23.0, -2.0, 0, 0), (5, 46.7, 24.7, 0, 12), (6, 8.7, 50.1, -14, 10),
    (7, 103.8, 1.4, 0, 0), (8, 30.5, 50.5, 6, -12), (9, 34.5, 31.5, -7, 1),
    (10, 4.4, 50.8, -2, -12), (11, 2.1, 13.5, 0, 7), (12, 80.3, 13.1, -10, 5),
    (13, 174.8, -41.3, -14, -6),
]

# continent outlines in (lon, lat); drawn as filled polygons (smooth coast)
CONTINENTS = [
    [(-168, 66), (-155, 59), (-140, 60), (-130, 52), (-125, 42), (-120, 34), (-111, 25), (-105, 20), (-95, 16), (-86, 13), (-79, 9), (-83, 15), (-88, 21), (-93, 18), (-97, 26), (-90, 30), (-83, 30), (-80, 33), (-75, 38), (-70, 42), (-65, 44), (-59, 47), (-64, 58), (-76, 62), (-88, 66), (-100, 68), (-120, 69), (-140, 70), (-160, 71)],
    [(-44, 60), (-32, 68), (-22, 70), (-28, 76), (-42, 78), (-56, 76), (-58, 70), (-53, 64)],
    [(-79, 9), (-72, 11), (-62, 9), (-52, 5), (-50, 0), (-44, -3), (-35, -8), (-39, -15), (-41, -23), (-48, -28), (-54, -34), (-62, -39), (-66, -45), (-70, -52), (-73, -50), (-72, -38), (-71, -20), (-77, -12), (-80, -4)],
    [(-17, 15), (-16, 25), (-10, 31), (-5, 35), (10, 37), (20, 32), (30, 31), (35, 28), (39, 21), (43, 12), (51, 11), (48, 2), (40, -8), (36, -18), (32, -26), (26, -33), (19, -35), (15, -27), (12, -18), (9, -4), (9, 4), (-8, 4), (-13, 8)],
    [(-9, 37), (-9, 43), (-2, 48), (3, 51), (8, 57), (10, 59), (18, 56), (24, 59), (30, 62), (38, 66), (48, 68), (58, 69), (68, 71), (80, 73), (95, 76), (110, 74), (125, 72), (140, 72), (155, 69), (162, 64), (158, 56), (150, 59), (142, 54), (138, 45), (130, 42), (124, 39), (120, 31), (114, 22), (108, 12), (103, 7), (99, 10), (95, 16), (91, 22), (87, 21), (82, 17), (79, 12), (76, 9), (74, 20), (69, 23), (64, 25), (58, 26), (52, 27), (49, 30), (44, 29), (39, 31), (36, 36), (30, 36), (26, 38), (22, 37), (18, 40), (12, 42), (8, 44), (3, 43), (-2, 44)],
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (1, 52)],
    [(130, 31), (132, 34), (136, 35), (139, 38), (141, 41), (143, 44), (141, 45), (139, 41), (136, 37), (132, 33)],
    [(44, -16), (47, -15), (50, -16), (49, -20), (46, -24), (44, -25), (43, -20)],
    [(167, -45), (170, -43), (173, -41), (175, -38), (178, -38), (176, -40), (174, -42), (170, -44), (167, -46)],
    [(109, 1), (113, 4), (117, 6), (119, 1), (117, -3), (113, -4), (110, -2)],
    [(131, -1), (136, -2), (141, -3), (146, -6), (150, -9), (147, -9), (142, -8), (137, -6), (132, -4)],
    [(95, 5), (98, 3), (101, 0), (104, -3), (106, -6), (103, -5), (100, -1), (97, 2)],
    [(114, -22), (114, -30), (116, -35), (120, -34), (124, -33), (129, -32), (132, -32), (136, -35), (140, -38), (144, -38), (147, -39), (150, -37), (153, -32), (153, -27), (150, -23), (146, -19), (142, -11), (136, -12), (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
]

def draw_top_strip(cv):
    text = "37 STORIES · 10 REGIONS · EVERY ONE FIRST REPORTED FRI 27 NOV 2026"
    check_chars(text)
    w = fd.text_width(text, "R", 13)
    assert w <= CW, "top strip too wide: %s" % w
    draw_text(cv, (L + R) / 2, TOP_STRIP_Y, text, "R", 13, INK,
              align="c", label="top strip")


def draw_masthead(cv):
    cv.fill_rect(L, MAST_Y0, R, MAST_Y1, INK)
    name = "THE WORLD TODAY"
    check_chars(name)
    draw_text(cv, (L + R) / 2, 116, name, "B", 40, WHITE,
              align="c", label="masthead name")
    date = "FRIDAY 27 NOVEMBER 2026"
    check_chars(date)
    draw_text(cv, (L + R) / 2, 140, date, "B", 18, WHITE,
              align="c", label="masthead date")
    cv.fill_rect(L, STRIP_Y0, R, STRIP_Y1, RED)


def draw_deck(cv):
    text = "KUWAIT DRONE KILLS TWO · CHINA STOCKS SOAR · TANKERS HIT MINES · EBOLA 12,021"
    check_chars(text)
    w = fd.text_width(text, "I", 14)
    assert w <= CW, "deck too wide: %s" % w
    draw_text(cv, (L + R) / 2, DECK_BASE, text, "I", 14, RED,
              align="c", label="deck")

def draw_kpi(cv):
    n = len(KPI)
    cw = CW / n
    colors = [INK, RED, INK, RED, INK, INK]
    for i, (num, label) in enumerate(KPI):
        cx = L + cw * (i + 0.5)
        check_chars(num)
        check_chars(label)
        draw_text(cv, cx, 214, num, "B", 34, colors[i], align="c",
                  label="kpi num")
        draw_text(cv, cx, 230, label, "R", 9, INK, align="c",
                  label="kpi label")
        if i > 0:
            x = L + cw * i
            draw_rule(cv, x, KPI_Y0 + 4, x + 1, KPI_Y1 - 4, LGREY,
                      label="kpi divider")


def draw_timeline(cv):
    n = len(TIMELINE)
    cw = CW / n
    draw_rule(cv, L, 234, R, 235, LGREY, label="timeline rule")
    for i, (t, ev) in enumerate(TIMELINE):
        cx = L + cw * (i + 0.5)
        check_chars(t)
        check_chars(ev)
        draw_text(cv, cx, 247, t, "B", 10, RED, align="c", label="time")
        draw_text(cv, cx, 259, ev, "R", 8, GREY, align="c", label="time event")

def person(cv, x, y, h, color):
    """Small standing figure, feet at (x, y), total height h."""
    cv.circle(x, y - h * 0.88, h * 0.12, color)
    cv.fill_poly([(x - h * 0.20, y), (x + h * 0.20, y),
                  (x + h * 0.11, y - h * 0.62), (x - h * 0.11, y - h * 0.62)],
                 color)


def _starburst(cv, cx, cy, r, color, n=12):
    pts = []
    for i in range(n * 2):
        a = math.pi * i / n
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    cv.fill_poly(pts, color)


def scene_kuwait(cv, x0):
    y0 = LEAD_Y0
    w, h = 229, 92
    cv.fill_rect(x0, y0, x0 + w, y0 + h, NAVY)
    for sx, sy in ((12, 12), (28, 8), (70, 14), (95, 8), (120, 12),
                   (168, 10), (185, 16), (215, 8), (222, 26)):
        draw_dot(cv, x0 + sx, y0 + sy, 1, LGREY)
    cv.circle(x0 + 200, y0 + 16, 9, CREAM)
    cv.circle(x0 + 197, y0 + 14, 8, NAVY)
    cv.fill_rect(x0, y0 + h - 18, x0 + w, y0 + h, (44, 38, 28))
    dx, dy = x0 + 45, y0 + 28
    cv.fill_rect(dx - 16, dy - 2, dx + 16, dy + 2, LGREY)
    cv.fill_rect(dx - 5, dy - 1, dx + 5, dy + 5, LGREY)
    cv.circle(dx - 20, dy - 3, 4, LGREY)
    cv.circle(dx + 20, dy - 3, 4, LGREY)
    draw_dot(cv, dx, dy + 3, 2, RED)
    dx2, dy2 = x0 + 108, y0 + 16
    cv.fill_rect(dx2 - 9, dy2 - 1, dx2 + 9, dy2 + 1, LGREY)
    cv.circle(dx2 - 12, dy2 - 2, 2, LGREY)
    cv.circle(dx2 + 12, dy2 - 2, 2, LGREY)
    _starburst(cv, x0 + 150, y0 + 45, 20, (232, 120, 30))
    _starburst(cv, x0 + 150, y0 + 45, 11, (250, 200, 80))
    person(cv, x0 + 195, y0 + h, 18, INK)
    person(cv, x0 + 212, y0 + h, 15, INK)
    cv.fill_rect(x0 + 6, y0 + h - 26, x0 + 106, y0 + h - 4, RED)
    draw_text(cv, x0 + 12, y0 + h - 9, "2 DEAD", "B", 16, WHITE,
              label="lead1 big")
    draw_text(cv, x0 + 118, y0 + h - 9, "KUWAIT", "B", 14, WHITE,
              label="lead1 big2")


def scene_china(cv, x0):
    y0 = LEAD_Y0
    w, h = 229, 92
    cv.fill_rect(x0, y0, x0 + w, y0 + h, INK)
    draw_text(cv, x0 + 10, y0 + 32, "+12%", "B", 30, WHITE, label="lead2 big")
    draw_text(cv, x0 + 12, y0 + 48, "STAR 50", "B", 9, GOLD, label="lead2 sub")
    base = y0 + 82
    heights = [18, 26, 20, 34, 44]
    cols = [GREEN, GREEN, RED, GREEN, GREEN]
    tops = []
    for i, ht in enumerate(heights):
        bx = x0 + 12 + i * 22
        cv.fill_rect(bx, base - ht, bx + 16, base, cols[i])
        tops.append((bx + 8, base - ht))
    for gy in (base - 28, base - 16, base - 4):
        draw_rule(cv, x0 + 8, gy, x0 + 122, gy + 1, (70, 70, 78),
                  label="chart grid")
    for i in range(len(tops) - 1):
        cv.line(tops[i][0], tops[i][1], tops[i + 1][0], tops[i + 1][1],
                GOLD, w=2)
    ex, ey = tops[-1]
    cv.fill_poly([(ex, ey - 2), (ex + 10, ey - 8), (ex + 10, ey + 4)], GOLD)
    for i, d in enumerate(("MO", "TU", "WE", "TH", "FR")):
        draw_text(cv, x0 + 20 + i * 22, y0 + 90, d, "R", 7, LGREY,
                  align="c", label="chart day")
    for tx, th in ((132, 14), (146, 22), (158, 11), (172, 26), (186, 18),
                   (200, 32), (212, 16)):
        cv.fill_rect(x0 + tx, y0 + h - th, x0 + tx + 9, y0 + h, (58, 58, 66))
    cv.fill_rect(x0 + 202, y0 + h - 40, x0 + 205, y0 + h, (58, 58, 66))
    draw_text(cv, x0 + 132, y0 + 16, "SHANGHAI +3%", "R", 8, LGREY,
              label="lead2 note")
    draw_text(cv, x0 + 132, y0 + 28, "CSI 300 +3%", "R", 8, LGREY,
              label="lead2 note2")
    draw_text(cv, x0 + 132, y0 + 40, "HANG SENG +2%", "R", 8, LGREY,
              label="lead2 note3")

def _tanker(cv, x0, y, w, h, hull_c, funnel_c, cont_cols):
    """Tanker with its waterline at y, hull height h, width w."""
    cv.fill_poly([(x0, y), (x0, y - h), (x0 + w - 16, y - h),
                  (x0 + w, y - h + 7), (x0 + w, y)], hull_c)
    cv.fill_rect(x0, y - h, x0 + w - 16, y - h + 3, (220, 210, 190))
    if w >= 60:
        n = len(cont_cols)
        cw = (w - 40) // n
        for i, c in enumerate(cont_cols):
            cx = x0 + 6 + i * cw
            cv.fill_rect(cx, y - h - 12, cx + cw - 4, y - h, c)
        cv.fill_rect(x0 + w - 30, y - h - 16, x0 + w - 22, y - h, funnel_c)
        cv.fill_rect(x0 + 4, y - h - 14, x0 + 6, y - h, (220, 210, 190))


def scene_iran(cv, x0):
    y0 = LEAD_Y0
    w, h = 229, 92
    cv.fill_rect(x0, y0, x0 + w, y0 + h, SEA)
    _tanker(cv, x0 + 188, y0 + 22, 40, 7, (90, 100, 110),
            (120, 120, 130), [])
    _tanker(cv, x0 + 8, y0 + 74, 100, 16, (30, 34, 44), (178, 60, 40),
            [(200, 60, 40), (40, 120, 90), (200, 160, 60)])
    _tanker(cv, x0 + 125, y0 + 76, 96, 15, (36, 40, 52), (60, 90, 140),
            [(200, 160, 60), (200, 60, 40), (40, 120, 90)])
    _starburst(cv, x0 + 112, y0 + 44, 13, (232, 120, 30))
    _starburst(cv, x0 + 112, y0 + 44, 7, (250, 200, 80))
    _starburst(cv, x0 + 208, y0 + 36, 10, (232, 120, 30))
    for wx, wy, wl in ((14, 84, 40), (120, 86, 34), (180, 82, 42),
                       (60, 89, 50), (150, 90, 30)):
        cv.fill_rect(x0 + wx, y0 + wy, x0 + wx + wl, y0 + wy + 1,
                     (140, 170, 190))
    cv.fill_rect(x0 + 6, y0 + 6, x0 + 142, y0 + 28, RED)
    draw_text(cv, x0 + 12, y0 + 23, "2 TANKERS", "B", 15, WHITE,
              label="lead3 big")


def scene_ebola(cv, x0):
    y0 = LEAD_Y0
    w, h = 229, 92
    cv.fill_rect(x0, y0, x0 + w, y0 + h, (30, 30, 48))
    cv.fill_rect(x0, y0 + h - 14, x0 + w, y0 + h, (52, 52, 66))
    vx, vy, vr = x0 + 55, y0 + 48, 26
    cv.circle(vx, vy, vr, (178, 60, 50))
    for i in range(10):
        a = 2 * math.pi * i / 10 + 0.3
        x1 = vx + vr * math.cos(a)
        y1 = vy + vr * math.sin(a)
        x2 = vx + (vr + 9) * math.cos(a)
        y2 = vy + (vr + 9) * math.sin(a)
        cv.line(x1, y1, x2, y2, (200, 90, 70), w=2)
        cv.circle(x2, y2, 3, (220, 120, 90))
    cv.circle(x0 + 110, y0 + 70, 10, (90, 130, 140))
    cv.circle(x0 + 125, y0 + 22, 7, (120, 140, 150))
    draw_text(cv, x0 + 135, y0 + 32, "12,021", "B", 20, WHITE,
              label="lead4 big")
    draw_text(cv, x0 + 135, y0 + 46, "CASES", "B", 9, GOLD, label="lead4 sub")
    base = y0 + 86
    for i, ht in enumerate((10, 16, 24, 32)):
        bx = x0 + 155 + i * 17
        cv.fill_rect(bx, base - ht, bx + 12, base, GREEN)
    person(cv, x0 + 100, y0 + h, 16, INK)
    person(cv, x0 + 120, y0 + h, 13, INK)

SCENES = {"kuwait": scene_kuwait, "china": scene_china, "iran": scene_iran,
          "ebola": scene_ebola}
LEAD_W = 229
LEAD_GUT = 12


def draw_lead_text(cv, lead, x0):
    tag_base = 374
    num_text = "%02d" % lead["n"]
    rest = " · %s · %s" % (lead["tag"], lead["source"])
    check_chars(num_text + rest)
    x = draw_text(cv, x0, tag_base, num_text, "B", 8, RED,
                  label="lead tag num")
    draw_text(cv, x, tag_base, rest, "R", 8, GREY, label="lead tag")
    lines = wrap_text(lead["headline"], "B", 19, LEAD_W)
    assert len(lines) <= 2, "headline too long: %s" % lead["headline"]
    for j, ln in enumerate(lines):
        check_chars(ln)
        assert fd.text_width(ln, "B", 19) <= LEAD_W, "headline line wide"
        draw_text(cv, x0, 398 + j * 27, ln, "B", 19, INK,
                  label="lead headline")
    check_chars(lead["why"])
    assert fd.text_width(lead["why"], "R", 8) <= LEAD_W, "why too wide"
    draw_text(cv, x0, 444, lead["why"], "R", 8, GREY, label="lead why")


def draw_leads(cv):
    for i, lead in enumerate(LEADS):
        x0 = L + i * (LEAD_W + LEAD_GUT)
        SCENES[lead["scene"]](cv, x0)
        draw_lead_text(cv, lead, x0)

def draw_card_pic(cv, card, x0, y0):
    n = card["n"]
    w, h = 309, 38
    if n == 5:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, INK)
        for tx in (12, 44, 76):
            cv.fill_rect(x0 + tx, y0 + 20, x0 + tx + 26, y0 + h, (90, 95, 105))
            cv.fill_rect(x0 + tx, y0 + 20, x0 + tx + 26, y0 + 23, (120, 125, 135))
        cv.fill_rect(x0 + 120, y0 + 6, x0 + 124, y0 + h, (140, 145, 155))
        cv.circle(x0 + 122, y0 + 5, 4, (232, 120, 30))
        _starburst(cv, x0 + 122, y0 + 5, 9, (250, 200, 80))
        cv.fill_rect(x0 + 160, y0 + 12, x0 + w, y0 + h, (60, 64, 72))
        draw_text(cv, x0 + 168, y0 + 28, "REFINERY HIT", "B", 12,
                  (220, 225, 230), label="card5 pic")
    elif n == 6:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (30, 70, 140))
        cv.fill_poly([(x0 + 20, y0 + 8), (x0 + 60, y0 + 8),
                      (x0 + 40, y0 + 20)], WHITE)
        for cx in (24, 38, 52):
            cv.fill_rect(x0 + cx, y0 + 22, x0 + cx + 4, y0 + 34, WHITE)
        cv.fill_rect(x0 + 18, y0 + 34, x0 + 62, y0 + 37, WHITE)
        cv.circle(x0 + 250, y0 + 19, 12, GOLD)
        draw_text(cv, x0 + 244, y0 + 24, "E", "B", 14, (30, 70, 140),
                  label="card6 pic")
    elif n == 7:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, INK)
        cv.fill_rect(x0 + 14, y0 + 6, x0 + 120, y0 + 32, (40, 44, 52))
        for ry in (10, 18, 26):
            for rx in (22, 42, 62, 82, 102):
                cv.circle(x0 + rx, y0 + ry, 2, (90, 220, 120))
        cv.line(x0 + 150, y0 + 8, x0 + 175, y0 + 30, RED, w=5)
        cv.line(x0 + 175, y0 + 8, x0 + 150, y0 + 30, RED, w=5)
        draw_text(cv, x0 + 190, y0 + 26, "HALTED", "B", 14, WHITE,
                  label="card7 pic")
    elif n == 8:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (200, 120, 60))
        for bx, bh in ((10, 22), (36, 30), (64, 18), (92, 26), (122, 14)):
            cv.fill_rect(x0 + bx, y0 + h - bh, x0 + bx + 22, y0 + h, INK)
        _starburst(cv, x0 + 50, y0 + 12, 10, (250, 220, 120))
        cv.circle(x0 + 150, y0 + 10, 6, (120, 120, 125))
        cv.circle(x0 + 160, y0 + 7, 5, (140, 140, 145))
        draw_text(cv, x0 + 190, y0 + 26, "KYIV", "B", 14, WHITE,
                  label="card8 pic")
    elif n == 9:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (235, 220, 190))
        for px in (20, 44, 68, 92, 116):
            person(cv, x0 + px, y0 + h, 18, INK)
        cv.fill_poly([(x0 + 160, y0 + 12), (x0 + 160, y0 + 20),
                      (x0 + 200, y0 + 20), (x0 + 200, y0 + 12),
                      (x0 + 215, y0 + 16)], RED)
        cv.fill_poly([(x0 + 200, y0 + 8), (x0 + 215, y0 + 16),
                      (x0 + 200, y0 + 24)], RED)
        draw_text(cv, x0 + 235, y0 + 22, "1M", "B", 14, RED, label="card9 pic")
    elif n == 10:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (30, 70, 140))
        for i in range(12):
            a = 2 * math.pi * i / 12
            sx = x0 + 45 + 12 * math.cos(a)
            sy = y0 + 19 + 12 * math.sin(a)
            cv.fill_poly([(sx, sy - 3), (sx + 3, sy), (sx, sy + 3),
                          (sx - 3, sy)], GOLD)
        draw_text(cv, x0 + 120, y0 + 26, "45BN", "B", 16, WHITE,
                  label="card10 pic")
        for cx in (230, 252, 274):
            cv.circle(x0 + cx, y0 + 19, 9, GOLD)
            cv.circle(x0 + cx, y0 + 19, 5, (240, 200, 100))
    elif n == 11:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (235, 220, 190))
        cv.circle(x0 + 280, y0 + 10, 6, GOLD)
        for hx in (20, 70):
            cv.fill_poly([(x0 + hx, y0 + 18), (x0 + hx + 22, y0 + 18),
                          (x0 + hx + 11, y0 + 8)], (140, 90, 50))
            cv.fill_rect(x0 + hx, y0 + 18, x0 + hx + 22, y0 + 34,
                         (190, 150, 100))
        _starburst(cv, x0 + 92, y0 + 12, 8, (232, 120, 30))
        draw_text(cv, x0 + 170, y0 + 26, "SANAM", "B", 13, INK,
                  label="card11 pic")
    elif n == 12:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (245, 245, 245))
        for r in range(2):
            for c in range(8):
                col = INK if (r + c) % 2 == 0 else (220, 220, 220)
                cv.fill_rect(x0 + 12 + c * 12, y0 + 7 + r * 12,
                             x0 + 24 + c * 12, y0 + 19 + r * 12, col)
        cv.fill_poly([(x0 + 130, y0 + 32), (x0 + 146, y0 + 32),
                      (x0 + 142, y0 + 18), (x0 + 134, y0 + 18)], INK)
        cv.circle(x0 + 138, y0 + 14, 5, INK)
        cv.fill_rect(x0 + 137, y0 + 4, x0 + 139, y0 + 10, INK)
        cv.fill_rect(x0 + 134, y0 + 6, x0 + 142, y0 + 8, INK)
        cv.fill_poly([(x0 + 168, y0 + 32), (x0 + 182, y0 + 32),
                      (x0 + 179, y0 + 22), (x0 + 171, y0 + 22)], (120, 120, 120))
        cv.circle(x0 + 175, y0 + 18, 4, (120, 120, 120))
        draw_text(cv, x0 + 215, y0 + 26, "DRAW", "B", 14, INK,
                  label="card12 pic")
    elif n == 13:
        cv.fill_rect(x0, y0, x0 + w, y0 + h, (200, 220, 235))
        cv.fill_poly([(x0 + 30, y0 + 8), (x0 + 42, y0 + 12),
                      (x0 + 38, y0 + 24), (x0 + 28, y0 + 20)], (60, 120, 70))
        cv.fill_poly([(x0 + 52, y0 + 18), (x0 + 66, y0 + 22),
                      (x0 + 62, y0 + 34), (x0 + 48, y0 + 30)], (60, 120, 70))
        cv.fill_rect(x0 + 180, y0 + 18, x0 + 220, y0 + 34, (120, 120, 130))
        cv.circle(x0 + 200, y0 + 18, 10, (120, 120, 130))
        draw_text(cv, x0 + 240, y0 + 26, "65/130", "B", 12, INK,
                  label="card13 pic")

CARD_W = 309
CARD_GUT = 12
CARD_H = 88
CARD_ROW_GUT = 6
CARD_Y0 = 452


def draw_card_text(cv, card, x0, y0):
    tag_base = y0 + 50
    num_text = "%02d" % card["n"]
    rest = " · %s · %s" % (card["tag"], card["source"])
    check_chars(num_text + rest)
    x = draw_text(cv, x0, tag_base, num_text, "B", 8, RED,
                  label="card tag num")
    draw_text(cv, x, tag_base, rest, "R", 8, GREY, label="card tag")
    check_chars(card["headline"])
    assert fd.text_width(card["headline"], "B", 15) <= CARD_W
    draw_text(cv, x0, y0 + 70, card["headline"], "B", 15, INK,
              label="card headline")
    check_chars(card["why"])
    assert fd.text_width(card["why"], "R", 9) <= CARD_W
    draw_text(cv, x0, y0 + 84, card["why"], "R", 9, GREY, label="card why")


def draw_cards(cv):
    for i, card in enumerate(CARDS):
        row, col = divmod(i, 3)
        x0 = L + col * (CARD_W + CARD_GUT)
        y0 = CARD_Y0 + row * (CARD_H + CARD_ROW_GUT)
        draw_card_pic(cv, card, x0, y0)
        draw_card_text(cv, card, x0, y0)

REGIONS = {
    "EUROPE": (30, 70, 140), "MIDDLE EAST": (178, 60, 40),
    "EAST ASIA": (200, 120, 30), "S ASIA": (40, 120, 90),
    "SE ASIA": (90, 130, 140), "N AMERICA": (120, 90, 160),
    "S AMERICA": (200, 160, 60), "AFRICA": (140, 90, 50),
    "OCEANIA": (60, 140, 180), "GLOBAL": (100, 100, 100),
}
MAP_Y0, MAP_Y1 = 764, 889
REGION_COUNTS = [("EUROPE", 8), ("MIDDLE EAST", 7), ("S ASIA", 6),
                 ("EAST ASIA", 3), ("SE ASIA", 3), ("N AMERICA", 3),
                 ("AFRICA", 2), ("OCEANIA", 2), ("GLOBAL", 2),
                 ("S AMERICA", 1)]


def proj(lon, lat):
    x = MAP_X0 + (lon + 180.0) * (MAP_X1 - MAP_X0) / 360.0
    y = MAP_Y0 + (90.0 - lat) * (MAP_Y1 - MAP_Y0) / 150.0
    return x, y


def draw_map(cv):
    cv.fill_rect(MAP_X0, MAP_Y0, MAP_X1, MAP_Y1, (238, 242, 245))
    for poly in CONTINENTS:
        pts = [proj(lon, lat) for lon, lat in poly]
        cv.fill_poly(pts, (195, 205, 195))
    by_n = {}
    for s in LEADS + CARDS:
        by_n[s["n"]] = s
    for n, lon, lat, dx, dy in PINS:
        px, py = proj(lon, lat)
        if dx or dy:
            cv.line(px, py, px + dx, py + dy, INK, w=1)
            cv.circle(px, py, 2, INK)
        cx, cy = px + dx, py + dy
        cv.circle(cx, cy, 8, REGIONS[by_n[n]["region"]])
        draw_text(cv, cx, cy + 3, str(n), "B", 8, WHITE, align="c",
                  label="pin num")
    for i, (name, cnt) in enumerate(REGION_COUNTS):
        col, row = divmod(i, 5)
        x = MAP_X0 + col * 150
        base = 900 + row * 9
        cv.circle(x + 3, base - 3, 3, REGIONS[name])
        draw_text(cv, x + 9, base, "%s %d" % (name, cnt), "R", 7, INK,
                  label="region count")

def draw_band_header(cv):
    draw_text(cv, L, 748, "IN BRIEF", "B", 11, INK, label="band header")
    draw_rule(cv, 118, 744, R, 745, (180, 180, 180),
              label="band header rule")


def draw_briefs(cv):
    for i, (n, headline, region) in enumerate(BRIEFS):
        col, row = divmod(i, 12)
        x0 = BRIEF_X0 + col * 326
        base = 766 + row * 15
        check_chars(headline)
        cv.circle(x0 + 3, base - 3, 3, REGIONS[region])
        x = draw_text(cv, x0 + 10, base, "%02d" % n, "B", 9, RED,
                      label="brief num")
        draw_text(cv, x + 4, base, headline, "R", 9, INK, label="brief")


def draw_datecheck(cv):
    cv.fill_rect(L, 940, L + 4, 990, RED)
    x = draw_text(cv, L + 12, 950, "DATE CHECK", "B", 10, RED,
                  label="datecheck head")
    draw_text(cv, x + 6, 950, "STORIES LEFT OUT BECAUSE THEY ARE NOT 27 NOV:",
              "R", 10, INK, label="datecheck head2")
    left1 = " · ".join(LEFT_OUT[:5])
    left2 = " · ".join(LEFT_OUT[5:])
    check_chars(left1 + left2)
    assert fd.text_width(left1, "R", 8) <= R - (L + 12)
    assert fd.text_width(left2, "R", 8) <= R - (L + 12)
    draw_text(cv, L + 12, 962, left1, "R", 8, GREY, label="datecheck left1")
    draw_text(cv, L + 12, 974, left2, "R", 8, GREY, label="datecheck left2")
    x = draw_text(cv, L + 12, 986, "NOT YET:", "B", 8, INK,
                  label="datecheck notyet")
    draw_text(cv, x + 4, 986, " · ".join(NOT_YET), "R", 8, GREY,
              label="datecheck notyet2")


def draw_footer(cv):
    draw_text(cv, L, 998,
              "SOURCES: REUTERS · AP · AFP · DPA · XINHUA · "
              "DAILY SUMMARY OF WORLD · MYKHEL · NDTV · TUOI TRE",
              "R", 8, GREY, label="footer sources")
    draw_text(cv, L, 1010,
              "CONFIRMED 2+ OUTLETS · OFFICIAL ON THE RECORD · "
              "REPORTED ONE OUTLET · CLAIM ONE SIDE'S ACCOUNT",
              "R", 8, GREY, label="footer legend")

def check_layout():
    violations = []
    for i in range(len(BOXES)):
        for j in range(i + 1, len(BOXES)):
            a, b = BOXES[i], BOXES[j]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                violations.append("text overlap: %s vs %s" % (a[4], b[4]))
    for r in RULES:
        for t in BOXES:
            if r[0] < t[2] and t[0] < r[2] and r[1] < t[3] and t[1] < r[3]:
                violations.append("rule through text: %s vs %s"
                                  % (r[4], t[4]))
    for t in BOXES:
        if t[0] < 0 or t[2] > W or t[1] < 0 or t[3] > H:
            violations.append("text off page: %s" % t[4])
    return violations


def check_fit():
    total = len(LEADS) + len(CARDS) + len(BRIEFS)
    assert total == 37, "story count %d" % total
    counts = {}
    for s in LEADS + CARDS:
        counts[s["region"]] = counts.get(s["region"], 0) + 1
    for n, h, reg in BRIEFS:
        counts[reg] = counts.get(reg, 0) + 1
    assert sum(counts.values()) == 37
    assert len(counts) == 10, "regions %d" % len(counts)
    assert counts["EUROPE"] * 100 <= 40 * 37, "europe share"
    for n, lon, lat, dx, dy in PINS:
        px, py = proj(lon, lat)
        assert MAP_X0 <= px + dx <= MAP_X1
        assert MAP_Y0 <= py + dy <= MAP_Y1


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    check_fit()
    draw_top_strip(cv)
    draw_masthead(cv)
    draw_deck(cv)
    draw_kpi(cv)
    draw_timeline(cv)
    draw_leads(cv)
    draw_cards(cv)
    draw_band_header(cv)
    draw_map(cv)
    draw_briefs(cv)
    draw_datecheck(cv)
    draw_footer(cv)
    violations = check_layout()
    if violations:
        for v in violations[:20]:
            print("VIOLATION:", v)
        raise SystemExit("layout violations: %d" % len(violations))
    rgb = cv.downsample()
    path = os.path.join(out_dir, "entry.png")
    write_png(path, rgb)
    size = os.path.getsize(path)
    assert size < 1048576, "png too big: %d" % size
    print("wrote %s %d bytes" % (path, size))


if __name__ == "__main__":
    main()
