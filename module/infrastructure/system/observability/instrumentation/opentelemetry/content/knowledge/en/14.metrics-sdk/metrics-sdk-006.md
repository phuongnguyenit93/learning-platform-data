# Exponential Histogram and Receiver Compatibility

Histogram is the right instrument for observing distributions of latency, payload size, or processing duration. In OpenTelemetry, a Histogram can be aggregated as an explicit bucket histogram or an exponential histogram. Explicit histograms use bucket boundaries preselected by the operator; exponential histograms use a base-2 bucket structure to adapt to wide value ranges without declaring dozens of fixed boundaries.

Exponential histograms are useful when data distributions shift with load, span both very small and very large values, or need relative precision maintained across many orders of magnitude. However, these benefits materialize only when the entire path supports this data type: the Java SDK must generate the proper aggregation, the exporter must encode it correctly in OTLP, the Collector must preserve or convert it properly, and the backend must ingest and query exponential histograms.

## 1. Why Exponential Histograms Exist

An explicit histogram requires a list of bucket boundaries—for instance, latencies under 10 ms, 10–25 ms, 25–50 ms, 50–100 ms, and over 100 ms. This works well when boundaries tie directly to known SLOs or operational thresholds. However, if values span a wide range, a fixed boundary list may require a huge number of buckets to distinguish small values while still covering large ones.

An exponential histogram partitions the value domain into buckets whose widths grow exponentially. With base-2 buckets, each bucket step maintains a stable proportional relationship to the previous step. This structure covers multiple orders of magnitude with a bounded number of buckets while preserving nearly uniform relative accuracy across both positive and negative domains.

For example, processing times can range from a few microseconds to tens of seconds under heavy load or slow dependencies. An exponential histogram can represent this wide range without manually defining boundaries for every narrow sub-interval.

## 2. Structure of an Exponential Histogram

An exponential histogram data point contains these core fields:

- `count`: total number of recorded measurements.
- `sum`: sum of values if provided.
- `scale`: resolution of the exponential bucket grid.
- `zero_count` and `zero_threshold`: count of values falling near zero.
- `positive` buckets: buckets for positive values.
- `negative` buckets: buckets for negative values.
- `min` and `max` if provided by the aggregation/exporter.
- Timestamp, start timestamp, attributes, and exemplars per the data model.

For positive buckets, boundaries are determined from a base derived from `scale`. The closer the base is to 1, the narrower the buckets and the higher the resolution. The base can be described by the formula:

\[
base = 2^{2^{-scale}}
\]

Each bucket represents a contiguous range bounded by consecutive powers of `base`. Negative buckets are organized symmetrically by absolute magnitude; values near zero are grouped into the zero bucket according to `zero_threshold`. This partitioning handles distributions with both negative and positive values, although for typical latency or size metrics, measurements are non-negative.

`count` must match the total number of measurements across positive buckets, negative buckets, and the zero bucket. When inspecting data, do not look at `scale` alone; examine bucket offsets, counts, and the zero region to understand the distribution properly.

## 3. Scale and Bucket Count Limits

`scale` controls the granularity of an exponential histogram. Under Default Aggregation, Histograms typically use explicit bucket histograms; to produce an exponential histogram, select this aggregation via a View or exporter/autoconfigure configuration if supported by your version:

- Higher scale creates narrower buckets across the same value range, preserving finer resolution.
- Lower scale creates wider buckets, reducing the number of buckets stored.
- Scale can be lowered when needed to bound bucket count; adjacent buckets are merged onto a coarser exponential grid.

The SDK typically enforces a maximum bucket count so an unusual distribution cannot cause unbounded memory and telemetry size growth. When the data range widens or bucket count exceeds the limit, the aggregation can reduce `scale` to coarsen the data. Lowering scale reduces detail while preserving total measurement counts across merged buckets.

Conceptual example: if a distribution initially has tiny buckets around 1 ms and several buckets in the seconds range, reducing scale merges adjacent buckets into wider intervals. `count` is preserved, but it is no longer possible to distinguish the narrow earlier sub-ranges precisely.

Do not assume the highest scale is always best. Bucket count, memory, batch size, bandwidth, and backend ingestion capacity all carry cost. Configuration must balance precision against resource limits and query needs.

## 4. Zero Threshold and Negative Values

