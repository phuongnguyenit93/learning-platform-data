# Confirming ACCEPT, RELEASE, REJECT, and Renewing When Supported

## Objectives

Traditional consumer groups divide partitions among consumer members. Each partition is processed by only one member in the group at a time, allowing Kafka to preserve record order within a partition and scale processing by adding partitions. This model works well for ordered event streams, but is suboptimal for queue-like workloads where many workers need to pull tasks from a small number of partitions.

A **Share Group** is another group type in Kafka that allows multiple consumers to share records from a single partition. The broker hands records to consumers individually, holds a time-bounded acquisition lock, and accepts per-record acknowledgements. A consumer that succeeds can `ACCEPT`; a temporary error can `RELEASE` for redelivery; a permanent error can `REJECT`. Kafka counts deliveries to limit infinite retries.

After this lesson, you will be able to:

- Distinguish traditional consumer groups from share groups.
- Explain record acquisition locks and record delivery states.
- Use `ACCEPT`, `RELEASE`, `REJECT`, and `RENEW`.
- Configure share consumers, lock durations, delivery counts, and acquire modes.
- Write a Java consumer using `KafkaShareConsumer`/`ShareConsumer`.
- Integrate share consumers with Spring Kafka.
- Configure a dead-letter queue for share groups when supported by the cluster.
- Administer, monitor, and troubleshoot share groups.
- Choose the right model for workloads needing ordering or queue-style parallelism.

## 1. What Is a Share Group?

A share group is a group type managed by the Kafka Group Coordinator alongside consumer groups and Kafka Streams groups. Consumers with the same `group.id` join the same share group. The broker distributes records from subscribed topics/partitions to members available to take work.

The key difference is that a partition can be read and processed concurrently by multiple share consumers. Kafka locks each delivered record to a member for a bounded duration, rather than locking an entire partition to one member as in traditional consumer groups.

```mermaid
flowchart LR
    T[(orders.queue)]
    T --> P0[Partition 0]
    T --> P1[Partition 1]
    P0 --> B[Share group broker coordination]
    P1 --> B
    B --> C1[Share consumer A]
    B --> C2[Share consumer B]
    B --> C3[Share consumer C]
    B --> C4[Share consumer D]
```

Within the same share group, members coordinate to pull records. One partition can have multiple consumers receiving records from it concurrently, and the number of consumers can exceed the number of partitions. Each specific record is locked to only one consumer at a time within the group; other consumers can receive other records from the same partition.

If the same topic is subscribed to by multiple share groups, each share group is an independent logical subscriber and receives its own stream of records. This differs from multiple members within one share group: members in the same group share work, whereas different groups all receive the data.

## 2. Kafka Versions and Feature Status

Share Groups were developed under KIP-932 (Queues for Kafka). Check broker versions, client versions, and cluster feature levels before use:

| Version | Status |
|---|---|
| Kafka 4.0 | Share consumer API in early development; do not treat as a default production platform |
| Kafka 4.1 | Share Groups released as preview and disabled by default |
| Kafka 4.2 and later | Share Groups elevated to production-ready |
| Kafka 4.4, `share.version` feature level 2 | Adds share group dead-letter queues per KIP-1191 |

Older clusters that do not support the share consumer API return unsupported version/feature errors. A newer Kafka client cannot unilaterally enable the feature on an older broker. With Kafka 4.1 preview, administrators must upgrade the `share.version` feature level per the cluster feature management procedure; do not enable preview features directly in production without checking release notes and corresponding limitations.

Check feature levels:

```bash
bin/kafka-features.sh --bootstrap-server localhost:9092 describe
```

Locate `share.version` in the output. DLQ for share groups requires feature level at least 2 and corresponding DLQ configurations. Specific Kafka versions may add or modify configs/APIs; always consult documentation for the exact running version.

## 3. How Do Consumer Groups and Share Groups Differ?

| Criterion | Traditional consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Record within a partition |
| Partition/member relationship | A partition is owned by one member in the group at a time | Multiple members can share a partition concurrently |
| Consumers vs. partitions | Excess consumers may receive no partitions | Can have more consumers than partitions |
| Progress | Committed offset per partition | Per-record delivery state and share-partition start offset |
| Processing confirmation | Commit offset | Individual acknowledgement per record |
| Retrying a record | Typically requires seek/retry topics/DLT and offset coordination | `RELEASE` or let the acquisition lock expire |
| Delivery attempt count | Application typically tracks it manually | Broker counts delivery attempts |
| Ordering | Easy to preserve order within a partition when processed sequentially | Completion order per partition is not guaranteed when multiple records are in-flight |
| Use case | Event streams, key-ordered processing, stateful processing | Queue/work distribution, independent tasks, concurrent record processing |

