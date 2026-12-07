# Bounding Expected Value Range to Control Distribution Statistics

DistributionSummary is used to record the distribution of a numeric quantity, such as response size, payload volume, number of records in a batch, or completion ratio. When histograms are enabled, Micrometer can export multiple buckets per meter ID for the backend to aggregate and compute percentiles. If the bucket range is much wider than actual data, the application has to maintain and export many unnecessary buckets.

The `minimumExpectedValue` and `maximumExpectedValue` options allow you to declare the value range that the summary is expected to observe. For percentile histograms, they set the lower and upper bounds for the set of buckets sent to a monitoring system that supports aggregatable percentile calculation. Choosing a sensible range reduces bucket cardinality, memory footprint, and export cost.

One distinction must be made upfront: **expected value range is a configuration for distribution statistics, not an input data filter**. DistributionSummary still records valid values passed to `record()`; min/max settings do not automatically clamp, normalize, or reject a sample simply because it falls outside the expected range.

## Objectives

After this lesson, you will be able to:

- Explain how DistributionSummary measures the distribution of non-duration numeric values.
- Read `count`, `totalAmount`, `mean`, and `max`.
- Use `minimumExpectedValue` and `maximumExpectedValue` to bound histogram bucket ranges.
- Distinguish bucket bounds from input validation or rejection.
- Choose min/max based on the business data domain and combine them with SLO boundaries.
- Use `scale` when data has a small range such as a ratio from 0 to 1.
- Estimate the impact of buckets, tags, and distribution settings on cost.

## What Does DistributionSummary Record?

DistributionSummary tracks the distribution of numeric values. Each call to `record(amount)` updates aggregated statistics:

| Statistic | Meaning |
|---|---|
| count() | Number of recorded samples |
| totalAmount() | Sum of recorded samples |
| mean() | Average of samples |
| max() | Largest value in the current statistics window |

Mean is calculated by dividing total by sample count. If there are no samples yet, mean is 0. For example, a summary receives payloads with sizes of 512, 1024, and 2048 bytes:

| Statistic | Value |
|---|---:|
| Count | 3 |
| Total amount | 3,584 bytes |
| Mean | 1,194.67 bytes |
| Max | 2,048 bytes |

DistributionSummary is suitable for response sizes, batch item counts, message sizes, or ratios converted into a meaningful numeric range. For operation durations, use `Timer` because `Timer` has time-unit semantics and better-suited export conventions.

Per the Micrometer API, `record(amount)` ignores negative values. Thus DistributionSummary is suited for non-negative quantities. If the business data domain can be negative and the negative sign carries meaning, choose another measurement model instead of expecting the summary to retain those values.

## Expected Value Range and Histogram Buckets

When you only need `count`, `totalAmount`, `mean`, and `max`, exporting histograms is not strictly necessary. When backend distribution analysis is needed, you can enable percentile histograms so the registry exports buckets. Backends like Prometheus can sum buckets across instances and compute percentiles.

~~~mermaid
flowchart TD
    A[Business value] --> B[DistributionSummary.record]
    B --> C[Count, totalAmount, mean, max]
    B --> D[Histogram if enabled]
    E[minimumExpectedValue] --> F[Bucket lower bound]
    G[maximumExpectedValue] --> H[Bucket upper bound]
    F --> D
    H --> D
    D --> I[Registry exports buckets]
    I --> J[Backend aggregates and computes percentiles]
~~~

Micrometer has a pre-selected set of histogram buckets. Without bounding the expected range, a summary with percentile histograms enabled may export more buckets than the application's data requires. `minimumExpectedValue` sets the lower bound and `maximumExpectedValue` sets the upper bound for the exported bucket range. This reduces unhelpful buckets outside the expected observation range.

For example, an application records response sizes typically ranging from 1 byte to 1 MiB. Configuring the range 1–1,048,576 helps focus the histogram on this interval instead of using a very wide bucket range:

~~~java
DistributionSummary responseSize = DistributionSummary
    .builder("http.response.size")
    .baseUnit("bytes")
    .minimumExpectedValue(1.0)
    .maximumExpectedValue(1_048_576.0)
    .publishPercentileHistogram()
    .register(registry);