An exponential histogram includes a zero region to handle values equal to or very close to zero. Values within the zero threshold are added to `zero_count` instead of being placed into positive or negative buckets. This helps when data includes many very small values or zeros.

For data containing both negative and positive signs, two separate bucket arrays preserve distribution details on both sides of zero. For example, a metric representing temperature deviation or resource delta may have negative and positive values. For latency, request duration, or payload size, negative values typically indicate invalid input and should be validated at the source rather than interpreted via a histogram.

Zero threshold is not a user-defined bucket boundary like in an explicit histogram. It is part of the exponential histogram model and determines how values near zero are classified.

## 5. Comparing Explicit Histogram and Exponential Histogram

| Criterion | Explicit bucket histogram | Exponential histogram |
|---|---|---|
| Bucket boundaries | Preconfigured list of boundaries | Generated along an exponential grid from `scale` |
| Accuracy | Depends on user-chosen boundary placement | Consistent relative accuracy across many orders of magnitude |
| Wide value ranges | May need many buckets or accept coarse regions | Adapts to wide ranges with bounded bucket count |
| Specific SLO thresholds | Easy to place a bucket right at business thresholds | Requires querying/estimating from exponential buckets |
| Coarsening | Cannot recover lost detail; changing boundaries generally requires a new aggregation | Can reduce scale by merging adjacent buckets within the same grid |
| Backend support | Generally more widespread in older metrics systems | Depends on receiver, exporter, and backend versions |
| Best fit | Dashboards/SLOs needing known fixed boundaries | Wide data ranges needing relative accuracy and coarsening capability |

No single histogram type fits every metric. If a dashboard needs an exact count of requests under a specific SLO threshold, an explicit histogram with a boundary at that threshold may be easier to interpret. If you need to observe latency or sizes with wide variance while bounding bucket counts, an exponential histogram is worth considering.

## 6. Selecting Exponential Histogram in the OpenTelemetry Java SDK

The OpenTelemetry Java SDK lets you configure Histogram aggregation via a View. For a known instrument, you can choose exponential histogram aggregation instead of the default aggregation.

Example configuring a View for a latency metric:

```java
InstrumentSelector selector = InstrumentSelector.builder()
    .setType(InstrumentType.HISTOGRAM)
    .setName("app.request.duration")
    .build();

View exponentialView = View.builder()
    .setAggregation(Aggregation.base2ExponentialBucketHistogram())
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(selector, exponentialView)
    .registerMetricReader(metricReader)
    .setResource(resource)
    .build();
```

Exact API names and overloads may depend on the OpenTelemetry Java SDK version managed in your dependency BOM. Confirm your SDK version provides `Aggregation.base2ExponentialBucketHistogram()` before using this configuration. The View applies only to instruments matching the selector; if the selector is too broad, other Histograms may switch aggregations unexpectedly.

The instrument is still created as a normal Histogram:

```java
DoubleHistogram requestDuration = meter
    .histogramBuilder("app.request.duration")
    .setDescription("HTTP request processing duration")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    handleRequest();
} finally {
    requestDuration.record(
        (System.nanoTime() - startedAt) / 1_000_000_000.0);
}
```

Application code continues recording measurements to the Histogram. The View directs the SDK to aggregate data as an exponential histogram. You do not need to rename the instrument solely because the aggregation changed, but you must verify that the backend and dashboards interpret the exported data type properly.

## 7. Combining Views with Explicit Histograms

One SDK can register different Views for different instruments or metric streams. You can keep explicit histograms for metrics needing fixed SLO boundaries and use exponential histograms for metrics spanning wide ranges. The key is ensuring selectors target the right instruments without accidentally applying the wrong aggregation to other metrics.

For example, a service might choose:

| Metric | Aggregation | Reason |
|---|---|---|
| `app.checkout.duration` | Explicit histogram | Has specific SLO thresholds requiring buckets at those boundaries |
| `app.payload.size` | Exponential histogram | Payload sizes span many orders of magnitude |
| `app.dependency.duration` | Exponential histogram | Dependency latency has wide variance |

If you need to export both representations for the same measurement simultaneously, design two distinct metric streams and naming/identity conventions clearly. Do not create two pipelines exporting the exact same metric with identical Resource and attributes and let the backend sum them as if they were independent measurement sets.

## 8. Exponential Histogram in OTLP

