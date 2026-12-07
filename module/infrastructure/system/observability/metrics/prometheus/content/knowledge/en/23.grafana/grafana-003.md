# Rate Windows, Query Steps, and Grafana Time Variables

## 1. Why Do Two Dashboards Draw Two Different Curves from the Same Counter?

A checkout operations team watches HTTP traffic via **Prometheus**. On the first Grafana screen, the requests-per-second (RPS) chart moves smoothly and hovers around 100 RPS. On the second screen, for the exact same metric, zooming into the last five minutes leaves many points blank; zooming out to one month makes brief traffic spikes appear to vanish.

This is not necessarily an exporter bug. For the same Counter, the output depends on at least four distinct concepts:

1. **Scrape interval**: How often does Prometheus sample the underlying Counter?
2. **Rate function window**: At each evaluation point, how far back does `rate(counter[W])` look?
3. **Query step / graph resolution**: How far apart does Grafana ask Prometheus to evaluate the expression?
4. **Dashboard time range**: Is the panel viewing 5 minutes, 6 hours, 7 days, or 30 days?

And that is before accounting for Grafana built-in variables such as `$__interval`, `$__rate_interval`, and `$__range`, as well as **Max data points**, **Min interval**, and **Min step**. These settings influence the expression sent and the number of evaluation timestamps, but **never automatically increase the actual scrape frequency**.

This lesson belongs to the **Grafana** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from scraping/discovery/relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, cardinality, and performance troubleshooting. The focus is on **the time semantics of a Prometheus query when executed by Grafana**.

After this lesson, you will be able to:

- Distinguish the three clocks—`scrape_interval`, `rate window`, and `query_range step`—and never confuse them with the rule evaluation interval.
- Read Grafana variables `$__interval`, `$__interval_ms`, `$__rate_interval`, `$__range`, `$__range_s`, and `$__range_ms`.
- Explain the practical formula for `$__rate_interval` and the role of **Min step / Min interval**.
- Choose proper RPS, increase, gauge smoothing, p95 histogram, and SLI expressions for dashboards.
- Use **Query Inspector**, Explore, and the Prometheus API to see the exact PromQL sent along with `start`, `end`, and `step`.
- Distinguish **lost series**, **insufficient samples for `rate`**, **over-smoothing from an overly long window**, and **spikes skipped by a coarse step**.
- Build and verify an end-to-end Prometheus + Grafana lab with two synthetic exporters.

## 2. Four Kinds of Time That Must Never Be Equated

### 2.1. Scrape Interval: When Does a New Sample Arrive?

Prometheus example:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
~~~

With healthy targets, Prometheus **attempts** to scrape roughly every 15 seconds. Actual timestamps can drift slightly due to scheduling, timeouts, and scrape failures; do not assume samples always land strictly on seconds 0, 15, 30, and 45.

Each sample is a **timestamp + value** pair along with a metric name and labelset. The `http_requests_total` Counter might be recorded as:

~~~text
10:00:00  1000
10:00:15  1050
10:00:30  1100
10:00:45  1200
10:01:00  1250
~~~

Here there are five cumulative samples; **there is no RPS yet** until Prometheus applies an appropriate function or you compute it across pairs of timestamps. Grafana cannot demand more historical samples merely by setting a chart resolution of one second.

### 2.2. Rate Range Window: How Far Back Data Is Read from a Timestamp

~~~promql
rate(http_requests_total{job="app-http"}[1m])
~~~

At evaluation timestamp `t`, `rate(...[1m])` selects samples within a **one-minute** lookback window, computes Counter increases while handling detected resets, and **extrapolates** to return the approximate per-second average rate.

`[1m]` does **not** mean the chart plots only one minute, nor does it mean `step=1m`. The exact same query can be evaluated every 10 seconds, 30 seconds, or 5 minutes, and at **each evaluation** it still looks back one minute.

### 2.3. Query Range Step: Spacing Between PromQL Evaluations

Suppose Grafana requests:

~~~text
query_range:
  start: 10:00:00
  end:   10:05:00
  step:  30s
~~~

Prometheus evaluates the **same expression** at timestamps 30 seconds apart, for example:

~~~text
10:00:00  rate(counter[1m])
10:00:30  rate(counter[1m])
10:01:00  rate(counter[1m])
...
10:05:00  rate(counter[1m])
~~~

If the Counter is scraped every 15 seconds, changing `step` from 30 seconds to 5 seconds only increases the number of **query evaluation result points**, not the number of underlying raw samples; the windows even overlap heavily.

### 2.4. Evaluation Interval of Recording/Alerting Rules Is Yet Another Clock

~~~yaml
global:
  evaluation_interval: 30s
~~~

This setting governs the default cadence at which the **Prometheus rule evaluator** runs recording/alerting rules. It does **not** govern Grafana's `query_range step`, nor does it replace `scrape_interval`.

A recording rule:

~~~yaml
groups:
  - name: http-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

emits **recorded samples** on the rule group's cadence, e.g., every 30s, when the expression returns data. A Grafana panel reading `service:http_requests:rate5m` may request `step=15s`, but that **does not create new recorded samples between rule writes**.

### 2.5. Four-Clock Diagram

~~~mermaid
flowchart LR
    APP["App Counter changing continuously"] --> SCR["Prometheus scrape: S = 15s"]
    SCR --> RAW[("Raw samples in TSDB")]
    RAW --> RATE["rate(counter[W]): W = 1m/5m"]
    RATE --> Q["query_range step: Δ = 30s"]
    Q --> G["Grafana panel: 1h/24h/30d"]
    RAW --> EVAL["Recording rule interval: E = 30s"]
    EVAL --> REC[("Recorded samples")]
    REC --> G
~~~

| Parameter | Example | What It Changes | What It Does Not Change |
| --- | --- | --- | --- |
| `scrape_interval` | `15s` | Schedule on which Prometheus fetches raw samples | Does not rewrite hardcoded `rate[W]` |
| `rate[W]` | `[5m]` | Sample window used to compute rate at each point | Does not change the number of query_range steps |
| `query_range step` | `30s` | Spacing between output evaluation timestamps | Does not create new raw samples |
| Dashboard time range | Last `6h` | Requested start/end span | Does not alter scrape interval |
| `evaluation_interval` | `30s` | Recording/alerting rule cadence | Does not control Grafana's step |

## 3. How Does Prometheus Actually Compute `rate`?

### 3.1. Counter Resets and Rate-Before-Sum Ordering

Suppose the application exposes:

~~~text
http_requests_total{service="checkout",instance="api-a:8000",status="200"}
http_requests_total{service="checkout",instance="api-b:8000",status="200"}
~~~

Querying service-wide RPS:

~~~promql
sum by (service) (
  rate(http_requests_total{job="app-http"}[5m])
)
~~~

`rate()` must handle Counter resets **per individual series** before summing. Never sum raw Counters across instances first and call `rate` on the aggregated result:

~~~promql
# Not recommended: raw sum can hide a single replica's Counter reset.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

More samples from Grafana cannot fix this semantic bug. Both directly in the Prometheus UI and in Grafana, the right order remains **rate → sum**.

### 3.2. At Least Two Samples Are Required in the Window

`rate(v[W])` requires **at least two matching samples** of a Counter series inside the range to compute a rate. With a 15s scrape interval, the query:

~~~promql
rate(http_requests_total[15s])
~~~

often catches only one sample or none due to range boundaries and scrape jitter. The result can be an **empty vector**, not a rate of 0.

Try:

~~~promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])
~~~

