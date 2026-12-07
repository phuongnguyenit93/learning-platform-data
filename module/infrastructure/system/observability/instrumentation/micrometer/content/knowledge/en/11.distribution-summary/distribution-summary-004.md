# Choosing baseUnit and scale Factor Matching the Value Range

When using `DistributionSummary`, you need to clearly define the unit of the input values and the unit the system wants to store, analyze, and publish. Micrometer provides two settings with distinct roles: `baseUnit` describes the unit of the measurement; `scale` multiplies each recorded value by a factor before storing it in the summary. Choosing both correctly ensures count, total, max, histograms, and percentiles share the same meaning.

For example, an application receives payload sizes in KiB but wants metrics expressed in bytes. You can set `baseUnit("bytes")` and `scale(1024.0)`. When the application calls `record(1.5)`, the summary records 1536 bytes. `baseUnit` alone does not convert numbers; multiplication is performed by `scale`.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `DistributionSummary` is suitable for observing the distribution of numeric quantities such as payload size, item count in a batch, or message size. This lesson focuses on choosing a standard unit and scaling values so measurements are interpreted accurately in the registry and backend.

## 1. Distinguishing baseUnit and scale

These two settings are often used together but solve two different problems:

| Setting | Role | Does It Change the Recorded Value? |
| --- | --- | --- |
| `baseUnit` | Describes the unit of the quantity represented by the summary | No. It is meter metadata |
| `scale` | Multiplies each input value before recording | Yes. Count stays unchanged, while total, max, and distribution are based on the scaled value |

Example:

```java
DistributionSummary payload = DistributionSummary.builder("payload.size")
        .baseUnit("bytes")
        .scale(1024.0)
        .register(registry);

payload.record(1.5); // input is 1.5 KiB, recorded as 1536 bytes
```

Here:

- `baseUnit("bytes")` states that the summary values are interpreted in bytes.
- `scale(1024.0)` converts input from KiB to bytes.
- `record(1.5)` passes 1.5 KiB; the summary stores the converted value of 1536.
- Count increments by one, total increases by 1536, and current max is 1536.

If `.scale(1024.0)` is omitted, `record(1.5)` only records 1.5 while the meter still carries `bytes` metadata. That result has the wrong unit even though the base unit name looks right. Conversely, if values are scaled to bytes while `baseUnit` is declared as `kilobytes`, the data is also misdescribed.

## 2. Defining the Standard Unit Before Choosing scale

Before creating a summary, determine three things:

1. In what unit does the API or data source provide the input value?
2. In what unit does the operations team want to read and compare metrics?
3. What unit do the receiving system or the organization's metric conventions expect?

The output unit should be consistent across the entire application. For data size, bytes are usually a convenient standard unit for aggregation and comparison. For item counts, you can use `items` or another fitting unit name. For ratios, define clearly whether values are percentages or ratios from 0 to 1; do not force dashboards to guess.

### Distinguishing kB, KiB, MB, and MiB

Decimal and binary prefixes have different conversion factors:

| Input Unit | Conversion to Bytes | Scale Factor |
| --- | ---: | ---: |
| kB (decimal kilobyte) | 1 kB = 1,000 bytes | `1000.0` |
| KiB (kibibyte) | 1 KiB = 1,024 bytes | `1024.0` |
| MB (decimal megabyte) | 1 MB = 1,000,000 bytes | `1_000_000.0` |
| MiB (mebibyte) | 1 MiB = 1,048,576 bytes | `1_048_576.0` |

Do not mix `KB`, `KiB`, and `kB` if the data source follows a specific convention. If the API returns KiB, use factor 1024; if it returns decimal kB, use factor 1000. A wrong factor skews every total and distribution statistic by the same ratio.

## 3. Converting KiB to Bytes with scale

