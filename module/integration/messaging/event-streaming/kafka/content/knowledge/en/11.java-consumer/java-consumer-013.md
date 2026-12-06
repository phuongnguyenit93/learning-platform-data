# Building a Complete Java Consumer with Lifecycle Management

A Kafka consumer running in production needs to do more than call `poll()` and process records. The application must initialize the client from controlled configuration, join a consumer group, process batches, commit offsets at the right time, react to rebalances, manage errors, and shut down safely when the service receives a shutdown signal.

This lesson brings those parts together into a Java application with a clear lifecycle. The focus is on a single `KafkaConsumer` owned by one thread, processing batches synchronously and committing after successful processing. This provides a controllable foundation for scaling into parallel processing, retry topics, dead-letter topics, or Spring Kafka.

## 1. Architecture of a Consumer Service

A consumer service typically consists of the following components:

- **Configuration:** bootstrap broker addresses, group ID, deserializers, security, timeouts, and fetch/poll limits.
- **KafkaConsumer:** manages connections, group membership, partition assignments, fetches, and offsets.
- **Poll loop:** fetches record batches and maintains group participation progress.
- **Business handler:** validates and executes business logic for each record.
- **Offset manager:** commits only safely processed progress.
- **Rebalance listener:** handles partitions being assigned or revoked.
- **Lifecycle coordinator:** stops accepting new work, wakes up `poll`, and closes the consumer within a deadline.
- **Observability:** logs, metrics, and traces to monitor lag, processing, commits, and rebalances.

```mermaid
flowchart TD
    CFG["Configuration"] --> APP["Consumer service"]
    APP --> SUB["subscribe() / group coordination"]
    SUB --> POLL["poll()"]
    POLL --> BATCH["ConsumerRecords batch"]
    BATCH --> HANDLER["Business handler"]
    HANDLER -->|All records succeed| COMMIT["commitSync()"]
    HANDLER -->|On error| ERR["Retry / DLT / stop for replay"]
    COMMIT --> POLL
    ERR --> POLL
    REB["ConsumerRebalanceListener"] -.-> SUB
    STOP["Shutdown coordinator"] --> WAKE["wakeup()"]
    WAKE --> CLOSE["close(Duration)"]
    CLOSE --> END["Release resources"]
    APP --> OBS["Logs / metrics / tracing"]
    POLL --> OBS
    HANDLER --> OBS
    COMMIT --> OBS
```

The key point is the ordering between processing and committing. Committing before business logic finishes can skip records on error. Completing processing before committing when the process stops can cause records to be re-read. This model typically achieves **at-least-once**; therefore, application side effects must be idempotent.

## 2. Determining Configuration by Workload

The example below uses strings for keys/values, one consumer group, and manual commits:

```java
private static Properties buildConsumerProperties() {
    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "broker-1:9092,broker-2:9092,broker-3:9092");
    props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection-v1");
    props.put(ConsumerConfig.CLIENT_ID_CONFIG, "order-projection-instance-1");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName());

    props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "200");
    props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");
    props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, "45000");
    props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, "15000");

    return props;
}
```

This is an illustrative configuration. Values must be tuned according to the Kafka version, group protocol, batch processing time, and service SLA.

| Configuration | How to Choose |
|---|---|
| `bootstrap.servers` | Provide multiple reachable brokers for bootstrapping and fetching metadata |
| `group.id` | Use a stable ID for the same logical application; changing the ID creates independent group progress |
| `client.id` | Set an identifying instance name for logs and metrics |
| Deserializer | Must match the serializer/schema used by the producer; complex schemas should have a versioning workflow |
| `enable.auto.commit` | Set `false` when the application needs to commit after processing |
| `auto.offset.reset` | Chooses the starting position only when no valid committed offset exists |
| `max.poll.records` | Bounds records per batch so processing time stays within the poll interval |
| `max.poll.interval.ms` | Set larger than the controlled maximum batch processing time |
| `session.timeout.ms` and `heartbeat.interval.ms` | Choose according to the group protocol and corresponding broker configuration |

`auto.offset.reset=earliest` does not rewind a group that already has committed offsets. When replay is needed, perform a controlled offset reset or use a new group ID, while accounting for side effects that may re-run.

### Security Connection Configuration

