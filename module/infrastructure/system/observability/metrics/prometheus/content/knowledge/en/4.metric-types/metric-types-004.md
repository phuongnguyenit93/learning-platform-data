# Summary: Client-Computed Quantiles, Sum of Values, and Observation Count

In Prometheus, a **Summary** is a metric type used to record a stream of **observations**, such as request response times, payload sizes, or job processing durations. A Summary usually has **two cumulative counters** and, when supported and configured in the client library, also includes **quantiles computed directly at the application**. Prometheus scrapes those values as ordinary time series, which are then analyzed using PromQL.

A common point of confusion is that **Summary quantiles cannot be summed or averaged across instances to obtain a system-wide quantile**. Conversely, **_sum** and **_count** can be aggregated properly to compute a weighted mean. Distinguishing these two output groups determines how Grafana dashboards, recording/alerting rules, and migrations from Summary to Histogram in multi-replica deployments are designed.

This lesson belongs to the **Metric Types** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting instrumentation, scraping, label design, PromQL, TSDB, cardinality, and alert operations. After this lesson, you should be able to read Summary data, accurately interpret cases with or without quantiles, compute the mean, and recognize when classic/native histograms must be used.

## 1. What Does a Summary Measure?

When an application handles a request, we can record a numeric value:

~~~text
request 1: 0.080 seconds
request 2: 0.120 seconds
request 3: 0.070 seconds
request 4: 0.500 seconds
request 5: 0.230 seconds
~~~

With the 5 observations above:

- **Count:** 5 observations recorded.
- **Sum:** 0.080 + 0.120 + 0.070 + 0.500 + 0.230 = **1.000 seconds**.
- **Mean:** sum / count = **0.200 seconds**.
- **p50 (median):** middle observation after sorting = **0.120 seconds**.
- **p95:** near the upper tail of the distribution, sensitive to slow requests; with few observations, different estimation methods can yield different values.

A Summary lets an application register values via an operation equivalent to **Observe(value)**. Depending on the client library, the Summary maintains counters and a quantile estimation algorithm over a time window. In most latency-measurement scenarios, use **seconds** as the unit and give the metric name the **_seconds** suffix.

~~~mermaid
flowchart LR
    R["Request / task stream"] --> O["Client library: Observe(duration)"]
    O --> C["Increment count and add to sum"]
    O --> Q["Quantile estimator if enabled"]
    C --> M["/metrics endpoint"]
    Q --> M
    P["Prometheus"] -->|"HTTP scrape"| M
    P --> T[("TSDB: float series")]
    T --> G["PromQL / Grafana / rules"]
~~~

Quantiles can be computed inside the application, while **_sum** and **_count** are cumulative totals. Prometheus does not need to know each original request: the information has already been condensed into the quantities published by the Summary.

### 1.1. What Is a Quantile?

For a set of **N** sorted observations in ascending order, the quantile at level **φ** (0 ≤ φ ≤ 1) describes a value threshold around rank **φ × N** in the distribution. For example:

| Quantile | Common Meaning | Related Question |
|---|---|---|
| **φ = 0.50**, p50 | Median | How fast are roughly half of the requests? |
| **φ = 0.90**, p90 | 90th percentile | What experience do most users have? |
| **φ = 0.95**, p95 | 95th percentile | How bad is tail latency? |
| **φ = 0.99**, p99 | 99th percentile | Are very slow requests affecting users? |

With streaming algorithms, quantiles are typically **estimates**, not guaranteed to match the exact quantile computed from a fully stored list of all observations. Furthermore, p95 is not "95% CPU time" or "95% utilization." If the metric measures latency, p95 is a **time threshold** in latency units.

## 2. Time Series Emitted by a Summary

Suppose a Summary has base name **http_request_duration_seconds**, labels **job="api"**, **instance="api-1"**, **route="/checkout"**, and is configured to export p50, p90, and p99. The endpoint might return samples like:

~~~text
# HELP http_request_duration_seconds Time spent processing HTTP requests.
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.5"} 0.080
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.9"} 0.270
http_request_duration_seconds{job="api",instance="api-1",route="/checkout",quantile="0.99"} 0.940
http_request_duration_seconds_sum{job="api",instance="api-1",route="/checkout"} 460.0
http_request_duration_seconds_count{job="api",instance="api-1",route="/checkout"} 2000
~~~

This is an **example scrape payload**; in many deployments **job** and **instance** labels are attached by Prometheus via scrape config rather than emitted directly by the application on the endpoint. Each line above represents **one time series containing floating-point samples**, because the metric name or label set differs. Values are illustrative.

