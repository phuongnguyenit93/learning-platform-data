# Distinguishing Mean, Percentile, and Maximum Latency

## 1. Objective: A Service Can Be "Fast on Average" Yet Make Users Wait Very Long

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to investigate incidents. Within the **Metrics Visualization** chapter, this lesson focuses on reading and presenting **mean (average) latency**, **percentiles (quantiles)**, and **maximum values** without confusing their statistical meanings.

Imagine a dashboard showing service `checkout` with **average latency = 244 ms**, yet some customers wait **10 seconds**. If the on-call engineer looks only at the average, they may conclude "the service is fast". If they look only at the maximum, they may think every request is slow. If they look only at p95, they can still miss requests in the **slowest 5% tail**.

To understand what is happening, learners must be able to answer:

- **Which part of the latency distribution does each metric describe?**
- **Does a point on a Time series represent one request, a time window, or an aggregated statistic?**
- **Are mean, p95, and max computed over the same service, route, status, region, time range, and set of requests?**
- **How many requests produced the statistic? Is the data sampled or missing samples?**
- **Is the Prometheus data source using a classic histogram, native histogram, summary, or gauge?**
- **Is a maximum value an actual recorded request maximum, or simply the highest value of an average/percentile series?**

After this lesson, you can explain the formulas and limits of all three statistics; write corresponding PromQL/SQL; select Stat, Time series, Table, and Heatmap in Grafana; handle units, time ranges, query windows, and low traffic; correlate spikes with Loki/Tempo; and build verification panels that do not mislead operators.

> **Technical scope:** Metric names, labels, exporters, and UI actions below are examples. Grafana, Prometheus, and datasource plugins support varying histogram versions, query types, and visualization options. Inspect actual instrumentation and metric structures before copying PromQL into production systems.

## 2. Before Computing: What Interval Is "Latency"?

Latency is the **elapsed time between two defined milestones**. It is not a quantity with one universal measurement boundary.

| Measurement point | Start | End | Question answered |
| --- | --- | --- | --- |
| **Client end-to-end** | Client sends request / starts action | Client receives full result | How long did the user wait? |
| **Gateway/ingress** | Gateway receives request | Gateway finishes response | How long did the traffic boundary take? |
| **Application server** | Handler starts processing | Handler finishes processing | How much time did the application spend? |
| **Database call** | Client sends query | Receives DB result | How long did the query dependency take? |
| **Queue wait** | Job enters queue | Worker starts processing | Is the queue backing up? |
| **Trace span duration** | Span starts | Span ends | How long did a specific traced operation take? |

Two panels both labeled `Latency p95` may not be comparable if one measures the **gateway** and the other measures the **handler**, or if one counts only **successful requests** while the other includes retries and timeouts.

**Minimum measurement contract** before computing:
- Raw unit: **seconds** or **milliseconds**.
- Subject: **HTTP response**, transaction, DB call, or span.
- Start/end points and handling of **timeouts, cancellations, streaming, retries**.
- Dimensions: `environment`, `service`, `region`, `route`, `status_class`, `version` if available.
- Time: observation range, query step, and statistical window.
- Coverage: all requests, sampled subset, or only retained logs/traces.

A mathematically valid numeric output **does not guarantee** the inputs share the same latency definition.

## 3. Running Example: 100 Requests with a Very Long Tail

Suppose `checkout` has **100 completed requests** in an observation window; each request's duration was completely recorded:

| Group | Requests | Duration per request | Group total duration |
| --- | ---: | ---: | ---: |
| Mostly fast completions | 94 | 100 ms | 9,400 ms |
| Slow group | 5 | 1,000 ms | 5,000 ms |
| Very slow outlier | 1 | 10,000 ms | 10,000 ms |
| **Total** | **100** | | **24,400 ms** |

### 3.1. Results from Request-Level Data

| Statistic | Result | Meaning |
| --- | ---: | --- |
| **Mean (arithmetic average)** | **244 ms** | Average total duration across 100 requests |
| **Median/p50** | **100 ms** | Half of requests do not exceed this level per percentile definition |
| **p90** | **100 ms** | First 90% of sorted requests take at most 100 ms |
| **p95** | **1,000 ms** | Value at rank 95/100 using *nearest-rank* |
| **p99** | **1,000 ms** | Value at rank 99/100 using *nearest-rank* |
| **Maximum** | **10,000 ms** | Slowest request observed in the complete set of 100 requests |

Mean calculation:

```text
mean =
  (94 × 100 ms + 5 × 1 000 ms + 1 × 10 000 ms) / 100
= (9 400 + 5 000 + 10 000) / 100
= 244 ms
```

What makes this example memorable: **mean 244 ms, p95 1,000 ms, and max 10,000 ms are all simultaneously true**, yet tell three different stories. A dashboard displaying only one of them gives an incomplete picture.

### 3.2. Table Quantiles Are Raw-Request Quantiles

The p95/p99 values above use **nearest-rank**: sort requests ascending and pick position `ceil(q × N)`. Other systems use **continuous interpolation** between observations or **estimation from histogram buckets**, so actual panel p95/p99 values can differ even on the exact same raw sample set.

Therefore, **know the algorithm and source** before comparing quantile numbers across Grafana, Prometheus, and SQL. "p95" alone does not specify whether it is an exact empirical quantile or an estimate.

## 4. Mean: Suitable for Total Time and Overall Load, Easily Masks Slow Tails

For `N` requests with latencies `d₁...dₙ`:

```text
mean_latency = (d1 + d2 + ... + dN) / N
             = total_observed_duration / observed_request_count
```

Mean is useful because:
- It represents **total recorded processing time per observation on average**.
- It aggregates accurately across instances **provided total duration and observation count are preserved**.
- It supports comparing services/routes with clear traffic volume when measurement definitions match.
- It reflects the impact of very slow requests on cumulative duration.

However, mean has limitations:
- A few outliers can pull the mean up even when the vast majority of requests are fast.
- A huge volume of fast requests can keep the mean looking good even while a subgroup of users suffers severe slowness.
- Showing only mean hides whether a distribution is **bimodal**, long-tailed, or degraded in a single region.
- The mean of several **separately computed means** is not automatically the overall mean if group sample counts differ.

### 4.1. Mean Must Be Weighted When Combining Groups

Suppose:

| Instance | Request count | Mean duration |
| --- | ---: | ---: |
| A | 100 | 100 ms |
| B | 5 | 1,000 ms |

**Wrong** average of the two means:

```text
(100 ms + 1 000 ms) / 2 = 550 ms
```

**Correct** mean across all 105 requests:

```text
(100 × 100 ms + 5 × 1 000 ms) / (100 + 5)
= 15 000 ms / 105
≈ 142.86 ms
```

**Why:** one instance contributes 100 requests while the other contributes only 5. In Grafana transformations or PromQL, sum **`_sum` and `_count`** before dividing; do not use `avg(instance_mean_latency)` when instances have different traffic volumes.

