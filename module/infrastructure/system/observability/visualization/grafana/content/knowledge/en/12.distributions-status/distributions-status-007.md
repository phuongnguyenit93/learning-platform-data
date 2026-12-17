# Using Status History for States at Each Observation Point

## 1. Problem Statement: Needing Status **at Every Observation**, Not Just the Current Value

During an on-call shift for the `checkout` service, a Stat panel shows `up=1` at the latest timestamp. However, the engineer also needs to know: **“Over the past 30 minutes, did data collection fail at any point, and on which target?”** A single recent “1” cannot answer historical questions.

A Time series line chart can plot a 0/1 sequence, yet when multiple targets appear together, it is hard to scan quickly which row changed state. Grafana's **Status history** solves this by placing **each field/series on its own row** and rendering **values at each observation timestamp** as colored status cells. Looking along the time axis, learners see the sequence of observations and easily spot anomalous timestamps.

This lesson belongs to the **Distributions and Status** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module focuses on designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources—combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

Here the focus is **using Status history as intended: states recorded at discrete points in time**, preparing input data, configuring colors/labels, reading gaps, and pivoting from an anomalous cell to supporting evidence.

After studying this lesson, you can:

1. Distinguish **Status history** from **State timeline**, Time series, and Stat.
2. Prepare `time + series/field + state value` data from an appropriate source.
3. Read binary 0/1 signals, multi-state signals, and missing-data cases accurately.
4. Configure Value mappings, thresholds, colors, row labels, tooltips, and display density.
5. Investigate anomalous states using Explore, Loki logs, and Tempo traces without losing timestamp alignment.
6. Explain limitations around sampling, retention, ordering, cardinality, and per-service aggregation rules.

> **Key point:** A status cell represents the **data value returned by the query at one evaluation timestamp**. Two adjacent cells having the same color **does not automatically prove** the system kept that state every millisecond in between.

## 2. What Does Status History Display?

Suppose a system health check returns three codes:

| Illustrative code | State | Interpretation |
| ---: | --- | --- |
| `0` | DOWN | Check reported failure at observation time |
| `1` | HEALTHY | Check reported pass at observation time |
| `2` | DEGRADED | Check reported degradation, not complete failure |

Codes `0/1/2` are an **illustrative convention for a multi-state metric**; they are not the default definition of Prometheus `up`. For actual `up`, standard values are only **0 = scrape failed** and **1 = scrape succeeded**, with no `2` state.

Suppose there is one observation per minute:

| Time | checkout | payment | catalog |
| --- | ---: | ---: | ---: |
| 10:00 | 1 | 1 | 1 |
| 10:01 | 1 | 2 | 1 |
| 10:02 | 0 | 2 | null |
| 10:03 | 0 | 1 | 1 |
| 10:04 | 1 | 1 | 1 |
| 10:05 | 1 | 1 | 1 |

Status history renders three rows, each made of cells aligned to those timestamps:

```text
            10:00  10:01  10:02  10:03  10:04  10:05
checkout      OK     OK    DOWN   DOWN    OK     OK
payment       OK     WARN  WARN    OK     OK     OK
catalog       OK     OK     --     OK     OK     OK
```

In this example, `catalog` is missing an observation at 10:02; `--` denotes a **missing value**, not HEALTHY or DOWN. Exactly how Grafana renders missing cells (blank, gap, distinct color) depends on your data and Grafana version settings.

### 2.1. Minimum Input Structure

A “one numeric column per service” table typically holds:

- **Time**: ordered timestamps.
- **Numeric field/series**: state value at each timestamp.
- **Labels**: `service`, `environment`, `instance` when distinguishing rows.

A time-series data source query returning **one series per entity** is a natural input. If data comes from an event table where “each row = one state change”, evaluate how to convert it into an observation sequence and check the real goal; do not assume Status history automatically infers state persistence durations from transition records.

### 2.2. X-Axis and Status Rows

- **X-axis**: observation timestamps of query results, governed by dashboard time range and query step.
- **One row**: typically corresponds to one field or one series recognized by Grafana.
- **One cell**: value at one evaluation timestamp, formatted/mapped to text and color.
- **Tooltip**: where to inspect raw value, series name, and timestamp when supported.
- **Legend and row names**: distinguish targets or services, especially with many series.

Do not equate rendered cell width with the **actual duration** of a state when the source provides only discrete samples.

## 3. Distinguishing Status History, State Timeline, Time Series, and Stat

This is the most important choice in this lesson. Both of the first two visualizations color states over time, yet their presentation models differ.

| Visualization | Characteristics | Suitable question |
| --- | --- | --- |
| **Status history** | Displays **discrete states at each observation timestamp**, typically as consecutive cells | “What state did each target check return? Were any samples failing?” |
| **State timeline** | Displays **state intervals/periods along time**, optionally merging identical adjacent values into continuous bands | “During which interval was a device or process in state X?” |
| **Time series** | Plots numeric values over time via lines/points/bars | “How do error rate, p95 latency, or RPS change?” |
| **Stat** | Summarizes one or a few representative values | “What is the latest state?” |
| **Table** | Lists records/fields with full context | “Which check failed, at what timestamp, with what message?” |

