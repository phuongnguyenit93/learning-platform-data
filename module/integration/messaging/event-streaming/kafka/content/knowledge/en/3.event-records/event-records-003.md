# How keys affect partitioning and processing order

## Why does a record need a key?

A Kafka record typically consists of key, value, timestamp, and headers. The value contains the event data; the key tells Kafka which entity or logical group the record belongs to. The key is commonly used to select a partition so that related events go into the same partition and are read in offset order.

For example, an order may emit `OrderCreated`, `OrderPaid`, `OrderPacked`, and `OrderShipped`. If the producer uses `orderId` as the key for all events of that order, Kafka routes them to the same partition as long as partitioning remains stable. When reading the partition, the consumer receives the records in the order they were written to the log.

This is a critical design decision in a Kafka system. The key impacts load distribution, parallelism, business ordering, and how data is compacted. A well-chosen key enables consumers to process the exact scope of data that requires sequential execution; an unsuitable key can create a hot partition or scatter events that need ordering.

## 1. How does Kafka choose a partition for a record?

### 1.1 Partition decision flow

When a producer sends a record, the partition is determined in the following general priority order:

1. If the producer specifies an explicit partition in `ProducerRecord`, that partition is used.
2. If no partition is specified but the record has a key, the producer's partitioner selects a partition based on the key.
3. If the key is `null`, the default partitioner distributes the record using the strategy for keyless records. Modern Kafka Java producers typically use sticky partitioning to group records into one partition for a batching window before switching to another partition.
4. If the application configures a custom partitioner, the partition selection rules may differ.

```mermaid
flowchart TD
    R[Producer creates record] --> P{Partition specified?}
    P -->|Yes| X[Keep specified partition]
    P -->|No| K{Key has value?}
    K -->|Yes| H[Partitioner computes partition from key]
    K -->|No| N[Partitioner distributes keyless record]
    X --> B[Broker writes record to partition]
    H --> B
    N --> B
```

The key point to remember is that the key is not a partition name. The key is input data for the partitioner; the partitioner decides which partition the record is written to.

### 1.2 Keys are hashed to select a partition

With the Java producer and default partitioner, the key is serialized into bytes before calculation. The partitioner applies a hash function to the key bytes and maps the result to the available partition count. Conceptually, this can be visualized as:

\[
partition = positive(hash(serializedKey)) \bmod partitionCount
\]

In the Kafka Java client, the default algorithm for keys typically uses Murmur2 on the serialized bytes. The formula above illustrates the concept; exact details depend on the client version, partitioner, and application configuration.

For example, if topic `orders` has 6 partitions, records with key `order-1001` are mapped to a deterministic partition, such as partition 4. As long as the key and serialization remain unchanged, subsequent records with the same key will continue going to partition 4 while the partition count and partitioner stay the same.

| Record key | Illustrative partition | Meaning |
|---|---:|---|
| `order-1001` | 4 | Events of order 1001 share the same partition stream |
| `order-1002` | 1 | Order 1002 can be processed in parallel with order 1001 |
| `order-1003` | 5 | Order 1003 can be processed independently |
| `order-1001` | 4 | Next record of order 1001 continues to partition 4 |

The partition numbers in the table are illustrative examples only. Do not manually compute or hard-code partitions from key names; let the producer and partitioner handle it unless the system explicitly requires a custom partitioner.

### 1.3 Why does a `null` key behave differently?

When the key is `null`, the producer has no identifier to group related records into the same partition. The default partitioner in modern Kafka Java clients typically uses sticky partitioning: picking one partition and sending multiple records to it to leverage batching, then switching to another partition. Exact behavior may vary by client version and configuration.

This distributes keyless records while still forming batches efficiently. However, `null`-key records have no guarantee that records belonging to the same entity will land in the same partition. If the business logic requires ordering per order, account, or customer, provide the corresponding key.

### 1.4 The key serializer must be stable

The partitioner operates on serialized bytes, not directly on the semantics of the Java object. Therefore, two objects representing the same ID that serialize to different byte sequences can end up in different partitions.

For example, if `orderId` is serialized with `StringSerializer` in one place and with a JSON serializer using a different structure or encoding in another, the hash result may differ. Standardize the data type and serializer for keys across producers. For composite keys, establish a stable, versioned serialization rule shared across services.

## 2. How do keys create ordering within a partition?

### 2.1 Kafka guarantees ordering at the partition scope

