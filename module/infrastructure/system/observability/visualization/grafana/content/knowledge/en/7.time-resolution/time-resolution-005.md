# Relationship Between Panel Width, Max Data Points, and Query Step

## Learning Objectives

After this lesson, learners can:

- Explain the relationship among **panel width**, **Max data points**, **selected time range**, and **query step/interval** in Grafana.
- Estimate the data point density needed to represent a time series, while distinguishing estimated values from the actual step received by the backend.
- Distinguish **scrape interval**, **query step**, **PromQL range-vector windows** such as `rate(...[5m])`, and dashboard **refresh interval**.
- Use `$__interval`, `$__interval_ms`, and `$__rate_interval` in the right contexts; understand the impact of Min interval / Min step.
- Detect when resolution hides short spikes, inflates query cost, or leads to false conclusions; verify using Query inspector and Explore.
- Select resolution suited to investigating metrics, logs, and traces across Prometheus, Loki, Tempo, or compatible sources.

## 1. Why Is Resolution an Observability Decision?

A Grafana dashboard renders data inside finite screen space. A time series panel ~600 pixels wide cannot let a reader visually distinguish 50,000 dots along the time axis. Fetching too many points wastes resources without adding readable insight; fetching too few risks missing short-lived changes.

Suppose a payment service experiences high latency for 40 seconds at 14:10. Over a 24-hour view with points spaced several minutes apart, the chart may fail to show the sudden spike in enough detail. Zooming into 14:00–14:20 on the same panel can make the anomaly stand out clearly.

To manage this trade-off, Grafana considers the **query time range**, **target point count per series**, and **resolution limits**; for step-based data sources like Prometheus, these factors shape the `step` sent to the backend.

> **Principle:** Higher resolution does not automatically make conclusions more accurate, and a smooth chart does not prove the system is healthy. Choose data density based on the question to answer, backend capacity, and source telemetry granularity.

## 2. Concepts to Separate

| Concept | Meaning | Example | Easily confused with |
| --- | --- | --- | --- |
| **Panel width** | Width of the chart display area, typically in pixels | 600 px | Number of samples stored in the backend |
| **Time range** | Time span selected by the viewer | Last 2 hours | Refresh frequency |
| **Max data points** | Target/limit of points per series used by the panel to compute query resolution or process results, depending on data source | 600 | Total raw samples in the backend |
| **Query step** | Spacing between evaluation timestamps for a range query | 15s, 1m | `rate` window or scrape interval |
| **Auto interval** | Time interval Grafana derives from range and resolution needs | Dynamic value of `$__interval` | Application metric emission frequency |
| **Scrape interval** | Cadence at which Prometheus polls targets | 15s | Query step chosen by Grafana |
| **Range-vector window** | Historical lookback used by functions like `rate` or `max_over_time` at each evaluation step | `[5m]` | Spacing between plotted chart points |
| **Refresh interval** | Cadence at which Grafana re-runs queries to update the dashboard | Every 30s | Data granularity inside each query |
| **Retention / recording resolution** | How long and at what granularity data actually exists in the backend | 30d retention, possibly downsampled | Desired display resolution |

Two panels viewing the same 2-hour window at different widths can send different query steps. Conversely, two equally wide panels querying 30 minutes vs. 7 days typically receive different time resolutions.

### 2.1. One Panel Can Contain Many Series

`Max data points = 600` does not mean the entire panel holds only 600 values. In Prometheus, a query grouped across 20 instances produces 20 series, each containing hundreds of points—a significant total payload. Nor is it **a universal hard cap behaving identically across all data sources, visualizations, and APIs**.

Grafana or plugins may cap, adjust, aggregate, or decimate data through various mechanisms. To know exactly what happened, inspect the actual request and returned response.

### 2.2. Panel Width Is an Input to Resolution Selection

When Max data points is not manually fixed, Grafana generally derives a target from **chart viewport width**. A narrow panel needs fewer points than a wide one. Consequently, changing dashboard layout or browser window width can change automatic query parameters.

