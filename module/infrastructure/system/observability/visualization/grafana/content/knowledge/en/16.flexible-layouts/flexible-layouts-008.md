# Testing Layouts on Large, Small, and Presentation Displays

> **Chapter:** Flexible Layouts  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

A Grafana dashboard can look crisp on the author’s 27-inch monitor yet become frustrating when an on-call engineer opens it on a laptop, a screen share during an incident call, or a phone. Charts narrow down, titles clip, legends consume all space, tables require horizontal scrolling, or navigation controls become hard to tap. Conversely, a dashboard tailored solely for a laptop can leave awkward whitespace and tiny text when projected onto a large display.

Therefore, **finishing a dashboard means more than running accurate queries**. You must verify **layout, legibility, interactivity, and query load** under real viewing conditions. This lesson guides building a **UI test matrix** and an acceptance workflow for Grafana dashboards across large screens, small screens, and presentation/TV/kiosk modes.

**Expected Outcomes:** Learners identify each display’s purpose; spot viewport-dependent layout defects; use grids/layouts, rows, or tabs suited to their Grafana version; design panels with readable titles, units, legends, links, and variables; test full-screen, kiosk, and playlist modes; detect how panel size affects query resolution; and hand over dashboards with test evidence.

## 1. Four Usage Contexts Have Different Requirements

No single layout is optimal for every situation. Start from **what the viewer needs to do**, rather than picking panel dimensions by intuition.

| Context | User | Question to Answer | Design Priority |
|---|---|---|---|
| **Large operations display** | SRE/NOC team monitoring many services | “Which system is abnormal?” | Overview, prominent critical signals, readable from a distance |
| **Laptop/desktop** | Engineer investigating an incident | “Which chart changed and why?” | Multiple panels while keeping legends, tooltips, and links readable |
| **Tablet/phone** | On-call responder checking quickly on the move | “Is there an alert needing action?” | A few core metrics, vertical scrolling, touch-friendly controls |
| **Presentation/meeting room** | Presenter and remote attendees | “What evidence explains the progression?” | Large text, narrative flow, clear timing and source |

### Distinguishing Three Test Questions

1. **Is it visible?** Are elements clipped, overflowing, overlapping, or off-screen?
2. **Is it understood correctly?** Are metric names, units, time ranges, missing data, and alert colors clear?
3. **Is it usable?** Can viewers change variables, read tooltips, click data links, and jump to Explore/logs/traces?

A dashboard that simply **does not visually break** may still fail all three. If a p95 tile displays “0.8” without units, viewers may read 0.8 ms instead of 0.8 s; that is a **comprehension** defect, not a rendering bug.

## 2. Choosing Layout Based on Information Priority

An operational dashboard needs clear hierarchy:

1. **Top KPI group:** service status, requests/s, error ratio, p95 latency, whether data is still updating.
2. **Trends:** Time series of traffic, 5xx, and latency to see when fluctuations began.
3. **Entity breakdown:** breakdown by service, instance, route, or cluster.
4. **Investigation evidence:** logs, traces, top error tables, links to Explore/Tempo.
5. **Secondary info:** versions, owners, notes, wide multi-column tables, and rarely used panels.

~~~mermaid
flowchart TD
    A["Start: incident needs fast detection"] --> B["KPI row: Traffic / Errors / Latency / Freshness"]
    B --> C["Trends: Time series and change markers"]
    C --> D["Scoping: service, route, cluster"]
    D --> E["Evidence: Logs, traces, data links"]
    E --> F["Conclusion and next action"]
~~~

This order is also the **reading order when small screens collapse to vertical scrolling**. If the most critical panels sit at the bottom, phones and presentation screens force viewers through extra steps to reach answers.

### Overview Dashboards and Investigation Dashboards Need Not Be Identical

An **Overview** dashboard for a NOC needs minimal interactive clutter, clear panels, and a few stable links. An **Investigation** dashboard can hold more variables, detailed tables/logs, histograms, and multi-line panels.

Do not force every log table or trace view onto a TV screen just because they exist on the investigation dashboard. A solid pattern is placing **data links** on Overview leading to a detail dashboard carrying service and time range; during presentations, Overview anchors the narrative while detail data opens on demand.

## 3. Understanding Capabilities and Limits of Grafana Layouts

Grafana layout mechanisms vary by version. **Classic grid layout** commonly arranges panels on a 24-column grid; newer versions can offer dynamic layouts like **Auto grid**, **Rows**, and **Tabs**, with features, options, and support status varying by release.

| Mechanism | General Behavior | What to Test |
|---|---|---|
| **Classic grid** | Panels have grid position/size, usually via `gridPos` | Panel dimensions, reading order on narrow viewports, whitespace |
| **Auto grid** (if available) | Automatically arranges panels per layout settings | Column counts, minimum widths, and narrowing behavior |
| **Rows** | Groups panels, collapsible/expandable | Are critical panels hidden inside a collapsed row? |
| **Tabs** (if available) | Splits panel groups into tabs | Can TV viewers tell which tab is active? |
| **Repeated panels/rows** | Spawns panels/rows per variable value | Dashboard length, query count, and wrapping when `All` is chosen |
| **Full screen / kiosk** | Changes Grafana navigation chrome visibility | Does not automatically improve panel content quality |

