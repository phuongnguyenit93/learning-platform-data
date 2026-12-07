# Histogram Bucket Selection and Export Volume Impact

Histograms are the appropriate instrument for measuring the distribution of a quantity such as request processing duration, database query latency, payload size, or queue wait time. When an observation is recorded, the SDK updates the corresponding count, sum, and bucket. How bucket boundaries are chosen determines distribution detail, percentile/SLO accuracy, and the amount of data that must be exported to the OpenTelemetry Collector or backend.

In Java/Spring Boot applications, a histogram can be configured using an OpenTelemetry SDK `View` or through supported instrumentation settings. You should not add huge numbers of buckets just to make charts look more detailed: each bucket adds data inside every histogram data point, while every combination of Resource/attributes creates another data point. If the backend converts histograms into Prometheus classic format, buckets can also turn into separate time series.

## 1. What Does a Histogram Record?

A histogram collects multiple observed values and aggregates them into a distribution. For instance, with a request duration metric, each request records an observation such as `0.042` seconds or `0.310` seconds. The SDK does not need to send every individual observation; it updates the histogram's aggregation.

A histogram data point typically includes:

- `count`: total number of observations.
- `sum`: sum of observed values.
- `explicit_bounds`: bucket boundaries when using an explicit histogram.
- `bucket_counts`: number of observations falling into each bucket.
- Resource and attributes identifying the service, instrument, and data point dimensions.
- Timestamps and temporality to interpret the interval the data represents.

For example, a service records processing duration for `POST /orders/{orderId}`. The histogram shows how many requests completed in each duration range, enabling the backend to construct distributions and estimate percentiles.

## 2. How Explicit Bucket Boundaries Work

An explicit histogram uses an ascending list of boundaries. With boundaries `[0.1, 0.2, 0.5]`, the histogram has four buckets:

| Bucket | Value range | Meaning |
|---|---|---|
| 1 | `(-∞, 0.1]` | Observations no greater than 100 ms |
| 2 | `(0.1, 0.2]` | Over 100 ms and no greater than 200 ms |
| 3 | `(0.2, 0.5]` | Over 200 ms and no greater than 500 ms |
| 4 | `(0.5, +∞)` | Greater than 500 ms |

With `B` boundaries, the number of elements in `bucket_counts` is `B + 1`. The final bucket counts observations greater than the last boundary. Boundaries must be strictly ascending; avoid duplicates or out-of-order values.

```mermaid
flowchart LR
    A[Observation] --> B{Where does the value fall?}
    B -->|<= 0.1 s| C[Bucket 1]
    B -->|0.1 - 0.2 s| D[Bucket 2]
    B -->|0.2 - 0.5 s| E[Bucket 3]
    B -->|> 0.5 s| F[Bucket 4]
    C --> G[Histogram aggregation]
    D --> G
    E --> G
    F --> G
```

In the OpenTelemetry data model, `bucket_counts` are counts across non-overlapping intervals. When a backend converts to a Prometheus classic histogram, buckets are typically represented as cumulative counts under the `le` label; do not confuse these two representations.

## 3. Choosing Buckets by Operational Questions

Buckets should answer the questions operators actually need. For request duration, common questions include:

- How many requests finish under 100 ms?
- What fraction of requests meet the 300 ms target?
- How many requests exceed 1 second?
- Does the distribution have a long tail out to 5 or 10 seconds?
- After releasing a new version, in which range did latency distribution shift?

There is no single optimal boundary set for every application. A cache-read API may sit mostly within a few milliseconds; a payment or reporting endpoint may take several seconds. Choose boundaries from distributions measured in staging/production, SLOs, and investigation requirements.

Example boundaries for HTTP duration in seconds:

```text
0.005, 0.010, 0.025, 0.050, 0.075,
0.100, 0.200, 0.300, 0.500, 0.750,
1.000, 2.500, 5.000, 10.000
```

This is an illustrative set of values. If the SLO is 300 ms, having a `0.300` boundary allows counting exact observations at or below that threshold from bucket counts. If the SLO is 250 ms, add a `0.250` boundary rather than estimating the fraction by interpolating inside the `(0.2, 0.3]` bucket.

## 4. Placing a Bucket Boundary at SLO Thresholds

Suppose the objective is for 99% of requests to complete within 300 ms. If the histogram has a `0.300`-second boundary, the proportion of observations meeting the threshold can be calculated directly from the buckets at or below that boundary.

If the nearest boundaries are `0.250` and `0.500`, it is impossible to know exactly how many requests fell into `0.250–0.300` from the aggregated buckets alone. The backend can interpolate percentiles, but results inside a bucket are estimates, not exact counts at the threshold.

