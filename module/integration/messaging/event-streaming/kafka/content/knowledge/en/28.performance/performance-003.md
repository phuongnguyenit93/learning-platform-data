# Measuring p50, p95, p99 Latency and Avoiding Conclusions from Averages

## Lesson Objectives

A Kafka pipeline may process tens of thousands of records per second while still forcing a subset of users to wait a very long time. Average latency often masks slow requests in the tail of the distribution. Therefore, when evaluating performance, monitor percentiles such as p50, p95, and p99, pinpoint the exact boundaries at which latency is measured, and correlate them with throughput, error rate, and system load.

This lesson explains how to read percentiles, select windows and sample sizes, collect histograms using Micrometer/Prometheus, analyze producer, broker, and consumer latencies, design controlled benchmarks, and avoid drawing wrong conclusions when aggregating metrics across multiple instances.

After this lesson, learners can:

- Explain p50, p95, p99 and their relationship to latency distributions.
- Understand why averages fail to describe tail latency.
- Choose appropriate histograms, buckets, and measurement windows.
- Distinguish latency at producer, broker, consumer, and end-to-end layers.
- Instrument Kafka processing duration using Micrometer.
- Query percentiles from Prometheus histograms.
- Avoid averaging percentiles across multiple instances.
- Design benchmarks with warm-up, stable load, and sufficient samples.
- Identify coordinated omission and sources of measurement bias.
- Optimize Kafka based on metrics rather than intuition-driven config changes.

## 1. What Are Latency and Percentiles?

Latency is the duration from a defined start point to a defined end point. Examples:

- Producer latency: from when the application calls send until the callback receives the result.
- Broker request latency: time the broker spends processing a request.
- Consumer processing latency: from when the handler starts processing a record until business logic finishes.
- End-to-end latency: from when an event is created or sent until the consumer finishes processing.

These numbers cannot substitute for one another. A pipeline with low producer latency can still exhibit high end-to-end latency if records wait in the topic or consumers process slowly.

Percentiles describe a value's position in a sorted sample distribution:

| Metric | How to Read |
|---|---|
| p50 | 50% of samples have latency less than or equal to this value; close to the median |
| p95 | 95% of samples have latency less than or equal to this value; 5% are slower |
| p99 | 99% of samples have latency less than or equal to this value; 1% are slower |
| p99.9 | 99.9% of samples have latency less than or equal to this value; 0.1% are slower |
| max | Slowest sample in the measurement window; highly sensitive to a single outlier |

For example, p99 = 250 ms means that within the measurement window and corresponding sample set, roughly 99% of executions completed in at most 250 ms, while roughly 1% were slower. It does not mean every request completed within 250 ms.

### 1.1. An Example Showing How Average Hides the Tail

Suppose there are 1,000 executions with the following distribution:

| Sample Count | Latency |
|---:|---:|
| 501 | 10 ms |
| 449 | 100 ms |
| 40 | 500 ms |
| 10 | 2,000 ms |

Using simple nearest-rank:

- p50 is at the 500th sample: 10 ms.
- p95 is at the 950th sample: 100 ms.
- p99 is at the 990th sample: 500 ms.
- max is 2,000 ms.

The average across all 1,000 samples is 89.91 ms. Looking only at the average, the system appears to handle a request in under 100 ms. Yet p99 reveals that 1% of requests take at least roughly half a second, and 10 requests take up to 2 seconds.

~~~mermaid
xychart-beta
    title "Example Latency by Percentile"
    x-axis ["p50", "p95", "p99", "max"]
    y-axis "Milliseconds" 0 --> 2000
    bar [10, 100, 500, 2000]
~~~

Average remains useful for calculating total resource consumption time or tracking load trends. The problem arises when using average as the sole representation of user experience or SLAs.

### 1.2. Median Is Not Average

Median is the middle value of a distribution after sorting. With an even number of samples, the calculation may average the two middle values. The median is less skewed by a few very large outliers than the arithmetic mean.

p50 is commonly treated as the median, though exact values depend on the quantile algorithm and sample handling. Two metric systems may report slightly different p99 values if they use different interpolation algorithms or histogram buckets.

## 2. Calculating Percentiles and Sample Count

For $N$ samples sorted in ascending order, the nearest-rank percentile $p$ can pick the sample at position:

\[
rank = \lceil p \times N \rceil
\]

Where $p$ is expressed from 0 to 1. For example, p99 corresponds to $p = 0.99$.

