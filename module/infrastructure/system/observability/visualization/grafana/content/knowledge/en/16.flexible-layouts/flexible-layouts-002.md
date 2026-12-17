# Choosing Panel Size, Spacing, and Position by Priority

> **Chapter:** Flexible Layouts  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards for metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use panels, Explore, variables, transformations, data links, permissions, and provisioning to build layouts that are easy to follow, effective for incident investigation, and unambiguous when screen size, time range, or data scope changes.

## 1. Learning Objectives

After this lesson, learners can:

1. Determine **panel importance** from operational questions, the impact of missing a signal, required decision speed, and the next action.
2. Distinguish **size**, **spacing**, **position**, **reading order**, and **content priority**; never substitute panel size for measurement quality.
3. Arrange panels on a dashboard following **overview → anomaly → breakdown → evidence** so on-call responders detect and investigate quickly.
4. Organize Grafana’s **classic 24-column dashboard grid** using positional attributes equivalent to **x, y, w, h**, while recognizing that layout types and controls may vary by version.
5. Choose widths and heights suited to **Stat, Gauge, Time series, Table, State timeline, Logs**, and links to Traces/Explore.
6. Use **whitespace, content groups, Rows, titles, descriptive text, and links** to establish visual hierarchy.
7. Evaluate readability on large monitors, laptops, narrow screens, and for users needing accessibility support.
8. Explain the relationship between panel size, **Max data points**, query step, series count, transformations, and query cost; do not confuse “clearer chart” with “more accurate telemetry”.
9. Create layouts that remain consistent across **variables, dashboard links, provisioning, and access permissions**.
10. Complete the lab and justify why one panel is larger or appears before another.

**Central Question:** “Within the first 10–30 seconds of opening the dashboard, which signals will an on-call responder see first, what will they understand, and where will they know to click to verify?”

## 2. Layout Is Decision Prioritization, Not Just Decoration

A dashboard can contain all the right metrics and still be **hard to use** if viewers must scroll past 20 panels to find the error ratio or cannot tell current status apart from 24-hour statistics.

A good layout answers in order:

1. **What is happening?** Is the service showing errors, slowness, overload, or missing data?
2. **How severe is it?** Error ratio, affected request count, duration, and trend.
3. **Where is the scope?** Which region, service, route, version, dependency, or pod?
4. **Where is the detailed evidence?** Loki logs, Tempo traces, deploy annotations, runbooks.
5. **What decision or action comes next?** Investigate, escalate to an owner, mitigate per runbook, or verify recovery.

**Principle:** Panel order and area must match decision order. Do not enlarge a metric just because its widget looks visually appealing.

### 2.1. Three Attention Levels

| Level | Role | Examples | Suggested Position and Area |
|---|---|---|---|
| **P1 — Must see immediately** | Detect user impact and loss of observability | 5xx ratio, RPS, p95 latency, probe health, telemetry freshness | Top of dashboard; clear Stats and wide enough Time series |
| **P2 — Narrow the scope** | Find offending groups, compare pre/post deploy | 5xx by region/version/route; saturation; deployment annotations | Directly below P1, grouped by question |
| **P3 — Detailed evidence** | Inspect raw logs, traces, specific instances/routes | Error tables, LogQL, trace links, full lists, metadata | Lower down, expandable areas, or dedicated deep-dive dashboards |

P1/P2/P3 is merely a grouping convention used in this lesson, not a Grafana default severity level or labeling standard.

### 2.2. Example of Two Screens with the Same Data

**Hard-to-use layout:**

~~~text
┌──────────────────┬──────────────────┬──────────────────┐
│ 200 instance IDs │ Log details      │ Logo / long desc │
├──────────────────┼──────────────────┼──────────────────┤
│ Deploy metadata  │ Single pod CPU   │ Tiny error ratio │
├──────────────────┴──────────────────┴──────────────────┤
│ Table of 500 routes, requiring long scrolling          │
└────────────────────────────────────────────────────────┘
 5xx trend and SLO sit off the bottom of the screen
~~~

**Decision-driven layout:**

~~~text
┌──────────────┬──────────────┬──────────────┬──────────────┐
│ Health       │ 5xx ratio    │ RPS          │ p95 latency  │
├──────────────┴──────────────┼──────────────┴──────────────┤
│ 5xx ratio over time         │ RPS + p95 over time         │
│ with deploy annotations     │ compare pre and post incident│
├─────────────────────────────┼─────────────────────────────┤
│ 5xx by region/version       │ Top errors by route         │
├─────────────────────────────┴─────────────────────────────┤
│ Drilldown: Explore Prometheus / Loki logs / Tempo traces  │
└───────────────────────────────────────────────────────────┘
~~~

The second layout puts critical signals where they are easy to find, then breaks them down and opens evidence. It does not need more panels to be more effective.

## 3. Choosing Panel Importance by Operational Question

Before moving panels around, build a **classification table**. Do not prioritize simply by how often a metric is mentioned in documentation.

| Question | Signal | Decision Supported | Typical Priority |
|---|---|---|---|
| Are users being impacted? | Availability, 5xx, latency, traffic | Incident detection/triage | P1 |
| Is telemetry still trustworthy? | Freshness, No data, up/probe | Can other Stats be trusted? | P1 |
| Are errors concentrated in one region/version? | 5xx by region, version, route | Scoping and rollout checks | P2 |
| Is a component overloaded? | CPU, queues, connections, saturation | Bottleneck investigation | P2 |
| What changes occurred? | Deploy, config, incident annotations | Correlating timestamps | P2 |
| What patterns appear in error logs? | Loki log streams and fields | Finding error signatures | P3 |
| Which dependency is slow for requests? | Tempo trace spans | Inspecting request paths | P3 |
| How many labels does each pod have? | Long metadata table | Deep diagnostics | P3 |

Priority **depends on persona**. For someone investigating network incidents, per-node saturation/latency may be P1. For a checkout service SRE, business 5xx and traffic typically sit closer to the top.

### 3.1. A Scoring Method for Grounded Discussion

A team can try scoring each panel on three criteria from 1 to 3:

- **Impact if missed (I):** 1 = low, 3 = major user impact.
- **Urgency (U):** 1 = can check later, 3 = needed immediately upon opening.
- **Actionability (A):** 1 = reference info, 3 = leads to clear investigation/mitigation.

Illustrative score:

\[
P = 3I + 2U + A
\]

Example:

| Panel | I | U | A | P |
|---|---:|---:|---:|---:|
| Checkout 5xx ratio | 3 | 3 | 3 | 18 |
| Telemetry freshness | 3 | 3 | 3 | 18 |
| p95 latency | 3 | 2 | 3 | 16 |
| Pod metadata table | 1 | 1 | 2 | 7 |