Therefore:

1. List latency SLOs and alerting thresholds.
2. Include each critical threshold in the boundaries.
3. Add finer buckets around common distribution regions if shape analysis is needed.
4. Add larger buckets to observe long tails and timeouts.
5. Do not pack dense buckets in regions that do not affect operational decisions.

Bucket boundaries at SLOs are especially helpful for error budget burn and latency objective compliance. Ensure backend queries use the right histogram and temporality semantics.

## 5. Latency Distribution Dictates Bucket Density

A boundary set should reflect where observations actually cluster. If most requests finish in 10–100 ms, having only one `[0, 1]` second bucket hides most differences. Conversely, creating hundreds of buckets in 10–100 ms when requests rarely vary there increases payload size with little decision-making gain.

A practical design approach:

- Use denser buckets around common latency regions and SLO thresholds.
- Use sparser buckets in the long tail.
- Cover values above expected timeouts to detect outliers.
- Ensure the highest finite boundary is not far below valid durations.
- Inspect real distributions after deployment and adjust intentionally.

For example, an API with p50 around 40 ms, p95 around 250 ms, and occasional spikes up to 8 seconds may need several boundaries below 500 ms, followed by sparse marks at 1, 2.5, 5, and 10 seconds.

## 6. Histograms and Percentiles

Histograms do not store every raw observation. Backends use bucket counts, sum, and count to estimate quantiles such as p50, p90, p95, or p99. Accuracy depends on how observations are distributed within buckets and the backend's interpolation algorithm.

If p95 falls inside the `(0.2, 0.3]` bucket, the histogram does not expose exact individual values inside that interval. The backend must interpolate or approximate. Narrower buckets near target percentiles generally yield finer estimates at the cost of larger payloads.

Do not create tiny buckets across the entire range just to refine p99. Identify target percentiles, SLOs, and instrument ranges upfront; increase resolution only in meaningful regions.

## 7. Impact of Bucket Count on OTLP Payload

For an explicit histogram with `B` boundaries, each data point carries:

- `B` values in `explicit_bounds`.
- `B + 1` counts in `bucket_counts`.
- Fixed fields such as count, sum, timestamp, and flags; optionally min/max if provided.

Hence, increasing boundary count increases encoded elements per data point. Roughly speaking, the numeric array portion scales as `O(B)` per data point; this excludes Resource, attributes, protobuf framing, compression, and other metadata.

For example:

| Boundary count (`B`) | Bucket count entries (`B+1`) | Total numeric elements in both arrays |
|---:|---:|---:|
| 4 | 5 | 9 |
| 8 | 9 | 17 |
| 14 | 15 | 29 |
| 30 | 31 | 61 |
| 50 | 51 | 101 |

Increasing from 14 to 50 boundaries raises the elements across the two arrays from 29 to 101 per data point—about 3.5x for the bucket arrays. Total OTLP request size does not necessarily scale at that exact ratio because protobuf encoding, count magnitudes, compression, and other fields also contribute.

Important: in OTLP explicit histograms, adding buckets does not create a new metric instrument or a new Resource/attribute series. It makes each series' data point larger. When converted to Prometheus classic histograms, each bucket is usually exposed as a separate time series, so series counts also grow with bucket counts.

## 8. Series Count and Bucket Count Are Two Distinct Factors

Total histogram data volume depends on at least two factors:

1. The number of histogram data points per cycle, typically matching the number of Resource and attribute combinations.
2. The number of boundaries per histogram data point.

If a metric has 200 service/route/status combinations and 14 boundaries, each collection contains up to 200 histogram data points, each with 15 bucket counts. Adding `request.id` to attributes and creating 100,000 new combinations causes data points to explode even if bucket counts remain unchanged.

A simple estimation model:

\[
Payload_{histogram} \propto N_{series} \times (2B + 1) \times F
\]

Where:

- `N_series` is the number of Resource/attribute combinations emitting data points in the export interval.
- `B` is the number of explicit boundaries.
- `2B + 1` roughly represents the number of elements in explicit bounds and bucket counts (`B + B + 1`).
- `F` is the number of export/collection cycles over the period considered.

This is a relative comparison model, not an exact byte formula. Count, sum, timestamps, Resource, scope, attributes, encoding, and compression alter actual payload sizes.

Controlling attribute cardinality is just as important as picking buckets. Use template-based `http.route`, method, status code, and environment; never use request ID, trace ID, or user ID as metric dimensions.

## 9. OTLP Explicit Histograms vs. Prometheus Classic Histograms

