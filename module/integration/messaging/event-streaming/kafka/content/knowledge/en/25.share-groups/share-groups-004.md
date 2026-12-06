# KafkaShareConsumer and the Record Consumption Loop

## Objectives

Kafka Share Groups allow multiple consumers to share the work of processing a topic's records. Unlike traditional consumer groups, members in a share group can concurrently receive records from the same partition; the broker temporarily locks each record handed to a member and waits for an acknowledgement to know whether the record finished processing, needs redelivery, or was rejected.

In Java, the primary client for joining a share group is **KafkaShareConsumer**. The application subscribes to topics using **subscribe()**, calls **poll()** in a consumption loop, processes records, and confirms outcomes using implicit or explicit acknowledgement.

This lesson focuses on the poll loop, the acquisition lock mechanism, per-record acknowledgement, retries, liveness, and operating share groups.

After this lesson, you will be able to:

- Explain how `KafkaShareConsumer` joins a share group and receives records.
- Distinguish share groups from traditional consumer groups.
- Write a poll loop and close the consumer safely.
- Choose between implicit and explicit acknowledgement.
- Use `ACCEPT`, `RELEASE`, and `REJECT` properly according to processing outcomes.
- Understand acquisition locks, delivery counts, and processing time limits.
- Inspect share groups via CLI and monitor errors in production.

## 1. KafkaShareConsumer in the Share Groups Architecture

A Kafka Share Group is a group of consumers sharing the work of reading records. All instances with the same **group.id** join the same share group. When multiple consumers in the group subscribe to the same topic, Kafka can deliver records from the same partition to different members.

This differs from traditional consumer groups:

| Criterion | Consumer group | Share group |
|---|---|---|
| Partition distribution | A partition is assigned to at most one consumer member at a time | Multiple members can concurrently process records from a single partition |
| Coordination unit | Partition assignment and committed offset | Record acquisition and acknowledgement |
| Consumers vs. partitions | Excess consumers may receive no partitions | Consumers can outnumber partitions |
| Error handling | Usually retries by offset or moves to a DLT in application code | Has `ACCEPT`, `RELEASE`, `REJECT`, and acquisition locks |
| Ordering | Can maintain processing order within a partition when processed sequentially | Does not guarantee processing completion order across members |
| Use case | Stream processing requiring order and state per partition | Independent per-record tasks, queue-like workloads |

For example, a topic has 3 partitions but there are 8 image-processing workers. With a traditional consumer group, at most 3 consumers receive partitions at any given time. With a share group, multiple workers can concurrently receive records from those partitions, utilizing workers when each record is an independent task.

A share group does not turn Kafka into a simple queue. Records remain in the topic log with their partitions and offsets; the broker manages acquisition/acknowledgement state separately for the share group. One topic can be read independently by multiple share groups and multiple consumer groups.

### 1.1. Role of KafkaShareConsumer

`KafkaShareConsumer` resides in the package:

~~~java
org.apache.kafka.clients.consumer.KafkaShareConsumer
~~~

The client provides these primary operations:

| API | Role |
|---|---|
| Constructor | Creates a consumer from `Properties` or a configuration `Map` |
| `subscribe(topics)` | Subscribes to the list of topics to receive |
| `poll(timeout)` | Joins the group and fetches records acquired by the broker |
| `acknowledge(record, type)` | Confirms the processing result of a record in explicit mode |
| `commitSync()` | Sends pending acknowledgements to Kafka and waits for the result |
| `commitAsync()` | Sends acknowledgements asynchronously |
| `close()` | Commits pending acknowledgements per mode semantics, releases remaining records, and leaves the group |
| `wakeup()` | Wakes up a blocking `poll` for shutdown from another thread |

`KafkaShareConsumer` is not `KafkaConsumer` with a different name. It implements the share group protocol and uses acknowledgements instead of the sequential offset management familiar from consumer groups.

### 1.2. Key Version Milestones

Share Groups were introduced via KIP-932:

- Apache Kafka 4.1 provides Share Groups in preview, disabled by default. The cluster feature level must be upgraded to `share.version=1` for evaluation.
- Apache Kafka 4.2 elevates Share Groups to production-ready status.
- Apache Kafka 4.4 adds capabilities such as renewal acknowledgement and dead-letter queues for Share Groups when the cluster enables `share.version=2`.

