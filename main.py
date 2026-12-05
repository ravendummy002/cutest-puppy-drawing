#!/usr/bin/env python3
"""Draw the Cutest Puppy -- a golden retriever puppy, drawn in pure Python.

Only the Python standard library is used. Every pixel is produced by the
shapes below (ellipses, polygons, arcs, gradients); the PNG file itself is
encoded by hand (zlib + struct, truecolour RGB, filter 0).

Run:  python3 main.py        ->  writes /output/entry.png (1024 x 1024)

The picture: a golden retriever puppy sitting in sunny grass, looking up
with huge round eyes, floppy ears, a pink bow on one ear, tongue peeking
out -- and a little butterfly hovering by its nose.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024


# ---------- tiny deterministic RNG (fixed seed: identical output every run) ----------
class Rng:
    def __init__(self, seed=20261205):
        self.s = seed

    def next(self):
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF

    def range(self, a, b):
        return a + (b - a) * self.next()


def lerp_color(c0, c1, t):
    return tuple(int(c0[i] + (c1[i] - c0[i]) * t + 0.5) for i in range(3))


# ---------- canvas: flat RGB bytearray, span fills, antialiased edges ----------
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def blend(self, x, y, rgb, a):
        if a <= 0.0:
            return
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = self._idx(x, y)
        if a >= 1.0:
            self.px[i:i + 3] = bytes(rgb)
            return
        r, g, b = rgb
        self.px[i] = int(r * a + self.px[i] * (1.0 - a) + 0.5)
        self.px[i + 1] = int(g * a + self.px[i + 1] * (1.0 - a) + 0.5)
        self.px[i + 2] = int(b * a + self.px[i + 2] * (1.0 - a) + 0.5)

    def span(self, y, x0, x1, rgb, a=1.0):
        """Fill integer pixel span [x0, x1] on row y."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(self.w - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        if a >= 1.0:
            n = x1 - x0 + 1
            i = self._idx(x0, y)
            self.px[i:i + n * 3] = bytes(rgb) * n
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, rgb, a)

    def span_aa(self, y, x0f, x1f, rgb, a=1.0):
        """Fill a float span with 1px antialiased edges."""
        if y < 0 or y >= self.h:
            return
        self.span(y, math.ceil(x0f), math.floor(x1f), rgb, a)
        lc = math.ceil(x0f) - x0f
        if 0.0 < lc < 1.0:
            self.blend(int(math.floor(x0f)), y, rgb, a * lc)
        rc = x1f - math.floor(x1f)
        if 0.0 < rc < 1.0:
            self.blend(int(math.floor(x1f)), y, rgb, a * rc)

    def ellipse(self, cx, cy, rx, ry, rgb, a=1.0):
        for yy in range(int(cy - ry - 1), int(cy + ry + 2)):
            dy = (yy + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span_aa(yy, cx - dx, cx + dx, rgb, a)

    def circle(self, cx, cy, r, rgb, a=1.0):
        self.ellipse(cx, cy, r, r, rgb, a)

    def ellipse_rot(self, cx, cy, rx, ry, deg, rgb, a=1.0):
        """Rotated ellipse, drawn row by row via the quadratic cross-section."""
        th = math.radians(deg)
        c, s = math.cos(th), math.sin(th)
        ex = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        ey = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        a2 = (c / rx) ** 2 + (s / ry) ** 2
        for yy in range(int(cy - ey - 1), int(cy + ey + 2)):
            dy = yy + 0.5 - cy
            b = 2.0 * dy * s * c * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            cc = (dy * s / rx) ** 2 + (dy * c / ry) ** 2 - 1.0
            disc = b * b - 4.0 * a2 * cc
            if disc < 0.0:
                continue
            sq = math.sqrt(disc)
            x1 = (-b - sq) / (2.0 * a2)
            x2 = (-b + sq) / (2.0 * a2)
            self.span_aa(yy, cx + x1, cx + x2, rgb, a)

    def polygon(self, pts, rgb, a=1.0):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy + 0.5 < y1) or (y1 <= yy + 0.5 < y0):
                    t = (yy + 0.5 - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(yy, xs[k], xs[k + 1], rgb, a)

    def thick_line(self, x0, y0, x1, y1, w, rgb, a=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist))
        r = w / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, rgb, a)

    def arc(self, cx, cy, r, a0, a1, w, rgb, a=1.0):
        steps = max(2, int(abs(a1 - a0) * r / 4))
        px = py = None
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            x = cx + r * math.cos(t)
            y = cy + r * math.sin(t)
            if px is not None:
                self.thick_line(px, py, x, y, w, rgb, a)
            px, py = x, y

    def vgrad(self, y0, y1, c0, c1):
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            t = (y - y0) / max(1, (y1 - y0))
            self.span(y, 0, self.w - 1, lerp_color(c0, c1, t))


