# quantile Over Current Samples and How It Differs from Latency Quantiles

## 1. Why Can the Same p95 Measure Two Completely Different Things?

In Prometheus, a query containing `0.95` does not necessarily measure **p95 latency**. Consider a Java/Spring Boot service running 10 Pods. You want to know how long 95% of HTTP requests take to complete and come across:

~~~promql
quantile(0.95, http_server_requests_seconds_count)
~~~

The query runs cleanly, yet it computes the quantile **across the request Counter values of multiple current time series**. The result has units of *cumulative requests*, not seconds, and cannot be p95 processing duration.

Even if each Pod emits its own precomputed p95 metric, `quantile(0.95, per_pod_latency_p95)` still computes only the **quantile of the per-Pod p95 set across Pods**, not the p95 across **all requests**: Pods serve different traffic volumes, yet each Pod contributes just one value.

This lesson belongs to the **Aggregations** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, along the Prometheus operational path from scraping, discovery, relabeling, PromQL, and label design to recording/alerting rules, TSDB storage, Grafana, and cardinality optimization.

Three operations must be kept distinct:

| Calculation | Set of values ranked | Typical question |
| --- | --- | --- |
| `quantile(φ, v)` | **Float samples in an instant vector** at a single evaluation timestamp | P95 of in-flight requests **across Pods** right now? |
| `quantile_over_time(φ, range-vector)` | Samples over time **within each series** | P95 load of each node over one hour? |
| `histogram_quantile(φ, ...)` | **Observations** recorded by a histogram across buckets/distributions | P95 latency **of all HTTP requests** over 5 minutes? |

### Learning Objectives

1. Explain the `quantile` aggregation operator and its instant-vector input type.
2. Compute median, p90, and p95 on a set of floats via sorting and interpolation.
3. Use `by(...)` and `without(...)` to choose the right grouping labels.
4. Distinguish the **across multiple series at one timestamp** axis from the **across multiple samples of one series over time** axis.
5. Write accurate HTTP p95 latency queries from classic and native histograms.
6. Understand why you cannot average or take quantiles over per-Pod Summary p95 values.
7. Handle missing data, small sample counts, `NaN`, and native histogram samples.
8. Design dashboards, recording rules, alerting rules, and cardinality checks using accurate units.

## 2. Instant Vector: Each Series Contributes One Sample

Suppose at 10:00 we have the Gauges:

~~~text
http_inflight_requests{service="checkout",instance="pod-a"} 10
http_inflight_requests{service="checkout",instance="pod-b"} 20
http_inflight_requests{service="checkout",instance="pod-c"} 30
http_inflight_requests{service="checkout",instance="pod-d"} 40
http_inflight_requests{service="checkout",instance="pod-e"} 200
~~~

These are five **float samples** from five different series at one *evaluation time*. `http_inflight_requests` measures how many requests each Pod is currently handling.

When PromQL evaluates:

~~~promql
quantile(0.95, http_inflight_requests{service="checkout"})
~~~

it reads the **five values 10, 20, 30, 40, 200**—it does not read every request from the entire day or prior scrapes.

Conceptual diagram:

~~~mermaid
flowchart TB
    A["Instant vector at T: 5 Pods<br/>one float sample per Pod"] --> B["quantile(0.95, v)"]
    B --> C["P95 across the 5 current in-flight counts"]
    D["Thousands of individual request durations<br/>in a 5-minute window"] --> E["Classic / native histogram"]
    E --> F["rate then sum by service"]
    F --> G["histogram_quantile(0.95, ...)"]
    G --> H["Service-wide P95 request latency"]
~~~

**The unit of the input dictates the unit of the output:** if the samples are in-flight requests, the result is in-flight requests per Pod, not latency seconds.

## 3. Syntax of the `quantile` Aggregation Operator

### 3.1. Forms

~~~promql
# P95 across all present float samples of the metric.
quantile(0.95, http_inflight_requests)

# P95 separately per service.
quantile by (service) (
  0.95,
  http_inflight_requests
)

# P95 separately by cluster and service.
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)

