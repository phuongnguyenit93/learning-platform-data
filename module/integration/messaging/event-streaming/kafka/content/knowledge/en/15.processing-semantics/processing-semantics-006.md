# Maintaining Per-Entity Ordering Across Multi-Step Processing

In an event-driven system, a business entity often goes through multiple steps: an order is created, payment is confirmed, inventory is reserved, and shipment is initiated. These steps must be processed in the entity's proper order. If a later-step event arrives first, a service might transition to the wrong state, overwrite newer data with stale data, or trigger invalid side effects.

Kafka guarantees record ordering within each partition. To leverage that guarantee, producers must use a stable key representing the entity, such as orderId, so events for the same order land in the same partition. Consumers must also process sequentially per partition or design per-key serialization if offloading work to a worker pool.

However, partition ordering only solves ordering within the log. It does not reorder events emitted out of order by multiple threads or services, does not guarantee completion order when consumers process asynchronously, and does not establish total ordering across multiple topics. For multi-step workflows, combine stable keys, aggregate sequences/versions, idempotency, controlled retries, and transactional outboxes.

## 1. Within what scope is ordering guaranteed in Kafka?

Kafka stores records in a partition in append order. Each record is assigned an offset within that partition. Consumers read records in offset order when consuming a partition sequentially.

Example topic order-events with three partitions:

~~~text
order-events
  partition 0: offset 0, 1, 2, 3, ...
  partition 1: offset 0, 1, 2, 3, ...
  partition 2: offset 0, 1, 2, 3, ...
~~~

Kafka can guarantee ordering within partition 0, within partition 1, and within partition 2. Kafka does not establish total ordering across the three partitions.

If two events reside in different partitions:

~~~text
partition 0: OrderCreated(order-42)
partition 2: PaymentAuthorized(order-42)
~~~

Consumers may receive or process them on different schedules. You cannot infer which event occurred first merely by comparing offsets, because an offset is meaningful only within its own partition.

### 1.1. Log order and business order are two distinct concepts

- **Log order:** the order in which records are appended to the same partition, represented by offsets.
- **Emission order:** the order in which a producer or service decides to send events.
- **Processing order:** the order in which a consumer begins processing records.
- **Completion order:** the order in which processing tasks finish.
- **Business order:** the valid state transition order of an entity.

Kafka directly maintains log order within a partition. The application must be designed so emission, processing, and completion orders align with business rules.

For example, a consumer might read OrderCreated before PaymentAuthorized, yet if it dispatches the two records to independent workers, the worker handling PaymentAuthorized could finish first. In that case, the log remained ordered while downstream state became corrupted.

## 2. Identifying the entity requiring ordering

Before configuring Kafka, identify which business unit requires ordering.

| Workflow | Entity key | Steps requiring order |
|---|---|---|
| Order | orderId | Created → Paid → Packed → Shipped |
| Account | accountId | Opened → Deposited → Withdrawn → Closed |
| Booking | bookingId | Requested → Confirmed → CheckedIn → Completed |
| Inventory | sku or warehouseId + sku | Received → Reserved → Released → Shipped |
| Customer profile | customerId | Created → Updated → Suspended |

The entity key must match the serialized state scope. If inventory is managed independently per warehouse and SKU, using only SKU might combine multiple warehouses into one stream; using warehouseId + sku may be more suitable.

A topic can carry multiple event types, provided events for the same aggregate use the same key and the same partitioning rules. If each event type uses a different key, they may land in different partitions and lose per-entity ordering guarantees.

## 3. Using stable keys to route events of the same entity to one partition

With the Java producer, a record with a non-null key is typically routed by the default partitioner based on the serialized key. Records with identical key bytes and identical partitioning configurations go to the same partition.

Example:

~~~java
ProducerRecord<String, OrderEvent> record =
    new ProducerRecord<>(
        "order-events",
        event.orderId(),
        event
    );

producer.send(record);
~~~