# ---------- hand-rolled PNG writer (truecolour RGB, filter 0 per row) ----------
def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, cv):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------- palette ----------
SKY_TOP = (176, 221, 240)
SKY_LOW = (255, 243, 214)
SUN = (255, 217, 77)
SUN_CORE = (255, 228, 110)
CLOUD = (255, 255, 255)
HILL_A = (168, 208, 138)
HILL_B = (150, 198, 120)
GRASS_TOP = (124, 196, 106)
GRASS_BOT = (74, 152, 70)
BLADE_D = (62, 138, 60)
BLADE_L = (150, 214, 120)
FUR = (242, 200, 121)
FUR_DARK = (217, 155, 63)
EAR_IN = (201, 138, 46)
CREAM = (251, 231, 190)
MUZZLE = (253, 240, 206)
DARK = (58, 35, 23)
NOSE = (42, 26, 18)
PINK = (242, 115, 155)
PINK_DARK = (232, 90, 134)
TONGUE = (245, 138, 165)
TONGUE_LINE = (229, 90, 130)
BLUSH = (246, 168, 184)
FRECKLE = (190, 140, 90)
BUTTERFLY_O = (255, 159, 67)
BUTTERFLY_Y = (255, 209, 102)


def draw_heart(cv, cx, cy, s, rgb, a=0.85):
    cv.circle(cx - 0.32 * s, cy - 0.15 * s, 0.36 * s, rgb, a)
    cv.circle(cx + 0.32 * s, cy - 0.15 * s, 0.36 * s, rgb, a)
    cv.polygon([(cx - 0.62 * s, cy - 0.05 * s), (cx + 0.62 * s, cy - 0.05 * s),
                (cx, cy + 0.62 * s)], rgb, a)


def draw_flower(cv, cx, cy, petal, center):
    for k in range(5):
        ang = -math.pi / 2 + k * 2 * math.pi / 5
        cv.circle(cx + 11 * math.cos(ang), cy + 11 * math.sin(ang), 9, petal)
    cv.circle(cx, cy, 7, center)


def draw_background(cv):
    rng = Rng()
    cv.vgrad(0, 780, SKY_TOP, SKY_LOW)
    # sun with soft glow, top-left
    cv.circle(150, 140, 112, (255, 230, 130), 0.28)
    cv.circle(150, 140, 90, (255, 224, 110), 0.35)
    cv.circle(150, 140, 68, SUN)
    cv.circle(150, 140, 54, SUN_CORE)
    # little pink hearts floating in the sky
    draw_heart(cv, 168, 330, 26, PINK, 0.8)
    draw_heart(cv, 905, 208, 20, PINK, 0.7)
    # soft clouds
    for (cx, cy, rx, ry) in [(720, 138, 70, 30), (772, 122, 82, 38),
                             (826, 142, 60, 26), (268, 218, 58, 24),
                             (312, 206, 68, 30), (352, 222, 48, 22),
                             (852, 306, 55, 22), (892, 296, 66, 27),
                             (928, 310, 44, 19)]:
        cv.ellipse(cx, cy, rx, ry, CLOUD, 0.92)
    # distant hills
    cv.ellipse(200, 860, 430, 140, HILL_A)
    cv.ellipse(860, 880, 470, 155, HILL_B)
    # grass mound (curved top edge, gradient down)
    for y in range(760, H):
        t = (y - 760) / (H - 760)
        rgb = lerp_color(GRASS_TOP, GRASS_BOT, t)
        dy = (y + 0.5 - 1400) / 620.0
        dx = 1100 * math.sqrt(max(0.0, 1.0 - dy * dy))
        cv.span(y, 512 - dx, 512 + dx, rgb)
    # grass blades
    for _ in range(150):
        x = rng.range(0, W)
        y = rng.range(800, 1020)
        hgt = rng.range(18, 44)
        lean = rng.range(-12, 12)
        col = BLADE_D if rng.next() < 0.5 else BLADE_L
        cv.polygon([(x - 4, y), (x + 4, y), (x + lean, y - hgt)], col, 0.9)
    # flowers in the grass (kept clear of the puppy's paws)
    for (fx, fy, petal) in [(120, 905, (255, 255, 255)), (880, 935, (255, 255, 255)),
                            (210, 975, (255, 182, 205)), (765, 995, (255, 255, 255)),
                            (60, 835, (255, 182, 205)), (955, 855, (255, 255, 255)),
                            (330, 1010, (255, 255, 255)), (700, 865, (255, 182, 205))]:
        draw_flower(cv, fx, fy, petal, (255, 209, 102))
    # a paw print pressed into the grass, bottom-left
    cv.ellipse(150, 985, 22, 17, FUR_DARK, 0.35)
    for (tx, ty) in [(128, 962), (150, 956), (172, 962)]:
        cv.circle(tx, ty, 8, FUR_DARK, 0.35)


