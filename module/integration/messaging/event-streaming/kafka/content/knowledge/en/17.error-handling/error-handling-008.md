# Throttling When Downstream Systems Are Slow or Unavailable

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson explains how to throttle consumers when target systems such as databases, REST APIs, or downstream services process slowly, rate-limit traffic, or become temporarily unavailable.

When a consumer reads faster than the target system can absorb, internal queues grow, requests time out, connection pools exhaust, and cascading failures emerge. Retrying aggressively can trigger Kafka consumer rebalances or overload the target system even further. You need to control record intake and processing rates, cap concurrency, budget retries, pause/resume partitions, and commit offsets only after outcomes are safely handled.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize signs of slow, overloaded, or disconnected downstreams.
- Explain the relationship between consumer throughput, downstream capacity, and consumer lag.
- Design backpressure using `pause`/`resume` while keeping the poll loop active.
- Cap concurrent requests and queue depth.
- Apply rate limiting to respect target system quotas.
- Use circuit breakers to stop sending requests when downstreams are failing.
- Choose short retries, retry topics, or dead-letter topics by error type.
- Avoid holding the consumer thread during overly long backoffs.
- Commit offsets at the right point and handle duplicates when side effects succeed yet commits fail.
- Configure Java Kafka Consumers and Spring Kafka for capacity-constrained downstreams.
- Monitor consumer lag, request latency, queue depth, retries, and pause durations to tune the system.

## 2. The Problem When Downstream Cannot Keep Up with Kafka

Kafka can deliver records at very high rates, whereas receiving services have bounded capacity. For example:

- Consumer reads 8,000 records/second.
- Database sustains only 3,000 transactions/second stably.
- REST API enforces 500 requests/second.
- An external service's latency jumps from 40 ms to 2 seconds.
- Connection pool holds only 30 connections while concurrent workers issue 100 requests.

If the consumer keeps polling and dispatching at the old pace, unfinished work accumulates.

~~~text
Kafka topic
    |
    v
Consumer poll: 8,000 records/s
    |
    v
Worker queue grows continuously
    |
    v
Downstream handles only 3,000 records/s
    |
    +--> Request timeouts
    +--> Connection pool exhausted
    +--> Retries climb
    +--> Consumer lag rises
    +--> Downstream grows even more overloaded
~~~

This is a processing capacity mismatch. Immediately adding more consumers or workers can push heavier load onto the downstream. The first priority is bounding the work sent to the target system and letting backlogs remain safely in Kafka while the downstream recovers.

## 3. What Is Backpressure?

**Backpressure** is a mechanism that throttles incoming or dispatched work to match the actual processing capacity of downstream components.

For a Kafka consumer, backpressure can operate across several layers:

1. Reduce the number of records fetched per poll.
2. Temporarily pause fetching from specific partitions via `pause()`.
3. Cap worker counts and concurrent requests.
4. Use bounded queues to limit pending records.
5. Use rate limiters to cap requests per second.
6. Use circuit breakers to pause downstream calls when error rates spike.
7. Resume partitions once queues drain and the downstream recovers.

The goal is keeping in-flight work within bounds the system can reliably sustain.

### 3.1. Backpressure Does Not Erase Backlog

When a consumer pauses partitions, records remain stored in Kafka per retention policies. Since the consumer stops processing new records, consumer lag can increase.

This is intentional: accepting temporary backlog growth protects the target system from collapse. Once the downstream recovers, the consumer resumes and drains the backlog as long as processing throughput exceeds the incoming ingestion rate.

### 3.2. Distinguishing Three Rates

| Rate | Meaning |
|---|---|
| Ingestion rate | Rate at which producers append records to Kafka. |
| Consumption rate | Rate at which consumers poll and receive records. |
| Processing rate | Rate at which the application completes business logic and downstream side effects. |

A high consumption rate does not mean a high processing rate. If the consumer polls rapidly while the worker queue keeps expanding, the system is merely moving backlog from Kafka into application memory.

Measure processing completion rate and queue depth, not just polled record counts.

## 4. Determining Safe Load Thresholds

Before configuring backpressure, measure downstream capacity through load testing and production observation.

Suppose a target system stably handles about 2,000 requests/second. Do not set the limit right at 2,000 if latency and throughput fluctuate. Start lower—for example, 1,500 requests/second—then tune based on p95/p99 latency, error rates, and quotas.

Bounds to establish:

- Requests per second.
- Concurrent request count.
- Connection pool size.
- Concurrent database transactions.
- Batch size.
- Connect, read, and overall request timeouts.
- Maximum retry attempts.
- Pending queue capacity.
- Acceptable consumer lag threshold.
- How long the downstream can be unavailable before breaching SLAs.

Never rely on consumer CPU alone as a health signal. A consumer can sit at low CPU while blocked waiting on databases or HTTP APIs.

## 5. Reducing Records Returned per Poll

The **`max.poll.records`** setting caps the maximum number of records returned by a single `poll()` call.

