# Applications for Data Size, Item Count, or Work per Run

DistributionSummary in Micrometer is used to record the distribution of numeric values that are not durations. It is appropriate when an application needs to know how large each payload is, how many items are in each batch, or how much work each processing run handles. From these recordings, Micrometer provides sample count, total amount, mean, and maximum value; when configured with histograms or percentiles, the monitoring system can analyze the shape of the distribution.

The key point is that each call to `record(amount)` represents a single observation. If you record the size of each payload, count is the number of measured payloads, and totalAmount is their total byte count. If you record the number of items in each batch, count is the number of batches, and totalAmount is the total number of items processed across the recorded batches.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module guides you through instrumenting Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled labels; integrating with Spring Boot; exporting metrics to monitoring systems; controlling cardinality; testing instrumentation; and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Choose DistributionSummary for non-duration numeric data.
- Distinguish the number of recordings from the total amount of data or work.
- Choose a base unit and ensure recorded values use the right unit.
- Instrument payload size, item count per batch, and work per run.
- Verify count, totalAmount, mean, and max using known data.
- Configure appropriate histograms, percentiles, and distribution thresholds.
- Bound tag cardinality and review metric costs.

## 1. When to Use DistributionSummary?

DistributionSummary records independent numeric values per observation. It is useful when you need to analyze a set of values that can vary in size, such as:

- Request or response size in bytes.
- Number of records in each import/export batch.
- Number of items processed in a worker run.
- Number of messages grouped in a flush.
- Number of items computed or updated in a single operation.
- Amount of data read, written, or transformed in each processing run.

Use DistributionSummary when the value to record is a meaningful numeric quantity and you want to analyze its distribution. If you only need to count events, Counter is simpler. If you need to observe a current value that can go up or down, use Gauge. If the quantity is execution time, use Timer.

| Need | Suitable Meter | Example |
| --- | --- | --- |
| Count batches executed | Counter | Increment once per batch |
| Measure items in each batch | DistributionSummary | Record 100, 200, 300 items |
| Observe items currently remaining in a queue | Gauge | Read current queue size |
| Measure batch processing duration | Timer | Record duration of each batch |
| Measure size of each payload | DistributionSummary | Record byte count of each payload |

Multiple meter types can be used together for a single operation. For example, a worker can use a Counter to count batches, a DistributionSummary to measure items per batch, and a Timer to measure processing time per batch. Each meter answers a distinct question.

## 2. Understanding count, totalAmount, mean, and max

Suppose a worker processes four batches with item counts of 100, 200, 300, and 400.

| Batch | Item Count |
| ---: | ---: |
| 1 | 100 |
| 2 | 200 |
| 3 | 300 |
| 4 | 400 |

The DistributionSummary statistics are interpreted as follows:

| Statistic | Result | Meaning |
| --- | ---: | --- |
| count | 4 | Four recordings occurred, i.e., four batches |
| totalAmount | 1,000 | Total of 1,000 items across the batches |
| mean | 250 | Average of 250 items per batch |
| max | 400 | Largest observed batch has 400 items |

**Count** is the number of valid record calls, not the total number of items. In this example, count equals 4 because there are four batches.

**Total amount** is the sum of recorded values. For batch size, this sum corresponds to the total number of items across recorded batches. For payload size, this sum corresponds to the total bytes across recorded payloads.

**Mean** is the arithmetic average of recorded values:

`mean = totalAmount / count`

**Max** is the largest value currently retained by the max statistic within its time window. You should not assume max is the largest value since the process started; time-window behavior depends on statistics configuration.

## 3. Recording Payload Size in Bytes

