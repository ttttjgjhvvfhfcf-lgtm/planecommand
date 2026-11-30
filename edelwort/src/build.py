#!/usr/bin/env python3
"""Baut aus Wörterbuch, Häufigkeitsdaten und Kategorie-Listen die Datei index.html.

Benötigt:  pip install wordfreq simplemma

Aufruf:
    python3 build.py                        # schreibt ../index.html (alles in einer Datei)
    python3 build.py --artifact-dir DIR     # zusätzlich: Fragment ohne Daten + edelwort-data.json

Woher die Daten kommen:
  * simplemma liefert ein deutsches Wörterbuch (Wortform -> Grundform).
  * wordfreq liefert, wie oft ein Wort in großen deutschen Textsammlungen vorkommt (Zipf-Skala).
  * Eine Wortform zählt nie als seltener als ihre Grundform ("Hauses" ist so häufig wie "Haus").
"""
import argparse
import json
import math
import re
import sys
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

import simplemma
import wordfreq
from simplemma.strategies.dictionaries import DefaultDictionaryFactory

HERE = Path(__file__).resolve().parent
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"  # 64 Zeichen für Zipf-Stufen
PREFIX_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # Länge des gemeinsamen Anfangs (0-35)
MIN_OWN_ZIPF = 1.2     # so selten darf ein Wort im Textkorpus höchstens sein, um zu zählen
MIN_LEN, MAX_LEN = 3, 26
MIN_POOL_COUNT = 150   # Vorgaben wie "beginnt mit sch" müssen mindestens so viele Treffer haben

START_POOL = [
    "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "v", "w", "z",
    "sch", "st", "sp", "str", "spr", "schl", "schm", "schn", "schr", "schw", "kn", "kl", "kr", "gr", "gl", "br", "bl",
    "fr", "fl", "pf", "pl", "pr", "tr", "zw", "ge", "be", "ver", "ent", "er", "zer", "un", "ab", "an", "auf", "aus",
    "bei", "ein", "nach", "vor", "zu", "über", "unter", "hoch", "mit", "qu", "ph", "ch", "th", "dr", "wi", "ki", "ma",
]
END_POOL = [
    "ung", "heit", "keit", "lich", "ig", "isch", "chen", "lein", "er", "en", "el", "ei", "ie", "ik", "ion", "tion",
    "ismus", "ist", "ling", "nis", "schaft", "tum", "bar", "sam", "los", "haft", "weise", "ieren", "ern", "eln", "ett",
    "ant", "ent", "ur", "age", "ment", "tät", "ive", "um", "us", "or", "al", "ell", "ose", "in", "ine", "ium", "ig",
    "te", "ten", "st", "ß", "ch", "sch", "ung", "ine", "nd", "ern", "ier", "eur", "ade", "ose", "tor", "ik",
]
HAS_POOL = [
    "ei", "ie", "eu", "au", "äu", "ö", "ü", "ä", "ß", "tz", "ck", "pf", "qu", "ph", "x", "y", "z", "v", "j", "ff", "ll",
    "mm", "nn", "ss", "tt", "rr", "aa", "ee", "oo", "sch", "ch", "ng", "nk", "mpf", "rz", "tsch", "ts", "chs", "xt", "ntz",
    "kt", "gn", "pp", "dd", "bb", "gg", "zz", "ah", "eh", "oh", "uh", "ieb", "ucht", "icht",
]


def norm(s: str) -> str:
    """Muss exakt dem norm() im Spiel entsprechen."""
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s)


def quantize(z: float) -> int:
    return max(0, min(63, round((z - 1.0) * 10)))


class Freq:
    def __init__(self):
        self.fd = wordfreq.get_frequency_dict("de", wordlist="best")

    def token(self, w: str) -> float:
        f = self.fd.get(w)
        if not f and "ß" in w:      # wordfreq schreibt im Deutschen "ß" als "ss"
            f = self.fd.get(w.replace("ß", "ss"))
        return math.log10(f) + 9 if f else 0.0

    def text(self, s: str) -> float:
        """Zipf-Wert für ein Wort oder eine kurze Wortgruppe (Leerzeichen und Bindestriche werden zusammengezogen)."""
        t = s.lower()
        best = self.token(t)
        best = max(best, self.token(re.sub(r"[\s\-'’.]", "", t)))
        if best == 0.0:
            best = wordfreq.zipf_frequency(s, "de", wordlist="best")
        return best


