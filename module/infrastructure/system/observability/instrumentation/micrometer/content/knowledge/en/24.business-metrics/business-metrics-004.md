# Measuring Data Size, Item Count, or Amount of Work per Run

## Objectives

Many business metrics do not simply count how many events occurred. A batch processing system needs to know how many records each batch contains; an API needs to know how large responses are; a pipeline needs to know how many items or how many bytes are processed per run. These values form a distribution, so using only a Counter cannot answer questions about average size or unusually large batches.

Micrometer provides DistributionSummary to record numerical values that are not durations. Each record(value) call creates one observation. From those observations, the application can read sample count, total amount, mean, and max over a statistical window; when histograms are configured, the backend can also calculate percentiles or counts below chosen thresholds.

After this lesson, you will be able to:

- Choose measurement units for payload size, item count, and workload per batch.
- Define whether one observation corresponds to one payload, one batch, or one processing run.
- Distinguish the number of recorded batches from the total number of processed items.
- Combine DistributionSummary with Counter, Timer, or Gauge for the right purpose.
- Design business tags with bounded cardinality.
- Read count, sum, mean, and histograms in the monitoring system.

## Define the business quantity precisely

Before creating a meter, define what each observation represents. The same number 500 can carry very different meanings:

- A message of 500 bytes.
- A batch of 500 records.
- An order of 500 items.
- A sync run processing 500 objects.

The metric name, base unit, and call site of record() must describe the exact same definition.

| Business question | What is one observation? | Quantity to record |
|---|---|---|
| How large are responses? | One response generated or received | Payload byte count |
| How many records does a batch contain? | One processed batch | Number of records in the batch |
| How many items are in an order? | One order | Item count of the order |
| How many objects does each sync run process? | One sync run | Number of objects processed in the run |
| How many bytes does a message contain? | One message | Message size |

Also define which state is counted:

- If payload size is recorded immediately on receipt, observations reflect received payloads, even if processing later fails.
- If a batch is recorded only after successful commit, observations reflect completed workload.
- If a batch is retried, whether to record one observation per attempt or only per logical batch must be stated explicitly.

Do not change the definition across application versions. If previously one observation was a batch attempt and later changes to a successful batch, the same metric will no longer be directly comparable over time.

## Why use DistributionSummary?

DistributionSummary fits distributions of non-negative, non-duration numerical quantities:

- Payload size in bytes.
- Number of items in an order.
- Number of records per batch.
- Number of messages processed per poll.
- Number of objects synced per cycle.

Each record(500) increments count by one and totalAmount by 500. It does not increment count by 500. This is the core difference between the number of observations and the amount of work inside each observation.

For example, three batches having 100, 200, and 300 records respectively:

| Stat | Value | Interpretation |
|---|---:|---|
| count | 3 | Three batches have been recorded |
| totalAmount | 600 | Total of 600 records across the batches |
| mean | 200 | Average of 200 records per batch |
| max | 300 | Largest batch in the current statistical window |

If the question is "how many batches were processed?", count answers it. If the question is "how many records were processed?", totalAmount answers it.

## Choose the meter based on the question

Not every quantity should use DistributionSummary:

| Question | Suitable meter | Reason |
|---|---|---|
| How many records are in each batch? | DistributionSummary | Need distribution of batch sizes |
| Total completed batches? | Counter | Only need to count events |
| Total processed records? | Counter incremented by record count | Need total item volume |
| How long does processing a batch take? | Timer | The quantity is duration |
| How many messages are currently in the queue? | Gauge | Value can rise and fall at different moments |
| How many bytes is each message? | DistributionSummary | Need distribution of payload sizes |

A practical rule is to use DistributionSummary to describe the work per run, Counter to count events or total volume, Timer to measure duration, and Gauge to observe current state.

## Example: measure record count per batch

Suppose a worker reads data in batches. We want to know:

1. How many batches completed?
2. How many records were in each batch?
3. Total records processed?
4. Did batches exceed expected operational thresholds?

