# Organizing Panels by Question Groups and Investigation Order

## 1. Objective: Layout Is Part of the Investigation Workflow

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; and use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. In the **Flexible Layouts** chapter, the goal is not merely dragging and dropping panels to fit the screen, but **arranging information according to the questions an on-call engineer needs to answer, in the order decisions must be made**.

A dashboard containing CPU, RPS, p95, logs, and traces can still be hard to use if viewers have to search randomly among dozens of charts to tell whether a service is experiencing an incident. Conversely, a dashboard with fewer panels but a clear structure of **symptom → impact scope → clues → verification** often helps shorten orientation time.

After this lesson, you can:

1. Turn an investigation scenario into a **question tree**, instead of listing metrics in the order they were fetched from the datasource.
2. Group panels into layers for **detection, impact quantification, scoping, root-cause hypotheses, log/trace correlation, and recovery verification**.
3. Use **Rows, positional grouping on the dashboard, panel sizing, titles/descriptions, variables, and data links** to guide the reading flow without causing users to lose context.
4. Distinguish an **on-call overview dashboard** from a deep investigation dashboard while keeping a path to switch to **Explore**.
5. Verify the consistency of **time range, labels, units, denominators, and data freshness** when panels sit side by side.
6. Practice laying out a Grafana dashboard for a scenario with rising 5xx errors and checkout latency, verifying it on large and small screens.

> The editing UI and mechanics for grids, Rows, panel links, data links, repeating panels, or small-device presentation may differ across Grafana versions. This lesson uses general layout principles and common capabilities; confirm the exact actions on the Grafana version you are using.

## 2. Start from Questions, Not from Chart Types

Write down what the on-call engineer needs to know in order. For the `checkout` service in the `prod` environment, a reasonable question flow is:

| Order | Question | Required Signals | Decision Supported |
| --- | --- | --- | --- |
| 1 | **Is there a real anomaly?** | Error rate, latency, traffic, data freshness | Start incident response or keep monitoring? |
| 2 | **How large is the impact?** | Error count, RPS, affected routes/regions/user journeys | Priority level and notification scope |
| 3 | **When and where did it start?** | Time series by service, route, cluster, version, region | Narrow down the time window and target |
| 4 | **Which resource or dependency is involved?** | CPU, memory, queue, connection pool, dependency latency | Formulate and test hypotheses |
| 5 | **What concrete evidence exists?** | Loki logs and Tempo traces correlated with metrics | Find representative requests/spans/logs |
| 6 | **Has the system recovered?** | Error rate, latency, traffic, saturation, and freshness after intervention | Confirm restoration, avoid closing the incident prematurely |

**Note:** this is a **typical investigation order**, not a rigid procedure. If an alert comes from a specific dependency, the operator may go straight to dependency panels; if missing telemetry is detected, they need to verify observability health **before** drawing conclusions about service status.

Layout principle: **place frequent questions requiring early decisions in the most visible area; place detailed or resource-intensive questions lower down with clear links**.

## 3. Turning the Question Tree into a Layout

A reading flow typically starts **from top to bottom**, with related panels placed **close together**. In left-to-right reading interfaces, the left side is usually noticed first; however, on narrow screens panels may reflow, so do not rely solely on pixel coordinates.

```mermaid
flowchart TD
    A["1. Detection: errors, latency, RPS, freshness"]
    B["2. Impact: route, region, version, request count"]
    C["3. Scoping: when, which pod, which dependency"]
    D["4. Evidence: Loki logs and Tempo traces"]
    E["5. Verification: after deploy/rollback, do SLIs recover?"]
    A --> B
    B --> C
    C --> D
    D --> E
    B -. "Missing telemetry?" .-> F["Check datasource / scrape / ingest"]
    F --> A
```

You can divide a dashboard into areas:

- **Control/context bar:** title, scope description, time picker, and variables such as environment, cluster, service.
- **First row – Current situation:** panels summarizing error rate, p95 latency, request rate, and latest data freshness.
- **Second row – Progression over time:** Time series helping identify start time, duration, and relationships among traffic–errors–latency.
- **Third row – Scope and breakdown:** Table/Bar by route, region, instance, deploy version; including denominators and units.
- **Fourth row – Technical hypotheses:** saturation and dependencies such as queues, pools, CPU, memory, gateway errors.
- **Fifth row – Deep evidence:** suitable links or panels for viewing logs and traces; heavy queries can live in Explore or a dedicated dashboard.
- **Sixth row – Verification and notes:** pre/post-intervention metrics, runbook links, source dashboards, or escalation procedures.

You do not need six Rows for every system. For a dashboard with only six panels, grouping by **position and titles** is enough; when panel count grows, Rows can help manage page length and collapse/expand sections.

## 4. The “One Group = One Question” Principle

