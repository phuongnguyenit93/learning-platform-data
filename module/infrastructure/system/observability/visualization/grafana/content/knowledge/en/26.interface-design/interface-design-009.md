# Designing for Small Screens, Wallboards, and Presentation Mode

## 1. Why One Dashboard Cannot Be Optimal for Every Screen

A Grafana dashboard may be opened on a phone when an engineer receives an alert, on a large wall display in an operations center (NOC/SOC), or during an incident review meeting. All three scenarios use the same metrics, logs, and traces yet **differ completely in viewing distance, attention span, and next actions**.

- **Phone or narrow screen:** one person viewing up close, interacting by touch, usually needing to answer one urgent question and open details afterward.
- **Operations desk / wallboard:** multiple people standing or sitting meters away, almost never interacting; needing to recognize abnormal states within seconds.
- **Presentation mode:** a presenter guiding an audience through an ordered narrative, needing clear figures, unambiguous takeaways, and consistent time context.

You should not take a multi-column desktop dashboard, toggle fullscreen, and treat it as a finished TV design. Conversely, a wallboard made only of giant status tiles cannot support inspecting detailed logs, traces, or latency distributions on a phone.

In the **Interface Design** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents. This lesson focuses on **translating the same observability objective into layouts suited to each display context**, without altering data meaning merely to make charts look pretty.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish the goals of **mobile**, **wallboard**, and **presentation** views.
2. Design information hierarchy around operational questions and viewing distance.
3. Arrange panels, rows, variables, legends, tables, and links so content stays readable on narrow screens.
4. Build wallboards showing error/latency/traffic signals while verifying data freshness and unknown states.
5. Prepare dashboards for **kiosk/fullscreen** and **playlists** where supported by your Grafana version.
6. Distinguish query time range, refresh interval, browser refresh, and data retention.
7. Select visualizations suited to metrics, logs, and traces while keeping raw logs/traces off public wallboards.
8. Control query cost, series counts, panel load, and continuous-display performance.
9. Maintain contrast, consistent terminology, units, accessibility, security, and access permissions.
10. Test on real devices and establish acceptance criteria across all three contexts.

> **Core Principle:** Optimize design around **the decision the viewer needs to make**, rather than pixel counts or how many panels fit on the screen.

## 2. Classifying the Three Usage Contexts

| Criterion | Small Screen | Operations Wallboard / NOC | Presentation Mode |
|---|---|---|---|
| Viewers | One engineer handling an incident | Multiple operators across positions | Presenter and audience |
| Distance | Close, arm's reach | Typically several meters away | Often distant, room-dependent |
| Device | Phone, small tablet, narrow laptop window | TV, video wall, kiosk, mounted workstation | Projector, conference TV, screen share |
| Interaction | Touch, scroll, drilldown | Minimal, continuous passive monitoring | Driven along the speaker's narrative |
| Reading time | Seconds to minutes | Repeated 1–5 second glances for status | Paced with presentation |
| Priority | Exact question, minimal taps | Overall state, anomalies, fresh data | Core message, context, comparison |
| Suitable content | Stats, key trends, short lists, links | SLIs, per-service status, traffic, latency, freshness | 1–3 focused charts per topic |
| Unsuitable content | 30-column tables, huge legends | Endless raw logs, interactive Explore panes | Uncontrolled live streams, tiny-font tables |
| Time handling | Clear time picker | Relative range + sensible refresh | Absolute range/snapshot for stability |
| Risk | Fat-finger taps, clipped text | Stale data misread as “system healthy” | Numbers shifting mid-presentation |

These are design tendencies, not rigid laws. A desk-mounted tablet may need desktop-like interactivity; a specialized NOC monitor may show deeper detail. Always identify **actual viewers, actions, and environment**.

### 2.1. Three Opening Questions

Before designing, document:

1. **Who is viewing?** On-call SRE, incident commander, platform admin, product manager, or someone unfamiliar with internal jargon?
2. **What must they know in the first few seconds?** “Are errors spiking?”, “Which service is affected?”, “Did it recover after rollout?”.
3. **What can they do upon spotting an anomaly?** Tap to open Explore, page on-call, switch dashboards, or pause the slide to explain.

### 2.2. Three Levels of Detail

A helpful model:

- **Glance (overview):** status, impact scale, last update time;
- **Diagnose (breakdown):** service, route, pod, region, latency percentiles, traffic;
- **Investigate (evidence):** logs, trace details, exemplars, annotations, and runbooks.

You do not have to cram all three levels onto one screen. Wallboards prioritize glance; phones prioritize glance plus one-tap paths to diagnose; desktop/Explore handles deep investigation.

```mermaid
flowchart TD
    A[Symptoms<br/>Errors, latency, data freshness]
    B[Scope<br/>Service, route, pod, region]
    C[Evidence<br/>Logs, traces, exemplars]
    D[Action<br/>Runbook, recovery verification]
    A --> B --> C --> D
    E[Small screen<br/>A + link to B/C] -.-> A
    F[Wallboard<br/>A + key parts of B] -.-> A
    G[Presentation<br/>A then B/C by story] -.-> A
```

## 3. Design from Questions Instead of Panel Counts

A checkout transaction dashboard can revolve around these questions:

1. **Is the HTTP 5xx ratio breaching target?**
2. **Is p95 latency rising?**
3. **What is requests/second, and is traffic rising or falling?**
4. **Which service/route is primarily affected?**
5. **Has the latest data actually arrived?**
6. **Which logs/traces warrant further investigation?**

Across devices, **the questions stay constant**, while layout and detail density adapt.

| Question | Mobile | Wallboard | Presentation |
|---|---|---|---|
| 5xx ratio | Stat + short trend | Large status tile + time series | Before/after change chart |
| p95 latency | Stat/line with clear unit | Time series with prominent threshold | Main trend with deploy annotation |
| Traffic | Simple line | Line to contextualize error ratio | Single traffic context chart |
| Affected service | Short 3–5 row table + link | Top 5 or critical service group | Impact-sorted Bar chart |
| Freshness | Timestamp/last sample | Last update + explicit status | Snapshot timestamp noted |
| Logs/traces | Button to open Explore | Summary count + runbook | One curated illustrative example |

### 3.1. Visual Hierarchy

On-call engineers should scan in order: **status and impact scale → trend → details**. When too many panels share identical sizes, viewers must guess what matters.

You can layer tiers:

- Top zone: 2–4 decisive KPIs/SLIs;
- Middle zone: traffic, error, and latency trends;
- Lower zone: service/route/pod breakdowns and investigation links.

There is no magic “4 KPIs” rule for every system; choose signals that genuinely trigger action. If 12 metrics all flash red, on-call struggles to find the highest-impact symptom.

### 3.2. Metrics Must Carry Context

A Stat saying `p95 = 0.62` does not clarify seconds vs. milliseconds. A Stat saying `Error = 2.3` does not clarify requests/second vs. %. At any screen size, include:

- Title stating quantity and scope;
- Appropriate field unit and decimals;
- Thresholds grounded in SLOs/operational rules;
- Time range or rolling window;
- Clear separation between **No data** and **true 0**.

When enlarging fonts for TVs, never clip units or status labels—both matter more than decoration.

## 4. Grafana Layouts and Controlling Responsiveness

### 4.1. Dashboard Grids Are Layouts, Not Mobile Guarantees

Grafana arranges panels using layout mechanisms that vary by version, such as grids, rows, tabs, or newer layout modes. Traditional grids represent panel widths/positions in grid units; how panels reflow on narrow viewports **depends on version, layout mode, and visualization**.

Never assume panels will always stack into a single column in your intended order. Test on **actual viewports or responsive emulators** after saving; row order, panel positioning, and repeated panels can behave unexpectedly.

### 4.2. Design Self-Contained Information Blocks

Every panel should remain understandable when stretched full-width on a phone. Avoid a panel titled `Errors` that forces viewers to check an adjacent `Requests` panel to know the denominator; if two panels explain one question, clarify each panel's title/description independently.

A self-contained block needs:

1. Self-explanatory title;
2. One primary visualization;
3. Necessary units and legends;
4. Freshness or time context;
5. Next-step action link.

### 4.3. Rows and Tabs by Priority

Rows can group **Service Health**, **Probable Causes**, and **Logs and Traces**. Collapsing a row must never hide decisive metrics such as error ratio and p95. Tabs fit interactive desktop or operator monitors well; yet on hands-free kiosks, data inside unselected tabs may go unnoticed.

Availability of rows/tabs and layout behavior varies by Grafana version. Build using your deployed version's actual features; when shipping dashboards-as-code, validate JSON schema and rendering after import.

### 4.4. Prototype Layouts

```text
Desktop 16:9 / Workstation
┌───────────────────────┬─────────────────────────┐
│ HTTP 5xx ratio        │ p95 latency             │
├───────────────────────┴─────────────────────────┤
│ Request rate + error ratio over time            │
├───────────────────────┬─────────────────────────┤
│ Top failing services  │ Top slow routes         │
├───────────────────────┴─────────────────────────┤
│ Links: logs, traces, runbook                    │
└─────────────────────────────────────────────────┘

Portrait Mobile
┌──────────────────────────────┐
│ 5xx ratio                    │
├──────────────────────────────┤
│ p95 latency                  │
├──────────────────────────────┤
│ Request rate                 │
├──────────────────────────────┤
│ Top affected service         │
├──────────────────────────────┤
│ Investigate: Logs / Trace    │
└──────────────────────────────┘
```

This diagram shows **information flow**, not a guarantee that Grafana reflows automatically into this exact stack. If mobile use is critical, verify live rendering or maintain a **dedicated mobile dashboard** instead of relying purely on auto-reflow.

### 4.5. When to Create Separate Dashboards

Keep **one responsive dashboard** when devices share audience, questions, and detail level. Create separate **Mobile / Wallboard / Investigation** dashboards when:

- Panel ordering needs to diverge sharply;
- Wallboard shows overview only while desktop requires wide tables;
- Kiosk locks variables without interactive changes;
- Phones/tablets need multi-level link navigation;
- Presentations require controlled snapshots/storytelling.

Share underlying query concepts, SLI definitions, alert rules, and datasource provisioning so variants never calculate numbers differently. “Different layout” must never mean “different error-ratio definition”.

## 5. Designing for Phones and Narrow Screens

### 5.1. Put the First Decision at the Top of the Screen

Phones display very few panels in the initial viewport. An on-call engineer may open an alert link while commuting. Prioritize:

1. Service name and environment;
2. Error ratio / availability;
3. p95 latency or critical SLO indicator;
4. Whether data is fresh;
5. Links to logs/traces/runbooks.

Never force on-call to scroll past rows of CPU, disk, and network graphs before seeing the 5xx rate of the alerting service.

### 5.2. One Primary Question per Panel

On narrow screens:

- One large Stat beats four cramped Stats;
- One focused Time series beats many overlapping lines;
- A concise 3–5 column table beats a 20-column table;
- Provide a button/link to open Explore for full debugging;
- Avoid half-screen panels whose legend consumes the entire height.

### 5.3. Choose Visualizations for Available Area

| Visualization | Fits Mobile When | Must Verify |
|---|---|---|
| **Stat** | One key metric with unit/threshold | Text, unit, No data, and timestamp |
| **Time series** | A few trend lines | Tick labels, tooltips, legends, time range |
| **Bar chart** | Top 3–5 items | Category names not clipped misleadingly |
| **Table** | Few columns, drilldown links | Horizontal scroll, column order, long cells |
| **Logs** | A few sample lines plus link | Long lines, timestamps, sensitive data |
| **Trace view** | One specific trace on tablet/desktop | Waterfall and span details too cramped? |
| **Geomap** | Location directly drives the decision | Overlapping pins/tooltips, zoom usability |
| **Node Graph** | Few nodes/edges with ample room | Dense graphs tangle and resist touch |

Any visualization ill-suited to phones can be replaced by a **“Open in Explore on larger screen” link** without losing investigative power.

### 5.4. Tables and Legends Must Prioritize Information

For a Table holding `service, cluster, namespace, route, status, value, timestamp, team, deployment`, ask which columns on-call actually needs first. Build a concise summary table:

| Service | 5xx Ratio | p95 |
|---|---:|---:|
| checkout | 2.4% | 720 ms |
| payment | 0.5% | 350 ms |
| catalog | 0.1% | 160 ms |

Hypothetical data. Add data links from rows/cells to detail views instead of squeezing every metadata column onto a tiny screen. **Hiding columns in the UI does not change source data or access permissions.**

### 5.5. Touch Screens

Touch targets must be large enough and spaced cleanly; general UI guidelines often cite around **44 × 44 CSS px** minimum touch targets, though Grafana controls depend on version and browser zoom. Test with your finger on a real device:

- Are variable dropdowns easy to open?
- Do tooltips block values when tapped?
- Can Table data links be tapped accurately?
- Are panel menus too tiny?
- Is repetitive horizontal scrolling required to read values?

Never assume desktop hover behaviors have touch equivalents; every decision-critical detail must be visible without hovering.

### 5.6. Portrait vs. Landscape

Portrait suits Stats and lists; landscape suits time series or trace waterfalls better, yet leaves very little vertical height. Test both orientations, including open virtual keyboards and browser toolbars.

### 5.7. Save Bandwidth and Battery

When mobile dashboards open over cellular links:

- Keep only essential panels;
- Avoid high-series queries;
- Avoid few-second auto-refresh when unnecessary;
- Avoid pulling unbounded raw logs/traces;
- Consider a lighter mobile variant with shorter ranges and fewer panels;
- Test on slow or flaky networks.

## 6. Designing for Operations Desks and Wallboards

### 6.1. A Wallboard Is a Status Board, Not a Debugging IDE

NOC displays may be read from several meters away. Operators must tell at a glance:

- Which service affects users;
- Severity level against defined criteria;
- When error/latency shifts began;
- Whether traffic volume validates the error ratio;
- Whether data is still fresh;
- Who should investigate or act next.

If you have to walk up to the TV, hover for tooltips, or open Query inspector to tell whether the system is failing, the wallboard has failed its mission.

### 6.2. At-a-Glance Layout

Suggested layout:

```text
┌───────────────────────────────────────────────────────────┐
│ CHECKOUT / PRODUCTION          14:30 ICT • data age 20s  │
├───────────────┬───────────────┬───────────────┬───────────┤
│ 5xx ratio     │ p95 latency   │ Request rate  │ No data?  │
│ 2.4% WARNING  │ 720 ms HIGH   │ 1.2k req/s    │ NONE      │
├───────────────────────────────┴───────────────────────────┤
│ Error ratio & p95: last 60 minutes, deploy markers        │
├───────────────────────────────┬───────────────────────────┤
│ Top 5 affected services       │ Top 5 slow routes         │
├───────────────────────────────┴───────────────────────────┤
│ Runbook / incident channel / on-call                      │
└───────────────────────────────────────────────────────────┘
```

Illustrative only; `WARNING` and `HIGH` must derive from real operational thresholds. Never infer overall system health solely from one service's CPU or latency.

### 6.3. Rules for Distant Viewing

- Emphasize **metric, unit, state, and service name**;
- Keep text short, avoiding cryptic abbreviations;
- Limit curves per chart;
- Avoid tiny illegible labels and legends;
- Leave breathing room between zones so eyes separate groups cleanly;
- Show timestamp/timezone/freshness prominently;
- Test from actual viewing distance—not merely laptop screenshots.

4K resolution does not make text easier to read from afar if CSS fonts/zoom remain small. Verify **physical display size, DPI scaling, brightness, glare, browser zoom, and distance**.

### 6.4. States Need Text Labels, Not Just Color

