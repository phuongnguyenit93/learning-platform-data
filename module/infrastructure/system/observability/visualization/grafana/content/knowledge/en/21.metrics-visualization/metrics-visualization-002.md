# Representing Counters with Appropriate Rates or Increases

## 1. Objective: Reading Cumulative Metrics Correctly

In the **Metrics Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to design dashboards that query and visualize metrics from **Prometheus**, logs from **Loki**, traces from **Tempo**, or compatible sources. Operational dashboards typically track requests, HTTP errors, transferred bytes, retries, completed jobs, and processed messages. Many of these metrics are **counters**: cumulative values that increase over time and typically reset to 0 when the process or metric source restarts.

If you plot a raw counter directly, the line usually keeps rising monotonically, hiding the actual traffic rhythm. If you use the wrong function, a restart can look like a sharp drop or negative traffic. The designer must decide which question to answer:

- **Rate:** how many units per second is the system processing?
- **Increase:** how many units were added during a window?
- **Instant rate (irate):** how is the estimated rate from the two latest samples changing?
- **Raw counter:** what is the cumulative total since the series was initialized?

This lesson explains how to represent counters with appropriate rates or increases in **Grafana + Prometheus**, how to select time windows, handle resets, order aggregations, and configure panels.

After this lesson, learners can:

1. Distinguish counters from gauges and recognize counter metrics by name, type, and semantics.
2. Explain `rate()`, `irate()`, `increase()`, and `resets()` using examples with resets.
3. Choose `rate` for throughput, `increase` for total volume over a window, raw counter for cumulative inspection, and `irate` for intentional observation of rapid fluctuations.
4. Write PromQL in the correct order: compute rate/increase **per series before aggregating**.
5. Choose a range window suited to the scrape interval and use Grafana's `$__rate_interval`.
6. Display proper unit, legend, query type, time range, no data, and counter resets on dashboards.
7. Represent histogram counters such as `_bucket`, `_count`, and `_sum` without confusing them with gauges or raw observations.
8. Design alerts and recording rules with the same semantics while keeping them independent of panel visualizations.

> **Principle:** A counter stores a **cumulative total**; `rate` and `increase` interpret the **gain over a time interval**. Choose the function based on the question, not on the shape of the chart line.

## 2. What Is a Counter and How Does It Differ from a Gauge?

### 2.1. Counter

A counter is a metric that only increases or stays constant during the lifetime of a time series; it may **reset to a lower value**, typically when a process restarts or instrumentation re-initializes. Examples:

- `http_requests_total`: total HTTP requests processed.
- `process_cpu_seconds_total`: total CPU time consumed.
- `node_network_receive_bytes_total`: total bytes received.
- `queue_messages_processed_total`: total messages processed.
- `job_failures_total`: total job failures.

The `_total` suffix is a common convention in the Prometheus exposition format, though you must not rely on the name alone to draw conclusions. You need to understand the metric's semantics and the type exposed by the exporter.

Raw counter example:

| Timestamp | `http_requests_total` |
| --- | ---: |
| 10:00 | 100 |
| 10:01 | 130 |
| 10:02 | 170 |
| 10:03 | 210 |
| 10:04 | 260 |

The values above are **cumulative totals**, not requests per minute. The approximate rate of increase between 10:03 and 10:04 is 50 requests/minute, equivalent to about 0.833 requests/second.

### 2.2. Gauge

A gauge represents a value that can go up or down according to current state:

- `queue_depth`: number of items waiting.
- `temperature_celsius`: current temperature.
- `memory_usage_bytes`: memory currently in use.
- `active_connections`: number of active connections.
- `cpu_utilization_ratio`: CPU utilization level.

Example:

| Timestamp | `queue_depth` |
| --- | ---: |
| 10:00 | 12 |
| 10:01 | 18 |
| 10:02 | 9 |
| 10:03 | 25 |
| 10:04 | 14 |

A gauge can normally drop from 18 to 9. If you apply `rate(queue_depth[5m])`, Prometheus can misinterpret a metric that does not have counter semantics. For gauges, questions usually fit raw value, `delta()`, `deriv()`, or gauge aggregations depending on the goal.

### 2.3. Quick Comparison

| Characteristic | Counter | Gauge |
| --- | --- | --- |
| Meaning | Cumulative total | State value |
| Normal direction of change | Non-decreasing | Can increase or decrease |
| On process restart | May reset | Value is re-sampled according to new state |
| Common functions | `rate`, `irate`, `increase`, `resets` | raw value, `delta`, `deriv`, `avg_over_time`, `max_over_time` |
| Example | Requests processed | Requests waiting |
| Common panels | Rate Time series; Stat total over range | State Time series; Gauge/Stat |

**Do not apply `rate()` to every metric just to get a nicer curve.** First verify metric type, unit, reset behavior, and business meaning.

## 3. Four Ways to View the Same Counter

### 3.1. Raw Counter — Cumulative Total

~~~promql
http_requests_total{service="checkout"}
~~~

Use this when you want to view the current cumulative total or inspect the metric/exporter. A raw counter can be useful for technical debugging, but it is **not** the best choice for reading traffic over time: an upward-sloping line does not directly show when the system was busy or idle.

### 3.2. rate() — Average Rate per Second Over a Window

~~~promql
rate(http_requests_total[5m])
~~~

