# Aggregation Limits of Precomputed Summary Quantiles

A system has two replicas serving HTTP requests. Replica A exposes a p95 latency of **100 ms**, while replica B exposes a p95 of **900 ms**. A dashboard runs `avg by (job) (...)` and displays **500 ms** for the entire service. That figure **is not the p95 across all requests**: it is merely the mean of **two separate local p95 results**. Whenever request counts and latency distributions differ across replicas, this figure can deviate dramatically from the SLO operators intend to evaluate.

This lesson belongs to the **Distribution Queries** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Along the Prometheus operational pipeline—from scrape, labels, discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, and cardinality—we must distinguish **Summary data whose quantiles are computed client-side** from **Histogram data that can be aggregated across multiple replicas**. This is one of the most important distinctions when designing latency instrumentation.

**Foundational conclusion:** **precomputed Summary quantiles cannot be aggregated into a service-wide quantile using `sum`, `avg`, weighted average, `quantile`, or `histogram_quantile`**. Conversely, a Summary's `_sum` and `_count` series **can be summed** to compute the mean across observations, provided they measure the same quantity without double-counting. If you need service-wide p95, you need data representing an **aggregatable distribution**, such as a classic or native histogram.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify a Summary in Prometheus exposition via `# TYPE ... summary`, the `quantile` label, and `_sum`/`_count` series.
2. Explain p50/p95/p99 over an observation distribution, distinct from mean, max, and quantiles **across series**.
3. Prove with numerical examples why `avg(...{quantile="0.95"})` and weighted averages of local p95s do not yield global p95.
4. Write accurate PromQL to compute **service-wide mean latency** and **observation rate** from `_sum`/`_count`.
5. Understand **sliding windows**, client-configured quantile sets, and the difference between a Summary's client window and PromQL windows.
6. Distinguish `max by(job)(summary{quantile="0.95"})` from service p95, applying it cautiously to alert on bad replicas.
7. Transition requirements for pooled p95/SLOs to classic or native histograms with appropriate PromQL, evaluating error, cost, and compatibility.
8. Diagnose empty charts, quantile-less Summaries, statistical mistakes, bad alerts, and Micrometer/Spring Boot migrations.

## 2. What Is a Quantile and What Dataset Is Required to Compute It?

A `φ`-quantile is the value at rank `φ` within an **observation distribution**. For example:

| `φ` value | Common name | Question |
|---|---|---|
| 0.50 | Median / p50 | Roughly half of observations do not exceed what level? |
| 0.90 | p90 | Roughly 90% of observations do not exceed what level? |
| 0.95 | p95 | Roughly 95% of observations do not exceed what level? |
| 0.99 | p99 | Roughly 99% of observations do not exceed what level? |

A quantile depends on the **ordering and distribution of all observations**, not merely their sum or count. On finite sets, interpolation conventions vary across quantile algorithms; practice examples in this lesson use **nearest-rank** for straightforward hand calculation, whereas Prometheus Summaries and Histograms have their own algorithms and error bounds.

Suppose a service handles these durations:

```text
Set A: [0.10, 0.10, 0.10, 0.10, 0.10] seconds
Set B: [0.90, 0.90, 0.90, 0.90, 0.90] seconds
```

When merging A and B, the median/p95 of the combined set is governed by the **ordering of all 10 durations**. Knowing only the median/p95 of A and B individually **is not enough** to reconstruct the combined ordering. That is why precomputed quantiles are not an additive structure.

### Mean, Quantile, and Max Are Not Interchangeable

| Quantity | Required information | How to aggregate across replicas |
|---|---|---|
| Total observations | Observation count per replica | **Sum counts** if observation sets are disjoint |
| Total durations | Duration sum per replica | **Sum sums** if units match and data is not duplicated |
| Mean duration | Total durations and total counts | **Total sums / total counts** |
| p95 duration | **Distribution/rank** information across durations | Needs raw observations or a mergeable distribution structure like a histogram |
| Maximum value | True max of each set | You can take max of **true maxes** in the same scope; never apply this rule to p95 |

A p95 of 900 ms does not reveal how many requests arrived, how fast or slow the rest were, or values near the 95% boundary. When merging multiple request sets, precisely that discarded information is what you need.

## 3. What Does a Summary Expose on a Prometheus Endpoint?

A client-side Summary may expose an exposition fragment like:

```text
# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds summary
http_request_duration_seconds{job="api",instance="api-a",quantile="0.5"} 0.11
http_request_duration_seconds{job="api",instance="api-a",quantile="0.95"} 0.28
http_request_duration_seconds{job="api",instance="api-a",quantile="0.99"} 0.53
http_request_duration_seconds_sum{job="api",instance="api-a"} 132.5
http_request_duration_seconds_count{job="api",instance="api-a"} 850
```

This is an illustrative example using metric name `http_request_duration_seconds`; in live applications, verify actual names and labels from `/metrics` or `/actuator/prometheus` after naming normalization rather than guessing from Java meter names.

| Series | Information source | Behavior |
|---|---|---|
| `...{quantile="0.5"}` | Client-estimated median | Gauge-like; value can go up or down |
| `...{quantile="0.95"}` | Client-estimated p95 | Gauge-like; **cannot be summed/merged into global p95** |
| `...{quantile="0.99"}` | Client-estimated p99 | Gauge-like; same aggregation limitation |
| `..._sum` | Sum of all observed values | Counter-like if observations are **non-negative** |
| `..._count` | Cumulative observation count | Counter-like; compatible with `rate`/`increase` |

**Not every Summary emits quantiles.** Per client library conventions, a Summary exposing only `_sum` and `_count` is still a valid Summary. A registry may emit a Summary **without any `quantile` labels** if client-side quantile calculation is not configured.

### 3.1. Difference Between `quantile` and Business Labels

`quantile="0.95"` is a structural label **marking a precomputed quantile**; it is **not an ordinary business label** and should never be repurposed by an application as another metric dimension. When a Summary defines three quantiles—p50, p95, p99—they are exported as **three separate float time series** for each `job`/`instance`/`route`/... label set.

Example:

```promql
# Client-computed p95 for EACH existing Summary series.
http_request_duration_seconds{job="api",quantile="0.95"}
```

This selector simply fetches those already-exported client-side p95s. It does **not** instruct Prometheus to compute a fresh p95 from `_sum`/`_count`.

