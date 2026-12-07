# Setting serviceLevelObjectives Thresholds for Normalized Quantities

`DistributionSummary` is used to record the distribution of non-time numeric quantities, such as payload size, number of records in a batch, bytes read, or file size. When you need to know how many observations fall below an operational threshold, you can configure boundaries using `serviceLevelObjectives(...)`.

The critical condition is that all recorded values and all thresholds must use the same standard unit. For example, if payload size is normalized to bytes, record every payload in bytes and set SLO thresholds in bytes as well. Configuring boundaries only causes the registry to export the needed buckets; target ratios such as 99% of observations under 10 KiB still must be computed and evaluated in the monitoring system.

## Choosing the Quantity and Standard Unit

Before setting thresholds, identify the exact quantity the summary represents. A single metric should contain only one kind of quantity with the same meaning and the same unit.

| Quantity | Suggested Standard Unit | Threshold Examples |
|---|---|---|
| HTTP payload size | byte | 1 KiB, 10 KiB, 100 KiB |
| File size | byte | 1 MiB, 10 MiB, 100 MiB |
| Records in batch | record | 100, 500, 1,000 records |
| Items on a result page | item | 10, 25, 50 items |
| Bytes read or written | byte | 4 KiB, 64 KiB, 1 MiB |

Do not record one measurement in KiB and the next in bytes into the same summary. The backend will treat them as the same scale and the distribution result becomes meaningless. Also do not use `DistributionSummary` to measure time; durations belong to `Timer`.

For example, Java's `byte[].length` and `Files.size(path)` return sizes in bytes. If an input comes from an API reporting sizes in KiB, convert before calling `record(...)`:

```java
private static final double BYTES_PER_KIB = 1024.0;

double sizeInKiB = request.payloadSizeKiB();
double sizeInBytes = sizeInKiB * BYTES_PER_KIB;
payloadSummary.record(sizeInBytes);
```

Distinguish KiB from kB and MiB from MB when designing thresholds. Under binary conventions, 1 KiB = 1,024 bytes and 1 MiB = 1,024 KiB. If the business system uses decimal units, use the exact matching factor and state it clearly in the metric name or description.

## Registering DistributionSummary with SLO Boundaries