`rate()` estimates the average per-second rate of increase **per second** over the range vector, handling counter resets and extrapolating to the window boundaries according to Prometheus's algorithm. It fits throughput dashboards, CPU seconds per second, bytes per second, and many other counter metrics.

Example: `rate(http_requests_total[5m]) = 12.5` means an estimated average rate of about **12.5 requests/second** over the 5-minute window at evaluation time.

### 3.3. increase() — Estimated Increase Over a Window

~~~promql
increase(http_requests_total[1h])
~~~

`increase()` estimates the total counter gain within the range vector. It answers questions like "roughly how many requests occurred in the past hour?". Prometheus calculates this using the same reset correction and extrapolation mechanism as `rate()`, multiplied by the window length. Therefore, the result **can be fractional**, even when the underlying counter only increments by integers.

Example: `increase(http_requests_total[1h]) = 45,230` represents an estimate of roughly 45,230 requests in the one-hour window, not the current raw counter value.

### 3.4. irate() — Instantaneous Rate from the Last Two Samples

~~~promql
irate(http_requests_total[5m])
~~~

`irate()` computes the per-second rate from the **two most recent samples** in the range vector. The `[5m]` range defines where to look for samples; it does not mean `irate` averages across all 5 minutes. This function reacts quickly to changes but fluctuates easily, especially with sparse scrape intervals or traffic bursts.

Use `irate()` when you intentionally want high-resolution observation of short-term volatility and accept noise. For overview dashboards or stable alerts, `rate()` is usually more suitable.

### 3.5. Quick Selection Table

| Question | PromQL | Result/Unit | Suitable panel |
| --- | --- | --- | --- |
| Request rate over a 5m window? | `rate(counter[5m])` | requests/s | Time series, Stat |
| How many requests in 1h? | `increase(counter[1h])` | requests in 1h | Stat, Table, Bar chart |
| Rate from the two latest samples? | `irate(counter[5m])` | requests/s | Detailed Time series |
| How many times did the counter reset? | `resets(counter[1h])` | reset count in 1h | Stat, Time series |
| Current raw counter total? | `counter` | cumulative requests | Inspection Stat/Table |

**Panel titles must state the calculation and window clearly:** "Checkout requests/s — rate 5m" differs from "Checkout requests — increase 1h". Do not name both "Requests".

## 4. Example Calculating `rate` and `increase` with a Counter Reset

Suppose the checkout process emits `http_requests_total`. Scrapes occur every minute and the raw counter has these samples:

| Timestamp | Counter | Interpretation |
| --- | ---: | --- |
| 10:00 | 100 | Start of observation |
| 10:01 | 130 | Gain of 30 |
| 10:02 | 170 | Gain of 40 |
| 10:03 | 10 | Process restart, counter reset |
| 10:04 | 30 | Gain of 20 after reset |

In this simplified example, assume samples lie right on observation boundaries with no scrape gaps. We calculate **sample-to-sample increments** after reset adjustment:

~~~text
100 -> 130 : +30
130 -> 170 : +40
170 ->  10 : reset, post-reset portion currently has +10
 10 ->  30 : +20
Estimated total gain over 4 minutes = 30 + 40 + 10 + 20 = 100
~~~

Thus, under simplified assumptions, the sample-to-sample gain between both ends of the observation is 100 requests over 4 minutes, corresponding to a simple average rate of 100 / 240 = 0.4167 requests/second. The last two samples yield a simple instantaneous rate of (30 − 10) / 60 = 0.3333 requests/second; there is one reset in the sample sequence.

This is an **arithmetic illustration**, not the guaranteed output of a PromQL expression with an exact 4-minute range selector. Prometheus range selectors are open on the start and closed on the end; `rate()`/`increase()` also extrapolate based on sample positions relative to range boundaries. Thus an actual query might exclude the sample right on the left boundary and differ from sample-to-sample division. When verifying, inspect evaluation time, range selector, and raw samples in Query Inspector.

### 4.1. Why Do Raw Counters Create Fake Drops?

If plotted directly, the chart drops from 170 to 10 at 10:03. Viewers might think the service lost 160 requests or had negative traffic. In reality, that is a **reset**, not retracted requests. Use `rate()`/`increase()` on counters so Prometheus handles resets with appropriate semantics.

### 4.2. Resets Are Behavior Worth Monitoring

Resets can occur when:

- A container/pod restarts.
- A process is redeployed.
- An exporter restarts or an instance is replaced.
- A counter is re-initialized by application lifecycle logic.
- A series disappears and later reappears with the same labels.

A single reset does not automatically prove an incident. Cross-reference pod restarts, deployment annotations, logs, and traces to determine the cause. If resets occur repeatedly, inspect process stability or instrumentation.

## 5. Why Must Resets Be Handled Before Summing?

### 5.1. Each Time Series Can Reset Independently

Metrics typically carry labels such as `service`, `pod`, `instance`, and `region`. Each pod has its own counter:

| Timestamp | `pod-a` counter | `pod-b` counter |
| --- | ---: | ---: |
| 10:00 | 100 | 50 |
| 10:01 | 130 | 70 |
| 10:02 | 10 (reset) | 95 |
| 10:03 | 30 | 110 |

If you sum raw counters first:

~~~promql
sum by (service) (http_requests_total{service="checkout"})
~~~