Example where a topic has only 2 partitions but 8 workers:

- With a traditional consumer group, at most 2 members are assigned partitions at once; the remaining 6 members have no partitions to read.
- With a share group, all 8 members can share records from the 2 partitions. The broker hands out unacquired records to members.

Share groups do not remove partitions from Kafka. Partitions remain the unit of storage, replication, and broker-level parallelism; share groups only change how records are distributed to consumers.

## 4. When Should You Use a Share Group?

A share group fits when each record is a relatively independent task that can be handled by any worker and does not require preserving completion order across records.

Suitable examples:

- Workers processing images or generating thumbnails.
- Sending emails, SMS, or notifications per request.
- Calling webhooks for independent events.
- Processing validation, enrichment, or indexing tasks without order dependencies.
- Job queues with few partitions needing many concurrent workers pulling tasks.
- Item-by-item record processing pipelines with clear retry and reject semantics.

Traditional consumer groups are usually better if:

- All events for an aggregate must be processed in order.
- Consumers maintain sequential per-partition state.
- Using Kafka Streams or topologies depending on partition assignment.
- You want offset-based replay and simple per-partition checkpointing.
- Business rules prohibit a later event from completing before an earlier one.

Do not choose a share group just because you can run more consumers than partitions. If ordering is a business requirement, record-level parallelism can alter processing outcomes.

## 5. Record Acquisition Locks

When a share consumer calls `poll()`, the broker selects deliverable records and transitions them to acquired for that consumer. Each acquired record holds an acquisition lock with an expiration time. While the lock remains valid, the record is not delivered to another member in the same share group.

Common logical states:

| State | Meaning |
|---|---|
| Available | Record can be delivered to a share consumer |
| Acquired | Record has been delivered and is locked for a delivery attempt |
| Acknowledged/Completed | Record is confirmed as processed successfully |
| Archived | Record was rejected or will no longer be redelivered per policy |

Basic flow:

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: poll / acquire
    Acquired --> Completed: ACCEPT
    Acquired --> Available: RELEASE
    Acquired --> Available: lock timeout after consumer failure
    Acquired --> Archived: REJECT
    Acquired --> Acquired: RENEW lock
    Completed --> [*]
    Archived --> [*]