A common rule of thumb is starting with a window around **4 times the scrape interval**, then tuning for traffic volume, missed scrapes, and desired sensitivity. This is a **heuristic**, not a guarantee of data when a target is DOWN, dropped by rules, or not yet emitting the metric.

### 3.3. Range Selectors and Boundary Offsets

A range selector `v[W]` inspects samples looking back from timestamp `t` under PromQL's range boundary rules. Under steady scraping:

~~~text
S = 15s, query at 10:01:00:
  v[15s]  may contain the 10:01:00 sample but not the 10:00:45 sample
  v[1m]   typically contains multiple samples before 10:01:00
~~~

Prometheus computes `rate()` using extrapolation over the samples actually present; the value is not necessarily simple subtraction of two Counter numbers divided by 60. Under irregular scrapes, Counter resets, or changes near boundaries, keep in mind that this is an **estimate** derived from samples.

### 3.4. Long Windows Smooth; Short Windows Preserve Noise

Suppose true traffic is roughly:

~~~text
10:00–10:04   20 RPS
10:04–10:05  200 RPS  (one-minute spike)
10:05–10:10   20 RPS
~~~

`rate(counter[1m])` sees the spike clearly if scrapes are dense enough. `rate(counter[10m])` blends the spike with normal minutes and produces a smoother curve. There is no single "correct window" for all purposes:

- Debugging near-real-time fluctuations: a window just large enough for sufficient samples without over-smoothing.
- Long-term dashboards: longer windows improve readability and reduce noise.
- SLO / burn-rate alerts: durations are selected from **SLO semantics**, often combining short and long windows.
- Very low traffic: a few requests in a very short window create discrete, spiky rates.

**Never replace an alerting rule's `rate(...[5m])` with `rate(...[$__rate_interval])`.** `$__rate_interval` is a Grafana variable; Prometheus's rule evaluator does not substitute it.

### 3.5. Other Functions: `irate` and `increase`

~~~promql
# Average rate over W; suited as the RPS source.
rate(http_requests_total[5m])

# Near-instantaneous rate from the two latest samples; can be noisy.
irate(http_requests_total[5m])

# Counter increase over W, extrapolated; units are requests.
increase(http_requests_total[1h])
~~~

`irate()` can help surface brief bursts on dashboards, but because it only uses the last two samples it is jittery and can miss spikes when plotted with a coarse step. For alerting, `rate()` is usually preferred. `increase()` returns the estimated increase over a window, **not requests/second**; results can be fractional due to extrapolation.

## 4. How Does Grafana Automatically Choose Resolution?

### 4.1. Dashboard Range, Width, and Max Data Points

Suppose a panel spans 24 hours, is roughly 900 pixels wide, and has **Max data points = 900**. A rough initial estimate for the query step is:

\[
\Delta_{\mathrm{raw}}\approx\frac{24\times3600}{900}=96\ \text{seconds}.
\]

Grafana typically rounds to a "clean" time interval and applies configured bounds. Thus the actual `step` may be around 2 minutes or another appropriate duration, **not necessarily exactly 96 seconds**. Check **Query Inspector** to see the actual value used.

For a 1-hour panel with the same point limit:

\[
\frac{3600}{900}=4\ \text{seconds}.
\]

Grafana may suggest a step of a few seconds, but that does not speed actual scraping up from `15s` to `4s`. Usually you should avoid requesting far more evaluation points than the underlying data can support.

### 4.2. Changing Panel Width or Max Data Points Can Change Step

When the same dashboard is opened on a laptop vs. a large monitor, panel width can differ, changing **auto resolution**. If the query writes `rate(metric[$__interval])`, **the rate window can also change** when panel dimensions change, even if the dashboard time range stays constant.

That is why you must distinguish:

- **Displayed point count** (depends on resolution).
- **Query evaluation interval** (`step`).
- **Rate calculation window** at each point (`[W]`).

They are related in Grafana, but they are not the same quantity.

### 4.3. "Min interval" and "Min step" Are Not `scrape_interval`

Grafana has similarly named settings; exact placement and labels vary by version:

- **Min interval** in panel/query options is generally a **lower bound for auto interval or step**, used to avoid requesting overly fine resolution.
- **Min step** in the Prometheus query editor is a data-source-specific option that can **override the scrape interval Grafana assumes** in the `$__rate_interval` formula for that query.
- The true **scrape interval** lives in **Prometheus config/target**. Grafana cannot change it via any panel option.

Do not mistake "Grafana min step = 30s" for proof that the exporter is scraped every 30 seconds. If Grafana's assumption differs from the true scrape interval, the auto-selected rate window can break.

### 4.4. A Panel Plotting 7 Days

If a 7-day panel has around 700 evaluation timestamps:

\[
\Delta\approx\frac{7\times24\times3600}{700}
=864\ \mathrm{seconds}\approx14{.}4\ \mathrm{minutes}.
\]

With `step` around 15 minutes, spikes lasting 1–2 minutes can **fall completely between query timestamps**, or be smoothed out if the rate window is also long. Never claim a spike never happened just because a 7-day chart doesn't show it.

To investigate a short incident, **zoom** into the relevant window, reduce step appropriately, or use suitable recording/storage systems; the prerequisite is that **raw samples still exist** within retention.

## 5. The `$__interval` Variable: Resolution-Driven Auto Step

### 5.1. Meaning and Syntax

Grafana provides the built-in variable:

~~~promql
$__interval
~~~

It represents an **automatic time interval** computed from the time range and panel resolution (subject to Min interval). Grafana might expand it to `10s`, `1m`, or `5m` depending on the panel.

Example query:

~~~promql
avg_over_time(process_resident_memory_bytes[$__interval])
~~~

After interpolation in a specific panel, Grafana might send:

~~~promql
avg_over_time(process_resident_memory_bytes[2m])
~~~

This shows using an auto interval to **smooth a Gauge** on a graph. However, if the interval is too short to contain samples, `avg_over_time` or similar functions can return no points; check scrape interval and actual sample count.

### 5.2. `$__interval_ms` for Expressions Needing Milliseconds

~~~text
$__interval     → e.g., 30s
$__interval_ms  → e.g., 30000
~~~

`$__interval_ms` is generally a **numeric millisecond value** for calculations or transformations needing ms units. **Do not** write `[$__interval_ms]` directly in PromQL because range selectors expect durations like `[30s]` or `[30000ms]` per syntax and version; for standard PromQL durations, use `[$__interval]` for clarity.

Interval variables are **not user-defined variables to create manually**; they are Grafana built-in variables.

### 5.3. Why `rate(counter[$__interval])` Often Hits No Data

~~~promql
# Error-prone when zoomed in closely and $__interval is shorter than scrape cadence.
sum by (service) (
  rate(http_requests_total[$__interval])
)
~~~

If Grafana expands `$__interval=5s` while the target is scraped every 15s, `rate(...[5s])` almost never gets two samples. Missing values **do not mean 0 RPS**.

**For Counters, prefer `$__rate_interval`**:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Because `$__rate_interval` is specifically designed to size windows for `rate()/increase()` using panel resolution and the scrape interval known to Grafana.

## 6. The `$__rate_interval` Variable: Why Is It Different from `$__interval`?

### 6.1. Practical Formula

For the Grafana Prometheus data source, the standard documented interpretation is:

\[
\boxed{W_{\mathrm{rate}}=\max(\Delta+S,\ 4S)}
\]

Where:

- `$__interval` ($\Delta$): the automatic step determined for the query/panel.
- `S`: **the scrape interval Grafana assumes** for Prometheus queries (from data source configuration or query **Min step**).
- `4S`: a minimum window large enough to reduce the risk of having too few samples.
- `$__interval+S`: adds overlap between rate windows at adjacent steps, helping prevent missing Counter increases near window boundaries under steady scraping.

