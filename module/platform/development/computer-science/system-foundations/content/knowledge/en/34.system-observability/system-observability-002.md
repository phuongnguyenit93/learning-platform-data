# Counters, Gauges, Histograms, and How to Read Rates of Change

Observability systems typically collect metrics to answer questions such as: how many requests per second is a service handling, how many connections are open, how deep is a queue, and how long do 95% of requests take to complete. Reading these indicators accurately requires understanding the type of data a metric represents.

Three common metric types are **counters**, **gauges**, and **histograms**. A counter records a cumulative total of events; a gauge represents a value that can increase or decrease; a histogram describes the distribution of multiple measurements. Choosing the wrong metric type or applying the wrong calculation can produce misleading charts, false alerts, and poor operational decisions.

## 1. Metrics and Time Series

A metric is a measurement with a defined name, unit, and meaning. Systems collect metrics over time, forming a **time series**. A series is typically identified by the metric name together with its set of labels.

For example, the metric `http_requests_total` can be broken down by service and status code:

```text
http_requests_total{service="checkout", status="200"}  1250
http_requests_total{service="checkout", status="500"}    12
http_requests_total{service="catalog",  status="200"}  4870
```

Each label combination is a separate series. Data points are recorded at different timestamps, such as every 15 seconds. Looking at a single point is usually not enough to understand system health; you need to observe how values change over time in light of the metric type.

Query examples in this article use Prometheus/PromQL syntax. Function names or storage mechanisms may differ in other observability platforms, but the semantics of counters, gauges, and histograms remain foundational.

## 2. Counter: Counting Cumulative Totals

A **counter** is a metric representing a cumulative total that only increases during its lifetime, or resets when the application restarts or the counter is reinitialized. Counters are suitable for counting events that occur over time.

Examples:

- Total HTTP requests received.
- Total errors occurred.
- Total bytes sent or received.
- Total tasks completed.
- Total connection attempts to another service.

Counter names often carry the `_total` suffix in Prometheus conventions, such as `http_requests_total` or `jobs_completed_total`.

Suppose a process records request counts as follows:

| Timestamp | Counter Value |
| --- | ---: |
| 10:00:00 | 1,000 |
| 10:00:15 | 1,075 |
| 10:00:30 | 1,160 |
| 10:00:45 | 1,240 |

In 45 seconds, the counter rose from 1,000 to 1,240, meaning 240 additional requests occurred. However, the value 1,240 alone does not tell whether the system is processing quickly or slowly. To know the speed, you must compute the increase over time.

### Counter Resets on Process Restart

An in-memory counter in a process typically restarts from 0 when the process restarts. For example:

| Timestamp | Counter Value | Interpretation |
| --- | ---: | --- |
| 10:00:00 | 1,000 | Process is running. |
| 10:00:15 | 1,075 | 75 more events occurred. |
| 10:00:30 | 0 | Process just restarted; counter reset. |
| 10:00:45 | 40 | 40 more events after restart. |

A drop from 1,075 to 0 does not mean negative events occurred. It is a reset signal. Functions like `rate()` and `increase()` in Prometheus are designed to detect counter resets in a sample series and estimate the corresponding increase.

Do not manually subtract the previous value from the current value and treat negative results as negative rates. Likewise, do not sum raw counter values across multiple processes to measure total events over a time window; first compute the rate or increase on each series, then aggregate.

## 3. Rate: Reading a Counter's Rate of Change

**Rate** represents the average increase per unit of time. For counters, a common reading is events per second.

If a counter rises from 1,000 to 1,240 in 45 seconds, the simple average rate is:

\[
\text{rate} = \frac{1240 - 1000}{45}
= \frac{240}{45}
\approx 5.33\ \text{requests/second}
\]

In PromQL:

```promql
rate(http_requests_total[5m])
```

This query estimates requests per second based on counter samples in the last 5 minutes. `rate()` handles counter resets and adjusts to window boundaries based on available samples; therefore, the result may differ from a simple subtraction of the first and last points.

### `rate()`, `increase()`, and `irate()`

