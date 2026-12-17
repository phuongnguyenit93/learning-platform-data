# Creating Visual Hierarchy Based on Information Importance

## 1. The Problem: A Dashboard with Many Charts That Leads to No Decision

An operations team has a Grafana dashboard for the `checkout` service containing CPU, memory, request count, latency, HTTP errors, database connections, queues, logs, and traces. Every panel is the same size, equally bright in color, and arranged in the order the query authors happened to add them. When HTTP 504s occur, the on-call engineer has to scroll past rows of charts just to spot the error ratio and still does not know where to look next.

The dashboard does not lack data; it lacks **visual hierarchy**: the deliberate use of position, size, contrast, grouping, labels, and whitespace so viewers recognize **what matters most first**, followed by causes and supporting evidence.

This lesson belongs to the **Interface Design** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Learners combine **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Rank information by **impact, urgency, and actionability**.
2. Turn operational/SLO objectives into a prioritized, tiered dashboard structure.
3. Use position, size, contrast, whitespace, and panel grouping to guide the eye.
4. Choose Stat, Time series, Table, Logs, State timeline, and other visualizations suited to the question.
5. Design consistent colors/thresholds/value mappings without relying solely on color.
6. Configure panel titles, descriptions, units, time ranges, and filters so readers do not misinterpret metrics.
7. Use **Custom** or **Auto grid** layouts, rows/tabs, and variables according to the deployed Grafana version.
8. Design drilldown paths from prominent indicators to Prometheus, Loki, Tempo, and runbooks.
9. Preserve visual hierarchy during No data, on narrow screens, and with multiple selected variables.
10. Evaluate dashboards via task-based testing and readability/accessibility checks.

> **Main Idea:** Good visual hierarchy does not mean “use more colors” or “make every KPI a huge number”. It highlights **the question the on-call engineer needs to answer**, while preserving enough evidence to verify and act.

## 2. How Visual Hierarchy Differs from Accidental Prominence

**Visual hierarchy** is the order in which users are expected to notice, understand, and interact with elements. It is a task-grounded design choice, not an arbitrary preference of the dashboard author.

A layout can draw the eye because a panel is huge, bright red, bold-labeled, or placed at the top of the page. Yet **prominence does not automatically mean importance**. For example, 80% CPU may be normal for a batch worker, whereas a 2% payment failure rate directly impacts customers.

Distinguish:

| Concept | Question | Example |
|---|---|---|
| Business/operational importance | What affects users or goals? | Low checkout success rate |
| Urgency | Does it require immediate action? | Sustained high error budget burn |
| Actionability | What can the on-call engineer do next? | Drill down to service, logs, trace |
| Visual prominence | What does the eye see first? | Large KPI on the top row |
| Reliability | Does the metric have sufficient context and validity? | Time window, denominator, No data |

Hierarchy is effective when **prominence** is reserved for information that is **important, urgent, actionable, and trustworthy**.

## 3. Start from Viewers and Tasks, Not from Panel Types

The same system may require multiple dashboards:

| Viewer | First Question | Priority Information |
|---|---|---|
| On-call/SRE | Are users currently impacted? | SLI, errors, latency, traffic, alert status |
| Service owner | Which feature is degrading? | Success rate by route, dependency failures |
| Incident investigator | When did it start, and why? | Trend, deploy markers, logs, traces |
| Capacity planner | When will resources run out? | Utilization over time, growth, saturation |
| Engineering leadership | What is the weekly/monthly status/SLO? | SLO attainment, budget consumed, trends |

Do not force a single first screen to serve everyone. If a single dashboard must be shared, the top tier should answer the most important shared question; lower tiers or tabs/rows serve deeper analysis.

### 3.1. Write Questions Before Placing Panels

Example for a payment service:

1. Are availability/latency targets currently being breached?
2. How many requests and users are affected?
3. When did it begin? Does it coincide with a deploy or infrastructure change?
4. Which endpoint/service is hit hardest?
5. Which logs and traces help verify the hypothesis?
6. Which dashboard/runbook should the on-call engineer open next?

Six questions yield a reasoned layout. A raw list of metrics does not produce this order on its own.

### 3.2. Choose Time Windows by Task

A 5-minute error ratio Stat and a 30-day SLA chart both contain percentages yet serve two different decisions. Placed side by side without stated windows, users can misinterpret them.

Separate **“ongoing now”** from **“long-term evaluation”**; use titles/descriptions to specify the window or reducer explicitly.

## 4. Divide Information into Four Priority Tiers

A practical model for incident-investigation dashboards:

| Tier | Role | Question | Suggested Visualization |
|---|---|---|---|
| **Tier 1 – Status** | Immediate detection and decision | Is there an incident/impact? | Stat or status, a few key indicators |
| **Tier 2 – Trend and Scope** | Narrow investigation direction | How is it changing, and where? | Time series, top-N, by route/service |
| **Tier 3 – Probable Causes** | Match hypotheses | Which dependency/deploy/resource is involved? | Dependency panels, deploy annotations, saturation |
| **Tier 4 – Evidence** | Verify and remediate | Which exact log/trace? | Logs, detailed table, Explore/data links, runbooks |

This is a **recommended design framework**, not a mandatory Grafana template. Tiers can span one dashboard, split across rows/tabs, or span multiple linked dashboards.

### 4.1. Do Not Confuse “Lower Tier” with “Less Important”

Logs and traces often provide the decisive evidence for an incident's cause. They sit in a deeper access tier because of their high information density and focused reading requirements, not because they are less valuable than metrics.

### 4.2. Exceptions

On a dashboard dedicated to investigating the logging pipeline, a **log ingestion errors** panel can belong in Tier 1. On a financial dashboard, transaction success/failure can matter far more than CPU. Always derive hierarchy from **user tasks**, rather than copying mechanically.

## 5. Rank Information Explainably

Before dragging panels onto a canvas, build a priority table. You can score three axes from 0 to 2 each:

- **Impact:** 0 = unlikely to affect users, 1 = indirect, 2 = direct SLO/business impact.
- **Urgency:** 0 = periodic review, 1 = needs attention, 2 = immediate response required.
- **Actionability:** 0 = no next step, 1 = investigable, 2 = clear runbook/drilldown.

The total score is a **discussion tool**, not an industry-standard formula. Adjust for your system and on-call feedback.

| Information | Impact | Urgency | Actionability | Illustrative Score | Tier |
| --- | ---: | ---: | ---: | ---: | --- |
| Checkout 5xx ratio (5m) | 2 | 2 | 2 | 6 | 1 |
| Checkout p95 latency (5m) | 2 | 2 | 2 | 6 | 1 |
| Request throughput | 2 | 1 | 2 | 5 | 1–2 |
| DB connection saturation | 1 | 2 | 2 | 5 | 2–3 |
| CPU of all pods | 1 | 1 | 1 | 3 | 3 |
| Debug log line count | 0 | 0 | 1 | 1 | 4 |

When two panels tie in score, prioritize the metric **least likely to mislead** and the decision needed first. Never use scores to bypass safety or compliance alerts.

## 6. Principle 1: Position and Reading Order

In many dashboards read left-to-right, top-to-bottom, the top of the page is seen first. However, this is a tendency, not a universal law across every person, display, or language.

Suggested layout:

1. **Header:** service name, environment, time range, filters.
2. **High-priority row:** health/SLO/error/latency/traffic.
3. **Next row:** time series for those same signals, showing trend.
4. **Diagnostic row:** routes, dependencies, saturation, deployments.
5. **Deep section:** logs, trace lookup, tables, and links.

### 6.1. “Above the Fold” Is a Goal, Not a Fixed Pixel Height

Critical KPIs should be visible on standard operational screens without heavy scrolling; however, actual height depends on viewport, zoom, navigation bars, browsers, and devices.

Test on **actual on-call screens**, not just the author's monitor.

### 6.2. Prioritize Cross-Dashboard Consistency

If API, worker, and database dashboards all place “Service Health” at the top, on-call engineers develop a scanning habit. Consistency lowers re-learning cost, though it is never an excuse to put irrelevant KPIs at the top.

## 7. Principle 2: Size Reflects Decision Value

Size is a strong visual signal: large panels hold more room for data/labels and naturally attract attention.

Guidelines:

- Impact-level Stats can stand out on the top row.
- Important Time series need sufficient **horizontal width** to show variation over time.
- Tables/Logs need sufficient **height** to scan multiple records and interact.
- Do not enlarge a Gauge simply because it looks nice if it does not aid decisions.
- Do not let one panel occupy half the screen when it shows a stable, rarely changing number.

### 7.1. Size Is Not Proportional to Numeric Magnitude

“CPU 82%” does not need a panel twice as big as “Error rate 3%”. Design for decision value, not numeric size.

### 7.2. Large Panels Have an Opportunity Cost

Expanding one panel pushes other panels downward. Each time you enlarge an area, ask: “Will the on-call engineer decide significantly faster?”

## 8. Principle 3: Contrast and Semantic Color

Color draws attention quickly, yet easily causes false alarms or obscures detail. Use color to **encode a defined state**, not to decorate every panel.

A consistent convention you can apply:

| State | Suggested Representation | Notes |
| --- | --- | --- |
| Normal | Neutral background, legible text; low-saturation tint | Not every KPI needs bright green |
| Needs attention | Yellow/amber + “Needs check” label | Boundaries must match real goals |
| Threshold breached | Red + number/threshold/note | Red does not replace an alert policy |
| Insufficient data | Gray or “No data/Unknown” indicator | Must not imply normal |
| Under maintenance | Clear annotation/label | Avoid confusion with new incidents |

### 8.1. Align Thresholds with Metric Meaning

Grafana supports Thresholds to change colors of values, text, backgrounds, lines, or regions on compatible visualizations. **Threshold values must derive from SLO/capacity/business definitions**.

Illustrative example for a 5-minute error ratio returned on a 0–1 scale:

- `< 0.005`: under 0.5%.
- `0.005–0.02`: review zone.
- `>= 0.02`: 2% or above, high priority in this *lab example*.

These numbers are **not universal standards** and do not replace alerting. Specifically, on a panel using “Percent (0.0–1.0)”, a raw value of 0.02 represents 2%, not 0.02%.

### 8.2. Good/Bad Direction of a Metric

Ascending thresholds fit errors/latency/queue depth; however, falling success rate is bad. When configuring thresholds, check reverse logic:

- Error rate: **high is bad**.
- Availability/success rate: **low is bad**.
- CPU: needs workload/capacity context.
- Throughput: low may mean low traffic, not necessarily an error.

Do not apply a blanket “higher means redder” rule to every field.

### 8.3. Series Colors Should Be Stable

In a multi-service Time series, Grafana offers color schemes such as `Classic palette` and `Classic palette (by series name)`; order-based colors can shift when query/series order changes. When color carries long-term comparison meaning, consider scheme by series name or field overrides to keep colors stable.

### 8.4. Never Rely Only on Color

Alongside color, always provide **text, status labels, threshold lines, or values**. Someone who cannot distinguish red/green must still read “Error rate 3.5% > threshold 2%”.

## 9. Principle 4: Typography, Labels, and Semantic Priority

Textual hierarchy does not mean arbitrarily increasing font sizes everywhere. In Grafana, most control comes through **Title, Description, Display name, Unit, Decimals, legend, value mappings**, and visualization choice.

### 9.1. Title Answers “What Is This?”

Avoid:

- `Panel 12`.
- `checkout` (metric unknown).
- `HTTP` (too broad).
- `P95` (missing service/window/unit).

Prefer:

- `Checkout · 5xx ratio (5m)`.
- `Checkout · p95 latency (5m)`.
- `Payment · DB connection errors`.
- `Checkout · request rate`.

