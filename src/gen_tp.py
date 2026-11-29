#!/usr/bin/env python3
"""Trash polka x cel-shaded wallpapers around the 1996 Crew crest."""
import io
import math
import random
import subprocess
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from gen_bg import splatter, halftone, grunge, W, H, S, LOGO, OUT_W, OUT_H  # noqa: E402
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops  # noqa: E402
import os  # noqa: E402
import gen_bg  # noqa: E402

if os.environ.get("PREVIEW"):
    S = gen_bg.S = 1

RED, RED_SH = (206, 32, 28), (138, 18, 16)
INK, PAPER, CHAR = (14, 12, 12), (236, 228, 210), (22, 19, 19)
F_BLACK = "/usr/share/fonts/noto/NotoSans-Black.ttf"
F_MONO = "/usr/share/fonts/gsfonts/NimbusMonoPS-Bold.otf"
F_NARROW = "/usr/share/fonts/gsfonts/NimbusSansNarrow-Bold.otf"


def _bez(p0, p1, p2, t):
    x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
    y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
    dx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
    dy = 2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
    L = math.hypot(dx, dy) or 1
    return x, y, -dy / L, dx / L


def brush_mask(size, p0, p2, width, rng, bend=0.1, dry=0.6):
    """Dry-brush stroke: many bristles with ragged ends and gaps that grow toward the tail."""
    mid = ((p0[0] + p2[0]) / 2 + bend * (p2[1] - p0[1]), (p0[1] + p2[1]) / 2 - bend * (p2[0] - p0[0]))
    layer = Image.new("L", size, 0)
    d = ImageDraw.Draw(layer)
    n = 160
    samples = [_bez(p0, mid, p2, i / n) for i in range(n + 1)]
    for b in range(max(12, int(width / (2.2 * S)))):
        off = (rng.random() - 0.5) * width
        edge = (abs(off) / (width / 2)) ** 1.6  # 0 at the core, 1 at the edge
        bw = int(rng.uniform(6, 14) * S)
        start, end = rng.uniform(0, 0.05) + edge * 0.06, rng.uniform(0.82, 1.0) - edge * 0.3
        seg, gap = [], False
        for i, (x, y, nx, ny) in enumerate(samples):
            t = i / n
            if gap:
                gap = rng.random() > 0.35
            else:
                gap = rng.random() < dry * (0.02 + edge * 0.5) * (0.3 + t ** 2)
            if t < start or t > end or gap:
                if len(seg) > 1:
                    d.line(seg, fill=255, width=bw, joint="curve")
                seg = []
                continue
            press = 0.75 + 0.25 * math.sin(math.pi * t)
            seg.append((x + nx * off * press, y + ny * off * press))
        if len(seg) > 1:
            d.line(seg, fill=255, width=bw, joint="curve")
    return layer


def brush(canvas, p0, p2, width, color, rng, bend=0.1, dry=0.6, multiply=False):
    m = brush_mask(canvas.size, p0, p2, width, rng, bend, dry)
    if multiply:
        tint = Image.new("RGB", canvas.size, (255, 255, 255))
        tint.paste(Image.new("RGB", canvas.size, color), (0, 0), m)
        canvas.paste(ImageChops.multiply(canvas, tint))
    else:
        canvas.paste(Image.new("RGB", canvas.size, color), (0, 0), m)


def brush_ring(canvas, cx, cy, r, width, color, rng, start=200, sweep=310):
    layer = Image.new("L", canvas.size, 0)
    d = ImageDraw.Draw(layer)
    for _ in range(max(8, int(width / (4 * S)))):
        off = (rng.random() - 0.5) * width
        bw = int(rng.uniform(3, 8) * S)
        a0 = start + rng.uniform(0, 20)
        a1 = start + sweep - rng.uniform(0, 60)
        seg, gap = [], False
        a = a0
        while a < a1:
            t = (a - a0) / (a1 - a0)
            gap = (rng.random() > 0.4) if gap else (rng.random() < 0.25 * t ** 3)
            rr = r + off + math.sin(math.radians(a) * 3) * r * 0.02
            if gap:
                if len(seg) > 1:
                    d.line(seg, fill=255, width=bw, joint="curve")
                seg = []
            else:
                seg.append((cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))))
            a += 0.8
        if len(seg) > 1:
            d.line(seg, fill=255, width=bw, joint="curve")
    canvas.paste(Image.new("RGB", canvas.size, color), (0, 0), layer)