| Function | Meaning | When Useful |
| --- | --- | --- |
| `rate(counter[5m])` | Average rate of increase per second over the window | Dashboards and alerts needing relatively stable trends. |
| `increase(counter[5m])` | Estimated total increase over the entire window | Answering how many events occurred during a period. |
| `irate(counter[5m])` | Rate based on the two most recent samples in the window | Observing very recent fluctuations; more volatile. |

For instance, if `rate(http_requests_total[5m])` equals 20, it can be read as the system receiving an average of about 20 requests per second over the 5-minute window. If `increase(http_requests_total[5m])` equals 6,000, the counter increased by roughly 6,000 requests in 5 minutes.

`rate()` is generally better suited for alerting because it smooths short spikes. `irate()` reacts quickly to the latest changes but produces jagged graphs under uneven load. `increase()` is useful when interpreting total events in a window, though its result is an estimate based on samples and can be fractional.

### Choosing the Time Window

The `[5m]` window is not mandatory. Too short a window may have too few samples, producing noisy results or missing data. Too long a window smooths the curve but reacts slowly to new incidents.

Consider the scrape interval, load variability, and use case. With a 15-second scrape interval, a 5-minute window contains many samples to estimate trends. If rapid detection is needed, you can pick a shorter window while accepting more noise and ensuring sufficient samples.

## 4. Aggregating Counters Across Multiple Instances

A service may run multiple replicas. Each instance has its own counter series, for example:

```text
http_requests_total{instance="app-1"}  1200
http_requests_total{instance="app-2"}   900
http_requests_total{instance="app-3"}  1500
```

To measure the service's total request rate, compute `rate()` on each series first in PromQL, then sum the rates:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

This order matters because each instance can reset independently. Summing raw counters first and taking differences afterward lets one instance's reset mask another instance's increase or produce bogus spikes.

You can preserve the `status` label to inspect rates by status code:

```promql
sum by (service, status) (
  rate(http_requests_total[5m])
)
```

To compute the 5xx error ratio over total requests:

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

The result is a ratio from 0 to 1; multiply by 100 to display as a percentage. Ensure both numerator and denominator share the same service scope, time range, and request definition.

## 5. Gauge: Values That Can Increase or Decrease

A **gauge** represents a current value that can go up, go down, or stay the same. Gauges fit point-in-time state rather than cumulative event totals.

Examples:

- Number of open connections.
- Number of tasks currently in a queue.
- Current memory usage.
- CPU temperature.
- Number of active workers.
- Free disk space.

Example of open connections:

| Timestamp | Gauge `active_connections` |
| --- | ---: |
| 10:00:00 | 120 |
| 10:00:15 | 145 |
| 10:00:30 | 98 |
| 10:00:45 | 110 |

A gauge can rise from 120 to 145 and then drop to 98. This is normal behavior for state values.

### Reading Gauges Properly

Gauges are commonly displayed directly to show current state. Time-based aggregations can also be used, such as:

```promql
avg_over_time(active_connections[5m])
max_over_time(queue_depth[15m])
min_over_time(free_disk_bytes[1h])
```

- `avg_over_time()` gives the average value of samples in the window.
- `max_over_time()` gives the highest value observed in the window.
- `min_over_time()` gives the lowest value observed in the window.

To examine a gauge's upward or downward trend, you can use a derivative function such as `deriv()` on suitable gauge series. However, do not apply `rate()` to a gauge just to get a “per second” figure; `rate()` is designed for counters and assumes values never decrease unless reset.

For instance, open connections dropping from 200 to 100 is a state decrease of 100 connections, not a counter reset. Applying `rate()` to this gauge can cause the system to misinterpret the drop as a reset and return results that do not reflect the gauge's meaning.

## 6. Histogram: Describing Distributions of Multiple Measurements

A **histogram** groups measured values into intervals (buckets) while also tracking the total count and sum of observations. Histograms are useful for understanding distributions of latency, response sizes, processing durations, or task sizes.

For example, a service measures request processing time in seconds. A histogram might define bucket thresholds:

```text
0.1 seconds
0.25 seconds
0.5 seconds
1 second
+Inf
```

In classic Prometheus histograms, each observation is added to every bucket whose upper bound is greater than or equal to the observed value. Thus, buckets are **cumulative**: the `le="0.5"` bucket counts observations less than or equal to 0.5 seconds, including those already counted in the 0.1 and 0.25 second buckets.

