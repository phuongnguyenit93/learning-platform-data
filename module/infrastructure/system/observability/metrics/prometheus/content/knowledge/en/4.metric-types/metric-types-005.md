# Native Histogram: Distributions Represented in a Structured Sample

## Lesson Objectives

In Prometheus, a metric representing response time must answer not only "what is the average in seconds?" but also "how many requests were slower than 300 ms?", "what is the p95 of the entire service?", and "how did latency change after scaling replicas?". These questions require information about the **distribution** of observations.

A **native histogram** is a Prometheus sample value type: instead of each sample holding just one floating-point number, **a structured sample contains count, sum, and bucket information for the entire distribution**. With the same label combination, the buckets live inside one native histogram series rather than being spread across many float series with an `le` label like a classic histogram.

After this lesson, you will be able to:

- Describe the structure of a native histogram, positive/negative buckets, zero bucket, schema, and resolution.
- Distinguish native histograms from classic histograms, summaries, and native histograms with custom buckets (NHCB).
- Use PromQL to compute request rate, average, p95, and SLO exceedance ratio from native histograms.
- Explain impacts on scraping, wire formats, TSDB, recording/alerting rules, and Grafana.
- Plan metric migrations, control cardinality and bucket counts, and troubleshoot compatibility errors.

## 1. From a Single Float to a Sample Containing the Whole Distribution

### 1.1. Why Is an Average Not Enough?

Suppose an API has five response times (seconds):

~~~text
0.08, 0.12, 0.17, 0.40, 0.90
~~~

The sum is **1.67 seconds** and the average is **0.334 seconds**. Yet the average does not tell you how many requests met a 300 ms goal: in this example **3/5 requests (60%)** were under 300 ms. Two services with the same average can still differ drastically in tail latency.

There are three common measurement approaches:

1. **Single gauge or counter:** stores one aggregate number such as "duration of the last request"; does not retain distribution.
2. **Summary:** computes quantiles on the client side; convenient for per-instance metrics, but quantiles cannot be summed to get a service-wide p95.
3. **Histogram:** stores counts per value range; Prometheus can aggregate across multiple instances and estimate quantiles/SLO compliance at query time.

Native histograms are how Prometheus represents a histogram as a **first-class sample type**, making storage, transport, and querying of distributions more consistent.

### 1.2. Series, Samples, and Native Histogram Values

A time series is identified by **metric name + label set**. On each successful scrape, Prometheus appends a sample at a timestamp.

With the metric:

~~~text
http_request_duration_seconds{service="checkout",route="/pay",method="POST"}
~~~

- **Name and labels** identify the series.
- **Timestamp** specifies when the sample was collected.
- **Sample value** can be a regular float or a native histogram.
- If it is a native histogram, the sample contains multiple numeric fields and bucket data rather than a single float value.

Conceptual illustration of **one native histogram sample** after five observations; this is **not actual text exposition or JSON API syntax**:

~~~yaml
series: 'http_request_duration_seconds{service="checkout",route="/pay",method="POST"}'
timestamp: "2026-12-06T02:00:00Z"
sample_type: native_histogram
value:
  count: 5
  sum: 1.67
  schema: 4
  zero_threshold: 0
  zero_count: 0
  positive_buckets: "<indexed buckets and observation counts>"
  negative_buckets: "<no negative observations>"
~~~

Labels like `service`, `route`, and `method` remain regular labels. Bucket counts are **contents inside the sample**, rather than becoming separate `le` label values. The distribution is stored per scrape timestamp; Prometheus **does not** keep the five original request records.

### 1.3. Data Flow Diagram

~~~mermaid
flowchart LR
    A["API calls Observe(duration)"] --> B["Native histogram in client"]
    B -->|"Compatible exposition"| C["Prometheus scrape"]
    C --> D["TSDB: one series, many histogram samples"]
    D --> E["rate() / sum()"]
    E --> F["histogram_count / histogram_avg / histogram_quantile / histogram_fraction"]
    F --> G["Grafana / recording rules / alerting rules"]
~~~

From application to dashboard, buckets and count/sum remain a single structure processed by PromQL. The `histogram_*` functions turn the distribution into float values for display or alerting when needed.

## 2. Structure of a Native Histogram

A typical native histogram has these components:

| Component | Meaning | Role |
|---|---|---|
| `count` | Total number of observations | Compute throughput or serve as the denominator for mean |
| `sum` | Sum of observation values | Compute average; in seconds for response times |
| `schema` | Rule defining bucket boundaries | Determines resolution and how buckets merge |
| `positive buckets` | Observation counts in positive intervals | Describes distribution of positive values |
| `negative buckets` | Observation counts in negative intervals | Supports measurements with negative values |
| `zero bucket` and `zero threshold` | Interval around 0 and corresponding count | Avoids creating many buckets near 0 and records exact 0 values |
| `counter/gauge flavor` | Whether buckets represent cumulative counters or point-in-time gauges | Determines whether `rate()` or `delta()` applies |

### 2.1. Non-Cumulative Buckets

**Classic histograms** have **cumulative** bucket counts: `le="0.3"` counts all observations ≤ 0.3 seconds; `le="1"` counts all observations ≤ 1 second.

**Native histograms** store observation counts **per individual bucket** (bucket populations), rather than representing buckets as cumulative counters with an `le` label. Empty buckets need not be stored thanks to *sparse* representation.

To visualize the five values from earlier, split them into **illustrative intervals** (these boundaries are just for learning how counting works, not an actual exponential schema):

| Interval (seconds) | Observations in Interval | Cumulative Up to Upper Bound |
|---|---|---:|
| (0, 0.1] | 1 | 1 |
| (0.1, 0.2] | 2 | 3 |
| (0.2, 0.5] | 1 | 4 |
| (0.5, 1.0] | 1 | 5 |

The middle column resembles native bucket **populations**; the last column resembles **classic cumulative bucket** counts. A native histogram also stores `count=5` and `sum=1.67` in the same sample.

### 2.2. Standard Exponential Schema and Resolution

With **standard exponential buckets**, bucket boundaries are generated by an exponential rule rather than manually picking a fixed boundary list. For an integer schema `n`, the ratio between two consecutive positive boundaries is:

\[
g = 2^{2^{-n}}
\]

The upper bound of the positive bucket with index `i` is `g^i`; the lower bound is `g^{i-1}`. Negative buckets are symmetric in sign.

Examples:

| Schema | Approx. Growth Factor Between Consecutive Boundaries | Characteristics |
|---|---:|---|
| `0` | 2.000 | Coarse, wide buckets |
| `2` | 1.189 | Moderate resolution |
| `4` | 1.044 | Finer, distinguishes close values better |
| `8` | 1.003 | Very fine, can consume more buckets and resources |

Exponential schemas are currently defined across the range **-4 to 8**. Higher schema numbers yield higher resolution, while potentially requiring more buckets if data spans a wide range. When resolution must be reduced, adjacent buckets in a finer schema can be **merged** into a coarser schema.

**Native histograms do not necessarily maintain a fixed resolution over time.** The client or Prometheus may downscale resolution to stay within a bucket limit. Merging usually loses some detail while preserving count and sum.

### 2.3. Zero Bucket and Negative Values

Native histograms support a **zero bucket** holding observations in the closed interval `[-z, +z]`, where `z` is `zero threshold`.

- If `z = 0`, the zero bucket counts exact 0 values.
- If `z > 0`, values very close to 0 can be grouped into the same bucket to save resources.
- Distributions with negative values are tracked via negative buckets, rather than clamping negative values to 0.

For instance, when measuring clock drift or temperature deltas, negative values are meaningful. When measuring **request duration**, negative values usually indicate measurement bugs or wrong units and should be discarded/flagged at the source.

### 2.4. Counter Histograms and Gauge Histograms

A native histogram can carry one of two semantics:

- **Counter histogram:** each new observation increments `count` and the corresponding bucket population; this is the common kind for request duration, payload size, or request bytes. `rate()` and `increase()` are suitable over time windows.
- **Gauge histogram:** samples describe a point-in-time distribution; buckets can rise or fall according to current state. When needing the change between gauge histogram samples, `delta()` may be appropriate. Do not blindly apply `rate()` to a gauge histogram.

Note: for counter histograms containing **negative observations**, `sum` can decrease even while `count` and bucket counts keep increasing. Therefore, reset detection must inspect **the entire histogram**, not just changes in `sum`.

## 3. Comparing Native Histogram, Classic Histogram, and Summary

