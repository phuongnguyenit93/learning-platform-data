# Topics, Partitions, and the Append-Only Log

## Lesson Objectives

In Kafka, a topic is the named home for an event stream, while a partition is the unit of storage and parallel processing for that stream. Each partition operates as an append-only log: new records are added to the end of the log and assigned an offset within that partition. This organization allows Kafka to scale throughput, preserve ordering within the required scope, and let multiple applications read data independently at their own pace.

This lesson places topics and partitions within the broader picture of Apache Kafka event streaming. You will move from record structure, offsets, and segments to how producers select partitions, how consumer groups distribute workload, how replication protects data, and how retention manages log lifecycle. At the end of the lesson, Kafka CLI commands and Spring Kafka examples are provided for direct observation.

After this lesson, you will be able to:

- Distinguish between a topic, partition, record, offset, and log segment.
- Explain the append-only log model and the scope of Kafka's ordering guarantees.
- Select partitions using keys and understand how the partition count affects ordering.
- Describe how a consumer group distributes partitions and stores processed offsets.
- Distinguish partitioning from replication, and understand leaders, followers, and ISRs.
- Configure retention or log compaction suited to different types of data.
- Create topics, inspect partitions, and observe records using Kafka CLI/Spring Kafka.

## 1. From Event Stream to Topic

A business system typically generates events such as `OrderCreated`, `PaymentAuthorized`, `InventoryReserved`, or `ShipmentDispatched`. Kafka ingests these events from producers, stores them in topics, and allows one or more consumer applications to read them independently.

For example, when the order service emits an `OrderCreated` event, multiple systems may be interested in the same event:

- The payment service starts the payment collection process.
- The inventory service reserves stock.
- The analytics service updates metrics.
- The notification service sends an email or push notification.

These consumer groups read the same topic while maintaining their own progress. A consumer in the payment group does not remove records that the analytics group needs to read. This is an important difference between an event log and a queue model in which a message is typically received and processed by a single consumer in a group.

### 1.1. What Is a Topic?

A topic is a logical name representing a stream of records of the same type or purpose. For example:

| Topic | Typical Records | Interested Consumers |
|---|---|---|
| `orders` | Order created, updated, or cancelled | Payments, inventory, analytics |
| `payments` | Payment requested, authorized, or declined | Orders, reconciliation |
| `inventory-events` | Stock reserved, issued, or received | Catalog, shipping |
| `user-activity` | User logged in, viewed product | Analytics, recommendations |

A topic establishes a logical boundary for authorization, storage configuration, retention, and governance. However, a topic is not a single file. A topic is divided into one or more partitions so that Kafka can distribute data and processing load.

### 1.2. What Does a Record Contain?

A Kafka record can contain the following components:

| Component | Role |
|---|---|
| Key | Used to route the record to a partition and support key-based compaction |
| Value | Primary payload, commonly JSON, Avro, Protobuf, or binary data |
| Headers | Key-value metadata such as correlation ID, trace ID, or event type |
| Timestamp | Timestamp associated with the record according to producer or broker timestamp configuration |
| Partition | The partition storing the record |
| Offset | The position of the record within that partition |

Both key and value can be `null` depending on the use case. For example, a tombstone in a compacted topic uses a key with a `null` value to represent the logical deletion of a key.

## 2. Partitions and the Append-Only Log

### 2.1. A Partition Is an Ordered Log

Each partition is a sequence of records that Kafka appends to the end of the log. When a broker receives a new record for a partition, the record is written at the next position and assigned the corresponding offset. Kafka does not update old records in place in the way a relational database table typically does.

```mermaid
flowchart LR
    subgraph TOPIC[Topic: orders]
        subgraph P0[Partition 0]
            A0[Offset 0]
            A1[Offset 1]
            A2[Offset 2]
            A0 --> A1 --> A2
        end
        subgraph P1[Partition 1]
            B0[Offset 0]
            B1[Offset 1]
            B0 --> B1
        end
        subgraph P2[Partition 2]
            C0[Offset 0]
            C1[Offset 1]
            C2[Offset 2]
            C0 --> C1 --> C2
        end
    end
```

In this example, the `orders` topic has three partitions. Each partition has its own offset sequence starting from that partition's offset range. Offset `2` in Partition 0 has no ordering relationship with offset `2` in Partition 2. Kafka does not provide a global offset to order all records across a topic.