## 4. Where and Over What Window Does a Summary Compute Quantiles?

```mermaid
flowchart LR
  OBS["Request durations<br/>on each replica"] --> SA["Summary A<br/>local p95, sum, count"]
  OBS --> SB["Summary B<br/>local p95, sum, count"]
  SA --> SCR["Prometheus scrape"]
  SB --> SCR
  SCR --> TSDB["TSDB: timestamped samples"]
  TSDB --> Q["PromQL / Grafana"]
  Q --> LOC["View per-replica p95"]
  Q --> AVG["Aggregate sum/count into mean"]
  Q -. "Insufficient info" .-> GLOBAL["p95 across all requests"]
```

Traditional Summaries compute quantiles **inside the application process**, over a preconfigured **sliding window or decay mechanism**. For example, an implementation might compute quantiles over the last 10 minutes of observations, while `_sum` and `_count` accumulate since process startup. The exact algorithm, buffer age, ring buckets, and behavior under zero observations depend on the client library.

Consequences:

- **Application version/config dictates exposed quantiles**: if only p95 was configured, you cannot accurately derive p99 later from p95 alone.
- **Quantile window is fixed by the client**: querying `summary{quantile="0.95"}[1h]` only retrieves **scraped snapshots of precomputed p95s**; it does not tell the client to recompute p95 over 1 hour of raw requests.
- **Scrape interval differs from quantile window**: scraping every 15 seconds captures snapshots of the estimator; it does not mean p95 was computed over 15 seconds.
- **No new observations**: how an estimator resets, expires, or reports zero/NaN varies by implementation; seeing a p95 sample does not prove requests arrived just now.
- **Age skew across replicas**: if replicas started or rotated windows at different times, identical `quantile="0.95"` labels may not even cover identical time spans.

### 4.1. Do Not Confuse PromQL Evaluation Span with the Client Window

```promql
avg_over_time(
  http_request_duration_seconds{
    job="api",
    instance="api-a",
    quantile="0.95"
  }[1h]
)
```

This is the **average of client-side p95 values scraped by Prometheus over 1 hour**. It is **not** "the p95 of all HTTP requests over one hour." Those p95 samples may come from **overlapping sliding windows** containing varying numbers of observations, averaged equally by scrape count (not weighted by request count).

Similarly:

```promql
max_over_time(
  http_request_duration_seconds{quantile="0.95"}[1h]
)
```

is the **maximum exported p95 observed over 1 hour** per time series, not the p95 across all durations in that hour. It can still be a useful signal for investigating **worst client-side p95 observed**, as long as the dashboard names it accurately.

## 5. Numerical Proof: Averaging Two p95s Can Be Way Off

### 5.1. Two Replicas with Equal Request Counts

Suppose each replica handles 100 requests in the same window:

| Replica | 100 durations | Local p95 |
|---|---|---:|
| A | All 100 requests take 0.10 seconds | 0.10 seconds |
| B | All 100 requests take 0.90 seconds | 0.90 seconds |

A dashboard runs:

```promql
# WRONG if panel is titled "service-wide p95".
avg by (job) (
  http_request_duration_seconds{job="api",quantile="0.95"}
)
```

Result:

\[
\frac{0.10+0.90}{2}=0.50\ \mathrm{seconds}
\]

Yet the **combined 200 requests** consist of 100 values at 0.10 and 100 values at 0.90. Under nearest-rank, rank `ceil(0.95 × 200) = 190` is **0.90 seconds**. **True p95 of the combined set is 0.90 seconds, not 0.50 seconds**.

A 400 ms error like this is large enough for a dashboard to claim a 600 ms SLO is met even when 50% of requests take 900 ms and global p95 fails.

### 5.2. Two Replicas with Heavily Skewed Request Counts

Suppose:

| Replica | Request count | Example durations | Local p95 |
|---|---:|---|---:|
| A | 100 | 100 requests all 0.10 seconds | 0.10 seconds |
| B | 1 | 1 request taking 5.00 seconds | 5.00 seconds |

Under nearest-rank, p95 of the 101 combined requests sits at rank `ceil(0.95 × 101)=96`, still **0.10 seconds** because the first 100 requests are all 0.10.

Averaging local p95s gives:

\[
(0.10+5.00)/2=2.55\ \mathrm{seconds}
\]

Attempting to "fix" it with a request-count-weighted average gives:

\[
\frac{100\times0.10+1\times5.00}{101}
=\frac{15}{101}\approx0.1485\ \mathrm{seconds}
\]

Even the weighted result **fails to equal the global p95** of 0.10 seconds. Notably, 0.1485 seconds happens to match the **mean duration** here solely because every replica had uniform durations inside itself. In real traffic, **a weighted average of local p95s does not even guarantee matching the mean**; true mean requires `_sum` and `_count`, not p95.

### 5.3. Table of Invalid Aggregations

| Approach | What does it compute? | Is it service-wide request p95? |
|---|---|---|
| `avg(local_p95)` | Unweighted mean of p95 across replicas | **No** |
| `sum(local_p95)` | Sum of p95 numbers, usually meaningless as latency | **No** |
| `max(local_p95)` | **Highest** local p95 among active replicas | **No**, though useful to spot a bad replica |
| `min(local_p95)` | **Lowest** local p95 | **No** |
| `quantile(0.95, local_p95)` | p95 **of per-replica p95 values** | **No** |
| `sum(p95_i × count_i) / sum(count_i)` | Request-weighted average of local p95 values | **No** |
| `sum(_sum) / sum(_count)` (via rates) | Service-wide mean duration | **Not p95**, but a valid mean |
| Merge histogram buckets then `histogram_quantile` | Estimated p95 from **merged distribution** | **Yes**, subject to histogram error bounds |

**Mathematical summary:** sums and means only need **sum and count**; quantiles are **non-linear rank statistics**, so a handful of isolated quantile points lack the information needed to merge distributions.

## 6. Common PromQL Mistakes When Trying to Compute Service-Wide p95

### 6.1. Averaging Local p95s

