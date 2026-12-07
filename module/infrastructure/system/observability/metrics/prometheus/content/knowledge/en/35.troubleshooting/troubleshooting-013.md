# Dashboard Differs From Query Results Due to Timestamp, Step, or Display Transformations

## 1. Scenario: Same Metric Yet Three Different Numbers

An operations team tracks request throughput with Prometheus and Grafana. In the Prometheus Expression browser, the query:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

returns roughly **120 requests/s** at the moment the on-call engineer checks. On the Grafana dashboard, the Time series panel displays only **110 requests/s** at its final point, while the Stat panel for the exact same metric shows **135 requests/s**. One engineer concludes "Grafana computes wrongly," while another suspects Prometheus is dropping samples.

Before changing any configuration, separate the **three distinct calculations actually running**:

- **Prometheus instant query:** evaluates an expression at a **single timestamp** (by default the request time, or an explicit `time` parameter).
- **Grafana Time series:** typically uses a **range query** spanning a sequence of evaluation timestamps from `start` to `end` spaced by `step`. The panel may plot a final point received at a **different** timestamp from the instant query.
- **Grafana Stat:** commonly receives range results and applies a **Reduce/Calculation** operation such as Last, Last not null, Mean, Max, or Total. The displayed statistic can be the final value, mean, or peak across the **sampled evaluation points** rather than a PromQL instant result.

Even when every view queries the exact same Prometheus instance, **differing evaluation times, steps, range windows, or transformations are enough to produce different results without any data loss**.

This lesson belongs to the **Troubleshooting** chapter in module `OBSERVABILITY_METRICS_PROMETHEUS`: operating Prometheus from its time-series data model and scraping/discovery/relabeling through PromQL, label design, recording/alerting rules, local TSDB, Grafana, performance, and cardinality. The topic focuses on how to **reproduce, prove, pinpoint, and fix** discrepancies between a dashboard and a comparison query.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Separate **scrape timestamp**, **PromQL evaluation timestamp**, **dashboard end time**, **query range step**, and **panel rendering timestamp**.
2. Compare Prometheus `/api/v1/query` against `/api/v1/query_range` on the same datasource/tenant and timestamps.
3. Explain why `$__interval`, `$__rate_interval`, Min interval/Min step, Max data points, and panel width alter executed queries.
4. Distinguish **PromQL range selector `[5m]`** from HTTP `query_range`/`step`: two kinds of "range" serving two different roles.
5. Identify lookback/staleness, sample age, counter resets, downsampling, and queries with too few samples.
6. Inspect Grafana transformations: Reduce, Filter, Join, Merge, Group by, Add field from calculation, Sort, and field overrides.
7. Explain how charts create misleading visuals via zero/null handling, units, decimals, stacking, y-axis scales, or missing data.
8. Investigate ratio errors, percentiles/histograms, and averages of ratios across differing aggregation stages.
9. Build a three-service lab (synthetic exporter, Prometheus, Grafana) to vary step, range, and panel calculations in a controlled way.
10. Produce evidence tables and runbooks for dashboard-mismatch incidents; establish guardrails for SLIs/SLOs/alerts without drawing false conclusions from screenshots.

### 1.2. Scope and Safety Conventions

- Metrics and values in example tables outside the lab are **illustrative figures**. Do not attribute them to any specific production system.
- Test requests target a sandbox Prometheus; never enable admin/lifecycle/remote-write receiver APIs on production for experiments.
- Do not paste URLs containing credentials, authorization headers, sensitive labels, or unauthorized tenant identifiers into tickets.
- Grafana UI controls can shift names or locations across versions; use **Query inspector / Explore and data frames** as proof instead of relying blindly on button placement.
- `SPECIAL_NOTE` was passed empty; there are no special instructions beyond the title and module scope.

## 2. Four "Clocks" to Align Before Any Comparison

### 2.1. A Metric Passes Through Different Timestamps

~~~mermaid
flowchart LR
    E["Application event"] --> X["Exporter /metrics"]
    X -->|"scraped at t_s"| P[("Prometheus TSDB")]
    P -->|"evaluated at t_e"| Q["PromQL API"]
    Q -->|"response timestamps"| G["Grafana data frame"]
    G -->|"Reduce / Transform / Draw"| V["Plotted point / displayed value"]
~~~

Timestamps involved:

| Symbol | Meaning | Determined by |
| --- | --- | --- |
| `t_event` | Actual event recorded | Application/exporter |
| `t_scrape` | Sample scraped/written by Prometheus (unless explicit timestamp exists) | Scrape scheduler |
| `t_eval` | Timestamp where the engine evaluates the PromQL expression | Instant query `time` or each range query step |
| `t_panel` | Time axis, pixel/last point, or panel Reduce operation | Grafana/dashboard/visualization |

For ordinary metrics, **Prometheus normally attaches timestamps at scrape time**, not at business event time. If an exporter supplies explicit timestamps and configuration permits them, the timestamp source may differ—verify in practice. Panel axes may display local browser timezones while API timestamps denote the exact same UTC instant.

### 2.2. Scrape Clock Does Not Equal Evaluation Clock

Example:

~~~text
Scrape interval: 15s
Scrape timestamps: 10:00:02, 10:00:17, 10:00:32, 10:00:47, 10:01:02

Range query step: 60s
Evaluation timestamps: 10:00:00, 10:01:00, 10:02:00, ...
~~~

An evaluation at **10:01:00** may use sample **10:00:47** for an instant vector; at **10:01:02**, the newest sample may be **10:01:02**. For counter rates, both evaluations also read the samples inside their respective `[5m]` windows. Thus identical query text can return different values at two evaluation timestamps only seconds apart.

### 2.3. `time()` Is Not a Sample's Timestamp

~~~promql
time()

timestamp(up{job="api"})

time() - timestamp(up{job="api"})
~~~

- `time()` returns the **expression evaluation timestamp** in Unix seconds.
- `timestamp(up)` returns the timestamp of the **selected sample** in the instant vector.
- Their difference estimates sample age at evaluation time; it does **not** measure business-event delivery time to the exporter unless the metric explicitly carries an event timestamp.

Inside a range query, `time()` takes a different value at each evaluation step.

### 2.4. Timezones Change Only How the Same Instant Is Displayed

~~~text
2026-12-06T03:00:00Z
= 2026-12-06 10:00:00 in Asia/Ho_Chi_Minh (UTC+07:00)
~~~

If Grafana's display timezone is Browser/local while the responder checks UTC timestamps via the API, x-axis labels differ by **7 hours** even though both point to the exact same instant. Convert all evidence to ISO 8601 UTC or Unix epoch. Regions observing DST can produce duplicate or skipped local hours on transition days without altering TSDB timestamps.

### 2.5. "Now" Always Moves

Two checks taken 20 seconds apart:

~~~text
10:00:00  Prometheus instant query query=... (default time now)
10:00:20  Grafana dashboard Last 1h → newer end=now
~~~

do not share the same end/evaluation time. Even with identical query text, additional scrapes may have landed in between. For reproducible checks, **freeze the timestamps** instead of switching between two live tabs.

## 3. Instant Queries vs Range Queries: Two Non-Equivalent Requests

### 3.1. Prometheus Instant Endpoint

~~~http
GET /api/v1/query?query=up&time=2026-12-06T03%3A00%3A00Z
~~~

At the chosen timestamp, Prometheus evaluates the entire expression **once**. Response `data.resultType` can be `vector`, `scalar`, `matrix`, or `string` depending on expression/API, returning matching samples. When `time` is omitted, the engine uses request/current runtime time.

### 3.2. Prometheus Range Endpoint

~~~http
GET /api/v1/query_range?query=up&start=...&end=...&step=60
~~~

The range endpoint evaluates the expression across timestamp steps `start, start+step, ...` up to `end` while steps remain within bounds. For an instant-vector expression evaluated across multiple timestamps, the response is normally `matrix` (each series holding multiple `values`).

**Important:** `query_range` does not mean "return every raw sample in TSDB," and `step` is not how Prometheus **writes** samples. It runs **repeated PromQL evaluations** at the spacing requested by the client.

### 3.3. PromQL Range Selectors Differ From HTTP Range

~~~promql
rate(http_requests_total[5m])
~~~

`[5m]` is the sample lookback window that **each evaluation** of `rate` reads backward from its evaluation timestamp. An HTTP request:

~~~text
start = 10:00:00
end   = 10:05:00
step  = 60s
query = rate(http_requests_total[5m])
~~~

evaluates at `10:00, 10:01, ... 10:05`, and **each point** reads samples spanning the prior 5 minutes relative to itself. `step=60` **does not change `[5m]` to 60 seconds**.

### 3.4. Comparison Table of Commonly Confused Parameters

| Component | Example | Effect |
| --- | --- | --- |
| `scrape_interval` | `15s` | Cadence at which samples enter TSDB |
| `evaluation_interval` | `30s` | Cadence for recording/alerting rules; not every UI query step |
| Instant query `time` | `2026-12-06T03:00:00Z` | Single evaluation timestamp |
| Range query `start`/`end` | Last 1h | Span of evaluations |
| Range query `step` | `30s` | Spacing between returned evaluations |
| PromQL range selector | `rate(x[5m])` | Sample window read at each evaluation |
| Grafana Max data points | `600` | Target point resolution requested for panel |
| Grafana `$__interval` | `30s` | Macro expanded from range/resolution/Min interval |
| Grafana `$__rate_interval` | `1m` or larger | Macro tailored to suitable windows for `rate`/`increase` |
| Stat reducer | `Last` / `Mean` | Reduction across data frame values received by panel |
| Unit/axis | requests/s, ms, % | Presentation/formatting; does not alter underlying data |

### 3.5. Identical Query Text With Different `step`

Suppose a gauge spikes to 100 for 20 seconds and drops back to 0:

~~~text
Time          10:00   10:00:20   10:00:40   10:01
Gauge value      0       100         0          0
~~~

A `10s`-step range query can catch the 100 spike; a `60s` step aligned on whole minutes may observe only `0` at both ends. This is **information loss from coarse evaluation sampling**, not missing raw samples in TSDB. Shifting start alignment can shift where 60s steps land and suddenly reveal the peak.

### 3.6. Plotted Points Are Not Always Raw Timestamps

A Time series panel renders points/lines between evaluation timestamps returned by the API. A Stat panel may compute Max/Mean over **those returned points**. If a coarse query step misses a spike, Stat(Max) misses that spike too—even though raw samples peaked earlier. To find the **raw gauge maximum over a window** at sample granularity, evaluate `max_over_time(gauge[1h])` at a controlled timestamp instead of assuming panel Max on downsampled points equals raw maximum.

## 4. Reconciling Two Results With a Reproducible Comparison

### 4.1. Seven Factors That Must Match

Before claiming "Grafana disagrees with Prometheus," verify:

1. **Datasource URL, datasource UID, tenant, Prometheus shard/replica, or global query tier** — do not confuse local Prometheus with a long-term backend.
2. **Expanded PromQL expression** — after Grafana expands macros and template variables.
3. **Evaluation time** or exact `start`/`end`/`step`.
4. **Query type** — Instant vs Range.
5. **Scrape/recording rule label context** — `job`, `instance`, `cluster`, `replica`.
6. **Response JSON** — `resultType`, actual `values`, and warnings/infos/errors.
7. **Grafana transformations + calculations + units + overrides** — post-response processing.

If any one factor differs, **you do not yet have proof the engine miscalculated**.

### 4.2. Query Inspector Is Evidence at the Network Boundary

On a Grafana panel (menu paths vary by version), open **Inspect → Query** or **Query inspector** to check:

- Exact query sent and expanded macros.
- Query mode `instant`/`range`.
- Requested `start`, `end`, `step`/`intervalMs`/`maxDataPoints`.
- Datasource UID/URL (inspect safely without copying credentials).
- Raw response/trace and warnings/errors.

**Panel editor text alone is insufficient:** an expression looking like `rate(x[$__rate_interval])` is not the final PromQL sent over the wire; macros expand differently as you adjust time ranges or panel width.

### 4.3. Freeze Time Instead of Comparing "Now" Across Two Tabs

Scenario example:

~~~text
Dashboard time range: 2026-12-06 03:00:00Z → 03:30:00Z
Panel step:             30s
Actual query:           sum(rate(http_requests_total[5m]))
Metric source:          same Prometheus / same tenant
Calculation:            Last not null
~~~

Replay Prometheus `/api/v1/query_range` using **those exact parameters**; compare response points against Grafana's **Table view before transformations**. If raw points already match, the divergence happens **after the API**, inside reducers, transforms, units, or rendering. If raw points diverge, check source/cache/HA/downsampling/time parameters first.

### 4.4. Audit Evidence Template

~~~text
Incident ID:
Compared at UTC:
Grafana version / panel URL (authorized internal access):
Grafana datasource UID / tenant / query backend:
Prometheus version / endpoint:
Panel query original:
Query inspector expanded PromQL:
Query mode instant/range:
HTTP start/end/step or time:
PromQL range selectors:
Actual response resultType + sample timestamps:
Panel transformations in order:
Panel reducer and field calculations:
Unit / decimals / axis scale / stacking / null handling:
Observed dashboard value:
Observed API value at same timestamp:
Conclusion: source/query/step/transform/render:
Owner, change/rollback, verification:
~~~