A common use case is measuring request payload size. If the application receives a byte array, `payload.length` gives the byte count of the payload.

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class PayloadMetrics {

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary
                .builder("http.request.payload")
                .description("Request payload size")
                .baseUnit("bytes")
                .register(registry);
    }

    public void record(byte[] payload) {
        if (payload == null) {
            return;
        }

        payloadSize.record(payload.length);
    }
}
```

Each payload is recorded once. For example, three payloads with sizes 512, 1,024, and 2,048 bytes produce:

- count = 3 payloads.
- totalAmount = 3,584 bytes.
- mean = approximately 1,194.67 bytes per payload.
- max = 2,048 bytes in the current max window.

The base unit `bytes` describes the unit of the value. It does not convert measurements automatically. If you call `record(1024)`, the recorded value is 1,024 bytes by the application's convention. If you want to record kilobytes, you must convert the value yourself and declare the corresponding base unit.

For `byte[]`, `length` is the number of bytes. For `String`, `length()` returns the number of UTF-16 code units, not the number of UTF-8 bytes. If you need to measure string size transmitted over the network, measure bytes after encoding:

```java
import java.nio.charset.StandardCharsets;

int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;
payloadSize.record(utf8Bytes);
```

Do not put payload content into tags or meter names. Only record aggregated size measurements.

## 4. Measuring Item Count per Batch

DistributionSummary is well suited for understanding batch sizes and how the system groups work. For example, a worker reads records from a queue and processes them in batches.

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class BatchMetrics {

    private final DistributionSummary batchSize;

    public BatchMetrics(MeterRegistry registry) {
        this.batchSize = DistributionSummary
                .builder("worker.batch.size")
                .description("Number of items in each batch")
                .baseUnit("items")
                .register(registry);
    }

    public void recordBatchSize(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException(
                    "itemCount must not be negative"
            );
        }

        batchSize.record(itemCount);
    }
}
```

Suppose the worker records batches with 10, 20, 20, 50, and 100 items:

- count = 5 batches.
- totalAmount = 200 items.
- mean = 40 items per batch.
- max = 100 items in the current max window.

These statistics help answer whether the worker frequently processes overly small batches, experiences very large batches, or sees batch sizes vary widely between runs. When combined with a Timer measuring processing duration, you can evaluate the trade-off between throughput and latency.

If an empty batch is a meaningful processing run, you can record 0 so the distribution reflects empty batches. If an empty batch means no batch was created, do not record it. What matters is keeping the semantics of a `record` call consistent across the entire instrumentation.

## 5. Measuring Work per Processing Run

Item count does not always accurately reflect the amount of work. For example, a batch of 10 small images may process faster than a batch of 10 large images. A worker can define the work quantity in bytes, page count, operation count, transformed records, or an additive business unit.

Choose a meaningful unit:

| Work | Recordable Quantity | Illustrative Base Unit |
| --- | --- | --- |
| File compression | Input or output bytes per run | bytes |
| Image processing | Pixels or images per batch | pixels or images |
| Data import | Records read or written per run | records |
| Computation | Items or operations processed | items or operations |
| Data synchronization | Records synchronized per run | records |
| Message sending | Messages per flush | messages |

For example, an import run can record the number of records actually processed:

```java
public void importBatch(List<ImportRecord> records) {
    int processed = process(records);

    importedRecordsPerBatch.record(processed);
}
```

Decide clearly whether to record input items, successfully processed items, or output items. These are three distinct quantities when validation or partial failures occur. If you need to track them separately, use separate meters or a result tag with a bounded value set such as `result=success` and `result=partial`.

Do not mix incompatible units into the same DistributionSummary. For instance, do not record bytes, record counts, and durations into the same meter just because they are all numbers. The name, base unit, and semantics of a meter must stay consistent.

## 6. Creating and Reading DistributionSummary

You can create a DistributionSummary directly from a MeterRegistry:

```java
DistributionSummary summary = DistributionSummary
        .builder("worker.batch.size")
        .description("Number of items in each batch")
        .baseUnit("items")
        .register(registry);

summary.record(100);
summary.record(200);
summary.record(300);
summary.record(400);

long count = summary.count();
double total = summary.totalAmount();
double mean = summary.mean();
double max = summary.max();
```