Prometheus typically exposes these series:

- `http_request_duration_seconds_bucket{le="..."}`: count of observations less than or equal to the bucket bound.
- `http_request_duration_seconds_count`: total number of observations.
- `http_request_duration_seconds_sum`: sum of all observed values.

The `le="+Inf"` bucket contains all observations and typically equals `_count`.

### Example Reading Buckets

Suppose a window has 100 requests with these histogram counts:

| Bucket Upper Bound | Cumulative Observations |
| ---: | ---: |
| `le="0.1"` s | 20 |
| `le="0.25"` s | 55 |
| `le="0.5"` s | 85 |
| `le="1"` s | 98 |
| `le="+Inf"` | 100 |

This can be interpreted as:

- 20 requests completed in at most 0.1 seconds.
- 55 requests completed in at most 0.25 seconds; this already includes the 20 requests in the previous bucket.
- 85 requests completed in at most 0.5 seconds.
- 98 requests completed in at most 1 second.
- 2 requests took longer than 1 second.

Do not sum cumulative buckets together to get a total, because a single observation is counted in multiple buckets. The total observation count is the value in `+Inf` or `_count`.

## 7. Reading Averages and Percentiles from Histograms

If a histogram records non-negative processing durations, the average duration can be estimated by dividing the total duration by the total request count:

\[
\text{average} = \frac{\text{sum of observations}}{\text{count of observations}}
\]

In PromQL, the average processing time over 5 minutes can be computed as:

```promql
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
```

The numerator has units of seconds per second; the denominator has units of requests per second. The ratio has units of seconds per request.

### Percentiles and p95

The **p-th percentile** is the threshold at or below which roughly p percent of observations fall. For example, p95 is the value exceeded by only about 5% of requests.

With classic Prometheus histograms, p95 can be estimated by:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`rate()` is evaluated on each bucket series first, and then buckets are summed by `service` and `le`. Keeping the `le` label is required so the quantile function knows the bucket boundaries.

Suppose 85% of observations are at most 0.5 seconds and 98% are at most 1 second. Then p95 lies between above 0.5 seconds and 1 second. Because histograms only store bucket counts, p95 is interpolated according to the algorithm's assumptions; it does not necessarily equal the exact duration of any real request.

Percentile accuracy depends on bucket selection. If you need clear visibility in the 0.5–1 second range, include suitable thresholds in that range. Buckets that are too sparse yield imprecise percentile estimates; too many buckets increase series count and storage cost.

Classic histograms and native histograms have different representations. The `_bucket`, `_count`, `_sum`, and `le` examples here describe classic histograms; when using native histograms or other platforms, follow their corresponding query syntax and semantics.

## 8. Choosing the Right Metric Type for the Question

| Question to Answer | Appropriate Metric Type | Example |
| --- | --- | --- |
| How many total requests were received? | Counter | `http_requests_total` |
| How many connections are currently open? | Gauge | `active_connections` |
| What is the current request rate? | Counter + `rate()` | `rate(http_requests_total[5m])` |
| What was the maximum queue depth? | Gauge + `max_over_time()` | `max_over_time(queue_depth[15m])` |
| What is the p95 processing duration? | Histogram + quantile | `histogram_quantile(...)` |
| Total bytes sent over 10 minutes? | Counter + `increase()` | `increase(bytes_sent_total[10m])` |

A common mistake is using a counter for current state or a gauge for cumulative events. For example, `active_connections_total` is a misleading name if the actual value increases when connections open and decreases when they close; that is a gauge and should be named something like `active_connections`.

Conversely, the count of requests processed since process startup is a counter, even when the application handles many concurrent requests. Processing rate is derived using `rate()` rather than turning the counter into a gauge.

## 9. Metric Units, Names, and Labels

Metrics need clear names and units. Examples:

- `process_resident_memory_bytes`: resident memory, in bytes.
- `http_request_duration_seconds`: processing duration, in seconds.
- `network_transmit_bytes_total`: total bytes transmitted.
- `queue_depth`: number of items currently in the queue.

In Prometheus, metric names usually express units via suffixes like `_seconds`, `_bytes`, and `_total`. Avoid mixing multiple units in one metric or using vague names like `duration` without specifying the unit.