We can use one DistributionSummary and two Counters:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class BatchMetrics {
    private final DistributionSummary batchSize;
    private final Counter completedBatches;
    private final Counter processedRecords;

    public BatchMetrics(MeterRegistry registry, String pipeline) {
        this.batchSize = DistributionSummary.builder("business.batch.size")
                .description("Number of records in each completed batch")
                .baseUnit("records")
                .tag("pipeline", pipeline)
                .publishPercentileHistogram()
                .serviceLevelObjectives(100, 500, 1_000)
                .register(registry);

        this.completedBatches = Counter.builder("business.batch.completed")
                .description("Total number of completed batches")
                .tag("pipeline", pipeline)
                .register(registry);

        this.processedRecords = Counter.builder("business.records.processed")
                .description("Total number of processed records")
                .baseUnit("records")
                .tag("pipeline", pipeline)
                .register(registry);
    }

    public void recordCompletedBatch(int recordCount) {
        if (recordCount < 0) {
            throw new IllegalArgumentException("recordCount must be non-negative");
        }

        batchSize.record(recordCount);
        completedBatches.increment();
        if (recordCount > 0) {
            processedRecords.increment(recordCount);
        }
    }
}
~~~

When the batch commits successfully, call recordCompletedBatch() exactly once:

~~~java
List<Record> records = repository.fetchNextBatch(batchLimit);

processor.process(records);
transaction.commit();

batchMetrics.recordCompletedBatch(records.size());
~~~

If processor or transaction fails, the example above does not record a completed batch. If you also want to measure batch attempts, create a separate metric named to reflect attempts and record it when an attempt ends. Do not use a single metric to mix successful batches with failed batches.

### Interpreting the meters

Suppose three completed batches had sizes 100, 200, and 300:

- business.batch.size has count 3 and totalAmount 600.
- business.batch.completed increases by 3.
- business.records.processed increases by 600.

The two Counters provide easily queryable cumulative totals. DistributionSummary adds the per-batch size distribution so small, large, or abnormally fluctuating batches stand out.

You do not need to create all three meters if the system only needs one answer. Choose meters according to dashboard and alerting needs to avoid redundant metrics.

## Example: measure payload size

For HTTP responses or message bodies, record size in bytes:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class PayloadMetrics {
    private final DistributionSummary responseBytes;

    public PayloadMetrics(MeterRegistry registry, String operation) {
        this.responseBytes = DistributionSummary
                .builder("business.payload.size")
                .description("Size of generated payload")
                .baseUnit("bytes")
                .tag("operation", operation)
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordResponse(byte[] body) {
        responseBytes.record(body.length);
    }
}
~~~

Measuring in bytes aligns with memory size and transport protocols. If a dashboard needs to display KiB or MiB, convert units at the presentation layer or create a converted metric with a clear name and base unit. Do not sometimes record bytes and other times kilobytes into the same summary.

If responses are compressed, decide whether you are measuring pre-compression or post-compression size. The two numbers answer different questions:

- Pre-compression size reflects the amount of business data.
- Post-compression size reflects the bytes transmitted over the network.

If both are needed, use two separate metric names, such as business.payload.uncompressed.size and business.payload.transmitted.size.

## Example: items in an order

An order is one observation. The recorded value is the item count of that order:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public final class OrderMetrics {
    private final DistributionSummary itemsPerOrder;

    public OrderMetrics(MeterRegistry registry) {
        this.itemsPerOrder = DistributionSummary
                .builder("business.order.items")
                .description("Number of items in each accepted order")
                .baseUnit("items")
                .publishPercentileHistogram()
                .serviceLevelObjectives(1, 5, 10, 25, 50)
                .register(registry);
    }

    public void recordAcceptedOrder(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException("itemCount must be non-negative");
        }

        itemsPerOrder.record(itemCount);
    }
}
~~~

An empty order with itemCount 0 is still a valid observation if the domain permits it. DistributionSummary accepts 0; negative values are ignored by standard implementations, so validate inputs to avoid silently dropping samples.

If there are multiple order types, you can add an order_type tag with a small set of values such as standard, express, or subscription. Do not add order_id because every order would create a separate time series.

## Choose units and scale

### Use a consistent unit

The base unit should describe the quantity:

| Metric | Suggested base unit |
|---|---|
| Payload size | bytes |
| Batch size | records |
| Items per order | items |
| Messages per poll | messages |
| Work units per run | units |