Example:

~~~properties
max.poll.records=50
~~~

If each record calls a slow API, a 50-record batch triggers 50 sequential requests or a burst of concurrent requests depending on implementation. Lowering `max.poll.records` limits how much work enters the application at once.

In Java:

~~~java
Properties properties = new Properties();

properties.put(
    ConsumerConfig.MAX_POLL_RECORDS_CONFIG,
    50
);
properties.put(
    ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
    false
);
properties.put(
    ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG,
    300000
);
~~~

`max.poll.records` is not a rate limiter. A consumer can poll back-to-back in a tight loop and still outrun downstream capacity. Pair it with `pause`/`resume`, bounded queues, or rate limiting.

### 5.1. Choosing Batch Size Based on Processing Time

Suppose:

- `max.poll.records` = 50.
- Sequential processing takes 100 ms per record.
- A batch takes around 5 seconds, excluding commits and network overhead.

If downstream latency climbs to 1 second per record, the same batch takes roughly 50 seconds. The elapsed time between polls must stay inside `max.poll.interval.ms`.

Measure batch duration under heavy load and degraded downstream latency. Do not rely solely on average timings from quiet test runs.

### 5.2. Smaller Batches for Slow Downstreams

You can use smaller batches for consumers calling high-latency targets. However, overly tiny batches raise poll, network, and commit overhead.

Balance among:

- Throughput.
- Latency.
- Request overhead.
- Responsiveness when downstream slows.
- Processing time before the next poll.

## 6. Pausing and Resuming Partitions

The Java Kafka Consumer provides **`pause()`** and **`resume()`** to temporarily suspend or resume fetching records from assigned partitions.

- `pause(partitions)`: instructs the consumer to stop fetching records from the specified partitions.
- `resume(partitions)`: resumes fetching from those partitions.
- Partition assignments are not revoked when paused.
- `pause` neither commits offsets nor deletes records in Kafka.
- The consumer must still call `poll()` to remain active in the consumer group.

This is a primary throttling lever when a downstream temporarily cannot accept more work.

### 6.1. `pause`/`resume` Flow

~~~mermaid
flowchart TD
    A[Consumer poll] --> B[Check downstream and queue]
    B --> C{Downstream has capacity?}
    C -->|Yes| D[Resume partitions to process]
    C -->|No| E[Pause partitions]
    D --> F[Poll and process within limits]
    E --> G[Continue polling periodically]
    F --> H[Monitor latency and queue]
    G --> I[Check health signal]
    H --> B
    I -->|Recovered| D
    I -->|Still failing| E
~~~

While partitions are paused, `poll()` must still be invoked. Paused partitions yield no new records, while the consumer maintains group coordination and internal client housekeeping.

Never replace `pause` with a long `Thread.sleep()` on the consumer thread. Pausing polling too long risks exceeding `max.poll.interval.ms` and losing group membership.

### 6.2. Java Example: `pause`/`resume` Driven by a Health Signal

This example assumes an independent monitor updates downstream status in an `AtomicBoolean`. The health probe does not run on the consumer thread and does not touch `KafkaConsumer`.

~~~java
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

public class BackpressureConsumer {

    private final AtomicBoolean running = new AtomicBoolean(true);
    private final AtomicBoolean downstreamHealthy =
        new AtomicBoolean(true);
    private final AtomicReference<KafkaConsumer<String, String>> consumerRef =
        new AtomicReference<>();

    public void stop() {
        running.set(false);
        KafkaConsumer<String, String> consumer = consumerRef.get();
        if (consumer != null) {
            consumer.wakeup();
        }
    }

    // A health monitor may call this method from another thread.
    public void updateDownstreamHealth(boolean healthy) {
        downstreamHealthy.set(healthy);
    }

    public void run() {
        Properties properties = new Properties();

        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-backpressure"
        );
        properties.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        properties.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        properties.put(
            ConsumerConfig.MAX_POLL_RECORDS_CONFIG,
            50
        );

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(properties)) {

            consumerRef.set(consumer);
            consumer.subscribe(List.of("orders"));

            try {
                while (running.get()) {
                    boolean healthyForThisPoll = downstreamHealthy.get();
                    Set<TopicPartition> assigned =
                        consumer.assignment();

                    if (!assigned.isEmpty()) {
                        if (healthyForThisPoll) {
                            consumer.resume(assigned);
                        } else {
                            consumer.pause(assigned);
                        }
                    }

                    ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(500));

                    if (!healthyForThisPoll) {
                        // First poll after subscribe may assign partitions
                        // and return records. Rewind this batch before staying paused.
                        for (TopicPartition partition : records.partitions()) {
                            var partitionRecords = records.records(partition);
                            if (!partitionRecords.isEmpty()) {
                                consumer.seek(
                                    partition,
                                    partitionRecords.get(0).offset()
                                );
                            }
                        }
                        continue;
                    }

                    for (var record : records) {
                        processWithBoundedTimeout(record);
                    }

                    if (!records.isEmpty()) {
                        consumer.commitSync();
                    }
                }
            } catch (WakeupException exception) {
                if (running.get()) {
                    throw exception;
                }
            } finally {
                consumerRef.set(null);
            }
        }
    }

    private void processWithBoundedTimeout(
        org.apache.kafka.clients.consumer.ConsumerRecord<String, String> record
    ) {
        // Call downstream with bounded connect/read/request timeouts.
    }
}
~~~