Append-only means normal writes add new records to the end of the log. This write pattern allows the broker to write data sequentially and efficiently, and lets consumers read by offset. It does not mean every record is kept forever: retention can delete old segments, and log compaction can remove older versions of a key according to topic policy.

### 2.2. Offset Is a Position Within One Partition

An offset is the integer identifying a record's position in a partition. When a consumer reads a partition, it uses the offset to know the next position to fetch. Offsets have the following characteristics:

- Unique only within a single partition, not unique across the entire topic.
- Not a global sequence number across partitions.
- Not necessarily equal to the number of records currently remaining in the log, because older records may have been removed by retention or compaction.
- A read position, not proof that business processing of the record succeeded.

Consider a topic with two partitions:

| Partition | Offset | Key | Value |
|---|---:|---|---|
| 0 | 0 | `customer-7` | `OrderCreated(1001)` |
| 0 | 1 | `customer-7` | `OrderPaid(1001)` |
| 0 | 2 | `customer-8` | `OrderCreated(1002)` |
| 1 | 0 | `customer-9` | `OrderCreated(1003)` |
| 1 | 1 | `customer-9` | `OrderCancelled(1003)` |

We can conclude that `OrderCreated(1001)` precedes `OrderPaid(1001)` in Partition 0. We cannot use offset `2` of Partition 0 to conclude that it occurred before or after offset `0` of Partition 1 without timestamps or additional business information.

Kafka also has related position concepts:

- **Log end offset (LEO):** The end position of the log recorded by a replica; this is the next position that can be assigned to a new record.
- **High watermark:** The boundary of records that have been replicated sufficiently to be eligible for standard consumers to read. It prevents reading data that has not yet been durably confirmed under the replication state.
- **Consumer position:** The next position the consumer intends to read in the current session.
- **Committed offset:** The position saved by a consumer group so it can resume after a consumer restart or rebalance.

The consumer position can move ahead of the committed offset. If the application stops before committing, records may be read again afterward. Therefore, offsets must be managed alongside the point at which business processing completes.

### 2.3. Log Segments and Indexes

A partition does not necessarily reside in a single giant file. Kafka divides the log into segments. The broker appends records to the active segment; when a size or time threshold is reached, the segment is closed and a new segment is created.

```mermaid
flowchart LR
    subgraph PARTITION[Partition 0]
        S0[Segment 00000000000000000000]
        S1[Segment 00000000000000000100]
        S2[Active segment]
        S0 --> S1 --> S2
    end
    S0 --- I0[Offset/time index]
    S1 --- I1[Offset/time index]
    S2 --- I2[Offset/time index]
```

Index files help the broker locate records faster when a consumer requests an offset. Segments are also an important unit for retention: when a segment is old enough or exceeds the size policy, Kafka can delete the entire eligible segment rather than modifying individual records inside it.

Splitting into segments helps Kafka manage large logs, recover, and clean up data efficiently. Thresholds such as `segment.bytes`, `segment.ms`, `retention.ms`, and `retention.bytes` affect how logs are split and retained.

## 3. How Does a Producer Choose a Partition?

A producer sends records to a topic. If the application only specifies the topic, the producer needs to select the target partition. How the partition is chosen directly affects ordering, load distribution, and data locality.

### 3.1. Key-Based Routing

When a record has a key, the default partitioner typically hashes the key to choose a partition. Records with the same key will go to the same partition under the same partitioner configuration and a stable partition count.

For example, using customer ID as the key:

```text
key=customer-7, value=OrderCreated(1001)  -> Partition 0
key=customer-7, value=OrderPaid(1001)     -> Partition 0
key=customer-7, value=OrderShipped(1001)  -> Partition 0

key=customer-9, value=OrderCreated(1003)  -> Partition 1
key=customer-9, value=OrderCancelled(1003) -> Partition 1
```

When all events for a customer go to the same partition, a consumer can process them in the order they were written to that partition. This is the common way to preserve ordering per aggregate, account, order, or device.

Key selection should be based on the business ordering boundary. If each order must be processed in order, `orderId` may be more appropriate than `customerId`. If state updates per account must be ordered, `accountId` may be a good key. A key with low cardinality or a single key generating too many events can create a hot partition.