With orderId = "order-42", events for the same order share the same key:

~~~text
key=order-42  OrderCreated
key=order-42  PaymentAuthorized
key=order-42  InventoryReserved
key=order-42  ShipmentCreated
~~~

Provided the partition count and partitioner do not change, those records route to the same partition. Kafka stores them in the order the producer appends them to the partition.

### 3.1. Keys must be stable and non-null

Do not use random values like a new UUID per event as the key if the goal is grouping events by entity. Different keys can send steps of the same order into different partitions.

Do not omit the key when per-entity ordering is needed. With a null key, the partitioner may distribute records using sticky or round-robin strategies depending on client and configuration; there is no guarantee that events of the same entity share a partition.

Keys should have these properties:

- Represent the exact aggregate or entity requiring serialization.
- Have a stable value across the entity's entire lifecycle.
- Be serialized consistently across all producers.
- Not change format across services without a migration plan.
- Contain no sensitive data if keys appear in logs, metrics, or admin tools.

### 3.2. Do not confuse key with event ID

orderId identifies the entity and drives partition routing. eventId uniquely identifies an event for deduplication.

Envelope example:

~~~java
public record OrderEvent(
    String eventId,
    String orderId,
    long aggregateVersion,
    String eventType,
    String payload
) {}
~~~

When publishing:

~~~java
OrderEvent event = new OrderEvent(
    "evt-1002",
    "order-42",
    2L,
    "PaymentAuthorized",
    "{\"amount\":125000}"
);

ProducerRecord<String, OrderEvent> record =
    new ProducerRecord<>(
        "order-events",
        event.orderId(),
        event
    );

record.headers().add(
    "event-type",
    event.eventType().getBytes(StandardCharsets.UTF_8)
);

producer.send(record);
~~~

orderId is the routing key; eventId is the emission identifier; aggregateVersion expresses the logical order of aggregate state. These three fields serve three distinct purposes.

## 4. Partition count and key mapping changes

Key-based partitioning works only when producers use consistent partitioning rules and an appropriate partition count.

With the default partitioner, keys are hashed and mapped onto the current partition count. Increasing the partition count can map the same key to a different partition. Older events for the entity remain in the old partition while new events go to the new partition.

Example:

~~~text
Before increasing partitions:
  order-42 -> partition 1
  OrderCreated        -> P1
  PaymentAuthorized   -> P1

After increasing partition count:
  order-42 -> partition 4
  ShipmentCreated     -> P4
~~~

A consumer may process partition 4 before finishing the remaining events in partition 1. Thus, changing partition count can break per-entity ordering assumptions across the change boundary.

When a topic holds business data needing long-term ordering:

- Plan the partition count upfront based on expected load.
- Do not arbitrarily increase partitions while workflows are active.
- If scaling is needed, use aggregate version to detect out-of-order arrivals.
- Consider creating a new versioned topic with a controlled migration.
- Do not assume Kafka automatically moves old records to new partitions.

Custom partitioners must also be consistent across producers. One service using orderId while another uses customerId or different key serialization will not maintain the same partition mapping.

## 5. Producer-side ordering: do not let multiple threads decide the wrong sequence

KafkaProducer is thread-safe, so multiple threads can call send() on the same instance. However, thread safety does not mean Kafka knows the desired business order between threads.

Suppose two threads emit events for the same order:

~~~text
Thread A: emits OrderCreated (version 1)
Thread B: emits PaymentAuthorized (version 2)

Due to scheduling:
  Thread B calls send first
  Thread A calls send second
~~~

If the producer appends in actual call order, the partition may store version 2 before version 1. An identical key only routes both records to the same partition; it does not reorder them by aggregateVersion.

Solutions:

- Serialize event emission per aggregate ID.
- Emit the next step only after the previous step has been committed to the data source and is ready to publish.
- Assign monotonically increasing versions within the transaction updating the aggregate.
- Use an outbox to persist events in the same transaction as state changes.
- Avoid letting multiple services emit events for the same aggregate without clear ownership or sequencing mechanisms.