**Key distinction:** In Grafana's standard model, **Status history does not merge consecutive identical values into one seamless state band** the way State timeline can; it emphasizes **individual observation samples**. Exact behavior for gaps, cell widths, and display options depends on version and data format, so verify using tabular data.

### 3.1. Same Data, Different Questions

With `checkout` samples:

```text
10:00  OK
10:01  OK
10:02  DOWN
10:03  DOWN
10:04  OK
```

Status history clearly shows **two checks returning DOWN** at 10:02 and 10:03. Using State timeline with appropriate state data lets viewers see a **DOWN segment**. Yet if the source polls once a minute, neither view **proves the exact timestamp when the incident began or ended** between samples.

For example, DOWN at 10:02 and OK at 10:04 does not mean the outage started at exactly 10:02 and ended at exactly 10:04. The system could have transitioned between scrapes. Finding exact timestamps requires logs, traces, or finer-grained event sources.

### 3.2. When Not to Use Status History

- Comparing **continuous magnitudes** like latency rising from 50 ms to 500 ms: use Time series.
- Showing a single prominent **current figure** overall: use Stat or Gauge with stale-data handling.
- Reading a **full list of log messages**: use Logs or Table.
- Measuring **how long each state lasted** from properly recorded start/end events: State timeline or an explicitly defined duration calculation fits better.
- Thousands of series/users: avoid plotting thousands of rows before filtering/topology; aggregate or paginate per investigation goal.

## 4. Choosing States with Well-Defined Source Semantics

Status values must reflect a **defined measurement or classification rule**, not decorative colors.

### 4.1. Prometheus Metric `up`: Scrape Status

Illustrative query:

```promql
up{job="checkout", environment="prod"}
```

This is a **standard Prometheus metric**: at a timestamp, `up=1` means Prometheus scraped that target successfully; `up=0` means the target scrape failed. It **does not prove** the application meets SLOs, has low HTTP 5xx, or completes business transactions.

If the query returns:

| Time | instance=checkout-01 | instance=checkout-02 |
| --- | ---: | ---: |
| 14:00 | 1 | 1 |
| 14:01 | 1 | 0 |
| 14:02 | 1 | 0 |
| 14:03 | 1 | 1 |

Status history shows **checkout-02 had two failed scrapes**. The accurate conclusion is “Prometheus could not collect metrics from checkout-02 at those two evaluations”, not automatically “the entire checkout system was down”.

**Label note:** `environment` does not exist automatically in every Prometheus setup; it is often an infrastructure-added label. If absent, use the actual labels seen in Explore.

### 4.2. Metric `probe_success`: Active Probe Status

If your environment runs **blackbox exporter** or an equivalent source, you may have:

```promql
probe_success{job="blackbox-checkout"}
```

Values 1/0 reflect **success/failure of the configured probe**, not necessarily availability of every user transaction. For example, `GET /health` can return 200 while `POST /checkout` times out talking to payment.

Title panels after what is actually measured:

- “Scrape status — checkout targets” for `up`.
- “Health endpoint probe — checkout” for `probe_success`.
- “Checkout SLO status” only when the query genuinely encodes the exact SLO metric, scope, and threshold.

### 4.3. Multi-Level Application State Metrics

Some apps expose custom gauges such as:

```text
app_health_state{
  service="checkout",
  environment="prod",
  instance="checkout-01"
} 2
```

Suppose the **application metric contract** defines 0=DOWN, 1=HEALTHY, 2=DEGRADED. This is only an example; the 0/1/2 ordering and semantics are dictated by **instrumentation**. If the real application uses 0=HEALTHY, 1=DEGRADED, 2=DOWN, a reversed mapping turns the dashboard into misinformation.

Before configuring colors, check metric docs or inspect code/instrumentation within your team's access. **Never guess semantics from numeric values alone.**

## 5. Preparing a Range Query, Not Just a Single Instant Sample

Status history needs data across **multiple timestamps** to display history. In a Prometheus data source query:

- **Range query** fetches values at multiple evaluation timestamps across From/To, suitable for Status history.
- **Instant query** evaluates at a single timestamp. It may provide only one sample per series—insufficient for a 30-minute observation history.

### 5.1. Configuring Panel Time Settings

Start with `Last 30 minutes` or an **absolute** window containing a known incident. Illustrative example:

```text
Dashboard range: 14:00–14:30 (per dashboard timezone)
Query: up{job="checkout", environment="prod"}
Query type: Range
Expected step: 1 minute
Rows: one row per instance
```

If `step=1m`, there is one **query evaluation timestamp** per minute. However, **an evaluation timestamp does not mean a fresh scrape occurred at that exact minute**. Prometheus selects the latest valid sample within its lookback window, while other sources follow different logic. Distinguish query evaluation cadence, scrape interval, actual sample time, and real incident time.