Do not assume a strict 1:1 pixel-to-point ratio: padding, legends, device DPI, Grafana version, panel modes, and explicit Max data points all play a role. Use panel width to **estimate requirements**, then verify the step actually sent to the backend.

## 3. Estimating the Width – Points – Step Relationship

For a time range of length `T` seconds and target `N` points per series, the baseline step is approximated by:

~~~text
estimated_step ≈ T / N

T = end timestamp - start timestamp (seconds)
N = target point count (e.g., Max data points)
~~~

For example, viewing **2 hours** on a ~**600 px** panel, assuming Grafana uses **Max data points = 600**:

~~~text
T = 2 × 60 × 60 = 7,200 seconds
N = 600
estimated_step = 7,200 / 600 = 12 seconds
~~~

This is an **estimate**, not a guarantee that Prometheus receives `step=12s` verbatim. Grafana can round to convenient intervals and enforce Min interval / Min step, and plugins may have custom logic. Verify the actual step in **Query inspector** or the query received by the data source.

### 3.1. Fixed Width, Changing Time Range

Assuming a constant target of 600 points:

| Time range | Length `T` | `T / 600` | Observational effect |
| --- | ---: | ---: | --- |
| 15 minutes | 900 s | 1.5 s | High density for fine detail; backend may not sample that fast |
| 2 hours | 7,200 s | 12 s | Good for short-term fluctuations if telemetry is dense enough |
| 24 hours | 86,400 s | 144 s (2m 24s) | Variations lasting seconds or ~1 minute can be obscured |
| 7 days | 604,800 s | 1,008 s (16m 48s) | Suits multi-day trends; low detail for brief incidents |

In practice Grafana may round, pick adjacent steps, and apply configured floors. These figures illustrate the **proportional scaling trend**: longer ranges with fixed point budgets produce larger steps.

### 3.2. Fixed Time Range, Changing Panel Width

Viewing 2 hours, assuming Max data points tracks panel width:

| Illustrative width / Max data points | Estimated baseline step |
| --- | ---: |
| 320 px / 320 points | 22.5 s |
| 600 px / 600 points | 12 s |
| 1,200 px / 1,200 points | 6 s |

Making a panel wider **can** cause Grafana to request more evaluation timestamps. Yet that never creates source telemetry that the backend did not collect. If Prometheus scrapes every 30 seconds, evaluating the same series at 6-second steps does not mean a fresh sample exists every 6 seconds.

### 3.3. Actual Step vs. Actual Point Count

For a Prometheus-style range query with chosen step `Δ`, the number of evaluation timestamps per series is roughly:

~~~text
evaluation_points ≈ floor(T / Δ) + 1
~~~

Range alignment, backend timestamp snapping, missing data at specific steps, stale series, and result handling can make the **actual returned points** differ from this number. The formula counts **evaluation timestamps**, not raw scraped Prometheus samples.

## 4. From Panel Settings to the Actual Query

~~~mermaid
flowchart LR
    T["Time range"] --> I["Auto interval<br/>T / target points"]
    W["Panel width"] --> N["Max data points<br/>default or custom"]
    N --> I
    M["Min interval / Min step<br/>depends on data source"] --> S["Actual query step"]
    I --> S
    S --> B["Range query to backend"]
    B --> R["Returned series and points"]
    R --> V["Panel visualization"]
~~~

This diagram shows a conceptual flow, not a rigid execution order across all plugins. In practice:

1. The time picker sets `from` and `to`.
2. Grafana computes an automatic interval from point targets and configured constraints.
3. The plugin turns that into `step` or an equivalent parameter when sending the query.
4. The backend evaluates the query and returns data.
5. The panel renders results, potentially applying transformations, overrides, or visualization decimation.

Specifically for Prometheus, **query step determines when the expression is evaluated**. It never tells Prometheus to retroactively sample at those exact timestamps or increase scrape frequency.

### 4.1. Example Prometheus Range Query Structure

Conceptually, Grafana calls the range query API:

~~~text
/api/v1/query_range
  query = sum(rate(http_requests_total{service="checkout"}[5m]))
  start = <start timestamp>
  end   = <end timestamp>
  step  = <actual query step>
~~~

At every `step`, Prometheus **re-evaluates the entire expression**. Here `[5m]` is the historical window `rate` inspects at each evaluation timestamp; it does not mean the query step is 5 minutes.

If query step is 30 seconds, Prometheus evaluates `rate(...[5m])` every 30 seconds. Those 5-minute windows overlap heavily, so adjacent points are not statistically independent.

### 4.2. How Cost Scales When One Panel Has Many Series

Suppose a query returns 100 series with ~600 points each: the payload already contains roughly **60,000 values** before metadata and overhead. Increasing Max data points to 2,400 multiplies point volume and can:

- Increase network payload between backend and Grafana.
- Increase query evaluation cost and panel processing time.
- Slow down multi-panel dashboards or hit backend limits.
- Make dense charts cluttered and harder to read.

Metric cardinality and grouping labels usually impact cost far more than panel width. Never use Max data points as a substitute for fixing queries that fan out into thousands of unnecessary series.

## 5. Grafana Settings That Affect Resolution

### 5.1. Max Data Points

In a panel’s **Query options**, Max data points typically lets you specify a target number of points per series instead of relying on panel pixel width.

Example: two 900 px panels both view 24 hours. Panel A leaves Max data points at width default; Panel B sets Max data points = 300. Panel B typically uses a larger step, producing sparser points or plugin-specific decimation.

**Do not assume:** Max data points = 300 means the backend always computes and returns strictly ≤300 values. Behavior depends on the plugin, data, and version—verify request and response.

### 5.2. Min Interval and Min Step

**Min interval** sets a lower bound on automatic grouping/interval calculations where supported. For example, if telemetry has no meaning below 15-second granularity, you can set an appropriate floor.

For **Prometheus**, the query editor may also expose **Min step** or an equivalent version-specific step setting. It governs `step` and how Grafana computes time variables; it **does not change how often Prometheus scrapes targets**. Do not equate panel Min interval, query Min step, and Prometheus’s configured scrape interval.

When troubleshooting precisely, inspect **the actual step value sent**; field names and precedence rules can differ by plugin/version.

### 5.3. Grafana Time Variables

| Variable | Common meaning | Usage |
| --- | --- | --- |
| `$__interval` | Automatic interval derived from time range, resolution, and limits | Used as dynamic bucket/window in supported queries |
| `$__interval_ms` | Same interval expressed in milliseconds | Used in queries/APIs expecting millisecond numbers |
| `$__rate_interval` | Safer window for Prometheus `rate`/`increase`, accounting for scrape interval | Used as the range-vector window on counters |

Common PromQL pattern in panels:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout"}[$__rate_interval]
  )
)
~~~

Contrast with:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout"}[$__interval]
  )
)
~~~

When `$__interval` drops well below the scrape interval, the `rate` window may lack enough samples to compute a value. Thus `$__rate_interval` is generally safer as a Prometheus **rate calculation window**.

In Grafana’s standard Prometheus integration, the estimation rule is commonly expressed as:

~~~text
$__rate_interval = max($__interval + scrape_interval, 4 * scrape_interval)
~~~

Here `scrape_interval` comes from the Prometheus data source configuration or **Min step** if set on the query according to plugin behavior. Treat this as a conceptual guide rather than a substitute for checking your running version’s actual config and requests. This rule avoids sample starvation and reduces the risk of missing counter changes at step boundaries.

**Example:** Prometheus scrapes every 15 seconds; if auto interval evaluates to 10 seconds, the expected rate window floor is ~60 seconds via `4 * scrape_interval`. Query step can still remain a different interval. **Step and rate window are semantically independent parameters.**

### 5.4. Refresh Interval Is Not Query Step

A 30-second dashboard refresh means Grafana **re-submits queries** roughly every 30 seconds while active. Within each query, time series points may still sit 10 seconds, 1 minute, or further apart.

