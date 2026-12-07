# Comparing Classic Histograms and Native Histograms Under the Same Load

## 1. Goal: One Request Stream, Two Ways to Describe Distributions

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we use Prometheus to collect time-series metrics, design labels and cardinality, write PromQL, build recording/alerting rules, and visualize in Grafana. When measuring **HTTP latency distributions**, a practical question arises: *should you use a classic histogram or a native histogram, and why can the exact same workload yield different p95s?*

Questions that require concrete data to answer:

- What are service-wide p50/p90/p95/p99 across all replicas, not just one?
- What percentage of requests complete within the **300 ms** SLO threshold?
- When the threshold shifts from 300 ms to 600 ms, must instrumentation change?
- How many series do `route`/`method`/`status` labels create, and how much TSDB cost do they incur?
- To migrate safely to native histograms, what PromQL and scrape settings must change?

A **classic histogram** represents a distribution via **multiple float time series** carrying an `le` label, plus `_sum` and `_count` series. A **native histogram** encodes count, sum, and buckets inside **one composite histogram sample** on **a single time series per label set**. Both measure distributions; only their **storage representation and query syntax differ**.

Never interpret "native" as an exact-precision percentile. Both still **estimate quantiles** from buckets; error depends on bucket boundaries and interpolation assumptions. Native histograms offer major advantages in **flexible resolution** and **series count**, yet are not automatically cheaper for every workload and configuration. <small>Chapter: **Distribution Queries**. This lesson focuses on comparing queries and verification under identical load; it does not replace dedicated pipeline Content QA.</small>

### Learning Outcomes

1. Distinguish classic, native exponential, and **native histograms with custom bucket boundaries (NHCB)**.
2. Read `_bucket{le}`, `_count`, `_sum`, and native histogram samples.
3. Write equivalent PromQL for **request rate, mean latency, p95, fraction under threshold, and Apdex**.
4. Hand-calculate p95 from a bucket table and explain why it differs from ground truth.
5. Apply **`rate` before `sum`**, preserving `le` for classic and **omitting `le`** for native.
6. Plan version-aware migrations/dual scrapes, measure TSDB cost, and inspect warnings.

## 2. Quick Comparison Table

| Property | Classic histogram | Native exponential histogram | NHCB |
| --- | --- | --- | --- |
| Buckets | Fixed, preconfigured bounds | Dynamic exponential buckets per **schema/resolution** | Custom bounds taken from classic or native custom source |
| PromQL representation | Float series `_bucket{le}`, `_sum`, `_count` | Single series carrying histogram samples | Single series carrying histogram samples |
| `le` label | Present on bucket series | Absent | Absent on composite output |
| Series / label set | Number of buckets + 2 series | Typically 1 | Typically 1 |
| Quantiles | Linear interpolation within bucket | Exponential interpolation on standard buckets (linear in zero bucket) | Linear interpolation like classic |
| Pooled p95 query | `histogram_quantile(0.95,sum by(le,...)(rate(..._bucket[5m])))` | `histogram_quantile(0.95,sum by(...)(rate(metric[5m])))` | Same as native |
| Fraction below threshold | Exact at bucket if **bound exists**; else estimated | `histogram_fraction` estimated from buckets | `histogram_fraction`, classic-style interpolation |
| Merging replicas | Sum matching buckets keeping `le` | Merge histograms; standard schemas downscale resolution to align | Depends on custom bounds; not always mergeable |
| Changing SLO threshold | May require changing bucket layout | Re-query at new threshold without changing fixed buckets | Still constrained by custom bounds |
| Tooling/compatibility | Broad, long-standing | Requires collector/server/backend/PromQL support | Requires NHCB support across stack |

One **native histogram sample holds more data than one float sample**, so "1 series instead of 10 series" **does not** guarantee a 10× reduction in RAM/WAL/network usage. Benchmark with real workloads and retention.

## 3. Diagram: Identical Observations Entering Both Histogram Formats

```mermaid
flowchart LR
    R["HTTP requests<br/>latencies: 0.10s, 0.25s, 0.75s"] --> L["Instrumentation / recorder"]
    L --> C["Classic histogram<br/>_bucket{le}, _sum, _count"]
    L --> N["Native histogram<br/>single composite sample"]
    C --> PC["Prometheus float series<br/>TSDB + PromQL"]
    N --> PN["Prometheus native samples<br/>TSDB + PromQL"]
    PC --> QC["rate(bucket) → sum by(le,job)<br/>→ histogram_quantile"]
    PN --> QN["rate(histogram) → sum by(job)<br/>→ histogram_quantile"]
    QC --> G["Grafana / SLO / Alertmanager"]
    QN --> G
```

An application can record **the same event** into two differently named histograms for side-by-side comparison. When a library exposes **both classic and native parts for the same metric name**, Prometheus has options to ingest both. Both approaches depend on client library and scrape settings; never assume dual emission happens automatically.

## 4. Designing a Fair Benchmark Workload

Instead of comparing two random runs, we fix **the exact same 1,000 HTTP request durations** over an observation window, split evenly across two replicas:

| Observed duration | Replica A | Replica B | Total | Share |
| --- | ---: | ---: | ---: | ---: |
| 0.10 s (100 ms) | 250 | 250 | 500 | 50% |
| 0.25 s (250 ms) | 200 | 200 | 400 | 40% |
| 0.75 s (750 ms) | 50 | 50 | 100 | 10% |
| **Total** | **500** | **500** | **1,000** | **100%** |

This is **synthetic teaching data**, not live production telemetry. Each request must call `Observe(duration_seconds)` on **both formats** with the **exact same duration** to avoid sampling discrepancies.

Assume events spread evenly enough over 5 minutes, both exporters scrape cleanly without Counter resets, and `rate(...[5m])` captures enough samples to preserve the table proportions.

### Reference Values (Ground Truth)

- **Mean:** `(500×0.10 + 400×0.25 + 100×0.75) / 1000 = 0.225 s` = **225 ms**.
- **p50:** 0.10 s via nearest-rank on these observations.
- **p90:** 0.25 s.
- **p95:** 0.75 s, since observations 901–1000 all have duration 750 ms.
- **Requests ≤ 300 ms:** `(500+400)/1000 = 0.90` = **90%**.
- **Requests ≤ 600 ms:** also **90%**, because zero requests lie in (250,750) ms.