### 3.2. Records Without a Key

If there is no key, the producer can distribute records across partitions to balance load. Modern Kafka client versions typically use sticky partitioning for keyless records to group records into batches before switching to another partition, improving batching efficiency.

Without a stable key, the application should not assume related records will always land in the same partition. If ordering per business entity is needed, choose a key that represents that entity.

### 3.3. Specifying the Partition Directly

The Producer API also allows specifying the partition directly in the record. This approach is useful for certain pre-partitioned streams, but it couples the application to the partition layout. Only use it when there is a clear reason and a mechanism to manage data distribution.

### 3.4. Changing the Partition Count Affects Keys

Increasing the partition count can increase parallel processing capacity, but it can also change the key-to-partition mapping. New records with the same key may be routed to a different partition than older records. In that case, the two partitions do not share ordering with each other.

For example, before expanding the topic, `order-42` was written to Partition 1. After increasing the partition count, the hash and new partition count may route `order-42` to Partition 4. A consumer reading Partition 4 has no guarantee that it will process after all older records for `order-42` still in Partition 1.

Therefore, increasing partitions must be treated as an ordering design change, not just a performance-tuning operation. If key-based ordering is a strict requirement, plan a migration or use a stable partitioning strategy suited to the data lifecycle.

## 4. Ordering: Where Does Kafka Guarantee Order?

Kafka guarantees record ordering within a single partition according to log append order. Kafka does not provide a total order across multiple partitions of the same topic.

| Scope | Guarantee |
|---|---|
| Single partition | Records are read in strictly increasing offset order |
| Multiple partitions in one topic | No global ordering across partitions |
| Same key, stable partition count and partitioner | Records are generally routed to the same partition, so order can be preserved within that partition |
| Same key after changing partition count | Not guaranteed by default to stay on the same partition between old and new data |
| Multiple consumer groups | Each group has its own progress; processing speed between groups can differ |

Kafka-level ordering also does not automatically guarantee business-completion ordering. If an application processes multiple records from the same partition asynchronously, tasks may finish out of order. If sequential processing is required, configure listeners and application logic appropriately, avoiding dispatching records with the same key to multiple uncoordinated parallel threads.

Several ways to preserve ordering:

- Choose a key representing the entity that needs ordering.
- Ensure events for that entity are written to the same partition.
- In the consumer, process sequentially per partition or per key using controlled coordination.
- During retries, avoid letting later events overtake earlier events if the business rules forbid it.
- Include a business version or sequence number in the payload if out-of-order events must be detected.

## 5. Consumer Groups and Parallel Processing

A consumer group is a set of consumers collaborating to read a topic and share its partitions. Within a consumer group, at any given time, a partition is assigned to at most one consumer. A single consumer can be assigned multiple partitions.

```mermaid
flowchart TB
    subgraph TOPIC[Topic: orders - 6 partitions]
        P0[Partition 0]
        P1[Partition 1]
        P2[Partition 2]
        P3[Partition 3]
        P4[Partition 4]
        P5[Partition 5]
    end
    subgraph GROUP[Consumer group: order-projection]
        C1[Consumer A]
        C2[Consumer B]
        C3[Consumer C]
    end
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
    P4 --> C3
    P5 --> C3
```

With six partitions and three consumers in a group, each consumer can receive two partitions. If the group has eight consumers, at least two consumers will receive no partitions and have no records to process from that topic. Therefore, the partition count sets an upper bound on read parallelism for a single consumer group on that topic.

One topic can be read by multiple independent consumer groups:

```mermaid
flowchart LR
    T[Topic: orders]
    T --> G1[Group: payment-service]
    T --> G2[Group: inventory-service]
    T --> G3[Group: analytics-service]
```

Each group has its own offsets. Consumers in `payment-service` might have read up to offset 900 while `analytics-service` has only read up to offset 650. One group reading a record does not remove it for other groups.

### 5.1. Rebalance

When a consumer joins or leaves a group, misses a heartbeat, or partitions change, Kafka may perform a rebalance to redistribute partitions. During a rebalance, reading or processing may pause temporarily depending on the protocol and consumer configuration.

Rebalances typically occur when:

- A consumer instance is scaled up or stopped.
- A consumer fails or does not send a heartbeat in time.
- The topic's partition count is increased.
- The group's subscription changes.