**This formula applies to Grafana Prometheus queries; it is not a native PromQL function**. Actual expanded values and rounding can vary by version and settings. Use Query Inspector to confirm.

### 6.2. Worked Example Table

Suppose the target is actually scraped every `S=15s` and Grafana is configured to match:

| `$__interval` | `$__interval + S` | `4×S` | `$__rate_interval` |
| --- | --- | --- | --- |
| `5s` | 20s | 60s | **60s** |
| `10s` | 25s | 60s | **60s** |
| `30s` | 45s | 60s | **60s** |
| `1m` | 75s | 60s | **75s** |
| `5m` | 5m15s | 60s | **5m15s** |
| `15m` | 15m15s | 60s | **15m15s** |

Values in the table are **theoretical calculation examples**, not a guarantee that your Grafana instance picks those exact `$__interval` values at every zoom level.

### 6.3. Why Add One Scrape Interval?

With `query_range` `step=1m`, using `rate(counter[1m])` at T and T+1m makes two adjacent range windows basically **touch end-to-end**. Due to range selector boundary rules and scrape timestamps not aligning perfectly with query marks, a Counter increase right at the boundary may not be captured cleanly across back-to-back windows.

`$__rate_interval` tends to **overlap** windows by roughly one scrape interval:

~~~text
At T:        [========== W ==========]
At T+Δ:                [========== W ==========]
                               ← overlap →
~~~

This reduces missed Counter increments between points as you zoom out. **It cannot recover fluctuations that were never scraped** or fix abnormally long scrape gaps.

### 6.4. Min Step Affects the `S` Grafana Uses

If Prometheus **actually scrapes every 30s** while the Grafana data source assumes `S=15s`, `$__rate_interval` may stay at 60s on short zoom levels and run short on samples during jitter/missed scrapes. Configuring query **Min step** or the data source's scrape interval accurately stabilizes results.

Conversely, if Prometheus actually scrapes every 5s while Grafana is set to `S=1m`, the rate interval becomes ≥4 minutes, over-smoothing even though raw data has high resolution. **Accurate configuration beats defaults.**

### 6.5. Min Interval Does Not Necessarily Fix Rate Interval

A common pitfall: panel **Min interval** can clamp auto step/`$__interval`, yet **is not the standard way to change the scrape interval `S` that `$__rate_interval` references**. To correct the assumed scrape interval, use **Min step** in the Prometheus query editor or the corresponding data source setting (depending on Grafana version).

Do not raise Min interval from 5s to 1m and assume `$__rate_interval` now knows the target scrapes every 1m. Inspect **Query Inspector** to see what actually happened.

### 6.6. Never Use Grafana Variables in Prometheus Alerting Rules

~~~yaml
# WRONG: Prometheus does not interpolate Grafana built-in variables.
groups:
  - name: bad-example
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total[$__rate_interval]) > 10
~~~

In Prometheus rules, pick fixed windows reviewed against your SLO and scrape interval:

~~~yaml
groups:
  - name: valid-example
    rules:
      - alert: HighErrorRate
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          ) > 10
        for: 5m
~~~

In Grafana visualizations, `$__rate_interval` helps across zoom levels; in rules, **alert semantics must stay fixed** and independent of a viewer's panel width.

## 7. `$__range`, `$__range_s`, and `$__range_ms`

### 7.1. They Represent the Selected Dashboard Span

~~~text
Dashboard time range: Last 6 hours

$__range     → 6h
$__range_s   → 21600
$__range_ms  → 21600000
~~~

All three variables represent **the length of the selected time range**, differing in **format/unit**:

- `$__range`: duration string usable inside a PromQL range selector.
- `$__range_s`: number of seconds.
- `$__range_ms`: number of milliseconds.

They do **not** represent a Counter value, scrape interval, or query step.

### 7.2. Using `$__range` for Total Requests Across the Dashboard Window

For a Stat panel set to **Instant query**, the expression:

~~~promql
sum by (service) (
  increase(http_requests_total{job="app-http"}[$__range])
)
~~~

returns the **estimated request increase across the entire panel time range**, not RPS.

When the dashboard switches from Last 1h to Last 24h, Grafana updates `$__range` accordingly. Use **Instant** mode when you want a single KPI number anchored to the end of the selected range.

If the same expression runs in a **time series/range query**, every point on the chart computes a **sliding window equal to the entire dashboard time range**. The result is **not a per-bucket bar sum**; match query mode to your goal.

### 7.3. Do Not Use `rate × seconds` as an Exact Count

~~~promql
# Approximation from rate at one timestamp, not true total across the dashboard range.
sum(rate(http_requests_total[5m])) * $__range_s
~~~

This multiplies **the average RPS of the last 5 minutes** by the total seconds in the dashboard. If traffic fluctuated over 24 hours, this can differ wildly from `increase(counter[24h])`.

To ask "how many requests in the selected window?", use `increase(...[$__range])` per Counter series and aggregate afterward. Remember `increase()` is an **estimate from samples** and can be non-integer due to extrapolation.

### 7.4. Cases Using Seconds or Milliseconds

To convert a Counter increase into **average requests/second over the entire dashboard window**:

~~~promql
sum by (service) (
  increase(http_requests_total{job="app-http"}[$__range])
)
/
$__range_s
~~~

Dividing by `$__range_s` uses total duration (seconds), giving the **overall average RPS** for the window—unlike a `rate(...[$__rate_interval])` curve that rises and falls over time.

`$__range_ms` is useful in expressions or APIs needing milliseconds; do not treat it as an already-unit-suffixed duration.

## 8. Variable Selection Table by Purpose

| Purpose | Suggested Grafana Expression | Notes |
| --- | --- | --- |
| Counter RPS chart | `sum(rate(counter[$__rate_interval]))` | Rate per series before sum |
| RPS grouped by service/route | `sum by(service,route)(rate(counter[$__rate_interval]))` | Use route templates; bound cardinality |
| 5xx error ratio | `sum(rate(5xx[$__rate_interval])) / sum(rate(all[$__rate_interval]))` | Same denominator, scope, and labels |
| Mean latency from histogram | `sum(rate(metric_sum[$__rate_interval])) / sum(rate(metric_count[$__rate_interval]))` | Seconds/request, not p95 |
| Classic histogram p95 | `histogram_quantile(0.95,sum by(service,le)(rate(metric_bucket[$__rate_interval])))` | Retain `le` before `histogram_quantile` |
| Gauge smoothed by auto window | `avg_over_time(gauge[$__interval])` | Can be empty if window lacks samples |
| Event count over full time range | `sum(increase(counter[$__range]))`, Instant | Estimated event count |
| Overall average RPS over full range | `sum(increase(counter[$__range])) / $__range_s`, Instant | Window average, not instantaneous RPS |
| Stat showing current Gauge | `gauge`, Instant | No `rate` needed |
| Prometheus alert | `rate(counter[5m])` with `for` | Never use Grafana variables in rule files |

Names like `counter`, `gauge`, `metric_sum`, `metric_count`, `metric_bucket`, and `5xx` in this table are **placeholders**, not metric names to copy verbatim. The following sections give complete queries using example metrics.

## 9. Practical Queries: Throughput, Error Ratio, p95, and SLI

Assume Counter `http_requests_total` and classic histogram `http_request_duration_seconds` with labels `service,route,method,status,instance`.

### 9.1. RPS by Service/Route/Method

~~~promql
sum by (service, route, method) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

