#!/usr/bin/env python3
"""Generate Borderlands-style (cel-shaded, ink-outlined, splattery) black & gold wallpapers."""
import math
import random
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

# Design space is 16:10 so laptops (2880x1800) show the whole piece; 16:9 desktops
# crop ~5% off the top and bottom, so keep text and key shapes inside that margin.
W, H = 2560, 1600
OUT_W, OUT_H = 3840, 2400  # final file size: sharp on 1440p and 2.8K screens
S = 2  # supersample
FONT = "/usr/share/fonts/noto/NotoSans-Black.ttf"
FONT_NARROW = "/usr/share/fonts/gsfonts/NimbusSansNarrow-Bold.otf"


def blob_poly(cx, cy, r, rng, wobble=0.22, n=90):
    k = [(rng.uniform(0.5, 1.0), rng.randint(2, 7), rng.uniform(0, 6.28)) for _ in range(4)]
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        d = 1 + sum(amp * wobble / 2 * math.sin(f * a + p) for amp, f, p in k)
        pts.append((cx + r * d * math.cos(a), cy + r * d * math.sin(a)))
    return pts


def splat_shapes(cx, cy, r, rng, spray=1.0):
    """Return list of ('poly', pts) / ('ellipse', box) shapes making one splatter."""
    shapes = [("poly", blob_poly(cx, cy, r, rng))]
    # tapered streaks ending in droplets
    for _ in range(int(rng.randint(7, 13) * spray)):
        a = rng.uniform(0, 2 * math.pi)
        length = r * rng.uniform(1.2, 2.6)
        base_w = r * rng.uniform(0.10, 0.22)
        x0, y0 = cx + math.cos(a) * r * 0.6, cy + math.sin(a) * r * 0.6
        x1, y1 = cx + math.cos(a) * length, cy + math.sin(a) * length
        px, py = -math.sin(a), math.cos(a)
        shapes.append(("poly", [(x0 + px * base_w, y0 + py * base_w), (x1 + px * base_w * 0.25, y1 + py * base_w * 0.25),
                                (x1 - px * base_w * 0.25, y1 - py * base_w * 0.25), (x0 - px * base_w, y0 - py * base_w)]))
        dr = base_w * rng.uniform(0.45, 0.8)
        ex, ey = x1 + math.cos(a) * dr * 0.6, y1 + math.sin(a) * dr * 0.6
        shapes.append(("ellipse", (ex - dr, ey - dr, ex + dr, ey + dr)))
    # loose droplets
    for _ in range(int(rng.randint(18, 34) * spray)):
        a = rng.uniform(0, 2 * math.pi)
        d = r * rng.uniform(1.15, 3.2)
        dr = r * rng.uniform(0.02, 0.09) * (1.6 - d / (r * 3.2))
        x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
        shapes.append(("ellipse", (x - dr, y - dr, x + dr, y + dr)))
    return shapes


def draw_shapes(draw, shapes, fill):
    for kind, geo in shapes:
        if kind == "poly":
            draw.polygon(geo, fill=fill)
        else:
            draw.ellipse(geo, fill=fill)


def hatch_layer(size, color, spacing, width, angle_deg):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w, h = size
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    L = w + h
    for off in range(-L, L, spacing):
        cx, cy = w / 2 + -dy * off, h / 2 + dx * off
        d.line([(cx - dx * L, cy - dy * L), (cx + dx * L, cy + dy * L)], fill=color, width=width)
    return img


def splatter(canvas, cx, cy, r, paint, shade, ink, rng, spray=1.0, light=(-1, -1)):
    w, h = canvas.size
    shapes = splat_shapes(cx, cy, r, rng, spray)
    outline = int(r * 0.06) + 6 * S
    # ink outline: dilate the shape mask
    mask = Image.new("L", (w, h), 0)
    draw_shapes(ImageDraw.Draw(mask), shapes, 255)
    big = mask.filter(ImageFilter.MaxFilter(outline | 1)).filter(ImageFilter.GaussianBlur(outline / 3)).point(lambda v: 255 if v > 110 else 0)
    canvas.paste(Image.new("RGB", (w, h), ink), (0, 0), big)
    canvas.paste(Image.new("RGB", (w, h), paint), (0, 0), mask)
    # cel shadow: shape shifted toward the light, subtracted -> crescent on the far side
    sx, sy = int(-light[0] * r * 0.18), int(-light[1] * r * 0.18)
    shifted = ImageChops.offset(mask, -sx, -sy)
    crescent = ImageChops.subtract(mask, shifted)
    canvas.paste(Image.new("RGB", (w, h), shade), (0, 0), crescent)
    # hatching inside the shadow crescent
    hat = hatch_layer((w, h), ink + (255,), 14 * S, 3 * S, 40)
    hmask = ImageChops.multiply(crescent, hat.getchannel("A"))
    canvas.paste(Image.new("RGB", (w, h), ink), (0, 0), hmask)
    # specular highlight dashes on the lit side
    d = ImageDraw.Draw(canvas)
    hx, hy = cx + light[0] * r * 0.45, cy + light[1] * r * 0.45
    d.arc((hx - r * 0.35, hy - r * 0.35, hx + r * 0.35, hy + r * 0.35), 190, 250, fill=(255, 250, 220), width=int(r * 0.05))
    d.ellipse((hx + r * 0.05, hy - r * 0.32, hx + r * 0.13, hy - r * 0.24), fill=(255, 250, 220))