def geo_lines(canvas, rng, color, count):
    """Trash polka's thin architectural lines, dots and small circles."""
    d = ImageDraw.Draw(canvas)
    w, h = canvas.size
    for i in range(count):
        ang = math.radians(rng.choice([-62, -30, 28, 58, 90, 0]) + rng.uniform(-3, 3))
        cx, cy = rng.uniform(0.1, 0.9) * w, rng.uniform(0.1, 0.9) * h
        L = rng.uniform(0.35, 0.8) * w
        dx, dy = math.cos(ang) * L / 2, math.sin(ang) * L / 2
        lines = 3 if i % 3 == 0 else 1
        for k in range(lines):
            ox, oy = -math.sin(ang) * k * 14 * S, math.cos(ang) * k * 14 * S
            d.line([(cx - dx + ox, cy - dy + oy), (cx + dx + ox, cy + dy + oy)], fill=color, width=int(2.5 * S))
        for ex, ey in [(cx - dx, cy - dy), (cx + dx, cy + dy)]:
            rr = rng.choice([6, 10, 16]) * S
            if rng.random() < 0.5:
                d.ellipse((ex - rr, ey - rr, ex + rr, ey + rr), fill=color)
            else:
                d.ellipse((ex - rr * 2, ey - rr * 2, ex + rr * 2, ey + rr * 2), outline=color, width=int(2.5 * S))
    # a couple of crosshair circles
    for _ in range(2):
        x, y, r = rng.uniform(0.1, 0.9) * w, rng.uniform(0.1, 0.9) * h, rng.uniform(40, 90) * S
        d.ellipse((x - r, y - r, x + r, y + r), outline=color, width=int(3 * S))
        d.line([(x - r * 1.5, y), (x + r * 1.5, y)], fill=color, width=int(2 * S))
        d.line([(x, y - r * 1.5), (x, y + r * 1.5)], fill=color, width=int(2 * S))


