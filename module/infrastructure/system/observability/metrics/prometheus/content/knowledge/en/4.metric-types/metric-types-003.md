# Classic Histogram: Cumulative Buckets, Sum of Values, and Observation Count

An API with a 200 ms average response time is not necessarily fast: most requests might finish in 50 ms, while a small percentage take several seconds. To track latency as a distribution, calculate the ratio of requests meeting an SLO, and estimate p95/p99, a single <code>Gauge</code> or <code>Counter</code> alone is not enough. A **classic histogram** in Prometheus records the number of observations below predefined thresholds, the total observed value, and the total observation count.

This lesson belongs to the **Metric Types** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting the time-series model with scraping, label design, PromQL, recording/alerting rules, TSDB, and Grafana. The goal is to accurately read <code>_bucket</code>, <code>_sum</code>, and <code>_count</code> metrics; compute operational quantities; and choose buckets that balance accuracy with cardinality.

After this lesson, you will be able to:

- Explain why classic histogram buckets are **cumulative by the <code>le</code> threshold**, rather than disjoint intervals.
- Distinguish the meaning and relationship between <code>_bucket{le="+Inf"}</code>, <code>_count</code>, and <code>_sum</code>.
- Use <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code>, and aggregations to compute throughput, mean, ratio below a threshold, and percentiles.
- Design buckets around SLO targets, evaluate series count cost, and recognize queries that easily lead to wrong conclusions.

## 1. What Problem Does a Histogram Solve?

Suppose the checkout system receives six requests with processing durations in seconds:

~~~text
0.05, 0.09, 0.17, 0.24, 0.60, 1.40
~~~

If we only measure the mean, we know the total duration is 2.55 seconds and the average is 0.425 seconds. However, the average **cannot answer** how many requests completed within 300 ms or roughly where p95 lies.

A histogram stores a **grouped distribution** instead of keeping every individual observation in TSDB. Each time the application finishes handling a request, the program calls an <code>observe(durationSeconds)</code> operation. Instrumentation increments the relevant counters in the histogram.

| Metric Type | What Does It Store? | Suitable Questions |
|---|---|---|
| Counter | One monotonically increasing total count | How many requests, errors, events? |
| Gauge | One current value that rises or falls | How many requests are currently running? |
| Classic histogram | Multiple bucket counter series, sum, and count | Ratio faster than an SLO threshold? Approximate p95? |
| Summary | Sum, count; optionally client-computed quantiles | Quantiles within each client's configured window? |

Prometheus now also supports **native histograms** with structured sample data and a different bucket system. This lesson analyzes **classic histograms** only, where each bucket along with sum and count is a separate float series. Native histogram query syntax differs; do not mechanically apply <code>_bucket{le="..."}</code> formulas to native data.

## 2. The Three Metric Families of a Classic Histogram

Suppose the base metric name is <code>http_request_duration_seconds</code>. A classic histogram creates these series:

| Series Name | Meaning | Example |
|---|---|---|
| <code>http_request_duration_seconds_bucket{le="0.1"}</code> | Total observations with value **less than or equal to 0.1 seconds** | Requests in at most 100 ms |
| <code>http_request_duration_seconds_bucket{le="0.3"}</code> | Total observations less than or equal to 0.3 seconds | Requests in at most 300 ms |
| <code>http_request_duration_seconds_bucket{le="+Inf"}</code> | Total observations across all values | Bucket covering everything |
| <code>http_request_duration_seconds_sum</code> | Total **value** of observations, in seconds | Total processing time |
| <code>http_request_duration_seconds_count</code> | Total **number** of observations | Total requests passed to <code>observe()</code> |

Key characteristics to remember:

1. The label <code>le</code> stands for **less than or equal**: the upper bound **includes** values equal to the threshold. This label exists only on <code>_bucket</code> series.
2. Each bucket is a **counter cumulative over time**, and bucket values are also **cumulative across thresholds**. Do not interpret bucket <code>le="0.3"</code> as containing only the interval (0.1, 0.3].
3. Bucket <code>le="+Inf"</code> covers all observations and in a valid classic histogram equals <code>_count</code> **at the same label set and timestamp**.
4. <code>_sum</code> measures the **sum of values**, not the observation count. Its unit comes from the metric name: if the suffix is <code>_seconds</code>, the sum is total seconds; <code>_count</code> does not have seconds as its unit.
5. Series with the same base name and the same labels other than <code>le</code> (such as <code>job</code>, <code>instance</code>, <code>route</code>, <code>method</code>) form **one logical histogram**. Changing labels creates another logical histogram.