Both client API and broker must support the features used by the application. A newer client connecting to an older broker may receive `UnsupportedVersionException` if calling an API not yet supported by the broker. Always check the release notes and API reference of the exact deployed version.

With Kafka 4.1, the preview feature can be enabled with:

~~~bash
bin/kafka-features.sh --bootstrap-server localhost:9092 upgrade --feature share.version=1
~~~

Do not run feature upgrade commands in production merely to test code. This is a cluster-wide feature-level change; check compatibility, upgrade procedures, and operational plans before executing.

## 2. Record Consumption Lifecycle

A share consumer typically follows this cycle:

1. Create `KafkaShareConsumer` with bootstrap servers, group ID, and deserializers.
2. Call `subscribe()` with the topics to read.
3. Call `poll()` to join the share group and receive records.
4. Process records according to business logic.
5. Confirm processing outcomes via acknowledgement.
6. Commit acknowledgements or let the next poll commit depending on the mode.
7. Repeat until application shutdown.

~~~mermaid
flowchart TD
    A[Create KafkaShareConsumer] --> B[subscribe topics]
    B --> C[poll]
    C --> D{Records available?}
    D -->|No| C
    D -->|Yes| E[Process each record]
    E --> F{Outcome}
    F -->|Success| G[ACCEPT]
    F -->|Temporary error| H[RELEASE]
    F -->|Permanent error| I[REJECT]
    G --> J[Commit acknowledgements]
    H --> J
    I --> J
    J --> C
~~~

The key difference is that the broker delivers a record to only one member while that record holds an acquisition lock. If the member finishes and sends `ACCEPT`, the record is confirmed successful. If it sends `RELEASE` or the lock expires, the record can be redelivered to another member.

## 3. Configuring KafkaShareConsumer

Basic configuration example:

~~~java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "image-processing-share");
props.put("key.deserializer",
        "org.apache.kafka.common.serialization.StringDeserializer");
props.put("value.deserializer",
        "org.apache.kafka.common.serialization.StringDeserializer");
~~~

Key properties:

| Property | Meaning |
|---|---|
| `bootstrap.servers` | Broker addresses for client bootstrap |
| `group.id` | Share group identifier; consumers with the same value share work |
| `key.deserializer` | Deserializes the key |
| `value.deserializer` | Deserializes the value |
| `share.acknowledgement.mode` | `implicit` or `explicit` |
| `share.acquire.mode` | Choose `batch_optimized` or `record_limit` in supported versions |
| `max.poll.records` | Maximum records under acquire mode `record_limit` |
| `max.poll.interval.ms` | Maximum time between `poll` calls |
| `share.auto.offset.reset` | Initial share-partition position when the group has no progress yet: `latest` (default), `earliest`, or `by_duration` |

The consumer must always be closed with `close()`. `try-with-resources` can be used to guarantee `close` is called when exiting the loop or on exception.

### 3.1. group.id Is the Share Group ID

Two consumers with the same `group.id` join the same share group. A consumer with a different `group.id` creates an independent group and receives its own copy of the topic's work.

Example:

~~~text
image-processing-share
    ├── consumer-instance-1
    ├── consumer-instance-2
    └── consumer-instance-3

fraud-detection-share
    ├── consumer-instance-4
    └── consumer-instance-5
~~~

Both share groups can read the input topic, but each group manages delivery state independently. Do not use the same group ID for two unrelated workloads, as they would accidentally split records.

### 3.2. Acquisition Lock

When `poll` returns records, the broker places an acquisition lock on each record. While the lock remains active, the record is not delivered to another member. By default, the lock duration is 30 seconds; groups can adjust it via **share.record.lock.duration.ms**, within broker-allowed bounds.

If the consumer sends:

- `ACCEPT`: confirms the record was processed successfully.
- `RELEASE`: returns the record so it can be redelivered.
- `REJECT`: confirms the record cannot be processed and requests no redelivery.
- No acknowledgement sent: the broker automatically releases the lock upon expiration.

The broker also limits the number of acquired records per topic-partition within a share group. When that limit is reached, `poll` may temporarily receive no more records for that partition until some acquisitions are released.

An acquisition lock is not a distributed lock to protect external side effects. If processing exceeds the lock duration, the record can be delivered to another consumer while the old worker is still running. Therefore, set appropriate processing times, use idempotency, and only use renewal when genuinely necessary.

## 4. Basic Poll Loop with Implicit Acknowledgement