In real systems, use **raw event logs/traces** or controlled event-duration aggregations as a reference baseline rather than treating either histogram format's p95 as "absolute truth."

## 5. Classic Histogram: Buckets Are Cumulative Counters

Suppose classic instrumentation defines three finite buckets `0.1`, `0.3`, `1.0` (in **seconds**) plus `+Inf` provided by the client library.

After each replica observes 500 requests, A's series look like:

```text
# TYPE demo_http_request_duration_classic_seconds histogram
demo_http_request_duration_classic_seconds_bucket{instance="a",le="0.1"} 250
demo_http_request_duration_classic_seconds_bucket{instance="a",le="0.3"} 450
demo_http_request_duration_classic_seconds_bucket{instance="a",le="1.0"} 500
demo_http_request_duration_classic_seconds_bucket{instance="a",le="+Inf"} 500
demo_http_request_duration_classic_seconds_sum{instance="a"} 112.5
demo_http_request_duration_classic_seconds_count{instance="a"} 500
```

Replica B has identical numbers because traffic is split evenly. This is an **illustrative exposition snippet**; live output may include `# HELP` and additional `job`/`service` scrape labels.

### Why Is Bucket `le="0.3"` Equal to 450 Instead of 200?

`le` means *less than or equal*. Classic buckets are **cumulative**:

- `le=0.1` holds 250 requests of 100 ms.
- `le=0.3` holds **250 requests of 100 ms + 200 requests of 250 ms = 450**.
- `le=1.0` holds all 500.
- `le=+Inf` holds all 500.

Never sum `250+450+500+500` to get total observations: that **double-counts** cumulative buckets.

### Series Count for a Fixed Label Set

Three finite bounds plus one `+Inf` produce **4 bucket series**, plus `_sum` and `_count` = **6 series per label set** (e.g., one replica). Two replicas here = **12 series** for this histogram alone, excluding any other metrics.

With `B` finite buckets, standard float series per label combination equal `B + 3` (adding `+Inf`, `_sum`, `_count`), assuming complete buckets and no special compatibility changes.

## 6. Native Histogram: Count, Sum, and Bucket Populations in One Sample

A native histogram uses one composite sample holding:

- `count`: observation count.
- `sum`: sum of observed values.
- `schema`: rule defining bucket boundaries.
- Bucket populations for positive/negative ranges and the **zero bucket** (for standard exponential schemas).
- Auxiliary metadata per format and client/server conventions.

The representation below is **teaching pseudo-JSON**, **not `/metrics` text syntax to copy into an exporter**:

```json
{
  "metric": "demo_http_request_duration_native_seconds",
  "labels": {"instance": "a", "job": "api"},
  "sample": {
    "kind": "native_histogram",
    "count": 500,
    "sum": 112.5,
    "schema": "standard_exponential",
    "buckets": "dynamic populations around 0.10, 0.25 and 0.75 seconds"
  }
}
```

Each replica has **one histogram series** per `job/instance/...` label set instead of 6 float series as in classic. However, the composite sample carries **many bucket populations**, requiring more bytes than a single float sample.

**Native histograms do not rely solely on classic OpenMetrics text by default.** Scraping and serialization depend on client capabilities and protocol negotiation; on Prometheus 3.x native histograms are typically scraped via protobuf-compatible exposition. Never fabricate `_bucket{le}` lines expecting to create a native sample.

### Standard Exponential Schema vs. NHCB

- **Native exponential:** bucket boundaries follow geometric powers determined by schema/bucket factor. Standard schemas allow resolution downscaling to merge cleanly.
- **NHCB (native histogram with custom bucket boundaries):** composite sample preserving custom boundaries, often created by converting classic histograms at ingestion. Queried with native functions, yet **quantile error fundamentally matches the original classic buckets**.

Never claim "converting classic to NHCB boosts resolution"—that **changes storage representation** without recovering precision classic buckets never captured.

## 7. Classic p95 on the Same Workload: Deriving 650 ms by Hand

After merging both replicas cleanly on `le`:

| Bucket boundary | Cumulative observations |
| --- | ---: |
| `le="0.1"` | 500 |
| `le="0.3"` | 900 |
| `le="1.0"` | 1,000 |
| `le="+Inf"` | 1,000 |

With `φ=0.95` and 1,000 total observations, target rank is **950**. The containing bucket is **(0.3,1.0]** since 900 observations lie ≤ `0.3` and 1,000 lie ≤ `1.0`.

Prometheus `histogram_quantile()` interpolates linearly inside classic buckets. Estimate:

\[
q_{0.95}^{classic}
=0.3+\frac{950-900}{1000-900}(1.0-0.3)
=0.65\ \mathrm{s}.
\]

**Classic p95 ≈ 650 ms**, whereas **ground-truth p95 = 750 ms**. Reason: the `(300,1000]` ms bucket is wide, and `histogram_quantile()` **cannot tell** all final 100 observations sat at 750 ms.

This is **interpolation error**, not Prometheus dropping requests. Narrower buckets around p95 shrink the error; overly wide buckets near an SLO skew estimated quantiles heavily.

### Improving Classic Accuracy

Place finite buckets around target decision regions—such as 0.5, 0.7, and 0.8 instead of jumping from 0.3 to 1.0. When p95 falls in a narrower bucket, the error band tightens. Still, every added bucket creates **another float series per label set**, raising ingestion, TSDB, remote-write, and query cost.

**Never silently change bucket layouts on some replicas** while aggregating by `le`: mismatched buckets can yield an incomplete pooled histogram without guaranteed clear warnings.

## 8. Native p95: Same Ground Truth, Interpolating Inside Narrower Buckets

