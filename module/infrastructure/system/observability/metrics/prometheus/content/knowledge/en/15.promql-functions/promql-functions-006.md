# over_time functions to aggregate individual series over time

## Lesson Objectives

PromQL provides the `_over_time` family of functions to summarize **samples within a time window for each individual series**. This lets us answer questions such as: what was a host's average CPU over 30 minutes; what was the peak queue depth in 1 hour; did a target return any data in 10 minutes; how many observations were recorded; or what is the p95 of recorded gauge sample values.

In the `OBSERVABILITY_METRICS_PROMETHEUS` module, data arrives through scraping, discovery, and relabeling before entering TSDB; PromQL, recording/alerting rules, and Grafana read that data. This lesson belongs to the **PromQL Functions** chapter and focuses on using `_over_time` functions with the right data types and semantics, rather than merely memorizing function names.

After this lesson, you will be able to:

1. Distinguish **aggregating over time within one series** from aggregating **across multiple series** using `sum by` and `avg by`.
2. Choose properly among `avg_over_time`, `min_over_time`, `max_over_time`, `sum_over_time`, `count_over_time`, `quantile_over_time`, `stddev_over_time`, and `stdvar_over_time`.
3. Understand `first_over_time`, `last_over_time`, `present_over_time`, and `absent_over_time` when data is present or missing.
4. Manually calculate results on a sample table, including p95, variance, and standard deviation.
5. Spot mistakes such as using `sum_over_time` on counters, confusing gauge sample percentiles with histogram quantiles, or using windows with too few points.
6. Understand the effects of timestamps, staleness, uneven scrape intervals, and **native histogram samples**.
7. Write PromQL for dashboards, recording/alerting rules, and verify results via the HTTP API.

**Core principle:** `_over_time` functions operate strictly on **the samples that actually fall within each series' window**. They do not recover lost points, do not replace absent series with 0, do not infer whether data is a counter or gauge, and do not aggregate across replicas automatically.

## 1. Data model: range vector → instant vector

One metric can have multiple series due to differing labels:

~~~text
queue_depth{job="worker",instance="a",queue="payment"}
queue_depth{job="worker",instance="b",queue="payment"}
queue_depth{job="worker",instance="a",queue="refund"}
~~~

At evaluation timestamp `T`, the expression:

~~~promql
queue_depth{job="worker"}[15m]
~~~

selects a **range vector**: each series has a sequence of samples over 15 minutes. The function:

~~~promql
avg_over_time(queue_depth{job="worker"}[15m])
~~~

returns an **instant vector**, typically yielding one result for **each input series with matching samples**. It has **not** yet averaged across instances.

~~~mermaid
flowchart LR
    S["TSDB: series A, B, C"] --> R["metric[15m]"]
    R --> A["A: samples in window"]
    R --> B["B: samples in window"]
    R --> C["C: samples in window"]
    A --> OA["avg_over_time(A): one value"]
    B --> OB["avg_over_time(B): one value"]
    C --> OC["avg_over_time(C): one value"]
    OA --> V["Instant vector per series"]
    OB --> V
    OC --> V
    V --> AG["avg by (job, queue): optionally merge instances"]
~~~

### 1.1. Syntax pattern

~~~promql
avg_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

Reading from the inside out:

1. `node_memory_MemAvailable_bytes{job="node"}` selects gauge series with the matching job label.
2. `[30m]` fetches samples per series over the 30-minute window preceding the evaluation time.
3. `avg_over_time(...)` computes the average of **samples within each series**.
4. The output is an instant vector in **bytes**, not bytes/s.

Do not confuse these two expressions:

~~~promql
# Time-average per series first, then average across instances.
avg by (job) (
  avg_over_time(node_memory_MemAvailable_bytes[30m])
)
~~~

~~~promql
# First average across instances at each subquery step,
# then average the aggregated results over time.
avg_over_time(
  (
    avg by (job) (node_memory_MemAvailable_bytes)
  )[30m:1m]
)
~~~

These two queries are **not necessarily equivalent** when sample counts or active instance counts vary over time. The first weights every series equally after averaging each individually; the second averages each snapshot of active instances and then averages across snapshots.

### 1.2. Time aggregation differs from cross-series aggregation

| Goal | Typical PromQL | Aggregation direction |
|---|---|---|
| 30-minute average memory of **each node** | `avg_over_time(node_memory_MemAvailable_bytes[30m])` | Along the time axis, per series |
| Total available memory across nodes at T | `sum(node_memory_MemAvailable_bytes)` | Across series at a single T |
| 1-hour maximum queue depth per queue | `max_over_time(queue_depth[1h])` | Along the time axis |
| Total queue depth across replicas at T | `sum by(queue)(queue_depth)` | Across series by `queue` |
| Peak of the total queue over 1 hour | `max_over_time((sum by(queue)(queue_depth))[1h:1m])` | Across replicas at each step, then over time |

`sum_over_time` does **not** replace `sum by(...)`. Before choosing a function, decide whether you are aggregating **points across time** or **entities at a point in time**.

## 2. Windows, timestamps, and real samples

In Prometheus 3.x, the range selector `metric[5m]` at timestamp `T` selects samples with timestamps in:

\[
(T-5\text{ minutes},\ T]
\]

That is **open on the left, closed on the right**. A sample at exact `T−5m` is excluded; a sample at exact `T` is included. Sample count depends on the scrape interval and which scrapes actually succeeded, not solely on window length.

For example, at `T=12:05:00 UTC`, a gauge has samples:

| UTC Timestamp | `queue_depth{queue="payment"}` |
|---|---:|
| 12:00:00 | 1 |
| 12:01:00 | 2 |
| 12:02:00 | 4 |
| 12:03:00 | 8 |
| 12:04:00 | 10 |
| 12:05:00 | 16 |

With `queue_depth[5m]`:

- Left boundary is 12:00:00; **sample 1 at 12:00 is excluded**.
- Values in the window are **2, 4, 8, 10, 16**.
- Sample count is **5**, not 6.