Units must remain consistent across all instances and application versions. If there are multiple currencies, physical unit types, or conversion rules, do not add them together into the same totalAmount.

### Use scale when intentional conversion is needed

DistributionSummary.Builder supports scale to multiply each value before recording. For example, the input is a ratio from 0 to 1, but the dashboard wants a percentage range from 0 to 100:

~~~java
DistributionSummary completionPercent = DistributionSummary
        .builder("business.import.completion")
        .description("Import completion percentage")
        .baseUnit("percent")
        .scale(100)
        .register(registry);

completionPercent.record(0.85); // records 85 percent
~~~

Count remains the number of observations; totalAmount, mean, and max reflect the scaled values. Clearly state the conversion in the description and metric name so query authors do not confuse 0.85 with 85.

## Read distributions and choose business thresholds

Count and totalAmount report sample count and total volume. Mean reports average size. However, mean can hide a few very large or very small batches.

For example, batches of sizes 10, 10, 10, and 970 records yield a mean of 250. Most batches have only 10 records; one huge batch pulls the mean up. When you need to understand the distribution, enable histograms or percentile histograms and choose appropriate buckets/SLOs.

In the BatchMetrics example, SLO boundaries of 100, 500, and 1,000 records help dashboards answer:

- How many batches do not exceed 100 records?
- How many batches fall within the thresholds of interest?
- Does the batch size distribution shift when traffic grows?

An SLO boundary does not automatically become an alert. It generates buckets for the backend to query; alerting rules or SLOs still need to be defined in the monitoring system.

### Client-side percentiles vs. backend histograms

Micrometer can compute client-side percentiles via publishPercentiles(...). These percentiles are useful for single-instance dashboards, but you cannot accurately combine percentiles across multiple instances by averaging them.

A percentile histogram exports buckets so the backend can aggregate before computing quantiles. For multi-instance systems, histograms are usually preferred when service-wide percentiles are needed. Histograms create additional series per bucket and per tag combination, so keep cardinality and bucket counts bounded.

Do not compare client-side p95 against backend histogram p95 without understanding their sources and aggregation methods.

## Query Prometheus

With a Prometheus registry, a DistributionSummary is typically exported as count and sum series. When histograms are enabled, the registry also exports bucket series. The final metric names depend on the naming convention and base unit.

Illustrative example:

~~~text
business_batch_size_records_count
business_batch_size_records_sum
business_batch_size_records_bucket
~~~

### Batches per second

~~~promql
sum by (pipeline) (
  rate(business_batch_size_records_count[5m])
)
~~~

### Records processed per second

~~~promql
sum by (pipeline) (
  rate(business_batch_size_records_sum[5m])
)
~~~

### Average batch size

~~~promql
sum by (pipeline) (
  rate(business_batch_size_records_sum[5m])
)
/
sum by (pipeline) (
  rate(business_batch_size_records_count[5m])
)
~~~

This is the weighted mean across observations in the five-minute window. Across multiple instances, sum both sum and count before dividing; do not average the individual per-instance means.

### Batch size percentiles

When histograms are enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, pipeline) (
    rate(business_batch_size_records_bucket[5m])
  )
)
~~~

Replace metric names and tags with actual data from the export endpoint. If histograms are not enabled, bucket queries will have no data.

## Design low-cardinality business tags

Tags enable breakdown along business dimensions, but each tag combination creates a time series. Choose dimensions with small, controlled sets of values:

| Suitable tag | Examples |
|---|---|
| pipeline | orders, inventory, billing |
| operation | import, export, reconcile |
| channel | web, mobile, store |
| result | success, rejected, failed |
| order_type | standard, express, subscription |

Avoid putting the following values into tags:

- order_id, customer_id, user_id.
- batch_id or message_id.
- Unique filenames or object keys.
- Full URLs or query strings.
- Exception messages or payloads.

If you need to investigate a specific batch, use logs or traces with the batch ID. Metrics answer trends and distributions across many batches; logs/traces provide details of a single batch.

If a business dimension has too many values, group it before recording, such as region by operational area or customer_tier by fixed plans. Do not rely on MeterFilter as a substitute for proper dimension design at the source.