A good panel group has a **clear question title** and measurements supporting a shared answer. For example:

| Group | Possible Title | Should Include | Should Not Mix |
| --- | --- | --- | --- |
| **Detection** | “Is Checkout meeting its SLO?” | 5xx rate, latency, traffic, freshness | Dozens of raw log charts |
| **Impact** | “Which users/routes are affected?” | Error count, ratios by route, region, version | System-wide p95 without breakdown |
| **Scoping** | “Where did the incident start?” | Time series by pod/version, deploy annotations | Summary tables without timestamps |
| **Hypotheses** | “Is a resource/dependency bottlenecked?” | Saturation, queues, dependency metrics | Every unrelated infrastructure metric |
| **Evidence** | “Which requests show the error?” | Loki logs, trace links, exemplars if available | A ratio computed from sampled logs and called an SLI |
| **Recovery** | “Is it back to normal with sufficient data?” | SLIs, traffic, saturation, sample age | Only a green box or stale aggregate number |

Avoid generic row names like `Metrics` containing all panels and `Other` for the rest. Those names tell you **what kind of data it is**, not **what the operator should do with it**.

### 4.1. Naming Panels by Meaning, Unit, and Window

Compare:

| Vague Title | Clearer Title |
| --- | --- |
| `Errors` | `Checkout 5xx rate (%) – 5m window` |
| `Requests` | `Checkout HTTP requests/s` |
| `P95` | `Checkout p95 duration (ms)` |
| `Top 10` | `Top 10 routes by 5xx count (selected range)` |
| `Data` | `Last successful metrics sample age (s)` |
| `Logs` | `Checkout timeout logs (selected range, Loki)` |

A `rate(...[5m])` window and a dashboard time range of `Last 30 minutes` are **two different things**. Titles and descriptions must avoid misleading viewers. If a panel is a snapshot over the last 5-minute window, state it clearly; if it is a total over the selected range, do not label a count as `requests/s`.

## 5. Choosing Visualization Types by Each Group’s Task

Flexible layout does not mean using as many chart types as possible. Choose the type based on the **specific question**:

| Question | Suggested Visualization | Why? | What Must Be Checked |
| --- | --- | --- | --- |
| What is the current error rate? | **Stat** + adjacent Time series | Quick glance at a level and progression | Reducer, sample age, ratio has denominator |
| When did the error rate rise? | **Time series** | See variation over time | Time range, step, gaps, value 0 vs No data |
| Which route is most affected? | **Table** or Bar chart | Ranking with error count and requests | Sort key, Top N, ratio calculated properly |
| Is infrastructure saturated? | Time series/Stat by resource type | See thresholds and trends | CPU cores vs %, memory bytes, queue jobs |
| Which specific logs are relevant? | **Explore Logs** or Logs panel if suitable | Read content, labels, timestamps | Do not equate log lines with request count |
| Which span is slow? | **Tempo trace view** via link | View dependencies and span duration | Trace sampling, ID, time range |
| Where is the impact located? | **Table + Geomap** when real geography exists | Compare regions and locations | Centroid, denominator, time range, privacy |

A single **Stat** showing `0% errors` is not enough to prove a healthy system if there is no traffic or data left. Placing **Traffic** and **Freshness** nearby makes cross-checking natural.

### 5.1. Avoid a Layout Where “Each Panel Speaks a Different Language”

When two adjacent panels both measure latency, use the same unit (for example **ms**) if possible. When comparing error rates by route, choose a shared 0–100% scale or state the corresponding scale; do not let one panel return 0–1 and another return 0–100 while both have `%` in the title.

Use field overrides to format specific fields when needed, but **overrides do not fix formulas or denominators**. Panels sharing the label `Error rate` must have compatible numerator/denominator definitions if users are encouraged to compare them directly.

## 6. First Viewport: Prioritize Minimal Yet Sufficient Signals

Suppose the on-call team has a monitor in an operations room. An on-call engineer needs to know immediately: **“Is something going wrong and how severe is the impact?”**. A sensible design choice is the first four panels:

| Suggested Position | Panel | Goal |
| --- | --- | --- |
| Top, prominent | **5xx error rate (%)** | Detect error response ratio |
| Same group | **p95 latency (ms)** | See latency degradation level |
| Same group | **HTTP requests/s** | Check traffic and denominator |
| Same group | **Metrics sample age (s)** or telemetry indicator | Avoid mistaking missing data for a healthy system |

This does not mean all four Stats must be huge blocks with no history. A **Stat with a sparkline** or a compact row of Stats above **detailed Time series** can balance quick scanning and trend understanding, depending on Grafana version capabilities.

**Avoid a “wall of green tiles”** made of many Stats that easily gives users a false sense of safety. Some may be stale, rounded, computed from a zero denominator, or from a successful query returning no data. The detection group should include **at least one way to check freshness or observability health**.