## 5. Percentiles: p50, p90, p95, p99 Answer Questions About the Slow Tail

**The `q`-th percentile** is the duration threshold such that **approximately `q × 100%` of observations do not exceed it**, depending on the estimation method. p95 reflects the region near the slower end of the distribution: if p95 = 1 second, roughly 95% of requests take at most 1 second under that observation set and definition.

| Statistic | How to read it | Risk of relying on it alone |
| --- | --- | --- |
| **p50** | Middle of distribution; often near typical experience | Misses roughly the slower half |
| **p90** | Reflects ~10% slow tail | Misses even slower extremes |
| **p95** | Reflects ~5% slow tail | Does not separately reveal max or worst 1% |
| **p99** | Reflects ~1% slow tail | Noisy when sample size is small |
| **p99.9** | Targets rarer tail | Requires very high volume and fine bucket precision |

**Do not say:** "p95 = 1s means 95% of requests took exactly 1s." It means the threshold below which ~95% of observations fall; many requests may be much faster.

### 5.1. p95 Is Not the "Mean of the Slowest 5%"

In the 100-request example:
- Nearest-rank p95 = **1,000 ms**.
- The slowest 5% group contains **4 requests at 1,000 ms and 1 request at 10,000 ms**.
- The average of this tail group is **2,800 ms**.

```text
mean_of_slowest_5_percent =
  (4 × 1 000 ms + 1 × 10 000 ms) / 5
= 2 800 ms
```

This is a **different statistic** and must not be mislabeled p95. If a dashboard needs to measure "how bad is the tail beyond p95", define an appropriate separate metric.

### 5.2. Quantiles from Subgroups Cannot Be Aggregated by Averaging

Suppose instance A has p95 = 120 ms and B has p95 = 1,500 ms. You cannot conclude the service-wide p95 is:

```text
(120 ms + 1 500 ms) / 2 = 810 ms
```

Nor is it sufficient to weight the two p95 numbers by traffic, because **each instance's distribution has already been collapsed to a single quantile**. You need combinable distribution data (raw durations or histogram buckets with matching boundaries), then recompute the quantile.

## 6. Maximum: Reveals the Worst Observed Case, Not Its Frequency

**Maximum (max)** in a request-level observation set is the largest duration:

```text
max_latency = max(d1, d2, ..., dN)
```

In our example, max = **10 seconds**, which may signal a request hitting a DB timeout or long retry. However:

- Max does not say whether **one request or many requests** were similarly slow.
- Max is heavily influenced by **sample size**: across millions of requests, the chance of seeing a large outlier is higher than across 10 requests.
- Max does not tell you whether the typical user is experiencing slowness.
- If the source uses sampling, max is only the **maximum of sampled observations**, not guaranteed to be the maximum of all requests.
- Prometheus histograms generally **do not retain the exact maximum latency of a request**; a `+Inf` bucket does not tell whether a request took 9 seconds or 900 seconds.

**Good presentation:** treat max as **evidence of extremes**, placing it alongside count, mean, and p95/p99; open the log/trace for the specific request if correlation IDs are recorded. Do not use a single outlier as the sole proxy for overall user experience.

## 7. Compare with a Distribution Picture, Not Three Isolated Stat Boxes

```mermaid
flowchart LR
    A["Per-request raw durations"] --> B["Total duration / request count"]
    A --> C["Sort or histogram distribution"]
    A --> D["Pick largest observed value"]
    B --> E["Mean: average load"]
    C --> F["p50/p95/p99: bulk and tail thresholds"]
    D --> G["Max: extreme value"]
    E --> H["Grafana: Stat + Time series + count"]
    F --> H
    G --> H
    H --> I["Explore Loki / Tempo to investigate"]
```

Three questions must be answered together:

1. **Mean**: is average processing time rising?
2. **p95/p99**: is the slow tail degrading, and how many observations are affected?
3. **Max**: have extreme cases occurred, and is it a lone outlier or a broader cluster?

For example, after a deploy:
- Mean rises slightly, p95 surges, max rises: **the slow tail is degrading**.
- Mean rises, p95 rises, max barely changes: **many requests slowed down**, not just one outlier.
- Mean/p95 remain stable, max spikes: **a few extreme requests**, inspect sampling/trace IDs.
- All three drop while RPS drops to 0: **do not declare recovery**; zero traffic can render latency stats undefined.

## 8. Choosing Prometheus Data: Classic Histogram, Native Histogram, Summary, Gauge

Prometheus has multiple ways to instrument duration. Even with the same functional label "latency", the required calculations differ:

| Measurement type | Typical series | Mean | p95/p99 | Request-level maximum |
| --- | --- | --- | --- | --- |
| **Classic histogram** | `*_bucket{le="..."}`, `*_sum`, `*_count` | `rate(_sum) / rate(_count)` | `histogram_quantile` on buckets | No exact max from buckets |
| **Native histogram** (if supported) | Native histogram sample, metric name without classic `_bucket` | `histogram_avg(rate(metric[...]))` when supported | `histogram_quantile` on native histogram | Exact request max not guaranteed |
| **Summary** | `*_sum`, `*_count`, and possibly `quantile="..."` series | Summed sum/count can aggregate accurately | Client-computed quantiles, **cannot aggregate p95 directly across replicas** | No exact max unless instrumented |
| **Last/current duration gauge** | `request_duration_seconds` as value at update time | Not automatically request-level mean | Has no distribution | `max_over_time` only maximizes **observed gauge samples** |
| **Raw request events/logs/traces** | Each event has duration and timestamp | Computable if complete | Computable per chosen method | Max known **within observed events** |

**Do not guess the data type from the metric name.** Inspect `_bucket`/`_sum`/`_count`, series labels, metadata, and actual instrumentation in Prometheus/Explore.

### 8.1. Classic Histograms Have Cumulative Buckets

For example, `http_request_duration_seconds_bucket` has label `le` with boundaries `0.1`, `0.3`, `1`, `3`, `10`, `+Inf` (seconds). Each bucket count is the number of observations **less than or equal to that bound**, so buckets are **cumulative**, not disjoint bins.

If `le="1"` has count 99 and `le="+Inf"` has count 100, there are **not 199 requests**. Total requests is `+Inf` or `_count`; requests in `(1s, +Inf]` is **100 − 99 = 1**.

This is a critical pitfall when building Heatmaps or computing quantiles: summing all bucket counts as if they were independent will **double-count**.

## 9. PromQL: Computing Mean Latency Properly from `_sum` and `_count`

Assume a classic histogram provides:
- `http_request_duration_seconds_sum`: total observed duration in **seconds**.
- `http_request_duration_seconds_count`: total observation count.
- Labels `environment`, `service`, `region`, `route` (depending on instrumentation).

**Mean latency by service and region (in seconds):**