# Drop instance and pod from grouping key, keep remaining labels.
quantile without (instance, pod) (
  0.95,
  http_inflight_requests
)
~~~

Here `φ` (phi) is the quantile fraction typically from 0 to 1, and `v` is an instant vector. Each group defined by `by`/`without` yields one output sample.

| φ | Call | Meaning on group values |
| ---: | --- | --- |
| 0 | `quantile(0, v)` | Minimum value |
| 0.5 | `quantile(0.5, v)` | Median |
| 0.9 | `quantile(0.9, v)` | P90 |
| 0.95 | `quantile(0.95, v)` | P95 |
| 0.99 | `quantile(0.99, v)` | P99 |
| 1 | `quantile(1, v)` | Maximum value |

### 3.2. Hand-Calculating Median and p95

Given the five sorted numbers:

~~~text
10, 20, 30, 40, 200
~~~

Prometheus interpolates across float samples using the position:

~~~text
rank = φ × (N - 1)
N = number of float samples in the group
~~~

With `N=5` and `φ=0.5`, rank is 2 (0-indexed), so the median is **30**.

With `φ=0.95`, rank is 3.8, lying between index 3 (**40**) and index 4 (**200**):

~~~text
p95 = 40 + 0.8 × (200 - 40) = 168
~~~

Hence:

~~~promql
quantile(0.5, http_inflight_requests{service="checkout"})
# => 30

quantile(0.95, http_inflight_requests{service="checkout"})
# => 168
~~~

Values after `# =>` are **hypothetical results on the dataset above**, not live numbers from a cluster.

**Proper interpretation:** the p95 of in-flight requests **across Pods** in this dataset is 168. Never write "95% of requests completed under 168ms", because this is not a latency measurement.

### 3.3. Comparing `sum`, `avg`, `max`, and `quantile`

| Aggregation | Result on 10,20,30,40,200 | Question |
| --- | ---: | --- |
| `sum(v)` | 300 | Total requests currently in flight? |
| `avg(v)` | 60 | Mean in-flight requests per Pod? |
| `max(v)` | 200 | How many is the busiest Pod handling? |
| `quantile(0.5,v)` | 30 | Median load across Pods? |
| `quantile(0.95,v)` | 168 | P95 load across Pods? |

Each operator serves a distinct purpose. Use `quantile` to characterize load across many instances, `max`/`topk` to find outliers, and `sum` when total load is needed.

## 4. `by` and `without` Change the Meaning of the Quantile

### 4.1. Grouping by Service

Suppose the dataset contains two services:

~~~text
http_inflight_requests{cluster="prod",service="checkout",instance="a"} 10
http_inflight_requests{cluster="prod",service="checkout",instance="b"} 20
http_inflight_requests{cluster="prod",service="checkout",instance="c"} 30
http_inflight_requests{cluster="prod",service="payment",instance="p1"} 3
http_inflight_requests{cluster="prod",service="payment",instance="p2"} 7
http_inflight_requests{cluster="prod",service="payment",instance="p3"} 11
~~~

The query:

~~~promql
quantile(0.95, http_inflight_requests{cluster="prod"})
~~~

merges both `checkout` and `payment` into **one group**, producing a single quantile across all six samples.

To get two separate results:

~~~promql
quantile by (service) (
  0.95,
  http_inflight_requests{cluster="prod"}
)
~~~

Across multiple clusters:

~~~promql
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)
~~~

Including `cluster` prevents mixing two separate systems that share a service name.

### 4.2. `without(instance)` Is Not Always Equivalent to `by(service)`

`without(instance)` removes one label from the grouping key while **retaining every other label**, such as `cluster`, `namespace`, `version`, `uri`, or `pod` if present.

Different `version` labels create separate per-version p95s; a `uri` label carrying IDs creates countless groups. When you want exactly one p95 per service/cluster, prefer:

~~~promql
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)
~~~

Note: aggregation results drop individual Pod labels once grouped by service. To see **which Pod** has the highest load, use `topk(5,http_inflight_requests)` or inspect series before aggregation.

## 5. Computed Over Current Samples, Not Automatically Looking Back 5 Minutes

### 5.1. Instant Query vs. Range Query

In an instant query at T=10:00:

~~~promql
quantile by (service) (
  0.95,
  node_load1
)
~~~

each node contributes **one current sample**. In a range query—such as Grafana's "Last 6 hours"—Prometheus re-evaluates the same expression at every step:

~~~text
09:00: quantile across nodes at step 09:00
09:01: quantile across nodes at step 09:01
09:02: quantile across nodes at step 09:02
...
10:00: quantile across nodes at step 10:00
~~~

A time-series graph of across-nodes p95 **is not** the p95 of all `node_load1` values over six hours.

An instant selector uses the most recent valid sample within lookback/staleness; Pods lacking a sample at step T are excluded. This can cause p95 to drop artificially if an overloaded Pod stops emitting telemetry.

### 5.2. Cumulative Counters Must Go Through `rate()`

Semantically wrong if you want throughput:

~~~promql
quantile(0.95, http_requests_total)
~~~

Cumulative Counters vary by process uptime, resets, and long-term traffic; the p95 of a raw Counter is neither p95 request rate nor p95 latency.

For p95 **throughput across instances** in a service:

~~~promql
quantile by (service) (
  0.95,
  sum by (service, instance) (
    rate(http_requests_total[5m])
  )
)
~~~

Why `sum by(service,instance)`? If `http_requests_total` has `status`, `method`, and `uri` labels, `rate(...)` produces multiple samples per instance. You must sum them into **one req/s value per instance** before taking the quantile across instances.

After the query, the result has units of **requests/s per instance**, not latency seconds.

## 6. `quantile_over_time()`: Each Series's Time Axis

### 6.1. Syntax and Semantics

~~~promql
quantile_over_time(
  0.95,
  node_load1{job="node"}[1h]
)
~~~

This function takes a **range vector** containing samples over time. Each node has its own series, and the result is normally **one sample per node**: the 95th percentile of its load samples over one hour.

| Question | Query |
| --- | --- |
| P95 load **across all nodes right now**? | `quantile(0.95,node_load1)` |
| P95 load **across nodes in each cluster right now**? | `quantile by(cluster)(0.95,node_load1)` |
| P95 load **over time for each node** in 1h? | `quantile_over_time(0.95,node_load1[1h])` |
| P95 of **those per-node time-window p95s** across nodes? | `quantile(0.95,quantile_over_time(0.95,node_load1[1h]))` |

The last expression is a **quantile of quantile results**, not a pooled quantile of all samples.

### 6.2. Hand-Calculation Example

Given five Gauge samples for node A:

~~~text
09:10  node_load1=0.1
09:20  node_load1=0.2
09:30  node_load1=0.3
09:40  node_load1=0.4
09:50  node_load1=2.0
~~~

At 10:00:

~~~promql
quantile_over_time(0.5, node_load1{instance="node-a"}[1h])
# => 0.3
~~~

And:

~~~promql
quantile_over_time(0.95, node_load1{instance="node-a"}[1h])
# => 0.4 + 0.8 × (2.0 - 0.4) = 1.68
~~~

This is the quantile of **scraped load values**, not the p95 request processing time on node A.

### 6.3. Uneven Scrapes and Subqueries

`quantile_over_time` weights **by sample count**, not by time duration between samples. If the first half-hour has 120 scrapes and the second has 30, the first half carries four times the weight. Therefore do not assume the result means "95% of the time" if sampling frequency varies.

For a quantile over time of `rate(...)` values:

~~~promql
quantile_over_time(
  0.95,
  (rate(http_requests_total[5m]))[1h:1m]
)
~~~

The `[1h:1m]` subquery evaluates `rate` every minute for an hour, then takes the quantile of those **per-step throughput values**. It is still not request latency p95.

## 7. **Request Latency** P95 Must Come from an Observation Distribution

Suppose an application handled 10,000 requests in the last 5 minutes. P95 latency means roughly **95% of requests completed within at most the p95 duration**.

Individual requests are the unit of observation; a Pod serving 9,990 requests must outweigh a Pod serving 10 requests. Using `quantile(...)` over one value per Pod gives both Pods equal weight regardless of traffic.

### 7.1. What Does a Classic Histogram Store?