Unlike Timer, DistributionSummary does not take a `TimeUnit` when reading. Values are recorded in the unit agreed upon by the application and described by `baseUnit`. Therefore, keep the same unit across the entire data path.

You can use the builder to declare tags with controlled cardinality:

```java
DistributionSummary.builder("worker.batch.size")
        .description("Number of items in each batch")
        .baseUnit("items")
        .tag("worker", "invoice")
        .tag("result", "success")
        .register(registry);
```

Tags should come from configuration catalogs or finite enums. Do not use batch IDs, message IDs, user IDs, or arbitrary file names as tags.

## 7. Testing with Known Data

Use `SimpleMeterRegistry` to verify statistics against a fixed dataset:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DistributionSummaryTest {

    @Test
    void calculatesStatisticsForKnownBatchSizes() {
        var registry = new SimpleMeterRegistry();

        DistributionSummary summary = DistributionSummary
                .builder("worker.batch.size")
                .baseUnit("items")
                .register(registry);

        summary.record(100);
        summary.record(200);
        summary.record(300);
        summary.record(400);

        assertThat(summary.count()).isEqualTo(4L);
        assertThat(summary.totalAmount()).isEqualTo(1000.0);
        assertThat(summary.mean()).isEqualTo(250.0);
        assertThat(summary.max()).isEqualTo(400.0);
    }
}
```

The test confirms that each `record` call counts as one observation and the statistics match the data. Additional tests should cover:

- A single observation.
- A value of 0 if valid data.
- Recording the same value multiple times.
- Batch size varying across calls.
- Negative or invalid inputs according to application policy.
- Different tags creating separate meters.

Do not use real elapsed time to test DistributionSummary. The values to record are business quantities such as bytes or item counts, so you can test with fixed numbers.

## 8. Histograms and Percentiles

Count, totalAmount, mean, and max do not fully describe distribution shape. Two payload groups can have the same mean yet differ significantly: the first group has similar sizes, while the second has many small payloads and a few very large ones.

Histograms and percentiles help observe dispersion:

- p50 gives the median, where half of observations do not exceed this threshold.
- p90 or p95 shows the upper range for the majority of observations.
- p99 helps observe the distribution tail, though it requires enough samples to interpret stably.
- Histograms show the count of observations falling within value intervals.

You can configure percentiles on a DistributionSummary:

```java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload")
        .description("Request payload size")
        .baseUnit("bytes")
        .publishPercentiles(0.50, 0.90, 0.95, 0.99)
        .register(registry);