def stamp(canvas, xy, text, font_path, size, color, angle, rng, distress=0.42, outline=None):
    """Distressed rubber-stamp / stencil typography."""
    w, h = canvas.size
    font = ImageFont.truetype(font_path, int(size))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text(xy, text, font=font, fill=255, anchor="mm")
    m = m.rotate(angle, resample=Image.BICUBIC, center=xy)
    if outline:
        o = Image.new("L", (w, h), 0)
        ImageDraw.Draw(o).text(xy, text, font=font, fill=255, anchor="mm", stroke_width=int(size * 0.06), stroke_fill=255)
        o = o.rotate(angle, resample=Image.BICUBIC, center=xy)
        canvas.paste(Image.new("RGB", (w, h), outline), (int(size * 0.05), int(size * 0.05)), o)
        canvas.paste(Image.new("RGB", (w, h), outline), (0, 0), o)
    noise = Image.effect_noise((w // 10, h // 10), 90).resize((w, h), Image.BICUBIC)
    keep = noise.point(lambda v: 255 if v > 255 * distress * 0.55 else 0)
    canvas.paste(Image.new("RGB", (w, h), color), (0, 0), ImageChops.multiply(m, keep))


def crest(canvas, cx, cy, height, ink, ghost, angle=0):
    """1996 crest: thick ink outline, hard cel shadow, misregistered red ghost print."""
    png = subprocess.run(["rsvg-convert", "-h", str(int(height)), LOGO], capture_output=True, check=True).stdout
    logo = Image.open(io.BytesIO(png)).convert("RGBA")
    if angle:
        logo = logo.rotate(angle, resample=Image.BICUBIC, expand=True)
    pad = int(height * 0.1)
    big = Image.new("RGBA", (logo.width + 2 * pad, logo.height + 2 * pad), (0, 0, 0, 0))
    big.paste(logo, (pad, pad), logo)
    a = big.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    k = int(height * 0.035) | 1
    outline = a.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(k / 3)).point(lambda v: 255 if v > 110 else 0)
    x, y = int(cx - big.width / 2), int(cy - big.height / 2)
    off = int(height * 0.035)
    canvas.paste(Image.new("RGB", big.size, ghost), (x - int(off * 2.2), y + int(off * 1.2)), outline)
    canvas.paste(Image.new("RGB", big.size, ink), (x + off, y + off), outline)
    canvas.paste(Image.new("RGB", big.size, ink), (x, y), outline)
    canvas.paste(big, (x, y), big)


def frame(canvas, color):
    m = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(m).rectangle((0, 0, canvas.width, canvas.height), outline=255, width=14 * S)
    canvas.paste(Image.new("RGB", canvas.size, color), (0, 0), m)


def make(variant, out, seed):
    rng = random.Random(seed)
    w, h = W * S, H * S
    dark = variant == "ink"
    bg = CHAR if dark else PAPER
    line = PAPER if dark else INK
    canvas = Image.new("RGB", (w, h), bg)
    grunge(canvas, rng, 16000, [(30, 26, 26), (8, 7, 7)] if dark else [(222, 212, 190), (204, 193, 172), (246, 241, 230)])

    if variant in ("paper", "ink"):
        halftone(canvas, (w * 0.2, h * 0.3), w * 0.24, RED, 20 * S, 9 * S)
        halftone(canvas, (w * 0.86, h * 0.86), w * 0.16, line, 18 * S, 7 * S)
        brush(canvas, (w * 0.02, h * 0.98), (w * 0.98, h * 0.06), 360 * S, RED, rng, bend=0.06)
        brush(canvas, (w * 0.10, h * 0.12), (w * 0.90, h * 0.92), 110 * S, line, rng, bend=-0.12)
        geo_lines(canvas, rng, line, 7)
        brush_ring(canvas, w * 0.5, h * 0.5, 540 * S, 70 * S, line, rng, start=150)
        splatter(canvas, w * 0.84, h * 0.76, 120 * S, RED, RED_SH, INK, rng, spray=0.9)
        splatter(canvas, w * 0.13, h * 0.74, 95 * S, INK if not dark else PAPER, (70, 62, 58) if not dark else (180, 170, 150), INK, rng, spray=0.8)
        stamp(canvas, (w * 0.17, h * 0.13), "COLUMBUS", F_BLACK, 130 * S, line, 7, rng)
        stamp(canvas, (w * 0.86, h * 0.20), "1996", F_BLACK, 230 * S, line, -11, rng, distress=0.32, outline=RED)
        stamp(canvas, (w * 0.80, h * 0.58), "HARD WORK", F_MONO, 70 * S, line, -4, rng)
        stamp(canvas, (w * 0.23, h * 0.87), "AMERICA'S HARDEST WORKING TEAM", F_NARROW, 50 * S, line, 3, rng, distress=0.3, outline=None if not dark else INK)
        crest(canvas, w * 0.5, h * 0.5, 820 * S, INK, RED)
        brush(canvas, (w * 0.30, h * 0.86), (w * 0.74, h * 0.64), 80 * S, RED, rng, bend=0.05, multiply=True)
    else:  # "slash": crest left, big red X right
        halftone(canvas, (w * 0.72, h * 0.5), w * 0.30, RED, 20 * S, 9 * S)
        brush(canvas, (w * 0.48, h * 0.04), (w * 0.98, h * 0.96), 300 * S, RED, rng, bend=0.04)
        brush(canvas, (w * 0.98, h * 0.08), (w * 0.50, h * 0.94), 220 * S, INK, rng, bend=-0.05)
        brush_ring(canvas, w * 0.73, h * 0.5, 380 * S, 50 * S, INK, rng, start=240, sweep=290)
        geo_lines(canvas, rng, INK, 6)
        splatter(canvas, w * 0.60, h * 0.18, 90 * S, RED, RED_SH, INK, rng, spray=0.8)
        splatter(canvas, w * 0.92, h * 0.82, 110 * S, INK, (70, 62, 58), INK, rng, spray=0.8)
        stamp(canvas, (w * 0.74, h * 0.50), "CREW", F_BLACK, 300 * S, PAPER, -14, rng, distress=0.32, outline=INK)
        stamp(canvas, (w * 0.30, h * 0.11), "THE CREW · EST. 1996", F_MONO, 64 * S, INK, 0, rng)
        stamp(canvas, (w * 0.30, h * 0.89), "COLUMBUS, OHIO", F_NARROW, 70 * S, RED, 0, rng)
        crest(canvas, w * 0.30, h * 0.5, 840 * S, INK, RED, angle=-5)
        brush(canvas, (w * 0.08, h * 0.30), (w * 0.52, h * 0.18), 70 * S, RED, rng, bend=-0.05, multiply=True)

    if os.environ.get("FRAME"):
        frame(canvas, INK)
    canvas.resize((OUT_W, OUT_H), Image.LANCZOS).save(out)


if __name__ == "__main__":
    o = sys.argv[1]
    make("paper", f"{o}/1-trash-polka.png", 41)
    make("ink", f"{o}/2-red-and-black.png", 614)
    make("slash", f"{o}/3-slash.png", 1996)
