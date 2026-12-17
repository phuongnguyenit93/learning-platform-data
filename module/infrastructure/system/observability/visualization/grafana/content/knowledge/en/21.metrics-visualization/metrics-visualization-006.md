# Displaying Histograms with Matching Bucket Structures

## 1. Why Are Histograms Easy to Make Look Right Yet Semantically Wrong?

A dashboard monitoring service `checkout` has a panel displaying **HTTP request latency**. On-call responders want to know:

- Do most requests finish within 100 ms or 300 ms?
- Did a "long tail" appear in the latency distribution after a deployment?
- When errors spiked, how did the number of requests across **latency intervals** shift?
- Did p95 increase during a period because the entire distribution shifted, or because of a small group of extremely slow requests?

There are multiple ways to bring distribution data into Grafana:

1. Use the **Histogram visualization** to bin **individual numeric observations**.
2. Use a **Prometheus classic histogram**, where the application emits **cumulative counters** labeled with `le`.
3. Use a **Heatmap** to inspect a distribution across **two dimensions: time × value interval**.
4. Use **Time series** to plot numbers derived from histograms such as p95, mean, or request rate.

These charts are not interchangeable without changing the underlying data shape. A common mistake is feeding cumulative `*_bucket` values into a Histogram panel as if they were raw samples, or treating cumulative `le="0.3"` values as requests **only** between 100–300 ms. The dashboard still displays colorful bars, yet the conclusions are wrong.

This lesson belongs to the **Metrics Visualization** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; combining **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to investigate incidents.

### Learning Objectives

After this lesson, learners can:

- Distinguish **raw samples**, **histogram buckets**, **cumulative buckets**, and **non-cumulative buckets**.
- Read classic histogram `le` values accurately, including `+Inf` and total observation count.
- Convert a set of cumulative buckets into per-interval counts, verifying totals and percentages.
- Design consistent buckets across matching metrics, units, services, environments, and time windows.
- Choose **Histogram** or **Heatmap** appropriately without collapsing a distribution to a single p95 line and calling it a histogram.
- Use PromQL `rate`, `increase`, `histogram_quantile`, `histogram_count`, and `histogram_sum` in the right context.
- Recognize how **classic histograms** differ from Prometheus **native histograms**.
- Handle presentation effectively when a bucket is too wide/narrow, sample size is low, colors saturate, or timestamps misalign.
- Verify dashboards via Table/Explore/Panel inspect before trusting a heatmap and incident conclusions.
- Link latency distributions to Loki logs and Tempo traces without inferring causation solely from chart shape.

> **Core rule:** A histogram is meaningful only when **every bar/cell** maps to the **correct value interval, unit, sample count, and time window**. Semantically broken buckets cannot be fixed by changing colors, thresholds, or legend names.

## 2. What Questions Does a Histogram Answer?

A **histogram** partitions a numeric range into **contiguous intervals (bins/buckets)**, then records the **frequency** or count of observations falling into each interval. For non-negative latency, for example:

| Latency interval | Requests |
| --- | ---: |
| `[0, 0.1]` seconds | 40 |
| `(0.1, 0.3]` seconds | 35 |
| `(0.3, 1.0]` seconds | 20 |
| `(1.0, +Inf)` seconds | 5 |
| **Total** | **100** |

Out of 100 requests:

- 40 requests took at most 0.1 s.
- 35 requests took more than 0.1 s and at most 0.3 s.
- 20 requests took more than 0.3 s and at most 1.0 s.
- 5 requests took longer than 1.0 s.

This is a **non-cumulative** histogram: each request is counted **exactly once** in one interval.

### 2.1. Question Types

| Question | Useful measurement / chart |
| --- | --- |
| "How many requests fell into each latency interval over 5 minutes?" | Histogram buckets per interval or Table |
| "How did the latency distribution evolve over 6 hours?" | Time × latency bucket Heatmap |
| "When did p95 increase?" | Time series of `histogram_quantile` |
| "How many total requests occurred?" | Increase of `_count` / `+Inf` in the window |
| "How many requests exceeded 1 s?" | Total minus cumulative bucket `le="1"` |
| "Which interval holds the largest share?" | Per-interval counts or properly computed percentages |
| "Which step made a specific request slow?" | Logs/traces, not histograms alone |

### 2.2. Histograms Do Not Show Individual Requests

Once 100 requests are grouped into four bins, you cannot tell **the exact latency of any individual request** from the chart alone. Two different sample sets can yield identical bucket counts. Viewing specific requests or traces requires complete logs/tracing if collected and still within retention.

### 2.3. Histogram Panels and Heatmaps Have Different Axis Structures

- **Histogram panel:** X-axis is **value intervals** (e.g., seconds), Y-axis is typically **count/frequency**. One chart represents the distribution of a set of points in the queried dataset.
- **Heatmap:** X-axis is **time**, Y-axis is **value intervals**, and cell color represents count/density. It answers how a distribution shifts over time.
- **p95 Time series:** X-axis is time, Y-axis is a single p95 value, with **no visibility into all buckets on the plot**.

## 3. Reading Prometheus Classic Histogram Data

A classic histogram typically consists of three metric families:

- `http_request_duration_seconds_bucket{le="..."}`: cumulative counters per **upper bound**.
- `http_request_duration_seconds_sum`: sum of observed latencies, usually in seconds.
- `http_request_duration_seconds_count`: total number of observations.

`http_request_duration_seconds` is an illustrative name; real environments may use `http_server_request_duration_seconds`, `http_request_duration_seconds`, or something else. Never assume existence from the example name.

### 3.1. `le` Means "Less Than or Equal"

A classic histogram carries label `le` (*less than or equal*): bucket `le="0.3"` counts **all observations with latency ≤ 0.3 s**.

Suppose the counters increased in an observation window as follows:

| `le` | **Cumulative** requests ≤ `le` |
| --- | ---: |
| `0.1` | 40 |
| `0.3` | 75 |
| `1` | 95 |
| `+Inf` | 100 |

These are not four disjoint groups. Bucket `le="0.3"` **includes the 40 requests** already counted in `le="0.1"`. Bucket `le="+Inf"` includes **all 100**.

### 3.2. Converting Cumulative Counts to Individual Intervals

With ascending boundaries $b_1 < b_2 < \ldots < b_n$, let $C_i$ be the observations ≤ $b_i$. The observations inside interval $i$ are:

\[
\begin{aligned}
H_1 &= C_1,\\
H_i &= C_i - C_{i-1}\quad (i>1).
\end{aligned}
\]

In the example:

\[
H_1=40,\quad H_2=75-40=35,\quad
H_3=95-75=20,\quad H_4=100-95=5.
\]

Check:

\[
40+35+20+5=100=C_{+\mathrm{Inf}}.
\]

If latency/quantity could be negative (e.g., a histogram for another measurement), the first interval should be understood as $(-\mathrm{Inf}, b_1]$, not automatically `[0, b_1]`. Typical latencies are **non-negative**, so the lesson's example starts at 0.

### 3.3. The Mistake That Inflates the Total to 310%

Summing the column `40 + 75 + 95 + 100 = 310` and concluding there were 310 requests **double-counts** observations across upper buckets. The true total is 100 requests, as given by `+Inf`/`_count`; the non-cumulative intervals also sum to 100.

### 3.4. A Lower Bucket Is Not Automatically a "Small" Data Row

`le="0.1"` may arrive as a labeled series/field from Prometheus; when plotted in Grafana, it does not automatically become a "0–100 ms" bin unless the query, plugin, or transform explicitly handles bucket conversion. **Seeing `le` in a legend does not prove the data was converted into per-interval frequencies.**