Titles must be short for fast scanning. Do not cram PromQL queries or all filters into the title; move longer explanations to Description.

### 9.2. Description Answers “How Is It Calculated and When to Worry?”

Example:

> HTTP 5xx / total requests over a 5-minute rate window. Displayed on a 0–100% scale. Illustrative warning threshold: 2%. Do not draw conclusions from this panel when request volume is too low.

In Grafana, **Panel options** includes Title and Description; current versions offer an option to display Description as a subtitle in certain contexts. Use this to expose essential context without hovering when on-call engineers must see it immediately.

### 9.3. Units and Decimals Are Part of Hierarchy

A Stat showing `1200` is not equal to a Stat showing `1.2 s` or `1,200 req/s`. Configure properly:

| Data | Suggested Unit | Common Mistake |
| --- | --- | --- |
| Error ratio 0–1 scale | Percent (0.0–1.0) | Showing 0.035 instead of 3.5% |
| Latency in seconds | Seconds | Showing 1.8 without knowing the unit |
| Request rate | req/s or requests/s per supported unit | Confusing count with rate |
| Queue depth | Count | Using bad colors when queue grows under normal traffic |
| Memory bytes | Bytes (consistent IEC/SI) | Confusing MB and MiB |
| SLO availability | Percent matching input scale | Comparing 99.9 against 0.999 |

Round only to the precision needed for decisions; avoid excessive decimal places that imply false precision.

## 10. Principle 5: Whitespace and Content Grouping

Whitespace helps viewers recognize functional groups. Packing panels tightly together forces every panel to compete for attention.

One group should answer **one big question**:

- **Service health:** success/error/latency/traffic.
- **Impact and scope:** routes, regions, tenants, or services.
- **Dependencies:** database, cache, external API.
- **Changes:** deploys/feature flags/annotations.
- **Evidence:** logs/traces/incident links.

### 10.1. Rows and Tabs

Grafana supports grouping panels using **rows** or **tabs** depending on the deployed version. Rows work well for top-to-bottom reading flows; tabs separate perspectives without making a single page excessively long.

Recommendations:

- Rows: organize sections along the investigation path “Status → Trend → Diagnosis”.
- Tabs: divide areas such as “Overview / Dependencies / Logs & traces” or by service group.
- Limit deep nesting if users can lose track of where they are.
- Use clear, consistent group headings.

### 10.2. Collapsed Rows Must Not Hide the Only Incident Signal

If the only panel showing a service outage sits inside a collapsed row, the overview dashboard becomes deceptive. Key signals must surface in the top tier, while details can live in expandable sections.

## 11. Principle 6: Proximity and Deliberate Sequencing

Adjacent panels are easily interpreted as describing the same phenomenon, even if unintended by the author.

Good side-by-side pairings:

- Error rate and request rate: distinguish an error spike caused by traffic from a true error ratio spike.
- Latency p95 and throughput: relate load to latency.
- 5xx trend and deployment annotations: pinpoint change timing.
- DB saturation and API latency: form dependency hypotheses.
- Error log samples and trace links: reinforce evidence.

Do not place metrics side by side in a way that implies causation without basis. Two lines rising together only show **temporal correlation**, not that one caused the other.

## 12. Suggested Layout Diagram for Service Overview

Illustrating information layout in priority order:

```text
┌──────────────────────────────────────────────────────────┐
│ Checkout / prod    Time range    Region    Service filter│
├────────────┬─────────────┬─────────────┬────────────────┤
│ 5xx rate   │ p95 latency │ Traffic     │ SLO / burn     │  TIER 1
│ 3.5%  !    │ 1.8 s   !   │ 40 req/s    │ Needs check    │
├──────────────────────────┬───────────────────────────────┤
│ Error rate & requests    │ Latency p50/p95 trend         │  TIER 2
│ + rollout annotations    │ + baseline / thresholds      │
├──────────────────────────┼───────────────────────────────┤
│ Top routes by failures   │ Dependencies / saturation     │  TIER 3
├──────────────────────────┴───────────────────────────────┤
│ Recent errors | Trace exemplars | Explore | Runbook     │  TIER 4
└──────────────────────────────────────────────────────────┘
```

The numbers are **example data**. This layout is not a mandatory 4-KPI-per-row rule. It illustrates organizing from decisions down to evidence.

### 12.1. Why Must Traffic Sit Near Error Ratio?

A 3.5% error rate out of 10 requests and 3.5% out of 100,000 requests carry very different statistical confidence and impact. Readers need to see the denominator/volume rather than a percentage in isolation.

### 12.2. Why Place Trends Below Stats?

Stats show the current state, yet do not answer whether an incident just started, is recovering, or has been ongoing. A Time series directly underneath reveals trend and validates the big-number conclusion.

### 12.3. Why Shouldn't Logs/Traces Fill the Entire First Screen?

Log lines and trace waterfalls carry rich detail that demands focused reading. Keep **entry points** visible (data links, exemplars, Explore links) and place detailed data in appropriate panels/drilldown areas.

## 13. Implementing Layouts in Grafana: Custom and Auto Grid

Current Grafana versions offer two main **panel layout** options:

| Layout | Mechanism | Best When |
| --- | --- | --- |
| **Custom** | Manually set panel size and position | Clear hierarchy needed, primary panels larger than secondary ones |
| **Auto grid** | Panels auto-resize and fill the grid uniformly | Dashboard has many peer panels, multi-size screens, responsive needs |

Per current documentation, **Custom** is the default for new dashboards; **Auto grid** handles automatic placement without manual per-panel sizing. Auto grid exposes parameters such as **Min column width** and **Max columns** (configurable up to 10 in current docs).

Features vary by Grafana version. If an instance only supports the legacy grid layout, use available capabilities rather than assuming Auto grid/tabs UI will always appear.

### 13.1. Custom: Emphasizing via Panel Width/Height

In Grafana's classic JSON grid model, `gridPos` includes:

- `x`: starting column position.
- `y`: starting row position.
- `w`: width across a **24-column** grid.
- `h`: height in grid units.

