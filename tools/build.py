"""Собирает data/<фракция>.json и data/index.json из выгрузок 40k.app.

  tools/raw/<slug>.json   сырая выгрузка фракции (tools/scrape.js)
  tools/kw_site.json      расшифровки ключевых слов с сайта
  tools/core_extra.json   стратагемы Core и недостающие ключевые слова
  tools/ru/*.txt          переводы, построчно: id|русский текст

Каждый текст правил хранится один раз в словаре texts по id (короткий хеш английского текста):
  texts[id] = {"en": "...", "ru": "..."}
Тексты без перевода показываются на английском; их список пишется в tools/untranslated.json.
"""
import hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "data"
# group: imperium | space-marines | chaos | xenos — как фракции разложены на 10.40k.app
FACTIONS = {
    "necrons": {"name": "Necrons", "ru": "Некроны", "color": "#5fd396", "group": "xenos"},
    "thousand-sons": {"name": "Thousand Sons", "ru": "Тысяча Сынов", "color": "#5cb8f0", "group": "chaos"},
    "aeldari": {"name": "Aeldari", "ru": "Эльдары", "color": "#e8c15a", "group": "xenos"},
    "adepta-sororitas": {"name": "Adepta Sororitas", "ru": "Сёстры битвы", "color": "#e05a6a", "group": "imperium"},
    "adeptus-custodes": {"name": "Adeptus Custodes", "ru": "Адептус Кустодес", "color": "#e6b84a", "group": "imperium"},
    "adeptus-mechanicus": {"name": "Adeptus Mechanicus", "ru": "Адептус Механикус", "color": "#d0533f", "group": "imperium"},
    "adeptus-titanicus": {"name": "Adeptus Titanicus", "ru": "Адептус Титаникус", "color": "#b0b7c3", "group": "imperium"},
    "agents-of-the-imperium": {"name": "Agents of the Imperium", "ru": "Агенты Империума", "color": "#c9a46a", "group": "imperium"},
    "astra-militarum": {"name": "Astra Militarum", "ru": "Астра Милитарум", "color": "#9bae6a", "group": "imperium"},
    "imperial-knights": {"name": "Imperial Knights", "ru": "Имперские рыцари", "color": "#5a8de0", "group": "imperium"},
    "space-marines": {"name": "Space Marines", "ru": "Космодесант", "color": "#4f86e8", "group": "space-marines"},
    "black-templars": {"name": "Black Templars", "ru": "Чёрные Храмовники", "color": "#d9d9d9", "group": "space-marines"},
    "blood-angels": {"name": "Blood Angels", "ru": "Кровавые Ангелы", "color": "#d6403f", "group": "space-marines"},
    "dark-angels": {"name": "Dark Angels", "ru": "Тёмные Ангелы", "color": "#3fa66a", "group": "space-marines"},
    "grey-knights": {"name": "Grey Knights", "ru": "Серые Рыцари", "color": "#a9b8c9", "group": "space-marines"},
    "space-wolves": {"name": "Space Wolves", "ru": "Космические Волки", "color": "#7fa8c9", "group": "space-marines"},
    "chaos-space-marines": {"name": "Chaos Space Marines", "ru": "Космодесант Хаоса", "color": "#c0463c", "group": "chaos"},
    "chaos-daemons": {"name": "Chaos Daemons", "ru": "Демоны Хаоса", "color": "#c45ab3", "group": "chaos"},
    "death-guard": {"name": "Death Guard", "ru": "Гвардия Смерти", "color": "#a3b45a", "group": "chaos"},
    "chaos-knights": {"name": "Chaos Knights", "ru": "Рыцари Хаоса", "color": "#8a6ad0", "group": "chaos"},
    "world-eaters": {"name": "World Eaters", "ru": "Пожиратели Миров", "color": "#e0443a", "group": "chaos"},
    "emperors-children": {"name": "Emperor's Children", "ru": "Дети Императора", "color": "#d46ad8", "group": "chaos"},
    "drukhari": {"name": "Drukhari", "ru": "Друкари", "color": "#5fc4b0", "group": "xenos"},
    "genestealer-cults": {"name": "Genestealer Cults", "ru": "Культы генокрадов", "color": "#9a7ad8", "group": "xenos"},
    "leagues-of-votann": {"name": "Leagues of Votann", "ru": "Лиги Вотанн", "color": "#e0943a", "group": "xenos"},
    "orks": {"name": "Orks", "ru": "Орки", "color": "#7cc04a", "group": "xenos"},
    "tyranids": {"name": "Tyranids", "ru": "Тираниды", "color": "#b45ad0", "group": "xenos"},
    "tau-empire": {"name": "T'au Empire", "ru": "Империя Тау", "color": "#4ec3d6", "group": "xenos"},
}
CAT_ORDER = ["Epic heroes", "Epic Heroes", "Leaders & Characters", "Characters", "Battleline", "Mounted",
             "Infantry, Swarms, Beasts", "Infantry", "Beasts", "Aircraft", "Titanic", "Dedicated Transports",
             "Vehicles, Monsters", "Vehicles", "Monsters", "Fortifications", "Allied Units", "Other"]

