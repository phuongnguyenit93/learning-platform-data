# Testing Histograms, Error Margins, and Multi-Instance Results

## 1. The Problem: A Plausible-Looking p95 Can Be Significantly Wrong

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus from scraping, service discovery, relabeling, and label design through PromQL, recording/alerting rules, TSDB, Grafana, performance tuning, and cardinality. When running multiple replicas of a service, one metric that is especially prone to misinterpretation is **p95/p99 latency**.

A dashboard may display `p95=950ms` while raw request data shows the true p95 is `800ms`. Meanwhile, two instances might show p95 around `100ms` and `963ms`; averaging those two numbers **does not** produce the p95 across all requests. This is not necessarily a Prometheus bug: **histograms record counts in bucket intervals; interpolation and aggregation determine accuracy**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain classic Histogram `_bucket`, `_sum`, `_count`, `le` labels, and their **cumulative** nature.
2. Write correct PromQL: **`rate` on Counters per instance first, `sum by (...,le)`, then `histogram_quantile`**.
3. Prove that `avg(instance_p95)` and even a weighted average of p95s **are not** the global p95.
4. Compute estimated quantiles manually using **linear interpolation** and evaluate absolute/relative error against ground truth.
5. Design bucket boundaries around SLOs, distinguishing error in **measurement units** from error in **quantile rank**.
6. Verify threshold fractions / Apdex directly from buckets instead of relying solely on percentiles.
7. Test Histograms across 2 unevenly loaded replicas, vary coarse vs. fine buckets, and compare outputs.
8. Write **`promtool test rules`** with deterministic data, assertions, and negative cases.
9. Distinguish classic vs. native histograms, schema/resolution, Summaries, resets, missing data, and faulty relabeling.
10. Stand up a Compose lab, inspect the Query API, and design runbooks, alerts, and production checklists.

### Key Principle

**A valid PromQL expression does not guarantee an accurate percentile.** You need to know the event source, bucket schema, evaluation timestamp, per-instance traffic volume, missing-data status, and Prometheus interpolation rules.

## 2. Histograms Are Distribution Summaries, Not Request Lists

Suppose request durations in a window, measured in seconds, are:

```text
0.08, 0.08, 0.08, 0.80, 0.80
```

A Classic Histogram with buckets `le="0.1"`, `le="0.3"`, `le="1.0"`, and `le="+Inf"` has cumulative counts:

| Inclusive Upper Bound | Observations ≤ Bound | New Observations in Interval |
| --- | ---: | ---: |
| 0.1 | 3 | 3 |
| 0.3 | 3 | 0 |
| 1.0 | 5 | 2 |
| +Inf | 5 | 0 |

The exposition output of a histogram typically looks like:

```text
# HELP http_request_duration_seconds HTTP request duration.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 3
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 3
http_request_duration_seconds_bucket{service="checkout",le="1.0"} 5
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 5
http_request_duration_seconds_sum{service="checkout"} 1.84
http_request_duration_seconds_count{service="checkout"} 5
```

In this example, `_sum=3×0.08+2×0.80=1.84` and `_count=5`. Buckets are **not exclusive per-interval counts**: `le="1.0"` already includes the three requests counted in `le="0.1"`.

### Invariants That Must Be Checked

- Buckets sharing a histogram identity are **non-decreasing** as `le` increases.
- The `+Inf` bucket counts all observations and normally equals `_count` (for valid classic histograms and matched series).
- `_sum` shares the metric's unit; `duration_seconds_sum` accumulates seconds.
- `_bucket` and `_count` are **Counters** for normal non-negative duration Histograms: they can reset on process restart.
- `_sum` for non-negative durations also normally increases; if negative observations are allowed, do not blindly treat `_sum` as a monotonic Counter under `rate`.
- For a given metric+labels, there must never be **two buckets sharing `le`** in one scrape or mixed bucket layouts causing collisions.

## 3. What Are Percentiles and Quantiles?

For `N` observations sorted in ascending order, one practical definition of **nearest-rank p95** is the observation at position `ceil(0.95×N)` (1-indexed). Statistical libraries follow varying quantile conventions, so tests must **explicitly state the ground-truth convention**.

For example, with 1,000 requests, nearest-rank p95 sits at rank 950. With 140 fast requests at `0.08s` and 860 slow requests at `0.80s`, position 950 is a `0.80s` request:

\[
p95_{\mathrm{exact}}=0.80\ \mathrm{s}.
\]

A histogram only knows request counts per interval, not exact per-request timestamps. `histogram_quantile(0.95, ...)` therefore **estimates** using bucket counts. Even if every observation inside a wide bucket had identical latency 0.80s, linear interpolation can still return 0.95s.

### Percentile Is Not the Same as SLO Attainment Rate

`p95 < 300ms` means the estimated 95th percentile is below the threshold; it does not directly report the exact count of requests ≤300ms. To verify an **SLO of 99% of requests ≤300ms**, measure the **good/total ratio** at bucket boundary 0.3s whenever available. That is a **separate check**, not replaced by a p95 chart.

## 4. Histogram Types to Distinguish

| Type | Typical Query Form | Properties |
| --- | --- | --- |
| **Classic histogram** | `http_request_duration_seconds_bucket` with `le` | Each bucket is an independent float Counter series |
| **Native histogram** | `http_request_duration_seconds` carrying native histogram samples | Single series with structured buckets/count/sum, schema/resolution |
| **Native histogram custom buckets** | Native sample with custom boundaries | Interpolates across custom bucket boundaries |
| **Summary** | `http_request_duration_seconds{quantile="0.95"}` plus `_sum/_count` | Quantiles usually computed client-side; **cannot be averaged for fleet p95** |

Classic PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Native histogram PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Never apply `by(le)` mechanically to native histograms**: native samples do not expose separate float series per `le` like classic histograms. Inputs may contain native histogram samples or classic float bucket samples per function semantics, so inspect metric names, type compatibility, and ingestion-path conversions.

## 5. Right Order: Per-Instance `rate` → `sum` Buckets → Quantile

Histogram bucket Counters reset on restarts. To compute p95 for the whole `checkout` service over 5 minutes:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Meaning:

1. `rate(...[5m])` computes bucket Counter increase rates **per input series** to handle resets.
2. `sum by(service,le)` adds observations/sec per bucket across all service replicas.
3. `histogram_quantile(0.95, ...)` locates the bucket holding the 95th percentile rank and interpolates the latency estimate.

### A Common Broken Expression

```promql
histogram_quantile(
  0.95,
  rate(
    sum by (service, le) (
      lab_http_request_duration_seconds_bucket
    )[5m]
  )
)
```

This is not even **valid ordinary range syntax**: applying `rate` to an aggregated vector requires proper `[5m:]` subquery syntax; and even after fixing syntax, summing Counters **before `rate`** can mask individual resets. Always use **`sum(rate(...))`** in this lesson rather than reordering just to write less.