This is an intuitive explanation. Metric libraries may use different quantile algorithms, interpolate between samples, or estimate from histograms.

### 2.1. p99 Requires Enough Samples

High percentiles require many samples to be meaningful:

| Samples in Window | 1% Tail of p99 | 0.1% Tail of p99.9 |
|---:|---:|---:|
| 100 | 1 sample | 0.1 samples |
| 1,000 | 10 samples | 1 sample |
| 10,000 | 100 samples | 10 samples |
| 100,000 | 1,000 samples | 100 samples |

If a service processes only a few dozen records per minute, a 1-minute-window p99 is unstable. A single slow sample can make the percentile jump sharply. Under low traffic, look at sample count, longer time windows, and controlled raw traces/logs.

### 2.2. Measurement Window

A percentile is always tied to a sample set and a time window. A 30-second p99 can differ from a 15-minute p99 because:

- Traffic varies by time of day.
- Bursts or batch workloads occur.
- A node experiences a GC pause or network spike.
- A deployment introduces a warm-up period.
- A hot partition appears only during part of the window.

Dashboards should allow comparing short windows to spot incidents and long windows to see trends. Do not compare a 1-minute p99 against a 1-hour p99 as if they came from the same sample set.

### 2.3. Do Not Mix Latency Types

Do not combine producer callback latency, fetch latency, and business processing latency into one histogram simply because all use milliseconds. They have different start/end points and diagnose different components.

Name metrics according to measurement boundaries, for example:

- `kafka.producer.send.duration`
- `kafka.consumer.fetch.duration`
- `kafka.consumer.process.duration`
- `kafka.consumer.commit.duration`
- `kafka.event.end.to.end.duration`

Metric names should be consistent, have clear units, and contain no dynamic IDs.

## 3. Why You Cannot Conclude from Averages

Average is total latency divided by sample count. A few very slow samples can raise the average, or they can be drowned out by millions of fast samples. Average does not tell you how long the tail is or how many requests exceeded a threshold.

Example of two services with the same 100 ms average:

| Distribution | p50 | p95 | p99 | Max |
|---|---:|---:|---:|---:|
| Service A, stable latency | 95 ms | 130 ms | 160 ms | 220 ms |
| Service B, many fast requests and a long tail | 20 ms | 150 ms | 1,200 ms | 5,000 ms |

Their averages are identical, yet tail experiences differ dramatically.

### 3.1. Average Still Has a Role

Average is useful when:

- Calculating total processing time or resource utilization.
- Comparing overall trends within the same workload.
- Analyzing throughput and capacity.
- Estimating mean processing time when sample counts are large and distributions are stable.

Read average alongside p50/p95/p99, max, sample count, throughput, and error rate. Do not discard averages; simply avoid using them as the sole figure.

### 3.2. Tail Latency Often Rises Near Saturation

When CPU, disk, network, connection pools, or downstream systems near capacity, queues begin growing. A slow request can delay subsequent requests, causing tail latency to grow faster than the average.

In a Kafka pipeline, the tail can come from:

- Producers waiting for buffer memory or broker acknowledgements.
- Broker request queues, disk flushes, or replica acknowledgements.
- Consumer fetches waiting for enough data or slow broker responses.
- Consumer handlers waiting on database/HTTP dependencies.
- JVM garbage collection, thread scheduling, or lock contention.
- Rebalances, partition movement, or retries.

When p99 rises while p50 stays nearly flat, look for a small group of congested requests/partitions/instances rather than looking only at system-wide totals.

## 4. Defining Latency Measurement Boundaries in Kafka

An event passes through multiple stages:

~~~mermaid
flowchart LR
    A["Event created"] --> B["Producer send()"]
    B --> C["Producer queue / batch"]
    C --> D["Broker receive and append"]
    D --> E["Replication / ACK"]
    E --> F["Consumer fetch"]
    F --> G["Application processing"]
    G --> H["Business side effect committed"]
    H --> I["Offset committed"]
~~~

| Boundary | What Time Is Measured? | Appropriate Metric |
|---|---|---|
| Producer API | `send()` to callback | Producer send/callback duration |
| Producer queue | Record waiting in batch/buffer | `record-queue-time`, buffer wait |
| Broker request | Broker processing produce/fetch request | Request handler/local/queue latency |
| Replication ACK | Producer waiting for acknowledgement per `acks` | Producer callback duration and replica health |
| Consumer fetch | Fetch request to response | `fetch-latency` |
| Business handler | Handler start until side effect finishes | Application Timer |
| Offset commit | Commit request to response | `commit-latency` |
| End-to-end | Event creation/append to business completion | Event timestamp or trace |