~~~text
12:00     12:01     12:02     12:03     12:04     12:05
  1         2         4         8        10        16
  x---------|---------|---------|---------|---------|
  not       \_________________ 5m _________________/
  selected           selected samples
~~~

To reproduce results, use the **exact same timestamp T** rather than clicking "now" at different seconds. In Prometheus 2.x, left-boundary behavior differed in certain cases; when upgrading to 3.x, review expressions whose range aligns tightly with the scrape interval.

### 2.1. Instant query and query_range

- **Instant query:** runs `avg_over_time(queue_depth[5m])` at **a single timestamp T**, returning one value per series.
- **HTTP query_range/Grafana:** evaluates **the same expression** at multiple timestamps `T0, T1, ...` spaced by `step`, producing a rolling-average curve.

For example, a range query with `step=1m` does not mean `[5m]` runs only once over the entire Grafana span. Every plotted point gets its own 5-minute window.

### 2.2. No sample does not mean value 0

If a selector finds zero samples in the window, normal functions do not invent a 0 element for that series. This distinction is critical:

- An absent `avg_over_time(metric[5m])` differs from an average equal to 0.
- An absent `count_over_time(metric[5m])` does **not** produce a series with count 0.
- `present_over_time(metric[5m])` returns 1 for series with data, yet **does not return 0** for vanished series.

To alert on missing data, use `absent_over_time()` or compare against an expected target inventory, depending on scope.

## 3. Catalog of essential over_time functions

The following functions accept a **range vector**, compute independently per series, and return an **instant vector**:

| Function | Question it answers | Supported data types |
|---|---|---|
| `avg_over_time(v[5m])` | Arithmetic mean of observed values | Float gauges; also homogeneous native histograms |
| `min_over_time(v[5m])` | Minimum observed value | Float samples |
| `max_over_time(v[5m])` | Maximum observed value | Float samples |
| `sum_over_time(v[5m])` | Arithmetic sum of samples in window | Float samples; homogeneous native histograms |
| `count_over_time(v[5m])` | Number of samples present in window | Float and histogram |
| `quantile_over_time(0.95, v[5m])` | 95th percentile of sample values | Float samples |
| `stddev_over_time(v[5m])` | Population standard deviation of samples | Float samples |
| `stdvar_over_time(v[5m])` | Population variance of samples | Float samples |
| `first_over_time(v[5m])` | Value of **first** sample in window | Float and histogram |
| `last_over_time(v[5m])` | Value of **last** sample in window | Float and histogram |
| `present_over_time(v[5m])` | 1 if series has at least one sample in window | Float and histogram |

Additionally, `absent_over_time(v range-vector)` checks whether **zero series in scope match**. It is not in the per-present-series aggregation group, yet should always be learned alongside `present_over_time` for missing-data handling.

### 3.1. Signature and result types

~~~promql
quantile_over_time(0.95, node_load1{job="node"}[1h])
~~~

This is valid: `0.95` is the **scalar φ** (quantile), selector `[1h]` is a range vector, and the function returns an instant vector for the input series.

Do not write:

~~~promql
# Type error: avg_over_time requires a range vector.
avg_over_time(node_load1)
~~~

Or:

~~~promql
# Type error: sum by (...) does not directly accept a range vector.
sum by (job) (node_load1[1h])
~~~

Valid combination:

~~~promql
sum by (job) (
  avg_over_time(node_load1[1h])
)
~~~

However, the final result is the **sum of per-series averages**, not inherently the average load across all hosts.

## 4. Hand-calculation table to master every function

Using the values `2, 4, 8, 10, 16` of `queue_depth{queue="payment"}` in `(12:00, 12:05]`:

| Function at T=12:05 | Result | Calculation |
|---|---:|---|
| `avg_over_time(queue_depth[5m])` | **8** | (2+4+8+10+16)/5 |
| `min_over_time(queue_depth[5m])` | **2** | Minimum among the 5 points |
| `max_over_time(queue_depth[5m])` | **16** | Maximum among the 5 points |
| `sum_over_time(queue_depth[5m])` | **40** | 2+4+8+10+16 |
| `count_over_time(queue_depth[5m])` | **5** | 5 samples present |
| `quantile_over_time(0.5, queue_depth[5m])` | **8** | Median |
| `quantile_over_time(0.95, queue_depth[5m])` | **14.8** | Interpolated between 10 and 16 |
| `stdvar_over_time(queue_depth[5m])` | **24** | Sum of squared deviations / 5 |
| `stddev_over_time(queue_depth[5m])` | **≈4.899** | Square root of 24 |
| `first_over_time(queue_depth[5m])` | **2** | Value at 12:01 |
| `last_over_time(queue_depth[5m])` | **16** | Value at 12:05 |
| `present_over_time(queue_depth[5m])` | **1** | At least one sample present |

For variance, the mean is 8; squared deviations:

\[
(2-8)^2 + (4-8)^2 + (8-8)^2 + (10-8)^2 + (16-8)^2
= 36+16+0+4+64=120
\]

\[
\operatorname{stdvar}=120/5=24,\qquad
\operatorname{stddev}=\sqrt{24}\approx4.899
\]

PromQL uses **population variance** (dividing by `N`), not statistical sample variance dividing by `N−1`.

### 4.1. Why is p95 equal to 14.8?

Sort the values ascending: `2, 4, 8, 10, 16`. With linear percentile interpolation over five points, φ=0.95 sits 80% of the way between the fourth value (10) and fifth value (16):

\[
10+0.8(16-10)=14.8
\]

This is the **p95 of five sampled gauge values**. It is **not** request p95 latency if `queue_depth` is simply a queue gauge. Even if the first and last samples differ widely in spacing, `quantile_over_time` gives **each observed point equal weight** rather than weighting by duration held.

### 4.2. The sum of a gauge is not total work done

`sum_over_time(queue_depth[5m])=40` is the arithmetic sum of five measurements. There is no basis to call 40 **40 processed jobs**, nor is it queue average (8), nor time-integrated "queue-seconds". If you need completed job counts, instrument a **counter** such as `jobs_processed_total` and use `increase()`.

## 5. avg_over_time, min_over_time, and max_over_time