## 7. Group Time Series to Compare Relationships, Not Just Sit Side by Side

Adjacent panels encourage viewers to correlate fluctuations. For a 5xx incident, three signals work well together:

1. **Requests/s** – did traffic spike or drop suddenly?
2. **5xx error rate (%)** – did the probability of error responses increase over time?
3. **p95 latency (ms)** – did latency rise before, at the same time as, or after the error rate?

Use the **same time range, timezone, and `environment`, `service` labels** when the goal is comparing relationships. If one panel uses a time override of `Last 24h` while the adjacent panel uses `Last 15m`, label the difference clearly and do not align their X-axes as the same timeframe.

### 7.1. Separate Volume and Rate

For example, at time A there are 1,000 requests/s and 1% errors; at time B there are 100 requests/s and 5% errors. B has a higher rate, but **absolute errors per second** are 10 and 5 respectively. The on-call engineer needs to know whether priority is on **SLO violation rate** or **volume of failed transactions**.

The layout should place **error rate near traffic**; a Table by route can include **total requests** alongside **5xx count** so viewers understand the denominator. Do not place an error-rate panel at the top of the dashboard and hide traffic at the bottom of the page.

### 7.2. Consistency Does Not Mean Sharing Every Y-Axis

RPS, %, and ms are quantities with different units; do not stack them or merge them onto a single Y-axis just to save space. You can place three Time series on the same row or split them across two rows, but **each panel must have a clear axis/unit**.

Likewise, p95 charts of two services **must not be summed** as an aggregate quantity. When a system-wide p95 is needed, it must be computed from the distribution/histogram or an appropriate source; do not average two p95 values and place them under “Global latency”.

## 8. The “Impact Scope” Group: Rankings Need Denominators

Once you know an anomaly exists, the next question is **“Who or which component is affected?”**. A Table can display:

| route | Requests (30m) | 5xx (30m) | 5xx rate (%) | Action Hint |
| --- | ---: | ---: | ---: | --- |
| `/checkout` | 20,000 | 800 | 4.0 | Check checkout journey |
| `/payment` | 5,000 | 500 | 10.0 | Prioritize when SLO/criticality is high |
| `/catalog` | 100,000 | 200 | 0.2 | High traffic but low rate |

Illustrative data, not real system state. **Sorting by error count** puts `/checkout` first; **sorting by rate** puts `/payment` first. Do not label it generically as `Worst routes` without stating the criterion.

This group should include:

- Columns for **numerator + denominator**, not just percentage.
- Time range and scope matching the **same environment/service** as the top group.
- A `route`/`region`/`version` column with a data link to a detail view.
- Flags for too few samples, lost telemetry, or zero denominator.
- **Clearly labeled Top N** limits: if the query selects Top 10 by count, clicking sort by rate on those ten rows does **not** automatically produce the Top 10 by rate across all routes.

### 8.1. Repeat Panels per Region or Use a Table?

If there are 50 regions, creating 50 separate panels easily produces an unreadable dashboard. A Table or Bar showing Top N followed by **drilldown into one region** is usually better. Repeating panels/Rows can be suitable when the number of groups is small, relatively fixed, and you genuinely need side-by-side comparison; when groups are numerous and constantly changing, prefer queries/variables and conditional lists.

## 9. The “Hypotheses” Group: Organize by Testable Causal Relationships

When errors and latency rise, resource panels help generate hypotheses:

| Hypothesis | Supporting Signals | Verification Question |
| --- | --- | --- |
| CPU or memory pressure | CPU usage vs core/quota, memory working set, restarts | Did it rise before errors or only as a consequence? |
| Queue backlog | Queue depth, enqueue/dequeue rate, age of oldest item | Is the queue growing while processing throughput drops? |
| Database connection pool exhaustion | Active/idle/pending connections, timeout/error logs | Does connection wait rise alongside request latency? |
| A deploy caused a regression | Error rate/latency grouped by version, deploy annotations | Is only the new version affected? |
| Slow external dependency | Upstream request latency, timeouts, circuit breaker | Do correlated spans/logs point to the same dependency? |
| Observability pipeline issue | Scrape targets, sample age, dropped logs, ingest lag | Does data truly represent the current state? |

Do not lay out every infrastructure metric on the first row. Group them by the system’s **most plausible causes**, using collapsible Rows for less frequently used groups. **Do not infer causality merely from two lines rising at the same time**; use logs, traces, and deployment changes to verify.

### 9.1. Place Clue Panels Near Outcome Panels

For example, place `DB pool pending` next to `checkout p95 latency` inside a “Dependency / saturation” row. If backlog rises before p95, the viewer sees a clue. If they live on two unlinked dashboards, that correlation is easily missed.