Each partition is an ordered log. Records written to a partition receive offsets; consumers read records in the offset order of that partition.

```mermaid
flowchart LR
    P[Producer] --> A
    P --> B
    P --> C
    subgraph TopicOrders[Topic: orders]
      direction TB
      A[Partition 0: offset 0, 1, 2]
      B[Partition 1: offset 0, 1, 2]
      C[Partition 2: offset 0, 1, 2]
    end
    A --> C0[Consumer reads partition 0]
    B --> C1[Consumer reads partition 1]
    C --> C2[Consumer reads partition 2]
```

Kafka does not establish a global order across partitions. Offset 8 of partition 0 and offset 8 of partition 2 are two independent positions; you cannot determine which record happened first simply by comparing those two offsets.

If all events for an order have the same key and are written to the same partition, a consumer can read the event sequence of that order in log order. This is the basis for processing order states, account balances, or an entity's lifecycle.

### 2.2 Keys preserve entity-level ordering

Suppose an order has the following sequence of events:

| Expected business order | Event | Key |
|---:|---|---|
| 1 | `OrderCreated` | `order-1001` |
| 2 | `OrderPaid` | `order-1001` |
| 3 | `OrderPacked` | `order-1001` |
| 4 | `OrderShipped` | `order-1001` |

Because the key is identical, the default partitioner maps these records to the same partition as long as partition count, key serializer, and partitioner do not change. A consumer reading the partition by offset can update the order state sequentially.

Conversely, if a producer uses a new random UUID for every event as the key, events of the same order can fall into different partitions. The consumer no longer has a single ordered stream for that order. A UUID is still useful as an `eventId` to identify the event, but is not necessarily a suitable key for partitioning.

### 2.3 Order is determined when the record is written, not by business timestamp

Offset order reflects the order in which records are appended to the partition. It does not automatically sort by `createdAt`, sender machine time, or when the business event occurred.

If two producers both emit events for the same `orderId`, Kafka still routes them to the same partition when using the same partitioner and key. However, if two producers send concurrently, the order in the log depends on the order in which the broker receives and appends the records. Kafka cannot infer the before/after relationship between two events solely from business timestamps.

When causal ordering matters, the application must coordinate event emission at the source, such as having a single sequential producer per aggregate, using an incrementing sequence/version for the entity, or checking the version before updating state. Do not treat client machine timestamps as an absolute source of order because clocks across machines can drift.

## 3. Choosing a key based on business requirements

The key should represent the scope within which the system must maintain order or co-locate distribution. There is no single right key for every topic; start from the question: which records must not overtake one another?

| Business requirement | Typically suitable key | Rationale and trade-off |
|---|---|---|
| Preserve order lifecycle ordering | `orderId` | All events of one order share a partition; multiple orders remain parallel |
| Preserve account update ordering | `accountId` | Balance changes for one account share the same processing stream |
| Serialize events per customer | `customerId` | Events of the same customer are grouped; high-volume customers can create a hot partition |
| Maintain device state | `deviceId` | Telemetry or state events of the same device are consistently routed |
| Record independent data without entity ordering | Can use `null` or load-distributing key | Leverages batching and parallelism; no entity grouping guarantee |

### 3.1 Choosing a key with sufficient cardinality

If every record uses the same key such as `all-orders`, every record goes into the same partition. A topic might have dozens of partitions, yet most of the load concentrates on a single partition. This is the hot partition phenomenon.

On the other extreme, a random key per record spreads load well but loses entity-level ordering. Choose a key with cardinality suited to the number of entities and ordering requirements. An order-event topic typically uses `orderId`; an account-state topic typically uses `accountId`.

### 3.2 Balancing ordering and throughput

Within a consumer group, a partition at any time is assigned to only one consumer in the group. Thus, the partition count limits the group's maximum parallelism for that topic. However, increasing partitions does not let a single key be processed in parallel while still preserving order; records of that key must still flow through one partition stream.

If a particular customer or account has disproportionate traffic, its key can overload the partition holding that key while other partitions remain idle. Monitor per-partition record/byte rates and consumer lag to detect this condition.

A shard component can be added to the key to split a hot entity across multiple streams, such as `customerId + shardId`. However, this breaks total ordering across shards of the same customer. Apply this only when business logic permits parallel processing and has an appropriate aggregation or synchronization step.

### 3.3 Composite keys

Sometimes ordering scope is defined by multiple fields. For example, a system needs independent ordering per product within each warehouse. The key could be `warehouseId:productId`:

```text
warehouse-01:product-100
warehouse-01:product-200
warehouse-02:product-100
```

You must standardize the delimiter, case normalization, encoding, and empty-value handling. If producers construct keys differently for the same logical entity, events will be scattered. For sensitive or lengthy keys, consider a stable, compact identifier rather than placing full business data in the key.

## 4. Java and Spring Kafka examples

### 4.1 Sending records with `orderId` as the key

With Spring Kafka, the `send(topic, key, value)` overload lets you pass the key explicitly:

```java
public record OrderEvent(
        String orderId,
        String eventType,
        long sequence,
        Instant occurredAt
) {}

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, OrderEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderEvent event) {
        kafkaTemplate.send("orders", event.orderId(), event);
    }
}
```

The producer sends `OrderCreated`, `OrderPaid`, and `OrderShipped` for the same order with the same `orderId`. The producer must configure a consistent key serializer, such as `StringSerializer` if the key is a string.

### 4.2 Reading key and record on the consumer

A consumer can accept `ConsumerRecord` to access key, partition, and offset:

```java
@KafkaListener(topics = "orders", groupId = "order-projection")
public void consume(ConsumerRecord<String, OrderEvent> record) {
    String orderId = record.key();
    int partition = record.partition();
    long offset = record.offset();
    OrderEvent event = record.value();

    // Update the projection for orderId in partition record order.
}
```

In this example, `record.key()` is the key sent by the producer; `record.partition()` and `record.offset()` show the record's position in the log. If the consumer processes asynchronously by offloading records to multiple threads that finish arbitrarily, side effects can occur out of order even though Kafka delivered records in offset order. When sequentiality is needed, process sequentially per partition or design application-level serialization.

### 4.3 Sending to an explicit partition

The Kafka API allows a producer to specify a partition directly:

```java
ProducerRecord<String, OrderEvent> record =
        new ProducerRecord<>("orders", 2, event.orderId(), event);

kafkaTemplate.send(record);
```

This bypasses automatic partition selection by the partitioner for the record. It can be useful in specialized pipelines, but hard-coding partitions in code couples the application to the topic topology. If the partition count changes or producers use different rules, the same key can be written to multiple partitions and lose key-based ordering. Explicit partition assignment requires a shared convention and a clear operational plan.

## 5. Changes that can send a key to a different partition

### 5.1 Increasing the partition count

With a partitioner based on hashing modulo partition count, changing `partitionCount` can map a key to a different partition. Old records stay in the old partition; new records may land in a new partition. When that happens, two parts of the same event sequence can be processed independently by consumers, breaking the single Kafka-guaranteed order.

For example, a topic initially has 4 partitions. After increasing to 8, the modulo result can change for some keys. Not every key is guaranteed to change partitions, but applications must treat partition count changes as changes capable of affecting ordering.

If key-based ordering is a strict requirement, plan scaling ahead of time: create a new topic with the target topology, switch producers/consumers at a business milestone, drain or reconcile old data, and then cut over completely to the new topic. A custom partitioner using stable mapping can be an option in specialized systems, but must be tested and deployed consistently across all producers.

### 5.2 Changing the key or key serializer

Switching from `orderId` to `customerId` changes the ordering scope. Changing the serializer or key normalization can also alter the input bytes to the hash function. Producers must standardize key rules throughout the topic's lifecycle.

If a key change is necessary, treat it as a data contract change. You can create a new topic, perform controlled dual-publishing during migration, or build a forwarding pipeline with reconciliation. Avoid letting different producer versions silently use two key formats for the same event.

### 5.3 Changing the partitioner

A custom partitioner can distribute by region, tenant, event type, or business rules. However, all producers writing to the same topic must use the same algorithm, the same input data, and the same rule version. Otherwise, the same key can be sent to different partitions.

## 6. Limitations to understand regarding ordering

### 6.1 Kafka does not sort an entire topic

A multi-partition topic has no global order. If a business process requires every record to be processed in a single strict sequence, you may need a single partition or an application-level serialization mechanism. A single partition simplifies ordering but limits parallelism and throughput.

### 6.2 Same partition alone does not solve all race conditions

The key puts records into the same partition; it does not automatically guarantee that operations in databases, HTTP APIs, or external systems complete in order. Consumers might read records in offset order yet process asynchronously, call external services with varying latencies, or commit offsets improperly.