### Preserve the `le` Label

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket[5m])
)
```

Doing this collapses all cumulative bucket counts into **one number** and strips `le`; `histogram_quantile` lacks distribution boundaries for classic histograms and can return empty. `le` is a **required** component of classic calculations.

## 6. Why Can't You Average p95 Across Replicas?

Suppose two instances carry unequal load:

- Replica **A** handles 100 requests in the window.
- Replica **B** handles 900 requests.
- A has 95 requests at `0.08s` and 5 at `0.80s`.
- B has 45 requests at `0.08s` and 855 at `0.80s`.

Total **1,000 requests**: 140 fast and 860 slow, so `p95_nearest_rank=0.80s`.

From coarse Histogram buckets, Prometheus estimates **A p95≈0.10s** and **B p95≈0.963s**. Averaging those two values:

\[
\frac{0.10+0.963}{2}\approx0.532\ \mathrm{s}.
\]

That is **not** the p95 of 1,000 requests. Even a traffic-weighted average:

\[
0.1\times0.10+0.9\times0.963\approx0.877\ \mathrm{s}
\]

still **does not** equal the true p95 or the pooled histogram p95. **Quantiles are non-linear statistics; you cannot add or average subgroup quantiles to obtain the overall quantile.**

### Broken Query That Makes Dashboards Look Nice

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

This returns the **mean of estimated per-instance p95s**, not fleet p95. Even if instances had equal traffic, averaging p95s is still statistically invalid distribution aggregation.

### Correct Query

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Given uniform bucket schemas and matching evaluation windows, summing bucket rates reconstructs the **volume-weighted pooled distribution**, rather than weighting replicas equally.

## 7. Reference Dataset for Manual Error Calculation

In the lab below, A and B emit the same periodic pattern (**synthetic fixture**, not production traffic):

| Replica | Requests/Cycle | `0.08s` Durations | `0.80s` Durations | True Nearest-Rank p95 |
| --- | ---: | ---: | ---: | ---: |
| A | 100 | 95 | 5 | 0.08s |
| B | 900 | 45 | 855 | 0.80s |
| **Fleet** | **1,000** | **140** | **860** | **0.80s** |

B's count at `0.80s` is **855**, not B's total request count. All events have **non-negative** durations, intentionally kept bimodal for easy hand verification of interpolation.

### Cumulative Bucket Counts in One Cycle

| Bucket `le` | Replica A | Replica B | Pooled A+B |
| --- | ---: | ---: | ---: |
| 0.1 | 95 | 45 | 140 |
| 0.3 | 95 | 45 | 140 |
| 1.0 | 100 | 900 | 1,000 |
| +Inf | 100 | 900 | 1,000 |

This is a **coarse histogram**. Zero requests land in `(0.1,0.3]`, so two cumulative rows tie. Bucket `(0.3,1.0]` holds 860 requests and is very wide relative to a 0.3s SLO.

## 8. Hand-Calculating Coarse p95 via Interpolation

Target quantile rank:

\[
r=0.95\times1000=950.
\]

Cumulative count just below `(0.3,1.0]` is 140; at upper bound 1.0 it is 1,000. Assuming uniform spread inside the bucket, Prometheus applies **linear interpolation**:

\[
\hat q_{0.95}
= L+\frac{r-C_{\mathrm{before}}}{C_{\mathrm{after}}-C_{\mathrm{before}}}(U-L).
\]

Plugging in the numbers:

\[
\hat q_{0.95}
=0.3+\frac{950-140}{1000-140}(1.0-0.3)
\approx0.959302\ \mathrm{s}.
\]

Compared to ground truth `0.800000s`:

\[
\text{absolute error}
=\left|0.959302-0.8\right|
\approx0.159302\ \mathrm{s}.
\]

\[
\text{relative error}
=\frac{0.159302}{0.8}\times100\%
\approx19.9\%.
\]

**Do not conclude Prometheus used the wrong formula**: coarse buckets cannot see that events clustered at `0.80s`. Another distribution inside `(0.3,1.0]` producing identical cumulative counts could have a different true p95. Improve bucket resolution or cross-check against raw event fixtures or authorized traces.

## 9. Adding Bucket `le="0.85"`: How Accuracy Changes

Suppose we instrument another histogram (**fine**) over the **exact same observations**, adding bucket `le="0.85"` between `0.3` and `1.0`:

| Bucket `le` | A | B | A+B |
| --- | ---: | ---: | ---: |
| 0.1 | 95 | 45 | 140 |
| 0.3 | 95 | 45 | 140 |
| 0.85 | 100 | 900 | 1,000 |
| 1.0 | 100 | 900 | 1,000 |
| +Inf | 100 | 900 | 1,000 |

Now rank 950 falls inside `(0.3,0.85]`:

\[
\hat q_{0.95,\mathrm{fine}}
=0.3+\frac{950-140}{1000-140}(0.85-0.3)
\approx0.818023\ \mathrm{s}.
\]

Absolute error drops to:

\[
|0.818023-0.8|\approx0.018023\ \mathrm{s}
\]

or about **18ms**, versus about **159ms** for the coarse histogram. Relative error is `0.018023/0.8≈2.25%`. This is a **clear demonstration** of placing a bucket closer to the true p95 region.

### Do Not Assume “Adding Any Bucket Always Shrinks Error”

- If the new bucket misses the quantile's interval, the p95 estimate may **not change at all**.
- Even if p95 lands in `(0.3,0.85]`, observations distributed differently inside that interval still depend on uniform interpolation.
- High-cardinality metric groups pay extra storage/compute across bucket series, WAL, TSDB head, remote write, and query CPU.
- SLO thresholds should be **deliberately chosen bucket boundaries**, rather than continuously shifting buckets to chase a short-term measurement.
- If instances use conflicting bucket schemas, classic pooling breaks down; never add a bucket to one Pod alone and claim global p95 got more accurate.

## 10. Value Error vs. Percentile-Rank Error

With histograms, distinguish **two error axes**:

**Observed-value error:** `|estimated_duration - exact_duration|`, measured in seconds or milliseconds. When structure and assumptions hold, it is bounded by the width of the bucket holding the quantile.

**Percentile-rank error:** in heavy-tailed distributions, a small rank shift can cause a **large jump in p99 duration**. One duration bucket may span huge observation counts and rank ranges, or very few.

### Formulas You Must Not Misuse

In our lab, rank 950 lies in `(0.3,1.0]`, so both `0.8` and `0.9593` fall inside that interval. That gives a **value bound** for a valid cumulative histogram with aligned buckets. Never assert a blanket rule like:

```text
Histogram p95 is always accurate within <= 5%    # WRONG
```

Error margins are never universally bounded by **% relative duration** or **±5 percentile points**. For `(0.3,1.0]`, the bucket width is `0.7s`, far too wide for a 0.3s latency SLO.

### A Meaningful Test

```text
Target SLO: 95% of requests < 300ms
Ground truth: 0.800s
Coarse p95 estimate: ~0.959s
Fine p95 estimate: ~0.818s
```

Both estimates confirm **p95 breaches 300ms** in the fixture, yet only the fine histogram stays close enough to ground truth to avoid severely overstating how far latency exceeds the threshold.

## 11. Threshold Fractions Can Be Exact Whereas Interpolated p95 Is Approximate

In the fixture, exactly `140/1000=14%` of requests take ≤0.3s. Because `0.3` is a **bucket boundary**, classic histograms count compliant requests directly:

```promql
sum by (service) (
  rate(
    lab_http_request_duration_seconds_bucket{le="0.3"}[5m]
  )
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Expect close to **0.14** (14%) in both coarse and fine families when the data window is complete over the **same traffic**. That is an exact count relative to the instrumented bucket boundary.

### Why Doesn't This Need p95?

Bucket `le="0.3"` counts **every request ≤300ms** with zero intra-bucket interpolation. This is the right metric to evaluate the **fraction of requests meeting a latency SLO** when the target threshold matches a bucket boundary.

If the SLO is 350ms while instrumentation only emits `le="0.3"` and `le="1.0"`, the histogram **cannot count requests ≤350ms exactly**. You must add a 0.35 bucket or adjust the schema deliberately—never use `histogram_quantile` to infer an exact fraction ≤350ms.

### Test Both Sides of the Boundary

- Test `≤0.3s` with exact `0.3s` observations so they are **included** in `le="0.3"` (inclusive upper bound).
- Test `>0.3s` observations so they stay out of `le="0.3"`.
- Test durations **equal to `0.85s`** to confirm inclusion in `le="0.85"`.
- Test values very close to boundaries if SDKs use floating-point unit conversions (milliseconds→seconds).

## 12. Using `_sum` / `_count` for Means and Integrity Checks

Classic histograms record `_sum` and `_count` to compute **mean** duration:

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

In our fixture:

\[
\overline{x}
=\frac{140\times0.08+860\times0.80}{1000}
=\frac{699.2}{1000}
=0.6992\ \mathrm{s}.
\]

This is the **mean**, not p95. A `0.6992s` mean alongside a `0.8s` p95 can both hold simultaneously on a bimodal dataset like ours.

### Checking `_count` Against `+Inf`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

For a healthy Histogram, expect near **0**. Significant divergence points to missing series, label mismatches, exporter bugs, partial drops, scrape timing skew, or Counter resets.

### Why Not Sum All Bucket Rates to Get the Mean?

Classic buckets are **cumulative**; summing every `le` double-/multi-counts observations. Mean = `rate(_sum)/rate(_count)`, never the sum of all `_bucket` rates divided by `_count`.

## 13. Testing Bucket Consistency Before Trusting Percentiles

A Histogram series is valid only when bucket counts are non-decreasing across `le` and include `+Inf`. That is a **monotonicity invariant along the `le` axis**, distinct from Counter monotonicity **over time**.

### Failure Case 1 — Smaller Bucket Exceeds Larger Bucket

```text
le="0.1"  100
le="0.3"   95   # WRONG: cumulative count decreased
le="1.0"  200
le="+Inf" 200
```

Causes include exporter bugs, metric relabeling affecting `le` buckets unevenly, rounding/rate precision artifacts, or stitching metrics across incompatible schemas.

### Failure Case 2 — Missing `+Inf`

```text
le="0.1"  30
le="0.3"  80
le="1.0"  90
```

Classic Histograms missing top `+Inf` cause `histogram_quantile` to return `NaN`. Fewer than two buckets is likewise insufficient. Always emit `+Inf` for classic histograms and avoid filtering it out in selectors.

### Failure Case 3 — Schema Drift During Deployment

Replica A emits `le=0.1,0.3,1.0,+Inf` while Replica B emits `le=0.1,0.5,1.0,+Inf`. `sum by(service,le)` aggregates buckets with **uneven coverage across replicas**. `histogram_quantile` then interpolates across a corrupted pooled distribution.

**Proper test:** verify the bucket boundary set per instance/service; roll out bucket layout changes uniformly or segment pre-/post-rollout comparisons rather than relying on matching metric names alone.

## 14. The `+Inf` Case: Quantile Lands in the Highest Bucket

Suppose a Histogram uses `le=0.1,0.3,1.0,+Inf`, while 10% of requests take >1s. When p95 lands in the **`+Inf` bucket**, Prometheus classic `histogram_quantile` cannot extrapolate to infinity: it **returns the upper bound of the highest finite bucket before `+Inf`**, here `1.0s`.

### A Major Warning Signal

A dashboard showing `p99=1.0s` while many requests take 8 seconds reflects **bucket saturation / under-resolution**, not a true 1-second p99. You should:

- Add finite buckets out into the tail if SLOs or diagnostics require visibility there.
- Track the fraction falling into `+Inf` **outside** the highest finite bucket.
- Pair p95/p99 panels with total request rates and tail fractions rather than plotting percentiles alone.

Example tail fraction query:

```promql
(
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
  -
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="1.0"}[5m])
  )
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

When >0, requests >1.0s exist, warning that a `1.0s` p95 reading may severely understate tail latency.

## 15. How Resets, Sample Gaps, and Query Timing Cause Divergence

Bucket series are Counters. When an instance restarts, all `_bucket`, `_count`, and `_sum` series from that source can reset. Running `sum(bucket)` before `rate` lets one replica's growth mask another replica's reset.

### Correct Queries

```promql
sum by (service, le) (
  rate(lab_http_request_duration_seconds_bucket[5m])
)
```

```promql
sum by (service, le) (
  increase(lab_http_request_duration_seconds_bucket[5m])
)
```

`increase` estimates the total increase in the range (with extrapolation), fitting windowed count reports. `rate` provides per-second normalization for aggregation, alerts, and recording rules. When samples are sparse, both functions can return empty or skew distribution estimates.

### Sources of Divergence

- **Scrape interval:** 15s scraping cannot prove sub-second behavior during short traffic bursts.
- **PromQL lookback/range:** `[5m]` vs. `[1m]` produce different quantiles under time-varying traffic.
- **Sample extrapolation:** `rate` extrapolates toward range edges, so early samples may not reflect exact fixture ratios immediately.
- **Staleness:** an instance dropping out leaves global queries evaluating only surviving replicas, producing an artificially “improved” p95.
- **Clocks/timestamps:** explicit client timestamps, scrape jitter, query evaluation times, and remote-write reordering change effective coverage.
- **Counter resets:** test service restarts with `resets` and watch for desynchronized resets between `_bucket` and `_count`.

### Minimal No-Data Coverage Check

```promql
count by (service) (
  up{job="demo-hist"}
)
```

This only counts **present `up` series**—it does not reveal missing replicas dropped from service discovery. Compare expected replica counts from an independent inventory against observed/UP replicas rather than treating a subset quantile as fleet-wide p95.

## 16. Native Histograms: How Error and Resolution Differ from Classic

In a native histogram, Prometheus stores buckets, count, and sum inside **one series** instead of separate `_bucket{le=...}` float series per bound. Query:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

### Interpolation Differences

- Classic Histograms and native histograms with **custom buckets** apply **linear interpolation** inside the target bucket.
- **Standard exponential-bucket** native histograms assume exponential/sub-bucket distribution models; do not apply the classic `L+(r-Cprev)/(Cafter-Cprev)*(U-L)` formula blindly to every native sample.
- Native histograms include a **zero bucket**, plus schema-specific rules for NaN/negative values—inspect warnings and annotations carefully.
- Across schema/resolution shifts, downscaling, or format conversions, error bounds and compatibility depend on exporter, Prometheus, and backend versions.

### Native Histogram Test Matrix

1. Given identical input observations and range, compare native quantiles against fixture ground truth.
2. Compare high vs. low native schemas/resolutions, recording numeric errors rather than eyeballing lines.
3. Verify `histogram_count(rate(...))` and `histogram_sum(rate(...))` against expected rates and means.
4. Test reset detection, partial data, and negative/zero buckets if negative values are permitted.
5. Inspect API warnings/info annotations and confirm receiver/remote-write/native-histogram support.
6. Never mix float classic bucket series with incompatible native samples in one query without understanding type semantics.

**Never assume native histograms are automatically more accurate:** accuracy depends on schema resolution and traffic shape, and resource overhead still needs measurement. If a backend downgrades schemas or lacks full native support, results can differ from direct queries at the source.

## 17. `histogram_quantile` Edge Cases to Include in Tests

`histogram_quantile(φ,b)` exhibits special edge-case behaviors that simple `> 0` checks miss completely:

| Input Condition | Behavior to Verify |
| --- | --- |
| `φ=0.95`, valid histogram | Estimates 95th percentile from bucket structure |
| `φ=0` or `φ=1` | Estimates histogram min/max, **not necessarily equal to exact event min/max** |
| `φ<0` | `-Inf` |
| `φ>1` | `+Inf` |
| `φ=NaN` | `NaN` |
| Histogram with 0 observations | `NaN` for a valid yet empty histogram |
| Classic missing `+Inf` | `NaN` |
| Classic with fewer than 2 buckets | `NaN` |
| Quantile falls in top `+Inf` bucket | Highest finite upper bound before `+Inf` |
| Classic lowest bucket upper > 0 and rank lands there | Assumes lower bound 0 for linear interpolation |
| Classic lowest bucket upper ≤ 0 and rank lands there | Returns upper bound of lowest bucket |
| Slight bucket non-monotonicity from precision | Tolerance + automatic monotonicity repair |
| Significant non-monotonicity | Repairs monotonicity while emitting an **info annotation** signaling bad input |

Details: https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile

### Why Never Feel “Safe” When Result Is `NaN`?

`NaN` indicates an empty or invalid histogram, not “zero latency” or “nothing to worry about.” Also distinguish **no matching series** (empty vector), **insufficient samples for `rate`**, and **histogram samples with count 0**. Dashboards should display explicit No Data / Unknown states.

### Monotonicity Repair Does Not Fix Bad Data Sources

Prometheus tolerates tiny floating-point dips between adjacent cumulative buckets and coerces counts to non-decreasing before computing quantiles. An info annotation such as `input to histogram_quantile needed to be fixed for monotonicity` signals **inconsistent input data**: audit exporters, relabeling, resets, and bucket schemas instead of assuming the repair hides no issues.

## 18. Designing the Test Matrix: Fixtures, Ground Truth, and Tolerance

A strong histogram test suite separates **PromQL math checks** from **distribution accuracy checks**:

| Test | Input | Core Assertion |
| --- | --- | --- |
| Bucket cumulative | 0.08s and 0.80s events | `le` counts stay non-decreasing |
| Count coverage | Same events | `+Inf` == `_count` |
| Sum / mean | Known durations | Global mean = 0.6992s |
| Exact nearest-rank | Raw events | Global p95 = 0.80s |
| Coarse estimate | Buckets 0.1, 0.3, 1.0 | ≈0.9593s |
| Fine estimate | Adds bucket 0.85 | ≈0.8180s |
| Error budget | Estimate vs. truth | Coarse error ≈159ms; fine ≈18ms |
| Per-instance quantile | A and B separately | A≈0.10s; B≈0.963s |
| Weighted / unweighted average | Local quantiles | **Never equals** pooled global quantile |
| Threshold fraction | `le=0.3` | 14% requests ≤0.3s |
| Reset | Counter restart | Per-series `rate` handles resets before `sum` |
| Missing instance | One target down/removed | Global query reflects subset only; coverage must be detected |
| Schema mismatch | A/B use different boundaries | Do not trust pooled quantile |
| `+Inf` saturation | Tail > highest finite bound | p99 estimate caps at top finite bound |
| Empty histogram | Count 0 | Handle No-Data/NaN behavior properly |
| Native high vs. low resolution | Identical synthetic observations | Compare errors across schemas and backends |

### Defining Comparison Tolerances

Avoid bit-for-bit equality assertions against `rate` outputs on live scrapes due to scrape jitter, sampling, and extrapolation. Define clear expectations:

```text
Golden fixture exact p95: 0.800000 s
Expected coarse model estimate: 0.959302 s
Expected fine model estimate:   0.818023 s
Live lab tolerance (demo only): +/- 0.05 s after warm-up
Promtool fixture tolerance: exact rounded millis (959/818)
```

**±50ms tolerance** is illustrative only for this simple timed lab, not a universal production SLO. Deterministic CI runs with `promtool test rules` can tighten bounds, whereas live staging runs should record scrape timing, sample counts, and expected intervals.

## 19. End-to-End Lab Architecture: 2 Instances, 2 Bucket Layouts, 1 Prometheus

We will build **two demo exporters** running the same Python script with profiles A and B, scraped by one Prometheus instance.

```mermaid
flowchart LR
  A["demo-a :8000\n100 requests/burst"] -->|"scrape"| P["Prometheus :9090"]
  B["demo-b :8000\n900 requests/burst"] -->|"scrape"| P
  P --> T[("TSDB\ncoarse + fine buckets")]
  T --> Q["PromQL / histogram_quantile"]
  Q --> M["Compare: ground truth\n0.80s"]
```

### Data Pattern Inside Each Exporter

```text
Source: demo-a (REPLICA=a)
  every 5s burst: 95 observations at 0.08s + 5 observations at 0.80s

Source: demo-b (REPLICA=b)
  every 5s burst: 45 observations at 0.08s + 855 observations at 0.80s

Two histogram families record the SAME observations:
  lab_http_request_duration_seconds       (coarse)
  lab_http_request_duration_fine_seconds  (fine)
```

### Important Clarifications

- These are **synthetic fixtures**, not real HTTP traffic; the script derives cumulative Counter snapshots from uptime.
- The **coarse and fine** metric families represent the same observations to compare approximation error; **never add both families together** for request volume.
- Each exporter sets a distinct `replica` label, and Prometheus attaches target labels `job` and `instance`.
- After warm-up, A:B rates approach 100:900 because each cycle adds deterministic counts; scrape jitter can slightly perturb instant queries.
- Ground truth `0.8s` is calculated from the **known raw events**, not read out of a Prometheus Histogram.
- This lab does not run live SDK native histograms; native histograms are verified separately via fixtures on supporting versions.

### Key Verifications

1. `up{job="demo-hist"}` shows **both target instances UP**.
2. Classic buckets stay monotonic, with `+Inf` matching `_count` closely.
3. `histogram_quantile` matches coarse and fine hand calculations.
4. `avg(instance_p95)` differs from fleet p95.
5. Threshold ratio at `le=0.3` approaches `0.14`.
6. `_sum/_count` mean approaches `0.6992s`.
7. Demo recording rules/alerts show a **false positive** caused by coarse buckets under a `0.9s` threshold.

## 20. Preparing the Lab Directory and Environment

Requires Docker Engine/Desktop, **Docker Compose V2**, `curl`, and a Bash/zsh shell (or PowerShell equivalents). Host port **9090** must be free.

```bash
mkdir -p prometheus-histogram-testing-lab/app
mkdir -p prometheus-histogram-testing-lab/config
cd prometheus-histogram-testing-lab
```

```text
prometheus-histogram-testing-lab/
├── compose.yaml
├── app/
│   └── exporter.py
└── config/
    ├── prometheus.yml
    ├── rules.yml
    └── histogram.test.yml
```

### Images and Scope

| Image | Role | Notes |
| --- | --- | --- |
| `python:3.12-alpine` | Runs stdlib Python exporter | Zero external pip packages |
| `prom/prometheus:v3.5.0` | Prometheus server + promtool | Example tag; pin digests in production |

Only `127.0.0.1:9090` is published on the host for Prometheus. Exporters `demo-a:8000` and `demo-b:8000` remain **internal to the Compose network**. No credentials, customer data, external systems, or destructive TSDB commands are involved.

## 21. Self-Contained Python Exporter with Deterministic Data

Create `app/exporter.py`:

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic

REPLICA = os.getenv("REPLICA", "a")
PROFILE = {
    "a": (95, 5),    # 100 observations / 5s
    "b": (45, 855),  # 900 observations / 5s
}
if REPLICA not in PROFILE:
    raise ValueError("REPLICA must be a or b")

FAST, SLOW = PROFILE[REPLICA]
START = monotonic()
BURST_SECONDS = 5.0
SERVICE = "checkout"
FAST_DURATION = 0.08
SLOW_DURATION = 0.80

BUCKET_LAYOUTS = {
    "lab_http_request_duration_seconds": [0.1, 0.3, 1.0],
    "lab_http_request_duration_fine_seconds": [0.1, 0.3, 0.85, 1.0],
}


def histogram_lines(name, bounds, bursts):
    attrs = f'service="{SERVICE}",replica="{REPLICA}"'
    total_per_burst = FAST + SLOW
    result = [
        f"# HELP {name} Synthetic request duration (seconds).",
        f"# TYPE {name} histogram",
    ]
    for limit in bounds:
        observations = (
            (FAST if FAST_DURATION <= limit else 0)
            + (SLOW if SLOW_DURATION <= limit else 0)
        )
        # Classic buckets are cumulative, not disjoint!
        result.append(
            f'{name}_bucket{{{attrs},le="{limit}"}} '
            f"{bursts * observations}"
        )
    result.append(
        f'{name}_bucket{{{attrs},le="+Inf"}} '
        f"{bursts * total_per_burst}"
    )
    result.append(
        f"{name}_sum{{{attrs}}} "
        f"{bursts * (FAST * FAST_DURATION + SLOW * SLOW_DURATION):.6f}"
    )
    result.append(
        f"{name}_count{{{attrs}}} {bursts * total_per_burst}"
    )
    return result


def metrics():
    # Single process increments Counters every 5-second burst interval.
    bursts = max(0, int((monotonic() - START) // BURST_SECONDS))
    lines = []
    for name, boundaries in BUCKET_LAYOUTS.items():
        lines.extend(histogram_lines(name, boundaries, bursts))
    lines.extend([
        "# HELP lab_fixture_requests_per_burst Expected burst size.",
        "# TYPE lab_fixture_requests_per_burst gauge",
        (
            'lab_fixture_requests_per_burst{'
            f'service="{SERVICE}",replica="{REPLICA}"'
            f"}} {FAST + SLOW}"
        ),
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Only /metrics is available")
            return
        payload = metrics()
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### Quick Visual Sanity Check Before Running

For `REPLICA=a`, each burst adds:

- `_bucket{le="0.1"}` +95.
- `_bucket{le="0.3"}` +95.
- `_bucket{le="1.0"}` and `_bucket{le="+Inf"}` +100.
- `_sum` +`95×0.08 + 5×0.80 = 11.6s`.
- `_count` +100.

For `REPLICA=b`:

- Buckets `le="0.1"`/`0.3` +45.
- Buckets `le="1.0"`/`+Inf` +900.
- `_sum` +`45×0.08 + 855×0.80 = 687.6s`.
- `_count` +900.

Each cycle totals `_sum=11.6+687.6=699.2s` and `_count=1000`, mean `0.6992s`. Coarse and fine families use identical observation counts, so means and threshold fractions must agree.

### Fixture Limitations

The exporter computes cumulative counters from elapsed cycles since startup; it **does not handle real requests** or backfill when Prometheus stops scraping. Restarting resets counters to 0. Because both containers start at slightly different moments and scrape jitter exists, short windows may drift slightly from the ideal 100:900 ratio. Use the `promtool` unit test fixtures below for **more deterministic inputs than live scraping**.

## 22. Recording Rules and Alerts Demonstrating SLO Impact of Error Margins

Create `config/rules.yml`:

```yaml
groups:
  - name: histogram-lab
    interval: 30s
    rules:
      - record: service:lab_duration:p95_coarse_seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(lab_http_request_duration_seconds_bucket[5m])
            )
          )

      - record: service:lab_duration:p95_fine_seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(lab_http_request_duration_fine_seconds_bucket[5m])
            )
          )

      - record: service:lab_duration:good_ratio
        expr: |
          sum by (service) (
            rate(
              lab_http_request_duration_seconds_bucket{
                le="0.3"
              }[5m]
            )
          )
          /
          sum by (service) (
            rate(lab_http_request_duration_seconds_count[5m])
          )

      - alert: LabCoarseP95Exceeds900ms
        expr: service:lab_duration:p95_coarse_seconds > 0.9
        for: 2m
        labels:
          severity: warning
          scenario: coarse-interpolation
        annotations:
          summary: "Coarse histogram estimated p95 above 900ms"
          description: "Synthetic fixture has true p95 = 800ms"

      - alert: LabFineP95Exceeds900ms
        expr: service:lab_duration:p95_fine_seconds > 0.9
        for: 2m
        labels:
          severity: warning
          scenario: fine-interpolation
        annotations:
          summary: "Fine histogram estimated p95 above 900ms"