| State | Appropriate Display | Avoid |
|---|---|---|
| Normal | “Normal”, unit, threshold | Just a green tile |
| Warning | “Warning – 5xx 1.4%”, higher prominence | Turning green to yellow alone |
| Critical | “Critical – 5xx 5.2%” | Red alone without metric name |
| No traffic | “No traffic” when verified | “0% errors = healthy” |
| No data | “No data / unverified” | Turning into 0 |
| Stale data | “Last sample 12m ago” | Leaving old green state active |

These labels are **presentation conventions**, not Grafana alert rules. Paging and escalation require dedicated alerting and incident workflows; wallboards never replace notification systems.

### 6.5. Top N Instead of Every Object

Wallboards do not need every pod or all 200 routes. Consider showing:

- Top 5 services by error ratio *paired with traffic/request volume*;
- Top 5 routes by p95 *paired with volume*;
- Count of unready pods;
- Open incident count;
- Latest deployment marker and SLI response.

For ratios, watch the denominator carefully: 1 error out of 1 request is 100%, yet impacts far fewer users than 1,000 errors out of 10,000 requests. When ranking by ratio, include **request volume** or apply a justified denominator floor.

### 6.6. Displays Are Not the Sole Source of Truth

Kiosks can drop network connections, freeze browsers, or lose datasource access. Operators must never treat a frozen screen as live truth. Include health cues for:

- Metric/scrape freshness;
- Last dashboard refresh time;
- Datasource connectivity status;
- Independent alerting via Grafana Alerting/Alertmanager or team tooling;
- Fallback runbook when displays go dark.

## 7. Designing for Presentations and Meetings

### 7.1. Guided Storytelling

In an incident review meeting, the goal is not continuous monitoring of every SLI—it is **demonstrating a timeline with evidence**:

1. What was the normal baseline before the incident?
2. When did error ratio/p95 begin rising?
3. Which services/regions were affected?
4. Which deployment/annotation coincided?
5. What did logs/traces confirm?
6. Following mitigation, how well did metrics recover?

This sequence can map across dashboards/tabs or presentation slides rather than one giant dashboard.

### 7.2. One Core Message per Screen

Examples:

- **“5xx ratio rose following the 14:05 rollout”** → 5xx Time series with deploy annotation and traffic;
- **“Impact concentrated in checkout v2”** → Bar chart comparing service/version;
- **“Slow payment span in representative trace”** → Selected Trace view;
- **“After rollback, p95 returned to pre-change baseline”** → Pre/post rollback Time series.

Titles should state the takeaway, yet never claim “rollout caused the failure” purely from timestamp proximity; confirm causality with logs/traces/deploy evidence.

### 7.3. Live vs. Snapshot

| Presentation Mode | When Appropriate | Risks |
|---|---|---|
| **Live Grafana** | Real-time operations sync | Shifting numbers, refresh/network glitches, drifting timestamps |
| **Dashboard absolute range** | Reviewing a known past incident | Data may backfill or change via retention/downsampling |
| **Verified screenshot/snapshot** | Reports needing stable reproducibility | Goes stale; must record source and capture time |
| **Playlist** | Rotating dashboards on NOC displays | Viewers may miss panels between rotations |

In postmortems, record **exact absolute time range, timezone, datasource, and capture timestamp**. Never leave “Current” on a screenshot taken yesterday.

### 7.4. Viewers Cannot Interact Like the Presenter

During screen shares:

- Never hide essential details inside hover tooltips;
- Never scroll wide/tall tables in front of an audience;
- Pre-configure variable filters and queries beforehand;
- Trim legends or split crowded line charts;
- Disable auto-refresh if shifting axes distract while explaining;
- Plan pauses on key charts for questions.

### 7.5. Kiosk Is Not Presentation Design

**Grafana kiosk mode** primarily hides navigation sidebars/top bars to maximize canvas area; **browser fullscreen** hides browser/OS chrome; **playlists** cycle dashboards on a timer. Effective presentation still demands deliberate **layout, pacing, and context**, not just toggling fullscreen.

## 8. Typography, Labels, Colors, and Readability Across Distances

### 8.1. Test on Real Hardware Instead of Arbitrary Pixel Sizes

No single font size fits every TV and meeting room. A 16 CSS px panel title reads well on a laptop yet disappears from the back of a conference room. Test:

1. At live target zoom and resolution;
2. From the farthest expected viewing spot;
3. Under real room brightness/glare;
4. During No data or query error states;
5. With the longest service/route names;
6. While the dashboard refreshes.

If hard to read, reduce element count and enlarge **numbers, labels, and units** rather than cranking browser zoom until layouts break.

### 8.2. Semantically Stable Colors

Keep normal/warning/critical conventions uniform across your entire dashboard suite; never swap colors for decoration. With thresholds, verify:

- Thresholds match raw query units, not misread display text;
- Percentages use 0–1 vs. 0–100 properly;
- Light/dark contrast holds up;
- Text labels or icons accompany colors;
- No data/unknown never borrow “healthy” colors.

### 8.3. Number and Text Formatting

On number-heavy dashboards:

- Pick sensible decimals: `2.3%` rather than `2.347891%` unless required;
- Use consistent thousands separators;
- Preserve units: `req/s`, `ms`, `MiB`, `cores`;
- Avoid unexplained acronyms in titles;
- Verify date formats and timezones on projectors.

### 8.4. Minimalist Legends

When a Time series plots a few curves, legends should show distinguishing identifiers like route or service. With dozens of series, legends consume the plot area. On wallboards:

- Aggregate by service/region instead of per-pod on overviews;
- Split into Top N when comparing;
- Keep only meaningful legend entries;
- Put deep definitions in descriptions/runbooks;
- Never hide a legend just to pretend a noisy 20-line chart is readable.

## 9. Choosing Visualizations by Screen Function

### 9.1. Stat and Gauge

Stat fits “what is this key metric right now?”. Gauge/Bar gauge fits when a **value range is meaningful** with defined min/max/thresholds. Never set max=100 for CPU cores, RSS bytes, or latencies that do not live on a 0–100 scale.

A 0–100% Gauge works well for properly computed quota utilization; for p95 latency, pair with SLO thresholds and proper scales. On mobile, a clean text-backed Stat often beats a tiny Gauge dial.

### 9.2. Time Series

Time series works well for error ratio, p95, traffic, and resource trends. On wallboards/presentations:

- Cap series count;
- Pick clear line widths, axes, and thresholds;
- Share an axis only when units match;
- Avoid plotting CPU cores and latency ms on one axis;
- If dual axes are unavoidable, verify unit labels and legibility from afar.

### 9.3. Table and Bar Chart

Tables fit precise multi-field comparisons; Bar charts fit rankings. “Which route fails most?” presents faster via a bar chart than a 50-row table. Add volume/traffic columns when small request counts could skew ratios.

### 9.4. Logs, Trace View, and Node Graph

Raw logs are dense, verbose, hard to scan from afar, and may leak PII. Trace waterfalls require inspecting fine parent–child timing. Busy Node Graphs turn illegible quickly. Accordingly:

- **Mobile:** show only key log entries plus an Explore link; open specific traces when screen width permits.
- **Wallboard:** replace raw logs with error log counts/rates, found trace counts, or authorized links/QR codes; never stream raw potentially sensitive logs on public TVs.
- **Presentation:** show one vetted example log/trace with context rather than an endless live tail.

Remember: `level=error` log counts **differ** from failed HTTP requests, and one trace's duration **differs** from service-wide p95. Changing visualization never alters source semantics.

## 10. Time Range, Refresh, Data Freshness, and “Live” Status

### 10.1. Four Distinct Concepts

| Concept | Answers | Example |
|---|---|---|
| **Dashboard time range** | Over which span is data queried? | Last 1 hour, 14:00–15:00 |
| **Query evaluation / rolling window** | Over what window is each point computed? | `rate(metric[5m])` |
| **Refresh interval** | How often does Grafana re-run queries? | 30 seconds, 1 minute |
| **Data freshness / ingestion delay** | How recent is the newest observation? | Latest sample 2 minutes ago |

These **never substitute for one another**. A 5-second dashboard refresh with 1-minute Prometheus scrapes or a broken datasource still shows stale data. A Last 1h dashboard range does not turn `rate(metric[5m])` into a 1-hour average.