```

The default lock is 30 seconds in current Kafka configurations. Group config `share.record.lock.duration.ms` controls this duration. When a lock expires without a terminal acknowledgement, the record can return to `Available` to be delivered to another consumer.

A lock is not a business database lease. It only coordinates delivery within the share group. If a worker keeps processing after the lock expires, another worker may receive the same record again. Therefore, processing must be idempotent by event ID or business key.

### 5.1. Limit on Acquired Records

The broker caps concurrently acquired records per partition within a share group via `share.partition.max.record.locks`. The current default is typically 2,000 records/partition. When hit, `poll` may temporarily stop receiving records from that partition until the lock count drops.

This limit prevents a consumer pool from acquiring too many unprocessed records and holding them indefinitely. If workers are slow, lock duration is too long, or acknowledgements are missing, lock capacity can fill up and reduce throughput even while records remain in the topic.

## 6. Acknowledgement Types

Share consumers support four acknowledgement types:

| Type | Meaning | When to use |
|---|---|---|
| `ACCEPT` | Confirms the record was processed successfully; completes the record in the share group | Business processing succeeded |
| `RELEASE` | Returns the record to a state eligible for redelivery | Temporary error, dependency not ready |
| `REJECT` | Marks the record unprocessable and stops further redeliveries | Permanently invalid payload or non-retryable business error |
| `RENEW` | Extends the acquisition lock; not a final outcome | Task still running longer than lock duration |

`ACCEPT`, `RELEASE`, and `REJECT` are terminal acknowledgements for the current delivery attempt. `RENEW` only extends the acquisition window; once processing finishes, you must still `ACCEPT`, `RELEASE`, or `REJECT`.

### 6.1. ACCEPT

Call `ACCEPT` after side effects complete. If the application crashes after side effects succeed but before the acknowledgement commits, the record may be redelivered. Use idempotency to avoid duplicating side effects.

### 6.2. RELEASE

`RELEASE` fits temporary errors such as database timeouts, rate limits, or unavailable downstream services. The record returns to a redeliverable state, and delivery count increments across attempts. Do not use `RELEASE` infinitely for definitely invalid payloads, as that creates a retry loop.

### 6.3. REJECT

Use `REJECT` when a record cannot be processed and should not be retried further. The record is archived in the share group state. If a DLQ is configured and supported by the cluster, rejected records can qualify for DLQ routing so operators can investigate/redrive them.

### 6.4. RENEW

If processing may exceed `share.record.lock.duration.ms`, the consumer can extend the lock with `RENEW`. The group must allow `share.renew.acknowledge.enable`; the consumer continues polling/maintaining membership and sends renewals before the lock expires. With the Java API, renewed records may reappear in the next poll result; applications should track in-flight records so they do not start the same business operation twice on the same worker. Do not use `RENEW` to hide hung workers; enforce timeouts and terminal decisions.

## 7. Delivery Count and Retry Limits

Kafka tracks how many times a record is delivered to a share group. Group config `share.delivery.count.limit` caps delivery attempts; the current default is 5. Once exceeded, the record is no longer delivered as a normal record and can be archived or routed to a DLQ if the DLQ feature is enabled.

Example:

| Attempt | Outcome | Delivery count |
|---:|---|---:|
| 1 | Worker A calls `RELEASE` due to database timeout | 1 |
| 2 | Worker B fails to acknowledge, lock expires | 2 |
| 3 | Worker C calls `RELEASE` | 3 |
| 4 | Worker A calls `RELEASE` | 4 |
| 5 | Worker D continues to fail | 5 |
| Next | Reaches/exceeds delivery limit policy; archived/DLQ per feature/config | Per broker policy |

The delivery count is managed by the broker, but it does not replace application-level retry policies. Classify errors before choosing `RELEASE` vs. `REJECT`. Transient errors need retries; permanent schema/validation errors generally belong in reject or error-handling workflows.

## 8. Configuring a Share Group

Share groups use `group.id` as the consumer group identifier. Some settings are group-level configs managed on the broker, while others are client configs.

### 8.1. Group-Level Configuration

| Config | Meaning | Typical current default |
|---|---|---:|
| `share.auto.offset.reset` | Initializes share-partition start offset when the group has no valid progress | `latest` |
| `share.record.lock.duration.ms` | Acquisition lock duration | `30000` ms |
| `share.delivery.count.limit` | Delivery attempt limit | `5` |
| `share.partition.max.record.locks` | Maximum acquired records per partition | `2000` |
| `share.heartbeat.interval.ms` | Member heartbeat interval | `5000` ms |
| `share.session.timeout.ms` | Time to detect failed members | `45000` ms |
| `share.isolation.level` | How transactional records are read | `read_uncommitted` |
| `share.renew.acknowledge.enable` | Enables `RENEW` acknowledgements | `true` |

Defaults, ranges, and config names can vary by version. Check the Group Configs reference for the exact Kafka broker version.

Brokers also limit total members in a share group via `group.share.max.size` (default 200 in Kafka 4.4). So while share groups allow more consumers than partitions, scaling is not unbounded; verify broker caps and coordinator capacity before scaling large worker pools.

`share.auto.offset.reset` supports `earliest`, `latest`, and `by_duration:<ISO-8601 duration>` on supported versions. It is not the `auto.offset.reset` from traditional consumer groups; it is a separate group config for share groups.

Example setting a 60-second lock and delivery limit of 6 for a share group:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --entity-type groups --entity-name order-workers \
  --add-config share.record.lock.duration.ms=60000,share.delivery.count.limit=6
```

Only increase lock duration when actual processing time requires it. Overly long locks force failing records to wait longer before redelivery. High delivery limits allow more retries but can also prolong poison record handling.

### 8.2. Client Configuration

| Config | Meaning |
|---|---|
| `share.acknowledgement.mode` | `implicit` or `explicit`; chooses how records are confirmed |
| `share.acquire.mode` | `batch_optimized` or `record_limit`; controls how records are acquired per poll |
| `max.poll.records` | Desired records per poll; acts as a soft limit under `batch_optimized` |
| `group.id` | Share group name |
| `bootstrap.servers` | Broker endpoints |
| `key.deserializer` / `value.deserializer` | Deserializers for key/value |

In Kafka 4.4, `share.acknowledgement.mode` has a client default of `implicit`. In implicit mode, `acknowledge()` is not called; records are implicitly acknowledged per client behavior on poll/commit. In explicit mode, the application calls the acknowledge API per record and then commits acknowledgement state.

`share.acquire.mode=batch_optimized` prioritizes fetching full batches for efficiency; `max.poll.records` can be exceeded as a soft limit. `record_limit` strictly caps records returned per poll, useful when controlling memory or processing duration.