With a native exponential histogram using a bucket factor near **1.1** (client-dependent), positive buckets near 0.75 s are far **narrower** than the classic `(0.3,1.0]` span. Thus:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds{job="api"}[5m])
  )
)
```

typically estimates **much closer to 750 ms** on the identical observations.

**Never quote a specific native p95 figure without knowing the actual schema, zero threshold, and populated buckets.** Those parameters govern exact boundaries and interpolation. This text asserts only the fixed 750 ms ground truth and the derived 650 ms classic calculation; native p95 must be **measured from real native samples** in a lab.

### Summary Table to Record

| Metric | Ground truth | Classic config above | Native exponential |
| --- | ---: | ---: | --- |
| Mean | 225 ms | ~225 ms with sufficient data | ~225 ms with sufficient data |
| p95 | 750 ms | **650 ms** via classic interpolation | **Measure live**; expected near 750 ms with adequate resolution |
| Requests ≤ 300 ms | 90% | **90%**, exact `0.3` bucket | Estimated via `histogram_fraction` |
| Requests ≤ 600 ms | 90% | No `0.6` bucket; interpolated only | Estimated via `histogram_fraction` |
| Series for 2 replicas | — | **12** | **2** |

Live `rate(...[5m])` outputs also reflect scrape timing, resets, and extrapolation. For fair field comparisons, align **time ranges, labels, populations, and sample completeness**.

## 9. Equivalent PromQL: Classic vs. Native p95

### Classic: Keep `le` When Aggregating

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket{job="api"}[5m])
  )
)
```

Steps:

1. `_bucket{le}[5m]` returns a **range vector of float Counters** per instance and boundary.
2. `rate(...)` handles resets **on each Counter series**.
3. `sum by(job,le)` sums replica rates **at identical boundaries**, keeping `le`.
4. `histogram_quantile(0.95,...)` estimates p95 from merged buckets.