Applications need to handle partition revocation and reassignment. Do not hold onto partition-bound resources without releasing them when a consumer is revoked. For consumers with long processing times, design the poll loop, heartbeats, timeouts, and batch sizes appropriately to avoid unintended rebalances.

### 5.2. Consumer Offsets and Commits

A consumer group stores the committed offset for each topic-partition. This offset allows the group to resume reading after a restart or rebalance.

Suppose a consumer has read offsets `100`, `101`, and `102`:

- If it successfully processes all three records and then commits the next position `103`, subsequent reads can start from `103`.
- If it commits `103` before finishing processing and then crashes, records may be skipped on restart.
- If it finishes processing without committing and then crashes, records may be read again.

Therefore, committing offsets is part of delivery semantics design. Committing after processing generally supports at-least-once delivery but can cause duplicate processing; committing before processing risks losing processing. To avoid duplicate side effects, business logic requires idempotency or appropriate transaction/outbox coordination.

## 6. Partitioning and Replication: Two Different Goals

Partitioning splits data into multiple logs to increase scalability and parallel processing. Replication creates copies of each partition across multiple brokers to increase fault tolerance. The two mechanisms complement each other but do not replace each other.

Example of a topic with three partitions and a replication factor of three:

```mermaid
flowchart TB
    subgraph B1[Broker 1]
        P0L[P0 Leader]
        P1F[P1 Follower]
        P2F[P2 Follower]
    end
    subgraph B2[Broker 2]
        P0F[P0 Follower]
        P1L[P1 Leader]
        P2F2[P2 Follower]
    end
    subgraph B3[Broker 3]
        P0F2[P0 Follower]
        P1F2[P1 Follower]
        P2L[P2 Leader]
    end
```

Each partition has one leader handling normal read/write requests and followers replicating data from the leader. Replicas are distributed across different brokers to reduce risk if a broker fails. Kafka tracks the set of synchronized replicas called the ISR (in-sync replicas).

Key concepts:

- **Replication factor:** The number of replicas per partition. RF=3 means each partition has three copies, typically placed on three different brokers.
- **Leader:** The replica accepting write requests and coordinating reads according to configuration.
- **Follower:** A replica copying the log from the leader.
- **ISR:** The set of replicas keeping up with the leader according to Kafka's synchronization criteria.
- **`acks`:** The acknowledgment level required by the producer before considering a send successful.
- **`min.insync.replicas`:** The minimum number of in-sync replicas required for the broker to accept writes when the producer uses `acks=all`.

For example, with RF=3, `min.insync.replicas=2`, and the producer set to `acks=all`: writes are accepted only when enough ISRs are available. If the ISR shrinks below two, the broker rejects writes to avoid acknowledging data with lower replication than the policy requires. This trades continuous write availability during failures for stronger data durability.

Increasing the replication factor does not increase the partition count or consumer parallelism. Conversely, increasing partitions does not automatically create more data copies. When designing a topic, choose the partition count for throughput and concurrency, and choose the replication factor for fault tolerance.

## 7. Retention and Log Compaction

The append-only log is the write model, while retention and compaction determine how old data is kept. Kafka supports common log cleanup policies:

### 7.1. Delete Retention

With `cleanup.policy=delete`, Kafka retains records according to configured time or size limits. When a segment becomes eligible for expiration, the broker can delete that segment.

Example:

```properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=-1
```

`604800000` milliseconds equals seven days. `retention.bytes=-1` means no size limit is configured under this setting. Actual deletion timing also depends on segment boundaries and log cleanup cycles, so `retention.ms` should not be treated as an exact per-record expiration timer.

### 7.2. Log Compaction

With `cleanup.policy=compact`, Kafka retains the latest version per key in the compacted log. This is useful for topics storing current state such as device configurations, customer profiles, or account states.

Example records:

| Offset | Key | Value |
|---:|---|---|
| 0 | `account-1` | `balance=100` |
| 1 | `account-2` | `balance=50` |
| 2 | `account-1` | `balance=130` |
| 3 | `account-1` | `balance=120` |

After compaction, Kafka can remove older versions of `account-1` and keep the latest version `balance=120`, along with the latest record for `account-2`. Compaction runs in the background and does not necessarily delete older records immediately when a new record is written.

