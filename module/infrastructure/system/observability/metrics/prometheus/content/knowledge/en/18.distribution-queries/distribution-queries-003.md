# Using `histogram_quantile` to Compute p50, p95, or p99 from Buckets

## 1. From a Time Series to Questions About Latency Distribution

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics via scraping, discovery, and relabeling, writes them to TSDB, and provides PromQL for recording/alerting rules and Grafana. One crucial group of queries does not ask **"how long did it take on average?"**, but rather **"how fast are most requests, and how slow is the tail of the distribution?"**. For example:

- **p50 (median):** 50% of requests have latency **less than or equal to** the 50th percentile value.
- **p95:** 95% of requests have latency **less than or equal to** the 95th percentile threshold; 5% lie above it.
- **p99:** 99% of requests have latency **less than or equal to** the 99th percentile threshold; 1% lie above it.

Suppose two services both have a 120 ms mean latency. One serves nearly all requests between 100 and 150 ms; the other is very fast for most requests yet has many requests taking seconds. Their **means** can look nearly identical while their **p95/p99** differ dramatically. Percentiles help analyze tail latency, user experience, and distribution-based SLOs.

This lesson belongs to the **Distribution Queries** chapter and focuses on the function:

```promql
histogram_quantile(0.95, ...)
```

This function **estimates quantiles from a histogram**. It does not inspect an individual list of real-time request durations; it operates on histogram values collected and aggregated at **PromQL evaluation time**.

After this lesson, you will be able to:

1. Explain the meaning of **cumulative classic histogram buckets**, the `_bucket`, `_count`, `_sum` series, and the `le` label.
2. Hand-calculate **estimated** p50, p95, and p99 from reference bucket count data.
3. Write queries in the proper order: **`rate()` → `sum by (le, ...)` → `histogram_quantile()`**.
4. Distinguish percentiles calculated per instance, per service, per URI template, and system-wide.
5. Identify errors caused by dropping `le`, mismatched buckets across replicas, too few samples, non-monotonic histograms, or mixing classic and native histograms.
6. Design dashboards and recording/alerting rules, and check cardinality costs without conflating **percentile estimates** with **direct threshold SLO compliance counting**.

## 2. Understanding Classic Histograms Before Querying

A **classic histogram** in Prometheus is exposed as multiple counter series, where each bucket series carries the `le` (*less than or equal*) label indicating the bucket's **upper bound**. For a metric measuring request duration in **seconds**:

```text
# Samples are illustrative only; instance/job labels omitted for readability.
http_server_requests_seconds_bucket{uri="/checkout",le="0.1"} 400
http_server_requests_seconds_bucket{uri="/checkout",le="0.3"} 800
http_server_requests_seconds_bucket{uri="/checkout",le="0.5"} 960
http_server_requests_seconds_bucket{uri="/checkout",le="1.0"} 990
http_server_requests_seconds_bucket{uri="/checkout",le="+Inf"} 1000
http_server_requests_seconds_count{uri="/checkout"} 1000
http_server_requests_seconds_sum{uri="/checkout"} 195.0
```

This is **illustrative snapshot data**: bucket counters are cumulative since measurement began, not automatically request counts over the **last 5 minutes**. When you want quantiles over the last 5 minutes, PromQL must apply `rate(...[5m])` or another window-increase calculation.

| Series / label | Meaning |
| --- | --- |
| `_bucket{le="0.1"}` | Number of observations with latency **≤ 0.1 seconds**, i.e., ≤ 100 ms |
| `_bucket{le="0.3"}` | Number of observations with latency **≤ 300 ms**, **including** observations ≤ 100 ms |
| `_bucket{le="+Inf"}` | Number of observations across all bounds, including extremely slow ones |
| `_count` | Total number of observations; normally equals the `+Inf` bucket for the same label set excluding `le` |
| `_sum` | Sum of observation latencies in **seconds**; used with `_count` to compute the mean |
| `le` | Label describing the bucket boundary; **must be preserved** when computing classic histogram quantiles |

The most important point is **cumulative buckets**. Bucket `le="0.3"` does not record "400 requests between 100 and 300 ms"; it records "800 requests ≤ 300 ms". The number of requests specifically in `(100,300] ms` is `800 - 400 = 400`.

### 2.1. Converting Cumulative Buckets Into Non-Overlapping Intervals

From the snapshot:

| Latency interval | Calculation | Requests in interval |
| --- | --- | ---: |
| ≤ 100 ms | 400 | **400** |
| (100, 300] ms | 800 − 400 | **400** |
| (300, 500] ms | 960 − 800 | **160** |
| (500 ms, 1 s] | 990 − 960 | **30** |
| > 1 s | 1000 − 990 | **10** |
| **Total** | 400 + 400 + 160 + 30 + 10 | **1000** |

Do not sum `400 + 800 + 960 + 990 + 1000` directly because a fast request is counted in **multiple cumulative buckets**. Subtract consecutive cumulative counts to find the count within one interval.

### 2.2. Data Model of a Histogram

```mermaid
flowchart LR
    R["Application measures<br/>each request duration"] --> M["Micrometer / exporter<br/>histogram buckets"]
    M --> A["le=0.1<br/>cumulative counter"]
    M --> B["le=0.3<br/>cumulative counter"]
    M --> C["le=0.5<br/>cumulative counter"]
    M --> D["le=1.0<br/>cumulative counter"]
    M --> E["le=+Inf<br/>total observations"]
    A --> P[Prometheus scrape and TSDB]
    B --> P
    C --> P
    D --> P
    E --> P
    P --> Q["rate + sum by le<br/>histogram_quantile"]
```

Exporters may expose different metric names, such as `http_request_duration_seconds_bucket`, `request_latency_seconds_bucket`, or `checkout_payment_duration_seconds_bucket`. In Spring Boot/Micrometer, `http.server.requests` is commonly exposed as `http_server_requests_seconds` after naming normalization. **Always verify the actual name in `/actuator/prometheus` or `/metrics` before copying PromQL.**

## 3. A Quantile Is a Position in a Distribution, Not an Average

Denote `φ` (*phi*) as the quantile level in the range [0, 1]:

| Percentile | Value of argument `φ` | Question |
| --- | ---: | --- |
| p50 | `0.50` | Estimated value that 50% of observations do not exceed |
| p90 | `0.90` | Estimated value that 90% of observations do not exceed |
| p95 | `0.95` | Estimated value that 95% of observations do not exceed |
| p99 | `0.99` | Estimated value that 99% of observations do not exceed |

Function signature:

```promql
histogram_quantile(phi, histogram_vector)
```

When the input is a **classic histogram**, `histogram_vector` is an instant vector containing bucket series with the `le` label, where each remaining label group identifies **an independent histogram**.