```promql
# SEMANTICALLY WRONG: this is not service-wide p95.
avg by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Syntactically valid, yet **statistically altered**. Grafana plots a smooth, plausible-looking curve, allowing this bug to survive unnoticed for a long time.

### 6.2. Calling `quantile()` on Precomputed Quantiles

```promql
# WRONG if you want p95 across all requests.
quantile by (job) (
  0.95,
  http_request_duration_seconds{quantile="0.95"}
)
```

`quantile(0.95, v)` computes a quantile **across the float elements inside instant vector `v`**. Here each element is **one replica's p95**—a quantile of quantiles, not a quantile of underlying observations.

Matching `0.95` in both the label selector and the function argument **does not make the math right**. Nor do client-exposed quantiles supply enough points to interpolate across replicas.

### 6.3. Calling `rate()` on a Quantile Series

```promql
# SEMANTICALLY WRONG: summary quantiles are gauge-like, not Counters.
rate(http_request_duration_seconds{quantile="0.95"}[5m])
```

`rate()` is for Counters or counter histograms. Client-side p95 values naturally **rise and fall**, so `rate` mistakes decreases for Counter resets and emits nonsense. The right query to **inspect current local p95** is a direct selector:

```promql
http_request_duration_seconds{quantile="0.95"}
```

### 6.4. Calling `histogram_quantile` on Summary Quantiles

```promql
# WRONG: inputs are summary quantile floats, not buckets/histograms.
histogram_quantile(
  0.95,
  http_request_duration_seconds{quantile="0.95"}
)
```

`histogram_quantile` requires **classic histogram bucket series carrying `le`** or **native histogram samples**. Summary p95 is just a float labeled with `quantile`, lacking bucket data. Depending on the vector, the query returns nothing or emits annotations, never recovering the lost request distribution.

## 7. What Can Still Be Aggregated from a Summary?

The two series `_sum` and `_count` are **sufficient statistics for the mean**. They are additive whenever instances measure the same quantity in identical units without double-counting observations.

### 7.1. Per-Replica Mean Latency

```promql
rate(
  http_request_duration_seconds_sum{job="api"}[5m]
)
/
rate(
  http_request_duration_seconds_count{job="api"}[5m]
)
```

Both `_sum` and `_count` share identical business labels per Summary family; taking `rate` before dividing handles Counter resets and measures the mean over the **PromQL 5-minute window**. Result units are **seconds/request** when source durations are in seconds.

If count rate is 0, the result may be `NaN` or infinite rather than a valid mean; handle **no traffic** explicitly instead of defaulting to 0.

### 7.2. Service-Wide Mean Latency: Aggregate Before Dividing

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum{job="api"}[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

Sequence matters:

1. `rate(_sum[5m])` yields duration accumulation rate (seconds/second) **per series**.
2. `rate(_count[5m])` yields requests/second **per series**.
3. `sum by(job)` **on each side** sums observations across replicas in the same job.
4. Divide the two sums to get the **observation-weighted mean duration**.

In the example with 100 requests at 0.10 s and 1 request at 5 s (idealized same window), the mean is:

\[
\frac{100\times0.10+1\times5.00}{100+1}
=\frac{15}{101}\approx0.1485\ \mathrm{seconds}
\]

This is the **valid mean of all 101 requests**, though **not p95** (nearest-rank p95 is 0.10 seconds).

### 7.3. Wrong: Averaging Per-Instance Means

```promql
# WRONG for service-wide mean when instances handle unequal request counts.
avg by (job) (
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
```

This weights **replicas equally**, rather than weighting **each request equally**. When one replica handles 1000 requests and another handles only 1, averaging averages skews the mean. Always use **sum(rate(_sum)) / sum(rate(_count))**.

### 7.4. Count and Throughput Remain Valid Too

```promql
# Total observations/second for the service.
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

```promql
# Estimated observation growth over 30 minutes.
sum by (job) (
  increase(http_request_duration_seconds_count[30m])
)
```

`increase`/`rate` handle resets per Counter series when applied **before** `sum`. Never use `rate(sum(_count))` via a subquery to "save series": summing raw counters first can mask individual replica resets.

### 7.5. Note on Negative Data

For request durations, observations are non-negative, so `_sum` grows monotonically like a Counter. Yet a Summary can also observe **signed** quantities like temperature deltas or signed offsets. If negative observations allow `_sum` to decrease, `rate(_sum[5m])` mistakes drops for Counter resets and breaks. This is a **limitation of applying `rate` to `_sum`** on signed observations, not specific to Summary quantiles. Design metrics appropriately (e.g., separate positive/negative streams) instead of assuming every `_sum` is a monotonic Counter.

## 8. What Can Summaries Answer Operationally?

| Question | Can Summary quantiles answer? | Proper interpretation |
|---|---|---|
| Current p95 of **a single instance** | Yes, if client exports p95 | Estimated p95 over client-defined window |
| Which instance has the highest local p95? | Yes | Use `topk` or `max` over local p95s |
| Pooled p95 across 50 replicas? | **No** | Precomputed quantiles cannot be merged |
| Service-wide mean latency over 5 minutes? | Yes, via `_sum`/`_count` | `sum(rate(_sum)) / sum(rate(_count))` |
| Service-wide total request rate? | Yes, via `_count` | `sum(rate(_count))` |
| Service p99 if client only exports p95? | **No** | Requires histogram data or raw observations |
| Request p95 over any arbitrary 2-hour window? | **No** | `[2h]` over local p95 cannot reconstruct raw distribution |
| Percentage of requests under 300 ms SLO? | Not from p95/sum/count alone | Needs threshold buckets/distribution or dedicated Counter |
| Is one replica unusually slow? | Possibly | Compare local p95 per replica alongside traffic count and coverage |

### 8.1. Alerting on **Local** p95 Is Valid When Labeled Accurately

```promql
# Find replicas whose local p95 exceeds 300 ms.
http_request_duration_seconds{
  job="api",
  quantile="0.95"
} > 0.3
```

Or track the **highest local p95** in a group:

```promql
max by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

This measures `worst-replica local p95`, not `service-wide p95`. It can be helpful for catching a degraded replica in a pool, though low-traffic replicas with noisy local p95s can still trigger false alerts.

Supporting check:

```promql
count by (job) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Counts **currently visible local p95 series** in the group, which does not automatically equal expected replica count; each instance may emit multiple `route`/`method`/`status` series, or a replica may lack the metric. To count actual replicas, ensure one p95 series per instance across chosen dimensions.

### 8.2. `topk` Can Be More Informative Than `avg`

```promql
topk(
  5,
  http_request_duration_seconds{
    job="api",
    quantile="0.95"
  }
)
```

This shows the **five time series with the highest local p95**. If the Summary is sliced by `route`/`method`, results may come from different routes on the same instance—read labels before calling them the top 5 replicas.

### 8.3. Local p95 Comparisons Require Matching Scope and Units

Never compare instance A's p95 on `route="/checkout"` over a 1-minute window against instance B's p95 over all requests and a 10-minute window. Likewise, never mix seconds with milliseconds or different route histograms. Align **observation definitions, labels, client windows, registry versions, and units** before comparing.

## 9. Classic Histograms: Preserving Bucket Info for Aggregation

When you need **p95 across all requests spanning multiple instances**, classic Histograms supply Prometheus with cumulative **bucket counters**. For example, a service with boundaries `0.1s`, `0.3s`, `1.0s`, and `+Inf`:

```text
# HELP http_request_duration_seconds Request durations.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{job="api",instance="api-a",le="0.1"} 80
http_request_duration_seconds_bucket{job="api",instance="api-a",le="0.3"} 96
http_request_duration_seconds_bucket{job="api",instance="api-a",le="1.0"} 100
http_request_duration_seconds_bucket{job="api",instance="api-a",le="+Inf"} 100
http_request_duration_seconds_sum{job="api",instance="api-a"} 13.8
http_request_duration_seconds_count{job="api",instance="api-a"} 100
```

Numbers are illustrative. Each `_bucket{le="X"}` counts **total observations ≤ X** since process startup (for classic counter histograms), so buckets are **cumulative**, not disjoint bins. `le="+Inf"` captures all observations and matches `_count` over the same scope.

### 9.1. Service-Wide p95 with `histogram_quantile`

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(
      http_request_duration_seconds_bucket{job="api"}[5m]
    )
  )
)
```

Order:

1. Compute `rate(_bucket[5m])` **on each Counter bucket series** to handle per-instance resets.
2. `sum by(job,le)` adds bucket rates at **identical `le` bounds** across all replicas.
3. `histogram_quantile(0.95, ...)` estimates p95 **from the merged histogram**.

**Do not drop `le` when aggregating classic histograms.** The function needs every bucket threshold to interpolate. For per-route p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

This yields p95 **per route across the whole service**, not an average of per-instance p95s. Note that the route label may be named `uri` in other frameworks; verify actual labels.

### 9.2. Requirement: Compatible Buckets

To add classic histograms meaningfully, replicas must emit the **same set of bucket boundaries** for the metric and group being aggregated. If replica A emits `le="0.1","0.3","1.0"` while replica B emits `le="0.2","0.5","1.0"`, `sum by(le)` aggregates mismatched thresholds and produces an unreliable combined histogram.

During version rollouts that alter buckets, never assume `histogram_quantile` stays accurate automatically. Standardize bucket configs, verify `le` labels, cross-check `+Inf`/`_count`, or consider a histogram representation with suitable schema reconciliation.

### 9.3. Histogram Estimation Error

Classic histograms **discard individual durations**, so `histogram_quantile` interpolates inside the bucket where the quantile lands. When buckets are sparse (for example jumping from 300 ms straight to 2 seconds), estimated p95 can diverge widely in **latency units**. To measure close to a 300 ms SLO, place bucket boundaries near the threshold.

**Aggregatable quantile ≠ exact quantile.** Histograms solve aggregation, yet accuracy still depends on bucket design and interpolation rules.

## 10. Native Histograms: Mergeable Distribution Samples

Prometheus also supports **native histogram samples**: a single sample encoding count, sum, and buckets, instead of one float series per classic bucket. When your exporter, ingestion, remote storage, and Prometheus version support native histograms:

```promql
# Service-wide p95 from a native counter histogram.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Differences from classic:

- Does not use the `_bucket` suffix or `le` label to select float buckets; input is **native histogram samples**.
- `rate()` operates on counter histogram samples, then `sum by(job)` merges distributions.
- `histogram_quantile()` reads the merged histogram structure to estimate p95.
- When native histogram schemas differ in resolution, Prometheus reconciles compatible schemas, typically downscaling to a shared resolution; for custom bucket layouts (NHCB), verify compatibility explicitly.
- Simply seeing the name `http_request_duration_seconds` does not guarantee a native histogram; Summaries also use base metric names with float quantile samples. Check actual sample type, exposition, and API output.

### 10.1. Average and Throughput with Native Histograms

```promql
# Service-wide mean duration; valid only when source is a native histogram.
sum by (job) (
  histogram_sum(rate(http_request_duration_seconds{job="api"}[5m]))
)
/
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

```promql
# Observations/s per job.
sum by (job) (
  histogram_count(rate(http_request_duration_seconds{job="api"}[5m]))
)
```

`histogram_avg(rate(...))` also returns per-histogram averages; **never run `avg by(job)(histogram_avg(...))`** for service-wide mean when volumes differ—still sum total sums and counts before dividing.

### 10.2. Choosing Between Summary, Classic, and Native

| Criterion | Summary with precomputed quantiles | Classic Histogram | Native Histogram |
|---|---|---|---|
| Per-instance p95 | Yes, client-computed | Yes, PromQL estimates from buckets | Yes, PromQL estimates from histogram |
| Aggregated p95 across replicas | **No** | **Yes**, given matching bucket bounds | **Yes**, given compatible data/schemas |
| Switch p95 to p99 post-deploy | No, unless p99 was pre-exported | Yes | Yes |
| Change window from 5m to 1h in PromQL | Cannot recompute raw quantiles from Summary | Yes | Yes |
| Mean from sum/count | Yes | Yes | Yes |
| Fraction below SLO threshold | Not from quantiles/sum/count alone | Yes if exact bucket exists or via approximation | Yes via `histogram_fraction`/distribution math |
| Client cost per observation | Computing quantiles client-side can be heavy | Increments bucket counters | Implementation-dependent; typically efficient |
| TSDB cost | Quantile series + sum/count per label set | One series per bucket + sum/count | One composite histogram sample per label set |
| Query cost | Simple local p95 query | Many bucket series + interpolation | Native sample processing + interpolation |
| Flexibility | Locked to preconfigured quantiles and client window | Precision bounded by fixed buckets | Precision bounded by schema resolution |

**Pragmatic choice:** if your stack supports native histograms end-to-end and fits your requirements, prefer them for aggregatable distributions. Otherwise, classic histograms with consistent buckets are the standard choice. Summaries fit **local-only quantiles** where you accept no pooled re-aggregation and fixed client windows.

## 11. SLOs: It Is Not All About a Single p95

Suppose the SLO is "95% of requests complete within **300 ms**." Two related yet distinct checks exist:

1. `p95 latency < 0.3s` evaluates an **estimated quantile**.
2. `fraction of requests ≤ 0.3s >= 0.95` counts **requests meeting the threshold**.

For a classic histogram with an exact `le="0.3"` bucket, the second approach measures compliance directly from the bucket:

```promql
sum by (job) (
  rate(
    http_request_duration_seconds_bucket{
      job="api",
      le="0.3"
    }[5m]
  )
)
/
sum by (job) (
  rate(
    http_request_duration_seconds_count{job="api"}[5m]
  )
)
```

Here the numerator counts observations ≤300ms per second and the denominator counts all observations per second. **Only select `le="0.3"` if the exporter actually defines that boundary.** If the closest buckets are `0.25` or `0.5`, you cannot select one and claim it represents ≤300 ms.

With supported native histograms:

```promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

