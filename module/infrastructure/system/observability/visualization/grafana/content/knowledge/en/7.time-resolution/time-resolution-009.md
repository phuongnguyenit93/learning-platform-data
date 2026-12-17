# Distinguishing Display Sampling from In-Query Calculation Windows

A Grafana panel displays **1 hour of data**, plots points **1 minute apart**, yet computes **request rate over a 5-minute window**. Those three numbers describe three separate things. Mixing them up leads learners to conclude “Grafana skipped 4 minutes of data,” or “each point counts requests occurring strictly within 1 minute.” Neither assumption is necessarily true.

This lesson belongs to the **Time and Resolution** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Across the module, learners design dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. Here the focus is understanding **selected timeframe**, **queried/displayed timestamps**, and **how much data each calculation consumes** before interpreting any curve.

> **Rule to remember:** **Time range** defines *which period we inspect*; **query step/resolution** defines *at which timestamps we evaluate and usually plot results*; **calculation window (range window)** defines *how far back each evaluation looks*. **Scrape interval**, meanwhile, is how often the source collects raw samples. They interact, yet are distinct.

## 1. Learning Objectives

After this lesson, learners can:

1. Separate **dashboard time range**, **refresh interval**, **scrape interval**, **query step**, **Max data points**, and **range window**.
2. Read the exact meaning of **PromQL range selector `[5m]`** when a panel renders points spaced 30 seconds or 2 minutes apart.
3. Understand how **`$__interval`**, **`$__interval_ms`**, **`$__range`**, and **`$__rate_interval`** affect Grafana queries.
4. Pick suitable resolutions and calculation windows for **`rate`**, **`increase`**, **`avg_over_time`**, **`max_over_time`**, and **`min_over_time`**.
5. Explain why resizing panel width or changing time range alters curve shapes even when source data hasn’t changed.
6. Recognize risks of missing spikes, hiding brief outages, over-smoothing, sparse data, or mistaking **No data** for **0**.
7. Verify expressions, step, and actual point counts using **Query inspector**, **Inspect → Data**, and Explore tests.

## 2. Four Time Layers in a Grafana Chart

Suppose Prometheus scrapes a target every **15 seconds**. An operator opens a dashboard for **1 hour**, and Grafana asks the backend to evaluate the query every **1 minute**. The query is:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

The table separates four independent values:

| Concept | Example | What does it govern? | Where controlled |
|---|---|---|---|
| **Scrape interval** | 15 seconds | How often Prometheus polls metrics from the target | Prometheus scrape / job config |
| **Dashboard time range** | Last 1 hour | Overall timeframe of results to view | Grafana time picker |
| **Query step / resolution** | 1 minute | Evaluation timestamps of the range query and spacing of requested points | Grafana panel/query and data source |
| **Calculation window** | `[5m]` | How far back **`rate`** inspects samples at each evaluation point | PromQL / LogQL expression |

Meanwhile, a **refresh interval** like **30 seconds** is just the schedule for **re-running queries to update the dashboard**. It never sets scrape interval, never forces step to 30 seconds, and never replaces **`[5m]`**.

### 2.1. Visualizing the Timestamps

Suppose Prometheus stored samples at 09:55:00, 09:55:15, 09:55:30, … One range query evaluates at 10:00, 10:01, and 10:02:

~~~mermaid
flowchart TD
    S["Scrape metric every 15s<br/>raw samples stored in Prometheus"] --> Q["PromQL range query<br/>time range: 1 hour, step: 1 minute"]
    Q --> A["Eval at 10:00<br/>rate reads 5m window before 10:00"]
    Q --> B["Eval at 10:01<br/>rate reads 5m window before 10:01"]
    Q --> C["Eval at 10:02<br/>rate reads 5m window before 10:02"]
    A --> V["Result points at 10:00, 10:01, 10:02..."]
    B --> V
    C --> V
    V --> G["Grafana Time series panel"]
~~~

Adjacent windows **overlap by 4 minutes** when step is 1 minute and window is 5 minutes. Each point does not measure one isolated “minute”: it is **recomputed over a sliding window**. That makes `rate` curves smoother and means consecutive points are correlated.

### 2.2. Short Example at Three Timestamps

| Result evaluation timestamp | Query step | Data span read by `rate(...[5m])` |
|---|---|---|
| 10:00 | 1 minute | Roughly 09:55 to 10:00 |
| 10:01 | 1 minute | Roughly 09:56 to 10:01 |
| 10:02 | 1 minute | Roughly 09:57 to 10:02 |

This table simplifies window descriptions; the query engine enforces exact boundary inclusion and sample selection rules. **`rate`** does not blindly subtract two boundary points: it computes slope across counter samples inside the range, handles counter resets, and extrapolates across boundaries as needed.

## 3. Time Range, Query Step, and Plotted Point Count

### 3.1. Time Range Answers “How Long Are We Viewing?”

The Grafana time picker can select:

- **Last 15 minutes**: tracking an active incident.
- **Last 1 hour**: inspecting before and after an anomaly.
- **Last 24 hours**: spotting daily variations.
- **Absolute range**: reproducing a confirmed past incident, e.g., 13:45 to 14:30.
- **Panel-specific time range** where configured: individual panels may override dashboard bounds and must label that clearly to avoid miscomparison.

Switching from 1 hour to 24 hours changes the **set of evaluation timestamps** and normally causes Grafana to propose a **larger step** to keep point counts manageable. It never changes Prometheus’s scrape cadence.

### 3.2. Query Step Answers “At Which Timestamps Do We Evaluate?”

A Prometheus range query works conceptually like:

~~~text
query_range(
  query = "sum(rate(http_requests_total{service='checkout'}[5m]))",
  start = 09:00,
  end = 10:00,
  step = 60s
)
~~~

This illustrates logical Prometheus API parameters, **not PromQL syntax to paste into the query box**. With start/end aligned to exact minutes, the expression evaluates ~**61 times**, once per minute from 09:00 to 10:00. Each result still uses a **5-minute** window ending at its evaluation timestamp.

Estimated point count per series:

~~~text
point_count ≈ (time_range_duration / query_step) + 1
~~~

Actual returned points vary with timestamp alignment, missing data, query mode, transformations, and backend responses.

| Time range | Step | Approximate evaluations per series |
|---|---|---:|
| 1 hour | 15 seconds | 241 |
| 1 hour | 1 minute | 61 |
| 1 hour | 5 minutes | 13 |
| 6 hours | 1 minute | 361 |
| 24 hours | 5 minutes | 289 |

**Larger steps** yield fewer evaluation timestamps. On fast-changing metrics, panels can miss brief spikes **if the per-point expression does not preserve extremes**. Yet a large step does not mean the backend reads only one raw sample per step: **`rate(...[5m])`** still reads all scraped samples inside each 5-minute window.

### 3.3. Max Data Points and Panel Width

Grafana generally estimates **query resolution** from the displayed timeframe and a **target point count** tied to chart pixel width. Panels expose **Max data points** to cap how many timestamps are queried for plotting.

For example, a 1-hour range targeting ~120 points yields a raw step around:

~~~text
3600 seconds / 120 points ≈ 30 seconds per point
~~~

In practice, Grafana / data sources apply rounding, **Min interval / Min step**, backend limits, or other interpolation rules—so **you are not guaranteed an exact 30s step or exactly 120 points**.

- Raising Max data points requests a **smaller step** (finer detail).
- Lowering Max data points requests a **larger step** (fewer points).
- Resizing panel width can trigger step recalculation.
- Max data points **never alters Prometheus’s scrape interval**.

**Do not equate “display sampling” with “discarding raw data”:** the backend can inspect many raw samples per calculation while returning fewer result points, and visualizations can further adjust how points are drawn.

### 3.4. Min Interval, Min Step, and Min Time Interval

Setting names vary across Grafana versions, plugins, and configuration scopes. Semantically:

- **Min interval** (or minimum panel/query interval) stops Grafana from picking overly tiny point/bucket intervals.
- For **Prometheus**, **Min step** in the query editor sets a floor on query step; when computing **`$__rate_interval`**, Grafana uses the data source’s scrape interval or query Min step as configured.
- Data source **Scrape interval** documents true collection cadence. Shrinking step cannot invent data that was never scraped.
- Panel/query **Min interval** is **not automatically** used as the scrape interval input for **`$__rate_interval`**. Check both Prometheus source settings and actual expanded queries.

When a panel has sparse points, avoid blindly tweaking any setting labeled **interval** before confirming whether it governs **query resolution**, **scraping**, or **range window**.

## 4. What Is an In-Query Calculation Window?

### 4.1. Range Selector `[5m]` Gathers Multiple Samples per Evaluation

In PromQL:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

**`[5m]`** selects **counter samples from the trailing 5 minutes at each evaluation timestamp**. **`rate`** estimates counter growth rate, normally in **requests/second**. It needs enough samples; a single sample cannot yield a valid rate.

The **`[5m]`** window does NOT mean:

- Grafana displays only 5 minutes.
- The panel plots strictly one point every 5 minutes.
- Prometheus scrapes every 5 minutes.
- Every point equals “requests strictly within 5 minutes” regardless of unit.

Other functions use windows too, with very different outputs:

| Illustrative expression | Suitable metric type | What each point represents |
|---|---|---|
| **`rate(counter[5m])`** | Counter | Average estimated growth rate, per second (`/s`) |
| **`increase(counter[5m])`** | Counter | Estimated total growth over 5 minutes, in counter units |
| **`avg_over_time(gauge[5m])`** | Gauge | Mean of gauge samples inside window |
| **`max_over_time(gauge[5m])`** | Gauge | Maximum observed sample inside window |
| **`min_over_time(gauge[5m])`** | Gauge | Minimum observed sample inside window |
| **`count_over_time(metric[5m])`** | Time series | Number of stored samples in window—**not event count** unless each sample encodes one event |

