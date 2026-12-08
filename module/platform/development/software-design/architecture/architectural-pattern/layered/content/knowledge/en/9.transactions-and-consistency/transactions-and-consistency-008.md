# Coordinating Data Commits and Message Publishing with Transactional Outbox

A use case often both changes data in a database and needs to notify other systems: creating an order and emitting `OrderPlaced`, updating a profile and emitting `CustomerUpdated`, or recording payment and sending an event to an accounting service. These two actions occur in two systems with separate commit mechanisms. If the application writes to the database successfully but fails to publish the message, the data has changed without downstream systems knowing. If publishing the message succeeds but the database transaction rolls back, other systems process an event with no corresponding data change.

**Transactional outbox** bridges this gap by writing both the business change and a record describing the message to emit within the same database transaction. A separate forwarding process reads committed outbox records and sends them to the message broker. Thus, the intent to emit a message is durably stored alongside the business data.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using layered architecture — this lesson focuses on transaction boundaries, organizing outbox and relay components, handling duplicate deliveries, ordering, idempotent consumers, and operational trade-offs. Outbox is a coordination pattern between a database and a messaging system; it does not turn the two systems into a single distributed transaction.

## 1. The Dual Write Problem

Suppose an order placement API must perform two actions:

1. Save the order with status `PLACED` in the database.
2. Publish an `OrderPlaced` event to a broker so inventory, payment, or notifications can proceed.

If code writes to the database and then publishes to the broker sequentially, there are two failure windows:

```mermaid
flowchart TD
    A[Receive place-order request] --> B[Commit order to DB]
    B --> C[Publish OrderPlaced to broker]
    C --> D[Done]
    C --> E[Network error / broker unavailable]
    E --> F[Order exists in DB, broker lacks event]
```

Reversing the order does not solve it either:

```mermaid
flowchart TD
    A[Receive place-order request] --> B[Publish OrderPlaced to broker]
    B --> C[Commit order to DB]
    C --> D[Done]
    C --> E[DB transaction rolls back]
    E --> F[Broker has event for nonexistent order]
```

This is the **dual write** problem: the application must write to two independent systems without a shared atomic transaction. Naive retries can also produce duplicate messages or fail to recover state if the process crashes between the two operations.

## 2. How Transactional Outbox Works

An outbox adds a table inside the same database as the business data. Within a single local transaction, the application:

1. Applies business changes, such as creating an order.
2. Inserts an outbox record containing the event to publish.
3. Commits the transaction.

If commit succeeds, both the order and the outbox record exist. If it rolls back, neither is persisted. An independent relay reads committed outbox records, sends payloads to the broker, and marks the records as published.

```mermaid
flowchart TD
    A[PlaceOrder use case] --> T[DB transaction]
    T --> O[Insert / update Order]
    T --> X[Insert OutboxMessage]
    O --> C{Commit?}
    X --> C
    C -- Rollback --> R[No business changes\nand no pending events]
    C -- Commit --> DB[(Database: Order + Outbox)]
    DB --> P[Outbox relay]
    P --> M[Message broker]
    M --> K[Consumer]
    P --> U[Update published status]
    U --> DB
```

The critical requirement is that business data and the outbox record must be written in **the same transaction within the same atomic database boundary**. Writing the outbox to a different database simply recreates the dual write problem between two databases.

The outbox records the intent to emit an event, not necessarily a sent status inside the business transaction itself. Sending to the broker occurs after commit and is the relay's responsibility. Consequently, temporary broker unavailability does not lose track of messages that need to be sent.

## 3. Designing the Outbox Record

An outbox table minimally needs an event identifier, event type, associated business entity, payload content, and creation timestamp. With polling-based relays, delivery status, attempt count, and lease fields are usually added so multiple workers can share processing.

Illustrative PostgreSQL schema:

```sql
create table outbox_message (
    event_id          uuid primary key,
    aggregate_type    varchar(120) not null,
    aggregate_id      varchar(160) not null,
    aggregate_version bigint,
    event_type        varchar(160) not null,
    schema_version    integer not null default 1,
    payload           jsonb not null,
    occurred_at       timestamptz not null,
    status            varchar(20) not null,
    attempts           integer not null default 0,
    next_attempt_at   timestamptz not null,
    locked_until      timestamptz,
    lock_token        uuid,
    published_at      timestamptz,
    last_error        text
);

create index ix_outbox_pending
    on outbox_message (status, next_attempt_at, occurred_at);

create index ix_outbox_aggregate
    on outbox_message (aggregate_type, aggregate_id, aggregate_version);
```