The total can drop when `pod-a` resets, even though actual traffic did not drop correspondingly. Aggregating first **hides which series reset**.

### 5.2. The Right Order: `rate` per Series, Then `sum`

~~~promql
sum by (service) (
  rate(
    http_requests_total{service="checkout"}[5m]
  )
)
~~~

Prometheus detects resets on each series individually before summing the rate results. This is the standard pattern for computing total service throughput across multiple pods/instances.

Do not follow the idea "sum counters first, then rate the sum" if your goal is proper reset handling. The expression `rate(sum(...))` is not a valid simple range-vector expression without a subquery; even with a subquery, aggregating first can mask individual series resets.

### 5.3. Keep Only the Needed Label Level

| Query | Output |
| --- | --- |
| `sum(rate(counter[5m]))` | Single total across all series matching selector |
| `sum by (service)(rate(counter[5m]))` | One series per service |
| `sum by (service, code)(rate(counter[5m]))` | One series per service and HTTP code |
| `sum by (pod)(rate(counter[5m]))` | One series per pod, suitable for drilldown |

Keeping too many labels can inflate cardinality and clutter legends; dropping too many labels loses analytical breakdown. For error ratios, compute numerator and denominator over the **same label set** before dividing:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

If the real metric uses `status_code` instead of `code`, substitute the correct label. The denominator must represent the **total requests** of the same population. Do not take the 5xx rate of one group and divide by the total requests of another.

### 5.4. Counter Resets and Series Churn

When a new pod appears, its series may start at 0; the old pod disappears. Changing labels like `pod`/`instance` creates **new series**. `rate()` evaluates each series that has enough samples, and `sum by(service)` combines the results. During the initial moments of a new series before two samples exist, the rate may not yet appear.

Do not treat missing data during the few minutes after a rollout as zero traffic. Check target discovery, scrape health, pod readiness, and sample counts before drawing conclusions.

## 6. Choosing the Range Window: Scrape Interval, Query Step, and Smoothness

### 6.1. Range Vector Must Contain Enough Samples

`rate()` and `increase()` require at least two samples in the range vector to estimate gain. If the window is shorter than the scrape interval or contains only one sample, the result may be **No data**.

Example with Prometheus scraping every 30 seconds:

| Range window | Ideal samples under continuous scraping | Notes |
| --- | ---: | --- |
| 15s | 0–1 | Usually insufficient |
| 30s | ~1 | May not have two samples |
| 1m | ~2 | Sensitive to scrape gaps and boundaries |
| 2m | ~4 | Usually more stable |
| 5m | ~10 | Smoother, but slower to react |

Actual sample count also depends on range boundaries, scrape jitter, target availability, and query evaluation time.

### 6.2. Trade-off Between Short and Long Windows

- **Short window:** reflects changes quickly, but is noisier, prone to missing samples, and sensitive to scrape delays.
- **Long window:** smooth and tolerant of some scrape gaps, but delays signals during sudden traffic shifts.
- **Business-aligned window:** must match the SLO/alert and traffic frequency. For example, 5m fits overview dashboards, whereas 1m may be needed for short-term investigation if scrapes are frequent enough.

There is no single fixed range valid for all services. Choose based on **scrape interval, query step, rate of change, and operational question**.

### 6.3. Grafana Rate Interval Macro

In the Prometheus data source, Grafana provides the `$__rate_interval` macro to select a rate window based on query interval and configured scrape interval. The formula documented by Grafana is:

\[
\text{\$__rate_interval} = \max(\text{\$__interval} + \text{scrape\_interval}, 4 \times \text{scrape\_interval})
\]

The goal is ensuring sufficient overlap and samples when Grafana automatically adjusts the query step based on panel width and time range.

Example query:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

The macro is written as `[$__rate_interval]` inside the range selector; this is a Grafana variable interpolated before sending PromQL, not a built-in server-side Prometheus variable.

`$__rate_interval` is only reliable when the **scrape interval configured in the Grafana data source/Min step reflects the actual scrape configuration**. If Prometheus scrapes every 30s but Grafana assumes 15s, the auto-selected window may be too short.

### 6.4. Query Interval, Min Step, and Scrape Interval

| Parameter | Meaning | Impact |
| --- | --- | --- |
| `$__interval` | Spacing between query points auto-selected by Grafana from time range and panel width | Determines resolution/step of range queries |
| `$__rate_interval` | Range vector window suited for `rate` based on scrape interval and query interval | Determines how many samples are used to estimate rate |
| Query Min step | Minimum step/query resolution limit configured in the editor | Affects number of points returned |
| Scrape interval | Cadence at which Prometheus collects samples from targets | Basis for choosing range window and evaluating missing samples |

Do not confuse `$__interval` with the range selector. `rate(counter[$__interval])` can lack samples when the interval is small; prefer `$__rate_interval` for Prometheus rate panels when supported.

### 6.5. Choosing a Window for `increase()`

`increase(counter[1h])` asks for the gain over a **sliding one-hour window** at each evaluation time. If the query type is Range, Grafana computes a 1h window at each point, so the chart represents a **rolling one-hour increase**, not a single total for the entire dashboard time range.

To get the total over the entire dashboard range:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Configure the query type as **Instant** (or equivalent instant query execution) to get a single value at the end of the range, with `$__range` representing the selected dashboard window. If you use a Range query, each point is the gain over a sliding `$__range` window ending at that point—a completely different meaning.

