import json, urllib.request, datetime

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def nba():
    base = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
    out, days = [], 0
    for back in range(10):
        day = datetime.date.today() - datetime.timedelta(days=back)
        events = get(f"{base}scoreboard?dates={day:%Y%m%d}").get("events", [])
        events = [e for e in events if e["status"]["type"]["completed"]]
        for e in events:
            d = get(f"{base}summary?event={e['id']}")
            comp = d["header"]["competitions"][0]["competitors"]
            score = {c["id"]: int(c["score"]) for c in comp}
            home = next(c["id"] for c in comp if c["homeAway"] == "home")
            teams = []
            for t in sorted(d["boxscore"]["players"], key=lambda t: t["team"]["id"] != home):
                block, players = t["statistics"][0], []
                for a in block["athletes"]:
                    if a.get("didNotPlay") or not a.get("stats"):
                        continue
                    s = dict(zip(block["keys"], a["stats"]))
                    num = lambda k: int(s[k])
                    pair = lambda k: [int(x) for x in s[f"{k}Made-{k}Attempted"].split("-")]
                    fgm, fga = pair("fieldGoals")
                    ftm, fta = pair("freeThrows")
                    pir = (num("points") + num("rebounds") + num("assists") + num("steals") + num("blocks")
                           - (fga - fgm) - (fta - ftm) - num("turnovers") - num("fouls"))
                    players.append(dict(img=(a["athlete"].get("headshot") or {}).get("href"), n=a["athlete"]["displayName"], pts=num("points"), reb=num("rebounds"),
                                        ast=num("assists"), pm=num("plusMinus"), pir=pir,
                                        min=s["minutes"], stl=num("steals"), blk=num("blocks"), tov=num("turnovers"),
                                        fgm=fgm, fga=fga, m3=pair("threePointFieldGoals")[0], a3=pair("threePointFieldGoals")[1], ftm=ftm, fta=fta))
                teams.append(dict(logo=t["team"].get("logo"), n=t["team"]["displayName"], s=score[t["team"]["id"]], p=players))
            out.append(dict(date=day.isoformat(), teams=teams))
        days += bool(events)
        if days == 3:
            break
    return out

def euroleague():
    now = datetime.date.today()
    season = f"E{now.year if now.month >= 8 else now.year - 1}"
    res = get(f"https://api-live.euroleague.net/v2/competitions/E/seasons/{season}/games")
    games = [g for g in (res.get("data", []) if isinstance(res, dict) else res) if g.get("played")]
    day = lambda g: (g.get("utcDate") or g.get("date"))[:10]
    recent = sorted({day(g) for g in games})[-3:]
    fotos = {}
    for year in range(int(season[1:]), int(season[1:]) - 3, -1):
        try:
            res = get(f"https://api-live.euroleague.net/v2/competitions/E/seasons/E{year}/people")
            for x in (res.get("data", []) if isinstance(res, dict) else res):
                person = x.get("person") or {}
                pics = x.get("images") or person.get("images") or {}
                url = pics.get("headshot") or pics.get("action")
                if url:
                    fotos.setdefault(str(person.get("code", "")).strip().lstrip("P"), url)
        except Exception as e:
            print("Fotos", year, "falharam:", repr(e))
    print("Fotos da Euroliga:", len(fotos))
    out = []
    for g in games:
        if day(g) not in recent:
            continue
        code = g.get("gameCode") or g.get("code")
        box = get(f"https://live.euroleague.net/api/Boxscore?gamecode={code}&seasoncode={season}")
        teams = []
        for side, t in zip(("local", "road"), box["Stats"]):
            players = [dict(img=fotos.get(str(p.get("Player_ID", "")).strip().lstrip("P")), n=p["Player"], pts=p["Points"], reb=p["TotalRebounds"], ast=p["Assistances"],
                            pm=p.get("Plusminus"), pir=p["Valuation"],
                            min=p.get("Minutes"), stl=p.get("Steals"), blk=p.get("BlocksFavour"), tov=p.get("Turnovers"),
                            fgm=(p.get("FieldGoalsMade2") or 0) + (p.get("FieldGoalsMade3") or 0),
                            fga=(p.get("FieldGoalsAttempted2") or 0) + (p.get("FieldGoalsAttempted3") or 0),
                            m3=p.get("FieldGoalsMade3"), a3=p.get("FieldGoalsAttempted3"),
                            ftm=p.get("FreeThrowsMade"), fta=p.get("FreeThrowsAttempted"))
                       for p in t["PlayersStats"] if str(p.get("Minutes")).strip() not in ("DNP", "None", "")]
            teams.append(dict(logo=(g[side]["club"].get("images") or {}).get("crest"), n=g[side]["club"]["name"], s=g[side]["score"], p=players))
        out.append(dict(date=day(g), teams=teams))
    print("Sem foto:", sorted({p["n"] for m in out for t in m["teams"] for p in t["p"] if not p["img"]}))
    return out

data = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat()}
for name, fn in (("NBA", nba), ("Euroliga", euroleague)):
    try:
        data[name] = fn()
    except Exception as e:
        print(name, "falhou:", repr(e))
        data[name] = None
if data["NBA"] is None and data["Euroliga"] is None:
    raise SystemExit("Nenhuma fonte respondeu")
json.dump(data, open("data.json", "w"), ensure_ascii=False)