Example:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="checkout"}[5m])
  )
)
```

The result is the **estimated p95 in seconds** for the request group selected by the matcher, based on observations in the 5 minutes preceding query time. To display milliseconds, **multiply by 1000** outside the function.

### 3.1. Why Is the Value Only an Estimate?

Each bucket only tells us **how many observations fell below a boundary**, without storing exact per-request durations. Knowing 400 requests fell in (100, 300] ms, Prometheus **does not know** whether they clustered at 110 ms, 295 ms, or spread evenly. The function must **interpolate** between the two bounds of the bucket containing the quantile.

Therefore:

- Identical bucket counts can correspond to **many different underlying distributions**.
- p95/p99 accuracy is bounded by the **width of the bucket around the quantile**.
- If the bucket containing p95 is too wide, the displayed p95 may appear precise to several decimal places while having substantial real-world error.
- Having a bucket at the SLO threshold measures **fraction ≤ threshold** accurately, whereas quantiles interpolate between adjacent bounds.

## 4. Hand-Calculating p50, p95, and p99 from Reference Data

To illustrate how the function calculates, suppose within **a specific observation window**, the bucket counter increases were determined as:

| Boundary `le` (seconds) | Observations ≤ boundary in window |
| --- | ---: |
| 0.1 | 400 |
| 0.3 | 800 |
| 0.5 | 960 |
| 1.0 | 990 |
| +Inf | 1000 |

This is a **per-window reference dataset**, not simply the raw counter snapshot from Section 2. We assume the buckets are cumulative, consistent, and properly merged across replicas.

With `N = 1000` observations, the target quantile rank is:

\[
r = \varphi \times N
\]

Within a **finite bucket** containing rank `r`, the illustrative linear interpolation is:

\[
\widehat{q}_{\varphi} =
L+\frac{r-C_L}{C_U-C_L}(U-L)
\]

Where:

- `L` and `U`: **lower** and **upper** bounds of the bucket containing the quantile.
- `C_L`: cumulative count at the lower bound.
- `C_U`: cumulative count at the upper bound.
- `r`: target observation rank from `φ`.

This is the interpolation model for understanding **classic histogram buckets with finite bounds**, not a universal formula for every native histogram type. For the first bucket when its upper bound is positive, Prometheus typically assumes a lower bound of 0; special handling for the final `+Inf` bucket is covered later.

### 4.1. p50 — Estimated Median

`φ = 0.50`, so `r = 0.50 × 1000 = 500`. Bucket `le="0.1"` has 400 observations, while `le="0.3"` has 800: rank 500 lies **in (0.1, 0.3] seconds**.

```text
L = 0.1, U = 0.3
C_L = 400, C_U = 800, r = 500

p50 ≈ 0.1 + (500 - 400)/(800 - 400) × (0.3 - 0.1)
    ≈ 0.1 + (100/400) × 0.2
    ≈ 0.15 seconds = 150 ms
```

This means **p50 is estimated at roughly 150 ms**; it does not assert that an actual request took 150 ms or that the raw median equals exactly 150 ms.

### 4.2. p95 — Tail Latency of the Slowest 5% of Requests

`φ = 0.95`, so `r = 950`. Bucket `le="0.3"` reaches 800 observations, and `le="0.5"` reaches 960: rank 950 lies **in (0.3, 0.5] seconds**.

```text
L = 0.3, U = 0.5
C_L = 800, C_U = 960, r = 950

p95 ≈ 0.3 + (950 - 800)/(960 - 800) × (0.5 - 0.3)
    ≈ 0.3 + (150/160) × 0.2
    ≈ 0.4875 seconds = 487.5 ms
```

The result is **p95 ≈ 487.5 ms**, interpolated near the upper edge of the 300–500 ms bucket. Subdividing buckets around 400–500 ms can improve estimation precision (at the expense of higher series count).

### 4.3. p99 — Near the Higher Boundary

`φ = 0.99`, so `r = 990`. Cumulative count at `le="1.0"` is **990**, so in this calculation from the dataset:

```text
L = 0.5, U = 1.0
C_L = 960, C_U = 990, r = 990

p99 ≈ 0.5 + (990 - 960)/(990 - 960) × (1.0 - 0.5)
    ≈ 1.0 second = 1000 ms
```

We know **990/1000 = 99% of observations ≤ 1 second** from the bucket data. Estimated p99 lands right at the 1-second boundary. However, **10 requests > 1 second** still exist; we do not yet know whether those requests took 1.1 seconds or 20 seconds.

### 4.4. Summary Table of Answers

| Percentile | Rank out of 1000 observations | Bucket containing percentile | Estimated value |
| --- | ---: | --- | ---: |
| **p50** | 500 | (0.1, 0.3] s | **0.150 s = 150 ms** |
| **p95** | 950 | (0.3, 0.5] s | **0.4875 s = 487.5 ms** |
| **p99** | 990 | (0.5, 1.0] s | **1.000 s = 1000 ms** |

**Do not treat these three values as averages, maximums, or exact per-observation latencies.** They are strictly **estimated percentiles** of a distribution compressed into buckets.

## 5. From Exporter Histograms to Real Prometheus Data

For `histogram_quantile()` to work on a **classic histogram**, the exporter must actually expose `_bucket{le="..."}` series for the target meter. Never assume having a `Timer` or `_count` means buckets are enabled.

In modern Spring Boot/Micrometer, for the HTTP server metric `http.server.requests`, a reference configuration in `application.properties` looks like:

```properties
# Enable bucketed histograms for aggregatable percentile calculations.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# Add buckets at critical SLO thresholds.
management.metrics.distribution.slo.http.server.requests=100ms,300ms,500ms,1s

# Bound the range of buckets generated for the percentile histogram.
management.metrics.distribution.minimum-expected-value.http.server.requests=5ms
management.metrics.distribution.maximum-expected-value.http.server.requests=3s

# Allow Prometheus to read the endpoint via Actuator.
management.endpoints.web.exposure.include=health,info,prometheus
```

The application must include the Actuator and Prometheus registry dependencies matching the **Spring Boot BOM** in use, e.g., `spring-boot-starter-actuator` and `micrometer-registry-prometheus`. Depending on Micrometer version, auto-instrumentation and metric names can vary. **Inspect versions in your dependency tree** instead of mixing incompatible Prometheus client libraries manually.

Call a real business endpoint, then inspect the metrics response body:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

This command targets Unix shells; on Windows, inspect the content using an equivalent tool. Paths may differ if the application configures a separate management port or custom Actuator base path.

**Exporter-side checklist:**

- At least one `http_server_requests_seconds_bucket{...,le="..."}` series exists for the recorded request labels.
- A `le="+Inf"` bucket and appropriate finite buckets are present.
- Matching `_count` and `_sum` exist for the exact same label set **excluding `le`**.
- For identical remaining labels, bucket values are **non-decreasing** in upper-bound order.
- The URI label represents a **template** like `/orders/{id}`, not raw order/user IDs that cause cardinality explosion.
- The endpoint is protected by appropriate network controls and policies, not exposing all Actuator endpoints publicly.

If `_count` has data while `_bucket` is absent, you have no evidence that classic histograms are properly exported. If the endpoint emits buckets yet Prometheus queries find nothing, inspect **scrape targets, metric relabeling, ingestion errors, labels, and query time**.

### 5.1. Scraping Each Instance Individually

```yaml
scrape_configs:
  - job_name: checkout-spring
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Prometheus should scrape **each process/replica individually**, not through a load balancer hitting random backends. If independent replicas' bucket counters get mixed under the same target labels, `rate()` can detect false resets or produce inconsistent curves.