~~~

The values 1 and 1,048,576 are only examples. Use units and limits appropriate to the real system. If responses larger than 1 MiB are still valid, do not set `maximumExpectedValue` low just to shrink the histogram; pick a threshold reflecting the business domain or accept that detailed histogram resolution is focused on a narrower range.

## Min/Max Do Not Filter Recorded Samples

This is the most important distinction when designing the configuration:

| Configuration or API | Effect |
|---|---|
| minimumExpectedValue / maximumExpectedValue | Bounds the range of exported histogram buckets |
| record(value) | Records valid samples into the summary |
| Input checks in code | Can reject, clamp, or classify data before recording |

Suppose a summary is configured with `maximumExpectedValue` of 1,048,576 bytes, but the application records a 2,000,000-byte response. The expected value configuration does not cause Micrometer to drop that response or clamp it to 1,048,576. Aggregate statistics such as `count` and `totalAmount` still reflect the recorded sample. However, the detailed exported histogram buckets are bounded by the configured range; the backend may only represent out-of-range samples in an overflow bucket such as `+Inf` if the histogram format supports that bucket.

Therefore, use two separate layers if data enforcement is required:

1. Validate or normalize values at the business boundary if out-of-range data is invalid.
2. Configure min/max on `DistributionSummary` to control bucket range and statistical cost.

Do not use `maximumExpectedValue` as a validation mechanism. If out-of-range data needs alerting, record it with a counter carrying a bounded tag, such as `reason=above_expected_range`, rather than putting the anomalous value itself into a tag.

## Choosing Min and Max from the Business Domain

Do not pick min/max by guessing or based only on the first few samples. Start from the data contract and how the metric is used:

1. Identify the quantity and unit: bytes, items, records, percentage, or another measurement.
2. Identify the business-valid range: the minimum and maximum values allowed by the system.
3. Observe actual data: quantiles, typical maximums, and outlier frequency.
4. Choose an expected range wide enough to cover most meaningful data while avoiding excessively wide bucket gaps.
5. Choose SLO boundaries if dashboards need to answer threshold-specific questions.
6. Verify exported buckets and series count after deployment.

Example for payload size:

| Factor | Illustrative Value |
|---|---|
| Unit | bytes |
| Smallest meaningful payload | 1 byte |
| Typical payload | 1 KB to 64 KB |
| Valid large payload | 1 MB |
| Expected histogram range | 1 to 1,048,576 bytes |
| SLO thresholds to monitor | 16 KB, 64 KB, 256 KB |

SLO boundaries can be declared alongside the histogram:

~~~java
DistributionSummary responseSize = DistributionSummary
    .builder("http.response.size")
    .baseUnit("bytes")
    .minimumExpectedValue(1.0)
    .maximumExpectedValue(1_048_576.0)
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        16_384.0,
        65_536.0,
        262_144.0
    )
    .register(registry);
~~~

SLO boundaries add the specific bucket boundaries the application wants to query. They do not replace choosing min/max; make sure thresholds reflect operational questions and lie within a meaningful range. SLO boundaries can increase the number of exported buckets.

## Bounding Buckets and Cardinality

Histograms with more buckets create more data series in the backend. The added series count depends on the number of buckets, the number of meter IDs, and the number of scraped instances. For a tagged summary, each tag combination creates a distinct meter ID; each meter ID has its own set of buckets.

A conceptual estimate for histogram series count is:

~~~text
approximate series count = number of meter IDs × (number of buckets + auxiliary count/sum series)
~~~

For example, if a summary has 20 tag combinations and each meter ID exports 60 buckets, the backend may have to store thousands of series for this metric family when counting count, sum, and buckets. If tags contain request ID or user ID, the number of meter IDs spikes and histogram cost multiplies accordingly.

Bounding min/max reduces bucket cardinality within each meter ID. It does not reduce the number of meter IDs created by tags. Both problems must be addressed together:

- **Bucket cardinality:** choose appropriate expected value range and SLO boundaries.
- **Tag cardinality:** use tags with finite, stable value sets such as operation, route template, provider, or outcome.

