# Computing Observation Counts and Average Latency Over a Window

A Spring Boot API is scraped regularly by Prometheus. The dashboard shows request counts, yet the operations team needs to answer two additional questions:

- **Roughly how many API calls completed in the last 5 minutes?**
- **What was the average processing time of all those calls in seconds, even when multiple pods handle different traffic volumes?**

This is the fundamental—and crucial—problem of **distribution queries**. Histograms, summaries, and Micrometer Timers typically store the **number of observations** (*count*) along with the **sum of observed values** (*sum*). For latency, each observation is one completed execution, and the observed value is how many seconds that execution took. From these two additive components, PromQL computes throughput and mean latency over a window without fetching every individual request.

Within the **Distribution Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, this lesson traces the path from metric sources → scrape → TSDB → PromQL → Grafana/recording/alerting rules. The focus is on **the right metric type, the right window, the right label set, and the right weighting**, while distinguishing classic histograms and summaries from native histograms to avoid queries that are syntactically valid yet measure the wrong quantity.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the meaning of <code>_count</code>, <code>_sum</code>, and <code>_bucket</code> on a classic histogram, and identify the corresponding components on a native histogram.
2. Distinguish **cumulative observations**, **observation increase over a window**, and **observations/second**.
3. Calculate mean latency using <code>rate(_sum[5m]) / rate(_count[5m])</code>, and aggregate across multiple instances with **proper traffic weighting**.
4. Apply <code>histogram_count()</code> and <code>histogram_sum()</code> for native histograms without mixing native and classic histogram queries.
5. Explain the impact of Counter resets, missed scrapes, lookback windows, zero traffic, and mismatched labels.
6. Distinguish mean latency from p95/p99, and explain why percentiles cannot be derived from <code>_sum</code> and <code>_count</code> alone.
7. Write PromQL expressions, recording/alerting rules, Grafana panels, and verify endpoints/APIs in a hands-on lab.
8. Control cardinality, avoiding expensive computations or false alerts caused by empty data and low traffic.

## 2. Three Quantities: Count, Sum, and Mean

Consider three completed requests:

| Request | Processing time |
|---|---:|
| A | 0.10 seconds |
| B | 0.15 seconds |
| C | 0.35 seconds |

Definitions:

~~~text
Observation count (count) = 3 calls
Total duration (sum)      = 0.10 + 0.15 + 0.35 = 0.60 seconds
Mean latency              = sum / count = 0.60 / 3 = 0.20 seconds
                          = 200 milliseconds / call
~~~

**Mean latency** answers the average duration per request across the observed set. It does **not** say that all requests finished in 200 ms: request C took 350 ms. To inspect the tail of the distribution, you need histogram buckets or appropriate percentile data.

Across multiple calls, total counts and total sums are additive:

~~~text
count of two disjoint sets = count_A + count_B
sum of two disjoint sets   = sum_A + sum_B

mean of combined sets      = (sum_A + sum_B) / (count_A + count_B)
~~~

This additivity lets Prometheus compute **service-wide mean latency across multiple replicas**, provided the metrics genuinely measure the same event type, time span, and units.

### Units Must Be Consistent

For a metric suffixed with <code>_duration_seconds</code>:

- <code>_count</code>: number of observations, **no time unit**.
- <code>_sum</code>: sum of durations, in **seconds**.
- <code>_sum / _count</code>: **seconds per observation**.
- When displaying milliseconds: multiply the mean (seconds) by **1000**, or let Grafana format the unit.

Never divide a <code>_sum</code> measured in **milliseconds** by a <code>_count</code> and label the result as seconds. Best practice is for instrumentation to export durations in base unit seconds, following Prometheus conventions.

## 3. Which Data Sources Contain Count and Sum?

| Metric type | Exported components | Used for observation count/mean? | Prometheus-side percentiles? |
|---|---|---|---|
| **Classic histogram** | <code>name_bucket{le="..."}</code>, <code>name_count</code>, <code>name_sum</code> | **Yes**, via <code>_count</code>/<code>_sum</code> | Yes, from buckets via <code>histogram_quantile()</code> |
| **Summary** | <code>name_count</code>, <code>name_sum</code>, optional quantile samples | **Yes**, via <code>_count</code>/<code>_sum</code> | Cannot derive pooled service-wide percentiles from <code>_count</code>/<code>_sum</code> alone |
| **Native histogram** | Single series named <code>name</code> carrying histogram samples | **Yes**, via <code>histogram_count()</code>/<code>histogram_sum()</code> | Yes, via <code>histogram_quantile()</code> on the histogram |
| **Current duration Gauge** | Instantaneous measured value, e.g., active task elapsed time | **No** cumulative observation count/total duration | No, if only a single Gauge |
| **Separate request Counter** | <code>requests_total</code> | Counts requests, **does not contain duration sum** | No |

**The same question requires different PromQL depending on the histogram format.** Do not write <code>http_request_duration_seconds_count</code> when the source only emits the native histogram <code>http_request_duration_seconds</code>; likewise, do not call <code>histogram_count()</code> on classic histogram float Counters.

## 4. Classic Histogram: A Complete Exposition Example

Suppose an exporter provides a classic histogram:

~~~text
# HELP http_request_duration_seconds Request duration in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="0.1"} 320
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="0.3"} 820
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="1.0"} 960
http_request_duration_seconds_bucket{service="checkout",instance="pod-a",le="+Inf"} 1000
http_request_duration_seconds_sum{service="checkout",instance="pod-a"} 135
http_request_duration_seconds_count{service="checkout",instance="pod-a"} 1000
~~~

The values above are **illustrative**, not live data from a real exporter:

- <code>_bucket{le="0.3"} = 820</code> means there are **820 cumulative observations with duration not exceeding 0.3 seconds**, since the counter was initialized (and without resets).
- Buckets are **cumulative**: bucket <code>le="1.0"</code> includes the observations in bucket <code>le="0.3"</code>. **Do not sum all buckets** to get total requests.
- <code>_bucket{le="+Inf"} = 1000</code> corresponds to total observations and normally equals <code>_count = 1000</code>.
- <code>_sum = 135</code> seconds is the **total time across all 1000 observations**.
- <code>135 / 1000 = 0.135</code> seconds is the **cumulative mean since the counter started**, not the mean specifically over the last 5 minutes.

Why a **window** is needed: total duration and request count may have accumulated over hours or days across very different load regimes. To compute a **recent** mean, you must determine the **increase** over a window rather than dividing raw values since restart.

## 5. Measurement Flow Diagram

