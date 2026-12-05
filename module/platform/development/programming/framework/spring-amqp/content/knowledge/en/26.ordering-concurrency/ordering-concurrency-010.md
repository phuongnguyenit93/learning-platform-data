# Event Versioning and Detecting Out-of-Order Events

In asynchronous systems built with **RabbitMQ and Spring AMQP**, messages can arrive at consumers in a different order than the business originated them. The cause does not lie solely in the broker: there may be multiple publishers, multiple consumers, `prefetch`, parallel processing, retries, requeues, dead-lettering, or a worker re-emitting an old event after losing its connection.

A foundational solution is to attach a **per-business-entity event version** (often called `aggregateVersion`) to every message. The consumer persists the last applied version, compares the incoming version against it, and decides whether to **apply immediately, skip a duplicate, wait for a missing version, or quarantine a conflicting event**.

This lesson belongs to the **Ordering and Concurrency** chapter of the **SPRING_AMQP** module. Examples combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK confirmations, retries, dead-lettering, and durable storage to handle out-of-order events while remaining recoverable across failures.

## 1. Example: Out-of-Order Inventory Updates

Suppose product `P-100` starts with an inventory quantity of 0. The source service emits three inventory-change events:

| Event | `eventId` | `aggregateId` | `aggregateVersion` | Delta | Inventory After Ordered Application |
|---|---|---|---:|---:|---:|
| Stock receipt | `e1` | `P-100` | 1 | +10 | 10 |
| Stock shipment | `e2` | `P-100` | 2 | −3 | 7 |
| Restock | `e3` | `P-100` | 3 | +7 | 14 |

If the consumer receives `e2, e3, e1, e2` in sequence, with a duplicate `e2` appearing again at the end:

```text
Source service order:        e1(v1) ---- e2(v2) ---- e3(v3)
                                             |
Consumer arrival order:      e2(v2) -> e3(v3) -> e1(v1) -> e2(v2)
                               |         |         |         |
                               v         v         v         v
Consumer lastVersion=0       GAP(1)    GAP(1)    APPLY      DUP
                               |         |      v1,v2,v3     |
                               v         v         |         v
                             Buffer    Buffer    last=3    Skip
                                                 stock=14
```

Because addition and subtraction in this example can yield the same sum regardless of order, **ordering** bugs are sometimes masked. In real systems, many actions are non-commutative, such as:

- `OrderCreated → OrderPaid → OrderCancelled`: receiving `Cancelled` before `Created` can corrupt the state machine or lose a business decision.
- `BalanceReserved → BalanceReleased`: releasing funds before placing a hold can produce an invalid available balance.
- `AccountEnabled → AccountDisabled`: applying an older event after a newer one can unintentionally re-enable an account.
- Delta events `+10` and `−3` may trigger different business invariant checks (`quantity >= 0`) depending on order.

**Problem to solve:** Consumers must recognize a **version gap** and must not treat every unseen `eventId` as valid to apply immediately.

## 2. Distinguishing Identifier and Version Types

### 2.1. Four Critical Fields

A domain event should include at least the following information:

```json
{
  "eventId": "f8306bd6-c42a-4dd8-9d0a-a1e9f470f400",
  "eventType": "StockAdjusted",
  "schemaVersion": 1,
  "aggregateId": "45e97524-4553-4849-8301-1102bda4fdf6",
  "aggregateVersion": 12,
  "occurredAt": "2026-11-20T08:15:30Z",
  "data": {
    "delta": -3
  }
}
```

| Field | Question Answered | Rule |
|---|---|---|
| `eventId` | Which logical mutation/event is this? | **Keep identical** across relay retries or broker redeliveries; used for deduplication |
| `aggregateId` | Which business entity does the event belong to? | Scope for enforcing order **within the same aggregate** |
| `aggregateVersion` | After this change, what version is the aggregate at? | Increments **monotonically per aggregate** in the business transaction; consumers use it to detect gaps |
| `schemaVersion` | Which data structure version does the payload follow? | Used to parse/migrate JSON; does **not** reflect event order |

`occurredAt` aids operations, tracing, and lag measurement, yet **never replaces `aggregateVersion` for ordering**: machine clocks can drift, timestamps can collide, and Java object creation time differs from DB commit time.

For example, `schemaVersion=2` and `aggregateVersion=37` mean **the message format is version 2** while **the business entity has changed 37 times**. Confusing these two fields breaks gap/dedup logic.

### 2.2. Proper Scope of Version

`aggregateVersion` is normally meaningful only **within one `aggregateId`**, not as a system-wide sequence number:

```text
Product A:  A(v1) -> A(v2) -> A(v3)
Product B:  B(v1) -> B(v2) -> B(v3)
                    \
                     A and B can process in parallel,
                     but order must be enforced within A and within B
```

Versions of A and B can collide completely, so dedup/ordering keys must include `aggregateId`. Never compare `A(v3)` with `B(v2)` to conclude B arrived late.