### Example Exposition Output from an Exporter

After the six observations in section 1, if we choose thresholds 0.1, 0.3, 1 second, an exporter may emit:

~~~text
# HELP http_request_duration_seconds Thoi gian xu ly HTTP request, giay
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 2
http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 4
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 5
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 6
http_request_duration_seconds_sum{route="/checkout"} 2.55
http_request_duration_seconds_count{route="/checkout"} 6
~~~

This is cumulative data at **one illustrative point in time**. In real Prometheus deployments, series can also have <code>job</code> and <code>instance</code> labels attached during scraping. Writing <code>le="1.0"</code> in the example aids readability; newer Prometheus versions normalize numeric representations in the <code>le</code> label, so when building real queries you should use the ingested format (such as <code>le="1"</code>) matching your version and data.

## 3. Calculating Buckets Manually: Cumulative by Threshold

With the six observations <code>0.05, 0.09, 0.17, 0.24, 0.60, 1.40</code>, we have:

| Bucket | Observations Counted in Bucket | Cumulative Value |
|---|---|---:|
| <code>le="0.1"</code> | 0.05; 0.09 | 2 |
| <code>le="0.3"</code> | 0.05; 0.09; 0.17; 0.24 | 4 |
| <code>le="1"</code> | 0.05; 0.09; 0.17; 0.24; 0.60 | 5 |
| <code>le="+Inf"</code> | All six values | 6 |
| <code>_count</code> | Number of <code>observe()</code> calls | 6 |
| <code>_sum</code> | 0.05 + 0.09 + 0.17 + 0.24 + 0.60 + 1.40 | 2.55 seconds |

A single 0.09-second observation increments **all** buckets with thresholds of 0.1 and above, not just one bucket. A 1.40-second observation only increments the <code>+Inf</code> bucket in this configuration. Consequently, at the same timestamp, bucket values ordered by <code>le</code> must be **non-decreasing** as the threshold rises (barring numerical/data errors).

~~~mermaid
flowchart LR
    A["≤ 0.1 seconds<br/>2 observations"] -->|"add 2 more"| B["≤ 0.3 seconds<br/>4 observations"]
    B -->|"add 1 more"| C["≤ 1 second<br/>5 observations"]
    C -->|"add 1 more"| D["≤ +Inf<br/>6 observations"]
~~~

From cumulative buckets, you can derive **disjoint intervals** by subtraction:

| Value Interval | Formula | Count |
|---|---|---:|
| ≤ 0.1 seconds | bucket(0.1) | 2 |
| (0.1, 0.3] seconds | bucket(0.3) − bucket(0.1) | 2 |
| (0.3, 1] seconds | bucket(1) − bucket(0.3) | 1 |
| > 1 second | bucket(+Inf) − bucket(1) | 1 |

**Important:** the buckets above sum to six observations only **after** converting to disjoint intervals. Directly summing <code>2 + 4 + 5 + 6</code> double-counts many times.

## 4. Two Dimensions of Accumulation: Across Thresholds and Over Time

The example above is a **snapshot at one point in time**. Typical observation-based classic histograms are counters: over time, buckets and <code>_count</code> increase (unless the process restarts/resets).

Suppose after the first scrape in section 3, the application handles **two more requests of 0.25 seconds and 1.50 seconds**:

| Series | Before | After | Increase Between Scrapes |
|---|---:|---:|---:|
| <code>_bucket{le="0.1"}</code> | 2 | 2 | 0 |
| <code>_bucket{le="0.3"}</code> | 4 | 5 | 1 |
| <code>_bucket{le="1"}</code> | 5 | 6 | 1 |
| <code>_bucket{le="+Inf"}</code> | 6 | 8 | 2 |
| <code>_count</code> | 6 | 8 | 2 |
| <code>_sum</code> (seconds) | 2.55 | 4.30 | 1.75 |

To compute activity **over a period of time**, use <code>rate(counter[5m])</code> (rate/second) or <code>increase(counter[5m])</code> (estimated increase in the window). <code>rate</code> handles counter resets when a process restarts; taking <code>sum</code> of counters across multiple instances **before applying <code>rate</code>** can hide resets and cause errors.