## 4. Bucket Structures Must Match Across Series

To compare distributions between `checkout` and `payment`, they must share:

- **Quantity:** request latency, not mixed with response size.
- **Unit:** seconds or milliseconds, never mixing scales.
- **Bucket boundaries:** identical `le` sequence, e.g., `0.1, 0.3, 1, +Inf`.
- **Recording rules:** request start/end points, included/excluded routes, sampling.
- **Label scope:** `service`, `environment`, `route`, `status`, etc. interpreted consistently.
- **Time window/step:** identical aggregation intervals when compared on a Heatmap.

### 4.1. Two Different Bucket Sequences Cannot Be Blindly Summed

Service `checkout` uses:

```text
le = 0.1, 0.3, 1.0, +Inf
```

Service `payment` uses:

```text
le = 0.2, 0.5, 1.0, +Inf
```

If `sum by(le)(rate(..._bucket[5m]))` merges both services, the output mixes disparate `le` bounds: `0.1` has only `checkout`, `0.2` has only `payment`, etc. That sequence **is no longer a cumulative distribution of a single population**. For instance, `C(0.2) < C(0.1)` can occur because the buckets come from different underlying sources.

Consequences:

- Subtracting $C_i - C_{i-1}$ loses meaning.
- `histogram_quantile` may produce unreliable estimates or trigger internal monotonicity adjustments in Prometheus.
- Heatmaps may display uneven cells or excessive `le` rows.

**Standard fix:** standardize buckets in instrumentation/histogram config; compare only groups with compatible schemas; or use a verified source-level conversion/alignment method. Never use a "rename field" transform to fabricate boundaries that were never measured.

### 4.2. When Can You Aggregate?

If instances share the exact metric, unit, and bucket schema, aggregate along matching `le`:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

The output is **cumulative rates per boundary** across instances, not yet necessarily per-interval frequencies. Check how the Heatmap converts data, especially whether the data source already converts to non-cumulative buckets.

### 4.3. Different Labels Can Still Distort Totals

When merging two routes:

- Route `/checkout` has 100 requests in 5 minutes.
- Route `/health` has 10,000 requests in 5 minutes.

The combined histogram is dominated by `/health`. If the question is checkout business latency, filter by route or group by route appropriately. A visually "clean" heatmap can still depict the **wrong population**.

## 5. Choosing Bucket Boundaries Aligned with SLOs

Bucket structure should derive from the **unit and decision thresholds**, not purely visual preferences.

Suppose the SLO is: "95% of requests under 300 ms." You might consider boundaries:

```text
0.05, 0.10, 0.20, 0.30, 0.50, 1.00, 2.50, +Inf  (seconds)
```

This is an illustrative choice. Each system has distinct traffic, latency profile, and SLOs.

### 5.1. Why Place a Bucket at Critical Thresholds?

If you only have `le=0.1` and `le=1`, a p95 falling between 100 and 1,000 ms is interpolated across a very wide span; you cannot accurately determine "95% under 300 ms" from that layout.

Having `le="0.3"` directly reveals **the fraction of requests ≤ 300 ms** by dividing that bucket's gain by total `_count` gain over the same window.

### 5.2. Bucket Structure Too Sparse

If 99% of requests finish under 1 s yet all finite buckets sit below 0.1 s and then jump to 10 s, the heatmap obscures the dominant part of the distribution, and quantiles interpolate over a huge gap.

### 5.3. Bucket Structure Too Dense

Every `le` value creates an extra time series in a classic histogram. Multiplied by `service, instance, route, status, environment`, series count can explode, increasing collection/storage/query cost and hurting rendering.

**Do not** add hundreds of buckets just to get a smooth gradient on a dashboard. Decision points/SLOs and required precision dictate the schema.

### 5.4. Check Upper and Lower Bounds

- The final `+Inf` bucket must exist in classic histograms.
- If observations pile mostly into `+Inf` beyond the largest finite bucket, viewers only know "slower than the top bound".
- If observations are 0 or tiny, include sufficient resolution near 0.
- Whether measuring bytes or seconds, all `le` bounds must use consistent units.
- Never reuse a latency bucket schema for response byte sizes just because the numbers look similar.

## 6. Cumulative Counters Over Time: Why Use `rate` or `increase`?

Classic histogram `*_bucket` series are **counters** accumulating across process lifetime, not automatically scoped to the dashboard range.

Suppose `le="0.3"`:

| Time | `_bucket{le="0.3"}` counter value |
| --- | ---: |
| 14:00 | 12,000 |
| 14:05 | 12,075 |

The value rose by 75 over 5 minutes (assuming no resets). To make this usable on real dashboards, Prometheus provides:

- `rate(metric[5m])`: **average per-second** counter increase over the window, handling resets/extrapolation.
- `increase(metric[5m])`: **estimated total increase** in the window, which may be fractional due to extrapolation.

### 6.1. When You Want Requests/s per Bucket

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Each value is the **cumulative rate of observations ≤ `le`**, not the per-interval count, unless the data source already transformed it.

### 6.2. When You Want Estimated Requests in 5 Minutes

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

The output represents the estimated 5-minute increase of each cumulative counter. With an **Instant query**, this is a distribution snapshot for the 5 minutes ending at evaluation time.

If run as a Range query at a 1-minute step, the 5-minute windows **overlap**. Summing Range query columns does not yield unique request counts across the entire period.

### 6.3. Counter Resets Must Be Handled Before Summing

An instance restart resets counters to 0. Taking raw end-minus-start deltas can produce negative counts. Prometheus recommends applying `rate()` or `increase()` to **each counter series first**, then `sum`.

**Avoid:**

```promql
rate(
  sum by (le) (
    http_request_duration_seconds_bucket{service="checkout"}
  )[5m:]
)
```

This can mask individual instance resets inside the summed series and is harder to verify. This is strictly an anti-pattern example, not production query guidance.

