# Scope of Ordering Guarantees Within a Single Partition

## Lesson Objectives

Kafka is often used for event streams where processing order matters: an order must be created before payment, an account must be opened before balance changes, or a device reports status changes over time. To design correctly, you need to understand exactly where Kafka guarantees order and which application layers can alter that order.

After this lesson, you will be able to:

- Explain record ordering by offset within a partition and the limits of this guarantee.
- Distinguish append order, send order, timestamps, and business order.
- Select message keys to group events of the same entity into a single partition.
- Configure producers so retries do not reorder records under conditions supported by Kafka.
- Preserve order when consumers process concurrently, retry, commit offsets, and undergo rebalances.
- Identify scenarios where no global ordering exists across multiple partitions.

## 1. Within What Scope Does Kafka Guarantee Ordering?

### 1.1. A Partition Is an Ordered Log

Each Kafka partition is a log. The broker appends records to the log and assigns each record an offset. The offset determines position within that partition; a record with a smaller offset precedes a record with a larger offset in the log.

Example topic `orders` with two partitions:

```text
Topic: orders

Partition 0                         Partition 1
offset 0  OrderCreated(A)            offset 0  OrderCreated(B)
offset 1  PaymentRequested(A)        offset 1  OrderCreated(C)
offset 2  OrderPaid(A)               offset 2  PaymentRequested(B)
offset 3  OrderShipped(A)            offset 3  OrderCancelled(C)
```

Kafka preserves record order within each partition. A consumer reading partition 0 observes records in offset order 0, 1, 2, 3; a consumer reading partition 1 likewise observes that partition's offset order 0, 1, 2, 3.

### 1.2. No Total Ordering Across Partitions

There is no global offset to compare a record in partition 0 with a record in partition 1. Kafka can serve two partitions concurrently on different brokers; a consumer group can also assign them to different consumers.

For example, `OrderPaid(A)` in partition 0 may be processed by a consumer before `OrderCreated(B)` in partition 1, even if both records were produced at nearly the same time. This is not a Kafka ordering violation because the two records belong to two independent logs.

| Scope | What Does Kafka Guarantee? |
|---|---|
| Single partition | Records are stored and read in partition offset order |
| Multiple partitions in the same topic | No default global ordering across partitions |
| Multiple topics | No default global ordering across topics |
| Multiple clusters | No shared ordering automatically maintained by Kafka |

Therefore, when a business requirement states "events must be in order," ask precisely whose order—**which entity's** order—is required. If you only need to keep changes for a single order, account, or device in sequence, you can use a key to group that entity's events into the same partition. If the business requires system-wide ordering, a coordinator or a separate sequential stream is required; adding more consumers does not create global order.

### 1.3. Offset Is Log Order, Not a Clock

Offsets increase with append position within a partition. Timestamp is a separate attribute: it can be `CreateTime` sent by the producer or `LogAppendTime` assigned by the broker depending on configuration.

Do not sort records solely by timestamp and conclude that is Kafka order. Two records can have identical timestamps, clocks across machines can drift, and an older event may arrive late. Within a partition, offset is the source of truth for log order.

Offsets are also not always contiguous sequence numbers observed by an application. Aborted transactions, control records, compaction, and read rules such as `read_committed` can cause consumers to observe gaps in offsets. Such gaps do not mean Kafka reordered records.

## 2. Using Keys to Preserve Per-Entity Ordering

### 2.1. Choosing Keys by the Entity Requiring Serialization

A producer can send a record with a key. With the default partitioner in typical configurations, the key is serialized into bytes and used to choose a partition. Records with the same key are generally routed to the same partition while the topic keeps the same partition count and producers use the same partitioning rules.

Example with the `orders` topic:

```text
key = orderId

OrderCreated(ORD-101)       -> partition 2
PaymentRequested(ORD-101)   -> partition 2
OrderPaid(ORD-101)          -> partition 2
OrderShipped(ORD-101)       -> partition 2

OrderCreated(ORD-202)       -> partition 0
PaymentRequested(ORD-202)   -> partition 0
OrderCancelled(ORD-202)     -> partition 0
```