**Exception regarding <code>_sum</code>:** For HTTP latency, observations are always non-negative so <code>_sum</code> monotonically increases and can use <code>rate</code> like a counter. If a histogram records quantities with **negative values**, <code>_sum</code> can decrease, so counter/rate rules cannot be applied directly to that sum. <code>_count</code> and <code>_bucket</code> of a typical observation histogram remain counters.

## 5. Basic PromQL: Throughput, Mean, and SLO Compliance Ratio

The following examples assume classic histogram data for <code>http_request_duration_seconds</code> with labels <code>job</code>, <code>instance</code>, and <code>route</code>. This data is exposed by the application/exporter via <code>/metrics</code>, scraped by Prometheus and stored in TSDB; Grafana queries Prometheus.

### 5.1. Observation Rate Per Second

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Assuming **each HTTP request calls <code>observe()</code> exactly once**, the result is the average requests/second over five minutes per <code>job</code>. If only a subset of requests are observed or <code>observe()</code> is called multiple times, <code>_count</code> no longer equals total traffic; check instrumentation before drawing conclusions.

Estimated observation count over a 30-minute window:

~~~promql
sum by (job) (
  increase(http_request_duration_seconds_count{job="api"}[30m])
)
~~~

<code>increase</code> can return fractional values due to interpolation/extrapolation to window boundaries; there is no need to force it to an integer before aggregating.

### 5.2. Average Processing Duration

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

The numerator is **cumulative processing seconds added per wall-clock second**, and the denominator is **observations added per wall-clock second**; the quotient has units of **seconds/observation**. Do not use <code>avg(http_request_duration_seconds_sum)</code> or average per-instance ratios: two instances with vastly different traffic must be weighted by **observation count**.

The example in section 3 gives a sample mean of **2.55 / 6 = 0.425 seconds**. On a real dashboard, the <code>rate(sum)/rate(count)</code> formula uses data changing over time rather than the cumulative total since process startup.

If there are no new observations in the window, the denominator can be 0; the mean becomes **undefined** and should not be treated as 0 seconds.

### 5.3. Ratio of Requests Meeting the 300 ms Target

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.3"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
~~~

Because the <code>le="0.3"</code> bucket already contains **all** observations ≤ 300 ms, the result is the ratio of requests meeting the threshold. With the six-observation dataset, the ratio is **4/6 ≈ 66.7%**. Multiply by 100 to display **percent (0–100)** in Grafana.

This is a **direct counter-based calculation** when the SLO matches a bucket boundary exactly, so it does not rely on percentile interpolation. To compute the rate falling within (0.1, 0.3] seconds, you can subtract two bucket rates (preserving matching labels):

~~~promql
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.3"}[5m])
)
-
sum by (job) (
  rate(http_request_duration_seconds_bucket{job="api",le="0.1"}[5m])
)
~~~

Both buckets must measure **the same observation type, same label scope, and same time range**. Do not subtract groups with differing labels without explicit vector matching.

## 6. Estimating p95/p99 with histogram_quantile()

A percentile estimates a value threshold: for instance, a p95 of around 0.5 seconds means **approximately 95% of observations fall at or below 0.5 seconds** according to the bucketed distribution. Classic histograms **do not store individual request durations**; <code>histogram_quantile</code> must **interpolate** inside a bucket interval.

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Step-by-step explanation:

1. <code>rate(..._bucket[5m])</code> turns each target's bucket counters into **observations/second per bucket**.
2. <code>sum by (job, le)</code> sums targets belonging to the same <code>job</code> while **keeping the <code>le</code> label** so the engine still recognizes bucket boundaries.
3. <code>histogram_quantile(0.95, ...)</code> uses the summed bucket series to interpolate p95 for the entire job.

To break down by API route, keep the <code>route</code> label as well:

~~~promql
histogram_quantile(
  0.99,
  sum by (job, route, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

### Why Is the Result Only an Estimate?

Consider the six observations in section 3. To find p75, the corresponding rank is <code>0.75 × 6 = 4.5</code> observations. Bucket ≤ 0.3 seconds holds four observations; bucket ≤ 1 second holds five. Because the exact values inside (0.3, 1] are unknown, Prometheus assumes a uniform distribution within the bucket to interpolate:

~~~text
approx p75 = 0.3 + (4.5 - 4)/(5 - 4) * (1.0 - 0.3)
           = 0.65 seconds
~~~

The value **0.65 seconds** is only an **estimate from buckets**, even though we know the original data had one 0.60-second request and one 1.40-second request. Increasing the number of buckets and placing boundaries near important regions reduces the error interval. Buckets that are too wide around an SLO target make p95 inaccurate.

**Note on distribution tails:** If the quantile falls into the final <code>+Inf</code> bucket, <code>histogram_quantile</code> returns **the upper bound of the immediately preceding finite bucket**, because it cannot interpolate over an infinite range. In the six-observation example, p95 falls in the <code>+Inf</code> bucket, so the result can be **1 second** even though there was a 1.40-second observation. Do not treat histogram p95 as an exact per-request measurement.

If the <code>+Inf</code> bucket is missing, there are too few buckets, or bucket data is invalid, <code>histogram_quantile</code> may return <code>NaN</code> or diagnostic annotations. The function also adjusts non-monotonic bucket values caused by floating-point inaccuracy or bad data; when you see monotonicity repair notices, inspect the exporter, recording rules, and aggregations.

### Pitfall: Aggregating Quantiles Instead of Aggregating Histograms

~~~promql
# STATISTICALLY WRONG: averaging per-instance p95s
avg by (job) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)

# CORRECT for job-wide p95: sum bucket rates first
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Each instance may handle different request counts and different distributions. **The average of p95s** is not the p95 of all requests. A major advantage of histograms over client-computed summary quantiles is that compatible buckets from multiple replicas can be merged **before** computing the percentile.

## 7. Designing Buckets Aligned with Units and SLOs

Buckets are chosen when instrumenting the application (or via conversion rules in the metrics ingestion system). A typical classic histogram has **fixed bucket boundaries**. Base them on the expected distribution and the conditions dashboards/alerts will evaluate.

For example, with HTTP latency targeting <code>95% of requests ≤ 0.3 seconds</code> and caring about severity above 1.2 seconds:

~~~text
Suggested finite boundaries (seconds):
0.05, 0.10, 0.20, 0.30, 0.45, 0.75, 1.20, 2.00, 5.00
Plus the +Inf bucket managed by the histogram library.
~~~

The 0.3-second boundary lets you compute the **exact 300 ms compliance ratio from counters**, while more buckets around 0.3 stabilize p95 interpolation. Larger buckets capture significantly slow requests. More buckets are not always better.

| Decision | Consequence |
|---|---|
| Buckets too sparse | p95/p99 interpolated across wide intervals; hard to pinpoint tail latency |
| Buckets too dense | Increases series count, RAM, TSDB, remote write data, and query cost |
| No boundary at the SLO threshold | SLO compliance ratio requires estimation or instrumentation changes |
| Different replicas use different bucket layouts | Merging buckets across replicas can be inaccurate or meaningless |
| Recording milliseconds while naming metric <code>_seconds</code> | Unit mismatch; panels and alerts are off by a factor of 1000 |
| Using labels containing request ID, user, dynamic URL | Cardinality grows with traffic; normalize routes instead |

### Calculating Series Cost

If a histogram has **k finite boundaries**, in classic form it creates **k + 3 series per initialized label combination**:

~~~text
k finite buckets
1 +Inf bucket
1 _sum series
1 _count series
----------------
= k + 3 series
~~~

For example, a histogram with **7 finite thresholds**, 4 static routes, 2 methods, and 5 instances. If every combination is observed/initialized, the series count is approximately:

~~~text
(7 + 3) × 4 × 2 × 5 = 400 series
~~~

This is just **one** logical metric; multiple histograms with those labels amplify series counts. Therefore, <code>route</code> labels should carry path templates like <code>/users/{id}</code>, avoiding <code>/users/12345</code> per user. Relabeling/metric relabeling can help filter, but proper label design in instrumentation remains the fundamental solution.

**Changing buckets after deployment** also changes how the distribution is represented. Mixing old and new data with different boundaries in the same range query or across instances can distort quantile results. Coordinate rollouts, verify compatibility, and plan for a transition period.

## 8. Practical Instrumentation Example in Python

The following demo uses the Prometheus client library for Python; run it in a test environment with <code>prometheus_client</code> installed. It exposes a histogram with bounded labels and an HTTP <code>/metrics</code> endpoint on port 8000.

~~~python
import random
import time
from prometheus_client import Histogram, start_http_server

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=("method", "route"),
    buckets=(0.05, 0.10, 0.20, 0.30, 0.45, 0.75, 1.20, 2.0, 5.0),
)