This example illustrates sequential processing and manual commits. Production applications should wire `stop()` into a shutdown hook, handle errors properly, and use hysteresis in health monitors to avoid flapping between pause and resume when downstream stability flickers.

Key points:

- Only the consumer owner thread calls `assignment()`, `pause()`, `resume()`, `poll()`, and commits.
- Monitoring threads only update the health flag.
- When downstream is unhealthy, the consumer keeps polling without dispatching new records.
- When downstream recovers stably, the consumer resumes partitions.
- Commit only after every record in the batch succeeds.

If downstream fails mid-batch, never commit the whole batch while records remain unprocessed. Records processed prior to the failure may be re-read when the batch is uncommitted; side effects must be idempotent.

## 7. Per-Partition Backpressure

Not every partition must pause simultaneously. If downstream can serve some workloads while one partition carries a throttled tenant or key, pause only the affected partition.

For example:

- `orders-0` calls a payment API currently being rate-limited.
- `orders-1` and `orders-2` call healthy target systems.
- The consumer pauses only `orders-0` while continuing to poll and process the other two partitions.

Advantages:

- Limits blast radius.
- Independent partitions keep progressing.
- Easy to isolate problematic tenants or data groups.

Risks:

- The paused partition accumulates lag.
- If multiple keys share that partition, all of them are delayed.
- Pausing a partition cannot isolate a single key inside it.
- Upon resuming, throttle catch-up speed so downstream is not re-overloaded.

When isolation per tenant or workload type is needed, route them to separate topics/partitions or dedicated downstream queues rather than expecting partition assignors to understand business load.

## 8. Bounded Queues and Worker Limits

A common mistake is polling records and pushing them all into an executor backed by an unbounded queue.

When intake exceeds processing speed, the queue expands until the JVM exhausts heap or queuing latency blows past limits.

Use a **bounded queue** to cap pending records. Example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor workers = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

In this example:

- At most 8 workers run concurrently.
- The queue holds at most 200 pending tasks.
- Once full, the executor rejects new tasks.

Applications must handle `RejectedExecutionException` or use a controlled rejection policy. Never blindly use `CallerRunsPolicy` on a consumer thread because the consumer thread can be forced to run tasks synchronously and stop polling for extended periods.

### 8.1. Combining Queues with `pause`/`resume`

A throttling loop:

1. Consumer owner thread polls a batch.
2. Enqueues records into the bounded queue if capacity permits.
3. Once queue depth crosses the high watermark, pause affected partitions.
4. Keep calling `poll()` periodically while paused.
5. Workers complete tasks and drain queue depth.
6. Once depth drops below the low watermark, the owner thread resumes partitions.
7. Commit offsets only along each partition's contiguous completion boundary.

Use two distinct thresholds:

- **High watermark:** e.g., pause at 80% queue utilization.
- **Low watermark:** e.g., resume below 40% utilization.

Separation between thresholds prevents constant pause/resume flapping when queue depth hovers around a single boundary.

A polled batch can exceed remaining queue capacity. Never drop records or commit batch offsets simply because an executor rejected tasks. Size queue capacity at least equal to `max.poll.records`, hold un-dispatched records in a bounded pending buffer, or seek partitions back to the first un-dispatched offset and pause them. Commit only once all preceding records finish.

### 8.2. Never Commit Based on Task Submission

With parallel worker pools, submitting a task does not mean business work finished.

For example:

~~~text
orders-0:
  offset 100 -> Worker A processing
  offset 101 -> Worker B completed
  offset 102 -> Worker C completed
~~~

Do not commit offset 103 merely because the two later workers finished. Offset 100 is still running, so the safe commit cursor cannot pass it.

Per partition, commit only the next offset after the contiguous completed prefix. Concurrent processing requires a completion tracker to handle offset gaps.

## 9. Rate Limiting for Downstreams

Some target systems enforce strict quotas such as 500 requests/second or 20 concurrent requests. A **rate limiter** caps how fast the service is invoked.

Common algorithms:

- Token bucket: tokens replenish at a fixed rate; requests consume tokens.
- Leaky bucket: requests drain at a steady rate.
- Fixed window: limits requests per fixed time interval.
- Sliding window: computes quotas over a rolling window to prevent boundary bursts.

Token bucket example:

~~~text
Quota: 500 requests/second
Bucket capacity: 100 tokens

Per request:
  - Acquire 1 token.
  - If token available: call downstream.
  - If empty: hold record or pause partition.
Tokens replenish at the configured rate.
~~~