Some durations overlap or cannot be added directly. Producer batches can combine multiple records; consumer fetches can return a batch; applications may process in parallel; offset commits can occur after many records have completed.

Do not add the p99 of each individual stage to derive end-to-end p99. The percentile of a sum of random variables does not equal the sum of individual percentiles. Measure end-to-end directly when an end-to-end SLO is needed.

## 5. Producer Latency

Producer send latency is typically observed from when the application calls send until the callback succeeds or fails. This duration may include:

- Waiting for the record to be added to a batch.
- Waiting for buffer memory if the producer experiences backpressure.
- Serialization and compression.
- Network round-trip to the broker.
- Broker processing of the produce request.
- Waiting for replication/acknowledgement per the `acks` config.
- Retries when requests fail or broker leaders change.

### 5.1. Common Producer Metrics

The Kafka Java producer exposes metrics via JMX. Metric names can vary across client versions:

| Metric | Meaning |
|---|---|
| `request-latency-avg`/`max` | Producer-side request latency |
| `record-queue-time-avg`/`max` | Time records spend in producer accumulator/queue |
| `record-send-rate` | Records sent per second |
| `record-send-total` | Total records sent |
| `request-rate` | Requests sent per second |
| `batch-size-avg` | Average batch size |
| `records-per-request-avg` | Average records per request |
| `compression-rate-avg` | Observed compression ratio |
| `bufferpool-wait-time-total` | Total time waiting for buffer pool |
| `bufferpool-wait-ratio` | Fraction of time waiting for buffer |
| `record-retry-rate` | Record retry rate |
| `record-error-rate` | Record error rate |

Kafka client avg/max metrics do not automatically provide p95/p99. If percentiles are needed for producer callbacks, instrument callback duration in the application using a histogram.

### 5.2. Measuring Callback Duration

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class OrderPublisher {

    private final KafkaProducer<String, String> producer;
    private final MeterRegistry registry;

    public OrderPublisher(
            KafkaProducer<String, String> producer,
            MeterRegistry registry) {
        this.producer = producer;
        this.registry = registry;
    }

    public void publish(String key, String payload) {
        Timer.Sample sample = Timer.start(registry);
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", key, payload);

        try {
            producer.send(record, (RecordMetadata metadata, Exception error) -> {
                Timer timer = Timer.builder("kafka.producer.callback.duration")
                    .publishPercentileHistogram()
                    .tag("topic", "orders")
                    .tag("result", error == null ? "success" : "error")
                    .register(registry);

                sample.stop(timer);
            });
        } catch (RuntimeException ex) {
            Timer timer = Timer.builder("kafka.producer.callback.duration")
                .publishPercentileHistogram()
                .tag("topic", "orders")
                .tag("result", "error")
                .register(registry);
            sample.stop(timer);
            throw ex;
        }
    }
}
~~~

This is an illustrative example. Exceptions must be handled appropriately for the application. Callback duration measures from before `send` until the callback is invoked; it includes queue/batch, request, acknowledgement, and retries, without isolating each stage. The catch branch records errors thrown synchronously before callback registration; the callback records outcomes returned asynchronously. Do not label callback duration as broker processing latency.

Because callbacks run on the producer I/O thread, keep callbacks short; do not perform database writes or blocking work inside them.

### 5.3. Configurations Affecting Producer Latency

| Configuration | Typical Impact |
|---|---|
| `linger.ms` | Waits for more records to build larger batches; may raise low-load latency but boosts throughput |
| `batch.size` | Target batch size per partition |
| `compression.type` | Reduces network/disk bytes at the cost of CPU and compress/decompress time |
| `acks` | Acknowledgement level; affects durability and wait time |
| `enable.idempotence` | Protects retries from duplicates within the producer protocol |
| `max.in.flight.requests.per.connection` | Concurrent requests; affects throughput and ordering trade-offs |
| `delivery.timeout.ms` | Upper bound on total time the producer tries sending a record |
| `request.timeout.ms` | Timeout for broker requests |
| `buffer.memory` | Accumulator memory; buffer exhaustion causes waiting/backpressure |

Do not optimize latency by mechanically lowering linger or disabling compression. Measure p50/p95/p99 alongside throughput and bytes before/after changes.