### 10.2. Match Refresh to Decision Speed

Illustrative policies (*examples, not mandatory defaults*):

| Context | Refresh Choice | Reason |
|---|---|---|
| Mobile opened from alert | Manual or 30–60s if monitoring | Saves battery and bandwidth; active debugging |
| NOC wallboard | 30–60s or matching SLI latency | Timely updates without hammering backends |
| Live status presentation | Slow enough to explain cleanly | Prevents charts jumping mid-sentence |
| Postmortem review | Absolute range, auto-refresh off | Holds timeline steady |

Base refresh on **scrape interval, ingestion latency, query cost, panel count, viewer count, and backend limits**. 1-second refresh across hundreds of panels and 10 TVs creates heavy load even when second-level granularity adds zero operational value.

### 10.3. Freshness Must Measure the Source, Not the Browser Clock

Showing a system clock reading “14:30” does not prove metrics arrived at 14:30. In Prometheus, one way to inspect age of the latest target sample is:

```promql
time() - timestamp(
  up{job="checkout"}
)
```

This illustrates **sample age for metric `up`** at evaluation time in seconds. Multiple targets produce multiple series; group or pick targets purposefully for wallboards. It does not guarantee all app metrics/logs/traces are fresh; check other datasources accordingly.

If a target stops reporting and goes stale/disappears, the query may return **No data** instead of an ever-rising age counter. Freshness panels must handle missing series and query errors, not just numeric age thresholds.

### 10.4. Timezones and Event Timestamps

A NOC may sit in Vietnam while services span global regions. Viewers need timestamp timezones, especially when correlating logs and deploys.

- Dashboards inherit org/browser timezone settings that may differ from UTC;
- Incident slides should explicitly state **UTC or Asia/Ho_Chi_Minh**;
- For absolute ranges, verify exact dates and DST transitions;
- When sharing screenshots across timezone teams, caption the timezone directly.

### 10.5. No Data, Error, Zero, and Stale

`HTTP 5xx = 0%` can appear when traffic hits 0 and a query forces zeros via fallback. Never manufacture a “green board” by replacing No data with 0.

Distinguish at least:

1. **Measured 0:** valid telemetry confirms true zero;
2. **No traffic:** zero valid requests in window;
3. **No data:** query returned empty or outside retention;
4. **Error:** datasource/query failed;
5. **Stale:** latest sample is too old for decisions.

On wallboards, states 3–5 require **Unverified / Signal Lost** labels—never normal green.

### 10.6. Presentations and Relative Time

A presentation using `Last 1h` shifts its window every refresh, changing numbers mid-discussion. For completed incidents, use **absolute From/To**, state the timezone, and pause auto-refresh. For live briefings, keep relative ranges while noting explicitly that numbers are live.

## 11. Grafana Kiosk Mode, Browser Fullscreen, and Playlists

### 11.1. Three Distinct Display Mechanisms

| Mechanism | Function | What It Does Not Do |
|---|---|---|
| **Grafana kiosk mode** | Hides sidebar/navigation/top controls for extra canvas space | Does not auto-optimize panels or fix queries |
| **Browser fullscreen** | Hides address bar/tabs and OS chrome | Does not hide all Grafana controls; OS layers may remain |
| **Grafana Playlist** | Cycles through dashboards on an interval | Does not guarantee fresh data or proper permissions |

In many Grafana versions, kiosk mode toggles via UI menus/shortcuts or URL parameters like `?kiosk`. Exact buttons, shortcuts, and behavior evolve by release. Test directly on your target TV instance rather than relying on outdated shortcuts or URLs.

### 11.2. Preparing a Live Wallboard

1. Build the dashboard with clear content and fixed scope;
2. Set sensible time range and refresh;
3. Open using an account/session holding exact datasource permissions;
4. Verify all panels load with live data;
5. Enable Grafana kiosk mode per your version;
6. Enable browser fullscreen if needed and permitted by device policy;
7. Test at real TV resolution, zoom, and viewing distance;
8. Test recovery after network drop, reload, logout, token expiry, monitor sleep, and browser crash;
9. Document display recovery steps in an on-call runbook.

**Kiosk is a display mode**, not an access control. Anyone exiting kiosk or hitting APIs directly remains bound by datasource/backend permissions, so never rely on hidden sidebars for security.

### 11.3. URL Presets: Helpful Yet Needs Care

In supported versions, dashboard URLs accept time and variable parameters, e.g.:

```text
https://grafana.example.com/d/checkout-ops/checkout-wallboard
  ?from=now-1h
  &to=now
  &var-environment=production
  &var-service=checkout
```

**Note:** wrapped across lines for readability; real URLs must follow valid syntax with proper URL encoding. Parameters `from`, `to`, and `var-<name>` follow common Grafana conventions; test combinations with `kiosk`, `refresh`, and playlists on your target version.

Never embed tokens, API keys, session IDs, or sensitive customer fields into URLs projected on public wallboards. Variable parameters in URLs do not enforce security; backend authorization does.

### 11.4. Playlists for Operations Displays

Playlists rotate dashboards sequentially, for example:

1. **System Overview** – overall status;
2. **Checkout** – HTTP 5xx, p95, traffic;
3. **Payment** – latency and dependencies;
4. **Platform** – Kubernetes capacity/saturation.

When configuring playlists:

- Include only dashboards operators actively monitor;
- Set intervals **long enough to read** each screen;
- Keep dense multi-row debugging dashboards off short-rotation playlists;
- Standardize timezone, refresh, and labels across slides;
- Test behavior when any dashboard errors out;
- Keep an always-accessible overview dashboard or dedicated alert display;
- Never rely on rotating playlists instead of active alerting.

Playlist and kiosk features vary by Grafana version; configure via your live UI and validate runtime behavior on the actual TV.

### 11.5. Matching Screen Count to Responsibilities

A NOC with three TVs does not need the same long playlist cloned across all three. Assign dedicated roles:

- Screen A: service health and user experience;
- Screen B: infrastructure and capacity;
- Screen C: authorized incidents/alerts and coordination view.

With only one monitor, keep the primary overview permanently visible; use playlists only when multi-screen rotation clearly outweighs the risk of missing brief spikes between slides.

### 11.6. Kiosk Machines Are Operational Components

Check:

- Power loss/reboot: does the display recover per policy?
- Monitor sleep/input switching: does OS power saving blank the TV?
- Browser updates/reloads: does the session survive?
- Network outage: does Grafana clearly flag lost data?
- Login/token expiry: avoid getting stuck unattended on a login prompt;
- Host clock synchronization and timezone;
- Browser CPU/memory growth during continuous 24/7 rendering;
- Least-privilege permissions on the shared display account.

Use organization-managed kiosk devices, **read-only/least-privilege** identities, and a recovery runbook. Never disable security controls merely to keep a screen logged in.

## 12. Variables, Filters, and Data Scope

### 12.1. Variables Alter Metric Meaning

A dashboard has `environment`, `service`, `cluster`, and `route` variables. Selecting all services while leaving title as “Checkout p95” makes the title false. Define clearly:

- Which variables can viewers change?
- Which variables are preset-locked?
- On Multi-value/All, does the query **combine** or **split series**?
- Do titles/legends reflect the actual measured population?
- Do any selected services lack the required metrics/logs/traces?

### 12.2. Mobile: Fewer Variables, Easier Reading

Phones cannot comfortably fit a row of 8 tiny dropdowns. Keep only 2–3 high-leverage filters (such as service/environment/time range) on mobile; push specialized filters to diagnostic dashboards or Explore.

### 12.3. Wallboard: Minimize Changing Filters

Kiosks rarely receive live input, so use **pre-selected** variables and print active scope directly on screen, e.g.:

> **Checkout / Production / cluster-a / Last 60m**

Never let a leftover browser session switch defaults to staging while the wallboard title still reads production. Verify presets after every deploy or reboot.

### 12.4. Repeated Panels and Cardinality

Repeating a panel across 20 services stretches wallboards endlessly and multiplies queries/render load. To compare a fleet:

- Use a Top N table or Bar chart for ranking questions;
- Limit repeated panels to 3–5 prioritized services;
- Filter series by selective labels;
- Monitor query cost as selections grow;
- Never repeat full-detail panels for dozens of services on a TV.

### 12.5. Weighted Ratios and Units Under Multi-Service Selection

Suppose:

| Service | Requests in Window | 5xx Errors | Ratio |
|---|---:|---:|---:|
| checkout | 10,000 | 100 | 1.0% |
| payment | 100 | 10 | 10.0% |

The true request-weighted combined ratio is **110 / 10,100 ≈ 1.09%**, not the unweighted average 5.5%. Under All, summing numerators and denominators before dividing yields the volume-weighted ratio; to answer “which service is worst?”, calculate ratios **per service** and rank.

On wallboards, titles must reflect that distinction:

- “Combined 5xx ratio across selected services”;
- “Top services by 5xx ratio” (paired with request volume).

## 13. Prometheus Examples for Multi-Device Dashboards

Examples below use **hypothetical** metrics/labels `http_requests_total`, `http_request_duration_seconds_bucket`, `service`, and `environment`. Verify against real instrumentation first. Variable interpolation syntax varies by query editor/Grafana version.

### 13.1. HTTP 5xx Ratio (%) for One or More Services

**Question:** “What is the combined HTTP 5xx ratio of selected services over the measurement window?”.

```promql
100 *
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Output is multiplied by 100, so Unit must be Percent (0–100)—not Percent (0–1) multiplied again. Window is `$__rate_interval`, dynamically chosen by Grafana rather than guaranteed 5m. Handle zero-traffic denominators / No data per semantics rather than forcing “healthy 0%”.

On mobile, use Stat + link to Time series. On wallboard, Stat + 60m Time series. In presentations, Time series with deploy markers.

### 13.2. 5xx Ratio per Service

**Question:** “Which service has the highest 5xx ratio?”.

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

This yields per-service ratios suited for Bar charts or Top N Tables. To avoid over-prioritizing a service with 100% errors out of 1 request, pair with traffic/volume or apply an operationally agreed denominator floor. Do not confuse ratio units with error rate/s.

### 13.3. Requests/Second Throughput

**Question:** “How is traffic changing for selected services?”.

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Output is **requests/second**, not total requests across the entire dashboard range. Use requests/s or matching rate unit. Placed alongside error ratio, traffic catches misleading “clean” ratios caused by dropped traffic.

### 13.4. p95 Latency with Classic Histogram

**Question:** “Is p95 response time of selected services exceeding 500 ms?”.

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval])
  )
)
```

With `_seconds_bucket`, output is **seconds**, where 500 ms equals **0.5 s**. Keep raw seconds with Unit seconds, or multiply by 1000 with Unit milliseconds and threshold 500. Never put a 500 threshold onto raw seconds.

This aggregates classic histogram buckets by `le`, producing a **combined p95** across selected series rather than per-service p95. To compare services, use `sum by (le, service)` where supported by schema. Native histograms require separate formulas.

### 13.5. Pre/Post Incident Presentation Slides

To demonstrate “p95 dropped after rollback”, do not merely snap two Stats at arbitrary times under different traffic. Include:

- Identical query and unit before and after;
- Annotated absolute time ranges;
- Deployment/rollback annotations;
- Corresponding request volume and error ratio;
- Weekday/time-of-day baseline comparisons when traffic is seasonal;
- Clear distinction between temporal correlation and verified root cause.

## 14. Logs and Traces Across Three Screen Types

### 14.1. Loki: Turning Logs into Readable Signals

Finding checkout timeout logs:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

In Explore/Logs panels, this returns a **list of log lines**, usually unsuitable for wallboards due to length and potential PII. For a summary count instead:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

The second query returns **log lines containing timeout over 5 minutes**, not automatically timeout requests or incidents. Title clearly “Timeout log lines / 5m” and link to Explore. Never use log error counts to replace HTTP error ratios when SLI contracts define requests as the denominator.

### 14.2. Tempo: Presenting Traces at the Right Scope

Finding traces with resource service name checkout:

```traceql
{ resource.service.name = "checkout" }
```

Depending on Tempo/Grafana version, Explore returns trace search lists or opens a specific trace by ID. Answering “which span is slow?” requires inspecting a **single trace waterfall** and span details. Wallboards should surface aggregated signals and launch links rather than cramming hundreds of spans into tiny boxes.

### 14.3. Metrics → Logs → Traces

Workflow:

1. Spot rising p95/5xx on wallboard;
2. On desktop/mobile, open investigation dashboard preserving service/environment/time range;
3. Open related Loki logs to locate events and trace IDs if instrumented;
4. Open Tempo Trace view using the full trace ID;
5. Inspect spans, durations, and errors;
6. Cross-check Prometheus SLIs and rollout annotations;
7. Confirm across multiple requests rather than generalizing from a single trace.

### 14.4. Preserve Context on Drilldown

Data links should carry:

- Service/environment/cluster;
- Appropriate relative/absolute time range;
- Route or status filters if applicable;
- Full Trace ID when opening one trace;
- Accurate datasource and tenant;
- Viewer permissions.

On mobile, links must be easy to tap; on wallboards, links aren't clicked directly, yet showing the **dashboard name or runbook shortlink** lets engineers open them on personal devices. Never put tokens or customer-exposing queries into QR codes on public displays.

## 15. Rendering Performance and Query Cost

### 15.1. Panels × Viewers × Refresh

A rough estimate for dashboard-level query frequency:

\[
\text{Queries per minute}
\approx
\text{panel queries}
\times
\text{open dashboard instances}
\times
\frac{60}{\text{refresh interval (seconds)}}
\]

For instance, a dashboard with 12 panel queries open continuously across 8 displays refreshing every 10 seconds generates roughly **576 queries/minute** under this simple model (12 × 8 × 6). Actual load varies with query batching, caching, multi-target panels, variables, annotations, retries, and panel visibility. Use this formula to gauge order-of-magnitude load, **not as exact backend telemetry**.

Switching refresh from 10s to 60s cuts theoretical frequency sixfold to **96 queries/minute**. Always balance backend load against operational responsiveness.

### 15.2. Common Slowdown Sources

| Issue | Symptom | Mitigation |
|---|---|---|
| Too many panels | Slow dashboard load, laggy browser | Split Overview/Investigation, drop non-essential panels |
| High cardinality | Query timeouts, huge series counts | Restrict labels/grouping, Top N only |
| Too many raw logs | Heavy Logs panel rendering | Narrow stream labels, shorter time, limits, link Explore |
| Massive traces | Waterfall/span details lag | Open specific trace in Explore rather than wallboard |
| Overly frequent refresh | High datasource/CPU load | Align with scrape interval and target latency |
| Overly wide time range | Heavy backend aggregations | Short overview window, drill down on demand |
| Heavy variables | Slow dropdown loading | Selective label queries, sensible refresh/caching |
| Complex transformations | Browser spends heavy CPU on rows/frames | Compute/filter in backend where appropriate |
| Many concurrent viewers | Aggregate query surge | Shared presets/caching, monitor backend load |
| Long-running kiosk browsers | Gradual RAM/CPU growth | Monitor hosts, safe browser patching, reload runbooks |

### 15.3. Query Resolution and Downsampling

Panel pixel width influences requested data points, subject to query/datasource/`Max data points`/`Min interval`. A phone panel does not need millions of points to draw a clean trend. Check:

- `Max data points` and `Min interval` where supported;
- `$__interval` and `$__rate_interval` usage in queries;
- Backend scrape interval and retention/downsampling rules;
- Query Inspector for response size and duration;
- Whether coarse resolution creates jagged curves or hides brief spikes.

Downsampling for speed **must never hide critical incidents**. Where sub-minute spikes matter, ensure alerts or dedicated panels preserve sufficient resolution.

### 15.4. Transformations and Client-Side Work