Versioning conventions are a domain choice:

1. If **each state change emits exactly one event**, the version can increment by 1 per change.
2. If **one transaction emits multiple events for an aggregate**, using only `aggregateVersion` gives those events the same version. Add a separate `eventSequence` or design an envelope carrying all changes for that version.
3. If only **a subset** of changes emit events, source versions may skip steps that emit nothing; consumers cannot expect strictly contiguous integers unless the contract guarantees every version has an event.
4. If data is **snapshotted/rebuilt**, define the starting version from the snapshot and rules for handling older messages.

In the hands-on section, we use a clear contract: **each inventory adjustment emits exactly one event, incrementing version by exactly 1**, starting from version 0.

## 3. Why Doesn't RabbitMQ Guarantee Business Ordering Automatically?

A RabbitMQ queue orders enqueues and deliveries according to broker rules, yet that **does not promise consumer side effects always complete in business version order**.

### 3.1. Sources of Order Inversion

| Cause | Symptom |
|---|---|
| Multiple producers/channels | Two events created in DB order arrive at the exchange over two connections in reversed order |
| Parallel transactional outbox relays | A worker sends v2 while another worker is still retrying v1 |
| Multiple consumers on a queue | Consumer A receives v1 and runs slowly; Consumer B finishes v2 first |
| `prefetch > 1` with async processing | Multiple deliveries unacked; completions or side effects happen out of order |
| `basic.nack`/`basic.reject` with requeue | A failed message can be redelivered after newer messages were processed |
| TTL, retry queues, dead-letter, and DLQ replay | An old message returns to the work queue after a delay |
| Message priority, queue moves, or restarts | Delivery order can diverge from simple FIFO |
| Network timeouts and publisher retries | An older publish can be resent after a newer publish; causes duplicates or late arrivals |

A single queue with one synchronous sequential consumer sharply reduces order inversion **on the normal delivery path**. Still, you must handle redeliveries, duplicates, error recovery, and producer-side emission order. Optimizing throughput with multiple consumers turns ordering into an application-layer problem.

### 3.2. Single Active Consumer and Key Partitioning

RabbitMQ provides **Single Active Consumer (SAC)**: multiple consumers register on a queue, yet the broker picks only one active consumer at a time to receive deliveries. Queue setup can use argument `x-single-active-consumer=true` at declaration time:

```java
Queue ordered = QueueBuilder.durable("stock.adjusted.serial")
        .withArgument("x-single-active-consumer", true)
        .build();
```

SAC helps serialize consumption on **one queue**, but does not ensure messages **are published** in version order or stop a listener callback from offloading work to multiple threads and finishing out of order. Moreover, requeues/replays still require idempotency.

When throughput must scale while preserving order **per product**, partition messages into stable queues/shards via `hash(aggregateId) % N`, processing each partition sequentially, or use a routing layer that sends the same key to the same queue. Changing `N`, moving partitions, failover, and multiple producers all require corresponding policies. Partitioning is **stream optimization**, whereas checking `aggregateVersion` is **correctness protection**.

## 4. Issuing Correct Versions Under Concurrent Updates

### 4.1. Never Increment Versions in a Java Variable Alone

Suppose two instances both read version 7 and execute:

```java
long nextVersion = currentVersion + 1; // both compute 8
rabbitTemplate.convertAndSend("stock.events", "stock.adjusted", ...);
```

Two distinct messages both carry `aggregateVersion=8`. The consumer can no longer tell the true order from version alone; this is a **source version conflict**.

Versions must bind to the source state's **transaction commit**. In practice, use optimistic locking (`UPDATE ... WHERE version = expectedVersion`), row locks (`SELECT ... FOR UPDATE`), or an event store with a unique constraint on `(aggregate_id, sequence)`.

### 4.2. PostgreSQL Example: Atomic Update and Outbox

We maintain a source table and an outbox table. Each successful update increments version once:

```sql
CREATE TABLE stock_source (
    product_id         uuid PRIMARY KEY,
    quantity           bigint NOT NULL,
    aggregate_version  bigint NOT NULL DEFAULT 0,
    CONSTRAINT stock_quantity_nonnegative CHECK (quantity >= 0)
);

CREATE TABLE stock_outbox (
    event_id           uuid PRIMARY KEY,
    aggregate_id       uuid NOT NULL,
    aggregate_version  bigint NOT NULL,
    event_type         varchar(100) NOT NULL,
    schema_version     integer NOT NULL,
    payload            jsonb NOT NULL,
    status             varchar(20) NOT NULL DEFAULT 'NEW',
    created_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (aggregate_id, aggregate_version)
);
```

The unique constraint `(aggregate_id, aggregate_version)` matches **this lesson's one-event-per-change contract**; if a project allows multiple events per version, add a sequence/event ordinal rather than copying the constraint verbatim.

Java payload:

```java
public record StockAdjusted(
        UUID eventId,
        UUID productId,
        long aggregateVersion,
        long delta,
        Instant occurredAt) {
}
```

Service code performing the version-checked update and outbox insert in **the same database transaction**:

```java
@Service
public class StockCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public StockCommandService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public StockAdjusted adjust(
            UUID productId, long expectedVersion, long delta) {

        int updated = jdbc.update("""
            UPDATE stock_source
            SET quantity = quantity + ?,
                aggregate_version = aggregate_version + 1
            WHERE product_id = ?
              AND aggregate_version = ?
              AND quantity + ? >= 0
            """,
            delta, productId, expectedVersion, delta);

        if (updated != 1) {
            throw new OptimisticLockingFailureException(
                    "Version changed or invalid adjustment");
        }

        StockAdjusted event = new StockAdjusted(
                UUID.randomUUID(), productId,
                expectedVersion + 1, delta, Instant.now());

        try {
            jdbc.update("""
                INSERT INTO stock_outbox (
                    event_id, aggregate_id, aggregate_version,
                    event_type, schema_version, payload
                )
                VALUES (?, ?, ?, 'StockAdjusted', 1, CAST(? AS jsonb))
                """,
                event.eventId(),
                event.productId(),
                event.aggregateVersion(),
                mapper.writeValueAsString(event));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Failed to serialize event JSON", ex);
        }

        return event;
    }
}
```

Main imports: `java.util.UUID`, `java.time.Instant`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.dao.OptimisticLockingFailureException`, `org.springframework.stereotype.Service`, `com.fasterxml.jackson.databind.ObjectMapper`, and `com.fasterxml.jackson.core.JsonProcessingException`.

When two requests both expect version 7:

- Transaction A updates one row, creates event version 8, and writes to the outbox.
- Transaction B updates zero rows because the source version changed; B rolls back and must re-read the new state before deciding to retry, **never emitting another version 8 event**.
- If inserting into the outbox fails, both the quantity update and version increment roll back.
- The message relay publishes only **committed** outbox rows, keeping `eventId` and `aggregateVersion` identical across every retry.

**Note:** if a transaction can update state without emitting an event under certain conditions, the "one event per version" contract must be preserved consistently. Version logic cannot fill in events the producer intentionally skipped.

### 4.3. Do Not Use ID Order or Timestamps Instead of Versions

`UUID.randomUUID()` cannot be used to infer order. Timestamp `occurredAt` suffers from clock skew, collisions, or pre-commit capture. Even a database-wide sequence ID does not necessarily reflect **commit order** under concurrent transactions. Define per-aggregate ordering explicitly at the source and enforce it via transactions/locking.

## 5. Algorithm to Detect Duplicates, Gaps, and Conflicts at the Consumer

The consumer tracks `lastAppliedVersion` per `aggregateId`. When receiving a message with version `v`, compare against the last applied version `last`:

| Condition | Classification | Safe Action |
|---|---|---|
| `v == last + 1` | Exact next version | Apply event, store new version and event marker in **one DB transaction** |
| `v > last + 1` | **Gap / early arrival** | Save to a **durable pending store** or defer with backoff; do not apply if sequentiality is required |
| `v <= last` and previously processed event/version match | **Duplicate or late arrival** | Skip side effects and ACK |
| `v <= last` yet event ID/payload differs from recorded history at that version | **Conflict** | Alert/quarantine; never silently ACK as a valid duplicate |
| `v == last + 1` yet payload/schema is invalid | **Invalid/poison event** | Do not increment version; retry/DLQ per policy |
| `aggregateId` has no state/snapshot yet | **Missing baseline** | Initialize defined starting state or require snapshot; do not assume v1 is valid for every aggregate |

To avoid confusion, **`eventId` and `aggregateVersion` are two orthogonal axes**. One event can be redelivered with the same ID; two events with different IDs claiming the same aggregate version represent a conflict under this lesson's contract.

Core pseudocode:

```text
handle(event):
    lock state of event.aggregateId
    last = state.lastAppliedVersion

    if event.version <= last:
        check applied ledger and eventId
        if valid duplicate: return SUCCESS
        if conflict: quarantine / alert

    else:
        insert event into durable pending store, checking version collision
        while pending event exists with version = last + 1:
            apply domain change
            record eventId + version in applied ledger
            delete applied pending row
            last = last + 1

    commit DB transaction
    ACK delivery after successful commit