To preserve business state, consumers can use an aggregate's sequence/version, check the current version before updating, or record an inbox/event ID to prevent duplicate processing. With parallel processing, design internal queues per partition or per key so operations for the same entity remain sequential.

### 6.3 Retries and dead-letter topics can alter observed order

When a failing record is retried after a delay or routed to a retry topic, subsequent records in the partition may continue being processed depending on the error handler configuration. When the failed record is replayed later, consumers may observe side effects in a different order from the original offset order.

If business ordering is strict, decide explicitly whether to pause the partition on error or allow temporary skipping with compensating handling. With Spring Kafka, review `DefaultErrorHandler`, backoff, dead-letter topics, and retry topic mechanisms according to the exact version in use. Do not enable retries independently of ordering requirements.

### 6.4 Producer retries and send ordering

When a producer sends multiple concurrent requests and encounters retriable errors, producer configuration affects append order. An idempotent producer handles retries more safely and maintains order under supported configuration conditions. Use an idempotence configuration suitable for your Kafka client version and avoid disabling necessary constraints such as `max.in.flight.requests.per.connection` when ordering is required.

Even with idempotence enabled, it does not determine business order between two independent producers emitting events for the same key. The data source must still establish who has the authority to emit the next version of the entity.

## 7. Keys are also used for log compaction

Beyond partitioning, the key also plays a role in log compaction. For a topic with `cleanup.policy=compact` enabled, Kafka uses the key to identify records belonging to the same logical entity and retains the latest value per key during compaction. A record with a key and a `null` value can act as a tombstone indicating deletion of the key.

For example, a `customer-state` topic can use `customerId` as the key. Each record updates the latest state of that customer. A consumer building a state cache can read the log and obtain the latest value for each key after compaction takes place.

Compaction does not mean old records vanish immediately; cleanup runs in the background and depends on configuration. If a topic must retain full event history, choose an appropriate retention policy and do not rely on compaction as a complete historical archive.

## 8. How to verify key design in practice

Before taking a topic to production, verify the following points:

1. **Ordering scope:** Identify exactly which entity requires sequential processing: order, account, customer, device, or another grouping.
2. **Stable key:** Do all events for the same entity use the same key and the same serialization rule?
3. **Load distribution:** Will key cardinality, per-key frequency, and payload size overload certain partitions?
4. **Partition count:** Does the partition count support desired parallelism without breaking the ordering plan when scaling?
5. **Concurrent producers:** Do multiple producers emit for the same key? If so, which source establishes business order?
6. **Consumer:** Does the consumer process sequentially within a partition or hand off records to asynchronous processing that could reorder them?
7. **Retry:** Do retry, backoff, and dead-letter policies preserve or intentionally relax ordering as required?
8. **Contract changes:** If changing key, serializer, partitioner, or partition count, what is the migration and reconciliation plan?

In operations, monitor per-partition record/byte-in rates, per-partition consumer lag, processing time, and error rates. Total topic lag can hide a hot partition; per-partition metrics help pinpoint the key or key group causing skew.

## 9. Common key design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using a new UUID per event as the key | Events of the same entity get scattered, making ordering hard to maintain | Use entity ID as the key; keep UUID separately in the payload as event ID |
| Using a single fixed key for all records | One partition absorbs nearly all load | Choose a key with entity-level cardinality |
| Using `null` key when entity ordering is needed | No stable routing by entity | Provide a clear business key |
| Different producers serialize the key differently | Same entity may land in different partitions | Standardize key type and serializer |
| Increasing partitions without evaluating mapping | A key may shift partitions and lose ordering across the change boundary | Plan migration or keep topology stable |
| Uncontrolled asynchronous consumer processing | Side effects may complete out of order | Serialize per partition/key or check sequence |
| Retrying failed records without considering ordering | Later records may complete before failed records | Choose pause, retry, or compensation policy per business requirements |

## Conclusion

The key is the signal Kafka uses to group related records into a partition. With the default partitioner, the key is serialized and hashed to select a partition; the same key continues landing in the same partition as long as the key serializer, partitioner, and partition count remain unchanged. Because Kafka guarantees order within each partition, choosing an appropriate key preserves ordering for an entity such as an order or account while allowing different entities to be processed in parallel.

When designing a Kafka topic, select the key based on business ordering scope, evaluate cardinality and hot partition risk, standardize serializers across producers, and carefully assess the impact of increasing partitions or changing the partitioner. Then check the consumer, retries, and external side effects as well: Kafka can deliver records in offset order, but the application must preserve that order across the entire processing pipeline.