If the user picks a 15-minute time range, query step can be small and `$__rate_interval` expands to a window at least sized by the assumed scrape cadence. At 30 days, Grafana raises `step` and the rate interval for appropriate resolution.

**Do not assume:** the route label might be `uri` in Spring Boot/Micrometer or `handler` in another exporter. Run a raw selector to inspect actual label names instead of guessing metric names.

### 9.2. 5xx RPS and Error Ratio

~~~promql
# 5xx requests/second.
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
~~~

~~~promql
# Fraction 0–1 by service.
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

For a service with **zero traffic**, the denominator can be 0 and the ratio `NaN`; if the 5xx Counter has no series, the numerator can be absent and the ratio empty. **Do not** format No data as 0% and conclude availability is healthy. Also check `up`, target inventory, and data freshness.

### 9.3. Classic Histogram HTTP p95 Latency

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app-http",
      environment="prod"
    }[$__rate_interval])
  )
)
~~~

`histogram_quantile()` accepts **cumulative bucket rates** and interpolates the quantile; the unit is **seconds** if the histogram measures duration in seconds. For classic histograms, **retain the `le` label** during aggregation. Never take `avg(p95_by_instance)` to approximate service-wide p95.

The p95 curve changes with the `rate` window; when zooming out and `$__rate_interval` grows, p95 reflects the **cumulative distribution over a longer window at each point**, not merely lower graphical resolution. Keep this **statistical meaning change** in mind when comparing screenshots from two time ranges.

### 9.4. Latency SLI: Requests ≤500ms

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="app-http",
    environment="prod",
    le="0.5"
  }[$__rate_interval])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="app-http",
    environment="prod"
  }[$__rate_interval])
)
~~~

The result is a **0–1 fraction**. `le="0.5"` exists only if the exporter publishes that bucket boundary. If an SLO requires ≤300ms while the metric only has ≤250ms and ≤500ms buckets, you cannot compute the ≤300ms ratio accurately from them.

**Dynamic dashboard SLIs are exploratory tools; official SLO reporting must use a fixed window definition or total good/valid events over the compliance period**, rather than changing the SLO with screen width.

### 9.5. Using Recording Rules

~~~promql
# Recorded RPS already computed at the rule evaluation cadence, e.g., 30s.
service:http_requests:rate5m
~~~

This metric is typically a **Gauge-like series containing precomputed RPS**, not a raw request Counter. Do not run `rate(service:http_requests:rate5m[$__rate_interval])` to get traffic: that measures the **rate of change of a rate**, while applying Counter reset semantics to non-Counter data.

If you want a smoother line from a recorded rate, you can use:

~~~promql
avg_over_time(service:http_requests:rate5m[$__interval])
~~~

but understand this is an **average of recorded RPS values**, not an exact recomputation of raw request rates. Rule samples may also be missing if evaluations failed, so coverage still matters.

## 10. Zooming, Smoothing, and Real Volatility: Observation Traps

### 10.1. Coarse Step and Long Rate Window Are Two Distinct Forms of Detail Loss

**Coarse step:** Prometheus only evaluates the query at selected timestamps; changes between marks have **no output point**. With an instant `gauge` expression, a 10-second spike between 15-minute marks can disappear completely.

**Long rate range:** each point is computed from **many samples inside a window**, so a brief spike gets **diluted into the average**.

Both effects can occur together on long time frames. Zooming in can change both `step` and `$__rate_interval`, so two curves looking different **does not necessarily mean one is wrong**.

### 10.2. Gauge Max Charts Cannot Recover Unscraped Spikes

For CPU/memory Gauges, `max_over_time(gauge[5m])` picks the largest **present raw sample** in the window. It can make a scraped spike stay visible across a longer step:

~~~promql
max_over_time(process_resident_memory_bytes[5m])
~~~

However, if a spike happened completely **between two scrapes**, TSDB has no sample reflecting that peak; `max_over_time` cannot measure data that never existed.

### 10.3. A Grafana Max Value Is Not the Full-History Max

A Grafana panel can apply a **Max** reducer to `query_range` result points. If query step is coarse, many peaks in raw data never land on evaluation marks. The max of **query-returned points** can be lower than the max of **all raw samples** in the window.

To more accurately ask for "max Gauge over 6 hours among collected samples", use an **Instant query**:

~~~promql
max_over_time(process_resident_memory_bytes[$__range])
~~~

And aggregate across instances only when needed with the right operator. Results remain bounded by sample coverage and retention.

### 10.4. Retention, Downsampling, and Remote Backends

With local Prometheus TSDB, raw samples exist only within configured retention. With remote storage/downsampling, querying a full year may return lower-resolution data depending on the backend. **Raising Grafana Max data points cannot restore raw samples purged by retention**.

If a dashboard hits "No data" only when selecting 90 days, verify retention/raw data and backend capabilities before tweaking the rate window.

## 11. End-to-End Lab: Two Exporters, Prometheus, and Grafana

This lab simulates two instances of the same checkout service. Every 5 seconds, they increment a request Counter and record latency observations in a histogram. You will:

1. Inspect raw Counters with labels `service,instance,route,method,status`.
2. Read RPS from `rate[1m]` and compare with expected math.
3. Build Grafana Time series panels with `$__rate_interval`.
4. Change time range, Max data points, and Min interval and observe query step.
5. Try `rate[5s]` to see insufficient-sample behavior against a 10s scrape.
6. Try `increase(...[$__range])` on a Stat panel.
7. Read p95 and ≤500ms SLI from histograms and compare with summary numbers.
8. Distinguish empty results caused by a stopped exporter from "true zero traffic".

**Limitations:** the lab emits synthetic observations rather than real HTTP business traffic. Data is emitted on an approximate 5s cadence, so RPS checks are approximate; real cadence varies with Python scheduler jitter, scrape timing, and rate extrapolation.

### 11.1. Input Numbers

Each 5-second tick:

| Exporter | Route | Method | Status | Duration | Observations/Tick |
| --- | --- | --- | --- | --- | ---: |
| `api-a` | `/api/orders/{id}` | GET | 200 | 0.08s | 40 |
| `api-a` | `/api/checkout` | POST | 200 | 0.18s | 10 |
| `api-a` | `/api/checkout` | POST | 500 | 0.80s | 2 |
| `api-b` | `/api/orders/{id}` | GET | 200 | 0.12s | 60 |
| `api-b` | `/api/checkout` | POST | 200 | 0.45s | 15 |
| `api-b` | `/api/checkout` | POST | 500 | 1.20s | 5 |

Expected math:

~~~text
api-a: (40 + 10 + 2) / 5 = 10.4 RPS
api-b: (60 + 15 + 5) / 5 = 16.0 RPS
Total: (52 + 80) / 5 = 26.4 RPS

5xx: (2 + 5) / 5 = 1.4 RPS
5xx ratio: 7 / 132 = 5.303%

Duration <=500ms:
  40 + 10 + 60 + 15 = 125 / 132 = 94.697%
~~~

These numbers are **model expectations**, not the output of a command executed locally.

### 11.2. File `app.py`

~~~python
import os
import time
from prometheus_client import Counter, Histogram, start_http_server

PROFILE = os.getenv("PROFILE", "a")