Column purposes:

| Field | Purpose |
|---|---|
| `event_id` | Unique identifier so relays and consumers recognize the same event across retries |
| `aggregate_type`, `aggregate_id` | Identifies the business object type and instance the event belongs to |
| `aggregate_version` | Can be used to preserve ordering or detect out-of-version events |
| `event_type` | Event type name, e.g., `OrderPlaced` |
| `schema_version` | Payload structure version to support event contract evolution |
| `payload` | Serialized event data, usually JSON or an agreed format |
| `occurred_at` | Timestamp when the event was recorded in the domain |
| `status`, `attempts`, `next_attempt_at` | Relay status and retry schedule |
| `locked_until`, `lock_token` | Lease allowing a worker exclusive processing rights for a bounded window |
| `published_at` | Timestamp when the relay confirmed broker acceptance |
| `last_error` | Most recent error details for diagnostics |

Actual schemas can be simpler. A small single-worker relay may not need leases yet; a change data capture (CDC) setup may not need to update delivery status directly in the table. Pick columns matching your relay mechanism and operational requirements.

Payloads should contain the data consumers need to handle the event while avoiding unnecessary secrets or personal data on the broker. Define schemas, versioning compatibility rules, and event timestamp semantics. Avoid treating the payload as an arbitrary dump of an entire ORM entity.

## 4. Writing the Outbox with Business Changes in Spring

Suppose an application uses Spring Boot, Spring Data JPA, and one transaction manager governing the same database. The service creates the order and inserts the outbox record inside the same `@Transactional` method.

```java
@Service
@RequiredArgsConstructor
class PlaceOrderService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    @Transactional
    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.lines());
        order.place();
        orderRepository.save(order);

        OrderPlacedPayload payload = new OrderPlacedPayload(
            order.id().value(),
            order.customerId().value(),
            order.total().amount(),
            order.total().currency().getCurrencyCode()
        );

        OutboxMessage message = OutboxMessage.pending(
            UUID.randomUUID(),
            "Order",
            order.id().value().toString(),
            "OrderPlaced",
            1,
            toJson(payload),
            Instant.now()
        );
        outboxRepository.save(message);

        return order.id();
    }

    private String toJson(Object payload) {
        try {
            return objectMapper.writeValueAsString(payload);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Unable to serialize event payload", exception);
        }
    }
}
```

`OrderRepository` and `OutboxRepository` must participate in the same transaction manager and database transaction. When `outboxRepository.save` fails, the exception rolls back the transaction per Spring rules; the order change rolls back too. When commit succeeds, both records are durable and ready for the relay to read.

Key practices when applying this pattern:

- Do not publish directly to the broker inside `@Transactional` and assume both systems commit atomically. A database transaction does not encompass a broker transaction.
- Do not use `@TransactionalEventListener(phase = AFTER_COMMIT)` as the sole persistence guarantee. If the process stops after commit but before the listener publishes the event, the event can still be lost since no durable record exists for a relay to recover.
- Generate a stable `event_id` and store it alongside the payload. That ID must remain unchanged across relay retries.
- If payload serialization or outbox saving fails, let the transaction fail per policy. Never catch the exception and commit the business change while dropping a required event.
- If a use case emits multiple events, write all outbox records inside the same business transaction.

The example uses `Instant.now()` for readability. In real applications, inject a `Clock` for deterministic time testing and to avoid direct dependence on the system clock.

## 5. Relay: Turning Outbox Records into Messages

A relay is a background process that reads committed records and dispatches messages to the broker. Two common implementation approaches exist:

| Relay Approach | Mechanism | Best Suited When |
|---|---|---|
| Polling publisher | Periodically queries unsent records, claims, publishes, and updates status | You want direct in-app or worker deployment with easy observability and retry control |
| Change data capture (CDC) | Reads database transaction logs like WAL or binlog and streams outbox records to the broker | CDC infrastructure exists, continuous event streaming is needed, and polling queries should be reduced |