Grafana transformations join, reduce, group, filter, and sort post-query results in the browser. On large row/series counts, browser work strains mini-PCs driving TVs. Filter and aggregate at the datasource whenever practical while preserving accurate semantics and drilldown.

### 15.5. Test on the Weakest Device

A dashboard smooth on a developer laptop may stutter on kiosk hardware. Test:

- Initial load and refresh latency;
- Browser CPU/memory consumption;
- 2–3 dashboards cycling in a playlist;
- Multi-hour endurance stability;
- Slow or disconnected datasource behavior;
- Real TV resolution and zoom.

Avoid vague “100% uptime” targets without concrete metrics; set measurable goals like max load error rate, recovery time after reload, and max data staleness.

## 16. Accessibility and Design Independent of Perfect Vision

### 16.1. Design So Viewers Need Not Squint at Tiny Legends

On TVs and projectors, not everyone can read thin lines, similar colors, or tiny text. A dashboard can be query-perfect yet operationally useless if only someone standing inches from the screen can read it.

Verify:

- Titles and units read cleanly from the farthest expected position;
- Critical/warning/normal colors pair with text labels or icons;
- Multiple series do not rely solely on dashes or hues;
- Legends stay short, distinct, and high-contrast;
- Tooltips stay supplementary rather than holding the sole decision info;
- Panel descriptions and links use plain, clear wording;
- Auto-advancing screens allow comfortable reading time.

### 16.2. Clear Semantics Alongside Color

Stat example:

| Value | Displayed Label | Signals to Preserve |
|---|---|---|
| 0.2% HTTP 5xx | “Normal” if below established threshold | Threshold and unit |
| 1.8% HTTP 5xx | “Warning – 1.8% 5xx” | Never yellow alone |
| 6.2% HTTP 5xx | “Critical – 6.2% 5xx” | Never red alone |
| No samples | “No data” | Never replace with 0% |
| Stale samples | “Stale data – check pipeline” | Show freshness/timestamp |

These states **only hold with explicit thresholds, numbers, and validation logic**. Never label a chart “Critical” just because a background color misconfigured; **Grafana alert rules** evaluate separately from decorative panel thresholds.

### 16.3. Supporting Keyboard and Screen-Reader Users

On desktop, users may navigate via keyboard or assistive tools. Exact accessibility support varies by Grafana version and plugin; test directly:

- Can links and filters be reached via keyboard?
- Are panel titles descriptive enough to identify meaning?
- Can color-only charts include a companion summary table or description?
- Do action buttons carry descriptive labels rather than bare icons?
- Is keyboard focus order sensible across rows/tabs?

Never claim full screen-reader support on charts without testing. Provide a **summary Table panel** or text runbook as an accessible fallback where needed.

### 16.4. Language, Timezone, and Number Formatting

In bilingual Vietnamese/English NOCs, standardize core terms:

- HTTP 5xx: ratio, not log line count;
- Latency p95: percentile, not mean;
- Requests/s: rate, not total requests;
- No data: missing result, not normal;
- Last 1h: sliding relative window;
- Data age: elapsed time since latest sample.

Check decimal commas/dots, thousands separators, timestamps, and timezones. A Vietnam NOC wallboard may display `ICT (UTC+07:00)` where appropriate, while aligning accurately with UTC-stored logs and traces.

## 17. Security and Access Control When Presenting

### 17.1. Large Screens Expose Data Broadly

Wallboards and meeting screen shares may be visible to non-authorized bystanders. Before displaying:

- Remove/isolate panels containing raw PII, emails, sensitive internal IPs, customer info, or data-bearing SQL queries;
- Never show auth headers, tokens, API keys, session IDs, or credentials;
- Restrict labels/annotations containing usernames or sensitive ticket titles;
- Keep raw logs and full trace attributes off wallboards unless vetted;
- Mask or omit sensitive service/cluster IDs when external attendees join meetings;
- Avoid sharing URLs with sensitive filter values.

Hiding fields via transformations, overrides, or panel layout **does not strip data from the source**. Anyone holding datasource query rights can query hidden fields directly. Enforce masking/redaction and backend/collector permissions at the source.

### 17.2. Kiosk Accounts Must Never Hold Admin Rights

Shared wallboard devices should use managed identities with minimal read-only permissions. Never grant dashboard, datasource, or alert edit rights to public TVs just for convenience. Avoid unaudited shared logins or infinite unmonitored sessions; follow enterprise device and identity policies.

### 17.3. Dashboard Sharing Differs from Datasource Authorization

Audit every layer:

1. Org/folder/dashboard access permissions;
2. Prometheus/Loki/Tempo/Pyroscope datasource permissions;
3. Backend tenant/namespace isolation;
4. External targets of data links;
5. Export/screenshot storage controls;
6. Incident escalation path if display access fails.

Having “Production” in a title creates zero production access boundary. Hiding the kiosk sidebar blocks zero data access if backend permissions are overly broad.

### 17.4. Meeting Mode vs. NOC Mode

When sharing screens in meetings:

- Open a scrubbed, non-sensitive dashboard before sharing;
- Set absolute time ranges for post-incident reviews;
- Close unrelated tabs showing private notifications/logs;
- Avoid accidentally switching Explore to restricted tenants;
- Label screenshots/snapshots with environment and distribution limits.

## 18. Provisioning and Maintaining Multiple UI Variants

### 18.1. One Signal Definition, Multiple Views

When managing dashboards as code, teams can maintain:

- **Checkout – Overview:** desktop interactive;
- **Checkout – Mobile:** single-column prioritized view, minimal panels;
- **Checkout – Wallboard:** large overview tiles, locked filters;
- **Checkout – Incident Review:** annotated storytelling charts for briefings.

Each distinct dashboard gets its own UID, with clear titles, descriptions, and cross-links. Crucially, share identical PromQL/recording-rule SLI definitions across all variants so mobile never counts 5xx differently from the wallboard.

### 18.2. Conventions for Title, Tags, and UID

| Field | Purpose | Example |
|---|---|---|
| `title` | User-facing name | Checkout – Wallboard – Production |
| `uid` | Stable dashboard identifier | `checkout-wallboard-prod` |
| `tags` | Search/categorization | `sre`, `checkout`, `wallboard` |
| `description` | Purpose and limits | SLI overview, not a replacement for alerting |
| `refresh` | Configured auto-refresh | `1m` where appropriate |
| `time.from` / `time.to` | Default range | `now-1h` / `now` |
| Panel title | Specific question | Is checkout p95 exceeding 500 ms? |

Field meanings above are **conceptual illustrations**; exact Grafana dashboard JSON/API schemas vary by version.

### 18.3. Example JSON Fragment

This snippet illustrates only fields related to a wallboard preset, **not a complete importable dashboard file**:

```json
{
  "uid": "checkout-wallboard-prod",
  "title": "Checkout – Wallboard – Production",
  "tags": ["checkout", "sre", "wallboard"],
  "description": "Overview of errors, latency, traffic, and freshness for on-call shifts.",
  "timezone": "browser",
  "refresh": "1m",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "title": "What % of checkout requests return 5xx?"
    },
    {
      "id": 2,
      "title": "Is checkout p95 exceeding 500 ms?"
    }
  ]
}
```

This fragment omits required fields such as datasource, targets, layout coordinates, and fieldConfig; never import it verbatim. Author inside your target Grafana version, export or follow exact provisioning schemas, and review diffs carefully.

### 18.4. Keeping Variants Synchronized

Maintain a cross-reference table:

| Shared Definition | Mobile | Wallboard | Review |
|---|---|---|---|
| 5xx ratio | Stat | Stat + trend | Pre/post incident |
| p95 | Stat + sparkline | Line with threshold | Annotated line |
| Traffic | Mini chart | Line | Volume context |
| Freshness | Latest sample time | Prominent stale label | Snapshot timestamp |
| Logs/Traces | Explore links | Counts/statuses | Curated examples |

Whenever metric names, service labels, histogram types, SLO thresholds, or timezones change, audit **every variant**. Never let the wallboard flag 1% as critical while mobile flags 5% for the exact same SLI without a documented reason.

