# `pause`, `resume`, and Processing Rate Throttling

A Kafka consumer can temporarily stop receiving records from one or more partitions using `pause()` and resume receiving with `resume()`. These two APIs help applications throttle processing speed when downstream systems are slow, internal queues are nearly full, or the consumer must obey a throughput limit. While partitions are paused, the application must still call `poll()` periodically to keep the consumer group active and handle rebalances.

The core point is that `pause()` controls the consumer fetching records from partitions; it does not stop producers, delete data, or automatically commit offsets. New data continues to be stored by Kafka according to retention, while consumer lag may grow during the pause. Upon resuming, the consumer continues reading from its current position according to its offsets and commit policy.

This lesson covers how to use `KafkaConsumer.pause()`/`resume()` on the proper consumer thread, combine a token bucket to cap records per second, handle heartbeats and rebalances, control backpressure with high/low watermarks, and extend to Spring Kafka listener containers. This is an essential technique when building KAFKA systems with Java/Spring Kafka, where reading speed must match the capacity of databases, HTTP services, or downstream systems.

## 1. How Do `pause` and `resume` Work?

A Kafka consumer reads data from its currently assigned partitions. `assignment()` returns the current partition set; the application can pause all or only a subset of partitions:

```java
Set<TopicPartition> assigned = consumer.assignment();
consumer.pause(assigned);

// When the system is ready to receive data again:
consumer.resume(assigned);
```

Related APIs:

| API | Effect |
|---|---|
| `assignment()` | Returns partitions currently assigned to the consumer |
| `pause(Collection<TopicPartition>)` | Pauses fetching/returning records from the specified partitions |
| `resume(Collection<TopicPartition>)` | Resumes fetching/returning records from paused partitions |
| `paused()` | Returns the set of partitions currently in the paused state |
| `poll(Duration)` | Fetches new records and executes background consumer activities, even while partitions are paused |

`pause()` does not drop assignments, alter committed offsets, or trigger a rebalance just because the application called pause. Partitions remain owned by the current consumer until the group coordinator changes assignments due to another event.

Pausing takes effect only on subsequent polls. Records already returned in `ConsumerRecords` from the current poll remain the application's responsibility; if downstream queues are nearly full, account for the in-memory batch and set `max.poll.records`/queue capacity appropriately.

```mermaid
flowchart TD
    A[Consumer poll] --> B{Downstream has capacity?}
    B -- Yes --> C[Read and process records]
    C --> D[Commit offset after processing]
    D --> A
    B -- No --> E[Pause assigned partitions]
    E --> F[Continue polling periodically]
    F --> G{Backlog dropped / permit available?}
    G -- Not yet --> F
    G -- Yes --> H[Resume partitions]
    H --> A
```

The consumer only stops receiving records from paused partitions. Other partitions can still continue being polled. This is an advantage when one partition has a slow downstream dependency while other partitions can continue processing normally.

## 2. Why Must You Still Poll While Paused?

`KafkaConsumer` performs multiple tasks inside `poll()`: fetching data, sending or coordinating heartbeats depending on client version, participating in group coordination, and invoking rebalance callbacks. Therefore, do not call `pause()` followed by a long `Thread.sleep()` without polling.

Two timeouts to distinguish:

| Configuration | Meaning | Consequence When Exceeded |
|---|---|---|
| `session.timeout.ms` | Time the coordinator waits for a valid heartbeat before considering the consumer disconnected | Consumer may be removed from the group if heartbeats do not arrive |
| `max.poll.interval.ms` | Maximum time between two `poll()` calls when using group management | Consumer processing too long without polling may be considered not making progress and trigger a rebalance |

While paused, the loop should still call `poll()` with a short timeout, such as 100 ms. Paused partitions will not return records in subsequent polls, yet the consumer can still maintain group membership and handle assignment changes.

Do not use the following in the consumer thread:

```java
consumer.pause(consumer.assignment());
Thread.sleep(60_000); // Not polling for one minute
consumer.resume(consumer.paused());
```

If the sleep duration exceeds `max.poll.interval.ms`, the group may rebalance and partitions may be reassigned to another consumer. Replace sleep waits with a periodic `poll()` loop while partitions are paused.

## 3. Situations Where `pause`/`resume` Should Be Used

| Situation | Pause Condition | Resume Condition |
|---|---|---|
| Slow database or nearly exhausted connection pool | Pending tasks or query latency exceeds threshold | Database recovers, backlog drops |
| Internal queue nearly full | Queue hits high watermark | Queue drains down to low watermark |
| Downstream API rate-limiting requests | Token/request quota exhausted | New tokens available or quota replenished |
| Downstream maintenance | Target system temporarily stops accepting requests | Health check confirms downstream is operational |
| Throughput throttling | No permits left in token bucket | Tokens refilled |
| One partition has poisoned data to isolate | Pause only that partition for investigation | Error handled or routed to recovery workflow |