Do not enable percentile histograms for every `DistributionSummary` by default. Only enable them on metrics that require distribution queries; for metrics needing only count and total, keeping the configuration simple saves resources.

## Example: Measuring Payload Size

The following example creates a summary to measure message size in bytes, bounds the histogram to the expected range, and records several payloads:

~~~java
package example;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

public class PayloadMetricsDemo {

    public static void main(String[] args) {
        MeterRegistry registry = new SimpleMeterRegistry();

        try {
            DistributionSummary payloadSize = DistributionSummary
                .builder("message.payload.size")
                .description("Message payload size")
                .baseUnit("bytes")
                .minimumExpectedValue(1.0)
                .maximumExpectedValue(1_048_576.0)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                    1_024.0,
                    16_384.0,
                    65_536.0,
                    262_144.0
                )
                .register(registry);

            payloadSize.record(512);
            payloadSize.record(8_192);
            payloadSize.record(65_536);

            System.out.println("Count: " + payloadSize.count());
            System.out.println("Total bytes: " + payloadSize.totalAmount());
            System.out.println("Mean bytes: " + payloadSize.mean());
            System.out.println("Max bytes: " + payloadSize.max());
        } finally {
            registry.close();
        }
    }
}
~~~

With the three samples above, `count` equals 3 and `totalAmount` equals 74,240 bytes. Mean is approximately 24,746.67 bytes; max equals 65,536 bytes in the current statistics window.

The example uses `SimpleMeterRegistry` to illustrate recording and reading basic statistics. `SimpleMeterRegistry` is not a registry that exports histograms for Prometheus; to verify actual buckets, use the corresponding backend registry and inspect the export endpoint.

## Example: Ratio from 0 to 1

Some quantities have a very narrow range. For example, a cache hit ratio has the range [0, 1]. Pre-selected histogram buckets for `DistributionSummary` target wide numeric ranges; therefore, ratios can be scaled into percentages before recording:

~~~java
DistributionSummary cacheHitRatio = DistributionSummary
    .builder("cache.hit.ratio")
    .baseUnit("percent")
    .scale(100)
    .minimumExpectedValue(0.0)
    .maximumExpectedValue(100.0)
    .publishPercentileHistogram()
    .serviceLevelObjectives(70.0, 80.0, 90.0)
    .register(registry);

cacheHitRatio.record(0.82); // Scaled to 82
~~~

After scaling, the summary records 82 percent. Consequently, `count`, `totalAmount`, `mean`, `max`, and the SLO boundaries are all interpreted on the 0–100 scale. Systems reading the metric must understand this unit and scaling; do not interpret 82 as a 0.82 ratio without conversion.

`scale` changes the value recorded by the summary, unlike `minimumExpectedValue` and `maximumExpectedValue`, which only bound the bucket range. Choose `scale` consistently with `baseUnit` and dashboards.

## Percentile Histogram vs. Client-Side Percentiles

Micrometer supports two common ways to view percentiles:

| Configuration | How It Works | Aggregatable Across Multiple Instances? |
|---|---|---|
| publishPercentiles(0.5, 0.95, 0.99) | Computes client-side percentiles inside each process | Cannot be directly combined into an accurate cluster-wide percentile |
| publishPercentileHistogram() | Exports histogram buckets for the backend to query | Yes, if the backend supports aggregatable histograms |

Expected value bounds mainly control the exported histogram bucket range. If using client-side percentiles, internal histogram size also depends on precision and buffer settings; min/max are not a substitute for those options.

With Prometheus, histogram buckets can be aggregated before computing percentiles with `histogram_quantile`. Example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(message_payload_size_bytes_bucket[5m])
  )
)
~~~

The metric name above is only an example. The actual name depends on the registry's naming conventions and unit. Check the export endpoint to verify metric names, labels, and buckets.

## When to Use MeterFilter or Centralized Configuration?

When multiple summaries need the same expected value range, you can centralize distribution statistic configuration instead of repeating it on every builder. Micrometer provides `MeterFilter` to adjust `DistributionStatisticConfig` when meters are registered. This fits well when a group of meters shares the same statistical range convention.