```

### Why Choose a 900ms Threshold Intentionally?

In this fixture, **exact p95 = 800ms**, safely under 900ms. Yet the coarse histogram estimates roughly **959ms**, firing `LabCoarseP95Exceeds900ms` after warm-up, while the fine histogram estimates roughly **818ms** and stays silent. This is a **demonstration of false positives from bucket resolution**, not a production recommendation to pick 900ms SLOs or trust coarse quantiles near thresholds.

If a strict 900ms SLO is required, instrument an explicit `le="0.9"` boundary or sufficient resolution around it; for our 0.8s fixture, `le="0.9"` would count compliant requests directly. By contrast, an interpolated p95 is only an estimate of distribution shape.

### Rules File vs. Live Lab Execution

Rules run inside **Prometheus** when `rule_files` points to `rules.yml`; listing code in this guide does not mean it ran on your machine. Subsequent `promtool` unit tests verify deterministic expectations, while **STEP 4 does not launch Docker or `promtool` in a Worker workspace**.

## 23. Scrape Configuration for Both Exporters

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: demo-hist
    scrape_interval: 5s
    scrape_timeout: 3s
    static_configs:
      - targets:
          - demo-a:8000
          - demo-b:8000
```

Each exporter emits `service="checkout"` and `replica="a/b"`, while Prometheus attaches target labels `job="demo-hist"` and `instance="demo-a:8000"` / `demo-b:8000`, keeping per-replica histograms distinct.