Rate limiters must match quota scope. If a quota applies cluster-wide yet each consumer enforces 500 requests/second locally, 10 consumers can send 5,000 requests/second. Global quotas require shared token coordination or dividing quota shares per instance.

### 9.1. Handling HTTP 429 and `Retry-After`

When an API returns HTTP 429 Too Many Requests:

- Read `Retry-After` if provided by the server.
- Do not retry immediately in a tight loop.
- Lower request rate or lengthen wait intervals.
- Apply exponential backoff and jitter.
- Monitor quotas and 429 rates to tune the rate limiter.

Never treat 429 as a permanent business error. It signals the client to slow down.

## 10. Circuit Breakers When Downstreams Are Unavailable

A **circuit breaker** prevents the application from repeatedly calling a consistently failing target system.

Three common states:

| State | Behavior |
|---|---|
| Closed | Permits requests and monitors error/latency rates. |
| Open | Blocks new requests for a configured period. |
| Half-open | Allows a limited number of probe requests to check recovery. |

State transitions:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error rate or slow-call rate exceeds threshold
    Open --> HalfOpen: Wait duration expires
    HalfOpen --> Closed: Probes succeed
    HalfOpen --> Open: Probe fails
~~~

When the circuit breaker opens:

1. Stop issuing new requests to the downstream.
2. Pause relevant partitions or stop dispatching new tasks.
3. Keep polling to maintain consumer group membership.
4. Monitor open duration and consumer lag.
5. In half-open state, send only a bounded set of probes.
6. Fully resume only after stable downstream recovery.

A circuit breaker does not replace retries. Retries handle transient single-request failures; circuit breakers stop hammering a persistently failing dependency.

### 10.1. Example Circuit Breaker Policy

Illustrative policy:

~~~text
Observation window: 20 seconds
Minimum calls: 20
Trip circuit if:
  - Error rate > 50%, or
  - Slow call rate > 70%

Open duration: 15 seconds
Half-open: permit 3 probes
If 3 probes succeed: Closed
If a probe fails: return to Open
~~~

These numbers are examples only. Tune to baseline latencies, SLAs, natural error rates, and downstream recovery traits.

### 10.2. Hysteresis to Prevent Oscillation

Do not resume immediately after a single healthy probe. A downstream might recover briefly for a few seconds and immediately re-saturate.

Require stable recovery criteria:

- Multiple consecutive successful probes.
- p95 latency back under threshold.
- Error rate sustained low long enough.
- Connection pool capacity available.
- Downstream queues no longer rising.

Pair circuit breakers with `pause`/`resume` and rate limiters to ramp traffic gradually upon recovery.

## 11. Bounded Retries and Exponential Backoff

Retries suit transient errors, such as:

- Brief network timeouts.
- HTTP 503 Service Unavailable.
- Database connection resets.
- Broker or target service failover.
- HTTP 429 with `Retry-After`.

Never retry infinitely, and never retry all errors identically.

### 11.1. Exponential Backoff

Wait times grow across retry attempts:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n)
\]

Example:

| Retry Attempt | Wait Before Jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |

### 11.2. Jitter

If thousands of consumers retry simultaneously, they can hit a newly recovered downstream with a traffic spike. Jitter injects randomness to spread retries out:

\[
actualDelay = random(0,\ delay_n)
\]

Use full jitter or equal jitter depending on your retry library. Bound `maxDelay` and total retry budget so retries do not extend endlessly.

### 11.3. Classify Errors Before Retrying

| Error Type | Suggested Action |
|---|---|
| Timeout or connection reset | Bounded retry with backoff. |
| HTTP 429 | Honor `Retry-After`, reduce rate. |
| HTTP 503 | Bounded retry paired with circuit breaker. |
| HTTP 400 due to invalid data | Do not retry indefinitely; route to DLT or business handling. |
| HTTP 401/403 | Stop or alert on auth config; retries cannot fix bad tokens/permissions. |
| Transient database deadlock | Bounded transaction retry if operation is safe. |
| Invalid schema or payload | DLT or quarantine for investigation. |

### 11.4. Avoid Long Sleeps on the Consumer Thread

If a consumer thread catches an error and sleeps 60 seconds to retry, the poll loop stalls during that time. Exceeding `max.poll.interval.ms` ejects the consumer from the group and reassigns partitions.

For brief retries, total processing must remain within poll intervals and timeout budgets. For longer retries, use retry topics, delayed retries, or pause-aware containers that keep polling instead of sleeping on the consumer thread.

## 12. Retry Topics and Dead-Letter Topics

When downstreams stay down for long durations or records need long waits before retrying, offload records to a retry topic.

Example:

~~~text
orders
   |
   v
Consumer
   |
   +--> Succeeded --> commit input offset
   |
   +--> Transient error
            |
            v
       orders.retry.1m
            |
            v
       Retry consumer
            |
            +--> Succeeded
            |
            +--> Exceeded retry budget
                       |
                       v
                 orders.DLT