Illustrative example for four top-row KPIs in the classic grid schema:

```json
[
  {"title":"5xx rate (5m)","type":"stat","gridPos":{"x":0, "y":0, "w":6, "h":5}},
  {"title":"p95 latency (5m)","type":"stat","gridPos":{"x":6, "y":0, "w":6, "h":5}},
  {"title":"Request rate","type":"stat","gridPos":{"x":12, "y":0, "w":6, "h":5}},
  {"title":"SLO status","type":"stat","gridPos":{"x":18, "y":0, "w":6, "h":5}}
]
```

This is only an **illustrative `gridPos` snippet**, not a complete directly importable dashboard JSON. Dynamic dashboards / new schemas may represent layouts differently; prefer using the UI or matching the target version's schema.

### 13.2. Auto Grid: Do Not Rely on Size Alone for Hierarchy

Auto grid works well for many peer panels, as panels usually share uniform sizes. When choosing it, use **grouping, panel ordering, group headings, semantic color, and separating overview/diagnostics** to express priority. Do not force an automatic layout to do a job it was not designed for.

### 13.3. Do Not Assume “24 Columns” Everywhere

24 columns applies to the classic `gridPos`/Custom model. Auto grid in current documentation has its own max-columns parameter; do not apply 24-column math to Auto grid.

## 14. Choosing Visualizations by Question Type

Visual hierarchy only works when the chart matches the data type.

| Question | Preferred Visualization | Reason |
| --- | --- | --- |
| Current state? | **Stat** | Key value easy to read |
| Up/down trend? | **Time series** | Shows changes, timestamps, and annotations |
| Which item is largest? | **Bar chart** or sorted Table | Category comparison |
| Compare multiple services/fields? | **Table** | Keeps rows, columns, and labels clear |
| State over time? | **State timeline / Status history** | Encodes state duration intervals |
| Latency distribution? | **Histogram / Heatmap** | Shows distribution shape |
| Read error messages? | **Logs visualization** | Preserves log body/timestamp |
| Investigate one request? | **Tempo trace view** | Shows waterfall/spans |
| Compare against fixed limits? | **Gauge / Bar gauge** | Works when min/max are meaningful |

### 14.1. Stat Shows Only One Reduction

A Stat in Grafana can display Last/Last non-null or another reduction. A huge number can easily be mistaken for the “current value” when it is actually a 24-hour Average. Verify **query, reducer, time range, and description**.

### 14.2. Gauge Is Unsuitable Without a Meaningful Scale

Gauge requires meaningful min/max bounds. Using a Gauge for request rate without a clear capacity cap gives an unfounded impression of being “80% full”. For trend-only metrics, Time series is often more appropriate.

### 14.3. Pie Chart Is Not the Default Choice

Pie charts make comparing small slices inconvenient; for top-N services or routes, Bar charts or Tables are usually easier to read. With multiple categories, prefer sorting and keeping absolute values alongside percentages.

## 15. Prominent Areas Need Real Signals: SLI, SLO, and Alert Status

The top priority row should display **metrics reflecting service quality** rather than only infrastructure metrics.

Examples:

- Request success/error rate.
- Latency p95/p99 or service-defined latency SLI.
- SLO attainment and error-budget burn when calculated accurately.
- Traffic volume to explain denominator and impact.
- Active deployment/incident events.

A dashboard can place CPU and memory in the diagnostic tier and elevate them to Tier 1 only when they are truly the limiting factor of that workload.

### 15.1. Alert Status Differs from Panel Threshold Colors

A panel Thresholds rule changes **visual appearance**; it does not automatically become an alert rule or page on-call engineers. Conversely, an alert rule may evaluate different conditions, time windows, pending periods, and labels.

If a dashboard shows alerts, clearly distinguish whether a panel reflects a **metric threshold**, **alert state**, or **SLO burn**, so mechanisms are not confused.

### 15.2. SLO Must Match the Right Window and Denominator

A 30-day 99.9% SLO differs from a 5-minute success rate. Never use a 30-day Stat to hide an active outage. If both appear on the top row, label title/window clearly.

## 16. PromQL Examples for Priority Panels

Assume Prometheus has counter `http_requests_total` with labels `service` and `status`; classic histogram has `http_request_duration_seconds_bucket`. These metric/label names are **lab examples** and must be adapted to actual instrumentation.

### 16.1. Request Rate (requests/second)

```promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

This is a rate, not total requests in 5 minutes. Set unit to requests/sec and visualize as Stat or Time series.

### 16.2. HTTP 5xx Ratio

```promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
clamp_min(
  sum(rate(http_requests_total{service="checkout"}[5m])),
  1e-9
)
```

Result is on a 0–1 scale. With unit Percent (0.0–1.0), 0.035 renders as 3.5%. `clamp_min` prevents numeric division by zero, yet can make periods with **no traffic** render as 0%, which is easily misunderstood. In real operations, enforce a separate **minimum traffic/No data** check; never treat a near-zero denominator as healthy.

### 16.3. p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
```

This query illustrates a classic histogram; **native histograms** use different syntax. The output is in seconds, not automatically milliseconds. Histogram quantile estimation carries approximation error depending on buckets/distribution; do not interpret it as an exact per-request measurement.

### 16.4. Consistent Time Comparisons

If a Stat uses a 5m rate while a Time series uses a different rate interval, viewers may notice mismatched numbers. Document the calculation and use consistent windows for the same question unless intentionally comparing short vs. long windows.

## 17. Designing Trend Panels Underneath

Tier 2 should make fluctuations easy to read:

- Shared time axis across error rate/latency/traffic.
- Deploy, incident, or feature flag markers via annotations when data sources exist.
- Appropriate threshold lines/regions to spot breaches easily.
- Legends that do not crowd out the chart area.
- Short series names avoiding repetition of labels already in the panel title.
- Avoid excessive series counts that clutter the chart; use top-N or controlled variables.