**Prefer:**

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout"
    }[5m]
  )
)
```

### 6.4. Heatmap Units

If the query uses `rate`, cell magnitude is **observations/s** over an averaging window, not "request count". If using `increase`, cell magnitude is **estimated observations per window**.

State this clearly in panel title/description: `Latency distribution — request rate (5m)` differs from `Latency distribution — request count in 5m`.

## 7. Cumulative Buckets vs. Non-Cumulative Buckets: Mandatory Reconciliation

At 14:05, `increase(_bucket[5m])` yields:

| `le` bound (s) | Cumulative requests | Non-cumulative requests in interval |
| --- | ---: | ---: |
| `0.1` | 40 | 40 |
| `0.3` | 75 | 35 |
| `1` | 95 | 20 |
| `+Inf` | 100 | 5 |

With this data, the **intended Heatmap** has four Y-axis cells corresponding to the four intervals; color intensity should reflect **40, 35, 20, 5**, **not** 40, 75, 95, 100 if the goal is per-bucket counts.

### 7.1. Check Who Converted Cumulative → Non-Cumulative

Depending on Grafana version, Prometheus data source query editor, and **`Format = Heatmap`**, the plugin/Heatmap may automatically convert `le` buckets from cumulative to interval counts. Never blindly subtract buckets manually and also enable automatic conversion, because **subtracting twice** corrupts the data.

Verification workflow:

1. Open Explore/Table to inspect PromQL output **before transforms**.
2. Confirm whether each `le` value is cumulative or already converted by the plugin.
3. Check the Prometheus query's **Format** option and Heatmap's **Data format / Calculate from data**.
4. Using a single timestamp like the small example, verify cell values match **40–35–20–5**.
5. If output shows 40–75–95–100, do not label it interval counts.
6. If output already shows interval counts, **do not subtract again**.

### 7.2. Monotonicity Check

For the same label set, timestamp, window, and ascending bounds:

\[
0 \le C_1 \le C_2 \le \cdots \le C_{+\mathrm{Inf}}.
\]

If cumulative values decrease as `le` grows, check for:

- Different bucket schemas merged during aggregation.
- Missing series or changing labels.
- Misaligned windows/timestamps.
- Low sample count, extrapolation artifacts, or faulty transforms.
- Exporter violating histogram semantics.

Do not blindly clamp every negative difference to 0 and publish the chart; find the root cause first. In pipelines converting to interval counts, clamping is justified only when verified as minor floating-point rounding noise.

### 7.3. Verify Total Against `+Inf` or `_count`

In a well-formed classic histogram, `+Inf` means total observations and matches `_count` under identical aggregation and range.

```promql
sum(
  increase(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Compare against `le="+Inf"` for the same time/window. Large discrepancies indicate missing series, mismatched filters, resets, labels, or metric family bugs. Do not compare only rounded display numbers.

## 8. Grafana Histogram Panel: When Input Is Raw Sample Values

Grafana's **Histogram visualization** bins **individual numeric input values** and counts frequencies. This is fundamentally different from **Prometheus pre-aggregated cumulative buckets**.

### 8.1. Illustrative Raw Dataset

Suppose a SQL/CSV/lab source provides latency **one row per request**:

| `request_id` | `latency_seconds` |
| --- | ---: |
| r-01 | 0.04 |
| r-02 | 0.06 |
| r-03 | 0.08 |
| r-04 | 0.14 |
| r-05 | 0.25 |
| r-06 | 0.41 |
| r-07 | 1.20 |

The Histogram panel lets you configure **bucket size**, **bucket count**, **bucket offset**, or equivalent binning options depending on version. With appropriate bins, it counts how many rows fall into each range.

Here each row is an observed request. If the source is actually **sampled logs/traces**, this distribution represents only the **recorded/sampled subset**, not full traffic.

### 8.2. Why Not Feed `_bucket` into a Histogram Panel as Raw Values?

If Prometheus returns four cumulative rate values for `le=0.1, 0.3, 1, +Inf`, the Histogram panel bins **those four rate numbers** as if they were four observations. That yields a distribution of **counter/rate numbers**, not **request latencies**.

**Selection rule:** The auto-binning Histogram panel fits raw numerical observations or clear numeric sample sets; Prometheus prebucketed histograms require proper bucket-aware handling (typically Heatmap or dedicated formatting/transformations).

### 8.3. Risk with Time Series Samples

If a Histogram panel receives one **RPS** value per minute, it plots the **distribution of RPS across time samples**, not the distribution of HTTP requests. If it receives a per-minute **p95 latency** curve, it plots the **distribution of p95 points**, not the latency of all requests.

Panel titles must be honest: `Distribution of sampled RPS` differs from `HTTP request latency distribution`.

### 8.4. Comparing Bucket Sizes Between Two Panels

If panel A uses 100 ms bins and panel B uses 500 ms bins, bar heights cannot be compared directly to claim traffic or latency differences. When comparing multiple services, keep bucket boundaries and count/density normalization identical.

## 9. Heatmap: Time × Bucket × Density

**Heatmap visualization** reveals how a distribution shifts over time:

- **X-axis:** time points or intervals.
- **Y-axis:** measured value buckets (e.g., latency seconds).
- **Color:** observations, rate, or density in each cell, depending on query/data format.

### 9.1. Matrix Illustration

Suppose each column is a 5-minute window and each row is a bucket:

| Latency bucket | 14:00–14:05 | 14:05–14:10 | 14:10–14:15 |
| --- | ---: | ---: | ---: |
| `> 1.0s` | 5 | 12 | 3 |
| `0.3–1.0s` | 20 | 28 | 10 |
| `0.1–0.3s` | 35 | 40 | 32 |
| `≤ 0.1s` | 40 | 20 | 55 |
| **Total** | **100** | **100** | **100** |

If the Heatmap plots per-bucket counts, darker/brighter cells reflect the chosen **count level**. When three windows have different total traffic, also consider **per-column percentages** to distinguish traffic growth from a distribution shift. Do not mistake higher cell counts for latency degradation if total traffic also jumped.

### 9.2. Distinguishing Input Modes

Across Grafana versions, Heatmaps support either **computing buckets from raw time series data** or consuming **pre-bucketed time series data** prepared by the query. Option names such as **Calculate from data**, **Data format**, and **Format = Heatmap** vary by Grafana, data source, and plugin version.

Before creating the panel, establish:

- Is input **raw values** for Grafana to bin?
- Is input **cumulative buckets** needing conversion to interval counts?
- Is input **precomputed non-cumulative bucket counts/rates**?
- Is input **native histogram samples** supported by the data source/plugin?
- Does output have Time, bucket boundaries, and Value fields matching visualization requirements?

If unsure, check **Table view / Panel inspect** first. Never process three distinct input shapes with the same default settings.

### 9.3. Color Is Not a Unit

Heatmaps support different color schemes and scales. The panel must state **what color represents**: request count, requests/s, column percentage, or density.

If the query uses `rate()`, do not label the legend "Requests" without `/s`. If displaying percentages, compute the denominator per window accurately and verify all interval percentages in a column sum to roughly 100%.

### 9.4. Reading Bright Bands Along the Y-Axis

If the bright band drifts upward from `≤0.1 s` toward `0.3–1.0 s` while total requests stay steady, the latency distribution is likely slowing down. If every bucket intensifies together because traffic doubled, that alone does not prove slower latency; compare **bucket shares** or quantiles with an accurate denominator.

## 10. Two Bucket Dimensions: Latency and Time

A Prometheus histogram heatmap depends on **two resolutions**:

1. **Value bucket boundaries**, set by instrumentation: 0.1 s, 0.3 s, 1.0 s...
2. **Time sampling/window**, set by query and panel: `rate[5m]` evaluated every 1 minute, or 5-minute windows every 5-minute step.

### 10.1. Value Buckets Do Not Automatically Resize on Zoom

Changing the dashboard time range from 6 hours to 30 minutes does **not** alter classic histogram `le` boundaries. `rate`/`increase` values may change with query window and step, yet latency buckets remain fixed by the exporter.

### 10.2. Window and Step Are Not the Same Thing

`rate(_bucket[5m])` computes rates over 5 minutes and can be evaluated:

- Every 1 minute.
- Every 30 seconds.
- Every 5 minutes.

Windows **overlap** whenever step is smaller than 5 minutes. A finer heatmap has smoother columns, yet **columns do not represent disjoint request sets**. When counting total requests across the entire range, never sum overlapping window counts.

### 10.3. `$__rate_interval`

In Grafana with Prometheus, `$__rate_interval` picks a rate window suited to panel resolution and configured scrape interval. It adapts smoothly across time range/panel width changes, with two consequences:

- Window length varies with panel and datasource settings.
- Comparing two panels—one with fixed `[5m]` and one with `$__rate_interval`—may yield non-comparable cell intensities/quantiles.

Document clearly when dashboards are used for comparison. Avoid windows too short for the scrape interval (sparse data) or too long (masking brief spikes).

### 10.4. Time Alignment Between Two Queries

If heatmap bucket query A evaluates at 14:05:00 while p95 query B evaluates at 14:05:30, tooltips at the same column become hard to compare. Keep identical time ranges, steps, and intervals when overlaying or comparing, and verify exact timestamps in Explore.

## 11. Cumulative Buckets After Label Aggregation

A classic histogram for a service spans multiple instances:

```text
instance=checkout-1, le=0.1
instance=checkout-1, le=0.3
instance=checkout-1, le=1
instance=checkout-1, le=+Inf
instance=checkout-2, le=0.1
...
```

To inspect the service-wide `checkout` distribution, use:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

This returns **cumulative rates by `le`** merged across both instances.

### 11.1. When Splitting by Service

```promql
sum by (service, le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

**Caution:** a Heatmap normally expects a single clear time/bucket distribution. If one query returns both `checkout` and `payment`, the renderer may merge or stack labeled series unexpectedly, inadvertently displaying two services as a single distribution.

Verifiable solutions:

- One Heatmap per service controlled by a `service` dashboard variable.
- Or repeated panels per service with a capped count.
- Or a visualization/query backend that explicitly separates series and bucket groups.

Never drop the `service` label just to make the panel render and then call the output "checkout".

### 11.2. When Splitting by Status/Route

If `/health` has tiny latency while `/purchase` has a long tail, merging them can make the histogram look "fast" and hide `/purchase` issues. Filter `route` or `status` to match the question:

```promql
sum by (route, le) (
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="prod",
      route=~"/purchase|/cart"
    }[5m]
  )
)
```

However, adding `route` increases series count. Do not cram too many routes into one Heatmap where colors blend unreadably.

## 12. Computing Quantiles from Classic Histograms to Cross-Check Heatmaps

Using `histogram_quantile` on classic histograms requires **keeping `le` in the aggregation**:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service=~"checkout|payment"
      }[5m]
    )
  )
)
```