`pause`/`resume` is a consumer-side form of backpressure. Producers keep writing to Kafka; brokers keep storing records according to retention. Therefore, monitor disk usage and consumer lag if pauses last a long time.

## 4. Rate Throttling with a Token Bucket

Token bucket is a popular rate-limiting algorithm. A bucket holds up to `capacity` tokens. Over time, tokens are replenished at `refillRatePerSecond`. Each record must acquire one token before processing.

For example, a bucket with a capacity of 10 tokens refilling at 10 tokens/second:

- At startup, the application can process up to 10 records immediately.
- Thereafter, tokens are replenished at an average rate of 10 tokens per second.
- If the consumer processes faster than the limit, the bucket empties and the consumer pauses partitions until tokens become available.
- If the consumer processes slower than the limit, tokens can accumulate up to 10, allowing short bursts when new data arrives.

If you want a steadier rate and minimal bursts, set `capacity=1`. If downstream allows short bursts, you can set a larger capacity while keeping the refill rate aligned with the actual quota.

### 4.1. `TokenBucket` Implementation

```java
package com.example.kafkaconsumer.rate;

public final class TokenBucket {
    private final double capacity;
    private final double refillRatePerSecond;
    private double tokens;
    private long lastRefillNanos;

    public TokenBucket(double capacity, double refillRatePerSecond) {
        if (capacity < 1 || refillRatePerSecond <= 0) {
            throw new IllegalArgumentException("Invalid token bucket configuration");
        }
        this.capacity = capacity;
        this.refillRatePerSecond = refillRatePerSecond;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    public boolean tryAcquire() {
        refill();
        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }

    private void refill() {
        long now = System.nanoTime();
        long elapsedNanos = now - lastRefillNanos;
        double elapsedSeconds = elapsedNanos / 1_000_000_000.0;

        tokens = Math.min(capacity,
                tokens + elapsedSeconds * refillRatePerSecond);
        lastRefillNanos = now;
    }
}
```

`System.nanoTime()` is suitable for measuring elapsed durations because it is a monotonic clock, unaffected by system clock synchronization or adjustments. The sample class does not need `synchronized` because it is called solely from the consumer thread. If sharing a limiter across multiple threads, guard state or use a thread-safe implementation.

The token bucket in this example is a local limit for one consumer instance. If running four instances, each with capacity 10 and refill 10 tokens/second, total throughput can reach roughly 40 records/second after the initial burst. If business requirements demand a shared quota across the entire consumer group or system, split the quota among instances or use a distributed rate limiter/shared quota service. Kafka broker quotas are a separate mechanism typically used to limit resources per client ID or user on the broker side.

## 5. Java Consumer `pause`/`resume` Using a Token Bucket

The example below uses `max.poll.records=1` so each poll returns at most one record. Thus one permit corresponds to at most one record. Producers can continue writing while the consumer is paused; new records remain in the topic.

Key configurations:

```java
Properties properties = new Properties();
properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092");
properties.put(ConsumerConfig.GROUP_ID_CONFIG,
        "orders-rate-limited-consumer");
properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "1");
properties.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");
properties.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, "45000");
```

Consumer loop:

```java
package com.example.kafkaconsumer;

import com.example.kafkaconsumer.rate.TokenBucket;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.atomic.AtomicBoolean;

public class RateLimitedConsumer {
    private static final String TOPIC = "orders.created";
    private static final Duration POLL_TIMEOUT = Duration.ofMillis(100);

    public static void main(String[] args) {
        Properties properties = new Properties();
        properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        properties.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-rate-limited-consumer");
        properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        properties.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        properties.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "1");
        properties.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");
        properties.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, "45000");

        TokenBucket limiter = new TokenBucket(10, 10);
        AtomicBoolean throttled = new AtomicBoolean(false);
        AtomicBoolean running = new AtomicBoolean(true);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(properties);
        Thread shutdownHook = new Thread(() -> {
            running.set(false);
            consumer.wakeup();
        }, "consumer-shutdown");
        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try (consumer) {
            consumer.subscribe(List.of(TOPIC), new ConsumerRebalanceListener() {
                @Override
                public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
                    // The application commits after each successfully processed record.
                }

                @Override
                public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
                    // A newly assigned partition must also stay paused during throttling.
                    if (throttled.get() && !partitions.isEmpty()) {
                        consumer.pause(partitions);
                    }
                }
            });

            try {
                while (running.get()) {
                    if (!limiter.tryAcquire()) {
                        throttled.set(true);
                        consumer.pause(consumer.assignment());

                        // Keep polling while paused so group coordination can continue.
                        while (running.get() && !limiter.tryAcquire()) {
                            consumer.poll(POLL_TIMEOUT);
                        }

                        consumer.resume(consumer.paused());
                        throttled.set(false);
                    }

                    if (!running.get()) {
                        break;
                    }

                    ConsumerRecords<String, String> records = consumer.poll(POLL_TIMEOUT);
                    for (ConsumerRecord<String, String> record : records) {
                        process(record);

                        TopicPartition partition = new TopicPartition(
                                record.topic(), record.partition());
                        consumer.commitSync(Map.of(partition,
                                new OffsetAndMetadata(record.offset() + 1)));
                    }
                }
            } catch (WakeupException exception) {
                if (running.get()) {
                    throw exception;
                }
            }
        } finally {
            try {
                Runtime.getRuntime().removeShutdownHook(shutdownHook);
            } catch (IllegalStateException ignored) {
                // The JVM is already shutting down and the hook is running.
            }
        }
    }

    private static void process(ConsumerRecord<String, String> record) {
        // Deserialize, validate and execute the business operation.
        System.out.printf("key=%s partition=%d offset=%d value=%s%n",
                record.key(), record.partition(), record.offset(), record.value());
    }
}
```

In this example, the consumer acquires a permit before each poll. If the bucket is empty, the consumer pauses all currently assigned partitions and continues polling every 100 ms until a token becomes available. `onPartitionsAssigned` also pauses newly assigned partitions during throttling, since pause state should not be assumed to apply automatically to new assignments.

A permit can be consumed even if a poll returns no records. This is a conservative choice ensuring processing rate never exceeds the limit; when the topic has steady data, the processed record rate will stay close to the refill rate after the initial burst. `max.poll.records=1` makes the example easy to control, but incurs high poll overhead; when optimizing throughput, you can use larger batches and allocate tokens per record in the batch while carefully managing buffers and offsets.

`process(record)` must complete within a time compatible with `max.poll.interval.ms`. If business processing can take several minutes, design a bounded worker pool, pause when the queue fills, and commit offsets only for records completed in a safe order.

## 6. Committing Offsets with Pause and Rate Limiting

The example disables auto commit and calls `commitSync()` after processing each record. This provides at-least-once semantics:

- If processing succeeds and commit succeeds, the group continues from the next offset.
- If the application stops after processing but before committing, the record may be read again.
- If processing fails, do not commit that record's offset; the application must decide to retry, stop the consumer, or route the record to a dead-letter topic per policy.

Therefore, the handler function should be idempotent, such as recording processed `eventId`s or using a business key with a unique constraint in the database. `pause`/`resume` neither commits offsets automatically nor rewinds offsets.

In production, committing after every record can generate many requests. You can accumulate offsets per partition and commit in batches, committing only up to the highest contiguous offset where every prior record in that partition has succeeded. Do not commit the offset of an in-flight record or one skipped for retry; otherwise the consumer could lose data on restart.

## 7. Throttling with High/Low Watermarks

When a consumer places records into an internal queue for asynchronous worker processing, two thresholds can be used:

- **High watermark:** queue reaches a high level, e.g., 80% capacity; pause partitions to stop receiving more data.
- **Low watermark:** queue drops to a low level, e.g., 30%; resume partitions to continue reading.

Do not use a single threshold for both pause and resume. Pausing at 80% and resuming immediately at 79% can cause the consumer to flap between paused and resumed around the threshold. Separating the two thresholds introduces hysteresis and reduces rapid state toggling.

```mermaid
flowchart TD
    A[Measure queue depth] --> B{Queue >= High watermark?}
    B -- Yes --> C[Pause partitions]
    C --> D[Poll to maintain group]
    D --> E{Queue <= Low watermark?}
    E -- Not yet --> D
    E -- Yes --> F[Resume partitions]
    F --> A
    B -- No --> G[Continue receiving and processing]
    G --> A
```

Example policy with a 1,000-element queue:

| Threshold | Value | Action |
|---|---:|---|
| High watermark | 800 | Pause partitions when queue reaches 800 elements or more |
| Low watermark | 300 | Resume when queue drops to 300 elements or fewer |
| Hard limit | 1,000 | Never allow queue to exceed capacity; final safety guard |