**`rate`** and **`increase`** assume monotonic counters (reset-aware), whereas gauges rise and fall freely. Never run `rate` on a gauge and read it as requests/second merely because PromQL didn’t reject the syntax.

### 4.2. Wide Windows Smooth Curves While Delaying Reaction

Suppose HTTP 5xx requests spike for **30 seconds** and recover. Under **`rate(...[1m])`**, the spike stands out sharply; under **`rate(...[15m])`**, the impact spreads across 15 minutes and peak height drops.

Wide windows have strengths: steadier on sparse metrics or low traffic, less noisy. Drawbacks: **masking brief peak magnitude**, dragging elevated values past the end of the incident, and obscuring exact start/end bounds.

Overly short windows risk sample starvation, frequent **No data** gaps, noisy spikes, and high sensitivity to scrape jitter or missed scrapes.

**No single window fits every question.** Overview dashboards often favor steady signals, whereas rapid incident triage benefits from shorter windows to locate sharp transitions.

### 4.3. Small Query Step Cannot Restore Spikes Smoothed by a Wide Window

Keeping **`rate(...[15m])`** while shrinking step from 1 minute to 15 seconds produces **more points** of **the exact same 15-minute rolling average**. The line gains X-axis point density, yet **never becomes a 15-second signal**.

Conversely, keeping **`rate(...[1m])`** while raising step from 15 seconds to 5 minutes evaluates sparsely and can step right over bursts between evaluations. Both parameters shape charts via completely separate mechanisms.

## 5. `$__interval`, `$__range`, and `$__rate_interval` in Grafana

To avoid rewriting parameters on every zoom, Grafana provides **built-in interval variables/macros** expanded prior to querying; actual values depend on panel, time range, data source, and configuration.

### 5.1. `$__interval`: Target Spacing Between Query Points

**`$__interval`** represents the resolution interval Grafana calculates, roughly:

~~~text
$__interval ≈ (to - from) / resolution
~~~

This is a conceptual approximation; actual values follow rounding and interval floors.

For a 1-hour range at ~120 target points, **`$__interval`** lands near **30s**.

**Use cases:** choosing bucket sizes for time-grouped queries, e.g., SQL data sources with supported time-grouping macros, or LogQL windows when adaptive buckets are desired and changing window semantics on zoom is acceptable.

**Special warning for counters:** never default to **`[$__interval]`** inside Prometheus **`rate`**. When zoomed-in intervals drop below scrape cadence (or match a single scrape), windows lack enough samples; Grafana provides **`$__rate_interval`** for that purpose.

### 5.2. `$__interval_ms` and `$__range`

- **`$__interval_ms`**: interval expressed in **milliseconds** for data sources/macros needing that unit.
- **`$__range`**: total length of the active **time range** (e.g., **`1h`**)—not resolution and not scrape cadence.
- **`$__range_s`** or **`$__range_ms`**: range duration in seconds or milliseconds where supported by the plugin.

Switching the dashboard from **Last 1 hour** to **Last 24 hours** changes **`$__range`** from **`1h`** to **`24h`**, while **`$__interval`** scales with requested point count and panel width.

**Caution:** **`rate(counter[$__range])`** turns every point into a trailing average across **the entire range length** before each evaluation timestamp. Outside very narrow analytical uses, it produces near-flat curves incorporating pre-window data and hiding local spikes.

### 5.3. `$__rate_interval`: Dedicated Rate Window for Prometheus

Grafana provides **`$__rate_interval`** in Prometheus queries to choose safer windows for **`rate`** and similar counter functions. Per Grafana’s standard Prometheus calculation:

~~~text
$__rate_interval = max(
  $__interval + scrape_interval,
  4 * scrape_interval
)
~~~

Here **`scrape_interval`** comes from the Prometheus data source config or matching query Min step—not merely from widening a panel. The formula keeps windows wide enough for reliable samples and prevents boundary misses between evaluation points.

**Illustrative example** with a **15-second** scrape interval:

| Query step / `$__interval` | `$__interval + 15s` | `4 × 15s` | Derived `$__rate_interval` |
|---|---:|---:|---:|
| 15s | 30s | 60s | **60s** |
| 30s | 45s | 60s | **60s** |
| 1m | 1m15s | 60s | **1m15s** |
| 2m | 2m15s | 60s | **2m15s** |
| 5m | 5m15s | 60s | **5m15s** |

These values **illustrate the formula** assuming scrape interval / Min step equals 15 seconds. Inspect Query inspector to verify the live interpolated expression on your instance.

**Two misconceptions to avoid:**

1. **`$__rate_interval`** is not an alias for **`$__interval`**; the two can expand to very different durations.
2. **`$__rate_interval`** usually **grows with resolution** over wide time ranges. Zooming out or shrinking panel width can **lengthen the rate window itself**, reshaping and smoothing the curve. When comparing periods under a strict fixed definition, use **`[5m]`** or an explicitly sized constant window.