def halftone(canvas, corner, radius, color, spacing, max_dot):
    d = ImageDraw.Draw(canvas)
    cx, cy = corner
    for y in range(0, canvas.size[1] + spacing, spacing):
        for x in range(0, canvas.size[0] + spacing, spacing):
            ox = x + (spacing // 2 if (y // spacing) % 2 else 0)
            dist = math.hypot(ox - cx, y - cy)
            if dist < radius:
                rr = max_dot * (1 - dist / radius) ** 1.2
                if rr > 1:
                    d.ellipse((ox - rr, y - rr, ox + rr, y + rr), fill=color)


def ink_stroke(draw, pts, width, color):
    """Tapered brush stroke along a polyline."""
    n = len(pts) - 1
    for i in range(n):
        t = i / n
        wdt = max(1, int(width * math.sin(math.pi * (t + 0.5 / n))))
        draw.line([pts[i], pts[i + 1]], fill=color, width=wdt)
        draw.ellipse((pts[i + 1][0] - wdt / 2, pts[i + 1][1] - wdt / 2, pts[i + 1][0] + wdt / 2, pts[i + 1][1] + wdt / 2), fill=color)


def curve(x0, y0, x1, y1, bend, rng, n=40):
    mx, my = (x0 + x1) / 2 + bend * (y1 - y0), (y0 + y1) / 2 - bend * (x1 - x0)
    out = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1
        y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1
        out.append((x + rng.uniform(-2, 2) * S, y + rng.uniform(-2, 2) * S))
    return out


def grunge(canvas, rng, count, colors):
    d = ImageDraw.Draw(canvas)
    w, h = canvas.size
    for _ in range(count):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        r = rng.uniform(0.5, 2.5) * S
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(colors))


def outlined_text(canvas, xy, text, font, fill, ink, stroke, shadow, anchor="mm", angle=0):
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    d.text((x + shadow, y + shadow), text, font=font, fill=ink + (255,), stroke_width=stroke, stroke_fill=ink + (255,), anchor=anchor)
    d.text((x, y), text, font=font, fill=fill + (255,), stroke_width=stroke, stroke_fill=ink + (255,), anchor=anchor)
    if angle:
        layer = layer.rotate(angle, resample=Image.BICUBIC, center=xy)
    canvas.paste(layer, (0, 0), layer)


def shield(canvas, cx, cy, size, ink, paint, dark, rng):
    w, h = canvas.size
    s = size
    pts = [(cx - s * 0.62, cy - s * 0.72), (cx + s * 0.62, cy - s * 0.72), (cx + s * 0.62, cy + s * 0.05),
           (cx, cy + s * 0.82), (cx - s * 0.62, cy + s * 0.05)]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    canvas.paste(Image.new("RGB", (w, h), ink), (0, 0), m.filter(ImageFilter.MaxFilter(int(s * 0.12) | 1)))
    canvas.paste(Image.new("RGB", (w, h), paint), (0, 0), m.filter(ImageFilter.MinFilter(1)))
    inner = m.filter(ImageFilter.MinFilter(int(s * 0.07) | 1))
    canvas.paste(Image.new("RGB", (w, h), dark), (0, 0), inner)
    # bold diagonal gold stripes inside, ink-hatched shadow side
    stripes = hatch_layer((w, h), (255, 255, 255, 255), int(s * 0.28), int(s * 0.09), -55)
    smask = ImageChops.multiply(inner, stripes.getchannel("A"))
    canvas.paste(Image.new("RGB", (w, h), paint), (0, 0), smask)
    half = Image.new("L", (w, h), 0)
    ImageDraw.Draw(half).rectangle((cx + s * 0.05, 0, w, h), fill=255)
    hat = hatch_layer((w, h), (255, 255, 255, 255), 10 * S, 3 * S, 35).getchannel("A")
    canvas.paste(Image.new("RGB", (w, h), ink), (0, 0), ImageChops.multiply(ImageChops.multiply(smask, half), hat))


LOGO = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "crew1996.svg")


