# Preserving the `le` Label When Aggregating Classic Histograms Across Instances in PromQL

## 1. The Problem: Service-Wide p95 Across Multiple Replicas

A checkout service runs three instances, each exposing a classic histogram measuring request processing time. Grafana needs to display the **service-wide p95 latency**, not separate per-host p95 values.

Two approaches are often confused:

1. Compute p95 per instance, then average those p95 values.
2. Merge corresponding buckets across instances first, then call `histogram_quantile()` once on the merged histogram.

**Approach 2 is the only valid model for estimating a quantile over all observations using classic histograms.** When aggregating buckets, you must **preserve the `le` label**—the label denoting each bucket's upper bound.

The core query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

If you need to scope by service, cluster, or namespace, include those identifying labels in `by(...)`:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This lesson belongs to the **Distribution Queries** chapter of the Prometheus operations module: spanning scraping, label design, cardinality, TSDB, PromQL, recording/alerting rules, and Grafana. It focuses on **why `le` must never be dropped**, how to aggregate across instances properly, how to validate data, and mistakes that skew dashboards or SLOs.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the `_bucket`/`_sum`/`_count` structure and the **cumulative** bucket semantics of classic histograms.
2. Distinguish "merging buckets with matching `le`" from "summing all buckets into one number."
3. Write the proper order: `rate()` → `sum by (..., le)` → `histogram_quantile()`.
4. Compute pooled p95 across multiple instances and prove why averaging per-instance p95s is wrong.
5. Choose appropriate grouping label sets for service, route, cluster, namespace, and HTTP status.
6. Verify bucket boundary consistency and presence of the `+Inf` bucket.
7. Distinguish histogram p95 from mean latency and SLO threshold compliance rate.
8. Diagnose empty queries, `NaN`, inflated numbers, missing replicas, and unit mismatches.
9. Evaluate the impact of bucket count × labels × instances on cardinality and cost.
10. Practice with two simulated exporters to scrape, aggregate, and compute quantiles.

## 2. What Counters Actually Make Up a Classic Histogram?

A classic histogram `http_request_duration_seconds` typically emits:

- `http_request_duration_seconds_bucket{le="..."}`: counters for observations **less than or equal to** the bucket boundary.
- `http_request_duration_seconds_count`: total recorded observations.
- `http_request_duration_seconds_sum`: sum of observed values; for durations, typically in seconds.

For example, an instance that has handled 100 requests:

```text
# HELP http_request_duration_seconds Request duration
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{instance="a",le="0.1"}   50
http_request_duration_seconds_bucket{instance="a",le="0.3"}   90
http_request_duration_seconds_bucket{instance="a",le="0.6"}   98
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 100
http_request_duration_seconds_sum{instance="a"}                16.5
http_request_duration_seconds_count{instance="a"}             100
```

These numbers are illustrative examples. A real exporter response includes extra labels and samples formatted per exposition standards.

### 2.1. What Is `le`?

`le` stands for *less than or equal*. With `le="0.3"`, the bucket counter counts **all** requests with duration **≤ 0.3 seconds**.

| Bucket series | Value | Meaning |
| --- | ---: | --- |
| `le="0.1"` | 50 | 50 requests ≤ 100 ms |
| `le="0.3"` | 90 | 90 requests ≤ 300 ms, **including** the 50 requests ≤ 100 ms |
| `le="0.6"` | 98 | 98 requests ≤ 600 ms |
| `le="+Inf"` | 100 | All 100 requests, regardless of duration |

Buckets are **cumulative**, not disjoint intervals:

```text
Duration ≤ 0.1s         : 50
0.1s < Duration ≤ 0.3s  : 90 - 50 = 40
0.3s < Duration ≤ 0.6s  : 98 - 90 = 8
Duration > 0.6s         : 100 - 98 = 2
```

Because a request ≤100ms is counted in **every bucket with boundary ≥100ms**, adding 50+90+98+100 **does not** equal 338 requests. That double-counts cumulative values.

### 2.2. Special Role of the `+Inf` Bucket

In a valid classic histogram, the highest bucket is `le="+Inf"`. It holds total observations; in a consistent state, its value matches `_count` for the same label set.

`histogram_quantile()` requires the `+Inf` bucket to determine the upper edge of a classic distribution. If `+Inf` is missing, the result for that bucket group is `NaN` by the function's rules.

Common causes that drop this bucket:

- `metric_relabel_configs` drops series with `le="+Inf"`.
- A custom exporter fails to emit all required buckets.
- A query accidentally filters `le` with a matcher excluding `+Inf`.
- Some instances emit different bucket sets and aggregation goes unchecked.

**Never delete `+Inf` just to save series**; it is a mandatory structural component of the classic histogram model.

### 2.3. Distinguishing `le` from Ordinary Labels

`service`, `route`, `method`, `status`, and `instance` are analytical dimensions or workload identifiers. `le` serves a **distribution data-structure role**: it defines bucket boundaries.

Example label set:

```text
http_request_duration_seconds_bucket{
  cluster="prod-east",
  namespace="shop",
  service="checkout",
  instance="10.0.1.10:8080",
  route="/api/orders/{id}",
  method="POST",
  status="200",
  le="0.3"
} 900
```

Here `le="0.3"` is not a business slice; it is an essential part for Prometheus to reconstruct the histogram shape when computing quantiles.

## 3. Why Must `le` Be Kept When Merging Instances?

Suppose one service has two instances:

```text
instance=a, le=0.1 : 50
instance=a, le=0.3 : 90
instance=a, le=0.6 : 98
instance=a, le=+Inf: 100

instance=b, le=0.1 : 40
instance=b, le=0.3 : 95
instance=b, le=0.6 : 99
instance=b, le=+Inf: 100
```

To build the pooled distribution, you must **sum each matching bucket boundary**:

| `le` | Instance a | Instance b | Combined bucket |
| --- | ---: | ---: | ---: |
| 0.1 | 50 | 40 | **90** |
| 0.3 | 90 | 95 | **185** |
| 0.6 | 98 | 99 | **197** |
| +Inf | 100 | 100 | **200** |