### 5.1. Idempotent producer does not enforce business ordering

enable.idempotence=true helps Kafka producers avoid duplicates from retries within a producer session via Kafka's sequence number mechanism. It also preserves batch ordering across retries within the limits of modern clients.

Idempotence does not solve:

- Two threads issuing send calls in the wrong order.
- Two independent producer instances emitting events for the same entity.
- Two services emitting events without coordination.
- An outbox relay fetching a newer version before an older version.
- Consumers processing in parallel and completing out of order.

Idempotence is protection at the Kafka write layer; sequencing/versioning and emission workflows must still be designed at the business layer.

### 5.2. Do not use timestamps as a substitute for sequences

Timestamps can skew due to machine clocks, delayed sending, or retries. Two events sharing the same timestamp also convey no business order.

For an aggregate, use an incrementing version or sequence number:

~~~text
orderId=order-42
version=1  OrderCreated
version=2  PaymentAuthorized
version=3  InventoryReserved
version=4  ShipmentCreated
~~~

Consumers can inspect the version to detect duplicates, stale events, or gaps.

## 6. Sequential processing at the consumer

If a consumer processes synchronously inside the poll loop, records from the same partition are processed in the order returned by the client. This is the simplest way to maintain ordering.

Plain KafkaConsumer example:

~~~java
while (running) {
    ConsumerRecords<String, OrderEvent> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, OrderEvent> record : records) {
        orderHandler.handle(record.key(), record.value());
    }

    consumer.commitSync();
}
~~~

With this approach:

- A single poll thread iterates through records sequentially.
- Records within the same partition are processed in offset order.
- Different partitions may interleave within the same batch.
- If the handler is slow, the poll loop may lag and max.poll.interval.ms must be accounted for.
- If one record fails and goes unhandled, an appropriate retry/commit policy is needed.

This snippet only illustrates basic sequencing. In production, disable auto commit when managing commits manually, handle exceptions per record, and commit only contiguously completed offsets.

### 6.1. One partition is assigned to at most one member in a group

Within the same consumer group, a partition is assigned to at most one consumer member at a time. This lets a consumer process a partition sequentially without two members concurrently reading and committing progress for that partition.

If the group has more consumers than partitions, excess consumers receive no partitions. If one consumer receives multiple partitions, it must still manage progress independently per partition.

### 6.2. Spring Kafka with a synchronous listener

Example:

~~~java
@Component
public class OrderEventListener {

    private final OrderWorkflow workflow;

    public OrderEventListener(OrderWorkflow workflow) {
        this.workflow = workflow;
    }

    @KafkaListener(
        topics = "order-events",
        groupId = "order-workflow"
    )
    public void consume(
            ConsumerRecord<String, OrderEvent> record) {

        workflow.apply(
            record.key(),
            record.value()
        );
    }
}
~~~

With a standard synchronous listener, the container invokes the listener on the consumer thread. Records of a partition are routed to the same consumer member and callbacks execute sequentially on that thread.

If concurrency is increased, Spring Kafka creates multiple consumer instances to handle different partitions. A single partition is still never shared by two consumer members in the same group at the same time.

## 7. Application concurrency can break ordering

A common mistake is reading records in order and submitting each record to a thread pool:

~~~java
for (ConsumerRecord<String, OrderEvent> record : records) {
    executor.submit(() -> workflow.apply(record.value()));
}
~~~

The snippet above does not guarantee completion order. A worker may process version 2 faster than version 1 even though poll returned version 1 first.

Example:

~~~text
Poll returns:
  version 1 -> task A
  version 2 -> task B

Workers:
  task B finishes first
  task A finishes second

State may be written as:
  version 2
  then overwritten by version 1
~~~

If the work has side effects such as debiting funds, reserving inventory, or updating order status, out-of-order completion can cause severe business bugs.

