#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Standard library only. Draws a 1024x1024 PNG programmatically (a tiny
supersampling rasterizer + PNG encoder) and writes it to entry.png in
the output directory (MAKEFUN_OUTPUT_DIR, default /output).

A cheerful corgi in a tiny spacesuit floats beside a round window over
Earth, chopsticks lifting ramen whose longest strand loops through
zero gravity straight into its open, slurping mouth.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersample, downsampled on save for smooth edges

FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "'": ["..#..", "..#..", ".#...", ".....", ".....", ".....", "....."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    " ": ["....."] * 7,
}


class Canvas:
    def __init__(self):
        self.w = self.h = W * SS
        self.px = bytearray(self.w * self.h * 3)

    def _rect_px(self, x0, y0, x1, y1, c):
        x0, x1 = max(0, int(x0)), min(self.w, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def rect(self, x0, y0, x1, y1, c):
        self._rect_px(x0 * SS, y0 * SS, x1 * SS, y1 * SS, c)

    def gradient(self, y0, y1, c0, c1, x0=0, x1=W):
        steps = max(1, int(y1 - y0))
        for i in range(steps):
            t = i / steps
            c = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
            self.rect(x0, y0 + i, x1, y0 + i + 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            y = yy / SS
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._rect_px((cx - dx) * SS, yy, (cx + dx) * SS, yy + 1, c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def blend_rect(self, x0, y0, x1, y1, c, a):
        for yy in range(max(0, int(y0 * SS)), min(self.h, int(y1 * SS))):
            base = yy * self.w * 3
            for xx in range(max(0, int(x0 * SS)), min(self.w, int(x1 * SS))):
                i = base + xx * 3
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - a) + c[k] * a)

    def blend_ellipse(self, cx, cy, rx, ry, c, a):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            if not (0 <= yy < self.h):
                continue
            y = yy / SS
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            x_lo = max(0, int((cx - dx) * SS))
            x_hi = min(self.w, int((cx + dx) * SS))
            base = yy * self.w * 3
            for xx in range(x_lo, x_hi):
                i = base + xx * 3
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - a) + c[k] * a)

    def rrect(self, x0, y0, x1, y1, r, c):
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._rect_px(xs[i] * SS, yy, xs[i + 1] * SS, yy + 1, c)

    def line(self, x0, y0, x1, y1, w, c):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * 2))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, w / 2, c)

    def curve(self, p0, p1, p2, w, c):
        steps = 90
        prev = None
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            if prev:
                self.line(prev[0], prev[1], x, y, w, c)
            prev = (x, y)

    def ring(self, cx, cy, r, w, c, a0=0, a1=360):
        steps = max(24, int(abs(a1 - a0) * 2))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.ellipse(cx + r * math.cos(a), cy + r * math.sin(a), w / 2, w / 2, c)

    def ellipse_ring(self, cx, cy, rx, ry, w, c, a0=0, a1=360):
        steps = max(24, int(abs(a1 - a0) * 2))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, w / 2, c)

    def sparkle(self, cx, cy, r, c):
        self.poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
                   (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
                   (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
                   (cx - r * 0.22, cy - r * 0.22)], c)

    def text(self, cx, cy, s, size, c):
        s = s.upper()
        width = len(s) * 6 * size - size
        x = cx - width / 2
        y = cy - 7 * size / 2
        for ch in s:
            glyph = FONT.get(ch, FONT[" "])
            for row_i, row in enumerate(glyph):
                for col_i, bit in enumerate(row):
                    if bit == "#":
                        self.rrect(x + col_i * size, y + row_i * size,
                                   x + (col_i + 1) * size, y + (row_i + 1) * size,
                                   size * 0.32, c)
            x += 6 * size

    def text_width(self, s, size):
        return len(s) * 6 * size - size

    def save(self, path):
        # box-downsample SS x SS, then encode a PNG with stdlib only
        out = bytearray(W * H * 3)
        sw = self.w
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * sw + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]; g += self.px[i + 1]; b += self.px[i + 2]
                n = SS * SS
                o = (y * W + x) * 3
                out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
        raw = bytearray()
        stride = W * 3
        for y in range(H):
            raw.append(0)
            raw += out[y * stride:(y + 1) * stride]

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body +
                    struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
               chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


def output_path(name):
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    return os.path.join(out, name)


# ------------------------------------------------------------------ scene
INK = (38, 34, 58)
CREAM = (255, 244, 214)
ORANGE = (232, 145, 62)
ORANGE_D = (196, 108, 40)
WHITE = (250, 250, 246)
SUIT_SH = (203, 214, 228)
RED = (224, 62, 62)
YELLOW = (255, 205, 84)
NOODLE = (255, 214, 120)
NOODLE_D = (214, 150, 52)



