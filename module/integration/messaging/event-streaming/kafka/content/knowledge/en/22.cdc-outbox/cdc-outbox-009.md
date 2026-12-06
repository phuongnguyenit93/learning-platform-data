# Designing Outbox Event IDs, Aggregate Keys, and Event Ordering

## Three Questions Every Outbox Event Must Answer

When an application writes business changes and events in the same database transaction, the transactional outbox ensures the event to emit is never detached from the committed change. However, for downstream to process correctly during retries, restarts, replays, or concurrent requests updating the same aggregate, every event needs three clearly designed properties:

- **Event ID:** a stable identifier of a logical event, used to identify it and prevent duplicate processing.
- **Aggregate key:** a key representing the business entity the event belongs to, used to route related events to the same Kafka partition.
- **Aggregate sequence:** a monotonically increasing number scoped to an aggregate, used to verify order and detect late or missing events.

These three values serve distinct purposes. Event ID answers "is this the same event encountered before?". Aggregate key answers "which events must share an ordered stream?". Sequence answers "where does this event sit in the aggregate's history?". One field should never carry all three roles.

In the KAFKA module, properly designing these three attributes lets CDC/outbox emit events that can be retried and replayed safely while preserving ordering per order, account, customer, or other aggregate.

## 1. Event ID: Stable Identity of an Event

### 1.1 Event ID Differs from Aggregate ID

An aggregate can emit multiple events over its lifecycle. For instance, order `order-42` sequentially emits `OrderPlaced`, `PaymentAuthorized`, `OrderPacked`, and `OrderShipped`. These events belong to aggregate `order-42`, yet each must have its own event ID.

| Field | Example | Meaning |
|---|---|---|
| `event_id` | `0194...` | Identifies a single logical event |
| `aggregate_id` | `order-42` | Identifies the order owning the event |
| `aggregate_type` | `Order` | Aggregate type |
| `aggregate_sequence` | `7` | Event position in the aggregate's history |

Never use `aggregate_id` as the event ID because multiple events of the same order would be mistaken for one event. Never use sequence alone as the event ID because sequence is only unique per aggregate, not globally across the system.

### 1.2 Choosing an Event ID Format

Event IDs are typically UUIDs or another system-generated unique identifier. For example:

```java
UUID eventId = UUID.randomUUID();
```

Random UUIDs have negligible collision probability and require no central ID generator. UUIDv7 provides near-time-ordered sorting, which can benefit database/index locality, though it does not replace aggregate sequence.

Do not use a timestamp alone as the event ID: multiple events can be generated within the same time unit, clocks across instances can skew, and timestamps do not reliably represent commit order.

If a command is resent due to a client retry, distinguish two cases:

- Command retry for the same business request: use a stable `command_id` or idempotency key to avoid creating two aggregate transitions and two logical events.
- A genuinely new business action occurred: generate a new event ID, even if the payload resembles an earlier event.

Never regenerate the event ID when a relay/CDC re-reads the same outbox row. The ID is generated and persisted with the outbox row in the database; all republish attempts must keep that exact ID.

### 1.3 Event ID Is the Deduplication Key

Consumers can receive the same event multiple times due to connector restarts, application-level producer retries, failed offset commits, or replays. Consumers use `event_id` to detect already-processed events.

A simple inbox table:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id       UUID NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Include `consumer_name` in the key so multiple independent logical consumers can handle the same event. Within the same database transaction as the side effect, the consumer inserts the event ID into this table. If a unique constraint violation occurs, the event was already processed and can be skipped per policy.

Never record the inbox marker in a separate transaction before executing the side effect in another transaction. If the marker commits and the side effect fails, subsequent redeliveries will be deduplicated away and the side effect will never execute. The inbox marker and side effect must share the same transaction at the target database.

## 2. Aggregate Key: Routing Related Events to the Same Partition

### 2.1 Aggregate Key Is the Routing Key

The Kafka producer uses the record key to choose a partition. When events for the same aggregate share the same key and topic, they are routed to the same partition by the active partitioner. Kafka guarantees append/read order within a single partition.