**Version note:** menu names, default layout types, and responsiveness levels vary across Grafana Cloud, self-managed setups, and releases. Never assume **every dashboard automatically reflows into an optimal single column on phones**, or that every version includes Tabs/Auto grid. Test on your exact running version.

### 24-Column Grid: Layout Units Differ from Screen Pixels

In classic-grid dashboards, for example:

| Width `w` | Panels Fitting One 24-Column Row | Common Use Case |
|---:|---:|---|
| 24 | 1 | Critical chart needing wide view |
| 12 | 2 | Two Time series to compare |
| 8 | 3 | Three peer panels |
| 6 | 4 | Four simple KPI/Stat tiles |

`w=6` means **6 grid units**, not 6 pixels or a guaranteed identical 25% rendering across every device. Panels also have `h` (height in grid units), `x`, and `y`. In traditional dashboards, each grid row maps to pixels via the layout system; check the live dashboard instead of inferring exact pixel heights from `h` across every version.

A tall yet overly narrow Time series may lack space for Y-axis labels, legends, and tooltips. Conversely, a simple Stat can work well at narrow widths provided its value and label do not clip.

## 4. Designing a Sample Layout for the Checkout Dashboard

Suppose a dashboard monitors the checkout service with signals from Prometheus, Loki, and Tempo. Sample **laptop/desktop** layout:

~~~text
┌───────────────┬───────────────┬───────────────┬───────────────┐
│ Requests/s    │ HTTP 5xx      │ Latency p95   │ Data freshness│
├───────────────────────────────┬───────────────────────────────┤
│ Traffic by service            │ HTTP 5xx ratio by service     │
├───────────────────────────────┴───────────────────────────────┤
│ p95 latency over time                                         │
├───────────────────────────────┬───────────────────────────────┤
│ Top failing routes            │ Recent relevant log entries   │
└───────────────────────────────┴───────────────────────────────┘
~~~

The top row holds 4 simple Stats; two half-width Time series sit below; p95 latency spans full width because axes, legends, and details need room; table/logs sit at the bottom. This is **illustrative** and does not require every team to use the exact same four KPIs.

### Compact Mobile Layout

~~~text
┌────────────────────────┐
│ Checkout overview      │
│ Environment / Service  │
├────────────────────────┤
│ HTTP 5xx               │
├────────────────────────┤
│ Latency p95            │
├────────────────────────┤
│ Requests/s             │
├────────────────────────┤
│ Data freshness         │
├────────────────────────┤
│ Traffic trend          │
├────────────────────────┤
│ Error ratio trend      │
├────────────────────────┤
│ Link: investigate logs │
└────────────────────────┘
~~~

This represents the **priority design goal**, not a promise that Grafana automatically stacks panels in that exact sequence on phones. If your version/layout does not reorder panels across viewports as desired, you may need a **dedicated mobile/quick-view dashboard** or reorder panels in the source grid so narrow screens preserve top priorities.

### Verify Content Before Aesthetics

For the `HTTP 5xx ratio` KPI:

- The title must indicate an error ratio, not an absolute error count.
- If PromQL returns ratio `0.024`, set unit to **Percent (0.0–1.0)** to display roughly 2.4%.
- Color thresholds must reflect real policies/SLOs, not arbitrary red flags to declare an outage.
- When a query returns no series, distinguish **No data** from a 0% rate.

If the top four KPIs have wrong units/semantics, lining them up neatly only helps viewers absorb **wrong information** faster.

## 5. Building a Viewport Matrix Before Testing

Testing should cover both **viewport dimensions** and **usage conditions**. Browser viewport size rarely equals raw hardware resolution: toolbars, zoom levels, OS scaling, and screen-sharing apps all shrink usable display area.

| Test Case | Illustrative Target Viewport | Usage Pattern | What to Observe |
|---|---|---|---|
| Wide desktop | approx. **1920 × 1080** | Open dashboard in browser | Layout, whitespace, Time series, multiple KPIs |
| Standard laptop | approx. **1366 × 768** | Investigate and switch tabs | Axes, legends, readable panel counts |
| Portrait/landscape tablet | approx. **1024 × 768** or **768 × 1024** | Touch and scroll | Variables, tables, tooltips, panel reflow |
| Phone | approx. **390 × 844** | Quick status check | Vertical scroll, numbers, links, tap targets |
| TV/meeting room | approx. **1920 × 1080** or real resolution | Distance reading, low interaction | Font size, status, timestamps, kiosk mode |
| Constrained presentation | Usable area during screen share/presenter view | Presenting | Hidden menus, nothing obscured, visible context |

**These are suggested test sizes**, not official Grafana breakpoints. For your organization’s real displays, measure usable area after OS display scaling, browser chrome, and conferencing tools.

### Additional Variants Worth Testing