## 7. Choosing PromQL by Observational Question

### 7.1. Total and Per-Service Throughput

Total requests per second:

~~~promql
sum(
  rate(http_requests_total[$__rate_interval])
)
~~~

By service:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

By service and HTTP code:

~~~promql
sum by (service, code) (
  rate(http_requests_total[$__rate_interval])
)
~~~

If the actual metric uses `status_code` instead of `code`, substitute the correct label. Metric and label names here are examples; verify exposition/Explore before applying.

### 7.2. 5xx Error Rate and Error Ratio

5xx error rate:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[$__rate_interval])
)
~~~

Raw error ratio from 0 to 1:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Set Unit to **Percent (0.0–1.0)** so raw `0.02` renders as `2%`. If you multiply the expression by 100, choose Unit `Percent (0–100)`. Handle zero denominator or absent metrics according to panel/alert policy; do not assume they mean 0% errors.

### 7.3. Byte Throughput

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total[$__rate_interval])
)
~~~

Set Unit to **bytes/sec** or equivalent in Grafana. Do not set `bytes`, because the rate result is **bytes per second**.

### 7.4. CPU Time Consumption

~~~promql
sum by (instance) (
  rate(process_cpu_seconds_total[$__rate_interval])
)
~~~

Unit can be displayed as **seconds/second** or a CPU ratio per dashboard convention. With multiple CPU cores, the sum can exceed 1; if you want CPU percentage relative to one core or total cores, define the denominator and scope explicitly. Do not change the unit to Percent and assume `1.0` equals 100% of the entire machine.

### 7.5. `increase()` for Window Totals

Total request gain in 1h by service:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Use an **Instant** query so Stat/Table displays the estimated total within the dashboard range. Example title: "Requests in selected range (increase)". The unit is **requests**, not requests/s.

To view error counts per 5-minute window:

~~~promql
sum by (service) (
  increase(http_requests_total{code=~"5.."}[5m])
)
~~~

This is the estimated gain **within each 5-minute window**, not a per-second rate.

### 7.6. Using `irate()` Intentionally

~~~promql
sum by (service) (
  irate(http_requests_total[$__rate_interval])
)
~~~

`irate()` is useful when inspecting bursts at high resolution with sufficiently dense samples. If the scrape interval is 60s and the dashboard query step is 5s, multiple evaluation times may reuse the same last two samples, making the line look stepped. For alerts, brief spikes can cause flapping; `rate()` over an SLO-aligned window is usually easier to tune.

### 7.7. Checking Resets

~~~promql
sum by (service, instance) (
  resets(http_requests_total[1h])
)
~~~

`resets()` counts how many times a counter decreased within the range according to Prometheus's reset detection. You can place a Table/Stat panel next to throughput to check instance restarts. `resets()` does not itself reveal why resets occurred; correlate with Kubernetes pod restarts, deployment events, and logs.

## 8. Representing Histogram Counters with Correct Semantics

A Prometheus classic histogram typically exports series with these suffixes:

- `_bucket`: cumulative counter of observations less than or equal to each bucket boundary `le`.
- `_count`: counter of total observations.
- `_sum`: sum of observed values; for non-negative durations, this field behaves like a counter. If a histogram allows negative observations, `_sum` can decrease and no longer carries monotonic counter semantics.

Example request duration histogram:

~~~text
http_request_duration_seconds_bucket{le="0.1"}
http_request_duration_seconds_bucket{le="0.5"}
http_request_duration_seconds_bucket{le="1"}
http_request_duration_seconds_bucket{le="+Inf"}
http_request_duration_seconds_sum
http_request_duration_seconds_count
~~~

In this non-negative request duration example, `_bucket`, `_count`, and `_sum` all behave as counters, not gauges. To compute p95 over a 5-minute window, apply `rate` to each bucket first and then aggregate by `le`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[$__rate_interval])
  )
)
~~~

The result is the estimated p95 duration in **seconds**. Do not sum bucket boundaries, do not plot raw `_bucket` series as individual request latencies, and do not apply `increase()` and call the result p95.

### 8.1. Observation Rate from `_count`

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count[$__rate_interval])
)
~~~

The result is observations/second (usually requests/second if each request generates one observation). This is the throughput of **recorded observations**, not automatically equal to total requests if instrumentation only observes a subset of requests.

### 8.2. Mean Duration from `_sum` / `_count`

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[$__rate_interval])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[$__rate_interval])
)
~~~

If every observation is a request duration, the result is the mean duration in the window, in seconds. Mean can hide tail latency; use quantiles/histograms when p95/p99 is needed. Ensure numerator and denominator share the same scope, labels, and window.

### 8.3. Native Histograms

Prometheus native histograms store distributions within a single histogram sample rather than multiple classic bucket series. How they are queried/aggregated depends on Prometheus version, client instrumentation, scrape configuration, and supported histogram functions. Do not copy classic `_bucket` queries verbatim to native histograms. Check version schemas and documentation before building panels; the principle remains to preserve histogram semantics and never confuse raw counts with latency.

## 9. Configuring Grafana Panels for `rate` and `increase`

### 9.1. Time Series for Throughput