Example:

```text
Topic: order-events

Key=Order:order-42  -> Partition 2
Key=Order:order-42  -> Partition 2
Key=Order:order-42  -> Partition 2

Key=Order:order-99  -> Partition 0
Key=Order:order-99  -> Partition 0
```

Events for `order-42` can be processed sequentially in partition 2; `order-99` can be processed in parallel in partition 0.

### 2.2 Creating a Stable, Unambiguous Key

If IDs are only unique within each aggregate type, combine `aggregate_type` and `aggregate_id` into a canonical key:

```java
String aggregateKey = aggregateType + ":" + aggregateId;
```

For example, `Order:42` and `Customer:42` are distinct keys. Keys must stay stable across application versions and exclude random timestamps, request IDs, or unnecessary personal data.

When a producer sends an event:

```java
ProducerRecord<String, OutboxEvent> record = new ProducerRecord<>(
        "domain-events",
        aggregateKey,
        event
);

kafkaTemplate.send(record);
```

With Debezium Outbox Event Router, configure the aggregate ID column as the Kafka record key per your outbox schema and SMT version. When using SMTs, verify the actual key in Kafka using a consumer or record inspection tool rather than relying solely on table column names.

### 2.3 Same Key Across Different Topics Does Not Create Shared Ordering

Kafka ordering applies only within a single partition. If `OrderPlaced` routes to `order-events` and `PaymentAuthorized` routes to `payment-events`, even with identical aggregate keys, they reside in two independent logs. A consumer subscribing to both topics gets no Kafka-guaranteed global order between them.

If consumers need aggregate ordering across multiple event types, consider routing them into one topic using an event envelope with `event_type`, or using transaction metadata/sequences so the consumer coordinates order itself. Do not assume identical keys across two topics form a shared queue.

## 3. Aggregate Sequence: Verifiable Business Order

### 3.1 Why Use a Sequence When Kafka Already Has Offsets?

A Kafka offset is a record's position within one partition. It is not the business version of an aggregate:

- An aggregate can move to a different partition if partition count or the partitioner changes.
- Multiple aggregates share one partition, interleaving their offsets.
- Consumers may receive events from retry topics or DLT replays, no longer in original order.
- An event can be re-emitted at a new offset with the same event ID.
- Consumers may subscribe to multiple topics/partitions with no single shared offset.

`aggregate_sequence` is a monotonically increasing number assigned by the business source to each event of an aggregate. Example:

| Aggregate | Event ID | Event type | Sequence |
|---|---|---|---:|
| `Order:42` | `evt-a1` | `OrderPlaced` | 1 |
| `Order:42` | `evt-a2` | `AddressChanged` | 2 |
| `Order:42` | `evt-a3` | `PaymentAuthorized` | 3 |
| `Order:99` | `evt-b1` | `OrderPlaced` | 1 |
| `Order:42` | `evt-a4` | `OrderPacked` | 4 |

Sequence only needs to be contiguous within the defined aggregate/stream scope. It does not need to be globally unique across the entire system.

### 3.2 Sequence Is Not a Timestamp

Timestamps represent clock time; sequences represent serialized logical order for an aggregate. Two transactions can run on two application instances with skewed clocks. An earlier event creation timestamp does not prove that transaction committed first.

Do not sort events by `created_at` or UUIDv7 as a replacement for sequence when business rules demand exact ordering. Use a sequence assigned atomically inside the database transaction.

### 3.3 Aggregate Version vs. Event Sequence

Some domain models have an `aggregate_version` that increments once per aggregate update. If every update always emits exactly one event, version can serve as sequence. If a single transaction emits multiple events, you need a dedicated event sequence or must allocate a contiguous range for the events in that transaction.

Do not assume `aggregate_version` and `aggregate_sequence` are identical by default. Explicitly define whether the sequence counts each command, each state transition, or each emitted event.

## 4. Safely Assigning Sequences in the Database

### 4.1 Storing the Counter on the Aggregate

PostgreSQL example with an `event_sequence` column in `orders`:

