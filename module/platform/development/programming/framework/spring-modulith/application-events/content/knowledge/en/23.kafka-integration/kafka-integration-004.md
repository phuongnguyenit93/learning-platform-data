# Partition Ordering

In a Spring Modulith system integrated with Kafka, an application event can be externalized into a record for external consumers to process. Many events belonging to the same business process often need to be observed in exact order: `OrderPlaced` must arrive before `PaymentCaptured`, and `PaymentCaptured` must arrive before `OrderShipped`. Kafka provides record ordering within each partition. Therefore, the design of partition keys, producers, and consumers determines whether business ordering is preserved throughout the processing pipeline.

Kafka does not provide a global order for all records across a topic with multiple partitions. If two events are written to two different partitions, consumers can read or complete them in a different order. To preserve ordering for an aggregate, related events must be routed to the same partition and consumers must process them in the appropriate order.

## 1. At What Scope Does Kafka Guarantee Ordering?

Each partition is an append-only log. Records written to a partition receive monotonically increasing offsets; consumers read records in offset order within that partition. If record A is written before record B to the same partition, a consumer reads A before B.

Suppose topic `orders` has three partitions:

```mermaid
flowchart TB
    T[Kafka topic: orders]
    T --> P0[Partition 0<br/>offset 0, 1, 2, ...]
    T --> P1[Partition 1<br/>offset 0, 1, 2, ...]
    T --> P2[Partition 2<br/>offset 0, 1, 2, ...]
    P0 --> C0[Consumer handling P0]
    P1 --> C1[Consumer handling P1]
    P2 --> C2[Consumer handling P2]
```

Kafka can process partitions in parallel. There is no guaranteed ordering relationship between offset 15 of partition 0 and offset 8 of partition 2. Write time, consumer receipt time, and business completion time across two partitions can differ.

| Scope | Ordering Guarantee |
| --- | --- |
| Single partition | Records are read in offset order. |
| Multiple partitions in the same topic | No total order across partitions. |
| Multiple topics | No total order across topics. |
| One business key kept in the same partition | Ordering for that key's records can be preserved within the partition, provided producers and consumers do not break it. |

Therefore, before configuring Kafka, identify the exact business unit that requires ordering. It could be `orderId`, `accountId`, `customerId`, or another aggregate ID. Do not demand global ordering when the business only needs per-aggregate ordering, as doing so unnecessarily limits system parallelism.

## 2. Partition Keys Keep Related Events in the Same Stream

A Kafka producer sends a record with a key. With the default partitioner and a non-null key, Kafka uses the key to select the partition. Records with the same key are typically routed to the same partition as long as the partition count and partitioner configuration remain unchanged.

For example, all events for the same order use `orderId` as the key:

```java
String key = event.orderId().toString();

kafkaTemplate.send("orders", key, event);
```

If order `ORD-42` emits three events, records with key `ORD-42` will be directed into the same partition according to the configured partitioner:

```mermaid
flowchart LR
    A[OrderPlaced<br/>key=ORD-42] --> P[Partition 1]
    B[PaymentCaptured<br/>key=ORD-42] --> P
    C[OrderShipped<br/>key=ORD-42] --> P
    P --> O[Consumer reads by offset]
```

This allows consumers to observe an order's event sequence in the order written to the partition. Other orders can be distributed to other partitions and processed in parallel.

Choose the key based on the business consistency boundary:

- `orderId` when order lifecycle ordering must be preserved.
- `accountId` when transactions for an account must be applied sequentially.
- `aggregateId` when events are emitted from an aggregate whose state must be updated sequentially.

Do not pick a random key or timestamp if events need to be grouped under the same aggregate. If the key changes between events, Kafka can route them to different partitions and lose business ordering guarantees.

Keys also affect load distribution. If a single key carries excessive traffic, the partition receiving that key can become a hot spot. Measure key distribution and throughput before changing partitioning schemes. Do not split one aggregate across multiple keys solely for load balancing if the business requires sequential ordering for that aggregate.

## 3. Designing Events for Explicit Business Ordering