1. Browser zoom at **100%** and **125% or 150%** to check users needing larger text.
2. **Light** and **dark** themes (if users are allowed to switch themes).
3. Unauthenticated/limited-permission states if legitimately supported in your environment.
4. Variables selecting **one service**, **multiple services**, and **All** if enabled.
5. Short **15-minute** vs. **24-hour** time ranges; charts may alter datapoint density and legends.
6. During **an incident** (multiple alerts firing) vs. **sparse data** (panels showing No data).

You do not need every physical device, but at minimum cover **large display, laptop, narrow viewport, and presentation mode** to prove the layout was not designed for just one screen.

## 6. Testing on Large Screens and TVs

A large monitor does not guarantee readable info. A TV several meters away offers wide pixel count yet a **tiny angular text size**.

### Large-Display Acceptance Scenario

1. Open the Overview dashboard on the real display or matching simulated resolution.
2. Stand at the typical operations-room viewing distance. Read `HTTP 5xx`, `p95 latency`, units, service names, and data status.
3. Confirm key KPIs sit **within the first viewport** without scrolling.
4. Check Time series: Y-axis has units, X-axis has clear timestamps, curves and thresholds are distinguishable.
5. Check tables: do column names overflow; is any column too narrow to identify the service or incident?
6. With multiple services, does the legend grow too tall and crush the plot area?
7. Check color palette under real TV brightness; can viewers distinguish services and states without relying on color alone?
8. Check refresh and timestamps. Never let **stale data** look real-time.

### Defects Often Seen Only on TVs

| Defect | Common Cause | Fix |
|---|---|---|
| Text still tiny despite large panel | Too many KPIs/series packed in one frame | Trim content, split panels, use clearly titled Stats |
| Too many charts, nowhere to focus | Missing information hierarchy | Group headline metrics, move details to another dashboard |
| Legend unreadable from afar | Long series names, too many values | Shorten legends, filter/Top N, and link out |
| Alert colors lack contrast | Palette works on laptop but fails on TV | Check directly; add labels/states/line styles |
| Long scrolling screen | Too many rows/repeated panels | Design a shorter overview; consider intentional playlists |
| Unclear whether viewing prod or staging | Environment variable hidden or off-screen | Show scope explicitly in dashboard title/panel descriptions |

TVs should prioritize **operational overview**. Tasks like reading long JSON logs, scrolling wide tables, or inspecting trace waterfalls belong at an engineer’s workstation rather than forcing TV viewers to squint.

## 7. Testing on Laptops and Small Monitors

Laptops are where engineers **actually investigate**. Though wider than phones, space is squeezed by browser toolbars, incident chat, and runbooks open side by side.

### Testing Time Series Panels

Around 1366 × 768:

- Does the title show the metric’s full meaning? `Latency p95` differs from `Latency`.
- Does the Y-axis carry the right unit? Seconds, milliseconds, requests/s, percent?
- Are X-axis timestamps recognizable without overlapping labels?
- Do tooltips show series and values without covering nearly the whole curve?
- Does a per-service legend consume over half the panel?
- Does an overly narrow panel cause Grafana to drop ticks/points or hide chart chrome?

In multi-service charts, **panel width** governs readability of both curves and legends. A per-route error chart may need **w=24** instead of w=12 in the classic grid. Increasing height cannot substitute for width when route names are long.

### Testing Tables

1. Identifier column `service`, error level, and p95 must be visible before horizontal scrolling.
2. Numbers must not clip minus signs, units, percentages, or decimal digits.
3. Long `message` columns wrap/truncate cleanly while preserving a path to open the full log during investigation.
4. Numeric columns sort **numerically**, not lexicographically like `"10%"`, `"2%"`.
5. Data links to Tempo or runbooks remain easy to click even in narrow cells.
6. Include a Time column or timestamp when showing logs/events so old records are not confused with the live incident.

For very wide tables, **horizontal scroll is acceptable on investigation dashboards**, whereas an overview table must display key columns before scrolling. Avoid cramming every metadata field and trace ID into fixed-width rows.

## 8. Testing on Tablets and Phones

Small screens are a tough test for **panel order**, **prioritization**, and **mouse-free interaction**.

### Touch Interaction Checklist

| Component | What to Test | Fix When Failing |
|---|---|---|
| **Variables** | Can you open Environment/Cluster/Service dropdowns? | Reduce variables on overview; build a quick-view dashboard |
| **Time picker** | Can you change range and clearly see active range? | Set sensible default range; provide clear drill-down links |
| **Stat** | Values, units, and names unclipped? | Trim text, avoid long titles, increase padding/room |
| **Time series** | Can you read legends/tooltips and distinguish lines? | Fewer series, highlight main series, open details on another page |
| **Table** | Key columns readable without excessive horizontal scroll? | Hide secondary columns, split detail table |
| **Data link** | Tappable, targets right service/time range? | Use clear links and verify on a touch device |
| **Drilldown** | Does opening Explore/logs/traces keep context? | Pass variables and time range; verify data sources |

**Never design interactions that rely solely on hover.** Phones lack desktop mouse hover. If critical details appear only when hovering a datapoint, provide another way to tap/view details or read them inside the panel/table.

### When the Dashboard Collapses to One Column

In some layouts/versions, panels stack vertically on narrow viewports. Check:

1. Does stacking preserve **KPI → trend → evidence**?
2. Does a narrow yet abnormally tall panel force scrolling across multiple screens?
3. Does a collapsed row hide an important alerting KPI?
4. Do repeated panels with `All` create dozens of stacked panels blocking the bottom of the page?
5. Are tables/histograms or Node graphs still usable in a very narrow frame?

If your Grafana version does not reflow in the desired order, creating a separate **quick-view dashboard** with fewer panels focused on status and links to the full dashboard is pragmatic. That **does not replace** testing the original dashboard on small devices.

## 9. Testing Full Screen, Kiosk, and Presentation Modes

Four easily confused modes:

| Mode | Purpose | Limitation |
|---|---|---|
| **Browser full screen** | Browser fills screen, minimal OS borders | Grafana may still show menus and toolbars |
| **Grafana kiosk/TV mode** | Hides part of Grafana chrome/navigation to focus on dashboard | Does not alter queries, permissions, or panel quality |
| **View panel / panel full screen** | Enlarges one panel for detailed presentation | Loses surrounding panel context unless guided |
| **Playlist** | Cycles through dashboards on a schedule | Does not replace single-dashboard analysis; risk of missing active slide |

Depending on Grafana version, **Kiosk mode** appears in the UI or via URL parameters like `?kiosk`, `?kiosk=tv`. **Check your actual Grafana version**, as command locations, parameters, and chrome hiding differ. Kiosk URLs are display modes only—**they never grant new access permissions**.

### Pre-Presentation Preparation Steps

1. Identify whether the audience needs **operational overview** or **evidence of a specific incident**.
2. Pick the right dashboard and verify data source, service, environment, cluster, and time range.
3. If presenting a past incident, use an **absolute time range** so data does not drift with real time.
4. For a live monitoring TV, choose a sensible **relative time range** and auto-refresh matching scrape intervals/backend capacity.
5. Open the dashboard normally first to verify titles, legends, thresholds, and data; then enable full screen/kiosk if available.
6. Re-check on the **actual projection display**, not just the presenter’s laptop.
7. Confirm title/service/environment/time range stay visible or explicitly noted once menus hide.
8. Test advancing panels/playlists or exiting back to normal mode; document how operators interact with it.
9. Ensure no sensitive data is accidentally exposed on public screens.

**Screen-sharing note:** video-conferencing bars, participant grids, or presenter overlays often cover the top-right corner where Grafana puts the time picker, refresh, or variables. Test in real share mode to check obscured regions.

### Playlists Do Not Guarantee Every Dashboard Gets Read

Suppose a playlist rotates 3 dashboards every 30 seconds. A complex chart with a tall log table gives viewers too little time to extract facts; operators should put **summary dashboards** in playlists with a way to open detail dashboards when needed.

Never set playlist rotation or auto-refresh based on “faster is always better”: factor in query latency, backend load, readability, and operational needs. Playlist creation and duration options vary by version; inspect the live UI.

## 10. Panel Resolution Can Change Displayed Data

This is a classic Grafana subtlety: the exact same expression in a wider vs. narrower panel can change **query resolution**, especially with Prometheus.

### Three Time Concepts That Are Not Synonyms

| Concept | Meaning | Can It Change on Resize? |
|---|---|---|
| **Scrape interval** | How often Prometheus scrapes targets | **No**, not from resize alone |
| **Query step / `$__interval`** | Evaluation step/resolution chosen by Grafana from range and point limits | **Potentially** |
| **`$__rate_interval`** | `rate()` window selected by Grafana from `$__interval` and configured scrape interval | **Potentially** |

Example traffic panel:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

For Prometheus, Grafana typically computes:

~~~text
$__rate_interval =
  max($__interval + scrape_interval, 4 * scrape_interval)
~~~

On a wide panel, Grafana may evaluate more datapoints. When the panel shrinks, `$__interval` can grow larger, altering both step and rate window. Curves can look **smoother**, making brief error spikes harder to spot.

This does **not mean small screens alter data inside Prometheus**; it is simply Grafana requesting data at a **different resolution** to fit drawable points.

### How to Verify

1. Select the same data source, labels, and **time range** on desktop and narrow screen.
2. Open **Inspect → Query** or Query inspector in your version.
3. Note the interpolated range selector (e.g., `[1m]`) and step/interval if shown.
4. Compare dispatched queries: are `step`, `maxDataPoints`, and `$__interval` identical or changed?
5. Confirm differences stem from resolution adjustment rather than changed service, environment, or missing data.
6. If the dashboard must catch brief peaks, open a detailed Time series or set a **fixed measurement window** when required by metric definitions, checking legibility as well.

**Do not force ultra-high Max data points just for denser lines.** A multi-day TV panel forcing Prometheus to return huge point counts creates heavy load without adding real scraped samples.

## 11. Dashboard Variables and Layout Across Screens

Chained variables `environment → cluster → service` work cleanly with plenty of space, yet on narrow screens dropdowns wrap across multiple rows; in kiosk mode they may hide or become awkward to reach.

### Variable Placement Rules