If `share.acknowledgement.mode` is not configured, the share consumer uses implicit acknowledgement.

In this mode:

- Calling the next `poll()` implicitly acknowledges records returned from the previous poll and sends acknowledgements asynchronously.
- Calling `commitSync()` or `commitAsync()` implicitly acknowledges all records from the most recent poll.
- Calling `close()` releases any remaining acquired records that have not yet been acknowledged.

Example:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;

public class ImplicitShareConsumerExample {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("group.id", "image-processing-share");
        props.put("key.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        props.put("value.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");

        try (KafkaShareConsumer<String, String> consumer =
                     new KafkaShareConsumer<>(props)) {
            consumer.subscribe(List.of("images-to-process"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(1000));

                for (ConsumerRecord<String, String> record : records) {
                    processImage(record.key(), record.value());
                }
            }
        }
    }

    private static void processImage(String imageId, String payload) {
        // Business processing.
    }
}
~~~

This example fits when the entire batch is treated as successful together. It is unsuitable if the application needs to decide `ACCEPT`, `RELEASE`, or `REJECT` individually per record.

### 4.1. Risks of Implicit Acknowledgement

Suppose a poll returns 10 records. 8 records succeed, and the 9th encounters a temporary error. If the application catches the exception, logs it, and calls the next poll, all records from the previous poll are implicitly acknowledged as successfully processed.

This can forfeit the retry opportunity for the 9th record. If the application needs per-record error handling, choose explicit acknowledgement.

Implicit mode can also fit batches where the application retries the entire batch with its own logic. However, understand that Kafka does not automatically know which records in the batch succeeded.

## 5. Explicit Acknowledgement Per Record

To confirm each record individually, configure:

~~~java
props.put("share.acknowledgement.mode", "explicit");
~~~

In explicit mode:

1. Every record from `poll` must be acknowledged with `acknowledge(record, type)`.
2. All received records must be acknowledged before calling the next `poll`.
3. Calling `poll` while unacknowledged records remain causes the client to throw `IllegalStateException`.
4. `acknowledge()` only updates local state within the consumer.
5. `commitSync()`, `commitAsync()`, or the next `poll` sends the acknowledgements to Kafka.

### 5.1. Three Main Acknowledgement Types

| AcknowledgeType | Meaning | When to use |
|---|---|---|
| `ACCEPT` | Processing succeeded | Record created business side effects successfully |
| `RELEASE` | Processing did not succeed; allow redelivery | Transient errors like timeout, dependency unavailable, or rate limit |
| `REJECT` | Record cannot be processed; do not redeliver | Permanently invalid payload, contract violation, or non-retryable business error |

Do not use `REJECT` for every exception. If the database is temporarily unavailable, `REJECT` removes the chance to redeliver the record. Conversely, indefinitely calling `RELEASE` on an invalid payload can create an error loop; a delivery limit and dead-letter strategy are required.

### 5.2. Explicit Acknowledgement Loop

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;

public class ExplicitShareConsumerExample {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put("bootstrap.servers", "localhost:9092");
        props.put("group.id", "payment-command-share");
        props.put("key.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        props.put("value.deserializer",
                "org.apache.kafka.common.serialization.StringDeserializer");
        props.put("share.acknowledgement.mode", "explicit");

        try (KafkaShareConsumer<String, String> consumer =
                     new KafkaShareConsumer<>(props)) {
            consumer.subscribe(List.of("payment-commands"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(1000));

                for (ConsumerRecord<String, String> record : records) {
                    try {
                        processPayment(record.key(), record.value());
                        consumer.acknowledge(record, AcknowledgeType.ACCEPT);
                    } catch (TransientProcessingException ex) {
                        consumer.acknowledge(record, AcknowledgeType.RELEASE);
                    } catch (InvalidPaymentCommandException ex) {
                        consumer.acknowledge(record, AcknowledgeType.REJECT);
                    }
                }

                var commitResults = consumer.commitSync();
                commitResults.forEach((partition, error) ->
                        error.ifPresent(ex ->
                                System.err.println(
                                        "Acknowledgement commit failed for "
                                                + partition + ": " + ex)));
            }
        }
    }

    private static void processPayment(String key, String command) {
        // Business processing.
    }
}
~~~

This is an illustrative skeleton. In a real application, define domain-specific exceptions and handle unexpected errors as well. If you cannot determine whether a record already created side effects, an idempotency key is needed before retrying.