When using service discovery, verify that `instance` and identifying labels continue distinguishing each source. A query can **aggregate replicas at the PromQL layer** purposefully, but bucket identities must never be merged before ingestion.

## 6. Writing Syntactically Correct p50, p95, and p99 in PromQL

Suppose job `checkout-spring` exposes the classic histogram `http_server_requests_seconds_bucket`. To compute percentiles across **all job traffic** over a 5-minute window:

**p50:**

```promql
histogram_quantile(
  0.50,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**p99:**

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

The three queries differ only in `φ`. If bucket boundaries are in **seconds**, the output is also in **seconds**, not milliseconds. You can convert to ms:

```promql
1000 * histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

If the p95 query returns `0.4875`, display **487.5 ms** after multiplying by 1000, or keep Grafana's unit set to seconds and let it format appropriately. **Never both multiply by 1000 and configure the dashboard to interpret the result as seconds**, which displays wrong units.

### 6.1. Reading Inside Out

```mermaid
flowchart TD
    A["http_server_requests_seconds_bucket<br/>with job and labels"] --> B["[5m]: multiple samples per series"]
    B --> C["rate(): bucket counter per second<br/>per series, handling counter resets"]
    C --> D["sum by (le): sum across replicas<br/>and dropped labels"]
    D --> E["histogram_quantile(φ,...):<br/>estimate quantile of merged distribution"]
    E --> F["Result in seconds<br/>optionally × 1000 for ms"]
```

The order is **data source → range → per-series rate → sum by bucket → quantile estimation**. Reversing the order can lose reset information, bucket structure, or statistical meaning.

### 6.2. Can You Use `increase()`?

`histogram_quantile()` reads the **relative magnitudes of buckets**. For a classic histogram, a query using `increase()` over the same window yields an equivalent quantile semantically when data is consistent:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    increase(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Nevertheless, **`rate()` is the standard choice and fits recording rules well**: it returns per-second rates, handles detected counter resets before aggregation, and avoids scaling artifacts. `increase()` is handy when interpreting total window growth, though extrapolation means individual bucket increases may be non-integer. **Do not feed raw lifetime bucket counters** if the goal is p95 over the last 5 minutes.

## 7. Choosing Aggregation Granularity: Instance, Service, Route, and Status

The second argument to `histogram_quantile()` may contain multiple independent histograms. For classic histograms, every unique label group **excluding `le`** defines a separate histogram. You decide which labels to keep in `sum by (...)`.

### 7.1. p95 Across All Replicas of a Service

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

This query returns **one p95 per service** that has histogram data. `instance` is aggregated away. If your system runs multiple clusters sharing the same service name, consider:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Only include `cluster`, `namespace`, and `service` when the exporter or target labels **actually contain** them. For metrics lacking those labels, grouping by them will not synthesize cluster/service names.

### 7.2. Per-Instance p95

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

This keeps `instance` to compare latency across replicas and spot an unusually slow replica. However, **per-instance p95 is not service-wide p95**. To evaluate overall user experience, aggregate replica buckets **before** calling the quantile function.

### 7.3. p95 by URI Template

Spring Boot may attach a `uri` label to the HTTP server meter. Example:

```promql
histogram_quantile(
  0.95,
  sum by (service, uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",
      uri!="/actuator/prometheus"
    }[5m])
  )
)
```

The result gives p95 by **URI template**. Verify whether the real exporter includes `uri` and how it labels 404s or unmatched routes. Filtering `uri!="/actuator/prometheus"` is merely illustrative: if your app already excludes Actuator from instrumentation or uses another path, that filter has no additional effect.

**Cardinality trap:** never use `/orders/123` and `/orders/124` as two distinct label values per request. Labeling `uri="/orders/{id}"` keeps data stable and prevents series explosion.

### 7.4. p99 by HTTP Method

```promql
histogram_quantile(
  0.99,
  sum by (service, method, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[10m])
  )
)
```

A 10-minute window illustrates that higher percentiles often need more data. If a request is rare, even 10 minutes may contain too few samples for a stable p99.

### 7.5. Should HTTP 2xx and 5xx Be Combined in the Same Histogram?

It depends on your **SLI definition**. A request returning 500 in 20 ms can make latency distributions look "faster" even while the service is failing badly. If the target is latency of **successful requests**, filter outcome labels appropriately; if the SLO includes every request, do not drop errors arbitrarily.

For example, if the metric has a `status` label:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",
      status=~"2.."
    }[5m])
  )
)
```

Here p95 evaluates only 2xx requests, not all traffic. Document the filter clearly in dashboard titles and alert descriptions; never compare a 2xx-only p95 against an all-requests SLO and draw false conclusions.

## 8. You Cannot Average Per-Replica p95s to Get Service-Wide p95

A common mistake:

```promql
avg(
  histogram_quantile(
    0.95,
    sum by (instance, le) (
      rate(http_server_requests_seconds_bucket{
        job="checkout-spring"
      }[5m])
    )
  )
)
```

This query computes the **arithmetic mean of per-instance p95s**, not the **95th percentile of all requests**. Quantiles in general are **not additive or linear** like sum or count.

### 8.1. Concrete Numerical Counterexample

Suppose two replicas operate in the same window:

| Replica | Request count | Actual latency distribution (simplified) |
| --- | ---: | --- |
| **A** | 100 | All 100 requests take 100 ms |
| **B** | 900 | All 900 requests take 2 seconds |

A's p95 is roughly 100 ms; B's p95 is roughly 2 s. Taking the **unweighted average** of the two p95s yields:

```text
(0.1 + 2.0) / 2 = 1.05 seconds
```

Yet **90% of all requests** hit replica B and took 2 seconds; the **actual p95 across all 1000 requests** is around 2 seconds, **not 1.05 seconds**. With classic histograms, bucket outputs are still **bucket-dependent estimates**, yet this example shows why averaging local p95s is fundamentally wrong.

Even a **request-weighted average** of per-replica p95s fails to produce the true global p95. To aggregate properly, **sum buckets with standardized boundaries** across all replicas first, then compute the quantile on the merged histogram.

### 8.2. Correct Query

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

This constructs a **merged histogram of the same request population**. Bucket series must share consistent semantics and boundaries across replicas; if some replicas omit a boundary that others emit, summing can yield a histogram structure that fails to reflect total traffic properly.

**Do not scrape a single load balancer** just to "get pre-aggregated numbers." That causes the scraper to alternate between independent replica counters under one target label, corrupting `rate()`. Scrape per-instance first, then aggregate intentionally in PromQL.

## 9. Distinguishing p95 from SLO Threshold Compliance Rate

Suppose the service SLO states:

> At least **99% of requests** must complete within **300 ms**.

Two closely related yet distinct questions arise:

1. **What is the current p99?** Use `histogram_quantile(0.99, ...)` to **estimate**.
2. **What percentage of requests are ≤ 300 ms?** Use the **`le="0.3"` bucket** (if exposed by the exporter) to **directly count the compliance ratio**.

Using the reference dataset from Section 4, `800/1000 = 0.8 = 80%` of requests are ≤ 300 ms. Therefore the **99% ≤ 300 ms** objective is clearly **missed**, regardless of any p99 interpolation error.

### 9.1. Query for Fraction ≤ 300 ms

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring",le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-spring"
  }[5m])
)
```

