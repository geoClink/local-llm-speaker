// Pro leagues first, so "Detroit" finds a pro team before a college one.
const leagues = [
    { sport: "football", league: "nfl" },
    { sport: "basketball", league: "nba" },
    { sport: "baseball", league: "mlb" },
    { sport: "hockey", league: "nhl" },
    { sport: "football", league: "college-football" },
    { sport: "basketball", league: "mens-college-basketball" },
    { sport: "baseball", league: "college-baseball" }
]

const BASE = "https://site.api.espn.com/apis/site/v2/sports"
const teamCache = {}

async function getTeams(sport, league) {
    const key = `${sport}/${league}`
    if (!teamCache[key]) {
        const res = await fetch(`${BASE}/${key}/teams?limit=1000`)
        const data = await res.json()
        teamCache[key] = (data.sports?.[0]?.leagues?.[0]?.teams || []).map(t => t.team)
    }
    return teamCache[key]
}

const lower = s => (s || "").toLowerCase()

// Strongest match first, across every league, so "Detroit Red Wings" finds the
// Red Wings (not the first "Detroit" team) and "Michigan Wolverines" finds Michigan.
const passes = [
    (t, q) => lower(t.displayName) === q || lower(t.abbreviation) === q,
    (t, q) => lower(t.name) === q || lower(t.shortDisplayName) === q,
    (t, q) => lower(t.displayName).includes(q),
    (t, q) => q.includes(lower(t.displayName)),
    (t, q) => t.name && q.includes(lower(t.name))
]

async function findTeam(query) {
    const q = lower(query).trim()
    const all = []
    for (const { sport, league } of leagues) {
        for (const team of await getTeams(sport, league)) all.push({ sport, league, team })
    }
    for (const pass of passes) {
        const hit = all.find(({ team }) => pass(team, q))
        if (hit) return hit
    }
    return null
}

const score = c => c.score?.displayValue ?? c.score ?? "?"
const day = iso => new Date(iso).toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" })

function describe(event) {
    const comp = event.competitions[0]
    const line = comp.competitors.map(c => `${c.team.displayName} ${score(c)}`).join(" - ")
    const series = comp.series?.summary ? ` Series: ${comp.series.summary}.` : ""
    if (comp.status.type.state === "in") {
        return `Live now: ${line}, ${comp.status.type.shortDetail}.${series}`
    }
    const winner = comp.competitors.find(c => c.winner)
    const result = winner ? ` ${winner.team.displayName} won.` : ""
    return `Final on ${day(event.date)}: ${line}.${result}${series}`
}

// Uses the team's schedule rather than today's scoreboard, so "last night" and
// "last week" questions find the game even when the team isn't playing today.
async function getScore(team) {
    if (!team) return "Which team?"
    try {
        const hit = await findTeam(team)
        if (hit) {
            const { sport, league, team: found } = hit
            const url = `${BASE}/${sport}/${league}/teams/${found.id}/schedule`
            let events = (await (await fetch(url)).json()).events || []
            // Between the regular season and the postseason ESPN can return an
            // empty schedule; fall back to the regular season (seasontype 2).
            if (!events.length) events = (await (await fetch(`${url}?seasontype=2`)).json()).events || []
            const live = events.find(e => e.competitions[0].status.type.state === "in")
            const played = events.filter(e => e.competitions[0].status.type.completed)
            const next = events.find(e => e.competitions[0].status.type.state === "pre")

            const parts = []
            if (live) parts.push(describe(live))
            else if (played.length) parts.push(describe(played[played.length - 1]))
            if (next) parts.push(`Next: ${next.name} on ${day(next.date)}.`)
            return parts.length ? parts.join(" ") : `No recent ${found.displayName} games found.`
        }
        return `I couldn't find a team called ${team}.`
    } catch {
        return "Could not reach sports service."
    }
}

module.exports = { getScore }