Events for the same order are appended to the same log. Different orders can still be processed concurrently on different partitions.

Common key choices:

| Data Stream | Suitable Key When Ordering Needed By | Considerations |
|---|---|---|
| `orders` | `orderId` | A single order can emit multiple events |
| `account-transactions` | `accountId` | All balance changes for an account must be serialized |
| `inventory-events` | `sku` or `warehouseId + sku` | Choose the exact inventory scope requiring sequential updates |
| `device-telemetry` | `deviceId` | Each device has its own sequence; avoid an overly hot key |
| `customer-events` | `customerId` | Group by customer only if the business truly requires that order |

The key should represent the unit requiring sequential processing, not simply the easiest field to grab from the payload. For instance, if inventory is tracked per warehouse and SKU, using `sku` alone groups all warehouses into one partition; combining `warehouseId` and `sku` may fit better if each warehouse has independent state.

### 2.2. A Key Is Not a Global Kafka Lock

Kafka does not understand key semantics. Kafka only receives bytes produced by the serializer and applies the partitioner. If two producers serialize the same ID into different bytes, use different partitioners, or explicitly select different partitions, records may not land in the same partition.

Things to verify:

- Is the key actually set on every related record?
- Do producers serialize the key in the same way?
- Do producers use the same partitioner and partitioning configuration?
- Does any code specify the partition directly, bypassing the partitioner result?
- Does the topic change its partition count during operation?

If the key is `null`, the producer has no identifier to group by entity. The partitioner may distribute records using another strategy, such as sticky partitioning to leverage batching. Do not rely on keyless records accidentally landing in the same partition to guarantee business ordering.

### 2.3. Changing the Partition Count Can Change a Key's Partition

With the default partitioner based on key hash and partition count, increasing the partition count can map a key to a different partition. Older events for an order may reside in the old partition while new events go to the new partition.

Illustrative example:

```text
Before increasing partitions:
  hash(orderId) -> partition 1 of 3 partitions
  OrderCreated -> P1
  OrderPaid    -> P1

After increasing partitions:
  hash(orderId) -> partition 4 of 6 partitions
  OrderShipped -> P4
```

Consumers have no shared offset sequence to merge `P1` with `P4`. Thus, increasing partitions is a topology change that can affect key-based ordering. Before expanding a topic, determine ordering requirements, how the partitioner maps keys, and the data transition strategy.

If long-term stable mapping is needed, consider a custom partitioner, a new topic/version, or a controlled migration process. Each approach requires design and testing; do not assume key partition assignment remains invariant across all changes.

### 2.4. Hot Keys and Parallelism Limits

Grouping all events of an entity into a single partition preserves order, but it also limits parallel processing for that entity. A key with very high traffic can create a **hot partition** while other partitions sit idle.

For example, if all transactions for a central account use the same `accountId`, those events must pass through one partition to preserve order. Adding consumers or increasing partitions does not enable the same key to be processed in parallel while keeping a single strict sequence.

This is a business and architectural decision: preserve per-entity order or spread load by splitting the entity. Only split a key into multiple shards when the business allows those shards to be independent; if they must be merged back together, clear synchronization rules are required.

## 3. Preserving Order on the Producer Side

Kafka can only preserve the order of records appended to a partition. The producer must send them in the desired order and handle retries properly.

### 3.1. Sending Related Events to the Same Partition

Example producer using `orderId` as the key:

```java
ProducerRecord<String, String> created = new ProducerRecord<>(
    "orders", "ORD-101", "{\"eventType\":\"OrderCreated\"}"
);

ProducerRecord<String, String> paid = new ProducerRecord<>(
    "orders", "ORD-101", "{\"eventType\":\"OrderPaid\"}"
);

producer.send(created);
producer.send(paid);
```