However, **proximity only aids investigation**; it does not make two measurements causally linked. Record the hypothesis and verify it with spans/timeout logs.

## 10. The “Evidence” Group: Metrics → Logs → Traces

Grafana helps move from **aggregated signals** to **specific events**, though the three telemetry types answer different questions.

```mermaid
flowchart TD
    A["Metrics dashboard: 5xx and p95 rising"]
    B["Select route/service, time range, environment"]
    C["Explore Loki: relevant logs, timestamp, trace ID"]
    D["Tempo: a trace with spans and dependencies"]
    E["Cross-check cause with metrics/deploy events"]
    A --> B
    B --> C
    C --> D
    D --> E
    B -. "Exemplar/trace link available?" .-> D
```

A concrete workflow:

1. Click the rising region of a Time series or a row like `route=/payment` if the visualization and data link support it.
2. Open **Explore Loki** with the matching time range and `service`/`environment`/`route` labels that are permitted and actually exist.
3. Read error logs, timestamps, messages, and trace ID if instrumented; **the number of log lines does not automatically equal the number of failed requests**.
4. Use the trace ID/derived field or configured link to open **Tempo**; inspect spans, durations, and slow dependencies. A trace not being found can be due to **sampling, retention, ingest lag, or filters**.
5. Return to metrics to verify the hypothesis across a **sufficiently broad set of requests**, rather than generalizing about the entire system from one log or one representative trace.

**Layout choice:** instead of embedding a heavy Logs/Trace search panel auto-refreshing alongside all overview panels, you can place **“Explore related logs” / “Open trace” links** in a table/tooltip or an “Evidence” row. This reduces noise and ensures deep queries run only when needed; actual impact depends on queries, caching, and your Grafana deployment.

## 11. Layout Operations in Grafana: Grid, Resize, Move, and Rows

In **Edit dashboard** mode (when permitted), Grafana usually lets you **move and resize panels** on a grid-based layout. Some versions have newer layout modes or different ways of managing Rows. Follow the actual capabilities available rather than assuming a fixed column count or breakpoints.

### 11.1. Grouping by Position

- Place panels answering the same question **next to each other** with consistent titles.
- Give detail-heavy panels such as Tables/Logs **enough width and height**; do not squeeze them into small blocks just to fit more panels.
- Avoid making **critical Stats too small**, which causes titles, units, or No data states to be truncated.
- Separate **overview** from **deep investigation** using row headings and spacing, not only colors.
- Check in View mode after moving panels: the order perceived by viewers can differ from how it felt while editing.

### 11.2. Grouping with Rows

When a dashboard grows long, a **Row** (if supported by the version) creates a **collapsible/expandable** panel group. For example:

```text
[ Current Situation ]
  5xx rate  |  p95  |  RPS  |  sample age

[ Progression Over Time ]
  RPS timeline  |  Error-rate timeline
  p95 timeline  |  Queue / dependency timeline

[ Impact Scope ]
  Top routes by 5xx count  |  Errors by region/version

[ Technical Clues ]  (collapsible)
  DB pool  |  Queue depth  |  CPU/restarts

[ Evidence and Drilldown ]  (collapsible)
  Data links to Loki/Tempo | Runbook links
```

Rows help **reduce visible length**, but do not automatically fix information quality: a Row containing 30 panels named `Other` is still hard to investigate.

### 11.3. When Should a Row Be Collapsed?

- **Groups not needed continuously**, such as memory details, node internals, or advanced logging, can be collapsed.
- **Detection groups** and critical SLIs should generally stay visible immediately upon opening the dashboard.
- Some versions/settings may affect how queries in collapsed rows execute; **do not assume** collapsing a Row always saves all query cost. Measure actual request/query behavior when optimization is needed.
- If users only view on small screens, **splitting dashboards** may be better than making them open multiple Rows sequentially.

## 12. Overview Dashboard vs. Deep-Dive Dashboard: Do Not Cram Everything onto One Page

When one dashboard has to serve both on-call triage and deep investigation, it often becomes heavy and cluttered. Consider two tiers:

| Tier | Target Audience | Main Content | Navigation |
| --- | --- | --- | --- |
| **Service Overview** | On-call engineers, SREs, operations teams | Error rate, latency, RPS, data freshness, top affected routes | Links to per-service/region dashboards and Explore |
| **Investigation Detail** | Incident responders | Dependencies, pod/version, logs, traces, detailed queries | Return to overview with same time range/variables |

Both dashboards should **share metric definitions and scope labels**. If the overview computes 5xx across all status codes while the detail view computes 5xx only for `/payment`, state the filter explicitly; do not use the same panel title `Error rate` that leads readers to think the numbers are directly comparable.

### 12.1. Signs You Should Split the Dashboard