### 5.1. avg_over_time: unweighted mean of samples, not time-weighted

~~~promql
avg_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

Each `node_memory_MemAvailable_bytes` series returns the average of **samples within 30 minutes**. The unit stays bytes. For memory, averaging dampens brief fluctuations; for queue depth, it shows average queue level **across observations**.

**Sample-spacing pitfall:** A sequence of `0` at 10:00, `100` at 10:09, and `100` at 10:10 yields `avg_over_time≈66.67` if all three samples are selected. The function does not assign a nine-minute weight to the first sample and one-minute weight to the last. When scrapes drop repeatedly, the "sample mean" may misrepresent the **continuous time-weighted mean**.

When you need the current value:

~~~promql
node_memory_MemAvailable_bytes{job="node"}
~~~

When you need the peak in the window:

~~~promql
max_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

When you need the trough:

~~~promql
min_over_time(node_memory_MemAvailable_bytes{job="node"}[30m])
~~~

### 5.2. min/max are observed extrema, not guaranteed true extrema between scrapes

~~~promql
max_over_time(queue_depth{job="worker"}[1h])
~~~

Takes the **highest queue depth among samples in the window**, not the continuous mathematical maximum of the queue. If the queue spikes to 5,000 for 2 seconds between 30-second scrapes and drops back, Prometheus may **have no sample** at the peak and cannot catch it with `max_over_time`.

The same holds for:

~~~promql
min_over_time(node_filesystem_avail_bytes[15m])
~~~

It reflects the lowest **observed** free space, not proof the filesystem never hit 0 between samples.

### 5.3. min/max before aggregation vs aggregation before min/max

Suppose at each timestamp two queues A and B have depths:

| Timestamp | Queue A | Queue B | Sum A+B |
|---|---:|---:|---:|
| 10:01 | 10 | 0 | 10 |
| 10:02 | 0 | 10 | 10 |

If you compute:

~~~promql
sum(
  max_over_time(queue_depth[2m])
)
~~~

At timestamp T with both samples in the window, the result is `max(A)=10 + max(B)=10 = 20`.

Yet the "maximum of the **sum** of queues at any single time" is 10, computed via a subquery:

~~~promql
max_over_time(
  (sum(queue_depth))[2m:1m]
)
~~~

The two queries answer **different questions**. The first adds peaks that may have happened at **different timestamps**; the second finds the peak of the sum at subquery steps. For shared capacity, you typically want **concurrent** load, not the sum of asynchronous per-source peaks.

## 6. sum_over_time and count_over_time: what are you counting or summing?

### 6.1. sum_over_time: arithmetic sum of sample values

~~~promql
sum_over_time(node_network_receive_bytes_total[1h])
~~~

Syntactically valid for float samples, yet semantically **useless**: `node_network_receive_bytes_total` is a cumulative counter; summing cumulative snapshots repeatedly does not yield bytes received in an hour.

For **bytes increased over one hour**:

~~~promql
increase(node_network_receive_bytes_total[1h])
~~~

For **bytes/second**:

~~~promql
rate(node_network_receive_bytes_total[5m])
~~~

For gauges, `sum_over_time(queue_depth[5m])` is an arithmetic sum of observations, not automatically total jobs, total duration, or time-integrated "queue-seconds". To sum load across **multiple queues at the same timestamp**, use `sum by(...)` instead.

### 6.2. count_over_time: number of samples recorded in the window

~~~promql
count_over_time(up{job="payment-api"}[10m])
~~~

With a target scraped **every 30 seconds**, 10 minutes normally yields roughly **20 samples** when data is complete and aligned. Actual counts vary with scrape schedule, newly added targets, stale markers, or scrape failures. `count_over_time` counts `up=0` samples too if Prometheus recorded them; it checks **telemetry presence**, not successful scrapes.

For the ratio of **scrapes with `up=1`**:

~~~promql
avg_over_time(up{job="payment-api"}[10m])
~~~

Since `up` takes 0/1, this yields the fraction of **observed `up` samples** equal to 1. It does not count periods when **Prometheus was down or the target vanished from discovery** as failures; add separate absence checks or external monitoring.

### 6.3. count_over_time is not event count

~~~promql
count_over_time(http_requests_total[5m])
~~~

This is merely the **number of scraped counter points** in the window, not the number of requests. Request growth must come from `increase(http_requests_total[5m])` or rate from `rate(...)`.

If a job scraping every 15 seconds has only 12 samples in 5 minutes instead of ~20, inspect `up`, target history, sample timestamps, and scrape config. Never fill missing points with 0 because that skews averages and quantiles.

## 7. quantile_over_time: quantile of samples within one series

Syntax:

~~~promql
quantile_over_time(0.95, node_load1{job="node"}[1h])
~~~

Returns the 95th percentile of **observed `node_load1` samples over 1 hour** per node. It does not aggregate across nodes, does not handle histogram buckets like `histogram_quantile`, and does not compute "p95 latency of all requests".

### 7.1. The φ parameter

- `quantile_over_time(0, m[1h])` corresponds to the minimum among normal finite samples.
- `quantile_over_time(0.5, m[1h])` corresponds to the median.
- `quantile_over_time(0.95, m[1h])` corresponds to the 95th percentile.
- `quantile_over_time(1, m[1h])` corresponds to the maximum among normal finite samples.

The parameter φ is a **scalar between 0 and 1**. Do not write `quantile_over_time(95, m[1h])` for p95.

### 7.2. Gauge quantile over time differs from quantile across requests

Suppose an application only exposes:

~~~text
request_duration_last_seconds{instance="a"} 0.1
request_duration_last_seconds{instance="a"} 0.8
request_duration_last_seconds{instance="a"} 0.2
~~~

`quantile_over_time(0.95, request_duration_last_seconds[5m])` computes the percentile of **three scraped "last request duration" values**. If 10,000 requests occurred between scrapes, those three samples **do not represent all 10,000 observations** and must not be called p95 latency.

For p95 of request latency distributions, instrument a **histogram**:

~~~promql
# Classic histogram: preserve le when summing buckets.
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
# Native histogram: structured histogram samples.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