OTLP stores a histogram data point with `explicit_bounds` and `bucket_counts` arrays. When converted to Prometheus classic exposition, each boundary generates a bucket series with the `le` label, plus a `+Inf` bucket and `_sum`/`_count` series.

With `B` explicit boundaries, a classic histogram typically yields roughly `B + 1` bucket series plus `_sum` and `_count` for every label combination. Thus, a histogram with 14 boundaries can produce 17 series per label set in classic representation.

This differs from OTLP backends storing native histogram data points, where buckets remain part of the data point rather than separate series per boundary. Actual costs depend on the exporter, backend, remote-write path, and how the backend stores histograms.

When converting OTLP to Prometheus, verify:

- Whether histograms are exported as classic or native histograms.
- Whether all explicit boundaries are preserved or if the exporter/backend applies another configuration.
- Whether label/resource translation introduces extra dimensions.
- How `+Inf`, `_sum`, and `_count` are represented.
- Whether percentile queries use the proper bucket semantics.

## 10. Configuring Explicit Buckets with OpenTelemetry Java SDK Views

When the application owns the SDK, a `View` can apply aggregation boundaries to a selected histogram instrument. The example below configures a custom payment processing duration metric in seconds:

```java
import java.util.Arrays;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(
        InstrumentSelector.builder()
            .setName("app.payment.processing.duration")
            .setType(InstrumentType.HISTOGRAM)
            .build(),
        View.builder()
            .setAggregation(Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.005, 0.010, 0.025, 0.050,
                    0.100, 0.200, 0.300, 0.500,
                    1.000, 2.500, 5.000, 10.000)))
            .build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();

Meter meter = openTelemetry.getMeter("payment-instrumentation");
DoubleHistogram duration = meter.histogramBuilder(
        "app.payment.processing.duration")
    .setUnit("s")
    .setDescription("Payment processing duration")
    .build();

duration.record(elapsedNanos / 1_000_000_000.0, attributes);
```

This example illustrates the OpenTelemetry Java SDK API; wire `meterProvider` into the `OpenTelemetrySdk` that owns the pipeline and supply `openTelemetry`, `elapsedNanos`, and `attributes` in your application. Verify packages/APIs against your SDK version. If the Java Agent or Spring Boot starter owns the SDK, do not create a second provider just to register a `View`; use the `View`/configuration mechanism supported by that agent/starter version or manage SDK ownership consistently.

The `View` selector scopes aggregation by instrument name/type. Align boundaries with the instrument unit: if the unit is seconds, boundary `0.300` is 300 ms; if the unit is milliseconds, the same threshold must be `300`. Do not mix units across services.

## 11. Histograms Following Semantic Conventions

For HTTP server request duration, prefer the standard metrics and attributes from the OpenTelemetry semantic conventions of your version instead of inventing similar custom names. HTTP duration metrics use seconds in current semantic conventions. Routes should use templates like `/orders/{orderId}` rather than raw paths.

If using standard metrics emitted by the Java Agent or Spring Boot instrumentation, verify how `View` configuration applies to that instrument. Do not create an additional parallel custom histogram for the same duration just to have different boundaries if doing so doubles telemetry volume without a clear purpose.

When multiple services emit the same logical metric, standardize:

- Metric name and unit.
- Attribute keys and data types.
- Route templates and status/error normalization.
- Bucket boundaries or aggregation strategy.
- Temporality and how the backend computes percentiles.

If each service uses different boundaries, backends may struggle to merge or compare distributions. Some backends support merging histograms with differing schemas, while others have limits or require conversion; check behavior before deploying.

## 12. Choosing Bucket Counts by Need

There is no fixed bucket count that works for every metric. A starting guide:

| Need | Design direction |
|---|---|
| Only need fraction meeting one SLO | Boundary at the SLO and a few surrounding buckets |
| Track p50/p95/p99 | Denser buckets where target percentiles commonly fall |
| Observe timeouts/long tails | Add sparse boundaries in large ranges |
| Compare across services | Share boundaries, units, and attributes |
| Constrain network/storage | Trim buckets that do not serve queries or decisions |
| Prometheus classic backend | Account for series count multiplying with bucket count |
| OTLP native histogram | Evaluate payload per data point and backend support |

For duration histograms, 8–15 boundaries can be a reasonable starting point in many cases, though actual distributions and SLOs must be measured. Do not treat this count as a mandatory standard.

## 13. Explicit Histograms vs. Exponential Histograms

Explicit histograms use boundaries chosen by the implementer. Exponential histograms use power-based bucket structures with a scale factor, capable of covering wide value ranges without enumerating every fixed boundary.