| Series | Value Type | Time Scope | Meaning |
|---|---|---|---|
| **http_request_duration_seconds{quantile="0.5"}** | Float, Gauge-like semantics | Client's quantile calculation window | Estimated median in the application |
| **http_request_duration_seconds{quantile="0.9"}** | Float, Gauge-like semantics | Client's quantile calculation window | Estimated p90 |
| **http_request_duration_seconds{quantile="0.99"}** | Float, Gauge-like semantics | Client's quantile calculation window | Estimated p99 |
| **http_request_duration_seconds_sum** | Cumulative float | Since meter creation/reset | Sum of observed values |
| **http_request_duration_seconds_count** | Cumulative float | Since meter creation/reset | Number of recorded observations |

With **non-negative** observed values, **_sum** behaves like a Counter: it increases over time and can reset after an application restart; **_count** also increases cumulatively and can reset. A quantile is a **fluctuating value** following the observation distribution in the recent window: it can go up or down, so do not use **rate()** as with a Counter.

**Watch the units:** the **_sum** part of a Summary measuring latency in seconds also has seconds as its unit, whereas **rate(_sum[5m])** is total observed seconds per wall-clock second. Dividing by **rate(_count[5m])** (observations/second) yields **seconds/observation**, i.e., mean latency.

### 2.1. Not Every Summary Has a quantile Label

Many libraries support Summary with only **_sum** and **_count**. This is still a valid Summary:

~~~text
# TYPE task_duration_seconds summary
task_duration_seconds_sum 15.6
task_duration_seconds_count 120
~~~

For example, Python's **prometheus_client** provides a Summary that counts/sums, but does not compute and export Summary quantiles the way Go's client library can with **Objectives**. A Summary that does not export quantiles **does not indicate a scrape failure**. Always check the specific library and instrumentation configuration.

Some libraries also export auxiliary series such as **_created**. When estimating cardinality, inspect the actually scraped data rather than assuming there are always exactly two or five time series.

### 2.2. Summary Does Not Have _bucket Series

There are no **http_request_duration_seconds_bucket{le="..."}** series unless the same system separately instruments a **Histogram**. A Summary's **quantile** label is not a classic histogram's **le** label:

- Summary precomputes certain quantiles **in the application**.
- Classic histogram keeps **cumulative bucket counts**, allowing Prometheus to compute quantiles with **histogram_quantile()**.
- Native histogram stores the distribution (count, sum, buckets) inside a histogram sample, rather than one separate float series per bucket.

A client exporting a Summary cannot be turned into a Histogram simply by replacing **quantile** with **le** in PromQL.

## 3. Hands-On Instrumentation with the Go Client Library

The following example uses Go and the Prometheus client library. The Go library supports **Objectives** to select which quantiles to export along with target errors in **φ quantile space**. The program exposes **/metrics** and a simulated **/checkout** endpoint.

~~~go
package main

import (
    "log"
    "net/http"
    "time"

    "github.com/prometheus/client_golang/prometheus"
    "github.com/prometheus/client_golang/prometheus/promhttp"
)

var checkoutDuration = prometheus.NewSummaryVec(
    prometheus.SummaryOpts{
        Name: "checkout_duration_seconds",
        Help: "Duration of checkout requests in seconds.",
        Objectives: map[float64]float64{
            0.50: 0.05,
            0.90: 0.01,
            0.99: 0.001,
        },
        MaxAge:     10 * time.Minute,
        AgeBuckets: 5,
    },
    []string{"route", "result"},
)

func main() {
    prometheus.MustRegister(checkoutDuration)

    http.Handle("/metrics", promhttp.Handler())
    http.HandleFunc("/checkout", func(w http.ResponseWriter, r *http.Request) {
        started := time.Now()
        result := "success"

        // This is a simulation. Real code updates result when handling fails.
        time.Sleep(40 * time.Millisecond)

        checkoutDuration.WithLabelValues("/checkout", result).
            Observe(time.Since(started).Seconds())
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok"))
    })

    log.Fatal(http.ListenAndServe(":8080", nil))
}
~~~

Run inside a test Go module directory with the corresponding dependency:

~~~bash
go mod init summary-demo
go get github.com/prometheus/client_golang/prometheus
go run main.go

# In another terminal:
curl http://localhost:8080/checkout
curl http://localhost:8080/metrics
~~~

