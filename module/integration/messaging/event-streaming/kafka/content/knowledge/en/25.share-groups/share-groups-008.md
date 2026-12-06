# Parallelism Beyond Partition Count and Ordering Trade-offs

In traditional consumer groups, each partition of a topic is assigned to at most one consumer in the same group at a time. Consequently, if a topic has 3 partitions but the application runs 10 consumers, at most 3 consumers receive partitions to read; the remaining 7 consumers add no parallelism for that topic.

Kafka Share Groups introduce a different model: multiple share consumers in the same group can concurrently pull different records from a single partition. Thanks to record-level distribution and per-record acquisition lock/acknowledgement mechanisms, the number of consumers can exceed the partition count. In return, applications no longer receive the per-partition processing order guarantees of traditional consumer groups.

## 1. Parallelism Limit of Traditional Consumer Groups

Kafka stores records by partition. Within a regular consumer group, the coordinator divides partitions among members. A partition belongs to only one consumer in the group at a time, though a single consumer can own multiple partitions.

Suppose topic `image-jobs` has 3 partitions:

| Partition | Assigned consumer in group `image-workers` |
|---|---|
| `image-jobs-0` | Consumer A |
| `image-jobs-1` | Consumer B |
| `image-jobs-2` | Consumer C |
| No remaining partitions | Consumers D through J sit idle |

If 10 consumers run in the group, only 3 consumers have work. Increasing consumers past the partition count does not increase parallel reading streams. To scale parallelism that way, you could increase partitions, but doing so carries costs and impacts key-based partitioning, ordering, and broker resources.

```mermaid
flowchart TB
    subgraph Topic[Topic image-jobs - 3 partitions]
        P0[Partition 0]
        P1[Partition 1]
        P2[Partition 2]
    end
    P0 --> A[Consumer A]
    P1 --> B[Consumer B]
    P2 --> C[Consumer C]
    D[Consumer D] -. no partition .-> IDLE[Idle]
    E[Consumer E] -. no partition .-> IDLE
    F[Consumers F through J] -. no partition .-> IDLE
```

This model fits streams requiring order within each partition, such as state changes for accounts or orders partitioned by key. However, it is suboptimal for queue-like workloads where each record is independent and only needs one worker to process it.

## 2. Share Groups Distribute Work at the Record Level

A Share Group is a separate group type alongside traditional consumer groups. Consumers in the same share group subscribe together and collaborate to fetch records from partitions. One partition can have multiple share consumers concurrently processing different records; each record is delivered to one consumer in the group at a time while its acquisition lock remains valid.

With the same 3-partition topic and 10 share consumers, all 10 consumers can participate in processing records from the three partitions. The broker does not exclusively assign an entire partition to one consumer; instead, share consumers pull available records and the broker tracks per-record delivery state.

```mermaid
flowchart TB
    subgraph Topic[Topic image-jobs - 3 partitions]
        P0[Partition 0]
        P1[Partition 1]
        P2[Partition 2]
    end
    P0 --> S1[Share consumer 1]
    P0 --> S2[Share consumer 2]
    P1 --> S3[Share consumer 3]
    P1 --> S4[Share consumer 4]
    P2 --> S5[Share consumer 5]
    P2 --> S6[Share consumer 6]
    P0 --> S7[Share consumer 7]
    P1 --> S8[Share consumer 8]
    P2 --> S9[Share consumer 9]
    P0 --> S10[Share consumer 10]
```

This diagram illustrates the ability of multiple consumers to receive records from the same partition; it is not a static partition-to-consumer assignment map. In practice, each fetch can receive records from multiple subscribed partitions depending on available data and acquisition limits.

A Share Group is a shared logical subscriber. If two different share groups subscribe to the same topic, each group consumes the stream independently, just like two separate logical subscribers. Members within the same share group divide the work among themselves; each member does not receive a copy of every record.

## 3. Per-Record Acquisition Lock Mechanism

When a share consumer fetches a record, the broker creates a time-bounded acquisition lock for that record. While the lock remains valid, the record is not delivered to another share consumer in the same group. After processing, the consumer sends an acknowledgement to declare the outcome.

Primary actions:

| Acknowledge type | Meaning | Use case |
|---|---|---|
| `ACCEPT` | Confirms the record was processed successfully | Database write or task completed successfully |
| `RELEASE` | Returns the record to a state eligible for redelivery | Transient error, dependency timeout, or retry needed |
| `REJECT` | Rejects the record and stops further deliveries for it | Payload or request unprocessable under current policy |
| `RENEW` | Extends the acquisition lock while still processing | Task running longer than default lock duration |

If the consumer fails to send an acknowledgement, the lock expires automatically and the record can be redelivered. This allows other processes to continue the work if a consumer dies or disconnects, though it also means a record can be delivered multiple times.

In Kafka 4.4 documentation, the default lock duration is 30 seconds and is controlled by `share.record.lock.duration.ms`. The limit on acquired records per share-partition is controlled by `share.partition.max.record.locks`; the 4.4 configuration documentation states a default of 2,000. These values can vary by version and group/broker config, so verify the cluster's actual configuration.

### Delivery Count and Retries

Share Groups track how many times a record is delivered. The `share.delivery.count.limit` setting caps delivery attempts; the default in Kafka 4.4 documentation is 5. Once the limit is reached, the record is no longer delivered as a normal retryable record. The final handling policy—including a dead-letter queue if enabled and configured on the cluster—must be clearly designed.

`RELEASE` is not a scheduled fixed delay like a retry topic. It makes the record eligible for redelivery; when it is picked up again depends on share-partition state, record locks, and fetch capacity. If retries with long backoff are needed, the application may need to combine a retry topic or separate scheduling mechanism.

## 4. Why Can You Run More Consumers Than Partitions?

Traditional consumer groups use the partition as the unit of exclusive assignment. Active consumers with work in a group are therefore capped by the number of subscribed partitions.

Share Groups use the record as the unit of contention. A single partition can contain many unprocessed records; different records can be acquired by different share consumers. Parallelism is no longer hard-capped by partition count, but instead depends on:

- Number of records available for delivery.
- Number of active share consumers and each consumer's processing speed.
- Record lock limit per share-partition.
- Broker, network, and group coordinator throughput.
- Capacity of databases, APIs, or target systems called by workers.
- Acquisition lock duration and how the application acknowledges/releases/renews.

For instance, a topic has 3 partitions, each holding thousands of independent queued jobs. A Share Group can distribute records from all three partitions across 10, 20, or more consumers, provided the brokers and processing systems handle the load. Still, adding consumers does not scale throughput infinitely: brokers still serve those partitions, and a slow downstream system can become a bottleneck.

### Illustrative Parallelism Estimate

Suppose there are 3 partitions, each with plenty of available records. Each worker averages 20 records/second:

| Model | Workers | Workers able to stay active | Theoretical throughput if no other bottleneck |
|---|---:|---:|---:|
| Consumer group | 3 | 3 | 60 records/sec |
| Consumer group | 10 | At most 3 | 60 records/sec |
| Share Group | 10 | Potentially all 10 | Up to 200 records/sec |

This is an illustrative calculation only. Actual throughput is also constrained by fetch rates, batching, locks, acknowledgements, broker CPU/network, and downstream systems. Share Groups help utilize more workers when partition counts are low and records are independent; they do not guarantee linear throughput scaling with consumer count.

## 5. Key Trade-Off: Processing Order Is No Longer Guaranteed

Kafka still writes records in offset order within each partition. Share Groups do not change that log order. What changes is that multiple consumers can process different offsets within one partition concurrently, so **processing completion order and side-effect order are no longer guaranteed**.

Suppose a partition has three records:

| Offset | Receiving consumer | Processing time | Completion time |
|---:|---|---:|---|
| 100 | Worker A | 8 seconds | 8 seconds later |
| 101 | Worker B | 1 second | 1 second later |
| 102 | Worker C | 2 seconds | 2 seconds later |

Although records are read in ascending offset order within a batch/partition, worker B can complete offset 101 before worker A completes offset 100. If each record updates the state of the same order, side effects for offset 101 may occur before offset 100.