A classic histogram `http_request_duration_seconds` has the shape:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="1"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"} ...

http_request_duration_seconds_sum{service="checkout",instance="a"} ...
http_request_duration_seconds_count{service="checkout",instance="a"} ...
~~~

The `...` placeholders are **abbreviations**, not exposition text to paste into an endpoint.

- `_bucket{le="0.1"}`: Counter tracking requests with duration **≤0.1 seconds**.
- `_bucket{le="0.3"}`: Counter tracking requests with duration **≤0.3 seconds**.
- `_bucket{le="+Inf"}`: Counter tracking **all observed requests**.
- `_sum`: cumulative sum of durations.
- `_count`: cumulative observation count.

Buckets are **cumulative**, not raw individual duration samples. Never pass `_bucket` into `quantile(0.95, ..._bucket)` to compute p95 latency.

### 7.2. Correct Query: Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Steps:

1. `rate(..._bucket[5m])` computes growth rate of each **bucket Counter** per series/instance, handling restarts/resets.
2. `sum by(service,le)` sums matching buckets across all instances, preserving `le` so bucket boundaries remain intact.
3. `histogram_quantile(0.95,...)` estimates p95 **over the pooled distribution** of requests in the window.

The result is in **seconds**. With Spring Boot/Micrometer, the metric may be named `http_server_requests_seconds_bucket`; inspect `/actuator/prometheus` before plugging names into queries.

### 7.3. P95 by HTTP Route

When a `uri` label normalized to route templates is available:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout",
      uri!=""
    }[5m])
  )
)
~~~

The result is one p95 duration per `service,uri`. Never put `uri="/orders/12345"` with per-request IDs into a label: `buckets × routes` causes massive cardinality. Prefer `uri="/orders/{orderId}"`.

### 7.4. `rate` Must Come Before `sum`, and `le` Must Be Kept

Wrong if looking for p95 over the last 5 minutes rather than **cumulative Counters since process startup**:

~~~promql
# Wrong intent when you want p95 over 5 minutes:
histogram_quantile(
  0.95,
  sum by (service, le) (
    http_request_duration_seconds_bucket
  )
)
~~~

Also structurally broken for classic histograms if `le` is dropped:

~~~promql
# Wrong: loses bucket boundaries.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

For Counters, **rate before sum** lets Prometheus detect resets per instance. Summing Counters before taking `rate` lets other instances mask a reset.

## 8. Native Histograms: Same Goal, Different Aggregation

Native histograms store observation distributions inside **histogram samples** rather than separate float `_bucket` series.

For a native histogram named `http_request_duration_seconds`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

| Feature | Classic histogram | Native histogram |
| --- | --- | --- |
| Input to `histogram_quantile` | Float samples of `_bucket` | Histogram samples |
| Example metric | `http_request_duration_seconds_bucket` | `http_request_duration_seconds` |
| Keep `le` when aggregating? | **Yes**: `sum by(service,le)` | **No**: `sum by(service)` |
| Output | Estimated quantile of request duration | Estimated quantile of request duration |
| Cost/accuracy | Depends on bucket boundaries and series count | Depends on bucket schema; improves ingest/transport |

Do not use:

~~~promql
quantile(0.95, http_request_duration_seconds)
~~~

to compute directly from native histogram samples. The `quantile` operator processes only **float samples**, ignoring histogram samples and possibly emitting an info-level annotation. Always use `histogram_quantile()` on properly typed distribution data.

Different native histogram schemas can be reconciled by Prometheus into a compatible layout; when they cannot be merged, groups may be dropped with annotations. Inspect query notices rather than silently accepting No data.

## 9. Why Can't Per-Pod p95 Values Be Aggregated into Service-Wide p95?

### 9.1. Example of Two Pods with Very Different Weights

| Pod | Requests in 5m | Actual request durations | Pod P95 |
| --- | ---: | --- | ---: |
| A | 10,000 | All requests 0.1s | 0.1s |
| B | 10 | All requests 1.0s | 1.0s |

Suppose the application exposes:

~~~text
request_latency_p95_seconds{service="checkout",instance="A"} 0.1
request_latency_p95_seconds{service="checkout",instance="B"} 1.0
~~~

Running:

~~~promql
quantile by (service) (
  0.95,
  request_latency_p95_seconds
)
~~~

makes Prometheus take the p95 of **two numbers 0.1 and 1.0**:

~~~text
0.1 + 0.95 × (1.0 - 0.1) = 0.955 seconds
~~~

This is the **p95 of two per-Pod p95 values**, not the p95 of 10,010 requests.

In the real request distribution, **10,000/10,010 ≈ 99.9% of requests** took 0.1 seconds. Hence the true service-wide p95 in this example is **0.1 seconds**, not 0.955 seconds.

### 9.2. Averaging p95s Is Also Wrong

~~~promql
avg by (service) (request_latency_p95_seconds)
~~~

gives `(0.1+1.0)/2 = 0.55` seconds—still not the service-wide p95.

Even if both Pods served identical request counts, **knowing only each Pod's p95 is insufficient** to reconstruct the p95 of the combined distribution. Precomputed quantiles do not retain full distribution structure.

### 9.3. Summary Quantiles

A Summary may expose:

~~~text
rpc_request_duration_seconds{quantile="0.5",instance="a"} 0.09
rpc_request_duration_seconds{quantile="0.95",instance="a"} 0.20
rpc_request_duration_seconds{quantile="0.95",instance="b"} 0.80
~~~

These quantiles are precomputed client-side, often with custom sliding windows and algorithms. Neither of the following gives service-wide p95 latency:

~~~promql
avg by (service) (
  rpc_request_duration_seconds{quantile="0.95"}
)

quantile by (service) (
  0.95,
  rpc_request_duration_seconds{quantile="0.95"}
)
~~~

However, if the Summary exposes `_sum` and `_count`, those two Counters can compute **mean duration** via:

~~~promql
sum by (service) (
  rate(rpc_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(rpc_request_duration_seconds_count[5m])
)
~~~

Mean is not p95. For service-wide request p95, prefer histograms or an aggregatable distribution mechanism.

## 10. Computing p95 from Buckets with a Numeric Example

Suppose after pooling all Pods of `checkout`, bucket counts in a window equal:

| `le` boundary | Requests with duration ≤ le |
| --- | ---: |
| 0.1 s | 800 |
| 0.3 s | 950 |
| 1.0 s | 990 |
| +Inf | 1,000 |

Out of 1,000 requests, the p95 rank is the **950th** observation. The `le="0.3"` bucket contains 950 cumulative observations, so the estimated 95th percentile lands right around the **0.3 second** boundary.

When a quantile falls between two boundaries, classic histograms **linearly interpolate within the bucket**. Because individual request durations are unknown inside a bucket, p95 is an **estimate dependent on bucket choice**.

- Buckets too wide: p95 becomes imprecise.
- Too many buckets: inflates series count and ingest/query cost.
- Place boundaries around **critical SLO thresholds**, such as 0.1s, 0.3s, 0.5s, or 1s depending on the system.
- Classic histograms require the top `le="+Inf"` bucket.

If an SLO requires at least 95% of requests ≤300ms and an exact `le="0.3"` bucket exists, you can measure the **threshold compliance ratio** directly:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

This differs from p95: it returns the fraction of observations ≤0.3 seconds. If no 0.3-second bucket is instrumented, do not use this selector assuming exact results.

## 11. NaN, Missing Data, and Small Sample Sets

### 11.1. Histogram Samples Are Ignored by `quantile`

The `quantile` aggregation operator works on **float samples**. Native histogram samples in the input vector are ignored, usually accompanied by an info-level annotation. If you see fewer groups than expected, check **sample types** alongside labels and scrapes.

For histogram latency distributions, use `histogram_quantile()` instead of `quantile()`.

### 11.2. Behavior of `NaN` and Out-of-Range φ

PromQL treats `NaN` as the **smallest value** during sorting for the `quantile` aggregation. This can yield surprising results when broken samples appear.

| φ | Behavior |
| --- | --- |
| NaN | Result is NaN |
| Less than 0 | Result is `-Inf` |
| Greater than 1 | Result is `+Inf` |
| 0 to 1 | Quantile among float values |

Do not treat `-Inf/+Inf/NaN` as normal or silently replace them with 0. They often signal bad configuration or corrupted input data.

### 11.3. An Overloaded Pod Vanishing Causes a Fake Drop in p95

The earlier dataset had `10,20,30,40,200` → p95 **168**. If the Pod at 200 drops out of service discovery, remaining samples are `10,20,30,40`.

Then:

~~~text
rank = 0.95 × (4 - 1) = 2.85
p95 = 30 + 0.85 × (40 - 30) = 38.5
~~~

P95 plunges from 168 to 38.5 even though the failing Pod merely **lost telemetry**, not because the system improved.

Dashboards should display side by side:

~~~promql
quantile by (service) (0.95, http_inflight_requests)
~~~

~~~promql
count by (service) (http_inflight_requests)
~~~

and verify expected Pod/target counts. If a metric has multiple series per instance, `count` on that metric **does not equal Pod count**; count distinct instance identities separately or use a per-target metric.

### 11.4. P95 on Two or Three Samples Is Very Sensitive to Outliers

With one Pod, `quantile(0.95, v)` returns that Pod's exact value. With two Pods, it interpolates between the two numbers. Syntactically valid, yet statistically weak compared to analyzing hundreds of instances.

A latency p95 from a histogram observing thousands of requests is **different** because the observed items are requests, not Pods.

## 12. Putting It into Grafana Dashboards and Recording Rules

### 12.1. Four Clearly Named Panels

| Panel | Main PromQL | Unit |
| --- | --- | --- |
| "P95 in-flight **across Pods**" | `quantile by(service)(0.95,http_inflight_requests)` | In-flight requests |
| "P95 throughput **per Pod**" | `quantile by(service)(0.95,sum by(service,instance)(rate(http_requests_total[5m])))` | req/s |
| "HTTP request latency **p95 / 5m**" | `histogram_quantile(0.95,sum by(service,le)(rate(http_server_requests_seconds_bucket[5m])))` | Seconds (can display ms) |
| "P95 node load **within 1h**" | `quantile_over_time(0.95,node_load1[1h])` | Load |

In Grafana, set panel units consistent with the metric. If a query returns seconds and the panel selects `ms`, the UI converts display units automatically; do not multiply by 1000 twice. Pick legends matching the surviving labels after aggregation.

**Verification workflow:** run expressions in Prometheus in Table view, check metric name/labels/units, and only then design panels and titles. A panel titled "p95" without stating **p95 of what** invites misinterpretation.

### 12.2. Illustrative Recording Rules

~~~yaml
groups:
  - name: checkout-quantiles
    interval: 30s
    rules:
      - record: service:http_inflight_requests:quantile95
        expr: |
          quantile by (service) (
            0.95,
            http_inflight_requests{job="checkout"}
          )

      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout"
              }[5m])
            )
          )
~~~

Recording rule metric names must state **both unit and measurement**. Both above are 95th percentiles, yet the first is across-Pod in-flight requests and the second is histogram request duration p95.

Recording rules reduce repeated expensive queries, yet create new series; they **do not fix cardinality** of raw scraped series.

## 13. Alerting: Latency Thresholds and Minimum Traffic Conditions

### 13.1. Alert on p95 Latency >500ms

~~~yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - alert: CheckoutLatencyP95TooHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout"
              }[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 duration of {{ $labels.service }} exceeds 500 ms"
          description: "Estimated p95 latency exceeded 0.5 seconds for 10 minutes."
~~~

This is a **filter expression**: it keeps only services whose p95 exceeds 0.5 seconds. Avoid using `> bool 0.5` directly as an alert expression, because samples with value 0 still stay in the result and can trigger false alerts.

### 13.2. Evaluate Only When Traffic Is Sufficient

For services with very low traffic, estimated quantiles can swing wildly. You can add an illustrative traffic gate:

~~~promql
(
  histogram_quantile(
    0.95,
    sum by (service, le) (
      rate(http_server_requests_seconds_bucket{job="checkout"}[5m])
    )
  ) > 0.5
)
and on(service)
(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="checkout"}[5m])
  ) > 1
)
~~~