```

**Why lock state?** If two listeners both read `last=4`, with one applying v5 while the other handles v6 or another v5, operations must serialize per aggregate. Use `SELECT ... FOR UPDATE` in PostgreSQL or optimistic compare-and-swap with retries. Keeping a `ConcurrentHashMap<UUID, Long>` in JVM memory fails across multiple replicas and does not survive restarts.

## 6. Two Strategies When Encountering a Version Gap

### 6.1. Hold the Message at the Broker and Retry With Delay

Upon receiving `v=9` while `last=7`, the consumer can signal a controlled failure so the message retries later. **Do not call `basicNack(requeue=true)` continuously**: the message redelivers immediately in a hot loop, burning CPU and blocking other messages.

If using a TTL + DLX retry queue or application republishing:

- Bound total retry attempts and use backoff.
- Preserve `eventId` and `aggregateVersion` when republishing.
- Ensure the missing v8 message has a path to reach the consumer.
- Past the deadline, move the event to a parking queue/investigation endpoint; **do not treat it as applied**.
- Track whether requeues/republishes introduce more reordering; never assume retries solve ordering automatically.

**Note:** account for ACKing the source delivery on republish, publisher confirms/returns, and idempotency. If republish succeeds yet ACK fails, multiple copies of the same event may exist.

### 6.2. Buffer Early Arrivals in the Consumer's Pending Store

Instead of retrying endlessly in RabbitMQ, the consumer can **persist early events into the DB** as `PENDING` events and ACK the source delivery after the DB commit. Once the missing version arrives, the consumer drains all consecutive pending versions.

Pros: avoids queue hot loops; v9 does not stay unacked at the broker for long periods. Cons: you must operate a **pending store**, monitor unfilled gaps, cap backlog, and provide reconciliation/replay tooling.

Example:

```text
last = 4
receive v6       -> store PENDING(v6), ACK
receive v7       -> store PENDING(v7), ACK
receive v5       -> apply(v5), apply(v6), apply(v7), commit, ACK
receive v6 again -> lookup applied ledger, skip, ACK
```

**Non-negotiable point:** if you only hold v6/v7 in RAM and ACK, an application crash loses them. Persist pending events inside a **DB transaction** and ACK only after commit.

The next section implements a durable pending strategy in Java and Spring AMQP.

## 7. End-to-End Example: Consumer Buffering Pending Events and Applying in Version Order

We process `StockAdjusted` events from `RabbitTemplate` via exchange `stock.events` and queue `stock.projector`. The consumer writes an inventory projection in PostgreSQL and uses pending/applied tables to detect out-of-order arrivals, duplicates, and conflicts.

### 7.1. Schema for Projection, Pending, and Applied Ledger

```sql
CREATE TABLE stock_projection (
    product_id    uuid PRIMARY KEY,
    quantity      bigint NOT NULL DEFAULT 0,
    last_version  bigint NOT NULL DEFAULT 0
);

CREATE TABLE stock_pending_events (
    product_id         uuid NOT NULL,
    aggregate_version  bigint NOT NULL,
    event_id           uuid NOT NULL UNIQUE,
    delta              bigint NOT NULL,
    received_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (product_id, aggregate_version)
);

CREATE TABLE stock_applied_events (
    product_id         uuid NOT NULL,
    aggregate_version  bigint NOT NULL,
    event_id           uuid NOT NULL UNIQUE,
    applied_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (product_id, aggregate_version)
);

CREATE INDEX stock_pending_oldest_idx
    ON stock_pending_events (received_at, product_id);
```

- `stock_projection.last_version` stores **the last actually applied version**, not the highest version ever seen.
- `stock_pending_events` holds the minimal payload needed to apply once the gap closes.
- `stock_applied_events` records applied version/event ID pairs, catching valid redeliveries and producer conflicts.
- Unique keys stop two different events sharing `aggregateId + aggregateVersion` from sitting as two "valid" pending events.
- If pruning the applied table for retention, historical conflicts can no longer all be detected; define snapshot/compaction rules and clear deduplication windows.

In production systems, add `eventType`, `schemaVersion`, payload checksum, original headers, and investigation status to catch payload conflicts even if an event ID is misused. This example focuses strictly on `StockAdjusted` with ID/version/delta.

### 7.2. Code Buffering Early Events and Draining Consecutive Versions

The method below locks `stock_projection` for **one product**; other products can still process concurrently. Inserting pending, applying deltas, writing the applied ledger, and updating the version all execute within a single DB transaction.

```java
@Service
public class StockProjectionService {
    private final JdbcTemplate jdbc;

    public StockProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private record Pending(UUID eventId, long delta) {}