start_http_server(8000)

while True:
    # Simulate a /checkout request; real apps measure actual duration.
    duration_seconds = random.uniform(0.02, 0.80)
    REQUEST_DURATION.labels(
        method="GET",
        route="/checkout",
    ).observe(duration_seconds)
    time.sleep(0.5)
~~~

In a real application, <code>observe()</code> must receive the **measured request duration**, usually via a monotonic clock or HTTP middleware. Measure and call <code>observe()</code> **exactly once** per request in the defined scope. The example merely generates synthetic data to show buckets clearly; it does not represent production latency distributions.

Prometheus can scrape the exporter from wherever the Prometheus process can reach it:

~~~yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    static_configs:
      - targets: ["demo-exporter:8000"]
~~~

The name <code>demo-exporter</code> is an illustrative hostname; if the program and Prometheus are on different networks, replace it with an address Prometheus can resolve. Once scraped successfully, query:

~~~promql
http_request_duration_seconds_count{job="api"}
http_request_duration_seconds_bucket{job="api",le="0.3"}
http_request_duration_seconds_sum{job="api"}
~~~

Note that series depending on <code>method</code> and <code>route</code> labels will only appear after being initialized via <code>labels(...).observe(...)</code>, unless instrumentation pre-initializes label combinations.

## 9. Recording Rules and Grafana Dashboards

When the same p95 or SLO compliance expression is used across multiple dashboards, a **recording rule** can precompute bucket rates aggregated by <code>job</code>. For example:

~~~yaml
groups:
  - name: api-histogram
    interval: 30s
    rules:
      - record: job:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (job, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
      - record: job:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds_count{job="api"}[5m])
          )
~~~

Then a Grafana panel computes p95 via:

~~~promql
histogram_quantile(
  0.95,
  job:http_request_duration_seconds_bucket:rate5m
)
~~~

And the ratio of requests ≤ 300 ms via:

~~~promql
job:http_request_duration_seconds_bucket:rate5m{le="0.3"}
/
job:http_request_duration_seconds_count:rate5m
~~~

**Why must <code>le</code> be kept in the bucket recording rule?** If you use <code>sum by (job)</code> and drop <code>le</code>, buckets with different thresholds are added together, leaving no distribution for <code>histogram_quantile</code> to compute.

Suggested dashboard layout for <code>job="api"</code>:

| Panel | Main PromQL | Unit and Purpose |
|---|---|---|
| Throughput | <code>sum(rate(http_request_duration_seconds_count{job="api"}[5m]))</code> | req/s; shows load level |
| Mean latency | <code>sum(rate(..._sum[5m])) / sum(rate(..._count[5m]))</code> | seconds; ratio of total value / total observations |
| p95 latency | <code>histogram_quantile(0.95, sum by (le)(rate(..._bucket[5m])))</code> | seconds; shows tail distribution |
| SLO pass ratio | <code>sum(rate(..._bucket{le="0.3"}[5m])) / sum(rate(..._count[5m]))</code> | 0–1 or ×100%; ratio below threshold |
| Histogram bucket rates | <code>sum by (le)(rate(..._bucket[5m]))</code> | **cumulative** observations/second; views distribution |

In the table above, <code>...</code> only abbreviates long metric names for readability; **it is not a copy-pasteable expression**. Use the complete expressions from sections 5–6 when building panels. If SLO alerting is needed, threshold conditions are evaluated in **Prometheus alerting rules**; Alertmanager receives alerts and routes notifications. Grafana only visualizes data in this architecture.

## 10. Diagnosing Histogram Discrepancies