def parse_categories(path: Path):
    """Liest categories.txt. Unterkategorien ("> id | Name | Phrase") sind eigene Kategorien,
    deren Einträge zusätzlich zur Oberkategorie gehören ("group" verweist auf die Oberkategorie)."""
    cats, cur, sub = [], None, None
    for line in path.read_text(encoding="utf8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            cid, name, phrase = [x.strip() for x in line[1:].split("|")]
            cur = {"id": cid, "group": cid, "name": name, "phrase": phrase, "raw": []}
            cats.append(cur)
            sub = None
            continue
        if line.startswith(">"):
            fields = [x.strip() for x in line[1:].split("|")]
            if len(fields) == 3:
                sub = {"id": fields[0], "group": cur["id"], "name": fields[1], "phrase": fields[2], "raw": []}
                cats.append(sub)
            else:
                sub = None
            continue
        for part in line.split(","):
            part = part.strip()
            if part:
                cur["raw"].append(part)
                if sub is not None:
                    sub["raw"].append(part)
    return cats


def build_vocab(d, freq: Freq):
    pat = re.compile(r"^[A-Za-zÄÖÜäöüß]+$")
    lemmas = defaultdict(set)
    for k in d:
        if not pat.match(k) or (len(k) >= 2 and k.isupper()):
            continue
        low = k.lower()
        if not (MIN_LEN <= len(low) <= MAX_LEN):
            continue
        lemmas[low].add(d[k])
    words = {}
    for low, lems in lemmas.items():
        own = freq.token(low)
        if own < MIN_OWN_ZIPF:
            continue
        eff = own
        for lem in lems:
            eff = max(eff, freq.token(lem.lower()))
        words[low] = eff
    return words


def encode_words(sorted_words):
    out, prev = [], ""
    for w in sorted_words:
        p = 0
        lim = min(len(prev), len(w), len(PREFIX_CHARS) - 1)
        while p < lim and prev[p] == w[p]:
            p += 1
        out.append(PREFIX_CHARS[p] + w[p:])
        prev = w
    return "".join(out)


def build_pools(words):
    def keep(pool, test):
        seen, res = set(), []
        for v in pool:
            if v in seen:
                continue
            seen.add(v)
            c = sum(1 for w in words if test(w, v))
            if c >= MIN_POOL_COUNT:
                res.append(v)
        return res

    return {
        "s": keep(START_POOL, lambda w, v: w.startswith(v)),
        "e": keep(END_POOL, lambda w, v: w.endswith(v)),
        "h": keep(HAS_POOL, lambda w, v: v in w),
    }


def build_categories(cats, d, freq: Freq):
    displays = set()
    parsed = []
    for c in cats:
        entries = []
        for raw in c["raw"]:
            m = re.search(r"\^([0-9.]+)$", raw)
            override = float(m.group(1)) if m else None
            if m:
                raw = raw[: m.start()]
            parts = [p.strip() for p in raw.split("=") if p.strip()]
            entries.append((parts[0], parts[1:], override))
            displays.update(parts)
            if c["id"] == "berufe":
                displays.add(parts[0] + "in")
        parsed.append((c, entries))

    # Formen, deren Grundform ein Eintrag ist (Mehrzahl, Genitiv ...)
    forms_of = defaultdict(list)
    for k in d:
        lem = d[k]
        if lem in displays:
            forms_of[lem].append(k)

    out, report = [], {}
    for c, entries in parsed:
        seen_norm, items, zero = set(), [], []
        for display, manual, override in entries:
            n = norm(display)
            if not n or n in seen_norm:
                continue
            forms = [display] + manual
            if c["id"] == "berufe":
                fem = display + "in"
                forms.append(fem)
                if display.endswith("mann"):
                    forms.append(display[:-4] + "frau")
                forms += forms_of.get(fem, [])
            for f in [display] + manual:
                forms += forms_of.get(f, [])
                for suf in ("n", "en", "e", "s", "es", "er", "nen"):   # Mehrzahl, die simplemma nicht auf die Grundform zurückführt ("Eichen")
                    cand = f + suf
                    if cand in d and d[cand] in (f, cand):
                        forms.append(cand)
            aliases, zs = [], []
            for f in forms:
                fn = norm(f)
                if fn and fn != n and fn not in seen_norm and fn not in aliases:
                    aliases.append(fn)
                zs.append(freq.text(f))
            z = override if override is not None else max(zs)
            if z == 0.0:
                zero.append(display)
            seen_norm.add(n)
            seen_norm.update(aliases)
            items.append("%s|%d|%s" % (display, quantize(z), " ".join(aliases)))
        out.append({"id": c["id"], "g": c["group"], "name": c["name"], "phrase": c["phrase"], "e": items})
        report[c["id"]] = (len(items), zero)
    return out, report


def make_fragment(html: str) -> str:
    """Entfernt Dokument-Rahmen und Meta-Tags (liefert die Plattform beim Veröffentlichen selbst)."""
    drop = (
        re.compile(r"^\s*<!doctype html>\s*$", re.I),
        re.compile(r"^\s*</?html[^>]*>\s*$", re.I),
        re.compile(r"^\s*</?head>\s*$", re.I),
        re.compile(r"^\s*</?body[^>]*>\s*$", re.I),
        re.compile(r'^\s*<meta charset[^>]*>\s*$', re.I),
        re.compile(r'^\s*<meta name="viewport"[^>]*>\s*$', re.I),
    )
    return "\n".join(l for l in html.splitlines() if not any(p.match(l) for p in drop)) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent / "index.html"))
    ap.add_argument("--artifact-dir")
    ap.add_argument("--data-out", help="Daten zusätzlich als JSON-Datei schreiben")
    args = ap.parse_args()

    freq = Freq()
    d = DefaultDictionaryFactory().get_dictionary("de")
    print("Wörterbuch:", len(d), "Wortformen", file=sys.stderr)

    eff = build_vocab(d, freq)
    sorted_words = sorted(eff)
    print("Wortschatz:", len(sorted_words), "Wörter", file=sys.stderr)

    pools = build_pools(sorted_words)
    print("Vorgaben:", {k: len(v) for k, v in pools.items()}, file=sys.stderr)

    cats, report = build_categories(parse_categories(HERE / "categories.txt"), d, freq)
    for cid, (n, zero) in report.items():
        print(f"  {cid}: {n} Einträge, ohne Häufigkeitsdaten: {len(zero)}", file=sys.stderr)
        if zero:
            print("     ", ", ".join(zero), file=sys.stderr)

    data = {
        "v": 1,
        "built": date.today().isoformat(),
        "n": len(sorted_words),
        "w": encode_words(sorted_words),
        "z": "".join(ALPHABET[quantize(eff[w])] for w in sorted_words),
        "p": pools,
        "c": cats,
    }
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    print("Daten: %.2f MB" % (len(data_json.encode("utf8")) / 1e6), file=sys.stderr)

    template = (HERE / "template.html").read_text(encoding="utf8")
    marker = "/*__DATA__*/"
    if marker not in template:
        sys.exit("Platzhalter /*__DATA__*/ fehlt in template.html")

    Path(args.out).write_text(template.replace(marker, data_json), encoding="utf8")
    print("geschrieben:", args.out, file=sys.stderr)

    if args.data_out:
        Path(args.data_out).write_text(data_json, encoding="utf8")
    if args.artifact_dir:
        adir = Path(args.artifact_dir)
        adir.mkdir(parents=True, exist_ok=True)
        (adir / "edelwort-data.json").write_text(data_json, encoding="utf8")
        (adir / "edelwort.html").write_text(make_fragment(template.replace(marker, "")), encoding="utf8")
        print("Artifact-Dateien in", adir, file=sys.stderr)


if __name__ == "__main__":
    main()