| Characteristic | Explicit histogram | Exponential histogram |
|---|---|---|
| Boundaries | Fixed list of boundaries | Scaled/exponential buckets |
| Exact SLO threshold control | Direct if a boundary sits at the threshold | May not align exactly with arbitrary thresholds |
| Wide dynamic range | Must manually add large boundaries | Covers multiple orders of magnitude |
| Payload | Grows with boundary and bucket counts | Depends on populated positive/negative buckets and scale |
| Backend support | Widespread, though mappings differ | Requires backend/exporter support for native exponential histograms or conversion |

Exponential histograms can remove the need to configure a long list of boundaries, yet are not automatically smaller or better. If measuring exact proportions below a specific SLO, an explicit boundary at the threshold may be easier to interpret. If value ranges are very wide or distributions shift dramatically, exponential histograms are worth evaluating.

Do not convert histograms between formats without checking accuracy, scale, temporality, and backend compatibility. An exporter may convert exponential histograms to another format with changes in resolution or payload.

## 14. Temporality and Export Interval

Histograms can be exported with cumulative or delta temporality depending on the SDK reader/exporter and backend:

- **Cumulative:** bucket counts, count, and sum represent cumulative totals since the metric stream's start time.
- **Delta:** values represent observations within a single collection interval.

Temporality does not change configured boundaries, though it affects how data is interpreted and stored across exports. Do not sum consecutive cumulative points as though they were delta. When the Collector forwards or backends convert histograms, temporality semantics must be preserved.

Shorter collection/export intervals send more histogram data points per second. With `N` series and collection every `T` seconds, average data points per second are roughly `N/T` when all series have activity. Bucket counts multiplied by data points create payload growth proportional to export frequency.

Shortening intervals makes dashboards fresher at the expense of higher network, CPU, ingest, and storage load. Choose intervals based on change-detection needs rather than defaults alone.

## 15. Cardinality Multiplies Histogram Cost

Bucket count is not the only factor making metrics expensive. Each attribute combination produces a separate data point. If a metric carries `service.name`, `http.route`, `http.request.method`, `http.response.status_code`, and `deployment.environment.name`, actual combinations determine the number of histogram streams.

Do not place nearly unique values into histogram attributes:

- `request.id`
- `trace_id` or `span_id`
- `user.id` or `session.id`
- `order.id`, `payment.id`, or transaction ID
- Raw URLs/query strings or exception messages

Those values belong in controlled traces/logs. Use route templates and bounded error groups so metrics can aggregate properly.

For example, if a histogram has 12 boundaries, each data point has 13 bucket counts. With 100 series, one collection sends 100 data points; adding request ID and creating 50,000 series jumps data points from 100 to 50,000 while each data point still carries the same bucket counts. Therefore, cardinality control and bucket selection must be done together.

## 16. Batching and Payload Limits at the Collector

The Collector `batch` processor groups metric data points into larger export requests. It does not reduce bucket counts inside a histogram; each histogram data point still carries the boundaries and bucket counts produced by the SDK.

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch/metrics:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 5s

exporters:
  otlp/metrics_backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch/metrics]
      exporters: [otlp/metrics_backend]