### What Not to Do

- Never configure `metric_relabel_configs` to drop `le` from `_bucket`.
- Never drop `instance` and `replica` recklessly, colliding series from different targets.
- Never sum `coarse + fine`, since both represent the **same events**.
- Never compute Summary p95s and average them as a substitute for a Histogram.
- Never set `scrape_interval` dramatically slower than observation cycles when studying fine burst dynamics without accounting for its impact.

## 24. Docker Compose Setup and Pre-Startup Config Checks

Create `compose.yaml`:

```yaml
services:
  demo-a:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    environment:
      REPLICA: a
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  demo-b:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "-u", "/app/exporter.py"]
    environment:
      REPLICA: b
    volumes:
      - ./app/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config:/etc/prometheus:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
      - --storage.tsdb.retention.time=24h
    depends_on:
      - demo-a
      - demo-b

volumes:
  prometheus-data:
```

### Safeguards and Lifecycle

`127.0.0.1:9090` binds strictly to localhost; exporters expose no host ports. This lab **lacks auth/TLS, HA, and backups**. Never expose this Prometheus Query API publicly or reuse lab configs in production. The named volume persists Prometheus TSDB across container restarts inside the volume's scope.

`depends_on` does not wait for exporters to finish listening before the first scrape; `up` may briefly start at 0. Wait for enough scrape samples before evaluating `rate(...[5m])`.

### Syntax Verification

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules.yml
```

Passing config checks confirms only that Prometheus parses the YAML and rules cleanly. It **does not prove** the Python exporters work, histograms are monotonic, or p95 matches ground truth.

### Startup

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
docker compose logs --tail=40 demo-a
docker compose logs --tail=40 demo-b
```

Open `http://127.0.0.1:9090/targets` and confirm both `demo-hist` targets are UP. If either target is DOWN, never report a single-replica p95 as covering all 1,000 requests.

## 25. Directly Inspecting Histogram Exposition per Instance

Since exporters listen only inside the Compose network, inspect them with Python stdlib inside each container:

```bash
docker compose exec demo-a python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'

docker compose exec demo-b python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/metrics").read().decode())'
```

### Look for These Lines

```text
# TYPE lab_http_request_duration_seconds histogram
lab_http_request_duration_seconds_bucket{...,le="0.1"} ...
lab_http_request_duration_seconds_bucket{...,le="0.3"} ...
lab_http_request_duration_seconds_bucket{...,le="1.0"} ...
lab_http_request_duration_seconds_bucket{...,le="+Inf"} ...
lab_http_request_duration_seconds_sum{...} ...
lab_http_request_duration_seconds_count{...} ...

# TYPE lab_http_request_duration_fine_seconds histogram
lab_http_request_duration_fine_seconds_bucket{...,le="0.85"} ...
```

This is a **redacted schematic**—`...` is not valid exposition syntax. Real output prints full labels; confirm `+Inf` and `_count` match numerically.

### Verify via Prometheus Once Targets Are UP

```promql
up{job="demo-hist"}
```

```promql
lab_fixture_requests_per_burst{job="demo-hist"}
```

Expect two samples: `100` (replica A) and `900` (replica B). This Gauge **is not the observed TSDB request rate**—it is a constant fixture marker showing load proportions.

## 26. Query Checks for Coarse p95, Fine p95, and Ground Truth

### Coarse Fleet p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Expect convergence near **0.9593s** in steady state when rates stay in a 100:900 proportion.

### Fine Fleet p95

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_fine_seconds_bucket[5m])
  )
)
```

Expect convergence near **0.8180s**. Compared to exact `0.8000s`, fine error is substantially smaller than coarse error.

### Per-Instance p95

```promql
histogram_quantile(
  0.95,
  sum by (service, instance, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Expected approximate readings:

| Series Instance | Coarse Estimate | Actual p95 |
| --- | ---: | ---: |
| demo-a:8000 | 0.1000s | 0.0800s |
| demo-b:8000 | 0.9632s | 0.8000s |
| **Fleet** | **0.9593s** | **0.8000s** |

These come from **analytical calculation over the fixture**, not a guarantee the Query API matches to 4 decimal places during initial warm-up. Across live unsynchronized scrapes, A/B rate ratios fluctuate slightly, especially in short windows.

### Avoid Broken Averaging

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(lab_http_request_duration_seconds_bucket[5m])
    )
  )
)
```

This yields around **0.532s** on our fixture, far from **0.959s** from pooling buckets first. Never choose the nicer number—choose the **statistically sound calculation**.

## 27. Checking Mean, Good Ratio, and Bucket Completeness

### Mean from `_sum/_count`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Expect near **0.6992s**.

### Exact Good Ratio at Threshold

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Expect **0.14**. Getting 0.14 rather than 0.95 (even when p95 reads 950ms) reflects the fundamental difference: percentile returns a duration at the 95% rank, while good ratio returns the count fraction ≤ a fixed threshold.

### Consistency Between `+Inf` and `_count`

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Expect near **0**. If `+Inf` was dropped by metric relabeling, this difference returns an empty vector (due to unmatched series) rather than a nonzero number; pair with `absent`/inventory checks to catch incomplete data.

### Verify the Fine Family Too

```promql
sum by (service) (
  rate(lab_http_request_duration_fine_seconds_count[5m])
)
-
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Expect near **0**, since both families observe the exact same event stream. Never add both counts together and claim “2,000 requests”: that is **double counting**.

## 28. Testing Alerts: Coarse Buckets Triggering False Alerts

Once exporters accumulate sufficient samples and rules evaluate:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
curl -fsS 'http://127.0.0.1:9090/api/v1/alerts'
```

Query the recording rules:

```promql
service:lab_duration:p95_coarse_seconds
```

```promql
service:lab_duration:p95_fine_seconds
```

```promql
service:lab_duration:good_ratio
```

On the fixture, coarse estimates **>0.9s**, fine estimates **<0.9s**, and exact nearest-rank p95 is `0.8s`. Consequently, `LabCoarseP95Exceeds900ms` enters Pending and transitions to Firing after `for: 2m`, while the fine alert never fires. **This is a false positive from approximation error**, not an actual change in request latency.

### Why Might It Still Not Fire?

- Not enough samples yet for `rate` (at least two per series).
- Immediately after startup/reload, `for` duration hasn't elapsed yet.
- One instance is DOWN, leaving only a partial request subset.
- Rates fluctuate from synthetic exporter burst quantization.
- Rules failed to load; verify `/api/v1/rules`.
- Prometheus has no Alertmanager configured, so alerts fire internally without external notifications.

**Takeaway:** Design SLO alerts around **adequately resolved bucket layouts and thresholds**, rather than trusting an absolute threshold over an overly coarse p95 model.

## 29. Experiment: Stopping One Instance and Changing Bucket Schemas

### A. Stopping Replica B in the Lab

After recording a healthy baseline across both targets:

```bash
docker compose stop demo-b
```

In Prometheus:

```promql
up{job="demo-hist"}
```

Expect `demo-b` to show `up=0` while still configured and failing scrapes. However, Prometheus retains B's historical samples inside `[5m]` **range windows** briefly. Right after stopping B, fleet p95 shifts unintuitively; once B's samples age out of `[5m]`, the query reflects only A's traffic instead of all 1,000 requests/cycle.

### B. Never Report a Partial Subset's p95 as Full Fleet p95

With only A remaining:

- A's `p95_nearest_rank` is `0.08s`.
- A's coarse p95 estimate is near `0.1s`.
- A contributes only 100 requests/burst rather than the fleet's 1,000.

If a dashboard drops from `~0.96s` to `~0.1s` when B dies, **the system did not suddenly get faster**. Your **heaviest, slowest replica simply stopped reporting**.

Better monitoring tracks expected targets/replicas, e.g.:

```promql
sum(up{job="demo-hist"})
```

Expect 2 in the lab. If target B is dropped from scrape discovery altogether, `sum(up)` can read 1 with no sign B ever existed. Production therefore requires **desired replica counts from inventory** or independent target checks.

Restore:

```bash
docker compose start demo-b
```

### C. Changing Bucket Layout on Only One Exporter (Anti-Pattern in Production)

In another experiment, if A includes bucket `0.85` while B omits it, `sum by(service,le)` over the **fine family** omits B's counts at `le=0.85`. The global histogram becomes distorted even though `+Inf` still exists. Always verify **uniform bucket schemas** before pooling fleet quantiles.

Do not alter the lab script mid-exercise just to create errors; understanding this failure mode suffices to build **CI regression tests** enforcing schema policy.

## 30. `promtool test rules`: Reproducing Exact Numbers Independent of Docker Timing

`promtool test rules` feeds deterministic time series at synthetic timestamps, evaluates recording/alerting rules, and verifies expected outputs. This is essential because **live scrapes have jitter and extrapolation**, whereas fixed synthetic inputs isolate interpolation math and aggregation logic cleanly.

### A. Input Conventions

- `evaluation_interval: 1m`.
- In each series, `values: '0+95x10'` produces 11 samples starting at 0 and rising by 95 every 1 minute.
- A contributes 95 fast and 100 total per minute; B contributes 45 fast and 900 total per minute.
- `eval_time: 10m` guarantees plenty of samples inside `[5m]`.
- `round(1000*...)` converts seconds to **integer milliseconds** so assertions avoid tiny floating-point formatting noise.
- Fixture metric names and `le` labels match `rules.yml`.

### B. Create `config/histogram.test.yml`

```yaml
rule_files:
  - /etc/prometheus/rules.yml