The combined buckets are also cumulative and valid: 90 ≤ 185 ≤ 197 ≤ 200.

### 3.1. Use `sum by(le)`, Not Bare `sum`

**Correct** aggregation over counter rates:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

The output leaves **one series per boundary**. `instance` has been aggregated away, while `le` remains.

Wrong:

```promql
sum(
  rate(http_request_duration_seconds_bucket[5m])
)
```

This computes **a single sum**, dropping the `le` label. It adds all cumulative buckets across all instances—a number meaningless as either a request count or a latency distribution.

If passed into:

```promql
histogram_quantile(
  0.95,
  sum(rate(http_request_duration_seconds_bucket[5m]))
)
```

`histogram_quantile` receives no float series carrying `le` to construct a classic histogram; no valid quantile can be produced. Per Prometheus documentation, float samples missing `le` are **ignored** by the function.

### 3.2. Visual Mental Model

```mermaid
flowchart TD
    A["Instance A: 4 buckets<br/>le=0.1,0.3,0.6,+Inf"] --> S["rate() on each counter"]
    B["Instance B: 4 buckets<br/>le=0.1,0.3,0.6,+Inf"] --> S
    S --> G["sum by (le)<br/>4 merged buckets"]
    G --> Q["histogram_quantile(0.95, ...)<br/>1 p95 number for the group"]
    S --> W["sum() drops all labels<br/>1 meaningless total"]
    W --> E["Missing le to compute quantile"]
```

**Rule:** for classic histograms, keep `le` across every aggregation step whose output goes directly into `histogram_quantile()`.

## 4. Standard Formula: `rate` → `sum by (..., le)` → `histogram_quantile`

For classic histograms, how to aggregate p95 across instances:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Reading inside out:

1. `http_request_duration_seconds_bucket[5m]`: fetches 5 minutes of bucket counter samples per series.
2. `rate(...[5m])`: computes observations/second for **each bucket counter**, handling per-series resets.
3. `sum by (le)(...)`: merges instances while **preserving each bucket boundary**.
4. `histogram_quantile(0.95, ...)`: estimates p95 from the aggregated histogram.

### 4.1. Why Compute `rate()` Before `sum()`?

Each instance can restart independently, resetting its bucket counters to 0. If you sum raw bucket counters from multiple instances before taking the rate, one instance's reset can be masked by another instance's increasing counter.

Correct pattern:

```promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Do not write `rate` directly over the `sum` of raw counters as a default pattern. Aside from PromQL subquery syntax hurdles, aggregating first impairs accurate reset handling.

### 4.2. Different Operation Orders Yield Different Results

| Expression | Meaning | Suitable for pooled p95? |
| --- | --- | --- |
| `rate(bucket[5m])` | Rate of each bucket per series | First step only |
| `sum by(le)(rate(bucket[5m]))` | Merged bucket rates across all instances | **Correct input** for group-wide p95 |
| `sum by(service,le)(rate(bucket[5m]))` | Merged bucket rates per service | **Correct** for per-service p95 |
| `sum(rate(bucket[5m]))` | Sums all buckets, drops `le` | **Wrong** |
| `avg(rate(bucket[5m]))` | Averages bucket rates, drops `le` | **Wrong** |
| `avg by(le)(rate(bucket[5m]))` | Averages each bucket, not total observations | Misrepresents traffic weights when group sizes differ |
| `avg(histogram_quantile(...))` | Averages per-instance p95s | **Wrong** for service-wide p95 |
| `sum without(instance)(rate(bucket[5m]))` | Keeps every label except instance, usually preserving `le` | Can work if remaining labels match intent; check carefully |

In operational reports, prefer `sum by(<business_group>, le)` because the grouping rule is explicit and will not accidentally retain newly added instrumentation labels.

## 5. Mathematical Example: Why Averaging Two Instances' p95s Is Wrong

Given two instances, each handling **100 observations in the same interval**. The tables below use **observation increments** during the interval (like `increase()`), not absolute lifetime counters at one scrape.

| Bucket `le` (seconds) | Instance a | Instance b | Combined instances |
| --- | ---: | ---: | ---: |
| 0.1 | 50 | 40 | 90 |
| 0.3 | 90 | 95 | 185 |
| 0.6 | 98 | 99 | 197 |
| +Inf | 100 | 100 | 200 |

### 5.1. Estimating p95 for Instance a Alone

The quantile rank is 95% × 100 = 95 observations. Bucket `le=0.3` has 90; `le=0.6` has 98. p95 lies in 0.3–0.6 seconds. With classic histogram linear interpolation:

```text
p95(a) ≈ 0.3 + ((95 - 90) / (98 - 90)) × (0.6 - 0.3)
       = 0.3 + (5/8) × 0.3
       = 0.4875 seconds
```

### 5.2. Estimating p95 for Instance b Alone

95% × 100 = 95; bucket `le=0.3` already has 95 observations. Because the quantile rank hits the boundary exactly, interpolation gives:

```text
p95(b) ≈ 0.3000 seconds
```

### 5.3. Does Averaging Both p95s Equal the Combined p95?

Taking the simple average:

```text
(0.4875 + 0.3000) / 2 = 0.39375 seconds
```

Yet that is merely the **average of two p95 numbers**, meaningless as the p95 across all 200 requests.

### 5.4. Merge Buckets First, Then Recompute p95

Total 200 observations; 95% × 200 = 190. Combined `le=0.3` is 185, and `le=0.6` is 197:

```text
p95(pooled) ≈ 0.3 + ((190 - 185) / (197 - 185)) × (0.6 - 0.3)
            = 0.3 + (5/12) × 0.3
            = 0.425 seconds