Three common options exist:

1. Synchronous sequential processing per partition.
2. Per-key or per-partition sequential worker lanes.
3. Parallel processing with version checks and conditional state transitions to prevent stale events from overwriting newer ones.

The right choice depends on throughput requirements and acceptable complexity.

## 8. Serializing by key when a worker pool is needed

If a consumer handles multiple partitions and needs a worker pool, events sharing the same key can be routed to the same sequential lane. Different keys can still run concurrently.

A simple pattern is dividing workers into stripes:

~~~text
order-42 -> stripe 2 -> task 1 -> task 2 -> task 3
order-57 -> stripe 1 -> task 1 -> task 2
order-91 -> stripe 2 -> task 1
~~~

Each stripe has one sequential worker. Keys hashing to the same stripe execute in enqueue order. Collisions between two different keys only reduce concurrency; they do not break ordering for the same key as long as enqueueing is also sequential.

Pseudo-code:

~~~java
int stripeCount = 8;

ExecutorService[] stripes = new ExecutorService[stripeCount];

for (int i = 0; i < stripeCount; i++) {
    stripes[i] = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(500),
        new ThreadPoolExecutor.AbortPolicy()
    );
}

void dispatch(ConsumerRecord<String, OrderEvent> record) {
    String entityKey = record.key();

    if (entityKey == null) {
        throw new IllegalArgumentException(
            "Entity key is required for ordered processing"
        );
    }

    int stripe = Math.floorMod(entityKey.hashCode(), stripeCount);

    stripes[stripe].execute(() ->
        workflow.apply(entityKey, record.value())
    );
}
~~~

This is an illustrative skeleton, not a complete consumer. You must add shutdown handling, rejection handling, bounded queue backpressure, exception reporting, and per-partition completion tracking.

### 8.1. Enqueue order must be preserved

Stripes only preserve the order in which tasks are enqueued. If multiple poll threads or multiple processes dispatch events for one entity, enqueue order can still break. Ensure an entity is read from a single ordered source or check versions in the processing layer.

### 8.2. Do not commit immediately after enqueueing

Placing a task into a queue does not mean business processing finished. If the consumer commits offsets right after enqueueing and the process dies, Kafka will not redeliver those records past the committed progress.

Track completion per partition and commit only the next offset after the last contiguously completed record. If offset 10 is still running while offset 11 finishes, do not commit past 10.

If worker queues fill up, apply pause/resume or backpressure. Never drop tasks and continue committing.

### 8.3. Version checks remain necessary

Stripes protect ordering within one process and one dispatch stream. They do not protect against:

- Another producer emitting an older event late.
- Retry topics causing events to arrive delayed.
- Rebalances while an old worker has not stopped yet.
- Partition mapping changes after increasing partition counts.
- Two services updating the same aggregate concurrently.

Use aggregate versions and optimistic locking to protect state at the final storage layer.

## 9. Aggregate version and conditional state transitions

Each aggregate should have a version incrementing after every successful state change.

Example:

| Version | Event | State after step |
|---:|---|---|
| 1 | OrderCreated | CREATED |
| 2 | PaymentAuthorized | PAID |
| 3 | InventoryReserved | RESERVED |
| 4 | ShipmentCreated | SHIPPED |

The consumer stores the applied version. Upon receiving an event:

- If event.version == currentVersion + 1, the next step can be applied.
- If event.version <= currentVersion, the event may be a duplicate or stale; check the event ID and deduplication policy.
- If event.version > currentVersion + 1, there is a gap; wait, replay, or investigate missing events.

Example:

~~~java
public void apply(OrderEvent event) {
    OrderState current = repository.findById(event.orderId());

    if (event.aggregateVersion() <= current.version()) {
        // Duplicate or stale event; inspect eventId if needed.
        return;
    }

    if (event.aggregateVersion() != current.version() + 1) {
        throw new OutOfOrderEventException(
            event.orderId(),
            current.version(),
            event.aggregateVersion()
        );
    }

    OrderState next = stateMachine.apply(current, event);

    repository.saveWithExpectedVersion(
        next,
        current.version()
    );
}
~~~

