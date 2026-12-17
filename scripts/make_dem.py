"""dem.json: O'zbekiston va atrofi uchun balandlik to'ri (0.1°, 37-46°N, 56-74°E).
Bir marta yaratiladi; fayl bor bo'lsa qayta yuklanmaydi (qayta yaratish uchun dem.json ni o'chiring)."""
import json, os, time, urllib.request

LAT0, LON0, ST, NLA, NLO = 37, 56, 0.1, 91, 181

def get(url):
    for n in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except Exception:
            if n == 4:
                raise
            time.sleep(15 * (n + 1))

if os.path.exists("dem.json"):
    print("dem.json bor, o'tkazib yuborildi")
    raise SystemExit

pts = [(round(LAT0 + i * ST, 1), round(LON0 + j * ST, 1)) for i in range(NLA) for j in range(NLO)]
z = []
for k in range(0, len(pts), 100):
    ch = pts[k:k + 100]
    u = ("https://api.open-meteo.com/v1/elevation?latitude=" + ",".join(str(p[0]) for p in ch)
         + "&longitude=" + ",".join(str(p[1]) for p in ch))
    z += [round(v) for v in get(u)["elevation"]]
    time.sleep(0.4)
assert len(z) == NLA * NLO
with open("dem.json", "w") as f:
    json.dump(dict(lat0=LAT0, lon0=LON0, st=ST, nla=NLA, nlo=NLO, z=z), f, separators=(",", ":"))
print("dem.json tayyor:", len(z), "nuqta, min", min(z), "max", max(z))