1. Create a panel, select the Prometheus data source, and query `sum by (service)(rate(...[$__rate_interval]))`.
2. Choose **Time series** visualization.
3. Set Unit to **requests/sec** or the unit matching the metric.
4. Legends should retain service/instance per the question; avoid displaying hundreds of pods when only the service total is needed.
5. Set a title stating the function and window, e.g. **Checkout throughput — rate 5m** if the actual range is 5m, or **rate $__rate_interval** if using the dynamic macro.
6. Check tooltip, decimals, null handling, and time range.
7. Use Query Inspector to review the interpolated query, step, and range selector.

### 9.2. Stat for Total `increase` Over Dashboard Range

1. Create a Stat panel with query `sum by(service)(increase(counter[$__range]))`.
2. Set query type to **Instant** to evaluate at the end of the dashboard range.
3. Set Unit to **requests** (or bytes/messages depending on the counter).
4. Set a title like **Requests in selected range — increase**.
5. When changing the time range from 1h to 24h, the value should reflect the estimated gain over the new range.
6. If Range query is enabled, understand the chart will display a rolling increase at each evaluation point, not a single overall total.

### 9.3. Bar Chart Comparing Increases by Service

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

Use an Instant query with a Bar chart or Table to compare services over the same dashboard range. Check that services share the same collection period and are not excluded by selectors/permissions. If a service has no samples, do not automatically assign 0.

### 9.4. Unit and Panel Title Are Part of Correctness

| Raw result | Suitable display unit | Example title |
| --- | --- | --- |
| 12.5 | requests/sec | Checkout requests/s — rate 5m |
| 45,230 | requests | Checkout requests — increase 1h |
| 1,048,576 | bytes/sec | Network receive — rate 5m |
| 0.025 | Percent (0.0–1.0) | HTTP 5xx ratio — rate 5m |
| 0.42 | seconds | Request duration mean — rate sum / rate count |
| 1 | resets | Counter resets — last 1h |

Unit changes formatting only, not the raw numeric value. Panel titles should tell readers **whether it is rate or increase, the window length, and which label scope**.

## 10. Query Types: Range vs. Instant in Grafana

### 10.1. Range Query for Curves Over Time

When **Range** is selected, Grafana asks Prometheus to evaluate the expression at multiple evaluation timestamps across the dashboard time range. Each point gets its own range vector.

Example:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

The result is a throughput curve over time. Each point is the average rate over the corresponding window at that evaluation timestamp.

### 10.2. Instant Query for End-of-Range Value

When **Instant** is selected, Prometheus evaluates the expression once at the query's current evaluation time (usually corresponding to the end of the time range in a dashboard context). Use this for Stat/Table when a single aggregated value is desired.

Example:

~~~promql
sum by (service) (
  increase(http_requests_total[$__range])
)
~~~

This is the estimated total counter increase across the entire dashboard range at that evaluation point. If Range is selected instead of Instant, Grafana can produce a **rolling increase** series where each point covers a window of length `$__range`.

### 10.3. When Both Current Value and History Are Needed

A dashboard can have multiple panels:

- **Current throughput:** Instant query `sum(rate(counter[5m]))` with Stat.
- **Historical throughput:** Range query `sum(rate(counter[$__rate_interval]))` with Time series.
- **Total in selected range:** Instant query `sum(increase(counter[$__range]))` with Stat or Table.

Do not give all three panels the exact same query and title without explaining their different meanings.

## 11. Missing Data, Zero, and No Traffic

### 11.1. No Sample Does Not Mean Counter Equals 0

A series can be absent due to:

- Target not yet scraped or scrape failed.
- Metric created only after the first request arrives.
- Process just restarted and lacks two samples yet.
- Wrong label selector or mismatched variable.
- Time range contains no samples.
- Retention or remote read/query path issues.
- Data source/backend permissions disallow viewing the data.

Prometheus can return **No data** when a range vector has fewer than two samples for `rate()`/`increase()`. Do not replace No data with 0 just to make the panel look steady.

### 11.2. Distinguish Three States

| State | Meaning | How to represent |
| --- | --- | --- |
| Counter rate = 0 | Valid samples exist and did not increment in window | Display `0 req/s` |
| No data | Not enough matching data to calculate | Display `No data` or missing-data status |
| Query error | Backend/plugin/query failed to execute | Display error, check query and permissions |

A counter metric may **not exist until the first event occurs**. If you want to show zero when there are no requests, you may need appropriate metric/instrumentation design or controlled PromQL fallback; do not blindly use `or vector(0)` because it can produce a zero series that loses the proper service/labels.

### 11.3. Scrape Gaps and Stale Samples

If a pod fails to be scraped for 2 minutes, `rate()` may lack enough samples or compute only from the remaining samples in the window. With Stat using Last not null, the panel may display an old value as if it were current. Combine with:

~~~promql
up{job="checkout"}
~~~

and check the last sample timestamp, target health, Query Inspector, and panel time range. Rate values should be read alongside source **freshness**.

## 12. Choosing Visualizations and Presenting Units

### 12.1. Mapping Questions to Panels

| Question | Query | Visualization | Unit |
| --- | --- | --- | --- |
| Throughput over time | `rate(counter)` | Time series | requests/sec |
| Total requests in range | `increase(counter[$__range])` Instant | Stat/Table | requests |
| Compare totals by service | `increase(counter[$__range])` Instant | Bar chart/Table | requests |
| Resets by instance | `resets(counter[1h])` | Table/Stat | resets |
| Byte throughput | `rate(bytes_total)` | Time series | bytes/sec |
| Histogram observation rate | `rate(_count)` | Time series | observations/sec |
| P95 latency | `histogram_quantile(rate(_bucket))` | Time series | seconds |