evaluation_interval: 1m

tests:
  - name: two-replicas-coarse-vs-fine
    interval: 1m
    input_series:
      # Coarse histogram, replica A: 95 fast, 5 slow
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+100x10'

      # Coarse histogram, replica B: 45 fast, 855 slow
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+900x10'

      # Fine histogram A: +0.85 bucket, same observations
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.1"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.3"}'
        values: '0+95x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="0.85"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="1.0"}'
        values: '0+100x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
        values: '0+100x10'

      # Fine histogram B: +0.85 bucket, same observations
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.1"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.3"}'
        values: '0+45x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="0.85"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="1.0"}'
        values: '0+900x10'
      - series: 'lab_http_request_duration_fine_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
        values: '0+900x10'

    promql_expr_test:
      - expr: 'round(1000 * service:lab_duration:p95_coarse_seconds)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 959

      - expr: 'round(1000 * service:lab_duration:p95_fine_seconds)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 818

      - expr: 'round(100 * service:lab_duration:good_ratio)'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 14

    alert_rule_test:
      - eval_time: 10m
        alertname: LabCoarseP95Exceeds900ms
        exp_alerts:
          - exp_labels:
              service: checkout
              scenario: coarse-interpolation
              severity: warning
            exp_annotations:
              summary: "Coarse histogram estimated p95 above 900ms"
              description: "Synthetic fixture has true p95 = 800ms"

      - eval_time: 10m
        alertname: LabFineP95Exceeds900ms
        exp_alerts: []
```

### C. Running Unit Tests with `promtool` in the Same Image

Because Compose mounts `./config:/etc/prometheus:ro`, `histogram.test.yml` is accessible inside the test container:

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/histogram.test.yml
```

Passing confirms **the rules match expected behavior against declared fixtures**; it does not prove production performance or data quality. On failure, inspect `promtool`'s expected vs. actual output, check metric names, `le` labels, intervals, value notation, rule dependencies, and binary version. **Never change expected values just to force a green test** without explaining the discrepancy.

### D. Why Do Tests Use Integer Milliseconds?

`0.959302...` has long binary floating-point expansion, and `rate` across synthetic points can introduce tiny representation differences. `round(1000*x)` validates the key quantitative conclusion (**959ms vs. 818ms**) without brittle exact-bit comparisons. For numerical interval bounds, PromQL comparison expressions returning 0/1 can also be used once tolerance is defined upfront.

### E. Watch Out for Syntax Versions and Group Evaluation Order

`promtool` unit-test YAML and native histogram syntax vary across releases. Run `promtool test rules` with the **same Prometheus version deployed live**. Here `rules.yml` defines recording rules ahead of alerting rules in one group; if evaluation order or rule names change, update tests too. Note that missing input series can also trivially pass `exp_alerts: []`—so always assert **positive outputs** for coarse, fine, and ratio alongside alert assertions.

## 31. Advanced Negative Tests for Histograms

In addition to positive fixtures, add focused single-change negative test cases:

| Case | Input Mutation vs. Fixture | Behavior to Verify |
| --- | --- | --- |
| No observations | Counters stay 0 | `histogram_quantile` returns `NaN` or empty per range/inputs |
| Missing bucket | Delete `le="+Inf"` | Classic quantile returns `NaN` rather than silently misreporting |
| Duplicate `le` | Two series share histogram identity and `le` | Exposition/TSDB rejects or surfaces collision |
| Non-monotonic `le` | `le=0.3` < `le=0.1` | Info annotation or error; fix producer |
| Counter reset | Values drop then rise again | Per-series `rate` before `sum`; finite sensible result |
| Stale instance | Inject `stale`/`_` in `input_series.values` | Detect loss of coverage |
| A-only | Omit B series | A's p95 must not pass as fleet p95 |
| Unequal bucket schemas | B lacks 0.85 bucket | Never trust global fine quantile |
| Shifted request mix | Raise FAST / lower SLOW | p95 and SLO good-ratio shift per contract |
| Boundary equality | Exact `0.3s` duration | Bucket `le=0.3` includes the request |
| Top bucket exceeded | Durations > highest finite `le` | Detect `+Inf` saturation rather than trusting clipped p99 |
| Multiple services | Add `payments` service | `sum by(service,le)` keeps services isolated |
| Histogram units | One exporter in ms, one in seconds | Reject aggregation; enforce unified units/schema |

### Missing/Stale Notation in `promtool` Fixtures

Per unit-testing docs:

```yaml
input_series:
  - series: 'test_counter_total{instance="a"}'
    values: '0+10x4 _x2 stale'
```

This is an **illustrative fragment inside a test group**, not a standalone runnable file. `_` represents a missing sample; `stale` injects a stale marker. In range queries, older samples inside the window remain visible until they slide out; verify both **instant queries** and window behavior.

### Binary-Compatible Native Histogram Tests

`promtool` supports native histogram fixture syntax along the lines of:

```text
{{schema:1 sum:... count:... z_bucket:... buckets:[...] offset:...}}
```

The `...` placeholders **illustrate format only**, not a runnable fixture. Native schemas define positive/negative/zero buckets, Counter reset hints, custom bounds, and math distinct from classic histograms. Build a **version-valid fixture per your Prometheus docs** when testing native histograms rather than mimicking them with classic `le` floats.

## 32. Multi-Window Tests and Multi-Version Quantile Comparisons

### PromQL at 1m, 5m, and 30m

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[1m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[30m])
  )
)
```

On long-running stable fixtures, these converge toward the same estimate. When traffic varies or a replica stops/restarts, shorter vs. longer windows **blend phases in different proportions**. No single window is “universally exact”; choose windows according to alert latency, SLO policy, and sample sufficiency for tail quantiles.

### Query API Checks Beyond Visual Charts

```bash
curl -fsSG \
  --data-urlencode 'query=service:lab_duration:p95_coarse_seconds' \
  'http://127.0.0.1:9090/api/v1/query'

curl -fsSG \
  --data-urlencode 'query=service:lab_duration:p95_fine_seconds' \
  'http://127.0.0.1:9090/api/v1/query'