### 17.1. When to Use Dual Y-Axes?

Dual Y-axes can trick viewers into seeing tighter correlation than actually exists because each axis scales independently. Prefer **two side-by-side panels** when units differ (ms vs req/s), unless there is a compelling reason to combine and axes/labels are fully explained.

### 17.2. Baselines and Comparisons

When suitable data exists, compare “current 5m” against “same hour yesterday/last week” to spot seasonal anomalies. Do not conflate lines/colors if time offsets or query windows differ without noting it.

### 17.3. Annotations Are Context, Not Proven Causality

A deploy annotation near a 5xx spike is a useful clue; cross-check logs/traces and other changes before concluding the deploy caused the error.

## 18. Using Tables to Prioritize Investigation Targets

A “Top failing routes” table helps when comparing multiple endpoints, provided it is sorted according to the question.

| Route | 5xx rate (5m) | Total requests (5m) | p95 (ms) | Action |
| --- | ---: | ---: | ---: | --- |
| `/payment` | 8.2% | 2,400 | 2,100 | Open logs/traces |
| `/cart` | 1.1% | 3,800 | 310 | Monitor |
| `/health` | 0% | 600 | 25 | Low priority |

Illustrative data; real tables must query consistent time windows and units.

### 18.1. Highlight Selectively

In a Grafana Table, use colored text/background, value mappings, or field overrides on **columns needing attention**, rather than coloring every cell in the table. Keep ID/route columns clean and legible.

### 18.2. Do Not Rank by Percentage Alone When Sample Size Is Small

A route with 1 error out of 1 request (100%) is not necessarily higher impact than a route with 800 errors out of 10,000 requests (8%). Pair ratios with **count/volume**, and apply a minimum sample threshold when ranking.

### 18.3. Every Row Needs an Action Path

If the goal is route investigation, add data links to a route-specific dashboard or Explore. If each row carries a single trace ID, link to Tempo; if the table already groups multiple requests, do not pretend the whole group points to one trace ID.

## 19. Colors and Value Mappings for Status

Grafana supports **Value mappings** to convert values/ranges/special values into text and optional colors, depending on the visualization.

Example mapping logic:

| Data | Label | Phrasing |
| --- | --- | --- |
| `up=1` | “Responding” | Conditional: endpoint probe |
| `up=0` | “Not responding” | Check agent/probe |
| `null` / No data | “No data yet” | Do not convert to “Healthy” |
| SLO burn above threshold | “Investigate” | Include threshold/window |
| SLO within target | “Within target” | Distinguish 5m vs 30d |

An `up=1` status only confirms the probe succeeded per metric definition; it does not prove the full user journey works.

### 19.1. Handle Special Values Explicitly

Grafana supports mappings for special values (such as Null/NaN) in many visualizations. Explicitly configure how they render so a disconnected data source is never colored like a healthy state.

### 19.2. Red Backgrounds Can Overwhelm

Coloring an entire Stat background red suits a single critical alert, but if many tiles turn red simultaneously, the dashboard becomes exhausting to read. Consider coloring value/text/threshold lines with clear text cues; avoid saturating every panel background.

## 20. Variables, Filters, and Contextual Hierarchy

Variables let one dashboard serve multiple environments, regions, and services, yet can **break hierarchy** when filters change.

### 20.1. Group Controls at the Top

Order variables by investigation scope:

1. Environment.
2. Region/cluster/tenant (if authorized and needed).
3. Service or namespace.
4. Route/instance during drilldown.

Avoid placing dozens of peer variables together that force users to understand the entire architecture before seeing status.

### 20.2. Clarify the All Selection

Selecting `All` for service can produce a completely different aggregation than a single service. Titles/descriptions must reflect scope; do not keep a label “Checkout error rate” when actually aggregating all services.

### 20.3. Section-Level Variables

Grafana versions with dashboard groupings support variables/filters scoped to sections. You can use them so a “Database” tab has different instance variables than an “API” tab. However, the dashboard-wide time range remains shared context; readers must know which filter applies to which panel.

### 20.4. Repeating Panels

Repeating by variable can multiply panel counts rapidly, especially with Multi-value/All. Test with 1, 3, and many selections; if it impairs scanning, switch to a top-N table or grouped views. Do not let 50 tiny charts compete with the KPI row.

## 21. Drilldown Must Fit Within the Hierarchy

An overview dashboard should not hold all detailed logs/traces. Instead, viewers need a clear path:

```mermaid
flowchart TD
    A["Tier 1: Abnormal KPI"] --> B["Tier 2: Trend & timing"]
    B --> C["Tier 3: Route / service / dependency"]
    C --> D["Explore Loki: logs"]
    C --> E["Tempo: trace / span"]
    C --> F["Runbook / incident context"]
    D --> E
    E --> D
```

### 21.1. Panel Links and Data Links

Use **panel links** to open related dashboards, runbooks, or docs; use **data links** when links must pass context from a series/field/value such as route, instance, or trace ID.

Links need:

- Clear action names (“Open checkout logs”), not just “Details”.
- Proper time range propagation.
- Accurate service/environment or ID variables.
- URL encoding / linking patterns supported by Grafana.
- Zero embedded tokens or sensitive data in the URL.

### 21.2. Logs ↔ Traces

In Loki, Derived fields can link logs containing a trace ID to Tempo. In Tempo, Trace to logs opens related logs from a span. If those integrations are not configured, do not add an “Open trace” button implying it works.

### 21.3. Never Leave Critical Indicators Without an Exit Path

A red KPI without a link, runbook, or breakdown signals urgency without helping the on-call engineer act. Provide at least one path to trends and one path to evidence.

## 22. No Data, Query Errors, and Freshness States

Having no data does not mean a metric equals 0. Before applying green colors or “OK” labels, distinguish:

| Situation | Better Representation |
| --- | --- |
| 0 errors with sufficient traffic and valid query | “0% 5xx” alongside traffic |
| No requests in window | “No traffic” or dedicated state |
| Query returns No data | Contextual “No data” |
| Data source timeout | Query error notice, do not show stale value |
| Slowly updating metric | Note freshness/last sample if important |
| Trace not sampled | “No traces found” without assuming zero requests |

### 22.1. Do Not Use Last Non-Null to Mask Stale Data

Last non-null helps for sparse metrics, yet can preserve stale numbers and make a dashboard look healthy after ingestion stops. For critical KPIs, verify sample recency or add a telemetry health panel.

### 22.2. Elevate Missing Telemetry Signals When Dangerous

If an SLO cannot be evaluated due to missing metrics, show a distinct state in Tier 1. Never bury collector failures deep in a diagnostic table where on-call staff assume the service is healthy.

## 23. Accessibility: Color, Typography, Contrast, and Interaction

A dashboard can look great on the designer's workstation yet be hard to read during on-call shifts, on large wall displays, under varying lighting, or for viewers with reduced vision.

Principles:

- Pair status colors with text labels, threshold markers, or symbols.
- Never use red/green as the sole distinguishing signal.
- Test legends/axes/tooltips in both light and dark themes.
- Avoid tiny fonts and labels inside narrow panels.
- Keep enough spacing to click/hover and read data links.
- Where keyboard navigation is needed, verify support in the running Grafana/plugin version.
- Never place essential information solely inside tooltips without an accessible alternative.

### 23.1. WCAG Contrast

WCAG 2.2 Level AA sets a minimum contrast target of **4.5:1 for normal text** and **3:1 for large text** (subject to exceptions defined in the standard). These apply to text/background contrast; graphical objects and UI components have separate criteria.

Never claim a dashboard automatically “meets WCAG” just by using the default palette. Measure contrast on the deployed UI, including themes, overrides, and plugins.

### 23.2. Use Luminance and Line Styles

When many series have similar colors, add line styles/labels, split panels, or reduce series count. Never assume viewers can distinguish 12 lines by 12 colors alone.

## 24. Responsiveness and Viewing Across Screen Sizes

Custom layouts offer tight control yet can degrade on small screens. Auto grid adapts better to viewport changes yet cannot highlight a single panel by size alone.

Test at minimum on:

- Operational desktop monitor.
- 13–14 inch laptop.
- Narrow viewport or 125–200% browser zoom.
- Dark/light modes if the team uses both.
- Large monitor/TV if used as a wallboard.

### 24.1. Do Not Inspect Screenshots Alone

Use the live dashboard to test hovering, tooltips, filters, panel links, scrolling, groupings, and drilldowns. A static screenshot may appear balanced while interactions remain awkward.

### 24.2. Hierarchy When Panels Wrap

When panels wrap onto new rows or collapse to a single column, DOM/render order may differ from the desktop layout. Verify that “Status → Trend → Diagnosis” remains intact.

### 24.3. Wallboards Differ from Investigation Dashboards

Wallboards prioritize few panels, large numbers, clear thresholds, and zero interaction. Investigation dashboards allow rich details and links. Never reuse one layout for both contexts without testing on target hardware.

## 25. Step-by-Step Dashboard Design Process

A workflow from content to interface:

1. **Write decisions:** what must on-call detect and how will they act?
2. **Build inventory:** list metrics/logs/traces and source reliability.
3. **Assign tiers:** status, trend/scope, hypotheses, evidence.
4. **Pick 3–5 priority questions:** avoid a rigid KPI count across every system.
5. **Sketch wireframe:** placement, grouping, and relative size.
6. **Choose visualizations:** Stat/Time series/Table/Logs per task.
7. **Build clean queries:** units, reductions, time ranges, filters, denominators.
8. **Apply styling:** semantically accurate thresholds, stable palettes, titles.
9. **Add links:** from prominent charts to Explore, Loki, Tempo, runbooks.
10. **Test edge cases:** No data, zero traffic, many variables, stale, permission denied.
11. **Observe users:** can they spot issues and open evidence quickly?
12. **Save/publish:** tag version, provision if managed as code.

### 25.1. Implementing in Grafana

Inside the dashboard:

1. Open or create the dashboard, select **Edit**.
2. Choose **Custom** to control size/position, or **Auto grid** when prioritizing responsiveness and peer panels.
3. Place Tier 1 panels at the top, adjusting width/height or order.
4. Add **Rows/Tabs** to group Tiers 2–4 where supported by your version.
5. For each panel, open **Edit visualization / Panel editor**; adjust Title, Description, Standard options, Thresholds, Value mappings, or Overrides per visualization.
6. Add panel/data links or dashboard links.
7. Save the dashboard, exit Edit, and test with a Viewer-role account.

Button names and locations vary by Grafana release. Refer to docs matching your live instance.

## 26. Refactoring Example: From Cluttered to Prioritized Dashboard

### 26.1. Before Refactoring

- 18 identically sized panels.
- Top row contains CPU, memory, node network.
- Error rate sits on row 4, p95 latency on row 5.
- All series use random colors.
- No annotations/deploy links.
- `null` is mapped to “0”.
- Title `service latency` omits percentile and unit.
- Selecting `All` services spawns many repeated rows.

Outcome: on-call sees infrastructure before user impact; cannot tell whether “0” means normal or missing telemetry.

### 26.2. After Refactoring

- Top row: checkout 5xx, p95, throughput, SLO status (selected for on-call goals).
- Second row: error and latency trends alongside deploy markers.
- Third row: top affected routes, dependency health, saturation.
- Bottom row or detail tab: logs/traces, runbooks.
- Colors encode explained thresholds.
- No data is distinct from 0.
- Service/environment variables are clear and repeat-limited.
- Key panels include drilldown links.

### 26.3. Verifying Improvement

Assign a task to 2–3 people uninvolved in designing it: “Check whether checkout is failing, identify the affected route, and open a related log/trace.” Record:

- Time to spot the KPI.
- Unnecessary scrolls/clicks.
- Whether time window/denominator were understood accurately.
- Whether they reached evidence.
- Whether No data was mistaken for healthy.

Measured numbers from internal tests matter far more than subjective “looks nice” opinions.

## 27. Lab A — Ranking Panels from On-Call Tasks

**Objective:** prioritize information before opening the editor.

Given list: error rate, p95 latency, request rate, CPU, memory, DB connections, queue depth, top routes, error logs, trace links, deployments, 30-day SLO.

1. Write the dashboard objective: “Detect checkout degradation and find causes during on-call shifts.”
2. Score each item by impact, urgency, and actionability (0–2).
3. Select at most 4 Tier 1 indicators; justify your selection.
4. Group remaining items into Tiers 2/3/4.
5. Present a wireframe and a one-sentence description per group.

**Pass criteria:** Tier 1 answers user-impact questions; CPU is not prioritized merely because it is easy to collect.

## 28. Lab B — Building the Status and Trend Rows

**Objective:** establish hierarchy using Stat and Time series.

Use the lab metrics from section 16 or equivalent real metrics.

1. Create a `Checkout Overview` dashboard for staging.
2. Add three Stats: HTTP 5xx ratio, p95 latency, request rate.
3. Explicitly specify title/window/unit/reducer.
4. Add two Time series below: error rate + volume, p50/p95 latency.
5. Configure appropriate thresholds, noting that values are lab thresholds only.
6. Test time ranges 15m, 1h, 6h; check if any KPI can be misread.
7. Test 0 traffic and No data (if safely simulatable in lab).

**Pass criteria:** errors/latency are spotted first, followed by trends without scrolling past infrastructure panels.

## 29. Lab C — Placing Related Information Side by Side

**Objective:** group panels by question rather than metric type.

1. Place request rate next to error rate and explain how to read the denominator.
2. Place latency trend near deployment annotations.
3. Place dependency saturation near route failures.
4. Place Explore/Loki/Tempo links where reachable from abnormal panels.
5. Invite someone else to read the dashboard and describe their scan order.

**Pass criteria:** users discover useful relationships without confusing correlation with causation.

## 30. Lab D — Designing Semantic Colors and States

**Objective:** prevent red/green colors from obscuring meaning.

1. Use an error ratio Stat with clear lab thresholds.
2. Add a Description stating the 0–1 scale and threshold levels.
3. Test error rates below/above thresholds.
4. Add Value mappings for No data/Null where supported by the visualization.
5. Switch light/dark themes; inspect text/legends.
6. Have a reader interpret solely via labels/values without relying on color.

**Pass criteria:** “Normal”, “Needs attention”, “Breached”, and “No data” are distinguishable via multiple signals.

## 31. Lab E — Custom vs. Auto Grid

**Objective:** choose a layout with clear reasoning.

1. Create two dashboard prototypes with the same 8 panels.
2. In Custom, vary sizes so Tier 1 stands out and trends are wide enough.
3. In Auto grid, use panel order/rows/tabs to preserve information tiers.
4. Test desktop, laptop, and narrow viewport.
5. Document pros/cons: hierarchy, stability, maintainability, responsiveness.
6. Select one layout suited to your user group.

**Pass criteria:** avoids claiming one layout is universally superior; choice rests on task and devices.

## 32. Lab F — Drilldown from Incident to Logs and Traces

**Objective:** move from Tier 1 indicators to evidence.

1. Select the 5xx Stat or route error Table.
2. Add a panel/data link to a detail dashboard or Explore Loki filtered by service/time.
3. If logs include a trace ID, use Loki Derived fields to open Tempo.
4. From a Tempo span, test Trace to logs if already configured.
5. Verify ID, service, environment, and time range are preserved during navigation.
6. Test with a Viewer account to verify RBAC.

**Pass criteria:** on-call can open a matching log/trace rather than merely seeing a link button.

## 33. Lab G — Task-Based User Testing

**Objective:** measure hierarchy rather than judging aesthetics alone.

Present a scenario: 5xx increases after deploy, p95 rises, DB CPU is normal, yet the payment dependency experiences timeouts.

Ask the tester to:

1. Determine whether the service is currently affected.
2. Identify approximately when symptoms started.
3. Find the route or dependency to investigate first.
4. Open a relevant log or trace.
5. State one limitation of the available evidence.

Observe completion time, clicks, and misread numbers. After testing, fix **at most the top 3 biggest issues** first; do not overhaul the entire color scheme if the primary flaw is missing titles or broken queries.

**Pass criteria:** tester completes the decision chain without live coaching from the author.

## 34. Troubleshooting: Why Hierarchy Fails

| Symptom | Cause | Fix |
| --- | --- | --- |
| Important KPI is at the bottom | Ordered by historical panel creation | Reorder by task, move KPIs to the top |
| All panels stand out equally | Unintentional uniform sizes/colors | Group tiers, add selective contrast |
| Dashboard has too many colors | Palette used decoratively | Stabilize state and series colors |
| Red everywhere | Arbitrary thresholds/saturated backgrounds | Audit thresholds, reduce background fills |
| Small error rate misleads | Few requests / small denominator | Show volume / evaluation floor |
| Shows 0 while system stopped reporting metrics | No data mapped to 0 | Separate No data, zero traffic, and 0 errors |
| Nice KPI without trend | Stat only | Add Time series directly underneath |
| Narrow panel, legend truncated | Poor grid sizing | Widen panel, reduce series, or use Table |
| Trends span different times | Mismatched time range/query windows | State window clearly, align for comparison |
| Service colors shift every load | Positional palette order | Use color by series name / override |
| Value mapping hides unit | Mapping replaces text/format | Verify displayed value and description |
| Gauge used on unbounded metric | Meaningless min/max | Switch to Time series/Stat |
| Top row explodes into dozens of panels | Repeat All/Multi-value | Limit repeats, use top-N or tabs |
| Crucial panel hidden | Collapsed row/obscure tab | Surface summaries on overview |
| Filters differ across sections | Unclear section-level scope | Display context and explain scope |
| Pretty on desktop, broken on mobile | Rigid Custom/narrow columns | Test viewport, evaluate Auto grid |
| Link opens wrong service | Variable not passed properly | Verify URL/data link scope |
| Link fails to open logs | Missing Loki datasource/permissions | Check datasource and RBAC |
| Trace link exists but finds no ID | Wrong sampling/retention/mapping | Check Derived fields/Tempo |
| Slow panel ignored by viewers | Overly broad query/too many series | Optimize query, limit/reduce data |
| Meaning conveyed only by color | Missing text/label/threshold | Add non-color cues |
| Dashboard reverts after provisioning | Source JSON/YAML overwrites | Edit managed source, test reload |