### 5.4. Recommended Query Pattern

With counter **`http_requests_total`**, a clean Prometheus query is:

~~~promql
sum(
  rate(
    http_requests_total{env="prod", service="checkout"}[$__rate_interval]
  )
)
~~~

Apply **`rate` to each individual counter before `sum`** so resets on each series are handled properly. Prometheus evaluates the expression at steps selected by Grafana, while **`rate`** inspects samples across the interpolated **`$__rate_interval`** window at each step.

**When an SLI/SLO requires a fixed window:** if your organization defines a metric strictly over **5 minutes**, keep **`[5m]`** rather than letting zoom shift window semantics invisibly. Alert rules likewise should base windows on signal meaning and collection cadence, never on dashboard panel widths.

## 6. Deep Dive: Same Data, Three Different Charts

Suppose `checkout` exports counter **`http_requests_total{status="500"}`** scraped every 15 seconds. During a hypothetical error burst:

- From 10:00 to just before 10:02, HTTP 5xx errors spike sharply.
- After 10:02, the service recovers.
- The operator inspects 09:45–10:30.

### 6.1. Mode A — 1-Minute Window, 15-Second Step

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[1m]))
~~~

The chart shows a sharp spike near 10:00. Because a 1-minute window holds limited samples at a 15-second scrape, occasional delayed/missed scrapes can add jitter or gaps.

### 6.2. Mode B — 5-Minute Window, 15-Second Step

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
~~~

Same plotted timestamp count as Mode A, yet every point aggregates 5 minutes of history. The signal is steadier, peak height is lower, and elevated values linger **past 10:02** while outage samples stay inside the trailing 5-minute window.

### 6.3. Mode C — 5-Minute Window, 5-Minute Step

Still **`[5m]`**, but step is 5 minutes. Evaluations return sparsely at 09:55, 10:00, 10:05, 10:10…

A 2-minute outage still raises the 10:05 point substantially, yet resolution is too coarse to pinpoint 10:00–10:02 precisely. Never conclude “the error happened at 10:05” solely because the highest plotted point sits at 10:05.

### 6.4. Comparison Table

| Setup | Result points | Each point uses | How to read it accurately |
|---|---|---|---|
| A: 15s step, `[1m]` rate | Dense | Samples from prior 1 minute | Reacts quickly; noisier when scrapes are sparse |
| B: 15s step, `[5m]` rate | Dense | Samples from prior 5 minutes | Smoother; peak spreads over time |
| C: 5m step, `[5m]` rate | Sparse | Samples from prior 5 minutes at sparse ticks | High-level overview; hard to pinpoint exact onset |

**Common mistake:** switching from B to C, seeing fewer plotted points, and concluding **Prometheus started scraping less frequently**. Only **query step** changed; scrape cadence never follows Grafana’s point count.

## 7. Not Every Metric Calls for `rate`

### 7.1. Counters: `rate` vs. `increase` Return Different Quantities

A counter tracks cumulative events since process start. To read **average per-second request rate** in a window:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

To read **estimated counter growth over the 5-minute window**:

~~~promql
sum(increase(http_requests_total{service="checkout"}[5m]))
~~~

In units, **`rate`** is requests/second while **`increase`** is total requests in the window (possibly fractional due to PromQL extrapolation). Widening the window from 5 to 15 minutes triples **`increase`** even at steady RPS. Thus:

- To compare traffic intensity across timeframes, **`rate`** usually works better.
- To estimate total events inside a strictly defined window, use **`increase`** over that window.
- **Never sum `increase` values across overlapping sliding points** and call it a period total—events get counted multiple times.

### 7.2. Gauges: Instantaneous Readings vs. Window Aggregations

Gauges move up and down, such as **CPU usage ratio**, **memory used bytes**, **queue depth**, or **`up`**.

Suppose **`queue_depth{service="checkout"}`** tracks queue backlog:

**Value at each evaluation timestamp (instant vector selector):**

~~~promql
queue_depth{service="checkout"}
~~~

**Average across samples in the last 5 minutes:**

~~~promql
avg_over_time(queue_depth{service="checkout"}[5m])
~~~

**Maximum observed value in the last 5 minutes:**

~~~promql
max_over_time(queue_depth{service="checkout"}[5m])
~~~

If queue depth spikes for 30 seconds, sparse **instant** evaluations may step right past the peak. **`max_over_time`** catches the spike **as long as Prometheus scraped it** inside the window. No query function can reconstruct a spike that occurred completely between scrapes.

### 7.3. `up`: Catching Brief Scrape Failures Requires Understanding Raw Samples

Prometheus generates **`up`** on scrapes: typically **1** on success and **0** on scrape failure. Compare two queries:

~~~promql
up{job="checkout"}
~~~

~~~promql
min_over_time(up{job="checkout"}[5m])
~~~

If a single **`up=0`** sample falls inside the window, **`min_over_time`** evaluates to **0** across evaluations containing that sample—even when newer samples return to 1. Minimum-over-window exposes brief scrape drops missed by sparse instant evaluations.