Both records share the same key, so the default partitioner typically selects the same partition as long as topology and configuration remain unchanged. Their append order in that partition then becomes the basis for consumer reads.

However, two `send()` calls do not mean the application has received write acknowledgments in order. `send()` is asynchronous; results are reported via callbacks or when waiting on a `Future`. If the application needs to know an event was accepted by the broker before generating the next event, it must explicitly control send flow and acknowledgments.

### 3.2. Retries and Multiple In-Flight Requests

A producer can send multiple batch requests without waiting for every response. If one request fails transiently and is retried while a subsequent request succeeds, certain producer configurations can cause the later record to be appended before the retried record.

Kafka producers support idempotence to handle retries more safely and maintain ordering under supported configuration conditions. When ordering is needed, explicitly enable `enable.idempotence=true` and ensure related settings are compatible. With an idempotent producer, `acks` must be `all`, retries must be enabled, and `max.in.flight.requests.per.connection` must not exceed 5. Check the documentation for your Kafka client version, as defaults and configuration validation can differ across versions.

Example configuration:

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("key.serializer", "org.apache.kafka.common.serialization.StringSerializer");
props.put("value.serializer", "org.apache.kafka.common.serialization.StringSerializer");

props.put("enable.idempotence", "true");
props.put("acks", "all");
props.put("retries", Integer.toString(Integer.MAX_VALUE));
props.put("max.in.flight.requests.per.connection", "5");
```

Idempotence helps the producer avoid duplicate records caused by retries within a producer session and under Kafka's supported guarantees. It does not automatically merge publishes from multiple applications into a single business sequence, nor does it eliminate duplicates when an application actively re-sends the same event as a new send.

If idempotence is disabled, be especially careful with retries and multiple in-flight requests. When retries are enabled and `max.in.flight.requests.per.connection` is greater than 1, request failures can lead to reordered records. Setting at most one in-flight request avoids this type of reordering at the cost of lower throughput; enabling idempotence is usually the better choice when both retries and ordering are required.

### 3.3. Multiple Threads or Producers Publishing the Same Key

A single Java producer can be shared across multiple threads, yet that does not establish a clear business order between two concurrent threads. If thread A and thread B both send events for `ORD-101`, the order of competing calls can depend on thread scheduling and when each thread hands the record to the producer.

Even when all records share the same key and land in the same partition, Kafka only records the order in which the broker appends them. Kafka does not know that `OrderCreated` must precede `OrderPaid` based on event type meaning.

If multiple processes or producers emit events for the same entity, establish an ordering coordination point at the application layer. Common approaches:

- A single service owns event publishing for each aggregate.
- Transactional outbox writes events in the same transaction as data changes, and a publisher reads them in aggregate sequence order.
- Attach an incrementing `aggregateVersion` or sequence to events so consumers can verify order.
- Use a per-key queue/actor to serialize send operations for the same entity.

Do not rely on producer machine timestamps to resolve race conditions across multiple producers.

## 4. Preserving Order on the Consumer Side

Even when records are stored in proper order within a partition, a consumer can still complete business tasks out of order if the application processes concurrently without coordination.

### 4.1. Consumer Group Partition Assignment

Within a single consumer group, a partition is assigned to at most one consumer member at a time. One consumer can receive multiple partitions; multiple consumers in the group can process different partitions in parallel.

Example topic with four partitions and a group of two consumers:

```text
Topic: orders

P0 -----> Consumer A
P1 -----> Consumer A
P2 -----> Consumer B
P3 -----> Consumer B
```

Consumer A can read P0 and P1 sequentially; Consumer B can read P2 and P3 sequentially. There is no total ordering between P0 and P2. If a partition moves to another consumer during a rebalance, ownership changes, but the partition's log offset remains the source of order.

Adding more consumers only scales parallelism up to the number of assigned partitions. A group with more consumers than partitions will leave excess consumers unassigned. That does not allow multiple consumers in the same group to process a single partition concurrently.

### 4.2. `poll()` Is Ordered, but Worker Pools Can Reorder Completion

A Kafka consumer returns records ordered by partition and offset. However, if the application dispatches each record into a shared thread pool, a later record can finish before an earlier one:

```text
Consumer poll:
  P0 offset 10: OrderCreated
  P0 offset 11: PaymentRequested
  P0 offset 12: OrderPaid