# route, method, status, seconds, observations_per_tick
PROFILES = {
    "a": [
        ("/api/orders/{id}", "GET", "200", 0.08, 40),
        ("/api/checkout", "POST", "200", 0.18, 10),
        ("/api/checkout", "POST", "500", 0.80, 2),
    ],
    "b": [
        ("/api/orders/{id}", "GET", "200", 0.12, 60),
        ("/api/checkout", "POST", "200", 0.45, 15),
        ("/api/checkout", "POST", "500", 1.20, 5),
    ],
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be a or b")

counter = Counter(
    "demo_http_requests",
    "Synthetic HTTP requests emitted every five seconds.",
    ["route", "method", "status"],
)
histogram = Histogram(
    "demo_http_request_duration_seconds",
    "Synthetic HTTP request duration in seconds.",
    ["route", "method", "status"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0),
)

events = []
for route, method, status, seconds, quantity in PROFILES[PROFILE]:
    labels = dict(route=route, method=method, status=status)
    c = counter.labels(**labels)
    h = histogram.labels(**labels)
    events.append((c, h, seconds, quantity))

start_http_server(8000, addr="0.0.0.0")

while True:
    for c, h, seconds, quantity in events:
        c.inc(quantity)
        for _ in range(quantity):
            h.observe(seconds)
    time.sleep(5)
~~~

`Counter("demo_http_requests")` is exported by the Python client as `demo_http_requests_total`; histogram `demo_http_request_duration_seconds` exports classic `_bucket`, `_sum`, and `_count` series. If client naming changes across versions, verify from `/metrics` in the lab.

### 11.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Target addresses `api-a:8000`/`api-b:8000` become the `instance` label. The `service="checkout"` label is attached by Prometheus from static targets, not inside Python code. The scrape interval for this job is **10s**, inherited from `global.scrape_interval`.

### 11.4. File `datasource.yml`: Grafana Data Source Provisioning

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true
    jsonData:
      timeInterval: 10s
~~~

This is Grafana data source provisioning. `url` uses the **internal Compose** hostname because Grafana runs in a container on the same network as Prometheus. `jsonData.timeInterval` represents the **scrape interval assumed by Grafana** as 10s; verify against your Grafana version and inspect the data source settings UI after provisioning. You cannot change `prometheus.yml` simply by editing Grafana's datasource.

### 11.5. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: a
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    working_dir: /app
    environment:
      PROFILE: b
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
    volumes:
      - ./datasource.yml:/etc/grafana/provisioning/datasources/datasource.yml:ro
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"
    depends_on:
      - prometheus

volumes:
  prometheus-data:
  grafana-data:
~~~

**Local lab use only:** Grafana uses a publicly listed illustrative password here; port 3000 binds only to `127.0.0.1` to limit exposure. Never use these credentials, `latest` tags, or boot-time dependency installs in production. Production requires secrets management, image pinning, TLS/auth, access control, and network policies.

### 11.6. Running the Containers

In the directory containing the five files above:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose logs --tail=40 grafana

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Open:

~~~text
Prometheus: http://127.0.0.1:9090/
Prometheus Targets: http://127.0.0.1:9090/targets
Grafana: http://127.0.0.1:3000/
~~~

Log into Grafana with the lab-only credentials. Open **Connections → Data sources** and verify the `Prometheus` data source exists. Test a query with it; if containers did not come up in sync, inspect logs and networking. Exporters install the Python package at startup, so a couple of scrape cycles may pass before they appear UP.

### 11.7. Step A — Verify Raw Samples Before Grafana

In Prometheus **Table**:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

demo_http_request_duration_seconds_bucket{
  job="app-http",le="0.5"
}
~~~

Both `up` target series should equal 1 when scrapes succeed. Each exporter has Counter series per `route,method,status` combination plus classic histogram buckets. Focus on Counter **timestamps/values**: they increase cumulatively every 5-second tick.

### 11.8. Step B — RPS from a Fixed Prometheus Query

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http"
  }[1m])
)
~~~

Expect roughly **26.4 RPS** once enough samples exist; query per instance:

~~~promql
sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Expect roughly **10.4 RPS** and **16.0 RPS**. If the query initially has no data right after startup, do not immediately switch to `rate[5s]`; verify targets are UP and wait 1 minute for samples.

### 11.9. Step C — Grafana Time Series with `$__rate_interval`

In Grafana, create a new dashboard or open **Explore**, select `Prometheus`, and enter:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="app-http"
  }[$__rate_interval])
)
~~~

Select **Last 15 minutes**, visualization **Time series**, unit requests/second. With a 10s scrape interval and proper auto step, `$__rate_interval` is normally at least **40s** when configured correctly.

Compare both queries in the same panel/range:

~~~promql
# A: fixed window.
sum(rate(demo_http_requests_total[1m]))

# B: Grafana auto rate window.
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

Keep the `job="app-http"` filter if production queries share metrics; in this lab, only the two exporters emit this metric. When zoomed in closely, B preserves at least ~4× scrape interval; when zoomed out far, B widens the rate window to avoid gaps/broken lines on the graph.

### 11.10. Step D — Intentionally Trigger No Data

In Grafana Explore, enter:

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[5s])
)
~~~

With the lab's 10s scrape interval, a 5s window is too short to regularly contain two samples for `rate()`. The query can return empty. Try `[20s]`, `[1m]`, then `[$__rate_interval]`. The goal is to observe:

- The raw Counter has samples.
- `up=1`.
- The `rate` query is empty because **the window lacks enough samples**, not because true RPS is 0.

**Never** default the whole dashboard to "null = 0" to make panels look nice: that hides data-quality issues.

### 11.11. Step E — Vary Time Range, Max Data Points, and Min Interval

Test three time ranges on the same panel: **Last 15 minutes**, **Last 1 hour**, **Last 6 hours**. The lab cannot have data from before startup, so longer ranges show an empty historical portion; do not misinterpret that.

In panel **Query options**, change **Max data points** e.g. from 300 → 1,000, then change **Min interval** from Auto to 30s. Open **Query Inspector** after each change and record:

| Trial | Time Range | Max Data Points | Min Interval | Requested Step | Interpolated Rate Interval |
| --- | --- | --- | --- | --- | --- |
| A | 15m | 300 | Auto | Record from Inspector | Record from sent query |
| B | 15m | 1,000 | Auto | Record from Inspector | Record from sent query |
| C | 15m | 1,000 | 30s | Record from Inspector | Record from sent query |
| D | 1h | 300 | Auto | Record from Inspector | Record from sent query |
| E | 6h | 300 | Auto | Record from Inspector | Record from sent query |

Do not pre-fill step/rate-window results: Grafana rounding, alignment, and optimizations differ across versions. The objective is for you to **observe the real parameters** rather than guessing from panel width.

### 11.12. Step F — Min Step and Assumed Scrape Interval

In the Prometheus query editor, find the **Min step** option (location varies by version). If supported, try setting Min step to `30s` even though Prometheus scrapes every `10s`. Queries using `$__rate_interval` may expand to a **substantially longer window** because Grafana assumes a larger `S`.

This is an **intentional misconfiguration experiment** to understand the mechanism, not a final config. Restore Min step so Grafana uses `S=10s` from the data source. Even with Min step set to 30s, `prometheus.yml` still uses `scrape_interval: 10s`.

### 11.13. Step G — Stat Total Requests with `$__range`

Create a **Stat** panel with **Instant query**:

~~~promql
sum by (service) (
  increase(demo_http_requests_total{job="app-http"}[$__range])
)
~~~

Over Last 15 minutes (once the lab has run for a full 15 minutes), at roughly 26.4 RPS, the estimate is near:

\[
26{.}4 \times 15 \times 60=23{,}760\ \text{requests}.
\]

Actual output reflects synthetic tick timing, scrape samples, and `increase()` extrapolation. If the lab has only run for 5 minutes while the panel selects Last 15 minutes, the metric **does not have 15 minutes of history**; do not expect 23,760.

