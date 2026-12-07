# DistributionSummary for Measuring Non-Time Quantity Distributions

DistributionSummary is a Micrometer meter used to record the distribution of measured values that are not durations. Common examples include request or response sizes, bytes transferred, number of records in a batch, number of items processed per run, or data volume of an event. On each recording, the application provides a value; DistributionSummary accumulates the recording count and the total of the values, and can also provide distribution statistics such as histograms and percentiles depending on configuration.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, DistributionSummary complements Counter, Gauge, and Timer. Counter counts events, Gauge observes current state, Timer measures durations, while DistributionSummary helps answer the questions: how large is each processing run typically, how are the values distributed, and how frequently do unusually large cases occur?

## 1. What Is DistributionSummary Used to Measure?

DistributionSummary is appropriate when each operation produces a meaningful numeric quantity and you need to analyze the distribution of that quantity.

Examples:

- Request or response size in bytes.
- Number of records processed in a batch.
- Number of items returned in a query.
- Size of messages sent through a message broker.
- Size of files processed.
- Number of elements loaded into a cache on each refresh.

DistributionSummary has no time semantics. If you need to measure how long an operation takes, use Timer. If you only need to count how many times an operation occurs, use Counter. If you want to track the number of items currently sitting in a queue, use Gauge.

| Meter Type | Primary Question | Example |
|---|---|---|
| Counter | How many events have occurred? | Total number of batches processed |
| Gauge | What is the current state? | Number of items waiting in the queue |
| Timer | How long does an operation take? | Batch processing duration |
| DistributionSummary | What is the magnitude/distribution of the value produced by each operation? | Number of records in each batch |

A batch processing pipeline can use all four meters: Counter to count batches, Gauge to measure waiting batches, Timer to measure processing time, and DistributionSummary to measure the number of records in each batch. Each meter answers a different question.

## 2. Basic Statistics of DistributionSummary

When an application records multiple values, DistributionSummary provides foundational statistics:

- **count**: number of recorded values.
- **totalAmount**: sum of all recorded values.
- **mean**: average value, which can be calculated as totalAmount divided by count when count is greater than 0.
- **max**: largest value within the statistics window maintained by the registry; this is not necessarily the largest value since the application started.

For example, an application records five response sizes: 100, 200, 300, 400, and 1,000 bytes.

- count = 5.
- totalAmount = 2,000 bytes.
- mean = 400 bytes per response.
- max observed in the current statistics window is 1,000 bytes.

Count and totalAmount are useful for calculating averages and total data volume. However, these two numbers do not fully describe the distribution. Two systems can share the same mean of 400 bytes, yet one system has responses of nearly equal size while the other has many small responses and a few very large ones. Histograms or percentiles help reveal that difference.

## 3. Initializing DistributionSummary in Micrometer

You can create a DistributionSummary from a MeterRegistry using the builder:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ResponseSizeMetrics {
    private final DistributionSummary responseSize;

    public ResponseSizeMetrics(MeterRegistry registry) {
        this.responseSize = DistributionSummary
                .builder("http.response.size")
                .description("HTTP response body size")
                .baseUnit("bytes")
                .register(registry);
    }

    public void recordResponse(byte[] body) {
        responseSize.record(body.length);
    }
}
~~~

In the example:

- The meter name describes the quantity being recorded.
- The description explains what the value represents.
- The base unit is bytes so readers understand the unit.
- Each response is recorded using the byte array length.
- The meter is registered once and reused for subsequent recordings.

If you need to measure the byte size of a string, you must specify the encoding before calculating the size. The character length of a String does not necessarily equal the number of bytes when UTF-8 encoded:

~~~java
int sizeInBytes = responseText.getBytes(StandardCharsets.UTF_8).length;
responseSize.record(sizeInBytes);
~~~

Do not mix bytes, kilobytes, and character counts into the same DistributionSummary. Every recording on a meter must have the same meaning and unit. If you want to display kilobytes, either convert consistently before recording and set the appropriate base unit, or record bytes and convert units at the query/display layer.

## 4. Recording Quantity per Processing Run

DistributionSummary is useful when you want to know the scale of each processing run rather than just the total event count.

For example, an import batch may contain varying numbers of records:

~~~java
import java.util.List;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class ImportMetrics {
    private final DistributionSummary batchSize;
    private final ImportService importService;

    public ImportMetrics(MeterRegistry registry, ImportService importService) {
        this.batchSize = DistributionSummary.builder("import.batch.size")
                .description("Number of records in each import batch")
                .baseUnit("records")
                .register(registry);
        this.importService = importService;
    }

    public void processBatch(List<Record> records) {
        batchSize.record(records.size());
        importService.process(records);
    }
}
~~~