### Polling Relay

A polling relay can run on a short interval or continuously in batches. A safe workflow separates claiming ownership from network calls:

1. In a short transaction, claim a batch of pending records by setting status `IN_PROGRESS`, `lock_token`, and `locked_until`.
2. Commit the claim transaction so other workers do not pick up the same records while the lease is active.
3. Publish each message to the broker with `event_id` as a message key or header identifier.
4. If the broker acknowledges, open another short transaction to mark `PUBLISHED`, set `published_at`, and clear the lease.
5. If publishing fails, increment attempts, set `next_attempt_at` and error details, and return the record to pending status; or move it to a manual-intervention status per policy.

Illustrative PostgreSQL claim query:

```sql
with candidates as (
    select event_id
    from outbox_message
    where (
        status = 'PENDING'
        and next_attempt_at <= now()
    ) or (
        status = 'IN_PROGRESS'
        and locked_until < now()
    )
    order by occurred_at, event_id
    for update skip locked
    limit :batch_size
)
update outbox_message as message
set status = 'IN_PROGRESS',
    lock_token = :worker_token,
    locked_until = now() + interval '30 seconds',
    attempts = attempts + 1
from candidates
where message.event_id = candidates.event_id
returning message.*;
```

This statement must run inside a dedicated claim transaction. `FOR UPDATE SKIP LOCKED` lets multiple workers grab distinct batches without blocking each other on locks. After committing the claim, the worker publishes to the broker outside any database transaction.

When updating status post-publish, verify that `lock_token` still belongs to the worker:

```sql
update outbox_message
set status = 'PUBLISHED',
    published_at = now(),
    locked_until = null,
    lock_token = null,
    last_error = null
where event_id = :event_id
  and status = 'IN_PROGRESS'
  and lock_token = :worker_token;
```

If the update affects zero rows, the lease may have expired and been picked up by another worker. The relay should log and handle this situation; the message may already have been published, so subsequent deliveries may produce duplicates. Leases should exceed expected publish time or be renewed for large batches. Never hold database row locks while waiting on the broker, as a slow broker keeps transactions and connections tied up.

A simpler alternative selects and publishes inside the same row-locking transaction. This is easy to illustrate, yet holds transactions and database locks during network calls; under significant load or broker latency, it increases contention and consumes connections. Use it only after carefully assessing limits, small batch sizes, and bounded publish durations.

### Retries and Backoff

When the broker is temporarily unavailable, the relay must retry. Do not retry continuously without delays, as that amplifies load during outages. Use bounded exponential backoff with jitter, such as increasing wait times per attempt plus a small random offset.

```java
Duration retryDelay(int attempts) {
    long baseSeconds = 2L;
    long maxSeconds = 300L;
    long exponential = Math.min(maxSeconds, baseSeconds << Math.min(attempts, 7));
    long jitter = ThreadLocalRandom.current().nextLong(0, 4);
    return Duration.ofSeconds(Math.min(maxSeconds, exponential + jitter));
}
```

This is an illustrative retry policy that should be tuned to broker behavior, SLAs, and event criticality. Distinguish transient errors like timeouts or broker unavailability from permanent failures such as unserializable payloads or unsupported consumer schemas. Permanently failing events should not retry infinitely without alerts and a remediation workflow.

### CDC Relay

With CDC, a connector reads committed changes to the outbox table from the database's transaction log and streams them to the broker. For example, Debezium can tail PostgreSQL WAL or MySQL binlogs and emit change events to Kafka with proper configuration.

CDC eliminates continuous polling and can provide near-real-time streaming. However, the team must operate the connector, monitor offsets, schemas, log-read permissions, transaction log retention, and snapshot/restart behavior. CDC does not remove the need for payload design, consumer idempotency, or outbox table housekeeping. Record marking/cleanup mechanics depend on the chosen CDC tool and configuration.

## 6. Why Can Transactional Outbox Still Send Duplicates?

Consider this sequence:

1. The relay sends an `OrderPlaced` message to the broker.
2. The broker accepts and persists the message.
3. The relay crashes before updating `status = 'PUBLISHED'` in the database.
4. The lease expires or another worker claims the record.
5. The relay resends the same event.