The right-hand side requires average traffic **above one request/s** over 5 minutes. This is an illustrative threshold; operational thresholds must reflect SLOs, real traffic, and bucket design.

**Missing data signal:** if the histogram vanishes completely, the p95 expression has no samples to compare. Create dedicated alerts for scrape failures or missing metrics rather than equating "no high p95" with a healthy service.

## 14. Histograms and Cardinality Cost

With classic histograms, bucket series count is roughly:

~~~text
Pods × route templates × status codes × methods × buckets
~~~

For example:

~~~text
12 Pods × 25 routes × 5 statuses × 4 methods × 12 buckets
= 72,000 bucket series
~~~

That excludes `_sum`, `_count`, and other labels such as region/cluster. If `uri` holds per-request IDs rather than route templates, route labels can grow unboundedly, rapidly driving up TSDB, WAL, remote write, and query costs.

Guidelines:

1. Normalize `uri` to route templates, e.g., `/orders/{orderId}`.
2. Enable histograms only on meters/endpoints with SLI/SLO value.
3. Choose bucket boundaries concentrated around reporting thresholds.
4. Never attach `user_id`, `request_id`, raw URLs, or dynamic UUIDs as labels.
5. Do not expect `quantile by(service)` to erase ingest cost of source series.
6. Monitor `prometheus_tsdb_head_series`, query latency, and remote write.
7. Scope queries by job/service/cluster and consider recording rules.

## 15. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| P95 latency uses `quantile(..._count)` | Taking quantile of Counter values | Use duration histogram and `histogram_quantile` |
| P95 latency uses `avg(p95_by_pod)` | Precomputed quantiles cannot be averaged | Aggregate histograms before computing quantile |
| Uses `quantile(0.95,p95_by_pod)` for whole service | Equal weight per Pod | Compute over pooled distribution of all requests |
| P95 throughput labeled in milliseconds | `rate(requests_total)` returns req/s | Fix query or panel title/unit |
| `histogram_quantile` returns empty | Missing histogram, wrong metric name, broken samples/buckets | Inspect `/metrics` or `/actuator/prometheus` |
| Classic histogram returns NaN | Missing `+Inf` bucket, zero observations, or missing buckets | Verify bucket schema and data |
| Dropped `le` label | `sum by(service)` merged bucket boundaries | Use `sum by(service,le)` |
| Very noisy p95 | Low traffic, short window, coarse buckets | Add traffic guard and tune window |
| Across-Pod p95 drops suddenly | High-load Pod lost telemetry | Check `up`, sources, and expected replicas |
| `quantile` ignores native histogram | Operator handles float samples only | Use `histogram_quantile` on native histograms |
| Strange quantile due to NaN | NaN sorts smallest in `quantile` operator | Investigate input samples and annotations |
| Two clusters merged together | Missing `cluster` in `by` key | Use `by(cluster,service)` |
| Too many lines on panel | `uri`/instance/status remained in output | Refine grouping to match the question |
| Too many histogram series | High `buckets × routes × labels` cardinality | Limit buckets and labels in application |
| `quantile_over_time` called p95 latency | Computes over each series's scrape samples | Use request-observation histograms |
| Alert silent when whole metric vanishes | No series to compare against threshold | Add separate no-data / missing-target alert |
| Summed Counters before `rate` | Loses per-instance reset detection | Use `rate()` before `sum()` |

## 16. Practice Exercises with Answers

### Exercise 1 — Hand-Calculate Quantiles

Given `work_queue_depth` across five instances with values `10, 20, 30, 40, 200`. Compute:

~~~promql
quantile(0.5, work_queue_depth)
quantile(0.95, work_queue_depth)
~~~

**Answer:** median = 30, p95 = 168. Units remain queue depth, not latency.

### Exercise 2 — Pick the Time Axis

To know "the 95th percentile of load samples on node A over one hour", which expression should you pick?

A. `quantile(0.95,node_load1)`

B. `quantile_over_time(0.95,node_load1{instance="node-a"}[1h])`