If batches have 10, 20, and 50 records, DistributionSummary has a count of 3 and a totalAmount of 80. The average is approximately 26.67 records per batch. The distribution also shows at what levels large batches typically appear.

You need to decide on a recording point that matches the operational question. If you want to know the size of incoming batches, record when the batch is received. If you want to know the size of successfully processed batches, record after processing succeeds. If you want to measure failed batches as well, you can record at the start and classify the result using another meter or an outcome tag with a bounded value set.

Do not confuse the number of batch runs with the number of records. A Counter can count total batches; DistributionSummary records the number of records in each batch. If a batch has 50 records, the batch Counter increments by one while DistributionSummary records one sample with value 50.

## 5. Configuring Percentiles and Histograms

DistributionSummary can export percentile and histogram statistics. These two mechanisms serve different needs.

### Client-Side Computed Percentiles

You can ask Micrometer to compute specific percentiles:

~~~java
DistributionSummary payloadSize = DistributionSummary.builder("message.payload.size")
        .description("Message payload size")
        .baseUnit("bytes")
        .publishPercentiles(0.50, 0.90, 0.95, 0.99)
        .register(registry);
~~~

These percentiles let you observe p50, p90, p95, or p99 of the distribution at each instance/registry. They are useful for monitoring local distributions, but percentiles computed separately on each instance cannot be summed or averaged to produce an accurate percentile across the entire cluster.

For example, p95 of instance A and p95 of instance B cannot be added together and divided by two to obtain the p95 of both instances. Percentiles are not aggregatable like sum or count.

### Histogram Buckets for Backend Aggregation

If you need to aggregate distributions across multiple instances, enable percentile histograms:

~~~java
DistributionSummary payloadSize = DistributionSummary.builder("message.payload.size")
        .description("Message payload size")
        .baseUnit("bytes")
        .publishPercentileHistogram()
        .register(registry);
~~~

A histogram records sample counts falling into thresholded buckets. The backend can sum sample counts in matching buckets across instances and then compute percentiles over the aggregated distribution.

With Prometheus, histograms are typically exported as bucket series with an `le` label, along with count and sum. The final metric name depends on the normalization rules and base unit of the Prometheus registry; inspect the export endpoint before writing queries.

### Service Level Objectives (SLO) Boundaries

If the system has specific operational thresholds, you can configure matching bucket boundaries:

~~~java
DistributionSummary batchSize = DistributionSummary.builder("import.batch.size")
        .description("Number of records in each import batch")
        .baseUnit("records")
        .serviceLevelObjectives(100, 500, 1000, 5000)
        .register(registry);
~~~

The thresholds must use the same unit as the recorded values. The example above sets boundaries at 100, 500, 1,000, and 5,000 records. They can help answer questions such as what percentage of batches have at most 500 records.

Histograms carry a cost: each bucket adds a series per tag combination. Therefore, only enable histograms and add thresholds that are genuinely needed. Consider the number of meters, tags, instances, and buckets before deploying at large scale.

## 6. Choosing Distribution Thresholds by Value Range

For a histogram to be useful, you need to understand the typical value range and meaningful boundaries. For example, if payloads typically range from a few bytes to 2 MB, histogram thresholds should reflect that range. If thresholds are set too wide or too numerous, data can consume resources without helping answer operational questions.

Some principles:

- Choose the unit and value range before configuring the histogram.
- Use SLO boundaries aligned with business or infrastructure thresholds that need monitoring.
- Do not create hundreds of closely spaced thresholds without corresponding operational decisions.
- Use minimum/maximum expected value when you need to bound the bucket range generated by the registry; choose values appropriate for real data and the Micrometer version in use.
- Monitor time series count after enabling histograms.

Depending on configuration, values outside SLO thresholds may still be recorded in total count/sum; SLO boundaries are statistical boundaries, not filters that drop data. Verify the specific bucket and exporter behavior of the registry in use.

## 7. Querying DistributionSummary in Prometheus

When a Prometheus registry exports a DistributionSummary, the series typically include count and sum; histograms add buckets. Metric names depend on naming conversion rules and base unit, so the examples below assume the actual endpoint exports these series:

- http_response_size_bytes_count
- http_response_size_bytes_sum
- http_response_size_bytes_bucket

To calculate the average number of responses per second over five minutes:

~~~promql
sum(rate(http_response_size_bytes_count[5m]))
~~~