```

**Conclusion:** 0.425 seconds **differs** from 0.39375 seconds. To estimate p95 of a combined observation set, aggregate **bucket counts/rates by `le`** before calling `histogram_quantile()`.

This remains an **estimate**, as classic histograms do not store exact duration values inside buckets. They assume uniform distribution within the interpolated bucket. With overly wide buckets, estimated p95 can diverge substantially from true request-level percentiles.

### 5.5. Example When Two Instances Have Unequal Traffic

Suppose instance a serves 10,000 requests while instance b serves only 100. Averaging their two p95s gives a 50–50 weight, completely ignoring actual **observation volume**. Merging bucket counts/rates preserves each instance's true traffic weight.

Do not substitute a "weighted average of p95s" by request count either: even a weighted average of local quantiles cannot recover the quantile of the pooled distribution.

## 6. Which Labels Should Be Kept at Each Aggregation Level?

Given labels:

```text
cluster="prod-east"
namespace="commerce"
service="checkout"
instance="10.0.1.12:8080"
route="/api/orders/{id}"
method="POST"
status="200"
le="0.3"
```

choose grouping dimensions based on the question:

| Question | Labels to keep in `sum by` |
| --- | --- |
| p95 across all instances, services, and routes in the selected set | `le` |
| p95 per service | `service, le` |
| p95 per cluster/service | `cluster, service, le` |
| p95 by namespace/service | `namespace, service, le` |
| p95 per service and route | `service, route, le` |
| p95 by service/route/method | `service, route, method, le` |
| p95 per individual instance | `instance, le` (plus cluster/service if needed for identification) |
| p95 per HTTP status | `service, status, le` |
| Service-wide p95 across replicas without mixing separate clusters | `cluster, namespace, service, le` |

**`le` is always required at the classic bucket aggregation step.** Other labels are kept according to identity and grouping needs.

### 6.1. Common Queries

p95 across all selected instances:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

p95 by service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

p95 by service/route:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      route!="/health"
    }[5m])
  )
)
```

p99 by cluster and service:

```promql
histogram_quantile(
  0.99,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      cluster=~"prod-east|prod-west"
    }[10m])
  )
)
```

These expressions illustrate `http_request_duration_seconds_bucket` and `service`/`route` labels. In Spring Boot/Micrometer, the metric may be `http_server_requests_seconds_bucket` and the route label may be `uri`. **Always inspect actual exporter output and labels**, rather than copying assumed names.

### 6.2. Avoid Accidentally Mixing Namespaces/Clusters

Two clusters may share `service="checkout"`, identical pod-IP `instance` labels, or routes. Using only `sum by(service,le)` merges both clusters' p95s together.

If a dashboard needs production p95 **per** cluster:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

Only aggregate across clusters when that is genuinely the business question and the histograms share compatible definitions, buckets, and units.

### 6.3. Is `sum without(instance,pod)` Okay?

Example:

```promql
sum without(instance, pod) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

This preserves `le` because it does not exclude `le`. However, it **retains all other labels**, including labels added later such as `version` or `build_sha`. That can split data into fragmented groups instead of aggregating cleanly per service.

When designing stable recording rules and dashboards, `sum by(cluster, service, route, le)` is usually clearer and holds fewer surprises.

## 7. What Happens When `le` Is Dropped?

### 7.1. Using `sum()` Without `by(le)`

Wrong:

```promql
histogram_quantile(
  0.95,
  sum(rate(http_request_duration_seconds_bucket[5m]))
)
```

The function receives a single float sample without an `le` label. It cannot distinguish the 100ms, 300ms, or `+Inf` buckets.

### 7.2. Grouping by Service While Forgetting `le`

Wrong:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

It preserves `service` yet **lacks `le`**, so it cannot reconstruct a classic histogram either. Fix it:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 7.3. Filtering Too Narrowly on `le`

A config or query accidentally retains just one bucket:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      le="0.3"
    }[5m])
  )
)
```

The classic histogram no longer has at least two buckets and lacks `+Inf`. The result can be `NaN`. Never add `le="0.3"` inside `histogram_quantile` inputs; that matcher is only for **below-threshold ratio queries** when a matching bucket exists.

### 7.4. Metric Relabeling Dropping `le`

Configuration example **never to apply**:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

For classic histograms, this strips bucket boundaries prior to TSDB ingestion. Previously distinct bucket series for the same metric and labels collide into **duplicate label sets**, causing ingestion failures or unusable data.

If you want fewer buckets to reduce cost, configure boundaries at **instrumentation** with meaningful thresholds—do not drop `le`.

## 8. Standard Pipeline from Exporter to PromQL

One classic histogram per target produces multiple bucket counters. Prometheus scrapes them as separate time series:

```mermaid
flowchart TD
    A["Pod A<br/>le=0.1,0.3,0.6,+Inf"] --> P["Prometheus scrape → TSDB"]
    B["Pod B<br/>le=0.1,0.3,0.6,+Inf"] --> P
    C["Pod C<br/>le=0.1,0.3,0.6,+Inf"] --> P
    P --> R["rate(bucket[5m]) per series"]
    R --> S["sum by (service, le)"]
    S --> H["histogram_quantile(0.95)"]
    H --> G["Grafana p95 or recording rule"]
```

**Target relabeling** can select which production Pods to scrape; **metric relabeling** can drop unwanted metrics. Yet to compute classic p95, you must keep the complete `_bucket` set and `le` structure intact.

### 8.1. Histogram Buckets Are Counters, Not Gauges of Current Latency

A bucket counter increments with observations. Thus, to get p95 **over the last 5 minutes**, apply `rate(..._bucket[5m])` to calculate observations/second over the window.

Do not pass raw lifetime cumulative bucket counters into `histogram_quantile()` if you want recent p95. Doing so reflects the entire history since process startup, skewed by earlier load regimes.

### 8.2. Can You Use `increase()` Instead of `rate()`?