Still, note the limits:

- If a target leaves config / service discovery entirely, the **`up`** series disappears instead of emitting 0.
- If scrape interval exceeds outage duration and no scrape hits the outage, Prometheus never records `up=0`.
- If query step exceeds `[5m]`, a failed sample can still sit entirely between evaluation windows.
- **No data** is not **`up=0`**: missing data never proves a target stayed healthy.

## 8. Display Sampling vs. Bucketing in Loki and SQL

**Step** and **calculation window** exist beyond Prometheus too.

### 8.1. LogQL: Log Lines per Window vs. Log Rate

Suppose Loki receives stream **`service="checkout"`** containing **`timeout`**.

**Average timeout log lines/second over 5 minutes:**

~~~logql
sum(rate({service="checkout"} |= "timeout" [5m]))
~~~

**Count of timeout log lines per 5-minute window:**

~~~logql
sum(count_over_time({service="checkout"} |= "timeout" [5m]))
~~~

Suppose the panel queries every 30 seconds:

- **`rate(...[5m])`** returns sliding 5-minute rates every 30 seconds.
- **`count_over_time(...[5m])`** returns sliding 5-minute counts every 30 seconds.
- Summing every **`count_over_time`** point on the panel **double-counts** across overlapping windows.
- Changing step to 5 minutes cuts plotted point count, while **`[5m]`** remains a 5-minute window.

Log rate measures **matching log lines**, not failed HTTP requests. One request can emit zero logs or ten logs.

**Note:** Loki enforces query limits, ingestion lag, retention, and timestamp rules. When comparing against Prometheus, verify shared time ranges and never confuse ingest lag with event timing.

### 8.2. SQL: Time Buckets Are Non-Overlapping Groups

Given an illustrative PostgreSQL table **`http_events(ts, service, status)`**, you can group by minute with Grafana time macros:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  COUNT(*) AS request_count
FROM http_events
WHERE $__timeFilter(ts)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1;
~~~

This counts **events inside non-overlapping 1-minute buckets** (per query semantics), unlike Loki’s **sliding 5-minute window** in **`count_over_time(...[5m])`**.

Using **`$__interval`** inside a supported SQL grouping macro can widen buckets from 1 minute to 5 minutes when zooming out. That **redefines per-bucket event counts**, rather than merely dropping plotted points. Exact macro syntax depends on the SQL data source plugin.

### 8.3. Tempo: Trace Sampling Is a Separate Dimension

Tempo traces consist of timestamped **spans**. **Trace sampling** governs which requests get stored, whereas **query step** and **rate windows** primarily apply to time-series queries. When using TraceQL metrics where supported, verify their specific resolution, windows, and aggregations—**never apply Prometheus formulas mechanically to every Tempo query**.

When jumping from a metric panel to a trace via exemplars, data links, or **`trace_id`** logs, a missing trace can reflect sampling, retention, or ingestion lag—not coarse chart plotting in Grafana.

## 9. How Resolution, Spikes, and No Data Interact

### 9.1. Why Do Charts Look “Smoother” When Zooming Out?

Over 24 hours, Grafana usually picks a coarser resolution than over 15 minutes. If the query uses **`$__rate_interval`**, the calculation window widens too. Thus **two independent mechanisms** smooth the curve:

1. **Fewer evaluation timestamps** because query step increased.
2. **Longer averaging period per point** because rate window increased.

Separate these two effects when reading charts. Test by pinning **`rate(...[5m])`** while varying Max data points, then pinning Max data points while comparing **`[1m]`** vs. **`[15m]`**.

### 9.2. When Resolution Exceeds Scrape Cadence

If Prometheus scrapes every 30 seconds while Grafana asks for points every 1 second, most timestamps have no **new raw sample**. On standard gauges, Prometheus reuses the most recent sample within lookback, yielding flat repeated values across adjacent seconds. On **`rate(...[10s])`**, queries lack enough samples and return blank gaps.

Requesting excessive points **adds no source telemetry**—it merely increases query cost and browser load.

### 9.3. When Resolution Is Too Coarse for an Outage

If an outage lasts 45 seconds while step is 10 minutes, sparse instant evaluations like **`up`** or fast gauges can miss it entirely. Remedies:

- Narrow the time range and shrink query step for finer inspection.
- Use **`min_over_time`**, **`max_over_time`**, or question-appropriate functions to capture extremes inside windows, provided source scrapes recorded the event.
- Inspect logs or traces at that exact timestamp for corroborating evidence.
- Verify alert rules when brief incidents require proactive detection; dashboards never replace alerting.

### 9.4. Why Does No Data Appear?

**No data** can result from absent series, wrong label filters, failed scrapes, ingestion lag, expired retention, or calculation windows too narrow for a function to return values. Distinguish:

| Visual state | Possible meaning | What to check |
|---|---|---|
| **0** | Query returned numeric 0 | Actual metric, time range, formula definition |
| **No data** | No matching series or valid points | Filters, target health, range, retention, window |
| **Gap / null** | Timestamp missing a value inside a series | Scrape cadence, errors, missing values, step |
| **Flat line** | Steady value or lookback/window smoothing | Raw samples, window, resolution |
| **Lower peak** | Wide window or coarse aggregation/step | Zoom in, fixed window, `max_over_time` |

Never force transformations to replace all **No data** with 0 on incident dashboards; doing so hides telemetry collection failures.

## 10. Picking Step and Window by Observability Goal

No single setup fits every dashboard. Start from the **operational question**:

| Goal | How to set display step | How to set calculation window | Watch out for |
|---|---|---|---|
| Monitor 1-hour service health | Fine enough to spot multi-minute shifts | Rate window holding enough samples for scrape cadence | Overly wide windows delay signal reaction |
| Track 5-minute SLI/SLO | Step fitting screen width and load | **Fixed `[5m]`** matching SLI definition | Zooming alters meaning if dynamic macro replaces `5m` |
| Catch short gauge spikes | Relatively small step when zoomed in | **`max_over_time`** with sensible window | Unscraped spikes cannot be recovered |
| Catch transient scrape drops | Fine step or window coverage | **`min_over_time(up[...])`** | `up` vanishes if target disappears from discovery |
| Review 7-day trends | Larger step to avoid excessive points | Window tuned to metric; fixed or intentionally scaled | Short peaks/outages get diluted |
| Analyze incident timeout logs | Fine step across incident span | Suitable `rate`/`count_over_time` window | Ingestion lag; log rate differs from request rate |
| Compare metrics & logs in one panel | Verified range and resolution | Meaningful window per source | Matching timestamps do not prove shared causality |

**Separate “bucket width” from “evaluation spacing”:** when queries build buckets with **`$__interval`**, changing interval **alters backend aggregation**. When queries use a fixed **`[5m]`** window, changing step usually only changes evaluation timestamps. Always read the actual query before guessing which happened.

## 11. Grafana Lab: Controlling Two Independent Knobs

This lab assumes Grafana connects to a populated Prometheus instance. If **`http_requests_total`** is absent, use **`up`** to test step and **`min_over_time`**; never alter shared instrumentation or Prometheus configs.

### 11.1. Setup

1. Open Grafana, pick an editable practice dashboard, or create a new one.
2. Add a **Time series** panel with **Prometheus** data source.
3. Set range to **Last 1 hour**; note dashboard timezone.
4. Locate **Query options** in the panel editor: **Max data points**, **Min interval**, or **Min step** if exposed.
5. Name the panel clearly, e.g., **Lab - Query step and rate window**.

You can also test expressions in **Explore**, though adjusting Max data points is usually clearer in the **panel editor**.

### 11.2. Experiment A — Hold Window Constant, Vary Resolution

Use an active metric:

~~~promql
sum(up)
~~~

This has no range selector: it evaluates series status at each timestamp.

1. Keep **Last 1 hour**.
2. Set Max data points low, e.g., **60** if allowed, and run.
3. Open **Query inspector**, record actual **step**/interval (if shown) and point count in **Inspect → Data**.
4. Raise Max data points, e.g., to **600**, and re-run.
5. Record point counts, timestamp spacing, and curve shape.
6. Check: did you alter Prometheus’s **scrape interval**? **No**; you changed only query/display resolution.

**Prediction:** unless capped by Min step/Min interval or backend rules, step drops as target point count rises. On sparse sources, extra query points do not equal extra real scrapes.

### 11.3. Experiment B — Hold Step Constant, Vary Calculation Window

If Prometheus has a request counter, test sequentially:

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
~~~

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
sum(rate(http_requests_total{service="checkout"}[15m]))
~~~

Hold **time range, Max data points, and Min step/interval** constant, then:

1. Compare smoothness across the three curves.
2. Spot any **No data** gaps or jitter when sample counts are low.
3. Check how long elevated values linger after a spike ends.
4. Confirm **every value is requests/second**, not total requests across the window.
5. Note that **query step did not change**, yet calculations at every point changed with window size.

If your lab only has **`up`**, test:

~~~promql
min_over_time(up[1m])
~~~

~~~promql
min_over_time(up[5m])
~~~

This takes **minimum over gauge `up`**, not counter rate. Differences show up only when `up=0` samples exist; when all targets stay healthy, both stay flat at 1.

### 11.4. Experiment C — Fixed Window vs. `$__rate_interval`

On the **same counter and filters**, create Queries A and B:

**A — Fixed window:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**B — Grafana adaptive rate window:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
~~~

1. View both over **Last 1 hour**.
2. Open **Query inspector** to check B’s interpolated window.
3. Expand range to **Last 24 hours**, observing whether step and B’s window widen.
4. Compare A and B: when B widens, trends can diverge even over identical time ranges.
5. Narrow down to **Last 15 minutes** and re-check.