If **go.mod** already exists, skip the **go mod init** step. To generate multiple observations, call **/checkout** repeatedly. Quantile values will change based on observed data; when there are too few requests, they may not be representative of p99. In real environments, access to the metrics port should be restricted to the monitoring network.

### 3.1. Meaning of the Three Quantile Settings

~~~go
Objectives: map[float64]float64{
    0.50: 0.05,
    0.90: 0.01,
    0.99: 0.001,
}
~~~

- **0.50: 0.05:** estimate p50 with a target error of ±0.05 in quantile rank, depending on algorithm/library.
- **0.90: 0.01:** estimate p90 with a target error of ±0.01 in rank.
- **0.99: 0.001:** set tighter rank accuracy around p99, which can increase computation cost in the application.

**This is not an error of 0.01 seconds or 1% of the latency value.** In the Go example, a result labeled **quantile="0.9"** may correspond to a true quantile somewhere in **0.89–0.91**, not a maximum latency error of 0.01 seconds. When the tail of the distribution rises sharply, even a small rank error can translate into a large time error.

### 3.2. MaxAge and AgeBuckets Control Only the Quantile Window

~~~go
MaxAge:     10 * time.Minute,
AgeBuckets: 5,
~~~

In the Go library, **MaxAge** sets how long an observation remains relevant to **precomputed quantiles**; **AgeBuckets** divides the window into age buckets so older observations are gradually evicted. This window resembles a sliding window structure, and timing accuracy depends on the implementation.

**MaxAge does not reset _sum and _count every 10 minutes.** Those two series continue accumulating over the metric/process lifecycle, unless reset. Consequently, **quantile="0.99"** and **rate(_sum[5m]) / rate(_count[5m])** use **two different windows and two different statistics**; do not expect them to reflect the exact same set of requests under all conditions.

### 3.3. Labeling Rules

Use labels with bounded value sets, such as **route="/checkout"** and **result="success"|"error"**. If you attach **user_id**, **order_id**, **request_id**, URLs containing IDs, or emails, each new value creates additional series and forces the entire Summary structure to be tracked separately.

In practice, a Summary using **route and result** will produce quantiles for each combination. When comparing error rates or overall latency, understand each group's result; do not directly average the quantiles across groups and call it the overall checkout quantile.

## 4. PromQL on _sum and _count: What Can Be Aggregated

Suppose both checkout instances export **checkout_duration_seconds_sum** and **checkout_duration_seconds_count**, and latency observations are **non-negative**.

### 4.1. Request Rate

Since **_count** is a Counter, query requests/second over 5 minutes:

~~~promql
sum by (route) (
  rate(checkout_duration_seconds_count[5m])
)
~~~

This is the per-second average over the query window, handling Counter resets as supported by **rate()**. It is not the request count at an exact instantaneous point.

To get the estimated request increase over the window, use:

~~~promql
sum by (route) (
  increase(checkout_duration_seconds_count[5m])
)
~~~

If you need an exact integer from an event log, note that **increase()** can return non-integer values because of interpolation/extrapolation to the interval boundaries.

### 4.2. Accurate Mean Latency Across All Instances

Total **_sum** measures total processing time; total **_count** measures request count. When computing per-counter rates first and then summing by route:

~~~promql
sum by (route) (
  rate(checkout_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(checkout_duration_seconds_count[5m])
)
~~~

Both numerator and denominator **must be summed separately before dividing**. The result has units of **seconds/request**. For duration Summaries, with no observations in the window the denominator can be 0; dashboards or alerts must handle zero-traffic cases.

An example of a **weighted mean**:

| Instance | Request Count | Total Latency | Mean Latency |
|---|---:|---:|---:|
| api-1 | 100 | 10 seconds | 0.10 seconds |
| api-2 | 10 | 10 seconds | 1.00 seconds |
| **Whole service** | **110** | **20 seconds** | **≈ 0.182 seconds** |

Averaging the two individual means yields **(0.1 + 1.0) / 2 = 0.55 seconds**, which is wrong because each instance serves different traffic. Computing from **_sum/_count** gives the result properly weighted by observation count.

### 4.3. Inspecting Cumulative Total Usage

~~~promql
checkout_duration_seconds_sum{route="/checkout"}
~~~

This expression shows the cumulative _sum value **per series**, not total processing time over a 5-minute interval. If the goal is processing time within an interval, use **increase()** or **rate()** on the appropriate Counter. Do not manually subtract two points when deployments can cause resets.

**Exception:** A Summary can Observe negative values (for example, sub-zero temperatures). In that case **_sum can decrease**, losing monotonic Counter behavior; **rate(_sum)** is not an appropriate calculation to describe total change under Counter logic. With non-negative durations and sizes, this does not normally occur.

## 5. PromQL on Quantiles: Client-Computed and Non-Aggregatable

For a Summary with exported quantiles, to get p95 **for one instance**:

~~~promql
checkout_duration_seconds{
  route="/checkout",
  quantile="0.95"
}
~~~

This requires the client to be configured to export **0.95**. If only 0.5, 0.9, and 0.99 are configured as in the earlier Go example, then **there is no quantile="0.95" series**. Prometheus does not automatically compute p95 from p90/p99 or _sum/_count.

The expression below can plot p99 per instance:

~~~promql
checkout_duration_seconds{quantile="0.99"}
~~~

And a query selecting one instance:

~~~promql
checkout_duration_seconds{
  instance="api-1:8080",
  quantile="0.99"
}
~~~

Quantile values are **Gauge-like float samples**, so they can be compared against latency thresholds. However, each point in the series is a quantile estimate over a client-managed window, not a single request or a Counter suitable for `rate`.

### 5.1. Do Not Compute Cluster-Wide p95 by Averaging Replica p95s

Suppose there are two instances, each recording 100 requests:

- **api-1:** 95 requests take 0.10 seconds; 5 requests take 10 seconds. The instance's p95 is about **0.10 seconds** by nearest-rank.
- **api-2:** 95 requests take 0.40 seconds; 5 requests take 10 seconds. The instance's p95 is about **0.40 seconds**.
- **Combined 200 requests:** 95 requests at 0.10 seconds, 95 at 0.40 seconds, and 10 at 10 seconds. The value at rank 190/200 is **0.40 seconds**.

The average of the two p95s is **0.25 seconds**, not the system-wide p95 (**0.40 seconds**). This example uses exact quantiles to clarify the math; client streaming estimators also have their own error.

Therefore, the following expressions **do not produce system-wide p95**, even though they are valid PromQL:

~~~promql
# Wrong purpose: average of per-instance p95s
avg(checkout_duration_seconds{quantile="0.95"})

# Wrong purpose: sum of p95 levels
sum(checkout_duration_seconds{quantile="0.95"})
~~~

**max()** across per-instance quantiles can return "the highest p95 among replicas" for diagnostics, yet it is still **not the combined p95 across all requests**. If a chart needs cluster-wide quantiles, choose a Histogram with appropriate buckets or a native histogram during instrumentation.

### 5.2. Other Confusing Operations

- **rate(summary{quantile="0.99"}[5m])** does not measure request rate or latency because quantiles fluctuate up and down and are not Counters.
- **histogram_quantile(0.99, summary{quantile="0.99"})** is inapplicable: Summary quantile series are precomputed numbers, containing neither buckets nor native histograms.
- **avg_over_time(summary{quantile="0.95"}[1h])** averages p95 estimates over time; it is not the p95 of all requests in one hour.
- **sum by (route) (summary{quantile="0.95"})** adds latency thresholds across instances; it does not return a route-wide quantile.
- **rate(_sum[5m])** alone gives total duration/second; it is not the per-request mean without dividing by **rate(_count[5m])**.

## 6. Observation Window and Accuracy: What Summary Cannot Change in PromQL

### 6.1. Quantiles Are Already Windowed at the Application

For instance, **MaxAge=10 minutes** in Go means p99 is estimated from observations in a recent ~10-minute window managed by the client; conversely, **_sum/_count** keep accumulating long-term. Prometheus scraping every 15 seconds merely fetches whatever estimate currently exists at scrape time.

~~~mermaid
flowchart LR
  A["Request latencies in last 10 minutes"] --> B["Streaming algorithm in app"]
  B --> C["Precomputed p50 / p90 / p99"]
  C --> D["Prometheus scrape every 15 seconds"]
  D --> E["Each scrape: float sample"]
  E --> F["Grafana plots over time"]
~~~

If a dashboard selects a "1 hour" range and displays a quantile series, it displays **multiple snapshots of a 10-minute quantile**. That **does not turn those quantiles into a 1-hour p99**. Likewise, changing Grafana's time picker from 10 minutes to 24 hours **does not alter** the quantile calculation window inside the client.

No PromQL query can accurately reconstruct the full request distribution from just a few stored quantiles, sum, and count. If you need flexible windows like 1 minute, 30 minutes, or 6 hours, use a Histogram to compute over appropriate bucket data.

### 6.2. When There Are No New Observations

For a Summary with streaming quantiles, if the window elapses with no new requests, some implementations may emit quantiles as **NaN** or indicate insufficient valid data. Meanwhile, **_count** can still hold the cumulative value from earlier requests.

**Do not conflate two signals**:

- **up=1**: Prometheus successfully scraped the metrics endpoint.
- **rate(summary_count[5m])≈0**: almost no new observations in 5 minutes.
- **quantile is NaN/absent**: distribution data is missing, too sparse, or the client does not export quantiles.
- **low summary quantile**: simply means the estimated quantile was low on a window with matching observations; it does not prove the service is healthy when traffic is 0.

For SLOs, display **traffic and errors** alongside latency. A p99 latency of 0.05 seconds with only 2 requests is not as strong evidence as a similar p99 across millions of requests.

### 6.3. Error in φ Differs from Value Error

Compare two types of error:

- **Summary (e.g., Go Objectives):** target error is usually defined in **quantile rank**. A p95 ±0.01 can correspond to a value lying between the 94th and 96th percentiles of the distribution; if the tail has a large jump, the latency difference can be huge.
- **Classic histogram:** quantiles are computed with **histogram_quantile()**, and error depends on bucket width and placement. Placing many buckets around the SLO threshold controls error on the value axis.
- **Native histogram:** quantiles are also estimated from bucket distributions, often with finer resolution and a different storage structure than classic histograms, depending on the chosen schema.

Therefore, when the goal is "p95 under 300 ms," also examine **tolerance near the 300 ms threshold**. A Summary with a small φ error does not mean a small latency error like 1 ms.

## 7. Summary, Classic Histogram, and Native Histogram: Which to Choose?

| Criterion | Summary with Quantiles | Classic Histogram | Native Histogram |
|---|---|---|---|
| Where quantiles are estimated | Application, before scrape | PromQL, from cumulative buckets | PromQL, from native distribution |
| Can compute arbitrary quantiles post-ingest? | No, only configured levels | Can estimate at arbitrary φ | Can estimate at arbitrary φ |
| Aggregating quantiles across instances | **No** | **Yes**, when buckets are merged properly | **Yes**, when histograms are compatible |
| Has **_sum**, **_count** series | Yes | Yes | Count/sum are part of the native sample; extractable via functions |
| Has **_bucket{le=...}** series | No | Yes | No separate classic bucket series for native |
| Primary error control | Rank error φ and client algorithm | Bucket boundaries | Bucket schema/resolution |
| Quantile window | Chosen in client library | Flexible in PromQL | Flexible in PromQL |
| Application cost | Streaming algorithm and quantile state storage | Mainly incrementing bucket counters | Updating native distribution per schema |
| Typical use case | Local quantiles needing no merge, or count/sum only | Compatibility in environments without native support | Distribution analysis and aggregation on supporting stacks |

Current Prometheus documentation generally prefers **native histograms when the ecosystem fully supports them**, followed by classic histograms for compatibility. Summary remains suitable if you genuinely only need local quantiles over a fixed window, or when a client wants to use the sum/count pair to measure average cost without needing a distribution.

### 7.1. Example Cluster-Wide p95 Query with Histograms

Suppose the same service is instrumented with a **classic histogram** having base name **checkout_duration_seconds**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

With a **native histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_duration_seconds[5m])
  )
)
~~~