### 12.2. Avoid Misleading Legends

A query:

~~~promql
sum by (service, instance) (
  rate(http_requests_total[$__rate_interval])
)
~~~

can produce multiple series per service. If the panel is titled "Checkout total throughput" while the legend splits by instance, viewers might try to add lines visually and misread them. If you need the service total, aggregate with `sum by(service)`; if you need per-instance breakdown, title/legend must state that clearly.

Use display names to add context, but **do not strip distinguishing labels needed for investigation**. Tooltips should show service, instance, environment, value, and timestamp.

### 12.3. Thresholds and Units

- `rate` has per-second units; an increase of 20 requests/s is not the same as a total gain of 20 requests.
- `increase` has count units; do not attach requests/sec.
- Ratios from 0–1 need `Percent (0.0–1.0)`; ratios multiplied by 100 need `Percent (0–100)`.
- CPU seconds per second can exceed 1 when summing multiple cores; define clearly before converting to percent.
- Bytes/sec must use data rate units, not cumulative bytes.

Unit changes formatting only, not raw numeric values. A green line does not prove the query has the right scope or had no counter resets; inspect raw values, query, and unit.

## 13. Combining Counter Metrics with Logs and Traces

### 13.1. Metrics Answer "How Many" and "At What Rate"

Prometheus counters quantify throughput, errors, retries, bytes, or event counts. `rate` and `increase` interpret counters; they do not pinpoint the specific request that caused an error.

### 13.2. Loki Provides Evidence from Log Records

A Loki panel can filter errors by service:

~~~logql
{service_name="checkout"}
| json
| level="error"
~~~

Log queries return **log entries**; `count_over_time()` counts log entries over a range, while LogQL's `rate()` metric query follows log-range metric semantics. Do not confuse log line count with a Prometheus request counter: a single request can emit multiple log lines or none due to sampling/pipeline behavior.

### 13.3. Tempo Links Specific Traces

If logs include `trace_id` and Grafana has derived fields/data links configured, operators can open the trace in Tempo. Traces may be sampled, contain many spans, and have separate retention. A rising `rate(http_requests_total[5m])` does not mean every log/trace in those 5 minutes belongs to those same requests.

**Investigation flow:** detect abnormal throughput/error rate → filter Loki by service/time range → grab specific trace ID → open Tempo and inspect spans/dependencies → correlate with deploys, pod restarts, and counter resets. Keep the same environment/service and time range when switching sources.

### 13.4. Correlation Is Not Causal Proof

If error rate and log count rise together, they may be related, but that does not prove one specific error produced every log entry. Cross-check request/trace IDs, instrumentation, sampling, and query scopes. Do not join solely by timestamp and conclude a one-request–one-log–one-span relationship.

## 14. Recording Rules and Alerting: Reusing Calculations in the Right Place

### 14.1. Recording Rules for Shared Rates

If multiple dashboards need the same per-service throughput, a Prometheus recording rule can precompute and store the rate result:

~~~yaml
groups:
  - name: checkout.rules
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

This is an illustrative example; verify rule file paths, evaluation intervals, labels, and naming conventions in the real system. Recording rules reduce query duplication across dashboards, but **do not replace** checking scrape/reset semantics. Always compute `rate` before `sum`.

### 14.2. Alerts Based on Rate/Error Ratio

Example condition for 5xx ratio exceeding 5% over 5 minutes:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
) > 0.05
~~~

Configure a separate alert rule with evaluation interval, `for`, labels, annotations, and No Data/Error policy. The query should handle services with no traffic or zero denominator according to policy. Do not use panel transformations or Stat colors as an alert rule.

### 14.3. `irate()` and Spike-Sensitive Alerts

`irate()` uses only the two latest samples. A brief burst can cause alerts to flap quickly; when evaluation interval and scrape cadence misalign, results become unstable. `rate()` over a business-meaningful window is usually easier to tune alongside `for`. The choice still depends on spike detection requirements and SLO tolerance.

### 14.4. Reset Alerts and Process Health

You can monitor:

~~~promql
sum by (service, instance) (
  resets(http_requests_total[1h])
)
~~~

A reset is not automatically an incident, especially after a planned deployment. Combine pod restart counts, deployment events, process uptime, and logs to detect abnormal restarts. Do not alert solely on `resets() > 0` without considering lifecycle.

## 15. Optimizing Queries and Avoiding Semantic Errors

### 15.1. Rate Before Aggregate

Good pattern:

~~~promql
sum by (service) (
  rate(http_requests_total[$__rate_interval])
)
~~~

Pattern to avoid for counter resets:

~~~promql
rate(
  sum by (service) (http_requests_total) [5m]
)
~~~

The second expression also requires a subquery to be valid PromQL; even with a subquery, summing raw counters can mask per-series resets before `rate` handles them. Always compute `rate` per series first, then aggregate.

### 15.2. Avoid Unnecessary Label Cardinality

Do not add `request_id`, `trace_id`, or user IDs as Prometheus labels just for dashboard drilldown. High cardinality increases storage and query cost. Use exemplars, logs/traces, and proper data links to jump to specific requests.