- Put filters that **truly define scope** where viewers notice them: Environment, Cluster, Service, Time range.
- Enable **Multi-value/All** only when viewers can handle the resulting series count; on a presentation display, `Service=All` can draw a hundred curves.
- Use short, clear labels: `Environment`, `Cluster`, `Service` instead of verbose technical IDs.
- Test dropdowns with one value, many selections, and when a previously chosen value becomes invalid.
- For non-interactive playlists/kiosks, pre-select valid defaults and **display scope in titles/descriptions** so viewers do not confuse staging with production.
- When opening dashboards via URL variables, test `var-environment`, `var-cluster`, `var-service` against real Grafana behavior; links do not guarantee current selections remain valid.

### Sample Scope-Testing Checklist

| Variable State | Test to Run | Defect to Catch |
|---|---|---|
| One service | Check on phone and TV | Service readable, no unexpected No data |
| Two services | Check legend, tooltips | Two series distinguishable by name and color |
| All services | Check performance and legend height | Overcrowded panel, heavy query |
| Switch cluster | Watch Service variable update | Stale service retained from previous cluster |
| Link from overview | Open target and compare time range | Lost environment/cluster during investigation |

Dashboard variables **are not a security mechanism**. If a viewer lacks permission to query production, enforce permissions at Grafana/data source/backend layers rather than hiding dropdowns in layout or kiosk mode.

## 12. Presenting Logs, Traces, and Specialized Visualizations

Not every visualization scales down safely the same way.

| Visualization | Good on Large Screen/Laptop | What to Handle on Small/Presentation Displays |
|---|---|---|
| **Stat/Gauge** | Quick metric summary | Keep values and labels large; never drop units |
| **Time series** | Time trends, multi-series | Trim series count, adjust legends, watch step/query |
| **Table** | Service/route metrics, log fields | Hide secondary columns, link to detail table |
| **Logs** | Reading log lines, fields, trace IDs | Avoid cramming long logs on TV; use counts/summaries and links |
| **Trace waterfall** | Inspecting spans and dependencies | Better on wide investigation displays than TV; open via data link |
| **Heatmap/Histogram** | Latency/duration distribution | Keep axes, bucket widths, and legends clear; watch binning changes |
| **Node graph** | Service topology and links | Dense graphs turn into tangled wires; narrow scope, open separate detail |
| **Canvas/Geomap** (if used) | Custom spatial/diagram context | Check coordinates, text, zoom, and tap behavior at every viewport |

**Canvas** is a **Grafana visualization** for placing elements on a panel canvas, not an adaptive dashboard layout mode. A Canvas diagram laid out cleanly on a large monitor can become cramped/hard to tap on phones. Never assume Canvas elements reflow like Tables or Auto grid.

### Investigating an Error on a Small Device

Instead of cramming every detail onto a tiny screen, follow this workflow:

1. Open overview; confirm Environment/Service and incident time.
2. Read Stat and p95/5xx Time series to assess severity.
3. Tap **Investigate** or a data link to the detail dashboard.
4. If needed, open Logs Drilldown to find logs with `trace_id`.
5. Open Tempo trace when a valid ID and permissions exist; on very small screens, move to a workstation to read the waterfall accurately.

**Investigation links should carry context**, though they cannot guarantee traces exist: Tempo has sampling, retention, and separate instrumentation requirements.

## 13. Performance Testing When Changing Layouts

Visible panel counts, Rows/Tabs grouping, or Repeated panels can impact dashboard loading experience. However, **a hidden panel or one inside a collapsed row does not always guarantee the backend stops receiving queries**; behavior depends on layout, plugins, version, and dashboard state.

### Controlled Testing

1. Record baseline config: panel count, time range, variables, auto-refresh, layout type, and viewport size.
2. Open the dashboard in a measurable state, using **Query inspector** on representative panels and approved request/latency tools.
3. Compare 1920×1080 vs. 390×844: query step, datapoint count, render time, series count.
4. Test `service=All` vs. a single service to measure cardinality cost.
5. With repeated panels, count spawned panels as variables change.
6. With Tabs/Rows, check whether hidden panels **actually still query** on your running version; never assume UI hiding equals backend optimization.
7. Measure **comprehension time**: even a fast-loading dashboard is useless if viewers must scroll past 30 panels.

### Distinguishing Three Problem Types

| Symptom | Possible Cause | Right Action |
|---|---|---|
| Slow on every viewport | Expensive queries/data sources, too many panels/series | Optimize queries, filters, panel count, and refresh |
| Slow only when selecting `All` | Cardinality, repeated panels, broadened queries | Bound scope and series count; layer dashboards |
| Fast yet hard to view on phone | Layout and text/legend sizing | Adjust layout/content; avoid arbitrary PromQL edits |
| Mobile Time series curve looks smoother | Step, max data points/rate window changed | Check Query inspector, compare same measurement rules |
| TV shows stale data | Auto-refresh off/failed, query or ingestion lag | Check timestamps, refresh, and scrape/pipeline |

**Do not blame Grafana’s frontend for every performance issue.** Prometheus, Loki, Tempo, browser, network, dashboard variables, and transformations can all contribute. Measure systematically before optimizing.