Micrometer lets you configure SLO boundaries via `serviceLevelObjectives(...)`. For payloads, you can normalize to bytes and set boundaries at 1 KiB, 10 KiB, and 100 KiB:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {
    private static final double BYTES_PER_KIB = 1024.0;

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("http.request.payload.size")
                .description("HTTP request payload size")
                .baseUnit("bytes")
                .serviceLevelObjectives(
                        1 * BYTES_PER_KIB,
                        10 * BYTES_PER_KIB,
                        100 * BYTES_PER_KIB)
                .register(registry);
    }

    public void record(byte[] body) {
        payloadSize.record(body.length);
    }
}
```

`baseUnit("bytes")` describes the metric unit to the registry and receiving system. It does not automatically convert values passed to `record(...)`; code must still record byte counts. Thresholds in `serviceLevelObjectives(...)` are interpreted on that same value scale as well.

After registration, each call to `record(...)` adds an observation to the distribution. `count()` gives the number of recorded observations, `totalAmount()` gives the sum of values, and `max()` gives the largest value retained under the registry's statistical mechanism. These measurements do not automatically classify data into business groups; SLO buckets provide boundaries for the backend to count observations falling into each interval.

## SLO Boundaries Are Not Target Percentages

The name `serviceLevelObjectives(...)` can lead readers to think that passing thresholds completes the SLO definition. In reality, the passed list specifies distribution boundaries to export, not target percentages, and it does not automatically create alerts.

Example:

```java
.serviceLevelObjectives(1_024, 10_240, 102_400)
```

This configuration creates boundaries corresponding to 1 KiB, 10 KiB, and 100 KiB when values are recorded in bytes. It does not mean 99% of payloads must be smaller than 10 KiB. The 99% target is an operational policy that must be evaluated by the ratio of observations meeting the threshold over a time window.

A testable definition needs to state both parts:

- **Measurement boundary:** e.g., payload does not exceed 10 KiB, equal to 10,240 bytes.
- **Service objective:** e.g., at least 99% of requests in a 5-minute window have payloads not exceeding that boundary.

Boundaries are configured in instrumentation; percentages and evaluation windows are configured in queries, dashboards, or alerting systems.

## How to Read SLO Buckets

With Prometheus-style histograms, buckets carry an `le` label representing the upper limit. Buckets are cumulative: the `le="10240"` bucket includes all observations less than or equal to 10,240 bytes, including observations already counted in smaller buckets.

Suppose during an interval 10,000 payloads are recorded and 9,850 payloads do not exceed 10 KiB. The threshold compliance ratio is:

\[
\frac{9.850}{10.000} = 0{,}985 = 98{,}5\%
\]

If the target is 99%, a 98.5% ratio in that window has not met the objective. Looking only at the bucket count without dividing by total observations will not show the compliance ratio when traffic changes.

With the illustrative metric name normalized by Prometheus to `http_request_payload_size_bytes`, you can calculate the ratio of payloads not exceeding 10 KiB as follows:

```promql
sum by (service) (
  rate(http_request_payload_size_bytes_bucket{le="10240"}[5m])
)
/
sum by (service) (
  rate(http_request_payload_size_bytes_count[5m])
)
```

The query divides the rate of increase of the 10 KiB bucket by the rate of increase of total observations in the same 5-minute window. The result is a ratio from 0 to 1; multiply by 100 if the dashboard should display a percentage. Metric names and `le` string representations depend on the Prometheus registry and naming conversion rules. Inspect the actual exposition endpoint and adjust the name or `le` value if the registry exports differently.

To check a 99% target, you can trigger an alert condition when the ratio falls below `0.99` for long enough to avoid reacting to a few fluctuating samples. Combine this with a minimum traffic policy: when there are no requests, the denominator is zero or the series is absent, so do not interpret that case as a 0% compliance rate.

## Choosing Operationally Meaningful Thresholds

Boundaries should stem from decisions the operations team needs to make. Avoid picking an arbitrary series of numbers just to give charts more bars. For HTTP payloads, you can set thresholds to distinguish small, typical, and large requests:

| Boundary | Value in Bytes | Operational Question |
|---|---:|---|
| 1 KiB | 1,024 | How many payloads are very small? |
| 10 KiB | 10,240 | How many payloads are within typical size? |
| 100 KiB | 102,400 | How many payloads exceed typical size? |
| 1 MiB | 1,048,576 | How many large payloads may create memory or network pressure? |

If the application has a 256 KiB request body limit, you can add a boundary at 256 KiB to directly measure observations reaching or exceeding that limit. However, `le` buckets count values less than or equal to the threshold; to count values greater than the threshold, subtract the corresponding bucket from total observations or use a higher bucket with matching query logic.

Boundaries should cover the data region used by dashboards and alerts. If all payloads are under 1 KiB, buckets from 100 KiB upward do not help much for detailed analysis. If payloads can reach tens of MiB, setting a maximum threshold of 100 KiB will not distinguish the large-size region.

## Normalizing Before Recording

Normalization should occur at the data-ingestion boundary, before calling `record(...)`. Do not rely on each client's input format.

```java
public void recordUpload(long size, SizeUnit unit) {
    if (size < 0) {
        throw new IllegalArgumentException("Size must not be negative");
    }

    long sizeInBytes = switch (unit) {
        case BYTE -> size;
        case KIBIBYTE -> Math.multiplyExact(size, 1_024L);
        case MEBIBYTE -> Math.multiplyExact(size, 1_048_576L);
    };

    uploadSizeBytes.record(sizeInBytes);
}

enum SizeUnit {
    BYTE,
    KIBIBYTE,
    MEBIBYTE
}
```

`Math.multiplyExact(...)` detects integer overflow during conversion. If input can be fractional, use controlled `double` arithmetic and validate the value range before recording. Do not silently change units by guessing from field names or string formats.

For batch size, the standard unit may be `records` instead of bytes. Use a separate metric for record count and do not reuse `upload.size` to record both bytes and records. The name, description, and base unit should let readers understand the quantity without guessing.

## Combining SLO Buckets with Distribution Statistics

SLO boundaries are useful when there are specific thresholds to count. If you need broader distribution analysis or quantile estimation, consider enabling percentile histograms:

```java
DistributionSummary summary = DistributionSummary.builder("batch.size")
        .baseUnit("records")
        .serviceLevelObjectives(100, 500, 1_000, 5_000)
        .publishPercentileHistogram()
        .register(registry);