If Query inspector omits full interpolated text, inspect raw request payloads exposed in your Grafana version or check data source configs. Never guess window widths from curves alone.

### 11.5. Experiment D — Optional Loki Extension

If Loki has a populated log stream, test a LogQL metric query:

~~~logql
sum(rate({service="checkout"} |= "error" [5m]))
~~~

Vary **step** while holding **`[5m]`** fixed; then hold step fixed and swap **`[1m]`** and **`[15m]`**. Explain results via **evaluation timestamps** and **log-counting windows**, without confusing them with Prometheus scrape cadences.

### 11.6. Results Worksheet

| Test | Time range | Actual query step | Window in expression | Points / series observed | Notes |
|---|---|---|---|---|---|
| A1: Low Max data points | 1h | From Inspector | None (no range selector) | From Data | Did step rise? |
| A2: High Max data points | 1h | From Inspector | None (no range selector) | From Data | Did real info increase? |
| B1: `rate [1m]` | 1h | Similar to B2 | 1m | Per lab data | Noisy or No data? |
| B2: `rate [5m]` | 1h | Similar to B1 | 5m | Per lab data | Smoother or slower reaction? |
| C1: Fixed `[5m]` | 24h | From Inspector | 5m | Per lab data | Window remains constant |
| C2: `$__rate_interval` | 24h | From Inspector | Interpolated window | Per lab data | Did window widen? |

Change **one factor at a time** per experiment. With live streaming data, switch to an absolute time range to prevent clock drift between runs.

## 12. Designing and Reading Production Dashboards

### 12.1. Name the Measured Quantity, Not Just a Generic Noun

Calling a panel “Requests” is ambiguous:

| Clearer title | Query | Unit to display |
|---|---|---|
| Request rate 5m | **`rate(counter[5m])`** | requests/s |
| Total requests in 5m window | **`increase(counter[5m])`** | requests in 5m |
| Max observed queue depth 5m | **`max_over_time(gauge[5m])`** | items |
| Average queue depth 5m | **`avg_over_time(gauge[5m])`** | items |
| ERROR log count in 5m | **`count_over_time(logs[5m])`** | log lines / 5m |
| ERROR log rate 5m | **`rate(logs[5m])`** | log lines/s |

Panel titles, tooltips, and runbooks should explicitly state the **measurement window** whenever it impacts operational decisions.

### 12.2. Alerting Runs on Its Own Evaluation Schedule

Alert rules evaluate on the alerting backend’s own schedule—for example, evaluating **`rate(...[5m])`** once every minute. Alert evaluation cadence (**1 minute**) and rate window (**5 minutes**) remain distinct and are completely unaffected by dashboard panel widths.

Thresholds, pending/`for` durations, evaluation intervals, and No data handling belong in rule definitions. Never argue “the dashboard didn’t show the spike, so the alert misfired” when both sides differ in step, window, math, or evaluation instant.

### 12.3. Building Metrics–Logs–Traces Links

If metrics show elevated errors at **10:05** under a **`[5m]`** rate query, that high point reflects failed requests occurring over **several preceding minutes**. When linking to Loki/Tempo:

1. Pass a time range wide enough to cover **the anomaly’s calculation window**, not just a few seconds around the plotted timestamp.
2. Account for ingestion lag, clock skew, and service/region labels per source.
3. Use **`trace_id`** or request ID where available to correlate exact transactions.
4. Separate **temporal correlation** from causal proof.
5. Returning to the dashboard, confirm recovery using the exact same window definition rather than swapping math mid-incident.

## 13. Common Errors and Fixes

| Symptom | Confusion or likely cause | Fix |
|---|---|---|
| “Raised Max data points but saw no new detail” | Scrape cadence unchanged, or Min step/backend floor active | Check scrape interval, actual step, raw sample count |
| “Spike vanished when zooming out” | Coarser step or wider rate window | Check Query inspector; zoom in, test fixed window / `max_over_time` |
| “`rate` returned No data” | Window shorter than scrape, missing samples, or bad filter | Verify range selector, scrape interval, raw counter, use `$__rate_interval` |
| “Chart lags logs by a few minutes” | Rate points sit at window end, ingest lag, or clock skew | Inspect window bounds, timestamps, and ingest delay |
| “Line stays flat despite changing Max data points” | Wide calculation window smooths data; extra points don’t change aggregation | Hold step constant and test narrower calculation windows |
| “`rate [5m]` point read as 5-minute request total” | Confused `rate` with `increase` | Label `/s` unit; use `increase` for window totals |
| “Summed `count_over_time` points for period total” | Overlapping sliding windows | Compute period total in backend; never sum overlapping windows |
| “One failed scrape missed on overview” | Coarse step on instant selector or unhit evaluation tick | Try `min_over_time`, check raw `up`, logs, and alerts |
| “Min interval and `$__rate_interval` behaved unexpectedly” | Confused panel Min interval with Prometheus scrape / Min step | Inspect data source config, query editor, and interpolated query |
| “Set 10s refresh yet chart shows no finer detail” | Refresh only re-runs queries; never changes step or scrape | Inspect query step, Max data points, and source |
| “5xx curve and ERROR log count don’t match” | Different event semantics, windows, ingest lag, sampling | Align question, units, and timestamps; inspect sample logs/traces |
| “24h chart differs from 1h chart on identical query” | Macro window grew on zoom, or step skipped brief bursts | Fix calculation window for consistent comparisons |
| “0 and No data look identical” | Value mapping/transformation or missing-data fill rule | Render and handle missing data intentionally |
| “Widened window to stop No data, then missed spikes” | Unbalanced stability vs. sensitivity trade-off | Pick window from scrape cadence and goal; pair with detail panels |