```sql
ALTER TABLE orders
    ADD COLUMN event_sequence BIGINT NOT NULL DEFAULT 0;
```

Within the same transaction writing the order and outbox, allocate the sequence atomically:

```sql
UPDATE orders
SET event_sequence = event_sequence + 1
WHERE id = :order_id
RETURNING event_sequence;
```

The returned value becomes `aggregate_sequence` for the newly created event. Updating the row locks the aggregate inside the transaction; two concurrent transactions updating the same order serialize on that row. If the transaction rolls back, both the counter change and outbox row roll back.

If one transaction needs to emit three events, increment the counter by three and assign three consecutive numbers within the same transaction. Determine event order inside the command before inserting outbox rows.

### 4.2 Protecting with a Unique Constraint

The outbox schema can store:

```sql
CREATE TABLE outbox_events (
    event_id            UUID PRIMARY KEY,
    aggregate_type      VARCHAR(100) NOT NULL,
    aggregate_id        VARCHAR(100) NOT NULL,
    aggregate_sequence  BIGINT NOT NULL,
    event_type          VARCHAR(200) NOT NULL,
    event_version       INTEGER NOT NULL,
    payload             JSONB NOT NULL,
    occurred_at         TIMESTAMPTZ NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_outbox_aggregate_sequence
        UNIQUE (aggregate_type, aggregate_id, aggregate_sequence)
);

CREATE INDEX idx_outbox_aggregate_order
    ON outbox_events (aggregate_type, aggregate_id, aggregate_sequence);
```

The primary key guards event ID; the unique constraint prevents duplicate sequence numbers within an aggregate. Both constraints catch bugs at the database layer rather than relying solely on application code.

### 4.3 Never Assign Sequences Outside the Transaction

If the application picks a sequence in memory, uses a timestamp, or increments a local variable prior to database commit, multiple instances can issue colliding sequences or commit in an order different from number assignment.

Sequences must be allocated and written to the outbox in the same database transaction as the aggregate update. Use row locks, optimistic locking with retries, or a proven per-aggregate serialization mechanism.

With optimistic locking, if two commands read the same old version, only one transaction can commit the update. The losing transaction must reload state and regenerate the event/sequence from the new state; never emit the old event with a conflicting sequence.

## 5. Writing Outbox Events in a Spring Transaction

### 5.1 Event Envelope

An event envelope can follow this structure:

```json
{
  "event_id": "4a1d8a4a-ec73-4e54-8f93-9a2a2b20f00a",
  "event_type": "OrderPlaced",
  "event_version": 1,
  "aggregate_type": "Order",
  "aggregate_id": "order-42",
  "aggregate_sequence": 7,
  "occurred_at": "2026-11-20T10:15:30Z",
  "correlation_id": "checkout-req-884",
  "causation_id": "command-119",
  "payload": {
    "customer_id": "customer-9",
    "total_amount": 1250000,
    "currency": "VND"
  }
}
```

`occurred_at` aids auditing and observability; `aggregate_sequence` governs ordering. `correlation_id` links activities across a flow; `causation_id` identifies the command/event that triggered the current event.

### 5.2 Service Example

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    @Transactional
    public void placeOrder(CreateOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        // In real implementations, the repository runs UPDATE ... RETURNING
        // or an equivalent lock/version mechanism to allocate sequence atomically.
        long sequence = orders.nextEventSequence(order.getId());

        UUID eventId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(
                eventId,
                order.getId(),
                sequence,
                order.getCustomerId(),
                order.getTotalAmount()
        );

        outbox.save(OutboxEvent.from(
                eventId,
                "Order",
                order.getId(),
                sequence,
                "OrderPlaced",
                1,
                toJson(event)
        ));
    }
}
```

`orders.nextEventSequence()` is an illustrative repository method; it must perform atomic sequence allocation inside the same transaction, not read and increment a plain Java variable. `orders.save()` and `outbox.save()` must share the same database transaction manager.

### 5.3 Idempotency for Event-Creating Commands

If a client resends `PlaceOrder` because it did not receive a response, the application could create a second order/event unless command idempotency exists. Use a unique `idempotency_key` per client/command with a database unique constraint so retried requests return the existing outcome.

Command idempotency prevents duplicating business actions; event IDs prevent processing the same event multiple times. These two layers protect against two distinct scenarios.

## 6. Preserving Ordering When Emitting the Outbox to Kafka

### 6.1 Kafka Key and Partition

When a relay/CDC publishes outbox rows, the record key should be a stable aggregate key such as `Order:order-42`. The producer partitioner routes events sharing that key to the same partition within a topic given consistent partitioning config.

```text
Database outbox
  Order:42 seq=1  -> Kafka key Order:42 -> topic P2
  Order:99 seq=1  -> Kafka key Order:99 -> topic P0
  Order:42 seq=2  -> Kafka key Order:42 -> topic P2
  Order:42 seq=3  -> Kafka key Order:42 -> topic P2