### 5.2. Step, Max Data Points, and Cell Density

Suppose a dashboard displays 6 hours at 1-minute resolution: roughly 360 evaluation points per series. Opening 7 days on a 1,000 px screen can pack too many tiny cells per series to read.

Settings to watch:

| Setting | Effect | Risk |
| --- | --- | --- |
| **Time range** | Observation span | Too wide hides brief phenomena |
| **Query step/interval** | Spacing between evaluation timestamps | Can miss brief state changes |
| **Max data points** | Suggested point budget for the panel | Not a hard cap on source events |
| **Min interval** | Minimum query/display step | If too large, short details disappear |
| **Scrape interval** | Source metric collection cadence | Does not match evaluation cadence if configured differently |
| **Retention** | Age of queryable data | Widening time range cannot restore expired data |

A wide colored cell does not mean a check lasted a long time; in Status history, read it as the **displayed evaluation sample**.

### 5.3. Using Absolute Ranges for Incident Reproducibility

If an on-call engineer spots two DOWN cells at 14:01 and 14:02, lock an absolute range like `14:00–14:05` with date/timezone when sharing with teammates. If someone else opens “Last 5 minutes” an hour later, the data will differ. Before sharing a link, verify actual **From/To** and timezone.

## 6. Steps to Build a Status History Panel

**Goal:** display scrape history for checkout targets on separate rows, 1=Scrape OK, 0=Scrape failed. Steps use common UI names; versions and plugins may move options.

### Step 1 — Verify the Source in Explore

Open Explore → select the right Prometheus data source → choose a time range with data → run:

```promql
up{job="checkout", environment="prod"}
```

Confirm series exist per instance with 0/1 values. If empty, verify real `job`/`environment` names, permissions, and source before creating the panel.

### Step 2 — Create the Panel and Select Visualization

Open dashboard → Add visualization or Edit panel → select **Status history**. In the query editor:

- Pick the right Prometheus data source.
- Use `up{job="checkout", environment="prod"}` or your actual selector.
- Choose **Range query**.
- Set a time range covering enough evaluations to distinguish status cells.

Do not force a panel holding only one instant number into “30-minute history” merely by renaming it.

### Step 3 — Keep Row Names Distinguishable

A job has multiple instances, so legend/field display name must show **instance** (and service/namespace when needed). If every row is named “checkout”, on-call engineers cannot tell which target failed.

Suggested row names:

```text
checkout-01 · prod
checkout-02 · prod
checkout-03 · prod
```

If the data source emits long labels, use plugin-supported display name/legend formatting to shorten them **without stripping distinguishing fields**. Verify two instances display distinct row labels.

### Step 4 — Configure Value Mappings

Under field configuration/overrides, set mappings:

| `up` value | Display label | Suggested color |
| ---: | --- | --- |
| `1` | Scrape OK | Green |
| `0` | Scrape failed | Red |
| `null` or No data | Unknown / Missing | Gray/neutral if supported |

Prefer **Value mappings** because 0/1 carry discrete state meanings. Thresholds/Color scheme can work depending on version, but verify final colors match semantics.

**Avoid inversion bugs:** reusing a mapping from another metric where 0=Healthy and 1=Unhealthy will be **wrong for `up`**.

### Step 5 — Configure Display Values and Sizing

Status history may include options such as **Show values** (Auto/Always/Never), **row height**, **line width**, **fill opacity**, and color modes. These are presentation settings varying by version:

- Over long ranges with narrow cells, hide text inside cells to prevent overlapping characters.
- With only 3–5 wide cells, show state text for quick reading.
- Set row height tall enough to distinguish colors and row labels.
- Ensure tooltips/legends expose **raw values and timestamps**.
- Keep colors and labels consistent across dashboards.

**Never treat cell height or width as downtime duration** when the metric reports only sampled timestamps.

### Step 6 — Verify Cell ↔ Timestamp ↔ Value Correspondence

Pick a cell known to have value 0 in Explore. On Status history, hover/inspect tooltip to verify:

1. Does series/target name match?
2. Does cell timestamp align with the evaluation interval?
3. Is raw value 0?
4. Does the mapping show “Scrape failed” in the right color?
5. Are any cells missing or misleadingly merged?

If no `0` sample exists in the lab, do not claim you tested the failed case; use a historical range containing data or mark it as a hypothetical scenario.

### Step 7 — Save and Verify

Save the dashboard, reload, and verify queries, time range/step, mappings, colors, and labels remain intact. If dashboards are managed via **provisioning**, update the authoritative dashboard JSON/YAML per team workflow; UI edits can be overwritten on sync.

## 7. Colors, Value Mappings, and Thresholds

### 7.1. State Codes Differ from Continuous Measurements

For discrete states 0/1/2, **Value mappings** are usually clearer than coloring numbers along a continuous gradient. They convert 0 to “DOWN”, 1 to “HEALTHY”, and 2 to “DEGRADED”, with colors when supported.