extra = json.loads((ROOT / "core_extra.json").read_text(encoding="utf-8"))
kw_site = json.loads((ROOT / "kw_site.json").read_text(encoding="utf-8"))
ru = {}
for f in sorted((ROOT / "ru").glob("*.txt")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if "|" in line:
            k, v = line.split("|", 1)
            ru[k.strip()] = v.strip()


def build(slug, meta):
    raw = json.loads((ROOT / "raw" / f"{slug}.json").read_text(encoding="utf-8"))
    texts = {}

    def T(html):
        html = (html or "").strip()
        # заголовки внутри карточек приходят голым текстом между абзацами — оформляем их
        html = re.sub(r"(</p>|</ul>)\s*([^<\s][^<]*?)\s*(?=<p>|<ul>)", lambda m: f"{m.group(1)}<p><strong>{m.group(2)}</strong></p>", html)
        if not html:
            return None
        tid = hashlib.sha1(html.encode()).hexdigest()[:8]
        texts[tid] = {"en": html}
        return tid

    glossary = {}
    for k, v in kw_site.items():
        glossary[k] = {"name": v["name"], "t": T(v["html"])}
    for k, v in extra["keywords"].items():
        glossary.setdefault(k, {"name": v["name"], "t": T(v["html"])})
    army = [{"name": a["name"], "t": T(a["html"])} for a in raw["army"]]
    for a in army:  # правило армии тоже открывается по тапу (Reanimation Protocols и т.п.)
        glossary[a["name"].lower()] = {"name": a["name"], "t": a["t"]}

    names_upper = {u["name"].upper(): u["slug"] for u in raw["units"]}
    units = []
    for u in raw["units"]:
        kw = u["keywordGroups"].get("Keywords", [])
        out = {
            "id": u["slug"], "name": u["name"], "cat": u["cat"], "models": u["models"],
            "ranged": [{"name": w["name"], "kw": w["keywords"], "p": w["profile"]} for w in u["ranged"]],
            "melee": [{"name": w["name"], "kw": w["keywords"], "p": w["profile"]} for w in u["melee"]],
            "keywords": kw,
            "core": u["keywordGroups"].get("Core Abilities", []),
            "faction": u["keywordGroups"].get("Faction Abilities", []),
            "costs": u["costs"], "sections": [],
        }
        for l in u["loose"]:
            m = re.match(r"(\d\+) invulnerable save", l["name"], re.I)
            if m:
                out["invuln"] = m.group(1)
            elif l["name"].upper().startswith("DAMAGED"):
                out["damaged"] = {"name": l["name"], "t": T(l["html"])}
            elif l["name"] and not any(it["name"] == l["name"] for sec in u["sections"] for it in sec["items"]):
                out["sections"].append({"title": "Unit Abilities", "items": [{"name": l["name"], "t": T(l["html"])}]})
        for s in u["sections"]:
            items, seen = [], set()
            for it in s["items"]:
                if (it["name"], it["html"]) in seen:  # на сайте вложенные блоки иногда дублируются
                    continue
                seen.add((it["name"], it["html"]))
                items.append({"name": it["name"], "t": T(it["html"])})
                if s["title"] == "Rules" and it["name"] == "Leader":
                    lead = re.findall(r"<li><strong>([^<]+)</strong>", it["html"])
                    out["leads"] = [names_upper.get(x.strip().upper()) or x.strip().title() for x in lead]
            out["sections"].append({"title": s["title"], "items": items})
        kwl = [k.lower() for k in kw]
        out["character"] = "character" in kwl
        out["epic"] = "epic hero" in kwl or u["cat"].lower() == "epic heroes"
        out["battleline"] = "battleline" in kwl
        out["transport"] = "dedicated transport" in kwl or u["cat"] == "Dedicated Transports"
        units.append(out)
    units.sort(key=lambda x: (CAT_ORDER.index(x["cat"]) if x["cat"] in CAT_ORDER else 99, x["name"]))

    def strat(s, src):
        return {"name": s["name"], "cp": s["cp"], "misc": s["misc"], "turn": s["turn"], "src": src,
                "parts": [{"label": p["label"], "t": T(p["html"])} for p in s["parts"]]}

    detachments = [{
        "id": d["slug"], "name": d["name"],
        # у Pantheon of Woe в карточку правила склеились соседние карточки — отрезаем хвост
        "rules": [{"name": r["name"], "t": T(r["html"].split("Necrodermal Binding Abilities")[0])} for r in d["rules"]],
        "stratagems": [strat(s, d["slug"]) for s in d["stratagems"]],
        "enhancements": [{"name": e["name"], "pts": e["pts"], "t": T(e["html"])} for e in d["enhancements"]],
    } for d in raw["detachments"]]
    core = [strat(s, "core") for s in extra["stratagems"]]

    missing = {}
    for tid, t in texts.items():
        if tid in ru:
            t["ru"] = ru[tid]
        else:
            missing[tid] = t["en"]

    data = {"id": slug, "faction": meta["name"], "ru": meta["ru"], "source": "10.40k.app", "army": army,
            "glossary": glossary, "units": units, "detachments": detachments, "core": core, "texts": texts}
    path = OUT / f"{slug}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{slug}: units={len(units)} detachments={len(detachments)} texts={len(texts)} untranslated={len(missing)} ({path.stat().st_size // 1024} KB)")
    return missing


OUT.mkdir(parents=True, exist_ok=True)
missing = {}
built = []
for slug, meta in FACTIONS.items():
    if (ROOT / "raw" / f"{slug}.json").exists():
        missing.update(build(slug, meta))
        built.append({"id": slug, "name": meta["name"], "ru": meta["ru"], "color": meta.get("color", "#5fd396"),
                      "group": meta.get("group", "xenos"), "file": f"data/{slug}.json"})
(OUT / "index.json").write_text(json.dumps({"factions": built}, ensure_ascii=False), encoding="utf-8")
(ROOT / "untranslated.json").write_text(json.dumps(missing, ensure_ascii=False, indent=0), encoding="utf-8")
print("untranslated total:", len(missing))