## 9. Share-Partition Start Offset Is Not Committed Offset

Traditional consumer groups store one committed offset per topic-partition. Share groups must track the state of individual records that are currently delivered, finished, or archived. Therefore, a share group cannot be viewed as a single committed offset advancing uniformly across every record.

A share-partition maintains a `start offset` as the earliest frontier of records still being evaluated for delivery. Some records at offsets higher than the start offset may already be finished. Admin tools display start offset and lag, though individual record states inside the partition may be non-contiguous.

Example:

| Offset | State in share group |
|---:|---|
| 100 | ACCEPTED |
| 101 | ACQUIRED by worker A |
| 102 | ACCEPTED |
| 103 | AVAILABLE |
| 104 | REJECTED/ARCHIVED |

The start offset may remain at 101 even though offsets 102 and 104 have reached final outcomes. Once offset 101 finishes, the frontier can advance past contiguous completed offsets. This is why `START-OFFSET` is not an exact list of every unprocessed record.

## 10. Java Share Consumer API

The Kafka client provides `ShareConsumer<K,V>` and its implementation `KafkaShareConsumer<K,V>`. The API is familiar with `subscribe()`, `poll()`, and `close()`, but uses per-record `acknowledge()` instead of `KafkaConsumer`-style offset management.

Explicit acknowledgement example:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.clients.consumer.ShareConsumer;
import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.common.serialization.StringDeserializer;

public class OrderShareWorker {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-workers");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class.getName());
        props.put("share.acknowledgement.mode", "explicit");
        props.put("share.acquire.mode", "record_limit");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 20);

        try (ShareConsumer<String, String> consumer =
                     new KafkaShareConsumer<>(props)) {
            consumer.subscribe(List.of("orders.queue"));

            while (!Thread.currentThread().isInterrupted()) {
                ConsumerRecords<String, String> records =
                        consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, String> record : records) {
                    try {
                        processOrder(record.value());
                        consumer.acknowledge(record, AcknowledgeType.ACCEPT);
                    } catch (RetryableOrderException ex) {
                        consumer.acknowledge(record, AcknowledgeType.RELEASE);
                    } catch (Exception ex) {
                        consumer.acknowledge(record, AcknowledgeType.REJECT);
                    }
                }

                // Write marked acknowledgement state to Kafka.
                consumer.commitSync();
            }
        }
    }

    private static void processOrder(String value) throws Exception {
        // Deserialize, validate, and execute business operation.
    }
}
```

This snippet illustrates a Kafka client supporting the ShareConsumer API. Production code must add models, exceptions, shutdown handling, logging, metrics, and environment security configs. `acknowledge()` marks state inside the client; `commitSync()` sends acknowledgement state to Kafka. If the commit fails or the process crashes before committing, the record can be redelivered.

### 10.1. Consumer Is Not Thread-Safe

`KafkaShareConsumer` is not thread-safe. Only one thread should drive `poll`, `acknowledge`, `commit`, and `close` on a consumer instance. If processing asynchronously, worker threads must not freely invoke consumer APIs; send results back to the poll thread to acknowledge/commit or use a framework container to manage the lifecycle.

### 10.2. Handling Long Tasks with RENEW

If a record takes longer than the lock duration, the application must continue polling and renew the lock at an appropriate cadence. Conceptual example:

```java
// Pseudocode: illustrates the acknowledgement decision only.
if (processingCompleted) {
    consumer.acknowledge(record, AcknowledgeType.ACCEPT);
} else if (processingFailedPermanently) {
    consumer.acknowledge(record, AcknowledgeType.REJECT);
} else {
    consumer.acknowledge(record, AcknowledgeType.RENEW);
}
```

`RENEW` does not replace polling and heartbeats. If the broker does not receive a renewal before the lock expires, the record can be handed to another worker. If processing drags on indefinitely, enforce a business timeout and terminal outcome.

## 11. Spring Kafka and Share Consumers

Spring Kafka has supported share consumers since Spring Kafka 4.0. Starting with Spring Kafka 4.1 paired with Apache Kafka 4.2, share consumers have full production support per current documentation. Do not use the standard consumer group `ConcurrentKafkaListenerContainerFactory` for share consumers; use `ShareConsumerFactory` and `ShareKafkaListenerContainerFactory`.

### 11.1. Declaring Factories

```java
@Configuration
@EnableKafka
public class ShareKafkaConfiguration {