Suppose an application reads payload sizes from a library that returns KiB. We want the backend to display all sizes in bytes:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class PayloadMetrics {
    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("payload.size")
                .description("Payload size received by the service")
                .baseUnit("bytes")
                .scale(1024.0)
                .register(registry);
    }

    public void recordKiB(double sizeKiB) {
        payloadSize.record(sizeKiB);
    }
}
```

When receiving three payloads of sizes 1.5 KiB, 2 KiB, and 4 KiB:

```java
payloadMetrics.recordKiB(1.5);
payloadMetrics.recordKiB(2.0);
payloadMetrics.recordKiB(4.0);
```

The summary values are recorded in bytes:

| Input Value | Scaled Value |
| ---: | ---: |
| 1.5 KiB | 1,536 bytes |
| 2 KiB | 2,048 bytes |
| 4 KiB | 4,096 bytes |
| **Total** | **7,680 bytes** |

Count is 3, total is 7,680 bytes, and max is 4,096 bytes. Percentiles or histograms, if configured, are also based on the scaled values.

The canonical metric name remains `payload.size`. The registry may publish the unit in the name according to the backend's naming convention—for example, Prometheus may display `payload_size_bytes`. Inspect the actual export endpoint to confirm name and unit.

## 4. When Input Is Already in the Standard Unit

If the data source already returns size in bytes, no conversion is needed:

```java
DistributionSummary payloadBytes = DistributionSummary
        .builder("payload.size")
        .baseUnit("bytes")
        .register(registry);

payloadBytes.record(1536.0);
```

Do not set `scale(1024.0)` in this case, because the value 1536 bytes would be multiplied again into 1,572,864. Only use `scale` when the input unit differs from the chosen standard unit.

If multiple components receive data sources in different units, convert them to the same unit before recording into the same meter ID. For example, one component receives bytes and another receives KiB: the first records directly, while the second multiplies by 1024 before recording. Never allow the same meter to receive values in different units.

## 5. Which Statistics Does scale Affect?

With scale factor `s`, an input value `x` is recorded as `x * s`. Count still counts `record` calls, while magnitude statistics are based on the converted values.

| Statistic | Effect of scale |
| --- | --- |
| `count()` | Unchanged; each valid recording remains one observation |
| `totalAmount()` | Sum of scaled values |
| `max()` | Largest value after scaling |
| Histogram/buckets | Values are bucketed in the post-scale range |
| Percentiles | Quantiles are computed on the scaled values |

For example, if `[1, 2, 4]` are recorded with scale 1024, count remains 3; total changes from 7 to 7168; max changes from 4 to 4096. `p50` or `p95` are also expressed in bytes if the output is normalized to bytes.

Because `scale` affects every measured value, choose the factor when designing the meter. Changing `scale` on a running application or between deployment versions can change the meaning of the time series even if the metric name stays the same. If you need to change the standard unit, plan synchronized updates to the metric contract, dashboards, and alerts; do not mix pre-change and post-change units in the same series.

## 6. Choosing baseUnit by Data Domain

A base unit should be concise, meaningful, and consistent. Some examples:

| Data Domain | Suggested Meter Name | Suggested baseUnit | Typical Scale |
| --- | --- | --- | ---: |
| Payload already in bytes | `payload.size` | `bytes` | `1.0` |
| Payload input in KiB | `payload.size` | `bytes` | `1024.0` |
| Number of items in batch | `batch.items` | `items` | `1.0` |
| Input message count in thousands | `messages.received` | `messages` | `1000.0` |
| Input ratio as 0–100 percentage, stored as 0–1 | `cache.hit.ratio` | `ratio` | `0.01` |

The unit names in the table are design choices; check the naming conventions and backend your application uses. For counted quantities, if each recording is already the actual item count, scale 1 is usually enough. For ratios, agree on whether 0.75 means 75% or 0.75; name, describe, and set units so readers are never confused.

Do not use `DistributionSummary` to measure time just because duration is a number. For latency or operation duration, `Timer` provides time semantics, count, total time, and better-suited distribution settings. Distribution summary is meant for non-time numeric quantities.

## 7. Configuring Histograms and SLOs in Post-Scale Units

When distribution analysis is needed, you can enable percentiles or histograms on the summary. Bucket boundaries and SLOs must be specified in the unit the summary actually records after scaling.

Example with payload input in KiB and summary stored in bytes:

```java
DistributionSummary payload = DistributionSummary.builder("payload.size")
        .baseUnit("bytes")
        .scale(1024.0)
        .serviceLevelObjectives(1024.0, 10_240.0, 102_400.0)
        .publishPercentiles(0.50, 0.90, 0.99)
        .register(registry);