Refreshing too fast when the backend updates once per minute adds load without delivering new data. Conversely, a dashboard refreshing once per minute can still fetch a 24-hour window at multi-minute step resolution.

## 6. Matching Query Step to Source Data

### 6.1. Scrape Interval vs. Query Step

Prometheus **scrape interval** defines how often targets are polled. **Query step** defines how often the expression is evaluated. They do not need to be equal.

Suppose scrape interval is 15 seconds and range query step is 5 seconds. Prometheus evaluates the expression at multiple timestamps between scrapes using available samples according to query semantics. Plotted points appear denser, but the system did not emit three times more telemetry.

If step is 5 minutes, a brief event may not show clearly at evaluation timestamps. For many expressions, a gauge spike occurring strictly between evaluation points can be missed completely. Range aggregations change how events appear, while also changing what the metric means.

### 6.2. Rate Window and Smoothing

For counter `http_requests_total`:

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
~~~

and

~~~promql
sum(rate(http_requests_total{service="checkout"}[10m]))
~~~

both return average per-second rate, but across two **different windows**. A 1-minute window reacts faster and looks noisier; a 10-minute window looks steadier while smoothing out brief error bursts.

Changing Max data points when a query uses `$__rate_interval` can **also change the rate window** whenever Grafana adjusts auto interval. Hence two screenshots of the same dashboard at different widths or time ranges can differ not only in point count, but also in smoothing level. Check the interpolated macro value before comparing numbers.

### 6.3. Gauges and Short Spikes

Suppose `queue_depth` is a gauge. Querying:

~~~promql
queue_depth{service="checkout"}
~~~

returns values at each evaluation step. If queue depth spikes for 20 seconds between evaluation timestamps 2 minutes apart, the chart can miss that spike completely.

If the operational question is **the maximum observed value within each window**, you can use:

~~~promql
max_over_time(queue_depth{service="checkout"}[5m])
~~~

Each point now represents **the maximum of samples within the 5 minutes preceding the evaluation timestamp**, rather than an instantaneous reading. It helps surface spikes **that were scraped** inside the window, though it still cannot recover events falling completely between scrapes. Excessive step coarsening or non-overlapping windows can still miss details.

Panel titles should reflect the new metric, e.g., **Checkout – max queue depth (rolling 5m)**, so viewers do not mistake it for “current queue depth.”

### 6.4. Histograms and Percentiles

A classic histogram p95 query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval]
    )
  )
)
~~~

Widening the rate window makes estimated p95 reflect requests over a longer span. Shrinking step cannot improve interpolation accuracy across histogram buckets, which is bounded by **latency bucket granularity**. Distinguish **query time resolution** from **histogram bucket resolution**.

## 7. How Resolution Shapes Incident Investigation

Suppose `checkout` suffers heavy timeouts from 14:10–14:11. Signals look different across views:

| View | Benefit | Risk |
| --- | --- | --- |
| 7 days, 400 px panel | Long-term context and baseline | One-minute incident is hard to spot clearly |
| 24 hours, 600 px panel | Narrow down suspicious period | Short peak may be smoothed or missed |
| 30 minutes, 800 px panel | Pinpoint error onset | More noise; must correlate with traffic |
| 5 minutes, wide panel, tiny step | Detailed short-term progression | May exceed source sample density; higher cost with no extra info |

**Practical workflow:**

1. Start wide enough to see the incident in broader context.
2. Note deploys, alerts, or traffic shifts, then select the anomalous window.
3. Zoom into the time range and check the new step/rate window; compare correlated signals.
4. Use Explore to test finer queries or deliberately adjust calculation windows.
5. Pivot to Loki logs and Tempo traces for the exact same timeframe, keeping service/environment/trace IDs where available.
6. Draw conclusions only from real data evidence; the source might not have captured short-lived events.

### 7.1. Why Two Viewers Can See Different Shapes

One engineer views a 1-hour dashboard full-screen at 1,200 px; another views it in a narrow 400 px window. When Max data points tracks width and queries use `$__interval` or `$__rate_interval`, both viewers can see different resolutions and smoothing windows.