These query observation distributions; never replace them with `quantile_over_time(0.95, http_request_duration_seconds_bucket[5m])`, which takes a time quantile of **cumulative bucket counter values**, not p95 latency.

### 7.3. Quantiles across nodes and sample size

~~~promql
topk(5, quantile_over_time(0.95, node_load1[1h]))
~~~

Ranks the five nodes with highest load quantiles. Averaging per-node p95s or taking the max node p95 **does not automatically equal** the p95 across all pooled observations. When an overall percentile is required, know what the metric measures and how observations aggregate.

## 8. stddev_over_time and stdvar_over_time: variability

Two series can share an average of 5 while one stays steadily at 5 and the other alternates 0/10; their standard deviations differ.

~~~promql
stddev_over_time(queue_depth{job="worker"}[1h])
~~~

Returns **population standard deviation** per series, in the **same unit as the input gauge**. Meanwhile:

~~~promql
stdvar_over_time(queue_depth{job="worker"}[1h])
~~~

returns **population variance**, whose unit is **the square** of the gauge's unit. If the input is bytes, stddev is bytes while stdvar is bytes².

### 8.1. Quantitative example

The dataset `2,4,8,10,16` has:

- Mean = 8
- Population variance = 24
- Standard deviation ≈4.899

The dataset `8,8,8,8,8` also has mean 8, yet variance and standard deviation are 0. This distinguishes **average level** from **volatility** of a queue, memory, or another gauge.

### 8.2. Do not treat standard deviation as a sole quality metric

- Outliers can inflate stddev sharply.
- Sparse samples or missed scrapes make statistics unrepresentative.
- Standard deviation alone does not tell whether values breach an SLO.
- On counters, stddev of **cumulative values** mostly reflects upward growth rather than rate volatility.

When you need volatility of a **counter's rate** over one hour:

~~~promql
stddev_over_time(
  (
    rate(http_requests_total{job="payment-api"}[5m])
  )[1h:1m]
)
~~~

The subquery evaluates `rate()` at one-minute steps and `stddev_over_time` summarizes those **rate values**. The unit is requests/second, not cumulative requests.


## 9. first_over_time and last_over_time: window start and end

~~~promql
first_over_time(queue_depth{job="worker"}[10m])
last_over_time(queue_depth{job="worker"}[10m])
~~~

`first_over_time` fetches the oldest sample **inside the window**; `last_over_time` fetches the newest sample inside the window, per series. Prometheus 3.x selects `(T−10m,T]`, excluding any sample right on the left boundary.

~~~text
T = 12:10:00, range (12:00,12:10]
12:00 queue_depth=100  # outside range
12:01 queue_depth=90   # first
12:08 queue_depth=40
12:10 queue_depth=10   # last
~~~

These two functions return **90** and **10** respectively. `last_over_time` does not guarantee data is still **fresh**: after a series is marked stale, an instant selector becomes empty, yet a range selector still reads the real sample before the marker while it remains inside the window. Hence a `last_over_time` value **does not prove the source is actively reporting at T**.

### 9.1. first_over_time differs from offset

~~~promql
first_over_time(node_load1[1h])
node_load1 offset 1h
~~~

The first expression picks the first sample **inside** `(T−1h,T]`. The second shifts an instant selector back to `T−1h` and can pick a sample **at or before that timestamp** via lookback delta. They are not equivalent.

### 9.2. Start-to-end difference differs from delta/deriv

~~~promql
last_over_time(temperature_celsius[1h])
-
first_over_time(temperature_celsius[1h])
~~~

is the difference between **two observed gauge values**, which might not span a full hour. `delta(temperature_celsius[1h])` also extrapolates to boundaries; `deriv(temperature_celsius[1h])` uses linear regression for a gauge/second trend. Pick according to measurement meaning rather than substituting arbitrarily.

## 10. present_over_time and absent_over_time: checking data presence

### 10.1. present_over_time

~~~promql
present_over_time(up{job="payment-api"}[10m])
~~~

Returns **1 for each series having at least one sample** in the range, whether `up` is 0 or 1. With `up=[1,0,0]`, it still returns 1 because **data is present**, not implying scrapes always succeeded. Series with zero samples in range **do not emit a 0 element**.

### 10.2. absent_over_time

~~~promql
absent_over_time(up{job="payment-api"}[10m])
~~~

Returns **a single element with value 1** when the entire input range vector **contains zero samples**. If even one instance has a sample, the output is an empty vector.

| Scenario | `present_over_time(up{job="api"}[10m])` | `absent_over_time(up{job="api"}[10m])` |
|---|---|---|
| Two targets with `up=1` | Two elements equal to 1 | Empty |
| Two targets with `up=0` | Two elements equal to 1 | Empty |
| Target A has samples, B missing | One element for A | Empty |
| Entire job has no samples | Empty | One element equal to 1 |

`absent_over_time` can infer the `job` label from the selector, yet **cannot fire separately for one lost instance** while other instances remain. Use an inventory or explicit selector to monitor expected targets individually.

### 10.3. Alerting on complete telemetry loss

~~~yaml
groups:
  - name: telemetry-presence
    interval: 30s
    rules:
      - alert: PaymentMetricsAbsent
        expr: absent_over_time(up{job="payment-api"}[10m])
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "No up samples for payment-api in 10 minutes"
~~~

This rule will not catch a single missing target while sibling targets remain. If Prometheus itself goes down, it cannot evaluate its own rules; use external monitoring or HA. Check `up{job="payment-api"} == 0` separately to catch failed scrapes on discovered targets.

### 10.4. Success ratio differs from completeness

~~~promql
avg_over_time(up{job="payment-api"}[10m])
count_over_time(up{job="payment-api"}[10m])
~~~

The first expression gives the fraction of **observed `up` samples** equal to 1; the second gives how many samples actually arrived. If samples are sparse while the surviving ones succeeded, a 100% ratio does not prove the telemetry pipeline is complete.


## 11. Native histograms: not every over_time function treats them like floats