saveWithExpectedVersion should use optimistic locking or a conditional update statement inside a database transaction. Do not read the version and write back in two separate operations, because two consumers or processes could read the same version and overwrite each other.

### 9.1. Distinguishing duplicates from gaps

Suppose the current version is 3:

- Receiving version 3 again: likely a duplicate.
- Receiving version 2: stale event or replay.
- Receiving version 4: exact next step.
- Receiving version 6: missing version 4 or 5; do not apply immediately.

Versions detect out-of-order arrivals, yet the application must still decide how to recover gaps. Options include bounded retries, querying an event store, requesting a replay, or placing the entity into a waiting state.

### 9.2. Inbox and idempotency

The consumer can store eventId in an inbox table with a unique constraint:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same database transaction:

1. Insert event ID into inbox.
2. If the unique constraint reports it already exists, treat it as a duplicate and skip the side effect.
3. Check aggregate version.
4. Update business state.
5. Commit transaction.

This makes repeated processing safe when Kafka redelivers records after a crash or consumer restart. Inbox does not create exactly-once between Kafka and the database; it makes database side effects idempotent.

## 10. How can retries break ordering?

Retries are one of the main reasons a later-step event overtakes an earlier-step event.

Suppose the same partition holds:

~~~text
offset 100: OrderCreated(version 1)
offset 101: PaymentAuthorized(version 2)
offset 102: InventoryReserved(version 3)
~~~

If version 1 experiences a transient failure:

- **Blocking retry:** the consumer does not advance to subsequent records until version 1 is handled or enters recovery policy. Partition order is preserved, though the partition may stall.
- **Non-blocking retry topic:** version 1 moves to a retry topic; the main topic continues with versions 2 and 3. Later-step events may be processed before version 1.
- **DLT:** the failing record moves to a dead-letter topic for investigation or later replay; later records may already have been processed.

### 10.1. Blocking retry

Blocking retry holds the failing record in the current processing stream and retries before advancing to the next record per the implementation. It fits when per-partition/entity ordering matters more than skipping failing records.

Drawbacks:

- One failing record can block the entire partition.
- Prolonged downstream outages can slow polling and trigger rebalances.
- Retries/backoff must stay within operational bounds.
- A DLT or stop procedure is needed after a set number of retries.

Avoid infinite retries on the poll thread.

### 10.2. Non-blocking retry and retry topics

Spring Kafka supports retry topics, for example via @RetryableTopic. Failing records are published to a delayed retry topic; the main-topic listener can continue with subsequent records.

~~~java
@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(
        delay = 1000,
        multiplier = 2.0
    )
)
@KafkaListener(
    topics = "order-events",
    groupId = "order-workflow"
)
public void consume(OrderEvent event) {
    workflow.apply(event);
}
~~~

This is an overview example; configure retry topics, DLT, serializers, and error handlers appropriate for your Spring Kafka version.

Non-blocking retries can break per-entity ordering. If OrderCreated(version 1) sits in a retry topic while PaymentAuthorized(version 2) continues on the main topic, version 2 may reach the database before version 1.

Use retry topics only when:
- Business logic tolerates delayed arrivals.
- Consumers inspect aggregate versions and handle gaps.
- Or a lock/hold mechanism buffers subsequent events of the same entity until the failing event finishes.

### 10.3. Isolating failures per entity

If other entities should continue while a single entity preserves strict ordering, design the processing layer to:

- Mark the entity as blocked at the failing version.
- Hold or retry subsequent events for that same entity without applying out-of-order versions.
- Continue processing events for other entities.
- Resume subsequent versions once the failing event recovers.