Worker pool:
  offset 10 -> slow processing -> finishes last
  offset 11 -> fast processing -> finishes first
  offset 12 -> fast processing -> finishes second
```

The log remains in order 10, 11, 12, yet side effects in the database or external services may occur in order 11, 12, 10. This is a bug in the application's processing layer, not a Kafka ordering bug.

Implementation options:

- Process records sequentially on the consumer thread when throughput permits.
- Use a dedicated sequential queue/worker per partition.
- Use a key-partitioned executor so events for the same entity run sequentially while different keys run in parallel.
- If processing asynchronously, track completed offsets per partition and commit only up to the highest contiguous completed position.

### 4.3. Commit Offsets After Processing

Committing an offset records the reading progress of the consumer group. Typically, consumers commit **the next offset to read**. If the application commits offset 12 while the record at offset 11 has not finished processing, upon restart the consumer may resume from 12 and skip the incomplete work at 11.

When processing sequentially, the simple rule is to commit only after the record has been successfully processed. When processing concurrently, you must track completion status per partition and commit only through a contiguous sequence of completed offsets.

Example:

```text
Partition 0 received:       10   11   12   13
Completed processing:       OK   --   OK   OK

Offset 11 is not done yet, so commit must not pass 11.
Offsets 12 and 13 finishing early do not mark offset 11 as complete.
```

This rule prevents skipping unprocessed records. If a consumer crashes after executing side effects but before committing, records may be read again; therefore, side effects still require idempotency or appropriate transactional coordination.

### 4.4. Retries Can Block or Reorder Processing

Suppose offset 20 encounters a transient error, while offsets 21 and 22 are ready. If the application moves offset 20 to a retry topic with a long delay and continues processing the main partition, offsets 21 and 22 may be processed before offset 20.

There are two common strategies:

| Strategy | How It Works | Impact on Ordering |
|---|---|---|
| Blocking retry | Pause the partition or do not process subsequent records until the failing record succeeds or reaches a final decision | Preserves processing sequence, but can reduce partition throughput |
| Retry topic / delayed retry | Route the failed record to a retry flow and continue reading the main partition | Subsequent records can overtake the record being retried |

If strict per-aggregate ordering is mandatory, blocking retries or per-key retry mechanisms may be more suitable. If allowing later events to be processed ahead of failed ones is acceptable, retry topics can keep processing moving, but the consumer must handle versioning, waiting states, or business compensation.

A dead-letter topic (DLT/DLQ) is also a business decision: moving a failed record to a DLT and continuing means the main stream has skipped that record. You need a remediation and replay process to restore the event sequence once the failing record is fixed.

### 4.5. Rebalances and In-Flight Processing

A consumer group can rebalance when consumers join, leave, time out, or when topology changes. Partitions are revoked from old members and assigned to new members. If an application is still asynchronously processing records from a newly revoked partition, side effects may continue running while the new member starts reading again from the committed offset.

To handle this properly:

- Listen to partition revoke/assign callbacks and stop accepting new work for revoked partitions.
- Complete or cleanly cancel in-flight tasks before losing ownership.
- Safely commit processed offsets before partitions are handed over, according to the application's commit policy.
- Ensure side effects are idempotent because records may be replayed after a rebalance or crash.
- Use cooperative rebalancing or static membership when suitable for the topology, while still designing for partition ownership changes.

Do not treat rebalances as rare edge cases to ignore; they are a normal part of the consumer group lifecycle.

## 5. Timestamps, Causality, and Business Order

### 5.1. Append Order Does Not Equal Occurrence Order

Kafka preserves the order records are appended to a partition. It does not determine which event occurred first in the business world.

For example:

- Service A writes `OrderCreated` to its database at 10:00, but its publisher is delayed.
- Service B emits `PaymentReceived` at 10:01.
- Due to two independent producers, `PaymentReceived` may be appended before `OrderCreated` if both are sent to a partition in broker arrival order.

Kafka preserves the append order the broker received. If business logic needs transaction or aggregate order, the producer must supply that order using domain mechanisms such as an outbox, aggregate version, or coordinated publisher.

### 5.2. Using Sequence/Version to Detect Out-of-Order Events

An event can carry an application-assigned `aggregateVersion` or `sequenceNumber`:

```json
{
  "eventId": "evt-102",
  "eventType": "OrderPaid",
  "orderId": "ORD-101",
  "aggregateVersion": 2,
  "occurredAt": "2026-11-20T10:01:00+07:00"
}
```

The consumer can compare the version against processed state:

- Version equals current version plus one: can apply next.
- Version is less than or equal to processed version: may be a duplicate or stale event; handle per deduplication policy.
- Version is greater than expected version: an earlier event may be missing; wait, retry, fetch a snapshot, or raise an alert.

Version does not replace offset. Version describes the aggregate's business order; offset describes position in the Kafka log. Both values can be helpful simultaneously when investigating errors.

### 5.3. Event-Time Processing

Some analytics workloads need to process according to when events occurred rather than record arrival order—for example, computing total transactions per minute or measuring temperature at sensor recording time.

This is an event-time problem. Stream processing systems can use timestamp extractors, windows, and watermarks to tolerate late-arriving events within a grace period. A watermark is an estimate of event-time progress; it does not change offset order in a Kafka partition.

If an application needs to sort events by time, define a bound for waiting on late events and how to handle data arriving after the watermark. You cannot ask Kafka to automatically re-sort all records by timestamp across multiple partitions.

## 6. Transactions and Ordering Limits

Kafka transactions support writing multiple records atomically within Kafka and coordinating offset commits in consume-transform-produce pipelines. Consumers configured with `isolation.level=read_committed` read only records from committed transactions, skipping aborted transaction data.

Transactions prevent downstream consumers from seeing partial output of an incomplete transaction. However:

- Transactions do not create total ordering across multiple partitions.
- Transactions do not automatically commit side effects in external databases or HTTP services alongside Kafka.
- Consumers can still process records concurrently out of order after reading them.
- Applications must still manage retries, rebalances, transaction timeouts, and idempotency at external system boundaries.

If using transactions to read from one topic and write to another, design keys and target partitions so records needing order are written to the same target partition. Transactional atomicity and per-partition ordering solve two different problems.

## 7. Example Design of an Ordered Order Stream

Suppose an order has the state sequence:

```text
OrderCreated -> PaymentRequested -> OrderPaid -> OrderShipped
```

The requirement is that all events for the same `orderId` must be processed in order, while different orders can be processed in parallel.

### 7.1. Producer

The producer uses `orderId` as the key, enables idempotence, and avoids multiple competing publishers emitting events for the same aggregate without sequence/coordination.

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("key.serializer", "org.apache.kafka.common.serialization.StringSerializer");
props.put("value.serializer", "org.apache.kafka.common.serialization.StringSerializer");
props.put("enable.idempotence", "true");
props.put("acks", "all");
props.put("retries", Integer.toString(Integer.MAX_VALUE));
props.put("max.in.flight.requests.per.connection", "5");

KafkaProducer<String, String> producer = new KafkaProducer<>(props);

producer.send(new ProducerRecord<>(
    "orders", "ORD-101", "{\"eventType\":\"OrderCreated\",\"version\":1}"
));
producer.send(new ProducerRecord<>(
    "orders", "ORD-101", "{\"eventType\":\"PaymentRequested\",\"version\":2}"
));
producer.send(new ProducerRecord<>(
    "orders", "ORD-101", "{\"eventType\":\"OrderPaid\",\"version\":3}"
));

producer.flush();
producer.close();
```