Prometheus 3.x has **float samples** (numeric values) and **native histogram samples** (count, sum, and buckets in one structure). Classic histogram `_bucket`, `_sum`, and `_count` series are **float** series, not native histogram samples.

When a metric migrates from float to native histogram, `_over_time` functions can behave differently even though samples exist in TSDB.

### 11.1. Behavior matrix in Prometheus 3.16

| Function | Native histogram samples | When range mixes float and histogram |
|---|---|---|
| `count_over_time` | Each histogram counts as **one sample** | Counts samples of both types |
| `first_over_time`, `last_over_time` | Returns first/last sample, preserving sample type | Picks sample by timestamp position |
| `present_over_time` | Histogram still counts as present data | Returns 1 when any sample exists |
| `avg_over_time`, `sum_over_time` | Aggregates histogram samples via corresponding histogram math | **Drops the entire series from output**; warn-level annotation |
| `min_over_time`, `max_over_time` | Does not evaluate histograms as floats | Processes float samples only, info-level annotation if mixed |
| `quantile_over_time` | Does not accept histograms as float inputs | Uses floats only, info-level if mixed |
| `stddev_over_time`, `stdvar_over_time` | Does not evaluate histograms as floats | Uses floats only, info-level if mixed |

If a range contains only histogram samples, **float-only** functions return no element for that series. If float and histogram samples are mixed, float-only functions evaluate the remaining float samples and may emit an **info annotation**, whereas `avg_over_time`/`sum_over_time` drop the entire mixed element with a **warn annotation**.

### 11.2. count_over_time is not the request count inside a histogram

~~~promql
count_over_time(http_request_duration_seconds[5m])
~~~

If a target scrapes a native histogram every 30 seconds, the result is about 10 samples/5 minutes, even if each histogram contains thousands of requests. `count_over_time` counts **scrape samples**, not observations.

For a counter histogram, the observation rate is:

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

The unit is **observations/second**. To estimate request growth over 5 minutes, take the histogram count of `increase()` on a suitable counter histogram, keeping in mind extrapolation can produce non-integer results.

### 11.3. Averaging histogram samples differs from averaging observations

~~~promql
avg_over_time(http_request_duration_seconds[5m])
~~~

If the metric is a native histogram, this may return the **average histogram across scrapes**, which does not become **average request duration over 5 minutes**. Cumulative counter histogram snapshots should not be averaged to invent a latency metric.

For a **counter histogram** measuring request duration, use:

~~~promql
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

Or divide sum and count explicitly:

~~~promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

Distinguish `histogram_avg` from `avg_over_time`: one computes the mean of **observations inside a rate-adjusted histogram**, while the other aggregates **histogram samples across timestamps**.

### 11.4. Classic histograms use histogram_quantile, not quantile_over_time on buckets

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

In classic histograms, preserve `le` for bucket boundaries. For native histograms:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

`quantile_over_time(0.95, http_request_duration_seconds_bucket[5m])` merely computes the time quantile of **cumulative bucket counter values**, not p95 latency. This is a very common semantic error when newcomers see "quantile" in both function names.

## 12. Experimental over_time functions and extremum timestamps

Per Prometheus 3.16 documentation, several functions require enabling:

~~~text
--enable-feature=promql-experimental-functions
~~~

Do not assume every Prometheus deployment enables them. Check query backend versions and feature flags before placing them in dashboards or alerts.

### 12.1. mad_over_time

~~~promql
mad_over_time(queue_depth[30m])
~~~

`mad_over_time` computes **Median Absolute Deviation (MAD)**:

\[
\operatorname{MAD}(x)=
\operatorname{median}(|x_i-\operatorname{median}(x)|)
\]

For `2,4,8,10,16`, the median is 8 and absolute deviations are `6,4,0,2,8`; sorted as `0,2,4,6,8`, giving **MAD=4**. MAD is generally less sensitive to extreme outliers than standard deviation, yet still affected by sample count and collection behavior.

### 12.2. ts_of_* returns timestamps instead of values

When the feature flag is enabled:

~~~promql
ts_of_min_over_time(queue_depth[1h])
ts_of_max_over_time(queue_depth[1h])
ts_of_first_over_time(queue_depth[1h])
ts_of_last_over_time(queue_depth[1h])
~~~

- `ts_of_min_over_time` returns the **Unix seconds timestamp of the last float sample** reaching the minimum value in range.
- `ts_of_max_over_time` returns the timestamp of the **last float sample** reaching the maximum value.
- `ts_of_first_over_time` returns the timestamp of the first sample.
- `ts_of_last_over_time` returns the timestamp of the last sample.

When the same extremum value occurs at multiple timestamps, `ts_of_min/max` selects the **last occurrence of that value**. Output unit is **seconds since Unix epoch**, not the metric's unit.

If you want the **value**, use `min_over_time`, `max_over_time`, `first_over_time`, or `last_over_time`. If you want the timestamp of the sample selected by an **instant selector** at T, use the standard `timestamp(metric)` function; it does not return the timestamp of an extremum across a range.

### 12.3. When not to enable experimental functions

- The query backend lacks support or Prometheus versions are mixed.
- Critical alerts require easy rollback and stable behavior.
- Effects of missing samples, extremum ties, or histogram samples have not been verified.
- Standard functions already satisfy the requirement.

Treat experimental functions as controlled supplementary tools, not prerequisites for mastering `_over_time`.


## 13. Operational PromQL recipes: pick the function from the question

Do not start with a function name. Start from the **quantity being measured**, metric type, and evaluation window.

### 13.1. CPU, memory, filesystem, and queues

| Question | Sample query | Interpretation |
|---|---|---|
| Each node's 30-minute average available memory | `avg_over_time(node_memory_MemAvailable_bytes[30m])` | Mean bytes across samples |
| Lowest available memory over one hour | `min_over_time(node_memory_MemAvailable_bytes[1h])` | Lowest observed bytes |
| Peak queue depth over 10 minutes | `max_over_time(queue_depth{job="worker"}[10m])` | Observed peak per series |
| Most recent queue depth in 15 minutes | `last_over_time(queue_depth{job="worker"}[15m])` | May reflect stale/older data |
| Queue volatility over one hour | `stddev_over_time(queue_depth{job="worker"}[1h])` | Dispersion of gauge samples |
| p95 of node load readings over one hour | `quantile_over_time(0.95, node_load1[1h])` | Not request p95 latency |
| Number of target samples present in 10 minutes | `count_over_time(up{job="node"}[10m])` | Scrape sample completeness |
| Any CPU samples present in 10 minutes? | `present_over_time(node_cpu_seconds_total[10m])` | Presence, not CPU usage |