```

The thresholds in the example correspond to 1 KiB, 10 KiB, and 100 KiB after conversion to bytes. If thresholds are declared in KiB while histogram values are already in bytes, bucketing will be wrong. Document the unit right next to thresholds in configuration docs and inspect bucket data in the registry being used.

Client-side percentiles and backend-side histograms have different characteristics. Percentiles computed within each instance cannot be added or aggregated directly into a cluster-wide percentile. Histograms with compatible buckets allow the backend to aggregate buckets across multiple instances and compute approximate percentiles. When using Prometheus, enable appropriate histograms and query the actual exported bucket series.

Example query for p95 on a Prometheus histogram after confirming metric name and labels:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(payload_size_bytes_bucket[5m]))
)
```

If you need to break down by payload type or endpoint, preserve low-cardinality labels in the aggregation. Do not put file names, full URLs, or request IDs into tags just to distinguish individual payloads.

## 8. Testing baseUnit and scale with SimpleMeterRegistry

Unit tests can verify count, total, and max after scaling without starting an external backend:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PayloadMetricsTest {
    @Test
    void recordsPayloadSizeInBytesWhenInputIsKibibytes() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            DistributionSummary payload = DistributionSummary
                    .builder("payload.size")
                    .baseUnit("bytes")
                    .scale(1024.0)
                    .register(registry);

            payload.record(1.5);
            payload.record(2.0);
            payload.record(4.0);

            DistributionSummary recorded = registry
                    .get("payload.size")
                    .summary();

            assertThat(recorded.count()).isEqualTo(3L);
            assertThat(recorded.totalAmount()).isEqualTo(7680.0);
            assertThat(recorded.max()).isEqualTo(4096.0);
        }
    }
}
```

The test confirms that `scale` is applied to measured values. `SimpleMeterRegistry` is suitable for testing in-memory instrumentation behavior; it does not verify the export name or unit published by Prometheus. For export behavior, add integration tests or inspect the application's `/actuator/prometheus` endpoint.

Include a test for inputs already in the standard unit to ensure scaling is not applied twice. If using histograms or SLOs, verify buckets and thresholds in the output unit.

## 9. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Assuming `baseUnit` converts values automatically | Measurements keep input values but get labeled with the wrong unit | Use `scale` to convert and `baseUnit` to describe the converted unit |
| Declaring the right baseUnit but picking the wrong scale | Total, max, and percentiles are off by a factor | Confirm source unit and unit conversion factor |
| Scaling data already in the standard unit | Values are multiplied an extra time | Use scale 1 or omit scale configuration |
| Confusing decimal kB with binary KiB | Results diverge by a factor of 1000/1024 | Explicitly document unit convention from data source |
| Same meter receives data in multiple units | One time series mixes incomparable values | Normalize all inputs before recording |
| Setting SLOs in input unit instead of post-scale unit | Buckets or thresholds do not reflect data range | Declare thresholds in the unit recorded by the summary |
| Using DistributionSummary to measure time | Loses standard `Timer` semantics and conventions | Use `Timer` for durations |
| Changing scale while keeping metric meaning | Historical time series mixes two units | Manage changes as a metric contract change |

## 10. Workflow for Choosing Unit and scale

When adding a `DistributionSummary`, follow these steps:

1. Identify the quantity to measure and confirm it is not a duration.
2. Document the exact source unit received by the code.
3. Choose one standard unit for dashboards, alerts, and backend to share.
4. Calculate the conversion factor from source unit to standard unit; use scale 1 if both units are already the same.
5. Declare `baseUnit` in the converted unit and `scale` with the calculated factor.
6. Confirm that every component writing to the same meter uses the same input unit or the same conversion rule.
7. Set histograms, percentiles, and SLOs in the post-scale value range.
8. Test count, total, max, and distribution with `SimpleMeterRegistry`.
9. Verify metric name and unit in the production registry's export endpoint.

`baseUnit` describes the quantity the receiving system will read; `scale` normalizes values before Micrometer stores them. When the source unit, standard unit, and conversion factor are defined consistently, count, total, max, and distributions can be compared accurately across instances and interpreted properly in the monitoring system.