def draw_butterfly(cv, cx, cy):
    # wings
    cv.ellipse_rot(cx - 22, cy - 16, 27, 35, -25, BUTTERFLY_O)
    cv.ellipse_rot(cx - 20, cy + 16, 19, 25, -15, BUTTERFLY_O)
    cv.ellipse_rot(cx + 22, cy - 16, 27, 35, 25, BUTTERFLY_O)
    cv.ellipse_rot(cx + 20, cy + 16, 19, 25, 15, BUTTERFLY_O)
    cv.ellipse_rot(cx - 20, cy - 14, 15, 20, -25, BUTTERFLY_Y)
    cv.ellipse_rot(cx + 20, cy - 14, 15, 20, 25, BUTTERFLY_Y)
    # body, head, antennae
    cv.thick_line(cx, cy - 28, cx, cy + 30, 7, DARK)
    cv.circle(cx, cy - 30, 8, DARK)
    cv.thick_line(cx - 2, cy - 34, cx - 14, cy - 54, 3, DARK)
    cv.thick_line(cx + 2, cy - 34, cx + 14, cy - 54, 3, DARK)
    cv.circle(cx - 15, cy - 55, 4, DARK)
    cv.circle(cx + 15, cy - 55, 4, DARK)
    # sparkles around it
    for (sx, sy) in [(cx - 52, cy - 40), (cx + 56, cy - 18), (cx + 40, cy + 52)]:
        cv.thick_line(sx - 7, sy, sx + 7, sy, 3, (255, 255, 255), 0.9)
        cv.thick_line(sx, sy - 7, sx, sy + 7, 3, (255, 255, 255), 0.9)


def draw_puppy(cv):
    # tail wagging out to the right, behind the body
    cv.thick_line(735, 815, 800, 760, 52, FUR)
    cv.thick_line(800, 760, 835, 700, 48, FUR)
    cv.circle(838, 692, 40, CREAM)
    # body
    cv.ellipse(512, 760, 250, 190, FUR)
    cv.ellipse(512, 800, 150, 130, CREAM)
    # hind feet
    cv.ellipse(375, 915, 95, 42, CREAM)
    cv.ellipse(649, 915, 95, 42, CREAM)
    for fx in (375, 649):
        for dx in (-22, 0, 22):
            cv.thick_line(fx + dx, 895, fx + dx, 928, 4, FUR_DARK, 0.55)
    # floppy ears (behind the head so the head overlaps their tops)
    cv.ellipse_rot(305, 500, 80, 165, 18, FUR_DARK)
    cv.ellipse_rot(719, 500, 80, 165, -18, FUR_DARK)
    cv.ellipse_rot(310, 515, 52, 118, 18, EAR_IN)
    cv.ellipse_rot(714, 515, 52, 118, -18, EAR_IN)
    # head + lighter face patch
    cv.circle(512, 470, 235, FUR)
    cv.ellipse(512, 500, 190, 165, CREAM)
    # pink bow on the right ear
    cv.polygon([(712, 345), (652, 312), (658, 378)], PINK)
    cv.polygon([(712, 345), (772, 316), (766, 380)], PINK)
    cv.circle(712, 345, 20, PINK_DARK)
    cv.ellipse(704, 338, 6, 4, (255, 255, 255), 0.8)
    # eyes: huge, round, with sparkles
    for ex in (415, 609):
        cv.circle(ex, 430, 57, (120, 80, 40), 0.35)
        cv.circle(ex, 430, 54, DARK)
        cv.circle(ex - 14, 414, 17, (255, 255, 255))
        cv.circle(ex + 13, 446, 6, (255, 255, 255), 0.9)
        cv.arc(ex, 415, 64, math.pi * 1.12, math.pi * 1.88, 7, CREAM)
    # blush cheeks + freckles
    cv.ellipse(358, 565, 44, 26, BLUSH, 0.5)
    cv.ellipse(666, 565, 44, 26, BLUSH, 0.5)
    for (fx, fy) in [(340, 545), (368, 540), (352, 578),
                     (684, 545), (656, 540), (672, 578)]:
        cv.circle(fx, fy, 4, FRECKLE, 0.7)
    # muzzle, nose, mouth, tongue
    cv.ellipse(512, 585, 130, 85, MUZZLE)
    cv.polygon([(470, 556), (554, 556), (512, 592)], NOSE)
    cv.ellipse(512, 548, 52, 36, NOSE)
    cv.ellipse(495, 538, 12, 8, (255, 255, 255), 0.8)
    cv.circle(488, 552, 5, (0, 0, 0), 0.6)
    cv.circle(536, 552, 5, (0, 0, 0), 0.6)
    cv.thick_line(512, 590, 512, 612, 6, DARK)
    cv.arc(480, 585, 32, math.pi * 0.15, math.pi * 0.55, 6, DARK)
    cv.arc(544, 585, 32, math.pi * 0.45, math.pi * 0.85, 6, DARK)
    cv.ellipse(512, 648, 30, 38, TONGUE)
    cv.thick_line(512, 622, 512, 672, 4, TONGUE_LINE)
    # front paws with toes
    cv.ellipse(448, 885, 60, 40, CREAM)
    cv.ellipse(576, 885, 60, 40, CREAM)
    for fx in (448, 576):
        for dx in (-18, 18):
            cv.thick_line(fx + dx, 868, fx + dx, 898, 4, FUR_DARK, 0.55)


def main():
    cv = Canvas(W, H)
    draw_background(cv)
    draw_puppy(cv)
    draw_butterfly(cv, 812, 300)
    n = write_png("/output/entry.png", cv)
    print("wrote /output/entry.png (%d bytes, %dx%d)" % (n, W, H))


if __name__ == "__main__":
    main()