~~~mermaid
flowchart LR
    APP["App/exporter<br/>each completed request"] --> OBS["Observe duration (seconds)<br/>histogram/summary/timer"]
    OBS --> CNT["cumulative count<br/>_count"]
    OBS --> SUM["cumulative time sum<br/>_sum"]
    CNT --> SCR["Prometheus scrape<br/>every scrape_interval"]
    SUM --> SCR
    SCR --> TSDB["TSDB<br/>timestamped samples"]
    TSDB --> RATE["rate(...[5m]) / increase(...[5m])<br/>reset-aware, extrapolated"]
    RATE --> THR["Rate / observation count<br/>from count"]
    RATE --> AVG["Mean duration<br/>rate(sum) / rate(count)"]
    THR --> OUT["Grafana / recording rules / alerts"]
    AVG --> OUT
~~~

**Prometheus does not pull individual requests from an exporter** via an API call. It scrapes snapshots of counters and histograms; PromQL interprets the **change in those snapshots over time**. Any "observations in 5 minutes" figure computed from scraped data may be an **estimate** due to extrapolation or missing samples, not an exact transaction ledger.

## 6. Completed Observations: Using `rate(_count)` and `increase(_count)`

Suppose the metric is <code>http_request_duration_seconds_count</code>. Because it is a Counter (cumulative recorded count), you have two ways to interpret it:

~~~promql
# Average throughput: observations per second over a 5-minute window.
rate(http_request_duration_seconds_count{job="checkout"}[5m])

# Observation increase over 5 minutes (estimated, with extrapolation).
increase(http_request_duration_seconds_count{job="checkout"}[5m])
~~~

**Relationship:**

~~~text
increase(count[5m]) ≈ rate(count[5m]) × 300 seconds

rate = 2 observations/second
  ⇒ increase ≈ 600 observations / 5 minutes
~~~

For the same series, window, and evaluation timestamp, Prometheus defines <code>increase()</code> as <code>rate()</code> multiplied by the window duration in seconds. Results **may be non-integer**, because Prometheus detects Counter resets and extrapolates changes to window boundaries.

### Computing Across an Entire Service

~~~promql
# Completed requests, aggregated across pods by service/environment.
sum by (service, environment) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)

# Rate of completed requests per second.
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
~~~

Perform **<code>rate/increase</code> per series first, then <code>sum</code>** so resets are handled independently per instance. Summing raw <code>_count</code> first can mask one pod's reset while other pods keep increasing.

### What Does Counting Observations Actually Count?

A histogram measuring duration at the **end of a handler** typically increments <code>_count</code> only **after a request completes/is recorded**. It may include HTTP 2xx, 4xx, 5xx, timeouts, or exceptions depending on instrumentation placement and outcome handling. Do not automatically treat it as "incoming HTTP requests" or "successfully committed orders" if the contract only counts **duration observations**.

A service with retries can generate multiple duration observations for a single business unit. When you need unique transaction counts for reconciliation, use a database or event store designed for business records rather than substituting <code>increase(_count)</code>.

## 7. Mean Latency Over a Window: The Standard Formula

For a classic histogram or summary with **non-negative** durations:

~~~promql
# Mean duration (seconds/request) for EACH series over 5 minutes.
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
~~~

At each evaluation timestamp, <code>rate(_sum[5m])</code> has units of **duration-seconds/wall-second**, while <code>rate(_count[5m])</code> is **requests/wall-second**. Dividing the two gives:

~~~text
(duration-seconds / wall-second)
-------------------------------- = duration-seconds / request
   (requests / wall-second)
~~~

**Do not add <code>* 300</code> when dividing rate(sum) by rate(count)**: the window seconds cancel out. Using <code>increase()</code> offers an equivalent view:

~~~promql
increase(http_request_duration_seconds_sum[5m])
/
increase(http_request_duration_seconds_count[5m])
~~~

When both components share valid data, series, and windows, the ratio of increases matches the ratio of rates. However, because scrape timestamps, staleness, and resets of the two components can cause discrepancies, always compare **the same window, same labels, and same timestamp**, and inspect the raw series when anomalies appear.

### Mean for a Multi-Pod Service

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
~~~

The order is critical:

1. Compute the rate of <code>_sum</code> on **each time series**; handle resets.
2. Sum the duration rates by **service/environment**.
3. Compute the rate of <code>_count</code> per series; sum by the **same labels**.
4. Divide **total duration-rate / total observation-rate**.

The expression returns an instant vector in **seconds/observation** grouped by <code>{service,environment}</code>. Do not divide per pod first and then run <code>avg by(service)</code> if traffic across pods is unequal.

## 8. Hand-Calculation Table: Why Weighting Matters

Suppose over a 5-minute window, after Counter reset handling and extrapolation, we observe the following illustrative increments:

| Pod | Observation increase (count) | Duration sum increase (sum) | Pod mean |
|---|---:|---:|---:|
| pod-a | 100 requests | 10 seconds | 0.10 seconds |
| pod-b | 10 requests | 5 seconds | 0.50 seconds |
| **Service total** | **110 requests** | **15 seconds** | **15 / 110 ≈ 0.13636 seconds** |

Pod-a handled **10 times** as many requests as pod-b, so it must carry **10 times** the weight in the service-wide mean.

### Wrong Way: Averaging the Two Means

~~~text
(mean_a + mean_b) / 2
= (0.10 + 0.50) / 2
= 0.30 seconds = 300 ms
~~~

Wrong because this gives **equal weight to each pod**, regardless of pod-a serving 100 requests and pod-b serving only 10.

### Right Way: Total Duration / Total Observations

~~~text
(sum_a + sum_b) / (count_a + count_b)
= (10 + 5) / (100 + 10)
= 15 / 110
≈ 0.13636 seconds = 136.36 ms
~~~

Correct PromQL:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

PromQL commonly misused:

~~~promql
# INCORRECT if the goal is mean LATENCY OF ALL REQUESTS.
avg by (service) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

In the wrong query, each pod yields a mean value and those means are then unweighted-averaged. That query is only appropriate if the question is **genuinely the average of per-pod means**, not the mean across all requests.

## 9. Multi-Label Example: Keeping the Right Scope When Aggregating

Suppose the series also carry:

~~~text
service="checkout"
environment="prod"
region="ap-southeast-1"
instance="pod-a"
method="POST"
route="/checkout"
status="200"
~~~

To compute **mean latency by service/environment/region/route**, regardless of pod and HTTP status:

~~~promql
sum by (service, environment, region, route) (
  rate(http_request_duration_seconds_sum{
    environment="prod",
    route="/checkout"
  }[5m])
)
/
sum by (service, environment, region, route) (
  rate(http_request_duration_seconds_count{
    environment="prod",
    route="/checkout"
  }[5m])
)
~~~

If you want **only successful requests**, both numerator and denominator must use the **same outcome filter**, such as <code>status=~"2.."</code> if the real metric has a <code>status</code> label. Filtering status in the numerator without filtering the denominator divides successful request duration by **requests of every status**, producing a wrong mean.

### Losing Labels When Using `by`

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[5m])
)
~~~

The expression filters production, yet the **<code>environment</code> label is dropped** because <code>by(service)</code> keeps only `service`. For recording/alerting rules that need environment or owner team, explicitly preserve <code>environment</code>, <code>region</code>, and <code>owner_team</code> per contract.

### Avoid Combining Mismatched Label Keys

~~~promql
# WRONG TARGET: numerator grouped by service+region, denominator only by service.
sum by (service, region) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))
~~~

Binary division between two instant vectors **does not automatically broadcast** across regions; the label sets will fail to match. The simplest solution is to aggregate **both sides to the exact same label set**. If you need <code>on()/ignoring()/group_left</code> for vector matching, understand the cardinality and semantics thoroughly before using it.

## 10. The `[5m]` Window and Chart Display Range Are Two Different Things

The expression:

~~~promql
rate(http_request_duration_seconds_sum[5m])
/
rate(http_request_duration_seconds_count[5m])
~~~

is evaluated **at a point in time <code>t</code>**, using samples from the 5 minutes preceding <code>t</code>. When Grafana graphs 24 hours, it typically issues a **range query** evaluating the expression at multiple timestamps (according to <code>start/end/step</code>).

~~~text
API query_range: start=12:00, end=12:10, step=1m
Expression:      rate(sum[5m]) / rate(count[5m])

Evaluate 12:08 → window (12:03,12:08]
Evaluate 12:09 → window (12:04,12:09]
Evaluate 12:10 → window (12:05,12:10]
~~~

In Prometheus 3.x, range vector selectors select samples in a **left-open, right-closed** window. The windows at these three evaluation timestamps **overlap**; a single observed request can contribute to multiple graph points as the sliding window passes over it.

**Do not sum all points of <code>increase(_count[5m])</code> across a 24-hour chart** and call it the 24-hour request total: the same request can be counted multiple times across overlapping windows.

### Three Distinct Timing Parameters

| Parameter | Meaning | Example |
|---|---|---|
| <code>scrape_interval</code> | Frequency at which Prometheus collects raw samples | <code>15s</code> |
| <code>[5m]</code> | Span of raw samples rate/increase looks back **at each evaluation** | <code>5m</code> |
| <code>step</code> of <code>query_range</code> | Spacing between computed points on the graph | <code>60s</code> |

<code>step</code> does not need to equal <code>scrape_interval</code>. With a 15-second scrape and a 5-minute window, each rate evaluation has roughly 20 samples if uninterrupted; a chart with <code>step=1m</code> simply renders one point per minute rather than discarding raw samples used to compute each point.

## 11. Resets, Extrapolation, and "Fractional Observation Counts"

<code>_count</code> is a cumulative Counter: its value increases with observations and usually resets when the exporter or JVM restarts.

~~~text
12:01 count = 1200
12:02 count = 1220
12:03 process restart, count = 3
12:04 count = 24
~~~

Subtracting <code>24 - 1200</code> gives a negative number—nonsensical when counting observations. <code>rate()</code> and <code>increase()</code> detect decreases as Counter resets and estimate the observable increase.

Because scrape timestamps rarely align cleanly with window boundaries, Prometheus also **extrapolates** to the edges. The result of:

~~~promql
increase(http_request_duration_seconds_count[5m])
~~~

may be <code>137.4</code> even though the exporter only ever incremented the counter by integers. This is a **time-series estimate**, not a claim that "0.4 of a request" occurred.

Likewise, the <code>_sum</code> increase is an **estimated duration sum from cumulative samples**, not a per-latency log. If an application crashes or disconnects between two scrapes, events never captured in samples cannot be recovered; do not use these calculations as an accounting ledger.

### Required Reset-Handling Order

~~~promql
# CORRECT: rate each Counter series before summing pods.
sum by (service) (rate(http_request_duration_seconds_count[5m]))

# INVALID SYNTAX and wrong reset-handling direction:
rate(sum by (service) (http_request_duration_seconds_count)[5m])
~~~

Even if rewritten with a subquery, taking the "rate of summed Counters" can allow **one pod's reset to be hidden by another pod's growth**. Hence the rule is **rate/increase per series first**, then aggregate across labels.

## 12. Zero Traffic, Missing Samples, and Zero Denominators

These three states are **different**:

1. **Target scraped successfully, but no new requests:** <code>rate(_count[5m])</code> may be 0; mean duration over the window is undefined because there are zero observations.
2. **Newly created Counter with only one sample:** <code>rate()</code> may return **no series** due to insufficient samples.
3. **Target missing or stale:** both <code>_count</code> and <code>_sum</code> may be absent; the query returns no data, which does not mean mean latency is 0.

When the denominator is 0:

~~~promql
rate(_sum[5m]) / rate(_count[5m])
~~~

may produce an undefined value (NaN) in relevant situations. When both series are missing, vector division usually produces **no result elements**. Never configure Grafana to turn "No data" into 0 ms and claim the system is fast.

### Guarding by Minimum Traffic

For example, display mean latency only when there are more than 30 estimated observations in 5 minutes:

~~~promql
(
  sum by (service, environment) (
    rate(http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service, environment) (
    rate(http_request_duration_seconds_count[5m])
  )
)
and on (service, environment)
(
  sum by (service, environment) (
    increase(http_request_duration_seconds_count[5m])
  ) > 30
)
~~~

The <code>and</code> operator filters **groups with sufficient traffic**; it does not synthesize 0 for groups without series. The threshold 30 is illustrative, not a universal statistical minimum for every SLO.

### Does `clamp_min` Solve Missing Data?

You can use <code>clamp_min(denominator, 0.000001)</code> to avoid tiny denominators in a carefully designed alert. However, this technique:

- **Does not** materialize a missing series.
- Can create a distorted mean if interpreted as a real measurement when traffic is zero.
- Does not replace minimum-traffic guards or scrape-health monitoring.

In dashboards, it is usually better to display **"No observations"** than a synthetic mean when sample size is 0.

## 13. Classic Histogram vs. Summary: Same Count/Mean Formula, Different Quantiles

For a summary named <code>rpc_duration_seconds</code>, output might contain:

~~~text
rpc_duration_seconds_count{service="billing",instance="a"} 1200
rpc_duration_seconds_sum{service="billing",instance="a"} 250.4
rpc_duration_seconds{service="billing",instance="a",quantile="0.5"} 0.12
rpc_duration_seconds{service="billing",instance="a",quantile="0.95"} 0.73
~~~

If durations are non-negative, <code>_count</code>/<code>_sum</code> behave as Counters. Computing the mean:

~~~promql
sum by (service) (
  rate(rpc_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(rpc_duration_seconds_count[5m])
)
~~~

is completely analogous to a classic histogram.

**Key difference:** client-calculated summary quantiles (such as <code>quantile="0.95"</code>) generally **cannot be aggregated accurately across pods**. You cannot take <code>avg</code> of per-pod p95s and call it service-wide p95. Yet <code>_count</code>/<code>_sum</code> remain additive, so the service's **weighted mean** is still valid.

A summary **without quantiles** can still be useful for count and mean. If the goal is service-wide p95, consider classic or native histograms rather than summary quantiles alone.

## 14. Native Histograms: `histogram_count`, `histogram_sum`, and `histogram_avg`

A native histogram does not necessarily create separate float series <code>_count</code> and <code>_sum</code> the way a classic histogram does. It stores a **histogram sample** directly under the base metric name, for example:

~~~text
http_request_duration_seconds{service="checkout",instance="pod-a"}
~~~

For a **Counter** native histogram with valid data:

~~~promql
# Observations/second for EACH native histogram series.
histogram_count(
  rate(http_request_duration_seconds[5m])
)

# Total duration/wall-second for EACH series.
histogram_sum(
  rate(http_request_duration_seconds[5m])
)

# Mean duration for EACH series over 5 minutes.
histogram_avg(
  rate(http_request_duration_seconds[5m])
)
~~~

<code>histogram_avg()</code> on a native histogram is semantically equivalent to <code>histogram_sum(h) / histogram_count(h)</code> for the same histogram <code>h</code>.

### Service-Wide Mean Across Multiple Native Histogram Series

~~~promql
sum by (service, environment) (
  histogram_sum(
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
/
sum by (service, environment) (
  histogram_count(
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

This is **semantically equivalent to the classic histogram approach**: count and sum are additive, and mean is computed only after properly weighted aggregation.

### Counting Observations Over 5 Minutes with a Native Histogram

~~~promql
sum by (service, environment) (
  histogram_count(
    increase(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

To get observation rate per second, use <code>histogram_count(rate(...))</code> instead of <code>increase(...)</code>.

### Can You Aggregate a Native Histogram Before Extracting Count/Sum?

When native histograms are compatible, you can write:

~~~promql
# A rate histogram summed by service before computing the mean.
histogram_avg(
  sum by (service, environment) (
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

However, if histogram schemas are incompatible, certain combinations may drop elements with a warning. Separating sum/count and then aggregating is often easier for learners to reason about and verify count/mean; if distribution/p95 is required, aggregate the histogram properly and verify schema compatibility.

**Do not call <code>histogram_count()</code> directly on a float <code>http_request_duration_seconds_count</code> series**: this function only processes histogram samples and ignores float samples.

## 15. Why Put `rate(histogram)` **Before** `histogram_count`?

For a Counter native histogram:

~~~promql
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

measures observations **per second in the window** and handles resets of the underlying histogram. If instead you write:

~~~promql
# WRONG FOR THIS GOAL: returns current cumulative count only,
# not NEW observations in 5 minutes.
histogram_count(http_request_duration_seconds)
~~~

the result is the cumulative count inside the histogram at **a single point in time**, depending on process uptime.

Do not write:

~~~promql
# Applying [5m] directly to a function result is invalid range selector syntax.
rate(histogram_count(http_request_duration_seconds)[5m])
~~~

Beyond syntax issues, using a subquery over <code>histogram_count()</code> can defeat native-histogram-specific reset detection. Apply **<code>rate(native_histogram[5m])</code> first, then <code>histogram_count/histogram_sum</code>**.

### Notes When Migrating from Classic to Native

- A service may expose both classic and native histograms concurrently during transition; do not sum **two representations of the same observations**, which double counts.
- If a range vector contains **mixed float and native histogram samples**, <code>rate/increase</code> may drop the series and emit a warning annotation.
- Label sets, metric names, histogram flavor, exporter/Prometheus versions, and bucket schema compatibility must be verified in practice.
- Do not assume converting a classic query to native is just stripping the <code>_count</code> suffix; both the data structure and functions change.

## 16. Micrometer Timer in Spring Boot: A Familiar Scenario

In Spring Boot, Actuator with the Micrometer Prometheus registry may expose a Timer under names such as:

~~~text
checkout_payment_authorization_seconds_count{service="checkout",outcome="approved"} 1200
checkout_payment_authorization_seconds_sum{service="checkout",outcome="approved"} 173.5
checkout_payment_authorization_seconds_max{service="checkout",outcome="approved"} 1.2
~~~

These are **example metric names**; verify against your actual endpoint. A Micrometer Timer records **count** and **total time** for recorded operations. Histogram <code>_seconds_bucket</code> series appear only when distribution/histogram support is enabled.

### Completed Payment Authorizations Over 10 Minutes

~~~promql
sum by (service, outcome) (
  increase(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[10m])
)
~~~

### Service-Wide Mean Authorization Time

~~~promql
sum by (service) (
  rate(checkout_payment_authorization_seconds_sum{
    environment="prod"
  }[10m])
)
/
sum by (service) (
  rate(checkout_payment_authorization_seconds_count{
    environment="prod"
  }[10m])
)
~~~

When dropping the <code>outcome</code> label, approved, declined, and error calls with recorded durations are all folded into the overall mean. To measure only successes, apply the **same <code>outcome="approved"</code> filter on both sides**.

**Timer count already counts duration recordings.** There is no need to add another Counter to count the exact same Timer attempts, unless that Counter tracks a **different business event** (for instance, committed orders rather than payment authorization attempts).

### Latency While Tasks Are Still Running

Typically, a Timer records an observation **when the operation completes**. A request hanging for several minutes is not yet reflected in the Timer's count/sum until it finishes. If an SLO cares about active tasks, add in-flight/long-task or timeout metrics; do not treat the mean of completed requests as proof that no requests are stuck.

## 17. Mean Is Not p95/p99: Never Infer Percentiles from Sum/Count

Consider two request sets:

~~~text
Set A: 100ms, 100ms, 100ms, 100ms, 600ms
Set B: 200ms, 200ms, 200ms, 200ms, 200ms

Both have count=5, sum=1000ms, mean=200ms.
Yet their distributions and latency tails differ.
~~~

Therefore **<code>_sum</code> and <code>_count</code> are insufficient to calculate p95/p99** of request duration. You need bucket distributions or detailed latency data.

### Classic Histogram p95 by Service

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Here the <code>le</code> label represents **cumulative bucket** boundaries and **must be preserved across aggregation**. <code>histogram_quantile()</code> estimates the quantile from bucket rates; accuracy depends on bucket configuration.

### Native Histogram p95

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment) (
    rate(http_request_duration_seconds{environment="prod"}[5m])
  )
)
~~~

Native histograms keep bucket structure inside the histogram sample, so no <code>le</code> label is needed.

### Invalid Calculations

- <code>histogram_quantile(0.95, _count)</code>: cannot compute a quantile from count alone.
- <code>avg(p95_pod)</code>: the average of per-pod p95s is not the service-wide p95.
- <code>quantile_over_time(0.95, mean_latency[1h])</code>: takes the quantile of **point-in-time mean latency values**, not the **per-request** p95 over 1 hour.
- <code>sum(_bucket)</code> without preserving <code>le</code>: loses classic histogram boundary information.

**Mean and p95 complement each other:** mean is useful for overall trends and resource impact, while p95/p99 exposes tail latency. A service with a good mean can still violate user SLOs if p99 is bad.

## 18. Count Is Observation Count, Not Sample Count or Target Count

These three expressions ask three different questions:

~~~promql
# 1. COMPLETED observations added over 5m
# (if histogram count records each completed request duration).
increase(http_request_duration_seconds_count[5m])

# 2. Number of times Prometheus stored a sample of _count in 5m.
count_over_time(http_request_duration_seconds_count[5m])

# 3. Number of targets exposing the _count series at evaluation time.
count(http_request_duration_seconds_count)
~~~

For example, if an exporter's Counter <code>_count</code> rises from 1000 to 1600 over 5 minutes while Prometheus scrapes every 15 seconds:

~~~text
increase(_count[5m])                ≈ 600 observations
count_over_time(_count[5m])         ≈ 20 samples
count(_count)                       = 1 series, if only one target
~~~

**Do not confuse sample count with request count.** Use <code>scrape_samples_scraped</code> to investigate metric volume per scrape, not to measure application requests served.

## 19. Choosing a Window for Mean Latency

Too short a window may contain few observations, yielding a noisy mean; too long a window masks latency spikes lasting several minutes.

| Window | When suitable | Risk |
|---|---|---|
| <code>[1m]</code> | High-traffic services, fast scrapes, early anomaly detection | Few samples if scraping every 30–60s; mean fluctuates easily |
| <code>[5m]</code> | Common starting point for dashboards/alerts on steady-traffic services | Can smooth out brief spikes |
| <code>[15m]</code> | Moderate-traffic services needing stabler alerts | Reacts more slowly to new regressions |
| <code>[1h]</code> | Long-term trend overview, low traffic | Easily hides newly emerging incidents |

Window selection should account for:

1. <code>scrape_interval</code>: at least **two samples** of the Counter are needed in the window for `rate` to compute; in practice, leave margin for missed scrapes.
2. **Observation growth**: many raw scrape samples do not imply many requests; a Counter can stay flat during low traffic.
3. SLO goals and alerting latency: should a 5-minute alert react to brief degradations or only sustained incidents?
4. Data quality: missing scrapes, staleness, instance churn, and label changes.
5. Query cost: many series, long windows, and dense evaluation steps increase TSDB/PromQL load.

### Low-Traffic Services

An API with only 3 requests in 5 minutes might show a 100 ms mean when all three are fast, then jump to 2 seconds because of a single slow fourth request. This swing is a **property of small sample size**, not necessarily a PromQL bug.

For low-traffic services, display side-by-side:

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count[15m])
)
~~~

and the corresponding 15-minute mean. Without enough observations, a dashboard can simply state **"insufficient traffic"** rather than comparing against an absolute threshold.

## 20. Using Recording Rules to Preserve Additive Components

Instead of recording only mean latency, you can record **duration-rate** and **observation-rate** separately with the same label set, then divide:

~~~yaml
groups:
  - name: api-distribution-recording
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_request_duration_seconds_sum{
              job="api"
            }[5m])
          )

      - record: service:http_request_observations:rate5m
        expr: |
          sum by (service, environment, region) (
            rate(http_request_duration_seconds_count{
              job="api"
            }[5m])
          )
~~~

Querying mean from the recording rules:

~~~promql
service:http_request_duration_seconds:rate5m
/
service:http_request_observations:rate5m
~~~

Advantages:

- Both recorded series have consistent per-second units and shared labels.
- Dashboards and alerts avoid repeating <code>rate</code> across thousands of raw series.
- The count-rate component remains usable for low-traffic filtering or separate panels.

Limitations:

- Results come from the **original 5-minute window at each rule evaluation**, not a raw histogram that can reconstruct arbitrary windows later.
- Dropped labels (<code>instance</code>, <code>method</code>, <code>status</code>) cannot be recovered from the recorded series.
- Recording rules **add new series to TSDB** without deleting raw series; evaluate cardinality and retention impact.
- If p95 is needed, you must retain/record buckets with <code>le</code> or compatible native histograms; p95 cannot be derived from two standalone recording rates.

If alerting by <code>owner_team</code> is desired, carry verified ownership labels directly in the recording expression or enrich metadata through a controlled pipeline.

## 21. Alerting on Mean Latency with a Minimum Traffic Condition

For example, alert only when mean latency exceeds **300 ms** and there are **more than 50 observations in 10 minutes**:

~~~yaml
groups:
  - name: api-latency
    rules:
      - alert: ApiMeanLatencyHigh
        expr: |
          (
            sum by (service, environment) (
              rate(http_request_duration_seconds_sum{
                job="api",environment="prod"
              }[10m])
            )
            /
            clamp_min(
              sum by (service, environment) (
                rate(http_request_duration_seconds_count{
                  job="api",environment="prod"
                }[10m])
              ),
              0.000001
            )
          ) > 0.3
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(http_request_duration_seconds_count{
                job="api",environment="prod"
              }[10m])
            ) > 50
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High mean latency on {{ $labels.service }}"
          description: "Check traffic, dependencies, overload, and p95 latency."
~~~

These are **illustrative thresholds**. Validate against actual SLOs, traffic rates, and system latency before using in production.

Explanation:

- <code>[10m]</code>: statistical window for observations/duration.
- <code>0.3</code>: **0.3 seconds/observation**, i.e., **300 ms**, not 0.3 requests/second.
- <code>> 50</code>: evaluate only when the business sample size in the window meets the chosen threshold.
- <code>for: 5m</code>: the alert condition must hold continuously per alerting semantics; it **does not alter** the 10-minute statistical window.
- <code>clamp_min</code>: prevents division by a near-zero denominator when samples exist; **does not restore absent series**.

### Missing Data Must Be Monitored Separately

~~~promql
# Target exists in Prometheus, but the most recent scrape failed.
up{job="api"} == 0

# Entire api job has no up series in the current evaluation.
absent(up{job="api"})
~~~

<code>absent(up{job="api"})</code> **does not detect a single missing replica while other replicas remain**. Compare against an expected target inventory or service discovery mechanism if partial replica loss must be alerted.

High mean latency does not always imply high tail latency, and vice versa. Separate p95 or histogram-bucket SLO alerts may be needed alongside mean alerts.

## 22. Grafana: Three Panels That Belong Together

For a service latency dashboard, include **at least three related views** rather than a single mean number.

### Panel A — Observations/Second

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

Unit: <code>req/s</code> or <code>ops/s</code> depending on observation semantics.

### Panel B — Mean Latency (Seconds or ms)

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_sum{
    environment="prod"
  }[$__rate_interval])
)
/
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

Unit: **seconds** (Grafana can format as milliseconds).

### Panel C — Observations in the Display Range

~~~promql
sum by (service, environment) (
  increase(http_request_duration_seconds_count{
    environment="prod"
  }[$__range])
)
~~~

When you want **a single number for the entire dashboard time picker**, set a Stat panel to **instant** evaluation at the end timestamp after Grafana interpolates <code>$__range</code>. Never sum every point of a range query on <code>increase(...[5m])</code> because sliding windows overlap.

**<code>$__rate_interval</code> and <code>$__range</code> are Grafana variables**, not valid PromQL syntax if pasted directly into the Prometheus expression browser. Replace them with literals such as <code>5m</code> or <code>1h</code> when testing in the Prometheus UI.

You can add Panel D for p95/p99 if histogram buckets are available, plus request counts by status to explain shifts in mean driven by error rates.

## 23. Lab A — Inspecting Real Metrics and Getting Naming Right

### Prerequisites

- A Prometheus instance at <code>http://localhost:9090</code> (or adjust the URL to your environment).
- An application/exporter exposing a classic histogram, summary, or native histogram for latency.
- **Read** access to the endpoint and query API; no need to modify production to test.
- Knowledge of your actual <code>job</code>, <code>service</code>, and <code>environment</code> labels. The name <code>http_request_duration_seconds</code> used here is illustrative.

### Step 1 — Confirm Prometheus and Targets

~~~bash
curl -fsS 'http://localhost:9090/-/ready'

curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

In the Prometheus UI, open **Status → Targets** and verify the target has <code>up=1</code>. Target UP confirms the last scrape succeeded; it **does not guarantee** the desired histogram is instrumented or receiving traffic.

### Step 2 — Verify Classic Histogram/Summary

If the exporter endpoint serves text exposition, inspect it directly from a reachable environment:

~~~bash
# Adjust host/metrics path for your exporter.
curl -fsS http://app.internal:8080/actuator/prometheus |
  grep 'http_request_duration_seconds'
~~~

Look for <code>_count</code>, <code>_sum</code>, and <code>_bucket</code> if using a classic histogram. With Spring Boot/Micrometer, names may be <code>http_server_requests_seconds_count</code>/<code>_sum</code>, depending on version and instrumentation. **Do not assume all frameworks share identical names.**

If the app only exposes native histograms, raw text and content negotiation may differ; use APIs/queries supporting native histograms and check version documentation. Do not conclude "the metric is missing" simply because grepping for a classic suffix returns nothing.

### Step 3 — Run Count/Rate Queries

~~~promql
# Adjust labels and metric name to match your real environment.
rate(http_request_duration_seconds_count{job="api"}[5m])

increase(http_request_duration_seconds_count{job="api"}[5m])

sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Reading units:

- Query 1: observations/second for each series.
- Query 2: estimated observation increase over 5 minutes for each series.
- Query 3: observations/second summed across instances by service.

### Step 4 — Compute Mean

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Compare against sample data or controlled test requests in staging. If a result is 0, NaN, or empty, check traffic, query time, <code>_sum</code>/<code>_count</code> series, and target scrapes.

### Step 5 — View Results via the HTTP API

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_count{job="api"}[5m]))'

curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_sum{job="api"}[5m])) / sum by (service) (rate(http_request_duration_seconds_count{job="api"}[5m]))'
~~~

In the JSON response, <code>data.result[].metric</code> shows output labels and <code>data.result[].value</code> gives the timestamp and measured value. This API call is an **instant query**; it still looks back 5 minutes through the range selectors inside PromQL.

## 24. Lab B — Checking the Arithmetic and Comparing Three Calculations

**Controlled dataset:** over 5 minutes, pod-a has 100 observations / 10 seconds total duration, while pod-b has 10 observations / 5 seconds total duration. Assume these accurately reflect increments after Counter reset handling and extrapolation.

Compute manually:

~~~text
rate_count_pod_a = 100 / 300 = 0.33333 req/s
rate_sum_pod_a   = 10  / 300 = 0.03333 duration-s/s
mean_pod_a       = 0.03333 / 0.33333 = 0.10s

rate_count_pod_b = 10 / 300 = 0.03333 req/s
rate_sum_pod_b   = 5  / 300 = 0.01667 duration-s/s
mean_pod_b       = 0.01667 / 0.03333 = 0.50s

rate_count_total = 110 / 300 ≈ 0.36667 req/s
rate_sum_total   = 15  / 300 = 0.05000 duration-s/s
mean_total       = 0.05000 / 0.36667 ≈ 0.13636s
~~~