~~~

Retry topics let the main consumer continue processing healthy records rather than stalling behind one long-failing record.

Metadata to include on retry records:

- Original topic.
- Original partition.
- Original offset.
- Original timestamp.
- Retry count.
- First failure timestamp.
- Last failure type/message.
- Next eligible retry timestamp if managed explicitly.
- Event ID and correlation ID.

### 12.1. Do Not Lose Records When Offloading to Retry Topics

If an application publishes to a retry topic and then commits the original offset, ensure the retry publish is confirmed and durable first.

Two options:

1. Use Kafka transactions to write the retry record and commit input offsets atomically.
2. Without transactions, commit input only after broker acknowledgment of the retry record; accept potential duplicates if publishing succeeds yet commit fails, and make retry consumers idempotent.

Never commit input before the retry record is durably persisted. Otherwise, crashing between the two loses the record.

### 12.2. Retry Topics Can Break Ordering

Suppose a single order key has:

~~~text
Offset 100: OrderCreated
Offset 101: OrderPaid
Offset 102: OrderShipped
~~~

If `OrderCreated` moves to a retry topic while the consumer processes `OrderPaid` and `OrderShipped`, later events complete ahead of the initial event.

When strict per-key ordering is required:

- Pause the partition or key lane until the head record succeeds.
- Use per-partition/key retry flows with ordering guarantees.
- Attach business sequence numbers and validate them during processing.
- Prevent later events from overtaking earlier ones if business state is not ready.

Retry topics fit when out-of-order reprocessing is acceptable or the application enforces order restoration.

### 12.3. Dead-Letter Topic (DLT/DLQ)

Once retry budgets exhaust or unrecoverable errors occur, records can move to a dead-letter topic for investigation.

A DLT is not a way to delete errors from the system. Ensure you:

- Capture exception class and error context.
- Preserve event IDs and source coordinates.
- Restrict access when payloads are sensitive.
- Maintain data repair and replay workflows.
- Monitor DLT rates and record ages.
- Avoid auto-replaying the exact same failing record forever.

## 13. End-to-End Timeout Budgets

Timeouts across layers must align. If every layer uses long timeouts and high retry counts, total handling time can breach SLAs and `max.poll.interval.ms`.

Illustrative budget:

| Component | Timeout |
|---|---:|
| HTTP connect timeout | 500 ms |
| HTTP response timeout | 2 seconds |
| Single downstream request | 2.5 seconds |
| Max retries on consumer thread | 2 attempts |
| Backoff between retries | 200 ms, 500 ms |
| Total per-record processing | Under 6 seconds |
| `max.poll.interval.ms` | 120 seconds |

This is an example only. Include batch processing, commits, serialization, and all other dependencies when sizing poll intervals.

Never configure request timeouts larger than the consumer's overall SLA. Never inflate `max.poll.interval.ms` endlessly to mask hung requests.

## 14. Consumer Lag When Downstream Is Slow

Consumer lag measures the gap between the log end position and the consumer group's progress as reported by monitoring tools. Rising lag can stem from:

- Slow downstream processing.
- Paused consumers.
- Excessive request retries.
- Low consumer concurrency.
- Partition skew.
- Frequent rebalances.
- Consumer or broker network, CPU, or I/O bottlenecks.

Lag signals a backlog; it does not diagnose the cause by itself.

Example:

| Time | Consumer Lag |
|---|---:|
| 10:00 | 2,000 |
| 10:05 | 8,000 |
| 10:10 | 25,000 |
| 10:15 | 60,000 |

If downstream handles 2,000 records/s while producers write 3,000 records/s, lag grows by roughly 1,000 records/s. Once downstream recovers, the consumer must outpace the ingestion rate to drain the backlog.

### 14.1. Estimating Catch-Up Time

Given:

- Current backlog is `B` records.
- Consumer processing rate is `C` records/s.
- Producer ingestion rate is `I` records/s.
- `C` is greater than `I`.

Approximate catch-up time:

\[
catchUpTime = \frac{B}{C-I}
\]

Example:

- Backlog = 600,000 records.
- Consumer rate = 5,000 records/s.
- Producer rate = 3,000 records/s.

\[
catchUpTime = \frac{600000}{5000-3000} = 300\ seconds
\]

If `C` is less than or equal to `I`, the backlog cannot shrink sustainably.

This is a rough estimate. Real recovery also depends on partition distribution, record sizes, retries, downstream latency, and fluctuating rates.

## 15. Spring Kafka Configuration for Slow Downstreams

Spring Kafka listener containers manage the poll loop and consumer lifecycle. Applications should throttle via listener containers and error handlers rather than manipulating the internal `KafkaConsumer` from arbitrary threads.

Example `application.yml`:

~~~yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      max-poll-records: 50
      properties:
        max.poll.interval.ms: 120000
    listener:
      ack-mode: manual
      concurrency: 3
~~~

These values are illustrative:

- `enable-auto-commit=false` gives the container/application control over commits.
- `max-poll-records` bounds batch size.
- `max.poll.interval.ms` must exceed expected worst-case batch duration.
- `concurrency` should not exceed useful partition counts or downstream capacity.

### 15.1. Manual Acknowledgment

Example listener acknowledging only after downstream succeeds:

~~~java
@Component
public class OrderListener {

    private final OrderGateway orderGateway;

    public OrderListener(OrderGateway orderGateway) {
        this.orderGateway = orderGateway;
    }

    @KafkaListener(
        id = "ordersListener",
        topics = "orders",
        groupId = "orders-service"
    )
    public void onMessage(
        OrderEvent event,
        Acknowledgment acknowledgment
    ) {
        orderGateway.process(event);

        // Acknowledge only after side effects complete.
        acknowledgment.acknowledge();
    }
}
~~~

Configure container `AckMode` to match manual acknowledgment. If `orderGateway.process()` throws an exception, the listener does not acknowledge; the error handler decides whether to retry or recover per policy.

If side effects succeed yet the offset commit fails, the record can be redelivered. `OrderGateway` should pass event IDs or idempotency keys to avoid duplicate side effects.

### 15.2. Pausing/Resuming Listener Containers

Access the listener container via `KafkaListenerEndpointRegistry`:

~~~java
@Component
public class OrdersListenerControl {

    private final KafkaListenerEndpointRegistry registry;

    public OrdersListenerControl(
        KafkaListenerEndpointRegistry registry
    ) {
        this.registry = registry;
    }

    public void pause() {
        MessageListenerContainer container =
            registry.getListenerContainer("ordersListener");

        if (container != null) {
            container.pause();
        }
    }

    public void resume() {
        MessageListenerContainer container =
            registry.getListenerContainer("ordersListener");

        if (container != null) {
            container.resume();
        }
    }
}
~~~

A coordinator can invoke `pause`/`resume` based on queue depth, circuit breakers, or health signals. The listener container handles pause/resume within its consumer thread lifecycle. Never extract the underlying `KafkaConsumer` and call `pause`/`resume` from a health monitor.

When paused, container delivery stops while polling continues to preserve group membership. Check exact behavior and APIs against your Spring Kafka version.

### 15.3. Error Handler and Backoff

Spring Kafka can configure `DefaultErrorHandler` with backoff and a recoverer after finite attempts.

Illustrative configuration:

~~~java
@Bean
DefaultErrorHandler kafkaErrorHandler(
    DeadLetterPublishingRecoverer recoverer
) {
    ExponentialBackOff backOff =
        new ExponentialBackOff(500L, 2.0);

    backOff.setMaxInterval(5000L);
    backOff.setMaxElapsedTime(15000L);

    return new DefaultErrorHandler(recoverer, backOff);
}
~~~

After exhausting retries, the recoverer can publish records to a DLT. Configure `DeadLetterPublishingRecoverer`, producer template, and target topic accordingly.

For long backoffs, use pause-aware mechanisms supported by your listener container, such as `ContainerPausingBackOffHandler` in compatible Spring Kafka versions. This keeps the container polling while waiting. Verify version-specific APIs before adopting.

Never run infinite retries on the consumer thread when downstreams can be out for minutes. For long waits, retry topics or container-pausing backoff are far easier to manage.

## 16. Capping Concurrency to Protect Downstreams

Raising consumer concurrency increases parallel partition handling, but also increases concurrent calls to downstreams.

Example:

- 4 consumer instances.
- 5 workers per instance.
- Total concurrent requests can reach 20.
- Scaling to 10 instances pushes concurrency up to 50.

If downstream only sustains 20 concurrent requests, scaling consumers to 10 instances can overload the target system.

Calculate system-wide concurrency:

\[
totalConcurrency = instances \times workersPerInstance
\]

If multiple consumer groups share one API, sum concurrency across all groups and services calling that API.

Considerations:

- Cap workers per instance.
- Isolate downstreams with separate bulkheads.
- Use global rate limiters when quotas span the cluster.
- Scale consumers on lag only up to a hard concurrency cap.
- Never scale consumers past partition count when idle instances add only coordination overhead.

## 17. Bulkheads: Isolating Downstream Targets

A **bulkhead** partitions resources into independent pools so one failing downstream cannot starve all workers or connection pools.

Example:

~~~text
Consumer service
   |
   +--> Payment bulkhead
   |      5 workers
   |      10 connections
   |
   +--> Shipping bulkhead
   |      3 workers
   |      5 connections
   |
   +--> Notification bulkhead
          2 workers
          3 connections
~~~

If the Shipping API slows down, Shipping's queue and workers can saturate without exhausting resources reserved for Payment.

Pair bulkheads with:

- Dedicated queues.
- Dedicated rate limiters.
- Dedicated circuit breakers.
- Dedicated timeouts.
- Dedicated metrics.

Never share a single unbounded executor or connection pool across all downstreams when workloads have different criticality.

## 18. Selecting Strategies by Scenario