def paste_logo(canvas, cx, cy, height, ink, angle=0):
    """1996 Crew crest with a thick ink outline and a hard offset cel shadow."""
    import subprocess, io
    png = subprocess.run(["rsvg-convert", "-h", str(int(height)), LOGO], capture_output=True, check=True).stdout
    logo = Image.open(io.BytesIO(png)).convert("RGBA")
    if angle:
        logo = logo.rotate(angle, resample=Image.BICUBIC, expand=True)
    pad = int(height * 0.08)
    lw, lh = logo.size
    big = Image.new("RGBA", (lw + 2 * pad, lh + 2 * pad), (0, 0, 0, 0))
    big.paste(logo, (pad, pad), logo)
    a = big.getchannel("A").point(lambda v: 255 if v > 40 else 0)
    k = int(height * 0.035) | 1
    outline = a.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(k / 3)).point(lambda v: 255 if v > 110 else 0)
    x, y = int(cx - big.width / 2), int(cy - big.height / 2)
    off = int(height * 0.035)
    inkimg = Image.new("RGB", big.size, ink)
    canvas.paste(inkimg, (x + off, y + off), outline)  # hard shadow
    canvas.paste(inkimg, (x, y), outline)
    canvas.paste(big, (x, y), big)


def make(variant, out, seed):
    rng = random.Random(seed)
    w, h = W * S, H * S
    GOLD, SHADE, INK = (243, 204, 54), (184, 142, 18), (12, 11, 10)
    CHAR, CHAR2 = (22, 20, 18), (34, 31, 27)

    if variant == "gold":
        bg, paint, shade = GOLD, INK, (40, 36, 30)
    else:
        bg, paint, shade = CHAR, GOLD, SHADE
    canvas = Image.new("RGB", (w, h), bg)

    # background texture: faint hatching + grunge
    tex = CHAR2 if variant != "gold" else (226, 189, 46)
    hl = hatch_layer((w, h), tex + (255,), 22 * S, 2 * S, -30)
    canvas.paste(hl, (0, 0), hl)
    grunge(canvas, rng, 9000, [tex, (0, 0, 0) if variant != "gold" else (205, 170, 40)])

    halftone_col = (60, 52, 20) if variant != "gold" else (200, 162, 34)
    halftone(canvas, (0, h), w * 0.42, halftone_col, 22 * S, 9 * S)
    halftone(canvas, (w, 0), w * 0.32, halftone_col, 22 * S, 9 * S)

    d = ImageDraw.Draw(canvas)
    if variant == "crest":
        splatter(canvas, w * 0.16, h * 0.78, 260 * S, paint, shade, INK, rng)
        splatter(canvas, w * 0.86, h * 0.20, 200 * S, paint, shade, INK, rng)
        splatter(canvas, w * 0.80, h * 0.86, 90 * S, paint, shade, INK, rng, spray=0.6)
        splatter(canvas, w * 0.08, h * 0.12, 70 * S, paint, shade, INK, rng, spray=0.5)
        for _ in range(5):
            x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
            ink_stroke(d, curve(x0, y0, x0 + rng.uniform(-600, 600) * S, y0 + rng.uniform(-300, 300) * S, rng.uniform(-0.3, 0.3), rng), 9 * S, INK)
        splatter(canvas, w * 0.5, h * 0.5, 330 * S, paint, shade, INK, rng, spray=1.2)
        paste_logo(canvas, w * 0.5, h * 0.5, 900 * S, INK)
    elif variant == "gold":
        splatter(canvas, w * 0.74, h * 0.55, 330 * S, paint, shade, INK, rng)
        splatter(canvas, w * 0.12, h * 0.25, 120 * S, paint, shade, INK, rng, spray=0.7)
        splatter(canvas, w * 0.30, h * 0.88, 80 * S, paint, shade, INK, rng, spray=0.6)
        for _ in range(6):
            x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
            ink_stroke(d, curve(x0, y0, x0 + rng.uniform(-700, 700) * S, y0 + rng.uniform(-300, 300) * S, rng.uniform(-0.3, 0.3), rng), 8 * S, INK)
        paste_logo(canvas, w * 0.30, h * 0.52, 880 * S, INK, angle=6)
    else:  # "splat": clean, no lettering
        splatter(canvas, w * 0.62, h * 0.48, 300 * S, paint, shade, INK, rng)
        paste_logo(canvas, w * 0.62, h * 0.48, 620 * S, INK, angle=-4)
        splatter(canvas, w * 0.20, h * 0.80, 110 * S, paint, shade, INK, rng, spray=0.7)
        splatter(canvas, w * 0.90, h * 0.12, 80 * S, paint, shade, INK, rng, spray=0.6)
        for _ in range(4):
            x0, y0 = rng.uniform(0, w), rng.uniform(0, h)
            ink_stroke(d, curve(x0, y0, x0 + rng.uniform(-700, 700) * S, y0 + rng.uniform(-300, 300) * S, rng.uniform(-0.3, 0.3), rng), 8 * S, INK)

    # thick comic frame vignette
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).rectangle((0, 0, w, h), outline=255, width=14 * S)
    canvas.paste(Image.new("RGB", (w, h), INK), (0, 0), vig)

    canvas.resize((OUT_W, OUT_H), Image.LANCZOS).save(out, quality=92)


if __name__ == "__main__":
    outdir = sys.argv[1]
    make("crest", f"{outdir}/1-crew-crest.png", 96)
    make("gold", f"{outdir}/2-gold-rush.png", 1996)
    make("splat", f"{outdir}/3-splat.png", 2008)