Example:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    increase(http_request_duration_seconds_bucket[5m])
  )
)
```

In terms of relative proportions between buckets over an interval, this can produce an equivalent quantile when conditions match, since `increase` scales the rate to the window total.

However, `rate` is generally preferred for dashboards and recording rules because it expresses clear observations/second units and is Prometheus's standard recommendation for these queries.

Both `rate` and `increase` extrapolate at window boundaries rather than reporting exact integer observation counts for every request in the interval.

## 9. Counter Resets: Why Keep `rate` Before `sum`?

Two running instances:

```text
Time      A/le=0.3     B/le=0.3
12:00     900          1000
12:01    1000          1100
12:02      20          1200  ← A restarts, counter resets
12:03     120          1300
```

If raw counters are summed first:

```text
12:00 = 1900
12:01 = 2100
12:02 = 1220  ← sum drops because A restarted
12:03 = 1420
```

Here Prometheus might see the total drop, yet a reset on A is often hidden if B grows faster, preventing the total from dropping. Then taking a rate of the sum fails to detect per-instance resets accurately.

Correct:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

`rate()` runs on **each individual bucket time series** to handle each instance's resets before summing rates. Apply the same rule to `_sum` and `_count` when computing mean latency or throughput.

### 9.1. Scrape Interval and Rate Window

With `scrape_interval=15s`, `[5m]` provides far more points than `[30s]` and gives a less noisy rate. Too short a window can lack two samples, leaving the series with no rate.

Too long a window makes p95 react sluggishly to new incidents. Pick a window aligned with latency SLOs, traffic rate, and sample density; no single window fits every job.

### 9.2. Should `instance` Be Kept in `histogram_quantile` Input?

To get **per-instance** p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

To get **service-wide** p95, drop `instance` from the grouping while keeping `service, le`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

The key is knowing your aggregation intent: **dropping `instance` is right when merging replicas; dropping `le` is wrong if you still want classic quantiles**.

## 10. Identical Bucket Boundaries Across Instances: A Condition Worth Verifying

Ideally, every replica of a service emits the **same `le` set** and units. For instance, A and B both emit:

```text
le="0.1"
le="0.3"
le="0.6"
le="+Inf"
```

During a rolling deployment, however, two instrumentation versions might use different buckets:

```text
Pod A: le=0.1, 0.3, 0.6, +Inf
Pod B: le=0.1, 0.25, 0.5, +Inf
```

### 10.1. Why Merging Different Schemas Is Dangerous

`sum by(le)` only adds series sharing the **exact same `le` label**. In the example above:

- Bucket `le=0.3` receives contributions only from Pod A.
- Bucket `le=0.25` receives contributions only from Pod B.
- Bucket `+Inf` includes both Pods.

The merged bucket set no longer represents a consistent cumulative histogram over the **same observation population** across all thresholds. Buckets can decrease unexpectedly or yield misleading/uninterpretable p95s, even if the query still executes.

**Do not assume `sum by(le)` normalizes mismatched bucket boundaries.** Keep schemas uniform across replicas in instrumentation; when changing bucket configs, plan the rollout, validate queries, and assess historical impact.

### 10.2. Checking Series Counts per `le`

```promql
count by (service, le) (
  http_request_duration_seconds_bucket{
    job="checkout-api"
  }
)
```

If a service has three replicas and each emits complete buckets, every `le` value should have three series for a fixed label set. However, if each replica has multiple methods/routes/statuses, **filter or group by those dimensions** before comparing replica counts; otherwise `count` counts all application label combinations.

Example scoped to one route/method/status:

```promql
count by (le) (
  http_request_duration_seconds_bucket{
    job="checkout-api",
    service="checkout",
    route="/api/pay",
    method="POST",
    status="200"
  }
)
```

Differing series counts across `le` values signal something to investigate: missed scrapes, dropped buckets, rolling config mismatch, or uninitialized series on a replica.

### 10.3. When Histograms Are Not Emitted Until First Observation

Some clients/registries initialize series lazily upon first observation or label creation. A `route,method,status` tuple that has received zero traffic may not yet expose all metric series on an instance.

Therefore, a missing bucket is not always a configuration bug; sometimes **no series exist yet for that group**. Cross-check `_count`, target health, traffic, and instrumentation initialization behavior.

## 11. Verifying `+Inf` Against `_count`

For the same label set excluding `le`, the `+Inf` bucket normally matches the histogram's total count:

```text
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 1000
http_request_duration_seconds_count{instance="a"} 1000
```

Within a rate window, total rate at `le="+Inf"` closely matches `_count` rate when data, scope, and scrapes are healthy.

### 11.1. Query via `+Inf` Bucket

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="+Inf"
  }[5m])
)
```

### 11.2. Query via `_count`

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Both queries return observations/second aggregated by service. If they diverge substantially, check matchers, filter labels, missing buckets, filtered targets, or duplicated/inconsistent data.

**Remember:** `_count` has no `le` label, so when comparing the two expressions, aggregate/strip `le` properly; do not divide two different label sets without understanding vector matching.

### 11.3. A Concise Reconciliation Check

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

With uniform data, the difference is near 0. If `service` is absent on one side or environment labels differ, subtraction will not match, so check label sets first.

## 12. Diagnosing Non-Monotonic Buckets

Because buckets are cumulative, within the same histogram:

```text
rate(le="0.1") ≤ rate(le="0.3") ≤ rate(le="0.6") ≤ rate(le="+Inf")
```

This must also hold after aggregating across instances over the same window, modulo tiny floating-point rounding or corrupted inputs.

If the aggregated rate table looks like:

```text
le=0.1   40
le=0.3   35    ← smaller than the previous bucket
le=0.6   60
le=+Inf  100
```

the data violates cumulative rules. Causes include:

- Differing bucket lists across instances.
- Missing series in one or more buckets.
- Counter resets/anomalous ingestion or mismatched query ranges.
- A buggy custom exporter or instrumentation emitting invalid data.
- Tiny floating-point rounding discrepancies during aggregation.

### 12.1. How `histogram_quantile` Handles Violations

Modern Prometheus versions tolerate tiny floating-point monotonicity inaccuracies and, when needed, **clamp non-monotonic buckets to be non-decreasing**, attaching an informational *annotation* to the query result.

Getting a numeric result **does not prove inputs are healthy**. If you see an annotation such as:

```text
input to histogram_quantile needed to be fixed for monotonicity
```

check the data sources and bucket sets; never treat automatic query-time repair as a substitute for valid instrumentation. Exact annotation behavior and wording may vary across versions.

## 13. When `histogram_quantile` Returns `NaN` or Empty Results

For classic histograms, `histogram_quantile(φ, b)` has notable edge cases:

| Condition | Possible behavior | Resolution |
| --- | --- | --- |
| No bucket series in input | Empty result for that group | Check `up`, `_bucket`, and matchers |
| Float samples missing `le` | Ignored by function | Preserve `le` via `sum by(...)` |
| Only one bucket present | `NaN` | At least two buckets required |
| Missing `+Inf` bucket | `NaN` | Fix exporter/filter or query |
| Zero observations in window | `NaN` for empty distribution | Check traffic/scrape; do not assume 0 latency |
| Non-monotonic buckets | Clamped automatically, annotation emitted | Inspect schema/ingest; do not trust blindly |
| Quantile falls in top `+Inf` bucket | Uses upper bound of immediately preceding finite bucket | Do not interpret as true max latency |
| Query filters `_bucket` with restrictive `le` regex | Missing structural buckets | Remove `le` filter when computing quantiles |

### 13.1. Zero Traffic Is Not "Low Latency"

If zero requests arrive in 5 minutes, there is no observed distribution defining p95. A `NaN` value or absent series **does not mean p95 equals 0ms**.

With an alert like:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.3
```

a service with zero observations will produce no alert instance. To detect a service **losing traffic abnormally**, add request-rate or expected-target presence checks against your inventory.

### 13.2. Highest Upper Bound and p95 Estimation

Classic histograms have a `+Inf` bucket, yet lack exact durations for the slowest observations. When a quantile lands in `+Inf`, `histogram_quantile()` returns the nearest finite upper bound per function rules rather than guessing an infinite number.

Consequently, a histogram whose highest finite bucket is 1s may **understate true severity when actual p95 exceeds 1s**. Design buckets to cover latency ranges meaningful for your SLOs and tail latency.

## 14. Threshold SLOs and p95 Are Related Yet Distinct Questions

Suppose a service has the SLO:

> At least 95% of requests must complete within 300ms.

If the classic histogram includes the **exact bucket `le="0.3"`**, you can directly measure the fraction of observations ≤300ms:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

In this expression, the numerator **filters a specific `le` value**, so the final ratio **does not need** to keep `le`. This case differs from `histogram_quantile()`.

### 14.1. Counting Requests Slower Than 300ms

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3"
  }[5m])
)
```

The result is the estimated requests/s with duration >300ms over the window, provided buckets and labels match.

### 14.2. Why Ensure Every Instance Has the 0.3 Bucket?

If instance A has `le="0.3"` while B only has `le="0.25"`, the numerator comes from A while the denominator includes A+B. The ratio drops artificially **without triggering an error**—a dangerous silent data distortion.

In production, standardize bucket configurations across all replicas before relying on threshold SLO queries.

### 14.3. Can You Substitute `p95 ≤ 300ms`?

An estimated percentile ≤300ms suggests meeting a quantile target, yet classic histograms interpolate assuming uniform distribution inside a bucket. When an exact SLO-bound bucket exists, `bucket{le="0.3"}/count` directly states the fraction under the threshold and is usually easier to verify.

Clearly define what the SLO covers:

- All requests, or HTTP 2xx only?
- Include health/probe routes?
- Measured per service, namespace, or cluster?
- Timing measured from client, ingress, or backend framework?

Do not merge groups with conflicting semantics and treat the combined SLO as accurate.

## 15. Mean Latency from `_sum`/`_count` Does Not Need `le`

A histogram also yields **mean latency**:

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Units are seconds/request: total duration across all observations divided by total observations.

No `le` is involved because `_sum` and `_count` are not bucket series. **The "keep `le`" rule applies when aggregating classic `_bucket` series for `histogram_quantile()`**, not to every histogram calculation using `_sum`/`_count`.

### 15.1. Mean Does Not Replace p95

A service with 99 requests at 10ms and one request at 10 seconds:

- Mean may rise yet fail to characterize the tail distribution.
- p95 can stay in the fast group despite a huge outlier.
- p99 and max tell a very different story.

Pick p95, p99, mean, and threshold SLOs based on the operational question. Never use `_sum / _count` to "estimate" p95.

### 15.2. Do Not Average Per-Instance Means When Traffic Is Uneven

For service-wide mean, compute **sum of `rate(_sum)` / sum of `rate(_count)`** as shown above. Taking `avg()` of per-instance means weights instances equally regardless of traffic differences.

The same observation-weighting principle governs histogram aggregation.

## 16. Classic vs. Native Histograms: Avoid Applying the Wrong Formula

Modern Prometheus versions support native histograms, and ingestion pipelines can convert classic histograms into native format under supported configurations.

Key differences:

| Aspect | Classic histogram | Native histogram |
| --- | --- | --- |
| Storage layout | Multiple `_bucket` float series with `le`, plus `_sum`/`_count` | Histogram sample holding bucket structure inside one sample |
| Service p95 query | `histogram_quantile(0.95, sum by(service,le)(rate(name_bucket[5m])))` | `histogram_quantile(0.95, sum by(service)(rate(name[5m])))` |
| Need `le` in `sum by`? | **Yes** | **No**; native histograms do not use `le` labels for buckets |
| Limitations | Fixed buckets at instrumentation; more series | Requires compatible client/server support and configuration |
| Changing bucket schemas across replicas | Risks inconsistent aggregation | Has dedicated histogram sample reconciliation; compatibility still requires checks |

Classic example:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Native example (only when the underlying metric is a true native histogram):

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Do not delete `le` from a classic query just because you saw native syntax in docs.** They are two distinct data representations. Check Prometheus version, exposition format, sample type, and actual ingestion path.

### 16.1. Summary Quantiles Cannot Be Aggregated Like Classic Buckets Either

A Summary may expose client-calculated `quantile="0.95"` series. You cannot average those quantiles to derive a service-wide p95.

If you need quantiles aggregated across multiple replicas, classic histograms with matching `le` or supported native histograms are the right tools rather than averaging Summary quantiles.

## 17. Designing Bucket Boundaries and Cardinality Costs

A classic histogram with `B` bucket boundaries (including `+Inf`) generates at least:

- `B` `_bucket` series per application label combination.
- One `_sum` series.
- One `_count` series.