| Scenario | Suggested Handling |
|---|---|
| Mild downstream slowdown, brief errors | Shrink batch size, cap concurrency, short retries. |
| Downstream returns 429 | Honor `Retry-After`, throttle rate, pause if needed. |
| Downstream returns continuous 503s | Open circuit, pause partitions, monitor health, resume carefully. |
| Single tenant or partition fails | Pause only that partition if isolatable. |
| Record has permanent payload error | DLT/quarantine; never retry forever. |
| Retries require multi-minute waits | Retry topics or delayed retries. |
| Per-key ordering is mandatory | Prevent retry topics from overtaking earlier events; hold partition/key lane. |
| Worker queue fills rapidly | Pause at high watermark, resume at low watermark. |
| Downstream enforces cluster-wide quota | Distributed rate limiter or per-instance quota split. |
| Database commits yet offset commit fails | Idempotency keys/inbox to prevent duplicate side effects. |

## 19. Monitoring and Alerting

Monitor both Kafka consumers and target systems.

| Metric | Meaning | Alert When |
|---|---|---|
| Consumer lag | Unprocessed backlog | Climbing steadily or breaching SLA |
| Processing rate | Business completion throughput | Sustained below ingestion rate |
| Downstream latency p95/p99 | Target service responsiveness | Exceeding SLA threshold |
| Downstream error rate | Ratio of failed requests | Spiking abnormally |
| HTTP 429/503 counts | Throttling and unavailability | Rising rapidly |
| Worker queue depth | Pending tasks awaiting execution | Stuck near high watermark |
| Active worker count | Currently executing tasks | Continuously saturated |
| Connection pool pending | Requests waiting for connections | Climbing steadily |
| Circuit breaker state | Downstream protection state | Stuck open or flapping |
| Paused partition count/duration | Consumer throttling level | Paused abnormally long |
| Retry count and retry age | Retry workload volume | Retry backlog expanding |
| DLT rate | Unprocessable records | Sudden spike |
| Rebalance count | Frequency of group churn | Rising alongside slow processing |

Log correlation IDs, event IDs, topic, partition, offset, downstream name, and retry attempts so a record can be traced across retries.

Never alert on absolute consumer lag alone. Combine lag growth rate, processing rate, downstream latency, and estimated catch-up duration.

## 20. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer lag grows fast | Downstream slower than ingestion rate. | Measure processing rate, throttle intake, check downstream capacity. |
| Consumers rebalance repeatedly | Listener processing/retries exceed poll gap. | Lower `max.poll.records`, eliminate long sleeps, use pause-aware backoff, review `max.poll.interval.ms`. |
| Queue grows until OOM | Executor uses unbounded queue or consumer dispatches too fast. | Use bounded queues, high/low watermarks, and `pause`/`resume`. |
| Downstream stays overloaded after scaling consumers | Cluster-wide concurrency exceeds downstream capacity. | Cap total concurrency and apply global rate limits. |
| HTTP 429s climb | Exceeded API quota. | Honor `Retry-After` and lower request rate. |
| Retries create traffic spikes on recovery | Missing jitter or synchronized instance retries. | Exponential backoff with jitter and circuit breakers. |
| Records processed repeatedly | Side effect succeeded before offset commit. | Idempotency keys or inbox deduplication. |
| Later records overtake failing records | Retry topics reorder processing. | Hold partition/key lane or enforce business sequences. |
| Partitions stay stuck after downstream recovers | Pauses never resume or health flag stalls. | Monitor pause states and audit control loops. |
| DLT grows continuously | Misclassified data, config, or downstream errors. | Analyze exceptions and retry policies; never auto-replay forever. |

## 21. Production Deployment Checklist

Before running consumers calling external downstreams, confirm:

1. Safe throughput and concurrency limits of the target system have been measured.
2. `max.poll.records` aligns with batch processing times.
3. Bounded timeouts exist for connect, read, and total requests.
4. Bounded queues and worker caps are in place.
5. High/low watermarks govern `pause`/`resume`.
6. Consumers keep polling periodically while partitions are paused.
7. Only the consumer owner thread calls `KafkaConsumer` `pause`/`resume`/`commit`/`poll`.
8. Rate limiters match the downstream's quota scope.
9. Circuit breakers bound open duration and half-open probes.
10. Retries bound attempt counts, total duration, backoff, and jitter.
11. Long retries use retry topics or pause-aware backoff.
12. DLTs retain sufficient metadata for investigation and replay.
13. Per-partition/key ordering is protected during retries.
14. Offsets commit only after side effects finish or retry records persist durably.
15. Side effects use idempotency to handle duplicates.
16. Dashboards cover lag, processing rate, queue depth, downstream latency, retries, and pause durations.
17. Slow downstreams, HTTP 429/503s, timeouts, and recovery have been tested in lab environments.

## 22. Practice Exercises

### Exercise 1: Simulating a Slow Downstream