In both queries, **rate() is computed before aggregation** to handle Counter resets on each instance. For classic histograms, the **le** label must be preserved when summing buckets so the quantile function knows the boundaries. For native histograms, bucket information lives inside the sample, so there is no **le** label to preserve.

**Do not apply these two queries directly to Summary quantiles**: sharing the same base metric name does not guarantee the same data type. When redesigning instrumentation, avoid registering both a Summary and a Histogram under the same name in the same registry if it causes metric family collisions; define a migration plan and update dashboards/rules.

### 7.2. When Can You Use Summary with Only sum/count?

When the goal is **request rate** or **mean latency**, the **_count/_sum** pair of a Summary suffices for many questions:

~~~promql
# Request rate by service
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)

# Mean latency by service
sum by (service) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (service) (rate(http_request_duration_seconds_count[5m]))
~~~

These calculations still aggregate across instances **if labels and units are consistent**. However, if the SLO targets "95% of requests under 300 ms," **mean latency does not tell you the ratio of requests under 300 ms**. You need a histogram (or a dedicated counter counting requests meeting the threshold) to calculate system-wide SLO compliance.

## 8. Designing Dashboards, Recording Rules, and Alerting Rules

### 8.1. Two-Layer Dashboard Information

A dashboard using a Summary should display:

1. **Quantiles per instance/route** to spot replicas with abnormal tail latency; clearly note that these are client-side quantiles.
2. **Request rate** from **rate(_count[5m])** to identify low or missing traffic.
3. **Aggregated mean latency** from **rate(_sum)/rate(_count)**; do not display an average of replica quantiles as system-wide p95.
4. **Error rate** from a separate Counter by business outcome if evaluating error SLA/SLO.
5. **Scrape health** from **up** and **scrape_duration_seconds** signals to distinguish instrumentation bugs from endpoint failures.

For example, in Grafana, a chart of **checkout_duration_seconds{quantile="0.99"}** may contain multiple lines (per replica/route). Do not label this chart "service-wide p99." When a single service-wide KPI is required, choose an aggregatable metric like a Histogram.

### 8.2. Recording Rules for Mean Latency

A valid recording rule for mean latency by route:

~~~yaml
groups:
  - name: checkout-summary
    interval: 30s
    rules:
      - record: route:checkout_duration_seconds:mean5m
        expr: |
          sum by (route) (
            rate(checkout_duration_seconds_sum[5m])
          )
          /
          sum by (route) (
            rate(checkout_duration_seconds_count[5m])
          )
      - record: route:checkout_requests:rate5m
        expr: |
          sum by (route) (
            rate(checkout_duration_seconds_count[5m])
          )
~~~

Ensure routes have enough traffic for the mean to be meaningful and handle zero denominators. These two recording rules output ordinary floats; **they do not create a new distribution** for PromQL to compute p95.

### 8.3. Alerting on Local Quantiles with Traffic Conditions

Example alert when an instance's p99 exceeds **0.4 seconds** for 5 minutes, while averaging at least 0.1 observations per second over 5 minutes:

~~~yaml
groups:
  - name: checkout-summary-alerts
    rules:
      - alert: CheckoutInstanceHighP99
        expr: |
          (
            checkout_duration_seconds{quantile="0.99"} > 0.4
          )
          and on (job, instance, route, result)
          (
            rate(checkout_duration_seconds_count[5m]) > 0.1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High checkout p99 on an instance"
          description: "p99 value exceeded 0.4 seconds in the client's Summary window."
~~~

**Notes:**

- This alert evaluates **per instance/route/result group**, not a system-wide aggregated p99 SLO.
- Labels inside **on(...)** must match the actual label set. If the exporter/app lacks **result** or has extra labels, adjust the matching rule accordingly.
- The **for: 5m** window is how long an alert condition must hold continuously; it **does not change the client's Summary MaxAge**.
- If the Summary **does not export quantile="0.99"**, the left-hand expression is empty. Verify from the instrumentation source before creating the alert.
- Monitor scrape loss separately (e.g., **up == 0**) and zero-request states, avoiding treating "no quantile" as a fast system.

### 8.4. Caution When Using Quantiles in SLOs

A local Summary alert like the one above is useful for **diagnosing a single replica**. For a multi-replica service with an SLO like "95% of requests in 5 minutes faster than 300 ms," the proper formula usually relies on **total requests meeting threshold / total requests** after summing data across all instances. A classic histogram with a bucket matching 0.3 seconds or a native histogram with suitable resolution makes this calculation possible.

Do not use **max(instance_p95)**, **avg(instance_p95)**, or **sum(instance_p95)** as a service-wide SLO ratio. Even very accurate local quantiles lack the distribution information needed to combine them.

## 9. Cardinality and Cost of Summary

With **Q** exported quantiles, a basic Summary typically generates **Q + 2** time series per label combination: Q quantile series plus one **_sum** and one **_count** series.

Example:

- **8 instances** running the service.
- **6 routes** instrumented.
- **3 results** possible.
- **3 quantiles** configured: p50, p90, p99.

The maximum number of basic Summary series under these assumptions is:

~~~text
8 × 6 × 3 × (3 quantiles + 2 counters)
= 720 time series
~~~

This figure excludes auxiliary metrics like **_created** and is not an actual measurement. If the same metric is exported to two independent Prometheus replicas, each TSDB has its own set of series. Cardinality scales with the number of **label value combinations**, so adding an **order_id** label with millions of values is far more severe than adding a few quantiles.

The cost of a Summary has two parts:

- **In the application:** updating each observation, maintaining the streaming algorithm and quantile window; CPU/RAM can rise with the number of label combinations and required accuracy.
- **In Prometheus:** scraping and ingesting Q+2 float series per combination, plus WAL, index, queries, and retention. Summary quantiles themselves do not add histogram buckets in TSDB.

Design rules:

1. **Choose quantiles purposefully:** do not export dozens of levels if dashboards only look at p50 and p99.
2. **Keep label cardinality bounded:** route templates instead of URLs containing IDs; result from a normalized list.
3. **Avoid splitting by request/user:** use logs/tracing when per-transaction tracing is needed.
4. **Check client version:** some libraries do not export quantiles even when the metric type is Summary; never predict cardinality from the metric type name alone.
5. **Reassess when scaling replicas:** larger instance counts increase cost, yet Summary quantiles still cannot be merged into a service-wide quantile.

## 10. Common Issues When Using Summary

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| Seeing **_sum**, **_count** but no **quantile** | Client does not support quantiles or Objectives not configured | Inspect instrumentation and library; Python Summary typically only exports sum/count |
| P99 in Grafana is **NaN** or missing points | No observations in window, too little data, or client state | Check traffic via **rate(_count)** and scrape health |
| Applying **rate()** to quantile gives weird charts | Quantile is not a Counter | Query quantile directly; rate only applies to _count/_sum appropriately |
| P95 via **avg(instance p95)** disagrees with logs | Averaging quantiles is mathematically invalid | Use classic/native histogram to aggregate properly |
| Cluster-wide mean latency is wrong | Unweighted average of per-instance means | Sum **rate(_sum)**, sum **rate(_count)**, then divide |
| Mean has no data despite successful scrapes | Zero denominator or missing observations | Check **rate(_count)**, series count, and label matching |
| **histogram_quantile()** returns empty on Summary | Summary does not export histogram buckets | Use client-side quantiles; instrument Histogram for aggregated quantiles |
| Changing Grafana time range barely changes p99 | Quantile window is decided by client, not Grafana | Check **MaxAge**; choose Histogram for flexible query windows |
| App CPU/RAM rises when adding quantiles | Streaming algorithm and too many label sets | Reduce quantiles, label cardinality, or change instrumentation strategy |
| Quantiles drop low or become empty after restart | Estimator reset, observation window not yet populated | Compare deployment times with request rate and uptime |
| Rate of **_sum** is negative/unreasonable | Negative observations or counter reset/calculation bug | Check data semantics, resets, and appropriate PromQL function |
| Same job has both Summary and different Histogram format | Dashboard/rules using wrong metric family | Check actual exposition format and migrate queries gradually |

**Effective diagnostic workflow:** open the **/metrics** endpoint or query Prometheus directly to identify actual series names; check **up**, label sets, **_count**, **_sum**, and quantiles; read client library configuration; verify PromQL; then inspect dashboards and recording/alerting rules. If a Summary has sum/count without quantiles, that can be completely valid by design.

## 11. Practice Lab: Designing a Summary for a Multi-Replica API

**Context:** the checkout service has three replicas and one **/checkout** endpoint. Observability requirements:

- Know service-wide requests/second and mean latency.
- Know local p99 of each replica over roughly a 10-minute window.
- Alert when one replica has high latency with sufficiently high traffic.
- Prevent series count explosion as users grow.

### 11.1. Setup and Scrape

1. Create a Go Summary as in section 3 with **Objectives** for p50, p90, p99 and labels **route**, **result**.
2. Run the app on three replicas, each with its own HTTP metrics endpoint. Set route using the normalized template **/checkout**.
3. Configure Prometheus to scrape the endpoints on a schedule:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout_api
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
          - checkout-3:8080
        labels:
          service: checkout
          environment: lab
~~~

These hostnames are illustrative and must resolve in your test network. Ensure **/metrics** responds validly before analyzing PromQL.

### 11.2. Run Queries

**a. View local quantiles:**

~~~promql
checkout_duration_seconds{job="checkout_api"}
~~~

**b. View p99 per instance:**

~~~promql
checkout_duration_seconds{
  job="checkout_api",
  quantile="0.99"
}
~~~

**c. Compute service-wide request rate:**

~~~promql
sum(rate(checkout_duration_seconds_count{job="checkout_api"}[5m]))
~~~

**d. Compute service-wide mean latency:**

~~~promql
sum(rate(checkout_duration_seconds_sum{job="checkout_api"}[5m]))
/
sum(rate(checkout_duration_seconds_count{job="checkout_api"}[5m]))
~~~

**e. Monitor scrape loss:**

~~~promql
up{job="checkout_api"} == 0
~~~

**f. Deliberately test an incorrect calculation to observe:**

~~~promql
avg(checkout_duration_seconds{job="checkout_api",quantile="0.99"})
~~~

Explain why expression **f** only returns **the average of local p99s**, not the p99 of all requests combined. Try replacing with **max()** and explain why "the highest p99 of three replicas" still differs from service-wide p99.

### 11.3. Test Operational Scenarios

- **Increase latency on one replica:** add sleep time on one instance; observe local p99 and service-wide mean. The mean may change less because the remaining replicas handle many fast requests.
- **Drop traffic:** stop calling **/checkout** long enough; verify **_count** stays unchanged, **rate(_count)** approaches 0, while quantile may become NaN/missing depending on implementation.
- **Test a bad label in the lab environment:** suppose you add **request_id** to each observation, estimate the resulting series count, and explain why it must not be deployed.
- **Change Grafana time range:** from 15 minutes to 24 hours; note that p99 still reflects the client's calculation window at each scrape time.
- **Shift SLO requirement to cluster-wide:** propose classic or native histogram, select appropriate buckets/resolution, and rewrite the query replacing averaged p99.

### 11.4. Self-Assessment Questions and Answers

**Question 1:** Is a Summary that does not export **{quantile="0.95"}** but has **_sum** and **_count** broken?

**Answer:** Not necessarily. The client may not support or have quantiles configured. A Summary with only sum/count is still valid.

**Question 2:** Does **_sum = 100 seconds** and **_count = 200** mean the last 5-minute mean is 0.5 seconds?

**Answer:** No. That is the cumulative mean since the counters were created/reset. For a 5-minute mean, take rate or increase of both _sum and _count over a 5-minute window and divide.

**Question 3:** Two instances have p95s of 0.1 and 0.5 seconds respectively; is the service-wide p95 equal to 0.3 seconds?

**Answer:** Not enough data to determine. You cannot compute the quantile of the union of two distributions from two local quantiles alone.

**Question 4:** Can you use **histogram_quantile(0.95, summary_metric)**?

**Answer:** Not properly. Summary quantiles are already floats and do not carry histogram buckets. Use a Histogram if you need histogram_quantile.

**Question 5:** Does **MaxAge=10 minutes** reset **_count** to 0 after 10 minutes?

**Answer:** No. MaxAge applies to streaming quantiles per library, whereas _count/_sum are cumulative counters aside from resets.

**Question 6:** If the SLO requires "95% of requests under 300 ms system-wide," which Summary should be used?

**Answer:** A per-instance Summary is insufficient for a cluster-wide ratio. Choose a Histogram that can aggregate across instances (native histogram if supported, or a classic bucket matching the threshold) or a dedicated Counter counting requests meeting the threshold.

**Completion criteria:** accurately explain **_sum**, **_count**, and **{quantile}** series; distinguish the quantile window from the PromQL window; correctly compute cluster-wide request rate and mean; never sum/average quantiles to obtain cluster-wide p99; control cardinality and choose Histogram when an aggregated SLO is needed.

## Takeaways

- **Summary** measures observations. It always includes **_count** and **_sum** in standard formats; quantiles are exported **only when supported/configured in the client**.
- **Summary quantiles are computed in the application** over a client-managed window. Prometheus scrapes precomputed float values.
- **_count** is a Counter; **_sum** behaves like a Counter for non-negative observations. You can aggregate **rate(_sum) / rate(_count)** across instances to compute the mean.
- **Quantiles cannot be summed or averaged into a service-wide quantile**. Do not use **histogram_quantile()** directly on Summary quantiles.
- **The client's MaxAge window is independent of [5m] in PromQL and Grafana's time range**. You cannot reconstruct a distribution from a few recorded quantiles.
- **Choose Histogram when you need quantiles/SLOs across multiple replicas and flexible query windows**; continue controlling labels, scrape frequency, and client/TSDB costs.

## References

- [Prometheus – Metric types: Summary](https://prometheus.io/docs/concepts/metric_types/): Summary mechanics and the three exported series kinds.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): quantiles, errors, multi-instance aggregation, and metric type selection.
- [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_quantile, and vector functions.
- [Prometheus – Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): client library requirements for Summary and optional quantiles.
- [Prometheus Go client – SummaryOpts](https://pkg.go.dev/github.com/prometheus/client_golang/prometheus#SummaryOpts): Objectives, MaxAge, AgeBuckets, and corresponding settings.
- [Prometheus – Recording rules](https://prometheus.io/docs/practices/rules/): aggregating ratios and recording rule naming practices.