Record timestamps in UTC/epoch alongside source identity. Do not attach raw payloads carrying customer labels or secrets; keep only synthetic series or authorized extracts.

## 5. How Grafana Chooses `step` and Window Width

### 5.1. Panel Width Can Change the Executed Query

Grafana typically computes target spacing from **time range duration and display resolution / Max data points**. Example:

~~~text
Time range = 6 hours = 21,600 seconds
Max data points ≈ 600
Initial spacing ≈ 21,600 / 600 = 36 seconds
After rounding / min interval selection → step may become 1m
~~~

Final step depends on datasource plugin, Prometheus scrape settings, Grafana version, panel width, Min interval/Min step, and query limits. **Do not treat 36 seconds as guaranteed**: check actual `step` in Query inspector.

On the same dashboard:

- A 1,200 px wide Panel A may query more densely than a 300 px wide Panel B.
- Shrinking the browser window can increase `step`.
- Zooming into a 10-minute window can decrease `step`.
- Opening "Last 7 days" can pick a much larger step than "Last 15 minutes".

Therefore **screenshots of two panels sharing a query text are not a fair test** unless resolution is checked.

### 5.2. `$__interval` Is a Query Macro, Not Purely Visual

Suppose a panel uses:

~~~promql
sum(rate(http_requests_total[$__interval]))
~~~

When users alter the time range or panel width, Grafana expands `$__interval` differently. Executed queries may become:

~~~promql
sum(rate(http_requests_total[15s]))

sum(rate(http_requests_total[1m]))

sum(rate(http_requests_total[10m]))
~~~

These expressions are **not equivalent**, because the `rate()` averaging window changes. With a 15s scrape interval, `rate(x[15s])` may lack two samples due to phase jitter; widening to a long range turns it into `rate(x[10m])`, smoothing spikes. Using `$__interval` directly inside `rate()` is a very common source of mismatches.

### 5.3. `$__rate_interval` Is Designed for Counter Rates

In modern Grafana Prometheus datasources, `$__rate_interval` is engineered to be wide enough for `rate()`/`increase()` without shrinking below scrape intervals. A widely documented heuristic is:

\[
\text{rateInterval}
=\max(\text{query interval}+\text{scrape interval},\,4\times\text{scrape interval}).
\]

Here **scrape interval** relies on datasource config / Min step and version; Grafana does not automatically inspect each target's per-job `scrape_interval`. Always verify `$__rate_interval` in the **expanded query**, especially when scraped jobs run at differing cadences.

For a 15s scrape interval:

~~~text
4 × scrape interval = 60 seconds
If query interval = 15s → rate window usually not less than 60s
If query interval = 5m  → rate window may exceed 5 minutes
~~~

This **does not** turn Grafana into a separate mathematical source of truth. To compare against a fixed `rate(x[5m])` Prometheus query, inspect the **expanded query** instead of assuming `$__rate_interval` equals 5 minutes.

### 5.4. Min Interval, Min Step, and Scrape Interval Serve Distinct Roles

| Parameter | Role | Common misconception |
| --- | --- | --- |
| Prometheus `scrape_interval` | Job sample collection cadence | Thinking changing Grafana step speeds up scraping |
| Grafana Min interval | Minimum suggested resolution for query/chart depending on query/datasource | Setting it huge to "reduce load" and missing spikes |
| Grafana Prometheus Min step | Hints scrape interval for macros and minimum step per plugin | Setting 1m while job scrapes every 15s and comparing with `rate[1m]` |
| Max data points | Target number of points panel fetches/draws | Assuming it sets raw TSDB stored samples |
| Query range `step` | PromQL evaluation grid spacing | Thinking it alters TSDB retention |
| PromQL `[5m]` | Sample lookback window per evaluation | Confusing it with dashboard's 5m display range |

Depending on Grafana version, these controls live under datasource config, panel Query options, or query editor. Only the **actual values sent to Prometheus** count as decisive proof.

### 5.5. Why Grafana Time Series and Prometheus Graph Diverge on Zoom

Suppose two UIs pick different automatic resolutions:

~~~text
Grafana:          start=10:00, end=11:00, step=10s
Prometheus Graph: start=10:00, end=11:00, step=60s
Query:            max_over_time(queue_depth[1m])
~~~

Each evaluation computes the max over the preceding minute, yet the sets of evaluation timestamps differ. A 20-second spike falling **between** 60s evaluation points may sit inside one 1m window or slip depending on phase/alignment. Never claim every spike disappears blindly; **re-run with identical `start/end/step`** to verify.

### 5.6. Panel-Level Time Range Overrides and Time Shifts

A panel can override dashboard "Last 6h" to "Last 24h" or apply a "1w" time shift. Comparing:

~~~text
Dashboard global range: Last 6h
Panel override:          Last 24h
Panel time shift:        1w
~~~

produces completely different point sets and evaluation timestamps. Inspect panel Query options / Time range / Time shift rather than dashboard timezone alone. Time overrides interact with absolute ranges in version-specific ways—**Query inspector confirms**.

### 5.7. `start`/`end` Boundaries and Step Alignment

Two clients may align `start`/`end` to step boundaries for caching and stable axes:

~~~text
Client A: start=10:00:05, end=10:05:05, step=30s
Client B: start=10:00:00, end=10:05:00, step=30s
~~~

A mere 5-second shift can:

- Pull a brand-new scrape into A before B sees it.
- Drop an older sample out of A's window before B.
- Produce a different value at the "last point".
- Shift `rate` extrapolation slightly.

For volatile counters or fast-moving gauges, the gap can be noticeable. Never declare "backend inconsistency" while request timestamps differ.

## 6. Lookback, Staleness, and No-Data Make "Last" Confusing

### 6.1. Instant Selectors Pick Recent Samples Without Inventing New Ones

Prometheus instant-vector selectors pick the nearest sample prior to `t_eval` within lookback (commonly 5m by default if unconfigured), unless excluded by staleness semantics. When an exporter stops exposing metrics or a target vanishes:

- The last valid sample may still appear earlier inside the display range.
- Queries at the end of the range return an **empty vector**.
- Grafana `Last not null` may display an **old point** depending on data frame and panel calculation.

A Stat tile showing `85` via **Last not null** over a range does not prove the metric is currently healthy.

### 6.2. `Last` Differs From `Last not null`

Suppose a data frame contains:

~~~text
10:00  60
10:01  62
10:02  null
10:03  null
~~~

Reducer choices:

| Calculation | Example result | Meaning |
| --- | --- | --- |
| Last | May be null / no value | Final point has no value |
| Last not null | 62 | Most recent non-null value **in the data frame** |
| Mean | 61 (if averaging 60 and 62) | Arithmetic mean of non-null points depending on reducer |
| Max | 62 | Maximum value across returned points |
| Total | 122 | Sum of values in the data frame, not necessarily event count |

Do not treat this table as universal across every version/plugin: NaN/null handling and data frame semantics vary. Always check **Inspect → Data → Frame** and confirm the exact reducer. When using `Last not null`, pair it with freshness/age visibility so stale telemetry isn't masked.

### 6.3. `timestamp` and Sample Freshness

~~~promql
time() - timestamp(up{job="checkout-api"})

time() - timestamp(http_requests_total{job="checkout-api"})
~~~

These expressions measure **selected sample age** relative to evaluation time, not business-event latency. They expose ingest lag or staleness while selectors still find series; if selectors return completely empty, age expressions turn empty too—so pair them with **absence / expected inventory**.

### 6.4. Missing Samples Inside `rate()` Windows

~~~promql
rate(http_requests_total[1m])

count_over_time(http_requests_total[1m])
~~~

If only one sample falls inside a 1m window, `rate` normally produces no result. Grafana may show "No data" when zoomed in tightly, while instant `[5m]` has plenty of samples and returns clean numbers.

Do not paper over it with:

~~~promql
rate(http_requests_total[1m]) or vector(0)
~~~

unless you proved absence **truly means 0** in domain semantics. Insufficient samples is not 0 requests.

### 6.5. `up=0` Differs From Target Disappearance

~~~promql
up{job="checkout-api"} == 0

absent_over_time(up{job="checkout-api"}[10m])
~~~

`up=0` sees targets still in the scrape pool whose scrapes fail. If a target drops out of service discovery, its `up` series disappears; a panel configured to connect nulls can visually hide the dropout. Meanwhile, `absent_over_time` on a still-running Prometheus signals when the **whole job** loses data rather than automatically catching one missing instance in a multi-target job.

### 6.6. Staleness Cannot Be "Fixed" by Connecting Points

Grafana supports connecting null gaps, disconnected lines, zero fill, or span-null thresholds depending on plugin/version. Connecting a line across empty gaps makes charts **look continuous** without restoring missing Prometheus observations.

For SLIs, consider visualizing:

- Explicit gaps revealing telemetry loss.
- A companion line for `up` / freshness.
- "No data / Unknown" rather than `0` when monitoring degrades.
- Alerts covering scrape failures and expected source coverage.

Never use "Connect null values" as data recovery.

## 7. Counters, `rate()`, `increase()`, and Step Relationships

### 7.1. A Counter Is Not Requests/s

A cumulative counter:

~~~promql
http_requests_total{job="checkout-api"}
~~~

monotonically increases and resets on process restarts. For requests/s:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

To estimate request counts over the window:

~~~promql
sum by (job) (
  increase(http_requests_total{job="checkout-api"}[5m])
)
~~~

`increase(counter[5m])` approximates `rate(counter[5m]) * 300` with matching extrapolation and reset handling. Never compare **events over 5 minutes** directly with **events/s** expecting equality.

### 7.2. `rate` Is Evaluated at Every Step

Consider a counter experiencing a burst:

~~~text
10:00–10:04  10 requests/s
10:04–10:05  100 requests/s
10:05–10:09  10 requests/s
~~~

At the 10:05 evaluation:

- `rate(counter[1m])` sits near the 100 requests/s burst given sufficient, clean samples.
- `rate(counter[5m])` reflects the time-averaged rate over 5 minutes, far below 100.
- `rate(counter[10m])` smooths the burst even further.

When queries use `$__rate_interval`, Grafana changing the window is a **mathematical change**, not just changing point count.

### 7.3. Counter Resets and `irate()`

`irate()` computes per-second rate from only the last two samples inside the window, making it sensitive to short spikes and better suited to visual inspection than stable alerts/SLOs. Changing evaluation step can select different "final two" samples and amplify jumps compared to multi-sample `rate()`.

Do not compare:

~~~promql
irate(http_requests_total[5m])
~~~

against:

~~~promql
rate(http_requests_total[5m])
~~~

and blame Grafana or Prometheus for discrepancies. They are distinct functions. `rate()` handles counter resets automatically; when aggregating, always **take `rate` first, then `sum`**, avoiding `rate(sum(counter)[5m:])` which mixes resets and series identities incorrectly.

### 7.4. Subqueries `[range:resolution]` Add Another Evaluation Cadence

~~~promql
max_over_time(
  sum(rate(http_requests_total[5m]))[1h:30s]
)
~~~

At every outer evaluation, the inner subquery evaluates `sum(rate(...[5m]))` over 1 hour at 30s steps, then takes the maximum. Changing `[1h:30s]` to `[1h:5m]` can skip intermediate peaks; changing outer HTTP `step` changes the set of outer timestamps.

Track **three distinct sizes**:

1. Inner function window `[5m]`.
2. Subquery range/resolution `[1h:30s]`.
3. HTTP `query_range` `start/end/step`.

These layers do not synchronize automatically just because the panel shows "Last 1h".

### 7.5. `@` and `offset` Pin or Shift Query Time

~~~promql
http_requests_total offset 1h

http_requests_total @ 1735689600
~~~

`offset` shifts selector lookback backward; `@` pins a selector to an explicit Unix timestamp (where supported by your Prometheus version). A panel comparing an expression containing `offset` against an unshifted expression naturally shows historical values. Never overlook modifiers in expanded PromQL or Grafana panel Time shift.

### 7.6. Capturing True Peaks or Counts Consistently

Given a gauge:

~~~promql
max_over_time(demo_queue_depth{service="alpha"}[1h])
~~~

computes the maximum **over samples in the range** at a single evaluation timestamp. If a panel applies Stat Max over a `step=10m` range query, Max sees only the maximum **of returned points** unless the expression itself preserves peaks via windowing/rules. Both values can differ. Choose the metric matching your goal: **peak over raw samples**, **mean of evaluation points**, or **time-weighted average** are not interchangeable.

## 8. Grafana Transformations: Same Response, Different Output

### 8.1. Pinpoint Where Calculations Happen

~~~mermaid
flowchart LR
    QUERY["PromQL expression"] --> API["Prometheus API response"]
    API --> FRAME["Grafana data frame"]
    FRAME --> TRANS["Panel transformations"]
    TRANS --> RED["Calculations / Reduce"]
    RED --> DISP["Units, overrides, axes, drawing"]
~~~

**PromQL** executes in the query engine; Grafana **Transformations** and many **Field calculations** run after the datasource returns data frames. Depending on plugin/engine, some transforms run backend-side or frontend-side. The critical check is not execution location, but **whether the input API response and post-transform output match**.

### 8.2. Time Series vs Stat Sharing Identical PromQL

Suppose a range query returns five points:

| Timestamp UTC | Requests/s |
| --- | ---: |
| 10:00 | 80 |
| 10:01 | 120 |
| 10:02 | 100 |
| 10:03 | 160 |
| 10:04 | 90 |