This fraction is **estimated from the histogram**, with accuracy governed by schema/buckets; a lower bound of `0` fits non-negative durations, whereas metrics allowing negative values require adjusting the bound. For critical latency SLOs, inspect boundary error and select a suitable histogram layout.

**You cannot write an equivalent exact query using only Summary `quantile="0.95"` and `_sum`/`_count`.** A client exporting only one p95 and a mean discards the fraction under 300 ms.

## 12. Micrometer and Spring Boot: Percentiles vs. Histograms

In Micrometer, `Timer` and `DistributionSummary` support two configuration families:

- `publishPercentiles(...)`: **computes percentiles client-side** per `Meter.Id` (name + tags) and exports configured φ values; cannot be aggregated across tag sets.
- `publishPercentileHistogram()`: **exports distribution buckets** suitable for the backend; Prometheus can compute quantiles from merged histograms.
- `serviceLevelObjectives(...)`: adds specific boundaries critical for SLO thresholds; verify the exact output emitted by the Prometheus registry.
- `minimumExpectedValue(...)`/`maximumExpectedValue(...)`: depending on implementation, bounds bucket count and precision range to avoid excessive series.

### 12.1. Client-Side p95 (Non-Aggregatable)

```java
Timer localTimer = Timer.builder("checkout.payment.duration")
    .description("Time spent processing payments.")
    .tag("operation", "charge")
    .publishPercentiles(0.50, 0.95, 0.99)
    .register(meterRegistry);

localTimer.record(Duration.ofMillis(120));
```

With a compatible Prometheus registry, the Timer may export as a Summary with quantile labels per tag set (exact metric name and behavior depend on Micrometer and Prometheus Java Client versions). Example:

```text
checkout_payment_duration_seconds{operation="charge",quantile="0.95"} 0.18
checkout_payment_duration_seconds_sum{operation="charge"} 51.2
checkout_payment_duration_seconds_count{operation="charge"} 310
```

**Never assume** `p95=0.18` comes from `51.2/310`: that quotient is the mean, not p95.

### 12.2. Histogram for Aggregatable p95

```java
Timer histogramTimer = Timer.builder("checkout.payment.duration")
    .description("Time spent processing payments.")
    .tag("operation", "charge")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(meterRegistry);

histogramTimer.record(Duration.ofMillis(120));
```

With the exported classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (operation, le) (
    rate(
      checkout_payment_duration_seconds_bucket{
        operation="charge"
      }[5m]
    )
  )
)
```

In real application code, **do not register two Timers with the same name and tags under conflicting distribution configs** expecting both a Summary and a Histogram. Notably, Prometheus Java Client 1.x used with current Micrometer registries has restrictions **preventing exporting both client-side quantiles and histograms under the same metric name** the way older libraries allowed. Pick one strategy and inspect actual output for your version.

### 12.3. Configuring via Spring Boot

Spring Boot Actuator with Micrometer usually lets you configure distributions by **base meter name**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus,metrics
  metrics:
    distribution:
      percentiles-histogram:
        checkout.payment.duration: true
      slo:
        checkout.payment.duration:
          - 100ms
          - 300ms
          - 1s
```

This configuration is an **example for Spring Boot versions supporting those properties**. Verify `management.metrics.distribution.*` property binding, Micrometer version, and exact meter names; never copy blindly across Spring Boot versions without verifying. In YAML with dotted keys, binding details and duration units follow the active Spring Boot version.

Once the app starts, **never guess** whether it exposed a Summary or a Histogram; inspect live output:

```bash
curl -fsS http://localhost:8080/actuator/prometheus
```

Look for `# TYPE` and `_bucket`/`_count`/`_sum` suffixes, or native histogram samples via the corresponding exposition format. `/actuator/metrics/checkout.payment.duration` shows Micrometer data under the base meter name, whereas `/actuator/prometheus` shows **actual Prometheus metric names and labels**.

### 12.4. Avoiding Metric Name and Unit Confusion

Micrometer Timers normally normalize durations to seconds when exporting to Prometheus, creating e.g. `checkout_payment_duration_seconds`; Counter/Timer internal suffixes can vary by client version. When the exporter emits `_seconds`, represent 300ms as **0.3** in PromQL.

For a `DistributionSummary` measuring bytes, the metric may carry suffix `_bytes`; quantile 0.95 is then in **bytes**, not duration. The rule that **client-side quantiles cannot be aggregated** still holds identically, though latency thresholds do not apply literally.

## 13. Switching from Summary to Histogram Does Not Recover Past History

A notable misconception when upgrading telemetry:

> "We stored Summary p95, `_sum`, and `_count` for a full year. Once we add `histogram_quantile` to the dashboard, we can compute global p95 over the past year."

**False.** Historical Summary samples already discarded the underlying distribution data, so:

- **You cannot reconstruct bucket counts** for past dates solely from p95, mean, and count.
- Enabling `publishPercentileHistogram()` today produces distribution data **only from the time new instrumentation goes live**.
- Dashboards analyzing pre-migration windows cannot query histogram data that was never ingested.
- Changing output affects metric names, `# TYPE`, labels, series counts, alerts, recording rules, and remote storage.
- During gradual rollouts, some replicas may emit Summary while others emit Histogram. Never blindly aggregate both types under one name if it produces inconsistent metric families; manage versioning, naming, or cutover explicitly.