The broker can receive two copies of the same `event_id`. This is not an outbox bug; it is a consequence of being unable to atomically commit both broker acknowledgment and a database status update inside one local transaction.

Therefore, transactional outbox typically guarantees **at-least-once delivery**: a durably recorded event will be retried by the relay until acknowledged or moved to an error-handling state per policy. It does not by itself guarantee each consumer processes the event strictly once. Never advertise an outbox as "end-to-end exactly once."

The design must tolerate duplicates and make repeated handling safe. Keep `event_id` stable across retries; never generate a new ID on resend.

## 7. Idempotent Consumers and Inbox Deduplication

Consumers should handle the same event multiple times without duplicating business effects. A common technique is storing processed `event_id` values in an inbox table inside the same transaction as the consumer's business changes.

Example schema:

```sql
create table processed_message (
    consumer_name varchar(120) not null,
    event_id uuid not null,
    processed_at timestamptz not null,
    primary key (consumer_name, event_id)
);
```

In PostgreSQL, registration can use `ON CONFLICT DO NOTHING` and inspect the inserted row count:

```sql
insert into processed_message (consumer_name, event_id, processed_at)
values (:consumer_name, :event_id, now())
on conflict (consumer_name, event_id) do nothing;
```

If the insert creates one row, this is the first delivery; if zero rows are added due to a unique key conflict, the consumer has already seen this event. This atomic approach prevents two workers from both reading no inbox record and both applying the effect. On other DBMSs, use upsert syntax or equivalent conflict handling.

Consumer execution sequence:

1. Begin the consumer's database transaction.
2. Attempt to insert `(consumer_name, event_id)` into the inbox table.
3. If the unique key already exists, the event was processed previously; exit without repeating effects.
4. If the insert succeeds, apply business changes within the same transaction.
5. Commit the database, and only then acknowledge the message to the broker via the client's ack mechanism.

Illustrative code:

```java
@Transactional
public void handle(OrderPlacedEvent event) {
    boolean firstDelivery = inboxRepository.tryRegister(
        "inventory-service", event.eventId(), Instant.now()
    );

    if (!firstDelivery) {
        return; // Duplicate: business effect was already committed previously.
    }

    inventoryService.reserveFor(event.orderId(), event.lines());
}
```

`tryRegister` can be implemented via the insert statement above, returning `true` when one row is inserted. It must rely on a database unique constraint and DBMS-appropriate conflict handling, not a read-then-insert check where two concurrent consumers can both read absence. Because inserting the inbox row and updating inventory share the same transaction, if the business update fails, the inbox record rolls back too; the broker can redeliver for a later retry.

Acknowledging the broker must occur after the consumer transaction commits successfully. If you ack before commit and the database rolls back, the broker may not redeliver the message and the business effect is lost. If commit succeeds but ack fails, the broker redelivers; the inbox catches the duplicate.

An inbox does not automatically make external side effects idempotent. If a consumer calls a payment API or sends an email, that action sits outside the consumer's database transaction. It may require a provider-supported idempotency key, another outbox for the next step, or a compensating workflow.

## 8. Event Ordering and Multiple Workers

Outbox records are often processed in batches and may have multiple workers. If event ordering matters, sorting solely by `occurred_at` does not guarantee every consumer receives the exact business order:

- Two transactions can commit in a different order than their timestamp creation order.
- Multiple workers may publish events for the same aggregate concurrently.
- Brokers may only guarantee ordering within a partition or specific scope.
- Retrying an older event can make it arrive after a newer event.

If per-aggregate ordering is needed, generate a monotonically increasing `aggregate_version` or event sequence number in the same transaction as the aggregate update. The relay must ensure later versions are not emitted before earlier ones for the same aggregate; workers can partition by `aggregate_id`, claim by group, or only claim the next version. When publishing to Kafka, use `aggregate_id` as the key so events for the same aggregate land in the same partition. Design this to align with partitioning and consumer counts.

Not every event type requires global ordering. Global ordering reduces parallelism. Clearly define the required ordering scope: system-wide, per aggregate type, or only per aggregate instance.

## 9. Operations, Permanent Failure Retries, and Outbox Cleanup

The outbox is operational data that grows continuously. Monitor it and define retention policies:

| Metric / Policy | What to Observe or Decide |
|---|---|
| Pending record count | Is it growing faster than the relay can process? |
| Age of oldest pending record | How long has the oldest event been waiting? |
| Publish and retry rate | Is the relay keeping up with event creation volume? |
| Failed or dead-letter record count | Are there malformed payloads or repeated broker rejections? |
| Expired leases | Are workers crashing or holding tasks past lease expiration? |
| Table and index size | Does the outbox need partitioning, archiving, or scheduled cleanup? |
| Retention | How long to retain published records for investigation, replay, or audit compliance? |

Do not delete records immediately upon publish if investigation or replay capability is needed. A cleanup job can delete or archive `PUBLISHED` records after the retention window. Never clean up pending records, active-lease records, or records under investigation. With CDC, consider offsets and connector replay needs before deleting source rows.

If an event exceeds allowed retry attempts, move it to `FAILED`/dead-letter and raise an alert. Provide tools or procedures to inspect payloads, diagnose causes, fix configuration bugs, and replay safely. Never mark records `PUBLISHED` just to clear a queue when the broker has not acknowledged receipt.

## 10. Testing Transactional Outbox

Tests should target boundaries where events can be lost or duplicated:

1. **Successful commit:** when placing an order succeeds, the database contains both the order and the outbox record with the exact `event_id`, event type, and payload.
2. **Rollback:** if saving the outbox fails or the use case throws before commit, neither order changes nor outbox rows exist afterward.
3. **Successful relay publish:** records are claimed, sent to the broker, and transitioned to `PUBLISHED`.
4. **Broker failure:** records are not marked published; retries are scheduled and attempt counts increment.
5. **Crash after publish:** simulate broker acceptance before relay status update; resending produces a duplicate with the same `event_id`.
6. **Consumer duplicate:** deliver the same `event_id` twice and verify business effects commit only once.
7. **Consumer rollback:** if business handling fails, the inbox record is not committed; the message can be redelivered.
8. **Multiple workers:** verify claiming/leasing prevents concurrent processing of the same record normally and expired leases recover after worker crashes.
9. **Ordering:** if required by the business, verify versions of the same aggregate are not emitted out of order.

Use a real database compatible with your claim queries when testing `SKIP LOCKED`, unique constraints, and transaction isolation. Pure mock tests cannot verify database locking or commit behavior.

## 11. Transactional Outbox Does Not Solve Every Distributed Problem

Outbox solves writing business data and recording the intent to emit messages inside the same database transaction. It does not guarantee:

- Broker and database committing in one atomic transaction.
- Consumers receiving only a single copy.
- Multiple services updating data as a single ACID transaction.
- Instantaneous event processing; relays and brokers introduce latency.
- A multi-service chain automatically rolling back all changes when the last step fails.

For multi-service workflows, outbox can be combined with sagas: each step commits local state and emits the next event/command; if a later step fails, the saga coordinates business-level compensating actions. If a system genuinely requires distributed transactions and infrastructure supports them, alternatives can be considered, though operational costs and coupling must be weighed.

Outbox fits when an application needs durable event emission after database changes, tolerates asynchronous processing, and can design idempotent consumers. For internal operations that do not notify external systems, adding an outbox introduces unnecessary complexity.

## 12. Adoption Process in a Use Case

When you need to publish messages after changing data, follow these steps:

1. Identify the business change and the message to emit; name the event after what happened, such as `OrderPlaced`.
2. Determine the minimum data consumers need and design a versioned payload.
3. Insert the outbox record in the same transaction as the business change using the same database transaction manager.
4. Choose a polling relay or CDC based on infrastructure and latency requirements.
5. Design retries, leases, observability, and handling for permanently failing events.
6. Keep `event_id` stable and make consumers idempotent, typically via an inbox with a unique constraint.
7. If ordering is required, define its scope and apply appropriate versions/partitions.
8. Test rollbacks, mid-step crashes, duplicates, concurrency, and cleanup.

Transactional outbox ensures a business change and the intent to notify about it are persisted together. Relays can resume publishing after crashes, while idempotent consumers safely handle redeliveries. Understanding at-least-once limits, transaction scopes, ordering, and outbox data lifecycles lets teams coordinate databases and message brokers reliably without assuming both share a single commit mechanism.