| Criterion | Classic Histogram | Native Histogram | Summary with Quantiles |
|---|---|---|---|
| Data per sample | Floats across multiple `_bucket`, `_sum`, `_count` series | One structured sample containing count, sum, and buckets | Precomputed quantiles + count/sum |
| Buckets | App-configured boundaries, `le` values on separate series | Exponential schema or custom buckets | No buckets for Prometheus to recompute quantiles |
| Series per label set | Bucket count plus sum/count | Typically one native histogram series | Several series for quantiles and count/sum |
| Multi-replica p95 | Yes, by summing cumulative buckets | Yes, by summing histogram samples | Cannot get service-wide p95 by summing/averaging per-replica p95s |
| Changing quantile/query window | Yes, within bucket error | Yes, within bucket/interpolation error | Limited to client-computed quantiles and windows |
| Resolution | Depends on initial fixed boundaries | Exponential schema resolution can be chosen and downscaled | Depends on client algorithm |
| Ecosystem support | Widespread | Must verify client, scrape protocol, backend, Grafana | Widespread |

Example **classic histogram** requiring multiple float series:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",le="0.1"} 1500
http_request_duration_seconds_bucket{service="checkout",le="0.3"} 4300
http_request_duration_seconds_bucket{service="checkout",le="1"} 4900
http_request_duration_seconds_bucket{service="checkout",le="+Inf"} 5000
http_request_duration_seconds_sum{service="checkout"} 862.4
http_request_duration_seconds_count{service="checkout"} 5000
~~~

Whereas a **native histogram** can use the base name `http_request_duration_seconds` for the series containing histogram samples. Because sample data is structured, **do not fabricate exposition examples by writing structured YAML/JSON into `/metrics` text 0.0.4**: the client and scrape protocol must support the appropriate native histogram format.

### 3.1. Native Histograms with Custom Buckets: NHCB

Prometheus also supports **Native Histograms with Custom Bucket boundaries (NHCB)**. When converting a classic histogram with fixed boundaries to NHCB:

- Each label combination is stored as a structured native histogram.
- **Old bucket boundaries remain custom boundaries**; conversion does not automatically create finer exponential resolution.
- Queries on native histograms use the same `histogram_count()`, `histogram_quantile()`, and `histogram_fraction()` functions as exponential native histograms.
- Storage and series count efficiency can improve over classic, while quantile error remains influenced by the **original classic boundaries**.

**NHCB is a useful transition step** if clients cannot yet emit exponential native histograms while Prometheus already supports conversion at ingest.

## 4. Practical PromQL with Native Histograms

Suppose the application exports a counter native histogram named `http_request_duration_seconds` with labels `service`, `route`, and `method`. The following expressions assume Prometheus scraped it **as histogram samples**, not only classic `_bucket` series.

### 4.1. Requests/Second

~~~promql
histogram_count(
  rate(http_request_duration_seconds[5m])
)
~~~

`rate()` produces a histogram describing the **rate of increase** of components over the 5-minute window. `histogram_count()` extracts the rate of increase of total observations, in requests/second.

To sum instances into service throughput:

~~~promql
sum by (service) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

**Order matters:** compute `rate()` per series before `sum()` so Prometheus detects counter resets accurately per instance. Do not sum counters first and then compute `rate()`.

### 4.2. Average Latency Over 5 Minutes

~~~promql
histogram_avg(rate(http_request_duration_seconds[5m]))
~~~

An equivalent way, per series:

~~~promql
histogram_sum(rate(http_request_duration_seconds[5m]))
/
histogram_count(rate(http_request_duration_seconds[5m]))
~~~

To compute the **service-wide** average, aggregate histograms across instances first and then take the average:

~~~promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Pitfall to avoid: taking `avg()` of per-instance average latencies gives wrong results when instances handle very different request volumes. Weighting by **observation count** is required, which histogram aggregation preserves.

### 4.3. Service-Wide p95

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Here:

1. `rate()` computes the windowed histogram for each series.
2. `sum by (service)` merges distributions across replicas by service.
3. `histogram_quantile(0.95, ...)` returns a float value, **estimating** p95 from buckets.

With a **classic histogram**, the corresponding query is:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

The obvious difference is that native histograms **do not need grouping by `le`**. Do not use classic `_bucket` expressions for a native metric if the pipeline only ingests native histograms.

### 4.4. Ratio of Requests Meeting an SLO