## Test with SimpleMeterRegistry

Unit tests should verify that one observation corresponds to one batch and distinguish count from totalAmount:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class BatchMetricsTest {
    @Test
    void recordsBatchCountAndTotalProcessedRecordsSeparately() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            BatchMetrics metrics = new BatchMetrics(registry, "orders");

            metrics.recordCompletedBatch(100);
            metrics.recordCompletedBatch(200);
            metrics.recordCompletedBatch(300);

            DistributionSummary batchSize = registry.get("business.batch.size")
                    .tag("pipeline", "orders")
                    .summary();
            Counter completedBatches = registry.get("business.batch.completed")
                    .tag("pipeline", "orders")
                    .counter();
            Counter processedRecords = registry.get("business.records.processed")
                    .tag("pipeline", "orders")
                    .counter();

            assertThat(batchSize.count()).isEqualTo(3);
            assertThat(batchSize.totalAmount()).isEqualTo(600.0);
            assertThat(batchSize.mean()).isEqualTo(200.0);
            assertThat(completedBatches.count()).isEqualTo(3.0);
            assertThat(processedRecords.count()).isEqualTo(600.0);
        } finally {
            registry.close();
        }
    }
}
~~~

This test catches the common mistake of misunderstanding DistributionSummary.count() as the total number of items. It also verifies two Counters with different semantics: completed batch count and total processed records.

You should also test:

- Whether empty batches count as observations according to the domain.
- Whether failed batches are recorded under a separate attempt metric.
- Negative inputs are rejected before calling record().
- Tags fall within the allowed value set.
- Histogram buckets are exported when SLOs or percentile histograms are configured.
- PromQL mean and throughput match test data.

## Common mistakes

**Counting items using DistributionSummary's count.** count is the number of record() calls, not the sum of values. Use totalAmount or a Counter incremented by item count.

**Not defining the observation boundary.** Recording once per item versus once per batch produces two different distributions. Pick one definition and keep it stable.

**Recording both attempts and successes into the same summary.** On retry, the same logical batch may be counted multiple times. Separate attempt and completed metrics if both are needed.

**Mixing units.** Do not record bytes alongside KiB, or records alongside messages, in one meter if they do not share the same meaning.

**Looking only at the mean.** Unusually large batches can be masked. Use histograms or percentiles when inspecting distributions.

**Aggregating percentiles incorrectly.** Do not average per-instance p95 to derive service-wide p95. Use aggregatable histogram buckets.

**Putting individual identifiers in tags.** Batch, order, or message IDs drive cardinality up quickly. Put identifiers in logs or traces.

**Using DistributionSummary for durations.** If the quantity is latency, use a Timer to preserve proper semantics and time units.

## Implementation checklist

1. Define whether one observation corresponds to a payload, batch, order, or processing run.
2. Specify which state is counted: received, attempted, committed, or completed.
3. Choose DistributionSummary for distributions of non-time counts or sizes.
4. Choose separate Counters if batch counts or total item counts are needed.
5. Use Timer for durations and Gauge for instantaneous state.
6. Set a consistent base unit and use scale only when there is an explicit conversion rule.
7. Enable histograms/SLOs when threshold analysis or service-wide percentiles are required.
8. Keep business tags to bounded cardinality.
9. Aggregate mean from total sum divided by total count.
10. Test count, totalAmount, mean, and related Counters.
11. Verify metric names, units, buckets, and queries in the backend.

## Conclusion

Measuring data sizes and work per run requires a clear observation definition. DistributionSummary records one value per payload, batch, order, or processing run; count counts observations, while totalAmount reports the total quantity across those observations. Combine summaries with Counters when total events or total items are needed, use histograms when distributions and percentiles are required, and keep business tags low-cardinality. When these semantics stay stable, dashboards can show not only how much work the system did, but also how large or small each run was and how the distribution shifts over time.

## References

- [Micrometer - Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html): recording numerical values, scale, histograms, percentiles, and statistics configuration.
- [Micrometer - Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): client-side percentiles, percentile histograms, and quantile aggregation.
- [Micrometer - Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter semantics and counting events/totals.
- [Prometheus - Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): buckets, count, sum, and histogram_quantile queries.