Output is **one p95 value (seconds) per service at each timestamp**, not a bucketed distribution.

### 12.1. Why Must `le` Be Preserved?

Classic `histogram_quantile` needs bucket upper bounds and their cumulative counts/rates. Using `sum by(service)` without `le` strips the bucket structure, leaving the function unable to interpolate the quantile.

### 12.2. Quantiles Are Estimates

Classic histogram quantiles are **interpolated** within the enclosing bucket. If buckets are wide or sample counts are small, error can be significant. Do not report p95 to three decimal places as if that reflected true measurement precision.

### 12.3. Quantiles Do Not Replace Heatmaps

Two different distributions can share the exact same p95 while differing dramatically in fast or mid-latency buckets. Heatmaps reveal distribution shape; p95 marks a single threshold.

Combine them:

- **p95 Time series** to spot when shifts happen.
- **Heatmap** to see which latency band grew.
- **Total requests Table** to check sample volume.
- **Loki/Tempo** to inspect specific requests.

### 12.4. When p95 Is Unreliable

With very few observations in a window, bucket quantiles jump erratically. Always inspect count:

```promql
sum by (service) (
  increase(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Do not apply the same p95 threshold to a service with 3 requests and one with 30,000 requests without checking representativeness.

## 13. Computing Mean and Fractions from Classic Histograms

A classic histogram provides total duration and observation count:

\[
\text{mean latency} =
\frac{\text{rate}(\_\mathrm{sum})}{\text{rate}(\_\mathrm{count})}.
\]

PromQL:

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_sum{
      environment="prod"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Mean is in seconds if `_sum` is in seconds. When the denominator is 0, the result is undefined, not 0 latency.

### 13.1. Fraction of Requests ≤ 300 ms

```promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

The output is on a **0–1** scale, representing the fraction of requests at or below 300 ms in the 5-minute window, when numerator and denominator share **identical filter scopes and histogram family**.

To display %, use Grafana Unit **Percent (0–1)** or multiply by 100 and use **Percent (0–100)**—never both.

### 13.2. Fraction of Requests > 1 s

```promql
1 -
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      le="1"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="prod"
    }[5m]
  )
)
```

Do not take `rate(_bucket{le="1"})` and call it requests **greater than 1 s**: bucket `le=1` holds observations **at most 1 s**.

## 14. Prometheus Native Histograms: A Different Data Type from Classic

**Native histograms** in Prometheus store distributions directly inside **histogram samples** instead of emitting a separate `*_bucket` time series per `le`. They use their own bucket/resolution layout and dedicated PromQL functions.

Do not confuse native histogram `http_request_duration_seconds` with classic `http_request_duration_seconds_bucket`. A system may emit classic, native, or both depending on instrumentation, config, and Prometheus version.

### 14.1. Native Histogram p95

Example when native metrics exist and Prometheus version supports them:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

There is no `by(le)` because native histograms do not represent buckets as separate `le` float series like classic histograms.

### 14.2. Native Histogram Count and Sum