    @Bean
    ShareConsumerFactory<String, String> shareConsumerFactory() {
        Map<String, Object> props = new HashMap<>();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
                StringDeserializer.class);
        props.put("share.acquire.mode", "record_limit");
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 20);
        return new DefaultShareConsumerFactory<>(props);
    }

    @Bean
    ShareKafkaListenerContainerFactory<String, String>
    shareKafkaListenerContainerFactory(
            ShareConsumerFactory<String, String> shareConsumerFactory) {

        ShareKafkaListenerContainerFactory<String, String> factory =
                new ShareKafkaListenerContainerFactory<>(shareConsumerFactory);
        factory.setConcurrency(5);
        factory.getContainerProperties()
                .setShareAckMode(ContainerProperties.ShareAckMode.MANUAL);
        return factory;
    }
}
```

Imports and dependencies must match Spring Kafka 4.1.x and a compatible Kafka client. In older Spring Kafka versions, the acknowledgement API may differ; Spring Kafka 4.1 uses `setShareAckMode(ShareAckMode)`.

### 11.2. Listener with Manual Acknowledgement

```java
@Component
public class OrderShareListener {

    @KafkaListener(
            topics = "orders.queue",
            groupId = "order-workers",
            containerFactory = "shareKafkaListenerContainerFactory")
    public void onOrder(
            ConsumerRecord<String, String> record,
            ShareAcknowledgment acknowledgment) {

        try {
            orderService.process(record.value());
            acknowledgment.acknowledge(); // ACCEPT
        } catch (RetryableOrderException ex) {
            acknowledgment.release();    // RELEASE
        } catch (Exception ex) {
            acknowledgment.reject();     // REJECT
        }
    }
}
```

`ShareAcknowledgment` is non-null only under `ShareAckMode.MANUAL`. The listener must execute one terminal action for each record: `acknowledge()`, `release()`, or `reject()`. If processing may exceed lock duration, `renew()` can be called during processing, followed later by a terminal action.

In `MANUAL` mode, the container waits for acknowledgements for all records delivered in the current poll before polling the next batch. Ensure every branch ends in a terminal acknowledgement; missing one record can stall the listener from receiving new batches.

### 11.3. Acknowledgement Modes in Spring Kafka

| Mode | Who decides? | When listener succeeds | When listener throws |
|---|---|---|---|
| `EXPLICIT` (Spring container default) | Container | Container sends `ACCEPT` | Recoverer decides; default recoverer typically sends `REJECT` |
| `MANUAL` | Listener | Listener calls `acknowledge()` | Listener calls `release()` or `reject()` |
| `IMPLICIT` | Kafka client/broker | Broker performs implicit `ACCEPT` | Record is still implicitly `ACCEPTED`; no per-record recovery |

`IMPLICIT` is unsuitable if the application needs per-record retries or to distinguish temporary from permanent errors. With `EXPLICIT`, the container automatically sends `ACCEPT` when the listener returns normally and uses a recoverer on exceptions. With `MANUAL`, business code decides each outcome.

### 11.4. Concurrency in Spring

`ShareKafkaMessageListenerContainer` spawns multiple consumer threads; each thread owns a dedicated `ShareConsumer` and joins the same share group. `concurrency=5` creates five members in the group from that container. Running three application instances each with concurrency 5 yields a total of 15 members in the share group.

The broker distributes records across the consumer pool at the record level. At low volume, not every thread always receives records. Increasing concurrency does not guarantee higher throughput if the bottleneck lies in the database, downstream APIs, or record lock limits.

## 12. Dead-Letter Queue for Share Groups

A DLQ for share groups preserves rejected records or records exceeding the delivery count for operator investigation. Per Kafka 4.4, share group DLQs require feature `share.version` at least 2.

### 12.1. Configuring the DLQ Topic

Set the DLQ topic for the group:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --add-config errors.deadletterqueue.topic.name=dlq.orders-workers \
  --entity-type groups --entity-name order-workers
```

If the broker does not enable DLQ topic auto-creation (disabled by default), create the topic like a normal Kafka topic and enable the config:

```bash
bin/kafka-configs.sh --bootstrap-server localhost:9092 \
  --alter --add-config errors.deadletterqueue.group.enable=true \
  --entity-type topics --entity-name dlq.orders-workers
```

The DLQ name must follow the broker-configured prefix; the default is `dlq.`. If `errors.deadletterqueue.auto.create.topics.enable=true` is set on the broker, auto-created topics can be configured automatically per version mechanics.

### 12.2. DLQ Contents