The numerator is the rate of observations in the **≤ 0.3 s** bucket; the denominator is the rate of **all observations** in the same request population. For the simulated window data 800/1000, the result is **0.8**. In practice, `rate()` handles resets and boundary extrapolation, so rate-based ratios may differ from ratios read off **one lifetime counter snapshot**.

**Check carefully:**

- Bucket `le="0.3"` must **genuinely exist** on **every replica** included in the denominator. If one replica omits that bucket, the numerator misses traffic while the denominator includes that replica, skewing the ratio downward.
- `job`, `service`, `uri`, `method`, and `status` filters must cover identical scopes in numerator and denominator.
- Under **zero traffic**, the denominator can be 0: division may return `NaN` or an empty result. Define an explicit "insufficient traffic to evaluate" policy separately.
- If `metric_relabel_configs` drops certain buckets, the exporter may still serve them while TSDB **lacks** the expected bucket.

### 9.2. Fraction of Requests Slower Than 300 ms

```promql
1 -
(
  sum(
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",le="0.3"
    }[5m])
  )
  /
  sum(
    rate(http_server_requests_seconds_count{
      job="checkout-spring"
    }[5m])
  )
)
```

The theoretical result on the reference dataset is `1 - 0.8 = 0.2`, meaning **20% of requests took longer than 300 ms**. Multiply by 100 outside if you want percentages.

For a **fixed-threshold** objective, counting directly via the bucket at the SLO bound is usually clearer and more exact than interpolating a percentile and comparing against the bound. Histogram quantiles remain valuable for seeing **where the tail sits**, spotting trends, and deciding future bucket bounds.

## 10. Crucial Rule: `rate()` Before `sum()`

Classic histogram buckets are **counters**. When an instance restarts, bucket values can drop back to 0 and resume counting; `rate()` adjusts for **observed** resets per series.

**Correct:**

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring"
  }[5m])
)
```

**Do not sum raw counters first and take the rate afterward:**

```text
rate(sum by (le) (http_server_requests_seconds_bucket)[5m])
```

The line above **illustrates the wrong direction** and is not valid standard range-selector syntax after an aggregation. Even when rewritten as a **subquery** to make similar syntax valid, summing raw counters across replicas prior to `rate()` can **mask one replica's reset** via another replica's increase.

Consider two replicas' counters at two timestamps:

```text
              Replica A     Replica B      Sum
