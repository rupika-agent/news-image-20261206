#!/usr/bin/env python3
"""World news in one image - Sunday 6 December 2026.

Draws a 1024x1024 newspaper front page summing up 6 December 2026's
world news and writes it to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png).

Standard library only: no network, no external files, no Pillow.
Ships its own 5x7 bitmap font, a small pixel-canvas class (rects,
lines, circles, text, label chips) and a hand-written PNG encoder
(IHDR / IDAT / IEND chunks, zlib compression). The output is fully
deterministic: running the script twice produces a byte-identical
entry.png.

Stories (all reported on 6 December 2026):
  1. Bitcoin steadies after the quantum-scare crash
  2. Israel says Hamas military chief killed in Gaza strike
  3. Eight hostages killed in attack on Pakistan's Reko Diq mine
  4. Fort Hood gunman Nidal Hasan executed by firing squad
  5. Chuck Schumer to retire in 2028
  6. Gambia's presidential vote count narrows, no winner yet
Plus an "Also today" round-up: Riyadh tower drone strike, record
December rain in Kyushu, Bank of Japan rate-rise reports, Nvidia's
Jensen Huang grilled in Congress, Ukraine attacks, Ecuador floods.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas size
W, H = 1024, 1024
LEFT = 28
RIGHT = W - LEFT
CONTENT_W = RIGHT - LEFT

# ------------------------------------------------------------------- colours
PAPER = (250, 247, 240)
INK = (24, 24, 28)
NAVY = (16, 32, 64)
NAVY_LT = (38, 64, 110)
RED = (178, 34, 34)
GREEN = (28, 120, 60)
GREY = (112, 112, 116)
RULE = (190, 186, 176)
WHITE = (255, 255, 255)
CHIP_BG = (16, 32, 64)
GOLD = (176, 132, 32)

# ------------------------------------------------------- 5x7 bitmap font
# Each glyph is 7 rows of 5 cells; "#" is ink, "." is blank.
FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "/": ("....#", "....#", "...#.", "...#.", "..#..", ".#...", "#...."),
    "(": ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ")": ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    "%": ("#...#", "#..#.", "...#.", "..#..", ".#...", "#..#.", "#...#"),
    "$": ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "&": (".##..", "#..#.", "#..#.", ".#...", "#.#.#", "#..#.", ".##.#"),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
}


# ------------------------------------------------------------ PNG encoding
def _chunk(kind, data):
    body = kind + data
    return (struct.pack(">I", len(data)) + body +
            struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def encode_png(width, height, raw_rgb):
    """Hand-rolled PNG: signature, IHDR, one IDAT, IEND."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", ihdr)
    out += _chunk(b"IDAT", zlib.compress(raw_rgb, 9))
    out += _chunk(b"IEND", b"")
    return bytes(out)