By default, DLQ records may contain only source metadata such as share group, topic, partition, offset, and delivery count. Group config `errors.deadletterqueue.copy.record.enable=true` allows copying the original key/value into the DLQ.

Do not assume the DLQ always includes the full payload. Verify copy-record configuration, retention, ACLs, and redrive procedures. When redriving, preserve event identity and attach replay metadata so consumers can deduplicate.

A DLQ does not replace business auditing. Record the rejection reason, consumer version, delivery count, and operator/system performing the redrive if operational tracing is required.

## 13. Share Group Administration

Kafka provides `kafka-share-groups.sh` to list, describe, reset, and delete share groups. Do not use `kafka-consumer-groups.sh` instead of the share group tool when inspecting share state.

List groups:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --list
```

View start offset and lag:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-workers
```

View members:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-workers --members
```

View state:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-workers --state
```

`START-OFFSET` is the earliest frontier of records still being evaluated for delivery; some higher offsets may already be finished. Lag must be read alongside member state and processing health, rather than interpreted identically to consumer group lag.

### 13.1. Resetting a Share Group

Share groups can be reset to earliest/latest or supported offsets/timestamps. Always run a dry run first:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --reset-offsets --group order-workers --topic orders.queue \
  --to-earliest --dry-run
```

Only execute after verifying the output and stopping/coordinating affected members:

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --reset-offsets --group order-workers --topic orders.queue \
  --to-earliest --execute
```

Resetting can cause historical records to be redelivered. Consumers must be idempotent. Never reset a production share group just to test.