In production environments, add configuration matching the cluster listener, for example:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="order-reader" password="${KAFKA_PASSWORD}";
```

This snippet only illustrates the mechanism. Secrets must be retrieved from a secret manager or managed environment variables; never commit real passwords into source code or config files. The principal needs `Read` permission on topics and required permissions on the consumer group.

## 3. Poll Loop and Commit Rules

With manual commit, a simple loop looks like:

```java
while (running) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(1000));

    for (ConsumerRecord<String, String> record : records) {
        process(record);
    }

    if (!records.isEmpty()) {
        consumer.commitSync();
    }
}
```

In this synchronous model, committing occurs only after every record in the batch has succeeded. If the handler throws an error mid-batch, execution does not reach `commitSync()`; records processed before the error may be read again. This is a safe at-least-once choice when side effects are idempotent.

An offset commit is **the next offset to read**, not the last processed offset. `commitSync()` without arguments commits the current positions of the partitions managed by the consumer. When processing in parallel or succeeding on only part of a batch, track contiguously completed offsets per partition yourself and commit the corresponding `OffsetAndMetadata`. Never commit past an in-flight record.

Example of explicit per-partition offset commit:

```java
Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
offsets.put(new TopicPartition("orders", 0), new OffsetAndMetadata(125L));
offsets.put(new TopicPartition("orders", 1), new OffsetAndMetadata(87L));
consumer.commitSync(offsets);
```

In this example, offset `125` means the next read for partition 0 starts at position 125. Values must be derived from contiguously and successfully processed records, not by simply taking the highest completed offset if an earlier gap remains.

## 4. Handling Business Errors and Kafka Errors

Not every error should be retried in the same way:

| Error Category | Examples | Handling Approach |
|---|---|---|
| Transient errors | Database timeout, HTTP 503, broker temporarily unavailable | Bounded retries with backoff and jitter; avoid blocking the poll loop for too long |
| Data errors | Invalid schema, missing required field | Quarantine record, log root cause, and send to DLT if policy allows |
| Business errors | Invalid order state | Apply domain rules; may reject, quarantine, or await dependent event |
| Deserialization errors | Bytes cannot be decoded | Configure appropriate error handling so failures do not hide record visibility |
| Commit/rebalance errors | Commit fails because partition was revoked or group changed | Do not assume offsets were saved; reprocess safely when records are redelivered |

Retrying directly inside the poll loop with long `Thread.sleep()` calls can keep the consumer from polling within `max.poll.interval.ms`. For long retries, consider pausing partitions, handing work to a retry topic with backoff, or routing failed records to a dead-letter topic (DLT). When sending to a DLT, commit the source offset only after the DLT write is confirmed per chosen semantics; otherwise you risk losing the record on the source stream without a copy in the DLT.

Never swallow an exception and proceed to commit the whole batch. If one record was not processed yet the batch offset commits past it, that record will be skipped by the group.

## 5. Rebalance: Handing Off Partitions Safely

Kafka may rebalance when a new instance joins, an instance leaves the group, a consumer fails to poll on time, or metadata/partitions change. The consumer receives callbacks when partitions are revoked or assigned.

In a synchronously processing consumer, records from the previous batch have already been processed and committed before the next poll. When `onPartitionsRevoked()` runs, you can commit any final safe progress before handing over the partitions:

```java
ConsumerRebalanceListener rebalanceListener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        if (!partitions.isEmpty()) {
            try {
                consumer.commitSync();
            } catch (CommitFailedException e) {
                // Partition ownership may already be lost; uncommitted records will be re-read.
                logger.log(Level.WARNING, "Unable to commit before rebalance", e);
            }
        }
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        logger.info(() -> "Assigned partitions: " + partitions);
    }
};
```

Callbacks execute during `poll` on the consumer-owning thread. The example above assumes synchronous processing with no records still running on other workers. If processing in parallel, stop or drain workers for revoked partitions and commit only contiguously completed offsets. Never commit all offsets blindly while workers are still processing.

## 6. Building a Complete Java Application

The following example combines configuration, `subscribe`, `poll`, synchronous processing, manual commits, rebalance callbacks, and graceful shutdown. The single-owner-thread model keeps `KafkaConsumer` operations sequential; the shutdown hook only calls `wakeup()` to wake `poll`.

```java
import java.time.Duration;
import java.util.Collection;
import java.util.List;
import java.util.Properties;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.errors.CommitFailedException;
import org.apache.kafka.common.errors.WakeupException;
import org.apache.kafka.common.serialization.StringDeserializer;

public final class OrderConsumerApplication {
    private static final Logger LOGGER =
            Logger.getLogger(OrderConsumerApplication.class.getName());
    private static final String TOPIC = "orders";

