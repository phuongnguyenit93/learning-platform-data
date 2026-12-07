# Recording count, totalAmount, mean, and max

## Objectives

When you need to know payload size, item count in a batch, or items in an order, you usually care about both the sample count and the distribution of values. Micrometer provides `DistributionSummary` to record numeric quantities that do not represent time. Each call to `record(amount)` creates an observation; from those observations, the meter provides four commonly used metrics:

- count: number of samples recorded.
- totalAmount: sum of the values recorded.
- mean: average value of the samples.
- max: largest value in the statistics window maintained by the implementation.

These metrics answer different questions. For example, count = 3 and totalAmount = 660 means three samples were recorded with a total value of 660 units. `mean` tells you the average per sample; `max` tells you the largest recent sample according to the statistics window.

After this lesson, you will be able to create a DistributionSummary, record samples properly, read and interpret the four metrics, understand the limits of `max`, choose units, and test the results.

## What Does DistributionSummary Measure?

DistributionSummary tracks the distribution of non-duration numeric values. Some suitable cases:

| Quantity | Metric Example | Unit |
|---|---|---|
| Response size | http.response.size | bytes |
| Items per order | business.order.items | items |
| Records in a batch | worker.batch.records | records |
| Message size | messaging.message.size | bytes |
| Items on a result page | search.page.results | items |

If the quantity is time, use `Timer` so Micrometer and the backend understand the unit and latency statistics properly. If you need to observe a current value that can rise or fall, such as queue length at sample time, consider `Gauge`.

## Creating DistributionSummary and Recording Data

### Example Recording Response Size

A DistributionSummary can be registered directly from a `MeterRegistry`:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ResponseMetrics {
    private final DistributionSummary responseSize;

    public ResponseMetrics(MeterRegistry registry) {
        this.responseSize = DistributionSummary
                .builder("http.response.size")
                .description("Response body size")
                .baseUnit("bytes")
                .register(registry);
    }

    public void recordResponse(byte[] body) {
        responseSize.record(body.length);
    }
}
~~~

Each time `recordResponse(...)` is called, the response size is recorded as one sample. If three responses have sizes of 120, 240, and 300 bytes, the summary will have:

| Metric | Value | Meaning |
|---|---:|---|
| count() | 3 | Three responses were recorded |
| totalAmount() | 660 | Total size is 660 bytes |
| mean() | 220 | Average size is 220 bytes |
| max() | 300 | Largest sample in the current statistics window is 300 bytes |

To be recorded, the value must be non-negative. `record()` ignores negative values; a value of 0 is still a valid observation. Therefore, `count()` reflects the number of valid recorded samples and should not be used to infer the number of `record()` calls if inputs can be negative.

### Register the Meter Once, Record Many Times

Register `DistributionSummary` in the constructor or instrumentation configuration, then retain the reference to record data. Avoid creating a new meter per request. The registry manages meters by name and tags; creating dynamic tags from IDs or user data can cause unbounded cardinality growth.

Example recording item counts per order:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class OrderMetrics {
    private final DistributionSummary itemsPerOrder;

    public OrderMetrics(MeterRegistry registry) {
        this.itemsPerOrder = DistributionSummary
                .builder("business.order.items")
                .description("Number of items in each order")
                .baseUnit("items")
                .register(registry);
    }

    public void recordOrder(int itemCount) {
        itemsPerOrder.record(itemCount);
    }
}
~~~

Here, each order produces one observation. Do not attach `orderId` as a tag because every order can have a distinct ID. If you need to analyze by sales channel, you can use a tag with a small value set such as `channel=web` or `channel=store`.

## Reading count, totalAmount, mean, and max

Methods on `DistributionSummary` return four metrics:

~~~java
long count = summary.count();
double total = summary.totalAmount();
double average = summary.mean();
double maximum = summary.max();
~~~

### count: Number of Recorded Samples

`count()` returns the number of valid recordings since the meter was created. Calling `record(300)` increments count by one, not by 300. Count is the number of observations, not the total units inside the observations.

For example, if you record three batches with 10, 20, and 30 records respectively:

- count = 3: three batches were observed.
- totalAmount = 60: a total of 60 records across the batches.

If the operational question is "how many batches were processed?", read `count`. If the question is "how many records were processed?", read total amount or measure record count separately according to the business definition.

### totalAmount: Sum of Values

`totalAmount()` returns the sum of all recorded values. This metric is useful when you need total bytes, total items, or total work units within the scope of the meter.

With samples of 120, 240, and 300 bytes:

\[
\text{totalAmount} = 120 + 240 + 300 = 660
\]

Total amount can grow very quickly if units are large or traffic is high. Choose an appropriate data type and unit, and avoid interpreting total amount as the number of observations.