def clipped_blob(c, cx, cy, rx, ry, col, wx, wy, wr):
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        dy = yy - wy
        if abs(dy) >= wr:
            continue
        half = math.sqrt(wr * wr - dy * dy)
        x0, x1 = max(cx - dx, wx - half), min(cx + dx, wx + half)
        if x1 > x0:
            c.rect(x0, yy, x1, yy + 1, col)

def draw():
    c = Canvas()
    # cabin wall
    c.gradient(0, 1024, (24, 38, 84), (16, 74, 96))
    for x in (128, 896):
        c.rect(x, 0, x + 4, 1024, (255, 255, 255))
        c.blend_rect(x, 0, x + 4, 1024, (10, 20, 50), 0.55)
    c.rect(0, 884, 1024, 888, (120, 200, 220))
    c.blend_rect(0, 888, 1024, 1024, (8, 24, 54), 0.45)
    # wall rivets + a blinking panel light strip
    for x in range(48, 1024, 96):
        c.circle(x, 940, 7, (140, 205, 225))
        c.circle(x - 2, 938, 2.5, (235, 250, 255))
    for i, col in enumerate([(255, 110, 110), (255, 205, 84), (120, 230, 170)]):
        c.circle(70 + i * 44, 812, 13, col)
        c.circle(66 + i * 44, 808, 4, (255, 255, 255))

    # ---- round window over Earth (upper right)
    wx, wy, wr = 728, 302, 252
    c.circle(wx, wy, wr + 26, (90, 110, 140))
    c.circle(wx, wy, wr + 14, (196, 214, 232))
    c.circle(wx, wy, wr, (8, 14, 44))
    # stars inside window
    stars = [(560, 150), (640, 105), (760, 120), (880, 180), (540, 300),
             (600, 230), (905, 320), (680, 180), (830, 90), (575, 420)]
    for i, (sx, sy) in enumerate(stars):
        if math.hypot(sx - wx, sy - wy) < wr - 18:
            c.sparkle(sx, sy, 9 if i % 3 else 14, (255, 240, 190))
    # Earth filling the lower window
    ex, ey, er = 790, 520, 235
    # clip by drawing Earth, then re-mask outside the window with wall colour
    # (done below by repainting the ring + corners is messy, so draw Earth
    #  as chords clipped to the window circle instead)
    for yy in range(int(wy - wr), int(wy + wr)):
        dy = yy - wy
        half_w = math.sqrt(max(0, wr * wr - dy * dy))
        dy_e = yy - ey
        if abs(dy_e) >= er:
            continue
        half_e = math.sqrt(er * er - dy_e * dy_e)
        x0 = max(wx - half_w, ex - half_e)
        x1 = min(wx + half_w, ex + half_e)
        if x1 > x0:
            t = (yy - (ey - er)) / (2 * er)
            col = (int(52 + 30 * t), int(140 + 40 * t), int(225 - 40 * t))
            c.rect(x0, yy, x1, yy + 1, col)
    # continents + clouds (kept inside window by placement)
    for (gx, gy, grx, gry) in [(690, 430, 78, 44), (830, 480, 92, 52),
                                (740, 530, 60, 34), (905, 420, 44, 30)]:
        clipped_blob(c, gx, gy, grx, gry, (86, 196, 120), wx, wy, wr)
        clipped_blob(c, gx - grx * 0.3, gy - gry * 0.3, grx * 0.55, gry * 0.55, (120, 218, 140), wx, wy, wr)
    for (gx, gy, grx) in [(660, 380, 70), (820, 400, 86), (730, 490, 64), (880, 520, 58)]:
        clipped_blob(c, gx, gy, grx, 17, (245, 250, 255), wx, wy, wr)
        clipped_blob(c, gx + 26, gy - 13, grx * 0.55, 15, (245, 250, 255), wx, wy, wr)
    c.ring(wx, wy, wr + 7, 12, (150, 175, 200))
    for a in range(0, 360, 30):
        c.circle(wx + (wr + 20) * math.cos(math.radians(a)),
                 wy + (wr + 20) * math.sin(math.radians(a)), 8, (110, 135, 165))
    c.ring(wx, wy, wr - 26, 10, (190, 230, 255), 150, 215)  # glass shine

    # ---- sign plaque, top left
    c.rrect(52, 52, 452, 168, 26, INK)
    c.rrect(62, 62, 442, 158, 20, (255, 183, 71))
    c.text(252, 100, "ZERO-G RAMEN", 4.7, (92, 44, 18))
    c.text(252, 140, "SLURP RESPONSIBLY", 3.1, (140, 74, 26))

    # floating props: spoon, seasoning packet, broth droplets
    c.line(120, 300, 168, 380, 13, (190, 205, 220))
    c.ellipse(112, 282, 30, 40, (215, 228, 240))
    c.ellipse(112, 282, 19, 28, (160, 180, 200))
    c.rrect(96, 610, 196, 712, 14, RED)
    c.rrect(96, 610, 196, 646, 14, (255, 240, 210))
    c.text(146, 688, "YUM", 5, (255, 240, 210))
    for (dx, dy, dr) in [(250, 250, 13), (300, 700, 11), (880, 760, 14),
                         (920, 660, 9), (180, 790, 10)]:
        c.circle(dx, dy, dr, (255, 190, 90))
        c.circle(dx - dr * 0.35, dy - dr * 0.35, dr * 0.32, (255, 240, 200))

    # ---- corgi astronaut (centre-left, floating, tilted by pose)
    hx, hy = 402, 402          # head centre
    # tail nub + kicking short legs (behind body)
    c.ellipse(238, 742, 52, 44, ORANGE)
    c.ellipse(226, 730, 30, 26, CREAM)
    c.line(330, 800, 268, 898, 74, WHITE)          # left leg
    c.line(330, 800, 268, 898, 78, INK) if False else None
    c.ellipse(262, 906, 52, 34, RED)               # boot
    c.ellipse(262, 894, 52, 16, (255, 140, 130))
    c.line(492, 806, 574, 884, 74, WHITE)          # right leg
    c.ellipse(586, 892, 52, 34, RED)
    c.ellipse(586, 880, 52, 16, (255, 140, 130))
    # waving left arm
    c.line(272, 620, 168, 520, 66, WHITE)
    c.circle(158, 508, 42, ORANGE)                 # paw
    for a in (-50, -15, 20):
        c.circle(158 + 40 * math.cos(math.radians(a - 90)),
                 508 + 40 * math.sin(math.radians(a - 90)), 15, ORANGE)
    c.circle(158, 508, 17, (255, 190, 170))
    # suit body
    c.ellipse(408, 676, 198, 212, INK)
    c.ellipse(408, 668, 188, 202, WHITE)
    c.ellipse(408, 716, 128, 140, (238, 244, 250))  # belly
    c.blend_ellipse(500, 700, 92, 170, SUIT_SH, 0.35)
    # chest control panel
    c.rrect(330, 596, 486, 700, 20, (44, 66, 104))
    c.rrect(344, 610, 472, 648, 10, (120, 225, 255))
    c.text(408, 629, "YUM-1", 4.2, (20, 60, 90))
    for i, col in enumerate([RED, YELLOW, (90, 220, 150), (120, 180, 255)]):
        c.circle(362 + i * 32, 674, 11, col)
    # mission patch + belt
    c.circle(516, 600, 34, (255, 183, 71))
    c.circle(516, 600, 26, (52, 110, 190))
    c.sparkle(516, 596, 15, (255, 240, 190))
    c.rect(268, 762, 548, 796, (44, 66, 104))
    c.rrect(378, 762, 438, 796, 8, YELLOW)
    # right arm reaching to the chopsticks
    c.line(540, 640, 648, 604, 66, WHITE)
    c.circle(660, 600, 40, ORANGE)

    # ears (inside helmet)
    for sgn in (-1, 1):
        exx = hx + sgn * 108
        c.poly([(exx - 52, hy - 88), (exx + sgn * 18, hy - 216), (exx + 58, hy - 76)], INK)
        c.poly([(exx - 42, hy - 92), (exx + sgn * 14, hy - 196), (exx + 46, hy - 84)], ORANGE)
        c.poly([(exx - 20, hy - 100), (exx + sgn * 10, hy - 164), (exx + 26, hy - 96)],
               (255, 190, 170))
    # head
    c.ellipse(hx, hy, 158, 140, INK)
    c.ellipse(hx, hy, 148, 130, ORANGE)
    c.ellipse(hx, hy - 78, 96, 58, (244, 170, 92))       # forehead light
    c.ellipse(hx + 6, hy + 62, 104, 76, CREAM)           # muzzle mask
    c.ellipse(hx - 96, hy + 44, 34, 22, (255, 170, 150))  # blush
    c.ellipse(hx + 108, hy + 40, 34, 22, (255, 170, 150))
    # eyes: wide, glancing right at the noodles
    for sgn in (-1, 1):
        exx = hx + sgn * 62
        c.ellipse(exx, hy - 26, 30, 36, WHITE)
        c.ellipse(exx + 11, hy - 30, 17, 22, INK)
        c.circle(exx + 17, hy - 40, 6, WHITE)
        c.curve((exx - 30, hy - 66), (exx, hy - 84), (exx + 30, hy - 68), 9, ORANGE_D)
    # nose + open slurping mouth + tongue
    c.ellipse(hx + 8, hy + 34, 30, 21, INK)
    c.ellipse(hx - 2, hy + 27, 10, 6, (140, 140, 160))
    c.ellipse(hx + 26, hy + 92, 46, 34, (120, 44, 52))   # open mouth
    c.ellipse(hx + 30, hy + 106, 32, 18, (255, 130, 150))  # tongue
    c.curve((hx - 58, hy + 62), (hx - 20, hy + 88), (hx - 6, hy + 84), 8, INK)
    # helmet bubble over the head
    c.ring(hx, hy - 18, 196, 15, (205, 232, 248))
    c.ring(hx, hy - 18, 196, 6, (140, 190, 220), 20, 200)
    c.ring(hx, hy - 18, 172, 13, (255, 255, 255), 185, 245)
    c.rrect(hx - 96, hy + 158, 96 + hx, hy + 196, 18, (150, 175, 200))  # collar
    c.rrect(hx - 96, hy + 158, 96 + hx, hy + 176, 9, (205, 225, 240))

    # ---- floating ramen cup (right), noodles escaping upward
    cx, cy = 756, 716
    c.poly([(cx - 118, cy - 66), (cx + 118, cy - 66), (cx + 86, cy + 118),
            (cx - 86, cy + 118)], INK)
    c.poly([(cx - 108, cy - 60), (cx + 108, cy - 60), (cx + 78, cy + 108),
            (cx - 78, cy + 108)], (255, 248, 232))
    c.poly([(cx - 100, cy + 6), (cx + 100, cy + 6), (cx + 88, cy + 66),
            (cx - 88, cy + 66)], RED)
    c.text(cx, cy + 36, "RAMEN", 5.4, (255, 240, 210))
    c.ellipse(cx, cy - 62, 118, 34, INK)
    c.ellipse(cx, cy - 64, 108, 28, (244, 166, 66))      # broth
    for i in range(7):                                    # noodle mound
        a = i * 0.9
        c.ellipse_ring(cx + 62 * math.cos(a), cy - 70 + 12 * math.sin(a),
                       30, 13, 9, NOODLE)
    # toppings: egg half + narutomaki + spring onion
    c.ellipse(cx - 58, cy - 78, 34, 24, WHITE)
    c.circle(cx - 58, cy - 80, 15, (255, 170, 40))
    c.circle(cx + 66, cy - 84, 24, WHITE)
    c.ring(cx + 66, cy - 84, 13, 7, (255, 130, 170))
    c.circle(cx + 66, cy - 84, 5, (255, 130, 170))
    for (gx, gy) in [(cx - 8, cy - 88), (cx + 26, cy - 74), (cx - 92, cy - 66)]:
        c.ring(gx, gy, 9, 6, (80, 190, 110))

    # chopsticks from paw to cup, lifting a noodle bundle
    c.line(652, 588, 812, 500, 13, (140, 84, 40))
    c.line(664, 616, 828, 548, 13, (168, 102, 48))
    # lifted noodles: wavy strands from sticks down into the cup
    for k, off in enumerate((-26, -8, 10, 28)):
        pts = []
        for i in range(25):
            t = i / 24
            x = 806 + off + math.sin(t * 9 + k) * 13 * (1 - t * 0.4)
            y = 522 + t * 128
            pts.append((x, y))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            c.line(x0, y0, x1, y1, 11, NOODLE_D)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            c.line(x0, y0, x1, y1, 7, NOODLE)
    # the heroic strand: from the bundle, looping through zero-G to the mouth
    strand = []
    for i in range(61):
        t = i / 60
        x = 800 + (hx + 40 - 800) * t
        y = 520 + (hy + 92 - 520) * t - math.sin(t * math.pi) * 118 \
            + math.sin(t * 22) * 10
        strand.append((x, y))
    for (x0, y0), (x1, y1) in zip(strand, strand[1:]):
        c.line(x0, y0, x1, y1, 12, NOODLE_D)
    for (x0, y0), (x1, y1) in zip(strand, strand[1:]):
        c.line(x0, y0, x1, y1, 8, NOODLE)
    # free-floating noodle loops + droplets near the cup
    c.ellipse_ring(906, 600, 44, 30, 10, NOODLE_D)
    c.ellipse_ring(906, 600, 44, 30, 6, NOODLE)
    c.ellipse_ring(648, 430, 34, 24, 10, NOODLE_D)
    c.ellipse_ring(648, 430, 34, 24, 6, NOODLE)
    for (dx, dy, dr) in [(872, 512, 10), (700, 540, 8), (618, 500, 7)]:
        c.circle(dx, dy, dr, (255, 190, 90))
        c.circle(dx - 3, dy - 3, 3, (255, 240, 200))
    # sparkles of joy
    for (sx, sy, sr) in [(212, 420, 20), (596, 300, 16), (150, 540, 14), (930, 850, 18)]:
        c.sparkle(sx, sy, sr, (255, 226, 130))
    return c


def main():
    draw().save(output_path("entry.png"))


if __name__ == "__main__":
    main()