12:00            100           200         300
12:01              5           310         315
```

A's counter dropped from 100 to 5 (reset) while B grew by 110. The sum grew from 300 to 315, so looking only at the raw sum hid the reset completely. For histograms, each bucket is a counter, so compute `rate` on **each original series** before `sum by(le)`.

### 10.1. How Big Should `[5m]` Be?

- `scrape_interval=15s`: a 5-minute range usually holds plenty of samples for a smoother rate than a 30-second range.
- `scrape_interval=60s`: a 1-minute range normally lacks two samples for a counter rate; a longer window is required.
- Services handling a few requests/minute: p99 over 5 minutes can swing wildly due to low observation count even when Prometheus scrapes cleanly.
- A 1-hour range smooths results further but **masks short-lived spikes** and slows incident detection.

Operational rule: pick a range covering **at least a few scrape cycles** and containing **enough requests** for high quantiles to remain meaningful. A common starting point is at least **four times the scrape interval**, validated against sample counts, variance, and alerting latency requirements.

### 10.2. Rate and Low Sample Counts

`rate()` operates on **time-series counter samples**, whereas percentiles depend on **latency observations** accumulated in the histogram. Those are two different "sample counts":

1. **Number of scrapes** in the range: enough needed to estimate bucket rates from counters.
2. **Actual number of requests** in that range: enough needed to estimate p95/p99 reliably in statistics.

A histogram with 20 scrapes yet only **3 requests** yields valid rates, yet p99 reflects almost nothing beyond those tiny observations. Conversely, a busy service that just started with only one scrape sample cannot yet produce a 5-minute rate.

## 11. Edge Cases of `histogram_quantile()`

### 11.1. The `+Inf` Bucket Is Mandatory

For classic histograms, each histogram group requires the final `le="+Inf"` bucket. The function needs total observation count and boundaries to locate the quantile rank. If the final bucket is missing or too few buckets exist, the result can be **NaN** instead of a useful quantile.

**Never drop `+Inf` merely because its value matches `_count`.** It is a structural component of classic histograms, not an optional redundant series.

### 11.2. When the Quantile Falls in the Top `+Inf` Bucket

The `+Inf` bucket has no finite upper bound for interpolation. When the quantile rank lands in **this top bucket**, Prometheus returns the **finite upper bound of the bucket immediately preceding `+Inf`**, unable to tell how far the true tail extends.

In the reference table, asking for p99.9 (rank 999/1000) lands between `le="1.0"` (990) and `+Inf` (1000). The function cannot interpolate from 1 second to infinity, so classic histogram output **is capped at the prior finite bound, 1 second**, even if the slowest 10 requests actually took far longer.

**Consequence:** seeing p99.9 = 1 second does not guarantee 99.9% of requests ≤ 1 second if the histogram truncated the tail above 1 second. Extend bucket boundaries into the tail region or use complementary tools like traces/logs when investigating extreme slow requests.

### 11.3. When the Quantile Falls in the First Bucket

If the upper bound of the lowest finite bucket is **positive**, Prometheus assumes a lower bound of **0** during classic histogram interpolation. Thus estimated p50 can fall **below the first bucket's boundary** without an explicit bucket at 0.

This does not prove true observations are uniformly spread from 0 to the first bound; it is simply the interpolation rule when finer detail is absent. If observations cluster tightly near the low boundary, add smaller buckets to improve resolution.

### 11.4. Non-Monotonic Histograms

Cumulative classic histograms must satisfy:

```text
bucket(le=0.1) <= bucket(le=0.3) <= ... <= bucket(le=+Inf)
```

After `rate()` and aggregating float samples, tiny floating-point rounding differences occasionally occur; or input data may genuinely conflict due to mismatched boundaries, missing series, or mixed labels. Modern Prometheus versions **enforce monotonicity** during classic `histogram_quantile()` computation and emit an **informational annotation** in query results for substantial adjustments.

Do not treat receiving a p95 number as proof that all buckets are healthy. If you see an annotation like **input to histogram_quantile needed to be fixed for monotonicity**, verify:

- Does the same histogram group include all `le` boundaries and `+Inf`?
- Do all replicas share identical bucket configurations, or is a rollout mixing versions?
- Did pre-ingestion relabeling drop identifying labels, mixing buckets across sources?
- Is a custom exporter emitting non-cumulative buckets, or did a metric relabel rule drop data?

**Never "fix" this by deleting the `le` label**: doing so destroys bucket identities and breaks histogram structure.

### 11.5. Zero Observations and Undefined Values

If a histogram receives zero observations in the window, bucket increases may all be 0 and the quantile can be **NaN**. If a selector matches no series, the expression returns an **empty vector**. These two states differ:

- **NaN:** a calculation ran, but no meaningful quantile is defined from the data.
- **Empty vector:** no matching histogram exists, or structure/samples are insufficient to emit a result element.

Never blindly convert NaN or no-data into **0 seconds**: 0 is a real latency meaning something entirely different from "unmeasured." In alerts, define separate rules for low traffic, missing targets, and absent series.

### 11.6. Bounds on the `φ` Argument

`histogram_quantile(φ, ...)` expects a valid quantile fraction in [0,1]. Values `φ < 0` or `φ > 1` trigger special PromQL output rules (such as negative/positive infinity), not operational percentiles. For p50/p95/p99, write `0.50`, `0.95`, `0.99`—never confuse them with `50`, `95`, `99`.

**Note:** `histogram_quantile(95, ...)` is not p95. Use `0.95`.

## 12. How Classic Histograms and Native Histograms Differ for Quantiles

Prometheus also supports **native histograms**, where a single histogram sample carries bucket/count structure internally instead of separate float `_bucket{le="..."}` series. `histogram_quantile()` supports both formats, though the input vector is constructed differently.

| Topic | Classic histogram | Native histogram |
| --- | --- | --- |
| Input data | `_bucket{le=...}`, `_count`, `_sum` series | Histogram samples containing bucket/count structure |
| During `sum by(...)` | **Must preserve `le`** per histogram | **No `le` needed**; `sum` merges histogram samples |
| p95 query | `histogram_quantile(0.95, sum by(le)(rate(foo_bucket[5m])))` | `histogram_quantile(0.95, sum(rate(foo[5m])))` |
| Interpolation | Linear inside finite classic buckets | Depends on native schema; standard buckets use exponential interpolation |
| Series cost | Each `le` is a separate series | Fewer series possible, though storage/read cost per histogram sample differs from floats |

**Classic:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**Native (only when the metric is genuinely a native histogram):**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      job="checkout-spring"
    }[5m])
  )
)
```

Do not run native expressions against a nonexistent metric name or one emitting only classic `_bucket` series. Likewise, do not strip `le` from classic histograms to imitate native syntax. Check exposition metric type, Prometheus version, and ingestion configuration. When upgrading a client or pipeline from classic to native/NHCB, re-verify queries, histogram rules, label sets, and estimation behavior.

### 12.1. Why Native Interpolation Differs from Classic

Classic histograms store discrete buckets with explicit upper bounds, so Prometheus uses linear interpolation within finite buckets. Native histograms can store buckets using a **standard exponential bucket schema** and apply exponential interpolation suited to that layout, or linear interpolation for custom buckets. Consequently, do not expect identical p95 numbers to four decimal places when switching representations on the exact same underlying observations.

A migration test criterion should **not** be "p95 must match identically to 4 digits." Verify trends, error bounds appropriate to the bucket layout, and business SLOs while understanding the estimator change.

## 13. Designing Buckets Around SLOs and Managing Cardinality

Obtaining practically useful p95/p99 precision depends first on **how bucket boundaries are configured in the exporter**.

Suppose the checkout service has these goals:

- 99% of requests finish within **300 ms**.
- Need to investigate requests taking **over 1 second**.
- Typical durations fall in **30–250 ms**, with occasional multi-second tails.

A suggested set of finite boundaries:

```text
0.05, 0.10, 0.20, 0.25, 0.30, 0.40, 0.50, 1.0, 2.0, 3.0 (seconds)
+Inf (required for classic histograms)
```

There is no "one-size-fits-all" bucket list. For batch jobs lasting tens of seconds, these bounds are far too short; for APIs requiring sub-20 ms latency, a 50 ms lowest bucket is too coarse. **Place buckets tightly where decisions happen**: around SLO thresholds and tail bands you genuinely need to distinguish.

### 13.1. Error Is Governed by Bucket Width

In the dataset from Section 4, p95 fell in `(0.3, 0.5]`. We only know the true p95 lies somewhere across that **200 ms**-wide span, not the exact latency of request 950.

To pin down p95 more tightly around 450–500 ms, you could add 0.4, 0.45, and 0.5 s boundaries. Yet every extra boundary adds a bucket series for **every label combination**.

If the SLO is 300 ms, having an exact **`le="0.3"`** bucket is especially valuable because it measures threshold compliance **without interpolation**.

### 13.2. Estimating Classic Histogram Series Count

Suppose instrumentation produces:

- 12 URI templates.
- 4 HTTP methods.
- 5 active status codes.
- 20 instances.
- 15 bucket boundaries **including `+Inf`**.

Maximum theoretical label combinations assuming all combinations occur:

```text
12 × 4 × 5 × 20 = 4,800 label combinations
4,800 × (15 buckets + 1 _sum + 1 _count)
      = 81,600 series
```

This is a **theoretical estimate for the assumed dimensions**, not a guaranteed live series count. Some combinations never occur or the exporter adds extra labels; additional histograms also add series. Still, it demonstrates how bucket counts and labels **multiply each other's cost**.

Resulting risks:

- More buckets increase application-side instrumentation memory and CPU overhead.
- Prometheus must scrape, parse, and ingest more samples.
- TSDB, remote write, and PromQL may consume more CPU, RAM, and storage.
- If a route is instrumented with dynamic URI IDs, cardinality can explode far beyond estimates.