Target: response time ≤ **300 ms** for at least 95% of requests.

~~~promql
histogram_fraction(
  -Inf, 0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

The `histogram_fraction(lower, upper, histogram)` function estimates the fraction of observations within the interval. Using `-Inf` as the lower bound includes all observations at or below the threshold, even though real latencies should be non-negative.

Fraction of requests slower than the threshold:

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

The result is a number between 0 and 1 in typical valid data scenarios. If the threshold does not coincide exactly with a bucket boundary, Prometheus **interpolates** to estimate; this is not an exact per-request count. With standard exponential buckets, interpolation differs from the linear interpolation of classic/NHCB.

### 4.5. Understanding Quantile and Fraction Error

Native histograms do not retain raw observations. If p95 lies inside a bucket covering roughly 240–310 ms, the engine must estimate a value within that bucket.

- **Standard exponential buckets:** typically use exponential interpolation for non-zero buckets.
- **Zero bucket** and **NHCB/custom buckets:** assume a uniform distribution within the relevant interval.
- **Wider buckets** yield higher uncertainty in quantile values.
- **No observations** in the histogram usually yields NaN from `histogram_quantile()`.
- `NaN` observations or anomalous bucket structures can produce info warnings or unexpected results.

The `0.95` in `histogram_quantile(0.95, ...)` denotes the **95th percentile**, not "95% business success rate."

### 4.6. Data Type Notes for Functions and Operators

| Expression | Result on Native Histograms |
|---|---|
| `rate(native_counter_histogram[5m])` | Histogram representing rates of count, sum, and bucket populations |
| `histogram_count(...)` | Float: number of observations |
| `histogram_sum(...)` | Float: sum of observed values |
| `histogram_avg(...)` | Float: mean |
| `histogram_quantile(...)` | Float: estimated quantile |
| `histogram_fraction(...)` | Float: estimated fraction |
| `sum by (...) (histogram_vector)` | Merged histogram by labels |
| `avg by (...) (histogram_vector)` | Histogram with averaged populations; **not** mean latency of observations |
| `min()`, `max()` on histogram samples | Not supported like floats; histogram elements may be dropped with annotation notices |

PromQL has specific rules when mixing floats and native histograms. For instance, `rate()` may **drop a series** if the window mixes float samples and histogram samples, accompanied by a warning annotation. This commonly occurs during migration when a series' sample type changes.

## 5. Scrape, Exposition, and TSDB

### 5.1. Scrape Pipeline Must Support Native Histograms

Prometheus has stabilized native histogram support since **v3.8**. Nevertheless, in current Prometheus 3.x releases, scraping native histograms **must be explicitly enabled** via `scrape_native_histograms: true` in configuration. Since v3.9, the legacy `--enable-feature=native-histograms` flag is no longer how ingestion is enabled; the corresponding scrape setting must be used.

Example configuration for an internal service:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scrape_native_histograms: true
    native_histogram_bucket_limit: 160
    static_configs:
      - targets:
          - "checkout-api.internal:9100"
~~~

This is an **illustrative** configuration; replace endpoints, limits, and intervals according to your actual environment. Port `9100` is only an example.

When scraping native histograms is enabled, Prometheus can prefer the appropriate protobuf protocol during content negotiation. **The client library/exporter must actually support emitting native histograms**; enabling a setting in Prometheus does not automatically turn every classic histogram in an application into an exponential native histogram.

If collecting metrics via OpenTelemetry, check whether the source emits explicit bucket histograms or exponential histograms and how the collector/backend converts them. Do not infer sample type from the metric name alone.

### 5.2. Bucket Count Limits

`native_histogram_bucket_limit` sets a cap on the number of positive/negative buckets for **one native histogram** at ingest. With the standard exponential schema, if the limit is exceeded, Prometheus can **downscale resolution** until the condition is satisfied.

This is a trade-off:

- Fewer buckets → ingest and storage costs can decrease.
- Wider buckets → quantiles/fractions can become less accurate.
- If the limit cannot be met, the scrape can **fail**; with NHCB exceeding the limit, downscaling like the standard exponential schema is not possible.

Monitor `up` and scrape errors after changing configuration. Do not set a limit too low purely to save space without checking its impact on critical SLO thresholds.

### 5.3. Storage: Fewer Series Does Not Mean Free Samples

A classic histogram with **10 finite buckets**, plus `+Inf` and the two `_sum`, `_count` series, produces **13 float series** per label set.

For example, 6 routes × 3 services × 2 environments = **36 label combinations**:

- Classic histogram: up to **36 × 13 = 468 series** for this bucket layout.
- Native histogram: logically **36 histogram series**, each sample holding multiple bucket elements.

Native histograms can sharply reduce **cardinality caused by the `le` label**. However, the size and processing cost of each histogram sample depend on the number of populated buckets, schema, scrape rate, compression, and query patterns. It is not guaranteed to be cheaper across CPU, RAM, disk, or remote write in every setup.

Even with native histograms, a `user_id` or `request_id` label changing per request still creates massive numbers of **distinct series**. Native histograms do not solve cardinality caused by poor label design.

### 5.4. Remote Write and Downstream Systems

When using remote write, both sender and receiver must support native histograms:

~~~yaml
# Partial configuration for illustration only; backend must support native histograms.
remote_write:
  - url: "https://metrics.example.invalid/api/v1/write"
    send_native_histograms: true
~~~

With remote write v1, `send_native_histograms` controls sending native histograms; with `io.prometheus.write.v2.Request` messages, native histogram support is part of the protocol and this option does not have the same effect. Read the documentation for your exact Prometheus and remote backend versions before deploying.

Also verify downstream readers such as long-term storage, federation, Grafana data sources, and query engines. That Prometheus **can store** native histograms does not automatically guarantee every downstream component processes and renders them properly.

## 6. Recording Rules and Alerting Rules

### 6.1. Storing Service-Aggregated Histograms

When multiple dashboards repeatedly query the same data, you can create a recording rule:

~~~yaml
groups:
  - name: checkout-native-histograms
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (service) (
            rate(http_request_duration_seconds[5m])
          )
~~~

This rule creates **histogram samples** aggregated by service. Dashboards can then compute p95 or request rate without merging all source series every time:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m
)
~~~