### Native: No `le` Label

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds{job="api"}[5m])
  )
)
```

`rate(...)` over native counter histograms returns an **instant vector of rate-converted histogram samples**. `sum by(job)` merges them by job, and `histogram_quantile` outputs one **float value** per job.

### Mistakes to Avoid

```promql
# WRONG: sum dropped le, stripping classic bucket boundaries.
histogram_quantile(
  0.95,
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# WRONG: native histograms do not have classic _bucket{le} series.
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(demo_http_request_duration_native_seconds_bucket[5m])
  )
)
```

In practice, bad queries often return **empty vectors or `NaN`**, not parser errors. Inspect live series and annotations, not syntax alone.

## 10. Computing p50/p90/p99: Change `φ`, Not the Source Data

From the exact same histogram, request any quantile:

```promql
# Classic p50
histogram_quantile(0.50,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Classic p99
histogram_quantile(0.99,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Native p50
histogram_quantile(0.50,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)

# Native p99
histogram_quantile(0.99,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Never average **per-replica p95s**:

```promql
# INCORRECT for fleet-wide p95:
avg by (job) (
  histogram_quantile(
    0.95,
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)
```

`histogram_quantile(0.95, rate(classic_bucket[5m]))` gives **per-replica p95** when each replica has full `le` buckets. Yet **quantiles are non-linear**: taking `avg` across individual p95s does not produce pooled p95 (especially under uneven replica traffic). For fleet p95, merge **bucket counts/histograms by job and `le`** before taking the quantile.

### Never Merge Raw Counters Before `rate`

Right pattern for both:

```text
classic: rate(each bucket Counter) -> sum by(job,le) -> quantile
native:  rate(each counter histogram) -> sum by(job)    -> quantile
```

Summing raw cumulative Counters across replicas before `rate` risks artificial spikes or missed resets during rollouts.

## 11. Mean Latency: Classic and Native Agree Closely

Mean requires **total duration / total observations**, needing no quantile interpolation.

### Classic

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_sum[5m])
)
/
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

### Native

```promql
histogram_avg(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Or split count/sum:

```promql
histogram_sum(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
/
histogram_count(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

On our 1,000-event synthetic dataset, ground-truth mean is **0.225 s**. When both formats record identical observations and scrape cleanly, their means match much more closely than their p95s because mean uses **sum and count**, unaffected by bucket widths.

**Avoid**:

```promql
# INCORRECT for fleet-wide mean when replica traffic differs.
avg by (job) (
  rate(demo_http_request_duration_classic_seconds_sum[5m])
  /
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

That takes an unweighted mean across replica means. For fleet mean, take **total sum / total count**.

### When Count = 0

With zero observations, the denominator can be 0 or missing series. Mean becomes `NaN`/empty; never coerce it to "latency = 0 ms" as though responses were measured.

## 12. Request Rate: Observation Counters in Both Formats

### Classic

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

### Native

```promql
sum by (job) (
  histogram_count(
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Or aggregate the histogram first before extracting count:

```promql
histogram_count(
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Both native expressions agree when histogram samples merge cleanly without warnings/dropped series and group labels match.

**Note:** `histogram_count(v)` takes **native histogram samples** and outputs float counts. Passing a classic float `_count` series returns nothing useful; classic already exposes `_count`.

## 13. SLO ≤ 300 ms: Classic Exact Bucket vs. Native Interpolation

An SLO might require "at least **95% of requests ≤ 0.3 s**." In our dataset, the true rate is only **90%**, so the SLO **fails**.

### Classic: Bucket Matches the Exact Threshold

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_bucket{
    le="0.3"
  }[5m])
)
/
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_count[5m])
)
```

Because `le="0.3"` is instrumented, this ratio divides observations **≤ 300 ms** by total observations **without bucket interpolation**. Under clean labels and scrapes, it stays close to **0.9**.

### Native: Fraction from Composite Histogram

```promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

`histogram_fraction(0,0.3,...)` estimates the share of observations in **0–0.3s**. Suitable for non-negative response durations; if observations can be negative, set the lower bound to `-Inf`. Because 0.3 **usually misses native exponential bucket edges**, the result may **differ slightly from exact 90%**, even at high resolution.

### Lesson from Boundary-Aligned Thresholds

For **hard, fixed contractual or technical SLO thresholds**, a classic bucket placed **right on the threshold** can measure compliance more accurately than an interpolated native exponential histogram. Never pick a format solely because "native is better for p95."

## 14. SLO ≤ 600 ms: Native Shines When Thresholds Change Arbitrarily

In our dataset, zero requests fell between 250 ms and 750 ms; true fraction ≤ 600 ms is **90%**.

Classic lacks a `le="0.6"` bucket. Querying:

```promql
sum by (job) (
  rate(demo_http_request_duration_classic_seconds_bucket{
    le="0.6"
  }[5m])
)
```

returns **empty**, because the exporter never emitted bucket 0.6. **Never use `le="1.0"` and call it ≤ 600 ms**: bucket 1.0 pulls in all 750 ms requests and reports **100%**, off by 10 percentage points.

You can pass classic buckets to `histogram_fraction` to **interpolate**:

```promql
histogram_fraction(
  0,
  0.6,
  sum by (job, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)
```

With cumulative fractions 90% at 0.3 and 100% at 1.0, linear interpolation estimates:

\[
0.90 + \frac{0.60-0.30}{1.00-0.30}\times 0.10
\approx 0.9429.
\]

That is **94.29%**, differing from true **90%**—showing wide-bucket error on non-aligned thresholds.

Native:

```promql
histogram_fraction(
  0,
  0.6,
  sum by (job) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

Native exponential schemas provide denser dynamic boundaries, typically estimating arbitrary thresholds more closely; **exact accuracy depends on resolution and bucket populations**. When SLO thresholds change quarterly or require ad-hoc slicing, native histograms avoid re-instrumenting classic buckets.

### Comparing Apdex with "Satisfied" and "Tolerated" Thresholds

Apdex splits requests into **satisfied** (duration ≤ target `T`), **tolerated** (`T < duration ≤ 4T`), and **frustrated** (duration > `4T`):

\[
\mathrm{Apdex}=\frac{N_{\mathrm{satisfied}}+0.5N_{\mathrm{tolerated}}}{N_{\mathrm{total}}}.
\]

With `T=0.3s`, the tolerated bound is `1.2s`. In Section 4's 1,000-request workload, 900 are satisfied and 100 are tolerated, so **true Apdex = (900 + 0.5 × 100) / 1000 = 0.95**.

Native histograms estimate Apdex using two fractions:

```promql
histogram_fraction(
  0, 0.3,
  sum by (job) (rate(demo_http_request_duration_native_seconds[5m]))
)
+
0.5 * histogram_fraction(
  0.3, 1.2,
  sum by (job) (rate(demo_http_request_duration_native_seconds[5m]))
)
```

For classic histograms to **measure directly from buckets** at the tolerated `1.2s` mark, you must add `le="1.2"` in instrumentation (our current workload only had `le=0.1,0.3,1.0,+Inf`). Then:

```promql
(
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket{le="0.3"}[5m])
  )
  +
  sum by (job) (
    rate(demo_http_request_duration_classic_seconds_bucket{le="1.2"}[5m])
  )
)
/
(
  2 * sum by (job) (
    rate(demo_http_request_duration_classic_seconds_count[5m])
  )
)
```

Because classic buckets are **cumulative**, this simplifies cleanly to `(satisfied + 0.5×tolerated)/total`. It covers only observations recorded by the histogram and cannot automatically exclude failed requests unless filtered per SLO contract. This illustrates the tradeoff once more: classic excels at **predefined fixed bounds**, while native lets you adjust `T` freely in PromQL at the cost of interpolation error.

## 15. Are `histogram_quantile` and `histogram_fraction` Exact?

No. Both functions read **bucket populations**, without retaining individual raw event durations in TSDB.

### Classic Interpolation

- Boundaries are hardcoded by developers.
- When a quantile falls **between two boundaries**, Prometheus assumes uniform spread inside the bucket and **linearly interpolates**.
- Maximum value uncertainty scales with the containing bucket's width.
- An SLO fraction aligned on an exact `le` boundary counts observations ≤ threshold **without interpolation**.

### Native Exponential Interpolation

- Boundaries derive from an **exponential schema** whose resolution can adjust.
- For standard positive/negative buckets, Prometheus applies **exponential interpolation**.
- For the **zero bucket** and **NHCB**, Prometheus uses linear interpolation along custom bounds.
- Well-resolved native histograms shrink **relative** error, yet remain estimates.

### Timing and `rate` Mechanics Still Apply

`histogram_quantile(0.95,rate(...[5m]))` does not evaluate every event since startup; it uses **bucket population growth over 5 minutes**, including reset detection and extrapolation. Under identical load, two histograms can still diverge temporarily due to missed scrapes, delayed samples, or differing reset detection.

**Never conclude "native histograms are broken" just because native p95 differs from classic p95.** Check first whether observation inputs match, what the bucket layouts are, whether windows and replicas align, and what raw-event ground truth shows.

## 16. Exponential Bucket Schemas: Resolution and Cost

Standard native buckets use exponential spacing, often configured via a **bucket factor** describing the ratio between adjacent bounds:

```text
factor ~ 1.50  -> coarse buckets, fewer buckets
factor ~ 1.20  -> tighter buckets
factor ~ 1.10  -> tighter still
factor ~ 1.05  -> very dense across wide value ranges
```

Per Prometheus specs, libraries such as Go's `client_golang` expose `NativeHistogramBucketFactor`. Prometheus picks a standard schema whose factor does not exceed the requested factor within supported limits. **Factors ≤ 1 are invalid; the factor must exceed 1** to define geometric growth.

| Goal | Factor/resolution choice | Risk |
| --- | --- | --- |
| Broad tail-latency tracking | Moderate factor | Larger quantile error |
| Tight p99 SLOs | Smaller factor, narrower buckets | More populated buckets |
| Wide-spanning durations | Dynamic buckets shine | Populated bucket counts grow with range |
| Tight exporter memory | Cap bucket count/schema | Resolution downscaling or histogram resets |

**Do not default to `factor=1.01` in production** without measuring cost. Every populated bucket consumes bytes in the composite sample; across wide duration ranges and many label sets, native histograms can still become heavy.

### Schema Mergeability

Standard exponential schemas can downscale to a shared coarser schema (merging adjacent buckets), enabling aggregation across replicas with different resolutions—though **sacrificing some detail**. Across differing NHCB custom boundaries, merging frequently fails and PromQL drops elements with warnings.

### Zero Bucket, Negative Values, and `NaN`

Native histograms feature a zero bucket around 0 and can record negative observations. Valid HTTP latencies are non-negative; if negative values or `NaN` appear, audit instrumentation and data hygiene. `NaN` observations can cause quantiles/fractions to emit annotations or lose valid results under function rules.

## 17. Cardinality: Classic Multiplies by Labels, Native Saves Series

Suppose a service has:

- 12 replicas,
- 8 route templates,
- 3 methods,
- 4 status groups,
- classic histogram with 10 finite buckets (plus `+Inf`),
- instrumentation emitting every combination.

Maximum theoretical **base label sets**:

\[
L=12\times8\times3\times4=1152.
\]

Classic needs `10 + 3 = 13` float series/label set:

\[
S_{classic}=1152\times13=14\,976.
\]

Native histograms normally need one series/label set:

\[
S_{native}=1152.
\]

| Type | Modeled series count |
| --- | ---: |
| Classic with 10 finite buckets | **14,976** |
| Native exponential | **1,152** |
| Native + keeping classic concurrently | **16,128** |

**This is a theoretical upper bound**, not a live measurement: some label combinations never occur or initialize differently. Likewise, **native samples are larger than float samples**; 13× fewer series does not guarantee 13× smaller WAL or remote-write volume.

### High-Cardinality Labels Remain Dangerous

Adding `user_id`, `order_id`, `trace_id`, or dynamic URLs to labels makes base label sets explode. Native histograms remove the per-bucket series multiplier, yet **cannot cure unbounded label cardinality**.

Best practice: use route templates like `/orders/{id}`, bound status/error codes, and keep per-request IDs in logs/traces.

## 18. Measuring Cost Properly: Series, Samples, Bytes, Query Cost

When evaluating a migration, record metrics across **matching runtimes and loads**:

| Category | What to compare | Why |
| --- | --- | --- |
| Series | Active series created by classic vs. native | Cardinality and TSDB index size |
| Exposition | Payload size, HTTP compression, scrape duration | Exporter and Prometheus CPU/bandwidth |
| Ingestion | Sample rates, ingest errors/bucket limits | Actual collection capacity |
| RAM/WAL/TSDB | Memory, bytes/series, chunks, retention | Long-term operating cost |
| Remote write | Bytes sent, queue backlog, receiver compatibility | Cross-cluster transport cost |
| Query | CPU/latency, samples processed | PromQL and Grafana efficiency |
| Analytics | p95, fractions, mean, missing data | Alignment with SLO goals |

PromQL:

```promql
# Overview of active series in local TSDB
prometheus_tsdb_head_series

# Scrape health by job
up{job="api"}
scrape_duration_seconds{job="api"}
scrape_samples_scraped{job="api"}

# Active classic bucket series for job
count(demo_http_request_duration_classic_seconds_bucket{job="api"})

# Native histogram series count (counts both float/hist if mixed)
count(demo_http_request_duration_native_seconds{job="api"})
```

**Measurement limitation:** `count(native_metric)` tells how many series exist, not how many buckets or bytes each native sample occupies. `prometheus_tsdb_head_series` spans the entire TSDB rather than one job, so align comparison windows and workloads.

For query sample costs and query warnings, inspect the Prometheus UI/API and version-specific stats rather than drawing total-cost conclusions from one metric alone.

## 19. Compatibility and Native Histogram Scrape Settings by Version

Per current Prometheus documentation, native histograms launched experimentally in **Prometheus 2.40** and became **stable in 3.8**. Yet in **Prometheus 3.x**, scraping native histograms explicitly requires **`scrape_native_histograms: true`**; never assume upgrading Prometheus automatically enables native ingestion.

Example for Prometheus 3.8/3.9+ supporting these fields:

```yaml
scrape_configs:
  - job_name: demo-histograms
    scrape_interval: 15s
    scrape_native_histograms: true
    static_configs:
      - targets: ["demo-api:9101"]
```

If instrumentation also emits **classic parts** of a histogram and you want **both** during comparison:

```yaml
scrape_configs:
  - job_name: demo-histograms-parallel
    scrape_interval: 15s
    scrape_native_histograms: true
    always_scrape_classic_histograms: true
    static_configs:
      - targets: ["demo-api:9101"]
```

**Prerequisites:** the client library must expose **both native and classic parts**, the endpoint must negotiate a supported protocol, and the Prometheus version must accept these options. `always_scrape_classic_histograms` will not synthesize classic metrics if an exporter emits native only.

### Flags Never to Guess from Memory

- Starting in Prometheus **3.8**, native histograms are stable, yet `scrape_native_histograms` must still be enabled under 3.x rules.
- Starting in **3.9**, `--enable-feature=native-histograms` no longer enables scraping; configure `scrape_native_histograms` instead.
- Also check `remote_write.send_native_histograms` if forwarding native data downstream. Never assume older receivers handle composite samples.
- Defaults may shift in future versions; verify docs and configs against your exact running version.

When using Prometheus 2.x, forks, or remote backends, verify **exact version support and upgrade paths**; newer YAML options may fail config parsing on older servers.

### Validate Config Before Touching Production

```bash
promtool check config /etc/prometheus/prometheus.yml
```

After following proper deployment/reload procedures, verify Targets, sample types, and queries. Enabling native scraping on the server **does not** make exporters emit native histograms; matching instrumentation/client library setup is still required.

## 20. NHCB: Changing Storage Representation Before Changing Instrumentation

Modern Prometheus supports converting classic histograms into **Native Histograms with Custom Bucket boundaries (NHCB)** at ingestion time when configured:

```yaml
scrape_configs:
  - job_name: demo-classic-to-nhcb
    scrape_native_histograms: true
    convert_classic_histograms_to_nhcb: true
    static_configs:
      - targets: ["classic-exporter:9102"]
```

How it works:

1. The exporter still publishes **classic buckets** with old `le` bounds.
2. Prometheus converts them into **one NHCB sample** during ingestion.
3. NHCB queries use **native PromQL**, e.g., `histogram_quantile(0.95, rate(metric_base[5m]))`.
4. **Bucket layout and error do not improve automatically**; NHCB keeps the original custom boundaries.

### When Does It Make Sense?

- You cannot upgrade application client libraries yet, yet want fewer TSDB series.
- You want to practice rewriting PromQL in native style while preserving existing custom boundaries.
- You plan to move to native exponential instrumentation later after evaluating resolution.

### Migration Notes

If legacy classic dashboards must stay alive during transition, evaluate `always_scrape_classic_histograms: true` and dual-ingestion costs. When a series converts from classic to NHCB/native, **query ranges crossing the cutover timestamp** may drop samples or emit warnings because the two data types cannot merge seamlessly.

Enable NHCB only after checking **version support** and how `scrape_native_histograms`, `convert_classic_histograms_to_nhcb`, and `always_scrape_classic_histograms` interact. Never push all three flags to an older server without running `promtool` first.

## 21. Repeatable "Same-Load" Comparison Experiment Plan

**Experiment goal:** feed **the exact same observations** into both histograms without changing the request path between runs.

### Setup

1. A demo app with an HTTP endpoint or duration generator.
2. A client library supporting **both classic and native histograms**.
3. A Prometheus server supporting native samples with native scraping enabled.
4. Grafana (optional) to render four panels: request rate, mean, p95, and SLO fraction.
5. A fixed duration dataset, e.g., **Section 4's 1,000 events**, replayed deterministically.

### Instrument Two Independent Metric Names

Language-agnostic pseudocode:

```text
classicHistogram = histogram(
    name="demo_http_request_duration_classic_seconds",
    buckets=[0.1, 0.3, 1.0]
)
nativeHistogram = native_histogram(
    name="demo_http_request_duration_native_seconds",
    resolution="factor approximately 1.1"
)

for each completed request:
    durationSeconds = measuredDurationInSeconds()
    classicHistogram.observe(durationSeconds)
    nativeHistogram.observe(durationSeconds)
```

This is **conceptual pseudocode**, not an API you can copy verbatim across every library. In Go `client_golang`, options like `HistogramOpts.Buckets` and `NativeHistogramBucketFactor` vary by version; in Java/Micrometer/Spring Boot, native enablement differs and must match your dependency version.

**Never feed a request into both meters at separate times** when comparing workloads: both histograms must receive **the exact same duration**, base labels, and observation count.

### Step-by-Step Procedure

1. Start the exporter/app in the lab and verify both real metric names are scraped.
2. Replay the workload using Section 4's duration mix across two labeled replicas.
3. Wait through several scrape cycles; `rate(...[5m])` needs enough samples and an adequate observation window.
4. Record `up`, `scrape_samples_scraped`, and counts/rates to rule out missing data.
5. Run the matching queries from Sections 9–14 at the **exact same evaluation timestamp**.
6. Log a result table with p95, mean, fraction, series count, payload size, and query duration.
7. Repeat with **smaller/larger native factors** and **more/fewer classic buckets**.
8. Test a rolling restart (lab environment only) to inspect resets and `rate` window behavior.

Never trigger restarts or edit production configurations for lab tests; isolate experiments from production alerting sources.

## 22. Reference Query Comparison Table for Prometheus UI

Substitute `job="api"` and metric names for your lab environment.

| Goal | Classic | Native |
| --- | --- | --- |
| Requests/s | `sum by(job)(rate(demo_http_request_duration_classic_seconds_count[5m]))` | `sum by(job)(histogram_count(rate(demo_http_request_duration_native_seconds[5m])))` |
| Mean | `sum by(job)(rate(..._sum[5m])) / sum by(job)(rate(..._count[5m]))` | `histogram_avg(sum by(job)(rate(native[5m])))` |
| p95 | `histogram_quantile(0.95,sum by(job,le)(rate(..._bucket[5m])))` | `histogram_quantile(0.95,sum by(job)(rate(native[5m])))` |
| Fraction ≤ 300ms | `sum by(job)(rate(..._bucket{le="0.3"}[5m])) / sum by(job)(rate(..._count[5m]))` | `histogram_fraction(0,0.3,sum by(job)(rate(native[5m])))` |
| Fraction ≤ 600ms | No exact bucket; interpolate via `histogram_fraction` | `histogram_fraction(0,0.6,sum by(job)(rate(native[5m])))` |

**Note:** `..._sum`, `..._count`, `..._bucket`, and `native` in this table are **explanatory shorthand**, not literal metric names to copy into Prometheus. Copy the **complete** PromQL examples from earlier sections when running queries.

### Result Log Template per Trial

| Verification check | Classic | Native | Ground truth / notes |
| --- | --- | --- | --- |
| Total observations | ... | ... | 1,000 |
| Total duration | ... | ... | 225 seconds |
| Request rate / second | ... | ... | Depends on how events are paced over time |
| Mean latency (s) | ... | ... | 0.225 |
| p95 latency (s) | ... | ... | 0.750 |
| Fraction ≤ 0.3s | ... | ... | 0.90 |
| Fraction ≤ 0.6s | ... | ... | 0.90 |
| Series count | ... | ... | Illustrative 12 vs. 2 |
| Query warnings/infos | ... | ... | Must inspect alongside values |

## 23. Alerting and Recording Rules When Both Classic and Native Exist

### Recording Rule: Classic vs. Native p95

```yaml
groups:
  - name: demo-histogram-comparison
    interval: 30s
    rules:
      - record: job:demo_classic_latency_p95_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, le) (
              rate(demo_http_request_duration_classic_seconds_bucket[5m])
            )
          )

      - record: job:demo_native_latency_p95_seconds:5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job) (
              rate(demo_http_request_duration_native_seconds[5m])
            )
          )
```

Both recording rules output **float series of estimated p95**. These are **gauge-like derived metrics**, not histogram samples or Counters. Never append `_total` to p95 or run `rate(p95[5m])` to "re-rate p95."

### SLO Fraction Alert Using a Native Histogram

```yaml
groups:
  - name: demo-histogram-slo
    interval: 30s
    rules:
      - alert: ApiNativeLatencySloBelowTarget
        expr: |
          histogram_fraction(
            0, 0.3,
            sum by (job) (
              rate(demo_http_request_duration_native_seconds[5m])
            )
          ) < 0.95
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Fraction of requests <=300 ms is below 95% target: {{ $labels.job }}"
```

**Limitation:** the alert is meaningful only with adequate traffic and trustworthy fraction estimates. When native series are absent or `rate` lacks samples, the expression becomes **empty** and stops firing. Always keep independent alerts for `up==0`, missing targets, and missing required histograms.

### Migration Caution

Never tear down classic dashboards/alerts the moment native p95 starts reporting; compare **aligned timestamps, matching labels, and sufficient durations** across varying loads. Define acceptable SLO divergence ahead of time. Native p95 can be closer to ground truth than wide-bucket classic p95, so **never demand both p95 curves overlap identically** before approving migration.

## 24. Issues When Classic and Native Coexist

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Only classic `_bucket` appears; native base metric absent | Exporter not emitting native, scrape option off, or unsupported negotiation | Client config, `scrape_native_histograms`, Targets, endpoint format |
| Native appears yet classic `_bucket` vanishes | Native preferred when both parts exist | `always_scrape_classic_histograms` and exporter dual-expose support |
| Classic p95 query returns empty | Missing `le`, missing `+Inf`, missing data | Inspect `_bucket` and `sum by(le,...)` grouping |
| Native `histogram_avg` returns empty | Input lacks native histogram samples | Check sample type; never feed float `_sum` to `histogram_avg` |
| Native p95 differs from classic | Differing bucket layout/resolution and interpolation | Compare against raw events, p95 ground truth, and schemas |
| Native p95 shifts after resolution downscale | Schema downgraded, buckets merged | Check client/TSDB limits and warnings |
| Post-migration query has gaps | Classic/native samples span different ranges/types | Check migration boundary; never mix incompatible expressions |
| `sum(rate(native[5m]))` drops series | Incompatible histogram schema/custom buckets or mixed float/hist sample | Inspect API `warnings`/`infos` |
| Remote backend drops native | Remote write not sending or receiver lacks support | `send_native_histograms`, queue, receiver version |
| TSDB series drop yet bytes don't shrink as expected | Native samples carry many populated buckets | Measure bytes and query cost rather than relying on series count alone |
| Metric label cardinality keeps surging | Dynamic labels on route, tenant, user ID | Audit instrumentation and label combinations |

### Reading PromQL `warnings`/`infos`

Prometheus query API can return `status="success"` alongside `warnings` or `infos` whenever histogram samples are dropped due to incompatibility or repaired for monotonicity. Dashboards often suppress those messages. During migration, inspect the Query API directly, Prometheus UI, and server logs.

### Classic and Native Cannot Be Summed Like Separate Traffic Streams

During dual ingestion, never write an expression adding **classic `_count`** rate and **native `histogram_count`** rate and call it total traffic. If both track the **same requests**, you have **double-counted**.

Designate one format as the **primary source** per dashboard/rule; keep the other strictly for comparison, migration, and validation.

## 25. A Controlled Migration Roadmap

### Phase A — Inventory

List every classic histogram, label set, finite buckets, SLO thresholds, client versions, Prometheus/remote-storage versions, and queries relying on `_bucket`/`le`. Record current series counts and scrape overhead.

### Phase B — Compatibility

Confirm exporters can emit native, servers ingest native, remote-write receivers accept native, and Grafana/PromQL support required functions. Enable `scrape_native_histograms` in staging first—never fleet-wide at once.

### Phase C — Side-by-Side

Run two metric names over **identical observations** or dual exposition on one metric with `always_scrape_classic_histograms`. Ensure analyses never double-count and production recording rules consume only one source.

### Phase D — Evaluate Results

Over matching traffic windows, compare mean, p95/p99, SLO compliance fractions, missing data, schemas, bucket counts, memory, TSDB series, remote-write bytes, and query latency. Document expected discrepancies explained by bucket interpolation.

### Phase E — Cut Over Dashboards and Rules

Create new recording rules with native queries, matching labels and units. Migrate a subset of dashboards/alerts first with rollback ready. Watch warnings/infos; keep classic running until no consumer relies on `le`.

### Phase F — Decommission and Clean Up

Once native stabilizes with full coverage, turn off classic scraping if unused and track post-cutover costs. Establish a strategy for pre- vs. post-migration history, as classic and native queries will not behave continuously across the cutover boundary.

### Illustrative Rollback Criteria

- Native ingestion or remote write errors occur, or missing-series ratio exceeds threshold.
- Sample counts and duration sums diverge from classic over the exact same population.
- Error-ratio or latency alerts flap due to missing telemetry rather than workload shifts.
- Query runtime/bytes breach operational limits or clients overload.

Rollback thresholds must be **agreed measurements for your real cluster**, not example numbers treated as universal defaults.

## 26. Exercises on the Shared Dataset — With Answers

### Exercise 1 — Counting Classic Series

**Prompt:** 3 finite buckets plus `+Inf`, one histogram per replica, 2 replicas. How many float series?

**Answer:** `3 + 1 + 2 = 6` series/replica; total `6 × 2 = 12`. Native typically uses one series/replica totaling 2, though a native sample is not a single scalar float.

### Exercise 2 — Computing Classic Cumulative Bucket

**Prompt:** Replica A has 250 events at 0.10s, 200 at 0.25s, and 50 at 0.75s. What is `le="0.3"`?

**Answer:** **450**, because cumulative buckets include both the 250 events ≤0.1 and the 200 events ≤0.3.

### Exercise 3 — Computing Mean

**Prompt:** For 1,000 observations following Section 4's duration distribution, what is the true mean?

**Answer:** `(500×0.10 + 400×0.25 + 100×0.75)/1000 = 0.225s` = **225ms**.

### Exercise 4 — Computing Classic p95

**Prompt:** Cumulative counts at 0.3 are 900 and at 1.0 are 1000, total 1000. What is the interpolated classic histogram p95?

**Answer:** `0.3 + (950-900)/(1000-900) × (1.0-0.3) = 0.65s`. Ground-truth p95 is 0.75s; the gap stems from the wide bucket.

### Exercise 5 — Why Isn't There One Fixed Default Number for Native p95?

**Answer:** It depends on exponential schema, bucket factor, zero threshold, bucket populations, and intra-bucket interpolation. You cannot quote an exact number solely from saying "native"; inspect the actual sample and schema.

### Exercise 6 — Can Classic Measure the Fraction ≤300ms Accurately?

**Answer:** Yes, if `le="0.3"` and `_count` exist. On the dataset, `900/1000=0.90`. That accuracy comes from the aligned bucket boundary and does not mean classic p95 is equally exact.

### Exercise 7 — SLO Changes to 600ms

**Prompt:** Classic buckets are only `0.1,0.3,1.0,+Inf`. Can you query `le="0.6"` for the exact fraction?

**Answer:** No; that series does not exist. `histogram_fraction(0,0.6,...)` interpolates classic buckets with error. Native exponential histograms support arbitrary thresholds at flexible resolution yet remain estimates.

### Exercise 8 — Cluster-Wide p95

**Prompt:** To compute p95 across a cluster of two replicas, should you average both replicas' p95s?

**Answer:** No. Always **merge distributions first, compute quantiles second**:

```promql
# Classic
histogram_quantile(0.95,
  sum by (cluster, le) (
    rate(demo_http_request_duration_classic_seconds_bucket[5m])
  )
)

# Native
histogram_quantile(0.95,
  sum by (cluster) (
    rate(demo_http_request_duration_native_seconds[5m])
  )
)
```

### Exercise 9 — `rate` Before `sum`

**Prompt:** Replica A's Counter resets on deploy while B does not. Why must `rate` run first?

**Answer:** Only running `rate` on **each individual Counter series** detects resets independently. Summing raw Counters first can turn resets into false spikes or mask them behind another replica's growth.

### Exercise 10 — Does NHCB Increase Accuracy Automatically?

**Answer:** No. NHCB preserves the original classic custom boundaries while storing and querying in native format; interpolation error remains bounded by the old buckets. Flexible resolution requires native exponential instrumentation or updated bucket layouts.

### Exercise 11 — Native Has 1 Series, So Cost Drops 6×?

**Answer:** You cannot conclude that. Composite native samples store count, sum, and multiple populated buckets, costing more per sample than one float. Measure bytes, memory, chunks, query runtime, and remote write on identical workloads.

### Exercise 12 — Why Are Native Metrics Missing Despite Upgrading Prometheus?

**Answer:** The exporter may not emit native histograms yet; `scrape_native_histograms` may not be enabled; protocol negotiation or receivers may lack support; or native parts are not exposed. Check versions, client libraries, target scrapes, and ingestion config.

### Exercise 13 — Does Dual Ingestion Cause Double Counting?

**Answer:** **Storing in parallel** does not double-count inside each series, yet summing `rate(classic_count)` and `histogram_count(rate(native))` over the **same observations** in one query will double-count. Pick one source for traffic counts and use the other strictly for comparison.

### Exercise 14 — Ground Truth for the 600ms Threshold

**Prompt:** With the same 1,000 observations at 0.1, 0.25, and 0.75s, what is the fraction ≤0.6s?

**Answer:** **0.90**, because 500+400 events sit below the threshold and 100 at 0.75s miss it. Classic linear interpolation over `(0.3,1.0]` estimates ~94.3%, demonstrating the error.

## 27. Pre-Selection and Migration Histogram Checklist

1. Do both histogram formats receive **the exact same observations** in seconds?
2. Are `job`, `instance`, `cluster`, `route`, `method`, and `status` labels kept consistent?
3. Do you have raw event durations/traces as a ground-truth reference for mean, p95, and SLO fraction?
4. Do you understand classic cumulative buckets and `+Inf`, avoiding double counting?
5. Does classic `histogram_quantile` use **`sum by(le,...)`** with `rate` before aggregation?
6. Does native `histogram_quantile` run `rate(native[...])` before `sum by(...)`, without fake `le`?
7. Do error ratios and throughput use classic `_count` or native `histogram_count(rate(native))` properly?
8. Does mean use `sum(rate(_sum))/sum(rate(_count))` or `histogram_avg(sum(rate(native)))`?
9. Have you avoided averaging per-replica p95s or unweighted per-replica means?
10. Does classic SLO compliance have an **exact boundary bucket** or explicitly track interpolation error?
11. Are native resolution, bucket factor, and zero threshold suited to your duration range?
12. Is it understood that NHCB does not automatically raise classic bucket resolution?
13. Did you measure **both series counts and bytes/sample**, rather than guessing cost from series count?
14. Are high-cardinality labels controlled prior to moving to native histograms?
15. Do client libraries, Prometheus, remote-write receivers, datasources, and Grafana all support native?
16. On Prometheus 3.x, did you verify `scrape_native_histograms` enablement for your version?
17. Do you need `always_scrape_classic_histograms` to keep old dashboards live during comparison?
18. Did you evaluate `convert_classic_histograms_to_nhcb` if exporters cannot be upgraded yet?
19. When queries go empty or anomalous, do you read `warnings`/`infos` and inspect mixed samples/schemas?
20. Because Counter histograms reset independently, is `rate` run per replica before `sum`?
21. Are queries compared over **identical timestamps/windows** with enough samples post-startup/rollout?
22. Do recording rules and alerts use proper metric names, labels, and units?
23. Are alerts for missing histograms, scrape errors, and replica counts separate from latency SLOs?
24. Do you have a rollback plan, dual-run window, and classic deprecation deadline?
25. Have you confirmed classic and native are never double-counted when tracking the same traffic?

**Summary:** Classic histograms excel when you need **exact SLO bucket compliance at predetermined thresholds** and broad compatibility; native histograms deliver **one composite series**, flexible exponential buckets, higher resolution across wide value ranges, and cleaner PromQL across replicas. On the **same 1,000 requests** in this lesson, wide classic buckets estimate **p95 = 650 ms** against **750 ms** ground truth; native can track closer depending on the actual schema. Differences are not random—they reflect **tradeoffs in representation, bucket layout, and interpolation**. Choose based on **SLOs, required precision, observability cost, full-pipeline compatibility, and a verified migration plan**.

### Official References

- [Prometheus – Histograms and summaries: classic, native, and NHCB](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms specification and scrape/migration](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Metric types: histogram float series and composite samples](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Query functions: histogram_quantile, histogram_fraction, histogram_avg/count/sum](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: histogram samples and mixed types](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Configuration: scrape_native_histograms, NHCB, classic dual scrape](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Storage and TSDB](https://prometheus.io/docs/prometheus/latest/storage/)