Labels slice data along useful dimensions such as `service`, `method`, `status`, or `region`. However, each label combination creates a separate time series. If a label has too many distinct values, **cardinality** rises sharply, increasing RAM, CPU, storage, and query costs.

Avoid using nearly unbounded values as labels, such as:

- `user_id` or `session_id`.
- `request_id` or trace ID.
- Full URLs with resource IDs or arbitrary query strings.
- Free-form error messages or user-supplied filenames.

Instead, use labels with bounded value sets such as `route="/orders/{id}"`, `status="2xx"`, or `method="GET"`, depending on analysis needs. Per-request identifiers fit logs or traces better than high-cardinality metric labels.

## 10. Choosing Histogram Buckets

Buckets should reflect thresholds meaningful to users and service objectives. If the target is 95% of requests completing within 300 ms, thresholds around 0.3 seconds need enough granularity to detect shifts.

Example bucket set for response time:

```text
0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2.5, 5, +Inf (seconds)
```

Do not copy this bucket set mechanically for every service. Internal APIs, background jobs, and database queries have different timing distributions. Choose buckets based on real data and operational thresholds you need to observe.

Buckets should cover both normal ranges and abnormally slow ranges. If most requests fall below the smallest bucket or above the largest finite bucket, the histogram provides little information where observation is needed.

## 11. Reading Charts and Alerts Carefully

A raw counter chart normally only rises over time, making it poorly suited for seeing instantaneous load. A `rate()` chart shows event velocity, while `increase()` shows total growth over a window.

Gauges show current state, but an average can mask short peaks. For example, a queue averaging 20 items over 5 minutes might still have spiked to 500. For exhaustible resources, also examine max, percentiles, or duration above a threshold.

Histograms reveal distributions, yet p95 can hide the slowest 5% of requests. In service operations, combine p50, p95, p99, throughput, and error rate. A service with stable p95 under surging request volume can still saturate downstream components.

When designing alerts:

- Use `rate()` on counters to alert on error rate or traffic.
- Use gauges to alert on states like low free memory or queue depth exceeding thresholds.
- Use histograms to alert on latency percentiles or the ratio of observations exceeding a bucket threshold.
- Pick a window long enough to reduce noise yet short enough to detect incidents within an acceptable timeframe.
- Combine a sustained condition duration (`for` duration) to avoid paging on a single anomalous sample, when appropriate for operational goals.

Do not alert merely because a counter has a large value. A large counter may simply mean the service has been running a long time; what usually matters is the rate of increase, error ratio, or deviation from baseline.

## 12. Comprehensive Example: Observing an API

Suppose an API exposes three metrics:

```text
http_requests_total{service="orders", status="200"}
http_requests_total{service="orders", status="500"}
active_connections{service="orders"}
http_request_duration_seconds_bucket{service="orders", le="..."}
```

We can answer operational questions as follows:

**How many requests per second is the API receiving?**

```promql
sum by (service) (rate(http_requests_total[5m]))
```

**What is the 5xx response ratio?**

```promql
sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
/
sum by (service) (rate(http_requests_total[5m]))
```

**How many connections are currently open?**

```promql
active_connections
```

**What is the 5-minute p95 processing time?**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

The three metric types complement one another: counters show throughput and errors, gauges show active load, and histograms show processing-time distributions. Combining them helps distinguish rising traffic from connection pileups or subsets of requests slowing down.

## Key Takeaways

- A counter is a cumulative total that increases over time and may reset on process restart; use `rate()` or `increase()` to read growth over a window.
- A gauge represents state that can rise or fall; usually read it directly or apply time aggregations like average, min, and max.
- A histogram groups measurements into buckets while tracking count and sum; classic Prometheus buckets are cumulative.
- Evaluate `rate()` on each counter series before aggregating to handle independent resets across instances.
- Percentiles from histograms are estimates dependent on bucket boundaries; place buckets around key operational thresholds.
- Metric names, units, and labels must be clear; avoid high-cardinality labels like user ID, request ID, or arbitrary URLs.
- Choose the metric type based on the question you need to answer and read charts in the context of load, errors, time, and system state.