    public static void main(String[] args) {
        Properties props = buildProperties();
        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
        AtomicBoolean running = new AtomicBoolean(true);
        CountDownLatch consumerStopped = new CountDownLatch(1);

        Thread shutdownHook = new Thread(() -> {
            running.set(false);
            try {
                consumer.wakeup();
            } catch (IllegalStateException ignored) {
                // Consumer was already closed while JVM started shutting down.
            }

            try {
                if (!consumerStopped.await(20, TimeUnit.SECONDS)) {
                    LOGGER.warning("Consumer did not stop within shutdown deadline");
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "kafka-consumer-shutdown");

        Runtime.getRuntime().addShutdownHook(shutdownHook);

        try {
            try (consumer) {
                consumer.subscribe(List.of(TOPIC), new ConsumerRebalanceListener() {
                    @Override
                    public void onPartitionsRevoked(
                            Collection<TopicPartition> partitions) {
                        if (!partitions.isEmpty()) {
                            try {
                                consumer.commitSync();
                            } catch (CommitFailedException e) {
                                LOGGER.log(Level.WARNING,
                                        "Commit failed before rebalance", e);
                            }
                        }
                    }

                    @Override
                    public void onPartitionsAssigned(
                            Collection<TopicPartition> partitions) {
                        LOGGER.info(() -> "Assigned: " + partitions);
                    }
                });

                try {
                    while (running.get()) {
                        ConsumerRecords<String, String> records =
                                consumer.poll(Duration.ofMillis(1000));

                        for (ConsumerRecord<String, String> record : records) {
                            processOrder(record);
                        }

                        if (!records.isEmpty()) {
                            consumer.commitSync();
                        }
                    }
                } catch (WakeupException e) {
                    if (running.get()) {
                        throw e;
                    }
                    // Shutdown hook called wakeup() to terminate the poll loop.
                }
            }
        } finally {
            running.set(false);
            consumerStopped.countDown();
        }
    }

    private static Properties buildProperties() {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG,
                "order-projection-v1");
        props.put(ConsumerConfig.CLIENT_ID_CONFIG,
                "order-projection-instance-1");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
        props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, "200");
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, "300000");
        return props;
    }

    private static void processOrder(ConsumerRecord<String, String> record) {
        LOGGER.info(() -> String.format(
                "Processing topic=%s partition=%d offset=%d key=%s value=%s",
                record.topic(), record.partition(), record.offset(),
                record.key(), record.value()));

        // Replace with real business logic; operation must be idempotent by event/order ID.
    }
}
```

The example assumes Java 17 or later to use `List.of()` and `try-with-resources` with an already-declared variable. Add appropriate logging/collection imports if splitting the code into multiple classes. `processOrder()` is only a placeholder; in a real application, business exceptions must be handled via retry/DLT or by stopping the poll loop so uncommitted records can be read again.

The shutdown hook sets the stop flag and calls `wakeup()`; it does not call `poll()`, `commitSync()`, or `close()` from another thread. The main thread exits the loop and the `try-with-resources` block closes the consumer. The hook waits with a timeout so the JVM gives the consumer time to close. If the handler does not finish before the deadline, the process manager may forcefully kill the process; uncommitted records may then be redelivered.

## 7. Parallel Processing Limits

`KafkaConsumer` is not thread-safe. Never let multiple threads concurrently call `poll()`, `commitSync()`, `subscribe()`, or `close()` on a single instance. If parallel processing is needed, two common directions exist:

**Multiple consumer instances in the same group.** Each instance has its own thread and Kafka distributes partitions among them. Useful parallelism is capped by the number of assigned partitions.

**One consumer and a worker pool.** The consumer thread polls and hands records to workers. When using this model, manage completed offsets per partition, preserve key ordering if required, pause/resume partitions when queues fill, and stop workers before partitions are revoked. Never commit a later record's offset if an earlier record in the same partition is still unfinished.

With a worker pool, `max.poll.interval.ms` is only part of the picture. The consumer thread must still poll regularly, and the worker queue must be bounded to exert backpressure rather than accumulating unboundedly on the heap.

## 8. Integrating with Spring Kafka

In Spring Boot applications, `ConcurrentMessageListenerContainer` typically manages `KafkaConsumer` instead of writing a manual poll loop. Spring coordinates lifecycle, rebalance callbacks, error handlers, and commits according to the acknowledgement mode.

Example configuration:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-projection-v1
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    listener:
      ack-mode: record
      concurrency: 3
```

Listener example:

```java
@Component
public class OrderEventListener {
    @KafkaListener(topics = "orders", groupId = "order-projection-v1")
    public void onMessage(ConsumerRecord<String, String> record) {
        processOrder(record);
    }
}
```

`concurrency` creates the configured number of consumer/container workers for the listener; partition count caps how many consumers can receive partitions in the same group. With `ack-mode: record`, the container commits per record after the listener completes successfully according to container semantics. If the listener throws an exception, the error handler decides whether to retry, recover, or route to a DLT per configuration.