### 13.3. Balancing Recommendations

1. Focus detailed histograms on **meters actually backing SLIs/SLOs**.
2. Use **bounded-cardinality labels**: method, status, URI template, service, namespace; never attach request ID, session ID, or user ID.
3. Configure min/max expected values and meaningful SLO buckets rather than enabling hundreds of unneeded buckets.
4. Track `scrape_samples_scraped`, bucket series counts, and scrape duration before and after changes.
5. Keep bucket configurations consistent across replicas during rollouts; if changing layouts, canary and verify aggregations carefully.

**Do not drop arbitrary buckets in metric relabeling** and keep running old p95 queries. If fewer buckets are genuinely required, change the distribution settings at the exporter source and update all SLOs/panels that depended on removed bounds.

## 14. Workflow for Debugging Empty, NaN, or Anomalous p95

When `histogram_quantile()` returns no data, negative/weird numbers, or jumps after a deployment, inspect **layer by layer** before touching alert thresholds.

```mermaid
flowchart TD
    A["p95/p99 anomalous or missing"] --> B{"Target scrape succeeding?"}
    B -->|No| C["Check up, Targets, HTTP, timeout, auth"]
    B -->|Yes| D{"Exporter actually exposes _bucket and +Inf?"}
    D -->|No| E["Check Micrometer config and registry version"]
    D -->|Yes| F{"All buckets entering TSDB?"}
    F -->|No| G["Check metric relabel, sample limits, ingest errors"]
    F -->|Yes| H{"rate and sum by le valid?"}
    H -->|No| I["Check window, counter resets, le, labels, request count"]
    H -->|Yes| J{"Buckets consistent and sufficiently resolved?"}
    J -->|No| K["Compare layouts across replicas, cardinality, monotonicity"]
    J -->|Yes| L["Check interpolation error, traffic filter, SLO, units"]
```

### 14.1. Step-by-Step Diagnostic Queries

**Step 1 — Is the target UP?**

```promql
up{job="checkout-spring"}
```

**Step 2 — Are bucket series being ingested?**

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

**Step 3 — Are `+Inf` and the SLO bucket present?**

```promql
http_server_requests_seconds_bucket{
  job="checkout-spring",le="+Inf"
}
```

```promql
http_server_requests_seconds_bucket{
  job="checkout-spring",le="0.3"
}
```

**Step 4 — Count exposed buckets per instance:**

```promql
count by (instance) (
  http_server_requests_seconds_bucket{
    job="checkout-spring"
  }
)
```

This count also depends on `uri,method,status` combinations per instance. Instances do not necessarily have identical bucket series counts if traffic differs; compare a specific label group when verifying configuration parity.

**Step 5 — Compute per-bucket rates before aggregation:**

```promql
rate(http_server_requests_seconds_bucket{
  job="checkout-spring",uri="/checkout"
}[5m])
```

**Step 6 — Sum by `le` and inspect distribution shape:**

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

Summed values must remain **non-decreasing** by `le` within floating-point tolerances. If `le="0.5"` is noticeably lower than `le="0.3"`, inspect source data, labels, layout, and relabeling.

**Step 7 — Finally compute p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",uri="/checkout"
    }[5m])
  )
)
```

An empty result at **Step 2** is not an interpolation bug; it is missing input data. An inconsistent bucket set at **Step 6** should never be "fixed" by forcing p95 to 0.

### 14.2. Checking Request Density

If traffic is too low, p99 can fluctuate wildly. Check total rate:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

Estimated requests over 5 minutes:

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

`increase()` handles resets and extrapolates, so it **does not have to be an integer** even though real-world request counts are whole numbers. Do not confuse this with scraper sample counts: this measures **business requests**, whereas scrapes count metric collections.

### 14.3. Comparing Exporter Output with Prometheus

If the HTTP exporter shows buckets while PromQL returns nothing:

- Verify `metrics_path`, `scheme`, target port, and error messages under **Status → Targets**.
- Check `metric_relabel_configs` for rules dropping `_bucket` series or the `le` label.
- Check limits like `sample_limit`, relabeled labels, and ingestion error messages.
- Verify timestamps: does the metric have fresh samples inside the `[5m]` window?
- If the exporter emits its own stale timestamps, `up=1` does not guarantee current business metrics.

**Common mistake:** accidentally writing:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

This strips bucket identities within the same histogram, risking duplicate label sets and dropped samples. **Never use `labeldrop` on `le`** to cut cardinality.

## 15. Putting Quantiles Into Recording and Alerting Rules

### 15.1. Recording Rules for Service p50/p95/p99

Illustrative rules file:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:p50_rate5m
        expr: |
          histogram_quantile(
            0.50,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )

      - record: service:http_request_duration_seconds:p95_rate5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )

      - record: service:http_request_duration_seconds:p99_rate5m
        expr: |
          histogram_quantile(
            0.99,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )
```

This rule set lets dashboards read periodically precomputed percentiles, reducing repeated evaluation of long expressions. It does not make percentiles any more accurate or compensate for missing data. Verify that `service` exists and uniquely identifies the workload; if multiple clusters share `service`, group by `cluster`/`namespace` too.

### 15.2. High p95 Alert with a Sufficient-Traffic Condition

Example alert when p95 exceeds **500 ms** and the service receives at least **1 request/second** in the same window:

```yaml
groups:
  - name: checkout-latency-alerts
    rules:
      - alert: CheckoutHighP95Latency
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (service, le) (
                rate(http_server_requests_seconds_bucket{
                  job="checkout-spring"
                }[5m])
              )
            ) > 0.5
          )
          and on(service)
          (
            sum by (service) (
              rate(http_server_requests_seconds_count{
                job="checkout-spring"
              }[5m])
            ) >= 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Latency p95 for {{ $labels.service }} exceeded 500 ms"
          description: "Check buckets, traffic, p99, and SLO compliance ratio."
```

Explanation:

- `> 0.5` is in **seconds**, so the threshold equals **500 ms**.
- `and on(service)` requires the service to appear **on both sides**: high p95 and sufficient traffic.
- `[5m]` is the histogram computation window, while `for: 10m` requires the expression to stay true across evaluations long enough; do not swap their meanings.
- The 1 request/second threshold is illustrative; real SLOs may need different traffic levels, windows, and exception-filtering rules.
- If a service loses its entire histogram, the expression may become **empty** rather than firing. Keep separate alerts for `up`, expected target count, and no-data.

### 15.3. Validating Rules Configuration

```bash
promtool check rules checkout-latency.rules.yml
```

This checks rule syntax and file structure; it **does not prove actual bucket data is complete** or that quantiles match SLOs. Test queries against staging/canary data and verify labels/traffic scopes before rolling out alerts broadly.