```promql
histogram_count(
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

```promql
histogram_sum(
  sum by (service) (
    rate(
      http_request_duration_seconds{
        environment="prod"
      }[5m]
    )
  )
)
```

`histogram_count` on a histogram rate returns **observations/s**, `histogram_sum` returns **total latency/s**; divide them for mean latency when the denominator is positive.

### 14.3. Native Schema/Resolution and Heatmaps

Native histograms can use differing bucket schemas/resolutions and encode bucket populations inside histogram samples. Merging/summing histogram samples must follow Prometheus schema compatibility rules. **Do not assume** every Grafana Heatmap/plugin renders native samples directly the same way as classic `le` buckets.

Verify:

1. Do Prometheus and the data source support native histograms?
2. Did the query editor select the right metric and query type?
3. Does your Grafana version render native histograms to Heatmap via that data path?
4. Do buckets/resolutions downsample when aggregated?
5. Do tooltips and units match the output type?

If no compatible Heatmap render path exists, you can still build **Time series for p95/mean/count from native histograms**; for Heatmaps, use a source/format whose bucket structure the visualization understands rather than fabricating fake `le` fields.

### 14.4. Do Not Arbitrarily Mix Classic and Native

In edge cases, a query might return both float samples and histogram samples; PromQL applies specific handling rules and may drop series with warnings. During instrumentation migrations, test classic and native independently and verify semantics before replacing dashboards.

## 15. How Do Loki and Tempo Relate to Latency Distributions?

Loki and Tempo help investigate **specific requests** in the slow tail, though they cannot alter bucket counts already collected by Prometheus.

### 15.1. Loki: Fetching Logs with a Latency Field

If the system emits JSON logs:

```json
{
  "service": "checkout",
  "environment": "prod",
  "route": "/purchase",
  "duration_ms": 742,
  "status": 504,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

An example LogQL query:

```logql
{service="checkout", environment="prod"}
  | json
  | duration_ms > 300
```

Use only when logs actually include a numeric `duration_ms` field and compatible parser syntax. The query returns matching log entries; it does not prove those logs represent **all requests**. If the app logs only errors or samples logs, any log-based distribution suffers from **selection bias**.

### 15.2. Tempo: Finding Slow Requests to Explain the Tail

If logs contain real `trace_id` values, data links can open the corresponding trace in Tempo to inspect spans, downstream calls, and total duration.

**Do not assume** 5 observations in the `>1s` bucket correspond to 5 traces in Tempo: tracing may have different sampling/retention, and one trace contains multiple spans. Bucket counts do not contain lists of trace IDs.

### 15.3. Three Complementary Observability Layers

```mermaid
flowchart LR
  P["Prometheus histogram<br/>latency distribution"] --> H["Grafana Heatmap<br/>buckets over time"]
  H --> L["Loki logs<br/>slow events in window"]
  L -->|"real trace_id"| T["Tempo traces<br/>request spans"]
  T --> I["Investigation finding<br/>verified hypothesis"]
```

If the Heatmap shows the slow band growing after a deploy, that is an **investigative lead**. Logs, traces, and deployment metadata verify the cause; temporal correlation alone does not prove causation.

## 16. Dashboard Layout Design: Avoid Cramming Everything into One Panel

A practical layout:

| Position | Panel | Source | Role |
| --- | --- | --- | --- |
| Top left | **Request rate** Time series | Prometheus counter | Traffic affecting histogram sample size |
| Top right | **p95 latency** Time series | Prometheus histogram quantile | Detect spikes over time |
| Middle | **Latency heatmap** | Appropriate classic/native prebucketed source | Distribution over time × latency |
| Beside middle | **Total requests in 5m** Stat | `_count` increase | Sample size quality check |
| Bottom | **Slow request logs** | Loki | Find relevant log events |
| Bottom | **Trace links** | Tempo | Per-request root cause analysis |

### 16.1. Keep `service`/`environment`/Time Consistent

Dashboard variables `service` and `environment` can control panels consistently. Example classic query:

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="$environment",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

**Check Multi-value and Include All.** If `service` is set to All, the Heatmap merges distributions across multiple services rather than showing `checkout` alone. Label the panel clearly and cap service count in dashboards spanning hundreds of workloads.

### 16.2. Never Mix Units on One Axis

Latency Heatmap Y-axis is seconds or milliseconds; do not put response byte sizes on the same bucket axis. Keep p95 panel units in seconds if PromQL returns seconds; avoid one panel in `s` and another in `ms` without labeling them.

### 16.3. Keep Charts Readable When Buckets Are Numerous

When there are many buckets:

- Keep the number of Y levels visually distinguishable.
- Choose axis scaling appropriate for long-tailed distributions.
- Avoid scales that hide narrow buckets without misleading viewers with distorted colors.
- Show count/rate and bucket interval in tooltips.
- Give the panel enough height; a 100 px tall Heatmap cannot legibly render 20 bucket intervals.
- With multiple services, **split Heatmaps** or use a variable instead of dropping labels.

## 17. Color Scales and Unbiased Distribution Comparisons

### 17.1. Raw Counts vs. Percentages

Two windows with identical latency proportions but different traffic volumes:

| Bucket | Window A (100 req) | Window B (1,000 req) |
| --- | ---: | ---: |
| ≤0.1s | 40 | 400 |
| 0.1–0.3s | 35 | 350 |
| 0.3–1s | 20 | 200 |
| >1s | 5 | 50 |

A count Heatmap for B will look much darker/brighter under the same scale, even though **proportions** match A. To compare latency performance independent of volume, examine:

- Percentage of each bucket within the window total.
- p95/p99 alongside valid denominators.
- A companion count/traffic panel so volume isn't overlooked.

### 17.2. Do Not Call Color Normalization by Max Cell "% of Requests"

Automatic color normalization against the **maximum cell value** is purely graphical. It does not turn cell counts into "percentage of total requests". For per-window percentages, compute:

\[
p_{i,t}=\frac{H_{i,t}}{C_{+\mathrm{Inf},t}}\times100\%.
\]

Verify $\sum_i p_{i,t} \approx 100\%$ when bucket intervals are complete and denominator > 0. When denominator = 0, never fill the entire column with 0% and conclude latency is healthy.

### 17.3. Color Saturation Can Hide the Tail

If a common latency band has huge counts, all other buckets can collapse to nearly the same dim shade. Depending on Heatmap features, adjust color scale, opacity, legend, and documented caps. When using a logarithmic color scale, **state it explicitly** because color steps are no longer linear in request count.

### 17.4. Color Does Not Automatically Mean "Good/Bad"

A dark cell in a fast bucket can be good and simply reflect high traffic. A dark cell in a slow bucket can be bad. Do not apply a naive red/green rule to every bucket without considering latency threshold and percentage share.

## 18. Verifying Using a Single Window First

Before rendering hundreds of time columns, use a **single evaluation timestamp** to verify the schema.

### 18.1. Snapshot Counts Query

```promql
sum by (le) (
  increase(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Set query type to Instant or evaluate at one timestamp in Explore.

### 18.2. Verify in a Table

Sort by numeric upper bound (watch out for `+Inf`). Record:

| `le` | Cumulative | Individual interval |
| --- | ---: | ---: |
| 0.1 | 40 | 40 |
| 0.3 | 75 | 35 |
| 1 | 95 | 20 |
| +Inf | 100 | 5 |

If the real query produces different values, calculate using **your environment's actual numbers** rather than forcing the example table onto the system.

### 18.3. Compare Against Total Count

```promql
sum(
  increase(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Both results should match across identical metrics/labels/time ranges within calculation tolerance. If not, find the discrepancy before configuring the Heatmap.

### 18.4. Only Then Switch to a Range Query

Run a Range query over 1 hour with a noted step. Configure the Heatmap for **pre-bucketed** data and verify at least one individual cell instead of just glancing at color bands.

## 19. Traps: Non-Contiguous or Missing Bucket Boundaries

### 19.1. Missing an Intermediate Bucket

Data has `0.1, 1, +Inf` but you want the interval `0.1–0.3s`. You cannot know the true count in `(0.1, 0.3]` because **the 0.3 boundary was never measured**.

A transform could fabricate a `"0.3"` label, yet it cannot recover unmeasured samples. Fix instrumentation/buckets or accept the wider range.

### 19.2. Missing `+Inf`

In valid classic histograms, `+Inf` verifies the total. If it gets filtered out:

```promql
http_request_duration_seconds_bucket{le!="\+Inf"}
```

(note that the regex/escape in this example may be unnecessary for label equality, and query syntax should be checked), the output lacks the total; you cannot infer the tail above the largest finite bucket without `_count`.

**Prefer** simple selectors and filter buckets only when necessary, keeping `+Inf` for total verification.

### 19.3. Negative Bucket Counts After Subtraction

For a single true histogram, timestamp, and window, cumulative counts must be non-decreasing as `le` increases. A large negative interval count signals a structural or aggregation bug. Never clamp negatives to 0 just to make the Heatmap look "error-free".

### 19.4. Beware String Sorting

`le` values are strings like `"0.1"`, `"1"`, `"10"`, `"+Inf"`. Alphabetical sorting orders them differently from numeric order. When inspecting in a Table, sort by **numeric boundaries** and treat `+Inf` as the largest bound.

## 20. Cardinality and Performance Traps

Classic histograms create one series for **each bucket and label combination**.

Suppose:

- 12 bucket boundaries (including `+Inf`).
- 20 services.
- 40 instances/service.
- 5 routes/instance.
- 3 HTTP status classes.

Theoretical bucket series count can reach:

\[
12\times20\times40\times5\times3=144{,}000
\]

This is the product across dimensions when every combination has data, not necessarily the actual active series count—and it excludes `_sum` and `_count`.

### 20.1. Reduce Cardinality at the Right Layer

- Keep only labels useful for SLOs and investigation.
- Never put `trace_id`/`request_id` in histogram labels.
- Pick bucket boundaries matching decision points rather than excessive counts.
- Aggregate instances when only a service-level distribution is needed.
- Use appropriate query filters and time ranges.
- Check whether dashboards with many repeated Heatmaps fetch excessive data.

### 20.2. Do Not Treat Post-Query Limits as Optimization

If a Grafana query returns tens of thousands of series, a client-side Limit transformation reduces displayed rows, yet **does not necessarily lower Prometheus or network cost**. Optimize via query labels and server-side aggregation first.

### 20.3. More Heatmap Cells Does Not Mean More Insight

A 200×100 Heatmap has 20,000 cells. If most are empty, colors become hard to read and the browser works harder; fewer, meaningful buckets and time bins are often visually clearer and more accurate.

## 21. Scenario A — Building a Heatmap from a Classic Histogram

**Goal:** produce a time × latency bins chart from prebucketed Prometheus data with accurate interval counts/rates.

### Step 1 — Verify the Histogram Family

In Explore, confirm:

```text
http_request_duration_seconds_bucket{le="..."}
http_request_duration_seconds_sum
http_request_duration_seconds_count
```

On real dashboards, substitute the available metric family, checking `environment`/`service` labels and seconds unit.

### Step 2 — Query Buckets

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Select **Range query**. In the Prometheus query editor, check the **Format** option and how your Grafana/data source version handles buckets.

### Step 3 — Select Visualization and Data Format

Choose **Heatmap**. Configure for **pre-bucketed** data; enable auto-binning from raw samples only when input is truly raw values. If the data source supports `Format = Heatmap` for classic Prometheus buckets, test it and compare against raw output.

### Step 4 — Set Axes and Units

- Y-axis: latency seconds.
- X-axis: time.
- Color: bucket rate or interval count, stating clearly how conversion occurred.
- Panel title: `Checkout latency distribution — rate per bucket` or `Count per 5m bucket` depending on actual query.
- Description: classic histogram source, `le`, window, and cumulative conversion method.

### Step 5 — Verify One Column

Pick one timestamp. Compare interval values in tooltip/inspection against manual subtraction of cumulative buckets at that timestamp. The sum must match `+Inf`/`_count`.

### Step 6 — Check Behavior on Zoom

Switch time range from 30 minutes to 6 hours; observe how step/window and colors shift. Never sum rate cells as request counts.

### Step 7 — Save/Reload

Save the panel, reload, and open Explore over the same time range to confirm rendering did not alter values.

**Passing criteria:** learner can point to **one Heatmap cell**, state its interval rate/count per the query, identify bucket boundaries and unit, and avoid confusing it with cumulative values.

## 22. Scenario B — Histogram Panel from Raw Latency Samples

**Goal:** use the Histogram panel properly with raw observations and distinguish it from classic histograms.

### Step 1 — Prepare Dataset

In a permitted environment, create a query source returning one numeric value per request, e.g.:

```text
latency_seconds
0.04
0.06
0.08
0.14
0.25
0.41
1.20
```

The source can be a lab SQL table or instructor-provided test dataset. Never substitute cumulative `_bucket` numbers as raw sample values.

### Step 2 — Create Histogram Visualization

Select numeric field `latency_seconds`. Experiment with bucket size/bucket count/offset options available in your Grafana version.

### Step 3 — Read the Chart

Verify:

- Each sample is a **request latency value**.
- Each bar represents the count of samples falling into that bin interval.
- Total bar counts equal the input observations if no special filtering/null omission occurred.
- Verify bins and edge boundary rules in the live UI.

### Step 4 — Test with Wrong Input

In a copy of the panel, replace input with four cumulative numbers `40, 75, 95, 100` and observe the Histogram panel binning **four numbers**. Explain why this is not 100 requests grouped by latency.

### Step 5 — Representativeness

If raw values come from **sampled traces**, explicitly state this is the distribution of traced samples, not necessarily all traffic.

**Passing criteria:** selects the right input type for the Histogram panel and does not confuse a sampled distribution with a full-traffic Prometheus histogram.

## 23. Scenario C — Computing Buckets by Hand vs. Heatmap

**Goal:** prove understanding of cumulative vs. interval buckets before trusting colors.

### Step 1 — Given Two Windows

Window A:

| `le` | Cumulative |
| --- | ---: |
| 0.1 | 40 |
| 0.3 | 75 |
| 1 | 95 |
| +Inf | 100 |

Window B:

| `le` | Cumulative |
| --- | ---: |
| 0.1 | 20 |
| 0.3 | 60 |
| 1 | 88 |
| +Inf | 100 |

### Step 2 — Compute Individual Intervals

A: `40, 35, 20, 5`.

B: `20, 40, 28, 12`.

Verify each window sums to 100.

### Step 3 — Arrange into a Matrix

| Bucket | A | B |
| --- | ---: | ---: |
| ≤0.1s | 40 | 20 |
| 0.1–0.3s | 35 | 40 |
| 0.3–1s | 20 | 28 |
| >1s | 5 | 12 |

If the Heatmap is designed to show **interval counts**, the `>1s` tail cell in B must show **12**, not cumulative `100`.

### Step 4 — Explain the Conclusion

Total requests stayed at 100, yet the **slow tail >1s rose from 5% to 12%** between the two illustrative windows. That is evidence of a slower tail distribution, though not enough on its own to prove why.

### Step 5 — Test Mismatched Boundaries

Replace B with `le=0.2, 0.5, 1, +Inf`. Answer: you **cannot** add buckets by ordinal position with A or plot them together as identical bins. You need unified schemas or separate sources.

**Passing criteria:** computes per-interval counts and recognizes when mismatched boundaries cannot be merged.

## 24. Scenario D — Comparing Heatmap with p95 and Volume

**Goal:** avoid mistaking a brighter Heatmap band for worsening latency.

### Step 1 — Create Three Panels with Identical Filters

1. Latency buckets Heatmap by service.
2. p95 latency Time series:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service="checkout"
      }[5m]
    )
  )
)
```

3. Traffic/total count:

```promql
sum(
  rate(
    http_request_duration_seconds_count{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

### Step 2 — Use the Exact Same Time Range

Choose an absolute range containing data, identical datasource, timezone, and clear window/step.

### Step 3 — Read Two Scenarios

- **All buckets darken/brighten together; p95 stays steady; traffic rises:** likely just overall request volume rising.
- **Slow buckets gain share; p95 rises; traffic relatively steady:** indicates the latency distribution slowed down.

Where data permits, verify via per-bucket percentage shares rather than relying purely on hue/color scale.

### Step 4 — Check No Data

If `_count` approaches 0, p95 can lose meaning; avoid mapping No data to a "healthy" 0 ms. Show sample counts alongside the panels.

**Passing criteria:** reads **distribution shape, quantile, and volume** simultaneously.

## 25. Scenario E — Comparing Two Services with Different Schemas

**Goal:** detect queries aggregating incompatible bucket boundaries.

### Step 1 — Dataset

Checkout:

```text
0.1, 0.3, 1.0, +Inf
```

Payment:

```text
0.2, 0.5, 1.0, +Inf
```

### Step 2 — Inspect the Merged Query

```promql
sum by (le) (
  rate(
    http_request_duration_seconds_bucket{
      service=~"checkout|payment"
    }[5m]
  )
)
```

Note that `le` values in the output no longer reflect the **same observation set**. `le="0.1"` reflects only checkout, while `le="0.2"` reflects only payment.

### Step 3 — Compare Separately

Build two separate queries/Heatmaps and count bucket boundaries per service. Never compare bin heights as if boundaries aligned.

### Step 4 — Remediation Options

- Standardize histogram instrumentation so both use compatible schemas.
- Or maintain two separate Heatmaps documenting the different buckets.
- Or apply a verified source-level normalization/conversion, noting any precision loss.

**Passing criteria:** rejects invalid conclusions from `sum by(le)` across incompatible bucket schemes.

## 26. Scenario F — Drilldown from Slow Tail to Loki and Tempo

**Goal:** use histograms as a starting point for investigation rather than treating them as causal proof.

### Step 1 — Identify the Slow Band

Heatmap shows increased density in the `>1s` bucket after a deploy marker.

### Step 2 — Preserve Context

Record `service`, `environment`, time range, and unit. If the panel uses a Multi-value `service` variable, select the specific service.

### Step 3 — Open Logs

If Loki has JSON logs with duration:

```logql
{service="checkout", environment="prod"}
  | json
  | duration_ms > 1000
```

Check timestamps, route, status code, and deployment version; do not assume filtered logs equal the entire bucket count.

### Step 4 — Find Traces

If a log contains a real `trace_id`, open the Tempo trace via a configured/tested data link. Inspect spans contributing to request latency.

### Step 5 — State an Evidence-Backed Hypothesis

Write, for example, "latency tail increased; timeout logs and traces indicate downstream payment slowness" if real data supports it. If traces are absent due to sampling/retention/permissions, record "insufficient evidence" rather than inventing a root cause.

**Passing criteria:** keeps signals at the right grain with separate evidence for metrics, logs, and traces.

## 27. Troubleshooting: Same Visual Shape, Different Meaning

| Symptom | Likely cause | Check/Fix |
| --- | --- | --- |
| Histogram panel shows weird bars for `_bucket` | Feeding cumulative bucket values as raw samples | Switch to pre-bucketed/Heatmap pipeline |
| Heatmap `le=+Inf` is always darkest | Using cumulative values as interval counts | Check conversion; avoid subtracting twice |
| Sum of interval counts differs from `_count` | Wrong aggregation/labels/time or missing buckets | Compare with identical filter/window and `+Inf` |
| Final bucket missing | `+Inf` filtered out or buggy exporter | Fix query/instrumentation; verify total |
| Buckets rise then fall as `le` grows | Mixed schemas or corrupt data | Split services; check cumulative monotonicity |
| p95 returns no data | Dropped `le`/`count`, wrong query, or low samples | Keep `le` for classic and inspect Count |
| Negative or nonsensical p95 | Non-standard semantics/units/buckets | Check metric family and schema |
| Heatmap looks slower when traffic rises | Count colors without checking shares | Inspect percent, volume, and p95 |
| Changing time range shifts colors strongly | `$__rate_interval`/step changed or resolution shifted | Fix/note window; test fixed interval |
| Service looks "fast" due to `/health` | Population dominated by fast route | Filter business routes |
| Two services plotted together ambiguously | Dropped `service` in aggregation or merged by renderer | Filter one service per Heatmap |
| Bucket Y-axis mixes `s` and `ms` | Different exporter/query units | Standardize units at instrumentation |
| `le` sorts as `0.1, 1, 10, 2` | String sorting | Sort upper bounds numerically |
| Histogram inputs are all 1–5, unlike latency | Input is rate/count/p95 over time | Inspect field values and semantics |
| Heatmap missing a time column | Missing series, No data, or misaligned step | Inspect individual bucket series/timestamps |
| No data colored like 0 requests | Null mapped/transformed to 0 without basis | Distinguish No data, 0 count, and errors |
| Summing `increase[5m]` columns evaluated every minute | Overlapping windows | Never sum overlapping window counts |
| Negative values from manual counter delta | Counter reset | Use `rate`/`increase` before aggregating |
| Native histogram won't render as Heatmap | Plugin/data format unsupported | Check version; use p95/count queries or supported format |
| Heatmap too slow | Too many `le` × labels × time bins | Reduce cardinality; filter/aggregate early |
| Color saturated, hiding tail | Scale dominated by high-count band | Adjust color scale with explanation; inspect percent |
| Tooltip interval labels wrong | Treating `le` as interval count | Check bounds, cumulative subtraction, and display |
| p95 threshold confused with bucket boundary | Threshold applies to Y vs. count | Maintain clear legends and units |
| Link from Heatmap opens random trace | Histograms lack `trace_id` | Drill down via Loki/Tempo with real IDs |
| Saved dashboard loses formatting | Provisioning overwrites UI or different datasource | Update config source and verify version |
| Alerts look fine while Heatmap looks wrong | Alert may run a different query | Compare raw histogram, labels, and window |

## 28. Checking Statistical Significance

### 28.1. Low Traffic

With only 4 requests in 5 minutes, a single slow request creates 25% in the tail bucket. A dark cell in a slow bucket on the Heatmap is not enough to declare service-wide degradation.

Always include total observation count per window, compare against baseline, and note uncertainty when sample sizes are small.

### 28.2. Different Sampling Between Metrics and Traces

Classic histograms reflect observations recorded by instrumentation at the source; Tempo traces may be sampled. Do not count 20 slow traces and deduce there were 20 slow requests in the histogram if sampling rates differ.

### 28.3. Timestamps and Clock Skew

A histogram rate window spans 5 minutes of observations, while a trace/log carries a single timestamp. If a log appears "30 seconds after the heatmap spike", account for evaluation timestamps, rate windows, scrape delays, and clock skew. Do not compare timestamps second-for-second as if all signals shared identical emission times.

### 28.4. Compare Bucket Fractions When Counts Change

When traffic fluctuates, use $p_{i,t} = H_{i,t} / N_t$ to inspect relative distributions. When denominators are tiny or zero, avoid false precision or filling with 0%.

## 29. Security, Permissions, and Observability Data

Aggregated heatmaps are less sensitive than raw logs, yet can still reveal traffic volumes, user patterns, route/tenant names, and incident timings.

- Never assume a dashboard variable `environment=prod` acts as an ACL. Users can edit queries/URLs; backend/data sources enforce permissions.
- Never put `user_id`/`trace_id` into Prometheus histogram labels just to link individual requests; cardinality and privacy risks are severe.
- Never expose sensitive log payloads or trace attributes in tooltips of shared dashboards.
- Data links opening Loki/Tempo must respect target permissions/tenants; a clickable link does not guarantee access.
- When sharing dashboards externally, verify no links expose internal logs or event annotations.
- Enforce appropriate query/range limits for high-cardinality histogram queries.

Histogram correctness does not replace data source security rules.

## 30. Provisioning and Testing After Metric Schema Changes

Grafana dashboards may be managed via **provisioning** from JSON or version control. When an exporter changes buckets or renames a metric family, Heatmaps can break even though panel JSON stayed untouched.

### 30.1. Information to Record in Panel Description / Runbook

| Field | Content to document |
| --- | --- |
| Metric family | `http_request_duration_seconds` or actual name |
| Histogram kind | Classic cumulative buckets or native |
| Unit | seconds, milliseconds, bytes... |
| Bucket boundaries | `le` list or native schema/resolution |
| Query | `rate`/`increase`, filters/aggregation |
| Window/step | Fixed `[5m]` or `$__rate_interval`, step |
| Display | Raw-sample Histogram or pre-bucketed Heatmap |
| Color | observations/s, count/window, or percent |
| Population | Included services/routes/statuses/environments |
| Missing data | Null/No data/0 and denominator requirements |
| Links | Logs/traces queries and fields required for drilldown |
| Owner | Team maintaining metric/exporter/Grafana panel |

### 30.2. Bucket Change Workflow

1. Review reasons for changing the bucket schema and SLO impact.
2. Deploy updated instrumentation in staging with new boundaries.
3. Verify `_bucket, _sum, _count` or native histogram support.
4. Compare old and new histograms during transition; **never blindly merge old and new schemas**.
5. Test `sum by(le)`, `histogram_quantile`, and Heatmap.
6. Update dashboard JSON/queries/descriptions.
7. Verify units, colors, labels, and time ranges.
8. Deploy via provisioning, Save/reload, and reconcile with Explore.
9. Monitor cardinality and cost before and after the change.
10. Maintain a rollback plan for dashboard/metrics if incompatible.

### 30.3. Failure Mode During Canary Rollouts with Differing Bucket Schemas

During a canary rollout, old and new pods may emit the same metric name with different bucket boundaries. Merging both versions with `sum by(le)` can produce distorted distributions. Keep schemas stable across rollouts, split by `version`, or plan migrations carefully; verify before relying on quantiles for alerts.

## 31. Checklist for Publishing Reliable Histograms/Heatmaps

1. **Question:** do you need a full-range distribution or changes over time?
2. **Visual:** pick Histogram for raw values or Heatmap for time × buckets?
3. **Source:** Prometheus classic, native, or raw samples in the expected format?
4. **Histogram family:** do `_bucket/_count/_sum` share the base metric name?
5. **Unit:** seconds or milliseconds, unmixed?
6. **Cumulative:** aware `le` is cumulative and `+Inf` is the total?
7. **Conversion:** verified interval-count conversion and avoided double subtraction?
8. **Boundaries:** identical `le` across all merged instances/services?
9. **Population:** identical filters for count, buckets, and p95?
10. **Counter resets:** applied `rate`/`increase` per series before `sum`?
11. **Window:** `[5m]` or `$__rate_interval`, explicitly stated?
12. **Step:** appropriate time resolution; aware of overlapping windows?
13. **Time:** identical time range/timezone when comparing panels?
14. **Labels:** preserved `service`/`route`/`environment` per the question?
15. **Cardinality:** excessive `le`/route/instance combinations?
16. **Missing:** distinguished 0, null, No data, and query errors?
17. **Total:** sum of interval counts matches `+Inf`/`_count`?
18. **Monotonicity:** cumulative buckets non-decreasing with `le`?
19. **p95:** computed properly with `by(le)` (classic) or native vector?
20. **Sample size:** displayed count/traffic to judge confidence?
21. **Color:** legend states count, requests/s, or percent?
22. **Scale:** checked color saturation and tail visibility?
23. **Tooltip:** shows correct interval boundaries and values?
24. **Comparison:** never compare histograms with different bins as equivalent?
25. **Heatmap vs. logs:** never call a sampled log distribution full traffic?
26. **Tempo:** trace IDs do not magically come from bucket summaries?
27. **Permissions:** labels/queries/data links respect tenant and access rights?
28. **Performance:** inspected render/query time and cardinality cost?
29. **Version:** confirmed Grafana/Prometheus plugin support?
30. **Provisioning:** Save/reload and redeploys preserve configuration?
31. **Schema migration:** checked canary old/new versions?
32. **QA:** tested a known 4-bucket window with known counts?

## 32. Self-Check Questions

**Q1.** In a classic histogram, `le="0.3"` has 75 observations and `le="0.1"` has 40. How many fall into `(0.1, 0.3]`?

*Answer:* $75 - 40 = 35$.

**Q2.** At the same timestamp, `le=0.1, 0.3, 1, +Inf` are 40, 75, 95, 100. How many total requests occurred?

*Answer:* 100, not 310; `+Inf` represents the total.

**Q3.** Does `sum(rate(_bucket[5m]))` return 5-minute request counts or per-second rates?

*Answer:* Observations/s per cumulative bucket, unless transformed otherwise.

**Q4.** Why should you not feed four cumulative values directly into a Histogram visualization as raw samples?

*Answer:* The panel would bin those four cumulative/rate numbers, not individual request latencies.

**Q5.** Two services use buckets `0.1/0.3/1/+Inf` and `0.2/0.5/1/+Inf`. Can you apply `sum by(le)` and treat it as one combined histogram?

*Answer:* No. Different `le` values cover different service subsets, breaking cumulative distribution semantics for a combined population.

**Q6.** Which label must a classic p95 query retain?

*Answer:* `le` inside `sum by(le, ...)` before `histogram_quantile`.

**Q7.** Do native histograms always expose `*_bucket{le=...}` float series?

*Answer:* No. Native histogram samples store distribution data in a dedicated histogram structure requiring compatible PromQL/plugin support.

**Q8.** On a count-based Heatmap, if traffic grows 10x and every cell gets darker, does that prove latency got worse?

*Answer:* No. Examine per-bucket percentage shares, p95, and total traffic.

**Q9.** Can you sum `increase(_bucket[5m])` columns evaluated every minute to get total hourly requests?

*Answer:* No. Windows overlap, double-counting requests across intervals.

**Q10.** A histogram tail bucket `>1s` equals 12. Can you jump straight from that to opening exactly 12 traces in Tempo?

*Answer:* No. Histograms do not store trace IDs, and tracing may use different sampling and retention.

**Q11.** An exporter changes bucket schemas mid-canary rollout. What is the biggest aggregation risk?

*Answer:* Merging incompatible cumulative buckets corrupts distributions and p95 estimates; verify and manage schema migrations carefully.

**Q12.** Why are `_count` or `+Inf` needed when verifying a Heatmap?

*Answer:* To verify total observations, reconcile interval counts, and spot missing or duplicated buckets.

## 33. References and Version-Specific Checks

Guidance relies on standard Prometheus data structures and Grafana visualization capabilities. UI labels like **Format = Heatmap**, Heatmap data formats, transformations, native histogram support, and option names vary across Grafana, data source, and plugin versions.

- [Grafana — Histogram visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/histogram/): binning numerical values, axes, and bucket settings.
- [Grafana — Heatmap visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/heatmap/): Heatmap buckets, options, color display, and data formats.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Format, Range/Instant query, `$__rate_interval`, and datasource options.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cumulative bucket semantics, `histogram_quantile`, and rate/count calculations.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): native histogram sample structure, schemas, and differences from classic buckets.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `histogram_count`, `histogram_sum`, and PromQL rules.

These are **reference docs for checking your actual environment**; metric names, labels, and numbers in this lesson are training datasets only. Do not assume examples exist in production.

## 34. Summary

A trustworthy histogram must have a **bucket structure matching the data it represents**. **Grafana Histogram panels** bin raw observed values. **Prometheus classic histograms** emit cumulative counters by `le`; obtaining per-interval frequencies requires taking **differences between adjacent cumulative buckets**, or using a verified pre-bucketed conversion path supported by the Grafana data source/visualization. **Heatmaps** add a time axis to show how distributions evolve across windows.

Never merge mismatched bucket boundaries, never sum cumulative counters as disjoint bins, never call per-second rates "counts", and never treat p95 as the entire distribution. Preserve **correct units, labels, windows, steps, total counts, and schemas**; verify a single timestamp in Table/Explore before trusting Heatmap colors.

By combining Heatmaps with **p95, request volume, Loki logs, and Tempo traces**, operators can identify distribution shifts, evaluate confidence, and gather concrete evidence. The goal of a Grafana dashboard is not just producing a pretty histogram, but ensuring **every bucket reads accurately, every colored cell has verifiable numbers, and investigative conclusions never overreach the underlying data**.