When using Spring, do not grab the internal consumer and call `close()`. Stop work ingestion sources and let the `ApplicationContext`/container manage lifecycle. The application's graceful shutdown timeout must be long enough for listeners to stop and finish in-flight records.

## 9. Monitoring Consumers in Production

A consumer may be running yet still fail SLAs if lag grows or processing slows down. Monitor at least these metric groups:

| Metric | Question to Answer |
|---|---|
| Consumer lag by group/partition | Is the consumer keeping up with producer speed? |
| Records consumed rate | How many records per second is the consumer processing? |
| Processing latency p95/p99 | How long does business logic take per record/batch? |
| Poll interval and poll idle | Is the consumer polling steadily with enough processing headroom? |
| Rebalance count/duration | Is the group experiencing churn or frequent partition reassignments? |
| Commit latency/failure | Are offsets being persisted reliably? |
| Retry/DLT rate | Is a category of errors repeating or stalling the stream? |
| JVM heap/GC and worker queue depth | Is the consumer experiencing memory pressure or backpressure? |

Logs should include `group.id`, `client.id`, topic, partition, offset, and event ID for traceability. Do not log full sensitive payloads. When lag grows, inspect input rate, processing latency, partition assignments, downstream databases/APIs, and rebalances before merely scaling up consumers.

## 10. Decisions to Finalize Before Production

| Decision | Design Question |
|---|---|
| Delivery semantics | Accept at-least-once or require Kafka transaction coordination? |
| Offsets | Auto commit or manual commit after processing? |
| Idempotency | How to prevent duplicate side effects when records are replayed? |
| Retries | In-place retry, partition pause, retry topic, or DLT? |
| Ordering | Is key/partition ordering needed? Is parallel processing allowed within a partition? |
| Rebalance | What happens to workers and offsets when partitions are revoked? |
| Shutdown | How long is the grace period and how are remaining queued items handled? |
| Security | What are TLS/SASL, principal, and topic/group ACLs? |
| Capacity | Are partition count, `max.poll.records`, concurrency, and downstream capacity aligned? |
| Recovery | How are replays, offset resets, and post-incident reconciliation performed? |

No single consumer configuration fits every service. Choose delivery semantics and error policies first, then tune batching, concurrency, timeouts, and fetch settings based on actual load.

## 11. Common Implementation Mistakes

- **Committing before processing:** risks skipping records if the application fails after committing.
- **Committing the whole batch when one record fails:** offsets advance past unprocessed records and lose replay opportunities.
- **Taking too long per batch:** exceeds `max.poll.interval.ms`, causing rebalances and duplicate processing.
- **Sharing `KafkaConsumer` across multiple threads:** causes race conditions and corrupted client state.
- **Retrying with long sleeps in the poll loop:** prevents polling and disrupts group membership.
- **Closing consumer from the shutdown hook thread:** violates single-thread ownership; use `wakeup()` to wake polling.
- **Unbounded worker queues:** heap grows uncontrollably when downstream slows down.
- **Non-idempotent processing:** replayed records produce duplicate side effects.
- **Not monitoring lag and rebalances:** service stays alive yet fails to finish work within SLA.

## 12. Pre-Deployment Checklist

- [ ] Bootstrap, group ID, client ID, deserializers, and security settings are managed.
- [ ] Manual commits occur only after records/batches finish successfully.
- [ ] Side effects are idempotent or reconciled on replay.
- [ ] Poll interval accommodates controlled maximum processing duration.
- [ ] Consumer is owned by a single thread; shutdown uses `wakeup()`.
- [ ] Rebalance callbacks hand off partitions and commit offsets safely.
- [ ] Retries are bounded; poison records have quarantine/DLT policies.
- [ ] Worker queues are bounded if processing asynchronously.
- [ ] Graceful shutdown has a deadline and does not close the consumer while workers still use it.
- [ ] Spring listener containers have their lifecycles managed by the framework.
- [ ] Dashboards/alerts exist for lag, processing latency, rebalances, commits, and DLT.
- [ ] Tested broker unavailability, handler exceptions, rebalances, and SIGTERM in staging/testing.

A complete Java consumer is a service with clear responsibilities from client creation to client shutdown. When properly configured, polling steadily, processing before committing, handing off partitions safely, and stopping via `wakeup()` and `close()` on the consumer-owning thread, the application can recover from failures and operate reliably. Retry mechanisms, DLTs, parallel processing, and Spring Kafka all build upon this lifecycle foundation.