**Three results to distinguish:**

| Query/expression | Result | Interpretation |
|---|---:|---|
| <code>sum(rate(_count[5m]))</code> | ≈0.36667 | Service-wide observations/second |
| <code>sum(increase(_count[5m]))</code> | ≈110 | Observations gained over 5 minutes |
| <code>sum(rate(_sum[5m])) / sum(rate(_count[5m]))</code> | ≈0.13636s | Mean latency across all observations |

Change pod-b's volume to 100 requests with a 500 ms mean, keeping pod-a at 100 requests with a 100 ms mean. Then the service mean becomes <code>(10+50)/200 = 0.30s</code>. **The reason** the value changed is **observation count weighting**, not pod-b suddenly having a heavier label weight.

## 25. Lab C — Sliding Windows, Small Samples, and Counter Resets

### Step 1 — Compare Two Windows on the Same Dashboard

~~~promql
# More sensitive to short-term changes.
sum by (service) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))

# Smoother, covering 30 minutes of observations.
sum by (service) (rate(http_request_duration_seconds_sum[30m]))
/
sum by (service) (rate(http_request_duration_seconds_count[30m]))
~~~

Keep job/service/environment identical and use the same evaluation timestamp when comparing the two results. Do not simultaneously change labels, histogram type, and window and then attribute differences solely to the window.