A Time series panel plots **five points**. A Stat panel can show:

| Calculation | Result |
| --- | ---: |
| Last | 90 |
| Max | 160 |
| Min | 80 |
| Mean (arithmetic across the five points) | 110 |
| Total (sum of the five values) | 550 |

**"Total = 550" does not mean 550 HTTP requests occurred**: it merely adds five requests/s samples at five evaluation points. To measure requests over 5 minutes, use proper Counter semantics such as `increase(counter[5m])` at one timestamp or proper integration across non-overlapping windows.

### 8.3. Where Should Reduction Live?

Compare two approaches:

~~~promql
# PromQL returns a time series of total RPS.
sum(rate(http_requests_total[5m]))
~~~

followed by Stat Reduce Max across range-query points.

Versus:

~~~promql
# At one evaluation timestamp, compute max RPS
# across a 1h subquery at 30s resolution.
max_over_time(
  sum(rate(http_requests_total[5m]))[1h:30s]
)
~~~

Results can diverge because:

- Stat reducer sees only **points returned by the range query**.
- The subquery uses its own resolution and lookback window.
- Outer evaluation time may differ from the final point.
- Lookback/staleness and rule/source coverage also differ.

If the operational requirement is "peak RPS in one hour at 30s resolution," define it explicitly in the **PromQL/query layer** and test it rather than depending implicitly on panel width.

### 8.4. `Reduce`, `Merge`, `Join`, and `Group by` Transformations

| Common transformation | What it can do | Risk relative to PromQL |
| --- | --- | --- |
| Reduce | Collapses series into Last/Mean/Max/Total/Count | Value is no longer the sample at `t_eval` |
| Filter fields by name | Keeps only selected series/fields | Series appear "missing" after API |
| Join by field/time | Merges frames by timestamp/labels | Drops rows when timestamps don't match, depending on join type |
| Merge series/tables | Combines records or frames | Duplicates/merges fields if keys aren't unique |
| Group by | Aggregates fields by groups | Semantics differ from `sum by()` on differing rows/points |
| Add field from calculation | Derives ratios, sums, or binary ops | Easy to divide wrong denominators or mix timeframes |
| Labels to fields | Extracts series labels into columns | Series split/merge by keys and subsequent transforms |
| Organize/Sort | Reorders or hides fields | "Last row" may no longer be newest timestamp if re-sorted |

Exact names and behavior vary by Grafana version and visualization plugin. Panels often chain **multiple ordered transformations**; changing their order changes outcomes (Filter before Join vs Join before Reduce vs Group by before calculation).

### 8.5. Joining by Timestamp Can Drop Valid Data

Suppose Query A returns:

~~~text
t=10:00:00  A=5
t=10:01:00  A=8
~~~

and Query B returns:

~~~text
t=10:00:30  B=2
t=10:01:30  B=3
~~~

If Grafana performs a join **requiring equal timestamps**, zero rows may survive. That does not prove metric B is missing in Prometheus. Check exact timestamps, outer/inner join mode, and alignment.

**Never join by "nearest timestamp" to compute SLOs** without tight explicit time-tolerance rules; doing so pairs a numerator from one minute with a denominator from another.

### 8.6. Ratio Transformations Differ From PromQL Vector Matching

Given two queries:

~~~promql
# A: errors/s by service
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)

# B: total requests/s by service
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

If you add Grafana "Add field from calculation: A/B", verify:

- Are series paired **by `service` + timestamp** or merely by field/row position?
- Are services with zero errors dropped or coerced to zero improperly?
- Do A and B share exact `start/end/step/window`?
- How are missing or zero denominators handled?
- Do panel fields preserve exact `service`/`cluster` labels?

Usually it is far cleaner to define ratios in PromQL directly:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Prometheus vector matching then pairs label sets deterministically (still verify labels and zero denominators). Keep Grafana transforms strictly for presentation wherever possible.

### 8.7. When Panels Display Multiple Fields With the "Same Name"

Time series may carry multiple label sets:

~~~text
{service="checkout",instance="a"} 40
{service="checkout",instance="b"} 60
~~~

Setting `Legend: service` causes both lines to appear under display name "checkout", looking duplicated or overwritten. Prometheus still returned **two distinct series**. Inspect full labels in Inspect Data rather than treating legend aliases as series identity.

## 9. Field Overrides, Units, Null Handling, and Rendering Pitfalls

### 9.1. Unit Conversion Does Not Mutate Underlying Values

Suppose Prometheus returns:

~~~text
http_request_duration_seconds_sum / count = 0.325 seconds
~~~

With Grafana unit **milliseconds (ms)**, the panel shows **325 ms**. With **seconds**, it shows **0.325 s**. Different digits, identical physical quantity.

For ratios:

~~~text
PromQL result = 0.042
Display unit "Percent (0.0-1.0)" → 4.2%
Display unit "Percent (0-100)"   → 0.042%
~~~

Never multiply by 100 in PromQL **and** pick the 0–1 auto-scaling unit. Standardize a contract—either fractions `[0, 1]` or percentages `[0, 100]`—and align units accordingly.

### 9.2. Decimals and Rounding Hide Small Differences

Grafana can format:

~~~text
Raw:       0.9996
Displayed: 1.00  (two decimal places)
~~~

An alert threshold at `0.9995` may trip even while a Stat tile reads `1.00`. For SLO checks, inspect **raw response precision** and actual thresholds rather than rounded screenshot numbers.

### 9.3. Y-Axis Bounds, Log Scales, and Clipping

Fixing y-axis min=0/max=100 clips values at 120; log scales stretch or compress variance visually; dual axes create spurious visual correlations. These are **display** differences, not PromQL differences.

During diagnosis:

1. Temporarily disable stacking, area fill, and transforms on a sandbox panel copy.
2. Switch to linear scale and auto y-axis.
3. Verify raw sample values/timestamps in Inspect Data.
4. Restore reviewed styling only after raw numbers align.

### 9.4. Stacking Is Not Engine Aggregation

If `alpha=20` and `beta=2` are rendered stacked, beta's top edge sits at **22** on the y-axis even though beta's raw value remains **2**. Hovering poorly or reading the top curve leads people to report "beta is 22". Turn off stacking or verify Inspect Data. Only **`sum by()` in PromQL** provides trustworthy aggregation for alerts/SLIs.

### 9.5. "Null as Zero" Can Make Outages Look Like Fast Performance

Suppose p95 latency vanishes because histogram series were dropped or targets went DOWN. Configuring null → **0 ms** makes dashboards show "0 ms latency" right when telemetry vanished, artificially boosting SLOs.

Instead:

- Leave missing telemetry as No data or Missing/Unknown.
- Plot `up` source health and expected population alongside metrics.
- Fill zeros only if the metric contract proves absence strictly means zero.
- Never use Grafana field overrides to "repair" missing TSDB data.

### 9.6. Stat `Show: All values` vs `Calculate`

Depending on configuration, a Stat panel can display **multiple fields/rows** or one reduced number:

~~~text
Time series result: alpha requests/s, beta requests/s
Stat Show All values:    two values or multiple items
Stat Calculate Last:     one value per field
Stat Transform Reduce:   can summarize across rows before rendering
~~~

If one panel displays `22` while another displays `alpha=20, beta=2`, verify whether it used PromQL `sum` or post-API Reduce/Merge. "Stat is always an instant query" is a false assumption.

### 9.7. Threshold Colors, Value Mappings, and Display Names

Red/yellow/green thresholds, mappings like `0 → OK`, display name templates, and regex field overrides alter **interpretation** without altering numeric API outputs. A mapping can label `0` as "Healthy" when `0` actually signals failure, or a loose override regex can attach millisecond units to counts.

During incidents, log raw numeric value, mapped label, and rule threshold separately. Never cite threshold color or mapped text as proof of what Prometheus returned.

## 10. Histograms, Percentiles, and SLIs: Do Not Confuse Aggregations

### 10.1. Computing p95 Latency With Classic Histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

`histogram_quantile` estimates quantiles from classic bucket counters; accuracy is bounded by bucket widths and distribution shape. Dropping `le` removes required bucket structure. Varying `rate(...[5m])` vs `rate(...[$__rate_interval])` changes p95 as you zoom.

Native histograms use version-supported syntax such as `histogram_quantile(0.95, sum by (service) (rate(native_histogram_metric[5m])))`; never assume native histograms expose `_bucket` and `le` like classic histograms.

### 10.2. Averaging Per-Instance p95 Is Usually Wrong

Suppose:

~~~text
instance a: 100 requests, p95 100 ms
instance b: 900 requests, p95 500 ms
~~~

Averaging the two p95 values (`300 ms`) is **not** the global p95. Percentiles are not additive or linear like counters, nor does traffic weighting alone fix an average-of-quantiles. Aggregate **bucket rates/distributions first**, then apply `histogram_quantile` across the combined distribution.

Applying Grafana Transform Mean across `p95_a`/`p95_b` produces **mean of percentiles**, not a global distribution quantile.

### 10.3. Averaging Error Ratios Fails Under Uneven Traffic

| Service | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Alpha | 100 | 10 | 10% |
| Beta | 900 | 9 | 1% |
| Global system | 1,000 | 19 | **1.9%** |

An unweighted mean `(10% + 1%) / 2 = 5.5%` is wrong. Aggregate globally instead:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Provided numerator and denominator share the **exact same data scope and window**, this gives the true traffic-weighted error ratio. Still guard against missing numerator series and `denominator > 0`.

### 10.4. Range Query + Stat Mean Differs From Total-Traffic Ratio

Suppose error ratios across two minutes are:

~~~text
10:00  ratio=50%, total traffic=2 requests
10:01  ratio=1%,  total traffic=1,000 requests
~~~

Grafana Stat Mean across those two ratio points yields **25.5%**. The true error ratio across both minutes combined is roughly **1.1%** (1 error in 2 requests plus 10 errors in 1,000 requests). They measure different quantities; to get the **error ratio across the full time range**, sum numerator and denominator over the whole range rather than averaging unweighted ratio points.

### 10.5. Mixing Gaps and Smoothing Rules

One dashboard might read 1m recording rules while a panel queries raw histograms every 15s. Even if both labels say "p95":

- The recording rule may pre-sum across different label sets.
- The rule runs only once per minute.
- Missed rule evaluations leave gaps diverging from later raw queries.
- Recorded metrics can go stale when rule output drops.
- Raw queries compute 5m windows ending at different evaluation points.

Do not bridge two incompatible series with transforms. When reconciling, evaluate **the exact underlying rule expression** at the recording timestamps and check rule evaluation health.

## 11. Beyond Panels: Datasources, Backends, and History Can Also Differ

### 11.1. "Same Metric Name" Does Not Mean Same Dataset

~~~text
Grafana datasource A → local Prometheus instance 1
Grafana datasource B → global query / HA dedup tier
Grafana datasource C → long-term remote storage
~~~

All three may carry `service="checkout"`, yet:

- Local instance 1 scrapes only one target subset or holds shorter retention.
- The global tier merges clusters/shards and dedups HA replicas.
- Long-term backends may enforce tenant partitions, compaction, downsampling, or remote-write lag.

If Query inspector points to a different datasource, **never** accuse Grafana rendering before verifying the **backend dataset**.

### 11.2. HA Replicas and Double Counting

Two Prometheus replicas scraping one logical target produce two series differing by `replica`:

~~~text
http_requests_total{job="checkout",replica="a"} 1000
http_requests_total{job="checkout",replica="b"} 1000
~~~

An HA-aware global query tier can **dedup** them, whereas querying raw metrics with `sum` double counts. `sum without(replica)` **still adds both replicas**; it does not deduplicate. Do not blame a 2x discrepancy on Grafana just because both panels name the same metric.

### 11.3. Downsampling, Compaction, and Very Long Ranges

Some long-term backends (not a built-in Prometheus local TSDB mechanism) store downsampled data or automatically pick resolution by range/step. Asking for Last 90 days can differ from Last 1h:

- Resolution differs from 1h views.
- Short spikes smooth out in downsampled blocks.
- Queries hitting raw blocks diverge from queries hitting pre-aggregated blocks.
- Storage tiers maintain differing retention for raw vs aggregated data.

Verify product-specific flags, Query inspector parameters, resolution settings, and retention policy. Never assume every Prometheus-compatible backend downsamples identically.

### 11.4. Caching and Refresh Intervals

Grafana and query proxies/backends can cache identical range query results. One viewer watching a 5m Auto-refresh dashboard vs another running live instant queries against Prometheus can observe offsets matching **refresh timing** or cache TTLs.

To verify:

1. Record dashboard Last refresh time and time range.
2. Check query headers/cache flags where available.
3. Freeze an identical absolute range for comparison.
4. Refresh the panel once cleanly without invalidating global production caches.
5. If historical windows still diverge, check ingestion, compaction, or retention.

Do not declare "Grafana caches for 30 seconds" without configuration or HTTP response evidence.

### 11.5. Remote Write Lag Looks Like Missing Tail Points

Local Prometheus holds a sample at 10:00:05 while the remote store ingests it seconds or minutes later due to queue backpressure. Querying identical ranges shows:

~~~text
Local Prometheus:  newest sample present
Remote backend:    newest sample temporarily absent
~~~