## 14. Layouts in Dashboard JSON and Provisioning

In classic grid, panel placement usually lives in `gridPos` inside dashboard JSON. Example of **two Time series panels** on the same row:

~~~json
{
  "panels": [
    {
      "id": 10,
      "type": "timeseries",
      "title": "HTTP requests/s by service",
      "gridPos": {"x": 0, "y": 8, "w": 12, "h": 9}
    },
    {
      "id": 11,
      "type": "timeseries",
      "title": "HTTP 5xx ratio by service",
      "gridPos": {"x": 12, "y": 8, "w": 12, "h": 9}
    }
  ]
}
~~~

This is an **illustrative snippet of panel positioning**, not a full importable dashboard JSON: it lacks queries, fieldConfig, data sources, dashboard metadata, and version-specific schema. It demonstrates `x=0,w=12` and `x=12,w=12` placing two panels across a 24-column row in classic grid.

### Why Check Exports from the Real Version?

- **Classic grid** and newer layouts can use different JSON/dashboard schema models.
- `gridPos` defines grid coordinates, not **CSS responsive breakpoints**.
- Copying/pasting or switching to Auto grid/Rows/Tabs changes how layout and state serialize.
- When dashboards are managed via **provisioning, Git, or IaC**, the managed source is where changes must be saved; direct UI edits may vanish on the next sync.
- Legacy dashboards migrated to newer Grafana versions need re-testing for panel order, layout, legends, and data links.

**Never edit JSON by guessing properties from another version.** Open panels in the UI, save, export from the target environment, and review diffs within your permissions. Avoid altering queries, permissions, or dashboard UIDs unnecessarily when adjusting layout.

## 15. Complete Acceptance Workflow for Three Screen Groups

Use this workflow as a dashboard review checklist before rolling out to an operations room.

### Phase A — Lock Criteria Before Opening the Browser

1. Identify target viewers: NOC/TV, SRE/laptop, on-call/mobile, or meeting room.
2. List **3–5 critical questions** the dashboard must answer: which service is failing, when it started, severity, where to go next.
3. Choose real data sources and metric names in the environment; define KPI units.
4. Fix Environment, Cluster, Service, and test time range.
5. Pick one **normal data** case, one **anomaly** case, and one **No data** case if lab data allows.

### Phase B — Desktop and Laptop Testing

6. Open desktop 1920×1080; inspect top area and tables/charts; note wasted space or unreadable panels.
7. Open laptop 1366×768; check titles, legends, time axes, tooltips, and tables.
8. Switch service and time range; verify queries keep scope and panels do not vanish from bad variables.
9. Click links from error panels to Logs/Tempo/Explore; verify service/time range, permissions, and target data.
10. Test short/long legends and multi-series views; ensure the most critical lines stay readable.

### Phase C — Tablet and Mobile Testing

11. Test 768 px tablet width and ~390 px phone width; if using a real device, test touch interactions.
12. Record vertical reading order, scroll distance to key KPIs, clipped table columns, and hard-to-tap links.
13. Test opening variable dropdowns, time picker, tooltips, and investigation links.
14. Increase zoom/font size to catch overlapping labels or unreachable buttons.
15. If a complex dashboard is unusable on phones, propose a **quick-view dashboard** and verify links back to the full page.

### Phase D — Presentation/TV Testing

16. Enable browser full screen/kiosk via your Grafana/device controls; confirm displayed environment, time, and service.
17. Check from the expected viewing distance that KPIs, states, and axis labels are legible.
18. If using a playlist, verify transition duration and that it cycles through the intended dashboards.
19. Test presentation mode with an **absolute** time range for past incidents; for live NOC mode, test auto-refresh and stale-data detection.
20. When screen-sharing, confirm no secrets are exposed, overlays do not block controls, and responders can exit kiosk to investigate.

### Phase E — Accuracy Verification and Handover

21. Use Inspect/Query inspector to compare queries and resolution across viewports when needed.
22. Confirm layout changes did not alter **metric definitions, aggregations, units, thresholds, variables, or links**.
23. Document defects, causes, fixes, and before/after screenshots for the same service/time range.
24. If managed via Git/provisioning, update config in the authorized source, import, and re-test on the target environment.
25. Ask someone else to perform a **dashboard reading walkthrough** without prior explanation: can they identify the right service, incident, and drill-down path?

## 16. Reusable Acceptance Table

| Check | Desktop/TV | Laptop | Mobile/Tablet | PASS Criteria |
|---|---|---|---|---|
| **Information order** | KPIs before details | KPIs and trends easy to reach | KPIs appear early on scroll | Viewers find priority metrics quickly |
| **Titles and units** | Readable from afar | Unclipped | Not lost on narrow panels | No confusion among percent, seconds, RPS |
| **Time range / timezone** | Clear in kiosk | Easy to change | Easy to confirm | Data matches question timeframe |
| **Variables** | Scope clearly shown | Editable and legible | Dropdown usable or quick-view exists | No staging/prod or cluster mixing |
| **Time series** | Clear axes/legends | Readable tooltips/lines | Core trend visible | Accurate queries and units |
| **Table/logs** | Not overly detailed | Key columns visible | Drill-down instead of full table | Core info not truncated |
| **Investigation links** | Path to details | Clickable | Tappable | Lands on right dashboard/Explore/Tempo |
| **No data / freshness** | Clear visual cue | Distinguishes null/zero/error | Not misread as healthy | Missing telemetry never hidden |
| **Performance** | Acceptable auto-refresh | Appropriate query latency | Does not spawn excessive panels | Measured cost and accuracy |
| **Permissions/security** | No public info leaks | Proper permissions | Links do not bypass auth | Kiosk is display-only |
| **Provisioning** | Deployed version accurate | Config persisted | Stable after reload | Layout survives sync |