### 15.4. When to Alert on SLO Ratio Instead of p95

If the SLO is "99% of requests ≤ 300 ms", you can alert directly when the **SLO compliance ratio drops below 0.99**, given sufficient traffic:

```promql
(
  sum by (service) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",le="0.3"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_server_requests_seconds_count{
      job="checkout-spring"
    }[5m])
  )
) < 0.99
```

This measures the **exact ratio at the 300 ms boundary**, avoiding p99 interpolation. However, add a minimum-traffic condition, verify **every instance** exports `le="0.3"`, and standardize how invalid requests are excluded before production use. Mature SLO alerting also considers multi-window burn rates rather than a single 5-minute threshold.

## 16. Lab from Exporter to p95 Output

Lab objective: **create and verify a latency histogram with at least four finite bounds, read results in Prometheus, and compare against manual calculation**.

### Step 1 — Enable the Metric

In a staging/lab Spring Boot environment, add Actuator, the Prometheus registry, and configure the `http.server.requests` histogram per Section 5. If the app already exposes the histogram, simply verify configuration rather than re-declaring it.

Create a test business endpoint with controlled latency and traffic. **Never deploy an arbitrary sleep endpoint in production** just to generate test data; client-supplied sleep durations can become a DoS vector.

### Step 2 — Generate Requests

Unix shell example (run only when the endpoint exists and testing is authorized):

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl -fsS -o /dev/null http://localhost:8080/checkout
done
```

These are just initial requests to initialize the meter; p99 from 10 requests **must not be treated as statistically stable**. To benchmark percentiles, run an adequate workload in an isolated environment and observe across multiple scrape cycles.

### Step 3 — Read the Metrics Endpoint

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

Record the actual `le` bounds, especially `0.1`, `0.3`, `0.5`, `1.0`, and `+Inf` if configured. Never assume every registry version emits **that exact** boundary set without verifying.

### Step 4 — Inspect the Prometheus Target

Open **Status → Targets** and check:

- Is the target `up=1`?
- Does `metrics_path` point to `/actuator/prometheus`?
- Are scrape interval and timeout appropriate for the exporter?
- Is there a target for **each replica** to be monitored?

### Step 5 — Query Raw Buckets, Rates, and p95

Run sequentially:

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring"
  }[5m])
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

At this step, if raw buckets exist yet `rate` is empty, check the **number of scrape samples in 5 minutes** before assuming `histogram_quantile` is broken.

### Step 6 — Read p50/p95/p99 Side by Side

In Grafana, create three panels sharing the same:

- Query range and `[5m]` window.
- `job/service/uri/status` filters.
- Display unit (**seconds**, or consistently converted to ms).
- Aggregation over the same replica set.

If p99 climbs while p50 stays flat, tail latency may be degrading for a smaller subset of requests. Still check **traffic volume and histogram layout** before drawing conclusions from the graph.

### Step 7 — Compare Against Reference Data

Use the 1,000-request table in Section 4 to calculate by hand. You can construct a **simulated dataset** with those exact bucket increments and compare `histogram_quantile` interpolation output, while keeping simulated increments distinct from live lifetime counters in the app.

**Passing criteria:** explain why p50 ≈ 150 ms, p95 ≈ 487.5 ms, and p99 ≈ 1 second on the reference dataset; prove the real endpoint exposes `+Inf` and expected bounds; production-like queries follow `rate → sum by le → histogram_quantile`.

## 17. Practice Exercises with Answers

### Exercise 1 — Hand-Calculate p50 and p95

A simulated histogram has **100 requests** in a window, with cumulative buckets:

| `le` (seconds) | Total requests ≤ `le` |
| --- | ---: |
| 0.1 | 20 |
| 0.2 | 60 |
| 0.5 | 90 |
| 1.0 | 100 |
| +Inf | 100 |

**Question:** Compute p50 and p95 via classic histogram linear interpolation; state results in seconds and milliseconds.

**p50 answer:** rank `0.5 × 100 = 50` lies in (0.1,0.2] because count rises 20 → 60:

```text
p50 ≈ 0.1 + (50 - 20)/(60 - 20) × (0.2 - 0.1)
    ≈ 0.175 s = 175 ms
```

**p95 answer:** rank `95` lies in (0.5,1.0] because count rises 90 → 100:

```text
p95 ≈ 0.5 + (95 - 90)/(100 - 90) × (1.0 - 0.5)
    ≈ 0.75 s = 750 ms
