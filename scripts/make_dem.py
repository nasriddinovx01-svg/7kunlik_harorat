"""dem.json: O'zbekiston va atrofi balandlik to'ri (0.1°, 37-46°N, 56-74°E).
Manba: AWS Open Data "Terrain Tiles" (Terrarium PNG) - Open-Meteo kerak emas, API kalit va so'rov limiti yo'q.
Bir marta yaratiladi; dem.json bor bo'lsa o'tkazib yuboriladi (qayta yaratish uchun uni o'chiring)."""
import json, math, os, struct, sys, time, urllib.request, zlib
from array import array

URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
LAT0, LON0, ST, NLA, NLO = 37, 56, 0.1, 91, 181
Z = 8                      # ~0.5 km/piksel; kerakli plitkalar ~100-120 ta


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def decode_png(data):
    """8-bit RGB/RGBA PNG -> (kenglik, balandlik, bpp, qatorlar)  (tashqi kutubxonasiz)"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG emas")
    pos, idat, hdr = 8, b"", None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            idat += body
        pos += 12 + ln
    w, h, bd, ct, _, _, il = hdr
    if bd != 8 or ct not in (2, 6) or il != 0:
        raise ValueError("kutilmagan PNG turi: bd=%s ct=%s il=%s" % (bd, ct, il))
    bpp = 3 if ct == 2 else 4
    stride = w * bpp
    raw = zlib.decompress(idat)
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        cur = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 255
        elif f == 2:
            cur = bytearray((c + p) & 255 for c, p in zip(cur, prev))
        elif f == 3:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                ul = prev[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + paeth(left, prev[i], ul)) & 255
        elif f != 0:
            raise ValueError("noma'lum filtr %d" % f)
        rows.append(cur)
        prev = cur
    return w, h, bpp, rows


def tile_elev(png):
    """PNG baytlari -> 256*256 balandlik massivi (metr, int16)"""
    w, h, bpp, rows = decode_png(png)
    out = array("h", [0]) * (w * h)
    k = 0
    for row in rows:
        for x in range(0, w * bpp, bpp):
            out[k] = int(round(row[x] * 256 + row[x + 1] + row[x + 2] / 256.0 - 32768))
            k += 1
    return out


def download(z, x, y):
    url = URL.format(z=z, x=x, y=y)
    for n in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "uz-weather-map/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            if n == 4:
                raise
            time.sleep(5 * (n + 1))


def world_px(lat, lon, z=Z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def build(fetch=download):
    pts = [(LAT0 + i * ST, LON0 + j * ST) for i in range(NLA) for j in range(NLO)]
    wp = [world_px(la, lo) for la, lo in pts]
    need = set()
    for px, py in wp:
        for dx in (0, 1):
            for dy in (0, 1):
                need.add((int(px + dx) // 256, int(py + dy) // 256))
    print("Plitkalar soni:", len(need))
    tiles = {}
    for n, (tx, ty) in enumerate(sorted(need)):
        tiles[(tx, ty)] = tile_elev(fetch(Z, tx, ty))
        if n % 20 == 0:
            print(" ", n, "/", len(need))
        time.sleep(0.05)

    def px_elev(ix, iy):
        return tiles[(ix // 256, iy // 256)][(iy % 256) * 256 + ix % 256]

    z = []
    for px, py in wp:
        ix, iy = int(px), int(py)
        a, b = px - ix, py - iy
        v = (px_elev(ix, iy) * (1 - a) * (1 - b) + px_elev(ix + 1, iy) * a * (1 - b)
             + px_elev(ix, iy + 1) * (1 - a) * b + px_elev(ix + 1, iy + 1) * a * b)
        z.append(int(round(v)))
    return z


def main():
    if os.path.exists("dem.json"):
        print("dem.json bor, o'tkazib yuborildi")
        return
    z = build()
    assert len(z) == NLA * NLO
    if not (3000 < max(z) < 9000 and min(z) < 200):   # ko'rinib turgan xatolarga qarshi tekshiruv
        sys.exit("Shubhali natija: min %d, max %d" % (min(z), max(z)))
    with open("dem.json", "w") as f:
        json.dump(dict(lat0=LAT0, lon0=LON0, st=ST, nla=NLA, nlo=NLO, z=z), f, separators=(",", ":"))
    print("dem.json tayyor:", len(z), "nuqta, min", min(z), "max", max(z))


if __name__ == "__main__":
    main()
