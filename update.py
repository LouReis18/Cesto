import json, urllib.request, datetime

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nba.com/", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def nba():
    base = "https://cdn.nba.com/static/json/"
    days = get(base + "staticData/scheduleLeagueV2.json")["leagueSchedule"]["gameDates"]
    done = [[g for g in d["games"] if g["gameStatus"] == 3] for d in days]
    out = []
    for games in [x for x in done if x][-3:]:
        for g in games:
            b = get(f"{base}liveData/boxscore/boxscore_{g['gameId']}.json")["game"]
            teams = []
            for t in (b["homeTeam"], b["awayTeam"]):
                players = []
                for p in t["players"]:
                    if p.get("played") != "1":
                        continue
                    s = p["statistics"]
                    pir = (s["points"] + s["reboundsTotal"] + s["assists"] + s["steals"] + s["blocks"] + s["foulsDrawn"]
                           - (s["fieldGoalsAttempted"] - s["fieldGoalsMade"]) - (s["freeThrowsAttempted"] - s["freeThrowsMade"])
                           - s["turnovers"] - s["blocksReceived"] - s["foulsPersonal"])
                    players.append(dict(n=p["name"], pts=s["points"], reb=s["reboundsTotal"], ast=s["assists"], pm=int(s["plusMinusPoints"]), pir=pir))
                teams.append(dict(n=t["teamCity"] + " " + t["teamName"], s=t["score"], p=players))
            out.append(dict(date=b["gameEt"][:10], teams=teams))
    return out

def euroleague():
    now = datetime.date.today()
    season = f"E{now.year if now.month >= 8 else now.year - 1}"
    res = get(f"https://api-live.euroleague.net/v2/competitions/E/seasons/{season}/games")
    games = [g for g in (res.get("data", []) if isinstance(res, dict) else res) if g.get("played")]
    day = lambda g: (g.get("utcDate") or g.get("date"))[:10]
    recent = sorted({day(g) for g in games})[-3:]
    out = []
    for g in games:
        if day(g) not in recent:
            continue
        code = g.get("gameCode") or g.get("code")
        box = get(f"https://live.euroleague.net/api/Boxscore?gamecode={code}&seasoncode={season}")
        teams = []
        for side, t in zip(("local", "road"), box["Stats"]):
            players = [dict(n=p["Player"], pts=p["Points"], reb=p["TotalRebounds"], ast=p["Assistances"],
                            pm=p.get("Plusminus"), pir=p["Valuation"])
                       for p in t["PlayersStats"] if str(p.get("Minutes")).strip() not in ("DNP", "None", "")]
            teams.append(dict(n=g[side]["club"]["name"], s=g[side]["score"], p=players))
        out.append(dict(date=day(g), teams=teams))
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