### 13.1. Safe Migration Plan

1. **Inventory requirements:** do you need service-wide p95, per-route, per-region, or just outlier-replica detection? Define SLO thresholds and label groups.
2. **Choose distribution format:** prefer native histograms if your stack supports them; for classic, align buckets with business thresholds consistently across replicas.
3. **Budget cardinality:** classic histograms multiply series by every `le` per label set; bound `route`, `method`, `status`, region, and extra tags.
4. **Canary deploy:** test scraping in staging/canary; verify `# TYPE`, units, bucket layout, and series counts.
5. **Protect existing dashboards:** if running side by side, use a distinct metric name deliberately rather than mixing Summary/Histogram under one name when unsupported.
6. **Update rules:** migrate local p95 to merged histogram queries preserving `le`/`job` or native aggregation; update alert annotations to state global p95.
7. **Compare outputs:** compare histogram-derived local p95 against Summary local p95 over identical scope, accounting for bucket width vs. client estimator differences.
8. **Manage history:** annotate the cutover point in Grafana and document why pre-migration periods lack global p95; never backfill with averaged p95s.
9. **Monitor load:** scrape payload size, `scrape_samples_post_metric_relabeling`, `prometheus_tsdb_head_series`, query latency, and remote write.

## 14. Cost and Cardinality: The Precision-vs-Series Tradeoff

Suppose each target measures latency across:

```text
6 routes × 4 methods × 3 status groups = 72 tag combinations
```

Adding `20` bucket boundaries (including `+Inf`) for a classic histogram yields roughly:

```text
72 combinations × (20 bucket series + _sum + _count)
= 72 × 22 = 1,584 series
```

Across 50 replicas that reaches **79,200 series** for a single instrumentation family **if every combination registers and emits**. This is a budgeting estimate, not a claim that Prometheus always ingests every theoretical tuple; measure actual extra tags and bucket counts on the exporter.

By contrast, a Summary exporting p50/p95/p99 plus `_sum`/`_count` uses roughly:

```text
72 combinations × (3 quantile series + _sum + _count)
= 72 × 5 = 360 series/target
```

Yet **fewer series does not make a metric suitable for global SLOs**. Select the metric type based on statistical validity first, then optimize cost.

**Proper cost control:** restrict routes to templates, never include raw user IDs or request IDs, drop unnecessary tags, tailor buckets/resolution to SLOs, and use recording rules for heavy histogram queries—never adopt a mathematically wrong p95 formula just to make dashboards load faster.

## 15. Recording Rules: Precomputing Pooled p95 Properly

For classic histograms verified to share identical buckets across replicas:

```yaml
groups:
  - name: api-latency
    interval: 1m
    rules:
      - record: job:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, le) (
              rate(
                http_request_duration_seconds_bucket{
                  job="api"
                }[5m]
              )
            )
          )

      - record: job:http_request_duration_seconds:mean_5m
        expr: |
          sum by (job) (
            rate(
              http_request_duration_seconds_sum{
                job="api"
              }[5m]
            )
          )
          /
          sum by (job) (
            rate(
              http_request_duration_seconds_count{
                job="api"
              }[5m]
            )
          )
```

**Design note:** the `p95_5m` rule is only meaningful if the source is a **classic histogram**, not a Summary. The mean rule can use both Summary and classic histogram (when `_sum`/`_count` exist). For a pure native histogram series, mean uses `histogram_sum`/`histogram_count` instead of assuming float suffixes are present.

```promql
# Used in Grafana after the recording rule is active.
job:http_request_duration_seconds:p95_5m{job="api"}
```

A recording rule cannot **heal historical Summary data that has already lost its distribution**. It only records **the results of evaluating the expression at rule evaluation timestamps**. If you pick the wrong expression `avg(local_p95)`, saving it to a recording rule only **persists an invalid calculation long-term**, without turning it into service-wide p95.

### 15.1. Alerting Must Know Which Type of p95 Is Used

**Local worst-replica p95 alert:**

```yaml
groups:
  - name: instance-latency
    rules:
      - alert: ApiReplicaLocalP95High
        expr: |
          http_request_duration_seconds{
            job="api",
            quantile="0.95"
          } > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High local p95 on {{ $labels.instance }}"
```

**Service-wide p95 alert based on histogram:**

```yaml
groups:
  - name: service-latency
    rules:
      - alert: ApiServiceP95High
        expr: |
          job:http_request_duration_seconds:p95_5m{
            job="api"
          } > 0.3
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "API service-wide p95 exceeded 300 ms"
```

These two alerts ask two different questions. Even with `for: 10m`, the 300 ms threshold and 10-minute duration are examples; define real SLOs, measurement windows, minimum-traffic guards, and missing-data checks. If a job loses its p95 metric completely, threshold comparisons yield empty vectors and stop firing; keep separate scrape/inventory alerts.

## 16. Grafana: Labeling Panels So Viewers Are Never Misled

A dashboard can combine local quantiles and service-wide histogram quantiles provided panels are labeled honestly:

| Panel | Conceptual query | Recommended title |
|---|---|---|
| Per-instance local Summary p95 | `summary{quantile="0.95"}` | "Estimated p95 per replica" |
| Highest local p95 | `max by(job)(summary{quantile="0.95"})` | "Worst-replica local p95" |
| Average of local p95s | `avg by(job)(summary{quantile="0.95"})` | "Mean of replica-local p95s" — **never use as global SLO** |
| Service-wide mean | `sum(rate(_sum))/sum(rate(_count))` | "Mean latency, service-wide" |
| Service-wide classic p95 | `histogram_quantile(0.95, sum by(le,job)(rate(_bucket)))` | "Estimated service-wide p95" |
| Service-wide native p95 | `histogram_quantile(0.95, sum by(job)(rate(native)))` | "Estimated service-wide p95 (native)" |

**Grafana units:** if duration is in seconds, set display unit to `seconds (s)` and let Grafana format ms if desired. Never multiply by 1000 twice or leave an alert threshold at 0.3 (s) out of habit on a ms-scaled metric.

**Grafana step:** a `query_range` panel evaluates the same expression at multiple timestamps; it **does not alter the quantile window configured inside the Summary client**. Likewise, a Grafana "Reduce → mean" transformation across local p95 lines still computes only the mean of **exported local p95s**, not pooled p95.

## 17. Missing Data, Low Traffic, and Quantile Bias