Switch to Last 1 hour and observe Stat update. Never call `sum(rate(...[1m])) × 3600` "one-hour total" if traffic can vary across the hour.

### 11.14. Step H — Histogram p95 and Latency SLI

In a Grafana Time series panel, p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="app-http"
    }[$__rate_interval])
  )
)
~~~

Fraction of observations ≤500ms:

~~~promql
sum by (service) (
  rate(demo_http_request_duration_seconds_bucket{
    job="app-http",le="0.5"
  }[$__rate_interval])
)
/
sum by (service) (
  rate(demo_http_request_duration_seconds_count{
    job="app-http"
  }[$__rate_interval])
)
~~~
With synthetic observations:

~~~text
Total observations/tick = 132
≤0.5s = 125
≤1.0s = 127
≤2.0s = 132
SLI fast ratio = 125/132 ≈ 0.94697 (94.697%)
~~~

The p95 position lies near observation `0.95×132=125.4`, inside classic bucket `(0.5,1.0]`. Linear interpolation yields:

\[
\widehat{p95}
\approx 0{.}5+
\frac{125{.}4-125}{127-125}\,(1{.}0-0{.}5)
\approx 0{.}6\ \mathrm{s}.
\]

This is an **estimated p95 from bucket boundaries**, not the exact p95 of underlying durations. When zooming changes `$__rate_interval`, the quantile can shift because the distribution window changes.

### 11.15. Step I — Inspecting Data via the Prometheus API

Run an instant query directly against the Prometheus HTTP API:

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(demo_http_requests_total{job="app-http"}[1m]))'
~~~

The result returns `data.resultType="vector"` for an instant query. `query_range` is a separate API requiring `query,start,end,step`. Grafana selects the API matching the query mode and time range. **Query Inspector** gives the exact request/query after Grafana variable interpolation without guessing Unix timestamps.

### 11.16. Step J — Testing "No Data" vs. "0 Traffic"

In the **isolated lab**, stop one exporter:

~~~bash
docker compose stop api-b
~~~

Inspect:

~~~promql
up{job="app-http"}