To make investigations reproducible, share **absolute time ranges**, filter variables, data source UID, queries, and actual step. When comparing numbers, specify the rate/percentile window. A lone screenshot is no substitute for query context.

### 7.2. Distinguishing “No Anomaly” from “Anomaly Not Visible”

A nearly flat curve has several possible explanations:

- The system was genuinely steady in recorded samples.
- Query step or aggregation was too coarse, hiding a brief change.
- The rate window was too wide, averaging away a spike.
- Source data had missing samples, ingestion lag, or downsampled tiers.
- Series were summed across instances, masking a small failing subset.
- Time range or filter variables excluded the affected target.

Inspect finer-grained data and cross-check logs/traces whenever doubt remains. Never blame a panel bug before checking whether source telemetry captured the event.

## 8. Step Does Not Mean the Same Thing Across All Data Sources

| Source | Data shape | Relationship to resolution |
| --- | --- | --- |
| **Prometheus** | Time series, PromQL range query | `step` sets spacing between expression evaluations |
| **Loki (metric query)** | Time series generated via LogQL like `count_over_time` | Range queries may use step; LogQL window remains a separate parameter |
| **Loki (log lines)** | Timestamped log entries with stream labels | Results depend on line limits, time range, direction; Max data points is not a log line count cap |
| **Tempo (trace search)** | Discrete traces/spans, attributes, durations | Search depends on time range, filters, result limits, sampling/retention; unrelated to time series step |
| **Compatible / other sources** | Depends on plugin, API, and query mode | Check Query inspector or plugin docs for sampling/aggregation rules |

LogQL example producing a time series:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"} |= "timeout" [$__interval]
  )
)
~~~

This counts matching log lines in an **`$__interval` window** at each evaluation timestamp. Changing panel width or time range changes the counting window length; therefore, **never compare numbers from two different resolutions as if they shared the same window**. For consistent log counts across zoom levels, fix the window to match your question (e.g. `[5m]`) and state it in the panel title.

TraceQL search query:

~~~traceql
{ resource.service.name = "checkout" }
~~~

searches matching traces in Tempo. Result count, latency, and coverage depend on Tempo configuration and source telemetry; never apply `T / Max data points` to predict returned trace counts.

## 9. Use Query Inspector to Verify Instead of Guessing

To check the real query step, open a panel and check **Query inspector** (exact name/menu varies by Grafana version). For supported data sources, request/response details and query stats expose the applied query and timing fields.

**Verification steps:**

1. Record time range, approximate panel width, Max data points, and Min interval / Min step.
2. Open Query inspector to find the **actual request**, sent interval/step, and macro-interpolated query (if displayed).
3. Compare point counts, series labels, and timestamp spacing in the response.
4. Change **one parameter at a time** (time range, width, or Max data points), re-run, and note real changes.
5. Check both **evaluation step** and **calculation window**. Never infer step solely from chart curves.
6. Compare against actual scrape cadence and raw sample density if accessible.

If a UI panel does not show step explicitly, inspect the plugin request payload or run the query in Explore; never assume Max data points automatically equals the exact step used by the backend.

### 9.1. Questions to Record When Investigating Resolution