The OTLP Metrics Data Model includes an exponential histogram data type. When the SDK produces this aggregation and the OTLP metric exporter sends data, the payload includes fields such as scale, zero count, positive/negative bucket counts, sum, and count. This is a distinct metric point type, not an explicit histogram sent under another name.

Typical flow:

```mermaid
flowchart LR
    A[Java Histogram instrument] --> B[SDK View: exponential aggregation]
    B --> C[MetricReader]
    C --> D[OTLP exporter]
    D --> E[Collector OTLP receiver]
    E --> F[Processors]
    F --> G[Exporter]
    G --> H[Metrics backend]
```

Receiving the payload at the OTLP receiver does not guarantee that the downstream backend preserves the exponential histogram. A processor or exporter may preserve it, convert it to an explicit histogram, downsample resolution, or fail to support the data type. Check every hop rather than only verifying that the OTLP port accepted the request.

## 9. Verifying End-to-End Receiver Compatibility

Support must be evaluated across the entire path:

| Component | Question to verify |
|---|---|
| Java SDK | Does the version include exponential histogram aggregation and the required View API? |
| OTLP exporter | Does the exporter encode exponential histograms into standard OTLP metric points? |
| Collector receiver | Does the receiver version parse and preserve OTLP exponential histogram types? |
| Collector processors | Do active processors preserve the data type and required buckets? |
| Collector exporter | Does the target exporter support this data type, or does it convert/drop it? |
| Backend ingest | Does the backend accept and store exponential histograms? |
| Query/UI | Can the backend query percentiles, distributions, and render this histogram type properly? |

Do not merely ask "Does the Collector support OTLP?". OTLP supports multiple metric point types; a receiver can accept OTLP while a downstream exporter or backend still restricts data types. Similarly, a backend may ingest the points while its query engine or UI does not yet fully support percentiles or operations over exponential histograms.

### Possible Receiver Behaviors

Depending on versions and configuration, receivers/backends may:

- **Preserve the exponential histogram:** ideal when the backend natively supports exponential histograms.
- **Convert to an explicit histogram:** compatible with systems supporting only fixed buckets, though target boundaries must be chosen and exponential grid precision may be lost.
- **Reduce resolution:** merge buckets to stay within bucket limits or storage constraints.
- **Reject or drop the metric point:** occurs when the exporter/backend does not support the data type or conversion is unconfigured.
- **Ingest with limited querying:** data is stored, but some query functions or UI views do not fully understand the histogram type.

When converting to an explicit histogram, choose boundaries matching query/SLO needs. Conversion cannot recover raw sample precision already merged; percentiles computed from the converted histogram are estimates based on target buckets.

## 10. Example Collector and Receiver Configuration