This is a **data availability** gap, not an evaluation step difference. Inspect remote-write health/lag, receiver tenant/permissions, dropped/out-of-order errors, and query scopes. Never inflate `$__rate_interval` indefinitely to mask ingest lag.

### 11.6. Recording Rules Do Not Backfill Pre-Deploy History

A raw query panel:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

may have history from yesterday, while a recorded panel:

~~~promql
job:http_requests:rate5m
~~~

starts recording only when the rule begins evaluating, **with zero automatic historical backfill**. Across Last 24h, one panel shows gaps or shifted Means even though current values match. Inspect `/api/v1/rules` and source samples.

### 11.7. Tenants, Permissions, and Query Gateways

A datasource token scoped to tenant A hides tenant B series, while another token aggregates both. Never alter Grafana permissions or tenant headers just to "make numbers match" across intentional security boundaries. During triage:

- Compare strictly within **authorized data scopes**.
- Use synthetic metrics for cross-tenant negative tests.
- Never place real credentials in commands or tickets.
- Classify policy-driven gaps as **differing query scope**, not engine bugs.

### 11.8. Deployments Can Redefine Metric Contracts

If `http_requests_total` included health checks before a deploy and excluded them afterward, 24h historical data follows the old contract while live queries follow the new contract. Even with fixed `start/end/step`, the numbers describe **two populations**. Check metric contracts, deploy timestamps, relabeling, and release notes instead of blaming Grafana.

## 12. Decision Tree: From Panel Discrepancy to Proven Cause

### 12.1. Follow Data Source → Data Frame → Visualization

~~~mermaid
flowchart TD
    A["Dashboard differs from API result"] --> B{"Same backend/tenant and expanded PromQL?"}
    B -->|"No"| SRC["Fix source/query scope comparison first"]
    B -->|"Yes"| C{"Same instant/range, timestamps, step, window?"}
    C -->|"No"| TIME["Lock time + macros + step; replay"]
    C -->|"Yes"| D{"Raw API response JSON identical?"}
    D -->|"No"| BACK["Backend/cache/HA/remote/downsampling/warnings"]
    D -->|"Yes"| E{"Grafana Inspect data pre/post transforms match?"}
    E -->|"No"| TR["Reduce/Join/Group/calculation order"]
    E -->|"Yes"| VIS["Units/precision/axis/stack/null/view options"]
    SRC --> DONE["Evidence + fix + regression"]
    TIME --> DONE
    BACK --> DONE
    TR --> DONE
    VIS --> DONE
~~~

**Note:** comparing two screenshots alone never tells you which branch applies. The decisive proof lies in **request parameters and raw data** at the query boundary.

### 12.2. Four Questions for the First 5 Minutes

1. What exact **expanded PromQL** did Grafana send, and to which datasource/tenant?
2. Did Grafana send an **instant or range query**, with which `time` or `start/end/step`?
3. Do API response values/timestamps **match** Grafana Inspect Data before transforms?
4. If yes, how did the panel **Reduce, Join, Stack, convert units, fill nulls, or round** them?

Answering all four usually pinpoints the offending layer without restarting Prometheus.

### 12.3. Quick Diagnostic Lookup by Symptom

| Symptom | First suspect | Differentiating check |
| --- | --- | --- |
| Differs only on zoom in/out | `$__interval`/`$__rate_interval` changing, different step | Inspect expanded PromQL and step at each zoom |
| Differs only at chart right edge | End time/alignment/last point/staleness | Freeze UTC evaluation time, compare final sample |
| Grafana Stat differs from Time series | Reduce Last/Mean/Max/Total | Inspect Data + Stat calculation |
| RPS differs by exact 60x | requests/s vs requests/min or `rate` vs `increase` | Unit + query function/window |
| Ratio differs by 100x | Percent(0–1) vs Percent(0–100) or double `*100` | Raw ratio vs unit |
| Global p95 differs from mean pod p95 | Invalid percentile averaging | Sum buckets before `histogram_quantile` |
| Differs only on smaller panels | Max data points / step | Force identical step/API and compare |
| Spike "vanishes" in Last 7d | Coarse step / downsampling | Query narrow raw range, fixed step, or `max_over_time` |
| Stat keeps value when exporter DOWN | `Last not null` over long range | Check `up`, sample age, final field |
| Panel shows 0 during missed scrapes | Null-as-zero / value mappings | Inspect raw nulls / missing data |
| Grafana "No data" yet Prometheus works | Wrong datasource/tenant/range/step/query | Inspect request fields |
| Dashboard shows 2x local Prometheus | HA replicas or stacking | `replica` label and backend dedup |
| Local has today, remote misses tail | Remote write lag / retention | Compare latest sample timestamp per backend |
| Today's "Now" differs from history | New scrape/recording rule/metric contract | Freeze time, inspect source labels |
| Joined tables yield empty rows | Mismatched timestamp/label join keys | Inspect pre/post join frames |
| Lines look different yet tooltips match | Axis, stacking, min/max, interpolation | Strip render options on panel clone |
| Counter rate empty when zoomed in | Window too short (< 2 samples) | Check `count_over_time` and scrape interval |
| Vanishes only with dashboard filter | Variable/matcher value mismatch | Expanded query + safely scoped bare selector |
| Stat Mean disagrees with range SLI | Mean of unweighted ratios | Summed numerator/denominator contract |
| Displays 325 instead of 0.325 | Milliseconds vs seconds unit | Raw value + unit config |

### 12.4. Common "Quick Fixes" That Worsen Diagnosis

- **Increasing retention** for a timezone mismatch → unrelated.
- **Lowering scrape interval** for a Stat Mean vs Last difference → wastes resources without fixing calculations.
- **Enabling Connect nulls** on stale series → conceals telemetry outages.
- **Adding `or vector(0)`** to silence No data → turns blind spots into fake zeros.
- **Widening datasource/tenant scope** so two panels match → risks breaking isolation.
- **Deleting caches or TSDB blocks** before replaying queries → destroys evidence and data.
- **Setting huge Max data points** on high-cardinality production → heavy queries, OOM/timeouts.
- **Multiplying by 100** in PromQL while unit is Percent(0–1) → double conversion.
- **Summing HA replicas** to match stacked height → double counting.
- **Comparing average p95** instead of aggregated buckets → breaks SLI semantics.

Always test changes on a cloned sandbox panel and preserve baseline queries/responses.

## 13. Exact API Reconciliation Workflow With `curl`

### 13.1. Pick a Fixed Timestamp

Suppose comparing at:

~~~text
Evaluation timestamp = 2026-12-06T03:30:00Z
Query = sum(rate(demo_http_requests_total[1m]))
~~~

HTTP request:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=sum(rate(demo_http_requests_total[1m]))' \
  --data-urlencode 'time=2026-12-06T03:30:00Z'
~~~

If your current clock or lab run does not span that timestamp, the response may be empty—this is a **request structure example**, not a magic date guaranteed to contain samples. Pick a timestamp inside your actual lab interval.

### 13.2. Pin Both Range and Step

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(demo_http_requests_total[1m]))' \
  --data-urlencode 'start=2026-12-06T03:20:00Z' \
  --data-urlencode 'end=2026-12-06T03:30:00Z' \
  --data-urlencode 'step=30s'
~~~

To replay a real incident, copy the **exact timestamps and step** from Query inspector instead of example dates. APIs enforce sample/timeout limits based on server config; never run multi-day millisecond-step range queries on production.

### 13.3. Inspect Timestamps and Values Directly

Example response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1796527200, "20"],
          [1796527230, "21"]
        ]
      }
    ]
  }
}
~~~

Timestamps and values merely illustrate format, not confirmed lab output. Compare every `[Unix_timestamp, sample_value]` tuple directly against Grafana Inspect Data rather than comparing post-transform positions. Responses may carry `warnings`/`infos` outside `data` as well as HTTP errors—read them whenever mixed histograms or partial backend responses appear.

### 13.4. Replay From Grafana Query Inspector

On the panel:

1. Open Query inspector / Inspect Query and copy the **expanded query** (strip credentials).
2. Record `start/end/step` or `time`.
3. Record datasource UID, query mode, and any time override.
4. Use `curl` against the **same backend** (per authorization) to replay parameters.
5. Compare raw JSON against Inspect Data **before transformations**.
6. Re-enable transformations one at a time to locate the first divergence step.
7. Check Field calculations, units, and render options last.

If Grafana routes through a query proxy enforcing separate auth, tenant headers, or caching, direct `curl` against Prometheus may **not be equivalent**. If you lack permission to replay under that token/tenant, note the limitation and ask the datasource owner to test instead of bypassing policy.

### 13.5. Distinguish Numeric 0 From an Empty Vector

~~~promql
demo_queue_depth{service="alpha"}

count_over_time(demo_queue_depth{service="alpha"}[5m])

time() - timestamp(demo_queue_depth{service="alpha"})
~~~

With sample value `0`, the selector emits a vector element with **value `0`**; when the metric does not exist, it returns an **empty vector**, and `count_over_time` is empty too. Never convert empty to zero merely to make dashboards look neat.

## 14. Docker Compose Lab: Same Data Viewed Differently by Prometheus and Grafana

### 14.1. Goal and Boundaries

Lab topology:

~~~mermaid
flowchart LR
    E["Synthetic exporter<br/>Counters + spike Gauge"] -->|"5s scrape"| P["Prometheus TSDB"]
    P -->|"instant / query_range"| C["curl API client"]
    P -->|"datasource proxy"| G["Grafana"]
    G --> X["Time series / Stat / Transform / Unit"]
~~~

Learners can vary `step`, time range, `rate()` expression, Stat calculation, and stacking across **the exact same dataset**. A synthetic exporter exposes:

- Counter `demo_http_requests_total{service="alpha",code="200"}` incrementing ~20/s.
- Counter `demo_http_requests_total{service="alpha",code="500"}` incrementing ~1/s.
- Counter `demo_http_requests_total{service="beta",code="200"}` incrementing ~2/s.
- Counter `demo_http_requests_total{service="beta",code="500"}` incrementing ~1/s.
- Gauge `demo_queue_depth{service="alpha"}` alternating between `0` and short `120` spikes.
- Gauge `demo_queue_depth{service="beta"}` constant at `10`.

All data is **synthetic**. Counters advance off monotonic wall clocks rounded to integers with no real traffic; rates over short windows wobble slightly around theoretical rates. Restarting the exporter resets Counters, which `rate` handles cleanly. A 5-second scrape makes lab changes easy to see, **not recommended as a default for production**.

**Warning:** never run this lab on production hosts, connect Grafana to production datasources, or deploy unpinned `latest` tags in production. Ports bind to `127.0.0.1`, and Grafana uses **sandbox-only credentials**.

### 14.2. Directory Layout

~~~text
grafana-query-diff-lab/
  compose.yaml
  exporter.py
  prometheus.yml
  grafana/
    datasources.yml
~~~

No production API changes, business events, or external scripts are required. Learners save these files in a fresh local lab directory. **All code blocks are instructional documentation only**—do not execute them or create extra files outside the assigned Markdown deliverables.

### 14.3. File `exporter.py` — Clock-Driven Counters and Spike Gauge

~~~python
import math
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

START = time.monotonic()
PORT = int(os.environ.get("PORT", "8080"))


def exposition():
    elapsed = max(0.0, time.monotonic() - START)
    # Monotonic counter within one process.
    # beta 500 is set to 1 event/s to demonstrate
    # weighted vs unweighted ratio differences.
    counters = [
        ("alpha", "200", 20.0),
        ("alpha", "500", 1.0),
        ("beta", "200", 2.0),
        ("beta", "500", 1.0),
    ]

    lines = [
        "# HELP demo_http_requests_total Synthetic HTTP requests.",
        "# TYPE demo_http_requests_total counter",
    ]
    for service, code, rate in counters:
        value = math.floor(elapsed * rate)
        lines.append(
            f'demo_http_requests_total{{service="{service}",code="{code}"}} '
            f"{value}"
        )

    # 120s cycle; alpha spikes to 120 only during a 20s window.
    phase = (math.floor(elapsed / 20.0) % 6)
    alpha_depth = 120 if phase == 3 else 0
    lines.extend(
        [
            "# HELP demo_queue_depth Synthetic queue depth.",
            "# TYPE demo_queue_depth gauge",
            f'demo_queue_depth{{service="alpha"}} {alpha_depth}',
            'demo_queue_depth{service="beta"} 10',
            "# HELP demo_exporter_uptime_seconds Synthetic uptime.",
            "# TYPE demo_exporter_uptime_seconds gauge",
            f"demo_exporter_uptime_seconds {elapsed:.3f}",
        ]
    )
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/metrics":
            body = exposition().encode("utf-8")
            self.send_response(200)
            self.send_header(
                "Content-Type", "text/plain; version=0.0.4; charset=utf-8"
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if route == "/healthz":
            body = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404)