### Sample Test Report Template

~~~text
Dashboard: Checkout overview
Grafana version: [record running version]
Data sources: Prometheus / Loki / Tempo (if used)
Environment / Cluster / Service: staging / stg-a / checkout
Time range: 2026-12-08 09:00–10:00, Asia/Ho_Chi_Minh (example)

Viewport / mode: Desktop 1920x1080; Laptop 1366x768;
                 Mobile 390x844; TV kiosk 1920x1080

Test 01: Top KPIs readable? PASS / FAIL
Test 02: Units / thresholds accurate? PASS / FAIL
Test 03: No overflow / overlap / clipped labels? PASS / FAIL
Test 04: Variables and time range accurate? PASS / FAIL
Test 05: Data links open right environment? PASS / FAIL
Test 06: No data distinguishable from zero? PASS / FAIL
Test 07: Performance acceptable? PASS / FAIL
Test 08: Kiosk / TV preserves context? PASS / FAIL

Issues found: [describe]
Fixes applied: [specific config]
Tester / test run: [record per internal workflow]
~~~

Timestamps in the template are **illustrative only**, not a real incident log. During handover, use your system’s actual timezone and time range, avoiding screenshots exposing sensitive data or access tokens unrelated to testing.

## 17. Common Layout Defects and Fixes

| Symptom | Cause to Check | Fix |
|---|---|---|
| 4 Stats fit desktop yet overlap text on phone | Width/height mismatch or auto-font limits | Trim content, reorder, build quick-view |
| Legend shrinks Time series plot to a sliver | Too many series/long names | Filter services, shorten legends, use drill-down links |
| Table needs horizontal scroll to show Service | Column order/width neglects identifiers | Organize fields; put Service and risk first |
| TV has wasted empty space | Panel sizes ignore priority | Enlarge key charts, drop duplicate panels |
| Kiosk hides whether prod is selected | Scope visible only inside hidden controls | Show scope in title/description |
| Resizing makes Rate curve unusually smooth | `$__interval`/`$__rate_interval` changed | Compare query/step, check calculation window |
| Time and axis labels clipped on small screen | Panel too narrow or layout doesn’t reflow as hoped | Widen panel, trim detail, or split |
| Node graph unreadable on phone | Too many nodes/edges | Filter topology or open detail page |
| Tooltips work only via hover | No touch interaction | Test touch; provide alternative links/details |
| TV auto-refreshes yet data stays stale | Ingestion/data source error or failed requests | Check freshness, telemetry source, queries |
| Playlist rotates past key slide too fast | Transition interval too short | Lengthen duration or build summary dashboard |
| Repeating by All makes page huge | Many repeated panels, broad queries | Limit scope, change design, measure load |
| Kiosk mistaken for public mode | Uncontrolled data source permissions | Enforce permissions in Grafana/backend |
| Layout edits vanish after reload | Provisioned dashboard | Edit managed source, deploy, and read back |
| Mobile link to Tempo opens wrong service | Wrong URL/variable mapping or time range | Verify parameters and target data |

**Diagnostic sequence:** confirm viewport/mode → check scope/time range → check rendering and interactivity → inspect queries/series if content differs → measure performance → verify provisioning source and permissions.

## 18. Hands-On Exercise: Accepting the Checkout Overview Dashboard

**Context:** Operations has a Grafana dashboard monitoring checkout via Prometheus, with optional Loki Logs and Tempo traces if configured. Learners must prove the dashboard works on laptops, phones, and TV/meeting displays—not merely looking nice on the author’s screen.

### Part A — Create a Meaningful Sample

1. Create or pick lab dashboard `Checkout overview`; record Grafana version and layout type.
2. Prepare metrics for requests/s, error ratio, p95 latency, and freshness from real data. If a metric is missing, document the data limitation.
3. Put key panels first, followed by Time series and related log/route tables.
4. For Prometheus, keep matching `service`/`environment` labels and check post-aggregation units; never change time range accidentally when comparing layouts.
5. Add at least one **Data link** to a detail dashboard/Explore or valid lab logs/traces.

### Part B — Test and Record Evidence

6. Open desktop 1920×1080. Note panels wasting space or hard to read.
7. Open laptop 1366×768. Check titles, legends, axes, tooltips, and table columns.
8. Open narrow ~390×844 viewport. Record panel order, scroll effort to key KPIs, touch usability of variables/links, and overflow bugs.
9. Test light/dark themes and 125% zoom if conditions permit.
10. Test one service vs. `All`/multi-value; check legend height and series count.
11. Use Query inspector to compare the same metric/time range across two viewports; note step/rate window differences if any.
12. Log at least **two observed defects or two risks to verify**, then fix layout and re-test.