```

Percentiles are calculated in-process and exported as statistical values of the meter. They are useful when reading per-instance percentiles, but percentiles from multiple instances cannot be summed or averaged to obtain a system-wide percentile.

If the backend supports histograms, you can configure percentile histograms:

```java
DistributionSummary payloadSize = DistributionSummary
        .builder("http.request.payload")
        .description("Request payload size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .register(registry);
```

Histograms create additional time series and increase storage, ingestion, and query costs. In return, a supporting backend can aggregate buckets across instances to compute global percentiles. Verify the capabilities and rules of the backend in use.

### Choosing Histogram Thresholds by Data Domain

For payload sizes, thresholds might be 1 KiB, 4 KiB, 16 KiB, 64 KiB, and 256 KiB. For batch item counts, thresholds might be 10, 50, 100, 500, and 1,000. Thresholds must reflect how the application uses data and real operational limits.

Do not copy the same histogram configuration to every DistributionSummary. Payload bytes and record counts have different value ranges. Consider bucket count, interval widths, and query objectives before enabling histograms.

## 9. Interpreting Measurements in Operations

Statistics can be used to detect different changes:

| Observation | Possible Interpretation | What to Check |
| --- | --- | --- |
| Mean payload increases | Average request or response is larger | API, client, or input data changes |
| Max spikes sharply | A very large payload or batch occurred in the max window | A route, tenant, or task type generating large data |
| Count increases, totalAmount increases proportionally | More payloads or batches occurred | Traffic and job frequency |
| Count is stable but totalAmount increases | Average payload or batch is larger | Changes in data size or batching behavior |
| p95 increases while mean changes little | Distribution tail has grown | A group of large payloads or occasional anomalous runs |
| Batch size decreases steadily | Worker may be processing smaller batches | Batch config, aggregation wait time, or producer rate |

Do not conclude root causes from a single meter. For example, an increase in mean payload could be due to larger requests, or due to changes in tags or recording logic. Cross-reference with count, Timer, processing outcomes, and approved tag dimensions.

## 10. Cardinality Budget and Safe Data

Every combination of name and tags can create a separate meter. Using tags with arbitrary values such as batch ID, file name, user ID, or request ID can cause the meter count to grow rapidly.

Use tags such as:

- `worker=invoice` if the worker list is finitely configured.
- `result=success|failed|partial`.
- `format=json|csv|xml|other`.
- `source=api|queue|scheduled`.

Do not use payload content, user-submitted file names, batch codes, or business entity IDs as tags. For sensitive data, only record aggregated measurements and comply with the application's data protection policy.

If you need to bound cardinality, you can use `MeterFilter`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;

@Bean
MeterFilter batchWorkerTagLimit() {
    return MeterFilter.maximumAllowableTags(
            "worker.batch.size",
            "worker",
            10,
            MeterFilter.deny()
    );
}
```

This example limits the number of `worker` tag values for meters whose names start with `worker.batch.size`. The meter name, tag key, and limit must match the actual instrumentation. `MeterFilter` is an additional safeguard; normalize data before creating meters and monitor rejected meter counts.

## 11. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using Counter to record items per batch | Only know event count, not individual batch sizes | Use DistributionSummary |
| Using Timer for payload size | Wrong semantics because payload size is not a duration | Use DistributionSummary |
| Confusing count with totalAmount | Misinterpreting batch count as item count | Name statistics clearly |
| Recording bytes while declaring another base unit | Dashboards display wrong units | Align recorded unit and base unit |
| Using `String.length()` as UTF-8 byte count | Underestimating or misjudging transfer size | Measure bytes after encoding |
| Mixing multiple quantities in one summary | Totals and averages cannot be interpreted | Split meters by name and unit |
| Using dynamic IDs as tags | Cardinality explodes | Use enums or finite catalogs |
| Enabling overly wide histograms | Increases series count and backend cost | Choose buckets matching the data domain |
| Averaging percentiles across instances | Incorrect aggregated results | Use backend-aggregatable histograms |
| Looking only at mean | Misses large values in the distribution tail | Inspect histograms and percentiles too |

## 12. Implementation Checklist

Before introducing a DistributionSummary into an application, check:

1. Is the value to measure a non-time quantity or size?
2. Does a single `record()` call represent exactly one well-defined observation?
3. Is count the number of payloads, batches, or processing runs?
4. Does totalAmount have a clear unit and meaning?
5. Does `baseUnit` match the actual recorded values?
6. Are mean and max interpreted within the right statistical scope?
7. Are histograms or percentiles needed to observe the distribution tail?
8. Does the histogram fit an appropriate bucket and cardinality budget?
9. Do tags have finite value sets and contain no sensitive data?
10. Do tests use fixed numeric data and verify the main statistics?

## Conclusion

DistributionSummary is well suited for measuring the distribution of non-duration numeric quantities such as payload size, item count per batch, and work per run. Count shows the number of observations, totalAmount is the sum of recorded values, mean is the average value, and max is the largest value in the current statistics window.

Define clearly what each `record` call represents, keep recorded units and base units consistent, and choose histograms or percentiles when deeper distribution insight is needed. Combining DistributionSummary with Counter, Gauge, and Timer lets you observe execution counts, state, work size, and processing time while keeping each metric's semantics clear.