### 5.3. Why Must Acknowledgements Be Committed?

Calling `acknowledge(record, ACCEPT)` does not mean the broker has persisted the result. It only updates the acknowledgement state inside the client. `commitSync()` sends that state to Kafka and waits for the result.

If the commit fails or its outcome is unknown due to a lost connection, the record may be redelivered. Therefore, business side effects must be idempotent. Do not rely on calling `acknowledge` once to conclude the record will definitely never appear again.

`commitSync()` returns results per topic-partition. Each entry may contain an exception if acknowledgement for that partition failed. Production applications must inspect the results, emit metrics, and have a recovery strategy; never ignore the result map.

## 6. Error Handling and Retries

Share groups clearly distinguish temporary errors from permanent errors.

### 6.1. Temporary Errors

Examples:

- Database under maintenance.
- Downstream API returns HTTP 429 or 503.
- Network timeout.
- Dependent service not yet ready.

Handling approach:

1. Log the event ID, topic, partition, offset, and cause.
2. Call `RELEASE` so the record can be redelivered.
3. Use retry/backoff at the business layer if needed, while staying within a reasonable acquisition lock.
4. Monitor delivery counts to spot repeatedly failing records.

### 6.2. Permanent Errors

Examples:

- Payload does not conform to schema.
- Missing required fields.
- Unsupported event type.
- Command violates business rules that retrying cannot fix.

Handling approach:

1. Record the error and the record's metadata.
2. Route the record into a dead-letter workflow if configuration supports it.
3. Only `REJECT` after ensuring the failed record has been stored/observed per operational requirements.

### 6.3. Delivery Count

The share group counts how many times a record is delivered. In Kafka 4.1, the broker config **group.share.delivery.count.limit** defaults to 5 attempts and is bounded by broker-supported ranges. From Kafka 4.3 onward, the corresponding group config is **share.delivery.count.limit**; the default in Kafka 4.4 remains 5 attempts.

`ConsumerRecord` provides **deliveryCount()** as an `Optional<Short>` when this information is available:

~~~java
record.deliveryCount().ifPresent(count ->
        metrics.recordDeliveryAttempt(record.topic(), count));
~~~

Delivery count helps identify records that are redelivered repeatedly. Not every `ConsumerRecord` carries a delivery count; handle the empty `Optional` case.

### 6.4. Dead-Letter Queue

Kafka 4.1/4.2 should not be assumed to automatically include a built-in DLQ for every share group. Applications can publish failed records to a separate topic themselves and then `REJECT` the original record, but must handle idempotency between writing the DLQ and acknowledging.

Kafka 4.4 supports DLQs for share groups when the `share.version` feature is upgraded to 2. Relevant dynamic configs include:

- `errors.deadletterqueue.topic.name`: name of the DLQ topic.
- `errors.deadletterqueue.auto.create.topics.enable`: whether to auto-create the DLQ topic.
- `errors.deadletterqueue.group.enable`: enables DLQ config on the target topic when not auto-created.
- `errors.deadletterqueue.topic.name.prefix`: allowed prefix for DLQ topics.
- `errors.deadletterqueue.copy.record.enable`: whether to copy the original payload into the DLQ record or only metadata.

In Kafka 4.4, records that are `REJECTED` or `RELEASED` beyond the delivery count can qualify for the DLQ when the feature/configs are enabled. A DLQ does not replace designing a data-repair and replay process.

If `errors.deadletterqueue.topic.name` is left blank, the group has no DLQ topic. By default, DLQ records only contain source metadata; copying the original payload requires enabling `errors.deadletterqueue.copy.record.enable`. When auto-create is disabled, you must create the topic and set dynamic config `errors.deadletterqueue.group.enable=true` on the target topic according to the guide for your exact Kafka version.

## 7. Acquisition Locks and Processing Duration

The acquisition lock defaults to 30 seconds. Once expired, the broker can deliver the record to another consumer if it has not been successfully acknowledged.

Example:

1. Consumer A receives the record at 10:00:00.
2. A calls an external API and hangs.
3. The lock expires at 10:00:30.
4. Consumer B can receive the record again.
5. A continues processing and may produce side effects after B has already started.

This creates a risk of concurrent processing. Therefore:

- Design idempotent business handlers.
- Set downstream API timeouts smaller than the acquisition lock when possible.
- Choose a batch size aligned with processing time.
- Do not hold acquired records while waiting on unbounded work.
- Monitor p95/p99 processing time relative to lock duration.

### 7.1. Configuring Lock Duration

Groups can adjust:

~~~properties
share.record.lock.duration.ms=30000
~~~

The broker caps the maximum value via **group.share.max.record.lock.duration.ms**. The actual value must stay within broker limits. Increasing lock duration allows longer processing, but holds onto records longer when a consumer crashes, delaying redelivery.

### 7.2. Renewal Acknowledgement in Kafka 4.4

Kafka 4.4 adds **AcknowledgeType.RENEW**. When processing takes longer than the acquisition lock, an application using explicit acknowledgement continues calling `poll` regularly and sends `RENEW` for the still-processing record to extend its acquisition lock.

The group config **share.renew.acknowledge.enable** controls this capability and is enabled by default in Kafka 4.4.

This is an advanced technique:

- Use only when processing time genuinely exceeds the lock duration.
- Must poll regularly to maintain liveness and renewals.
- Must monitor acknowledgement commit results.
- Renewal can slow record delivery progress for other members.
- If partition leadership changes or the connection to the leader drops, the current delivery attempt may end.

`RENEW` is not present in the Kafka 4.1 API; check client/broker versions before using.

Only use `RENEW` when processing time may genuinely exceed the lock duration. For tasks that complete quickly, `ACCEPT`/`RELEASE`/`REJECT` are simpler and reduce how long records are held.

## 8. Batching and max.poll.records

Share consumers are optimized to receive records in batches. In Kafka 4.4, **share.acquire.mode** has two modes:

| Mode | Behavior |
|---|---|
| `batch_optimized` | Default; aligns with batch boundaries, returned records may exceed `max.poll.records`, and the client may prefetch |
| `record_limit` | Caps returned records per poll at `max.poll.records` and does not prefetch; throughput may be lower in exchange |

Example batch-control configuration:

~~~properties
share.acquire.mode=record_limit
max.poll.records=50
share.acknowledgement.mode=explicit
~~~

Choose `record_limit` if each record takes a long time to process or you need tight control over how many records are held. Choose `batch_optimized` if processing is fast and you want batch throughput. The `share.acquire.mode` feature depends on client version; do not assume Kafka 4.1 has the same behavior as Kafka 4.4.

## 9. Poll Loop and Liveness

A share consumer must keep calling `poll` to maintain membership. The client sends periodic heartbeats in the background, but if the time between two `poll` calls exceeds **max.poll.interval.ms**, the consumer may proactively leave the group.

Faulty example:

~~~java
while (true) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofSeconds(1));

    // Processing for 20 minutes on the same thread.
    processAll(records);
}
~~~

If `processAll` takes too long, the application may exceed `max.poll.interval.ms`. Additionally, record acquisition locks may expire before processing completes.

Proper design:

- Limit the number of records per poll.
- Bound the processing time of a batch.
- Use explicit acknowledgement when individual records have different outcomes.
- If concurrent processing is needed, only offload business work to a worker pool with a bounded queue; the poll loop must keep running and acknowledgements must be coordinated safely.
- Do not call `KafkaShareConsumer` from multiple threads simultaneously because the client is not thread-safe.

### 9.1. Consumer Is Not Thread-Safe

Only a single thread owns `KafkaShareConsumer` and performs `subscribe`, `poll`, `acknowledge`, `commit`, and `close`. If shutting down from another thread, calling `wakeup()` is the safe supported operation to interrupt a waiting `poll`.

Do not share one `KafkaShareConsumer` instance across multiple worker threads. If high concurrency is needed, typically create multiple consumer instances with the same `group.id` and let the broker share records.

### 9.2. Safe Shutdown

When the application stops:

1. Stop accepting new work according to the application's coordination mechanism.
2. Finish or stop processing in-flight records within a deadline.
3. Send appropriate acknowledgements for processed records.
4. Commit acknowledgements.
5. Call `close()` to leave the group and release resources.

On an abrupt shutdown, acquisition locks expire and records can be redelivered. Consumer handlers must be idempotent so the next delivery does not create duplicate side effects.

## 10. Complete Record Consumption Loop

A production poll loop should include these parts:

- Subscribe to topics.
- Poll periodically.
- Inspect record metadata.
- Process each record.
- Choose `ACCEPT`, `RELEASE`, or `REJECT`.
- Commit acknowledgements and inspect results.
- Monitor errors and handle shutdown.