**Note:** `node_cpu_seconds_total` is a counter. Using `present_over_time` to check data presence makes sense, but do not use `avg_over_time(node_cpu_seconds_total[10m])` as CPU usage. To compute CPU utilization, turn the `mode="idle"` counter into a rate or use an appropriate formula.

Example estimating **CPU busy** from the Linux idle counter:

~~~promql
100 *
(
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

This computes **non-idle percentage** across selected CPUs assuming matching CPU sets/labels, without running `_over_time` directly on the counter. To view the **peak CPU busy over one hour**:

~~~promql
max_over_time(
  (
    100 *
    (
      1 - avg by (instance) (
        rate(node_cpu_seconds_total{mode="idle"}[5m])
      )
    )
  )[1h:1m]
)
~~~

This computes CPU busy at one-minute steps (using a 5-minute rate inside), then picks the **peak across those subquery steps**—not an unscraped instantaneous CPU burst.

### 13.2. Multiple instances: time-aggregate before or after?

Suppose two replicas share a queue. To get **each replica's peak queue and pick the highest replica**:

~~~promql
max by (job) (
  max_over_time(queue_depth{job="worker"}[1h])
)
~~~

To get the **peak of the concurrent total queue across replicas**:

~~~promql
max_over_time(
  (
    sum by (job) (queue_depth{job="worker"})
  )[1h:1m]
)
~~~

The two queries are not equivalent. The first finds the peak of **a single replica**, while the second finds the peak of the **sum at each subquery step**. The second also depends on 1-minute resolution, so sub-minute bursts can still be missed.

### 13.3. Choosing queries for rare events

Suppose queue depth is usually 0 but occasionally spikes to 500:

- `avg_over_time(queue_depth[1h])` can stay near 0 due to many normal samples, masking the spike.
- `max_over_time(queue_depth[1h])` captures the 500 peak **if scraped**.
- `quantile_over_time(0.95, queue_depth[1h])` reflects a quantile of **observations**, not guaranteed to catch brief spikes.
- `present_over_time(queue_depth[1h])` returns only 1 if samples exist, catching no spikes.
- `count_over_time(queue_depth[1h])` helps verify enough samples exist to trust the statistics above.

When alerting on **transient spikes**, pick sensitive windows and scrape intervals; never use a long average to assert overload never occurred.

## 14. Recording rules and alerting rules with over_time

### 14.1. Creating recording rules for repeated queries

~~~yaml
groups:
  - name: worker-queue-summaries
    interval: 30s
    rules:
      - record: instance:queue_depth:avg30m
        expr: avg_over_time(queue_depth{job="worker"}[30m])

      - record: instance:queue_depth:max1h
        expr: max_over_time(queue_depth{job="worker"}[1h])

      - record: job:queue_depth_sum:max1h
        expr: |
          max_over_time(
            (
              sum by (job) (queue_depth{job="worker"})
            )[1h:1m]
          )
~~~

Recording rules evaluate on the **rule group interval**, writing new series to TSDB. Multiple Grafana panels can then reuse the results instead of executing expensive subqueries on every load. In return, recording rules add storage cost and follow their own evaluation cadence. Names like `instance:...` and `job:...` are illustrative conventions, not built-in metrics.

### 14.2. High-queue alert: understanding rolling max

~~~yaml
groups:
  - name: worker-alerts
    interval: 30s
    rules:
      - alert: WorkerQueuePeakHigh
        expr: max_over_time(queue_depth{job="worker"}[5m]) > 500
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Queue {{ $labels.queue }} on {{ $labels.instance }} exceeded 500 within 5 minutes"
~~~

The alert condition is **"at least one sample exceeded 500 in the past 5 minutes"**, not that the queue is **currently** above 500. Because of the sliding window, a single spike keeps the expression true until that spike sample exits the window, even after the queue drops back to normal.

`for: 2m` adds a requirement that the condition stays true across rule evaluation cycles for two minutes. It does **not** mean the queue stayed above 500 continuously for 2 minutes; measuring sustained threshold breaches requires a different expression verified on real data.

### 14.3. Alerting on low scrape success rate when sufficient samples exist

~~~yaml
groups:
  - name: scrape-quality
    interval: 30s
    rules:
      - alert: PaymentScrapeSuccessRateLow
        expr: |
          (avg_over_time(up{job="payment-api"}[10m]) < 0.95)
          and on (job, instance)
          (count_over_time(up{job="payment-api"}[10m]) >= 10)
        for: 3m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Low scrape success rate for {{ $labels.instance }}"

      - alert: PaymentJobNoScrapeSamples
        expr: absent_over_time(up{job="payment-api"}[10m])
        for: 1m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "No up samples for entire payment-api job in 10 minutes"
~~~

The expression uses `and on(job, instance)` to ensure series have enough samples before interpreting the ratio. Thresholds like 95%, 10 samples, and `for` are illustrative: tune them for scrape interval, target stability, and operational targets.

**Coverage limitation:** If one instance vanishes completely, no series may remain to trigger `avg_over_time < 0.95`. `absent_over_time(up{job="payment-api"}[10m])` only catches **an entire job losing samples**, not one missing instance while sibling replicas survive. Use an expected inventory or external monitoring to cover that gap.

### 14.4. Validating and loading rules

~~~bash
promtool check config prometheus.yml
promtool check rules queue-alerts.rules.yml
~~~

These two commands are examples when creating corresponding lab files. They validate rule syntax and structure under the running `promtool` version; they do not prove alerts fire accurately on live data.

After reloading Prometheus config, check `/api/v1/rules`, `/api/v1/alerts`, or the **Rules/Alerts** page; compare queries at the exact evaluation timestamp and verify whether targets still emit data or sample counts dropped.


## 15. Debugging over_time expressions and checking data via API

### 15.1. Trace step by step instead of debugging the whole query at once

Suppose a dashboard shows empty for:

~~~promql
max_over_time(queue_depth{job="worker",queue="payment"}[10m])
~~~

Check in sequence:

1. **Does the metric exist?** Run `queue_depth{job="worker",queue="payment"}` at the current time.
2. **Does the time range hold samples?** Run `count_over_time(queue_depth{job="worker",queue="payment"}[10m])`.
3. **How many targets exist?** Inspect `instance`, `pod`, `queue` labels, discovery status, and `up`.
4. **Are samples NaN, +Inf, or -Inf?** Check raw values, especially if an exporter or expression emits special floats.
5. **Are sample types right?** If the metric switched to native histograms, certain over_time functions may drop elements and log warnings/infos.
6. **Is evaluation time T right?** Verify Grafana time range, step, UTC, and scrape timestamps.
7. **Results before and after aggregation?** Run `max_over_time(...)` per series before adding `max by(job)` or `sum by(...)`.

Distinguish an **empty vector due to missing samples** from a **valid measured 0**. A "No data" panel alone never proves the queue is 0.

### 15.2. HTTP API instant query

From a machine able to reach Prometheus on localhost:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=avg_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

The timestamp above is only an example and does not guarantee your server holds historical data at that time. When comparing two queries, pass the **exact same `time`** to eliminate sliding-window differences.

Check sample count at that timestamp T:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=count_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'time=2026-12-06T12:05:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

Check sample age of an instant selector:

~~~promql
time() - timestamp(up{job="prometheus"})
~~~

This gives the **sample age in TSDB**, which does not necessarily mean an upstream data source is fresh if the exporter caches values.

### 15.3. API query_range differs from a function's range vector

~~~bash
curl -G -fsS \
  --data-urlencode 'query=avg_over_time(up{job="prometheus"}[5m])' \
  --data-urlencode 'start=2026-12-06T12:00:00Z' \
  --data-urlencode 'end=2026-12-06T12:30:00Z' \
  --data-urlencode 'step=1m' \
  http://127.0.0.1:9090/api/v1/query_range
~~~

The API evaluates the **root expression at multiple T values**, each computing the average over its own 5-minute window. It returns `matrix` data because multiple timestamps exist. However, `avg_over_time(...)` **still returns an instant vector at each T**, not a root range vector.

Inspect `warnings`/`infos` fields if present, especially when querying mixed native histograms or facing type compatibility issues.

### 15.4. Comparing before and after changing scrape interval

When a job switches from 15 seconds to 60 seconds:

- Samples in `[5m]` normally drop from roughly 20 to roughly 5.
- `avg_over_time` remains the unweighted mean of **present samples**, never switching automatically to time-weighted averaging.
- `min_over_time`/`max_over_time` may miss shorter peaks.
- `quantile_over_time` runs on fewer samples, altering percentile variance.
- `count_over_time` is a vital signal for spotting changes in sample density.

When comparing dashboards before/after, document window length, sample count, thresholds, and resolution. Never draw conclusions simply because a graph looks smoother.

## 16. Common mistakes and fixes

| Error / symptom | Cause or misconception | Fix |
|---|---|---|
| `avg_over_time(metric)` fails | Function expects a **range vector** | Use `avg_over_time(metric[5m])` |
| `sum by(job)(metric[5m])` type error | Cross-series aggregators expect instant vectors | Use `sum by(job)(avg_over_time(metric[5m]))` if appropriate |
| `count_over_time(requests_total[5m])` called request count | Counts counter scrapes, not events | Use `increase(requests_total[5m])` |
| `sum_over_time(counter[5m])` huge | Summing cumulative counter snapshots | Use `increase` or `rate` |
| p95 latency computed with `quantile_over_time(bucket[5m])` | Buckets are classic histogram counters | Use `histogram_quantile` on bucket rates, keeping `le` |
| `present_over_time(metric[5m]) == 0` misses data loss | Absent series produce no 0 element | Use `absent_over_time` or expected inventory |
| `last_over_time` returns data though target is stale | Range still holds historical samples | Verify freshness and target health |
| `max_over_time` stays high after queue drops | Spike sample remains inside window | Shorten window or query current value as needed |
| `avg_over_time` shifts heavily when scrapes drop | Each sample has equal weight; not time-weighted | Check sample count, scrape health, observation bias |
| Confusing small/large `stdvar` | Confusing variance with stddev or squared units | Verify units; use `stddev` for input-matching units |
| `quantile_over_time(95,...)` wrong | φ must be within [0,1] | Use 0.95 |
| Native histogram vanishes from `avg_over_time` | Range mixes float and histogram samples | Check warnings/infos and metric type migration |
| `max_over_time(sum(...)[1h])` syntax error | Normal range selectors cannot follow aggregations | Use subquery `(sum(...))[1h:1m]` |
| Graph overly smoothed | Window too long or coarse resolution | Tune for SLO, inspect raw data and cost |
| Alert fails to fire when series disappears | Comparisons on empty vectors produce no alerts | Build separate absence alerting |
| Time/cross-series aggregations disagree | Order of operations or sample presence differs | State the exact question and inspect each branch |

## 17. Practice exercises with answers

### Exercise A — Manual statistics calculation

At T=12:05, `queue_depth` has samples at 12:00=1, 12:01=2, 12:02=4, 12:03=8, 12:04=10, 12:05=16. Compute `avg`, `sum`, `min`, `max`, `count`, `first`, and `last` over `[5m]`.

**Answer:** Sample 12:00 is excluded by the open left boundary. Values in range are `2,4,8,10,16`. Results: `avg=8`, `sum=40`, `min=2`, `max=16`, `count=5`, `first=2`, `last=16`.

### Exercise B — One missed scrape

Still at T=12:05, sample 12:03=8 is missed. `[5m]` contains `2,4,10,16`. What do `count_over_time`, `avg_over_time`, and `max_over_time` return?

**Answer:** `count=4`, `avg=(2+4+10+16)/4=8`, `max=16`. The mean happens to stay unchanged, yet **data completeness dropped**. That is why inspecting count alongside other stats matters.

### Exercise C — Does up=0 count as present?

A target reports `up=0` for an entire 10 minutes. What do `present_over_time(up[10m])` and `absent_over_time(up{job="api"}[10m])` return if this is the only target?

**Answer:** `present_over_time` returns **1** for the series because samples exist; `absent_over_time` returns an empty vector. `up=0` is scrape-failure data, not absent data.

### Exercise D — Counters and event counts

A counter is scraped three times with values 100, 120, 160. Does `sum_over_time(counter[5m])` mean "380 new events in 5 minutes"?

**Answer:** No. 380 is the sum of cumulative snapshots, double-counting across scrapes. For event growth in 5 minutes, use `increase(counter[5m])` (with extrapolation and reset handling); do not claim exactly 60 without knowing timestamps and window alignment.

### Exercise E — Which p95 is request p95?

You need the true p95 latency of all HTTP requests over 5 minutes. Should you use `quantile_over_time(0.95, last_request_duration_seconds[5m])` or `histogram_quantile(0.95, sum by(job,le)(rate(http_request_duration_seconds_bucket[5m])))`?

**Answer:** Given proper **classic histogram** instrumentation, use the `histogram_quantile` expression. `quantile_over_time` on a "last request duration" gauge takes the percentile of scraped gauge values only, not across all requests.

### Exercise F — Aggregating before vs after

Two queues A and B have values at two timestamps: (10,0) and (0,10). You need the peak of **the sum of both queues at the same timestamp**. Can you use `sum(max_over_time(queue_depth[2m]))`?

**Answer:** No: that query yields `10+10=20`, adding two peaks from different timestamps. Use `max_over_time((sum(queue_depth))[2m:1m])` to take the peak of the **sum at subquery timestamps**, yielding 10 here if those steps are evaluated and present.

### Exercise G — Variance and standard deviation

Given samples `2,4`, what are population variance and standard deviation?

**Answer:** Mean 3; variance `((2−3)²+(4−3)²)/2=1`, standard deviation `sqrt(1)=1`. For data in bytes, variance is in bytes² and stddev in bytes.

### Exercise H — Rolling-max alert

A queue exceeds 500 on a single sample then returns to 0. Can a rule with `max_over_time(queue_depth[5m]) > 500` and `for: 2m` fire?

**Answer:** Yes, because the >500 sample stays inside the 5-minute rolling window, keeping the condition true across rule evaluations. This **does not prove the queue stayed above 500 continuously for 2 minutes**.

### Exercise I — Which function returns extremum timestamps?

You need the timestamp when a gauge **last reached its maximum value** over 1 hour, not the value itself. Which function?

**Answer:** `ts_of_max_over_time(gauge[1h])` if `promql-experimental-functions` is enabled on a supported version. `max_over_time` returns the value; `timestamp(gauge)` returns the timestamp of the instant selector's chosen sample, not when the 1-hour peak occurred.

### Exercise J — Reading native histogram errors

After a metric migrates from float to native histogram, `avg_over_time(metric[1h])` returns empty on windows spanning both sample types, while `count_over_time(metric[1h])` still returns values. Why?

**Answer:** `avg_over_time` drops the series output when a range **mixes float and histogram samples**, emitting a warn annotation; `count_over_time` can still count both sample types. Inspect warnings/infos and migration timing rather than concluding TSDB dropped the data.

## 18. Checklist before using _over_time in production

- [ ] Know whether the metric is a **gauge, counter, classic histogram, or native histogram**.
- [ ] Know the function takes a **range vector** and returns an **instant vector per series**.
- [ ] Distinguish aggregating **over time** from aggregating **across series**.
- [ ] Pick ranges like `[5m]`, `[1h]` per goal; understand Prometheus 3.x `(T−d,T]` boundaries.
- [ ] Check `count_over_time` to know actual sample counts, especially under uneven scrapes.
- [ ] Never treat `avg_over_time` as time-weighted averaging.
- [ ] Never treat `min/max_over_time` as guaranteed extrema between scrapes.
- [ ] Never use `sum_over_time` on cumulative counters to count events; use `rate`/`increase` appropriately.
- [ ] Never call `quantile_over_time` on gauges/buckets the p95 across all requests.
- [ ] Know `stddev` and `stdvar` differ in units; variance is population variance.
- [ ] Never use `last_over_time` as a **freshness** indicator.
- [ ] Understand `present_over_time` returns 1 only when samples exist, never emitting 0 for missing series.
- [ ] `absent_over_time` checks the whole selector, not alerting automatically on individual missing replicas.
- [ ] If results disappear during native histogram transitions, inspect warnings/infos and sample types.
- [ ] Verify version, flags, and rollback plan before using experimental functions.
- [ ] Verify range/resolution sufficiency and cost for subquery expressions.
- [ ] Test rolling max/min/avg alerts against spikes, no-data, and stale markers.
- [ ] Test recording rules at exact T and evaluation frequency; avoid obscuring what is measured.

**Takeaway:** `_over_time` answers "what do the samples of **each individual series** over a window tell us?". To use it accurately, identify **metric type → sample timestamps → window → statistical function → output label set → unit and operational purpose**, before deciding whether to aggregate across instances, compute counter rates, or detect missing data.

## References

1. [Prometheus 3.16 — Query functions: _over_time functions, absent_over_time, and experimental functions](https://prometheus.io/docs/prometheus/3.16/querying/functions/)
2. [Prometheus 3.16 — Querying basics: range vectors, time, and staleness](https://prometheus.io/docs/prometheus/3.16/querying/basics/)
3. [Prometheus — Querying operators: aggregation and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
4. [Prometheus — HTTP API: instant query, query_range, warnings, and infos](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
6. [Prometheus — Histograms and summaries: quantiles from observations](https://prometheus.io/docs/practices/histograms/)
7. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
8. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
9. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/)