Example:

- 3 instances.
- 5 route templates.
- 3 HTTP status classes.
- 8 bucket boundaries (including `+Inf`).

Theoretical series count for this histogram alone:

```text
3 × 5 × 3 × (8 bucket series + 1 sum + 1 count)
= 3 × 5 × 3 × 10
= 450 time series
```

Adding 2 distinct HTTP methods can double that to 900 combinations. Attaching raw URLs or user IDs to `route` can drive series counts vastly higher.

### 17.1. How Does Reducing Bucket Count Affect p95?

- Fewer buckets → fewer series and lower ingest/TSDB cost, but coarser quantile precision.
- More buckets → closer p95 approximation around key thresholds, but higher cardinality.
- Wide buckets around p95 → substantial interpolation error.
- Highest finite bucket too low → cannot distinguish very slow durations.

Set bucket boundaries around **real units and SLOs**—for example, web latencies might target 50ms, 100ms, 250ms, 300ms, 500ms, 1s—rather than picking arbitrary numbers and treating p95 as millisecond-exact.

### 17.2. Do Not Split Histograms with Dynamic Labels

Never attach `request_id`, `user_id`, order IDs, or unnormalized URLs to histogram labels. Histograms already multiply series by bucket count; a label with millions of values risks overloading client libraries, scrapes, TSDB, and remote write.

Use route templates, bounded method/status classes, and finite-domain labels. Detailed per-request data belongs in logs/traces with proper controls.

## 18. Checking Raw Data Before Building Dashboards

Before trusting a p95 chart, run these checks in sequence:

### 18.1. Do the Buckets Actually Exist?

```promql
http_request_duration_seconds_bucket{
  job="checkout-api"
}
```

Verify that series include `le`, `instance`, and any grouping labels you intend to keep such as `service` or `cluster`.

### 18.2. How Many Buckets Does Each Instance Expose?

```promql
count by (job, instance) (
  http_request_duration_seconds_bucket{
    job="checkout-api"
  }
)
```

If each instance has multiple routes/statuses/methods, this shows total bucket series across all combinations. To inspect one specific histogram family, add exact matchers for route/method/status.

### 18.3. Inspect Rates by Instance and `le`

```promql
sum by (instance, le) (
  rate(http_request_duration_seconds_bucket{
    job="checkout-api",
    route="/api/pay",
    method="POST",
    status="200"
  }[5m])
)
```

This reveals each bucket boundary rate per instance. Check for missing `le` values or non-monotonic bucket rates.

### 18.4. Inspect Histogram Rates After Merging

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    job="checkout-api",
    route="/api/pay",
    method="POST",
    status="200"
  }[5m])
)
```

Once `le` values are complete and bucket rates look sensible, pass them into:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      route="/api/pay",
      method="POST",
      status="200"
    }[5m])
  )
)
```

### 18.5. Check Scrape Health and Target Labels

```promql
up{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

`up=1` indicates a successful scrape, **not** that all histogram buckets survived into TSDB if metric relabeling dropped them. For a service missing p95, inspect the exporter's `/metrics` output, metric relabeling config, and raw query results.

## 19. Lab: Two Simulated Instances Sharing a Histogram Schema

This lab sets up two local HTTP exporters using Python's standard library, each exposing a cumulative classic histogram. It demonstrates the effect of `sum by (le)` and the consequence of forgetting `le`.

**Run in a lab environment only.** This code is for hands-on learner practice and requires no Python dependencies outside the standard library. The worker does not execute lab code inside the repository during STEP 4.

### 19.1. Data Design

Each exporter simulates a steady stream of requests. Duration distribution per 100-request cycle:

- Instance a: 50 requests at 50ms, 40 requests at 200ms, 8 requests at 450ms, 2 requests at 1.2s.
- Instance b: 40 requests at 50ms, 55 requests at 200ms, 4 requests at 450ms, 1 request at 1.2s.

At 100 requests per instance, the corresponding bucket sets are:

```text
instance a: 50, 90, 98, 100
instance b: 40, 95, 99, 100
le          0.1 0.3 0.6 +Inf
```

Observations in each exporter are driven by elapsed time since process startup, so cumulative counters grow across scrapes; `rate()` behaves realistically unlike a static endpoint.

### 19.2. Creating `hist_lab_exporter.py`

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse
import random
import time

parser = argparse.ArgumentParser()
parser.add_argument("--name", choices=("a", "b"), required=True)
parser.add_argument("--port", type=int, required=True)
args = parser.parse_args()

# Each cycle has 100 observations; each observation duration is in seconds.
DISTRIBUTIONS = {
    "a": [0.05] * 50 + [0.20] * 40 + [0.45] * 8 + [1.20] * 2,
    "b": [0.05] * 40 + [0.20] * 55 + [0.45] * 4 + [1.20] * 1,
}

pattern = DISTRIBUTIONS[args.name][:]
random.Random(42).shuffle(pattern)
start = time.monotonic()
BUCKETS = (0.1, 0.3, 0.6)

def render_metrics():
    # 8 synthetic observations per second, growing from monotonic time.
    n = int((time.monotonic() - start) * 8)
    whole, tail = divmod(n, len(pattern))
    prefix = pattern[:tail]

    count_values = [
        whole * sum(x <= limit for x in pattern)
        + sum(x <= limit for x in prefix)
        for limit in BUCKETS
    ]
    total_sum = whole * sum(pattern) + sum(prefix)

    lines = [
        "# HELP demo_request_duration_seconds Synthetic HTTP duration",
        "# TYPE demo_request_duration_seconds histogram",
    ]

    for limit, value in zip(BUCKETS, count_values):
        lines.append(
            f'demo_request_duration_seconds_bucket'
            f'{{service="checkout",le="{limit}"}} {value}'
        )

    lines.append(
        f'demo_request_duration_seconds_bucket'
        f'{{service="checkout",le="+Inf"}} {n}'
    )
    lines.append(
        f'demo_request_duration_seconds_sum'
        f'{{service="checkout"}} {total_sum:.9f}'
    )
    lines.append(
        f'demo_request_duration_seconds_count'
        f'{{service="checkout"}} {n}'
    )
    return ("\n".join(lines) + "\n").encode("utf-8")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = render_metrics()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

print(f"Exporter {args.name}: http://127.0.0.1:{args.port}/metrics")
HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
```