~~~promql
histogram_count(service:http_request_duration_seconds:rate5m)
~~~

Recording rules increase stored series counts, so only create aggregations that are genuinely used. Ensure the rule name clearly shows it is a **histogram rate** rather than a float latency.

### 6.2. Alerting When p95 Exceeds 300 ms with Sufficient Traffic

~~~yaml
groups:
  - name: checkout-latency-alerts
    interval: 30s
    rules:
      - alert: CheckoutLatencyP95High
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (service) (
                rate(http_request_duration_seconds[5m])
              )
            ) > 0.3
          )
          and on (service)
          (
            sum by (service) (
              histogram_count(rate(http_request_duration_seconds[5m]))
            ) > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High p95 request duration"
          description: "p95 > 300 ms and traffic > 1 request/s over a 5-minute window."
~~~

A minimum traffic condition reduces noisy alerts when observation counts are too low. Calibrate thresholds to real SLOs; `for: 10m` requires the condition to persist before transitioning to firing.

Add separate alerts for scrape failures (`up == 0`), missing metrics (`absent()` where appropriate), and telemetry quality. **Having no latency alert** when histogram data disappears **does not mean** the system is meeting its SLO.

### 6.3. Alerting on Slow Request Ratio

In some systems, the fraction of requests exceeding an SLO is easier to interpret than p95:

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[10m])
  )
) > 0.05
~~~

This query checks whether the estimated fraction of observations above 300 ms exceeds **5%**. Because native histograms interpolate within buckets, a threshold falling between two boundaries has error; verify actual resolution and observation counts before picking alert thresholds.

## 7. Practical Metric and Label Design

### 7.1. Choosing the Right Observed Quantities

Native histograms suit numeric value distributions:

- HTTP request, RPC, or database query durations (**seconds**).
- Payload or response sizes (**bytes**).
- Queue wait times, step completion times.
- Distributions of drift, error, or deltas that may be negative when the measurement model requires it.

Do not use histograms to replace event logs, tracing, or business databases. An aggregated sample does not reveal request identity, event ordering, or raw transaction data.

Illustrative pseudocode for an application; **not the API of any specific client library**:

~~~text
histogram = create_native_histogram(
    name = "http_request_duration_seconds",
    help = "Time spent handling HTTP requests.",
    labels = ["service", "route", "method"]
)