```mermaid
sequenceDiagram
    participant P as Partition 0
    participant A as Worker A
    participant B as Worker B
    participant C as Worker C
    P->>A: Offset 100
    P->>B: Offset 101
    P->>C: Offset 102
    Note over A: Processing 8s
    Note over B: Processing 1s
    Note over C: Processing 2s
    B-->>P: ACCEPT 101
    C-->>P: ACCEPT 102
    A-->>P: ACCEPT 100
```

This differs from traditional consumer groups, where one consumer processing a partition can maintain per-partition processing order if the application processes sequentially and commits properly. With Share Groups, producers can still use keys to place events for the same entity into one partition, but the key does not force those records to go to the same share consumer or be processed sequentially.

### Example of a Business Ordering Bug

A customer has two events:

1. `AccountCreated` at offset 100.
2. `AccountClosed` at offset 101.

If a worker processes offset 101 first, the target system may receive a close-account request before the account is created. Some systems will error out; others might corrupt state by auto-creating an account upon receiving a close command.

Therefore, Share Groups work best when records can be processed independently or when the target system already enforces its own ordering checks.

## 6. When Can Ordering Be Broken?

Many situations cause side effects to occur out of offset order:

- Two consecutive records in the same partition are handed to two different workers.
- A later record finishes faster than an earlier record.
- An earlier record is `RELEASED` or its lock expires and is redelivered after a later record has already finished.
- A worker crashes after executing side effects but before `ACCEPT` commits; the record can be redelivered.
- One record requires multiple retries while subsequent records continue processing.

A Share Group is not a strict FIFO queue by completion order. Fetching records in ascending offset order within a batch does not guarantee that batch side effects complete in the same order.

## 7. Ways to Maintain Correctness When Using Share Groups

If you want record-level parallelism while still protecting data integrity, several application-layer techniques can help:

### Use Versions or Sequence Numbers

Each entity maintains a monotonically increasing version. The target system accepts updates only when the version matches:

```sql
UPDATE account_projection
SET status = :new_status,
    version = :incoming_version
WHERE account_id = :account_id
  AND version = :incoming_version - 1;
```

If the prior version has not yet been applied, the later update fails and must be retried or buffered per entity. This detects missing/out-of-order events, though it requires designing retry state carefully to avoid dropping events.

### Idempotency and Deduplication

Share Groups can redeliver records when locks expire or consumers fail. Use unique event IDs and unique constraints/inbox tables so side effects do not execute twice. Idempotency solves duplicate execution, though by itself it does not solve event ordering.

### Serialize by Key at the Application Layer

If ordering is needed only per entity, use a distributed lock or per-key coordinator so only one event per entity applies at a time. Leases, timeouts, and dead-worker handling are required so locks are not held indefinitely.

### Choose Traditional Consumer Groups When Ordering Is Core

If business rules require every event in a partition to be processed sequentially, a traditional consumer group is the better choice. Producers can use entity IDs as keys to keep events for the same entity in one partition, while one consumer processes that partition in order.

## 8. Java Example with KafkaShareConsumer

Share Groups use a dedicated share consumer API, not merely changing `group.id` on a traditional `KafkaConsumer`. The Kafka Java client provides `KafkaShareConsumer`/`ShareConsumer` to subscribe and acknowledge records.

Example using explicit acknowledgement to `ACCEPT` only after successful processing:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.AcknowledgeType;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaShareConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "image-workers");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put("share.acknowledgement.mode", "explicit");