### 15.3. Query Window Is Not Panel Resolution

`$__rate_interval` sets the range vector window for `rate`; `$__interval` and Min step affect the query step. Wider panels or longer dashboard ranges can change the step. When comparing two panels, check whether they use the same window and scrape interval assumptions.

### 15.4. Keep Queries Simple and Reproducible

- Filter service/environment in the selector before computing.
- Use `sum by(service)` when per-service totals are needed.
- Never aggregate before `rate`.
- Set Unit/legend/title to state function and window clearly.
- Use recording rules when queries are shared and operationally beneficial.
- Record sample queries and absolute time ranges when reporting incidents.
- Inspect raw counters, rates, resets, and target health whenever numbers look unusual.

## 16. Common Pitfalls and Troubleshooting

| Symptom | Possible cause | Check and fix |
| --- | --- | --- |
| Raw counter climbs steadily; traffic bursts invisible | Plotting cumulative counter | Use `rate()` to see speed over time |
| Counter line drops sharply | Process restart/counter reset or changed series labels | Check `resets()`, pod restarts, and deployments |
| Rate returns no data | Range window has fewer than two samples, scrape gap, or wrong selector | Check scrape interval, `$__rate_interval`, Query Inspector, and `up` |
| Rate negative or drops unexpectedly | Using `rate` on a gauge, aggregating before `rate`, or faulty instrumentation | Verify metric type and `rate` before `sum` order |
| Rate very noisy | Window too short, using `irate`, sparse scrapes | Increase window, try `rate`, and check query step |
| Rate smooth but slow to detect changes | Window too long | Pick a shorter range aligned with scrapes/SLO |
| `increase` is not an integer | Extrapolation and sample boundaries | Interpret as window estimate; do not force arbitrary rounding |
| Stat `increase` changes when time range changes | `$__range` changed | Expected behavior if panel represents total in selected range |
| Increase chart looks repeated | Range query with `increase(counter[$__range])` | Use Instant if a single total is needed |
| Service total drops when one pod restarts | Summing raw counter before reset handling | Apply `rate()`/`increase()` per series, then aggregate |
| 5xx ratio >100% or wrong threshold | Numerator/denominator differ in scope or multiplied by 100 twice | Check label matching, raw ratio, and unit |
| CPU rate exceeds 1 | Summing multiple cores or wrong unit | Clarify per-core/per-host and denominator before converting to percent |
| Service missing from legend | Label selector, metric not yet emitted, or stale variable | Check raw series and variable options |
| Rate zero while target is down | Stale data, zero fallback, or missing scrape state | Cross-check `up`, freshness, and No Data |
| Histogram p95 wrong | Wrong bucket query/aggregation or mixing classic/native | `rate` per bucket then aggregate by `le`; check schema |
| `resets()` spikes after rollout | Planned restarts or process crashes | Correlate deployment events, restart reasons, and logs |

### 16.1. Counter Panel Investigation Workflow

~~~mermaid
flowchart TD
  A[Abnormal counter panel] --> B{Is metric actually a counter?}
  B -- No --> C[Use appropriate gauge semantics]
  B -- Yes --> D{Does query run rate/increase before aggregating?}
  D -- No --> E[Fix order: per-series first, then sum]
  D -- Yes --> F{Are range window and scrape interval compatible?}
  F -- No --> G[Check $__rate_interval, Min step, scrape config]
  F -- Yes --> H{Any resets or series churn?}
  H -- Yes --> I[resets(), up, pod restarts, deployments]
  H -- No --> J[Check labels, time range, query step, and unit]
  I --> J
  J --> K[Correlate logs/traces and record findings]
~~~

## 17. Lab A — Computing `rate`, `increase`, and `irate` Across a Counter Reset

### 17.1. Sample Data

A process is scraped every 30 seconds, and the counter has these samples:

| Timestamp | Counter |
| --- | ---: |
| 10:00:00 | 240 |
| 10:00:30 | 300 |
| 10:01:00 | 360 |
| 10:01:30 | 20 |
| 10:02:00 | 80 |

Assume samples sit directly on window boundaries, with no scrape gaps, and the counter resets exactly once.

### 17.2. Questions

1. How does the raw counter change at 10:01:30?
2. Compute the adjusted increments across each interval.
3. Compute the total sample-to-sample gain between the first and last sample.
4. Compute the simple sample-to-sample average rate in requests/second.
5. Which two samples does `irate` use at 10:02:00?
6. How many resets occurred in the sample sequence?
7. If you plot the raw counter in a Time series panel, what might a viewer misunderstand?

### 17.3. Answers

~~~text
240 -> 300 : +60
300 -> 360 : +60
360 ->  20 : reset, post-reset portion currently has +20
 20 ->  80 : +60

Estimated total increase = 60 + 60 + 20 + 60 = 200
Duration = 120 seconds
Average rate = 200 / 120 = 1.6667 requests/second
Final irate = (80 - 20) / 30 = 2 requests/second
Resets = 1
~~~

These numbers are **sample-to-sample estimates** with exact boundary alignment. They illustrate reset correction and rate calculations, but do not guarantee that `increase(counter[2m])` or `rate(counter[2m])` outputs equal these exact divisions: Prometheus range selectors are open at the start and closed at the end, and both functions extrapolate. The raw counter dropped from 360 to 20 due to a reset—not negative traffic or 340 deleted requests.