A record with a key and a `null` value in a compacted topic is called a tombstone. A tombstone represents the logical deletion of that key; it is retained for a configured period so consumers have an opportunity to observe the deletion, after which it can be removed by compaction.

### 7.3. Combining Delete and Compact

A topic can be configured with `cleanup.policy=compact,delete` to both compact by key and bound data age. Policy choice depends on the purpose:

| Need | Commonly Suitable Policy |
|---|---|
| Retain event history for a period of time | `delete` |
| Maintain the latest state per key | `compact` |
| Maintain the latest state while still bounding retention time | `compact,delete` |

Do not use a compacted topic if business requirements demand retaining every event version as a complete audit log. Compaction can remove older versions by key.

## 8. Hands-On Practice with Kafka CLI

The examples below assume Kafka is running and the bootstrap endpoint is `localhost:9092`. Replace it with the address appropriate for your environment. Creating a topic with a replication factor of three requires a cluster with at least three brokers; if you only have one broker for a local lab, change the replication factor to one.

### 8.1. Create and Describe a Topic

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders \
  --partitions 3 --replication-factor 3
```

Inspect the topic structure:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
```

The describe output shows the partition count, leader, replicas, and ISR for each partition. Observe how partitions are distributed across brokers.

### 8.2. Send Keyed Records

```bash
kafka-console-producer.sh --bootstrap-server localhost:9092 \
  --topic orders \
  --property parse.key=true \
  --property key.separator=:
```

Enter the following lines, each representing one record:

```text
order-1001:OrderCreated
order-1002:OrderCreated
order-1001:PaymentAuthorized
order-1001:OrderPacked
order-1002:OrderCancelled
```

The producer splits the part before `:` as the key and the part after as the value. Records with key `order-1001` will be routed to the same partition while the partitioner configuration and partition count remain unchanged.

### 8.3. Read Records with Partition and Offset

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

Observe the printed key, partition, and offset. Records with the same key should appear in the same partition. The display order when a consumer reads multiple partitions concurrently is not a global order across the topic.

Note that `--from-beginning` generally only applies when the group does not yet have an appropriate committed offset. If you reuse a group that already has commits, the consumer will resume from its saved offset instead of automatically rewinding to the start of the log.

### 8.4. Inspect a Consumer Group

Run a consumer with an explicit group name, then open another terminal:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders --group order-projection \
  --from-beginning \
  --property print.partition=true \
  --property print.offset=true
```

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection
```

The command displays each partition, current offset, log end offset, and group lag. Lag is the difference between the readable end of the log and committed progress; it is a useful metric for monitoring how well the consumer keeps up with data.

### 8.5. View and Alter Topic Configurations

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
```

Example of setting a seven-day retention:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders \
  --alter --add-config retention.ms=604800000
```

Example of enabling compaction for a separate state topic:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic account-state \
  --partitions 3 --replication-factor 3 \
  --config cleanup.policy=compact
```

Do not enable compaction on `orders` if the requirement is to retain every event version during the retention period.

## 9. Spring Kafka Integration

Spring Kafka provides `KafkaTemplate` for producers and `@KafkaListener` for consumers. Record keys should be chosen consistently with business ordering requirements.

### 9.1. Application Configuration

Example simple string configuration in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    consumer:
      group-id: order-projection
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
```

`auto-offset-reset=earliest` is used when the group does not yet have a valid committed offset. It does not force a consumer that already has offsets to rewind to the beginning of the topic.

### 9.2. Send Records with Order ID as Key

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventPayload) {
        kafkaTemplate.send("orders", orderId, eventPayload);
    }
}
```

The second parameter of `send` is the key. Events with the same `orderId` are routed to the same partition while the partition count and partitioner remain stable. If a single shared key is used for all orders, all load may concentrate onto one partition; therefore, choose a key with appropriate distribution.

### 9.3. Read Partition and Offset in a Consumer

```java
@Component
public class OrderEventConsumer {