This is a **discussion tool**, not a standard Grafana formula. You must also weigh reliability, audience size, query cost, and screen legibility. An important panel with unreliable data should not be highlighted without warning labels.

### 3.2. Secondary Criteria for Choosing Area

Two panels with the same priority do not necessarily share the same size:

- **Stat** usually only needs a number, unit, title, and state → a small tile may suffice.
- **Time series** needs horizontal width to show changes over time → a wider panel.
- **Table** needs width for columns and height for readable rows → should not be squeezed to Stat size.
- **State timeline** needs width for the time axis and height for the number of groups → depends on row count.
- **Logs** have long lines and many fields → usually need reading room or opening in Explore.
- **Traces** have span trees and expand/collapse interactions → usually fit a dedicated detail page/Explore better than a tiny panel.

**Size follows information requirements**, not severity alone.

## 4. Grafana’s Grid and Panel Coordinates

In Grafana’s **classic grid dashboard style**, horizontal space is typically divided into **24 logical columns**. Each panel has a position and size in a form equivalent to:

~~~json
{
  "gridPos": {
    "x": 0,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

Conceptual meaning of the fields:

| Field | Meaning | Example |
|---|---|---|
| **x** | Starting column position from the left | x=0 |
| **y** | Starting logical row position from top to bottom | y=0 |
| **w** | Width in logical columns | w=12: half of the 24-column grid |
| **h** | Height in grid units | h=8: taller than a Stat at h=4 |

In a 24-column grid, a normal panel must satisfy **x ≥ 0**, **w > 0**, and **x + w ≤ 24**. Values of y/h are in grid units, **not fixed pixels across all screens**.

Some Grafana versions offer other flexible layout experiences such as auto grid, Rows, or Tabs, and the saved schema may differ. Therefore, the `gridPos` examples below apply to **classic grid/corresponding formats**, rather than asserting that every new dashboard saves the exact same structure.

### 4.1. Easy-to-Arrange Horizontal Sizes

In the 24-column grid:

| Panels per Row | Width per Panel | Example |
|---|---:|---|
| 1 | 24 | Wide overview chart |
| 2 | 12 | Two comparative Time series |
| 3 | 8 | Three metric groups of equal importance |
| 4 | 6 | Four KPI Stats |
| 6 | 4 | Only for very compact KPIs/indicators, if legible |

Do not treat this as a mandatory formula. If a title, unit, or value becomes unreadable at w=6, increase the width, shorten labels intentionally, or reduce the number of panels.

### 4.2. Valid x, y, w, h Layout Example

~~~text
Row 1 (y=0, h=4):
  Health        x=0  w=6
  Error ratio   x=6  w=6
  RPS           x=12 w=6
  p95 latency   x=18 w=6

Row 2 (y=4, h=9):
  Error ratio time series    x=0  w=12
  RPS + latency time series  x=12 w=12

Row 3 (y=13, h=9):
  5xx by region/version      x=0  w=12
  Top failing routes         x=12 w=12
~~~

On each row, adjacent panel widths sum to 24 with no logical overlap. A real dashboard may have Grafana automatically reposition panels during drag-and-drop or collision resolution; inspect the result after saving.

### 4.3. Height Is More Than “Just Enough to See”

- A small Stat h can work if title, number, unit, and threshold are not clipped.
- Time series with h too low causes multi-series lines, legends, and annotations to overlap.
- Table with h too low shows only one row, forcing users to scroll despite plenty of horizontal space.
- Logs with h too low makes reading timestamps/messages painful.
- State timeline h must scale with the number of services/regions displayed.

**Do not mechanically give every panel the same height.** Visual balance matters, but never at the expense of readable data.

## 5. Building Hierarchy: Top Space Belongs to Essential Signals

A four-tier arrangement:

~~~mermaid
flowchart TD
    A["Tier 1: Current status overview"] --> B["Tier 2: Trends and event markers"]
    B --> C["Tier 3: Breakdown by region, version, route"]
    C --> D["Tier 4: Logs, traces, raw details, and runbooks"]
~~~

### 5.1. Tier 1 — Glanceable in Seconds

Typically includes 3–5 representative KPIs:

- Availability or health probe, clearly stating the **type of health**.
- 5xx error ratio plus required denominator/traffic.
- Request rate, with unit requests/s.
- p95 latency, with proper seconds or milliseconds unit.
- Source freshness/No data if telemetry loss poses a major risk.

Stats should have **adequately sized numbers**, short titles, accurate units, and meaningful value mappings/thresholds. For time-sensitive metrics, a small trend/sparkline can be shown if supported by the visualization and configuration, though it cannot replace a clear Time series below.

### 5.2. Tier 2 — Progression Over Time

Place wide, prominent Time series:

- Error ratio and failed request count over the same scope.
- RPS, p95 latency, saturation.
- Deployment annotations/incident markers on charts that support them.

This tier usually needs **more area than** Stats because the question is “when did the signal change, how long did it last, and what events align with it?”.

### 5.3. Tier 3 — Locating the Impact

Breakdown panels:

- 5xx by region and deployment version.
- Top routes with errors; paired with traffic to avoid noisy ratios.
- Queue depth, CPU throttling, or database latency by dependency.
- State timeline by service or region.
- Table of error signatures, endpoint/status codes.

With many groups, prefer **Top N stating selection criteria and how to inspect the rest**. Do not hide a low-traffic but critical service inside an Other row without a drill-down path.

### 5.4. Tier 4 — Evidence and Action

Detail sections may include:

- A Logs panel with a moderate line limit or a direct link to Explore Loki for the selected time range.
- Trace ID links or Explore Tempo.
- An event table containing deploy/incident timelines.
- Dashboard links to runbooks, release details, postmortems.
- Configuration/pod metadata tables for deep investigators.

Do not place a tiny trace frame where users cannot expand the span tree. For lengthy details, **linking to a dedicated workspace** can be better than cramming them into an overview dashboard.

## 6. Choosing Size by Visualization Type

| Visualization | Suggested Starting Width | Suggested Height | What Must Be Readable |
|---|---|---|---|
| **Stat / status** | 6–8 columns | Low–medium | Name, number, unit, No data, freshness |
| **Gauge** | 6–8 columns | Medium | Value, scale, thresholds, no clipped labels |
| **Time series** | 12–24 columns | Medium–tall | Time axis, legend, fluctuations, and annotations |
| **Bar chart** | 12–24 columns | By group count and name length | Group names, values, and order |
| **Bar gauge** | 8–12 columns | By row/series count | Important labels not truncated |
| **Table** | 12–24 columns | By rows needing reading | Key columns, units, sorting, links |
| **State timeline** | 12–24 columns | Tall per region/service count | State segments and timestamps |
| **Status history** | 12–24 columns | Tall per rows/sample cadence | No data intervals and timestamps |
| **Logs** | 16–24 columns or Explore | Tall | Timestamp, service, severity, message |
| **Traces** | Drill-down/Explore page | By spans | Call tree, timing, dependencies, attributes |

These numbers are **starting points in the classic grid**, not rigid rules. Other layouts or narrow screens may arrange differently, and a dashboard with only two key panels can easily give each full width.

### 6.1. Do Not Compare Only by Absolute Width of Numbers

A Stat displaying “0.03” is less clear than “3.0% 5xx / 5m”. A large tile with the wrong unit can be more dangerous than a small tile with an accurate definition.

For very long numbers, use compact formatting where appropriate while keeping hover/description or query access to exact values.

### 6.2. Time Is a Critical Information Dimension

Time series contain timestamps `t` and need enough horizontal width to reveal a 30-second spike among many points. However, **widening a panel** does not make Prometheus scrape faster; it may cause Grafana to compute different Max data points/intervals and send a different step, depending on configuration.

When investigating a missed spike, inspect time range, query step, rate window, raw data, and retention—do not just drag the panel wider.

### 6.3. Table Height Must Support Action

A Top 10 error table with 10 rows and columns for route, errors, RPS, and error ratio usually needs much more height than a Stat. If the available area shows only 2 rows, you can:

- Increase height.
- Reduce columns or use Organize fields sensibly.
- Move the long table to a detail dashboard.
- Use pagination/filtering when supported by the version.
- Keep a short Top 5 table on the overview and link to the full table.

Do not delete the request count column when sorting by error ratio, because viewers need the denominator to judge reliability.

## 7. Spacing and Whitespace: Grouping Tools

**Whitespace** helps viewers’ eyes recognize which panels belong to different question groups. However, overusing empty space can push P1 below the fold.

### 7.1. Three Useful Spacing Levels

| Level | When to Use | Example |
|---|---|---|
| **Tight** | Two panels answering the same question | Error ratio and traffic in the same row |
| **Medium** | Transitioning to a related analysis group with a different purpose | Top KPIs → Time series |
| **Clear/Larger** | Starting an info group requiring a different action | Overview → Logs/Traces/Raw detail |

In the classic grid, much spacing comes naturally from the grid/panel chrome and row placement; there is no need to create large “empty panels” just to make a page look pretty. Use Rows, section headings, or Text panels when they help viewers recognize a new section.

### 7.2. Group by Question, Not by Owning Team

For example:

- **“Are users affected?”**: 5xx, availability, latency, RPS.
- **“Where is the impact concentrated?”**: region, service version, route.
- **“Where might the cause be?”**: dependencies, queues, databases, logs/traces.

This is usually easier to read than rigidly splitting into “team A panels, team B panels, team C panels” when an on-call responder needs to trace an incident flow across teams.

### 7.3. Reduce Decorative Boundaries

Panels already have headers and borders/backgrounds depending on the theme. Adding extra divider lines, blank Text panels, or tall horizontal spacers can fragment information.

A practical rule: **if removing a gap or border still leaves the content grouping clear to viewers, consider removing it**.

### 7.4. Keep Correlated Panels Side by Side

Panels meant to be compared should sit close together:

- Error ratio next to RPS to show traffic denominator.
- p95 next to dependency latency to compare timing.
- Pre/post-deploy along a shared time axis.
- Healthy/Degraded state next to the Time series explaining the state.
- New and old versions using the same scale when compared directly.

Do not separate error ratio from RPS by five loosely related panels; scrolling up and down increases the risk of misreading time or environment.

## 8. Panel Position and Reading Direction

### 8.1. Left to Right, Top to Bottom

In many Vietnamese/English reading contexts, information is typically scanned from the top and from left to right. Therefore:

- Put the P1 group on the first row.
- Within the same row, place fast-decision signals first.
- Put supporting evidence panels **directly below** alerting panels when possible.
- Provide group titles for the next layer of analysis.
- Do not assume everyone views on a full-width monitor; test on a laptop.

Layout is not an absolute law of human eye behavior. Test with real users and avoid hiding urgent signals in low-attention spots.

### 8.2. Pair Two Panels Side by Side When Comparison Makes Sense

Good:

~~~text
┌───────────────────────┬─────────────────────────┐
│ Error ratio prod      │ RPS prod                │
│ Same service/time     │ Same service/time       │
└───────────────────────┴─────────────────────────┘
~~~

Misleading:

~~~text
┌───────────────────────┬─────────────────────────┐
│ Error ratio prod      │ RPS staging             │
│ Last 1h               │ Yesterday               │
└───────────────────────┴─────────────────────────┘
~~~

If intentionally comparing two environments or two time ranges, **explicitly label scope and time shift** so viewers do not assume they match.

### 8.3. Regions Requiring Fast Response Priority

The top area of a dashboard is usually best suited for:

- Time picker and key variables.
- Active user-impact metrics.
- Missing-telemetry notices, if any.
- A few primary investigation paths.

Do not put a list of 30 variables or a long instruction block at the top that pushes P1 metrics out of the initial viewport. Rarely used variables can move to detail dashboards or appropriate navigation structures.

## 9. Organizing Long Dashboards with Rows and Dedicated Pages

When a dashboard has many panels, the solution is not always shrinking every panel until unreadable.

### 9.1. Use Rows When Helping Viewers Switch Detail Levels

Some Grafana dashboard modes support **Rows/collapsible groups** depending on version and layout. You can organize as:

~~~text
[01] Health & User Impact       (expanded by default)
     KPI, 5xx, RPS, latency

[02] Scope & Change Events      (expanded or role-dependent)
     Region, version, deployment markers

[03] Infrastructure Details     (collapsed until needed)
     CPU, memory, queue, connection pools

[04] Logs & Trace Investigation (collapsed or linked out)
     Log patterns, trace links, raw details
~~~

Collapsing a Row does not mean telemetry disappears; it is simply a UI organization choice. Query behavior of collapsed panels can differ by version and plugin; measure rather than assuming it always reduces load.

### 9.2. One Dashboard Is Not Always Enough for Every Persona

You can design two pages:

- **Service overview:** very few panels, suited for the first 30 seconds on call.
- **Incident investigation:** includes region/version/route breakdowns, logs/traces, deployment events, and richer controls.

When multiple teams use the system, dedicated dashboards for database/network can be added while keeping two-way links. Repeating every panel across every dashboard drives up cost and maintenance.

### 9.3. Put Links Where Users Need Them

A data link next to a 5xx peak is more useful than an undirected list of links at the bottom of the page. However, distinguish:

- **Panel data link:** opens Explore or a detail dashboard with variables/time range.
- **Dashboard link:** switches to another dashboard.
- **Correlation/exemplar:** jumps from metric/log to trace when data and configuration support it.

Links need to **work under the Viewer role**, not only when logged in as Admin.

## 10. Balancing Panel Count with Useful Content

A 50-panel dashboard can be technically accurate yet cognitively overwhelming. Before adding a panel, ask:

1. Does it answer a question not already answered by another panel?
2. Does it change an action or decision?
3. Could it become a field/breakdown on an existing panel?
4. Is there a variable that narrows scope instead of duplicating 20 panels?
5. Should it live on a detail page/Row rather than on the overview?

### 10.1. Do Not Duplicate Panels Just Because There Are Many Regions

Grafana has mechanisms to repeat panels or Rows by variable (depending on version/layout). Repeating by region can quickly generate dozens of charts.

Risks:

- Each panel becomes too narrow.
- Ordering after variable changes becomes unpredictable.
- Query count and data volume increase.
- Viewers must scroll heavily to find the failing region.

Consider a Time series with **sum by(region)** or a Top N Table by region, then drill down into a single region with a variable.

### 10.2. Do Not Strip Context Just to Minimize Panel Count

If you cut from 20 panels to 4 panels but drop **RPS**, viewers see error ratio without knowing whether there is traffic. Trim based on **supported actions**, not raw panel count.

## 11. Layout by Signal Type: Metrics, Logs, and Traces

Grafana can query multiple datasources, but you should not force every signal type into the same panel shape and area.

### 11.1. Metrics — Fast to Detect, Great for Timelines

Prometheus metrics typically fit:

- Stat: current status/summary.
- Time series: trends and deploy markers.
- Table/Bar chart: comparing regions, routes, versions, dependencies.
- State timeline: clearly defined states.

Example error ratio assuming real metrics and labels exist:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

The panel needs a percent unit matching the data scale and RPS beside it. A ratio of 0 when there are no requests or missing numerator does not automatically mean Healthy; inspect denominator and No data.

### 11.2. Loki Logs — Text-Heavy, Needs Reading Room

LogQL example for a service with JSON logs:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Long log messages are hard to read in narrow panels. Options:

- A short table of **top error patterns** (if supported by data and plugins).
- A wide Logs panel with sufficient height.
- A link to **Explore Loki** to read raw logs for the spike’s time range.

**Do not treat the number of lines displayed in a Logs panel as total error count** if the query has a line limit.

### 11.3. Tempo Traces — Suited for Interactive Investigation

Illustrative TraceQL:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

A trace may contain dozens of spans and metadata. On an overview, you usually only need:

- Links to slow/failing traces in the interval.
- A related trace ID, if exemplar/correlation is available.
- Properly aggregated latency or dependency metrics if supported by the stack.

Reading span trees belongs in **Explore/Traces Drilldown or a page with adequate space**. Do not assume every Grafana/Tempo version provides the exact same embedded trace tree widget.

### 11.4. Multi-Signal Path

~~~mermaid
flowchart TD
    A["5xx Stat rises — top row"] --> B["Time series pinpoints timing"]
    B --> C["Region/version/route table narrows scope"]
    C --> D["Explore Loki over error window"]
    D --> E{"Has trace_id and Tempo ingest?"}
    E -->|Yes| F["Open detailed trace in Tempo"]
    E -->|No| G["Search by service/time or check instrumentation"]
    F --> H["Verify dependencies and hypotheses"]
    G --> H
~~~

A layout following this path reduces repeated searching. If links are unconfigured or lack permissions, note it clearly so viewers do not assume “no trace exists”.

## 12. Arranging Variables and Time Picker for Usability

A dashboard with multiple variables usually needs a **scope-based order**:

~~~text
[Datasource ▼] [Environment ▼] [Region ▼] [Service ▼] [Version ▼]
[Time range: Last 1h] [Refresh: 30s]
~~~

Illustrative order:

1. Datasource when users are allowed to pick one.
2. Environment (prod/staging/lab).
3. Region/cluster.
4. Service.
5. Version, route, or instance when drill-down is needed.

Variable order can differ by dashboard; keep **parent before child** to avoid selecting a service/instance from an old environment.

### 12.1. Control Order and Panel Position Must Be Consistent

If variables select **service=checkout, region=A**, every service-level panel should use that scope or explicitly state exceptions.

For example, a dashboard intentionally comparing region A and All Regions is valid; however, if both panels are simply titled “RPS”, viewers will compare them mistakenly.

### 12.2. Too Many Variables Can Crowd Out the Top Area

If a dashboard has 12 dropdowns, the top area can be consumed by controls, pushing P1 down. Consider:

- Consolidating or removing variables unnecessary for the overview use case.
- Keeping a service overview at a stable scope and drilling down to a detail page for version/instance.
- Ordering dependent variables logically.
- Using concise variable names and descriptions if needed.
- Checking rendering on laptops and phones if the team uses them.

### 12.3. Dashboard Auto-Refresh Does Not Change Size Semantics

A panel may refresh every 30s while Prometheus scrapes every 60s. Making a Stat wider or querying more frequently does not create extra samples. You still need freshness/No data indicators and query semantics checks so viewers know if the displayed number is trustworthy.

## 13. Resolution and Performance: Large Panels Also Have a Cost

A wide Time series may prompt Grafana to pick **higher Max data points** or a smaller query interval based on display width, depending on datasource configuration. Thus, widening a panel can alter point count and query cost.

### 13.1. Illustrative Example

Time range = 1 hour = 3,600 seconds.

- Panel targeting 300 points → rough interval **12 seconds/point**.
- Panel targeting 600 points → rough interval **6 seconds/point**.

Grafana may round values and apply **Min interval/Min step**, so this is only a directional estimate. If Prometheus scrapes at 15s, a 6s step does not generate extra raw samples.

### 13.2. Performance Factors to Check

| Factor | Impact | Action |
|---|---|---|
| **Panel count** | Many concurrent queries | Keep only necessary panels on overview |
| **Series count** | Many labels, large responses | Aggregate/limit grouping appropriately |
| **Max data points** | Target query/display resolution | Tune to informational value |
| **Min interval/Min step** | Floor for interval/step depending on plugin | Balance against scrape cadence and spikes to catch |
| **Time range** | Long history creates heavy queries | Separate overview and dedicated incident dashboards |
| **Transformations** | Post-query processing, sometimes large data | Push sensible aggregations down to backend when needed |
| **Repeated panels** | Query count grows with variable | Consider multi-series/Table instead of repeating |
| **Logs limit** | Displayed lines may not cover everything | Filter accurately and open Explore |
| **Trace search limit** | Does not cover all traces | Check sampling/retention/search behavior |

### 13.3. Query Inspector Is the Verification Tool

After resizing a Time series:

1. Note the time range, datasource, and query expression.
2. Open **Query Inspector** or the equivalent feature.
3. Record step/interval, series count, point count, and query duration when available.
4. Change only the panel size.
5. Re-run and compare results under the same time range/filters.
6. Verify the panel still preserves spikes without becoming overloaded.
7. Keep the configuration best suited to the operational question.

Do not claim resizing definitely changes step if the inspector shows the backend still receives the same parameters.

## 14. Preventing Layout from Causing False Conclusions

### 14.1. Large Green Panel with Stale Data

A large Stat shows **Healthy**, while a small “Last scrape” panel at the bottom of the dashboard reports the last sample was 20 minutes ago. Viewers look only at the top Stat and miss the telemetry outage.

**Solution:** bring freshness up to P1, add No data alerts, and avoid using Last not null in a way that hides gaps.

### 14.2. Standalone 5xx Ratio

If error ratio=50% while RPS is near 0 from only two requests, reliability and impact differ completely from 10% across one million requests.

**Solution:** place requests/s or request count near error ratio, with matching time range and service/region scope.

### 14.3. p95 Next to a Panel with a Different Unit

One latency panel calculates seconds while the adjacent panel shows milliseconds without clear unit labels; viewers may think there is a 1,000x discrepancy.

**Solution:** align units, titles, thresholds, and scope before using side-by-side placement for comparison.

### 14.4. Auto-Scaled Y-Axes Creating Illusions

Two adjacent Time series have different auto-scaled Y-axes. Two curves with similar relative visual amplitude do not mean equivalent absolute values.

**Solution:** display clear axes/units, share scales when direct comparison is needed, and state differences if scales cannot be unified.

### 14.5. Logs at the Very Top Hindering Detection

Logs can be vital in an incident, but placing a 24-column × 20-row logs frame at the top of a dashboard can push SLIs off-screen.

**Solution:** keep a concise log summary/link near alerting panels; put detailed raw logs lower down or in Explore.

### 14.6. Color Replacing Language

A State timeline with red/green blocks but no legends/labels is hard to read for colorblind users, users on different themes, or newcomers.

**Solution:** add state names, clear thresholds/legends, No data descriptions, and where possible also use position, text, icons, or shapes to distinguish states.

## 15. Readability Across Screen Sizes

A dashboard designed on a 27-inch monitor can be hard to use on a 13-inch laptop or phone screen. **Intentional testing** is required instead of assuming layouts always scale ideally.

### 15.1. Three Test Scenarios

| Context | Questions to Check |
|---|---|
| **Large/NOC display** | Are P1 KPIs readable from a distance? Are colors/markers legible? |
| **On-call laptop** | Does opening the dashboard show health/5xx/RPS before scrolling? |
| **Narrow/mobile screen** | Do panels reorder unexpectedly? Are titles/legends/links still usable? |

How Grafana reflows panels on narrow screens depends on version, layout type, and plugins. **Do not rely on an untested fixed responsive rule.**

### 15.2. Optimizing When Panels Narrow

- Reduce Stats per row, increase `w`, or intentionally shorten titles.
- Move legends to positions with sufficient room.
- Keep only main curves on overview Time series; move other breakdowns to Tables/Explore.
- Do not cram full metric explanations into titles; use descriptions/tooltips/links.
- Verify units and thresholds remain legible.
- Keep click targets/data links clear enough for users.

### 15.3. Do Not Force Mobile into a Shrunken Desktop Screenshot

On small screens, the goal is preserving the **decision sequence**: status → impact → trend → drill-down. A 12-column table may need a detail page or a different presentation rather than being squeezed into a narrow box.

## 16. Accessibility and Visual Language

### 16.1. Do Not Rely on Color Alone

A red and green Stat need text/units or descriptions to differentiate them. For states:

- Healthy;
- Degraded;
- Down;
- Unknown.

Each state should have explicit mappings/labels when supported by the visualization. Color serves as a secondary cue, not the sole source of meaning.

### 16.2. Titles Informative Enough to Stand Alone

Good:

- **Checkout 5xx ratio — 5m, prod**.
- **p95 latency — checkout, seconds**.
- **Top 5 routes by 5xx count — Last 1h**.
- **Error logs — Loki, checkout**.

Hard to use:

- **Chart 1**.
- **Value**.
- **Latency** (missing latency type, unit, service).
- **Healthy** (unclear whether scrape state or business state).

A panel should make sense even if a viewer is not looking at the entire page.

### 16.3. Reading Order and Keyboard Navigation

When using interactive elements (dropdowns, panel menus, data links), verify they work with keyboards/team devices and are clearly recognizable. Avoid packing tiny dense links inside one panel where users struggle to click the right one.

### 16.4. Text Content Inside Charts

If a legend takes up 50% of a Time series area, even a w=12 chart loses room for data. You can:

- Reduce series count via queries/variables.
- Use consistent display names.
- Relocate the legend to a position supported by your version.
- Split the dashboard if there are too many groups.
- Use a separate Table when exact numeric comparison matters more than curves.

## 17. Organizing Annotations and Incident Markers

A large Time series is usually suited for annotations:

- Deployment started/completed.
- Rollback.
- Config change.
- Incident declared/resolved.

### 17.1. Enough Width Is Needed to Read Markers

If a Time series is squeezed into a w=6 box, deploy lines may sit too close together to tell apart. For rollout-analysis use cases, give the 5xx time series w=12–24 to show **before–during–after** deployment.

### 17.2. Separate Events and States

A deployment success does not mean business health is Healthy. Maintain separately:

- Annotations for CI/CD events.
- Metrics and State timelines for state.
- Incident events/tables for response timeline.
- Logs/traces for root-cause evidence.

Placing panels next to each other does not prove causality; verify version/region, time range, ingestion delay, and alternative hypotheses.

### 17.3. Consistent Time Handling

Set an explicit dashboard timezone, use a shared time picker, and check panel overrides. Never place a Time series in UTC next to a log table in another timezone and compare them by text strings like “14:05” without timezone labels.

## 18. Layout Configuration in Dashboard-as-Code

A provisioned dashboard can store panel positions and sizes, allowing changes to be reviewed like code. For **classic grid** format, below is an **illustrative JSON snippet of the panels section**, not a full import-ready dashboard JSON:

~~~json
{
  "panels": [
    {
      "id": 1,
      "type": "stat",
      "title": "Checkout health",
      "gridPos": {"x": 0, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 2,
      "type": "stat",
      "title": "5xx ratio (5m)",
      "gridPos": {"x": 6, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 3,
      "type": "stat",
      "title": "Requests/s",
      "gridPos": {"x": 12, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 4,
      "type": "stat",
      "title": "p95 latency",
      "gridPos": {"x": 18, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 5,
      "type": "timeseries",
      "title": "5xx ratio over time",
      "gridPos": {"x": 0, "y": 4, "w": 12, "h": 9}
    },
    {
      "id": 6,
      "type": "timeseries",
      "title": "RPS and latency context",
      "gridPos": {"x": 12, "y": 4, "w": 12, "h": 9}
    }
  ]
}
~~~

This snippet **omits** datasources, targets/queries, fieldConfig, options, schema/metadata, and many other fields. In production, use the official format corresponding to your Grafana version, validate schema, import/provision in a test environment, and inspect rendering. Dashboards using other layouts may not use `gridPos` in the same way.

### 18.1. Checking Layout Consistency

During code review:

- Panels on the same row sum to width 24 or are placed intentionally.
- No logical overlaps.
- y/h values do not create unreasonable blank gaps.
- IDs and titles are consistent.
- P1 panels remain at the top of the page after changes.
- Queries and thresholds are not lost when editing layout.
- Datasource UIDs and variable references match the target environment.
- Provisioned dashboard renders cleanly across multiple screen sizes.

### 18.2. Do Not Edit Out-of-Scope Config Files Directly

In the practice module, learners only edit lab dashboards or follow authorized workflows. Do not arbitrarily edit a provisioned production dashboard through the UI if the management system will overwrite the change on the next sync.

### 18.3. Repeated Panels and Rows in Configuration

When repeating by variable is configured, the number of displayed panels depends on variable values and can change over time. Test with **1, 5, and many selections**, especially on narrow screens and when tenants have varying region counts.

## 19. End-to-End Layout Design Workflow

### 19.1. Step 1 — Identify Persona and Actions

Example persona: **checkout on-call SRE**. First questions:

- Do we need to declare an incident?
- Is there user impact?
- Are errors related to a deployment?
- Where should we break down first?
- Which evidence should we open next?

If the dashboard is for executives, technical depth and detailed panel count will differ.

### 19.2. Step 2 — Inventory Existing Panels

Create a table:

| Existing Panel | Question | Priority | Action |
|---|---|---|---|
| Error ratio 5m | Are users experiencing errors? | P1 | Move to top |
| RPS 5m | Traffic and denominator? | P1 | Place next to error ratio |
| p95 latency | Is it slow? | P1 | Place next to RPS |
| up target | Is telemetry stable? | P1/P2 by risk | Provide freshness; name accurately |
| Error trend | When did errors start? | P1 | Wide Time series |
| 5xx by region | What is the scope? | P2 | Place below Time series |
| 100 route details | Which endpoint? | P3 | Detail table/link |
| Raw logs | Specific errors? | P3 | Move to Explore or wide section |
| Trace ID | Which span/dependency? | P3 | Link to Tempo, do not squeeze in small tile |

### 19.3. Step 3 — Sketch Before Dragging Panels

Use a sketch:

~~~text
ROW 1: 4 P1 Stats, each w=6
ROW 2: 2 Time series, each w=12, h=9
ROW 3: 2 breakdown panels, each w=12, h=9
ROW 4: One wide Table/Log panel or a collapsible Row
~~~

You do not need to fill every square just because the grid has space. If two breakdown panels add little value, keeping one wider panel may be better.

### 19.4. Step 4 — Verify Real Data

In Explore:

- Prometheus queries return series with expected labels/service/time.
- For error ratio, request count/RPS exists for the same time.
- For Loki, log streams contain expected data and messages.
- For Tempo, real traces exist if the dashboard links to them.
- No fake “healthy” labels caused by Last not null or missing telemetry.

Real data determines **how many fields/series a panel holds**, which in turn dictates its size.

### 19.5. Step 5 — Configure Panels, Units, and Links

- Choose visualizations per question.
- Set titles, units, thresholds, and descriptions.
- Configure value mappings and No data handling.
- Configure variables/time range.
- Add data links/correlations with proper scope and permissions.
- Set size/position according to the sketch.

### 19.6. Step 6 — Test at Three Screen Sizes

- Large monitor.
- On-call laptop.
- Narrow/mobile screen if within scope of use.

Record panels with truncated text, oversized legends, hard-to-click links, excessive table scrolling, or inverted reading order. Adjust priorities rather than merely dragging panels by eye.

### 19.7. Step 7 — Measure Query Cost

In Query Inspector/system metrics when permitted:

- Check step/interval and Max data points.
- Number of returned series/points.
- Query duration.
- Query count generated by repeated panels.
- Time range and refresh interval.

Do not optimize by hiding an essential panel; consider aggregation, Top N, variable filters, and detail dashboards.

### 19.8. Step 8 — Test Failure Scenarios

- Service is Degraded.
- One datasource reports No data.
- Error ratio is high while traffic is very low.
- Multi-region with one region failing.
- Dense deployment annotations.
- `All` variable producing many series.
- Viewer-only user role.

The dashboard must preserve logical reading order and never hide critical symptoms.

## 20. Lab: Reorganizing the Checkout Dashboard

### 20.1. Prerequisites

Edit permissions on a dashboard **in a lab environment**. Grafana has a working Prometheus datasource; if checkout metrics do not exist yet, use available real series to practice layout and **explicitly note illustrative metric names**, never fabricating production results.

If Loki/Tempo lacks data, provide links or record the correlation check as not executed; never claim to have found logs/traces.

### 20.2. Step A — Choose and Classify KPIs

Choose up to **four P1 KPIs** to practice. Suggestions:

1. Service scrape/probe health (named accurately).
2. 5m Error ratio.
3. Requests/s.
4. p95 latency.

If a metric is absent, replace it with a verified metric and state its purpose.

### 20.3. Step B — Create the Stat Row

In the classic grid, place four Stats with w=6 and h tall enough to read. If your Grafana version uses another layout, pick an equivalent arrangement and inspect the result rather than trying to apply nonexistent settings.

Keep titles short and scope clear; verify text, units, and No data handling.

### 20.4. Step C — Create Two Large Time Series

- Left: 5xx ratio over time, with deploy annotations if available.
- Right: RPS and a matching context metric. If RPS and p95 have different units, consider **two separate panels** or explicitly configured axes/units; do not default to merging them onto one axis.

Example time range: Last 1h. Record actual step in Query Inspector.

### 20.5. Step D — Create the Breakdown Row

Add:

- 5xx by region or service version.
- Top errors by route with request count and error rate if available.

If those labels do not exist, use another example from lab data and explain clearly. Limit groups deliberately: Top N and ensure remaining items are not assumed “error-free”.

### 20.6. Step E — Add Investigation Paths

Create links/descriptions:

- Explore Prometheus to inspect underlying expressions.
- Explore Loki with service/time range.
- Tempo with trace ID or service/time when supported by the stack.
- Runbooks/deployment events when allowed by your organization.

Never embed tokens or secrets in URLs.

### 20.7. Step F — Compare Before and After

Run two checks:

1. Someone opens the dashboard unguided with only 20 seconds to state **whether the service has errors, how severe they are, and where to look next**.
2. An investigator takes 2–3 minutes to identify the failing region/route and jump to logs/traces.

Record time to find the right info, scroll count, points of confusion, and missing panels.

### 20.8. Step G — Check Narrow Screens and No Data

Shrink the window and re-check titles/legends/table columns and display order. Simulate No data **using a known lab source or discuss the missing-telemetry case**, never causing production data loss.

### 20.9. Acceptance Checklist Template

| Item | Evidence | Pass Criteria |
|---|---|---|
| P1 at top | Screenshot/actual layout | Health, errors, traffic visible immediately |
| Stat sizing | No clipped text/units | Numbers legible |
| Time series | Shared time range/filters | Trends and markers visible |
| Table/Bar | Clear sorting and labels | Failing groups identifiable |
| Logs/Traces | Links to real Explore | No lost context/permissions |
| No data | Test/inspection | No false green |
| Responsive | Tested across three screen sizes | Reading order and links remain usable |
| Performance | Inspector | No unreasonable query load spike |
| Provisioning (if any) | Reviewed JSON/preview | Layout preserved after deploy |
| User questions | On-call trial | Next investigation step is clear |

## 21. Case Study: A Dashboard That Slowed Incident Response

### 21.1. Scenario

A checkout dashboard had 30 panels, topped by 12 per-pod CPU charts. Error ratio sat on the fourth row, small and covered by its legend. Logs had a very tall panel in the middle. At 14:08, region A experienced high 5xx after a rollout.

The on-call engineer opened the dashboard at 14:10, spent time scrolling, and upon finding error ratio had no adjacent RPS to judge impact. The link to Loki sat at the bottom of the page and failed to pass the right region/time range.

### 21.2. Root Cause Analysis of Poor Usability

- **Order:** P2 infrastructure metrics crowded out P1 business SLIs.
- **Size:** critical error ratio was too small.
- **Spacing:** Error Time series was separated from RPS and deployment annotations.
- **Content:** many repeated CPU panels, lacking region breakdown.
- **Interaction:** log links lacked scope/time range.
- **Evidence:** data existed, but the responder could not find it along the decision flow.

### 21.3. Improved Layout

~~~text
┌────────────┬────────────┬────────────┬────────────┐
│ Health     │ 5xx ratio  │ RPS        │ p95        │
├────────────┴────────────┼────────────┴────────────┤
│ 5xx timeline + deploy   │ RPS / latency timeline  │
├─────────────────────────┼─────────────────────────┤
│ Error by region/version │ Top failing routes      │
├─────────────────────────┴─────────────────────────┤
│ Investigation: Loki / Tempo / runbook links        │
├───────────────────────────────────────────────────┤
│ Technical details — collapsed row / subdashboard  │
└───────────────────────────────────────────────────┘
~~~

This is a sketch. Adjust for series count, screen size, and capabilities of your actual Grafana version.

### 21.4. Measurable Improvements

- On-call sees 5xx and traffic immediately upon opening.
- Region A stands out in the breakdown row, cutting scoping time.
- Deployment markers sit near the error chart to aid hypothesis generation.
- Loki link opens the right service/region/time range, cutting repetitive steps.
- Pod CPU stays in a detail dashboard for when needed rather than being deleted entirely.
- If metrics drop out, freshness/Unknown stays visible in the P1 area.

**Note:** Better layout does not make telemetry more accurate or prove a deployment caused the issue. It helps the responder **see and verify the right data faster**.

## 22. Reusable Layout Patterns

### 22.1. Pattern A — Service On-Call Overview

~~~text
P1 KPIs: 4 Stats w=6
Two Time series w=12
Two breakdown panels w=12
Investigation links
~~~

Use when viewers need health and impact within seconds.

### 22.2. Pattern B — Deployment Investigation

~~~text
Service/version State timeline       w=24
5xx ratio + deployment annotations   w=24
Version A vs B (2 panels)            w=12 + w=12
Log errors / trace navigation        w=24 or Explore
~~~

Use when prioritizing rollout timing, scope, and symptoms. Do not conclude causality from coinciding timestamps alone.

### 22.3. Pattern C — Capacity Planning

~~~text
Capacity/Saturation KPIs             3 panels x w=8
CPU/memory/storage trends            2 panels x w=12
Top nodes/namespace consumption      w=24
Detailed node table                  w=24 or subdashboard
~~~

Use when the goal is resource trends rather than immediate 5xx. The target audience may differ from incident responders.

### 22.4. Pattern D — Executive Service Health

~~~text
SLO status + user impact             few large, clear KPIs
Long-term SLI trend                  w=24
Incidents/changes summary            short Table
Link to SRE investigation            one clear path
~~~

Do not display raw logs or a 500-pod table merely because the data exists.

## 23. Common Layout Mistakes Table

| Mistake | Consequence | Fix |
|---|---|---|
| All panels same size | Stats too huge, Time series/Tables too small | Size by information type and priority |
| Critical KPIs at bottom | Slow symptom detection | Move P1 to the top |
| Too many Stats in one row | Clipped titles/units | Reduce tiles or increase w |
| Time series h too low | Legend obscures curves, spikes hard to read | Increase h, reduce series count |
| 20-column Table at w=6 | Unreadable / heavy horizontal scroll | Widen, drop minor columns, or drill down |
| Raw logs at the top | Pushes SLIs down | Summarize and link to Explore |
| Trace tree squeezed into small panel | Unable to inspect spans | Open Tempo Explore/Drilldown |
| No group spacing | Viewers cannot tell goals apart | Add headings/Rows and sensible spacing |
| Too much whitespace | Scrolling needed to see P1 | Trim decorative spacing |
| Two compared panels have unlabeled scope differences | Misinterpretation | Label environment, region, time |
| Auto-scaled axes look identical | Misreading amplitude | Show scales/units clearly |
| Relying only on red/green | Hard to distinguish states | Value mappings, text, legends |
| Green Stat despite stale data | Hides lost telemetry | P1 Freshness/No data |
| Variables crowd out top area | KPIs pushed down | Trim variables, layer dashboards |
| Repeating panels across 100 regions | Very long dashboard, heavy queries | Multi-series, Table, Top N, filters |
| Widening panel slows queries | Unneeded extra points/series | Check Inspector, step, and filters |
| Assuming collapsed Rows never query backend | Wrong performance assumptions | Measure per version/plugin |
| Data link drops time range | Investigating wrong timestamp | Test links/variables |
| Provisioning overwrites layout | Manual tweaks lost | Review layout-as-code |
| Testing only on large displays | Unusable on laptop/mobile | Perform targeted responsive tests |
| Resizing drops query/config | Broken dashboard | Test and review before/after saving |
| Pretty thresholds on wrong metric | Wrong decisions | Fix SLIs/units before visual polish |

## 24. Self-Assessment Exercises

### Exercise A — Choosing Area

You have six panels: error ratio, RPS, p95 latency, raw logs, 1h 5xx Time series, and top routes table. Choose their order and relative sizes in a 24-column grid. Explain why Time series needs to be wider than a Stat and why raw logs should not occupy the entire top of the page.

### Exercise B — Computing Classic Grid Positions

You need four Stats at w=6, y=0, h=4; and two Time series at w=12, y=4, h=8.

Write `x/y/w/h` for all six panels and verify every panel satisfies **x+w ≤ 24** with no overlaps.

**Suggested Answer:** Stats x=0,6,12,18; Time series x=0 and 12. y/h as specified.

### Exercise C — Importance vs. Content Volume

A small business availability Stat is P1, while a large 100-row pod metadata Table is P3. Which panel goes on top? Which needs more area when opened in detail? Why are **importance** and **space needed for legibility** two separate decisions?

### Exercise D — Comparing Two Time Series

A prod error panel has a y-axis from 0 to 0.2%, while a staging panel has 0 to 20%; both curves occupy nearly equal visual height. Explain the risk of miscomparison and how to make scales/units/annotations clear.

### Exercise E — Performance and Size

Over the same 1h time range, one panel targets 300 points and another targets 600 points.

1. What is the rough interval R/N?
2. Why might the actual query step differ?
3. With a 15s scrape interval, can dragging a panel wider generate new 6s samples?
4. What should you measure in Query Inspector?

**Answer:** 12s and 6s from rough division; actual step undergoes rounding and Min interval/Min step; no new samples are created; measure step, series, points, and duration.

### Exercise F — Responsive

On a large monitor four P1 Stats on one row read well; on a laptop titles/units get clipped. Propose two layout changes without losing P1 visibility and state what must be verified on mobile.

### Exercise G — Logs/Traces

Someone wants to put 200 log lines and an 80-span trace tree in the top row because “it has the most detail”. Describe why that can slow down incident detection and design a better path from the 5xx Time series to Loki/Tempo.

### Exercise H — Choosing Layout by Persona

Compare two dashboards:

- An on-call SRE needing to detect incidents in 30 seconds.
- A capacity planner reviewing 90-day capacity.

Choose relative positions/areas for error ratio, saturation, long-term trends, node tables, and deployment markers for each persona.

### Exercise I — Maintaining Layout-as-Code

A provisioned dashboard has a panel with `gridPos` w=12; an on-call engineer manually edits it to w=24, and the next day it reverts to w=12. Explain the likely cause, how to fix it properly in the source config, and how to verify queries/permissions remain intact.

### Exercise J — Incident Walkthrough

Based on the 14:08 checkout case, design the first 4 rows of the dashboard: KPIs, progression, breakdown, investigation. Write one sentence explaining each row and identify the responder’s action after seeing the error ratio turn red.

### Exercise K — Accessibility Check

A State timeline uses red/yellow/green without legends or labels. Propose mappings/text, a way to indicate Unknown/No data, and a test for readers who cannot distinguish colors.

### Exercise L — Proving Layout Value

Have two testers handle the same simulated incident: one using the old layout, one using the new layout. Choose at least three empirical evaluation metrics (time to spot 5xx, scroll count, identifying the right region, opening logs/traces) and describe how to measure fairly using identical data.

## 25. Pre-Publish Dashboard Checklist

- [ ] Dashboard is designed around a **persona** and the decisions it supports.
- [ ] P1 panels cover **health, user impact, and telemetry freshness** where appropriate.
- [ ] P1 KPIs sit in the first viewport on the primary device.
- [ ] Stats cleanly show names, values, units, and No data states.
- [ ] Time series are wide/tall enough for timeline, legends, and annotations.
- [ ] Tables have room for key columns and needed rows.
- [ ] Logs/Traces have adequate space or links to Explore/Drilldown.
- [ ] No duplicate panels showing identical info without serving another question.
- [ ] The flow **overview → progression → scoping → evidence** is clear.
- [ ] Whitespace/Rows group usefully without causing needless scrolling.
- [ ] Variables/time picker do not push essential KPIs off-screen.
- [ ] Side-by-side panels have comparable scope/time range/units.
- [ ] Panel titles and descriptions clearly state metric, filters, and window.
- [ ] No data/Unknown is never rendered as Healthy green.
- [ ] Color is not the sole method conveying status.
- [ ] Axes/thresholds/units do not create comparison illusions.
- [ ] Data links to Loki/Tempo preserve service, env, and time range where possible.
- [ ] Viewer/on-call roles actually have access to target links and datasources.
- [ ] Tested on large monitors, laptops, and narrow screens per target audience.
- [ ] Query Inspector confirms step/points/query cost do not spike unreasonably.
- [ ] Repeated panels and transformations do not cause overload.
- [ ] Dashboard-as-code/provisioning preserves layout after deployment.
- [ ] Tested collapsing/expanding Rows on the current Grafana version.
- [ ] Investigation paths exist for groups hidden in Top N or detail panels.
- [ ] Tested many series, few series, No data, and simulated incidents.
- [ ] Emphasizing area does not obscure evidence of metric validity.

## 26. Key Takeaway

**Size** gives important or complex information enough room to be read; **spacing** shows whether panels belong to the same or different question groups; **position** determines which signals get noticed first. All three must stem from the **priority of operational decisions**, not geometric alignment preferences.

On an observability Grafana dashboard, place **health, 5xx, traffic, latency, and freshness** where they are immediately visible; use **adequately wide Time series** for temporal analysis; place **region/version/route breakdowns** right below overview signals; and keep **Loki/Tempo/Explore** as the path to detailed evidence. Verify the layout on real screens, keep time ranges/variables/units clear, measure query costs, and review provisioned configurations so a clean layout is also **accurate, trustworthy, and actionable**.