**Answer:** B. A measures across nodes at one timestamp; B measures samples in the window of one node.

### Exercise 3 — Service-Wide P95 Duration

A classic histogram has labels `service,instance,le`, named `http_request_duration_seconds_bucket`. Write a 5-minute p95 query.

**Answer:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### Exercise 4 — Error of Per-Pod p95

Pod A handles 10,000 requests, all 0.1s; Pod B handles 10 requests, all 1s. Distinguish:
- What is the p95 of the two Pod p95 values?
- What is the p95 of all 10,010 requests?

**Answer:** interpolating the two samples gives an across-Pod-p95 of **0.955s**; meanwhile, the p95 across all requests is **0.1s**.

### Exercise 5 — Fix a Broken Bucket Query

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Answer:** missing `le` label. Fix to `sum by(service,le)`.

### Exercise 6 — Per-Instance P95 Throughput

Counter `http_requests_total` has `service,instance,method,status`. Write a query for p95 requests/s across instances per service.

**Answer:**

~~~promql
quantile by (service) (
  0.95,
  sum by (service, instance) (
    rate(http_requests_total[5m])
  )
)
~~~

### Exercise 7 — Native Histogram

Given a native histogram named `http_request_duration_seconds` with labels `service,instance`. Write service-wide p95.

**Answer:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

### Exercise 8 — Check SLO via Bucket

An SLO requires 95% of requests ≤300ms, and the classic histogram has an exact `le="0.3"` bucket. Write the fraction of requests meeting the SLO.

**Answer:**

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

### Exercise 9 — P95 Drops When a Pod Disappears

A panel uses `quantile by(service)(0.95,http_inflight_requests)`; p95 drops sharply after a heavily loaded Pod leaves discovery. Can you conclude performance improved?

**Answer:** No. The set of input float samples changed. Cross-check `up`, expected target/replica counts, and metrics before evaluating.

## 17. Pre-Production Checklist

- [ ] Identified **the quantile of what**: instances, samples over time, or individual requests.
- [ ] Remembered `quantile(φ,v)` takes the quantile of **float samples in an instant vector**.
- [ ] Avoided calling `quantile(0.95,..._count)` or `quantile(0.95,..._total)` latency p95.
- [ ] Used `by(cluster,service)` so services across clusters do not merge.
- [ ] Checked `without` carefully because un-dropped labels still partition groups.
- [ ] For per-instance throughput, applied `rate()` and aggregated to instance before `quantile`.
- [ ] Remembered `quantile_over_time` computes over samples in **each series's** window, not across all requests.
- [ ] Classic histogram: computed `rate()` before `sum()`, keeping `le`.
- [ ] Native histogram: used `histogram_quantile` on histogram samples.
- [ ] Avoided averaging/summing/quantiling client-side Summary quantiles as service-wide p95.
- [ ] Verified exact metric names, bucket boundaries, and labels at `/metrics`.
- [ ] Evaluated request count in window, bucket precision, and traffic guards.
- [ ] Monitored `NaN`, missing samples, scrape failures, and group instance count.
- [ ] Avoided ID-bearing URIs, user IDs, request IDs, or dynamic labels on histograms.
- [ ] Ensured dashboards and recording rules state clear units and measurement methods.
- [ ] Added separate alerts for missing telemetry and targets vanishing from discovery.
- [ ] Tracked active series count, query cost, remote write, and retention.
- [ ] Tested PromQL in Table view before naming panels or alerts.
- [ ] Verified Prometheus/Micrometer/backend version support when using native histograms.

**Key takeaway:** The same `0.95` parameter can yield vastly different numbers. `quantile(0.95,v)` takes the quantile of **current samples across multiple time series**; `quantile_over_time(0.95,v[W])` takes the quantile of **time-series samples within each series**; `histogram_quantile(0.95,...)` estimates the quantile from an **observation distribution**. For service-wide **request latency** p95, collect per-request histogram data, take rates, aggregate along the right dimensions, and only then compute the quantile.

## References

- [Prometheus — Aggregation operators: quantile, by and without](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators)
- [Prometheus — PromQL functions: quantile_over_time and histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Querying basics: instant and range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