For continuous measurements such as latency (seconds) or error ratio (0–1), you can:

1. Keep raw numbers and apply thresholds to color display cells.
2. **Or derive a separate state series** via query/expression with explicit thresholds, then apply Value mappings.

These two approaches mean different things. In approach 1, tooltips still display the underlying metric; in approach 2, the value is a **derived state code**, whose classification rule must be documented.

### 7.2. Three-Level Application State Example

Suppose `app_health_state` by illustrative contract returns:

| Raw value | Text | Suggested color | Note |
| ---: | --- | --- | --- |
| 0 | DOWN | Red | Check failed |
| 1 | HEALTHY | Green | Check passed |
| 2 | DEGRADED | Orange | Partial pass / reduced quality |
| Null / No data | UNKNOWN | Gray | Insufficient data |

The `DEGRADED` state does not define itself: document in instrumentation whether it triggers on p95 latency threshold, dependency timeout, error ratio, or another policy.

### 7.3. Distinguishing Measurement Thresholds from Color Semantics

Example p95 latency metric in **seconds**, illustrative thresholds:

- p95 below 0.5 s: stable per lab criteria.
- 0.5–1.0 s: attention needed.
- over 1.0 s: high-latency warning.

If generating state codes from these thresholds, keep classification clear. Never turn `0.8 s` into “DOWN” simply because a default mapping originally belonged to `up=0`.

**Panel thresholds are visual only; they do not automatically create Alerting rules.** Grafana Alerting has separate queries, conditions, evaluation windows, and state management; do not conflate the two systems.

### 7.4. Readability and Color-Blind Accessibility

Always pair colors with **state names** or meaningful legends, not solely red/yellow/green. Viewers may use light/dark themes, small screens, or have color-vision deficiency. Row names, tooltips, and semantic labels are just as critical as color.

## 8. Properly Interpreting “Each Observation Timestamp” and Data Gaps

This is the core section for avoiding over-inference from Status history.

### 8.1. One `0` Sample Does Not Tell You Downtime Length

Suppose Prometheus scrapes every 30 seconds while the chart query evaluates every minute:

```text
14:00:00  up=1
14:01:00  up=0
14:02:00  up=1
```

From these three cells, you can conclude the target **was observed failing a scrape around 14:01**. There is insufficient evidence to claim “downtime lasted exactly 60 seconds”. The issue could have started and recovered between observations; scrape errors can also stem from exporter connectivity or monitoring infrastructure rather than application failure.

If downtime duration is an operational KPI, **define a calculation method from samples/events**, handling gaps, delays, and error margins. Status history shows observation history—it is not an exact uptime stopwatch by itself.

### 8.2. Distinguishing 0 from Missing Data

| Situation | Possible meaning | Do not assume by default |
| --- | --- | --- |
| `up=1` | Scrape succeeded at selected sample | Application is completely healthy |
| `up=0` | Scrape failed | Every service request failed |
| No series / No data | Target vanished, selector mismatch, retention/permissions/source failure | Scrape succeeded or failed |
| `null` at one point | No usable value at that point | Value equals 0 |
| Query error timeout/403 | Failed to retrieve data | Target is in DOWN state |

A serious mistake is mapping `No data` to **HEALTHY**, making a dead collection pipeline look normal. Panels must keep **missing information** distinct from **failed checks**.

### 8.3. Lookback and Sample Freshness

Prometheus-style data sources can return a sample still valid within lookback when evaluated slightly after the last scrape. Thus, even if no scrape landed at an exact X-axis timestamp, the query can still return a nearby sample.

To verify **data freshness**, inspect raw timestamps or run freshness queries supported by Prometheus rather than counting green cells. When a target drops out of service discovery, its series can disappear altogether rather than staying `up=0` forever.

### 8.4. Gaps Are Signals to Investigate

If a series loses data from 14:02–14:04:

- Collection may have failed, or a network partition or exporter removal occurred.
- Label filters may have changed after deploy.
- Retention or query timeout may have interfered.
- The visualization may be bridging gaps depending on settings.

Do not “patch” missing points with 1 or 0 just to make the chart prettier. To classify `UNKNOWN` as its own state, use **explicit missingness rules and metrics** instead of pretending data was observed.

## 9. One Row per Instance or One Row per Service?

One key design decision is **row granularity**.

### 9.1. One Row per Instance

Query:

```promql
up{job="checkout", environment="prod"}
```

When `instance` labels are preserved, Status history displays separate rows like checkout-01, checkout-02, checkout-03. Useful for asking: “Which specific target failed scrape at 14:01?”

**Advantage:** retains machine/container detail for debugging. **Limitation:** hundreds of targets make the chart overly tall; use filters, variables, or scoped ranges.

### 9.2. One Row per Service Using “All Targets Must Scrape”

If the source has a `service` label, you can try:

```promql
min by (service) (
  up{environment="prod"}
)
```

Among **targets currently present in the result set**, `min` returns 0 if **at least one present target returns `up=0`**, and 1 if **all present targets return `up=1`**.