Offset order reflects the order records were written to a partition, which is not necessarily business order if producers emit events from multiple competing threads. Ordering rules must be established where the aggregate is owned.

An event should carry an aggregate identifier and enough metadata for consumers to verify progression:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderEvent(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        String eventType) {
}
```

`orderId` is the partition key; `aggregateVersion` is a version number incremented on each state change of the order. Consumers can use the version to detect missing, duplicate, or out-of-business-order events. `occurredAt` is useful for observability but should not be used alone for ordering because clocks across instances can drift and multiple events can share the same timestamp.

A valid sequence might look like:

| Aggregate version | Event | Meaning |
| --- | --- | --- |
| 1 | `OrderPlaced` | The order was created. |
| 2 | `PaymentCaptured` | Payment was confirmed. |
| 3 | `OrderShipped` | The order was handed off for shipping. |

A consumer receiving version 3 while current state is still at version 1 can detect that version 2 is missing. Depending on business rules, the consumer can wait, re-query the authoritative data source, or route the event to an error-handling path. Do not apply version 3 immediately and assume the intermediate state happened.

Aggregate version is application-managed business metadata; a Kafka offset is a record's position within a partition. These two values do not substitute for each other. An offset does not indicate whether an event is valid against the aggregate's state.

## 4. Producers Must Preserve Ordering When Sending

Even when using the same partition key, the producer must still avoid emitting records out of order. If multiple threads or instances concurrently emit events for the same aggregate, the send order to Kafka may not reflect the order in which state changes were committed.

Producer-side principles:

1. Construct the event after determining the business state change and aggregate version.
2. Use a stable aggregate-based key for all events in the same stream.
3. Emit events in aggregate version order.
4. Avoid concurrently sending events for the same aggregate from multiple threads without a serialization mechanism.
5. Enable producer idempotence and configure appropriate retries to reduce the risk of duplicates or reordering on resend.

With a Kafka producer, `enable.idempotence=true` helps the producer avoid creating duplicate records due to retries within the scope of producer idempotence guarantees. When configuring `max.in.flight.requests.per.connection`, follow the compatibility limits of your Kafka client version; with modern idempotent producers, values up to 5 are supported while maintaining ordering on retries. Actual configuration should be managed centrally and verified against your client/broker versions.

Example Spring Boot configuration for a Kafka producer:

```yaml
spring:
  kafka:
    producer:
      properties:
        enable.idempotence: true
        acks: all
        max.in.flight.requests.per.connection: 5
```

This is an illustrative configuration for a Kafka producer. `acks=all` requires broker acknowledgment according to the active replication configuration; it does not create business ordering between independent producers. Idempotence also does not eliminate duplicates caused by the application actively sending the same event multiple times via separate `send` calls.

If multiple producer instances emit events for the same aggregate, Kafka has no built-in knowledge of the aggregate's database commit order. You need a mechanism to serialize emission per aggregate, such as a transactional outbox with explicit sequencing, a dispatcher partitioned by aggregate key, or another coordination mechanism. Otherwise, producer A may send version 3 before producer B sends version 2.

## 5. Combining Spring Modulith Externalization with Partition Keys

Spring Modulith allows marking application events for externalization. `@Externalized` specifies the logical target; the integration adapter is responsible for sending events to the broker. The Event Publication Registry tracks publications to transactional listeners and supports recovery of internal publications according to configuration.

Example event in the source module:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt) {
}
```

In this example, `orders` is the externalization target. The Kafka adapter must be configured to map this target to a topic and choose the record key based on `orderId`. Do not assume `@Externalized("orders")` automatically uses `orderId` as the Kafka key; target and key are two separate concepts.

If the adapter in use does not offer a way to configure keys from the event payload, extend the adapter or implement a sending path tailored to your architecture. Whichever approach you take, ensure sending to the broker fits within a reliable, error-handled, and observable publication strategy. Do not fire messages directly from an arbitrary post-commit callback and assume the database operation and broker send have become one atomic transaction.

The Event Publication Registry and Kafka partitions solve two different problems:

| Component | Responsibility |
| --- | --- |
| Event Publication Registry | Tracks publications of application events to transactional listeners inside the Spring Modulith application. |
| Externalization adapter | Forwards selected application events to the broker per integration configuration. |
| Kafka partition | Stores records in offset order within a partition stream. |
| Partition key | Routes related records into the same partition according to the partitioner. |
| Consumer group | Distributes partitions across instances of the same logical workload. |

Having a registry does not mean ordering in Kafka is guaranteed. Ordering also depends on keys, producer concurrency, the adapter, retries, and consumer processing.

## 6. Consumers Must Process Sequentially Within a Partition

A Kafka consumer receives records in offset order within each partition. However, the application can break ordering after receipt if it dispatches every record to a thread pool for unbounded asynchronous execution.

Common anti-pattern example:

```java
@KafkaListener(topics = "orders", groupId = "order-projection")
void onOrderEvent(OrderEvent event) {
    executor.submit(() -> projection.apply(event));
}
```

The listener returns immediately after submitting. Event version 2 can finish before version 1 if the first task runs slower. Depending on the acknowledgment mode and container configuration, the offset may be confirmed when the listener returns while actual work is still running. This creates risks of out-of-order execution and lost side effects on restart.

If sequential processing per partition is needed, process synchronously inside the listener or use a per-partition/per-key serialization mechanism with explicit offset and acknowledgment management. Simple example:

```java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionConsumer {

    private final OrderProjection projection;

    OrderProjectionConsumer(OrderProjection projection) {
        this.projection = projection;
    }

    @KafkaListener(topics = "orders", groupId = "order-projection")
    void consume(OrderEvent event) {
        projection.applyInTransaction(event);
    }
}
```

With a synchronous listener, the container processes records from a given partition in the order received. Other partitions can still be processed in parallel by different consumer threads. `applyInTransaction` is an illustrative method; design database transactions and offset acknowledgments carefully to avoid committing offsets before business changes are durably saved.

In Spring Kafka, the listener container's `concurrency` property can spin up multiple consumer threads. Each partition is assigned to only one group member at a time, so increasing concurrency only helps up to the number of assigned partitions. Never raise concurrency or offload asynchronously without evaluating the impact on ordering and offsets.

## 7. Rebalances and In-Flight Processing

When a consumer group rebalances, partitions can be revoked from the current consumer and assigned to another member. If a consumer is actively processing a record, the application must ensure that record is not acknowledged as complete before side effects are durable.

Key principles:

- Stop accepting new work and safely complete or cancel in-flight tasks when a partition is revoked.
- Never commit offsets past an incomplete record.
- Use idempotency to handle cases where records are redelivered after a rebalance.
- Configure processing, poll, and heartbeat intervals appropriately for actual latency.
- Monitor rebalances continuously because frequent rebalances degrade throughput and increase duplicate processing likelihood.

If a record takes a long time to process, design the listener container and worker architecture appropriately rather than leaving the partition unpolled for too long. For asynchronous processing, use manual acknowledgment/offset management properly and only advance committed offsets sequentially after preceding records in the partition have completed.

## 8. Retries Can Affect Ordering

Retries are one of the most common reasons observed ordering changes. Suppose a partition contains:

```text
offset 40: OrderPlaced (version 1)
offset 41: PaymentCaptured (version 2)
offset 42: OrderShipped (version 3)
```

If the consumer fails while processing offset 40, there are two common paths:

**Retry on the original partition:** the consumer pauses progress on the partition and retries the failing record before advancing. This preserves ordering, but a failing record blocks all subsequent records in that partition, including other keys.

**Retry topic or dead-letter flow:** the failing record is routed to another topic for later retry. The main consumer can proceed to offsets 41 and 42 before version 1 succeeds. This improves availability for subsequent records but can break per-aggregate business ordering.

```mermaid
sequenceDiagram
    participant P as orders partition
    participant C as Main consumer
    participant R as Retry topic

    P->>C: offset 40 / version 1
    C-->>C: processing failed
    C->>R: route event to retry
    P->>C: offset 41 / version 2
    P->>C: offset 42 / version 3
    Note over C,R: Version 1 retry may complete after versions 2 and 3
```