    @KafkaListener(topics = "orders", groupId = "order-projection")
    public void consume(ConsumerRecord<String, String> record) {
        System.out.printf(
            "partition=%d offset=%d key=%s value=%s%n",
            record.partition(),
            record.offset(),
            record.key(),
            record.value()
        );
        // Perform business processing here.
    }
}
```

`ConsumerRecord` provides the partition, offset, key, and value so the application can log, trace, or apply business logic. In real applications, decide when to commit offsets based on processing outcomes and retry policies; do not treat callback invocation as proof that business processing of the record has completed.

## 10. How to Choose the Number of Partitions

The partition count impacts parallel processing, data distribution, broker resources, and operational complexity. There is no single number that fits every topic.

When estimating, consider:

1. **Producer throughput:** Records per second and average size per record.
2. **Consumer throughput:** How many records per second one consumer can process with real business logic.
3. **Desired parallelism:** Number of consumers needed concurrently in one group.
4. **Ordering:** Number of keys and the scope of business ordering to preserve.
5. **Replication and storage:** Replication factor multiplies storage usage and network traffic.
6. **Operations:** Many partitions increase metadata, log files, leader election overhead, and rebalance cost.

For example, if one consumer processes an average of 500 records/second and the system needs to reach 2,000 records/second for a group, an initial estimate might require at least four partitions if load is evenly distributed. Afterward, benchmark with real record sizes, batching, I/O, business processing, and replication.

This estimate is only a starting point. If keys are skewed, a single hot partition can become a bottleneck even when the total partition count is large enough. Measure throughput and lag per partition before deciding to scale out.

## 11. Common Design Mistakes

| Issue | Consequence | Resolution |
|---|---|---|
| Assuming offset is a topic-wide sequence | Misordering events across partitions | Compare offsets only within the same topic-partition; use timestamps or business sequence numbers if broader correlation is needed |
| Using an unsuitable key | Related events split across partitions or create a hot partition | Choose the key based on the aggregate requiring ordering and verify key distribution |
| Increasing partitions without evaluating ordering | New records for a key may go to a different partition | Plan partitioning changes and test the event flow |
| Creating more consumers than partitions | Excess consumers have no partitions to read | Match consumer count to the partition count and actual load |
| Confusing partitions with replicas | Expecting more partitions to increase fault tolerance | Choose partitions for concurrency; choose replication factor for fault tolerance |
| Committing offsets before processing succeeds | Records may be skipped if the application crashes | Commit after processing or use appropriate transactions/idempotency |
| Enabling compaction on event history | Older versions may be removed | Use `delete` for event histories requiring full retention; use `compact` for key-based state |
| Choosing too many partitions | Increases resource and administrative overhead | Estimate from throughput, consumer concurrency, and benchmarks |

## 12. Practice Exercises and Self-Check Questions

### Exercise 1: Observe Partitions and Offsets

1. Create a topic `orders-lab` with three partitions.
2. Send at least ten records, including multiple records using the same key `order-1`.
3. Read from the beginning and print key, partition, and offset.
4. Identify which partition contains the records for `order-1`.
5. Explain why offset `5` in Partition 0 cannot be directly compared with offset `2` in Partition 1.

### Exercise 2: Consumer Groups and Parallelism

1. Create a topic with six partitions.
2. Start three consumers in the same group `lab-workers`.
3. Check the assignment via application logs or `kafka-consumer-groups.sh --describe`.
4. Start a fourth consumer and observe the rebalance.
5. Start a total of seven consumers and identify which consumer has no partition.

### Exercise 3: Retention and Compaction

1. Create topic `account-state` with `cleanup.policy=compact`.
2. Send multiple records with the same key but different values.
3. Observe the log before and after compaction has had time to run.
4. Send a tombstone for a key and look up how long tombstones are retained.
5. Compare with topic `orders-lab` using `cleanup.policy=delete`.

### Self-Check Questions

1. How does a topic differ from a partition?
2. Why cannot offsets be used as a global order for a multi-partition topic?
3. When should `orderId` be used as the key? When is `customerId` more appropriate?
4. Why can increasing the partition count affect ordering for a key?
5. How many consumers in a single consumer group can actively process a topic with six partitions concurrently?
6. Which two distinct problems do partitioning and replication solve?
7. When should you choose `delete`, `compact`, or `compact,delete`?
8. Why does a committed offset not equate to completed business processing if an application commits at the wrong time?

By understanding that a topic is a logical stream, a partition is an ordered log, and an offset is a position within each log, you can design keys, parallelism, consumer groups, and storage policies suited to your event streaming system's requirements.