| Question | Why it matters |
| --- | --- |
| What is the absolute time range? | Two users opening “Last 1 hour” at different times query different spans |
| What is the actual query step? | Determines evaluation timestamps and result density |
| What is the metric’s scrape interval? | Sets the ceiling on raw source granularity |
| What did `$__rate_interval` expand to? | Shows smoothing / rate calculation window |
| Are custom Min interval, Min step, or Max data points set? | Explains why narrow/wide panels deviate from simple estimates |
| How many series and points returned? | Assesses cardinality impact and query cost |
| Are there gaps or only downsampled history? | Explains missing detail over long ranges |

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking a 600 px panel always requests exactly 600 points | Misreads point counts and query step | Estimate first, then verify request/response |
| Thinking raising Max data points makes Prometheus scrape faster | Adds evaluation points without real new samples | Check instrumentation and source scrape interval |
| Using `rate(counter[$__interval])` when interval is too short | Too few samples; empty or unstable rate | Consider `$__rate_interval` for Prometheus |
| Confusing query step with `[5m]` window | Misreads trend latency and smoothing | State both step and range-vector window explicitly |
| Using a 10-minute window to hunt a 30-second incident | Error peak gets smoothed away | Zoom in and pick a window matching scrape and question |
| Setting a tiny step across 1,000 series over 30 days | Heavy queries, slow loads, backend limits | Match resolution to timeframe and trim cardinality |
| Naming `max_over_time` as “current value” | Misleads viewers | State the maximum window clearly |
| Comparing error rates across screenshots with different rate windows | Comparing incompatible definitions | Align time range, query, window, and step |
| Treating No data as 0 | Masks collection errors or missing telemetry | Display missing state accurately and investigate source |
| Applying Max data points math to log lines or traces | Misunderstands Loki/Tempo retrieval | Check plugin-specific limits and query modes |
| Tweaking resolution while panel still points to staging | Chases the wrong cause | Verify data source UID and environment variables first |

## 11. Guided Practice Exercises

**Context:** Grafana has a Prometheus data source for `checkout`. Data is scraped roughly every 15 seconds. Panels show requests/s, error rate, and p95 latency; Loki and Tempo support deeper investigation if needed.

### Part A — Manual Estimation

1. Given a **2-hour** range and Max data points **600**, compute baseline step `T/N`.
2. Keep 2 hours, reduce Max data points to **300**; estimate the new baseline step.
3. Keep 600 points, change to **24 hours**; recalculate baseline step.
4. Explain why calculated numbers may not equal the actual `step` in Query inspector.

**Reference answers:**

~~~text
2 hours / 600 points = 7,200 / 600 = 12 seconds
2 hours / 300 points = 7,200 / 300 = 24 seconds
24 hours / 600 points = 86,400 / 600 = 144 seconds
~~~

Panel width, rounding, Min interval / Min step floors, and plugin behavior can cause actual step to differ from simple estimates.

### Part B — Inspecting in Grafana

1. Create a Time series panel with:

   ~~~promql
   sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
   ~~~

   If your lab uses another metric name, substitute a real populated counter; do not treat an empty query from a nonexistent metric as a resolution issue.
2. Select Last 2 hours, leave Max data points at default, open Query inspector, and note step/rate window if shown.
3. Set Max data points to 300, then 1,200; observe point counts, query duration, and curve shape.
4. Switch to Last 24 hours; note changes in step and smoothing.
5. Compare against a fixed `[5m]` expression. Explain **changes from evaluation density** vs. **changes from rate window**.
6. To inspect a brief incident, zoom into the incident window and verify whether sufficient real samples exist.

### Part C — Applying Across Multiple Signals

1. In Loki, compare a LogQL metric query using fixed `[5m]` against one using `[$__interval]`. Notice how counts shift when the macro changes.
2. In Explore Loki, view raw log lines during the error window; do not infer log counts read from a time series’s Max data points.
3. In Tempo, open a known trace ID (if available). Explain why traces are not “step-sampled time series points” like PromQL.
4. Note remaining caveats: missing data, sampling, retention, or mismatched labels.

**Pass criteria:** Learners explain the `time range / Max data points` relationship, read actual step where tooling exposes it, separate step from scrape interval and rate window, understand detail vs. cost trade-offs, and know when to verify source telemetry.

## 12. Key Takeaways

In Grafana, **panel width suggests how many points to render; Max data points and time range guide resolution; plugins and configured constraints determine the actual query step**. In Prometheus, query step sets evaluation timestamps, scrape interval sets raw data granularity, and `rate` window sets smoothing duration—three distinct concepts.

When a dashboard is too slow, overly smooth, or misses an error peak, trace **time range → Max data points / panel width → Min interval / Min step → query step → rate window → source data**. Use Query inspector and Explore to verify, and combine Loki logs and Tempo traces during incident investigation. Good resolution provides enough detail to answer operational questions verifiably without overloading backends.