start = monotonic_clock()
handle_request()
duration_seconds = monotonic_clock() - start

histogram.with_labels(
    service = "checkout",
    route = "/pay",
    method = "POST"
).observe(duration_seconds)
~~~

Use a **monotonic** clock to measure duration, avoiding disruption when the system wall clock jumps. Applications should normalize `route` using templates like `/orders/{id}` rather than putting real IDs into labels. Measure both successful and failed requests if the SLO is defined over all traffic.

### 7.2. Estimating Cardinality and Resolution

Two budgets need separate management:

1. **Series count:** product of label values, targets/replicas, and metrics. Do not put `user_id`, `request_id`, email, dynamic full URLs, tokens, or arbitrary error messages in labels.
2. **Buckets per histogram sample:** influenced by value range, schema, zero threshold, and actually observed values.

If increasing resolution also sharply increases observed bucket counts, scrape/ingest/TSDB/remote-write costs can climb. If lowering resolution too far, p95 and SLO ratios easily drift. Select resolution by benchmarking on **representative distributions**, not merely by counting active series.

### 7.3. When Native Histograms May Not Yet Be the Best Fit

- Current clients/exporters or remote backends do not support native histograms and upgrading carries substantial operational risk.
- An SLO threshold must be counted at an **exact boundary**; a classic histogram with an `le` bucket right at the threshold computes that ratio directly, whereas standard exponential native histograms may require interpolation.
- Data has many special patterns or an extremely wide spread causing high bucket counts/costs; schema and limits must be tuned.
- Long-term compatibility is required with legacy dashboards and alerts querying `_bucket`.

In these situations, you can keep classic histograms temporarily or convert to NHCB before changing the entire pipeline.

## 8. Migrating Safely from Classic to Native

### 8.1. Check Support Layer by Layer

Before making changes:

1. **Instrumented service:** does the library support exponential native histograms or dual classic/native output? Which exact version?
2. **Exposition:** which format carries structured histogram samples? Do not assume every existing text endpoint is sufficient.
3. **Prometheus:** version, `scrape_native_histograms`, bucket limits, scrape protocol, and target health.
4. **Remote write/storage:** do the receiver and format understand native histograms?
5. **PromQL/Grafana:** do dashboards, rules, and query backends handle `histogram_*` functions?

### 8.2. When Only Classic Is Available: Convert to NHCB

If an application only emits classic histograms, ingesting as NHCB can be configured like this:

~~~yaml
scrape_configs:
  - job_name: checkout-legacy
    convert_classic_histograms_to_nhcb: true
    static_configs:
      - targets:
          - "checkout-legacy.internal:9100"
~~~

Classic buckets are converted to NHCB upon scraping; **custom boundaries** defined by the application are preserved. If classic `_bucket` series must remain in parallel during a transition period, inspect `always_scrape_classic_histograms` along with its cost and duplicate-data implications. Do not blindly enable dual scraping everywhere.

### 8.3. Recommended Migration Sequence

1. **Inventory:** list histogram metrics, dashboards, recording/alerting rules, SLOs, and remote write destinations.
2. **Scoped trial:** enable native histograms on a few targets; verify sample type, scrape duration, `up`, bucket counts, and data size.
3. **Cross-check queries:** using the same traffic and window, compare count, average, p95, and SLO ratios against classic.
4. **Migrate PromQL:** replace `rate(metric_bucket[...])` + `by (le, ...)` with `rate(metric[...])` + business label aggregations; use `histogram_count`, `histogram_sum` when floats are needed.
5. **Watch continuity:** if the same series switches from float to histogram, `rate()` over a mixed window may return no result. Watch dashboards and rules during the transition.
6. **Roll out gradually:** verify remote write, Grafana, storage, and alerts before enabling across all targets.
7. **Decommission legacy config:** remove unneeded classic paths only after downstream consumers have been updated.

When changing histogram layout or schema, do not treat percentiles across the two phases as identical measurements if resolution and interpolation changed.