### mean: Average Value

`mean()` returns the average value of recorded samples. It can be understood with the formula:

\[
\text{mean} =
\begin{cases}
0 & \text{when count = 0}\\
\dfrac{\text{totalAmount}}{\text{count}} & \text{when count > 0}
\end{cases}
\]

With samples of 120, 240, and 300 bytes:

\[
\text{mean} = \frac{660}{3} = 220 \text{ bytes}
\]

Micrometer provides `mean()` directly on `DistributionSummary`. When computing it manually, handle the `count = 0` case to avoid division by zero.

Mean is useful for tracking overall trends, but it can hide a few very large samples. For example, many small responses and one huge response can produce a sharp increase in mean even though most responses remain small. When you need to understand the tail of the distribution, also look at `max`, percentiles, or histograms.

### max: Largest Value in the Statistics Window

`max()` returns the largest value observed within the statistics window maintained by the summary's implementation. In common implementations such as `CumulativeDistributionSummary` and `StepDistributionSummary`, `max` uses a `TimeWindowMax` mechanism.

This has an important consequence: `max()` is not necessarily the largest value across the entire application lifecycle. When there are no new samples and old windows expire, `max` can return to 0. How long old samples are retained depends on `expiry` multiplied by `bufferLength` in `DistributionStatisticConfig`; the default `bufferLength` is typically 3, while the default `expiry` depends on the registry's step or specific configuration.

Example:

- Within a window, recorded values are 100, 200, and 900; max is 900.
- After the window containing sample 900 expires, if new samples are only 100 and 150, current max may be 150.
- If there are no new samples and old windows expire completely, max may return to 0.

Therefore, when reading `max` on a dashboard, treat it as a recent maximum within the statistics window. Do not use it as a permanent historical record. A `max` value of 0 is also insufficient to conclude that no samples ever occurred, because `record(0)` is valid and an older `max` may have expired; read `count` alongside related metrics. If you need to store the largest value since application startup or across restarts, design a dedicated storage mechanism with explicit semantics.

## Distinguishing the Four Metrics Through an Example

Suppose an API records the sizes of five responses in bytes:

| Response | Size |
|---|---:|
| A | 100 |
| B | 150 |
| C | 200 |
| D | 250 |
| E | 800 |

Aggregated results:

| Metric | Result | Question Answered |
|---|---:|---|
| Count | 5 | How many responses were recorded? |
| Total amount | 1,500 bytes | What is the total response size? |
| Mean | 300 bytes | What is the average size? |
| Max | 800 bytes | What is the largest response in the statistics window? |

Mean is 300 bytes, yet four out of five responses are at most 250 bytes. Max helps spot the unusually large sample that mean does not fully convey. If you need to know how many responses exceeded 500 bytes, use a histogram/SLO bucket or a dedicated Counter for the "response exceeded threshold" event; you cannot deduce that exact count from `count`, `totalAmount`, `mean`, and `max` alone.

## Choosing Units and Scale

### Setting the Base Unit

When creating a summary, set `baseUnit` if the quantity has a natural unit:

~~~java
DistributionSummary.builder("http.response.size")
        .baseUnit("bytes")
        .register(registry);
~~~

The unit helps dashboard readers understand what the value represents. Keep one consistent unit across the entire metric. For example, do not record some samples in bytes and others in kilobytes into the same summary.

### Using scale When the Value Range Needs Conversion

The builder provides `scale(...)` to multiply each recorded value by a factor. For example, a ratio from 0 to 1 can be scaled to a 0 to 100 range:

~~~java
DistributionSummary ratio = DistributionSummary
        .builder("business.checkout.completion.ratio")
        .description("Checkout completion rate in percent")
        .baseUnit("percent")
        .scale(100)
        .register(registry);

ratio.record(0.85); // records value 85
~~~

When using `scale`, aggregated metrics also reflect the scaled values. Document this clearly in the metric description so query authors do not confuse a 0.85 ratio with 85 percent.

## Reading Metrics in Monitoring Systems

In time-series registries such as Prometheus, `DistributionSummary` is typically exported as `count` and `sum`; when histograms are enabled, buckets are added. Metric names and suffixes depend on name normalization rules, base unit, and registry version.

Illustrative example:

~~~text
http_response_size_bytes_count 5
http_response_size_bytes_sum 1500
~~~

`count` is the sample count; `sum` is the total amount. Mean is usually calculated as `sum` divided by `count` rather than exported as a separate series. Max may be exported as a separate metric depending on registry and version; check the `/actuator/prometheus` endpoint or actual scrape data before writing queries.