def _scanlines(width, height, px):
    """Raw RGB scanlines, one filter-type-0 byte ahead of each row."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += px[y * stride:(y + 1) * stride]
    return bytes(raw)


# ------------------------------------------------------------------- canvas
class Canvas:
    """A plain RGB pixel buffer with tiny drawing primitives."""

    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)
        self.rect(0, 0, width, height, bg)

    def put(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def line(self, x0, y0, x1, y1, color):
        """Bresenham line."""
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.put(x0, y0, color)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        """Midpoint circle outline."""
        x = 0
        y = r
        d = 1 - r
        while x <= y:
            for sx, sy in ((x, y), (y, x), (-x, y), (-y, x),
                           (x, -y), (y, -x), (-x, -y), (-y, -x)):
                self.put(cx + sx, cy + sy, color)
            if d < 0:
                d += 2 * x + 3
            else:
                d += 2 * (x - y) + 5
                y -= 1
            x += 1

    def ellipse(self, cx, cy, rx, ry, color):
        """Outline of an axis-aligned ellipse, drawn as short chords."""
        prev = None
        for deg in range(0, 361, 3):
            a = math.radians(deg)
            pt = (round(cx + rx * math.cos(a)), round(cy + ry * math.sin(a)))
            if prev is not None:
                self.line(prev[0], prev[1], pt[0], pt[1], color)
            prev = pt

    # ------------------------------------------------------------ text
    def text_width(self, s, scale):
        if not s:
            return 0
        return (len(s) * 6 - 1) * scale

    def text(self, x, y, s, scale, color):
        """Draw text; raises if any part would leave the canvas."""
        w = self.text_width(s, scale)
        h = 7 * scale
        if x < 0 or y < 0 or x + w > self.w or y + h > self.h:
            raise ValueError(
                "text %r at (%d,%d) scale %d overflows canvas" % (s, x, y, scale))
        for i, ch in enumerate(s):
            glyph = FONT.get(ch, FONT["?"])
            ox = x + i * 6 * scale
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits[col] == "#":
                        self.rect(ox + col * scale, y + row * scale,
                                  scale, scale, color)

    def text_center(self, cx, y, s, scale, color):
        self.text(cx - self.text_width(s, scale) // 2, y, s, scale, color)

    def text_right(self, x_right, y, s, scale, color):
        self.text(x_right - self.text_width(s, scale), y, s, scale, color)

    def chip(self, x, y, s, scale, bg, fg):
        """Coloured label chip; returns its width."""
        pad = 12
        w = self.text_width(s, scale) + pad * 2
        h = 7 * scale + 10
        self.rect(x, y, w, h, bg)
        self.text(x + pad, y + 5, s, scale, fg)
        return w

    # ------------------------------------------------------------ PNG out
    def to_png_bytes(self):
        return encode_png(self.w, self.h,
                          _scanlines(self.w, self.h, self.px))

# ------------------------------------------------------------------- helpers
def wrap(text, max_chars):
    """Greedy word wrap; returns a list of lines, each <= max_chars."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            if not cur:
                cur = word
            elif len(cur) + 1 + len(word) <= max_chars:
                cur += " " + word
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def draw_story(c, x, y, width, headline, body, head_color=NAVY):
    """One column story: headline (scale 3) + body (scale 2). Returns y below."""
    for line in wrap(headline, width // 18):
        c.text(x, y, line, 3, head_color)
        y += 25
    y += 4
    for line in wrap(body, width // 12):
        c.text(x, y, line, 2, INK)
        y += 18
    return y


def draw_wireframe_globe(c, cx, cy, r, color):
    """Small wireframe globe for the masthead."""
    c.circle(cx, cy, r, color)
    c.ellipse(cx, cy, 12, r, color)
    c.ellipse(cx, cy, r, 12, color)
    c.line(cx - r, cy, cx + r, cy, color)


def draw_btc_chart(c, x, y, w, h):
    """Mini bar chart: Bitcoin daily closes 3-6 December (CoinGecko)."""
    vals = [("3 DEC", 58890), ("4 DEC", 52886),
            ("5 DEC", 45365), ("6 DEC", 43042)]
    c.text(x, y, "BTC $ - DAILY CLOSE", 2, GREY)
    base = y + 22 + h
    top = 60000.0
    bw = 44
    gap = (w - 4 * bw) // 3
    for i, (label, v) in enumerate(vals):
        bx = x + i * (bw + gap)
        bh = max(8, int(v / top * h))
        c.rect(bx, base - bh, bw, bh, RED if i < 3 else GREEN)
        c.text(bx, base + 6, label, 2, INK)
        c.text(bx, base + 24, "$%dK" % (v // 1000), 2, INK)
    return base + 42


# ------------------------------------------------------------------- content
LEAD_HEADLINE = "BITCOIN STEADIES AFTER QUANTUM SCARE CRASH"
LEAD_BODY = (
    "BITCOIN ROSE AS MUCH AS 8.3% TO $47,247 ON SUNDAY AFTER CRASHING "
    "TO $40,833 ON SATURDAY, ITS LOWEST SINCE JANUARY 2024. THE SLIDE "
    "FOLLOWED THE U.S. NATIONAL SECURITY AGENCY'S CALL TO SPEED THE "
    "MOVE TO POST-QUANTUM CRYPTOGRAPHY. ON SATURDAY OPENAI AND "
    "ANTHROPIC SAID THEY WILL MOVE THEIR SYSTEMS TO POST-QUANTUM "
    "STANDARDS BY MID-2027. BITCOIN IS STILL DOWN ABOUT 26% ON THE "
    "WEEK AND SOME 60% FROM ITS OCTOBER 2025 PEAK NEAR $126,000. "
    "U.S. SPOT BITCOIN ETFS LOST ABOUT $1.25 BILLION ON THURSDAY "
    "AND FRIDAY."
)
LEAD_CHIPS = [
    ("BTC $43,728", "SUN 06:43 UTC"),
    ("BTC WEEK", "-26.6%"),
    ("SP 500 7,297.07", "FRI -1.47%"),
]

LEFT_STORIES = [
    ("HAMAS MILITARY CHIEF KILLED IN GAZA STRIKE",
     "ISRAEL SAID AN OVERNIGHT STRIKE ON GAZA KILLED THE HEAD OF "
     "HAMAS'S ARMED WING. PRIME MINISTER BENJAMIN NETANYAHU "
     "CONFIRMED THE KILLING."),
    ("8 HOSTAGES KILLED IN ATTACK ON PAKISTAN MINE",
     "INSURGENTS ATTACKED THE REKO DIQ MINING PROJECT IN PAKISTAN "
     "AND KILLED EIGHT HOSTAGES, IN ONE OF THE DAY'S DEADLIEST "
     "ATTACKS."),
]

RIGHT_STORIES = [
    ("FORT HOOD GUNMAN EXECUTED BY FIRING SQUAD",
     "THE U.S. MILITARY EXECUTED NIDAL HASAN, THE FORMER ARMY "
     "PSYCHIATRIST WHO KILLED 13 PEOPLE AT FORT HOOD IN 2009. IT "
     "WAS THE FIRST U.S. MILITARY EXECUTION SINCE 1961."),
    ("SCHUMER TO RETIRE IN 2028",
     "SENATOR CHUCK SCHUMER, THE SENATE'S TOP DEMOCRAT, SAID HE "
     "WILL NOT SEEK ANOTHER TERM IN 2028, ENDING A CAREER IN "
     "CONGRESS OF NEARLY 50 YEARS."),
]

GAMBIA_HEADLINE = "GAMBIA VOTE COUNT NARROWS - NO WINNER YET"
GAMBIA_BODY = (
    "WITH ABOUT 90% OF RESULTS COUNTED, PRESIDENT ADAMA BARROW LED "
    "WITH 39.07% AGAINST OUSAINOU DARBOE'S 35.24%. THE OVERNIGHT "
    "LEAD OF 19 POINTS HAD SHRUNK TO UNDER FOUR."
)

ALSO_TODAY = [
    "RIYADH: DRONE HIT AL FAISALIAH TOWER, A DAY AFTER HOUTHIS NAMED IT A TARGET.",
    "JAPAN: RECORD DECEMBER RAIN FLOODED PARTS OF KYUSHU.",
    "BANK OF JAPAN: REPORTEDLY PLANS A THIRD RATE RISE THIS YEAR.",
    "NVIDIA: JENSEN HUANG GRILLED IN CONGRESS OVER CHINA CHIP RULES.",
    "UKRAINE: RUSSIAN ATTACKS KILLED 12; KANIV DAM TARGETED.",
    "ECUADOR: FLOODS KILLED 1 AND LEFT 3 MISSING AS EL NINO RAINS HIT THE COAST.",
]


# ------------------------------------------------------------------- layout
def draw_masthead(c):
    """Navy masthead band: title, date line, wireframe globe, red rule."""
    c.rect(0, 0, W, 104, NAVY)
    c.text(LEFT, 20, "WORLD NEWS", 7, WHITE)
    c.text(LEFT, 76, "SUNDAY 6 DECEMBER 2026", 2, (200, 208, 224))
    draw_wireframe_globe(c, 922, 52, 34, WHITE)
    c.rect(0, 104, W, 6, RED)


def draw_page():
    c = Canvas(W, H, PAPER)
    draw_masthead(c)

    # Lead story: Bitcoin, text left, chart right.
    y = 120
    c.chip(LEFT, y, "LEAD STORY - MARKETS", 2, CHIP_BG, WHITE)
    y += 40
    for line in wrap(LEAD_HEADLINE, CONTENT_W // 18):
        c.text(LEFT, y, line, 3, RED)
        y += 25
    y += 6
    text_w = 660
    body_y = y
    for line in wrap(LEAD_BODY, text_w // 12):
        c.text(LEFT, body_y, line, 2, INK)
        body_y += 18
    chart_bottom = draw_btc_chart(c, LEFT + text_w + 24, y, 280, 84)
    y = max(body_y, chart_bottom) + 10
    # Price chips row.
    cx = LEFT
    for label, value in LEAD_CHIPS:
        w = c.chip(cx, y, label + " " + value, 2, NAVY_LT, WHITE)
        cx += w + 12
    y += 34
    c.rect(LEFT, y, CONTENT_W, 2, RULE)
    y += 14

    # Two-column grid: two stories per column.
    col_w = (CONTENT_W - 20) // 2
    col2_x = LEFT + col_w + 20
    grid_top = y
    ly = draw_story(c, LEFT, grid_top, col_w, *LEFT_STORIES[0])
    ry = draw_story(c, col2_x, grid_top, col_w, *RIGHT_STORIES[0])
    row2_y = max(ly, ry) + 12
    c.rect(LEFT, row2_y - 8, CONTENT_W, 1, RULE)
    ly = draw_story(c, LEFT, row2_y, col_w, *LEFT_STORIES[1])
    ry = draw_story(c, col2_x, row2_y, col_w, *RIGHT_STORIES[1])
    y = max(ly, ry) + 8
    c.rect(LEFT, y, CONTENT_W, 2, RULE)
    y += 14

    # Gambia strip, full width.
    y = draw_story(c, LEFT, y, CONTENT_W, GAMBIA_HEADLINE, GAMBIA_BODY,
                   head_color=NAVY)
    y += 6
    c.rect(LEFT, y, CONTENT_W, 2, RULE)
    y += 10

    # Also today box.
    c.rect(LEFT, y, CONTENT_W, 1, RULE)
    c.text(LEFT, y + 6, "ALSO TODAY", 2, NAVY)
    ay = y + 28
    for item in ALSO_TODAY:
        for line in wrap("- " + item, CONTENT_W // 12):
            c.text(LEFT, ay, line, 2, INK)
            ay += 18
    y = ay + 8
    c.rect(LEFT, y, CONTENT_W, 1, RULE)

    # Footer.
    c.text(LEFT, H - 26,
           "SOURCES: BBC, REUTERS, NYT, BUSINESS TIMES, FINANCEFEEDS",
           2, GREY)
    c.text_right(RIGHT, H - 26, "6 DEC 2026", 2, GREY)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = draw_page().to_png_bytes()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, 0o644)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), W, H))


if __name__ == "__main__":
    main()