## 14. Self-Check Questions

**Question 1.** Prometheus scrapes every 15 seconds. A panel spans 2 hours, uses query step 1 minute, and runs **`rate(counter[5m])`**. Does each point represent the rate over strictly the last 1 minute?

**Question 2.** An operator changes **Max data points** from 100 to 1,000. Does Prometheus automatically shift its scrape interval from 15 seconds to 1.5 seconds?

**Question 3.** A query uses **`rate(counter[$__interval])`** where **`$__interval`** evaluates to 5 seconds while Prometheus scrapes every 30 seconds. Why can results turn empty, and which variable helps here?

**Question 4.** Why can **`rate(counter[15m])`** stay elevated minutes after a 1-minute outage ended?

**Question 5.** In Loki, **`count_over_time(logs[5m])`** evaluates every 30 seconds. Can you sum all plotted points to compute total logs over 1 hour?

**Question 6.** A target hit **`up=0`** once and recovered, yet a 5-minute **`up`** overview panel missed it. Which expression helps surface it, and what are its limits?

**Question 7.** A dashboard uses **`rate(counter[$__rate_interval])`** across both 15-minute and 7-day views. Are both charts guaranteed to measure rate over equal-length windows?

### Suggested Answers

1. **No.** Results evaluate every minute, yet each point inspects **5 minutes** prior to that timestamp; adjacent windows overlap.
2. **No.** Max data points guides Grafana’s requested output resolution and never alters scrape configs.
3. A 5-second window lacks ≥2 samples on a 30s scrape. For Prometheus rates, use **`$__rate_interval`** and check scrape/Min step configs—valid raw samples are still required.
4. The sliding 15-minute window still covers outage samples, so `rate` decays gradually after traffic normalizes.
5. **No.** Adjacent 5-minute windows overlap by 4 minutes 30 seconds; summing them counts log events multiple times.
6. Try **`min_over_time(up[5m])`** with an appropriate step, assuming `up=0` was scraped. If scrapes missed the outage, the series vanished, or step is too coarse, it still may not show.
7. **Not guaranteed.** `$__rate_interval` widens alongside `$__interval` at wide ranges/resolutions; verify interpolated queries when strict definition parity is needed.

## 15. Time Series Panel Design Checklist

- [ ] Know the actual source **scrape interval** or telemetry cadence.
- [ ] Pick a **time range** matching the operational scenario.
- [ ] Separate **query step** from **`[5m]` calculation windows**.
- [ ] Treat **refresh** solely as query re-execution cadence, not scrape or step.
- [ ] Inspect **Max data points**, **Min interval / Min step**, and actual outputs in Inspector.
- [ ] Use **`$__rate_interval`** for adaptive Prometheus rates, or a fixed window when metric definitions require constancy.
- [ ] Know that changing **`$__interval`** alters buckets/windows wherever embedded in expressions.
- [ ] Separate **`rate` (`/s`)** from **`increase` (window delta)** and **`count_over_time`**.
- [ ] Never sum or average sliding-window outputs without checking overlap semantics.
- [ ] Verify **No data, 0, null**, and missed scrapes separately.
- [ ] Recognize why short spikes vanish under coarse steps or unscraped gaps.
- [ ] Document units, windows, and scope clearly on panels/runbooks.
- [ ] Carry wide-enough time bounds when pivoting from metric points to logs/traces.
- [ ] **Apply, Save, and reload** the dashboard after edits when persistence is expected.

## 16. Key Takeaways

**Display sampling / query resolution** decides **at which timestamps results appear**; **calculation window** decides **how much historical data feeds each point**. **Scrape interval** caps how detailed source data can ever be, while **refresh** sets how often the dashboard re-runs queries.

In Grafana, **`$__interval`** governs panel resolution, whereas **`$__rate_interval`** selects a safe Prometheus rate window that scales alongside resolution. Across PromQL, LogQL, and other sources, inspect the **actual expression**, **units**, **step**, **window**, **raw sample density**, and **returned response** before explaining any spike, gap, or recovery curve.

Mastering both choices—**“at which ticks do we plot?”** and **“over which window does each point compute?”**—produces trustworthy dashboards, preserves context across metrics–logs–traces links, and prevents bad decisions during incidents.