    @Transactional
    public void accept(StockAdjusted event) {
        if (event.eventId() == null
                || event.productId() == null
                || event.aggregateVersion() < 1) {
            throw new IllegalArgumentException("Event missing ID/version");
        }

        // Create initial state row; do not alter version if it already exists.
        jdbc.update("""
            INSERT INTO stock_projection (product_id, quantity, last_version)
            VALUES (?, 0, 0)
            ON CONFLICT (product_id) DO NOTHING
            """, event.productId());

        // Serialize consumers for the same aggregate via PostgreSQL row lock.
        Long last = jdbc.queryForObject("""
            SELECT last_version
            FROM stock_projection
            WHERE product_id = ?
            FOR UPDATE
            """, Long.class, event.productId());

        if (last == null) {
            throw new IllegalStateException("Projection not found");
        }

        if (event.aggregateVersion() <= last) {
            List<UUID> previouslyApplied = jdbc.query("""
                SELECT event_id
                FROM stock_applied_events
                WHERE product_id = ? AND aggregate_version = ?
                """,
                (rs, n) -> rs.getObject("event_id", UUID.class),
                event.productId(), event.aggregateVersion());

            if (previouslyApplied.size() == 1
                    && previouslyApplied.get(0).equals(event.eventId())) {
                return; // Valid duplicate/stale delivery: do not apply again.
            }
            throw new IllegalStateException(
                    "eventId conflict at already-applied version");
        }

        int inserted = jdbc.update("""
            INSERT INTO stock_pending_events (
                product_id, aggregate_version, event_id, delta
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT DO NOTHING
            """,
            event.productId(), event.aggregateVersion(),
            event.eventId(), event.delta());

        if (inserted == 0) {
            List<Pending> existing = jdbc.query("""
                SELECT event_id, delta
                FROM stock_pending_events
                WHERE product_id = ? AND aggregate_version = ?
                """,
                (rs, n) -> new Pending(
                        rs.getObject("event_id", UUID.class),
                        rs.getLong("delta")),
                event.productId(), event.aggregateVersion());

            if (existing.size() != 1
                    || !existing.get(0).eventId().equals(event.eventId())
                    || existing.get(0).delta() != event.delta()) {
                throw new IllegalStateException(
                        "Two different payloads at the same version");
            }
        }

        long next = last + 1;
        while (true) {
            List<Pending> ready = jdbc.query("""
                SELECT event_id, delta
                FROM stock_pending_events
                WHERE product_id = ? AND aggregate_version = ?
                """,
                (rs, n) -> new Pending(
                        rs.getObject("event_id", UUID.class),
                        rs.getLong("delta")),
                event.productId(), next);

            if (ready.isEmpty()) {
                break; // Gap reached or all contiguous versions drained.
            }

            Pending pending = ready.get(0);

            jdbc.update("""
                UPDATE stock_projection
                SET quantity = quantity + ?,
                    last_version = ?
                WHERE product_id = ?
                """, pending.delta(), next, event.productId());

            jdbc.update("""
                INSERT INTO stock_applied_events (
                    product_id, aggregate_version, event_id
                )
                VALUES (?, ?, ?)
                """, event.productId(), next, pending.eventId());

            jdbc.update("""
                DELETE FROM stock_pending_events
                WHERE product_id = ? AND aggregate_version = ?
                """, event.productId(), next);

            next++;
        }
    }
}
```

Main imports: `java.util.UUID`, `java.util.List`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.stereotype.Service`, and `org.springframework.transaction.annotation.Transactional`.

When v3 arrives before v1, `stock_pending_events` stores v3 while `last_version` remains 0. When v1 arrives, it is applied; if v2 has not arrived yet, v3 stays pending. When v2 arrives, the `while` loop applies v2 then v3 sequentially in **the same DB transaction**, regardless of initial delivery order.

**Why not set `last_version = max(last_version, v)`?** Doing so when receiving v3 before v1 would set last=3, causing the consumer to treat v1/v2 as stale; the projection would permanently lose the missing updates. Version may advance **only after all preceding events have been applied**.

**Production adjustment needed:** the `while` loop can drain too many pending events in a single long transaction. Cap batch/transaction size, schedule continuation when pending items remain, classify validation failures, and monitor lock contention. This example is intentionally simple to demonstrate correctness.

### 7.3. Rabbit Topology and Spring AMQP Listener

```java
@Configuration
@EnableRabbit
public class StockProjectionAmqpConfig {

    @Bean
    Declarables stockTopology() {
        DirectExchange input = new DirectExchange("stock.events");
        DirectExchange deadExchange = new DirectExchange("stock.dlx");

        Queue work = QueueBuilder.durable("stock.projector")
                .deadLetterExchange("stock.dlx")
                .deadLetterRoutingKey("stock.failed")
                .build();

        Queue dead = QueueBuilder.durable("stock.projector.dead").build();

        return new Declarables(
                input, deadExchange, work, dead,
                BindingBuilder.bind(work)
                        .to(input).with("stock.adjusted"),
                BindingBuilder.bind(dead)
                        .to(deadExchange).with("stock.failed"));
    }

    @Bean("stockListenerFactory")
    SimpleRabbitListenerContainerFactory stockListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(16);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

```java
@Component
public class StockProjectionListener {
    private final ObjectMapper mapper;
    private final StockProjectionService projection;

    public StockProjectionListener(
            ObjectMapper mapper, StockProjectionService projection) {
        this.mapper = mapper;
        this.projection = projection;
    }