This is more complex than partition-level retry, yet reduces the blast radius of one failing entity across an entire partition. Blocked state must be persisted durably so it is not lost on consumer restarts.

## 11. Transactional outbox for emitting events in order from a database

A service often both updates a database and publishes to Kafka. If the database update succeeds and publishing fails, database state and the event stream drift out of sync. If publishing happens first and the database rolls back, consumers may receive events for uncommitted changes.

Transactional outbox resolves this boundary by writing business changes and outbox events inside the same database transaction.

~~~mermaid
flowchart TD
    A["Service receives command"] --> B["Database transaction"]
    B --> C["Update aggregate + increment version"]
    B --> D["Insert outbox event with same version"]
    C --> E["Commit database"]
    D --> E
    E --> F["Outbox relay reads unpublished events"]
    F --> G["Kafka Producer: key = aggregateId"]
    G --> H["Topic partitioned by aggregate"]
    H --> I["Consumer checks eventId and version"]
~~~

Outbox table example:

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL,
    UNIQUE (aggregate_id, aggregate_version)
);
~~~

Within the business transaction:

1. Lock or update the aggregate using optimistic versioning.
2. Increment the aggregate version.
3. Write the outbox event with the same version.
4. Commit both changes in one transaction.

The relay reads the outbox and publishes with the aggregate ID as key. When publishing succeeds, the relay marks the event sent using the appropriate mechanism.

### 11.1. The relay must also preserve ordering

Transactional outbox guarantees events are not decoupled from database transactions, but does not automatically guarantee ordered relay publishing if multiple workers read the same aggregate concurrently.

You need to:

- Read events ordered by aggregate_id, aggregate_version.
- Publish the next version only after the previous version has been handled per policy.
- Assign one aggregate to a single relay lane or shard at a time.
- Use aggregate ID as the key when publishing to Kafka.
- Use a lease/claim mechanism to prevent two relays from processing the same aggregate simultaneously.
- Tolerate cases where publishing succeeds before the relay marks published_at.

If publishing succeeds while updating outbox status fails, the relay may resend. Hence, consumers still need to deduplicate by eventId and check versions. Outbox provides reliable publication, while idempotent consumers protect side effects.

## 12. Multiple topics have no total order

A workflow may emit events across multiple topics:

~~~text
order-events:
  OrderCreated(order-42)

payment-events:
  PaymentAuthorized(order-42)

inventory-events:
  InventoryReserved(order-42)
~~~

Even when all records share the key order-42, they reside in different topics. Each topic has its own partition logs and offsets. Kafka provides no total order across topics.

If a single ordered event stream per aggregate is needed, you can:

- Use a single aggregate events topic containing multiple event types.
- Use aggregate versions for consumers to verify order.
- Attach correlationId, causationId, and version to trace workflows.
- Use a state machine in the orchestrating service to permit the next step only after the prior step completes.

Kafka transactions can atomically commit multiple records across multiple partitions/topics when consumers read with read_committed, yet atomicity does not create total ordering across partitions. Consumers must still understand business relationships between events.

## 13. Using Kafka Streams for keyed processing

Kafka Streams organizes processing into tasks bound to partitions. When data is partitioned by key, records with the same key can be processed within the same task in partition order.

Example:

~~~java
StreamsBuilder builder = new StreamsBuilder();

KStream<String, OrderEvent> events =
    builder.stream("order-events");

KStream<String, OrderEvent> keyed =
    events.selectKey((oldKey, event) -> event.orderId());

KStream<String, OrderEvent> ordered =
    keyed.repartition(
        Repartitioned.<String, OrderEvent>as("orders-by-id")
            .withKeySerde(Serdes.String())
            .withValueSerde(orderEventSerde)
    );

ordered.processValues(
    () -> new OrderStateProcessor()
);

builder.build();
~~~

This example illustrates re-keying to orderId and repartitioning so events of the same order land in the same partition before stateful processing. Define actual serdes and processors per your application.