## 6. Broker Latency and Replication

Brokers receive produce/fetch requests, enqueue them, process them on request handlers, interact with logs/disk, and return responses. Broker latency can rise due to:

- Overloaded network processors or request handlers.
- Disk I/O or page cache bottlenecks.
- Slow follower replicas forcing `acks=all` to wait on ISR.
- Imbalanced partition leaders.
- Small request batches causing high overhead.
- Broker CPU consumed by TLS, compression, or garbage collection.

Broker metrics typically expose average/max or percentiles by request queue/handler depending on version and metric reporter. Do not assume every request metric exposes p95/p99.

### 6.1. Distinguishing Queue Time and Processing Time

A request can spend substantial time waiting before the broker starts processing it. Measuring only handler duration misses time spent waiting in the queue.

Observe these groups:

- `RequestQueueTimeMs`: time waiting in the request queue.
- `LocalTimeMs`: time the broker spends processing the request locally on the node.
- `RemoteTimeMs`: time waiting on remote replicas when required by the request.
- `ResponseQueueTimeMs`: time waiting before sending the response.
- `TotalTimeMs`: total time as defined by the broker metric.

Exact names and scopes depend on Kafka version. Use the corresponding JMX MBean/request type and cross-check with broker documentation.

### 6.2. acks and Durability Trade-Offs

Producer `acks=0` does not wait for broker acknowledgement; callback latency may be low, yet the application does not know whether the broker received the record.

`acks=1` waits for the leader to confirm local append per Kafka semantics; if the leader fails before followers catch up, records can be lost.

`acks=all` waits for replicas in ISR per `min.insync.replicas`; this increases fault tolerance, though latency can rise when followers are slow.

When benchmarking, keep durability settings identical to production. Comparing latencies with different `acks` without noting durability differences leads to invalid conclusions.

## 7. Consumer Latency

Consumers have at least three durations that should be measured separately:

1. Fetch latency: duration of fetch requests.
2. Processing latency: time the application takes to process records.
3. Commit latency: time to persist committed offsets.

Kafka consumer metrics provide indicators like `fetch-latency-avg/max`, `records-consumed-rate`, `bytes-consumed-rate`, and `records-lag-max`. These are primarily client metrics; they do not automatically capture business handler duration.

### 7.1. Measuring Processing Duration

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.apache.kafka.clients.consumer.ConsumerRecord;

public class OrderHandler {

    private final MeterRegistry registry;
    private final OrderService orderService;

    public OrderHandler(
            MeterRegistry registry,
            OrderService orderService) {
        this.registry = registry;
        this.orderService = orderService;
    }

    public void handle(ConsumerRecord<String, String> record) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            orderService.process(record.value());
        } catch (RuntimeException ex) {
            result = "error";
            throw ex;
        } finally {
            sample.stop(
                Timer.builder("kafka.consumer.process.duration")
                    .publishPercentileHistogram()
                    .tag("topic", record.topic())
                    .tag("result", result)
                    .register(registry)
            );
        }
    }
}
~~~

The timer measures synchronous handler duration in this example. If the handler merely enqueues the record to an executor and returns, the timer measures enqueue time rather than completion time. With asynchronous processing, wrap the timer around the actual work inside the worker.

### 7.2. Consumer Lag and Latency

Lag is an offset gap, not time latency. Two groups with identical lag can have very different event ages due to differing producer rates.

To estimate record age, use a clearly defined timestamp:

- Event-created timestamp attached by the producer.
- Kafka record timestamp (`CreateTime` or `LogAppendTime`).
- Consumer processing timestamp.

When subtracting event timestamp from consumer wall clock, clocks between producer and consumer must be synchronized. Clock skew can cause negative or artificially inflated latencies.

### 7.3. Consumer Commit Latency

Commit latency measures the time to send and receive the result of an offset commit. It is not processing latency. A record may finish processing quickly while offset commits are slow; or commits may be fast while business processing is still queued.

If an application commits in batches, one commit request can represent multiple records. Do not divide commit latency by record count to invent a "per-record latency"; that metric is meaningless.

## 8. Measuring End-to-End Latency

End-to-end latency should be measured from a clear event milestone to a clear business completion milestone. Example:

~~~text
event_created_at -> order projection committed_at
~~~

Event IDs and timestamps can be propagated in payloads/headers to correlate stages. However:

- Producer and consumer timestamps may come from different clocks.
- Events may be retried or replayed, causing one event ID to be processed multiple times.
- Consumers may process concurrently, making completion order differ from append order.
- An event may traverse multiple services and topics.
- Do not log sensitive payloads into trace attributes.

With distributed tracing, propagate trace context via Kafka headers to link producer spans, consumer spans, and downstream spans. If measuring latency via timestamps, use synchronized clocks and distinguish event age from handler execution time.

### 8.1. Event Age vs. Processing Duration

Event age at consumer:

~~~text
event_age = consumer_start_time - event_created_time
~~~

Processing duration:

~~~text
processing_duration = handler_end_time - handler_start_time
~~~

End-to-end:

~~~text
end_to_end = business_completion_time - event_created_time
~~~

Event age includes queuing time in Kafka and before the handler begins. Processing duration measures only application execution. End-to-end spans both waiting and processing up to the chosen completion milestone.

## 9. Collecting Percentiles with Micrometer and Prometheus

Kafka Java clients expose many avg/max metrics via JMX. To obtain p50/p95/p99 for business processing or producer callbacks, applications must emit histograms/timers.

### 9.1. Micrometer Timer

A `Timer` records count, total time, and duration distribution. With Prometheus, enable percentile histograms to export buckets that can be aggregated across multiple instances.

~~~java
import java.time.Duration;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

Timer timer = Timer.builder("kafka.consumer.process.duration")
    .description("Kafka record processing duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(10),
        Duration.ofMillis(25),
        Duration.ofMillis(50),
        Duration.ofMillis(100),
        Duration.ofMillis(250),
        Duration.ofMillis(500),
        Duration.ofSeconds(1),
        Duration.ofSeconds(2)
    )
    .tag("topic", "orders")
    .register(meterRegistry);
~~~

SLO buckets help measure the proportion of records below business thresholds. Place buckets tightly around latency targets; sparse buckets reduce quantile estimation accuracy in critical regions. Prometheus histograms compute quantiles by interpolating within the bucket containing the quantile. If p99 falls in a wide bucket from 100 ms to 1 s, the dashboard cannot tell whether the tail is 110 ms or 900 ms. Add buckets around the SLO/tail region being monitored while considering time-series cardinality costs.

Histograms can also be configured in application properties:

~~~properties
management.metrics.distribution.percentiles-histogram.kafka.consumer.process.duration=true
management.metrics.distribution.slo.kafka.consumer.process.duration=10ms,25ms,50ms,100ms,250ms,500ms,1s,2s
~~~

Verify property binding and metric names against your Spring Boot/Micrometer version. If configuring via `Timer.builder`, ensure meters are not created with inconsistent tag sets.

### 9.2. Prometheus Histograms

Prometheus histograms export cumulative buckets, usually suffixed with `_bucket` and an `le` (less than or equal) label, along with `_count` and `_sum`.

Example querying p99 by topic:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, topic) (
    rate(kafka_consumer_process_duration_seconds_bucket[5m])
  )
)
~~~

p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, topic) (
    rate(kafka_consumer_process_duration_seconds_bucket[5m])
  )
)
~~~

p50:

~~~promql
histogram_quantile(
  0.50,
  sum by (le, topic) (
    rate(kafka_consumer_process_duration_seconds_bucket[5m])
  )
)
~~~

These example metric names assume the Micrometer Prometheus registry converts the metric name to `kafka_consumer_process_duration_seconds`. Check `/actuator/prometheus` to verify the exact name.

### 9.3. Do Not Average p99 Across Instances

Suppose instance A has 10,000 samples with p99 = 100 ms, and instance B has 100 samples with p99 = 2,000 ms. The arithmetic mean of the two p99 values is 1,050 ms, which is not the fleet-wide p99.

Percentiles cannot be aggregated by adding or averaging percentiles. With Prometheus histograms, aggregate buckets first and then calculate the quantile:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(kafka_consumer_process_duration_seconds_bucket[5m])
  )
)
~~~

If grouping by topic, keep the `topic` label in the `sum`. Keep only necessary labels; avoid grouping by `instance` when calculating a fleet-wide percentile.

### 9.4. Histograms vs. Summaries

| Type | Characteristics | Aggregatable Across Instances? |
|---|---|---|
| Histogram | Records sample counts in buckets; quantiles are computed from buckets | Yes, if bucket boundaries match |
| Summary | Can compute client-side quantiles over a window | Cannot add quantiles to obtain accurate fleet quantiles |
| Average/count/sum | Totals and sample count | Weighted average can be aggregated from sum/count, but percentiles cannot be recovered |