### 18.5. Kiosk Settings Do Not Always Live in Dashboard JSON

Kiosk, fullscreen, and playlist settings typically belong to **runtime/URL parameters or player configurations** rather than standard dashboard JSON fields. Never invent properties like `kiosk: true` in provisioned JSON unless supported by your version's schema. Configure kiosk behavior on the display host and verify post-deployment.

## 19. Case Study: Three Views for the Same Checkout Data

### 19.1. Hypothetical Dataset

A production cluster monitors four services over the last 5 minutes with **purely hypothetical numbers**:

| Service | Traffic | HTTP 5xx | p95 | Sample Age |
|---|---:|---:|---:|---:|
| checkout | 900 req/s | 2.4% | 780 ms | 20 s |
| payment | 100 req/s | 6.0% | 1,300 ms | 25 s |
| catalog | 240 req/s | 0.3% | 250 ms | 20 s |
| auth | Unknown | No data | No data | 15 minutes ago |

Assume illustrative SLO targets of **5xx under 1% and p95 under 500 ms** (example only; real targets come from operations teams). From this table:

- Payment has the **highest 5xx percentage** at 6%;
- Checkout carries 9× payment's traffic and roughly **21.6 errors/second** if measured on the same population, vs. payment's **6 errors/second**;
- Catalog sits within illustrative targets;
- Auth **cannot be called healthy**, because data is stale/missing.

Looking purely at percentage points toward payment, whereas absolute error volume may prioritize checkout first. Incident triage also weighs business criticality, SLOs, affected users, and severity.

### 19.2. Mobile Variant

**Title:** “Checkout – Quick Check (Mobile)”.

Single-column order:

1. Compact service/environment selector;
2. “Selected service 5xx ratio?”;
3. “Is p95 exceeding 500 ms?”;
4. “Is traffic rising or falling?”;
5. “How old is the latest sample?”;
6. “Open logs / traces / runbook”;
7. Top 3 failing services table (if needed).

Keep wide multi-column tables and dense trace waterfalls out of the top viewport. Selecting auth shows “No data / check telemetry”, never green.

### 19.3. Wallboard Variant

**Title:** “Checkout – Wallboard – Production”.

Suggested NOC layout—not rigidly 4 columns, but **4 clearly separated large regions**:

- **Overall Status:** 5xx SLI, p95, request rate, data freshness;
- **Trends:** 5xx and p95 over Last 60m with thresholds and rollout markers;
- **Impact:** Top 5 services by error ratio **and traffic**, never ratio alone;
- **Exceptions:** auth missing data, active incidents, runbook pointer.

Lock production filters or verify presets after reboot. Keep clear “WARNING/CRITICAL/NO DATA” labels; never replace missing tiles with 0 and green.

### 19.4. Incident Review Presentation Variant

**Title:** “Checkout – 5xx and Latency Incident – Review”.

Presenter-guided sequence:

1. **“When did 5xx begin rising?”** – 5xx chart with absolute range, traffic, and deploy marker;
2. **“Which service had the largest impact?”** – bar chart pairing absolute errors and ratio;
3. **“How did checkout and payment p95 behave?”** – same-unit comparison;
4. **“Which log and trace confirm the hypothesis?”** – vetted, PII-free log/trace sample;
5. **“After rollback, did SLIs return to baseline?”** – before/after using identical metrics.

Avoid endless raw log feeds or rapidly auto-refreshing library dashboards. On screenshots, stamp date, timezone, environment, and source.

### 19.5. Comparing Three Sets of Design Choices

| Decision | Mobile | Wallboard | Review |
|---|---|---|---|
| Interaction | Touch, scroll, drilldown | Practically zero interaction | Presenter advances views |
| Initial panel count | Minimal | Few yet comprehensive | Story-driven |
| Time range | Alert window or last 15–60m | Relative last 1h | Absolute incident window |
| Refresh | Manual/sensible | Illustrative 30–60s | Off or tightly controlled |
| Raw logs/traces | Links/details on demand | Avoid | Vetted sample only |
| Auth/privacy | Individual user | Least-privilege viewer account | Vetted for meeting attendees |
| No data | Clearly visible | Extra prominent | Caveats explained |

## 20. Anti-Patterns and Fixes

| Anti-Pattern | Why It Hurts | Fix |
|---|---|---|
| Cloning desktop dashboard onto TV | Tiny text, overflowing legends, excessive detail | Build concise wallboard + investigation links |
| “Enabling kiosk makes it responsive” | Kiosk only hides chrome, never fixes layout | Test target viewports, tune panel counts/sizes |
| Every panel identically sized | No visual priority | Make SLIs and freshness stand out |
| 20 series on one graph | Unreadable from afar | Top N, group, split by service |
| Raw logs filling half the TV | Illegible and risks leaking PII | Show log counts + Explore link |
| Using CPU instead of availability | CPU drops when a service dies | Use SLI, traffic, errors, freshness |
| “No data = 0” | Creates false sense of safety | Distinct No data/Unknown labels |
| Kiosk without independent alerts | On-call might not be looking at the TV | Dedicated alerting and routing |
| 1s refresh on every panel | Needless backend/browser load | Match ingest rate and operational need |
| Playlist rotates too fast | Impossible to read | Lengthen intervals or trim dashboard count |
| Auto-refresh during postmortem review | Numbers jump mid-discussion | Absolute range, pause refresh/snapshots |
| Missing timezone | Deploy/log timestamps misaligned | Display timezone explicitly |
| Legend shows only “Value” | Unclear which service owns which curve | Template legends by labels |
| % unit on raw core counts | Misstates values | Fix query or field unit/title |
| Relying purely on red/green | Fails colorblind viewers | Pair text + icons/thresholds |
| Tested only on laptop | TVs/browsers/phones differ | Test real hardware at real distances |
| Token inside kiosk URL | Leaks secrets on public displays | Use proper auth and secret management |
| Admin credentials on kiosk | Major security exposure | Least-privilege Viewer account |
| Generic dashboard titles | Presets indistinguishable | Include service, goal, and mode |
| Mobile and TV compute 5xx differently | Conflicting shift decisions | Share query logic / recording rules |

## 21. Technical and UX Acceptance Checklists

### 21.1. Content Checklist

- [ ] Dashboard title clarifies system, audience, and purpose.
- [ ] Top-priority questions fit above the fold.
- [ ] Every panel title matches its actual metric/log/trace query.
- [ ] Axes, units, thresholds, and populations are accurate.
- [ ] Error ratios have valid denominators.
- [ ] No data, query errors, zero traffic, and stale states are distinct.
- [ ] Logs/traces are never mislabeled as requests or SLI percentiles.
- [ ] Unnecessary panels removed from overview variants.

### 21.2. UI Checklist

- [ ] Titles, values, legends, and units read clearly on target hardware.
- [ ] Series/groups remain distinguishable without relying solely on color.
- [ ] Rows/tabs and panel order stay logical on mobile.
- [ ] Touch targets and links tap cleanly on phones.
- [ ] Critical states require no hovering.
- [ ] No unexpected text truncation or horizontal scroll loss.
- [ ] Presentation screens carry one focused takeaway per view.
- [ ] Tested in both light/dark themes if users can toggle them.

### 21.3. Operational Checklist

- [ ] Time range, refresh, and timezone configured accurately.
- [ ] Data source freshness verified, not just browser clock.
- [ ] Query latency and browser rendering stay acceptable.
- [ ] Kiosk/fullscreen/playlist verified live on the deployed Grafana version.
- [ ] Kiosk account uses least privilege with zero embedded secrets.
- [ ] Runbook covers network drops, logouts, browser crashes, and display sleep.
- [ ] Alerting operates independently from wallboard displays.
- [ ] Drilldown links preserve service/tenant/time context.
- [ ] Dashboard UID, tags, datasource UIDs, and provisioning diffs reviewed.
- [ ] Tested behavior when datasources return No data or errors.

## 22. Hands-On Exercise: Designing Three Variants from One Dashboard