```promql
sum by (service, region) (
  rate(
    http_request_duration_seconds_sum{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
/
sum by (service, region) (
  rate(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

**Why is this right?**
- `rate(_sum)` is the rate of **total processing seconds accumulated per second**.
- `rate(_count)` is the rate of **observations per second**.
- Dividing the two rates yields **seconds per request**, i.e., mean duration over the rate window.
- `sum by(service,region)` combines instances properly weighted by total duration and count.
- PromQL `rate` runs **before `sum`** to handle counter resets per series accurately.

### 9.1. Converting Seconds to Milliseconds If Desired

If you want the query to return milliseconds:

```promql
1000 *
(
  sum by (service, region) (
    rate(http_request_duration_seconds_sum{
      environment="prod",service="checkout"
    }[5m])
  )
  /
  sum by (service, region) (
    rate(http_request_duration_seconds_count{
      environment="prod",service="checkout"
    }[5m])
  )
)
```

`0.244` seconds equals `244` milliseconds. **Pick one convention**: either keep the query in seconds and set Grafana Unit to seconds, or multiply by 1000 and set Unit to milliseconds. Never multiply by 1000 while keeping the unit as seconds.

### 9.2. When There Are No Observations in the Window

If `rate(_count) = 0`, mean request latency is **undefined**. If series are absent, division may return no data. Do not blindly apply `clamp_min(count_rate, 0.001)` or `or vector(0)` to turn "no requests" into 0 ms latency.

Place **request count/rate** next to mean; inspect `up`, freshness, and sample sufficiency for `rate()` before deciding.

## 10. PromQL: Computing p95/p99 Properly from Classic Histograms

With classic histograms, compute `histogram_quantile` from bucket rates:

**p95 latency by service and region (in seconds):**

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval])
  )
)
```

**p99 similarly:**

```promql
histogram_quantile(
  0.99,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval])
  )
)
```

Explanation of each part:

1. `rate(..._bucket[$__rate_interval])` gets cumulative observation rates per bucket over the window.
2. `sum by(le, service, region)` sums across instances/pods along matching `le` boundaries while keeping desired output dimensions.
3. `histogram_quantile(0.95, ...)` estimates the p95 threshold from the **combined bucket distribution**.
4. The result is in **seconds**, matching the base metric; choose the right Unit in Grafana.
5. If the dashboard needs only **one p95 for all of checkout**, use `sum by(le)` after filtering `service`/`environment`; region breakdown is then dropped.

### 10.1. Why Not Use `avg` of Per-Pod p95?

Wrong for request-level aggregation:

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

This query can also break **bucket structure** if `histogram_quantile` lacks properly grouped `le` buckets per histogram; calling it without explicit dimensions can yield unintended results.

Even when per-pod p95 is computed cleanly and then averaged with `avg`, **the mean of pod p95 values is not the service's request-level p95**. The right flow is **sum bucket rates first → `histogram_quantile` second**.

### 10.2. Bucket Boundaries Determine Accuracy

Classic histograms **do not store individual request durations**. `histogram_quantile` estimates percentile location by linear interpolation inside a bucket. With coarse buckets like `0.1, 1, 10` seconds, estimated p95 can diverge sharply from the raw-request quantile; results can also cluster near the highest finite bucket bound.

Do not compare **histogram-derived p95** against **exact p95 from raw SQL events** down to the millisecond without examining bucket definitions and quantile algorithms.

### 10.3. Buckets Must Share Identical Boundaries to Merge

If instance A uses `le="0.3"`, `le="1"` while instance B uses a different bucket configuration, the merged histogram may fail to preserve a valid distribution. Standardize bucket configurations across instances of the same metric, especially across versions of a service.

## 11. Native Histograms: Different Data Format, Still Requires Verifying Conditions

In environments where **Prometheus native histograms** are enabled and supported, histogram samples can be stored directly under `http_request_duration_seconds` instead of classic `_bucket` series. Illustrative syntax:

**Native histogram p95 by service:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

**Native histogram mean when supported:**

```promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Another way to compute native histogram mean is combining `histogram_sum` and `histogram_count` on histogram rates where supported by your version.

**Verify:**
- Prometheus datasource actually **ingests native histogram samples**, not only classic ones.
- Version and Grafana plugin support the chosen functions/expressions.
- Aggregation and bucket schemas are compatible; do not mix incompatible flavors.
- Label scopes, query windows, and units are correct.
- Native histograms still **approximate distributions** via bucket schemas; they do not automatically yield exact request maxima.

Do not build a second panel by merely stripping `_bucket` from the metric name when the backend has no native histograms. Check **Explore and metadata** first.

## 12. Summary: Client-Computed Quantiles Cannot Usually Be Merged into Service-Wide p95

A **Prometheus Summary** instrumentation can export:
- `http_request_duration_seconds_sum`.
- `http_request_duration_seconds_count`.
- `http_request_duration_seconds{quantile="0.5"}`, `{quantile="0.95"}` series depending on exporter config.

You can compute a combined **mean** from sum/count when they behave as counters for non-negative durations:

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

**Do not do this to get service-wide p95:**

```promql
avg by (service) (
  http_request_duration_seconds{quantile="0.95"}
)
```

Why: each instance computed quantiles over its **local distribution and specific algorithm/window**; final p95 numbers alone cannot reconstruct the combined distribution. The average of local p95s **is not** the p95 across all requests.

**When you need p95 across multiple pods, regions, or versions**, consider a **histogram** with appropriate buckets/merge semantics or a representative raw-event backend capable of computing quantiles. If only Summary quantiles exist, explicitly label them as **instance/source-specific p95**, never global p95.

## 13. Maximum in Prometheus: `max_over_time` of What?

This is the most common trap when comparing mean, percentile, and maximum.

Suppose a dashboard has a **per-minute p95** series. You write:

```promql
max_over_time(
  service_latency_p95_seconds[1h]
)
```

If `service_latency_p95_seconds` is actually a **gauge/recording rule storing per-minute p95**, the result is:

> **The highest p95 value among the per-minute p95 samples over one hour.**

It is **not** the slowest individual request duration in that hour. Likewise:
- `max_over_time(mean_latency_seconds[1h])` = **the highest mean latency among mean samples**, not the max request.
- `max(p95_series)` across instances = **the highest p95 among those instances**, not the combined p95 or max request.

### 13.1. If There Is a "Last Request Duration" Gauge

An application might instrument a gauge holding the duration of the **most recently completed request**:

```promql
max_over_time(
  last_http_request_duration_seconds{
    service="checkout"
  }[15m]
)
```

This is only the **largest value among the gauge samples scraped by Prometheus in 15 minutes**, not necessarily the maximum across all requests. Many requests can happen between two scrapes, overwriting an extreme value before Prometheus reads it. Such metrics can also introduce cardinality/performance issues if given inappropriate labels.

### 13.2. Measuring Exact Observed Max Request Latency Requires Other Sources or Dedicated Instrumentation

Purposeful options:
1. **Complete raw request events** with duration → `MAX(duration)` in SQL or an analytical backend.
2. **Application-emitted max metric over a defined window**, properly reset per window and scraped/aggregated without losing extremes.
3. **Logs recording duration for every response** → `max_over_time`/aggregation on parsed log samples, provided logging is complete and undropped.
4. **Specific slow traces** → finds extremely slow requests/spans in observed traces, though not guaranteed to be the overall max if sampled.

**Never title a panel "Max request latency" if the underlying metric only supports "Max observed p95", "Max sampled gauge", or "Max logged duration".** Name panels after the exact quantity measured.

## 14. SQL: Computing Mean, Quantiles, and Maximum from Raw Response Events

Suppose PostgreSQL has a hypothetical table:

```text
http_response_events(
  finished_at       timestamptz,
  environment       text,
  service           text,
  region            text,
  route             text,
  status_code       integer,
  request_id        text,
  duration_ms       numeric
)
```

**Data contract of this example:** each row represents **one completed, measured response**, not multiplied by joins; `duration_ms` is numeric milliseconds, non-negative; and the analyzed dataset is complete for the intended scope.

PostgreSQL query from Grafana computing all three statistics over the exact same row set:

```sql
SELECT
  service,
  region,
  COUNT(*) AS observed_requests,
  ROUND(AVG(duration_ms), 2) AS mean_ms,
  ROUND(
    (PERCENTILE_CONT(0.50)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p50_ms,
  ROUND(
    (PERCENTILE_CONT(0.95)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p95_ms,
  ROUND(
    (PERCENTILE_CONT(0.99)
      WITHIN GROUP (ORDER BY duration_ms))::numeric,
    2
  ) AS p99_ms,
  MAX(duration_ms) AS max_observed_ms
FROM http_response_events
WHERE $__timeFilter(finished_at)
  AND environment = 'prod'
  AND service = 'checkout'
  AND duration_ms IS NOT NULL
  AND duration_ms >= 0
GROUP BY service, region
ORDER BY observed_requests DESC, service, region;
```

**Reading the query properly:**
- `AVG`, `PERCENTILE_CONT`, and `MAX` operate over the exact same rows with valid `duration_ms` in range.
- `PERCENTILE_CONT` uses **continuous interpolation**, so SQL p95 can differ from **nearest-rank** and histogram-estimated p95.
- `COUNT(*)` here is **selected row count**, not automatically equal to system-wide request count if there is sampling, duplication, dropped logs, or unrecorded timeouts.
- `MAX(duration_ms)` is the **maximum within this SQL event set**, not provably the max of all requests if source coverage is incomplete.
- If the SQL datasource is not PostgreSQL, quantile syntax may differ; do not assume every SQL engine supports `PERCENTILE_CONT` identically.

### 14.1. Why Filter Invalid Durations?

A row with `duration_ms = -20` or `duration_ms = "timeout"` is not a valid numeric duration by definition. Do not coerce invalid values to 0 just to run aggregations. In real systems, **track the count of excluded rows** so corrupted datasets do not artificially improve mean/p95.

### 14.2. How Accurate Can p95 Be?

`PERCENTILE_CONT(0.95)` over 100 raw durations interpolates between adjacent ranks. `PERCENTILE_DISC` (where supported by SQL) returns an exact observed value for discrete quantiles. Grafana does not override the backend algorithm; **percentiles are computed wherever the query executes**.

## 15. Check Completeness, Duplicates, and Timing Before Calling `MAX` Truth

An `http_response_events` table with 100,000 rows does not mean 100,000 unique requests. Common pitfalls:

- Both gateway and application log the same response in two places, then an uncontrolled **`UNION`/join** merges them.
- A retried request generates multiple attempts: are you measuring **per attempt** or **per end-user transaction**?
- Log pipeline sampling or dropping omits fast or slow requests.
- Tracing samples only a subset of traffic.
- Filtering `status_code < 500` drops the slowest timeout error requests.
- Events have null duration when unmeasured, and omitting nulls lowers p95.
- SQL time range filters on **`finished_at`**, whereas Prometheus records at a different observation timestamp.
- A query runs `LIMIT 1000` and takes max over just the returned rows, omitting other requests.

### 15.1. Simple Check on Request ID

If `request_id` is expected to be unique **within the business scope**, diagnose duplicates:

```sql
SELECT
  request_id,
  COUNT(*) AS copies
FROM http_response_events
WHERE $__timeFilter(finished_at)
  AND environment = 'prod'
  AND service = 'checkout'
  AND request_id IS NOT NULL
GROUP BY request_id
HAVING COUNT(*) > 1
ORDER BY copies DESC;
```

**Warning:** multiple rows for one `request_id` may be **valid attempts or spans**, not duplicates, depending on schema. Define the expected **grain** before deduplicating. Blindly using `DISTINCT` can erase genuine attempts and skew tail latency.

### 15.2. Display Sample Count Side by Side

A panel group should include:
- **Observed requests / requests per second**.
- **Mean, p95, p99** from the same cohort when compared directly.
- **Max observed**, stating source where available.
- **Telemetry freshness / sample age** if stale data is a risk.

If request volume approaches 0, a p99 with too few samples **cannot be trusted to claim a healthy tail**.

## 16. Time Range, Rate Window, Step, and Auto-Refresh Are Four Different Controls

In Grafana, learners easily see "Last 1 hour" in the time picker and assume each p95 point is calculated over 1 hour. In reality:

| Component | What it controls | Example |
| --- | --- | --- |
| **Dashboard time range** | Span of the time axis queried | `Last 1 hour` |
| **PromQL range window** | Historical window feeding each mean/p95 point | `[5m]` or `[$__rate_interval]` |
| **Query step / Min interval** | Frequency of points evaluated/plotted on X-axis | e.g., one point per minute |
| **Dashboard auto-refresh** | How often the browser re-queries | `30s` |
| **Scrape interval** | Cadence at which Prometheus scrapes metrics | e.g., `15s` |
| **Ingestion lag** | Delay until samples reach datasource | Pipeline-dependent |

With `Last 1 hour`, `histogram_quantile(...rate(bucket[5m]))`, and 1m step, the chart contains about **60 points**, each estimating the quantile **over a sliding 5-minute window**. Adjacent points **share many observations**; they are not 60 independent slices.

### 16.1. Max of the p95 Curve Is Not the One-Hour p95

Suppose a chart has 60 p95 points, each over 5 minutes. A Grafana Stat using the **Max** reducer across those 60 points gives:

> **The highest 5-minute p95 among the evaluated windows.**

It is **not the p95 across all requests in that 1 hour**. To get an estimated one-hour p95 from a classic histogram, compute `histogram_quantile` over bucket rates/increases spanning **the full 1-hour window** with an explicit scope:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    increase(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[1h])
  )
)
```

This estimates p95 **from the histogram over a single 1-hour window ending at query evaluation time**, not a pre-stored sample. Use an **Instant query** at the target time or control evaluation timing carefully to avoid computing many overlapping 1-hour windows and reducing them.

### 16.2. Mean of Per-Minute Means Can Also Be Wrong

A Stat applying the `Mean` reducer to a 1-minute mean latency curve **averages the per-minute averages over time**. If traffic varies across minutes, the result does not equal **hourly total duration / hourly request count**. To get an hourly mean, compute `increase(_sum[1h]) / increase(_count[1h])` with identical scope and sufficient data, rather than applying a mean reducer to precomputed ratios.

## 17. Units: 0.85 Seconds and 850 ms Are the Same Value, Not Two Latency Levels

Many Prometheus metrics measure duration in **seconds**, while logs/SQL often use milliseconds. Conversion table:

| Raw value | Raw unit | Equivalent | Easy confusion |
| --- | --- | --- | --- |
| `0.085` | seconds | 85 ms | Not 0.085 ms |
| `0.244` | seconds | 244 ms | Not 244 seconds |
| `1.0` | seconds | 1,000 ms | One second, not 1 ms |
| `850` | milliseconds | 0.85 s | Not 850 seconds |
| `10.0` | seconds | 10,000 ms | 10-second outlier |

In **Field options → Standard options → Unit** (UI labels may vary):
- If the query returns **seconds**, select an appropriate seconds/duration unit.
- If the query returns **milliseconds** after multiplying by 1000, select **milliseconds**.
- If a Table has multiple duration fields, apply **field overrides** to the respective columns.
- Watch auto-scaling/display units: titles should clarify `p95 latency (ms)` if the actual values are ms.

**Unit controls display formatting only**; it does not fix query values. Titling a panel `p95 (ms)` while the query returns `0.95` seconds can mislead viewers into reading **0.95 ms** if the Unit is misconfigured.

## 18. Choosing Visualizations: Stat, Time Series, Table, and Heatmap

The three statistics should appear in a deliberate layout rather than three contextless stat boxes missing a denominator.

| Visualization | Useful for | Configuration / things to watch |
| --- | --- | --- |
| **Stat** | Near-current mean/p95/p99 | Statistic name, unit, `Last`/`Last not null` reducer, freshness |
| **Time series** | Comparing mean/p95/p99 trends over time | All lines must clearly state unit, scope, and window |
| **Table** | Comparing region/route/version alongside request count and max observed | Sort by p95/p99, keep count column, don't rely only on color |
| **Heatmap** | Seeing the entire duration distribution and slow tail | Histogram bucket source and proper transform; avoid summing cumulative buckets |
| **Histogram visualization** | Distribution of durations within a dataset or observation set | Do not equate a summary histogram with a time series |
| **Logs/Trace view** | Opening slow requests/spans as evidence | Sampling/retention and real IDs |

Suggested layout:

```text
[Environment: prod] [Service: checkout] [Region: All] [Last 1h]

LOAD AND FRESHNESS
[RPS] [Request count] [Sample age / telemetry health]

LATENCY
[Mean latency] [p95 latency] [p99 latency] [Max observed (if available)]

TRENDS
[Time series: mean, p95, p99] [Heatmap: latency distribution]

BREAKDOWN
[Table: route | region | count | mean | p95 | p99 | max observed]

INVESTIGATION
[Explore Loki slow requests] [Tempo trace search] [Deploy annotations]
```

**Do not turn 0 requests into a neat "0 ms"** when latency cannot be computed due to zero observations. Show **No data / Insufficient samples** alongside RPS and telemetry health.

## 19. Naming Panels and Legends So Statistics Are Never Confused

A good title answers **statistic**, **scope**, **window**, and **unit**:

| Vague title | Clearer title |
| --- | --- |
| `Latency` | `Checkout mean request latency (ms) — 5m window` |
| `P95` | `Checkout p95 response duration (ms) — prod/ap` |
| `Max latency` | `Max observed request duration from access logs (ms)` |
| `Max P95` | `Highest 5m p95 during selected range (ms)` |
| `Average of latency` | `Request-weighted mean latency from _sum/_count (ms)` |
| `Slow requests` | `Requests exceeding 1s — count/5m` |

**Legend suggestion:** `Mean (5m)`, `p95 (5m)`, `p99 (5m)`, plus service/region when showing multiple series. Never name a line `Max latency` if it uses `max_over_time(histogram_quantile(...))`, because that is not a request-level maximum.

### 19.1. When Combining Multiple Regions

With two regions, a `p95 ap` line and a `p95 eu` line describe **regional quantiles**. A `p95 global` line must be computed from **buckets of both regions**, not by averaging the two lines. To display a single global p95, group buckets by `le` after filtering the right service/environment, then recompute the quantile.

### 19.2. Setting Evidence-Based Thresholds

Example test thresholds:
- Mean latency `> 300 ms` warns on average degradation.
- p95 latency `> 1,000 ms` warns on slow tail.
- p99 latency `> 2,000 ms` warns on severe tail.

These are **illustrative values**, not universal SLOs. A p95 exceeding threshold does not immediately reveal how many users are affected if traffic is tiny or request counts are incomplete. Combine RPS/count, Error rate, and product objectives.

## 20. SLO: "95% of Requests Under 300 ms" Is Not Necessarily Best Measured by Interpolated p95

A latency objective might be:

> **Over the SLO window, at least 95% of valid HTTP responses must have duration at most 300 ms.**

If a classic histogram includes bucket `le="0.3"` (300 ms), you can directly compute the **fraction of requests at or below 300 ms**:

```promql
100 *
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    environment="prod",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="prod"
  }[5m])
)
```

Meaning: **% of observed requests falling in bucket ≤ 0.3s**. This directly answers the threshold compliance ratio within the window, rather than interpolating p95 and comparing it to 300 ms.

**Conditions to verify:**
- Instrumentation actually provides bucket **`le="0.3"`**; otherwise do not use this query verbatim.
- Numerator/denominator share service, scope, window, and definition; missing data does not become 0%.
- Success and error requests are included consistently with the SLO convention.
- A 5-minute rate window may not match the **long-term SLO compliance window**; operational alert rules require separate design.
- With native histograms, computing fractions under a threshold uses different functions/approaches per version/schema; do not apply `le` filters if the metric is native.

### 20.1. p95 and Fraction Under Threshold May Agree on Trend Yet Differ Numerically

With coarse buckets, `histogram_quantile(0.95, ...)` is an **interpolated p95 estimate**, whereas the fraction in bucket **≤0.3s** is computed directly from the cumulative count at that bound. When the objective sits on an **actual bucket boundary**, the direct fraction can be cleaner for pass/fail checks. Both expressions still require checking instrumentation, scope, and completeness.

## 21. Low Traffic: p99 Can Be Extremely Noisy with Small Sample Sizes

Suppose a service receives only **20 requests in 5 minutes**:
- Nearest-rank p95 sits at **request #19**.
- Nearest-rank p99 sits at **request #20**, which is the **maximum of those 20 requests**.
- If a single 10-second request appears or disappears between windows, p99 swings dramatically even though the system had only 20 observations.

With histogram quantiles, p99 also suffers from **bucket interpolation error**. Never call a chart "rock-solid p99" when computed from just a few requests per window.

**Design under low traffic:**
1. Display **observed request count** next to quantiles.
2. Consider a longer window if analytical goals allow; document the trade-off between detection delay and smoothing.
3. Implement an **`INSUFFICIENT_SAMPLES`** state per statistical/business rules when needed.
4. Do not fill p95/p99 with 0 when there are no requests.
5. Inspect raw events/traces when sample counts are low, but do not treat sampled traces as complete data.
6. With very sparse data, inspecting **actual durations** can be more informative than relying solely on a quantile.

### 21.1. Another Issue: Good p95 Because the Slowest 5% Was Dropped

Suppose logging drops timed-out requests, or instrumentation records only successful requests. p95 can drop because **the slowest requests were excluded**. Check:
- Are durations recorded for **timeouts/cancellations**?
- Are HTTP 5xx included in the latency population?
- Do client/gateway retries cause events to no longer map one-to-one per transaction?
- Does the collector/log pipeline drop long or overloaded events?

If observation coverage shifts, comparing p95 before and after a deploy can mislead even if the statistical math is exact.

## 22. Loki: Logs with Duration Help Investigate Extremes, Subject to Coverage

If the application writes structured logs for **every response**:

```json
{
  "service_name": "checkout",
  "route": "/payment",
  "region": "ap",
  "status_code": 504,
  "duration_ms": 10000,
  "trace_id": "0123456789abcdef0123456789abcdef"
}
```

You can find slow events using LogQL where labels and JSON parsing are supported:

```logql
{service_name="checkout", region="ap"}
  | json
  | __error__=""
  | duration_ms > 1000
```

This is a **log query** for investigating individual events, not an automatic error rate or p95. JSON label filter conditions and numeric parsing depend on field types and Loki version; verify in Explore.

An illustrative calculation of **max observed `duration_ms` in logs** using an unwrapped range:

```logql
max(
  max_over_time(
    {service_name="checkout", region="ap"}
      | json
      | unwrap duration_ms
      | __error__=""
    [5m]
  )
)
```

If it returns a value, that is the **maximum among selected log samples** over 5 minutes after parsing/filtering across the queried streams. It **does not** guarantee the system-wide request-level maximum if:
- A request produces no log.
- Loki drops/delays logs or time range/limits truncate results.
- `duration_ms` is logged only for successful responses.
- A single request generates multiple log events.
- Logs record **DB call** duration while the dashboard labels it "HTTP response latency".

**Feature note:** unwrapped numeric/log query syntax depends on Loki version and actual labels. If there is no numeric `duration_ms` field, do not just switch Grafana Unit to milliseconds and pretend log text became numbers.

## 23. Tempo: One Very Slow Trace Is Evidence, Not the Global Maximum

Tempo helps inspect **trace/span durations**, dependencies, and wait times. Example TraceQL searching for traces with checkout activity exceeding 1 second:

```traceql
{ resource.service.name = "checkout" && duration > 1s }
```

If you find a trace with a 9-second DB wait span, that is **concrete evidence** for investigating extreme latency. However:

- A trace ID does not always equal one HTTP response; a trace can contain **many spans**.
- Traces are subject to **head/tail sampling**, retention, search limits, or ingest lag.
- Finding one slow trace **does not prove it is the slowest request** across all requests.
- Quantiles over sampled traces do not automatically represent full-traffic p95 if sampling is non-random or unweighted.
- A dependency span duration differs from the user's **end-to-end latency**.

**Signal correlation should follow a clear path:**

```mermaid
flowchart TD
    A["Grafana: p95/p99 spikes"] --> B["Scope service, region, route, and time"]
    B --> C["Prometheus: RPS, counts, 5xx, saturation"]
    C --> D["Loki: slow request events and trace_id"]
    D --> E["Tempo: matching trace/spans"]
    E --> F["Check dependencies, retries, queues, deploys"]
    F --> G["Verify post-change via metrics and sufficient traffic"]
```

Moving from an aggregate metric to a specific trace requires an **actual `trace_id` or exemplar**, never guessing a trace ID from a p95 value or spike timestamp.

## 24. Alerting: Choose the Statistic Matching the Condition You Want to Catch

An alert rule named "latency high" is underspecified if it omits whether it tracks **mean, p95, p99, or maximum**.

| Goal | Useful statistic type | Risk |
| --- | --- | --- |
| Detect widespread slowdown | Mean alongside RPS and p95 | Mean can hide tail |
| Detect many users experiencing slowness | p95/p99 or fraction below SLO threshold | Low traffic and histogram buckets add noise |
| Catch extreme outliers | Max observed from full-coverage source | One outlier can make alerts overly noisy |
| Evaluate "95% under 300 ms" SLO | Fraction of requests ≤300ms when bucket exists | Query must use exact bound and time window |
| Detect loss of observability | Scrape/ingest health, No Data/Error | Missing data does not mean 0 latency |

### 24.1. Rule Lifecycle and Labels

Example alert idea: `checkout p95 > 1s for 5 minutes, sufficient traffic, fresh source`. Real implementation requires:
- Query computing **p95 at the right grain** (`service`/`region`), unit seconds.
- Defined threshold condition, **evaluation interval**, **pending period**, and dependencies.
- **No Data/Error** handling policy.
- Separate signal for **zero/low traffic** so alerts do not assume "p95 OK".
- Routing labels `service`, `environment`, `region`, `severity`, `team`.
- Runbook/link back to metrics dashboard and Explore.

**Do not** pick a 10-second max threshold and apply it to p95, or vice versa, just because both use seconds. Changing the statistic changes the alerting question.

### 24.2. Alert List and Annotations Help Read Timeline Context

You can place an **Alert list** alongside mean/p95 Time series and **annotations** marking deploys/rollbacks, but:
- Alert list shows **evaluation state**, not an alternative p95 calculation.
- Annotations show change events near metric shifts, not proof of causation.
- Alert Firing can lag behind spikes due to pending/evaluation/ingest delays; investigate using **actual metrics and time ranges**.
- A green panel does not guarantee fresh data or sufficient requests; verify freshness/count.

## 25. Case Study: p95 Spikes After Deploy While Mean Still Looks "Fine"

Suppose production `checkout` performs a rolling deploy of a new version. The dashboard shows:

| Phase | Requests/5m | Mean | p95 | p99 | Max observed from access logs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before deploy | 30,000 | 150 ms | 350 ms | 900 ms | 4,000 ms |
| After deploy | 30,000 | 190 ms | 1,400 ms | 3,600 ms | 12,000 ms |
| After rollback | 29,500 | 155 ms | 380 ms | 940 ms | 4,500 ms |

These are **hypothetical numbers** for practicing investigative reasoning, not standard thresholds. Notice the max source is explicitly noted as **access logs** rather than claiming it came natively from a Prometheus histogram.

### 25.1. If On-Call Looks Only at Mean, What Could They Miss?

Mean rose from 150 ms to 190 ms—about a 27% increase. Someone might remark "still under 200 ms". Yet p95 jumped **4x**, p99 jumped **4x**, and observed max climbed to 12 seconds. This reveals a **severe slow tail**, consistent with a hypothesis that a subset of requests hit timeouts or retries while most stayed fast.

### 25.2. Evidence-Based Investigation

1. **Confirm scope:** `prod`/`checkout`, identical region, route, versions, and before/after latency boundaries.
2. **Check RPS/count:** requests/5m stayed around 30,000, so quantile shifts are not an artifact of traffic dropping to 0.
3. **Read metrics:** did p95/p99 spike simultaneously with queue depth, pending DB connections, or error rate?
4. **Read deploy annotation:** an event preceded the spike, which is a lead—verify exact chronology.
5. **Split by version:** if the new version shows high p95 while the old version stays flat, evidence linking the deploy strengthens.
6. **Explore Loki logs:** locate slow requests, timeouts, retries, and real trace IDs in that time window.
7. **Open Tempo traces:** inspect which spans grew in duration on slow requests, accounting for sampling.
8. **Verify post-rollback:** p95/p99 dropped while RPS stayed comparable, supporting impact assessment while still checking concurrent changes.
9. **Verify data integrity:** bucket queries, units, sample completeness, and rule definitions did not change across the deploy.
10. **Report:** state mean/p95/p99/max observed, request counts, error rate, scope, window, and source confidence.

**Lesson:** the same system can sustain a relatively low mean latency while a group of customers suffers severe delays. Thus, **a single average number is never enough for decision-making**.

## 26. Grafana Hands-On: Building a Consistent-Scope Panel Set

Perform this exercise on a **test dashboard or an editable copy**, using real metric names from your datasource. If your environment lacks histograms or logs/traces, complete the corresponding parts on illustrative data and explicitly document the limitations.

### Step 1 — Inspect Instrumentation in Explore

In Prometheus Explore:
1. Search for `*_bucket`, `*_sum`, `*_count`, or corresponding native histogram metrics.
2. Identify whether the metric is a **classic histogram, native histogram, Summary, or gauge**.
3. Check `le`, labels `service, region, route, status`, units, and the emitting source.
4. Pick a time range with **traffic** and fresh samples; check `up` or system telemetry health.

### Step 2 — Create Mean Latency

Use `sum(rate(_sum[5m])) / sum(rate(_count[5m]))` grouped by `service, region`. Set Unit to seconds if not multiplying by 1000. Pair with request count/rate to avoid evaluating when the denominator is 0.

### Step 3 — Create p50/p95/p99

Replicate `histogram_quantile(q, sum by(le, service, region)(rate(_bucket[5m])))` with `q = 0.50, 0.95, 0.99`. Confirm identical window, labels, and units. Never use `avg(p95_by_pod)`.

### Step 4 — Create Time Series and Stat

- Time series with mean, p95, p99, clearly labeled `(5m)` and unit.
- Stat for one selected statistic, clearly noting `Last`, `Last non-null`, or the chosen reducer.
- Place RPS/requests and freshness next to Stat to spot low/no traffic.
- If using the `Max` reducer on a p95 time series, title it **"Highest p95 over selected time range"**; do not call it max request duration.

### Step 5 — Create a Table by Region or Route

Display `service, region/route, request count, mean, p95, p99` from grain-aligned queries. If complete SQL events exist, add `max_observed_ms`. Never join SQL rows solely on `service` when multiple regions/status codes remain.

### Step 6 — Check Histogram and Heatmap

If classic histograms exist:
1. Confirm bucket counts are **cumulative**.
2. Use datasource/visualization/transformation features supported by your version to render a distribution Heatmap.
3. Verify the pipeline plots **true bin counts** rather than stacking cumulative buckets.
4. Compare Heatmap p95 with PromQL and note bucket interpolation error.
5. State the highest finite bucket bound; never treat `+Inf` as a max duration.

### Step 7 — Test Low Traffic and No Data

Pick a rare route or zero-traffic window:
- Confirm whether mean/p95 produce valid values.
- Check `rate(_count)` or observed request count.
- Do not configure unconditional `null → 0 ms` mapping.
- Check whether series are stale/missing scrapes rather than blindly relying on `Last non-null`.

### Step 8 — Find Extremely Slow Requests

If Loki has a duration log field, filter >1 second or max log duration as in Section 22. Open an actual trace ID in Tempo (if available) and explain the relationship between **span duration**, **request duration**, and **sampling**. Never claim a discovered trace is "the slowest request" without proving full coverage.

### Step 9 — Test Aggregation Levels

Set filters:
- `service = checkout`, `region = ap`.
- `service = checkout`, `region = eu`.
- `service = checkout`, `region = All`.

When combining regions, verify mean comes from **sum/count** and p95 is recomputed from **buckets**, not by averaging displayed numbers. When selecting `All`, ensure environments or incompatible request definitions are not mixed.

### Step 10 — Save and Re-Read

Save the dashboard per permissions; if managed via **Git/provisioning**, update the source properly or save a copy. Reload and check:
- Time range, query windows, step, refresh.
- PromQL, labels, histogram type.
- Units, aliases, thresholds, reducers.
- Low/no traffic cases and stale data.
- Data links to Loki/Tempo, annotations, and related rules if configured.

## 27. Quick Diagnostic Table When Mean, p95, and Max "Don't Make Sense"

| Symptom | Suspect | Check/Fix |
| --- | --- | --- |
| Mean low while p95 high | Slow tail; subgroup impacted | Inspect p99, distribution, route/region, logs/traces |
| Max huge while p95 steady | Few outliers or measurement bug | Inspect raw events, count, retries, timeouts |
| Service mean wrong relative to traffic | Unweighted average of per-instance means | Sum duration and count before dividing |
| Global p95 equals average of regional p95s | Quantiles aggregated incorrectly | Merge histogram buckets first, then compute p95 |
| SQL p95 differs from Prometheus | Quantile algorithm, bucket interpolation, scope, or sampling | Compare distributions, boundaries, source coverage |
| Heatmap shows abnormally large counts | Summing classic cumulative buckets | Convert cumulative counts to bin counts properly |
| `max_over_time(p95)` called "Max request latency" | Confused max of statistic with max of raw event | Rename panel; use request-level max source |
| p99 swings wildly on rare route | Small sample size and noisy tail quantile | Show request count; consider suitable window |
| p95 drops to No data after deploy | Histogram metric/labels changed or samples lost | Explore `_bucket`/`_count`, scrape health |
| Mean 0 ms when RPS is 0 | Null/zero denominator filled with 0 | Keep No data; add traffic/freshness |
| p95 is 0.9 but dashboard says 0.9 ms | Query returns seconds, wrong unit | Set seconds, or multiply by 1000 and use ms |
| p95 stays flat despite timeouts in logs | Timeouts uninstrumented or logs differ in scope | Check boundaries/status/sampling |
| p95 very low yet users complain of slowness | Server-side measurement excludes network/queue/client | Compare client/gateway/app boundaries |
| One deploy changes p95 vs other pods | Inconsistent bucket/label config | Inspect exporter/histogram schema across versions |
| p95 shows a number despite stale sample age | `Last non-null` hides staleness | Add freshness indicator and telemetry alert |
| p95 rises while error rate is 0% | Latency and errors are distinct signals | Check timeout boundaries, cancellations, RPS |
| "Max" drops when sampling turns on | Only maximizing smaller sample subset | Read sampling/retention policy |
| p95 alert Firing while panel looks below threshold | Rule window/scope differs from dashboard, or pending | Compare evaluation, units, labels, and time range |

## 28. Acceptance Checklist and Self-Assessment Questions

### 28.1. Checklist Before Publishing a Latency Dashboard

- [ ] Clearly documented **from where to where latency is measured**, and which requests are included.
- [ ] Identified whether the metric is a **classic/native histogram, Summary, gauge, or raw events**.
- [ ] Mean is calculated as **total duration / total observations** at the same grain/window.
- [ ] When combining instances, mean uses **`sum(_sum) / sum(_count)`**, never averaging means.
- [ ] p95/p99 are computed from **properly combined distributions**, never averaging pod/region p95s.
- [ ] With classic histograms, kept `le` for `histogram_quantile` and understood cumulative buckets.
- [ ] Understood **bucket interpolation** makes estimated p95 differ from raw percentiles.
- [ ] "Max" on panels clearly specifies **max observed request**, **max sampled gauge**, or **max p95 over time**.
- [ ] Never claimed Prometheus histograms provide **exact request maxima** when they do not.
- [ ] Displayed **request count/RPS and sample freshness** beside latency stats.
- [ ] Distinguished **dashboard time range**, **rate window**, **step**, and **auto-refresh**.
- [ ] Used exact **seconds/ms** units without double-converting.
- [ ] Explained/flagged quantiles on **low traffic** as insufficient samples when needed.
- [ ] Null, No data, NaN/Inf, and zero traffic are never turned into **valid 0 ms**.
- [ ] Never mixed environments, regions, routes, statuses, or mismatched measurement boundaries when comparing lines.
- [ ] Never took the **mean of per-minute means** as the period-wide mean when traffic varies.
- [ ] For SLO thresholds, considered **% requests under threshold** directly from matching buckets when available.
- [ ] Treated Loki logs and Tempo traces as evidence qualified by sampling/coverage limits.
- [ ] Alert rules use accurate statistics/units/No Data policies, not borrowing faulty panel reducers.
- [ ] Verified **Explore/Inspect**, source queries, and Save/reload/provisioning.

### 28.2. Questions

**Question 1 — Arithmetic:** There are 94 requests at 100 ms, 5 requests at 1 second, and 1 request at 10 seconds. Compute mean, nearest-rank p95, and maximum. Why do the three differ?

**Question 2 — Mean across two instances:** A has 100 requests with mean 100 ms; B has 5 requests with mean 1,000 ms. Why is `(100+1000)/2` wrong, and what is the true mean?

**Question 3 — p95 across multiple pods:** Why can you not use `avg(p95_by_pod)` as service-wide p95? Which label must a classic histogram PromQL query keep in `sum by(...)`?

**Question 4 — Maximum:** What does `max_over_time(service_p95[1h])` actually measure? What data is needed to know the slowest individual request duration in a set?

**Question 5 — Windows:** Dashboard is `Last 1h`, query uses `rate(_bucket[5m])` and 1m step. What does each p95 point on the chart mean? Does a Stat using the Max reducer over one hour give the max request latency?

**Question 6 — Histograms:** Why should you not directly sum `_bucket{le}` values to compute total requests? What does `le="+Inf"` tell you?

**Question 7 — Low traffic:** A route has 20 requests/5m and p99 jumps from 100 ms to 10 seconds. Give two reasons not to use p99 alone to conclude severe system-wide degradation.

**Question 8 — SLO:** If the objective is "95% of requests ≤ 300ms" and the classic histogram has `le="0.3"`, which measurement directly checks the pass fraction?

**Question 9 — Correlation:** p95 spikes right after a deploy annotation. What must you verify in Prometheus, Loki, and Tempo before blaming the deploy?

### 28.3. Suggested Answers

1. Mean = **244 ms**, nearest-rank p95 = **1,000 ms**, max = **10,000 ms**. Mean averages all requests; p95 is a distribution threshold; max is the single extreme observation.
2. Must weight by request counts: `(100×100 + 5×1000)/105 ≈ 142.86 ms`; `550 ms` is the average of two groups, not the request-level mean.
3. Quantiles cannot be merged from final p95 numbers; **sum histogram bucket rates first**, preserving `le` and desired dimensions like `service, region`, then compute `histogram_quantile`.
4. It measures the **highest p95 value among the 1h p95 samples**, not max request. Exact observed max requires raw events or instrumentation recording extremes with clear coverage.
5. Each p95 point represents a **sliding 5-minute window** around evaluation time. Max reducer yields the **highest p95** of those points, not request max or 1-hour p95.
6. Classic buckets are **cumulative**, so summing double-counts. `+Inf` holds the total matching observations in the histogram, without revealing the largest individual duration.
7. Small sample size makes tail quantiles noisy; a single outlier can dominate. Also consider bucket interpolation, sampling, or differing request definitions. Pair with count, p95, RPS, and raw events.
8. Use **bucket count ≤0.3s divided by total count**, with identical labels/window and positive denominator; compute % of requests meeting the threshold instead of relying solely on interpolated p95.
9. Check **RPS/count/error rate/p95 split by version and region, histogram units/buckets, deployment timing**, timeout/retry logs in Loki, Tempo traces/spans, before/after impact, and alternative hypotheses such as DB saturation.

**Takeaway:** **Mean tells the story of average total duration, percentiles reveal thresholds for the bulk and slow tail, and maximum reveals the worst *observed* case.** In Grafana, these numbers are reliable only when **computed from the right distribution source, grain, time window, unit, and coverage**. Never call "max of p95" "max request"; never average p95s; always place count/freshness beside latency and cross-check Loki/Tempo before concluding whether the system is healthy or experiencing an incident.