### 13.2. Deleting a Group

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --delete --group order-workers
```

Only delete share groups with no active members. Deleting a group affects its delivery/progress state; verify the group is no longer in use and retain any needed audit info.

## 14. Ordering and Concurrent Processing

Share groups improve independent record throughput by letting multiple members acquire records from the same partition. In return, completion order is no longer guaranteed as in traditional consumer groups.

Suppose a partition contains:

```text
offset 10: OrderCreated
offset 11: OrderPaid
offset 12: OrderShipped
```

The broker can hand offset 10 to worker A, offset 11 to worker B, and offset 12 to worker C. Worker C finishes before worker A. Even though the records were read from the same partition, business completion order may be 12, 11, 10.

If all three records represent state transitions of the same order, concurrent processing can corrupt final state. When ordering matters:

- Use a traditional consumer group and process sequentially per partition.
- Or serialize processing per aggregate key at the application layer with sequence checks and buffering.
- Do not rely on Kafka keys to guarantee ordering in a share group; keys do not prevent the broker from handing multiple records from the same partition to different workers.
- Use idempotency to handle duplicates from lock timeouts/retries.

## 15. Retries, Lock Expiry, and Idempotency

Share groups provide broker-level delivery retries, but do not create exactly-once side effects in external databases or APIs.

Failure windows:

| Scenario | Possible outcome | Protection |
|---|---|---|
| Worker crashes before finishing | Lock expires, record redelivered | Retry policy, proper lock, idempotent handler |
| Worker finishes but crashes before `ACCEPT` commits | Record may be redelivered | Inbox/dedup by event ID |
| Worker runs longer than lock duration | Another worker may re-acquire the record | `RENEW` or proper lock increase; business timeouts |
| Repeated `RELEASE` due to failing dependency | Delivery count climbs, eventually archived/DLQ | Application backoff, delivery limit, DLQ, and alerts |
| `REJECT` mistakenly used on transient error | Record is not retried | Classify exceptions before terminal acknowledgement |
| `ACCEPT` sent before DB commit | Record completes while side effects may roll back | Only `ACCEPT` after database commit |

If a database stores side effects, use an inbox table with unique key `(consumer_name, event_id)`. Insert the inbox entry and update business data inside the same DB transaction. Only `ACCEPT` after the transaction commits. If the consumer receives the record again, the inbox detects the duplicate and skips repeating side effects.

## 16. Transactional Records and Isolation Level

Share groups have `share.isolation.level` to control transactional records:

- `read_uncommitted`: may receive transactional records including aborted transactions; reads up to the high watermark.
- `read_committed`: receives only non-transactional records and committed transactional records; progress is bounded by the last stable offset.

With `read_committed`, a long-running open transaction can block the share group from advancing past the partition's last stable offset. Choose the isolation level based on the data semantics workers must observe.

Share consumer acknowledgements do not automatically make database side effects and Kafka atomic. If a worker updates the DB and then acknowledges, a crash between the two steps can still cause redelivery; inbox/idempotency is required. Kafka transactions also do not span external HTTP APIs or databases.

## 17. Acquire Mode and Batch Control

`share.acquire.mode` controls how the broker applies `max.poll.records`:

| Mode | Behavior | When to use |
|---|---|---|
| `batch_optimized` | Soft limit; broker may return more records than `max.poll.records` to preserve efficient batch boundaries | Throughput is priority and workers have sufficient memory |
| `record_limit` | Hard limit; each poll never exceeds `max.poll.records` | Need to bound memory, latency, or processing duration |

Example:

```properties
share.acquire.mode=record_limit
max.poll.records=10
```

Do not set `max.poll.records` too high if each record takes a long time to process. Acquiring many records at once holds many locks and leaves records waiting in worker queues. Use bounded concurrency and backpressure.

## 18. Monitoring and Troubleshooting

Monitor share groups on both brokers and applications:

| Observation | Meaning | Signals to investigate |
|---|---|---|
| Share group member count/state | Member count and group state | Members repeatedly leaving/joining or group unstable |
| Share-partition start offset/lag | Delivery progress frontier | Lag growing steadily while workers remain active |
| Acquired record count | Number of locked/in-flight records | Approaching `share.partition.max.record.locks` |
| Lock timeout/renew count | Records expiring locks or needing renewal | Increasing timeouts, overly slow workers |
| Delivery count distribution | How often records are delivered | Many records approaching delivery limit |
| `ACCEPT`/`RELEASE`/`REJECT` rates | Processing outcomes | Abnormal spikes in `RELEASE`/`REJECT` |
| DLQ publish rate | Records moved to DLQ | Sudden spikes or DLQ failing to receive records |
| Consumer poll/processing latency | Worker health | Interrupted polls, prolonged processing |
| Partition lock saturation | Per-partition acquire limit | Polls returning empty despite data in topic |

Exact JMX metric names can vary by Kafka version. Collect metrics from the actual client/broker version and tag by group, topic, partition, and client ID for investigation. `kafka-share-groups.sh --describe` is the starting point for group state, start offset, lag, and member assignments.

### 18.1. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `UnsupportedVersionException` | Broker does not support `ShareConsumer` API or feature level not enabled | Check broker version and `share.version` |
| Cannot create share group | Missing permissions, unsupported broker, feature disabled | Check ACLs, feature level, and server logs |
| Poll returns empty despite data in topic | Records currently acquired, lock not expired, or partition lock limit hit | Check acquired records, lock duration, and member health |
| Records redelivered repeatedly | Workers not acknowledging, crashing, or lock too short | Check processing latency, renewals, and delivery count |
| Many records entering DLQ | Low delivery limit or data/systemic errors | Classify errors, inspect payload/metadata, and check DLQ config |
| Wrong business event order | Multiple workers processing the same partition concurrently | Switch to traditional consumer group or serialize by key |
| Spring listener always receives null acknowledgement | Container using `EXPLICIT`/`IMPLICIT` instead of `MANUAL` | Configure `ShareAckMode.MANUAL` |
| Manual listener stops polling | Records in previous poll lack terminal acknowledgement | Ensure every record receives `ACCEPT`/`RELEASE`/`REJECT` |
| Locks expire during long tasks | Processing duration exceeds `share.record.lock.duration.ms` | `RENEW` periodically or design shorter jobs |

## 19. Practice Lab: Multiple Workers Sharing One Partition

The lab requires Kafka 4.2+ (or a newer version with production-ready Share Groups), a topic with at least one partition, and two or more share consumers. Use a local/staging environment, not production groups.

### 19.1. Create Topic and Data

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.queue --partitions 1 --replication-factor 1
```

Send multiple records with different keys:

```bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic orders.queue --property parse.key=true --property key.separator=:
```

Sample input:

```text
ORD-1001:{"orderId":"ORD-1001","task":"email"}
ORD-1002:{"orderId":"ORD-1002","task":"invoice"}
ORD-1003:{"orderId":"ORD-1003","task":"webhook"}
```

### 19.2. Run Multiple Share Consumers

Run 3 Java processes with the same `group.id=order-workers`, subscribing to `orders.queue`, each with a distinct `client.id`. Have each process log its client ID, topic, partition, offset, delivery attempt if exposed by the API/version, and processing time.

Confirm multiple consumer members share partition 0 concurrently. Increase concurrency to 5 even though the topic has only one partition and observe records distributed across multiple workers.

### 19.3. Test Acknowledgements