1. Create topic `orders-lab`.
2. Run a producer sending 2,000 records/second.
3. Write a consumer calling a mock HTTP service.
4. Configure the mock service to handle only 500 requests/second.
5. Observe consumer lag and queue depth.
6. Reduce `max.poll.records` and cap concurrency.
7. Compare processing rates and downstream latency.

### Exercise 2: Queue-Watermark `pause`/`resume`

1. Create a bounded queue with capacity 200.
2. Have the consumer dispatch records to a worker pool.
3. Pause partitions when queue depth exceeds 160 tasks.
4. Keep polling during the pause.
5. Resume when queue depth drops below 80 tasks.
6. Record pause/resume counts and consumer lag.
7. Tune thresholds to eliminate oscillation.

### Exercise 3: Circuit Breaker

1. Build a mock API normally returning 200.
2. After a period, switch it to return 503.
3. Configure a circuit breaker to trip when error rate exceeds threshold.
4. While open, pause partitions and continue polling.
5. After the wait window, allow a few probes.
6. After consecutive successful probes, resume the consumer.
7. Measure failed requests sent during the outage.

### Exercise 4: Retries and DLT

1. Create topics `orders`, `orders.retry`, and `orders.DLT`.
2. Have the mock service return 503 for a fixed interval.
3. Retry using exponential backoff and jitter.
4. Route to DLT once retry budget exhausts.
5. Inspect original topic/partition/offset and retry count metadata.
6. Simulate a successful retry publish followed by a failed source offset commit.
7. Explain why retry consumers must be idempotent.

### Exercise 5: Checking Ordering

1. Send three events for the same order key in sequence: `Created`, `Paid`, `Shipped`.
2. Deliberately fail `Created` and route it to a retry topic.
3. Observe how `Paid` and `Shipped` can complete ahead of `Created`.
4. Redesign using partition pausing or key lanes.
5. Compare throughput against ordering guarantees.

## 23. Self-Check Questions

1. What problem does backpressure solve when a downstream slows down?
2. Why does fast consumer polling not guarantee fast business processing?
3. What does `max.poll.records` control, and what are its limits?
4. Why should you avoid long `Thread.sleep()` calls on the consumer thread?
5. Does `pause()` drop partition assignments or commit offsets?
6. Why must a consumer keep calling `poll()` while partitions are paused?
7. What failure mode do bounded queues prevent?
8. Why use separate high and low watermarks?
9. How does a rate limiter differ from a circuit breaker?
10. How should HTTP 429 responses be handled?
11. What phenomenon do exponential backoff and jitter mitigate?
12. Why can retry topics break ordering?
13. How do you avoid losing records when publishing to a retry topic and committing input offsets?
14. Why can a successful side effect followed by a failed offset commit create duplicates?
15. Does rising consumer lag always mean Kafka brokers are slow?
16. When should you pause a single partition instead of the entire consumer?
17. Why can raising concurrency overload a downstream further?
18. Can a Kafka transaction encompass an external database transaction?

## Conclusion

When target systems slow down or become unavailable, consumers must throttle dispatched work rather than continuing to poll and retry endlessly. Backpressure via `pause`/`resume`, bounded queues, worker caps, rate limiters, and circuit breakers keeps load within what downstream services can handle.

Retries require error classification, capped attempts and durations, and exponential backoff with jitter. For long waits, retry topics or pause-aware backoff let consumers keep the poll loop alive. When offloading records to retry topics or DLTs, confirm durable publishing before committing source offsets and handle potential duplicates.

Finally, monitor consumer lag alongside processing rate, queue depth, downstream latency, error rates, and pause durations. Sound design holds backlogs safely inside Kafka while downstreams recover, then ramps processing smoothly without triggering a fresh overload.

## Key Terms

| Term | Meaning |
|---|---|
| Backpressure | Throttling intake rate to match downstream processing capacity. |
| `pause()` | Temporarily stops fetching records from specified partitions. |
| `resume()` | Resumes fetching records from paused partitions. |
| Bounded queue | Fixed-capacity queue controlling in-memory backlog. |
| High watermark / low watermark | Dual thresholds driving pause and resume to avoid flapping. |
| Rate limiter | Caps requests or tasks per unit of time. |
| Token bucket | Rate-limiting algorithm replenishing tokens at a steady rate. |
| Circuit breaker | Mechanism halting downstream calls when errors or latency cross thresholds. |
| Bulkhead | Isolating workers, queues, or connection pools across downstreams. |
| Exponential backoff | Progressively increasing wait intervals across retries. |
| Jitter | Randomness added to backoff intervals to spread retry bursts. |
| Retry topic | Topic holding records scheduled for delayed reprocessing. |
| DLT/DLQ | Topic storing records that exhausted retry budgets or are unprocessable. |
| Consumer lag | Distance between consumer group progress and the log end. |
| Processing rate | Rate of completed business processing, distinct from poll rate. |
| Idempotency key | Identifier enabling target systems to detect and prevent duplicate side effects. |