For cluster-wide dashboards, histograms are usually preferred. Bucket boundaries must remain consistent across instances and deployment versions.

## 10. Prometheus SLOs: Percentiles and Threshold Compliance Rate

Percentiles are useful for reading the tail, though SLOs can also be defined directly as the fraction of events completing under a threshold.

Example: 99% of record processing must complete within 100 ms. With a 100 ms bucket:

~~~promql
sum(
  rate(kafka_consumer_process_duration_seconds_bucket{le="0.1"}[5m])
)
/
sum(
  rate(kafka_consumer_process_duration_seconds_count[5m])
)
~~~

The result is the proportion of samples with duration $\leq$ 100 ms in the window. Verify actual bucket names and units; Prometheus histogram buckets are cumulative.

A p99 of 100 ms corresponds closely to 99% of samples falling below 100 ms in the same distribution/window, but good-event-ratio SLOs express thresholds and error budgets more clearly.

Do not base an SLO on a percentile over a very short window when sample counts are low. Define:

- Which events belong in the denominator.
- Start/end points of latency measurement.
- How retries, duplicates, and replays are handled.
- Measurement window and minimum traffic volume.
- Alert thresholds and error budgets.

## 11. Benchmarking Latency Properly

A benchmark is meaningful only when load, data, configuration, and environment are controlled. Changing multiple parameters simultaneously makes it impossible to pinpoint what caused an improvement or regression.

### 11.1. Preparing a Baseline

Record:

- Kafka broker/client versions.
- Broker count and replication factor.
- Topic partition count and replication settings.
- Producer `acks`, idempotence, batch size, linger, and compression.
- Consumer group size, fetch settings, `max.poll.records`, and commit strategy.
- Message size distribution and key distribution.
- Producer rate, consumer rate, and concurrency.
- CPU, heap/GC, disk I/O, and network.
- Security/TLS/SASL and quotas if production uses them.

A benchmark with `acks=0` or replication factor 1 cannot be compared directly to production using `acks=all` and replication factor 3.

### 11.2. Warm-Up and Steady State

A basic workflow:

1. Start brokers, producers, and consumers.
2. Send warm-up load so JVM JIT, connections, and caches stabilize.
3. Wait for the consumer group to complete assignment and initial lag to drop.
4. Generate steady load over a sufficiently long window.
5. Record histograms, throughput, error rate, lag, and resource utilization.
6. Repeat at least several times under identical conditions.
7. Compare the median across runs and each run's distribution, not just one number.

Do not treat the first few startup seconds as steady-state results. At the same time, do not ignore startup latency if actual SLAs require the service to be ready immediately after deploy.

### 11.3. Open-Loop vs. Closed-Loop Load

A closed-loop load generator sends the next request only after the previous request finishes. When the system slows down, the generator automatically lowers its send rate; it can hide tail latency by pausing generation while the system is congested.

An open-loop load generator emits requests on a schedule or predefined arrival rate, independent of previous request completion time. This reveals how the system behaves under steady arrival load and reduces coordinated omission.

Coordinated omission occurs when a benchmark fails to record requests that should have been sent while the system paused or slowed down. Latency results can look artificially good because the load generator itself waited for the system.

### 11.4. Collecting Enough Samples for p99

For a stable p99, collect enough samples in each window. With 1,000 samples, the 1% tail contains only about 10 samples. With 100,000 samples, the tail contains about 1,000 samples.

Do not extend the window so long that it mixes different load regimes. Pick a window with enough samples while keeping workload steady throughout that window.

### 11.5. Benchmark Report

A report should include:

| Group | Metrics |
|---|---|
| Load | Arrival rate, payload size, key distribution |
| Throughput | Records/s, MB/s, processed records/s |
| Latency | p50, p95, p99, p99.9, max |
| Errors | Produce failures, processing errors, retries |
| Backlog | Lag max, lag sum, oldest event age |
| Commit | Commit rate, latency, failures |
| Rebalance | Count, rate, total time |
| Resources | CPU, heap, GC pauses, disk, network |
| Durability | `acks`, min ISR, replication factor, idempotence |

Always state explicitly where latency is measured from and to, and which histogram produced the percentiles.

## 12. Coordinated Omission and Measurement Biases

Beyond coordinated omission, Kafka benchmarks can be skewed by:

- Producer sends in batches, yet the benchmark only timestamps the `send` call instead of the callback.
- Consumer fetches a batch and processes sequentially, yet only measures `poll` duration.
- Clocks between producer and consumer are unsynchronized.
- Measuring only successful requests while ignoring timeouts/errors.
- Histogram resets upon process restart while dashboards stitch time series together.
- Computing percentiles from too few samples.
- Averaging p99 across multiple instances.
- Merging latencies of topics with different payloads and SLAs.
- Benchmarking a single partition and extrapolating to cluster-wide throughput.
- Warm-up, GC, or disk cache differing from production workloads.

### 12.1. Measuring Both Successes and Errors

Latency of failed requests matters too. A request that times out after 30 seconds must not be omitted from reports simply because no success callback occurred. Track:

- Success latency.
- Failure/timeout count.
- Retry count.
- Time to failure where measurable.

Do not record duration as 0 for errors, as that makes percentiles look artificially good. Separate histograms by `result=success/error` and report error rate separately.

### 12.2. Monotonic Clock vs. Wall Clock

Measuring duration within a single process should use a monotonic clock such as `System.nanoTime()` or a Micrometer `Timer`, not a wall clock subject to NTP adjustments.

Measuring event age across two hosts requires synchronized wall clocks and accounting for clock skew. Distributed tracing helps link spans, though it does not completely eliminate clock synchronization concerns.

## 13. Interpreting Latency Patterns

| Observation | Possibility | What to Check |
|---|---|---|
| p50, p95, p99 all rise together | Entire system slowed or load increased | CPU, disk, network, queues, throughput |
| p50 stable, p99 rises | Tail caused by specific partitions, nodes, or dependencies | Per-partition/instance histograms, GC, retries |
| Producer callback p99 rises, broker request latency stable | Waiting on batch, buffer, or client queue | `record-queue-time`, bufferpool wait, linger |
| Producer and broker latencies rise together | Broker/network/replication | Request queues, disk, ISR, network |
| Fetch latency low, processing p99 high | Business handler/downstream | DB, HTTP, thread pools, locks |
| Processing p50 low, p99 high | A specific subset of slow records | Payload size, key skew, retries, downstream |
| Commit p99 high while processing is stable | Coordinator/commit path | Commit rate, coordinator queue, rebalances |
| p99 rises alongside rebalance rate | Unstable group | Poll interval, heartbeat, deployments |
| Lag grows yet processing p99 is low | Producer ingress exceeds capacity or partition skew | Producer rate, consumer count, partition assignment |
| p99 low yet error rate high | Measuring only successes or dropping errors from histograms | Failure count, timeouts, callback errors |

These are diagnostic hypotheses, not automatic conclusions. Verify using metrics at the right boundaries and correlated logs/traces.

## 14. Percentile-Driven Optimization

### 14.1. If Producer Tail Latency Is High

- Check `record-queue-time` and bufferpool wait.
- Check `batch.size` and `linger.ms`.
- Measure compression CPU and network bytes.
- Check broker request latency and ISR.
- Inspect retry/error rates and leader changes.
- Choose `acks` based on durability requirements, not latency alone.

### 14.2. If Broker Tail Latency Is High

- Check `RequestQueueTimeMs`, `LocalTimeMs`, and `ResponseQueueTimeMs`.
- Check disk I/O, page cache, and filesystem.
- Check network processor/request handler idle ratios.
- Check partition leader distribution.
- Check replica lag, ISR shrink/expand, and min ISR.
- Evaluate compression/TLS CPU cost.

### 14.3. If Consumer Processing Tail Latency Is High

- Measure handler duration separately from fetch and commit.
- Analyze payload size and key/partition skew.
- Check downstream p95/p99.
- Bound queues and concurrency to prevent in-memory backlogs.
- Avoid unnecessary blocking calls on the consumer thread.
- Ensure retries do not repeatedly reprocess certain records endlessly.

### 14.4. Change One Variable at a Time

When tuning:

1. Capture a baseline.
2. Pick one hypothesis and one config to change.
3. Keep the workload and remaining conditions constant.
4. Re-run warm-up and steady-state.
5. Compare p50/p95/p99, throughput, error rate, lag, and resources.
6. Keep the change only if it improves the goal without violating durability/other SLOs.

Do not optimize p99 by severely hurting throughput if the workload requires throughput. Performance is always a balance among latency, throughput, durability, cost, and fairness.

## 15. Dashboards and Alerts for Percentiles

An effective dashboard should separate by boundary:

| Dashboard | Panels |
|---|---|
| Producer | Callback p50/p95/p99, record queue time, buffer wait, send rate, retries |
| Broker | Produce/fetch request queue/local/response time, disk/network, ISR |
| Consumer | Processing p50/p95/p99, fetch latency, lag, commit latency, rebalances |
| End-to-end | Event age p50/p95/p99, good-event ratio, error rate |
| Benchmark | Arrival rate, throughput, percentiles, resource utilization, test run ID |

Alerts should tie to SLOs or baselines:

- Business processing p99 breaches threshold across multiple windows.
- Ratio of events completing below SLA drops under target.
- p99 jumps sharply compared to the baseline for the same time of day.
- Error/timeout rate increases even when success latency stays flat.
- Lag and event age rise together.
- Producer buffer wait or retries increase.
- Consumer processing p99 rises alongside queue depth.

Do not alert on a single p99 sample when traffic is low. Use sample count or request rate as a minimum condition to avoid noisy alerts.

## 16. Practice Exercises

### Exercise 1: Prove Average Hides the Tail

1. Generate 1,000 duration samples with distribution: 500 samples at 10 ms, 450 samples at 100 ms, 40 samples at 500 ms, and 10 samples at 2,000 ms.
2. Compute average, p50, p95, p99, and max.
3. Change the 10 slowest samples to 5,000 ms.
4. Compare how much average vs. p99 changes.
5. Explain why average is insufficient as an SLA.

### Exercise 2: Instrument Consumer Handler

1. Create a `Timer` for `kafka.consumer.process.duration`.
2. Enable `publishPercentileHistogram`.
3. Add low-cardinality `topic` and `result` tags.
4. Send records with small and large payloads.
5. Observe p50/p95/p99 in Prometheus/Grafana.

### Exercise 3: Compare Fetch and Processing Latency

1. Collect Kafka client `fetch-latency-avg/max`.
2. Collect handler processing `Timer`.
3. Introduce a controlled downstream delay.
4. Observe processing p99 changing while fetch latency stays stable.
5. Restore downstream and verify percentiles return to baseline.

### Exercise 4: Compare Producer Batching

1. Run baseline with low `linger.ms`.
2. Re-run with higher `linger.ms`.
3. Keep arrival rate, payload, and durability constant.
4. Compare callback p50/p95/p99, batch-size, throughput, and bytes/s.
5. Pick the configuration matching the SLA.

### Exercise 5: Histogram Aggregation

1. Run at least two consumer instances.
2. Collect histograms on each instance.
3. Query per-instance p99.
4. Query fleet-wide p99 by summing buckets by `le`.
5. Compare with the average of the two p99 values and explain why that calculation is wrong.

### Exercise 6: Open-Loop Benchmark

1. Pick a fixed arrival rate.
2. Warm-up before measuring.
3. Run steady-state long enough for a large sample count.
4. Record p50/p95/p99, throughput, errors, lag, and resources.
5. Repeat multiple times and compare results.
6. Try closed-loop to observe the risk of coordinated omission.

## 17. Self-Check Questions

1. What do p50, p95, and p99 represent?
2. Why can two systems have the same average yet different tail latencies?
3. How many samples are needed for p99 to be meaningful?
4. Why do you not add producer, broker, and consumer p99s to get end-to-end p99?
5. Which stages are included in producer callback latency?
6. Do Kafka native `request-latency-avg/max` metrics provide p95/p99?
7. Why is consumer fetch latency different from business processing latency?
8. How does event age differ from processing duration?
9. Why should you not average p99 across multiple instances?
10. How do histograms differ from summaries in aggregation capability?
11. How does Prometheus `histogram_quantile` use buckets?
12. How does coordinated omission skew benchmarks?
13. Why is warm-up required before measuring steady state?
14. When does p99 rise while p50 stays unchanged?
15. Why must benchmarks keep production durability settings?
16. When should an open-loop load generator be used?
17. Why monitor latency, throughput, lag, and error rate together?

## References

- [Apache Kafka 4.4 – Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – Producer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/producer/KafkaProducer.html)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Querying histograms](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile)

Percentiles are only meaningful when you know which samples are measured, from where to where, and over which window. p50 describes the middle, p95/p99 expose the tail; histograms enable aggregating distributions across multiple instances. Combining percentiles with throughput, error rate, lag, and system resources lets you optimize Kafka based on evidence rather than concluding from a single average value.