This example illustrates configuration and keys. In a production system, events should be generated from ordered domain changes with stable `eventId`s, incrementing versions, and a reliable publishing mechanism such as a transactional outbox when a database is the source of truth.

### 7.2. Sequential Consumer

A simple consumer can process directly inside the poll loop to preserve per-partition ordering:

```java
while (running) {
    ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        try {
            processBusinessEvent(record.key(), record.value());
            // Commit after successful processing according to the application's policy.
        } catch (RetryableException ex) {
            // Pause/hold the partition per the retry strategy so later records do not overtake.
            throw ex;
        }
    }

    consumer.commitSync();
}
```

This snippet illustrates control flow; exception handling, pause/resume, shutdown, and offset commits must be completed for the application. If calling `commitSync()` after an entire batch, invoke it only when every record before the commit position has succeeded. Never commit past an incomplete record.

When higher throughput is needed, multiple partitions can run in parallel while maintaining a sequential queue per partition. Each queue ensures records in the same partition complete in offset order, while different partitions run concurrently.

### 7.3. Verifying Ordering with Offsets and Versions

In a lab environment, log at least these fields:

```text
eventId, orderId, aggregateVersion,
topic, partition, offset, consumerId,
processingStartedAt, processingCompletedAt
```

For the same `orderId`, verify:

1. Records land in the same partition while topology remains unchanged.
2. Offsets increase in the order records are read.
3. `aggregateVersion` increments according to domain rules.
4. Processing completion timestamps do not invert order when sequential processing is required.
5. During retries/rebalances, no duplicate side effects occur and no commits advance past incomplete records.

## 8. Ordering Design Checklist

Before choosing partition counts, keys, and consumer models, answer:

| Question | Why Answer It? |
|---|---|
| Which unit must be processed sequentially: order, account, device, or whole system? | Determine the true ordering scope |
| Which key represents that unit? | Route related records to the same partition |
| Can any other producer emit events for the same key? | Detect races between multiple emitters |
| Does the producer enable idempotence and appropriate retry settings? | Avoid retry-induced reordering under supported conditions |
| Can the partition count increase in the future? | Assess key-partition mapping changes |
| Does the consumer process records in the same partition concurrently? | Avoid out-of-order completion of side effects |
| Are offsets committed only after contiguous processing success? | Avoid skipping incomplete records |
| Does retry block the partition or send records to a retry topic? | Determine whether later records can overtake failing ones |
| Does rebalance stop in-flight tasks and handle duplicates? | Ensure safety when partitions change owners |
| Is an aggregate version/sequence needed? | Detect missing, duplicate, or out-of-order business events |

## 9. Self-Check Questions

1. Within what scope does Kafka guarantee ordering? Why is there no total ordering between two partitions?
2. How do offsets and timestamps differ when determining record order?
3. Why does using `orderId` as the key help preserve event ordering for an order?
4. What can happen to key-partition mapping when increasing a topic's partition count?
5. Why can multiple threads sending events for the same key still fail to produce the desired business order?
6. Which problem does producer idempotence solve during retries, and which problems does it not solve?
7. Why can processing records concurrently in a worker pool cause side effects to complete out of order?
8. When offset 11 has not finished processing yet offset 12 has completed, may the consumer commit past 12? Why or why not?
9. How can a retry topic allow later records to overtake a failing record?
10. What information does `aggregateVersion` provide that Kafka offsets do not?

## Conclusion

Kafka preserves record ordering by offset within each partition. Keys route events of the same entity to the same partition, and producer idempotence helps preserve order during retries under compatible configurations. Consumers must process sequentially per partition or per key, commit offsets contiguously, and design retries and rebalances intentionally. By understanding these boundaries, a system can process across entities in parallel while preserving order where the business requires it.