    @RabbitListener(
            queues = "stock.projector",
            containerFactory = "stockListenerFactory")
    public void consume(Message message) throws JsonProcessingException {
        StockAdjusted event =
                mapper.readValue(message.getBody(), StockAdjusted.class);
        projection.accept(event);
    }
}
```

Required imports: `org.springframework.amqp.core.*`, `org.springframework.amqp.rabbit.annotation.EnableRabbit`, `org.springframework.amqp.rabbit.annotation.RabbitListener`, `org.springframework.amqp.rabbit.connection.ConnectionFactory`, `org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Configuration`, `org.springframework.stereotype.Component`, `com.fasterxml.jackson.databind.ObjectMapper`, and `com.fasterxml.jackson.core.JsonProcessingException`.

**Key note on acknowledgement:** Once `StockProjectionService.accept` passes through the Spring proxy and **commits the DB successfully**, the listener returns normally and the container in `AUTO` mode ACKs the message. If the DB fails and throws up to the listener, the container handles failure/rejection per config. RabbitMQ ACK **is not inside an atomic transaction** with PostgreSQL; a crash after DB commit but before ACK can trigger redelivery. `stock_applied_events` and pending unique keys make replay safe.

In this example, `defaultRequeueRejected(false)` prevents hot requeues on unhandled errors; with a valid DLX, messages route to `stock.projector.dead`. For production, add **bounded backoff retries for transient DB errors**, distinguish poison/conflict errors from infrastructure errors, and establish a DLQ investigation workflow. A gap event **is not rejected** in this code: it is durably stored and then ACKed.

### 7.4. Publishing Events With RabbitTemplate

The relay reads JSON from the committed outbox and sends with the same event ID across all retries:

```java
rabbitTemplate.convertAndSend(
        "stock.events",
        "stock.adjusted",
        jsonPayload,
        msg -> {
            msg.getMessageProperties().setMessageId(eventId.toString());
            msg.getMessageProperties()
                    .setContentType(MessageProperties.CONTENT_TYPE_JSON);
            msg.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            return msg;
        });
```

This is **an illustrative publish snippet**. In a real relay, use publisher confirms, mandatory returns when unroutable messages are a risk, retries, and mark the outbox `SENT` only after proper confirmation. `convertAndSend` returning normally **does not guarantee** the message reached the target queue; a confirm timeout also does not prove the broker never received the message. Retries must therefore keep `eventId`/`aggregateVersion` stable.

## 8. Recovering When a Version Is Missing for Too Long

Buffering early arrivals in a pending store solves **temporary out-of-order delivery**. However, if v5 is genuinely lost, v6, v7, ... can remain stuck indefinitely.

An operational procedure should include:

1. **Gap detection:** find products whose lowest pending version satisfies `min_pending_version > last_version + 1`.
2. **Gap age tracking:** measure from the earliest `received_at` and alert on SLA breaches, e.g., several minutes depending on domain.
3. **Source reconciliation:** query the source event store or outbox by `aggregateId` and missing version, comparing `eventId`/checksum. If the source has v5, replay the exact original event with the same ID.
4. **Versioned snapshots when needed:** if historical events were compacted, fetch a verified versioned snapshot, update the projection per reconciliation rules, and drain only pending versions after the snapshot.
5. **Conflict quarantine:** if two different payloads appear for the same aggregate/version, halt applying to that aggregate and investigate; never arbitrarily pick the "later" or "earlier" message.
6. **Resource caps:** enforce quotas on pending event count and retention; alert/apply backpressure when exceeded rather than silently deleting.

Illustrative gap-detection SQL for PostgreSQL:

```sql
SELECT
    p.product_id,
    p.last_version,
    MIN(e.aggregate_version) AS first_pending_version,
    MIN(e.received_at) AS oldest_pending_at
FROM stock_projection p
JOIN stock_pending_events e
    ON e.product_id = p.product_id