- Viewers must scroll past dozens of panels before finding the area they need.
- A single refresh triggers multiple heavy log/trace search queries that do not serve overview questions.
- Two completely different audiences use it: leadership needs service status while on-call engineers need detailed infrastructure investigation.
- Load and render times increase, and many panels return truncated/limited results.
- Variables require conflicting scopes across groups.

**Splitting dashboards does not mean breaking context**: place clear links, pass time range and matching variables using mechanisms supported by your version, and preserve access permissions.

## 13. Variables and Links: Layout Must Preserve Context

A dashboard may have variables such as `environment`, `cluster`, `service`, `region`, `route`. They help users narrow from broad questions to specific ones without editing many queries manually.

### 13.1. Choose Variables with Clear Dependency Order

An order that is usually intuitive:

```text
Environment → Cluster → Service → Region/Route
```

Not every system has a `cluster → service` relationship, so follow the **actual deployment model**. If `service` depends on `environment`, the service list should come from the selected environment. If changing environment leaves a panel using a hardcoded selector `environment="prod"`, the UI may display one scope while the query returns another.

**Dashboard variables do not automatically filter every panel.** Each query, transformation, or link must reference variables properly when needed. For PromQL multi-select, matchers like `=~"$service"` may fit depending on how Grafana interpolates variables; verify the actual query via Inspect/Explore to avoid selecting too broadly or too narrowly.

### 13.2. Transitioning Viewers from Overview to Detail

You can use:

- **Dashboard links:** navigate to related dashboards.
- **Panel links:** provide paths from a panel to documentation or dashboards.
- **Data links:** attach links to a field or datapoint as supported by the visualization.
- **Explore links/drilldowns:** pass filters, time range, and related IDs to investigate logs/traces, if configured.

Not every panel type allows clicking every datapoint or carries variables over automatically. **Test each link in practice**, checking time range, timezone, `service`, `environment`, and target permissions. Do not embed tokens, personal data, or sensitive raw logs into URLs just for convenience.

## 14. Illustrative Metrics Query Patterns for an Investigation Layout

Suppose Prometheus has counter `http_requests_total` with labels `service`, `environment`, `status` and histogram `http_request_duration_seconds_bucket` with matching labels. These metric names are **hypothetical** and must be replaced by actual instrumentation.

### 14.1. Checkout Requests/s

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Place in the **Detection** group, next to error rate and latency. This query yields **requests per second**, not the total request count over the entire time range.

### 14.2. Checkout 5xx Rate (%)

```promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Numerator and denominator share the same service, environment, and window. This gives **% (0–100)** when data is complete and the denominator is positive. If the exporter **does not emit a 5xx series** when there are no errors, the numerator may be empty, causing the ratio query to return no result rather than automatically becoming 0%. With no traffic, `0/0` is undefined. **Do not turn every No data into green.**

### 14.3. Checkout p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
```

This is an example for a **classic histogram** with `le` buckets. The result is in **seconds** if the bucket metric measures seconds; format/convert it to ms properly when presenting. Do not average per-instance p95s to create “checkout p95”. Depending on histogram type and actual metrics, the formula may differ; check the datasource before using.

### 14.4. Error Count by Route

```promql
topk(
  10,
  sum by (route) (
    increase(
      http_requests_total{
        service="checkout",
        environment="prod",
        status=~"5.."
      }[30m]
    )
  )
)
```

Use **Instant** query type for a Top 10 snapshot by **estimated 5xx count over 30 minutes**, and display it in the **Impact Scope** group. `increase()` can produce non-integer numbers due to extrapolation. The table should add **response denominator** over the same scope if using ratios; re-sorting a Top 10 by count does not automatically yield the global Top 10 by error rate.

### 14.5. Drilling Down from Metrics to Logs/Traces

LogQL example when Loki has label `service_name`:

```logql
{service_name="checkout"} |= "timeout"
```

This filters **log lines**, not failed request rates. To search traces in Tempo if TraceQL and instrumentation support it:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Trace queries find evidence of specific slow requests; they are not full request counts in a sampled system. Keep the “Evidence” group where it has **clear links** to the time range and route identified by metrics panels.

## 15. Using Annotations and Descriptions to Keep Investigation Anchors

When an incident starts after a deploy, viewers need to see **change points** on the time axis. If **annotations** are configured in your system, deploy/rollback markers or infrastructure events can appear on appropriate Time series.

Note:

- Annotations help **correlate timing**; they do not prove a deploy caused the errors.
- Event names should be clear; keep timestamps and timezones consistent.
- Do not insert sensitive information into public annotations.
- If the datasource/version lacks desired annotations, use a dashboard note, links to a changelog, or a small events Table.
- When comparing before/after deploy, check **traffic, errors, latency, and data freshness**; an error curve dropping to 0 while metrics lose scrape is not recovery.