For example, direct builder configuration is usually easier to read when each metric has its own range. If using a centralized filter, scope it by meter name or explicit rules so you do not accidentally apply a payload-bytes range to a ratio metric or batch item count metric.

With Spring Boot, you can use per-meter-name distribution properties to configure percentile histograms and expected values in application configuration. Cross-check syntax against the Spring Boot version in use; when different configurations are needed per meter type, a customizer or `MeterFilter` lets you express rules more clearly.

## Testing Expected Range

Tests should verify two separate things: the summary still records valid samples, and the histogram configuration has the expected bucket range. With `SimpleMeterRegistry`, you can verify `count`, `total`, and `mean`:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

DistributionSummary summary = DistributionSummary.builder("payload.size")
    .minimumExpectedValue(1.0)
    .maximumExpectedValue(1_048_576.0)
    .register(registry);

summary.record(512);
summary.record(2_000_000);

assertEquals(2, summary.count());
assertEquals(2_000_512.0, summary.totalAmount());

registry.close();
~~~

This test snippet illustrates that `maximumExpectedValue` does not automatically exclude samples larger than the expected range from `count` and `totalAmount`. Keep this clear when explaining what the configuration means.

To verify actual buckets, write integration tests with a registry that supports histograms and inspect the exported data. Tests using only `SimpleMeterRegistry` do not prove the backend received the right buckets.

Testing checklist:

- Valid samples are recorded properly into `count` and `totalAmount`.
- Negative samples are handled according to `DistributionSummary` semantics.
- Min/max accurately reflect the unit and business range.
- SLO boundaries sit at meaningful thresholds.
- Histograms are enabled only on meters needing aggregated percentiles.
- Bucket count and exported series count are checked on the target registry.
- Summary tags have a finite value range.

## Common Pitfalls

| Pitfall | Consequence | Remedy |
|---|---|---|
| Thinking `maximumExpectedValue` rejects data | Out-of-range samples are mistakenly assumed dropped | Validate data separately; min/max only bound histogram buckets |
| Omitting min/max when enabling percentile histogram | Exports more buckets than needed and increases cost | Choose expected value range based on business data |
| Setting max too low | Histogram lacks detailed resolution in high-value regions | Cover valid data range and monitor outliers |
| Using inconsistent units | Dashboards misinterpret values and thresholds | Declare `baseUnit` and standardize `scale` |
| Adding too many SLO boundaries | Buckets and time series grow | Keep only thresholds used by queries or alerts |
| Using high-cardinality tags | Each meter ID gets a separate histogram set | Use finite, stable tags |
| Using DistributionSummary for negative numbers | Negative samples are ignored | Choose a measurement model suited to the data range |

## Key Takeaways

- `DistributionSummary` records the distribution of non-duration numeric values.
- `count()`, `totalAmount()`, `mean()`, and `max()` describe count, total, average, and maximum in the statistics window.
- `minimumExpectedValue` and `maximumExpectedValue` bound the exported histogram bucket range; they do not filter or clamp samples in `record()`.
- Choose min/max based on unit, data contract, and observed distribution.
- `serviceLevelObjectives` adds bucket boundaries serving specific operational questions.
- `scale` converts narrow data ranges like [0, 1] into numeric ranges suitable for histograms, while also changing the unit of values recorded by the summary.
- Bucket cardinality and tag cardinality are separate factors; both must be controlled.
- Use percentile histograms when the backend needs to aggregate distributions across instances; client-side percentiles cannot be combined directly.
- Verify buckets on the actual exporting registry; `SimpleMeterRegistry` is only suitable for testing basic measurements.

When the expected value range is chosen well, DistributionSummary preserves the meaning of business data in aggregate statistics while avoiding exporting a bucket set far wider than the operational questions to be answered.

## References

- [Micrometer: Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html) — bucket ranges, scaling, percentile histograms, and memory estimation.
- [Micrometer Core: DistributionSummary.Builder](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/DistributionSummary.Builder.html) — API for `minimumExpectedValue`, `maximumExpectedValue`, `scale`, SLOs, and distribution configuration.