**Exercise context:** A checkout SRE team runs Prometheus, Loki, and Tempo. Their desktop dashboard currently packs 18 panels, 8 variables, 12 latency curves, a 30-column table, and a raw log stream. Management wants it on the NOC TV; engineers need it on phones for pages; and post-incidents need it in review meetings.

The goal is creating **three variants sharing identical SLI definitions**, not three conflicting reports.

### Part A — Define Questions and Data

1. Write three target decisions viewers make on mobile, NOC wallboard, and review slides.
2. Identify metric sources for error ratio, p95, traffic, logs, and traces.
3. Document exact `service`/`environment` labels and units per query.
4. Pick one *hypothetical* error threshold and latency threshold, noting they are non-universal examples.
5. Define actions for No data, zero traffic, and stale states.
6. Verify permissions to follow Loki/Tempo links.

### Part B — Mobile Variant

7. Create a mobile dashboard or test responsive reflow without overwriting the original dashboard.
8. Name it clearly for rapid triage.
9. Put 5xx ratio, p95, request rate, and freshness at the top.
10. Drop or replace the 30-column table with a Top 3–5 summary + drilldown link.
11. Trim filters to essential service/environment/time range.
12. Test on a narrow viewport (e.g., 390 CSS px) and real device if available.
13. Verify portrait/landscape, touch targets, tooltips, and data links.
14. Open logs/traces via Explore; verify time context survives.

### Part C — Wallboard Variant

15. Create **Checkout – Wallboard – Production** (or follow org naming rules).
16. Pick 4–8 truly glanceable components without enforcing a rigid count.
17. Configure Normal/Warning/Critical/No data with text labels and defined thresholds.
18. Add request volume so percentages never distort impact perception.
19. Set sensible time range/refresh, e.g., Last 1h + 1m if backend capacity permits.
20. Test kiosk and browser fullscreen per version support.
21. Verify readability at actual viewing distance and TV resolution.
22. Test No data using controlled lab fixtures/queries rather than breaking production.
23. Test access permissions, logout, network drop, and display recovery.
24. Confirm independent alerting still pages on-call.

### Part D — Presentation Variant

25. Pick a hypothetical incident with absolute From/To and explicit timezone.
26. Arrange 4–5 views telling the arc: baseline → error spike → localization → log/trace → recovery.
27. Title each view as an evidence-backed question or finding.
28. Add deploy/rollback annotations where available.
29. Use vetted data with sensitive fields masked.
30. Pause auto-refresh when keeping numbers steady, or state clearly when live.
31. Check fonts, legends, contrast, and text length on projector hardware.
32. Prepare timestamped snapshots as a fallback for flaky meeting Wi-Fi.

### Part E — Testing and Handover

33. Open all three variants with shared 5xx, p95, and request rate definitions; compare identical ranges/scopes.
34. Inspect Query inspector for variable values, units, and response errors.
35. Document why each panel was kept or cut in each variant.
36. Measure load/refresh times in a test environment.
37. Verify URLs/UIDs, viewer permissions, data links, and filters.
38. Write a one-paragraph runbook: when the kiosk goes blank, what does on-call do first?
39. Have a colleague read the TV from afar and test mobile touch interactions.
40. Record remaining defects to resolve before publishing.

### 22.1. Deliverables

Learners prepare:

- **Goals table:** audience, decisions, data, freshness, and interaction mode per context;
- **Layouts:** screenshots/mockups or lab dashboards for mobile, wallboard, and review;
- **Query–unit table:** 5xx ratio, p95, traffic, log count, trace links;
- **State matrix:** normal, warning, critical, No data, stale, offline;
- **Test evidence:** devices/viewports, time range, refresh, load time, permissions;
- **Runbook:** restoring wallboard operation after failure.

### 22.2. Suggested Rubric

| Criterion | Max Points | Grading Focus |
|---|---:|---|
| Grasps all three usage goals | 15 | Avoids forcing one ill-fitting layout |
| Accurate SLIs, units, time, sources | 20 | Queries and titles stay consistent |
| Clear and usable mobile variant | 15 | Single-column priority, links, touch, readability |
| Wallboard readable from afar | 15 | Labels, states, Top N, volume, freshness |
| Presentation tells clear narrative | 10 | Timestamps, takeaways, evidence |
| No data/stale/alerting | 10 | Never beautifies missing/bad data |
| Performance and kiosk/runtime | 10 | Sensible refresh, hardware-tested |
| Security and handover | 5 | Least privilege, zero leaked secrets |
| **Total** | **100** | Suggested pass ≥ 80 with zero severe SLI/No data errors |

## 23. Self-Check Questions

1. Why does one dense dashboard rarely work well on both phones and TVs?
2. What is the biggest difference between a wallboard and a guided presentation?
3. Within the first 5 seconds of glancing at a wallboard, what must on-call know?
4. Why doesn't 4K resolution automatically make fonts readable from afar?
5. How do kiosk mode, browser fullscreen, and playlists differ?
6. Does enabling kiosk mode rearrange panels or optimize queries?
7. How do Grafana alert rules differ from panel threshold colors?
8. Why should No data never be colored as “Normal”?
9. Does a 5-second refresh guarantee Prometheus samples are fresher than 5 seconds?
10. Does “Last 1h” mean `rate(metric[5m])` computes a 1-hour average?
11. Why monitor data freshness separately on a wallboard?
12. How should a combined ratio across multiple services be computed?
13. Given 1% over 10,000 requests vs. 10% over 100 requests, should you rank impact by % alone?
14. Why isn't timeout log line count equal to timeout request count?
15. Does one trace waterfall represent service-wide p95?
16. Why keep raw logs and full trace details off public TVs?
17. On mobile, why is a 3-column Table with links better than a 20-column Table?
18. How can Multi-value/All break a title hardcoding “checkout”?
19. What problem occurs when a playlist cycles too quickly?
20. When reviewing a past incident, should you use a relative or absolute time range?
21. Why can splitting into two panels beat cramming many series into one?
22. Should you put an API key in a kiosk URL for auto-login?
23. Why isn't hiding the kiosk sidebar a security control?
24. Should mobile and wallboard compute 5xx using two different definitions?
25. After deploying a dashboard to a TV, what must be verified on real hardware?

**Hints:** (1) different viewers/distances/interaction; (2) wallboards run continuously for glancing, presentations follow a narrative; (3) status, impact, freshness, next step; (4) fonts/zoom/physical size can still be tiny; (5) hide Grafana chrome, hide browser chrome, cycle dashboards; (6) no; (7) thresholds style visuals, alert rules evaluate and route independently; (8) creates false assurance; (9) no; (10) no; (11) refresh doesn't prove fresh ingestion; (12) total errors / total requests over same population; (13) no, check volume; (14) log lines don't map 1:1 to requests; (15) no; (16) dense and may expose PII; (17) readable and easy to tap; (18) multiple services are combined; (19) viewers miss data; (20) absolute for stable reproducibility; (21) cuts clutter and mixed units; (22) no; (23) does not enforce backend permissions; (24) no; (25) distance, resolution, zoom, freshness, permissions, speed, network drops, kiosk, and refresh.

## 24. Key Takeaways

**Designing for small screens, wallboards, and presentation mode** starts by defining **who views it, from where, what decisions they make, and how they interact**. Phones need few panels, clear priority, touch-friendly targets, and investigation links. Wallboards need headline SLIs, distantly legible labels, traffic context for ratios, fresh data, and prominent No data/stale indicators. Presentations need narrative-ordered charts, absolute time ranges or snapshots for repeatability, annotations, and explicit caveats.

Grafana kiosk/fullscreen/playlists optimize **screen space and rotation**, yet never automatically fix layout, queries, or permissions. Auto-refresh does not guarantee fresh data; panel thresholds do not replace alerting; one log line or trace does not represent total traffic. Tailor layouts, visualizations, query resolution, variables, and permissions to each device while preserving **identical SLI definitions, units, and sources** across every variant. Finally, verify on **real screens at real viewing distances**, including missing data, network drops, refreshes, and variable changes.
