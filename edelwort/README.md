# Edelwort

Ein tägliches Wortspiel im Stil von Krillion: Sieben Aufgaben, 25 Sekunden pro Aufgabe. Je seltener deine Antwort in deutschen Texten vorkommt, desto mehr Punkte und desto tiefer dein Fund.

**Spielen:** [`index.html`](index.html) im Browser öffnen. Spielcode, Wörterbuch und Kategorien stecken in dieser einen Datei. Es braucht keinen Server. Nur die Schriften kommen von Google Fonts, ohne sie nimmt der Browser Ersatzschriften.

## Regeln

- Jeden Tag gibt es 7 Aufgaben, für alle gleich (nach lokalem Datum). Eine Aufgabe ist entweder eine Kategorie („Nenne einen Vogel“, „Nenne eine Hauptstadt, die mit C beginnt“) oder ein Wort mit Vorgabe („beginnt mit SCH“, „mindestens 11 Buchstaben“).
- Nicht erkannte Antworten kosten nichts, solange die Zeit läuft. Ä, Ö, Ü und ß dürfen als ae, oe, ue und ss getippt werden. Ein Wort zählt pro Tag nur einmal.
- Die Punkte kommen aus der Häufigkeit des Wortes. Jede Fundstufe ist eine Zehnerpotenz:

| Stufe   | Häufigkeit in deutschen Texten     | Punkte |
|---------|------------------------------------|--------|
| Geröll  | häufiger als 1 von 10.000 Wörtern  | 10–24  |
| Kupfer  | 1 von 10.000 bis 1 von 100.000     | 25–49  |
| Silber  | 1 von 100.000 bis 1 von 1 Mio.     | 50–74  |
| Gold    | 1 von 1 Mio. bis 1 von 10 Mio.     | 75–89  |
| Diamant | seltener als 1 von 10 Mio.         | 90–100 |

- Jeder Punkt entspricht 10 m Tiefe. Das Maximum sind 700 Punkte und 7.000 m. Oben im Bild sinkt dabei ein Tauchboot: Mit jeder Antwort geht es tiefer, das Wasser wird dunkler, in der Tiefe geht der Scheinwerfer an, und am Ende läuft die ganze Fahrt noch einmal ab. Wer im Betriebssystem „Bewegung reduzieren“ eingestellt hat, sieht die Werte ohne Animation.
- **Runde beenden** bricht die Runde ab (zur Sicherheit zweimal tippen). In der Tages- und in der Übungsrunde zählen die übrigen Aufgaben dann 0 Punkte.
- **Unendlich-Modus:** immer neue Aufgaben, bis du die Runde beendest oder dreimal hintereinander nichts findest. Er zählt nicht für Serie und Statistik der Tagesrunde. Gespeichert wird nur der Rekord.
- **Darstellung:** Das Symbol oben rechts wechselt zwischen automatisch (folgt dem System), hell und dunkel und merkt sich die Wahl.
- Spielstand, Statistik und Serie liegen im `localStorage` des Browsers. Übungsrunden (zufällige Aufgaben) zählen nicht für die Statistik. Unter „Statistik“ lässt sich der Spielstand löschen, etwa um das Tagesrätsel noch einmal zu testen.

## Neu bauen

`index.html` wird aus den Quellen in `src/` erzeugt:

```bash
pip install wordfreq simplemma
python3 src/build.py
```

| Datei | Inhalt |
|-------|--------|
| `src/template.html` | Spielcode (HTML, CSS, JavaScript) mit Platzhalter für die Daten |
| `src/categories.txt` | Handgepflegte Kategorien, Unterkategorien und Schreibweisen |
| `src/build.py` | Wortschatz und Häufigkeiten berechnen, alles zu `index.html` zusammensetzen |

`python3 src/build.py --artifact-dir DIR` schreibt zusätzlich ein Fragment ohne Daten und die Datei `edelwort-data.json`. Das Spiel lädt sie dann über `fetch()`, wenn das Dokument keine eingebetteten Daten enthält.

## Kategorien erweitern

In `src/categories.txt` steht pro Kategorie eine Kopfzeile `@id | Name | Phrase`, danach die Einträge, durch Kommas getrennt. Mit `Eintrag=Alias` kommen weitere Schreibweisen dazu, mit `Eintrag^2.1` lässt sich die Seltenheit von Hand setzen. Mehrzahlformen ergänzt `build.py` aus dem Wörterbuch. Zeilen mit `> id | Name | Phrase` beginnen eine Unterkategorie, deren Einträge auch zur Oberkategorie gehören. Eine Kategorie braucht mindestens 40 Einträge, damit sie als Tagesaufgabe auftaucht, und für Aufgaben mit Anfangsbuchstaben mindestens 80.

Beim Bauen listet `build.py` pro Kategorie die Einträge, zu denen es keine Häufigkeitsdaten gibt. Das sind meist sehr seltene Wörter und gelten als „Diamant“, können aber auch Tippfehler sein.

## Daten und Lizenzen

- Wörterbuch und Grundformen: [simplemma](https://github.com/adbar/simplemma) (MIT, die Sprachdaten stammen aus mehreren Quellen mit eigenen Lizenzen).
- Häufigkeiten: [wordfreq](https://github.com/rspeer/wordfreq) (Apache-2.0, die Daten stehen u. a. unter CC BY-SA 4.0 und gehen auf Wikipedia, Untertitel, Bücher, Nachrichten und Webtexte zurück).

In `index.html` stecken daraus abgeleitete Wortlisten mit gerundeten Häufigkeiten. Wer die Seite weitergibt, sollte die Lizenzen der beiden Pakete prüfen. Die Kategorie-Listen sind eigene Arbeit und wurden von Hand zusammengestellt, fehlende Einträge lassen sich leicht ergänzen.