```

An API success returning `result=[]` only means the expression matched **no current series**, never that `p95=0`. Likewise, `/-/ready` or `up{job="prometheus-self"}=1` does not verify that histogram sources A and B have valid samples.

### Pre-/Post-Upgrade Comparisons

When upgrading SDKs/exporters/Prometheus or migrating classic→native:

1. Preserve raw input fixtures and identical evaluation timestamps.
2. Confirm metric names, units, labelsets, and bucket boundaries/schemas.
3. Run `promtool test rules` against the target binary version.
4. Compare p50/p95/p99/mean/threshold ratios, recording absolute & relative errors.
5. Test HA aggregation, missing instances, Counter resets, and native histogram compatibility.
6. Never assume every delta is a regression when resolution intentionally changed—yet every shift must be **explainable**.

## 33. Designing Grafana Dashboards to Expose Wrong Quantiles

A dashboard showing only a single “p95 latency” panel misses critical failure modes. Include at least:

| Panel | Expression / Data | Purpose |
| --- | --- | --- |
| Service p50/p95/p99 | `histogram_quantile` over `sum(rate(bucket))` | Pooled quantile trends |
| Per-instance p95 | `histogram_quantile` keeping `instance,le` | Spot outlier replicas |
| SLO good-ratio | Bucket bound / `_count` | Exact fraction meeting latency target |
| Mean latency | `rate(_sum)/rate(_count)` | Cross-check average latency |
| Total request rate | `sum(rate(_count))` | Verify sample volume backing quantiles |
| Instances UP / expected | `up` + inventory | Detect missing sources |
| High-tail fraction | `_count - bucket{le="highest finite"}` | Spot observations overflowing buckets |
| Schema inventory | Version/bucket audits from canary | Spot mismatched bucket layouts |
| Counter reset / gap signals | `resets(_count[5m])`, source health | Catch process restarts and scrape gaps |
| Query info annotations | Query API warnings/info | Spot non-monotonic histogram repairs |

### Plotting Coarse vs. Fine p95 Together

In the lab, overlay both recording rules on one panel:

```promql
service:lab_duration:p95_coarse_seconds
```

```promql
service:lab_duration:p95_fine_seconds
```

Add a threshold marker at `0.9s`. Coarse tends to sit **above** the threshold while fine sits **below** it—matching fixture ground truth. Viewing only the coarse trace would trigger an unnecessary incident.

### Never Turn `NaN` / No Data into Zero by Default

Grafana allows mapping nulls to 0 or bridging gaps. Applying that to latency SLOs turns telemetry blackouts into a “perfect” flat zero line. Surface explicit **No data / source missing** indicators alongside coverage counts and deployment/restart annotations.

### Query Resolution and Panel Step

If recording rules evaluate every 30s while a panel uses a 5m step, 5-second fluctuations are smoothed over. Conversely, setting step=1s cannot invent sub-interval resolution from 15s scrapes. Whenever reporting a p95 shift, record **scrape interval, rule interval, query window, panel step, and evaluation timestamp**.

## 34. Practical SLO Alert Design from Histograms

### Avoid Relying Solely on Interpolated p95 for Threshold SLOs

SLO: **99% of checkout HTTP requests must finish ≤300ms over a defined window**.

With bucket `le="0.3"`, measure the error ratio directly:

```promql
1 -
(
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
)
```

In our lab, good-ratio is `0.14`, giving error-ratio `0.86`. On real traffic under a 99% SLO, that would be a severe violation. Keep its semantics distinct from the `p95 > 900ms` interpolation-error example.

### Watch Out for Multipliers and Thresholds

```yaml
groups:
  - name: checkout-latency-slo
    rules:
      - alert: CheckoutSlowRequestsExcessive
        expr: |
          (
            1 -
            (
              sum by (service) (
                rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
              )
              /
              sum by (service) (
                rate(lab_http_request_duration_seconds_count[5m])
              )
            )
          ) > 0.01
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout latency SLO exceeded for {{ $labels.service }}"
```

This is a **teaching example**, lacking a minimum request-rate guard, burn-rate windows, and routing metadata. On low-traffic services, a single slow request spikes the ratio; production SLO alerts need a traffic floor, multi-window burn-rate design, and coverage validation.

### Adding an Explicit Minimum Traffic Floor

Using logical `and`:

```promql
(
  1 -
  sum by (service) (
    rate(lab_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (service) (
    rate(lab_http_request_duration_seconds_count[5m])
  )
) > 0.01
and on (service)
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
) > 1
```

`1 request/s` is illustrative; tune from real baseline traffic and **never let a traffic floor mask metric loss**. Under zero traffic or no-data, the SLO alert stays silent while independent freshness and target-absence alerts fire.

### Common Mistakes That Break Histogram SLO Alerts

- Using `le="0.3"` when instance A emits it and instance B does not.
- Filtering differently (e.g., 2xx only) between numerator and denominator.
- Mixing millisecond and second durations.
- Dropping a high-volume replica, making error ratios look “healthier.”
- Summing `_bucket` before `rate`, hiding resets.
- Migrating to native histograms while leaving old `_bucket` queries untouched.
- Using `avg(p95)` or per-instance Summary quantiles for fleet alerts.
- Comparing mismatched time windows across numerator and denominator.

## 35. Bucket Resolution Cost and Cardinality Limits

One classic Histogram family emits **each finite bucket + `+Inf` + `_sum` + `_count`**. With `B` finite boundaries, that produces `B+3` time series **per label combination**, excluding extra `_created`/metadata series from certain exporters.

In our lab:

| Metric Family | Finite Buckets | +Inf | _sum | _count | Series/Replica |
| --- | ---: | ---: | ---: | ---: | ---: |
| Coarse | 3 | 1 | 1 | 1 | 6 |
| Fine | 4 | 1 | 1 | 1 | 7 |
| **Both families** | | | | | **13** |

Two replicas already produce **26 histogram series** for just one `service,replica,job,instance` combination, excluding the fixture Gauge and self metrics.

### Scaling to Production

Suppose 200 replicas × 20 routes × 5 status classes × 12 finite buckets:

\[
200\times20\times5\times(12+3)=300{,}000\ \text{series}
\]

for **a single histogram family** (assuming all label combinations populate). Adding just one more bucket across those dimensions adds:

\[
200\times20\times5=20{,}000\ \text{series}.
\]

Adding `user_id` or raw request paths as labels explodes cardinality faster and creates privacy risks. Higher resolution must align with **label budgets and SLO precision**, never arbitrary bucket proliferation.

### Choosing Buckets Around SLOs and the Tail

For a 300ms latency SLO, one illustrative layout is:

```text
0.05, 0.10, 0.20, 0.30, 0.35, 0.50, 0.85, 1.0, 2.0, +Inf
```

This layout is illustrative only. Bucket `0.30` enables exact **≤300ms ratios**; `0.35`/`0.50` sharpen near-threshold sensitivity; higher bounds cover tail shape. If real p99 routinely hits 20s, extend higher finite bounds to prevent `+Inf` clipping.

### A Criterion for Selecting Resolution

Define an **absolute error budget** matching business needs: if a dashboard requires p95 within ±25ms around 0.8s, a `0.7s`-wide coarse bucket cannot meet it. Adding `0.85` fixed our specific fixture, yet guaranteeing ±25ms across **arbitrary distributions** requires dense buckets throughout the target band—or evaluating native histograms with appropriate resolution.

## 36. Runbook When p95 Diverges Across Instances or Dashboards

### Symptom Lookup Table

| Symptom | Suspected Layer | First Check |
| --- | --- | --- |
| Fleet p95 drops sharply when replica B stops | Missing source coverage | `up` + expected inventory, `_count` rate |
| Per-instance p95 differs widely from fleet p95 | Traffic weights / normal variance | Check global bucket pooling query |
| Dashboard runs `avg(p95)` | Wrong aggregation | Switch to `histogram_quantile(sum(rate(bucket)))` |
| p95 swings wildly despite steady load | Sparse bucket near tail / low sample count | Bucket layout, request volume |
| Coarse p95 >900ms while fine p95 <900ms | Interpolation error | Ground-truth fixture, bucket bounds |
| `histogram_quantile` returns empty | Missing `le`, no series, insufficient `rate` samples | Raw bucket series, target health |
| Result is `NaN` | Zero count, missing `+Inf`, malformed histogram | Counts/coverage, query info annotations |
| Quantile caps at top finite bucket | Probability mass in `+Inf` | Tail fraction, top finite bound |
| Cumulative buckets decrease as `le` grows | Exporter/relabel/schema bug | Raw exposition, `le` inventory |
| `_count` disagrees with `+Inf` | Dropped bucket/count or inconsistent source | Compare per instance before aggregating |
| `_sum/_count` mean looks wrong | Unit mismatch, double count, bad data | Raw events, labels, Counter behavior |
| A/B p95 diverges post-rollout | Differing bucket schemas / library versions | Compare `le` sets per instance |
| Unit tests pass yet live query differs | Scrape jitter / staleness / traffic mix | Query timestamps, rates, target inventory |
| Native query returns no Histogram | Feature/storage/remote compatibility | Sample type, version, API warnings |
| p95 looks “good” after backend loses a shard | Partial responses / Store Gateway failure | Backend partial warnings/coverage |
| Recording rule updated yet dashboard looks stale | Rule path / datasource mismatch | `/api/v1/rules`, datasource config |
| p95 gaps appear after restarts | Counter resets, short range windows | `resets`, `up`, time windows |
| SLO good-ratio misbehaves at threshold | Missing exact boundary | `le` layout and units |
| Services split across label variants | Label identity drift | Metric names, labels, release diffs |
| Native p95 differs sharply from classic | Resolution / interpolation / model semantics | Ground truth + schema comparison |

### Step 1 — Identify Histogram Family and Data Type

Check metric name, units, labels, and whether samples are classic `_bucket` series or native histograms. Confirm both dashboards query the **exact same source, backend, and time range**. For remote backends, inspect warnings and partial-response flags.

### Step 2 — Check Source Availability

```promql
up{job="demo-hist"}
```

```promql
sum by (service) (
  rate(lab_http_request_duration_seconds_count[5m])
)
```

Compare active instance coverage and request volume against expected inventory. Never declare p95 “healthy” when major traffic replicas vanished.

### Step 3 — Check Bucket Monotonicity and Boundary Schemas

Inspect raw `/metrics` per instance, comparing `le` sets, `_count`/`+Inf`, sample rates, and units. If deployments use mismatched bucket schemas, stop reporting global p95 as an authoritative KPI until migration aligns them.

### Step 4 — Verify PromQL Order of Operations

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

Eliminate `avg` of instance p95s, summing Counters before `rate`, and dropped `le` labels. Use native histogram expressions when querying native samples.

### Step 5 — Compare Against Controlled Ground Truth

Use **synthetic fixtures** or authorized raw request durations from test/tracing systems. Specify the exact quantile definition (nearest rank, NumPy convention, etc.), sample count, window, percentiles, and error bounds.

### Step 6 — Separate Bucket Error from Data-Coverage Error

Fine buckets improving 959ms→818ms against truth 800ms demonstrates **bucket resolution error**. p95 shifting because replica B disappeared demonstrates a **coverage error**. Each requires a distinct fix—never try to “add buckets” to fix missing targets.

### Step 7 — Verify Rules, Alerts, and Regression Fixtures

Run `promtool test rules` for expected values alongside missing/stale/schema-drift cases; inspect `/api/v1/rules` and alert states. When CI passes yet production diverges, check real distributions, labels, query alignment, and backend behavior.

### Step 8 — Close With Measurable Calibration Decisions

Document ground truth, observed quantiles, bounds, source inventory, bucket schema/version, window, and SLO alert impact. Tune bucket resolution, traffic floors, and source monitoring, deploying **versioned** dashboard/rule updates rather than ad-hoc query tweaks to make graphs look prettier.

## 37. Testing Before SDK Upgrades, Native Migration, or Layout Changes

### Phase A — Inventory and Contract

1. List metric names, labels, units, and classic/native histogram families.
2. Audit histogram buckets across **every instance**, not a single exporter sample.
3. Record active series counts, ingestion rates, SLO thresholds, and backend/Prometheus versions.
4. Inventory dependent query windows, recording/alerting rules, and Grafana panels.
5. Prepare representative raw-event fixtures covering typical load, heavy tails, and failure cases.

### Phase B — Controlled Regression Tests

1. Run `promtool check config` / `check rules` and `test rules`.
2. Verify bucket monotonicity, `+Inf` vs. `_count`, and `_sum` vs. `_count`.
3. Benchmark p50/p95/p99 against exact fixture quantiles; compute absolute and relative error.
4. Test exact SLO boundary threshold fractions.
5. Test skewed A/B pooling (never averaging percentiles).
6. Inject Counter resets, missing/stale samples, and schema mismatches.

### Phase C — Staging / Rolling Rollout

When running old and new instrumentation side-by-side to verify parity, **keep metric names or tenants cleanly separated** to avoid double counting. Keep canary bucket layouts uniform within each pooled query group, or segment queries by version. Monitor head series, WAL/remote-write throughput, and query latency.

### Phase D — Production Verification

- Fleet and per-instance dashboards display source coverage.
- SLO good-fractions and alerts retain expected semantics.
- Metric units, sample types, and query engine compatibility verified.
- Rolling windows never mix incompatible bucket schemas silently.
- Query APIs show no spike in monotonicity-repair warnings/info annotations.
- Rollback plan ready in case SDK exports or backend ingestion misbehave.

### Phase E — Evidence Sign-Off

Document **measurement goals, acceptable accuracy bounds, test datasets, quantitative outputs, residual error sources, and cardinality/cost deltas**. A migration whose queries “don't throw errors” yet introduces a 150ms bias near an SLO boundary has not met measurement quality standards.

## 38. Histogram Testing Exercises with Answers

All values below are derived from the **synthetic fixture** in this lesson, not live machine runs. Unless stated otherwise, assume metrics are scraped and query windows hold sufficient samples.

### Exercise 1 — Cumulative vs. Disjoint Buckets?

A histogram reports `le=0.1: 30`, `le=0.3: 70`, `le=1.0: 100`. How many observations fall in `(0.1,0.3]`?

**Answer:** `70-30=40`. Buckets are cumulative; never add 30+70 to get total observations.

### Exercise 2 — `+Inf` and `_count`

A valid histogram counts 250 requests. What should `le="+Inf"` equal for the same histogram identity?

**Answer:** **250**, matching `_count=250`. Material differences point to exporter bugs, partial drops, schema/label mismatches, or misaligned query windows.

### Exercise 3 — Fixture Ground-Truth p95

A has 95 requests at `0.08s` and 5 at `0.80s`; B has 45 at `0.08s` and 855 at `0.80s`. What is the fleet nearest-rank p95?

**Answer:** `140` fast and `860` slow, totaling `1000`. Rank `ceil(0.95×1000)=950` falls in the slow group → **0.80s**.

### Exercise 4 — Calculating Coarse Histogram p95

The pooled coarse histogram reads cumulative 140 at `le=0.3` and 1000 at `le=1.0`. Compute p95 via linear interpolation.

**Answer:**

\[
0.3+\frac{950-140}{1000-140}(1.0-0.3)
\approx0.959302\ \mathrm{s}.
\]

It differs from `0.8s` because intra-bucket distribution resolution was lost.

### Exercise 5 — Calculating p95 After Adding Bucket `0.85`

With cumulative count 1000 at `le=0.85`, what is the estimated p95?

**Answer:**

\[
0.3+\frac{950-140}{1000-140}(0.85-0.3)
\approx0.818023\ \mathrm{s}.
\]

### Exercise 6 — Absolute and Relative Error

Coarse p95 estimate is 0.959302s against true p95 = 0.8s. Error margins?

**Answer:** Absolute error ≈ `0.159302s = 159.3ms`; relative error ≈ `19.9%`. That is **error in the observed latency value**, not “p95 is off by 19.9 percentile points.”

### Exercise 7 — Individual Replica p95s

Under coarse buckets, approximately what are A's and B's individual p95s?

**Answer:** A ≈ `0.1s`, B ≈ `0.96316s`. A has exactly 95% of observations ≤0.1s; B's rank 855 lands in bucket `(0.3,1.0]`.

### Exercise 8 — Averaging Per-Instance p95s

`avg(0.1,0.96316)≈0.53158s`. Is that fleet p95?

**Answer:** **No.** Percentiles are non-linear; averaging per-instance quantiles fails to reconstruct the pooled distribution. Fleet coarse p95 ≈ `0.9593s`.

### Exercise 9 — Weighted Average of Per-Instance p95s

With A at 10% traffic and B at 90%, what is the traffic-weighted average of coarse p95s, and is it fleet p95?

**Answer:** `0.1×0.1+0.9×0.96316≈0.87684s`, still **not** fleet p95. You must pool bucket observations/rates by volume before invoking `histogram_quantile`.

### Exercise 10 — Correct PromQL for Service-Wide Classic Histogram

Write the expression for fleet p95 of `lab_http_request_duration_seconds_bucket`.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(lab_http_request_duration_seconds_bucket[5m])
  )
)
```

### Exercise 11 — Why `rate` Before `sum`?

One replica restarts and resets its bucket Counters while another keeps climbing. Why must raw Counters not be summed before `rate`?

**Answer:** One replica's drop can be hidden by the other's growth; calling `rate` per Counter series first detects resets locally, and then `sum` combines bucket rates.

### Exercise 12 — Why Is `le` Required?

Does `sum by(service)(rate(metric_bucket[5m]))` followed by `histogram_quantile` work?

**Answer:** **Not for classic histograms**, because aggregating strips `le`, erasing the bucket upper bounds needed to reconstruct the distribution. Use `sum by(service,le)`.

### Exercise 13 — SLO Fraction ≤300ms

Fleet fixture has 140 requests ≤300ms out of 1000 requests. Good ratio?

**Answer:** `140/1000 = 0.14 = 14%`. Measure directly with `bucket{le="0.3"}` divided by `_count` over the same query window.

### Exercise 14 — 350ms Threshold with Coarse Buckets

Only boundaries 0.1, 0.3, 1.0 exist. Can you compute the exact percentage ≤350ms?

**Answer:** **Not** from the existing histogram. You must instrument `le="0.35"` or use an appropriately resolved source; interpolation only estimates and cannot yield an exact count.

### Exercise 15 — Global Mean Latency

The fixture has 140 requests at 0.08s and 860 at 0.80s. Mean?

**Answer:** `(140×0.08 + 860×0.80)/1000 = 0.6992s`. In PromQL, use `sum(rate(_sum))/sum(rate(_count))`, never averaged p95s.

### Exercise 16 — Top Finite Bucket and `+Inf`

The highest finite boundary is `le=1`, while p99 lands in `+Inf`. What can classic `histogram_quantile` return?

**Answer:** **1.0s**, the upper bound of the highest finite bucket, even though true p99 might be many seconds. Monitor probability mass beyond the highest finite bound and extend finite bounds intentionally.

### Exercise 17 — Missing `+Inf`

An exporter emits `le=0.1,0.3,1.0` without `+Inf`. Is that valid for computing quantiles?

**Answer:** **No**; classic `histogram_quantile` without `+Inf` returns `NaN`. Never fabricate `+Inf` synthetically via an ambiguous `sum`.

### Exercise 18 — Non-Monotonic Counts Across `le`

A histogram shows `le=0.1:100`, `le=0.3:90`. What must you inspect?

**Answer:** Cumulative counts are **broken** because they dropped as `le` increased. Prometheus applies small-tolerance repair and info annotations in some cases, yet you must fix the exporter, relabeling, or schema-mixing bug.

### Exercise 19 — No Data on `histogram_quantile`

`histogram_quantile` returns empty right after startup even though `/-/ready` returns HTTP 200. Does `p95=0`?

**Answer:** **No.** You may lack enough samples for `rate`, miss metric/bucket `le`, have targets DOWN, or have a bad selector. An empty vector differs from 0 or NaN.

### Exercise 20 — Does Every Extra Bucket Shrink Error?

Adding `le=10.0` when p95 stays in `(0.3,1.0]`. Must p95 become closer to truth?

**Answer:** **No.** That bucket does not split the interval containing p95, so interpolation stays virtually identical. Place buckets where SLOs and distribution mass sit.

### Exercise 21 — Cost of Adding a Bucket

Given 200 replicas × 20 routes × 5 status classes, roughly how many series does adding one classic bucket add?

**Answer:** `200×20×5 = 20,000 series` if all label combinations populate without filtering. Check capacity budgets before expanding bucket layouts.

### Exercise 22 — Total Series in One Histogram Family

A classic histogram has 12 finite buckets across 20,000 label combinations. Total series excluding special metadata?

**Answer:** Each combination produces 12 finite buckets + 1 `+Inf` + `_sum` + `_count` = **15 series**, totaling `20,000×15 = 300,000 series`.

### Exercise 23 — Single Instance Restart

Replica B restarts, dropping bucket Counters to 0. Which query helps inspect resets?

**Answer:**

```promql
resets(lab_http_request_duration_seconds_count{replica="b"}[10m])
```

Combine with `rate` **before `sum`**, target health, and restart events. Note `resets` can miss resets occurring between scrapes; zero detected resets never proves no restart happened.

### Exercise 24 — Losing a Heavy-Traffic Replica

B serves 90% of traffic and vanishes from discovery, causing service-wide dashboard p95 to fall. Can you claim latency improved?

**Answer:** **No.** Global quantiles now reflect only the **surviving subset**. Monitor expected replica inventory and throughput alongside p95.

### Exercise 25 — `[1m]` vs. `[30m]` Windows

Why can the same p95 query return different numbers under `[1m]` vs. `[30m]`?

**Answer:** Traffic mixes shift over time, resets/gaps affect subsets differently, and `rate` extrapolation spans differ. Choose windows by alert/SLO semantics and sample count rather than assuming `[1m]` is “more accurate.”

### Exercise 26 — Native Histogram PromQL

A native histogram metric is named `http_request_duration_seconds`. Write the per-service fleet p95 query.

**Answer:**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Omit `_bucket` and `le`; verify sample type, schema, and version support.

### Exercise 27 — Averaging Summary Quantiles Across Instances

A Summary emits `request_duration_seconds{quantile="0.95"}` on A and B. Does averaging them yield fleet p95?

**Answer:** **No.** Client-side Summary quantiles cannot be aggregated into global quantiles via averaging; switch to Histograms when fleet percentiles are needed.

### Exercise 28 — `promtool` Fixture Notation

With `interval: 1m`, what does `values: '0+95x10'` generate?

**Answer:** 11 samples from t=0 to t=10 minutes with values `0,95,190,...,950`, modeling a bucket Counter growing by 95/minute in deterministic tests.

### Exercise 29 — Expected Assertions in Unit Tests

For the coarse/fine fixture at `eval_time:10m`, what are the integer-millisecond assertions?

**Answer:** `round(1000*coarse_p95)=959`, `round(1000*fine_p95)=818`, and `round(100*good_ratio)=14`. Coarse alert >900ms fires after `for`, while the fine alert does not.

### Exercise 30 — Production Histogram Acceptance Plan

List at least 8 checks before changing Histogram instrumentation across replicas.

**Answer:** (1) align metric type/name/unit, (2) verify bucket layouts per replica, (3) enforce cumulative monotonicity + `+Inf`/`_count`, (4) establish ground-truth fixtures and quantile rules, (5) verify absolute/relative errors near SLOs, (6) ensure rate-before-sum with `le`, (7) test skewed A/B traffic and missing replicas, (8) test Counter resets, No Data, and native compatibility, (9) test rules/alerts in `promtool`, (10) measure cardinality/CPU/WAL/query impact, (11) prepare canary/rollback and guard against mixed schemas, (12) plot source coverage alongside p95 on dashboards.

## 39. Histogram Testing Checklist Before Trusting Results

### A. Metric Contract, Schema, and Ground Truth

- [ ] Distinguished classic Histogram, native Histogram, and Summary; never confused quantile samples with bucket samples.
- [ ] Metric name, unit (`seconds` vs. `milliseconds`), HELP/TYPE, and label schema unified across instances.
- [ ] Authorized **raw ground-truth fixture** or independent measurement method established.
- [ ] p95/p99 truth definition stated explicitly: nearest rank, interpolation convention, time window, and event population.
- [ ] Clear understanding of which events each histogram covers; never sum two histogram families recording the same traffic.
- [ ] Zero PII, user IDs, or request IDs in labels.
- [ ] Per-instance requests/series measured rather than assuming identical traffic per replica.
- [ ] Independent expected instances/targets inventory in place, not relying solely on remaining `up` series.
- [ ] Labels (`service,cluster,instance/replica`) cleanly identify sources and aggregation scope.
- [ ] Raw traffic counts monitored alongside percentiles; p95 alone never proves fleet coverage.

### B. Classic Histogram Invariants

- [ ] `_bucket` counts remain **cumulative** across `le`, non-decreasing as upper bounds grow.
- [ ] `+Inf` bucket exists and agrees with `_count`.
- [ ] `_sum` and `_count` share source identity and matching units.
- [ ] Metric relabeling or filters never strip `le`.
- [ ] Dropping `instance`/`replica` never creates duplicate `__name__+labels` series.
- [ ] Bucket boundary sets stay **identical** across pooled replicas.
- [ ] Boundary `0.3s` strictly counts every duration ≤0.3s, including exact boundary hits.
- [ ] Tail fraction monitored whenever finite bounds cannot cover all observations.
- [ ] Clipped p99 at highest finite bound never trusted blindly when mass overflows into `+Inf`.
- [ ] Mixed-schema rollouts use strict canary/rollback controls or segmented queries.

### C. PromQL Quantiles and Supporting Statistics

- [ ] `rate(...[range])` or `increase` runs **per Counter series before `sum`**.
- [ ] Classic query uses `histogram_quantile(φ,sum by(service,le)(rate(..._bucket[5m])))`.
- [ ] Native query uses native samples/aggregations directly without forcing `le` floats.
- [ ] Never averages or weighted-averages per-instance p95s as global p95.
- [ ] Per-instance p95 plotted alongside fleet p95 to spot source mix anomalies.
- [ ] Mean cross-checked with `rate(_sum)/rate(_count)` where sum semantics apply.
- [ ] Ratio `bucket{le="SLO"} / _count` measured directly when SLO matches a bucket bound.
- [ ] Cumulative buckets never summed as disjoint bins.
- [ ] Quantile value error kept distinct from percentile-rank and request-percentage error.
- [ ] Error budgets specified in **seconds/milliseconds**, not vague claims of “95% p95 accuracy.”
- [ ] Query windows, evaluation timestamps, Grafana steps, and rule intervals documented.
- [ ] NaN, ±Inf, empty vectors, zero traffic, and stale series distinguished clearly.
- [ ] `histogram_quantile` info annotations audited for monotonicity fixes.

### D. Test Fixtures and Regression Suite

- [ ] Fixture covers A=100 requests, B=900; total 140 fast (0.08s) and 860 slow (0.80s).
- [ ] Global exact nearest-rank p95 verified at **0.80s**.
- [ ] Coarse estimator ≈**0.959302s** (≈**159ms** error).
- [ ] Fine estimator ≈**0.818023s** (≈**18ms** error).
- [ ] Threshold fraction ≤0.3s equals **140/1000 = 14%** across both families.
- [ ] `_sum/_count` mean equals **0.6992s**.
- [ ] Per-instance coarse p95s A≈0.1s, B≈0.963s, unweighted avg≈0.532s verified.
- [ ] `promtool test rules` covers rounded milliseconds 959/818 and 14% good ratio.
- [ ] Negative tests cover missing `+Inf`, non-monotonic buckets, zero counts, and missing samples.
- [ ] Label collisions, schema mismatches, and Counter resets tested.
- [ ] A-only / missing-B scenarios verified without mistaking dropped p95 for speedup.
- [ ] Native histogram schema/resolution tests added when supported end-to-end.
- [ ] Acceptance tolerances defined upfront, never tweaked to mask failures.
- [ ] CI runs `promtool` pinned to **target server version** with regression suites kept across upgrades.

### E. Docker Compose Lab

- [ ] `docker compose config` and `promtool check config/rules` pass.
- [ ] Python exporter uses stdlib only and emits strictly **synthetic data**.
- [ ] `demo-a` reports `lab_fixture_requests_per_burst=100` and `demo-b` reports `900`.
- [ ] Both `up{job="demo-hist"}=1` targets come UP post-startup.
- [ ] `_bucket/_count/_sum` match profiles A/B and climb monotonically.
- [ ] `lab_http_request_duration_seconds` exposes coarse buckets.
- [ ] `lab_http_request_duration_fine_seconds` includes `0.85`.
- [ ] Expected series and recording rules appear via Prometheus Query API.
- [ ] `service:lab_duration:p95_coarse_seconds` exceeds 0.9 in steady state.
- [ ] `service:lab_duration:p95_fine_seconds` stays under 0.9 in steady state.
- [ ] Coarse alert fires after `for` while fine alert stays quiet against true 0.8s p95.
- [ ] `promtool test rules /etc/prometheus/histogram.test.yml` verified in learner environment when checking runtime.
- [ ] Stopping `demo-b` alters `up`/coverage and results are not labeled full-fleet.
- [ ] Lab binds Prometheus to loopback only with no public endpoints or real data.
- [ ] No destructive commands touch non-lab TSDBs or volumes.

### F. Production SLOs and Operations

- [ ] SLO boundaries instrumented directly as buckets where exact fractions matter.
- [ ] Request-rate floor and coverage checks paired with latency-ratio alerts.
- [ ] Coarse-bucket p95 estimates never cited as exact proof in SLA reviews.
- [ ] Dashboards and alerts track source loss and partial responses independently from p95.
- [ ] Latency units unified across exporters, SDKs, Collectors, and backends.
- [ ] End-to-end native histogram ingestion/query verified across Prometheus → remote storage.
- [ ] Deployments monitor metric names, types, and schemas to block mixed distributions.
- [ ] TSDB head series, WAL, and remote-write overhead measured before adding buckets.
- [ ] Label cardinality kept bounded without leaking privacy to debug quantiles.
- [ ] Statistical variance and minimum sample volumes defined for low-traffic p95/p99.
- [ ] Recording and alerting SLO rules backed by `promtool` unit tests, not syntax checks alone.
- [ ] Canary and rollback plans document owner, release version, and test evidence.
- [ ] Incident postmortems isolate source, aggregation, resolution, reset, and missing-data causes.
- [ ] Missing data never collapsed to 0ms, and partial subsets never reported as global quantiles.
- [ ] Regression tests use synthetic fixtures without dumping user data or raw traces into CI logs.

## 40. Official References, Lab Teardown, and Conclusion

### Prometheus Resources on Histograms and PromQL

- **Prometheus — Histograms and summaries:** https://prometheus.io/docs/practices/histograms/ — distributions, aggregation, SLO/Apdex, quantile interpolation, and accuracy trade-offs; includes version-specific native histogram notes.
- **Prometheus — `histogram_quantile` and Histogram Functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile — classic/native samples, `le`, interpolation, `+Inf` handling, NaN, monotonicity repair, and info annotations.
- **Prometheus — `histogram_fraction`:** https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_fraction — computing fractions on native samples and boundary interpolation notes.
- **Prometheus — Histogram metric type:** https://prometheus.io/docs/concepts/metric_types/#histogram — `_bucket/_sum/_count` structure and semantics.
- **Prometheus — Native Histograms specification:** https://prometheus.io/docs/specs/native_histograms/ — schemas, zero buckets, interoperability, and serialization.
- **Prometheus — Querying Basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — range vectors, samples/staleness, and native histogram semantics.
- **Prometheus — Instrumentation Best Practices:** https://prometheus.io/docs/practices/instrumentation/ — metric type, unit, and label conventions.
- **Prometheus — Metric and Label Naming:** https://prometheus.io/docs/practices/naming/ — units, cardinality, and labels.

### Resources on Rule Testing and Synthetic Fixtures

- **Unit testing for rules — `promtool test rules`:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/ — `input_series`, `values`, `eval_time`, `promql_expr_test`, and `alert_rule_test`.
- **Prometheus Configuration — `rule_files`, scrape jobs:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Recording Rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Alerting Rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus HTTP API — Query/Query Range, warnings/info annotations:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Prometheus Storage/TSDB:** https://prometheus.io/docs/prometheus/latest/storage/
- **Remote Write Specification:** https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/ — verify native histogram/metadata/receiver compatibility per version.

### Resources on Dashboards and Alert Verification

- **Grafana Prometheus Data Source:** https://grafana.com/docs/grafana/latest/datasources/prometheus/
- **Grafana Prometheus template variables:** https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- **Grafana Alerting fundamentals:** https://grafana.com/docs/grafana/latest/alerting/fundamentals/

### Version and Accuracy Caveats

Prometheus `latest` docs may describe native histograms or newer functions absent from your deployed binary or backend. Safe practice:

1. Record exact Prometheus, SDK, exporter, OpenTelemetry Collector, and remote backend **versions/digests** before comparing numbers.
2. Match `promtool` version to the live server, especially for native histogram tests.
3. For classic histograms, enforce **identical bucket schemas across instances** and retain `le` during aggregation.
4. For native histograms, verify schema, interpolation, resolution, and end-to-end ingest/remote-write/query support.
5. For Summary quantiles, **never aggregate quantiles** like Counter buckets.
6. Specify **error bounds in seconds/ms** alongside quantile truth definitions; avoid “p95 ±5%” claims.
7. Under `rate(...[5m])`, live scrape cadence and jitter shift numbers slightly compared to deterministic unit fixtures.
8. In negative tests with `stale`/missing/NaN, never hide No Data behind Grafana null-to-zero transforms.

### Tearing Down the Lab Cleanly

Inside `prometheus-histogram-testing-lab`:

```bash
docker compose down
```

This stops and removes containers/networks while **preserving the `prometheus-data` named volume** by default. To start fresh, use a new Compose project name or remove **strictly lab-owned verified volumes**. Never delete production or shared TSDB/WAL volumes. This demo handles synthetic data only without external notifications, HA checks, or production durability tests.

### 10 Principles to Remember

1. **Classic Histogram buckets are cumulative**: every `le` bucket includes all observations ≤ its upper bound.
2. **`_bucket{le="+Inf"}` and `_count`** must match; `_sum/_count` gives the mean, not p95.
3. **`rate` Counters per instance first, `sum by(service,le)`, then `histogram_quantile`** for classic histograms.
4. **Never average per-instance p95 or Summary quantiles for fleet p95**: request volume weights the pooled distribution.
5. **Histogram p95 is an interpolated estimate**: error depends on bucket width and intra-bucket spread, not a fixed universal percentage.
6. **Aligning a bucket bound with your SLO** yields exact compliant request fractions directly rather than inferring from percentiles.
7. **Coarse histograms trigger false-positive or false-negative alerts** when estimated p95 sits near thresholds.
8. **Missing replicas, Counter resets, mixed schemas, staleness, and partial responses** can fabricate rosy or misleading p95s.
9. **`promtool test rules` tests rules/fixtures deterministically**, while live labs verify source coverage and scrape timing.
10. **Native histograms differ from classic** in sample structure and interpolation; balance resolution/cost against accuracy goals and backend support.

### Final Fixture Summary Table

| Check | Theoretical Value from Synthetic Fixture |
| --- | ---: |
| Total requests / cycle | 1,000 |
| Requests ≤300ms | 140 |
| Good ratio (≤300ms) | 14% |
| Mean duration | 0.6992s |
| Exact nearest-rank p95 | **0.8000s** |
| Coarse estimated p95 | ≈**0.9593s** |
| Fine estimated p95 | ≈**0.8180s** |
| Coarse absolute error | ≈**159ms** |
| Fine absolute error | ≈**18ms** |
| Coarse A p95 estimate | ≈0.1000s |
| Coarse B p95 estimate | ≈0.9632s |
| Average of A/B p95s (invalid as fleet p95) | ≈0.5316s |

**Conclusion:** **Testing histograms, error margins, and multi-instance aggregation** goes far beyond writing a working `histogram_quantile(0.95, ...)` query. Reliable latency observability demands **consistent types and units, valid cumulative buckets, uniform schemas across replicas, `rate` before `sum`, sufficient traffic, and full source coverage**, backed by **ground-truth fixtures and explicit error budgets**. Our A/B fixture shows the exact same **800ms** true p95 yielding **959ms** with coarse buckets and **818ms** with one finer boundary—while averaging replica p95s yields numbers meaningless for the fleet. In production, pair **percentiles with exact SLO threshold ratios, sample counts, source availability, classic/native compatibility checks, CI `promtool test rules`, canary rollouts, and runbooks** so neither an instrumentation change nor a lost replica turns a misleading green dashboard into an operational blind spot.