- `ACCEPT`: process successfully and confirm the record.
- `RELEASE`: deliberately throw a temporary error, release so the record is redelivered.
- `REJECT`: send an invalid payload, reject and observe the record is not redelivered like normal records.
- Lock expiry: stop a process before terminal acknowledgement, wait for the lock to expire, and confirm the record can be redelivered.
- `RENEW`: create a task longer than lock duration, renew while processing, then `ACCEPT` on completion.

### 19.4. Administer the Group

```bash
bin/kafka-share-groups.sh --bootstrap-server localhost:9092 --list

bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-workers --members

bin/kafka-share-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-workers --state
```

Record member count, shared partitions, start offset, and lag. Compare with a traditional consumer group on the same single partition to see the difference in active worker count.

### 19.5. Test DLQ (If Supported by Cluster)

On a cluster with `share.version >= 2`, configure a DLQ topic, enable `errors.deadletterqueue.group.enable=true` if creating the topic manually, and test `REJECT` on a record. Verify the DLQ contains source metadata; enable record copying if original key/value must be kept. Do not assume all broker versions support this feature.

## 20. Production Checklist

- [ ] Broker and client versions support share consumers; appropriate feature level enabled.
- [ ] Workload is queue-style and does not require per-partition completion order.
- [ ] `group.id` is dedicated to the logical worker pool.
- [ ] Lock duration matches processing latency, with `RENEW` for long tasks.
- [ ] `share.delivery.count.limit` matches the retry budget.
- [ ] `share.partition.max.record.locks` and acquire mode match memory/backpressure needs.
- [ ] Every record has an event ID or idempotency key.
- [ ] Database side effects commit before `ACCEPT`.
- [ ] `RELEASE` used only for retryable errors; `REJECT` used for permanent errors.
- [ ] DLQ is configured with retention/ACLs and a redrive procedure if needed.
- [ ] Do not mix `IMPLICIT` mode with expectations of per-record retry/reject.
- [ ] Consumer API called on the proper thread; `ShareConsumer` is not thread-safe.
- [ ] Monitoring covers acquired locks, delivery count, release/reject, lag, and DLQ.
- [ ] Group reset/delete follows dry runs and maintenance procedures.
- [ ] Tested crashes before/after processing, lock expiry, and retry limits.

## 21. Self-Check Questions

1. How do share groups differ from traditional consumer groups in unit of distribution?
2. Why can the number of share consumers exceed the partition count?
3. How do record acquisition locks prevent two members from processing the same record concurrently?
4. What happens when an acquisition lock expires without an acknowledgement?
5. How do `ACCEPT`, `RELEASE`, `REJECT`, and `RENEW` differ?
6. Why is `RENEW` not a terminal acknowledgement?
7. What problem does `share.delivery.count.limit` solve?
8. Why do share groups not guarantee per-partition completion ordering?
9. How does `share.auto.offset.reset` differ from `auto.offset.reset`?
10. Why is a share-partition start offset not the same as a traditional committed offset?
11. How does `batch_optimized` differ from `record_limit`?
12. When should you use `KafkaShareConsumer` vs. Spring `ShareKafkaListenerContainerFactory`?
13. What does `ShareAckMode.MANUAL` require the listener to do?
14. Which feature level does share group DLQ require in Kafka 4.4?
15. Why do consumers still need idempotency even though the broker manages delivery counts?

## References

- [Apache Kafka — Design: The Share Consumer](https://kafka.apache.org/44/design/design/): differences between share groups and consumer groups, record acquisition, and locking.
- [Apache Kafka — Group Configs](https://kafka.apache.org/44/configuration/group-configs/): share group lock, delivery count, reset, and isolation configurations.
- [Apache Kafka — Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/): acknowledgement mode and acquire mode.
- [Apache Kafka — ShareConsumer Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/ShareConsumer.html): poll, acknowledge, commit, and lifecycle APIs.
- [Apache Kafka — Managing Share Groups](https://kafka.apache.org/44/operations/basic-kafka-operations/): CLI administration, start offset, lag, members, reset, and DLQ.
- [Apache Kafka — Upgrading](https://kafka.apache.org/44/getting-started/upgrade/): share group feature status and DLQ feature level.
- [Spring for Apache Kafka — Kafka Queues (Share Consumer)](https://docs.spring.io/spring-kafka/reference/kafka/kafka-queues.html): factories, listener containers, concurrency, and acknowledgement modes.

> Share groups distribute work by record, whereas traditional consumer groups distribute partitions. Share groups are valuable for queue-style workloads needing multiple workers to process one partition concurrently; in exchange, applications must actively design acknowledgements, retries, idempotency, and ordering per business requirements.