A **Text** panel or dashboard description can hold **SLI definitions, data limitations, and runbook links**. Do not turn the dashboard into a long documentation page blocking all signals; include only enough context for interpretation and links to full docs.

## 16. Flexible Layouts on Large, Small, and On-Call Screens

Do not assume every user opens dashboards on a 4K monitor. On-call engineers may use laptops, split windows, or mobile devices, while an operations TV needs distance readability.

### 16.1. Test Multiple Screen Sizes

- **Text, units, and states are readable** on narrow screens; panel titles are not truncated to the point of losing meaning.
- Important Time series have enough width to observe trends instead of collapsing into very narrow lines.
- Tables have enough width for `service`, `errors`, `requests`, `rate` columns; otherwise use a dedicated detail table instead of cramming columns.
- Information groups retain proper **reading order** when panels reflow on small viewports.
- Tooltips, legends, and links remain interactive; do not require pinpoint mouse hovering to read essential information.
- Red/green colors should be paired with labels/numbers and context, never serving as the sole signal.

Grafana may adjust layout automatically by screen size or version; **verify directly** instead of trusting only how it looks on the author’s monitor.

### 16.2. Consistency of Height and Whitespace

One row with three small Stats, one row with two large Time series, and a wide Table area usually make more sense than making every panel **the same size**. Size reflects **complexity and importance**, not team status.

Whitespace has a purpose: preventing users from misreading panels belonging to two different groups. On long dashboards, clear Row titles are more useful than dozens of meaningless divider lines.

### 16.3. Load and Refresh Across Many Panels

“Flexible” does not mean every panel should auto-refresh continuously. When a dashboard contains many Prometheus, Loki, and Tempo panels:

- Prioritize lightweight queries needed for continuous monitoring in the overview area.
- Put heavy log/trace queries lower down or in on-demand Explore.
- Measure query duration, queries per refresh, concurrent users, and data freshness.
- Choose a refresh interval **commensurate with scrape/ingestion lag**, not simply the shortest possible.
- Do not assume collapsing a Row stops all queries in every version; observe actual behavior.

## 17. Managing the “Semantic Layer”: Colors, Order, and Limits Must Align

A layout can accidentally communicate the wrong message even when every query returns accurate results:

| Misleading Design | Consequence | Fix |
| --- | --- | --- |
| 5% error rate next to Traffic 5 req/s without denominator | Users misjudge impact magnitude | Show count/denominator and sufficient-sample conditions |
| One panel `p95=0.8` with no unit next to `p95=800 ms` | Two numbers may be the same value but misread | Standardize ms/s and annotate |
| RPS and % sharing one Y-axis to “save space” | Height comparison loses meaning | Separate panels/axes with proper labels |
| “Current Situation” row using 15-minute-old values | Service assumed healthy | Check freshness, sample age, No data |
| Overview Logs panel returning 1,000 lines matching `error` | Readers mistake it for 1,000 failed requests | Label as “log lines”, use separate SLI |
| Backend-limited Top 10 table sorted by another column | Assumed global ranking changed | State Top N criterion and update query when needed |
| Areas using different time overrides without notice | Misaligned time comparisons | Unify ranges or label differences clearly |
| A field override colors `null` green as 0 | Hides lost telemetry | Distinguish No data from 0 |
| Relying only on red/green color | Viewers struggle to tell severity from data quality | Attach numbers, thresholds, status, and descriptions |

**Visual order creates psychological priority.** Placing an oversized panel at the top of a dashboard can make users assume it is the sole deciding metric. Place **mutually verifying signals** together in the first viewport.

## 18. Dashboard Editing Workflow in Grafana

Perform this on a **practice copy or a dashboard you are authorized to edit**.

### Step 1 — Write the Question Map

Before opening the Panel editor, write at most 5–6 operational questions for the service: is there an incident, who is impacted, when did it start, what are the clues, what is the evidence, and has it recovered. Choose the primary audience: **on-call responder** or **deep investigator**.

### Step 2 — Verify Queries in Explore

Run source queries against the appropriate datasources, checking time range, variables, labels, units, No data, and data freshness. Do not drag panels into “pretty” positions before knowing what the query measures. If using Prometheus/Loki/Tempo, verify each datasource returns results matching metrics/logs/traces semantics.

### Step 3 — Create Groups on the Dashboard

In the dashboard editor, add or arrange panels:

- **Situation:** 5xx rate, p95, RPS, sample age.
- **Progression:** error rate, latency, traffic over time.
- **Impact:** Top routes or regions with count, rate, and denominator.
- **Clues:** queue, DB pool, CPU/restarts, deploy/version.
- **Evidence:** links to Logs/Traces and runbooks, optionally collapsed.

Create Rows only if they help management, not to inflate element count in the editor.

### Step 4 — Choose Sizes and Order