### 13.1. When is repartitioning needed?

If the original key was not the entity ID or the key changed within the topology, records of the same entity may sit in different partitions. selectKey() only modifies the key inside the stream; when downstream operations need key-based grouping/stateful processing, Kafka Streams may require repartitioning. Declaring repartition() explicitly makes the topology easier to inspect.

A repartition topic creates a new stream partitioned by the new key. Subsequent keyed operations then execute using the new partition mapping.

### 13.2. State stores and per-key ordering

Kafka Streams state stores are typically partitioned by the same key as the input. One task processes data for the partitions assigned to it. Records sharing a key land in the same partition, so entity state updates in partition record order.

If the topology has multiple branches, joins, or multiple input topics, understand the semantics of join windows, timestamps, and repartitioning. Kafka Streams does not automatically create business ordering across independent input topics.

### 13.3. Exactly-once does not mean global ordering

Kafka Streams can use exactly-once processing to coordinate outputs, state store changelogs, and offsets inside Kafka transactions. That protects processing consistency within Kafka Streams, yet does not establish global ordering across multiple partitions or automatically protect external database/HTTP side effects.

## 14. Handling out-of-order events with a state machine

For multi-step workflows, define valid states and valid state transitions.

Order workflow example:

~~~text
CREATED
   |
   v
PAID
   |
   v
INVENTORY_RESERVED
   |
   v
SHIPPED
   |
   v
COMPLETED
~~~

If ShipmentCreated arrives while the order is not yet in INVENTORY_RESERVED, the consumer should not automatically transition to SHIPPED when business rules require preserving the workflow.

A state machine can validate:

| Event | Valid current state | New state |
|---|---|---|
| OrderCreated | Does not exist | CREATED |
| PaymentAuthorized | CREATED | PAID |
| InventoryReserved | PAID | INVENTORY_RESERVED |
| ShipmentCreated | INVENTORY_RESERVED | SHIPPED |
| OrderCompleted | SHIPPED | COMPLETED |

When an event is invalid:
- If a version is missing, wait for the prior event or replay.
- If the event is a duplicate, deduplicate.
- If the state transition is invalid, quarantine and investigate.
- If the event is stale, do not overwrite newer state.
- If the workflow is cancelled, emit a cancellation event per defined state transitions.

State machines and aggregate versions serve as the final safeguard when partition ordering is insufficient or data arrives from multiple sources.

## 15. Observing and diagnosing ordering issues

When entity state falls out of order, trace by entity key and version rather than looking only at overall consumer lag.

Log these fields:

~~~text
topic=order-events
partition=2
offset=105
key=order-42
eventId=evt-1002
aggregateVersion=2
eventType=PaymentAuthorized
consumerGroup=order-workflow
traceId=trace-abc
~~~

Metrics and signals to watch:

| Signal | Possible cause |
|---|---|
| Increasing version gaps | Missing events, retry topics reordering events, or producers publishing out of order |
| Increasing stale events | Duplicates, replays, or older producers sending late events |
| Same entity appearing in multiple partitions | Inconsistent keys/partitioners or partition count changed |
| High consumer lag on one partition | Hot key or a single high-volume entity |
| Growing retry topic lag | Downstream failures or overly long retry delays |
| Outbox version gaps | Non-sequential relay publishing or failing event-creation transactions |
| Duplicate event IDs | Publish retries, relay crashes after publish, or consumer replays |
| Rejected state transitions | Out-of-order arrivals or invalid workflow states |

Logs can be queried by aggregateId to reconstruct event history and cross-check versions. Never rely solely on timestamps to conclude ordering when systems have multiple producers or unsynchronized clocks.

## 16. Designing per-entity ordering for a workflow

When building a new workflow, follow this sequence:

1. Identify the aggregate/entity requiring ordering.
2. Choose a stable key representing the aggregate.
3. Define a monotonically increasing aggregate version.
4. Ensure all producers use the same key and partitioning rule.
5. Avoid multiple threads emitting events for the same aggregate without serialization.
6. Use a transactional outbox if the database and Kafka must stay consistent.
7. Process sequentially per partition or sequentially per key at the consumer.
8. Persist event IDs to deduplicate side effects.
9. Validate version and state transitions before updating.
10. Choose blocking retry or retry topics based on ordering requirements.
11. Commit offsets only after contiguously completed processing.
12. Monitor version gaps, stale events, duplicates, and partition distribution.

### Basic configuration example

~~~properties
# Producer
acks=all
enable.idempotence=true

# Consumer
enable.auto.commit=false
max.poll.records=100
isolation.level=read_committed
~~~

The settings above support reliability and commit management, but do not automatically establish per-entity ordering. Keys, versions, producer serialization, and the consumer processing model remain decisive.

## 17. Common design mistakes

- **Using eventId as the Kafka key:** every event has a different key, so steps of the same entity scatter across partitions.
- **Using a null key:** the partitioner may distribute records without preserving entity affinity.
- **Assuming the same key is always enough:** producers can still emit events out of order across multiple threads or instances.
- **Increasing partitions without assessing mapping:** keys can shift partitions and newer events can overtake older ones.
- **Dispatching each record to an unbounded worker pool:** records with the same key can finish out of order and queues pressure memory.
- **Committing immediately after enqueueing:** crashes can lose unfinished work from consumer progress.
- **Using retry topics without considering ordering:** later-step events can be processed before the failing event.
- **Relying solely on timestamps:** clocks and publish delays do not reliably reflect business sequences.
- **Assuming idempotence solves all duplicates and ordering:** it does not coordinate multiple producers or database side effects.
- **Assuming Kafka transactions create ordering across topics:** transactions guarantee atomicity within supported scopes, not total ordering.
- **Not checking aggregate version:** stale events or gaps can overwrite state incorrectly.
- **Lacking inbox/outbox:** crashes between database commits and Kafka publishing can lose or duplicate events.

## 18. Per-entity ordering checklist

| Item | Question to confirm |
|---|---|
| Entity boundary | Which entity needs ordering: order, account, booking, or inventory item? |
| Kafka key | Do all events of the entity use the same stable key? |
| Partitioner | Do producers share the same serializer and partitioning rule? |
| Partition count | Is there a plan before increasing the partition count? |
| Producer concurrency | Are multiple threads/instances emitting for the same aggregate? |
| Aggregate version | Do events carry a monotonically increasing version or sequence? |
| Consumer | Does the listener process sequentially per partition or per key? |
| Worker pool | Are queues bounded, lanes ordered, and completions tracked? |
| Retry | Could a retry topic let later events overtake failing ones? |
| Idempotency | Are event IDs deduplicated where side effects are committed? |
| Database | Is optimistic locking or version-based conditional updating used? |
| Outbox | Do database state and outbox events share the same transaction? |
| Cross-topic | Are there false assumptions about ordering across topics? |
| Monitoring | Are there alerts for version gaps, stale events, duplicates, and hot partitions? |

## 19. Conclusion

To maintain per-entity ordering across multi-step processing, route all events of the same aggregate to a single partition using a stable key, emit events with an incrementing sequence, and process sequentially per partition or per key. Kafka guarantees ordering within a single partition; producer, consumer, retry, database, and workflow layers must still coordinate to protect business order.

Aggregate versions detect duplicates, stale events, and gaps. Transactional outboxes ensure database changes and events are written in the same transaction; inbox and optimistic locking allow consumers to handle redeliveries safely. Retry topics, worker pools, partition expansions, and multiple topics can all alter observed ordering and must be designed deliberately.

No single Kafka setting creates end-to-end ordering across the whole system. Reliable guarantees come from consistent entity keys, explicit sequences, conditional state transitions, controlled asynchronous processing, and recovery strategies for late or redelivered events.