The example below uses explicit mode:

~~~java
import java.time.Duration;
import java.util.List;

import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.errors.WakeupException;

public final class ShareConsumerRunner implements Runnable {

    private final KafkaShareConsumer<String, String> consumer;
    private volatile boolean stopping;

    public ShareConsumerRunner(KafkaShareConsumer<String, String> consumer) {
        this.consumer = consumer;
    }

    @Override
    public void run() {
        try {
            consumer.subscribe(List.of("orders-to-enrich"));

            while (!stopping) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofMillis(1000));

                for (ConsumerRecord<String, String> record : records) {
                    try {
                        enrichOrder(record.key(), record.value());
                        consumer.acknowledge(record, AcknowledgeType.ACCEPT);
                    } catch (TemporaryDependencyException ex) {
                        consumer.acknowledge(record, AcknowledgeType.RELEASE);
                    } catch (InvalidOrderEventException ex) {
                        writeApplicationDlq(record, ex);
                        consumer.acknowledge(record, AcknowledgeType.REJECT);
                    }
                }

                var results = consumer.commitSync();
                results.forEach((partition, error) ->
                        error.ifPresent(ex ->
                                reportCommitFailure(partition, ex)));
            }
        } catch (WakeupException ex) {
            if (!stopping) {
                throw ex;
            }
        } finally {
            consumer.close();
        }
    }

    public void shutdown() {
        stopping = true;
        consumer.wakeup();
    }

    private void enrichOrder(String key, String value) {
        // Business logic.
    }

    private void writeApplicationDlq(
            ConsumerRecord<String, String> record,
            Exception error) {
        // Publish to a durable DLQ and wait for its acknowledgement.
    }

    private void reportCommitFailure(Object partition, Exception error) {
        // Log and emit metrics.
    }
}
~~~

This is an illustrative skeleton; when using `writeApplicationDlq()`, only `REJECT` the original record after publishing to the DLQ succeeds. If publishing to the DLQ fails, `RELEASE` so it can be retried. Publishing to the DLQ also requires idempotency because the producer may succeed in sending while the application misses the acknowledgement.

In production, handle `WakeupException` separately: ignore it when `stopping=true` and rethrow when it is an unexpected error. Also ensure `close` only runs after the poll loop finishes, avoiding closing the consumer concurrently with other operations.

## 11. Ordering and Concurrent Processing

Share groups optimize work sharing, not strict ordering.

Kafka guarantees that records returned in a single `ConsumerRecords` batch for the same topic-partition appear in ascending offset order. However, multiple members can process different records within the same partition; processing times and acknowledgements may complete in different orders.

Example:

| Offset | Consumer | Processing time | Completed |
|---:|---|---:|---|
| 100 | A | 8 seconds | 10:00:08 |
| 101 | B | 1 second | 10:00:01 |
| 102 | C | 3 seconds | 10:00:03 |

Consumer B can finish offset 101 before A finishes offset 100. If events represent sequential state transitions of the same order, this can cause business errors.

Share groups fit independent records such as image processing, sending notifications, checking files, or running tasks retryable individually. If events must be processed in key order, traditional consumer groups are usually the better choice.

If you still need a share group, the application must add sequence/version checks, idempotency, and domain-level ordering control. That approach increases complexity and requires thorough testing.

## 12. Transactional Records

Share groups have a group-level isolation level configuration:

| Value | Behavior |
|---|---|
| `read_uncommitted` | Receives transactional records whether committed or aborted, along with non-transactional records |
| `read_committed` | Receives only non-transactional records and committed transactional records; progress is bounded by the last stable offset |

In Kafka 4.1, `read_committed` was not yet supported for share groups. Kafka 4.4 supports configuring `group.share.isolation.level` with `read_committed` or `read_uncommitted`.

If a share group uses `read_committed`, an open transaction can hold back the last stable offset and block reading progress past that transaction. The isolation level configuration applies to the entire share group, not a single consumer member.

## 13. Managing Share Groups via CLI

Kafka provides the **kafka-share-groups.sh** tool to inspect and manage share groups.

When experimenting on Kafka 4.1, enable the feature via `share.version=1`. With Kafka 4.4, DLQ for share groups requires upgrading `share.version` to 2 and configuring the corresponding DLQ settings.