GROUP BY p.product_id, p.last_version
HAVING MIN(e.aggregate_version) > p.last_version + 1
ORDER BY oldest_pending_at;
```

Some pending events may already form a contiguous sequence yet remain undrained because a previous run hit a DB error; also check `MIN(aggregate_version) = last_version + 1` to re-trigger draining automatically rather than only alerting on missing events.

## 9. Not Every Event Type Requires Strict Buffering

Choosing a strategy depends on **payload semantics**, not just versions:

| Event Kind | Example | Usually Appropriate Handling |
|---|---|---|
| **Delta / state-dependent command result** | `StockAdjusted(delta=-3)` | Apply strictly consecutive versions; buffer gaps |
| **Full snapshot, latest-state-wins** | `ProductProfileSnapshot(version=12, fullState=...)` | Can skip lower-version snapshots and apply highest version if contract allows |
| **State-machine event** | `OrderPaid`, `OrderCancelled` | Validate transition + version; buffer/reconcile on gaps |
| **Independent, commutative event** | `ViewCountIncrement` with unique event ID | Can execute out of order, still deduplicate by event ID |
| **Multi-aggregate event** | Transfer between two accounts | Single-aggregate versions **are insufficient** to define total system order; requires workflows/transactions and correlation IDs |

For full snapshots, if a consumer receives v7 after already applying snapshot v8, it can skip v7 **if** v8 encompasses all required state. For deltas, skipping v7 loses data permanently; never apply latest-wins blindly to every event type.

If a domain carries multiple event types in the same stream, inspect `eventType`, payload schema, and valid transitions; `aggregateVersion` alone may not be enough.

## 10. Retries, DLQ, and Ordering: Coordinating Concurrency

### 10.1. Late Events Differ From Broken Events

A **gap** means a valid event arrived while its predecessor is still missing; a **poison** message means an unprocessable payload, invalid schema, or version conflict. Both need distinct paths:

- Temporary gap: durable buffer or delayed retry; never spin in a hot requeue loop.
- Transient DB outage: bounded retry with backoff; maintain idempotency; alert/park once retries exhaust.
- Contract-violating event: route to DLQ/quarantine with metadata, without advancing `last_version`.
- Known duplicate: ACK normally and increment duplicate counter.
- Same-version conflict: high-severity alert and source reconciliation; never ignore as a duplicate.

### 10.2. Never Auto-Advance Version When Sending to DLQ

Suppose v5 is sent to the DLQ while v6/v7 sit pending. The consumer **must not** "jump" `last_version` from 4 to 7 just to clear backlog: that erases v5's effect if it is replayed later. Skipping an event is valid only **after an explicit business decision and full audit**, which is controlled reconciliation, not automatic error handling.

When replaying from a DLQ, preserve original `eventId`, `aggregateId`, and `aggregateVersion`, verify side effects are not applied twice, and trace the event from source to projection.

## 11. Observing Concurrency and Ordering in Production

To tell whether a queue is inverting order or a consumer is missing events, combine metrics from Spring AMQP, RabbitMQ, and the database:

| Metric / Data | Explanation |
|---|---|
| `stock_event_gap_total` | Count of events arriving with version > `last + 1` |
| `stock_event_duplicate_total` | Count of already-applied events redelivered |
| `stock_event_conflict_total` | Count of `eventId`/version or payload conflicts |
| `stock_pending_events_count` | Pending backlog not yet applied |
| `stock_oldest_gap_age_seconds` | Age of the oldest unresolved version gap |
| `stock_projection_version_lag` | Difference between latest source version and projection |
| `stock_projection_apply_latency` | Time from `occurredAt` to consumer apply commit |
| `rabbitmq_messages_ready / unacknowledged` | Queued ready or unacked messages |
| `rabbitmq_redelivered_total` | Redeliveries; indicator of duplicate and ordering churn |
| `spring_listener_processing_time` | Listener duration, sensitive to DB locks/preloads |
| `db_lock_wait_duration` | Row-lock contention when multiple consumers touch the same aggregate |

Logs can include `eventId`, `aggregateId`, `aggregateVersion`, `lastAppliedVersion`, `correlationId`, and decision class: `APPLIED`, `BUFFERED`, `DUPLICATE`, `CONFLICT`. Never put high-cardinality aggregate IDs or event IDs into metric labels; use structured logs/traces to look up individual events.

A helpful chart is **last applied version over time**: for every aggregate, the version curve must be non-decreasing and must never leap across an unresolved gap. High queue throughput **does not mean** projections are keeping up with source data.

## 12. Verification Labs

Using PostgreSQL + RabbitMQ + Spring Boot, create the queue and projection from Section 7. Test with fixed event IDs, each carrying `aggregateVersion` and `delta`. Verification steps should inspect **both the database and message ACK/DLQ state**, not only console logs.

### Lab 1 — Correct Order

Send v1(+10), v2(−3), v3(+7) in order. Expect `stock_projection.quantity=14`, `last_version=3`, empty pending table, and three rows in applied events.

### Lab 2 — Out-of-Order Delivery

Send **v2 first, then v3, then v1**. After receiving v2/v3, the DB must show two pending rows and `last_version=0`. After v1, the consumer drains v1/v2/v3 to reach `quantity=14`, `last_version=3`, and an empty pending table.

### Lab 3 — Old Message Redelivered

Resend the exact v2 with identical `eventId` and delta. Expect the listener to ACK without updating quantity/version again; duplicate metric increments.

### Lab 4 — Version Conflict

Send a different event sharing `aggregateId`/version 2 but with a different `eventId`. The consumer must detect the conflict, neither replacing the applied event nor modifying the projection; the message follows quarantine/DLQ policy with correlation logged for investigation.

### Lab 5 — Concurrent Processing

Configure multiple consumers and `prefetchCount>1`. Publish v1..v100 while intentionally slowing down selected messages. Expect projection version **never to overtake missing contiguous versions**. Once remaining gaps fill, projection reaches version 100; observe increased lock waits and pending duration.

### Lab 6 — Crash After Commit Before ACK

Let `StockProjectionService.accept` commit to the DB and simulate connection/channel loss before ACK. Upon broker redelivery, the unique ledger must recognize the event as duplicate; quantity must not increment twice.

### Lab 7 — Permanently Missing Version

Send v1 and v3 while intentionally withholding v2. The consumer holds v3 pending with `last_version` stopped at 1. After the SLA threshold, a gap alert fires. Replay v2 from the source outbox/event store with **the same event ID**; the projection drains forward to v3.

### Lab 8 — Checking Optimistic Locking at the Producer

Have two threads call `StockCommandService.adjust` with the same `expectedVersion`. Only one update and outbox insert succeeds at the next version; the other must re-read state before retrying if still valid. Two distinct events must never be created with the same `(aggregateId, aggregateVersion)`.

**Pass criteria:** source version advances only on committed transactions; consumer never applies past a gap; duplicates cause no side effects; conflicts are observed/quarantined; restarts and redeliveries never corrupt projections; overdue gaps have a reconciliation path.

## 13. Common Mistakes

- **"Queue is FIFO, so versions aren't needed."** FIFO does not solve concurrent publishers, consumers, retries, delayed deliveries, or side-effect order.
- **"`eventId` is a sequence number."** UUIDs identify a single event; they do not describe per-aggregate change order.
- **"`schemaVersion` equals `aggregateVersion`."** Schema version describes payload format; aggregate version tracks state-transition order.
- **"When v10 arrives, just set `lastVersion=10`."** For delta events, doing so silently drops the effects of earlier unreceived versions.
- **"On a gap, immediately NACK requeue until resolved."** Easily creates a hot retry loop and does not ensure the missing message arrives in time.
- **"Storing pending events in memory and ACKing is safe."** A process crash loses ACKed events. Pending events must commit durably before ACK.
- **"Same version with a different eventId is still a duplicate."** Under a one-event-per-version contract, that is a conflict requiring investigation.
- **"Publisher confirm ACK means the consumer processed in order."** Confirms reflect broker publish handling only, not downstream DB commits.
- **"One listener thread is enough for exactly-once."** After broker crashes or connection drops, events can still redeliver; idempotent consumers are always required.
- **"Event timestamps are enough to reconstruct order."** Clocks do not produce reliable commit ordering across machines.

## 14. Self-Check Questions

1. What are the differences among `eventId`, `aggregateVersion`, and `schemaVersion`?
2. If `lastVersion=5` and `v=7` arrives, should the consumer apply it immediately? What are the exceptions?
3. If `v=7` is already applied and an event claiming version 6 arrives, how do you distinguish a valid duplicate from a conflict?
4. Why can two events for the same aggregate arrive out of order even when both pass through one RabbitMQ exchange?
5. How do you prevent two producers from independently emitting two different events with version 8?
6. Why must pending insert, projection update, and applied-ledger insert live in the same DB transaction?
7. What happens if a connection drops after DB commit but before RabbitMQ ACK, and which mechanism handles it?
8. If version 4 never arrives, should you manually bump `lastVersion` from 3 to 5 to clear pending events?

**Suggested answers:** (1) ID identifies the event; `aggregateVersion` tracks per-aggregate state order; `schemaVersion` describes payload format. (2) No for ordered deltas/state machines; possibly yes for latest-wins full snapshots per contract. (3) Check the version/eventId ledger. (4) Multiple publishers, parallel queues/consumers, retries/requeues/TTL. (5) Update source via optimistic lock/transaction with a shared-DB outbox. (6) Prevents inconsistent pending/applied state on crash. (7) Redelivery can occur; consumer must be idempotent. (8) No; only formal business/audit reconciliation authorizes skipping.

## 15. Summary

**Event versioning** is the mechanism for validating **per-aggregate** order, while `eventId` detects duplicates and `schemaVersion` describes message structure. Producers must generate versions inside the state-mutating transaction—ideally recording an outbox row in the same transaction to persist publish intent reliably. RabbitMQ and Spring AMQP transport messages and manage ACKs/NACKs, yet **do not automatically guarantee** business side effects complete in order under retries and concurrency.

Consumers must distinguish **the exact next event, gaps, duplicates, and conflicts**, durably buffer pending events or retry with backoff, and advance `lastAppliedVersion` only when contiguous events apply within a DB transaction. To build reliable asynchronous systems, combine versioning, idempotency, keyed concurrency limits, DLQ/reconciliation, and SLA monitoring of backlog and gaps.

### References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ordering characteristics and how multiple consumers/requeues affect delivery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer acknowledgements, Single Active Consumer, and delivery handling.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing publisher confirms from consumer ACKs and redelivery.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): configuring `concurrentConsumers`, `maxConcurrentConsumers`, and containers.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): `@RabbitListener`, listener containers, and message consumption.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox): recording event intent inside DB transactions and relay/duplicate considerations.