**Crucial limitation:** If a target completely disappears from service discovery and **emits no series**, `min by(service)` has no way to know that target was supposed to exist. Hence “all known present targets scrape OK” does not equal “all expected service replicas are healthy”. Tracking expected replicas and target discovery requires a separate inventory check or replica count metric.

### 9.3. Different Aggregation Rules Answer Different Questions

| Aggregation on `up` | Meaning among targets with data | Risk |
| --- | --- | --- |
| `min by(service)(up)` | 1 only when **every target in the set** has 1 | Misses targets that disappeared |
| `max by(service)(up)` | 1 if **at least one target** has 1 | Hides other targets failing scrapes |
| `sum by(service)(up)` | Count of targets scraping successfully | Not a 0/1 status when multiple targets exist |
| `avg by(service)(up)` | Fraction of targets scraping OK in the set | Not automatically application availability rate |

When using `sum` or `avg`, **never leave a 0=DOWN, 1=HEALTHY Value mapping unchanged** without redesigning thresholds. With three targets, `sum=2` means two targets scraped OK—not automatically application code `DEGRADED=2`.

### 9.4. Labels and Cardinality

With labels like `cluster`, `namespace`, `service`, `instance`, decide clearly which rows to show. Changing from per-instance to per-service **discards instance detail**, even though the panel looks cleaner. During investigation, pair a service-overview panel with drilldown to a per-instance panel.

Never attach `request_id` or `trace_id` as Prometheus labels for Status history: cardinality will explode; metrics need stable labels suited for aggregation.

## 10. Converting Continuous Measurements to Controlled States

Status history works best with **discrete state values**. If a source only exposes continuous error ratio or latency, either use thresholds directly in the visualization or build a transparent classification expression/metric.

### 10.1. Binary Example: Error Ratio Exceeding Threshold

Suppose the lab defines **error ratio > 1%** as “breached”. In PromQL with the `bool` modifier:

```promql
(
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod"
      }[5m]
    )
  )
) > bool 0.01
```

When matching series and valid denominators exist, `> bool 0.01` yields **1 if the ratio exceeds 1%**, **0 otherwise**, suitable for mapping:

| Raw value | Label | Accurate interpretation |
| ---: | --- | --- |
| 0 | Within threshold | Observed value **did not exceed 1%** |
| 1 | Breached | Observed error ratio **exceeded 1%** |
| No data | Insufficient data | Cannot classify yet |

**Important:** This is **`>`**, not `>=`. At exactly 1%, the result is 0. Explicitly state thresholds and boundary rules in panel descriptions.

### 10.2. Numerator/Denominator Traps and Zero Traffic

The query above does not automatically turn “no HTTP 5xx series” or “zero total traffic” into a clean 0. Some divisions yield empty results or NaN/Inf when denominators are invalid. That condition **must remain missing/indeterminate**, or follow an explicitly designed and tested data policy.

To show a “No traffic” state in Status history, create a **dedicated status expression** or rule accounting for request rate, data freshness, and intentional fallback—never just map `No data → HEALTHY`.

### 10.3. Calculation Window Differs from Chart Span

In the query above, `[5m]` inside `rate()` is the **five-minute window at each evaluation point**, not the panel's total observation span. A `Last 6 hours` dashboard renders many status cells, each reflecting the rate over the **five minutes preceding that timestamp**.

Therefore do not read a single breached cell as “every second of the previous 5 minutes had error ratio > 1%”. It is a **windowed calculation**, not a per-second state transcript.

## 11. From Status History to Loki Logs and Tempo Traces

Status history is a detection point showing **which entity and at which timestamp** an anomaly appeared. It does not determine root cause by itself. When a red cell appears on checkout-02 at 14:01, follow this workflow:

```mermaid
flowchart LR
  S["Status history<br/>checkout-02 = Scrape failed"] --> M["Explore Prometheus<br/>Check up + related metrics"]
  M --> L["Loki Explore<br/>Logs for exact instance + time range"]
  L --> T["Tempo Explore<br/>Traces by trace_id if available"]
  T --> N["Investigation notes<br/>Evidence, hypotheses, next steps"]
```

### 11.1. Opening Explore with the Exact Scope

If an error appears around 14:01, lock a **nearby absolute range** like 13:58–14:05 and verify:

- Does Prometheus point to the exact tenant/environment?
- Do instance or service filters match the **Status history row**?
- At that timestamp, is `up=0` present or is the series missing?
- Did traffic, error rate, or latency spike at the same time?

If the panel uses **Time shift**, Explore links may inherit dashboard time range rather than the panel's shifted effective time. Never assume a link preserves the exact timestamp automatically; **verify From/To on the destination page**.

### 11.2. Searching Loki Logs in the Relevant Window

Illustrative LogQL example:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

If logs carry an `instance` label matching Prometheus, filter further. However, Loki and Prometheus labels **do not necessarily match**; inspect real labels and fields. Finding zero timeout logs also does not prove scrapes never failed, as scrapes can fail due to networking or monitoring infrastructure.