Run in **two separate terminals**:

```bash
python3 hist_lab_exporter.py --name a --port 9825
```

```bash
python3 hist_lab_exporter.py --name b --port 9826
```

Verify:

```bash
curl -fsS http://127.0.0.1:9825/metrics
curl -fsS http://127.0.0.1:9826/metrics
```

On Windows, use `python` or `py -3` depending on your Python installation. These two loopback ports are strictly for the lab; never expose them to the Internet.

### 19.3. Scraping Both Exporters with Prometheus

Example configuration for Prometheus running on the same host:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: histogram-lab
    static_configs:
      - targets:
          - "127.0.0.1:9825"
          - "127.0.0.1:9826"
```

Validate:

```bash
promtool check config ./prometheus.yml
```

After starting or reloading Prometheus, verify:

```promql
up{job="histogram-lab"}
```

Expect two series with `up=1`, distinguished by `instance` port.

### 19.4. Observing Bucket Rates per Instance

```promql
sum by (instance, le) (
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab"
  }[5m])
)
```

Wait for several scrape cycles before querying. For both exporters' distributions, bucket rates are non-decreasing as `le` rises. Because the observation pattern repeats with a fixed shuffle, over a long enough window the distribution converges near the stated proportions.

### 19.5. Aggregating Correctly by `le`

```promql
sum by (le) (
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab"
  }[5m])
)
```

Expect four series, each equal to the sum of rates from instance a and b at matching `le`.

### 19.6. Computing Pooled p95

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

Over a sufficiently long observation window and steady generation rate, the pooled p95 estimate converges near **0.425 seconds** matching Section 5. Instantaneous values may fluctuate slightly due to the 5-minute window, scrape count, sample alignment, and running pattern phase.

### 19.7. Comparing Against Per-Instance p95

```promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

Expected values converge near:

- Instance a: 0.4875s.
- Instance b: 0.3000s.

Their arithmetic mean is 0.39375s, differing from the pooled p95 of 0.425s. This confirms why buckets must be merged prior to quantile calculation.

### 19.8. Intentionally Dropping `le`

```promql
histogram_quantile(
  0.95,
  sum(
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

This query is wrong. `sum` stripped `le`, leaving the classic histogram without bucket structure for `histogram_quantile`.

### 19.9. Reconciling `+Inf` Bucket with `_count`

```promql
sum(
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab",
    le="+Inf"
  }[5m])
)
-
sum(
  rate(demo_request_duration_seconds_count{
    job="histogram-lab"
  }[5m])
)
```

Expected near 0 when both sources have consistent counters and the same window.

### 19.10. Cleanup

Stop both exporters with Ctrl+C, restore your lab Prometheus config or remove the `histogram-lab` job, run `promtool check config`, and reload/restart properly.

Never leave fake metric jobs running in production, especially when `service="checkout"` could collide with a real service on dashboards.

## 20. Common Mistakes When Aggregating Histograms Across Instances

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| `histogram_quantile` returns empty | `le` dropped in `sum`, missing series, or wrong metric name | Run `sum by(le)(rate(..._bucket[5m]))` |
| Returns `NaN` | Zero observations, missing `+Inf`, only one bucket | Inspect bucket set, traffic, and values |
| p95 looks too low across instances | Missing/mismatched bucket schema or scraping only some instances | Check series count per `le`, target count, labels |
| p95 jumps sharply after rollout | New version changed bucket boundaries or added/removed route labels | Compare `/metrics` endpoints across replicas |
| Pooled p95 happens to equal average of instance p95s | Coincidence for a specific workload | Never rely on averaging p95 as a general formula |
| Two clusters' p95s mixed together | `sum by(service,le)` dropped `cluster` | Keep `cluster` in grouping when needed |
| Route p95 fails to aggregate | `sum without(instance)` kept other labels like `pod`/`version` | Use `sum by(service,route,le)` |
| Counter reset corrupts results | Rated after aggregating counters | Compute `rate` per series before `sum` |
| Bucket rates non-monotonic | Missing bucket, mismatched schema, exporter bug, or rounding | Inspect raw histogram and PromQL annotations |
| Missing data for one HTTP status | Some replicas have not emitted series for that status yet | Check `_count`, traffic, and labels |
| SLO bucket `le="0.3"` absent | Client only configured 0.25 and 0.5 | Configure matching 0.3 bucket on all instances |
| `up=1` yet no buckets | Metric relabeling dropped buckets or instrumentation disabled | Check exporter payload and post-relabel scrapes |
| Wrong p95 unit | Metric in seconds while dashboard shows ms | Set appropriate unit or multiply by 1000 |
| Cardinality explosion | Many buckets × dynamic tags or raw routes | Normalize routes, limit buckets, measure cardinality |
| p95 query too slow | Too many label sets/buckets or long range | Narrow matchers, optimize labels, use recording rules |

### 20.1. Debugging Workflow from Source to Query

1. Verify desired targets are active and `up=1`.
2. Open `/metrics` or `/actuator/prometheus` and confirm actual `_bucket` metric names.
3. Inspect input labels: `le`, `service`, `instance`, `route`, `cluster`.
4. Verify all instances share the same bucket schema and include `+Inf`.
5. Run `rate(bucket[5m])` to confirm per-bucket rates.
6. Run `sum by(service,le)` to inspect the merged histogram.
7. Verify bucket monotonicity and reconcile `+Inf` against `_count`.
8. Only after Step 6 is valid, compute `histogram_quantile`.
9. Review dashboard time range, step, units, and instance filters.
10. Inspect alerting/recording rules to ensure missing/`NaN` states are not misinterpreted.

**Do not "fix" missing bucket data merely by lengthening `[5m]` to `[1h]`.** That may dilute errors without restoring dropped `le` labels or unexported buckets.

## 21. Optimizing Dashboards and Recording Rules

If multiple dashboards compute service-level p95 simultaneously, you can pre-record **aggregated bucket rates while keeping `le`**. This avoids repeatedly evaluating expensive queries.

Example:

```yaml
groups:
  - name: service-latency-buckets
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