if __name__ == "__main__":
    print(f"Exporter started port={PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
~~~

**Semantic notes:** using `elapsed` simulates non-negative monotonic Counters that reset on restart by design. `demo_queue_depth` is a Gauge, not a Counter—do not apply `rate()` to it to compute request rates. If containers stall or scrapes slip, spike samples may be missed; verify `up` before blaming query `step`.

### 14.4. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  scrape_timeout: 3s
  evaluation_interval: 5s

scrape_configs:
  - job_name: synthetic-app
    static_configs:
      - targets: ["exporter:8080"]
        labels:
          environment: lab
~~~

No remote write, recording rules, or metric relabeling is enabled; Prometheus preserves all lab metric names cleanly in one datasource. `job` and `instance` are attached during scraping; `service`/`code` originate from the exporter.

### 14.5. File `grafana/datasources.yml`

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 5s
~~~

`url` is resolved by the **Grafana container backend** over the Docker Compose network, not your laptop browser. `timeInterval: 5s` hints the expected scrape interval for Grafana's Prometheus macro/range logic; it does not modify real scraping in `prometheus.yml`.

### 14.6. File `compose.yaml`

~~~yaml
services:
  exporter:
    image: python:3.12-alpine
    command: ["python", "/app/exporter.py"]
    environment:
      PORT: "8080"
    volumes:
      - ./exporter.py:/app/exporter.py:ro
    networks: [lab-net]
    ports:
      - "127.0.0.1:18080:8080"

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=6h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    networks: [lab-net]
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - exporter

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_USER: labadmin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_AUTH_ANONYMOUS_ENABLED: "false"
    volumes:
      - ./grafana/datasources.yml:/etc/grafana/provisioning/datasources/datasources.yml:ro
      - grafana-data:/var/lib/grafana
    networks: [lab-net]
    ports:
      - "127.0.0.1:13000:3000"
    depends_on:
      - prometheus

networks:
  lab-net: {}

volumes:
  prometheus-data: {}
  grafana-data: {}
~~~

**These credentials are strictly for loopback-bound local labs.** Never reuse them or commit production passwords. In production, pin image tags/digests, manage secrets securely, enforce TLS/SSO/RBAC, and configure network policies; `depends_on` controls startup order only, not service readiness.

### 14.7. Validate Config and Start

~~~bash
# Inside the grafana-query-diff-lab directory.
docker compose config

docker compose run --rm --no-deps \
  --entrypoint /bin/promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose up -d
docker compose ps
docker compose logs --tail=40 prometheus
docker compose logs --tail=40 grafana
~~~

Host endpoints:

| Application | Host address |
| --- | --- |
| Exporter raw `/metrics` | `http://127.0.0.1:18080/metrics` |
| Prometheus UI/API | `http://127.0.0.1:19090` |
| Grafana UI | `http://127.0.0.1:13000` |

Sign in to Grafana with `labadmin` / `lab-only-change-me` on your test machine. The provisioned datasource is named **Prometheus-Lab**. UI navigation menus may differ by Grafana version.

### 14.8. Confirm Data Exists Before Comparing Dashboards

~~~bash
curl --fail --silent --show-error \
  'http://127.0.0.1:18080/metrics'

curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="synthetic-app"}'
~~~

Expect `up=1` after one scrape and six synthetic series from `/metrics` (four Counter label sets, two queue gauges) plus `demo_exporter_uptime_seconds`. If `up=0`, inspect targets/logs/network first; comparing Grafana beforehand is meaningless.

### 14.9. Choose Minimum Observation Duration

The exporter cycles its Gauge every **120 seconds** with a 20-second spike. To span multiple cycles, let the lab run long enough for at least **two or three full cycles** and pick a historical absolute range. During the first few seconds after startup, `rate()[1m]` needs enough samples; do not treat an initial empty vector as an error.

On Windows PowerShell, `curl` examples here assume Bash/Unix curl flags; run from a Bash-compatible shell or invoke `curl.exe` / `Invoke-WebRequest` with matching syntax rather than mixing the PowerShell `curl` alias with Unix `curl` flags.

### 14.10. Experiment A — Instant Query RPS

In Prometheus or Grafana Explore (Instant mode):

~~~promql
sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

Once steady, expected values sit near:

~~~text
alpha ≈ 21 requests/s (20 success + 1 error)
beta  ≈  3 requests/s (2 success + 1 error)
Total ≈ 24 requests/s
~~~

Because integer rounding and scrape jitter exist, short-window values are **not exact down to the decimal**. Using `[2m]` smooths fluctuations while averaging changes over a wider window.

Total throughput query:

~~~promql
sum(rate(demo_http_requests_total[1m]))
~~~

Expect ~24/s. If a panel looks like 24 in some other magnitude, check units. If alpha and beta are plotted stacked, beta's top curve sits near 24 even though raw beta stays near 3.

### 14.11. Experiment B — Grafana Time Series vs Stat

Create a new dashboard in **Grafana lab** using datasource Prometheus-Lab:

1. Time series panel: query `sum by (service) (rate(demo_http_requests_total[1m]))`, Query type **Range**, range Last 10m.
2. Stat panel: **same query**, Query type **Range**, Calculation **Last not null**.
3. On cloned Stat panels, switch Calculation to **Mean**, **Max**, then **Total**, recording each number.
4. Open Inspect Data/Query and reconcile panel points, calculations, and timestamps.
5. Switch one Stat panel to Query type **Instant** to compare against Prometheus instant at the **exact same evaluation time** or right around now, noting timestamp differences.

**Expected:** Last/Mean/Max cluster closely on a steady Counter rate, yet are not forced identical; Total will be much higher because it sums requests/s sample points and scales with point count/`step`—**never total HTTP requests**.

### 14.12. Experiment C — Gauge Spike and Step

In Prometheus, query:

~~~promql
demo_queue_depth{service="alpha"}

max_over_time(demo_queue_depth{service="alpha"}[2m])
~~~

Across a 2m window spanning a full spike cycle, max sits near **120**, while instant gauge values remain **0** at most timestamps.

In Grafana Time series:

- Query `demo_queue_depth{service="alpha"}` over Last 10m.
- Compare small vs large Max data points in Query options; record the resulting step.
- Replay the exact same `start/end` via API with `step=5s` and `step=120s`.
- Record which spike points each request actually returns.

**Expected:** `step=120s` **may** land exclusively on `0` phases or exclusively on `120` depending on cycle alignment—so **missing the spike on every run is not guaranteed**. To prove a sampling-resolution gap, show the raw series peaked within the range while coarse evaluation timestamps skipped it. Evaluating `max_over_time` over 2m surfaces the peak across raw samples at every evaluation point.

### 14.13. Experiment D — Non-Equivalent Calculations

Create two panels:

~~~promql
# Panel A: overall traffic error ratio.
sum(rate(demo_http_requests_total{code="500"}[2m]))
/
sum(rate(demo_http_requests_total[2m]))
~~~

~~~promql
# Panel B: per-service error ratio.
sum by (service) (
  rate(demo_http_requests_total{code="500"}[2m])
)
/
sum by (service) (
  rate(demo_http_requests_total[2m])
)
~~~

At steady state:

~~~text
Alpha:  1/21 ≈ 4.76%
Beta:   1/3  ≈ 33.33%
Global: 2/24 ≈ 8.33%
Mean(alpha_ratio, beta_ratio) ≈ 19.05%  (not the global ratio)
~~~

If a Grafana panel takes the Mean of both per-service ratios and reports 19.05% as "Total error rate," that is a **panel aggregation error**, not a Prometheus error. Always aggregate numerators and denominators over the matching scope and window.

### 14.14. Experiment E — Units Percent(0–1) vs Percent(0–100)

With global ratio `~0.0833`:

1. Keep PromQL returning `0.0833` and set panel unit **Percent (0.0–1.0)** → displays ~**8.33%**.
2. Switch unit to **Percent (0–100)** without touching PromQL → displays ~**0.0833%**.
3. Keep Percent (0–100) and multiply PromQL by `* 100` → displays ~**8.33%**.
4. Never multiply by 100 **while** keeping Percent (0.0–1.0) unless you intend to display **833%**.

Changing display units leaves raw PromQL results untouched. Capture before/after evidence and enforce one consistent ratio contract across dashboards and alerts.

### 14.15. Experiment F — `$__interval` vs `$__rate_interval` Macros

Create two query panels in Grafana:

~~~promql
# Mathematically mutates as you zoom or resize panels.
sum(rate(demo_http_requests_total[$__interval]))
~~~

~~~promql
# Preferred for Counter rates on dynamic panels.
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

Test:

1. Last 15m vs Last 2h (only compare once at least 2h of data has accumulated).
2. Narrow vs wide panel width.
3. Small vs large Max data points.
4. Open Inspect Query to read `step` and **expanded PromQL**.
5. Replay the exact expanded queries against Prometheus API.

On panels using `$__interval` inside `rate`, zooming in shrinks the expanded window too close to the 5s scrape and `rate` can drop empty. `$__rate_interval` guards window size better. Still, whenever panels run with **different window widths**, raw values can differ because averaging spans differ—that is pure math, not one Grafana view being "more accurate".

### 14.16. Experiment G — Stacking Two Series

Keep query:

~~~promql
sum by (service) (
  rate(demo_http_requests_total[1m])
)
~~~

Create two Time series panels:

- First panel: **Stacking Off**. Alpha ~21, beta ~3.
- Second panel: **Stacking Normal**. The upper curve/area touches ~24 at the same instant.

Inspect Data on both:

~~~text
Series alpha: ~21
Series beta:  ~3
~~~

Raw values did not mutate into 21 and 24. **24 is simply the stacked visual height**, not beta's metric value. When you need a real ~24/s series from the engine, query `sum(rate(demo_http_requests_total[1m]))`.

### 14.17. Experiment H — Fixing `start/end/step` via API

Pick a lab interval already holding samples. In Bash or an equivalent shell:

~~~bash
# Capture "now" once, then reuse identically across requests.
END="$(date -u +%s)"
START="$((END - 600))"

# Range query sampled every 5s.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=5s'

# Exact same window evaluated only every 120s.
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query_range' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "start=$START" \
  --data-urlencode "end=$END" \
  --data-urlencode 'step=120s'
~~~

Compare `values[]` in JSON responses:

- Identical `start/end`, yet **evaluation timestamp counts differ**.
- The 5s step catches multiple samples inside each 20s spike while 5s scraping runs.
- The 120s step can skip spikes entirely or alias directly onto a spike depending on alignment.
- Neither query mutates a single byte inside TSDB.

In Windows PowerShell, grab Unix epoch once and invoke `curl.exe` directly:

~~~powershell
$end = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$start = $end - 600
curl.exe -G "http://127.0.0.1:19090/api/v1/query_range" --data-urlencode 'query=demo_queue_depth{service="alpha"}' --data-urlencode "start=$start" --data-urlencode "end=$end" --data-urlencode 'step=120s'
~~~

PowerShell 5.1 aliases `curl` to `Invoke-WebRequest`; invoke `curl.exe` explicitly when Unix curl flags are required. Do not mix syntax across shells in one command.

### 14.18. Experiment I — Instant Query at a Point's Exact Evaluation Timestamp

Pick one timestamp `T_POINT` from `values[]` in a range query response. Compare:

~~~bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=demo_queue_depth{service="alpha"}' \
  --data-urlencode "time=$END"
~~~

Note this snippet uses the prior `END`, which does not automatically match the last point returned by `query_range` unless `END` lands cleanly on the evaluation grid. **For an exact match**, replace `time=$END` with the exact timestamp from `values[]` for the point being verified. Sharing backend, expression, and timestamp, PromQL instant evaluation behaves identically to that step in a range evaluation (absent ongoing ingest/compaction shifts, query flags, or backend quirks). Any discrepancy remaining at that point belongs to source, caching, or partial responses rather than panel rendering.

### 14.19. Experiment J — Stat(Max) on Coarse Points vs `max_over_time`

Create two Stat panels:

- **Stat A:** Query type Range, query `demo_queue_depth{service="alpha"}`, Calculation **Max**; record actual step.
- **Stat B:** Query type Instant, query `max_over_time(demo_queue_depth{service="alpha"}[10m])`, Calculation Last; pick a fixed evaluation timestamp after at least 10m of lab runtime so the window is full.

When A uses a coarse step, Max(A) **can be lower** than Max(B) because it evaluates only discrete grid points. If A's step hits the spike phase, both match. `max_over_time` scans all samples inside the window at evaluation time, preserving scraped spikes regardless of coarse API step.

Never assume Max(B) captures "100% of real spikes" if spikes are shorter than the scrape interval and **escape every scrape**. Every monitoring pipeline has sampling resolution limits.

### 14.20. Experiment K — Timestamp Joins, Transformations, and Data Frames

In the Grafana lab:

1. Create Query A: `demo_queue_depth{service="alpha"}` in Range mode.
2. Create Query B: `demo_queue_depth{service="beta"}` in Range mode, overriding query options/interval differently if supported by your plugin/version.
3. Record Inspect Data before transforms (synthetic values only).
4. Add Labels to fields or Join by field/Time transformations (menu names vary by UI version).
5. Compare row counts, timestamps, and fields before vs after.
6. Add Reduce or Group by, observing single-frame vs multi-frame behavior.

Two queries are not guaranteed to differ **automatically** in timestamps: Grafana's Prometheus datasource often aligns ranges/steps cleanly, so inspect actual outputs. To demonstrate deterministic mismatch, test in a sandbox with a **panel clone or offset test fixture**. The goal is verifying join mechanics with proof, not fabricating artificial defects.

### 14.21. Lab Results Sheet