try (KafkaShareConsumer<String, String> consumer =
        new KafkaShareConsumer<>(props)) {

    consumer.subscribe(List.of("image-jobs"));

    while (!Thread.currentThread().isInterrupted()) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofSeconds(1));

        for (ConsumerRecord<String, String> record : records) {
            try {
                processImage(record.value());
                consumer.acknowledge(record, AcknowledgeType.ACCEPT);
            } catch (TemporaryProcessingException e) {
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            } catch (InvalidImageException e) {
                consumer.acknowledge(record, AcknowledgeType.REJECT);
            } catch (Exception e) {
                consumer.acknowledge(record, AcknowledgeType.RELEASE);
            }
        }

        consumer.commitSync();
    }
}
```

The example assumes `processImage()` and the exceptions are application logic. `ACCEPT` marks success; `RELEASE` allows redelivery; `REJECT` ends further deliveries for the record. `acknowledge()` updates client-side acknowledgement state; `commitSync()` sends pending acknowledgements to Kafka.

In explicit mode, the application must acknowledge every record returned by a `poll()` before the next `poll()`. If unacknowledged records remain, the next poll can throw `IllegalStateException`. Therefore, when processing asynchronously in parallel, track each record's state and only poll again after sending the corresponding acknowledgements, or design a suitable processing/renewal flow.

### Why Use Explicit Acknowledgement?

Share consumers default to implicit acknowledgement. In implicit mode, the next `poll()` can implicitly confirm previously returned records; `commitSync()`/`commitAsync()` also confirm delivered records. If the application processes records asynchronously or some records fail yet it keeps polling, failed records may be mistakenly confirmed as successful.

Explicit mode lets the application choose an outcome per record. It is easier to control when distinguishing temporary errors, permanent errors, and successes.

## 9. Handling Work Longer Than the Acquisition Lock

If processing a record takes longer than `share.record.lock.duration.ms`, the lock may expire before the worker finishes. Another consumer could pick up the record while the first worker is still running, leading to duplicate or concurrent side effects.

There are two approaches:

- Design each processing unit to finish faster than the lock, then `ACCEPT`/`RELEASE`/`REJECT`.
- Use explicit acknowledgement and `AcknowledgeType.RENEW` to extend the lock while continuing to call `poll()` periodically.

Renewal is suitable only for tasks that genuinely need long durations. Holding locks for long periods can slow delivery progress for other records and reduce sharing efficiency. If jobs routinely run for many minutes, consider splitting them into smaller steps or using a dedicated job orchestrator.

`KafkaShareConsumer` is not thread-safe. If offloading work to other worker threads, only the thread owning the consumer should call `poll`, `acknowledge`, `commit`, and other consumer APIs. Worker threads must report results back to the consumer-owning thread so it can acknowledge the right records.

## 10. Configurations and Limits to Monitor

Key group configurations related to Share Groups in Kafka 4.4 documentation:

| Configuration | Role | Default in Kafka 4.4 |
|---|---|---:|
| `share.record.lock.duration.ms` | Record acquisition lock duration | 30,000 ms |
| `share.partition.max.record.locks` | Maximum record locks per share-partition | 2,000 |
| `share.delivery.count.limit` | Record delivery attempt limit | 5 |
| `share.auto.offset.reset` | Starting position when share-partition has no state | `latest` |
| `share.renew.acknowledge.enable` | Enables `RENEW` acknowledgement type | `true` |

Default values may vary by version or broker policy. Check documentation for your exact version, dynamic group configs, and broker-level min/max bounds before applying.

`share.acknowledgement.mode` is a consumer-side config, not a group config. It selects `implicit` or `explicit`; if omitted, the client uses implicit acknowledgement. When per-record `ACCEPT`/`RELEASE`/`REJECT` decisions are needed, set `share.acknowledgement.mode=explicit` as in the Java example above.

When a share-partition reaches its limit of acquired records, fetches may temporarily return no additional records from that partition until some locks are released, expire, or acknowledgements complete. Thus, adding consumers without increasing the ability to release record locks may not raise throughput.

## 11. When to Choose a Share Group vs. a Consumer Group?

| Criterion | Traditional consumer group | Share Group |
|---|---|---|
| Distribution unit | Partition | Record with acquisition lock |
| Single partition in same group | One consumer owns it at a time | Multiple share consumers can pull different records concurrently |
| Consumers exceeding partitions | Excess consumers typically sit idle | Can continue parallel processing if records and resources exist |
| Ordering | Can preserve per-partition order when processed sequentially | No completion order guarantee among records in a partition |
| Acknowledgement | Typically offset commit per partition | Per-record or batch acknowledgement per share mode |
| Retry/failure | Typically handled via retries, offsets, rebalance, or retry topics | Record lock expiry, `RELEASE`, `REJECT`, `RENEW`, and delivery count |
| Suitable workload | Ordered event streams, key-based stateful processing | Queue-like independent tasks, per-record processing, worker pools |

Choose a Share Group when:

- Records can be processed independently or completion order does not matter.
- Partition count is low while backlog is high and many workers need to process concurrently.
- You want the broker to manage record acquisition, acknowledgement, and delivery attempts.
- The application tolerates redelivery and implements idempotency.

Choose a traditional consumer group when:

- Sequential processing order within each partition is required.
- Using Kafka Streams or stateful logic dependent on partition order.
- You want simpler per-partition offset management.
- Partition counts can be sized adequately to achieve desired parallelism.

## 12. Common Misconceptions

| Misconception | Reality |
|---|---|
| Share Groups increase partition count | Share Groups do not create new partitions; they let multiple consumers share records in existing partitions |
| Each consumer receives a copy of all records | Members in the same share group split records; each delivery grants one consumer a lock |
| Using keys makes Share Groups preserve key order | Keys route records to the same partition, but multiple share consumers can still process that partition's records concurrently |
| `ACCEPT` guarantees side effects happen once | Crashing after side effects but before acknowledgement commit can trigger redelivery; idempotency is required |
| `RELEASE` equals a delayed retry topic | `RELEASE` makes a record eligible for redelivery; it does not provide a fixed backoff schedule |
| Adding more consumers always increases throughput | Brokers, lock limits, partition leaders, and downstream systems can become bottlenecks |
| Share Groups replace all consumer groups | The two models serve different workloads and can read the same topic in separate groups |

## 13. Versions and Usage Prerequisites

Share Groups were introduced as a preview in Apache Kafka 4.1 and became production-ready in Kafka 4.2. Before deploying, confirm that broker/client versions and the cluster's `share.version` feature level support Share Groups. Upgrading only the client library while the broker lacks support causes incompatible API errors.

Share Groups use the internal topic `__share_group_state` to store state. For clusters with fewer than three brokers, Kafka upgrade documentation requires setting `share.coordinator.state.topic.replication.factor` and `share.coordinator.state.topic.min.isr` to `1` before starting to use Share Groups; default settings assume at least three brokers.

The Java API is `KafkaShareConsumer`/`ShareConsumer`, not the regular `KafkaConsumer`. Check integration framework support before assuming `@KafkaListener` can consume via Share Groups. Examples in this lesson use the Kafka Java client directly.

## 14. Parallelism and Ordering Design Checklist

- Measure partition count, pending records, and actual processing throughput before choosing a model.
- Use a traditional consumer group if sequential per-partition processing is needed.
- Use a Share Group if records are independent and many workers must share a partition.
- Never treat key partitioning as an ordering guarantee when using Share Groups.
- Set acquisition locks aligned with processing time; use `RENEW` carefully for long tasks.
- Use explicit acknowledgement when distinguishing `ACCEPT`, `RELEASE`, and `REJECT` per record.
- Design idempotency because records can be redelivered after lock timeouts or worker failures.
- Monitor delivery counts, record locks, lag/start offset, throughput, acknowledgement failures, and downstream latency.
- Check `share.partition.max.record.locks` and broker limits before scaling up consumers.
- Test out-of-order arrivals, workers dying between side effects and acknowledgements, lock expiry, and retries exceeding delivery counts.
- Verify broker/client versions, `share.version`, and internal topic configs before production rollout.

Share Groups extend parallelism beyond partition counts by letting multiple consumers pull different records from one partition, backed by per-record acquisition locks and acknowledgements. This benefit is especially valuable for independent queue-style jobs. In exchange, applications must accept out-of-order processing, redeliveries, and duplicate side-effect risks; if per-partition order is a business invariant, traditional consumer groups remain the right model.

## References

- [Apache Kafka 4.4 Design: The Share Consumer](https://kafka.apache.org/44/design/design/)
- [KafkaShareConsumer Java API 4.4](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaShareConsumer.html)
- [Apache Kafka 4.4 Group Configs](https://kafka.apache.org/44/configuration/group-configs/)
- [Apache Kafka Upgrade Guide: Share Groups production-ready in 4.2](https://kafka.apache.org/44/getting-started/upgrade/)