Then query:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
```

The recording-rule series already hold aggregated rates and the `le` label; never call `rate()` again on a series already recorded as a rate gauge.

### 21.1. When to Keep `route`/`method`/`status` in the Rule?

If dashboards need per-route p95:

```yaml
groups:
  - name: route-latency-buckets
    interval: 30s
    rules:
      - record: service_route:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, route, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

This enables route-level p95 queries. However, recording rule series scale with routes × buckets × services × clusters. Do not record granular dimensions that go unused.

### 21.2. Is a Single Recording Rule Storing p95 Enough?

You can record p95 directly:

```yaml
- record: service:http_request_duration_seconds:p95_5m
  expr: |
    histogram_quantile(
      0.95,
      sum by (cluster, service, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    )
```

However, precomputed p95 series **cannot be re-aggregated** across services or regions via `avg()` to get an organization-wide p95. If flexible rollups are needed, record bucket rates at the coarsest useful dimensions and compute quantiles at the desired level.

### 21.3. SLO Alerts and Zero-Traffic Cases

Example alert when p95 exceeds 300ms over a window:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.3
```

In production, add a **minimum-traffic** condition, separate SLO scopes, handle no-data, and evaluate with an appropriate `for` clause. A service with zero observations may not trigger a p95 alert; that is not evidence the service is healthy.

Monitor throughput separately:

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Traffic guards and alerting logic depend on service goals; never apply a single hardcoded threshold across all services.

## 22. Exercises and Self-Assessment Questions

**Question 1.** Why must `le` appear in `sum by(le)` when computing classic histogram p95?

*Hint:* Each `le` represents a distinct cumulative bucket. Dropping `le` loses the distribution boundaries needed by `histogram_quantile`.

**Question 2.** With 100 requests and bucket values 50/90/98/100 at `le=0.1/0.3/0.6/+Inf`, how many requests had durations in `(0.1,0.3]`?

*Answer:* 90 − 50 = **40**, because buckets are cumulative.

**Question 3.** Two instances have p95s of 0.49s and 0.30s. Is their average the service-wide p95?

*Answer:* No. You must merge bucket counts/rates by matching `le` before computing the quantile.

**Question 4.** What is wrong with the query below?

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

*Answer:* `sum by(service)` dropped the `le` label. Fix it to `sum by(service,le)`.

**Question 5.** If you want p95 per cluster and service while aggregating all instances, which labels belong in `sum by`?

*Answer:* `cluster,service,le`, plus `namespace` if it is a required identifying dimension.

**Question 6.** Why must `rate()` precede `sum()` on histogram buckets?

*Answer:* Bucket series are counters and each instance can reset independently. Rating per series handles resets before merging.

**Question 7.** What happens if a client exporter omits `le="+Inf"`?

*Answer:* The classic histogram lacks its mandatory top bucket; `histogram_quantile` can return `NaN` for the group. Fix the exporter or filter.

**Question 8.** Pod A has `le=0.3` while Pod B lacks it. Can you compute the service-wide fraction ≤300ms by dividing summed 0.3 buckets by summed `_count`?

*Answer:* Not reliably. The numerator misses Pod B while the denominator includes Pod B. Standardize bucket schemas or change measurement approach.

**Question 9.** Why don't `_sum/_count` need `le`?

*Answer:* They hold total value sum and observation count, not bucket series. They calculate the mean, not p95.

**Question 10.** If Prometheus uses native histograms, does the p95 query need `sum by(le)`?

*Answer:* No. Native histograms do not represent buckets with an `le` label. Still, verify the source metric genuinely emits native histogram samples.

**Question 11.** Why can increasing bucket counts cause rapid TSDB growth?

*Answer:* Every bucket boundary creates one series per label combination; total series multiply across buckets × routes × statuses × replicas.

**Question 12.** The p95 query is empty while `up=1`. Can you conclude there are zero slow/failing requests?

*Answer:* No. `up=1` only confirms scraping. Inspect bucket metrics, matchers, histogram config, metric relabeling, and traffic.

## 23. Key Takeaways

- Classic histograms represent distributions via multiple `_bucket{le="..."}` counters alongside `_sum` and `_count`.
- Classic buckets are **cumulative**. `le="0.3"` counts all observations ≤300ms; `le="+Inf"` counts all observations.
- For service-wide p95 across replicas, the right sequence is **`rate()` per counter → `sum by(<scope>, le)` → `histogram_quantile()`**.
- **Never drop `le` prior to `histogram_quantile()`** when inputting classic bucket floats.
- Never sum all buckets with a bare `sum()`: that double-counts cumulative observations and destroys histogram structure.
- Never average per-instance p95s: percentiles are neither additive nor averageable; merge distributions first.
- Keep business labels such as `cluster`, `namespace`, `service`, and `route`; drop `instance` for pooled p95 while keeping `le`.
- All instances should share compatible bucket boundaries. `+Inf` is mandatory; missing or non-monotonic buckets cause `NaN`, annotations, or wrong results.
- `_sum/_count` computes mean latency, distinct from p95; an exact SLO-threshold bucket directly yields the fraction below threshold.
- Native histograms have different aggregation syntax and **do not use `le`**; never apply native formulas to classic data.
- Histogram buckets multiply series across labels; curb cardinality at instrumentation and never use request IDs or raw URLs as labels.
- Verify raw buckets, rates, counts, and target health before trusting dashboards, SLOs, or alerts.

### Official References

- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): `le` and `+Inf` requirements for classic histograms, `rate`/`sum by`, interpolation, and monotonicity handling.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): merging histograms across instances, warnings against averaging quantiles, and SLO buckets.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): classic histogram `_bucket`/`_sum`/`_count` and cumulative buckets.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by` and `without`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types, and labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing PromQL results and new series cost.
- [Prometheus — Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): bucket boundaries, `le`, and the `+Inf` bucket.