| Experiment | Signal to record | Correct conclusion |
| --- | --- | --- |
| A — Instant RPS | Alpha ~21, beta ~3, sum ~24 | Rate per second, not Counter total |
| B — Time series vs Stat | Last/Mean/Max/Total reducers | Identical API response yields different numbers |
| C — Gauge spike | Points under 5s vs 120s step | Query resolution governs returned points |
| D — Error ratio | Alpha ~4.76%, beta ~33.33%, global ~8.33% | Global ratio is not Mean of service ratios |
| E — Display unit | 0.0833 raw vs 8.33% rendered | Unit formatting/scaling only |
| F — Macros | Expanded `rate` windows shift with zoom | Query math changes underneath |
| G — Stacking | Raw beta ~3, stacked top ~24 | Stacked curve height is not raw beta |
| H — API `query_range` | Identical start/end, differing step | TSDB keeps raw samples regardless of step |
| I — Instant vs range point | Exact eval timestamp → same query semantics | Compare at identical timestamps |
| J — Point Max vs sample Max | A can sit lower than B | Panel reducers do not preserve raw-sample peaks |
| K — Join | Rows/fields post-join | Transforms alter the active dataset |

### 14.22. Lab Cleanup

~~~bash
docker compose down
~~~

By default this keeps named volumes. Re-starting with existing volumes retains Prometheus/Grafana history, dashboard settings, and Grafana user state while the synthetic exporter clock restarts fresh. Never wipe volumes indiscriminately, and **never touch local production TSDB** while cleaning experiments. Create disposable project names for clean resets.

### 14.23. What the Lab Does Not Prove

- Production latency, CPU, or Grafana performance under load.
- Remote-storage downsampling or HA dedup, since only one Prometheus runs.
- Whether enterprise dashboards match authorized datasources or tenant permissions.
- Automated verification inside this writing task; learners must execute and observe labs in their own sandbox.
- Identical reducer UI/semantics across every Grafana release; check Query inspector and Inspect Data for your exact version.

**Lab takeaway:** Against an unchanged TSDB, changing `step` moves evaluation timestamps, `$__rate_interval` shifts `rate` windows, changing Calculation alters Stat tiles, and altering units/stacking shifts displayed curves and digits. Only reconciling **expanded query + exact time params + raw response + transformations** proves root cause.

## 15. Twelve Real-World Discrepancy Cases and Proofs

### 15.1. Case A — Stat Differs From Prometheus Instant While API Is Normal

**Observation:** Prometheus instant at 09:00 returns 120 requests/s. Stat shows 108 requests/s.

**Proof:** Stat Query inspector shows a 1h Range query with Mean Calculation. The data frame spans points from 90–120 requests/s. Mean legitimately equals 108, not the instant final point.

**Fix:** For "current RPS," use Instant or Range Last at a pinned timestamp paired with freshness; for "1h average RPS," use an explicit SLI/query expression meaning **true average** instead of accidental Mean across sparse grid points.

### 15.2. Case B — Zooming In Makes the Counter Rate Line Vanish

**Observation:** Last 24h displays RPS; Last 1m displays "No data".

**Proof:** Prometheus scrapes every 30s; expanded `rate(counter[$__interval])` shrank to `[10s]`, yielding fewer than two samples. Under Last 24h, the macro expanded wider.

**Fix:** Use `$__rate_interval` or a fixed window compatible with `scrape_interval` and detection SLOs; confirm expanded PromQL in Query inspector. Do not pad `0` over missing samples.

### 15.3. Case C — Narrower Panel Reports Lower Peak on Same Dashboard

**Observation:** Wide panel shows queue depth 200; narrow panel shows 50.

**Proof:** Exact same raw gauge, differing `query_range` `step` due to Max data points and panel width. A brief spike occurred between coarse grid points.

**Fix:** Adjust resolution prudently or calculate `max_over_time(gauge[range])` to enforce the peak contract, watching performance and cardinality before shrinking step.

### 15.4. Case D — Time Axis Shifted by Seven Hours

**Observation:** Grafana shows 10:00 in Asia/Ho_Chi_Minh while Prometheus API logs 03:00Z.

**Proof:** Both denote the identical UTC instant (UTC+7). Raw Unix epochs match.

**Fix:** Standardize incident evidence on UTC/epoch and align team display timezones; do not modify TSDB timestamps.

### 15.5. Case E — 1h and 24h Dashboards Show Different "Last Values" Even at `end=now`

**Observation:** Last 24h Stat (`Last not null`) still displays `80`, while Last 1h shows `No data`.

**Proof:** The source stopped reporting 3 hours ago; the 24h range includes an old point whereas the 1h range holds none. `Last not null` ignores business freshness requirements.

**Fix:** Add data-freshness and expected-target alerts, render Unknown/No data clearly, and avoid masking dead metrics behind long-range `Last not null`.

### 15.6. Case F — `0.045` Becomes `4.5%` or `0.045%`

**Observation:** Two "Error ratio" panels diverge by an exact factor of 100.

**Proof:** Both queries emit `0.045`; Panel A uses Percent(0–1), while Panel B uses Percent(0–100) without multiplying by 100 in PromQL.

**Fix:** Standardize queries to fractions `[0, 1]` with Percent(0–1), or multiply once by 100 with Percent(0–100); inspect Stat overrides too.

### 15.7. Case G — Grafana Reports Double Total Errors

**Observation:** For the same request counter, Grafana global datasource shows `400/s` while local Prometheus shows `200/s`.

**Proof:** The query layer aggregates un-deduped HA replicas or the panel stacks replicas. Two series carrying `replica=a/b` scrape the same logical target.

**Fix:** Enable HA-aware deduplication at the backend/query tier and verify source identity; never rely on `sum without(replica)` as deduplication or divide statically by 2 when one replica may be DOWN.

### 15.8. Case H — Dashboard Shows "Better Latency" When Metrics Vanish

**Observation:** p95 latency drops to `0` right when exporter `up=0`.

**Proof:** Data frames carry nulls converted to `0` by panel transforms/value mappings; raw Prometheus percentile queries return empty.

**Fix:** Never zero-fill missing latency; display No data/Unknown and alert on telemetry coverage. Check missing label sets so gaps aren't silently ignored.

### 15.9. Case I — Global p95 Differs From Average Pod p95

**Observation:** Grafana Group-by Mean across per-pod p95 yields 200 ms, while PromQL global `histogram_quantile` yields 450 ms.

**Proof:** Mean-of-p95 is mathematically distinct, and traffic/latency distributions vary across pods. Global quantiles cannot be reconstructed from per-pod quantiles alone.

**Fix:** Aggregate histogram buckets/distributions in the query layer first, then invoke `histogram_quantile`; inspect bucket schemas and sampling windows.

### 15.10. Case J — Dashboard Retains Historical Data Despite Broken New Recording Rule

**Observation:** Last 30d shows a KPI curve, yet an instant query on the current recording metric returns empty minutes after rollout.

**Proof:** The rule group failed to load, hit an error, or renamed its output; earlier samples inside the range precede the change.

**Fix:** Verify `/api/v1/rules` and rule deployment state, then test the raw expression at matching timestamps. Never fake missing samples via Grafana visualizations.

### 15.11. Case K — Local Prometheus Has Data While Long-Term Grafana Backend Lags

**Observation:** Local instant queries at `now` work, while the global dashboard trails 5 minutes behind.

**Proof:** The datasource hits a remote store experiencing remote-write queue lag, differing tenants, or retention bounds.

**Fix:** Investigate ingest lag, queue metrics, receiver auth, and backend freshness; always state backend identity when comparing identical PromQL text.

### 15.12. Case L — Joining Two Healthy Queries Empties the Table

**Observation:** Both PromQL queries return plenty of samples independently, yet the Grafana Table panel ends up with zero rows.

**Proof:** Join-by-time/field keys do not align (timestamps staggered by 30s, differing `service`/`job` labels, or inner join filtering). Prior filters/transforms may also drop join fields.

**Fix:** Inspect pre-join data frames and keys; unify timestamps/labels or compute ratios via PromQL vector matching instead of joining misaligned snapshots for SLOs.

## 16. Runbook: Resolving Discrepancies Between Dashboards and Query Results

### 16.1. Standard Incident Workflow

**Goal:** preserve evidence, pinpoint the very first stage where outputs diverge, and avoid altering TSDB or exposing unauthorized data.

1. **Identify targets compared:** panel ID, datasource UID, tenant/cluster/shard, metric name, owner, and symptom.
2. **Freeze timestamps:** replace "now" with absolute UTC `start/end`, noting timezones; avoid repeated shifting live queries.
3. **Capture wire query:** Query inspector expanded PromQL, instant/range mode, `step`, `maxDataPoints`, and `intervalMs`.
4. **Verify source:** exact same Prometheus/query backend and authorization scope? Any recording rules, remote write, or HA dedup?
5. **Replay API:** call with exact query, `start/end/step`; check values, timestamps, warnings, and metadata.
6. **Compare Inspect Data:** does pre-transform Inspect Data match raw API? If not, debug datasource proxy/cache/backend/time.
7. **Disable transforms on a clone:** re-enable Reduce/Join/Group/Calculation sequentially to pinpoint the diverging step.
8. **Check field rendering:** units, decimals, stacking, null fill/connect, y-axis, overrides, and value mappings.
9. **Check semantics:** Counter vs Gauge, `rate` windows, weighted ratios, histograms, no-data, and expected population.
10. **Apply minimal fix:** strictly at the offending layer, reviewing capacity and data-access boundaries.
11. **Verify:** before/after at fixed timestamp/step; check shared alerts/SLIs using that query.
12. **Document conclusion:** differing source vs query vs rendering, plus regression test; notify dashboard owner/runbook.

### 16.2. When Only `step` or Query Interval Differs

Fix one absolute range, hold PromQL constant, and test:

~~~text
Request A:
  /api/v1/query_range?start=T0&end=T1&step=15s

Request B:
  /api/v1/query_range?start=T0&end=T1&step=120s
~~~

Check:

- Which evaluation timestamps overlap?
- At **overlapping** timestamps, do raw values match?
- Which peaks appear exclusively in the denser request?
- Did a macro replace `[5m]` with different windows between A and B?
- Did a datasource backend downsample based on step?

If identical expression, backend, and timestamps produce different raw values beyond ingestion/deploy/caching effects, escalate query-layer debugging. If only points **unqueried in B** differ, that is sampling resolution—not TSDB losing samples.

### 16.3. When `rate()` Differs

Checklist:

1. Actual job `scrape_interval`; are multiple scrape cadences mixed?
2. Range selector at each point: `[1m]`, `[5m]`, or expanded `$__rate_interval`?
3. Does `count_over_time(counter[window])` hold at least two samples?
4. Recent counter reset, or `rate` mistakenly applied to a gauge?
5. Where does the window terminate relative to scrape phase jitter?
6. Dropped counter samples, missing targets, or remote-write lag?
7. Does `sum(rate(...))` preserve label sets/replicas in matching scope?
8. Is the comparison mixing rate/s vs total events per window?

Do not alter `scrape_interval` or stretch production windows blindly before finding the cause.

### 16.4. When Stat Differs From Graph/Time Series

Follow exact pipeline order:

~~~text
Prometheus raw response
   ↓
Grafana Data frame
   ↓
Transformations (Filter, Merge, Join, Group)
   ↓
Stat Calculation (Last / Last not null / Mean / Max / Total)
   ↓
Field unit / display name / decimals / thresholds
~~~

A **Stat Mean** averages **evaluation points**; it is neither a time-weighted mean over raw samples nor a Counter total. For crisp KPIs, compute the quantity directly in PromQL (with proper labels, weighting, and windows) and use Stat solely to display **one defined result with its unit**.

### 16.5. When Panel Reports `0` Yet API Returns Empty

Never call `0` "recovered data". Distinguish:

- **Empty vector:** selector matched zero samples at query time.
- **NaN/+Inf:** special numeric outcomes from division, mixed types, or function semantics.
- **Null/missing point:** data frame marks absence of observation at that step.
- **Numeric `0`:** genuine observed sample/result equal to zero.
- **Rendered `0`:** transform, value mapping, or No-value display forcing `0`.

Inspect JSON first, then transforms. Handle missing/Unknown explicitly in SLIs/alerts instead of plastering `or vector(0)` everywhere.

### 16.6. When Discrepancies Occur Only on a Long-Term Grafana Datasource

1. Verify tenant, backend product/version, and datasource differences.
2. Use an identical absolute range and raw query.
3. Compare available timestamps between local and remote stores.
4. Inspect remote-write backlog, rejections, and lag.
5. Check long-term retention, downsampling, resolution selection, caching, and HA dedup.
6. If consuming recording rules, verify rule evaluation cadence and history.
7. Where retentions differ across historical spans, state coverage limits explicitly.
8. Never disable tenant boundaries merely to force two backends to match.

### 16.7. When Differences Stem From Timezones or Display Axes

Translate one reference point from UTC:

~~~text
Raw event / sample timestamp UTC → browser timezone label
identical Unix epoch             → no data mutation
~~~

If epochs match and only tick labels shift, it is a timezone/display difference. If underlying *data hours* actually shifted, verify exporter explicit timestamps, clock sync, and query `time`/`offset`. Never guess "wrong timezone" just from visual misalignment—prove it via an exact sample epoch.

### 16.8. When You Lack Direct Access to the Same Backend

On-call responders may lack direct query access to production datasources. You can still:

- Record query mode, expanded PromQL, and time/step from panels you can view.
- Request an authorized datasource owner to replay with synthetic labels/samples.
- Compare authorized published aggregations.
- State clearly "not verified under identical authorization scope" without guessing root causes.

Never borrow tokens or alter tenant headers from someone else's session to test.

### 16.9. Writing an Evidence-Backed Root-Cause Report

**Insufficient conclusion:**

> "Grafana miscalculates, so restart the dashboard."

**Evidence-backed conclusion:**

> "On datasource UID `prometheus-prod` over 10:00–11:00 UTC, Query inspector showed the Stat panel sending `query_range` with `step=60s` and `rate(http_requests_total[5m])`. Raw JSON returned 61 points. Stat used Calculation=Max, outputting `173.4` requests/s, whereas a Prometheus instant query at 11:00 UTC returned `118.2` requests/s. Switching Stat to Last and replaying instant at the exact final timestamp yielded matching raw values. Zero evidence of sample loss; discrepancy came from comparing a range-max reducer against a final instant value."

Quote **only real incident evidence** in live tickets; the example above models reasoning structure rather than actual production telemetry.

## 17. Prevention: Designing Dashboards Without Shifting Semantics

### 17.1. Define an Explicit Contract per KPI

Every critical SLI card should specify:

~~~text
Name:        Global 5xx error ratio
Numerator:   sum(rate(http_requests_total{status=~"5.."}[5m]))
Denominator: sum(rate(http_requests_total[5m]))
Value unit:  Fraction [0,1]
Display:     Percent(0.0–1.0)
Type:        Instant Stat or Time series matching target goal
Expected:    All prod logical instances, HA deduped
No data:     Unknown/telemetry degraded, never silent zero
Owner:       SRE / service owner
Evidence:    Explicit timestamp, window, datasource, revision
~~~

If the business asks for "errors over 24 hours" rather than "last 5 minutes," never drag the dashboard to 24h and apply **Mean over 5m evaluation points**. Compute 24h error ratio directly by summing numerator and denominator or using counter increases over the exact 24h contract.

### 17.2. Name Panels by Window and Calculation

| Ambiguous name | Clearer name |
| --- | --- |
| RPS | Trailing 5m average RPS, latest point |
| Peak traffic | Max RPS over 1h subquery at 30s resolution |
| Error rate | Weighted 5xx / total requests over 5m |
| Latency P95 | Global service p95 across histogram buckets, 5m window |
| Requests | Estimated requests in 1h via Counter `increase` |
| Healthy | Target UP + expected source coverage (not `Last not null`) |

Clear naming stops readers from comparing **two incompatible metrics** and filing false bugs.

### 17.3. Pin or Document `step` for Reproducible Reports

Daily operational snapshots should attach:

- Absolute UTC start/end.
- Expanded query and evaluation window.
- Datasource, tenant, and query tier.
- Query `step`/resolution and Max data points whenever relevant.
- Panel calculation and units.
- Any data gaps or partial-response warnings.

For auditable reconciliations, prefer contract-bound queries with pinned timestamps and archived snapshots instead of auto-refreshed "Now" screenshots.

### 17.4. Use Recording Rules for Shared Mathematical Contracts

Example:

~~~yaml
groups:
  - name: service.rps
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

Grafana reading `service:http_requests:rate5m` keeps the **5m window logic consistent** across panels. Still note:

- Recording rules evaluate every 30s; samples don't materialize every second.
- Query engines read the latest sample within lookback, shifting point alignment slightly from on-demand raw queries.
- Recording rules emit only from deployment forward without historical backfill.
- Monitor `/rules` health, missed evaluations, and recording coverage.
- Downstream SLIs/alerts must honor range/window/label contracts.

Do not assume a recording rule guarantees bit-for-bit equality with raw expressions at **every arbitrary evaluation timestamp**.

### 17.5. Keep Alerting Rules and Dashboards Semantically Aligned

Given alert:

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="checkout"}[5m]))
    > 0.05
  for: 10m
~~~

A dashboard computing Stat **Mean of per-instance error ratios over Last 1h** does not reflect the alert condition. When checking "green dashboard vs firing alert," compare the **exact alert expression at evaluation time**, `for`/pending/firing state, Grafana query window, and data completeness. FIRING status never obeys panel threshold colors or overrides.

### 17.6. Display Telemetry Health Alongside KPIs

~~~promql
up{job="checkout-api"}

scrape_samples_scraped{job="checkout-api"}

time() - timestamp(up{job="checkout-api"})

prometheus_rule_group_last_duration_seconds
~~~

Verify self-metric names/labels against your actual `/metrics` and Prometheus version rather than copying unverified names. A dashboard flashing clean KPIs while sources drop or go stale means **degraded observability**, not improved business performance.

### 17.7. Cap Query Cost and Cardinality While Debugging

Trying to "fix" discrepancies by cranking `Max data points` huge across a 30-day high-cardinality range causes:

- Massive evaluation and sample-read amplification.
- Elevated CPU/RAM usage and timeouts on Prometheus/remote stores.
- Bloated network payloads and slow browser rendering in Grafana.
- Frozen dashboards or partial responses.

Safer practice:

1. Constrain job/service/tenant labels within authorized scope.
2. Test step behavior on narrow ranges in sandbox/canary.
3. Pre-aggregate long-horizon panels via recording rules.
4. Measure query stats, cardinality, and latency before raising resolution.
5. Respect query budgets, timeouts, and concurrency limits—never raise global limits merely for one panel.

### 17.8. Review Checklist for Dashboard Edits

Provisioning and PR reviews should check:

- Does the query use `$__rate_interval` rather than `$__interval` inside `rate`?
- Does Min step accurately mirror the main job's `scrape_interval`?
- Are Stat Mean/Total panels over rates mislabeled as "requests"?
- Do Join/Group/Reduce transforms misalign time or keys?
- Could field overrides or units double-scale percentages?
- Does "Null as zero" mask telemetry outages?
- Are HA dedup and source coverage verified?
- Does the panel use an approved datasource and tenant scope?
- Do metric semantics survive time-range zoom and panel resize?
- Is there an absolute-UTC replay check against golden outputs?

## 18. Verification Checklist for Dashboard-Mismatch Incidents

### 18.1. Inputs and Timestamps

- [ ] Recorded Grafana panel URL/ID, version, and owner.
- [ ] Confirmed datasource UID, backend URL, tenant, and authorized permission scope.
- [ ] Copied expanded PromQL from Query inspector.
- [ ] Confirmed Instant vs Range mode.
- [ ] Recorded `time` or `start/end/step` in UTC / Unix epoch.
- [ ] Checked dashboard relative range, time shift, and panel overrides.
- [ ] Accounted for browser/dashboard timezone and DST where applicable.
- [ ] Froze moving "now" end times before comparing.
- [ ] Targeted the exact Prometheus server/region/shard/HA query tier.
- [ ] Avoided relying on screenshots alone as proof.

### 18.2. Query Math and Source Data

- [ ] Distinguished actual `scrape_interval` vs `evaluation_interval`.
- [ ] Recorded PromQL range selectors, `offset`, `@`, and subquery resolution.
- [ ] Expanded and verified `$__interval` and `$__rate_interval`.
- [ ] Recorded Min interval/Min step and Max data points.
- [ ] Verified `count_over_time` holds enough samples for `rate()`/`irate()`.
- [ ] Checked counter resets, staleness/lookback, and sample age.
- [ ] Confirmed queries are not missing regions, tenants, or shards.
- [ ] Confirmed HA replica dedup is not double-summed.
- [ ] Confirmed metric type: classic vs native histogram vs float.
- [ ] Checked API errors, warnings, infos, and partial responses.
- [ ] Investigated remote-write lag, retention, downsampling, and caching on remote backends.
- [ ] Verified recording rule health, cadence, and backfill boundaries when applicable.

### 18.3. Grafana Transformations and Presentation

- [ ] Pre-transform Inspect Data matches raw API output.
- [ ] Audited ordered chain of transformations.
- [ ] Verified Reduce Calculation (Last / Last not null / Mean / Max / Total) matches contract.
- [ ] Confirmed join keys, timestamps, and labels do not silently drop rows.
- [ ] Identified any hidden, filtered, or renamed fields.
- [ ] Verified Percent(0–1) vs Percent(0–100) alignment with query outputs.
- [ ] Verified seconds vs milliseconds unit consistency.
- [ ] Confirmed decimals/rounding do not obscure threshold boundaries.
- [ ] Confirmed stacking, y-axis bounds, and dual axes aren't misread as raw values.
- [ ] Confirmed Null/No data is not silently coerced to 0.
- [ ] Avoided citing threshold colors or value mappings in place of raw data.
- [ ] Ensured Stat reducers aren't mistaken for instant values or cumulative counts.

### 18.4. Fix, Validation, and Regression

- [ ] Pinpointed the exact first stage where numbers diverge.
- [ ] Verified before/after on identical source, query, timestamps, and step.
- [ ] Assigned rollback and config revision owner.
- [ ] Left unrelated TSDB retention or admin APIs untouched.
- [ ] Prevented leaking secrets, PII, or cross-tenant data.
- [ ] Kept query load and cardinality within budget when tuning resolution.
- [ ] Confirmed downstream dashboards, recording rules, and alerts preserve semantics.
- [ ] Added regression checks across time zoom, step changes, Stat reducers, and units on critical dashboards.
- [ ] Classified incident write-up clearly as "math difference," "query-source difference," or "render bug".
- [ ] Communicated exact KPI meaning, units, and time window clearly to stakeholders.

## 19. Self-Check Questions and Practice Exercises

### 19.1. Seventy-Two Questions on Time, Step, and Visualization

1. Why can identical PromQL text return two different results when run 20 seconds apart?
2. Distinguish `t_event`, `t_scrape`, and `t_eval`.
3. Does `time()` return the latest scrape time or the evaluation timestamp?
4. Which timestamp does `timestamp(up)` report?
5. Can `time() - timestamp(metric)` serve as absolute proof of event-to-ingestion latency?
6. What time does `03:00 UTC` display as in `Asia/Ho_Chi_Minh`?
7. Why is comparing two "Last 1h" screenshots from two people not a valid test?
8. What is the main difference between `/api/v1/query` and `/api/v1/query_range`?
9. Does `query_range` return every raw sample stored in TSDB over that range?
10. Does `step=60s` change Prometheus `scrape_interval` to 60 seconds?
11. Which sample window does `rate(counter[5m])` read at evaluation time `10:00`?
12. With identical `rate(counter[5m])`, do HTTP steps `30s` and `120s` inspect the same window length at each step?
13. Which workload does `evaluation_interval` primarily govern?
14. How do you freeze an instant query to replay an incident?
15. When must you compare exact timestamps from `values[]` instead of rendered positions?
16. Why can browser timezone vs UTC make two charts appear shifted when samples are identical?
17. What factors determine Grafana's `$__interval`?
18. When using `rate(metric[$__interval])`, what else changes when resizing panel width?
19. How does `$__rate_interval` differ in purpose from `$__interval`?
20. What is the commonly documented formula behind `$__rate_interval`?
21. Why can `rate(counter[15s])` evaluate empty on a 15s-scraped job?
22. Are Grafana Min interval and Prometheus `scrape_interval` the same setting?
23. Does Max data points change how many raw samples TSDB persists?
24. Through what mechanism can a coarse step miss a Gauge spike?
25. Does increasing `step` automatically break `max_over_time(gauge[1h])`?
26. Which facts are required to reproduce a Grafana-sent query accurately?
27. What does Query inspector reveal that panel query editor text hides?
28. What must you verify before concluding Grafana and Prometheus use the exact same datasource?
29. Why does Grafana Stat disagree with Time series despite identical PromQL?
30. Does Stat Calculation Mean across RPS points equal total requests over that range?
31. If Stat Total on a requests/s series shows `550`, did 550 HTTP requests happen?
32. How do `Last` and `Last not null` differ when samples go missing at the end of a range?
33. Which Stat setting can make a stale metric still look healthy?
34. Does "Connect null values" restore missing samples in TSDB?
35. Are empty vectors, nulls, and numeric zero identical?
36. Why shouldn't `or vector(0)` be added by default whenever a panel reports No data?
37. How many samples at minimum does `rate(counter[1m])` require in the window?
38. Does `count_over_time(counter[1m])` return event count or sample point count?
39. How do `rate()` and `irate()` behave differently on counter bursts?
40. Should counter resets after restarts be handled before or after summing across instances?
41. What does `[1h:30s]` resolution mean in a subquery?
42. Does outer HTTP `step` alter an inner subquery's explicit resolution?
43. Does `offset 1h` shift where samples are read?
44. How does `@ 1735689600` affect selector evaluation?
45. Does Grafana Transform Reduce perform the same calculation as PromQL `sum by`?
46. Why can Join by time produce zero rows when both queries clearly have data?
47. How can Filter fields convince viewers a metric vanished?
48. Why can `Filter → Join` yield different results from `Join → Filter`?
49. Does `Legend checkout` prove two time series share the same label set?
50. What must you inspect when multiple panel fields share a display name?
51. Given raw ratio `0.042`, what percentage does `Percent(0.0–1.0)` display?
52. Given the same `0.042`, what percentage does `Percent(0–100)` display?
53. What is raw latency `0.325 seconds` in milliseconds?
54. Why can `decimals=2` conceal an SLO threshold crossing?
55. Does Time series stacking turn raw `beta=3` into a stored sample of `24`?
56. Why can log scales and dual axes distort visual trend perception?
57. How do you prove Grafana differs only at rendering rather than query evaluation?
58. Why isn't the unweighted Mean of `10%` and `1%` error ratios the global error ratio?
59. With 100 requests / 10 errors and 900 requests / 9 errors, what is the true global ratio?
60. Why doesn't averaging per-pod p95 yield the global p95?
61. Which label must remain intact when summing classic histogram buckets for service p95?
62. Does a native histogram always emit `_bucket` and `le` like a classic histogram?
63. Why might local Prometheus hold newer tail data than a remote backend?
64. Why doesn't `sum without(replica)` deduplicate HA copies automatically?
65. Does Grafana "Last 90d" automatically trigger long-term downsampling on every backend?
66. Over what timeframe can query caches cause two viewers to see different numbers?
67. Does a recording rule deployed today automatically populate last week's samples?
68. When an alert fires while a dashboard stays green, what must you reconcile?
69. In the lab, roughly what total RPS do services `alpha` and `beta` generate?
70. In the lab, what is the approximate global error ratio?
71. In the lab, why might a 120s-step range query miss the 20s spike?
72. List eight minimum evidence items before closing a timestamp/step/transform discrepancy ticket.