| Symptom | Common Cause | How to Verify and Fix |
|---|---|---|
| <code>_bucket{le="+Inf"}</code> and <code>_count</code> differ | Comparing mismatched labels/timestamps, inconsistent data, buggy exporter | Compare the exact same <code>job</code>, <code>instance</code>, <code>route</code>, and timestamp |
| p95 is empty or <code>NaN</code> | No samples in window yet, too few buckets, missing <code>+Inf</code>, wrong <code>le</code> label | Query <code>_bucket</code>, <code>_count</code>, <code>rate(...[5m])</code> separately; check threshold count |
| p95 jumps abruptly when traffic rises | Buckets near tail too wide, real distribution shifted, or mixed layouts | Compare bucket rates and instrumentation configuration across replicas |
| Service-wide p95 is wrong while per-instance looks right | Averaging quantiles instead of summing buckets | Fix to <code>histogram_quantile(..., sum by (le, ...)(rate(bucket[5m])))</code> |
| SLO ratio > 1 or unusually negative | Mismatched labels mixed, wrong bucket aggregation, non-monotonic data | Check numerator/denominator scopes, verify identical label sets and resets |
| Metric stops increasing but panel shows 0 req/s | No new requests, or metric disappeared and query coerced missing to 0 | Check <code>up</code>, instant <code>_count</code>, staleness, time range |
| TSDB or queries consume excessive memory | Too many buckets/routes/instances, high-cardinality dynamic labels | Count series, trim labels, choose useful boundaries |
| Rate goes negative or jumps strangely around restarts | Taking raw counter differences or aggregating before rate | Compute <code>rate</code> per series first, then aggregate |

### Checking Bucket Monotonicity

For the same labels, we expect <code>bucket(le="0.1") ≤ bucket(le="0.3") ≤ bucket(le="+Inf")</code>. To compare a pair of buckets on the same instance, exclude the <code>le</code> label from vector matching:

~~~promql
http_request_duration_seconds_bucket{job="api",le="0.1"}
>
ignoring (le)
http_request_duration_seconds_bucket{job="api",le="0.3"}
~~~

The query above **only returns** label sets where the 0.1 bucket value is greater than the 0.3 bucket (anomalous). It does not catch every error (such as a missing bucket or mixed layouts); combine it with checking exposition, client config, and <code>histogram_quantile</code> warnings.

## 11. Self-Check Exercises

**Exercise 1 — Reading raw numbers.** Given buckets <code>le="0.1": 2</code>, <code>le="0.3": 4</code>, <code>le="1": 5</code>, <code>le="+Inf": 6</code>, calculate the requests in (0.1, 0.3] seconds; the ratio of requests ≤ 0.3 seconds; and requests > 1 second. Answers respectively: **2 requests, 4/6 ≈ 66.7%, 1 request**.

**Exercise 2 — Computing the mean.** If <code>_sum = 2.55</code> and <code>_count = 6</code>, the mean is **0.425 seconds**. If two instances have means of 0.2 seconds (100 requests) and 1 second (1 request), the service-wide mean **is not** (0.2 + 1)/2 = 0.6 seconds; compute total sum divided by total count, giving about **0.2079 seconds**.

**Exercise 3 — Writing the right query.** You have two instances both exposing a classic histogram with the same bucket set and need service-wide p99 over 10 minutes. Expression:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[10m])
  )
)
~~~

**Exercise 4 — Choosing buckets.** If the SLO is 95% of requests within at most **250 ms**, ensure the histogram has a **0.25-second** boundary and compute the ratio using <code>rate(_bucket{le="0.25"}[5m]) / rate(_count[5m])</code> with appropriate aggregation. A bucket at 0.3 seconds **is not enough** to accurately answer a 0.25-second target.

**Exercise 5 — Finding the bug.** If a dashboard computes <code>avg by (job)(histogram_quantile(...))</code> across replicas, replace it with computing <code>rate</code> per bucket, <code>sum by (job, le)</code>, and then <code>histogram_quantile</code>. Explain that quantiles cannot be summed or averaged like counters.

## 12. Official References

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): classic histogram definition, suffixes, and the relationship between bucket <code>+Inf</code> and count.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket design, mean, Apdex, quantiles, and choosing classic/native.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_quantile</code> and interpolation limits.
- [Prometheus – Understanding metric types](https://prometheus.io/docs/tutorials/understanding_metric_types/): observation and bucket counting examples.

Key takeaway: **classic histogram buckets count cumulatively by threshold; <code>_count</code> counts observations; <code>_sum</code> sums observation values**. When analyzing over time, convert counters to rates using <code>rate</code>. When analyzing across instances, **sum compatible buckets before computing quantiles**. Properly designing bucket boundaries and labels ensures charts, alerts, and TSDB remain both statistically meaningful and operationally cost-effective.