```

`send_batch_size` triggers sending; `send_batch_max_size` caps the item count in a batch, not the byte limit. If histogram data points are large due to many boundaries or attributes, a batch with few data points can still have a large payload.

Measure actual request sizes, export latency, queue pressure, and backend ingest. Do not merely raise batch size to lower request counts if you are already hitting message size limits. If needed, reduce bucket counts, cardinality, or batch size based on measurements.

## 17. Example Comparison of Two Bucket Configurations

Suppose the same service has 300 histogram series and exports every 10 seconds.

| Configuration | Boundaries | Bucket counts per data point | Data points per export | Total bucket count values per export |
|---|---:|---:|---:|---:|
| A — compact | 8 | 9 | 300 | 2,700 |
| B — detailed | 24 | 25 | 300 | 7,500 |

Configuration B sends roughly 2.78 times as many bucket count values as A, excluding boundary arrays, attributes, and overhead. If series counts grow 10x due to high-cardinality dimensions, both configurations scale data volume proportionally.

If an SLO requires a boundary at 300 ms that configuration A lacks, add just that needed boundary rather than expanding the entire list from 8 to 24. Choose buckets based on questions to answer, not by maximizing counts.

## 18. Bucket Design Process

A workflow applicable to each histogram:

1. Identify the quantity and unit, such as request duration in seconds.
2. Identify SLOs, alert thresholds, and target percentiles.
3. Collect actual distributions from test/staging or existing metrics.
4. Pick denser boundaries around common data regions and SLO thresholds.
5. Add sparse boundaries in the long tail.
6. Count bucket entries (`B+1`) and estimate payload per data point.
7. Estimate series counts from Resource/attributes and export interval.
8. Verify whether the backend stores OTLP native histograms or Prometheus classic series.
9. Configure `View` or instrumentation in line with the SDK/agent owner.
10. Run representative load and measure payload bytes, request rate, CPU, memory, and ingest/storage costs.
11. Weigh percentile/SLO accuracy against cost.
12. Standardize boundaries across services sharing the same metric semantics.

## 19. Testing and Post-Deployment Observation

Testing histograms must validate both semantics and cost:

- Record observations below, equal to, and above each boundary.
- Confirm `count` equals the sum of bucket counts.
- Confirm the final bucket captures values above the highest boundary.
- Verify sum and unit consistency.
- Confirm SLO thresholds have exact boundaries.
- Validate p50/p95/p99 against known data distributions.
- Check OTLP payload sizes with expected series and bucket counts.
- Verify Prometheus classic/native histogram conversion if used.
- Verify attributes contain no request/user/trace IDs.
- Check Collector batch/export queues and backend ingest under load.

In production, monitor:

- Histogram stream/data point counts.
- OTLP request sizes and exported bytes.
- Export request rate, latency, retries, and dropped points.
- Series count and cardinality per metric/attribute.
- Backend ingest volume, storage growth, and query latency.
- Bucket distribution shifts across service versions/environments.

Internal metric names and how backends display histograms vary by version. Inspect data from your actual Collector/exporter/backend rather than relying on fixed metric names or byte formulas.

## 20. Common Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| p95 shifts sharply when changing buckets | Percentile sits inside a wide bucket and backend interpolates differently | Add boundaries near target percentiles/SLOs |
| Cannot compute exact fraction under SLO | No boundary at the SLO threshold | Add a boundary at the threshold and verify query |
| OTLP metric payload grows | Too many boundaries, series, or high export frequency | Measure each factor and trim unneeded pieces |
| Prometheus series grow with buckets | Classic histograms create separate bucket series | Trim buckets, consider native histograms, and check backend support |
| Histogram points are dropped | Payload/series exceed SDK, Collector, or backend limits | Reduce cardinality/buckets and check limits |
| Services cannot merge histograms | Differing boundaries, units, or temporality | Standardize schemas and `View` configuration |
| Final bucket always increases | Highest boundary is below actual tail latency | Add long-tail buckets or adjust measurement range |
| Payload large despite few series | Each data point has many buckets or large attributes | Remove unneeded buckets and shrink attributes |
| Metric has abnormally many series | Unique IDs added to attributes | Remove request/user/trace IDs from metric dimensions |
| Wrong dashboard after temporality change | Backend interprets cumulative as delta or vice versa | Check temporality and query semantics |

## 21. Production Checklist

- [ ] Metric has a clear unit and meaning.
- [ ] Boundaries are ascending and fit real distributions.
- [ ] A boundary exists at every critical SLO threshold.
- [ ] Bucket resolution focuses on target percentile regions.
- [ ] Long-tail buckets exist for timeouts/outliers.
- [ ] Bucket count is evaluated alongside series count and export interval.
- [ ] No request ID, user ID, trace ID, or raw URL in metric attributes.
- [ ] Services sharing metric semantics use consistent units/boundaries.
- [ ] `View` targets the right instrument without creating duplicate SDK/providers.
- [ ] Backend storage mode (OTLP histogram vs. Prometheus classic/native) is verified.
- [ ] Bucket counts, count, sum, and temporality are verified.
- [ ] Payload bytes, export latency, ingest volume, and storage growth are measured.
- [ ] Collector batch size stays within actual payload limits.
- [ ] Dropped points, cardinality, and export failures are monitored.
- [ ] Bucket changes have a plan to evaluate dashboards/queries and costs.

## 22. Design Principles

Choose histogram boundaries around SLOs, real distributions, and operational questions. An explicit histogram with `B` boundaries produces `B+1` bucket counts; more boundaries make each data point larger. In OTLP, this primarily increases histogram data point payload; when converted to Prometheus classic format, buckets can also multiply time series counts. Total cost further scales with Resource/attribute combinations and collection/export frequency.

Place exact boundaries at measured SLO thresholds, add resolution near critical percentiles, and use fewer buckets where analytical value is low. Control metric cardinality, standardize units/boundaries across services, verify `View`/SDK ownership, and measure real payloads through the Collector to the backend. Keep only buckets that drive decisions; per-request details belong in traces and logs rather than turning histograms into an event store.