If per-aggregate ordering is mandatory, choose a retry strategy that preserves order for that key. Options include blocking retries on the partition, pausing the partition/key, or designing a retry topic with a mechanism that holds later events of the same key until the earlier event completes. Ordinary retry topics do not automatically preserve ordering across topics.

When business logic does not require strict ordering, asynchronous retries may be acceptable, provided consumers check aggregate version and current state. Late-arriving or version-missing events must be detected and handled intentionally rather than applied blindly.

## 9. Idempotency and Aggregate Version Checks

Preserving record order does not eliminate duplicates. Producer retries, consumer restarts, rebalances, or delayed offset commits can all cause an event to be processed multiple times. Consumers must be idempotent so repeated events do not create duplicate business changes.

You can store processed event IDs alongside projection updates:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

This is an illustrative application-owned schema. Within the same transaction, the consumer inserts `event_id` into this table and updates business data. If the unique constraint indicates the event was already processed, the consumer recognizes the duplicate according to its designed rules.

Beyond event IDs, aggregate versions help detect out-of-order events:

```java
void apply(OrderEvent event) {
    long currentVersion = repository.currentVersion(event.orderId());

    if (event.aggregateVersion() <= currentVersion) {
        return; // duplicate or older event already applied
    }

    if (event.aggregateVersion() != currentVersion + 1) {
        throw new MissingAggregateVersionException(
                event.orderId(), currentVersion, event.aggregateVersion());
    }

    repository.apply(event);
}
```

This is illustrative pseudocode; handle concurrency with optimistic/pessimistic locking or conditional updates so two consumers cannot apply the same version concurrently. The policy for version gaps depends on the domain: wait for the missing event, re-read the authoritative data source, retry, or route to an investigation workflow. Do not skip over gaps if the event carries mandatory state transitions.

## 10. Changing Partition Counts Can Affect Ordering

With a hash-by-key partitioner, increasing the partition count can cause the same key to map to a different partition than before. Historical records remain on the old partition, while new records for the same aggregate can land on the new partition. When consumers read both partitions in parallel, overall per-aggregate ordering is no longer guaranteed.

Before increasing partitions on a topic with ordering requirements, evaluate:

- Are there aggregates that require ordering across their entire lifecycle?
- Could a consumer simultaneously receive old events from the old partition and new events from the new partition?
- Can you pause producers/consumers, drain the topic, or migrate to a newly versioned topic?
- Can routing versions or stable partition mappings keep an aggregate's placement consistent?
- Do consumers check aggregate versions to detect out-of-order arrivals?

If strict ordering is required, one deployment strategy is to create a new topic with the pre-planned partition count, migrate consumers and producers in a coordinated phase, and maintain stable key mappings. Transitions must plan for in-flight records, offsets, and rollback. Do not treat increasing partitions as a harmless optimization when a topic carries ordered business events.

## 11. Multiple Producers and Causal Ordering

Kafka guarantees append order within a partition, but it does not establish causal ordering across independent producers. If two instances emit events for the same aggregate simultaneously, arrival order at the broker depends on send timing and how producers are coordinated.

For example, the database committed version 7 and then version 8, yet asynchronous producer handling causes version 8 to be sent before version 7. Both records share the same key and land in the same partition, but offsets reflect broker arrival order: version 8 before version 7.

To prevent this situation:

- Emit events from a single ordered stream per aggregate.
- Use a transactional outbox with sequence/version numbers and a dispatcher that reads in the required order.
- Assign one publisher/worker per shard key when serialization is needed.
- Include the aggregate version in events so consumers can detect abnormal ordering.

Spring Modulith's Event Publication Registry tracks internal publication state; it does not automatically resolve race conditions across multiple publishers or establish aggregate ordering for Kafka. Serialization mechanisms must be designed at the event-publishing/adapter layer and verified with integration tests.

## 12. Testing Partition Ordering

Unit tests for listeners can verify single-event handling logic, but they do not prove keys route properly or consumers maintain order through a broker. Integration tests with multi-partition topics and real consumer groups are required.

Scenarios to include:

- **Same key:** send multiple events with the same `orderId`; verify they land in the same partition and are read in offset order.
- **Different keys:** send events for multiple aggregates; verify they can be distributed in parallel.
- **Producer retry:** simulate send errors and verify producer configuration does not reorder records within the chosen guarantees.
- **Concurrent producers:** have two producers emit events for one aggregate; verify serialization or version-gap detection works.
- **Consumer concurrency:** increase consumer thread count; verify records in the same partition are not completed out of order.
- **Rebalance:** stop a consumer mid-processing; verify records are safely reassigned without losing side effects.
- **Retry topic:** fail an event in the middle of a sequence; verify whether the system properly handles subsequent events for the same aggregate.
- **Partition expansion:** test the strategy when partition count changes and keys map differently.
- **Duplicate delivery:** replay the same event ID; verify idempotency prevents duplicate side effects.

Tests should assert both record partition/offset placement and final business state. Simply asserting that a listener was invoked in order within a single-threaded test will miss bugs under multiple partitions, multiple producers, or asynchronous retries.

## 13. Observing Ordering in Production

When investigating out-of-order events, you need enough metadata to reconstruct the flow:

- `eventId` and `aggregateId`/business key.
- `aggregateVersion` or sequence number.
- Topic, partition, and offset.
- Producer instance and send timestamp.
- Consumer group, consumer member, and processing start/end timestamps.
- Retry count, retry topic, or DLT reference.

Useful metrics:

| Metric | What to Detect |
| --- | --- |
| Consumer lag by partition | Which partition is lagging or stalled. |
| Processing duration by key/partition | A hot key or a slow listener. |
| Rebalance frequency | An unstable consumer group. |
| Retry/DLT count | Failing events slowing down or disrupting processing chains. |
| Aggregate version gap | Consumers detecting missing or out-of-order versions. |
| Duplicate event count | Producers/consumers replaying or retrying excessively. |

Do not log sensitive payloads just to observe ordering. Metadata sufficient to correlate logs and traces is usually enough. Alerts should tie to business impact, such as persistent aggregate version gaps or partition lag exceeding acceptable processing time.

## 14. Common Misconceptions

- **Same topic does not mean same order.** Ordering is only guaranteed within a single partition.
- **Same key does not solve everything automatically.** Competing producers, retries, and asynchronous consumer processing can still break business order.
- **Timestamps do not replace sequences.** Clocks across instances can drift; use aggregate versions if ordering detection is needed.
- **Increasing partitions can alter key mappings.** Evaluate the impact on aggregates with existing history on the topic.
- **Retry topics can break ordering.** Failing events get processed after later events if the consumer advances on the original partition.
- **Consumer concurrency is not always safe.** Uncontrolled asynchronous processing can complete records out of order.
- **Event Publication Registry is not a Kafka ordering mechanism.** The registry tracks internal publications; Kafka partitions and keys govern record order at the broker.
- **Idempotency is not ordering.** Idempotency prevents duplicate side effects; aggregate versions/sequences detect wrong or missing order.

## Ordering Design Checklist

- [ ] Aggregate/business keys requiring ordering have been identified.
- [ ] All events for the same aggregate use a stable partition key.
- [ ] Producers emit events according to an explicit aggregate version or sequence.
- [ ] Producer idempotence/retry settings match the Kafka client version.
- [ ] Multiple producers cannot emit events for the same aggregate in arbitrary order without detection.
- [ ] Consumers do not offload processing in ways that invert order within a partition.
- [ ] Retry/DLT strategies have been evaluated for their impact on subsequent events with the same key.
- [ ] Consumers are idempotent and can validate aggregate versions.
- [ ] The impact of increasing partitions or changing partitioners has been evaluated.
- [ ] Integration tests cover same-key ordering, concurrency, rebalances, retries, and duplicate deliveries.
- [ ] Metrics/logs cover topic, partition, offset, aggregate version, and retries.

Partition ordering is a combination of how producers write records, how Kafka routes keys, and how consumers finish work. By choosing the right aggregate key, emitting events by version, controlling concurrency, and designing appropriate retries, a system can preserve the ordering each business workflow needs while still leveraging parallelism across partitions.