### Part C — Presentation

13. Open the dashboard in browser full screen; if Grafana has kiosk mode, enable it and compare differences.
14. Confirm Environment, Service, and time range remain identifiable even with menus hidden.
15. Use an absolute time range to walk through an illustrative incident; compare with live relative range for NOC monitoring.
16. If playlists exist, test at least two dashboards and verify dwell time suffices to read core info.
17. Test investigation links and confirm exiting kiosk/returning to the dashboard when viewers ask for details.

### Part D — Acceptance

18. Complete the PASS/FAIL table in section 16 for at least desktop/laptop, mobile, and TV/kiosk.
19. Compare before/after: layout, series count, load time, accuracy of units/queries/thresholds.
20. If managed via provisioning, note config changes needed in the managed source and re-verify after sync in an authorized environment.
21. Write one paragraph explaining how the design still leads viewers **from signal detection to log/trace investigation**, rather than stopping at KPIs.

### Completion Criteria

| Deliverable | PASS When |
|---|---|
| Test matrix | Covers at least 3 viewport groups plus presentation mode |
| Purpose-built layout | Priority KPIs clear, never buried on narrow viewports |
| Legible data | Accurate names, units, thresholds, time range, scope |
| Interactivity | Variables, tooltips, tables, and links verified |
| Kiosk/TV mode | Viewers see scope, freshness, and can exit mode |
| Query consistency | Resolution/step shifts not mistaken for changed source data |
| Safety | No exposed secrets; kiosk never used as access control |
| Performance | Measured/observed latency and cardinality under real conditions |
| Maintainability | Layout persists after reload/provisioning |
| Improvement proof | Defects logged, concrete fixes applied, re-test passed |

### Self-Assessment Questions

1. Why can a dashboard that looks great on a 27-inch monitor still be unusable on a laptop?
2. What does `gridPos.w=12` mean in classic grid? Why is it not 12 pixels?
3. Why cannot you assume every Grafana dashboard automatically reflows into a single correctly ordered column?
4. What is the difference among browser full screen, Grafana kiosk mode, and panel full screen?
5. A TV shows `0.024` in the Error ratio panel without units. What is the interpretation risk?
6. When viewers have no mouse, which hover-dependent interactions need testing?
7. If narrowing a panel makes a `rate()` curve look smoother, which parameters should you inspect?
8. Why is hiding a panel inside a row/tab not proof the backend stopped executing queries?
9. In what two ways can selecting `All` Service affect layout and performance?
10. When kiosk hides dropdowns, how do viewers know whether they are looking at staging or production?
11. Why should a dashboard presenting a past incident usually use an absolute time range?
12. Does a Data link opening Tempo on mobile guarantee the trace exists and the viewer has permission?
13. Why is a full logs table generally unsuitable for distant TV viewing?
14. When editing layout on a provisioned dashboard, what must you do so changes are not lost?
15. What evidence proves a dashboard passed acceptance rather than just having a screenshot at one resolution?

## 19. Handover Checklist

1. **Identify devices and users:** NOC/TV, engineer/laptop, on-call/mobile, or meetings.
2. **Prioritize operational questions:** KPIs first, trends next, evidence and links after.
3. **Know actual layout behavior:** classic grid, rows/tabs/auto-grid per version; never guess reflow.
4. **Test multiple viewports:** desktop, laptop, narrow screen, zoomed views, and real presentation displays.
5. **Ensure semantic clarity:** names, units, thresholds, time range, environment, and data status.
6. **Verify device-appropriate interaction:** variables, tooltips, tables, touch, and links.
7. **Never confuse No data with 0:** missing telemetry must display accurately even in small panels.
8. **Preserve cross-signal context:** Prometheus metrics, Loki logs, and Tempo traces share matching scope/time range.
9. **Check query resolution:** resizing can alter step and `$__rate_interval`; account for this when comparing charts.
10. **Measure real load:** repeated panels, `All`/multi-value, refresh, and hidden panels can increase cost.
11. **Test full screen, kiosk, and playlists:** focus on content; never treat modes as permissions.
12. **Do not expose sensitive data on TVs:** protect access and shared displays.
13. **Maintain authoritative config:** with provisioning/Git, update the managed source and verify post-deploy.
14. **Record PASS/FAIL evidence:** before/after views, concrete fixes, re-tests, and confirmed limitations.

**Key Takeaway:** Flexible layout is a **dashboard’s ability to stay accurate, readable, and investigable across contexts**, not merely stretching panels automatically. Accept dashboards on the real screen sizes and presentation modes your operations team uses; when a device is too narrow for every detail, favor clear summaries and links to investigation dashboards instead of forcing everything into one frame.

### Official References

- [Grafana — Dashboards: Build dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/).
- [Grafana — Dashboard layouts](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/dashboard-layouts/).
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Playlists](https://grafana.com/docs/grafana/latest/dashboards/create-manage-playlists/).