```

Both results are **estimates**; bucket data does not reveal exact durations of individual requests inside those intervals.

### Exercise 2 — Comparing Against a 300 ms SLO

Reusing the Section 4 reference data: out of 1000 requests, 800 requests are ≤ 300 ms.

**Question:** Is "99% of requests ≤ 300 ms" met? Out of 1000 requests, how many exceeded 300 ms?

**Answer:** The compliance ratio is `800/1000 = 0.80`, or **80%**, below 99%. There are **200** requests slower than 300 ms. Measure this ratio via `le="0.3"` divided by `_count`; you **do not** need to interpolate p99 to know the SLO is breached.

### Exercise 3 — Why Not Average Per-Instance p95s?

Replica A serves 100 requests, all 100 ms. Replica B serves 900 requests, all 2 seconds.

**Question:** Is the service's true p95 close to the average `(0.1+2)/2 = 1.05s`?

**Answer:** **No.** Roughly 90% of requests went to B at 2 seconds, so the **true** p95 across all 1000 observations is 2 seconds. A classic histogram estimates near that level depending on bucket layout, but you can never obtain it by averaging individual p95s. The right formula is to **sum standardized buckets across all instances, then run `histogram_quantile()`**.

### Exercise 4 — Writing Service p95 in PromQL

You have a classic histogram `http_server_requests_seconds_bucket` with labels `cluster`, `service`, `instance`, `uri`, `method`, `status`, `le`.

**Requirement:** compute p95 per service within each cluster over 5 minutes; **do not** split percentiles by replica or HTTP method.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Because `instance,uri,method,status` are omitted from `by(...)`, the query merges them into the same distribution. If the goal were successful-request p95 per URI, you would keep `uri` and filter `status` appropriately; never apply the query above to every SLI without defining the observation population.

### Exercise 5 — Spotting a Query Broken by Dropping `le`

A colleague writes:

```promql
histogram_quantile(
  0.99,
  sum by (service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Question:** What is wrong?

**Answer:** `sum by(service)` **dropped the `le` label**; classic histogram data loses its bucket boundaries. Fix it with `sum by(service,le)`. This differs from native histograms, where buckets reside inside the sample so grouping **does not require `le`**.

### Exercise 6 — Distinguishing Missing Buckets from Zero Traffic

Suppose `up{job="checkout-spring"}=1`, yet p99 returns NaN. List at least three diagnostic checks.

**Answer:**

1. Query raw `http_server_requests_seconds_bucket` to see whether the histogram exists and includes `+Inf` plus required boundaries.
2. Query `sum by(le)(rate(...[5m]))` to check if bucket rates return data, have enough scrape samples, and are cumulative.
3. Query `sum(rate(http_server_requests_seconds_count[5m]))` to see if new requests arrived in the window; if count-rate is 0, quantiles can be undefined.
4. Compare the HTTP exporter output against Prometheus for buckets dropped by `metric_relabel_configs` or ingestion errors.
5. Verify whether the pipeline is ingesting **native histograms** rather than classic `_bucket` series.

Never fix this by replacing NaN with 0 ms and claiming the service is fast.

### Exercise 7 — Why Is p99.9 Capped at 1 Second?

A histogram has highest finite bucket `le="1.0"` with count 990, and `+Inf` with count 1000.

**Question:** If the 10 requests above 1 second actually took 10 seconds, does classic `histogram_quantile(0.999,...)` prove true p99.9 is 1 second?

**Answer:** **No.** The p99.9 rank is 999, which falls in the `+Inf` bucket. The function lacks a finite upper bound to interpolate against, so it returns the immediately preceding finite bound (1 second). That is an **information limit of the bucket layout**, not proof the tail stopped at 1 second. Add finite buckets at marks like 2, 5, or 10 seconds if you need to resolve further into the tail.

### Exercise 8 — Rate First or Sum Buckets First?

Two instances emit histogram counters; one just restarted. A colleague suggests summing raw buckets across both instances first, then taking the rate.

**Answer:** That can erase the counter reset signal from one instance while the other keeps increasing. Use:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Follow **per-series rate** → **sum by `le`** → **quantile**. Do not mix backends behind a load balancer prior to scraping.

### Exercise 9 — Calculating Cardinality

An app has 10 URIs, 3 methods, 4 status codes, 8 instances, and 20 buckets including `+Inf`. Assume every combination occurs, plus `_sum` and `_count`.

**Answer:** `10 × 3 × 4 × 8 = 960` label combinations. Each combination produces `20 + 2 = 22` series, totaling **21,120 series**. This is a simulated calculation; attaching `user_id` with millions of values inflates cardinality vastly more and causes heavy ingestion/TSDB costs.

## 18. Common Error Matrix

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `_count` present but no `_bucket` | Percentile histogram/SLO buckets disabled or different meter name | Inspect Micrometer config and actual exposition |
| p95 empty even though `up=1` | Missing metric, range too short, relabel drop, wrong labels | Inspect raw series, rate, sample count, Targets |
| p95 is NaN | Zero observations, too few buckets, or broken structure | Check `+Inf`, count-rate, monotonicity |
| p95/p99 suspiciously identical | Both quantiles fall in a wide bucket or `+Inf` | Expand tail buckets, check traffic volume |
| p99 equals largest finite upper bound | Quantile landed in `+Inf` bucket | Add finite buckets at higher latencies |
| p95 shifts after scaling | Bad grouping, querying single instance, or scraping via LB | Merge buckets per instance preserving `le` |
| Service p95 differs from avg of replica p95s | Quantiles are not linear | Never use `avg(p95)`; merge histograms first |
| False alert because one replica lacks 300 ms bucket | SLO numerator misses an instance included in denominator | Standardize bucket layout across all replicas |
| Unit mismatch between seconds and ms | Multiplied by 1000 at wrong layer or wrong panel unit | Verify raw metric unit, convert in one place only |
| Bucket series explosion | Too many buckets × dynamic labels × replicas | Remove dynamic labels, trim buckets, measure cardinality |
| Monotonicity warning | Inconsistent buckets or float rounding | Compare raw/rate/sum, check per-instance configs |
| Native histogram lacks `_bucket` | Pipeline exports/ingests native instead of classic | Use native queries; do not strip `le` on classic |

## 19. Implementation and Operations Checklist

| Check | Acceptance criterion |
| --- | --- |
| Right metric type? | Clear distinction between classic `_bucket` and native histogram sample |
| Right units? | Prometheus duration metrics usually in **seconds**; panels display consistently |
| Complete buckets? | `+Inf`, key bounds, and cumulative structure present |
| SLO bound exists? | Exact `le` bucket present for business threshold |
| Scraped properly? | Each instance/Pod has its own target, never mixed via LB |
| `rate` before `sum`? | Counter resets handled on each source series |
| `le` preserved? | `sum by(le,...)` used for classic histograms |
| Traffic scope clear? | Accurate `service,uri,method,status,cluster` matching the SLI |
| Not averaging p95s? | Buckets aggregated before computing quantiles |
| Enough requests? | Window contains enough scrapes and observations for meaningful p99 |
| Zero traffic/no-data clear? | Distinct handling for NaN, insufficient samples, and missing targets |
| Consistent bucket layout? | Replicas share compatible bounds when merged |
| Reasonable cardinality cost? | Series count, sample rate, and TSDB load measured |
| Rules tested? | Syntax, staging/canary data, and thresholds verified |
| Tail investigation path? | Traces/logs or supplemental tail bounds available for extreme slow requests |

## 20. Conclusion

**`histogram_quantile()` answers "what is the estimated percentile of the observed distribution?", not "what is the average?" or "what exact percentage met the SLO?".** For classic histograms, inputs are **cumulative** bucket counters distinguished by the `le` label; order of operations matters:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Three core principles:**

1. **`rate` each series before `sum by(le)`**, handling resets before merging replica distributions.
2. **Preserve bucket boundaries and aggregate the right request population**, never averaging individual p95s.
3. **Understand interpolation limits and bucket costs**: if buckets are wide or tail bounds are missing, p99 cannot infer details the exporter never measured.

In Prometheus operations, combine p50/p95/p99 with request counts, SLO bucket ratios, scrape health, Grafana, and trace/log data to draw grounded conclusions. Whenever a percentile metric looks wrong, trace **exporter endpoint → TSDB bucket series → rate → sum → histogram_quantile** before altering alerts or configs.

### Official References

- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): syntax, interpolation, classic/native histogram structure, and special cases.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, quantiles, SLOs, and why not to average quantiles.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): schema, native histogram samples, and resolution concerns.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vectors, selectors, data types, and evaluation timestamps.
- [Prometheus — Query functions: rate and increase](https://prometheus.io/docs/prometheus/latest/querying/functions/): counter resets, extrapolation, and order before aggregation.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing distribution queries and reusing by label.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, and periodic evaluation.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): publishing buckets, `publishPercentileHistogram()`, and `serviceLevelObjectives()`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP auto-instrumentation, distribution configuration, and Prometheus Actuator endpoint.