## 35. Pre-Publish Dashboard Checklist

1. Does the dashboard state its target audience and purpose?
2. Does on-call see user impact at the top?
3. Does Tier 1 use appropriate SLI/SLO metrics rather than only CPU/memory?
4. Does group ordering follow Status → Trend → Scope → Evidence?
5. Does every oversized panel have a clear priority justification?
6. Are related panels placed near each other?
7. Do Stats have supporting trends where needed?
8. Do titles specify metric, service/window?
9. Do descriptions explain formulas and caveats?
10. Are units, precision, reducers, and query windows accurate?
11. Do thresholds align with defined operational limits?
12. Is color never the sole signal?
13. Are series colors stable across query reordering?
14. Is No data kept distinct from 0 or Healthy?
15. Does traffic/denominator appear near error ratios?
16. Are chart axes/legends easy to read?
17. Do Tables include sorting, volume, and actionable links?
18. Are deploy annotations prevented from being read as causal proof?
19. Do variables and All selections update scope cleanly?
20. Do repeating panels avoid burying priority signals?
21. Do rows/tabs/collapsed states avoid hiding critical indicators?
22. Does Custom/Auto grid fit target devices?
23. Tested on dark/light themes, narrow viewports, and zoom?
24. Has text contrast been checked?
25. Do panel/data links preserve service/environment/time range?
26. Do logs/trace links work without leaking sensitive info?
27. Do Viewers have proper read permissions on data sources?
28. Tested under query error/stale/No data states?
29. Are changes persisted in provisioning/source control?
30. Has an independent user completed a full investigation walkthrough?

## 36. Self-Check Questions

**1.** What is visual hierarchy?

*Answer:* Organizing position, size, grouping, contrast, color, and labels so viewers perceive information in order of task importance.

**2.** Why shouldn't CPU sit at the top of every dashboard?

*Answer:* CPU does not always reflect user impact; choose top metrics based on SLIs/SLOs and required actions.

**3.** What are the four recommended information tiers?

*Answer:* Status → Trend/Scope → Probable Causes → Evidence/Drilldown.

**4.** Why should an error rate Stat sit near request rate?

*Answer:* Because error rate requires the denominator/traffic to judge confidence and impact.

**5.** How do Custom and Auto grid differ?

*Answer:* Custom allows manual per-panel sizing/placement; Auto grid automatically arranges and resizes panels via layout rules.

**6.** Where does “24 columns” apply?

*Answer:* The classic `gridPos`/Custom model; do not apply it as a general rule for Auto grid.

**7.** Does a red threshold automatically create an alert?

*Answer:* No. Thresholds change visualization appearance; alerting requires separate rules and notification policies.

**8.** If a rate returns 0.035 and unit is Percent (0.0–1.0), roughly what does the panel show?

*Answer:* 3.5%.

**9.** Does “No data” mean 0 errors?

*Answer:* No. Distinguish no traffic, missing telemetry, query error, and valid 0 errors.

**10.** Why can't you sum durations of all spans to get request latency?

*Answer:* Spans can be nested or parallel, causing double-counting. Here, drilling into Tempo inspects actual timing structure.

**11.** How can colorblind users perceive status?

*Answer:* Combine text/numbers, labels, and threshold lines/icons rather than relying on color alone.

**12.** Why isn't a huge panel automatically an important panel?

*Answer:* Size is only a visual cue; priority must stem from impact, urgency, and actionability.

## 37. References and Version Limitations

Grafana UI features change across versions. Verify against your live instance before applying:

- [Grafana — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Custom/Auto grid layouts and creating dashboards.
- [Grafana — Dashboard panel groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): rows/tabs, groupings, section-level variables, and filters.
- [Grafana — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Title, Description, subtitle, and panel links.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): display name, units, decimals, color schemes.
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-thresholds/): threshold modes, colors, lines/regions, support by panel type.
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/): rendering values/ranges/special values clearly.
- [Grafana — Visualizations](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/): selecting Stat, Time series, Table, Gauge, Histogram.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): `gridPos` and the 24-column classic JSON model.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): avoiding dashboard sprawl, using links, keeping dashboards goal-focused.
- [W3C — WCAG 2.2, Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum): checking text/background contrast.

Metric names, labels, SLOs, and thresholds in this lesson are training examples. For real systems, verify queries, policies, data schemas, and permissions before deploying to production.

## 38. Summary

Creating visual hierarchy in Grafana means **designing a decision path**, not merely aligning panels neatly. Start with viewers and operational questions, tier priorities by impact/urgency/actionability, and apply position, size, contrast, typography, whitespace, and grouping to guide from **status → trend → scope → evidence**.

The prominent row needs trustworthy metrics with explained units, time windows, denominators, and thresholds. A huge panel cannot replace a correct calculation; red color cannot replace an alert policy; No data cannot replace zero. Use Custom when controlling hierarchy via size, Auto grid when prioritizing responsiveness, rows/tabs to structure tiers, and variables to maintain context. Links to Loki, Tempo, and Explore must help on-call engineers test hypotheses rather than merely opening extra charts.

A dashboard succeeds when on-call **spots what matters first, understands why it matters, and knows which evidence to open next**, even with missing data, narrow screens, or busy shifts.