In Prometheus, you can compute the mean of recent samples over a five-minute window using the ratio of the rate of `sum` to `count`:

~~~promql
sum by (uri) (
  rate(http_response_size_bytes_sum[5m])
)
/
sum by (uri) (
  rate(http_response_size_bytes_count[5m])
)
~~~

This is a weighted average over the observations in the window, which is more accurate than averaging individual per-instance means. To count the increase in samples over one hour:

~~~promql
sum by (uri) (
  increase(http_response_size_bytes_count[1h])
)
~~~

Replace the metric and label names with the actual names exported by the registry. With a cumulative registry, `count` and `totalAmount` typically accumulate since the meter was created; with a step registry, exported values may reflect the current step. `max` in common implementations is computed over its own statistics window. Understand the backend's semantics before comparing `count`, `mean`, and `max` directly.

## Testing DistributionSummary

`SimpleMeterRegistry` is well suited for unit tests because it keeps data in memory and requires no backend connection:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class DistributionSummaryTest {
    @Test
    void recordsCountTotalMeanAndMax() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            DistributionSummary summary = DistributionSummary
                    .builder("test.response.size")
                    .baseUnit("bytes")
                    .register(registry);

            summary.record(120);
            summary.record(240);
            summary.record(300);

            assertThat(summary.count()).isEqualTo(3);
            assertThat(summary.totalAmount()).isEqualTo(660.0);
            assertThat(summary.mean()).isEqualTo(220.0);
            assertThat(summary.max()).isEqualTo(300.0);
        } finally {
            registry.close();
        }
    }

    @Test
    void ignoresNegativeValues() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            DistributionSummary summary = registry.summary("test.payload.size");

            summary.record(100);
            summary.record(-50);

            assertThat(summary.count()).isEqualTo(1);
            assertThat(summary.totalAmount()).isEqualTo(100.0);
        } finally {
            registry.close();
        }
    }
}
~~~

The first test verifies the four metrics from three known samples. The second test verifies that negative values are ignored and do not increment `count` or `totalAmount`. Avoid tests that wait in real time to verify `max` expiration; if you need to test window lifecycle, configure a controllable clock and test-appropriate expiry.

Beyond unit tests, integration tests should verify that the metric appears at the application endpoint, names and units are normalized as expected, tags have finite cardinality, and histograms are enabled only when needed.

## Common Pitfalls

**Confusing count with total units.** One call to `record(500)` increments count by one and total amount by 500. Clarify whether you are counting samples or units inside samples.

**Treating mean as the average of instance means.** When aggregating across multiple instances, divide total sum by total count to obtain a weighted average.

**Treating max as a permanent maximum.** Max in common implementations is a time-window max and can drop back to 0 after old samples expire.

**Recording negative values.** `DistributionSummary.record()` ignores negative values. If the measured quantity can have positive and negative values, choose a different representation or split into non-negative quantities according to analysis requirements.

**Mixing units.** Do not record bytes and kilobytes into the same summary. Use `baseUnit` and convert data before recording.

**Using unbounded tag values.** Do not attach user IDs, order IDs, or full URLs as tags. Use bounded dimensions such as channel or route template.

**Enabling histograms without bounding the value range.** Histograms can generate many additional data series. When enabling percentile histograms, set appropriate expected value bounds and consider memory and cardinality costs.

## Checklist for Adding DistributionSummary to an Application

1. The quantity to measure is numeric, not time.
2. Each `record()` call corresponds to a clearly defined observation.
3. Only record non-negative values; validate input data before recording.
4. Choose a consistent unit and declare `baseUnit`.
5. Use `count()` to count samples, `totalAmount()` to sum values, and `mean()` to inspect the average.
6. Interpret `max()` according to the registry's statistics window.
7. When aggregating across multiple instances, compute mean as total amount divided by total count.
8. Keep tags within a finite value set.
9. Enable histograms/percentiles only when dashboards or alerts need detailed distributions.
10. Test `count`, `totalAmount`, `mean`, `max`, and behavior with negative inputs.

## Conclusion

DistributionSummary provides a consistent way to record distributions of numeric quantities. `count()` reports the number of samples, `totalAmount()` reports the sum of values, `mean()` reports the average, and `max()` reports the maximum within the statistics window maintained by the implementation. Understanding the differences among these four metrics, choosing consistent units, and testing input data will ensure metrics accurately reflect application behavior.

## References

- [Micrometer - Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): creating summaries, scaling, time-windowed max, histograms, and memory cost.
- [Micrometer - DistributionSummary API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/DistributionSummary.html): contract for `record`, `count`, `totalAmount`, `mean`, and `max`.
- [Micrometer - Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): configuring histograms and percentiles.