p95 is a statistic over an observation set. When an instance handles very few requests, several issues stand out:

- **Small sample size:** with one or only a few requests in the window, local p95 approaches the max and jumps wildly with every request; it does not reflect long-term tail latency.
- **Sliding window vs. scrape cadence:** the client updates on its internal window while Prometheus takes snapshots per scrape interval; brief spikes can appear or vanish depending on timing.
- **Freshly restarted replica:** `_count` resets and the quantile estimator may hold too few observations; never compare it on equal footing with a replica running for hours without checking traffic.
- **Absent series:** if a Summary registers lazily on the first request, an idle or uninstrumented replica emits no quantile series; `avg by(job)` averages **only remaining series**, giving zero signal about missing replicas.
- **Staleness:** when a target stops scraping, its quantile series goes stale and drops from instant vectors; `max by(job)` can drop simply because the slowest replica died, not because latency improved.
- **Granular label sets:** a Summary split by route, method, and status emits multiple local p95s on the **same replica**; `avg by(job)` accidentally weights every route tuple equally, including ultra-low-traffic routes.

### 17.1. Missing Samples Do Not Mean Zero p95

When a job has zero observations in the evaluation window, no meaningful p95 exists. Never fill missing quantiles with 0 via `or vector(0)` or Grafana's "No data → zero" mapping: the dashboard flips from "no telemetry" to "amazing 0 ms p95."

Monitor separately:

```promql
# Requests/s from Summary _count.
sum by (job) (
  rate(http_request_duration_seconds_count{job="api"}[5m])
)
```

```promql
# Active targets with failing scrapes.
up{job="api"} == 0
```

```promql
# Count of visible local p95 series.
count by (job) (
  http_request_duration_seconds{job="api",quantile="0.95"}
)
```

**Insufficient alone:** `count by(job)` above does not prove every expected replica is reporting—compare against inventory or Service Discovery, noting one replica may emit multiple label sets.

## 18. Quick Troubleshooting of Real-World Errors

| Symptom | Cause | Remediation |
|---|---|---|
| `avg(summary p95)` looks low while users complain of slowness | Averaging local p95s hides a slow subset of requests | Remove fake "global p95"; use merged histogram or clearly labeled worst-replica p95 |
| `sum(summary p95)` increases when scaling replicas | Summing quantile values directly | Never use `sum` to aggregate quantiles |
| `quantile(0.95, summary p95)` gives odd numbers | p95 **across local p95s**, not request p95 | Switch to histograms for observation percentiles |
| `histogram_quantile` on Summary returns empty | Missing `le` buckets/native samples | Inspect `# TYPE` and `_bucket` first |
| `rate(summary{quantile="0.95"}[5m])` jumps wildly | Quantile is gauge-like, not a Counter | Use direct selector or gauge functions; do not call it global p95 |
| `_sum / _count` average spikes on restart | Summed counters before `rate`, or mismatched labels | `rate` each series first, then `sum` both sides |
| Mean of replica means disagrees with service mean | Replicas handle different request volumes | Divide total sum rate by total count rate |
| Local p95 exists yet `_bucket` is absent | Instrumentation enabled client percentiles/summary only | Enable histograms at source for pooled p95; never fabricate buckets |
| Histogram p95 query is very jittery | Coarse buckets near quantile, low sample volume, dropped `le`, or mixed layouts | Inspect bucket boundaries, traffic volume, and rollout state |
| Histogram query drops some replicas | Metric unexported, relabeled out, or insufficient rate samples | Check `up`, exposition, scrape history, labels |
| Summary p95 vanishes on scale-down | Series went stale or dropped from target inventory | Never treat missing p95 as 0 latency; track expected replicas |
| Micrometer won't emit both quantiles and histograms | Client registry/version restriction or family collision | Choose one strategy; check docs and live output |
| Grafana still draws "cluster p95" from Summary alone | Dashboard aggregation changed statistical meaning | Rename panel honestly and plan histogram migration |
| Adding histograms balloons TSDB rapidly | Buckets × routes × methods × replicas | Trim label cardinality, tune buckets to SLO, add recording rules |

### Step-by-Step Debugging Order

1. **Identify real metric type:** inspect exporter `# TYPE`, `_bucket`/`_sum`/`_count` suffixes, and `quantile` labels.
2. **Clarify the query question:** local p95, max local p95, mean request latency, or pooled p95?
3. **Check units and labels:** seconds/ms/bytes, `instance`, `route`, `job`, `environment`, and client window.
4. **If metric is Summary:** do not try to "fix" `avg(p95)` with weights; use `_sum`/`_count` for mean/count and local quantiles strictly for local inspection.
5. **If metric is Histogram:** verify bucket compatibility/native schema, apply `rate` before `sum`, and preserve `le` for classic.
6. **Verify coverage:** scrapes, rate samples, restarts, missing replicas/quantile series, and zero traffic.
7. **Watch resource load:** series count, scrape payload size, and query latency; never raise bucket counts unchecked.
8. **Audit SLO reports:** confirm dashboards and rules state the exact quantile type, threshold, window, and population.

## 19. Lab A — Proving Local p95s Cannot Be Combined

### Data

A service receives 200 requests in the same period:

```text
Replica A: 100 requests, 100 ms each
Replica B: 100 requests, 900 ms each
```

**Task:** compute local p95 by nearest-rank, then compute the average of local p95s and the true global p95.

### Reference Answer

1. `p95_A = 0.1s`, `p95_B = 0.9s`.
2. Mean of local p95s `= (0.1+0.9)/2 = 0.5s`.
3. Sort all combined observations: 100 values of 0.1s, then 100 values of 0.9s.
4. Global p95 rank `ceil(0.95×200)=190`; duration at rank 190 = **0.9s**.
5. Notice why `0.5s` does **not** sit at rank 190 despite being the mean of the two local p95s.

Repeat with 100 requests at 100 ms on A and **one** 5-second request on B. Compare global p95 (100 ms) against unweighted average local p95 (2.55s) and weighted average local p95 (148.5ms). Adding one slow request sent replica B's local p95 soaring, yet **did not change the p95 of the 101 combined observations** under nearest-rank.

### Extension Question

If both replicas export only `p50` and `p95` alongside `_sum`/`_count`, can you compute **exact global p99** with any PromQL formula? **No**—the required ordering and tail distribution details were discarded.