sum by (service, instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

`up{instance="api-b:8000"}` turns to 0 if Prometheus continues managing the target while scrapes fail. Counter series go stale, though some range queries still see older samples inside the lookback window. Never conclude from a disappearing RPS series that **all service requests stopped**: in real systems, an exporter can break while the application keeps serving traffic.

Restart it:

~~~bash
docker compose start api-b
~~~

The Counter resets on restart; per-series `rate()` handles detected resets. Immediately after restart, queries may temporarily lack two samples and return empty; diagnose using `up`, timestamps, and sample counts.

### 11.17. Cleaning Up the Lab

~~~bash
docker compose down
~~~

By default, this command **does not remove** named volumes `prometheus-data` and `grafana-data`, so TSDB/dashboard data may persist on the next run. Do not delete volumes containing data you want to keep.

## 12. Query Inspector: Seeing the Real PromQL and Step

### 12.1. Where to Open It

Inside a Grafana panel or Explore (depending on version):

1. Run the query and open **Query Inspector** / the inspect query view.
2. Read the PromQL expression **after variables are interpolated**.
3. Inspect the URL/API request sent to Prometheus and `start`, `end`, and `step` if it is a range query.
4. Inspect the JSON response / data frames along with series/point counts and request latency.
5. Compare A/B queries at the exact same timestamp rather than snapshots minutes or hours apart.

Example pre-interpolation query:

~~~promql
sum(rate(demo_http_requests_total[$__rate_interval]))
~~~

In a specific configuration it might become:

~~~promql
sum(rate(demo_http_requests_total[1m]))
~~~

If your actual run produces something else like `[5m15s]`, **trust the Inspector request** instead of guessing from a formula table. Grafana version, Min step, auto interval, and time range all influence the final output.

### 12.2. Important Fields in the Request

| Field | Meaning | Common Operational Mistake |
| --- | --- | --- |
| `query` | PromQL interpolated by Grafana | Wrong metric name/label; un-interpolated variable |
| `start` | Range start time | Viewing a window with no data |
| `end` | Range end time | End time is not "now" or uses an offset |
| `step` | Spacing between evaluation points | Too coarse, skipping intermediate peaks |
| `resultType` | Vector/matrix/scalar/string per API | Mixing up instant Stat with range Time series |
| `warnings` / `infos` | Diagnostic notices from the Prometheus API | Ignoring sample type / histogram warnings |
| Response status | Whether the query succeeded or errored | Mistaking HTTP/network errors for No data |

Prometheus typically represents timestamps as Unix epoch seconds (possibly fractional) in API responses. Grafana displays times in the selected dashboard/browser timezone. **Display timezone** never alters TSDB sample timestamps; when viewing yesterday across two timezones, compare actual `start/end` values to verify the same instant.

### 12.3. Designing Controlled Comparison Tests

To determine whether differences come from `W` or `step`:

1. **Hold `start/end/step` constant**, change `rate[1m]` to `rate[5m]` → isolates the effect of **rate window**.
2. **Hold `rate[5m]` and `start/end` constant**, change `step` (via query options/API) → isolates the effect of **output resolution**.
3. **Hold query options constant**, change dashboard time range → both auto step and `$__rate_interval` may change; do not use this test to blame a single cause.

For deeper verification, save the observed JSON requests/responses in your investigation notes. This lesson does not automatically generate or execute test files in the module.

## 13. Timing Mistakes That Skew SLIs and Alerts

### 13.1. Averaging Availability Ratios Over Time

Suppose minute A has 100 requests with 100 successes; minute B has 10,000 requests with 9,000 successes. Per-minute availability:

~~~text
A = 100/100 = 100%
B = 9000/10000 = 90%
Average of the two ratios = 95%
~~~

Yet request-based availability over the full period is:

\[
\frac{100+9000}{100+10000}
=\frac{9100}{10100}
\approx90{.}099\%.
\]

**Never take `avg_over_time(availability_ratio[24h])` and claim it is the day's request-based availability** when traffic varies across intervals. For a full-window SLI, compute **total good events / total valid events** using `increase()` on the underlying Counters.

### 13.2. Dynamic Rate Windows Do Not Replace Fixed SLO Windows

In dashboards, `$__rate_interval` works well for zooming RPS/p95 charts. However:

- A "99.9% requests over 30 days" SLO requires **total good/valid events over the 30-day window**.
- Multiwindow burn-rate alerts require **specific windows** like 5m/1h or 30m/6h designed for the SLO.
- Prometheus recording rules and alerting rules cannot run with Grafana variables.

Do not use a zoom-dependent p95 screenshot to declare an SLO met or breached for an entire compliance period.

### 13.3. Too Large a Query Step Can Hide Short Alert Breaches

A Grafana Last 30 days panel with a 30m step may not show a 5m spike. That does **not** mean Alertmanager failed to page. The Prometheus alerting rule evaluator uses its own evaluation cadence and fixed expression window.

When investigating an incident, use alert start/end timestamps and zoom tightly or query raw/recorded metrics at suitable resolution instead of checking only a monthly chart.

### 13.4. Missing Samples and Zero Are Not Equivalent

| State | Query Returns | Interpretation |
| --- | --- | --- |
| Counter has samples, no increase | `rate ≈0` | Data exists; possibly no new requests |
| Counter lacks ≥2 samples in W | Empty vector | Insufficient data to compute `rate` |
| Managed target, scrape failing | `up=0` | Does not prove real business traffic is 0 |
| Target removed from discovery | `up` has no matching series | Possible coverage gap |
| Ratio denominator is 0 | `0/0 = NaN` | No traffic to estimate a ratio |
| Numerator absent, denominator present | Vector division may be empty | Determine whether zero or uninitialized label combination |

Do not use `or vector(0)` as a universal "No data fix". An unlabeled zero sample vector may fail to match service/route and can mask real scrape loss.

## 14. Query Performance, Cardinality, and Multidimensional Data

### 14.1. Small Steps Are Not Free

For a 24-hour dashboard with a 15s step:

\[
\frac{24\times3600}{15}=5{,}760
\]

evaluation timestamps per series, excluding an extra endpoint. With 1,000 series, that approaches **5.76 million result points**, taxing Prometheus query CPU, network, and browser memory.

Raising step to 2 minutes:

\[
\frac{24\times3600}{120}=720
\]

timestamps per series. However, a larger step can miss short fluctuations; balance **readability** against **query cost**.

### 14.2. Huge Rate Ranges Increase Raw Sample Reads

Evaluating `rate(metric[1h])` across thousands of closely spaced timestamps reads large overlapping windows, increasing processing load depending on engine and caching. On high-cardinality metrics queried across many panels, Prometheus can saturate even when few lines are drawn.

Avoid scanning the entire cluster in every panel when you only need `service="checkout",environment="prod"`. Filter scope **before** aggregation; consider recording rules for expensive, frequently reused expressions.

### 14.3. Histograms Multiply Series Counts

A classic histogram has `N` finite bucket bounds, a `+Inf` bucket, plus `_sum` and `_count`, totaling roughly **N+3 series per labelset**. With 20 route templates × 5 methods × 5 status classes × 10 instances, that is 5,000 labelsets. With `N=5`:

\[
5{,}000 \times (5+3)=40{,}000\ \text{series}
\]

for a single histogram. Opening a 30-day dashboard with a 5s step does not cure cardinality; it makes queries expensive.

Never put raw URLs, user IDs, emails, request IDs, session IDs, or tokens in labels. `route` should be a **template** `/orders/{id}`, not `/orders/12345`.

### 14.4. Recording Rules Do Not Backfill History

If you add a recording rule `service:http_requests:rate5m` to speed up dashboards, that series **only has samples from when the rule starts evaluating**—it does not backfill historical raw data. A 30-day panel will be blank on the left if the rule was created today.

Plan retention and rollups early if you need long-term history at consistent resolution. Do not create a new rule expecting 30 days of history to appear automatically. For SLI ratios, record numerator and denominator so they can be summed accurately instead of averaging per-step ratios over time.

## 15. Troubleshooting: Distinguishing "No Data", Over-Smoothing, and Missing Spikes

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| Grafana RPS empty while raw Counter has data | `$__interval` became too short for `rate` | Use `$__rate_interval`, check Inspector, check scrape cadence |
| `rate[5s]` empty with 15s scrape | Fewer than two samples | Use W≥several × S, check `count_over_time` |
| Panel No data right after startup | Not enough scrapes/uninitialized metric | Check `up`, raw series, wait required cycles in lab |
| 30-day range shows only 1 day | New metric or short retention | Check when series started and raw retention |
| Zooming out hides spikes | Coarse step or long rate-window smoothing | Check Inspector, zoom into incident window, query raw |
| Changing Max data points alters p95 curve | Step and `$__rate_interval` changed | Fix W/step to isolate cause |
| Raising Min interval leaves rate too short | Confused Min interval with Min step/assumed scrape | Check Min step and datasource scrape interval |
| Min step 60s over-smooths p95 on 10s scrape | Grafana assumes S too large | Restore accurate S, verify in Inspector |
| Grafana p95 huge or NaN | Sparse buckets, dropped `le`, 0 observations | Query raw `_bucket`, retain `le`, check source |
| Availability >100% | Mismatched numerator/denominator populations or labels | Match scope; numerator must be subset of denominator |
| Grafana error ratio empty with zero 5xx | 5xx series not yet initialized | Inspect raw Counter; conditional fallback per denominator |
| Rate spike after restart | Aggregated before `rate` or labels changed | `rate()` per series, check `resets`, metadata |
| Service RPS lower than gateway | App misses errors before handler or dropped target | Compare source-of-truth, `up`, discovery |
| Tiny step slows dashboard loading | Too many evaluation points | Raise step/Max points, use recordings, filter labels |
| 30d query times out | High raw cardinality, long W, many steps | Narrow scope, recording/remote backend, retention |
| Same query differs across panels | Time range, step, panel width, Min step, timezone | Inspect both panels in Inspector, compare interpolated queries |
| `rate(recording_rate)` yields strange numbers | Taking rate of a Gauge-like RPS | Read recorded RPS directly or use `avg_over_time` |
| `up=0` while RPS query still shows values | Range query reads older samples in window | Check freshness and staleness; do not treat as live traffic |
| Panel timestamps off by hours | Dashboard/browser timezone | Compare epoch `start/end` in Inspector and timezone |

### 15.1. Ten-Step Runbook

1. **Define the true question:** recent instantaneous RPS, 24h event total, p95, SLI, or Gauge max?
2. **Inspect the source metric:** Counter/Gauge/Histogram, real labels, units, whether raw samples increment.
3. **Inspect the target:** `up`, actual scrape interval, scrape errors, and sample timestamps.
4. **Open Query Inspector:** interpolated PromQL, `start`/`end`, `step`, response status, warnings.
5. **Isolate W and step:** fix W and vary step; then fix step and vary W.
6. **Check Grafana settings:** datasource scrape interval, query Min step, panel Min interval, and Max data points.
7. **Check resets/staleness:** `rate` per series before `sum`, sample count ≥2, target inventory.
8. **Check aggregation:** group-by dimensions (`service/route/method`), classic histogram retaining `le` before quantile.
9. **Check storage:** retention, recording start time, downsampling/remote backend if applicable.
10. **Cross-check results:** Prometheus Table/API, Grafana query response, and lab math; fix at the right layer.

## 16. Self-Check Questions and Exercises

1. Distinguish scrape interval, `rate[W]`, query step, and rule evaluation interval.
2. If Prometheus scrapes every 15s, will `rate(counter[10s])` usually have enough samples? Why or why not?
3. Does `query_range` with `step=1s` make Prometheus emit raw samples every 1 second?
4. Why is the same `rate(metric[5m])` query evaluated at multiple timestamps?
5. Why can `rate(sum(counter)[5m:])` break when one replica resets?
6. Which factors does Grafana use to compute `$__interval`?
7. When a panel doubles in width, can `$__interval` change?
8. Why does `rate(counter[$__interval])` easily return No data when zoomed in closely?
9. Write an RPS query by `service,route,method` using `$__rate_interval`.
10. Define `$__rate_interval` in terms of `$__interval` and scrape interval `S`.
11. With `S=15s` and `$__interval=10s`, what is `$__rate_interval` by the theoretical formula?
12. With `S=15s` and `$__interval=2m`, what is `$__rate_interval` by the theoretical formula?
13. Why does Grafana add roughly one scrape interval to the rate window when auto step grows?
14. Distinguish Min interval from Min step in a Grafana Prometheus query.
15. If Grafana assumes a 60s scrape when the target actually scrapes every 10s, what happens to smoothing?
16. How do `$__range`, `$__range_s`, and `$__range_ms` differ?
17. Write a Stat panel query showing HTTP request increase across the entire dashboard window.
18. Why should Stat `increase(counter[$__range])` use Instant query when you only want one total?
19. Why is `rate(counter[5m]) * $__range_s` not the full-day request total when traffic fluctuates?
20. Write a classic histogram p95 query using `$__rate_interval` and explain why `le` must be kept.
21. Why can p95 change on zoom even when underlying raw Counter metrics are identical?
22. Compare `max_over_time(gauge[5m])` with Grafana's Max reducer over `query_range` points.
23. For the lab, calculate RPS of `api-a`, `api-b`, and the total service.
24. For the lab, calculate HTTP 5xx ratio and latency ≤500ms ratio.
25. For the lab, bucket ≤500ms is 125, bucket ≤1s is 127, count=132. Estimate classic p95 by interpolation.
26. After stopping `api-b`, why might `rate(...[1m])` still return old samples briefly?
27. Why does `up=0` not prove business traffic for the service is 0?
28. Name three key parameters from Grafana Query Inspector to verify a chart.
29. For a 24h panel with 900 points, calculate the rough resolution-based step.
30. Why can a 1-minute spike disappear on a 7-day dashboard?
31. Distinguish `rate(recorded_rate[W])` from directly reading the recorded RPS.
32. Why can `avg_over_time(availability_ratio[30d])` be wrong for a 30-day request-based SLO?
33. Can `$__rate_interval` be placed in a Prometheus recording rule? What should replace it?
34. List five distinct "No data" scenarios and one check for each.
35. Give three ways to lower the cost of a 30-day range query on high-cardinality metrics.
36. Design an experiment to isolate the effects of `W` and `step` on a chart.

**Guided Answers:**

- (1) Scrape fetches raw samples, W is historical input window, step is query evaluation cadence, rule E is rule cadence. (2) Usually no; at least two samples are required.
- (3) No. (4) Each query mark uses a different lookback window. (5) Summing Counters can mask per-instance resets.
- (6) Time range, resolution, Max data points, and min constraints. (7) Yes. (8) W may become smaller than S or lack 2 samples.
- (9) `sum by(service,route,method)(rate(counter[$__rate_interval]))`. (10) `max($__interval+S,4S)`.
- (11) `max(25s,60s)=60s`. (12) `max(135s,60s)=135s=2m15s`.
- (13) Creates overlap to reduce missed Counter increments at boundaries. (14) One bounds auto interval; the other can override assumed S.
- (15) Rate window can be longer and smoother than needed. (16) Duration string / seconds / milliseconds.
- (17) `sum(increase(counter[$__range]))`. (18) Single evaluation at range end rather than a sliding full-range window at every point.
- (19) Multiplying the last 5m rate by a day does not equal the full day's increase. (20) `histogram_quantile(0.95,sum by(service,le)(rate(bucket[$__rate_interval])))`.
- (21) Histogram rate window grows/shrinks with zoom. (22) Max of raw samples inside W at each point vs. Max of returned points.
- (23) `api-a` 10.4 RPS, `api-b` 16 RPS, total 26.4 RPS. (24) 5xx `7/132≈5.303%`, ≤500ms `125/132≈94.697%`.
- (25) `0.5 + (125.4−125)/(127−125)×0.5=0.6s`. (26) Range selector still reads samples before the target becomes stale.
- (27) A broken metrics pipeline does not mean the business pipeline stopped. (28) Interpolated `query`, `start/end`, `step`.
- (29) `86400/900=96s` before rounding/clamping. (30) Coarse step and rate smoothing. (31) Recorded rate is not a Counter.
- (32) Unequal traffic across intervals; lacks request weighting. (33) No; use a concrete window like `[5m]`.
- (34) Insufficient samples, target DOWN, target disappeared, new metric, wrong selector/missing label, expired retention. (35) Scope filters, recording/long-term storage, suitable step, and fewer labels.
- (36) Compare two W values with fixed start/end/step, then hold W fixed and vary step; inspect in Inspector.

## 17. Dashboard Production Readiness Checklist

### 17.1. Data Source Layer

- [ ] Verified whether each metric is Counter, Gauge, or Histogram and used the right function.
- [ ] Known the **actual** scrape interval of each target and checked `up`/scrape errors.
- [ ] Raw series carry valid `service,route,method,status,instance` labels with real values.
- [ ] Normalized route templates; no raw IDs/PII in labels.
- [ ] Confirmed sufficient samples in W; never treat an empty vector as rate 0.
- [ ] Handled Counter resets via `rate` before `sum`.

### 17.2. Grafana Query and Time Layer

- [ ] Distinguished dashboard time range, query step, and range window as three separate parameters.
- [ ] Used `$__rate_interval` for Counter `rate()`/`increase()` in visualizations where auto-ranging makes sense.
- [ ] Used `$__interval` appropriately for auto-resolution/smoothing, never treating it as scrape cadence.
- [ ] Matched datasource scrape interval/Min step to actual source; never confused Min interval with Min step.
- [ ] Verified how Max data points and Min interval behave across zoom levels.
- [ ] Checked Query Inspector for interpolated PromQL and `start/end/step`.
- [ ] For total dashboard-window events, used `increase(counter[$__range])` with Instant query.
- [ ] For full-window SLI Stats, summed numerator/denominator rather than averaging ratios.
- [ ] In Prometheus recording/alerting rules, used fixed W and **never** Grafana variables.
- [ ] Confirmed dashboard timezone when investigating incident timestamps.

### 17.3. Performance and Operational Quality

- [ ] RPS, p95, error ratio, and SLI share matching source, label scope, units, and clearly defined windows.
- [ ] Inspected charts zoomed in and zoomed out, accounting for missed spikes at coarse step.
- [ ] Never concluded "no spike occurred" solely from a low-resolution long-range dashboard.
- [ ] Verified Grafana No data/Null policies do not hide scrape failures.
- [ ] Monitored query latency, TSDB series count, retention, and downsampling if applicable.
- [ ] Used recording rules for heavy queries while accounting for lack of prehistory.
- [ ] Never anchored alerting/SLIs to a viewer's dashboard time range.
- [ ] Maintained a runbook to rapidly pinpoint metric, PromQL, Grafana interpolation, or storage issues.

## 18. Official References and Conclusion

Interpolation behavior and option names can vary by Grafana version. Always check the official docs for **the version running in your system**:

- [Grafana — Global variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/#global-variables) — `$__interval`, `$__interval_ms`, `$__range`, and time variables.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — Prometheus query editor, Min step, and data source settings.
- [Grafana — Query editor and rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — `$__rate_interval` and PromQL interpolation.
- [Grafana — $__rate_interval for Prometheus rate functions](https://grafana.com/blog/2020/09/28/new-in-grafana-7.2--rate_interval-for-prometheus-rate-queries-that-just-work/) — rationale behind minimum window and overlap.
- [Grafana — Query Inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/) — inspecting actual queries and responses.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — range selectors, instant/range vectors, query evaluation.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `irate`, `avg_over_time`, `histogram_quantile`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/) — `/api/v1/query` and `/api/v1/query_range` with `start/end/step`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — rule evaluation cadence and recorded metric semantics.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — retention and TSDB history limits.

**Conclusion:** When Grafana plots Prometheus data, keep **scrape cadence** (raw samples), **rate range W** (rate calculation window), and **query step Δ** (result timestamps) separate, and remember that **dashboard time range** only defines the viewer's span. `$__interval` serves auto-resolution; `$__rate_interval` sizes Counter rate windows to fit resolution and Grafana's assumed scrape interval; `$__range` spans the entire dashboard window. **Never put Grafana variables into Prometheus alerting/recording rules**, never turn No data into 0, and never treat a flat line on a long-term dashboard as proof no spike occurred. When results look off, open **Query Inspector**, check `up`/raw samples, isolate W and step independently, and only then change configuration.