### Step 2 — Inspect Detected Resets

~~~promql
resets(http_request_duration_seconds_count{job="api"}[1h])
~~~

If resets appear, inspect pod restarts, deployments, and raw output. Resets of <code>_sum</code> also commonly occur upon process restart. Never infer exact total requests across a long outage purely from before/after snapshots.

### Step 3 — Check Sample Size

~~~promql
sum by (service) (
  increase(http_request_duration_seconds_count[5m])
)

count_over_time(http_request_duration_seconds_count[5m])
~~~

Compare observation growth against raw sample counts. A time series scraped 20 times in 5 minutes might record only 0 or 1 new request; the mean is unstable then.

### Step 4 — Plot Sliding 5-Minute Mean Over 30 Minutes

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (service) (rate(http_request_duration_seconds_sum[5m])) / sum by (service) (rate(http_request_duration_seconds_count[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s'
~~~

Choose a range that actually contains data in your TSDB; illustrative timestamps do not guarantee your server was running in that range. With sufficient data, the expression evaluates at **31 timestamps**, each using a sliding 5-minute window. Remember that a sliding mean is not per-request data.

## 26. Runbook for Anomalous Count/Mean Numbers

| Symptom | Common cause | Investigation path |
|---|---|---|
| <code>_count</code> exists, <code>_sum</code> missing | Exporter/instrumentation uses a different contract or metric name changed | Check raw <code>/metrics</code> and type; do not guess |
| <code>rate(_count[5m])</code> empty | New metric has fewer than two samples, wrong labels, stale | Check raw selector, scrape interval, Targets |
| <code>increase(_count[5m])</code> is fractional | Counter extrapolation | Normal; do not use for exact transaction reconciliation |
| Mean spikes after deploy | Route/outcome mix changed, latency rose, resets, pod churn | Compare by route/status/instance, inspect count and sum |
| Mean looks low while p99 is high | Many fast requests mask a few very slow ones | Inspect histogram quantiles and slow requests |
| Mean empty when traffic is zero | Zero denominator or absent series | Display "No observations", do not convert to 0 ms |
| Service mean equals unweighted avg of pod means | Incorrect weighting when pod traffic differs | Sum <code>rate(_sum)</code> and <code>rate(_count)</code> separately before dividing |
| Mean shifts with HTTP status | Numerator/denominator filter outcomes differently | Use identical selectors/labels on both sides |
| Staging and prod means mixed | <code>by(service)</code> dropped environment or selector omits filter | Preserve <code>environment</code> or filter explicitly |
| Counting observations with <code>count_over_time(_count)</code> | Counting scrape samples, not requests | Use <code>increase(_count[5m])</code> |
| Native metric lacks <code>_count</code> | Data stored as native histogram | Use <code>histogram_count(rate(native[5m]))</code> |
| Native query returns empty during rollout | Mixed float/native samples or incompatible schema/feature | Read warnings, check exporter/Prometheus versions |
| Grafana confuses seconds and milliseconds | Incorrect unit presentation | Verify <code>_seconds_sum</code> metric, set unit to seconds |
| Alert loses series when job dies | Stale/absent series, not low latency | Monitor <code>up</code>, discovery/inventory |
| Slow TSDB queries | Many labels/buckets/dense steps | Narrow selectors, reduce cardinality, add recording rules |

### 10-Step Investigation Sequence

1. Confirm whether the source metric is a classic histogram, summary, or native histogram; do not mix expressions across types.
2. Check target <code>up</code>, scrape URL, Last Error, timestamps, and retention.
3. Inspect raw <code>_count</code> and <code>_sum</code> for the same label set.
4. Verify duration units and what events increment the count.
5. Run <code>rate(_count[5m])</code> first to confirm sufficient observations/traffic.
6. Run <code>rate(_sum[5m])</code> to inspect total duration-rate and behavior across pod restarts.
7. Compute per-instance mean, then compute service-wide mean **from total sum-rate / total count-rate** to verify weighting.
8. Verify route, method, status, environment, and region labels are filtered/aggregated consistently.
9. Compare mean against p95/p99 and traffic mix; spot outliers, timeouts, and unfinished background tasks.
10. Review recording/alerting rules, Grafana units, query windows, cardinality, and rollback plans if a metric schema recently changed.

## 27. TSDB Cost and Label Design

Histograms can generate many time series, especially classic histograms with numerous bucket boundaries and dimensions:

~~~text
service × instance × method × route × status × bucket
~~~

Suppose there are 20 pods, 8 routes, 4 status groups, and 12 bucket boundaries: buckets alone can create roughly:

~~~text
20 × 8 × 4 × 12 = 7,680 time series
~~~

That excludes <code>_count</code>, <code>_sum</code>, method/provider/region labels, or churn during replica turnover. This is an **illustrative estimate**; actual series depend on label combinations that actually occur and exporter settings.

Control strategies:

- Use **stable template** route labels (<code>/orders/{id}</code>) instead of raw paths containing IDs.
- Never attach <code>user_id</code>, <code>order_id</code>, <code>request_id</code>, exception messages, or sensitive data to metrics.
- Split by status/outcome/region only when it helps on-call responders make decisions.
- Choose histogram buckets around SLOs and tail latency; overly dense buckets add cost, while overly coarse ones give poor quantile estimates.
- For mean/count, prefer recording rules aggregated at the service tier for repeated queries while keeping granular raw data for drill-down.
- Remember that <code>sum by(service)</code> **does not delete raw series from TSDB**; it only aggregates query output. Cardinality must be addressed at instrumentation, the scrape pipeline, retention, or remote storage.

### Which Queries Are Lighter?

When only mean/count is needed, Prometheus only reads <code>_sum</code> and <code>_count</code> of a classic histogram or summary; it does not need to read every <code>_bucket</code> to compute the mean. For classic p95, it must read bucket series and preserve the <code>le</code> label.

**Do not raise query timeouts indefinitely** to mask cardinality issues; measure query latency, matched series, and sample usage, then change query shape or recording strategy as needed.

## 28. Self-Assessment Questions with Answers

**1. <code>http_request_duration_seconds_count</code> equals 10,000. Does that mean 10,000 requests happened in the last 5 minutes?**

**Answer:** No. This is normally the **cumulative observation count since counter initialization/reset**. Use <code>increase(_count[5m])</code> to estimate new observations over the window.

**2. What is the unit of <code>rate(_count[5m])</code>?** Observations/second, not observations/5 minutes.

**3. Can <code>increase(_count[5m])</code> equal 54.6?** Yes. Prometheus handles resets and extrapolates edges; time-series outputs are not constrained to integers.

**4. <code>_sum=15</code> seconds, <code>_count=110</code> for the same observation set. What is the mean?** <code>15/110≈0.13636</code> seconds, about 136.36 ms.

**5. Pod-a mean 100 ms/100 requests, pod-b mean 500 ms/10 requests. Can you take the simple average of the two pods?** Not if you want the mean across all requests. The combined mean is ≈136.36 ms.

**6. Why compute <code>rate(_sum)</code>/<code>rate(_count)</code> instead of raw <code>_sum/_count</code>?** To obtain the mean **within the window** and handle Counter resets, rather than a cumulative mean since startup.

**7. Can you run <code>histogram_quantile(0.95, _count)</code>?** No. Count/sum carry no distribution; you need histogram buckets or a native histogram.

**8. Is <code>count_over_time(_count[5m])</code> the request count?** No; it is the number of **metric samples** in the window.

**9. For a Counter native histogram, which function yields observations/second?** <code>histogram_count(rate(native_histogram[5m]))</code>.

**10. How do you compute mean duration for a native histogram aggregated across pods?** Sum <code>histogram_sum(rate(...))</code> by service divided by sum <code>histogram_count(rate(...))</code> over the same labels.

**11. Two mean queries share service, but the numerator keeps region while the denominator drops region. Will they match reliably?** No. Align both sides to the exact same label set before dividing, or configure verified vector matching.

**12. Scrape 15s, mean over a 5m window, Grafana step 1m: how many minutes does each point look back?** Each point uses 5 minutes of raw samples. Step only sets the interval between evaluations.

**13. Can <code>_bucket{le="+Inf"}</code> be added to all other buckets to get the count?** No. Classic buckets are cumulative; <code>+Inf</code> already includes every observation and usually equals <code>_count</code>.

**14. Why might a long-hanging request not yet increase a Timer's mean?** Timers usually record upon operation completion; in-flight requests have not yet become observations in count/sum.

**15. If there are zero observations, is the mean 0 ms?** No. Mean is undefined when the denominator is 0; distinguish zero traffic, insufficient samples, and absent metrics.

**16. Do you need histogram buckets enabled to compute an accurate mean?** Not for a classic histogram or summary: <code>_sum</code> and <code>_count</code> suffice. Buckets are needed for distributions/percentiles.

**17. When one pod restarts, should you sum raw <code>_count</code> first and then rate?** No. Compute `rate` on each Counter series first, then sum by service to handle resets.

**18. Can you get 1-hour p95 by averaging twelve 5-minute p95 values?** No. Compute the quantile over the distribution of the full 1-hour window (histogram buckets/native histogram) if you need per-request p95 across the whole hour.

## 29. Implementation Checklist and Official References

| Criterion | Acceptance question |
|---|---|
| Instrumentation | Does duration measure the right event, route, and business boundary? |
| Metric type | Is classic histogram, summary, or native histogram clearly identified? |
| Count | Does <code>_count</code> accurately reflect completed observations? |
| Sum | Is <code>_sum</code> in seconds and composed only of non-negative durations? |
| Window | Does <code>[5m]</code> capture enough scrapes/observations and fit the SLO? |
| Counter reset | Are <code>rate/increase</code> applied prior to aggregation? |
| Weighted mean | Total duration-rate divided by total observation-rate, not unweighted pod mean? |
| Labels | Do numerator and denominator filter/group by identical service/environment/region/outcome labels? |
| Denominator | Are zero traffic, empty vectors, and minimum observations handled? |
| Percentile | Are p95s never inferred from sum/count alone, using histogram distributions when needed? |
| Grafana | Are units correct, and <code>$__rate_interval</code> / <code>$__range</code> used in the right panels? |
| Alerts | Do alerts include business thresholds, <code>for</code> clauses, and separate scrape-health checks? |
| Native migration | Are schemas/versions compatible, with no double counting of classic and native? |
| TSDB | Is series/bucket/label cardinality operationally sustainable? |
| QA | Have query readbacks, rule tests, and worked arithmetic examples been verified in staging? |

Official documentation:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): <code>_count</code>/<code>_sum</code>, properly weighted means, classic/native histograms, and summary quantile limitations.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_count</code>, <code>histogram_sum</code>, <code>histogram_avg</code>, <code>histogram_quantile</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, windows, evaluation timestamps, lookback/staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query/query_range and API data formats.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, alert labels, annotations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing series on an evaluation schedule.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): counter histogram semantics, rate/increase, and histogram functions.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer counts and total time, observation semantics.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Timer metric format and <code>_seconds_count</code>/<code>_seconds_sum</code> naming.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query modes, step, and dashboard rate-interval variables.

**Conclusion:** Observation counts over a window come from the **increase in count**, and mean duration comes from the **increase in total duration divided by the increase in count**. For classic histograms and summaries, use <code>increase(_count[window])</code> or <code>rate(_count[window])</code> for counts/throughput, and <code>rate(_sum[window]) / rate(_count[window])</code> for mean. For native histograms, use <code>histogram_count</code>/<code>histogram_sum</code> **after <code>rate</code>**. Across multiple replicas, sum both components **over identical label sets before dividing** to preserve observation weighting, while accounting for Counter resets, low traffic, missing samples, and units. That way Grafana dashboards, recording/alerting rules, and TSDB reflect the latency of **every observed request**, rather than a misleading unweighted average across pods.