Increase width for Time series needing many datapoints and multi-column Tables; keep Stats compact and legible. Place panels sharing `service`/`environment` labels close together. Ensure order still makes sense on small screens.

### Step 5 — Unify Context and Semantics

Configure shared variables and time picker, checking panel time overrides if present. Set units, legends, descriptions, thresholds, and value mappings; distinguish **0**, **No data**, and **NaN**. Name panels by measurement, unit, and window.

### Step 6 — Add Drilldown Paths

Create dashboard/panel/data links according to permissions and version features. A row `route=/payment` should open the right route, environment, and time range. If linking to Loki/Tempo, verify labels and trace IDs exist. Do not assume links preserve all variables automatically.

### Step 7 — Test Real Interaction

Read the dashboard **top to bottom like someone starting an on-call shift**: for each group, write one answer a user could give. If you have to scroll past too many unnecessary panels, merge/split them or move them down to deep investigation.

### Step 8 — Check Load and Multiple Devices

Open at different screen widths and read column names/units. Monitor query duration, response size, and refresh frequency. If log/trace panels are heavy, consider turning them into links/Explore instead of continuous queries.

### Step 9 — Save and Verify After Reload

Use **Save dashboard** if permitted and the dashboard is not managed by another source. For **provisioning/Git** dashboards, update the managed source per process or use a practice copy. After reload, verify panel positions, Row states, variables, data links, time ranges, and units remain accurate.

## 19. Case Study: From 28 Scattered Panels to an Investigation Workflow

An SRE team had a checkout dashboard with 28 panels: 6 CPU/memory, 4 network, 5 HTTP, 6 database, 5 logs, and 2 trace searches. Panels had been added over time without grouping; on-call engineers had to scroll searching when 5xx spiked after a deploy.

In a hypothetical incident, at **14:10**:

- 5xx error rate rose from **0.2% to 6%**.
- Traffic stayed around **300 requests/s**.
- p95 latency rose from **180 ms to 900 ms**.
- DB pool pending connections spiked starting at **14:08**.
- Logs showed timeouts from a dependency, and some sampled traces showed requests waiting for database connections.

**Old layout:** CPU occupied nearly the entire first screen, while error rate was at the bottom. Logs refreshed continuously with many old timeout lines creating noise; viewers could not immediately see traffic remained steady, making it hard to judge if errors were real.

The team redesigned it:

| New Group | Content | Investigation Benefit |
| --- | --- | --- |
| **1. Current Symptoms** | 5xx rate, p95, RPS, sample age | Spot the incident and confirm telemetry is fresh |
| **2. Timing and Scope** | Time series of the three SLIs, Top routes by errors | Pinpoint start around 14:10 and affected routes |
| **3. DB/Dependency Hypotheses** | Pending connections, pool usage, dependency latency | Spot clues appearing before symptoms |
| **4. Evidence** | Links to Loki logs in 14:08–14:15, Tempo traces with trace ID | Verify timeouts/spans instead of guessing |
| **5. Post-Remediation** | Error rate, p95, RPS, pool pending, and freshness | Verify not just green tiles but load and measurement source |

After confirming the DB-layer cause and performing intervention **per operational procedure**, the team monitored 5xx, p95, and pool returning to expected levels while checking RPS remained comparable to pre-incident traffic. The lesson does not prescribe guessing or automatically applying an action like rollback without evidence.

**Conclusion:** arranging panels along a **question flow** highlights decisive signals, reduces random searching, and enables quick jumps to logs/traces. Changing layout alone does not prove how much incident resolution time will drop; evaluating impact requires measuring real on-call team interactions.

## 20. Common Mistakes and Fixes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Ordering by panel creation order, not questions | Viewers take too long to find info | Write the question tree before laying out panels |
| Putting 20 Stats at the top of the dashboard | Lacks trends and correlation | Keep minimal KPIs, add appropriate Time series |
| Using Rows just to hide clutter | Groups remain meaningless | Name rows by task and trim panels |
| Hiding RPS/freshness at the bottom of the page | 0% error rate may be misread as healthy despite lost data | Put traffic and freshness near error rate |
| Grouping log lines with HTTP requests without units | Comparing different quantities | Label names, units, and sources clearly |
| Mixing ms and seconds p95 units across panels | Misinterpreting latency | Standardize queries/formatting |
| A Top 10 panel without stating sort order | Viewers misjudge impact level | Use full titles and show count + denominator |
| Not passing variables/time range on drilldown | Target screen opens in wrong context | Test links with a concrete event |
| Embedding heavy trace searches in top group | Slow and cluttered dashboard | Use links/Explore or a deep-dive dashboard |
| Repeating panels for hundreds of services | Very long dashboard, higher load | Table/variables and drilldown |
| Testing layout only on large monitors | Laptop users lose reading order | Test narrow viewports, long tables, and tooltips |
| Coloring thresholds without a No data policy | Hides lost telemetry | Verify queries and data quality state |
| Treating deploy annotations as causal proof | Rushed conclusions | Cross-check dependencies, logs, traces |
| Directly editing provisioned dashboards | Changes overwritten or governance broken | Update authorized source or use a copy |