The Collector can receive metrics via an OTLP receiver and forward them to a configured exporter. The example below uses an OTLP exporter to forward to an OTLP-capable backend:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  otlp/backend:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
```

This configuration illustrates the OTLP flow; `insecure: true` is appropriate only for isolated test environments. Production requires TLS and authentication per backend requirements. More importantly, the Collector's OTLP exporter can preserve exponential histograms only if the destination backend supports that data type and protocol version. Confirm exporter/backend documentation before assuming this pipeline provides full support.

If exporting to Prometheus or another metrics system, verify native exponential histogram support specifically for your exporter and server versions. An exporter may convert to classic histograms or require enabling a specific feature flag; do not infer full native support simply because a metric appears on the scrape endpoint.

## 11. Difference Between Receiving OTLP and Supporting Histogram Queries

A backend may accept OTLP exponential histograms while storing them under a different internal data model. Before using them in dashboards, verify:

- Are `count` and `sum` preserved accurately?
- Are positive, negative, and zero regions mapped properly?
- Is scale or resolution reduced?
- Do percentile calculations operate on exponential buckets or converted explicit buckets?
- Does cross-instance aggregation preserve temporality and attributes?
- Are exemplars preserved if the pipeline needs metric-to-trace linking?
- Does the query language support rate, increase, histogram quantile, or equivalent functions for this data type?

If a backend only displays an average line or total count, that does not prove full distribution query support. Test with a metric of known distribution and compare query results against expected values.

## 12. Choosing Exponential Histogram or Explicit Histogram?

Exponential histogram is appropriate when:

- Values span a wide range across multiple orders of magnitude.
- Consistent relative accuracy across the value range is desired.
- You want to bound bucket counts and accept scale reduction when data spreads out.
- Java SDK, Collector, exporter, and backend all support this data type.

Explicit histogram is appropriate when:

- Business or SLO thresholds require exact bucket boundaries.
- The current backend supports only fixed-bucket histograms.
- Compatibility with existing dashboards or metrics systems is needed.
- Operations wants direct control over bucket boundaries and already knows the key distribution range.

Do not convert all histograms to exponential solely because the API supports it. Choose based on the measured quantity, query goals, and receiver capabilities. A single service can use both types for different metrics.

## 13. Testing Exponential Histograms Before Production

Test using a distribution spanning multiple orders of magnitude—such as latencies from a few milliseconds to several seconds. Record a set of measurements with known count and sum, then inspect data at every hop.

Testing workflow:

1. Confirm the Java SDK version provides `base2ExponentialBucketHistogram()` and the View selector matches the target Histogram.
2. Generate positive, zero, and (if valid for the domain) negative measurements to verify corresponding bucket regions.
3. Inspect `count`, `sum`, `scale`, zero count, and bucket counts in SDK/OTLP output.
4. Send to the Collector and verify the receiver ingests metric points as exponential histograms.
5. Verify processors do not drop or alter data unintentionally.
6. Check whether the target exporter preserves or converts the histogram; document behavior and limits.
7. Query the backend and compare count/sum and percentiles against the known sample distribution.
8. Widen the value range to verify scale reduction or bucket limits work properly.
9. Run under high load to observe payload size, CPU, memory, and ingestion cost.
10. Verify dashboards and SLO alerts use valid operations for the stored histogram type.

In test environments, you can use the Collector debug exporter to inspect received metric points. Debug output confirms data reached the Collector, but does not replace verifying the final exporter and backend.

## 14. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| SDK still exports explicit buckets | View selector did not match or SDK version lacks the aggregation | Inspect selector, SDK version, and metric point output |
| Collector receives OTLP, but backend has no histogram | Exporter/backend does not support exponential type | Verify end-to-end support and exporter error logs |
| Histogram appears with fewer buckets | Scale was reduced or exporter converted it | Check scale, bucket limit, and conversion settings |
| Percentiles differ from raw data | Backend converted to explicit buckets or uses different estimation | Check target boundaries and percentile calculation |
| Count mismatches | Buckets lost during conversion or inconsistent aggregation/temporality | Compare counts at SDK, Collector, and backend |
| Dashboard fails to query metric | Query/UI does not support exponential histograms yet | Use compatible queries or deliberate conversion |
| Payload or ingest spikes | Scale too fine, many attribute sets, or many streams | Bound buckets/cardinality and review Views |
| Metric dropped at Collector | Unsupported processor/exporter or misconfigured pipeline | Check component versions, logs, and pipeline config |

## 15. Deployment Decision Process

Before enabling exponential histograms for a Java/Spring Boot service, follow this order:

1. Select a metric with a suitable distribution, typically latency or size spanning a wide range.
2. Determine whether current explicit histograms already satisfy SLO and query requirements.
3. Verify the OpenTelemetry Java SDK version and View aggregation configuration.
4. Verify the OTLP exporter emits standard exponential histograms.
5. Check the Collector receiver, processors, and destination exporter.
6. Confirm the backend ingests, stores, queries, and visualizes the data type.
7. Run tests with a known distribution, checking count/sum/percentiles and scale.
8. Measure resource cost, payload size, and cardinality.
9. Roll out broadly only once dashboards, alerts, and operational runbooks support the chosen histogram type.

If one component lacks support, continue using explicit histograms or convert at a controlled boundary. When converting, document precision loss and re-test SLOs/percentiles. Do not treat an OTLP receiver success response as proof that the entire backend supports exponential histograms.

## 16. Design Principles

Exponential histograms use base-2 buckets, a `scale` to control resolution, a zero region, and positive/negative bucket arrays to represent distributions across wide ranges. They can reduce scale and merge buckets to bound size, preserving `count` at the cost of finer granularity. Explicit histograms remain appropriate when fixed SLO boundaries are needed or backends only support traditional buckets.

In OpenTelemetry Java, select exponential aggregation via a View for the target Histogram and confirm your SDK version exposes the API. Then verify the full OTLP path: receiver, processors, exporter, backend ingest, and query/UI. Use exponential histograms in production only when the final receiver preserves or converts the data in a way dashboards and alerts interpret accurately; otherwise, choose explicit histograms or a controlled conversion approach.