### 19.2. Reference Answers

- **1–4.** (1) New scrape arrived, different `t_eval`, raw data/`rate` window shifted. (2) App event time, scrape/write time, engine evaluation time. (3) Evaluation timestamp. (4) Timestamp of the sample selected by the instant selector.
- **5–8.** (5) No, unless explicit event timestamps exist and full pipeline latency is measured. (6) 10:00 same day (UTC+7). (7) Moving `now` and refresh timing differ. (8) Single evaluation vs multiple evaluations spaced by `start/end/step`.
- **9–12.** (9) No, it evaluates PromQL repeatedly. (10) No. (11) Samples within the 5 minutes preceding 10:00 per range selector. (12) Yes, same 5m lookback per point; only evaluation grid points differ.
- **13–16.** (13) Recording/alerting rule groups. (14) Pass an explicit absolute `time`. (15) To align exact evaluation timestamps and isolate post-transform shifts. (16) Display timezone shifts labels while Unix epochs remain equal.
- **17–20.** (17) Panel range, resolution/Max data points, Min interval, and datasource/plugin rules. (18) The macro expands to a different window, changing `rate` math. (19) Guarantees sufficient window length relative to scrape cadence. (20) Widely documented as `max(query interval + scrape interval, 4 × scrape interval)`; verify actual expansion.
- **21–24.** (21) Fewer than two samples may fall inside 15s due to scrape phase jitter. (22) No. (23) No, it targets query evaluation points and visualization resolution. (24) Evaluations skip peaks between coarse steps (sampling aliasing).
- **25–28.** (25) Not necessarily; `max_over_time` still scans raw samples inside its window, though outer step/coverage effects remain. (26) Source/tenant, expanded PromQL, mode, `time`/`start/end/step`, response, and transforms. (27) Shows the wire query after macro/variable expansion plus request args. (28) Backend/URL/UID/tenant/shard/HA tier and permissions.
- **29–32.** (29) Stat applies Reduce/Calculation. (30) No; averaging rate points is not total events. (31) No; it sums rate values across discrete grid points. (32) `Last` takes final element (even null) whereas `Last not null` drops trailing nulls.
- **33–36.** (33) `Last not null` over a wide range. (34) No, it only draws lines across gaps. (35) No. (36) Turns blind spots into fake zero while altering label sets.
- **37–40.** (37) At least two valid samples in window. (38) Sample point count. (39) `irate` uses only the final two samples (spike-sensitive); `rate` uses the whole window with extrapolation. (40) Compute `rate` per counter first, then `sum`; never sum raw counters beforehand.
- **41–44.** (41) Inner subquery evaluates every 30s across a 1h window. (42) No, explicit subquery resolution overrides outer step. (43) Yes, shifts selector lookback backward. (44) Pins selector evaluation to the explicit timestamp per PromQL/version.
- **45–48.** (45) Not by default; Reduce over data frame points differs from PromQL label vector summing. (46) Join timestamp keys do not match. (47) Hides/drops fields post-API. (48) Input rows/fields differ prior to matching.
- **49–52.** (49) No, display names can omit distinguishing labels. (50) Full labels, values/timestamps, and transformations/overrides. (51) `4.2%`. (52) `0.042%`.
- **53–56.** (53) `325 ms`. (54) Rounded digits hide whether raw values crossed thresholds. (55) No, stacking shifts visual y-position only. (56) Scaling, clipped axes, and stacking distort trend perception.
- **57–60.** (57) Replay identical API request and check pre-transform Inspect Data; raw values match while rendering diverges. (58) Denominators/traffic weights differ. (59) `19 / 1000 = 1.9%`. (60) Percentiles are non-additive/non-linear.
- **61–64.** (61) Keep `le` alongside required grouping labels, summing bucket rates prior to `histogram_quantile`. (62) No, representation differs. (63) Queue lag, tenant/source scope, retention, or downsampling/caching. (64) `sum` adds both replicas' values together.
- **65–68.** (65) No; only backends supporting and configured with downsampled resolutions do so. (66) Depends on real cache/refresh policies; verify via evidence. (67) No automatic backfill. (68) Exact alert expression/evaluation time/`for`, datasource, missing data, and panel semantics.
- **69–72.** (69) Alpha ~21/s, beta ~3/s. (70) `2 / 24 ≈ 8.33%`. (71) 120s evaluation steps can stay aligned with `0` phases and miss the 20s spike. (72) Minimum: backend/tenant, expanded query, mode, absolute `time`/`start/end/step`, raw API values/timestamps, transforms/Calculation, units/axis/null handling, version/revision, and before/after verification.

### 19.3. Exercise 1 — Investigate RPS Panel Shifting After User Zooms

**Context:** Prometheus scrapes an API every 30s. Grafana uses:

~~~promql
sum(rate(http_requests_total[$__interval]))
~~~

Under "Last 24h" the panel shows RPS; under "Last 2m" it shows `No data`.

Submit:

1. A table comparing `scrape_interval`, Query inspector `step`, and expanded `$__interval` at both ranges.
2. A `count_over_time` query proving sample counts in the narrow window.
3. A revised query using `$__rate_interval` or a fixed goal-appropriate window.
4. A negative test with exporter DOWN / stale metric, avoiding fake `0`.
5. Trade-off assessment between detection latency and smoothing when widening the rate window.

**Pass criteria:** identify sample starvation from window and evaluation alignment without touching TSDB or hiding No data; include expanded query evidence and timestamp replays.

### 19.4. Exercise 2 — Design a Stat Tile for Global Error Ratio

**Context:** Service A has 100 requests / 10 errors and Service B has 900 requests / 9 errors in the same window. Grafana transforms compute per-service ratios then take their Mean, displaying `5.5%`.

Requirements:

1. Prove the true global traffic error ratio arithmetically.
2. Write numerator/denominator PromQL sharing exact window and scope.
3. Select the Grafana unit displaying the fraction cleanly as `1.9%`.
4. Explain behavior when one service loses metrics or hits `denominator = 0`.
5. Add a regression check preventing Mean-of-ratios from returning on panel edits.

**Pass criteria:** global ratio equals `19/1000 = 1.9%`, not the average of two ratios; missing data reports telemetry degraded per policy rather than silent `0`.

### 19.5. Exercise 3 — Peak Gauge Vanishing on a Last 7d Dashboard

**Context:** Every 2 minutes queue depth hits `120` for 20 seconds and sits at `0` otherwise. Prometheus scrapes every 5 seconds. The Last 7d dashboard sets `Max data points = 500`, and Stat(Max) occasionally shows `0`.

Propose:

1. Raw exporter/Prometheus verification at spike timestamps.
2. Replaying `query_range` with identical `start/end` and two differing `step` values.
3. An appropriate maximum calculation using `max_over_time` or recording rules, stating window and granularity.
4. Clear panel naming distinguishing "max over 7 days" from "max of 500 returned points".
5. Practices keeping query cost and TSDB load safe on high-cardinality data.

**Pass criteria:** demonstrate sampling aliasing under large steps without asserting every coarse step always misses spikes; include raw sample proof and accurate Max semantics.

## 20. Official Documentation and Conclusion

### 20.1. Prometheus Query-Time Semantics Documentation

Cross-reference the URLs below against the **exact Prometheus, Grafana, and plugin versions you operate**. Never assume every feature flag, native-histogram behavior, tooltip, query option, or transform exists identically across releases:

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range selectors, evaluation time, staleness, lookback, `offset`, and `@`.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, arithmetic, comparisons, aggregation, `or`/`unless`.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `irate`, `increase`, `max_over_time`, `count_over_time`, `timestamp`, histogram functions.
- [Prometheus — Subquery support](https://prometheus.io/blog/2019/01/28/subquery-support/) — `[range:resolution]` syntax and inner/outer evaluation times.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query`, `/api/v1/query_range`, `time`, `start`, `end`, `step`, JSON samples, and warnings/infos.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric identity, labels, timestamps, and sample values.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — distributions, buckets, and percentile aggregation limits.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/) — representation and semantics for native histogram samples.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — group intervals, evaluation, and output series.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — `for`, rule expressions, and alert states.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_interval`, `evaluation_interval`, retention/query options, and service discovery.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — local TSDB and retention, interpreting historical data gaps.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/) — queuing/lag when forwarding metrics to remote backends.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — query API, permissions, and avoiding sensitive data leakage in labels.

### 20.2. Grafana Querying and Data Frame Documentation

- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — URL config, scrape interval / Min step, and datasource queries.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — Instant/Range modes, Query options, resolution, and `$__rate_interval`.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — range- and datasource-driven macros/variables.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — Reduce, Join, Group by, Add field, Filter fields, and transform ordering.
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/) — Query inspector, data frames, and datasource querying.
- [Grafana — Configure field options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — units, display names, decimals, thresholds, and field overrides.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — axes, stacking, lines, and null/connect settings.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/) — calculations, values, fields, and Stat presentation.
- [Grafana — Dashboard time range](https://grafana.com/docs/grafana/latest/dashboards/use-dashboards/) — timezones, absolute/relative ranges, refresh, and time controls.

These documentation pages represent **current product reference material**, not proof that labs were executed here or that every detail behaves identically across every version.

### 20.3. One-Minute On-Call Troubleshooting Cheat Sheet

| If you observe | Do not jump to | Instead do |
| --- | --- | --- |
| Grafana differs from instant query | "Grafana calculates wrong" | Freeze time + check query mode/`step` |
| Differs only on zoom | "TSDB dropped samples" | Compare `$__interval`/`$__rate_interval`/`step` |
| Stat differs from Time series | "Different data source" | Check Reducer Last/Mean/Max/Total |
| Spike invisible in multi-day chart | "Spike didn't happen" | Query dense raw range or `max_over_time` |
| Metric in Prometheus, Grafana No data | "Grafana broken" | Check datasource UID/tenant/expanded query/time |
| Panel reads 0 when exporter DOWN | "App recovered" | Check null handling and `up` |
| Number off by 100x | "Ingest error" | Check Percent unit and `* 100` |
| RPS off by 60x | "Broken Counter" | Separate `/s` vs `/min`, `rate` vs `increase` |
| Stacked chart exceeds raw | "Metric sum jumped" | Disable stacking, check Inspect Data |
| Global p95 differs from mean pod p95 | "Query engine bug" | Aggregate distributions/buckets before quantiles |
| Only remote backend lags | "Definitely Grafana cache" | Check remote-write lag and source freshness |
| Firing alert yet green Stat | "False-positive alert" | Compare exact alert expr/time/`for` + panel math |

### 20.4. Simple Acceptance Rule

A remediation report is complete only when it answers all four questions:

1. **Are both sides querying the exact same data and permission scope?** If not, document source/tenant/query-tier differences explicitly.
2. **Do the expressions and evaluation timestamps match?** If not, step/window/timestamp differences cannot be blamed on Grafana rendering.
3. **Do the raw API response and Grafana Inspect Data agree?** If not, investigate query proxy, source, caching, or response conversion.
4. **Which transformation, calculation, unit, or render setting altered the numbers?** If present, prove each step with before/after values and timestamps.

Never close an incident ticket merely because two screenshots look roughly alike after dragging the time range.

**Conclusion:** A Grafana dashboard disagreeing with a Prometheus query result **does not mean the underlying data is wrong**. First align **datasource and authorization scope, expanded PromQL, instant/range mode, evaluation timestamps, `start/end/step`, and function windows**. `step` chooses where PromQL evaluates without changing scrape cadence or raw TSDB samples; `$__interval`/`$__rate_interval` can change the `rate` computation itself; lookback, staleness, and missing samples can shift or empty trailing points. Once raw API outputs align, audit **Grafana transformations, Stat Reduce/Calculation, joins, units, stacking, timezones, null handling, and rounding**. For SLIs, favor **ratios summed over numerators/denominators**, **properly aggregated histogram distributions**, and never mask missing telemetry with `0`. Use the synthetic lab, Query inspector, and API replays at **identical timestamps and steps** to pinpoint the first divergence, fix the **exact layer**, and keep regression checks so panel resizes, dashboard refreshes, or plugin updates never silently alter operational numbers.