When using a worker pool, the consumer thread is the sole place calling `poll`, `pause`, `resume`, `seek`, and commits. Worker threads only report queue depth or processing results via a thread-safe queue/atomic state. The consumer thread reads that state on the next poll iteration and executes `pause`/`resume`.

## 8. Thread Safety and Consumer Coordination

`KafkaConsumer` is not thread-safe. Never call `pause()`, `resume()`, `poll()`, `commitSync()`, or `seek()` directly from a scheduler/worker thread while the consumer thread is running.

A safe organization:

1. The consumer thread owns `KafkaConsumer` and performs all API calls.
2. Worker threads execute business logic, update queues, or send control signals.
3. The consumer thread reads signals, checks high/low watermarks, and invokes `pause`/`resume`.
4. If you need to wake a consumer blocked in `poll`, call `consumer.wakeup()` from another thread; catch `WakeupException` in the consumer thread and perform a controlled shutdown.

Simple control signal example:

```java
AtomicBoolean downstreamBusy = new AtomicBoolean(false);

// Worker thread only updates state:
downstreamBusy.set(true);

// Consumer thread checks in the poll loop:
if (downstreamBusy.get()) {
    consumer.pause(consumer.assignment());
} else {
    consumer.resume(consumer.paused());
}
```

This snippet illustrates API ownership. In applications with multiple concurrent pause reasons, do not use a single shared boolean to resume all partitions. For example, a partition might be paused due to rate limiting while downstream is simultaneously under maintenance. Track pause reasons independently and resume only when all pause conditions are cleared.

## 9. `pause`/`resume` with Spring Kafka

Spring Kafka provides `pause`/`resume` at the listener container level. This is convenient when using `@KafkaListener` and letting the framework manage consumer threads, polling, rebalances, and lifecycle.

Declaring a listener with an ID:

```java
import com.example.kafkaconsumer.event.OrderCreatedEvent;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @KafkaListener(
            id = "ordersListener",
            topics = "orders.created",
            groupId = "order-service")
    public void onMessage(OrderCreatedEvent event) {
        // Execute business logic.
    }
}
```

Controlling the container using `KafkaListenerEndpointRegistry`:

```java
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumerFlowControl {
    private final KafkaListenerEndpointRegistry registry;

    public OrderConsumerFlowControl(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseOrders() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersListener");
        if (container != null) {
            container.pause();
        }
    }

    public void resumeOrders() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersListener");
        if (container != null) {
            container.resume();
        }
    }
}
```

Container `pause()` is a pause request; pausing the consumer actually occurs at the container's appropriate poll cycle. Spring Kafka continues polling to preserve group membership. `resume()` requests resuming reading. You can check status using the container's pause-state APIs according to your Spring Kafka version.

`MessageListenerContainer`'s `pause()` and `resume()` methods are designed so the application can request control from another thread; the container applies the state on the consumer thread. This differs from direct `KafkaConsumer`, where the application itself must ensure all API calls occur on the consumer-owning thread.

If you only want to pause specific partitions, `MessageListenerContainer` supports `pausePartition()` and `resumePartition()` operations in Spring Kafka versions providing those APIs. That helps when one partition has a slow downstream while other partitions can still proceed.

Do not use `Thread.sleep()` inside a listener to throttle speed. Listeners run on the consumer thread; sleeping too long delays polling, extends batch processing time, and risks exceeding `max.poll.interval.ms`. Control container `pause`/`resume` and let the container continue polling via the framework's mechanism.

## 10. Configurations Related to Consumption Rate

`pause`/`resume` should be coordinated with consumer settings:

| Configuration | Role | Notes |
|---|---|---|
| `max.poll.records` | Limits the number of records returned in one poll | Not a records/second rate limit |
| `max.poll.interval.ms` | Limits the time between polls | Increase if batch processing is slow, while reviewing rebalance and recovery times |
| `session.timeout.ms` | Time coordinator waits for heartbeats | Does not replace `max.poll.interval.ms` |
| `fetch.min.bytes` | Minimum data broker tries to accumulate before returning fetch | Can increase throughput while increasing latency under low traffic |
| `fetch.max.wait.ms` | Time broker waits to satisfy `fetch.min.bytes` | Controls fetch wait time, not business processing time |
| `max.partition.fetch.bytes` | Limits maximum fetch data per partition in one request | Affects memory and fetched data size |

`max.poll.records` is a batch limit, not a fixed rate guarantee. For example, setting 100 only means one poll returns at most 100 records; if the application polls 20 times per second, potential speed can still reach thousands of records/second. To limit rate, you need a token bucket, fixed window, or appropriate quota mechanism.

## 11. Monitoring the Effectiveness of `pause`/`resume`