```

Kafka preserves append order in partition 2. To preserve business order, the producer/relay must also send sequence 1 before sequence 2 and sequence 3. Sharing a key does not fix a relay sending sequence 3 ahead of sequence 2.

### 6.2 Concurrent Relays Can Scramble Order

A polling relay can fetch multiple outbox rows and dispatch them to multiple workers. If workers process rows for the same aggregate in parallel, sequence 8 may publish before sequence 7 even though the database stored them in order.

Ways to avoid this:

- Route the same aggregate to a single worker/queue by key.
- Publish the next sequence only after the previous sequence for that aggregate succeeds.
- Use CDC reading the transaction log to maintain source ordering within connector capabilities while routing identical aggregate keys to the same Kafka partition.
- Include sequences on events so consumers detect reordering instead of blindly trusting the relay.

When running multiple relay instances, use ownership/partitioning or proper locking so two instances never publish the same aggregate simultaneously. Leases/locks must include fencing or safe expiration so a stale instance cannot keep publishing after losing ownership.

### 6.3 What Does Producer Idempotence Help With?

Enabling `enable.idempotence=true` lets the Kafka producer handle request retries without appending duplicate batches within a producer ID/sequence scope. Compatible `acks=all` and retry settings improve durability during broker failures.

An idempotent producer does not deduplicate two independent `send()` calls from an application relay, nor does it ensure sequence 7 is sent before sequence 8 if code invokes send out of order. Event ID and aggregate sequence remain necessary.

### 6.4 Changing Partition Count Can Affect Ordering

With hash-based partitioners, increasing partition count can map an existing aggregate key to a different partition going forward. Old events stay in the old partition while new events land in the new partition; Kafka provides no ordering guarantee across two partitions.

When per-aggregate ordering is a strict requirement, plan partition expansion carefully: use stable routing/partition mappings, create a new topic version and migrate, or rely on consumer-side sequence checks to detect/resolve reordering. Never raise partition counts on critical topics without evaluating key routing impact.

## 7. Consumers Checking Duplicates and Sequences

### 7.1 Inbox Deduplication

The consumer executes side effects and records the processed event ID inside the same database transaction:

```java
@Transactional
public void handle(OrderEvent event) {
    boolean firstDelivery = inboxRepository.insertIfAbsent(
            "order-projection",
            event.eventId()
    );

    if (!firstDelivery) {
        return; // Event ID already processed
    }

    orderProjection.apply(event);
}
```

`insertIfAbsent()` must be backed by a unique constraint/upsert whose result is checked. When inbox marker insertion and projection update share a transaction, a rollback reverts both. When Kafka redelivers the event, the consumer can retry safely.

### 7.2 Checking Sequences Per Aggregate

The consumer can persist the last applied sequence:

```sql
CREATE TABLE aggregate_checkpoints (
    consumer_name       VARCHAR(120) NOT NULL,
    aggregate_type      VARCHAR(100) NOT NULL,
    aggregate_id        VARCHAR(100) NOT NULL,
    last_sequence       BIGINT NOT NULL,
    PRIMARY KEY (consumer_name, aggregate_type, aggregate_id)
);
```

Upon receiving an event:

- `sequence <= last_sequence`: stale or duplicate event; check event ID and skip per policy.
- `sequence = last_sequence + 1`: next expected event; apply it.
- `sequence > last_sequence + 1`: gap detected; defer/retry or fetch missing events before continuing.

Only enforce contiguous sequence rules if the consumer receives every event in that sequence range. If a topic only holds certain event types or a connector filters tables/events, sequences can legitimately have gaps. In that case, use a stream-specific sequence for the consumer contract or a mechanism defining allowable gaps.

### 7.3 Out-of-Order Events

Suppose a consumer has applied sequence 10 and receives sequence 12 before 11. Do not apply 12 hoping 11 will be harmless. Options include:

1. Place sequence 12 into a bounded per-aggregate buffer.
2. Locate sequence 11 from Kafka/replay source or wait for bounded retries.
3. Once sequence 11 is applied, proceed to process 12.
4. If the gap is not filled within a deadline, transition the aggregate to an investigation/reconciliation state.

Buffers must be bounded so a single aggregate missing an event cannot exhaust memory. If event 11 was lost due to retention or misrouting, rebuild the projection from a snapshot/event history.

### 7.4 Kafka Offsets and Aggregate Sequences Complement Each Other

Kafka committed offsets help consumers resume reading a partition after a restart. Aggregate sequences verify the business order of each individual aggregate. Never replace offsets with sequences; one partition contains many aggregates and consumers must still commit partition offsets.

When database side effects succeed yet the Kafka offset commit fails, the record may be redelivered. The inbox event ID blocks duplicate side effects; the sequence guards against applying stale events or skipping gaps.

## 8. Retries, DLTs, and Replays Can Alter Order

### 8.1 Retry Topics Detach Events from the Original Stream

If sequence 20 fails and moves to a retry topic, the consumer may continue processing sequence 21 on the main topic. When sequence 20 returns later, the observed order is no longer 20 followed by 21.

When an aggregate demands strict ordering, avoid retry topics that allow later events to overtake failed ones. Pause the partition/aggregate, hold pending state, or enforce a sequence gate in the consumer.

### 8.2 DLT Replay

When replaying from a DLT, preserve the original event ID, aggregate key, and aggregate sequence. Never mint a new event ID or sequence just because it is a replay; it remains the exact same logical event.

Replays should be rate-limited and check sequence before applying. If an aggregate has already advanced to sequence 30 and sequence 24 is replayed, the consumer must decide whether it is a duplicate/stale event, requires a rebuild, or warrants compensation—never apply it blindly.

### 8.3 Snapshots and Rebuilding Projections

When gaps cannot be filled via replay, projections can be rebuilt from a consistent snapshot plus the event stream after that snapshot. Snapshots must record each aggregate's sequence/version or a clear checkpoint so consumers know which events are already included.

Never combine a snapshot at time T with an arbitrary starting offset in the event stream; if the snapshot point and checkpoint are inconsistent, projections can drop or double-apply changes.

## 9. Outbox Schema Design Principles

A production outbox schema typically needs these fields:

| Field | Purpose |
|---|---|
| `event_id` | Unique key and deduplication |
| `aggregate_type` | Aggregate classification |
| `aggregate_id` | Aggregate identifier |
| `aggregate_sequence` | Event order within the aggregate |
| `event_type` | Domain event name |
| `event_version` | Payload contract version |
| `payload` | Serialized event content |
| `occurred_at` | Business timestamp per source clock |
| `correlation_id` | Links a processing flow |
| `causation_id` | Command/event that caused the current event |

Additional fields such as `tenant_id`, `traceparent`, `schema_ref`, or `source_service` can be useful. Avoid storing unnecessary sensitive information and avoid exposing internal database columns in public contracts.

Database constraints should protect:

- `PRIMARY KEY (event_id)`.
- `UNIQUE (aggregate_type, aggregate_id, aggregate_sequence)` if sequences are unique per aggregate.
- Indexes serving the connector/relay and cleanup jobs.
- Foreign keys or retention policies matching the aggregate lifecycle if needed.

Avoid creating too many indexes on high-write-rate outbox tables without measuring transaction and WAL impact.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using aggregate ID as event ID | Events of the same aggregate falsely deduplicated | Generate a unique event ID per event |
| Generating new event ID on relay retry | Consumers fail to recognize redelivery of same event | Persist ID in outbox and preserve on republish |
| Using timestamps to infer order | Clock skew and identical timestamps cause reordering | Allocate aggregate sequence in DB transaction |
| Omitting aggregate key | Events of same aggregate scatter across partitions | Use stable canonical key |
| Same key routed to multiple topics | No global ordering across topics | Use a shared topic or sequence/coordination |
| Relay processes same aggregate in parallel | Later sequence publishes before earlier sequence | Serialize dispatch per aggregate |
| Increasing partition count without checking key mapping | New aggregate events route to different partitions | Plan migration/routing and sequence validation |
| Relying solely on Kafka offset | Fails to detect stale events or gaps after replay | Use aggregate sequence |
| Committing inbox marker separately from side effect | Can mark processed even when side effect failed | Share DB transaction and unique constraint |
| Retry topic for strict-order events | Later events overtake failing ones | Pause/gate per aggregate or design ordered retries |
| Generating new IDs/sequences on replay | Breaks deduplication and aggregate history | Preserve original metadata on replay |

## 11. Design and Testing Process

1. Define aggregate boundaries and event types to emit.
2. Define stable event IDs, command idempotency keys, and ID generation rules.
3. Choose canonical aggregate keys containing no sensitive data.
4. Define sequence semantics: per event or per state transition; define stream scope.
5. Allocate sequences in the same database transaction using row locks, optimistic locking, or an equivalent atomic mechanism.
6. Add primary/unique constraints for event ID and aggregate sequence.
7. Write business state and outbox events in the same transaction.
8. Configure CDC/relay to route matching aggregate keys to the same Kafka topic/partition.
9. Ensure the relay does not dispatch events for the same aggregate out of order.
10. Consumers persist inbox markers in the same transaction as side effects.
11. Consumers validate sequences/gaps if the contract requires contiguous ordering.
12. Test concurrent commands, DB rollbacks, connector restarts, producer timeouts, duplicate deliveries, retry topics, DLT replays, and partition expansion.

## 12. Production Checklist

- Event ID is unique per logical event and immutable across retries/replays.
- Command idempotency is handled separately from event deduplication.
- Aggregate key is stable, canonical, and sent as the Kafka record key.
- Events requiring ordering share the same topic and partitioning strategy.
- Aggregate sequence is allocated atomically in the database transaction.
- Unique constraint enforces `(aggregate_type, aggregate_id, aggregate_sequence)`.
- Relay/CDC preserves publish order within each aggregate.
- Producer idempotence is enabled appropriately but not mistaken for business deduplication.
- Consumer inbox marker and side effect share one transaction.
- Consumer defines policies for duplicates, stale events, and sequence gaps.
- Retries/DLTs/replays preserve original event ID, aggregate key, and sequence.
- Partition expansion is evaluated because it can shift key mappings.
- Metrics track duplicate rate, sequence gaps, reorders, outbox lag, and retry/DLT age.
- Rebuild/reconciliation procedures exist when events go missing or aggregate sequences stall.

## Conclusion

Reliable outbox event design requires separating three concepts: event ID identifies a logical event, aggregate key routes related events to the same Kafka partition, and aggregate sequence expresses business order within the aggregate. Event IDs must survive retries/replays unchanged; aggregate keys must stay stable; sequences must be allocated atomically inside the same database transaction as business updates and outbox inserts.

Kafka guarantees ordering within a single partition, yet does not ensure the relay sends sequences in order, create cross-topic order, or prevent parallel consumer processing from scrambling order. Combining key routing, relay serialization, producer idempotence, inbox deduplication, and sequence validation enables a KAFKA system to replay safely, detect gaps/reordering, and preserve accurate history for every aggregate.