**Passing criteria:** explains reset correction, distinguishes average rate from `irate` using the last two samples, and states why raw counters should not be plotted as throughput.

## 18. Lab B — Choosing `rate` or `increase` for Two Panels

### 18.1. Scenario

Over 15 minutes, counter `checkout_requests_total` rises from 1,000 to 1,900; assume no resets, sufficient samples, and exact boundary alignment.

**Panel requirements:**

- Panel A: per-second throughput curve over the 15 minutes.
- Panel B: a single total request count processed over the entire 15 minutes.
- Panel C: request count in each sliding 5-minute window if the SRE team wants to track volume over time.

### 18.2. Suggested Queries

**Panel A — Range query, Time series:**

~~~promql
rate(checkout_requests_total[$__rate_interval])
~~~

Unit: requests/sec. If the counter increases steadily by 900 requests over 900 seconds, the simple average rate is approximately 1 request/second.

**Panel B — Instant query, Stat:**

~~~promql
increase(checkout_requests_total[$__range])
~~~

Unit: requests. With a 15m time range, the estimated result is approximately 900 requests under the assumed conditions.

This is the sample-to-sample increase under exercise assumptions; actual PromQL output may differ due to the open-start range selector and `increase()` extrapolation.

**Panel C — Range query, Time series:**

~~~promql
increase(checkout_requests_total[5m])
~~~

Each point represents the estimated increase over a sliding 5-minute window. Unit: requests/5m (not requests/s). If you want speed, use `rate` instead.

### 18.3. Review Questions

1. Why does Panel B require Instant to show a single total?
2. If Panel C changes from `increase` to `rate`, how do unit and meaning change?
3. If the dashboard time range changes from 15m to 24h, does Panel B change?
4. If the counter resets during the 15 minutes, is the raw delta 1,900 − 1,000 still valid?
5. If only one sample exists in the range, can you conclude zero requests?

**Hints:** Panel B uses `$__range` so it tracks the dashboard time range; Panel C uses a fixed 5m rolling window; `rate` returns per-second while `increase` returns window gain; raw delta ignores resets and scrape/extrapolation behavior; one sample is insufficient to compute `rate`/`increase`.

## 19. Pre-Release Checklist for Counter Panels

- [ ] Verified whether the metric is a counter or gauge from instrumentation/exporter, not just by name.
- [ ] Raw counters are used only for cumulative inspection, not mistaken for throughput.
- [ ] Throughput uses `rate()` with an appropriate range window.
- [ ] `increase()` is used for window gains, with clear title and unit.
- [ ] `irate()` is used only when sensitivity to the last two samples is needed and volatility is acceptable.
- [ ] `rate`/`increase` is computed per series before aggregating.
- [ ] Labels preserve the exact population and dimensions required for the question.
- [ ] Scrape interval in Grafana data source/Min step matches actual configuration.
- [ ] Range window contains enough samples; `$__rate_interval` is used where appropriate.
- [ ] Distinguished `$__interval`, `$__rate_interval`, query step, and `$__range`.
- [ ] Instant/Range query mode matches Stat total vs. historical Time series.
- [ ] Counter resets, series churn, pod restarts, and target health are accounted for.
- [ ] No data, zero, and query errors are not conflated.
- [ ] Units (`requests/s`, `requests`, `bytes/s`, `seconds`, `Percent`) match raw values.
- [ ] Error ratio uses numerator/denominator with identical scope, window, and labels.
- [ ] Classic histogram buckets are rated before aggregating by `le`; buckets are not mistaken for raw durations.
- [ ] Raw histogram `_count`/`_sum` are treated as counters.
- [ ] Alert rules and recording rules have independent query semantics, not relying on panel colors.
- [ ] Dashboard has clear legends/titles/time range, and Query Inspector was checked.
- [ ] During investigation, logs/traces are linked via proper IDs/fields rather than timestamp-only joins.
- [ ] Queries tested after changing variables, service, environment, and time range.

**Conclusion:** `rate()` expresses average per-second growth rate, `increase()` expresses estimated gain over a window, `irate()` reflects change from the two latest samples, and raw counter is the cumulative total. To represent them accurately, **handle resets per series before aggregating**, choose ranges based on scrape interval and query resolution, configure Instant/Range appropriately, and attach exact units. A good panel tells viewers whether they are looking at **rate, window gain, or cumulative total**.

## 20. Official References

- Prometheus — Query functions (`rate`, `irate`, `increase`, `resets`): https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Querying basics and range vectors: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Metric types: https://prometheus.io/docs/concepts/metric_types/
- Prometheus — Instrumentation practices: https://prometheus.io/docs/practices/instrumentation/
- Prometheus — Recording rules: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — Prometheus template variables: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — Prometheus data source macros: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/#use-interval-and-range-variables
- Grafana — Configure standard field options and units: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/
- Grafana — Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Grafana — Loki metric queries: https://grafana.com/docs/loki/latest/query/metric_queries/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/

Metric names, labels, and data in examples are **illustrative**. When applying them, inspect Prometheus exposition, scrape interval, data source configuration, Grafana version, and actual results in Query Inspector. Do not claim backend verification if you have only checked against hypothetical data tables.