Track the following metrics to verify throttling effectiveness:

| Metric | Meaning |
|---|---|
| Records consumed/sec | Actual rate of records processed by the consumer |
| Consumer lag | Distance between consumer position and log end offset |
| Pause duration | Total time partitions stay in paused state |
| Pause/resume count | Number of state transitions; abnormal spikes may indicate watermarks are too close |
| Processing latency | Time to process a record or batch |
| Queue depth | Number of tasks waiting on downstream |
| Commit latency/error | Latency and error rate of offset commits |
| Rebalance count | Frequency with which the group must redistribute partitions |
| Poll interval | Time between `poll` calls |

If pause duration rises yet consumer lag also grows rapidly, the producer is writing faster than the provisioned processing capacity. Revisit downstream throughput, consumer/partition counts, quota rates, and retention. If `pause`/`resume` counts are too high, widen the gap between high and low watermarks or add a cooldown period.

## 12. Common Errors and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer rebalances while paused | Application stopped polling periodically or business processing took too long | Continue polling while paused; adjust `max.poll.interval.ms` based on actual processing time |
| Called `resume` yet consumer still does not read | Partition is no longer assigned, or another mechanism is still keeping it paused | Check `assignment()`, `paused()`, and all pause reasons |
| Consumer lag increases continuously | Rate limit is lower than producer rate or downstream has not recovered | Measure write/read speeds, queues, and downstream capacity; tune quotas carefully |
| Rapid `pause`/`resume` flapping | Only one watermark used or queue oscillates around threshold | Use separate high/low watermarks and cooldown |
| Internal queue still overflows | Pause took effect only after fetching a batch; queue lacked a hard limit | Cap `max.poll.records`, enforce queue capacity, and pause early near high watermark |
| Offset jumped over unprocessed records | Committed an offset higher than completed records | Commit only the highest contiguously completed offset per partition |
| Duplicates after resume or restart | Processed successfully but stopped before commit | Use an idempotent consumer keyed by `eventId`; commit after processing |
| Calling `pause()` from worker thread causes errors/instability | `KafkaConsumer` is not thread-safe | Signal the consumer thread to invoke the API |
| A partition stays paused even after queue drops | New partition assigned during throttling or pause state not tracked | Pause newly assigned partitions in rebalance callback and sync state with assignment |

## 13. Practice Exercises

1. Create consumer group `orders-rate-limited-consumer` and configure a token bucket with 10 tokens, refilling at 10 tokens/second.
2. Send 100 records continuously; measure records/second before and after enabling the rate limiter.
3. Set capacity to 1 to reduce bursts; compare latency and throughput with capacity 10.
4. Pause all partitions for 10 seconds while continuing to call `poll` every 100 ms; verify the group does not evict the consumer solely because it is paused.
5. Build an async processing queue, pause when the queue reaches 80%, and resume when the queue drops to 30%.
6. Stop another consumer in the group while the current consumer is paused; observe the rebalance and verify newly assigned partitions are paused per policy.
7. Disable auto commit, process records, and commit manually; stop the application between processing and commit to observe records being read again.
8. Try pausing a single partition instead of the entire assignment; verify other partitions continue being read.

## 14. Completion Criteria

- Explain the difference between `pause`, `resume`, and `poll`.
- Call `KafkaConsumer` APIs on the consumer thread.
- Maintain periodic polling while partitions are paused.
- Use a token bucket or watermarks to throttle processing speed.
- Handle new assignments during rebalance while the consumer is throttling.
- Commit offsets after successful processing and understand at-least-once semantics.
- Monitor consumer lag, pause duration, queue depth, and rebalances.
- Know how to control `MessageListenerContainer` in Spring Kafka.

## 15. Summary

| Concept | Role |
|---|---|
| `pause()` | Pauses receiving records from selected partitions |
| `resume()` | Resumes receiving records from paused partitions |
| `poll()` | Maintains consumer activity and fetches records when partitions are allowed to read |
| Token bucket | Caps average rate while allowing controlled bursts |
| High/low watermark | Provides backpressure based on queue depth |
| `max.poll.records` | Caps records per poll, not a rate limit |
| Manual commit | Confirms offsets only after successful processing |
| Spring listener container | Manages `pause`/`resume` and poll lifecycle for `@KafkaListener` |

`pause`/`resume` allows consumers to adapt to the real processing speed of downstream dependencies. Call the APIs on the proper consumer thread, keep polling while paused, coordinate rate limiters with offset commits, and handle rebalances. When designed properly, consumers can control throughput and backlogs while maintaining group membership, per-partition ordering, and safe recovery after failures.