To count matching logs over a five-minute window:

```logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

The result is **matching log lines per window**; it does not automatically equal failing HTTP requests. It is a log-derived metric useful for trends, requiring explicit rules if converted into states.

### 11.3. Following Up in Tempo

If an error log carries a `trace_id` and Tempo holds that trace, open it to inspect spans, durations, and slow dependencies. Traces can be affected by sampling, expired retention, or missing instrumentation. **One trace** is evidence at the individual request/execution-path level, not proof the entire service is down.

**Do not treat a TraceQL search returning a trace list as a periodic state sequence.** Building Status history from traces requires a pipeline/rule converting data into metrics or timestamped, properly labeled status series.

### 11.4. What Should a Cell Link Carry?

Depending on Grafana and plugins, you can configure data links or open Explore from a panel. When linking from a cell, pass **service**, **instance**, **environment**, **time range**, and event timestamp where supported. Do not assume a global dashboard time-range variable equals the clicked cell's timestamp.

Alongside links, provide clear tooltips or a data table so operators can **record exact timestamps and values** before pivoting to another source.

## 12. Status History Is Not Alert State History

Grafana includes **alert rules** with states like Normal, Pending, Alerting, No Data, or Error depending on the alerting engine and version. These are not synonymous with a Status history row fed by `up`.

| Aspect | Status history panel | Alerting / Alert state history |
| --- | --- | --- |
| State source | Query results received by the panel | Alert rule evaluation and alerting logic |
| Colors and labels | Value mappings/thresholds/field config | Dedicated alerting state and configuration |
| Cadence | Query/scrape/evaluation of displayed data | Alert rule evaluation interval |
| Data interruption | Must define and display No data | Alert rule has explicit No Data/Error handling |
| Action | Observation and drilldown | Can trigger contact points and notifications per config |

**A red cell in Status history does not fire alerts**, and an Alerting alert does not guarantee `up` equals 0. When comparing both, check evaluation timestamps, SLO rules, data sources, and missing-data policies of each system.

## 13. Lab Exercise A: Monitoring Every Scrape of Checkout

**Goal:** build a Status history with one row per instance, map `up=0/1`, spot failed scrapes, and open the exact timestamp in Explore.

**Prerequisites:** Grafana with a reachable Prometheus data source, at least one real target, and a time range with data. Names `checkout` and `prod` below are illustrative. Never fabricate results or claim scrapes failed if none occurred in the lab.

### Step 1 — Check Source Data

In Explore, select Prometheus and run:

```promql
up{job="checkout", environment="prod"}
```

Adjust filters to match your actual environment. Pick **Range query** and a roughly 30-minute range. Inspect series count and `job`, `instance`, `service` labels if present. Note which targets are `1` and whether any are `0`.

If there is no data, adjust selectors to real labels. Never turn `No data` into 0 just to make the exercise show failures.

### Step 2 — Create Status History

Create a dashboard or new panel and select **Status history**. Use the query from step 1 on the same data source. Ensure the panel receives multiple points over time rather than one instant sample. Title it:

**Checkout targets — scrape status (0=failed, 1=OK)**

This title describes the actual measurement and avoids implying application readiness.

### Step 3 — Configure Mapping and Layout

Set **Value mappings**:

- 1 → Scrape OK, green.
- 0 → Scrape failed, red.
- Null/No data → Missing/Unknown, neutral if supported.

Keep **instance** in row names. Adjust Show values/row height/line width/fill opacity where supported by your version. Ensure colors, text, and tooltips together distinguish states clearly.

### Step 4 — Verify Against Raw Data

Pick a cell and cross-check its timestamp and raw value with Explore or Panel inspect/Table view. If `up=0` samples exist, record instance and timestamp. If no `up=0` occurred, record “no failures observed in lab window” rather than marking PASS for red-state verification on real data.

### Step 5 — Test Two Time Frames

Inspect `Last 30 minutes` and an absolute window with data. Compare cell counts, widths, and detail level. Over a long window like 24 hours, check whether step makes cells too narrow to read. Only calculate failure ratios after verifying sampling and range; never derive downtime duration mechanically from red cell count.

### Step 6 — Save and Handoff

Save the dashboard, reload, and confirm mappings/series labels/time range remain intact. Record data source name, query, time range, verified failure samples, and data limitations. If managed via provisioning, update the authoritative config source per workflow so changes are not overwritten.

## 14. Lab Exercise B: Multi-State Status History and Investigating an Anomalous Cell

**Goal:** understand Status history with three states `DOWN / HEALTHY / DEGRADED` and link an anomalous timestamp to relevant logs/traces.

**Prerequisites:** the data source must provide a field/series reflecting three states per a real contract, such as an instrumented `app_health_state` gauge. If unavailable in your lab, use the **hypothetical value table in section 2 to design and interpret on paper**, without reporting successful execution in Grafana.

### Step 1 — Confirm Source Semantics

Document the metric contract:

| Code | App-defined meaning | Input signal |
| ---: | --- | --- |
| 0 | DOWN | E.g., active check failed |
| 1 | HEALTHY | E.g., check passed |
| 2 | DEGRADED | E.g., elevated errors or slow dependency |

Never assign thresholds or mappings without source confirmation of each code's meaning.

### Step 2 — Feed Data into Status History

If the source returns one series per service:

```promql
app_health_state{environment="prod"}
```

Confirm the query returns **multiple timestamps**, series are distinguished by `service`, and labels needed for row names are intact. Apply 0/1/2 Value mappings per the verified contract.

If data comes as multiple numeric columns over time (e.g., via SQL), select suitable data frames/transformations so each numeric column holds one entity's status. Check actual output in Panel inspect before configuring.

### Step 3 — Locate an Anomalous State Sequence

In the illustrative sample from section 2:

- checkout DOWN at 10:02 and 10:03.
- payment DEGRADED at 10:01 and 10:02.
- catalog missing data at 10:02.

The right interpretation recognizes three **distinct** observations: reported failure, reported degradation, and missing sample. Do not lump “missing” into DOWN or HEALTHY.

### Step 4 — Investigate in Explore

Lock the time range around the error cells, then:

1. Check the status metric and a related SLI like error ratio or latency.
2. Open Loki for the matching service/environment and time window; look for error logs if available.
3. If logs contain `trace_id`, open the Tempo trace and inspect spans and dependencies.
4. Record observations separately from hypotheses: “status=DOWN across two evaluations” differs from “payment is the root cause”.
5. If traces are missing, inspect sampling/retention/permissions rather than assuming zero errors.

### Step 5 — Demonstrate Duration Limitations

Explain why two adjacent DOWN cells are **insufficient** to claim the system was down for exactly two minutes. Cite scrape/evaluation interval, sampling, and missing intermediate values. If duration is required, propose a start/end event source or interval rule with stated error bounds.

### Step 6 — Submit Results

| Item | Evidence | Result |
| --- | --- | --- |
| State contract | Metric docs/definition | PASS / N/A / FAIL |
| Source query | Query, data source, labels | PASS / N/A / FAIL |
| Series rows | One row per tracked entity | PASS / N/A / FAIL |
| Value mappings | 0, 1, 2, and missing separated | PASS / N/A / FAIL |
| Time range and step | Absolute bounds, timezone, evaluation cadence | PASS / N/A / FAIL |
| Value verification | Tooltip ↔ Explore/Table data | PASS / N/A / FAIL |
| Logs/traces links | Matching time, service, trace ID if any | PASS / N/A / FAIL |
| Conclusion limits | Explicitly avoids inferring downtime duration | PASS / FAIL |
| Save/reload | Config persists or provisioning-managed | PASS / N/A / FAIL |

**Passing criteria:** learners accurately read states at **each observation point**, separate missing data from state codes, verify at least one cell against source data, and document observation limits. Integrations absent in the lab must be marked **N/A** with justification.

## 15. Common Errors and Troubleshooting

| Symptom | Possible cause | How to verify or fix |
| --- | --- | --- |
| Status history shows only one cell/row | Instant query, or window contains only one sample | Use Range query and a time range with data |
| No red cells despite app outage | `up` measures scrape only; HTTP errors can still scrape OK | Inspect error rate, probes, logs, and app metrics |
| Red cells appear yet app serves requests | Scrape target/network or exporter failure | Check scrape/target and SLIs rather than assuming app down |
| Repeated “checkout” rows hard to tell apart | Display name stripped `instance` | Preserve labels or legend differentiating targets |
| `up=0` appears green | Mapping inverted from another metric | Check raw value and fix `0=Scrape failed` |
| State “2” labeled “Healthy” | Reused mapping mismatched metric contract | Rewrite mapping for the 0/1/2 metric |
| Cells over long ranges too cramped to read | Too many timestamps and series, small step | Narrow range, reduce series, review step config |
| Cells vanish or gaps appear | No data, label change, source error, or retention | Inspect Query inspector/Explore; do not force missing to OK |
| Adjacent colored cells misread as continuous uptime | Discrete sample model read as duration intervals | Note per-sample semantics and check sampling |
| `min by(service)` stays green when instance vanishes | Instance dropped out of present series | Cross-check expected replicas and service discovery |
| `sum by(service)(up)` returns 3 yet panel shows DEGRADED | Wrong 0/1/2 mapping applied to target count | Rename metric/field and update classification rule |
| Sub-minute spikes invisible | Step too coarse or source samples infrequently | Zoom in, refine resolution, inspect logs/events |
| Data link opens logs at wrong time | Dashboard range differs from effective panel range | Verify actual From/To in Explore and event times |
| Trace not found | Wrong trace ID, sampling, retention, or permissions | Check ID, Tempo source, and timestamp |
| Saved mappings lost after redeploy | Provisioning overwrote UI edits | Update authoritative config file and verify sync |
| Viewer sees No data while editor sees data | Data source/tenant permissions, variable, or time range mismatch | Check organization, permissions, source, and filters |

## 16. Designing Readable, Safe, and Reproducible Dashboards

A Status history panel is useful only when viewers know **which state of which entity** they are seeing:

- **Title reflects the measurement:** “Scrape status — checkout targets” instead of “Service Health” if using only `up`.
- **Distinguishable row names:** service + instance/cluster or necessary target identifier. Avoid identical names across rows.
- **Consistent colors and text:** Scrape OK, Scrape failed, and Unknown must have clear legends/value mappings.
- **Accurate time context:** keep reasonable time ranges and avoid mixing live and Time-shifted data without clear notes.
- **Do not mask missing data:** separate null/No data from 0 and 1.
- **Control cardinality:** use variables/filters or meaningful aggregations instead of plotting every pod/instance system-wide.
- **Verified data links:** Explore links must pass accurate service, instance, environment, and time range without fabricating trace IDs.
- **Enforce permissions:** viewers see only authorized sources; dashboard variables are not an access control mechanism. Never place tokens/secrets in links.
- **Durable config:** with provisioning, edit the managed dashboard source and verify after rollout rather than relying on UI-only tweaks.
- **Separate alerting:** Status history supports observation; alert rules and notifications are separate configurations.

### 16.1. One Overview Panel and a Path to Details

When many targets exist, combine:

1. **Overview panel**: service-aggregated status with an explicitly stated rule.
2. **Detail panel**: per-instance status over time.
3. **Related metrics panel**: error rate and p95 latency to confirm request impact.
4. **Investigation links**: open logs/traces at exact timestamps and labels.

The goal is not maximizing cell count, but letting on-call engineers **move smoothly from “what was observed” to “which evidence verifies it”**.

## 17. Self-Check Questions

**Question 1.** Metric `up` returns 1, yet users report checkout returns HTTP 500. Is there a contradiction?

*Answer:* Not necessarily. `up=1` means Prometheus scraped the target successfully; application requests can still fail. Inspect error rate/logs/traces.

**Question 2.** Status history shows two red cells at 10:02 and 10:03 with a 1-minute query step. Can we state downtime lasted exactly 2 minutes?

*Answer:* No. Those are two failing **observation timestamps**. Exact start/end times between samples are unknown.

**Question 3.** Query `min by(service)(up)` returns 1. Is it certain that all expected replicas exist and are healthy?

*Answer:* No. It evaluates only targets/series present in data. A replica that vanished from discovery goes undetected; expected replicas and appropriate checks are required.

**Question 4.** Why can't a Status history panel fed by an Instant query show a 30-minute history?

*Answer:* Instant queries evaluate at a single timestamp; you need a Range query with multiple timestamps.

**Question 5.** Are `No data` and `up=0` identical?

*Answer:* No. `up=0` is an observed scrape failure for a monitored target; `No data` means no matching value/series was returned and has many other causes.

**Question 6.** Can Status history cell colors replace an alert rule?

*Answer:* No. Colors belong to the presentation layer; Alerting has separately configured evaluation schedules, conditions, states, and notifications.

**Question 7.** When should you use State timeline instead of Status history?

*Answer:* When focusing on **continuous state intervals/periods** and the data has sufficient continuous-time semantics or transition events; Status history fits when inspecting **values at individual observation points**.

## 18. Checklist and Summary

Before publishing a Status history panel, check:

1. **Semantics:** what does the state measure — scrape, probe, app state, SLO, or alert?
2. **Data shape:** does it have Time and matching numeric/string fields over time, or only an instant value?
3. **Granularity:** rows per instance, service, or cluster; does aggregation hide lost targets?
4. **Values:** are 0/1/2 mappings grounded in a verified metric contract rather than guessed?
5. **Missing samples:** are `No data`, null, and query errors separated from `DOWN`/`HEALTHY`?
6. **Cadence:** are scrape interval, query step, retention, and axis time settings aligned?
7. **Interpretation:** avoided inferring exact downtime duration solely from cell counts?
8. **Presentation:** are rows, labels, colors, tooltips, and legends readable even without color vision?
9. **Verification:** checked at least one cell's value and timestamp in Explore/Panel inspect?
10. **Investigation:** linked cleanly to matching service/time in Loki, Tempo, or detail dashboards if integrated?
11. **Permissions and storage:** data source permissions verified, panel Saved/reloaded, and provisioning config durable?
12. **Alerting:** panel display colors distinguished from alert rule states?

**Summary:** Status history visualizes a **sequence of states observed over time**: each entity sits on a row, and values at each evaluation render as colored, labeled cells. Its primary value is showing **when, which entity, and at which observation** a given state was returned. Using Status history properly means knowing how it differs from State timeline, clarifying that `up` is not application health, keeping 0 distinct from missing data, and verifying anomalous cells with metrics, logs, and traces before concluding incident root causes.