To calculate the average response size over five minutes:

~~~promql
sum(rate(http_response_size_bytes_sum[5m]))
/
sum(rate(http_response_size_bytes_count[5m]))
~~~

The numerator is the rate of increase in total bytes per second; the denominator is the rate of increase in response count per second. The ratio of the two values is the average bytes per response within the window.

If histogram buckets are enabled, you can estimate the p95 response size:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_response_size_bytes_bucket[5m])
  )
)
~~~

You must preserve the `le` label when summing buckets so the `histogram_quantile` function can compute the quantile. Other tags can be added to the grouping if you want to view p95 by service, environment, or region:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, region, le) (
    rate(http_response_size_bytes_bucket[5m])
  )
)
~~~

To calculate the total bytes recorded over one hour, you can use:

~~~promql
sum(increase(http_response_size_bytes_sum[1h]))
~~~

Queries must use the exact series and label names that appear in Prometheus. Do not guess metric names solely from the builder name; inspect the endpoint or use autocomplete in the Prometheus UI.

## 8. Distinguishing Percentile, Mean, and Max

These three statistics answer different questions:

| Statistic | Meaning | Used For |
|---|---|---|
| Mean | Sum of values divided by recording count | Tracking the average level |
| Percentile p95 | 95% of samples fall at or below the 95th percentile threshold | Observing typical behavior and the distribution tail |
| Max | Largest value in the current statistics window | Detecting recent unusually large samples |

Mean can be pulled up by a few very large samples. P95 helps observe the tail without being dominated by a single sample like max. Max can change or drop after the statistics window expires; do not treat it as a permanent cumulative maximum.

If the goal is to enforce that payloads do not exceed a limit, combine metrics with validation or limiting mechanisms in the application. DistributionSummary only observes and reports; it does not block oversized requests on its own.

## 9. Controlling Tags and Cardinality

Each combination of metric name and tags creates a time series. When histograms are enabled, the number of buckets multiplies the series count for each combination. Therefore, tags must have a small and stable set of values.

Appropriate tags may include:

- service: checkout-service, catalog-service.
- environment: development, staging, production.
- region: defined deployment regions.
- payload_type: json, protobuf, image if the value set is controlled.
- outcome: success, failure.

Do not use requestId, userId, orderId, email, or URLs containing IDs as tags. These values can create a series for nearly every request or user. If you need to trace a specific payload, use logs or traces with appropriate data controls.

Do not register a new DistributionSummary per request with a tag carrying a unique ID. Register the meter by name and low-cardinality classification dimensions, then record multiple samples into that meter.

## 10. Testing DistributionSummary

You can use `SimpleMeterRegistry` to verify count and totalAmount in unit tests:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DistributionSummaryTest {

    @Test
    void recordsCountAndTotalAmount() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        DistributionSummary summary = DistributionSummary.builder("payload.size")
                .baseUnit("bytes")
                .register(registry);

        summary.record(100);
        summary.record(200);
        summary.record(300);

        assertThat(summary.count()).isEqualTo(3);
        assertThat(summary.totalAmount()).isEqualTo(600.0);
        assertThat(summary.totalAmount() / summary.count())
                .isEqualTo(200.0);

        registry.close();
    }
}
~~~

This test verifies that three samples are recorded and the total amount equals 600. You can add tests for empty batches, boundary values, units, and tags to ensure the metric does not record the wrong semantics.

If percentiles or histograms are configured, inspect the registry export endpoint or backend data to confirm that buckets/percentiles are generated as expected. `SimpleMeterRegistry` is suitable for basic recording logic, but does not prove that a Prometheus or OTLP exporter configuration is working.

## 11. Choosing the Right Meter for a Quantity

Before using DistributionSummary, determine:

1. **What quantity is being recorded?** Payload size, item count, byte count, or another value?
2. **Is the unit consistent?** Do not mix bytes with characters or records with batches.
3. **What does each `record` call represent?** One response, one batch, or one file?
4. **Which statistics are needed?** Count/sum/mean, local percentiles, or cluster-wide aggregated histograms?
5. **Are histogram thresholds meaningful?** Choose buckets/SLOs based on value range and operational needs.
6. **Is tag cardinality controlled?** Use only classification dimensions with bounded value sets.

DistributionSummary helps understand the scale and distribution shape of non-time quantities. When you record in consistent units, choose the right recording point, configure histograms according to actual needs, and bound tags, metrics can reveal typical payload sizes, batch skew, and the frequency of large values that plain counts or averages cannot show.