List share groups:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --list
~~~

View offsets/state of a group:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --describe --group image-processing-share
~~~

View members:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --describe --group image-processing-share --members
~~~

View overall state:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --describe --group image-processing-share --state
~~~

Delete offsets of a topic in a share group:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --delete-offsets --group image-processing-share --topic images-to-process
~~~

Delete a share group:

~~~bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --delete --group image-processing-share
~~~

Only a share group with no active members can be deleted. The Admin client requires `DESCRIBE` permission on topics used by the group. Deleting a share group or offsets is an administrative operation affecting record delivery progress; confirm workloads have stopped and have a plan for remaining records.

## 14. Security and Operations

`KafkaShareConsumer` requires permissions:

- `READ` on subscribed topics.
- Appropriate group permission to join the share group.
- `DESCRIBE` on topics if administrative tools need to inspect metadata.

Do not grant broad permissions to all consumers. Separate principals by service and share group, use TLS/SASL per cluster policy, and manage secrets through a secret store.

In a KRaft cluster, the share group coordinator manages share group state. Kafka uses the internal topic **__share_group_state** to store state. Do not manually delete or modify this internal topic. In a single-broker lab environment, verify the replication factor/min ISR of the share coordinator state topic before enabling share groups; production should design replication appropriate to broker count and availability requirements.

For a single-broker lab, the Kafka 4.2 upgrade guide notes setting these two broker configs to 1 before starting to use share groups:

~~~properties
share.coordinator.state.topic.replication.factor=1
share.coordinator.state.topic.min.isr=1
~~~

Only use these values for a single-broker lab. Production requires a replication factor and min ISR suited to the cluster.

## 15. Monitoring and Troubleshooting

Monitor:

| Category | Metrics to observe | Meaning |
|---|---|---|
| Consumer | Poll rate, poll latency, processing latency | Liveness and throughput |
| Acknowledgement | `ACCEPT`/`RELEASE`/`REJECT` counts, commit failures | Processing outcomes and retries |
| Delivery | Delivery count distribution, lock expiry | Records redelivered repeatedly |
| Group | Member count, group state, active share sessions | Share group health |
| Broker | Share coordinator errors, state topic availability | Ability to manage acquisition/acks |
| Topic | Produce rate, partition throughput, retention | Load and record retention capacity |
| Business | Success rate, permanent failures, duplicate side effects | Actual business outcomes |

### 15.1. Poll Repeatedly Returns Empty

Check:

1. Has the consumer subscribed to the right topic?
2. Does the topic have new records and is the offset reset policy appropriate?
3. Has the `share.version` feature been enabled on the broker?
4. Does the principal have `READ` and group permissions?
5. Is the share group in a valid state?
6. Are too many records currently acquired on the partition, causing the broker to temporarily pause delivering more?

### 15.2. IllegalStateException on Poll

In explicit mode, this error typically occurs when the application calls the next `poll` while records from the previous poll remain unacknowledged. Ensure every record receives `ACCEPT`, `RELEASE`, or `REJECT` before the next poll.

### 15.3. Records Repeatedly Redelivered

Check:

- Does business processing exceed the acquisition lock duration?
- Is the application calling `RELEASE` too frequently?
- Are downstream dependencies timing out or rate limiting?
- Is the delivery count hitting the limit?
- Are acknowledgement commits failing?
- Is the consumer crashing after side effects but before committing acknowledgements?

Remedies may include increasing timeouts appropriately, shrinking batch sizes, improving downstream dependencies, adding idempotency, and configuring a DLQ.

### 15.4. Consumer Leaves the Group

Check `max.poll.interval.ms`, batch processing time, and heartbeat/session timeouts. Ensure `poll` is called regularly and never block the consumer thread with long tasks.

### 15.5. Duplicate Side Effects

Share groups allow records to be redelivered upon lock expiration, `RELEASE`, consumer crashes, or failed acknowledgement commits. Use an event ID/business key to deduplicate at the target system. Do not treat `ACCEPT` as a guarantee that side effects happened exactly once end-to-end.

## 16. When to Use Share Groups?

| Need | Recommendation |
|---|---|
| Each record is an independent task | Share group |
| Multiple workers need to share the same partition | Share group |
| Consumers have uneven processing times | Share group, with appropriate locks/retries |
| Need per-record `ACCEPT`/`RELEASE`/`REJECT` | Share group |
| Need strict ordering by partition/key | Consumer group |
| Stateful stream processing in offset order | Consumer group or Kafka Streams |
| Want to scale workers beyond partition count | Share group |
| Need individual retries per record | Share group |