```

`serviceLevelObjectives(...)` adds important boundaries for operational objectives. `publishPercentileHistogram()` requests exporting a histogram with buckets suitable for backend quantile estimation. The two settings serve related but distinct purposes: SLO boundaries ensure specific thresholds are observed; percentile histograms support broader distribution analysis. They can increase time series count, so enable them only when dashboards or alerts actually need them.

Client-side computed percentiles and backend histogram-computed percentiles also have different properties. Percentile values calculated individually in each JVM cannot be summed or averaged into a service-wide percentile. Histogram buckets can be merged across instances if configurations match and the backend supports aggregation.

## Bucket Cardinality and Cost

Each combination of metric name and tags creates a meter in the registry. When a summary exports histograms, each bucket can create an additional series in the backend for each tag combination and each instance. Thus series count grows with the number of boundaries, tag combinations, and instances.

For example, a summary with 5 SLO boundaries and 4 tag combinations exported from 6 instances can create at least around:

\[
5 \times 4 \times 6 = 120\text{ bucket series}
\]

The actual number may be higher because the registry also exports the `+Inf` bucket, `_count`, `_sum`, additional histogram buckets, and other measurements. Metric names, export behavior, and backend filters also affect the total.

Tags such as `endpoint`, `region`, or `content_type` should only be used when value sets are controlled. Do not use `fileName`, `userId`, `requestId`, or resource IDs as tags. Those values can create huge combination counts and cause ingestion costs to rise rapidly.

## Testing SLO Thresholds

Recording behavior can be verified with `SimpleMeterRegistry`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PayloadMetricsTest {
    @Test
    void recordsNormalizedPayloadSizes() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        DistributionSummary summary = DistributionSummary.builder("test.payload.size")
                .baseUnit("bytes")
                .serviceLevelObjectives(1_024, 10_240, 102_400)
                .register(registry);

        summary.record(512);
        summary.record(8_192);
        summary.record(20_000);

        assertThat(summary.count()).isEqualTo(3);
        assertThat(summary.totalAmount()).isEqualTo(28_704);
        assertThat(summary.max()).isEqualTo(20_000);

        registry.close();
    }
}
```

This test confirms that all three values are recorded in bytes and both count and total amount are correct. `SimpleMeterRegistry` is useful for testing the instrumentation API, but does not prove Prometheus exported the right buckets. To verify actual SLO buckets, use the corresponding registry/backend and confirm that the exposition contains the configured boundaries.

When testing unit conversions, include cases right at and on both sides of the boundary—for example, 10,239 bytes, 10,240 bytes, and 10,241 bytes. This helps catch conversion bugs or wrong units. For SLO queries, also test zero denominators and missing data cases.

## Common Pitfalls

| Symptom | Common Cause | Fix |
|---|---|---|
| Ratio below threshold near 0% despite small payloads | Recording values in bytes but setting SLOs in KiB | Normalize both values and boundaries to the same unit |
| Buckets do not appear | Registry/exporter does not export histograms or config is not applied | Check exposition and registry histogram support |
| SLO reaches 100% yet oversized payloads occur | Threshold chosen too high or query filters wrong metric/tag | Check actual distribution and verify `le` label |
| SLO ratio fluctuates wildly at low traffic | Small denominator in a short window | Use a suitable window and a minimum traffic condition |
| Cardinality increases after enabling histogram | Too many buckets, tags, or instances | Keep only meaningful thresholds and bound tags |
| Dashboard shows wrong unit | Confusing base unit with automatic conversion | Verify recorded values, base unit, and backend normalization rules |

## Implementation Checklist

- [ ] Metric represents a single clearly meaningful quantity.
- [ ] Recorded values are normalized to a single unit.
- [ ] `baseUnit` accurately describes the unit and code does not rely on it for automatic data conversion.
- [ ] `serviceLevelObjectives(...)` thresholds use the same unit as recorded values.
- [ ] SLO boundaries are distinguished from target percentages and alerting rules.
- [ ] Queries divide compliant observations by total observations within the same window.
- [ ] Cases with no samples or very low traffic are handled.
- [ ] Buckets are verified at the actual registry's exposition endpoint.
- [ ] Bucket and tag counts are kept to what is necessary to control cardinality.
- [ ] Unit tests verify values, count, total, and boundary-adjacent cases.

`serviceLevelObjectives(...)` makes `DistributionSummary` export buckets at chosen operational boundaries. For reliable results, normalize the quantity before recording, set thresholds in the same unit, and compute compliance ratios from buckets and total observations in the backend. Good boundaries align with operational decisions and stay few enough that cardinality remains under control.