## 20. Lab B — Querying Against a Live Prometheus Instance

**Prerequisites:** Prometheus scraping an app exposing a Summary or Histogram. If `http_request_duration_seconds` is absent, substitute an **actual metric name**; never modify production applications just to run a lab. You can use the numbers in Section 19 for study if no cluster is available.

### Part A: Identifying a Summary

1. Open `/metrics` or `/actuator/prometheus` and find `# TYPE ... summary`.
2. Note available quantiles, e.g. `0.5`, `0.95`, `0.99`; if none appear, confirm the Summary exports `_sum`/`_count` only.
3. In Prometheus, query:

   ```promql
   http_request_duration_seconds{quantile="0.95"}
   ```

4. Inspect `job`, `instance`, `route` labels and series counts.
5. Run `max by(job)(...)` and label it **worst local p95**, not global p95.

### Part B: Mean and Throughput from Summary

```promql
sum by (job) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

```promql
sum by (job) (
  rate(http_request_duration_seconds_count[5m])
)
```

Note the units of both results: **seconds/request** (mean) and **requests/s** (throughput). Compare against `avg by(job)(rate(_sum)/rate(_count))` and explain why they diverge when replicas handle unequal traffic.

### Part C: Aggregatable Histograms

If the exporter emits a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

If the exporter genuinely emits a native histogram:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Never run both formulas and sum their outputs.** Choose based on the actual metric type and confirm compatible buckets/schemas.

### Part D: Grafana and Alerting

1. Create a "per-replica p95" panel from Summary if present, legend by `instance`.
2. Create a "service mean latency" panel from total `_sum`/`_count`.
3. If histograms exist, create a separate "estimated service-wide p95" panel with `histogram_quantile`.
4. Test `avg by(job)(summary{quantile="0.95"})` and **explicitly note it is not global p95**; never use it for SLOs.
5. Simulate a rollout/downtime marker; inspect series counts, Counter resets, scrape coverage, and zero traffic.
6. If a route has low traffic, slice by route and inspect observation counts rather than assuming local p95 is statistically stable.

### Self-Check Questions

1. **Can you average p95 across 10 replicas to get service p95?** No.
2. **Does weighting p95s by `_count` recover global p95?** No.
3. **What can Summary `_sum` and `_count` aggregate into?** Mean and throughput/count when units match without double counting.
4. **What does `quantile(0.95, summary{quantile="0.95"})` mean?** The p95 across local p95 values, not across requests.
5. **Is `rate(summary{quantile="0.95"}[5m])` valid for latency p95?** No; local quantiles are not Counters.
6. **Is `avg_over_time(local_p95[1h])` the p95 across all requests in the hour?** No; it averages scraped p95 snapshots.
7. **Why must classic histograms use `sum by(job,le)`?** To merge matching bucket boundaries while keeping `le` for `histogram_quantile`.
8. **Does a native histogram query need `le`?** No; native samples store the distribution, so use `sum by(job)(rate(...))` before `histogram_quantile`.
9. **If you enable histograms today, can you reconstruct last month's global p95?** No, if last month stored only Summary precomputed quantiles/sum/count.
10. **If a local p95 series disappears when one replica goes down, does cluster p95 become 0?** No; check `up`, inventory, missing data, and panel definitions.

## 21. Pre-Production Checklist for p95/SLO Deployment

| Check | Acceptance criterion |
|---|---|
| Statistical question | Clear distinction between **per-instance** p95 and **pooled-observation** p95 |
| Metric type | Actual `# TYPE` verified: Summary, classic, or native histogram |
| Client quantiles | When using Summary, claims strictly **local** p95 with matching window and labels |
| Aggregation | Never `avg`/`sum`/weighted-avg local p95s labeled as global p95 |
| Mean | `sum(rate(_sum)) / sum(rate(_count))` over identical observations |
| Count | `sum(rate(_count))` with sufficient samples and Counter reset handling |
| Classic histogram | Compatible bucket boundaries; `le` preserved; `rate` before `sum` |
| Native histogram | Stack supports native samples/schemas and matching PromQL |
| Error bounds | Bucket resolution/quantile estimator fits SLO threshold precision |
| SLO threshold | Exact threshold bucket exists, or estimation error is documented |
| Units | Seconds, milliseconds, bytes aligned between metrics and thresholds |
| Scope | Identical job, route, method, environment; no mixing incompatible cohorts |
| Missing data | Monitors `up`, inventory, zero traffic, and stale quantile series |
| Migration | Documented that historical Summary distributions cannot be backfilled |
| Cardinality | Budgeted buckets × tag sets × instances; no raw IDs in labels |
| Alerting | Explicit local/worst-replica/global scope; empty vectors never treated as 0 |
| Grafana | Panel titles and tooltips accurately state the quantity and window |
| Validation | Queries validated on live data and tested against counterexample numbers |

## 22. Official References

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): limitations of precomputed Summary quantiles, classic/native histogram comparison, `_sum`/`_count` aggregation, quantile error, and official PromQL examples.
- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): preserving `le` for classic buckets, merging native histograms, and quantile interpolation.
- [Prometheus — Query functions: histogram_fraction](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_fraction): estimating interval fractions from native histograms.
- [Prometheus — Writing client libraries: Summary](https://prometheus.io/docs/instrumenting/writing_clientlibs/): Summaries exporting `_sum`/`_count` only, non-aggregatable client-side quantiles.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): how native samples store count/sum/buckets and query capabilities.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum`, `avg`, `quantile`, and `by`/`without` grouping.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentiles` vs. `publishPercentileHistogram`, SLO buckets, and why client percentiles cannot be added.
- [Micrometer — Prometheus registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html): Prometheus Java Client, registry, and actual exposition formats.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer distribution settings, Actuator metrics, and the Prometheus endpoint.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing valid means or quantiles from histograms into new series names.

**Key takeaway:** A Summary that already computed p95 on each replica gives only **one p95 number per local request set**. It **does not preserve enough information to combine into a p95 across all requests**, regardless of whether you use `avg`, `sum`, count weighting, or `quantile` in PromQL. `_sum` and `_count` remain additive for computing **mean**. Whenever the goal is **service-wide** p95 or SLO compliance across arbitrary windows, instrument with an **aggregatable Histogram**, run `rate → sum buckets/histograms → histogram_quantile`, and verify error bounds and coverage before deploying dashboards or alerts.