Share groups suit queue-like workloads, while consumer groups suit ordered stream processing. The choice must be based on business semantics, not merely on the number of consumers to run.

## 17. Practice Labs and Self-Check

### Lab A — Basic Poll Loop

1. Prepare a Kafka cluster supporting Share Groups.
2. Enable the `share.version` feature according to the broker version in the lab environment.
3. Create topic `images-to-process` and produce some records.
4. Write a `KafkaShareConsumer` with `group.id` `image-processing-share`.
5. Subscribe to the topic and call `poll` in a loop.
6. Run two consumers with the same `group.id` and observe records being shared.
7. Compare against two traditional consumer groups.

### Lab B — Explicit Acknowledgement

1. Configure `share.acknowledgement.mode=explicit`.
2. Process records successfully and call `ACCEPT`.
3. Deliberately induce a temporary error and call `RELEASE`.
4. Send a permanently invalid payload and call `REJECT`.
5. Call `commitSync` and inspect results per topic-partition.
6. Try calling `poll` with unacknowledged records remaining and observe `IllegalStateException`.

### Lab C — Acquisition Locks and Retries

1. Configure a short lock duration in the lab cluster.
2. Deliberately make a consumer process longer than the lock duration.
3. Run a second consumer in the same share group.
4. Observe that records can be redelivered when locks expire.
5. Add an idempotency key to the business handler.
6. Try `RELEASE` multiple times and observe delivery counts.

### Lab D — Operating Share Groups

1. Use `kafka-share-groups.sh --list` to view groups.
2. Use `--describe --members` to inspect members.
3. Use `--describe --state` to check group state.
4. Stop a consumer and observe membership changes.
5. Check logs and metrics when acknowledgement commits fail.
6. Test shutting down with `wakeup()` and verify `close()` is called.

### Self-Check Questions

1. How does `KafkaShareConsumer` differ from `KafkaConsumer`?
2. Why can multiple consumers in a share group read from the same partition concurrently?
3. What does `group.id` mean for a share group?
4. How does `poll()` both fetch records and maintain liveness?
5. What is an acquisition lock and what happens when it expires?
6. How does implicit acknowledgement differ from explicit acknowledgement?
7. Why must all records be acknowledged before the next poll in explicit mode?
8. How do `ACCEPT`, `RELEASE`, and `REJECT` differ?
9. Why does calling `acknowledge()` not mean the broker has committed the acknowledgement?
10. How does delivery count help when handling poison records?
11. Why are share groups unsuitable for strict ordering?
12. When should `RENEW` be used in Kafka 4.4?
13. Why is `KafkaShareConsumer` not thread-safe?
14. Does `KafkaShareConsumer` guarantee exactly-once database/API side effects?
15. Which CLI commands can observe and delete a share group?

## Conclusion

`KafkaShareConsumer` provides the record consumption loop for Share Groups: subscribe, poll, process, and acknowledge. Implicit mode confirms the entire batch on the next poll/commit; explicit mode enables per-record `ACCEPT`, `RELEASE`, or `REJECT` decisions. Acquisition locks and delivery counts help the broker redeliver records when consumers fail, though duplicates can occur if processing runs long or acknowledgement commits fail. Proper design requires regular polling, processing within appropriate lock durations, idempotency, inspecting commit results, and choosing share groups for independent per-record workloads; for strict ordering, traditional consumer groups remain the better choice.

## References

- [Apache Kafka 4.4 — KafkaShareConsumer API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- [Apache Kafka 4.4 — AcknowledgeType API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/AcknowledgeType.html)
- [Apache Kafka 4.1 — Design: Share Groups](https://kafka.apache.org/41/design/design/#share-groups)
- [Apache Kafka 4.1 — Basic Kafka Operations: Managing Share Groups](https://kafka.apache.org/41/operations/basic-kafka-operations/)
- [Apache Kafka 4.4 — Release Announcement](https://kafka.apache.org/blog/2026/10/22/apache-kafka-4.4.0-release-announcement/)
- [Apache Kafka — KIP-932: Queues for Kafka](https://cwiki.apache.org/confluence/display/KAFKA/KIP-932%3A+Queues+for+Kafka)