## 21. Hands-On Exercise: Build a Checkout Investigation Dashboard

Practice this on a dashboard where you have edit permission or on a copy. If the example metrics do not exist, substitute meaningful metrics from your environment; **do not fabricate existing series**.

### Task A — Design Blueprint

Write **5 questions** in the order an on-call engineer would use them. Specify the **target user** and which signals must be visible in the first 10 seconds. Group 10–14 panels into **Situation, Progression, Impact, Hypotheses, Evidence**, or an equivalent structure.

### Task B — Data and Units

Create at least three core metrics: `requests/s`, `5xx rate (%)`, `p95 latency (ms)`; plus a **sample age** indicator if the source supports it. For the Top routes Table, display **5xx count and total requests** over the same window. Write one sentence explaining why **a 5% error rate on 10 requests** differs from **5% on 100,000 requests** in absolute impact.

### Task C — Layout and Interaction

In the editor, place panels in your drafted order; use Rows when helpful. Add variables like `environment` and `service`; verify queries actually use variables properly. Create at least one data link or dashboard link from a route/service to deep investigation, preserving time range.

### Task D — Three-Signal Drilldown

Pick an interval with rising errors in your practice data:

1. Check Time series to see **when**.
2. Check Table to see **which route/region**.
3. Open Explore Loki to view **matching logs**.
4. Open Tempo to inspect a **specific trace** if it exists and you have permission.
5. Note at least one limitation of logs/traces (e.g., sampling or ingest lag) before concluding.

### Task E — Layout Verification

Hand the dashboard to someone who did not design it and ask them to answer:

- Is there an incident in the selected time range?
- Does the service still have traffic and fresh telemetry?
- Which route has the most 5xx errors and what is the denominator?
- Which panel helps test a database pool hypothesis?
- Where to click to view related logs/traces?
- After remediation, which metrics confirm recovery?

If that person takes too long to search or misreads units/scope, fix **order, titles, or links** before adding more panels.

## 22. Pre-Sharing Dashboard Checklist

- [ ] I know **who the primary user is** and the **first question** they need answered.
- [ ] Panels are grouped by **detection → impact → hypotheses → evidence → recovery**, or a justified flow.
- [ ] Metrics needed for early decisions sit in the **first viewport**, not obscured by less relevant panels.
- [ ] Panels have clear **names, units, time ranges/windows, and metric definitions**.
- [ ] Error rate sits near **traffic, count, and/or data freshness** to avoid misreading No data as healthy.
- [ ] Top N Tables state **sort key, scope, and denominator**, never treating log line counts as failed requests.
- [ ] Technical clue groups support **specific hypotheses**; they do not imply causality merely because two lines rise together.
- [ ] Variables **actually filter queries correctly** and follow an intuitive order.
- [ ] Links to other dashboards, Explore, Loki, and Tempo **preserve context** and work within permissions.
- [ ] The dashboard can detect **No data, stale samples, and query errors** instead of relying solely on red/green colors.
- [ ] Any collapsed Row has a clear reason; continuously needed SLIs are never hidden.
- [ ] Tested **narrow screens, long tables, legends, tooltips, and panel reflow**.
- [ ] Balanced **query load, refresh rate, and actual freshness** of Prometheus/Loki/Tempo.
- [ ] Saved/reloaded or updated the **provisioning source** via proper workflow.
- [ ] Another person can **go from symptom to evidence** without guessing which panel to open.

**Question 1:** Why should `requests/s` and `sample age` sit next to `5xx error rate` instead of dedicating the top of the dashboard to multiple CPU panels?

**Question 2:** A Row named `Logs` has 12 panels, each auto-refreshing every 5s. How would you change this group if the main dashboard serves on-call triage?

**Question 3:** The overview dashboard shows error rate rising at 14:10. A data link to Loki opens `Last 24 hours` and drops the `service` variable. Explain how to redesign the link and verify context.

**Question 4:** A Top routes table shows only error rate without request count; route A has 50% errors from two responses, while route B has 10% from 10,000 responses. Which columns should be added, and what operational questions might lead to different priority orders?

**Question 5:** A dashboard is legible on a large monitor, but on a laptop the Time series panels become very narrow. List three layout changes and how to verify they do not lose critical information.

**Key Takeaway:** **a good Grafana dashboard is not a collection of every panel you can build**. It is an **intentional path from question to evidence**, where information grouping, position, size, naming, and links help operators confirm issues, narrow scope, investigate, and verify recovery on solid evidence.