## 9. Diagnosing Common Failures

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| Queries on `metric_bucket` have no data | Only ingesting native histograms, classic buckets gone | Check base metric name, try `histogram_count(rate(metric[5m]))` |
| `histogram_quantile` returns NaN | No observations yet, metric absent, or unsuitable data | Check `histogram_count(rate(...))`, `up`, query warnings, and traffic |
| Service p95 skewed when adding replicas | Averaging per-instance p95s | `sum by (service) (rate(histogram[5m]))` before `histogram_quantile` |
| Query returns empty after migration | Window mixes float and histogram samples | Check warning annotations, cutover timing; do not force both sample types into one calculation |
| Scrape fails after enabling native | Incompatible client/protocol, bucket limit too low, or buggy exporter | Check target scrape errors, content negotiation, `native_histogram_bucket_limit` |
| Storage grows despite fewer series | Histogram samples have many buckets, frequent scrapes, many labels, or costly remote write | Trim labels and tune resolution reasonably, check bucket counts and WAL/TSDB size |
| `histogram_fraction` does not exactly match slow requests | SLO boundary lies inside a bucket and must be interpolated | Check schema and buckets near threshold; determine acceptable error |
| Dashboard fails to render histogram | Panel or backend expects float samples, lacks histogram visualization support | Switch to `histogram_count`, `histogram_avg`, `histogram_quantile` or use supported panels |

A useful investigation rule is to trace from **application endpoint → scrape status → sample type in TSDB → PromQL expression → returned data → Grafana panel**. For a missing metric, do not start by tweaking the p95 formula if scraping hasn't succeeded.

## 10. Self-Check Exercises

**Exercise 1 — Why merge distributions before computing p95?** Two instances process 1,000 and 10 requests respectively in 5 minutes. Each instance has a different p95. Does the arithmetic mean of the two p95s represent the service-wide p95?

*Hint:* No. The two instances contribute vastly different observation counts, and quantiles are not linearly additive. Use `histogram_quantile(0.95, sum by (service)(rate(http_request_duration_seconds[5m])))`.

**Exercise 2 — Distinguish classic vs. native buckets.** Classic has bucket `le="0.3"` equal to 1,500. Native has a single bucket holding 300 observations in an interval near 300 ms. Do the two numbers share the same semantics?

*Hint:* No. Classic buckets are **cumulative up to the upper bound**; native bucket populations are observation counts **within that specific interval**.

**Exercise 3 — SLO 95% ≤ 300 ms.** You have a native histogram with labels `service`, `route`, `instance`. Write an expression estimating the fraction of requests above 300 ms by service over 10 minutes.

~~~promql
histogram_fraction(
  0.3, +Inf,
  sum by (service) (
    rate(http_request_duration_seconds[10m])
  )
)
~~~

Explain why the value is only an estimate when the threshold does not coincide with a bucket boundary.

**Exercise 4 — Bucket limit.** After setting a low `native_histogram_bucket_limit`, memory dropped but p95 near the SLO threshold shifted noticeably. Why?

*Hint:* Exponential histograms can be downscaled at ingest; wider buckets increase interpolation uncertainty. Pick a limit based on acceptable error and test with real distributions.

## 11. Deployment Checklist

- [ ] Understand the difference between float samples and structured native histogram samples.
- [ ] Metric has clear units, bounded labels, and no dynamic IDs.
- [ ] Identify whether it is a counter histogram or gauge histogram; apply `rate()` or `delta()` accordingly.
- [ ] Verify client library, exposition format, Prometheus scrape, and remote backends all support native histograms.
- [ ] Budget for both series count **and** buckets per sample.
- [ ] PromQL applies `rate()` before `sum()`; never averages replica p95s.
- [ ] Dashboards distinguish count, average, p95, and SLO fraction; recognize quantile/fraction values are estimates.
- [ ] Have alerts for `up`, missing data, and minimum traffic so missing telemetry is not treated as healthy.
- [ ] If converting classic → NHCB, understand custom boundaries do not become exponential boundaries.
- [ ] Cross-checked queries and evaluated disruption from mixed float/histogram samples during migration.
- [ ] Verified Grafana, recording rules, alerting rules, retention, and remote write after conversion.

**Key takeaway:** Native histograms allow a single sample to hold an entire distribution so Prometheus can store and aggregate more efficiently across time and labels. They reduce `_bucket` series counts and make histogram PromQL cleaner, yet **do not recover individual raw observations, do not eliminate label-driven cardinality, and do not guarantee exact quantiles**.

## References

- [Prometheus — Native Histograms: Data Model and Specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Histograms and summaries: classic, native and NHCB](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — PromQL query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Configuration: scrape and remote write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/)
