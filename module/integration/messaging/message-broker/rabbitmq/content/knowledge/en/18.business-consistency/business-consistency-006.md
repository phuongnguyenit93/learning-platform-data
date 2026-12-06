# Transactional Outbox and Message Relay to RabbitMQ

**Chapter:** Business Consistency  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Designing asynchronous messaging systems with RabbitMQ; using exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load throttling, and cluster operations.

A **CreateOrder** command must do two things:

1. Persist the new order in PostgreSQL.
2. Emit an `OrderCreated` event to RabbitMQ for Inventory, Billing, and Notifications services.

If the application simply executes:

```java
orderRepository.save(order);
rabbitTemplate.convertAndSend("orders.events", "order.created", event);
```

those two writes happen in **two different systems**. PostgreSQL can COMMIT while the process dies before RabbitMQ receives the publish; or the broker accepts the event and the database transaction later ROLLBACKs. Even publisher confirms **cannot turn** a database transaction and a RabbitMQ publish into a single atomic operation.

The **transactional outbox** resolves this inconsistency by **writing business data and the event record inside the same database transaction**. A separate process (called an **outbox relay**, **message relay**, or **publisher worker**) reads COMMITTED records, forwards them to RabbitMQ, and tracks publish confirms/routing to decide when they can be marked as sent.

```text
Without an outbox:
  DB COMMIT → JVM crash → no publish → downstream never learns about the order

With an outbox:
  DB transaction:
    INSERT orders
    INSERT outbox_events
  COMMIT
  → even if the API instance dies, another relay still reads the outbox
  → retries publishing with the same eventId until properly confirmed
```

> **Core guarantee:** A transactional outbox closes the **dual-write gap** between **business state and message-sending intent** within one durable store. The relay may publish **at least once**, so downstream **must deduplicate**. Never treat an outbox as an exactly-once guarantee spanning DB, broker, and external APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the two inconsistency windows when calling a database and RabbitMQ directly.
2. Describe the transaction invariant: **business commit iff outbox intent commit**.
3. Design an `outbox_events` table with `eventId`, `aggregateId`, `aggregateVersion`, routing, payload, status, and retry/lease metadata.
4. Write PostgreSQL transactions updating the business aggregate and INSERTing into the outbox in the **same transaction**.
5. Build a relay using a **polling publisher** and compare it against **CDC** (Debezium/log tailing).
6. Safely claim batches using `FOR UPDATE SKIP LOCKED` and explain why multi-pod workers require **leases + fencing generations**.
7. Use RabbitMQ Java client `confirmSelect`, `basicPublish(mandatory=true)`, `basic.return`, and `waitForConfirmsOrDie` to handle publish ACK/NACK/UNKNOWN outcomes.
8. Explain why **confirm ACK can still arrive alongside an unroutable return**, and why you cannot mark `SENT` when outcomes remain uncertain.
9. Preserve `eventId` across retries and handle duplicate publishes and consumer redeliveries using an **idempotent inbox / `processed_events`**.
10. Design per-aggregate ordering and recognize races where multiple relays claim `version=2` ahead of `version=1`.
11. Practice Java JDBC + RabbitMQ, Spring `@Transactional`, `RabbitTemplate` + `CorrelationData`, and manual-ACK listeners.
12. Build a test matrix covering crashes, timeouts, routing failures, expired leases, and DB failures; monitor outbox lag, backlog, retries, DLQs, and replication safety.

## 2. Why Is Direct Dual-Writing Unsafe?

Suppose code creates an order and then publishes:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant MQ as RabbitMQ
    API->>DB: INSERT orders
    DB-->>API: COMMIT OK
    Note over API: JVM crashes right here
    API-xMQ: OrderCreated publish NEVER HAPPENS
    Note over DB,MQ: Order exists in DB,<br/>no event reaches downstream
```

If you flip the order:

```mermaid
sequenceDiagram
    participant API as Order API
    participant MQ as RabbitMQ
    participant DB as PostgreSQL
    API->>MQ: Publish OrderCreated
    MQ-->>API: Publisher confirm ACK
    API->>DB: INSERT orders
    DB-->>API: ROLLBACK (constraint violation)
    Note over MQ: Downstream sees OrderCreated<br/>but the order does not exist
```

**No call ordering eliminates both failure modes.**

| Execution order | Failure window | Consequence |
|---|---|---|
| DB COMMIT → publish | Crash after COMMIT before publish | **Missing event** |
| Publish → DB COMMIT | Publish succeeds, then DB rolls back | **Ghost event** |
| Publish inside `@Transactional` method | `RabbitTemplate` publish is not atomic with DB transaction | Broker may still receive the event even if DB rolls back |
| DB COMMIT → publish + confirm | Crash before publish/ACK or confirm UNKNOWN | No durable record to drive retries |
| RabbitMQ transaction + DB transaction | Two independent resource managers | No native atomic commit spanning both systems |

**Never use:** `Thread.sleep`, `try/catch` around publish, standalone `@Transactional`, `basicPublish` returns, or publisher confirms **to pretend** two transactions committed atomically.

### 2.1. Why not simply use distributed 2PC?

PostgreSQL provides strong local transactions and RabbitMQ has its own AMQP transactions/confirm semantics, yet there is **no default XA/2PC coordinator** atomically uniting the two systems. 2PC introduces tight coupling, timeouts, recovery complexity, and availability tradeoffs.

A transactional outbox picks a single source of truth (the business database) to atomically commit **business state + intent**, then propagates intent asynchronously through a relay. This is the pragmatic choice in microservices.

### 2.2. Have events in the outbox already been published?

**Not yet.** An existing outbox row only proves that intent to emit the event **was durably stored**.

```text
DB business COMMITTED
DB outbox row PENDING
RabbitMQ message may NOT EXIST YET
```

The relay is responsible for turning `PENDING` into a confirmed publish and marking it `SENT` under documented criteria.

## 3. End-to-End Transactional Outbox Architecture

```mermaid
flowchart LR
    REQ["CreateOrder request"] --> TX["DB transaction"]
    TX --> ORD[("orders table")]
    TX --> BOX[("outbox_events<br/>PENDING")]
    BOX --> REL["Outbox relay<br/>poll / CDC"]
    REL -->|"persistent publish<br/>mandatory + confirms"| EX{"orders.events<br/>direct/topic exchange"}
    EX --> Q1[("inventory.order-events")]
    EX --> Q2[("billing.order-events")]
    EX --> Q3[("notifications.order-events")]
    REL -->|"ACK/return outcome"| BOX
    Q1 --> C1["Inventory consumer<br/>idempotent + ACK"]
    Q2 --> C2["Billing consumer<br/>idempotent + ACK"]
    Q3 --> C3["Notifications consumer<br/>idempotent + ACK"]
```

**Components:**

- **Business API:** enforces domain rules, updates aggregates, and INSERTs into the outbox in the **same DB transaction**.
- **Outbox table:** durable store holding events and metadata; rows survive publishing process crashes.
- **Relay:** polls committed rows, claims work, publishes with confirms, and manages retries/backoff and states.
- **RabbitMQ exchange:** routes publications to one or more queues via bindings.
- **Consumers:** apply side effects idempotently, ACK after commit or durable handoff, and route unprocessable errors to a DLQ/triage workflow.

**Outbox scope:** ensures that once a business transaction COMMITs, *durable intent* exists for publishers to keep trying. It does **not** automatically guarantee consumers are online, queues won't be deleted, TTL hasn't expired, DLX won't drop messages, or downstream business effects execute exactly once.

## 4. Key Invariants and Guarantee Boundaries

### 4.1. Source invariant

Let `T` be the transaction creating an order and event `E`:

```text
T commits:
  orders(OrderId) exists
  outbox_events(E, OrderId) exists

T rolls back:
  neither new business state nor new outbox E exists
```

If an API updates a business table in DB A while writing the outbox row to DB B **outside the same transaction**, the pattern is broken.

### 4.2. Relay invariant

An event is never considered sent simply because `basicPublish` returned:

```text
PENDING → CLAIMED/SENDING → publisher confirm ACK
                          + routability criteria
                          → SENT
```

If the outcome is NACK/RETURN/UNKNOWN, the row must stay eligible for retry or triage. If the confirm arrived but the DB `SENT` update fails, the row can be reclaimed, causing a **duplicate publish**.

### 4.3. Consumer invariant

```text
For each (consumerSubscription,eventId):
  durable business effect count ≤ 1
```

Within a single database, enforce uniqueness and update business state **in the same transaction**. Across external APIs, enforce provider idempotency keys or reconciliation workflows.

### 4.4. Three distinct reliability axes

| Axis | Primary mechanism | Cannot be inferred |
|---|---|---|
| DB business + event intent | Single DB transaction | Event reached the broker |
| Outbox → broker | Relay, publisher confirms, mandatory returns | Consumer processed the event |
| Broker → consumer effect | Manual ACK, durable inbox/`processed_events`, idempotency | End-to-end exactly-once across every external side effect |

**At-least-once delivery** permits duplicates. "Exactly-once effect" can only be stated **within the scope of data/side effects protected by a transaction or idempotency**.

## 5. Message Contract for an Outbox Event

An illustrative envelope:

```json
{
  "eventId": "evt-8dc4e242",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 1,
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:20:00Z",
  "payload": {
    "orderId": "O-1001",
    "currency": "VND",
    "totalAmount": 125000
  }
}
```

| Field | Role | Controls |
|---|---|---|
| `eventId` | Logical event identity, dedup | Stable across publish attempts and replays |
| `aggregateType` | Aggregate/domain group | Clear registry/schema |
| `aggregateId` | Partition/ordering key | Non-empty; include tenant if multi-tenant |
| `aggregateVersion` | Business ordering per aggregate | Assigned atomically, never via timestamps |
| `eventType` | Domain event name | Versioned contract |
| `schemaVersion` | Parsing/upcasting | Reject or quarantine incompatible versions |
| `occurredAt` | Audit timestamp of business commit | Not a global ordering oracle |
| `payload` | Committed business facts | Deterministic serialization, bounded size |
| `exchange` / `routingKey` | RabbitMQ path used by relay | Validate/allowlist to prevent misrouting |
| `publishAttempt` | Delivery attempt metadata, not logical event | Stored separately for observability |
| `correlationId` / `traceId` | Cross-system tracing | Not sole idempotency key |

**Never mint a new `eventId` for the same logical event just because a publisher confirm timed out**; otherwise, consumers cannot recognize retries as the same work.

### 5.1. Transaction time differs from event time

An event may commit at 10:00 while the relay publishes at 10:05 due to a broker outage. `occurredAt` reflects when the business fact happened; `publishedAt` tracks relay confirmation; `consumedAt` and `committedAt` belong to the consumer. Never confuse relay latency with when the domain fact occurred.

### 5.2. Versioning per aggregate, not per relay instance

If two API pods update the same order:

```text
Order O-1001:
  version=2 OrderPaid
  version=3 OrderCancelled
```

Versions must be assigned inside the DB transaction using optimistic locking or row locks. A per-pod `AtomicLong` or publisher channel sequence is **insufficient**.

## 6. Designing PostgreSQL Tables for a Polling Outbox

Example schema in PostgreSQL; adjust types/DDL to match your real database:

```sql
CREATE TABLE orders (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    total_amount BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (version > 0),
    CHECK (total_amount >= 0)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INT NOT NULL,
    payload JSONB NOT NULL,
    exchange_name VARCHAR(200) NOT NULL,
    routing_key VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_owner VARCHAR(150),
    lease_until TIMESTAMPTZ,
    claim_generation BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    last_error VARCHAR(500),
    CHECK (aggregate_version > 0),
    CHECK (schema_version > 0),
    CHECK (attempt_count >= 0),
    CHECK (status IN (
        'PENDING', 'SENDING', 'SENT', 'QUARANTINED'
    )),
    UNIQUE (
        aggregate_type, aggregate_id, aggregate_version
    )
);

CREATE INDEX outbox_claim_idx
ON outbox_events (next_attempt_at, created_at, event_id)
WHERE status IN ('PENDING', 'SENDING');

CREATE INDEX outbox_by_aggregate_idx
ON outbox_events (
    aggregate_type, aggregate_id, aggregate_version
);

CREATE TABLE processed_events (
    subscription VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    apply_count INT NOT NULL DEFAULT 0
);
```

### 6.1. Why track status?

| Status | Meaning | Next action |
|---|---|---|
| `PENDING` | Business DB COMMITTED intent; publish unconfirmed | Relay may claim once `nextAttemptAt` arrives |
| `SENDING` | Relay claimed row with lease and is publishing | Wait for confirm; if lease expires, another worker reclaims |
| `SENT` | Relay recorded confirm + routing validation per policy | Retain for audit, then clean up safely |
| `QUARANTINED` | Data/routing/config error that cannot self-heal within budget | Alert/operator triage; **never treat as delivered** |

Never use `SENT` to claim all consumers ACKed or executed business effects. Consumer outcomes live on a **separate** domain/observability axis.

### 6.2. Why store exchange and routing key?

A relay should not guess destinations solely from the latest deployed code, since an event created before a deployment may need the topology/routing from when it was produced. Storing `exchange_name`/`routing_key` in the outbox helps, provided you:

- Validate against a service/vhost **allowlist**.
- Prevent external payloads from injecting arbitrary exchange names (security).
- Maintain a migration plan when routing/bindings evolve.
- Distinguish "publisher ACK" from confirming the event actually routed to its intended subscription.

You may store `destinationPolicyVersion` to plan migrations when topology changes.

### 6.3. Keep outbox payloads lean

The outbox acts as both a business transaction log and a polling queue; oversized messages bloat WAL, indexes/I/O, backups, and lag. Keep payloads bounded, protect sensitive data, and where contracts allow, pass references to object storage governed by proper retention and ACLs.

### 6.4. Row identity vs. business identity

`event_id` is the unique UUID per logical event. `aggregate_version` defines business order per aggregate. `claim_generation` is the DB relay's fencing token—**never** a substitute for the AMQP channel publisher-confirm sequence. Model all three identifiers explicitly.

## 7. Writing Business State and Outbox in One Transaction

An order-creation transaction:

```sql
BEGIN;

INSERT INTO orders (
    order_id, state, version, total_amount
)
VALUES (
    'O-1001', 'CREATED', 1, 125000
);

INSERT INTO outbox_events (
    event_id,
    aggregate_type, aggregate_id, aggregate_version,
    event_type, schema_version,
    payload, exchange_name, routing_key
)
VALUES (
    '11111111-2222-4333-8444-555555555555',
    'Order', 'O-1001', 1,
    'OrderCreated', 1,
    '{"eventId":"11111111-2222-4333-8444-555555555555","aggregateType":"Order","aggregateId":"O-1001","aggregateVersion":1,"eventType":"OrderCreated","schemaVersion":1,"payload":{"orderId":"O-1001","totalAmount":125000}}',
    'orders.events', 'order.created'
);

COMMIT;
```

If `INSERT outbox` violates a unique constraint, the **entire transaction rolls back**; no lone order is created. If the API process dies right after COMMIT, the outbox row remains intact.

### 7.1. Properly scoped Spring `@Transactional`

```java
@Service
public class CreateOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CreateOrderService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public String create(CreateOrderCommand command) {
        String orderId = command.orderId();
        UUID eventId = UUID.randomUUID();

        // Both repositories must share the SAME transaction manager
        // and SAME database/datasource for atomic COMMIT.
        orders.insert(orderId, "CREATED", 1, command.totalAmount());

        outbox.insert(
                eventId, "Order", orderId, 1,
                "OrderCreated", 1,
                command.toEventPayload(eventId),
                "orders.events", "order.created"
        );

        // DO NOT invoke RabbitTemplate here as a dual-write.
        return orderId;
    }
}
```

`CreateOrderCommand`, `OrderRepository`, and `OutboxRepository` are **illustrative application components**. In production, the transaction manager must match the datasource; if the second repository hits a separate DB or `@Transactional` is bypassed via self-invocation, atomicity fails.

### 7.2. Aggregate updates with optimistic concurrency

```sql
BEGIN;

UPDATE orders
SET state = 'PAID',
    version = version + 1
WHERE order_id = 'O-1001'
  AND version = 1
RETURNING version;

-- REQUIRE rowCount=1, returning version=2.
-- If rowCount=0: ROLLBACK, do not emit v2 event.

INSERT INTO outbox_events (
  event_id, aggregate_type, aggregate_id, aggregate_version,
  event_type, schema_version, payload, exchange_name, routing_key
)
VALUES (
  '66666666-7777-4888-8999-aaaaaaaaaaaa',
  'Order', 'O-1001', 2,
  'OrderPaid', 1,
  '{"aggregateId":"O-1001","aggregateVersion":2,"eventType":"OrderPaid"}',
  'orders.events', 'order.paid'
);

COMMIT;
```

**Note:** this SQL demonstrates a success path. In real code, inspect the UPDATE result before running INSERT and keep both in the same transaction; otherwise an event could describe state that never COMMITTED.

### 7.3. API requests can retry too

If an HTTP client misses the `createOrder` response even though the DB COMMITTED, it may retry. You still need a **command idempotency key** / unique business request ID so retries don't spawn two distinct orders and events. Transactional outbox guarantees atomic DB + event intent, not HTTP request deduplication.

## 8. Polling Relay: From PENDING to SENT

```mermaid
flowchart TD
    POLL["Poll eligible outbox rows"] --> CLAIM["DB TX: claim batch<br/>SKIP LOCKED, lease, generation"]
    CLAIM --> PUB["AMQP basicPublish<br/>persistent, mandatory, confirm mode"]
    PUB --> RESULT{"Broker outcome?"}
    RESULT -->|"ACK + route valid"| SENT["DB TX: mark SENT<br/>if lease generation current"]
    RESULT -->|"NACK/RETURN"| RETRY["Release claim / backoff<br/>or quarantine, alert"]
    RESULT -->|"Timeout/connection lost"| UNKNOWN["UNKNOWN: keep retryable<br/>same eventId"]
    UNKNOWN --> RETRY
    SENT --> CLEAN["Archive after retention<br/>and consumer policy"]
```

### 8.1. Do not hold a DB transaction open while waiting on the broker

Anti-pattern:

```text
BEGIN DB
SELECT outbox FOR UPDATE
basicPublish()
waitForConfirms(30s)
UPDATE outbox SET SENT
COMMIT
```

Risk: holds row locks and DB connections across slow or blocked RabbitMQ networks, leading to DB pool starvation, lock contention, deadlocks, or transaction timeouts.

**Better:**

```text
TX-1: claim rows + lease + generation → COMMIT
RabbitMQ publish + wait confirm, no DB TX open
TX-2: mark SENT/retry using eventId + generation → COMMIT
```

Because two transactions surround the broker call, a **duplicate window exists**; rely on consumer idempotency rather than promising exactly-once publishing.

### 8.2. Claiming rows with `SKIP LOCKED`

PostgreSQL:

```sql
WITH candidates AS (
    SELECT o.event_id
    FROM outbox_events AS o
    WHERE
        (
            (o.status = 'PENDING'
                AND o.next_attempt_at <= NOW())
            OR
            (o.status = 'SENDING'
                AND o.lease_until <= NOW())
        )
    ORDER BY o.created_at, o.event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = o.claim_generation + 1,
    attempt_count = o.attempt_count + 1
FROM candidates
WHERE o.event_id = candidates.event_id
RETURNING
    o.event_id, o.payload, o.exchange_name,
    o.routing_key, o.aggregate_type, o.aggregate_id,
    o.aggregate_version, o.claim_generation;
```

**`SKIP LOCKED`** prevents multiple relay instances from claiming the exact same row **at the same moment** without blocking on locks. It **does not guarantee** global ordering, eliminate duplicates after lease expiry, or replace consumer idempotency.

Ensure indexes match the query and apply quotas/limits to pending rows.

### 8.3. Lease expiration does not mean the old worker is dead

```text
Worker A claims event E, lease generation=3, expires in 30s
A hits a 40s GC pause or network stall
Worker B reclaims event E, generation=4
B publishes and confirms
A wakes up and may also have published
```

A **fencing update** stops A from overwriting DB status using its stale lease:

```sql
UPDATE outbox_events
SET status = 'SENT',
    published_at = NOW(),
    lease_owner = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND status = 'SENDING'
  AND lease_owner = :worker_id
  AND claim_generation = :claim_generation;
```

If `rowCount=0`, the worker **no longer owns the current lease** and must not overwrite state. Even so, both B and A **may already have published** before DB fencing checked in—making **duplicate publishes a normal part of the failure model**.

### 8.4. Retrying with backoff and durable state

When a publish gets NACK or RETURN:

```sql
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = NOW() + INTERVAL '5 seconds',
    lease_owner = NULL,
    lease_until = NULL,
    last_error = :error_code
WHERE event_id = :event_id
  AND status = 'SENDING'
  AND lease_owner = :worker_id
  AND claim_generation = :claim_generation;
```

Production systems should apply exponential backoff + jitter + rate limits; never hammer retries every 10 ms during a broker disk alarm or missing exchange. For immutable payload/routing defects, transition to **QUARANTINED** with audits and manual recovery rather than looping infinitely.

**Publisher NACK is not consumer `basicNack`.** Publisher confirms report broker acceptance of a publish attempt; consumer acknowledgements report delivery processing outcomes.

## 9. Per-Aggregate Ordering and Races Across Multiple Relays

A classic bug when scaling workers out:

```text
Outbox:
  Order O-1, version=1, E1, PENDING
  Order O-1, version=2, E2, PENDING

Relay A claims E1, broker stalls 5s
Relay B claims E2, confirms immediately

Queue:
  E2 arrives before E1
```

`ORDER BY created_at` inside `SELECT ... SKIP LOCKED` does **not** ensure publish/confirm completion order across multiple instances. Even `created_at` can collide or suffer clock skew.

### 9.1. Simple approach: relay ordered per aggregate

When requiring **in-version publishing per aggregate**, only permit claiming the next version after **all lower versions in the outbox are `SENT`**:

```sql
WITH candidates AS (
    SELECT o.event_id
    FROM outbox_events AS o
    WHERE
       (
         (o.status = 'PENDING' AND o.next_attempt_at <= NOW())
         OR
         (o.status = 'SENDING' AND o.lease_until <= NOW())
       )
       AND NOT EXISTS (
           SELECT 1
           FROM outbox_events AS older
           WHERE older.aggregate_type = o.aggregate_type
             AND older.aggregate_id = o.aggregate_id
             AND older.aggregate_version < o.aggregate_version
             AND older.status <> 'SENT'
       )
    ORDER BY o.created_at, o.event_id
    FOR UPDATE OF o SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = o.claim_generation + 1
FROM candidates
WHERE o.event_id = candidates.event_id
RETURNING o.*;
```

**Mandatory constraints and caveats:**

- Retain older outbox row metadata long enough not to lose version tracking; once purged, maintain a **per-aggregate publisher high-water mark** or partition ownership/checkpoint.
- Scope by identical `aggregateType/aggregateId` and ordered stream; if different subscriptions filter versions, design dedicated sequence contracts.
- The query itself cannot enforce **enqueue order** if an earlier version suffered an `UNKNOWN` confirm, got marked `SENT` improperly, or v1's duplicate was republished after v2.
- A `QUARANTINED` `v1` blocks `v2` (per `status <> 'SENT'`); establish an audited policy for gaps and poison rows.
- Whenever strict business ordering matters, consumers must still enforce `aggregateVersion` checks and idempotency rather than relying purely on the relay.

### 9.2. Partitioning/leasing by aggregate key

Alternatively, consistently hash `aggregateId` across publisher worker shards; each shard runs a single-threaded ordered dispatcher with dedicated channels per owned key. Resharding requires draining the old key's backlog before handover or enforcing consumer version gates.

### 9.3. "SENT" marks confirmed publish order, not downstream processing order

Even if E1 becomes `SENT` before E2 leaves the relay, competing consumers or retries/redeliveries can still invert completion order. Consumers still need domain-appropriate version gates and DLQ policies.

## 10. Polling Relay vs. Change Data Capture (CDC)

Two common ways to move outbox rows onto the message transport:

| Aspect | Polling publisher | CDC / log tailing |
|---|---|---|
| Source | `SELECT` on `PENDING` rows | DB transaction log / WAL |
| Setup | Straightforward with JDBC/Spring | Requires connectors and CDC infrastructure |
| Latency | Bounded near poll interval + publish time | Can be low when log streaming is healthy |
| Retry state | Row status / lease / backoff | Connector offsets/checkpoints + sink retries |
| DB overhead | Repeated queries, index scans, status updates | WAL retention, replication slot lag |
| Scaling | Multi-relay claims / sharding | Connector tasks / partitioning / offsets |
| Ordering | Must be engineered per aggregate | CDC preserves source commit order, though bridges/sinks can reorder |
| Failure handling | Retries from remaining `PENDING` rows | Replays from log/offset within retention |
| Cleanup | Policy-driven archival/deletion of `SENT` rows | Depends on CDC consumer; insert-only SMTs must handle `DELETE` carefully |
| RabbitMQ integration | Direct Java/Spring AMQP publishing | **Requires a supported sink/bridge**; DB connectors do not natively speak RabbitMQ |

### 10.1. CDC does not mean "turn on Debezium and RabbitMQ magically gets events"

The [Debezium Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html) is typically documented inside Kafka Connect pipelines, using default fields like `id`, `aggregatetype`, `aggregateid`, `type`, and `payload` for event routing.

**When RabbitMQ is the destination**, you must select a **supported sink/bridge** or write an adapter consuming CDC records and publishing to RabbitMQ with confirms, returns, error handling, checkpoints, and idempotency. Debezium `EventRouter` **does not auto-provision RabbitMQ exchanges/queues or handle publisher confirms on its own**.

Never equate "the CDC connector read the DB change" with "RabbitMQ confirmed receipt."

### 10.2. Append-only CDC outbox vs. mutable polling outbox

Debezium's Outbox Event Router recommends an **INSERT-only** outbox; its transform applies special handling to UPDATE/DELETE. The polling relay in Section 6 uses `status=PENDING/SENDING/SENT`, meaning **row UPDATEs**.

If choosing the CDC Event Router:

- Use an **append-only outbox table** with INSERTs only.
- Track relay progress/offsets externally or in a separate table.
- Design DELETE/retention cleanup per CDC guidelines so deletions don't emit unintended events.
- Never plug a mutable polling schema straight into EventRouter and treat status UPDATEs as new events.

### 10.3. CDC still demands an outbox in the same DB transaction

CDC changes only how the relay reads rows; it does not fix dual writes if the producer stores business state in DB A and events in DB B. A transactional outbox **always starts with an atomic business + intent write**.

## 11. Publisher Confirms and Routing: When May the Relay Mark `SENT`?

RabbitMQ distinguishes three milestones:

1. **The publish is accepted by the broker.**
2. **The message routed to at least one target queue.**
3. **A consumer actually processed and COMMITTED the business effect.**

These three events are distinct.

### 11.1. Enabling publisher confirms on a channel

```java
channel.confirmSelect();
long seq = channel.getNextPublishSeqNo();

channel.basicPublish(
        exchangeName, routingKey,
        true, // mandatory: notify if unroutable
        properties, bodyBytes);

channel.waitForConfirmsOrDie(10_000);
```

`getNextPublishSeqNo()` is a **channel sequence**, not a business `aggregateVersion`. A relay publishing many messages asynchronously must track channel publish sequences / correlation IDs and handle `multiple=true` confirmations—never assume ACKs arrive strictly one by one.

In a lab publishing **one message at a time**, `waitForConfirmsOrDie` is easy to follow, though synchronous waits reduce throughput. Production relies on **asynchronous confirms + a bounded in-flight window** and a full state machine.

### 11.2. Why can an ACK accompany `basic.return`?

If an exchange exists yet no binding matches, `mandatory=true` causes RabbitMQ to send `basic.return` **before** the publisher confirm `basic.ack`. Publisher ACK means the broker processed the publish per exchange rules, not that a target queue matched.

```text
publish exchange=orders.events, key=order.created
  |
  +-- no binding matches
      |
      +-- basic.return: NO_ROUTE
      +-- publisher confirm ACK
```

The relay only marks `SENT` when:

- Confirm ACK matches the publish attempt;
- **No** mandatory return arrived when policy demands at least one queue;
- And if the business requires **a specific queue**, queue existence and binding are verified by governance/tests (`mandatory` only proves *some* queue accepted it).

If the exchange itself does not exist, the broker closes the channel with a protocol error—distinct from a `NO_ROUTE` on an existing exchange.

### 11.3. Alternate exchanges complicate routability semantics

If the primary exchange defines an **alternate exchange**, an unmatched message can route into a fallback queue via AE. Then no mandatory return occurs, even though the event **may not have reached the expected consumer**.

Consequently, define at least two policies:

- **Transport accepted:** broker accepted and routed to at least one queue per topology, including alternate queues.
- **Business destination accepted:** intended routing/bindings/subscriptions actually meet the contract.

Pick and document your `SENT` policy; for stronger assurance, combine topology checks, canary messages, and downstream queue monitoring rather than trusting confirms alone.

### 11.4. NACK, RETURN, and UNKNOWN

| Publish outcome | Mark SENT? | Action |
|---|---|---|
| ACK, valid route | **Yes** | DB fenced mark `SENT` |
| ACK with `basic.return` | **No** if target queue required | Fix routing, alert, retry/quarantine |
| NACK | No | Backoff retry with same `eventId` |
| Channel closed, connection reset | Uncertain | **UNKNOWN** → keep row retryable |
| Confirm timeout | Uncertain | Retry with same `eventId`, duplicates possible |
| Process crash after ACK before DB `SENT` | DB not updated | Next worker retries; duplicate is valid |
| DB error while marking `SENT` | DB not updated | Retry on lease expiry; duplicate is valid |
| Confirm ACK with zero consumers attached | May still be `SENT` per transport contract | Monitor consumer backlog/end-to-end separately |

In RabbitMQ, a publisher confirm ACK for a persistent message entering a durable queue provides durability per queue-type semantics; quorum queues require quorum replica acceptance. Yet durability still depends on queue type, topology, availability/retention, and failure modes—it is **not a guarantee that every downstream consumer receives one exact copy**.

## 12. Java Lab: DB Transaction → Outbox → Relay → RabbitMQ → Consumer

This lab verifies a **self-contained path with duplicate verification**:

1. PostgreSQL COMMITs an order and an outbox event in the same transaction.
2. RabbitMQ is not called inside that transaction.
3. A simulated relay claims **that specific lab `eventId`**, COMMITs the lease, and publishes persistently with mandatory + confirms.
4. Upon ACK with no return, the relay marks `SENT` using `eventId + leaseOwner + claimGeneration`.
5. The consumer reads from RabbitMQ with manual ACK, updating `processed_events` and `order_projection` inside one DB transaction.
6. The lab intentionally **publishes a second queued copy sharing the same `eventId`** to simulate a duplicate after a confirm timeout or lost ACK.
7. The consumer sees the processed duplicate, **does not increment `apply_count` again**, and ACKs.
8. Never purge/delete shared queues or touch other users' outbox rows.

### 12.1. Environment

Requires JDK 17+, PostgreSQL, RabbitMQ AMQP 0.9.1, and Java client 5.x. Create databases/queues **only in your authorized lab environment**.

Local container example when ports are free:

```bash
docker run -d --name outbox-pg-lab \
  -p 127.0.0.1:5432:5432 \
  -e POSTGRES_DB=outbox_lab \
  -e POSTGRES_USER=labuser \
  -e POSTGRES_PASSWORD=labpass \
  postgres:17

docker run -d --name outbox-rabbit-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Do not** run these if container names or ports belong to another exercise; adjust host ports or reuse an existing lab. Credentials are for local tests only; production needs secrets, TLS, and least privilege.

Maven dependencies:

```xml
<dependencies>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.7</version>
  </dependency>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
  </dependency>
</dependencies>
```

These versions are **examples**; follow your organization's dependency management and security patches.

### 12.2. Prepare the schema

Create `orders`, `outbox_events`, `processed_events`, and `order_projection` using the SQL in **Section 6** against database `outbox_lab`.

Never run lab DDL on production DBs to avoid schema/policy clashes. Each lab run generates fresh UUIDs for orders/events without wiping existing rows.

### 12.3. Standalone Java AMQP + JDBC code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TransactionalOutboxRabbitLab {

    private record OutboxRow(
            UUID eventId, String aggregateId, long aggregateVersion,
            String exchange, String routingKey,
            String payload, long claimGeneration) {}

    public static void main(String[] args) throws Exception {
        // LAB environment; all credentials can be overridden.
        String jdbcUrl = env("LAB_JDBC_URL",
                "jdbc:postgresql://localhost:5432/outbox_lab");
        String dbUser = env("LAB_DB_USER", "labuser");
        String dbPass = env("LAB_DB_PASS", "labpass");

        String rabbitHost = env("LAB_RABBIT_HOST", "localhost");
        String rabbitUser = env("LAB_RABBIT_USER", "labuser");
        String rabbitPass = env("LAB_RABBIT_PASS", "labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);
        String orderId = "LAB-O-" + suffix;
        UUID eventId = UUID.randomUUID();
        String relayId = "lab-relay-" + suffix;
        String exchange = "lab.outbox.exchange." + suffix;
        String queue = "lab.outbox.queue." + suffix;
        String routingKey = "order.created";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(rabbitHost);
        factory.setUsername(rabbitUser);
        factory.setPassword(rabbitPass);

        try (java.sql.Connection db = DriverManager.getConnection(
                    jdbcUrl, dbUser, dbPass)) {

            // API COMMIT succeeds regardless of broker online state.
            createBusinessAndOutbox(
                    db, eventId, orderId, exchange, routingKey);
            System.out.println(
                    "COMMIT: order and PENDING outbox " + eventId);
            // RabbitMQ connection is only required when the relay runs.

            try (Connection mq =
                    factory.newConnection("outbox-lab-" + suffix);
             Channel admin = mq.createChannel();
             Channel publisher = mq.createChannel();
             Channel reader = mq.createChannel()) {

            // Declare exchange/queue scoped to this run only.
            admin.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);

            admin.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "classic"));
            admin.queueBind(queue, exchange, routingKey);

            // 2. Claim the SINGLE lab eventId
            // and COMMIT the claim before publishing.
            OutboxRow row = claimOne(db, eventId, relayId);
            require(row != null, "Could not claim lab event");

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Lab keeps at most 1 outstanding message on the channel.
            publisher.addReturnListener(response -> {
                String returnedId =
                        response.getProperties().getMessageId();
                if (eventId.toString().equals(returnedId)) {
                    returned.set(true);
                }
            });

            // 3. Publish, wait for confirm, check mandatory return.
            publishConfirmed(publisher, row, returned);

            // 4. Mark SENT with generation fencing.
            markSent(db, row, relayId);
            System.out.println("SENT: outbox " + eventId);

            // 5. Consumer processes and ACKs after DB COMMIT.
            consumeOnce(db, reader, queue, orderId);

            // 6. SIMULATE duplicate publish with the same eventId.
            // Models UNKNOWN outcomes occurring in production.
            returned.set(false);
            publishConfirmed(publisher, row, returned);

            // 7. Consumer handles duplicate without repeating effect.
            consumeOnce(db, reader, queue, orderId);

            int effects = projectionApplyCount(db, orderId);
            require(effects == 1,
                    "Expected one business effect, got " + effects);

            require("SENT".equals(outboxStatus(db, eventId)),
                    "Outbox row should be SENT");

            System.out.println(
                    "PASS: eventId=" + eventId
                    + " relay SENT, duplicate suppressed, effectCount=1");
            System.out.println("Exchange: " + exchange);
            System.out.println("Queue: " + queue);
            System.out.println("Order: " + orderId);

            // Keep resources for inspection. Clean up only this
            // run's suffix once evidence is collected.
            }
        }
    }

    private static void createBusinessAndOutbox(
            java.sql.Connection db, UUID eventId,
            String orderId, String exchange, String routingKey)
            throws SQLException {

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        String json = """
                {"eventId":"%s","aggregateType":"Order",
                 "aggregateId":"%s","aggregateVersion":1,
                 "eventType":"OrderCreated","schemaVersion":1,
                 "payload":{"orderId":"%s","totalAmount":125000}}
                """.formatted(eventId, orderId, orderId);

        try {
            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO orders(
                        order_id, state, version, total_amount
                    ) VALUES (?, 'CREATED', 1, 125000)
                    """)) {
                ps.setString(1, orderId);
                require(ps.executeUpdate() == 1,
                        "Order insert failed");
            }

            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO outbox_events (
                        event_id, aggregate_type, aggregate_id,
                        aggregate_version, event_type,
                        schema_version, payload,
                        exchange_name, routing_key
                    ) VALUES (
                        ?, 'Order', ?, 1, 'OrderCreated',
                        1, ?::jsonb, ?, ?
                    )
                    """)) {
                ps.setObject(1, eventId);
                ps.setString(2, orderId);
                ps.setString(3, json);
                ps.setString(4, exchange);
                ps.setString(5, routingKey);
                require(ps.executeUpdate() == 1,
                        "Outbox insert failed");
            }

            db.commit(); // Atomic business + outbox.
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }
    }

    private static OutboxRow claimOne(
            java.sql.Connection db, UUID eventId, String relayId)
            throws SQLException {

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        String sql = """
                WITH candidate AS (
                  SELECT event_id
                  FROM outbox_events
                  WHERE event_id = ?
                    AND (
                      (status = 'PENDING'
                        AND next_attempt_at <= NOW())
                      OR
                      (status = 'SENDING'
                        AND lease_until <= NOW())
                    )
                  FOR UPDATE SKIP LOCKED
                )
                UPDATE outbox_events o
                SET status = 'SENDING',
                    lease_owner = ?,
                    lease_until = NOW()
                        + INTERVAL '30 seconds',
                    claim_generation = claim_generation + 1,
                    attempt_count = attempt_count + 1
                FROM candidate
                WHERE o.event_id = candidate.event_id
                RETURNING
                    o.event_id, o.aggregate_id,
                    o.aggregate_version, o.exchange_name,
                    o.routing_key, o.payload::text,
                    o.claim_generation
                """;

        try {
            try (PreparedStatement ps =
                         db.prepareStatement(sql)) {
                ps.setObject(1, eventId);
                ps.setString(2, relayId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        db.rollback();
                        return null;
                    }

                    OutboxRow result = new OutboxRow(
                            (UUID) rs.getObject(1),
                            rs.getString(2),
                            rs.getLong(3),
                            rs.getString(4),
                            rs.getString(5),
                            rs.getString(6),
                            rs.getLong(7));

                    db.commit();
                    return result;
                }
            }
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }
    }

    private static void publishConfirmed(
            Channel channel, OutboxRow row,
            AtomicBoolean returned) throws Exception {

        returned.set(false);

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(row.eventId().toString())
                        .deliveryMode(2)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .headers(Map.of(
                                "aggregate-id", row.aggregateId(),
                                "aggregate-version",
                                    Long.valueOf(row.aggregateVersion())))
                        .build();

        channel.basicPublish(
                row.exchange(), row.routingKey(),
                true, props, row.payload()
                        .getBytes(StandardCharsets.UTF_8));

        // Single outstanding message at a time:
        // no need to track multiple publisher sequences in lab.
        channel.waitForConfirmsOrDie(10_000);

        // With mandatory, basic.return arrives before
        // publisher confirm ACK when unroutable.
        require(!returned.get(),
                "Unroutable publish (NO_ROUTE)");
    }

    private static void markSent(
            java.sql.Connection db, OutboxRow row, String relayId)
            throws SQLException {

        String sql = """
                UPDATE outbox_events
                SET status = 'SENT',
                    published_at = NOW(),
                    lease_owner = NULL,
                    lease_until = NULL,
                    last_error = NULL
                WHERE event_id = ?
                  AND status = 'SENDING'
                  AND lease_owner = ?
                  AND claim_generation = ?
                """;

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setObject(1, row.eventId());
            ps.setString(2, relayId);
            ps.setLong(3, row.claimGeneration());
            require(ps.executeUpdate() == 1,
                    "Lost lease before mark SENT");
        }
    }

    private static void consumeOnce(
            java.sql.Connection db, Channel channel,
            String queue, String expectedOrderId)
            throws Exception {

        GetResponse message = channel.basicGet(queue, false);
        require(message != null,
                "Expected a delivery in lab queue");

        String id = message.getProps().getMessageId();
        require(id != null, "Missing messageId");

        UUID eventId = UUID.fromString(id);
        Object value = message.getProps()
                .getHeaders().get("aggregate-id");
        require(expectedOrderId.equals(String.valueOf(value)),
                "Unexpected aggregateId");

        Object versionObj = message.getProps()
                .getHeaders().get("aggregate-version");
        require(versionObj instanceof Number
                        && ((Number) versionObj).longValue() == 1L,
                "Unexpected aggregateVersion");

        byte[] body = message.getBody();
        String sha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(body));

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        try {
            int inserted;
            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO processed_events(
                        subscription, event_id, payload_hash
                    ) VALUES ('lab-order-projection', ?, ?)
                    ON CONFLICT DO NOTHING
                    """)) {
                ps.setObject(1, eventId);
                ps.setString(2, sha256);
                inserted = ps.executeUpdate();
            }

            if (inserted == 1) {
                try (PreparedStatement ps =
                             db.prepareStatement("""
                    INSERT INTO order_projection(
                        order_id, state, version, apply_count
                    ) VALUES (?, 'CREATED', 1, 1)
                    ON CONFLICT (order_id) DO UPDATE
                    SET state = EXCLUDED.state,
                        version = EXCLUDED.version,
                        apply_count =
                            order_projection.apply_count + 1
                    WHERE order_projection.version = 0
                    """)) {
                    ps.setString(1, expectedOrderId);
                    require(ps.executeUpdate() == 1,
                            "Domain version conflict");
                }
                System.out.println("APPLIED " + id);
            } else {
                // If eventId matches with different payload → CONFLICT,
                // never silently ignore.
                try (PreparedStatement ps =
                             db.prepareStatement("""
                    SELECT payload_hash
                    FROM processed_events
                    WHERE subscription =
                        'lab-order-projection'
                      AND event_id = ?
                    """)) {
                    ps.setObject(1, eventId);
                    try (ResultSet rs = ps.executeQuery()) {
                        require(rs.next(), "Missing receipt");
                        require(sha256.equals(rs.getString(1)),
                                "Conflicting duplicate payload");
                    }
                }
                System.out.println("DUPLICATE suppressed " + id);
            }

            db.commit();
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error; // Do not ACK; broker redelivers on channel loss.
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }

        // ACK ONLY AFTER DB COMMIT. If ACK is lost, dedupe handles it.
        channel.basicAck(
                message.getEnvelope().getDeliveryTag(), false);
    }

    private static int projectionApplyCount(
            java.sql.Connection db, String orderId)
            throws SQLException {

        try (PreparedStatement ps = db.prepareStatement("""
                SELECT apply_count
                FROM order_projection
                WHERE order_id = ?
                """)) {
            ps.setString(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                require(rs.next(), "Projection row missing");
                return rs.getInt(1);
            }
        }
    }

    private static String outboxStatus(
            java.sql.Connection db, UUID eventId)
            throws SQLException {

        try (PreparedStatement ps = db.prepareStatement("""
                SELECT status FROM outbox_events
                WHERE event_id = ?
                """)) {
            ps.setObject(1, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                require(rs.next(), "Outbox event missing");
                return rs.getString(1);
            }
        }
    }

    private static String env(String name, String fallback) {
        String raw = System.getenv(name);
        return raw == null || raw.isBlank() ? fallback : raw;
    }

    private static void require(boolean ok, String detail) {
        if (!ok) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 12.4. Expected output

```text
COMMIT: order and PENDING outbox <uuid>
SENT: outbox <uuid>
APPLIED <uuid>
DUPLICATE suppressed <uuid>
PASS: eventId=<uuid> relay SENT, duplicate suppressed, effectCount=1
Exchange: lab.outbox.exchange.<run>
Queue: lab.outbox.queue.<run>
Order: LAB-O-<run>
```

This is **expected output**, not an actual run on the learner's environment. The lab uses a dedicated queue without competing consumers and one outstanding message per publish.

### 12.5. What was verified?

| Evidence | Meaning |
|---|---|
| `orders` and `outbox_events` rows commit together | Durable intent stored atomically with business state |
| RabbitMQ not called inside TX-1 | No direct dual write |
| Row claimed before publish, lease committed | DB not locked while waiting on confirms |
| Confirm ACK + no mandatory return | Broker accepted publish and valid routing exists in lab topology |
| `SENT` updated with `claim_generation` | Stale worker cannot overwrite new DB lease |
| Two queued copies with same `messageId` | Deliberate simulation of duplicate logical event |
| Unique `processed_events` and projection `applyCount=1` | Local DB business effect applied once |
| Manual ACK after DB commit | Redeliveries safely handled via marker |

### 12.6. Intentional limitations

- Lab uses **one process** and one relay claiming that specific `eventId`; does not verify multi-node cluster resilience.
- Lab simulates duplicates via a second publish rather than killing a connection inside the exact failure window.
- In the lab, `orders` and `processed_events` share one DB for simplicity. Production consumers often own separate DBs; **each consumer manages transactions on its own DB**.
- `x-queue-type=classic` minimizes lab prerequisites; testing quorum replication requires a quorum cluster and failover tests.
- Code marks `SENT` immediately after routing confirmation, which does not prove billing/inventory/notifications finished processing.
- Body hash is checked on duplicate `eventId`; production also needs schema validation, aggregate keys, versions, tenants, authorization, and stale/conflict rules.
- DB connections are reused sequentially in the lab. Production requires connection pools, bounded batches, retry backoff, lease heartbeats, and per-channel publisher concurrency policies.
- The lab performs no auto-cleanup: delete only resources carrying your UUID suffix after recording logs/metrics; never purge someone else's data.
- If marking `SENT` fails after confirm, a new relay may re-publish when the lease expires; that is an **expected duplicate window**, never a reason to delete the event.

## 13. Spring AMQP Relay with Correlated Confirms and Returns

### 13.1. Spring Boot configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # SPRING_RABBITMQ_PASSWORD supplied via environment
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Production:** load passwords from a secret manager; enforce TLS and least privilege. `publisher-confirm-type: correlated` requires `CachingConnectionFactory` with correlated confirms enabled. `publisher-returns: true` and `mandatory: true` surface unroutable results.

### 13.2. Building a publisher that does not declare success merely on send

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ConfirmingOutboxPublisher {

    private final RabbitTemplate template;

    public ConfirmingOutboxPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishAndConfirm(OutboxEvent event)
            throws Exception {

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setMessageId(event.eventId().toString());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader(
                "aggregate-id", event.aggregateId());
        props.setHeader(
                "aggregate-version", event.aggregateVersion());

        Message message = new Message(
                event.payloadJson()
                        .getBytes(StandardCharsets.UTF_8),
                props);

        CorrelationData correlation =
                new CorrelationData(event.eventId().toString());

        template.send(
                event.exchangeName(), event.routingKey(),
                message, correlation);

        // Waits on async future for ONE event.
        // Production often batches multiple in-flight futures
        // within a bounded window.
        CorrelationData.Confirm result =
                correlation.getFuture()
                        .get(10, TimeUnit.SECONDS);

        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + result.getReason());
        }

        // Spring guarantees CorrelationData.getReturn()
        // is populated before confirm future ACK when returns are enabled.
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable: "
                    + correlation.getReturn().getReplyText());
        }
    }
}
```

`OutboxEvent` is an application DTO/record exposing the fields/methods used above. This relies on Spring AMQP versions providing `CorrelationData.getFuture()`, `Confirm.isAck()`, and `getReturn()`.

**Precondition:** if `mandatory=false` or `publisherReturns` is disabled, `getReturn()==null` **does not prove** routing succeeded. Verify actual settings and add an integration test for missing bindings.

### 13.3. Spring scheduler relay

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelayWorker {

    private final OutboxClaimService claimService;
    private final ConfirmingOutboxPublisher publisher;

    public OutboxRelayWorker(
            OutboxClaimService claimService,
            ConfirmingOutboxPublisher publisher) {
        this.claimService = claimService;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "PT1S")
    public void drainOutbox() {
        // claimBatch() COMMITs its transaction before returning.
        var rows = claimService.claimBatch(50);

        for (var event : rows) {
            try {
                publisher.publishAndConfirm(event);

                // markSent uses eventId+leaseOwner+generation,
                // runs a SHORT DB TX with row-count verification.
                claimService.markSentIfCurrentLease(event);

            } catch (Exception problem) {
                // Timeout/connection errors => UNKNOWN.
                // Do not change eventId; do not mark SENT.
                claimService.scheduleRetryIfCurrentLease(
                        event, problem);
            }
        }
    }
}
```

`OutboxClaimService` and `OutboxEvent` are **application interfaces/records you must implement**, not built-in Spring beans. Claiming and finalizing run in separate short transactions; do not put `@Transactional` on the whole `drainOutbox()` method.

**Snippet limitation:** catching generic `Exception` only illustrates transitions; production distinguishes `NACK`, `RETURN`, transient network drops, `UNKNOWN` timeouts, schema errors, and DB finalization failures for accurate backoff/quarantine.

### 13.4. Spring `@Scheduled` is not a durable claim system

Every replica may fire its scheduler once per second. `@Scheduled` is merely a trigger—it does **not** grant event ownership. `SKIP LOCKED`, row leases/fencing, and idempotency keep multi-pod execution safe.

### 13.5. Avoid wrapping confirm waits inside `@Transactional`

```java
// Anti-pattern:
@Transactional
public void publishAll() {
    List<OutboxEvent> rows = repo.lockRows();
    for (OutboxEvent row : rows) {
        rabbitTemplate.send(...);
        waitForConfirms();
    }
}
```

A DB transaction holds locks across network waits and is still not atomic with the broker. Split claim TX, out-of-TX publish, and finalize TX.

## 14. Consumer Inbox / Idempotency: The Other Half of the Guarantee

### 14.1. Why must systems be designed for duplicates?

```mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant R as Relay
    participant MQ as RabbitMQ
    participant C as Consumer
    R->>DB: Claim E-101
    R->>MQ: Publish E-101
    MQ-->>R: Confirm ACK
    Note over R: Crashes before mark SENT
    C->>C: Processes E-101, COMMIT
    C-->>MQ: ACK
    R->>DB: Reclaims E-101 after restart
    R->>MQ: Publishes E-101 again
    MQ->>C: Delivery with same eventId E-101
    Note over C: Dedupe: skips repeating business effect
```

This scenario is **not** a RabbitMQ bug; it is the natural consequence of relays retrying without a global atomic distributed transaction.

### 14.2. Inbox marker in the same transaction as the side effect

```sql
BEGIN;

-- Claim eventId for a subscription.
WITH claim AS (
    INSERT INTO processed_events (
        subscription, event_id, payload_hash
    ) VALUES (
        'inventory-reserver',
        :event_id,
        :payload_hash
    )
    ON CONFLICT DO NOTHING
    RETURNING event_id
)
INSERT INTO inventory_reservations (
    order_id, quantity
)
SELECT :order_id, :quantity
FROM claim
ON CONFLICT (order_id) DO UPDATE
SET quantity =
    inventory_reservations.quantity + EXCLUDED.quantity;

COMMIT;
```

Key idea: **the business update runs only if inserting the marker succeeded**. If the marker hits a duplicate `eventId` conflict, the CTE emits zero rows and skips the business effect.

**Precondition:** validate that matching `eventId` duplicates share the **same** payload/hash/key; otherwise it is an `IDENTITY CONFLICT` requiring quarantine/alerts. Production checks `rowCount`, logs audits, and runs separate transactions per subscription.

### 14.3. Consumer manual ACK after DB COMMIT

```java
@RabbitListener(
    queues = "inventory.order-events",
    ackMode = "MANUAL")
public void handle(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties()
            .getDeliveryTag();

    // Must commit DB marker + business effect,
    // or verify an existing handled duplicate.
    processedEventService.processOnce(message);

    channel.basicAck(tag, false);
}
```

This is a **snippet**: `processedEventService` is an application service; add exception handling so you never ACK if DB commit fails. If `basicAck` is lost after COMMIT, the broker redelivers and the unique marker prevents repeating the effect.

### 14.4. External APIs outside the local DB transaction

If a consumer charges a payment API, sends emails, or calls SaaS endpoints, `processed_events` in the DB **cannot guarantee external side effects occur only once**.

Options:

- Pass a **stable idempotency key** to the provider when supported.
- Write a local command-outbox for the external step and reconcile afterward.
- On response timeout after sending a call, record **UNKNOWN OUTCOME** and query by transactionId before retrying.
- Maintain manual reconciliation/compensation if the provider lacks idempotency.

When saying "exactly-once effect," state explicitly **which effect is protected**, rather than making vague claims about the whole pipeline.

## 15. How Does an Inbox Differ from an Outbox?

| Criterion | Outbox | Inbox / `processed_events` |
|---|---|---|
| Owner | Producer service | Consumer / subscription |
| Stored data | Committed publish intent | Logical events received/processed |
| Purpose | Avoid losing publishes after DB commit | Avoid redeliveries/duplicates repeating effects |
| Transaction | Shares TX with producer DB business update | Shares TX with consumer DB business effect |
| Unique key | `eventId`, per-aggregate version | `(subscription,eventId)` |
| Retry state | Pending/claim/confirm/Sent | Received/applied/dead-letter/trace per design |
| End-to-end exactly-once? | No | No—only within transaction-protected effect scope |
| Deletion condition | After retention/reconciliation | After retention exceeding retry/replay horizon |

There is no rigid rule that "producers only have inboxes or consumers only have outboxes"; a service that both consumes and emits events **uses an inbox for inputs and an outbox for outputs**.

### 15.1. Consumer → Producer chain

If a consumer of `OrderPaid` updates Inventory and emits `StockReserved`:

```text
RabbitMQ input → consumer
  DB transaction:
    INSERT processed_events(OrderPaid)
    UPDATE inventory
    INSERT outbox_events(StockReserved)
  COMMIT
  → ACK OrderPaid

Inventory relay:
  publishes StockReserved
```

This pairs **inbox + outbox** so intent isn't lost when transforming inbound events into outbound events. If the transaction rolls back, marker, side effect, and outbound event all roll back together.

### 15.2. An outbox is not a Saga

A transactional outbox only solves **atomic local DB state + event intent**. It does not define multi-service Saga orchestration, compensation, or timeouts.

A Saga may **employ outboxes across multiple steps**, yet having an outbox never turns all steps across Order/Inventory/Payment into a single global ACID transaction.

## 16. Failure Matrix: Verifying True Guarantees Beyond the Happy Path

| ID | Fault injection point | Observable state | Correct behavior / test oracle |
|---|---|---|---|
| **O-01** | DB transaction rolls back after business INSERT before outbox INSERT | Neither commits | No new order, no outbox event |
| **O-02** | `INSERT outbox` violates unique constraint | Transaction rolls back | No lone business state created |
| **O-03** | API crashes after DB COMMIT, before relay runs | Order exists, event `PENDING` | Another relay publishes later |
| **O-04** | RabbitMQ offline for several minutes | Outbox backlog grows | Rows persist, bounded retries, alert fires |
| **O-05** | Exchange missing | Publish channel error/close | Never marked `SENT`; config bug investigated |
| **O-06** | Exchange exists, no matching binding | `basic.return NO_ROUTE` then confirm ACK | **Not** marked `SENT` when policy requires target queue |
| **O-07** | Alternate exchange routes to fallback | Confirm ACK, possibly no return | Dedicated business destination test fails; monitor AE |
| **O-08** | Publisher NACK | Broker rejects publish attempt | Retry with same `eventId` |
| **O-09** | Broker received publish, confirm ACK lost | Outcome `UNKNOWN` | Retries may create duplicates; consumer is idempotent |
| **O-10** | Crash after publisher confirm ACK before DB mark `SENT` | Queue holds E, row still `SENDING` | Lease expires, E republished, duplicate suppressed |
| **O-11** | DB unavailable during mark `SENT` | Row unfinalized | Retry/fencing; do not assume status updated |
| **O-12** | Worker A lease expires, Worker B reclaims | Same E may publish twice | Fencing blocks stale DB writes; consumer dedupes |
| **O-13** | Two relays claim one row simultaneously | DB row locked | One wins per snapshot transaction via `SKIP LOCKED` |
| **O-14** | E2 claimed while E1 not `SENT` | E2 publishes before E1 | Strict-order test **FAILS**; enforce per-key gating |
| **O-15** | E1 `QUARANTINED`, E2 waiting | Aggregate blocked | Alert/gap triage; never auto-skip |
| **O-16** | Consumer commits effect, loses ACK | RabbitMQ redelivers | Unique marker keeps effect at once |
| **O-17** | Consumer ACKs before DB commit | Crash loses effect | Design test must **FAIL**; fix ACK timing |
| **O-18** | Same `eventId`, different payload hash | Identity conflict | Quarantine/alert; do not treat as benign duplicate |
| **O-19** | Queue overflow `reject-publish` | Publisher receives NACK/negative confirm | Outbox keeps event; applies backpressure |
| **O-20** | Queue TTL/retention drops event after publish | Event `SENT`, downstream unprocessed | Outbox cannot mask queue retention bugs; monitor DLQ/end-to-end SLO |
| **O-21** | Outbox cleanup removes `SENT` early, old replay occurs | Missing per-key history | Keep high-water marks/checkpoints and dedup retention |
| **O-22** | Multi-tenant payload routes to wrong vhost/queue | Cross-tenant leak risk | Routing allowlist, ACLs, contract tests |
| **O-23** | CDC connector restarts between event and sink confirm | Offset/publish state ambiguous | Bridge retries, same `eventId`, consumer idempotency |
| **O-24** | PostgreSQL logical slot / WAL retention exceeded | CDC lag / data loss risk | Monitor slots, WAL capacity, recovery plan |
| **O-25** | New payload schema unsupported by consumer | DLQ/poison | Versioned contracts/upcasters; no hot retries |
| **O-26** | External payment times out after server commit | `UNKNOWN` business outcome | Query/idempotency at provider; never double charge |
| **O-27** | Quorum queue loses majority | Slow confirms / NACKs / timeouts | Outbox keeps rows, retries once cluster recovers |
| **O-28** | RabbitMQ flow control blocks publishers | In-flight backlog, slow confirms | Bound in-flight/timeouts, backoff, protect DB pool |
| **O-29** | HTTP API retried after lost response | Same command could create two rows | Command idempotency key and unique business identity |
| **O-30** | Service release changes routing key with stale `PENDING` rows | Old event could misroute | Validate persisted routing, migrations/versioning |
| **O-31** | Permanent relay SQL error or malformed payload | Event stuck | `QUARANTINED` + alert, no infinite retries |
| **O-32** | Operator deletes queue after events marked `SENT` | Downstream loses messages | DR/runbooks; outbox `SENT` is not a universal queue backup |
| **O-33** | Multi-threaded consumer flips version order | Applies v2 before v1 | Aggregate version gate / per-key serial processing |

### 16.1. Inject faults right at the boundaries

Never just kill processes at random. To prove O-10, plant a hook:

```text
relay.publishWithConfirm(E101)
assert broker confirmed E101
<kill relay BEFORE updating outbox status>
restart relay after lease expiry
assert:
  outbox eventually SENT
  consumer businessEffectCount(E101) = 1
  publisher may have published E101 more than once
```

To prove O-17, deliberately put ACK before DB COMMIT in a lab build and kill the consumer; tests must detect missing business state despite an empty queue.

### 16.2. An oracle separating three distinct counts

```text
Logical event count:       1
Publish attempt count:     2
Queued/delivery copies:    >=1, may be 2
Business effect count:     1
```

If a test fails saying "RabbitMQ received two messages so the outbox is buggy," that oracle uses the **wrong failure model**. At-least-once outbox allows duplicates; true bugs are **losing committed events, emitting ghost events from rollbacks, or repeating side effects** inside protected scopes.

### 16.3. End-to-end assertions after retries converge

Example:

```text
Given:
  business order O-1001 committed at version=2
  outbox includes event E-v2
  broker/consumer eventually healthy

Eventually:
  outbox(E-v2).status = SENT
  expected queue accepts message
  projection(lastAppliedVersion) >= 2
  business effect for E-v2 committed exactly once
```

State assumptions clearly around "eventually healthy," retention, and capacity. Never promise infinite liveness while broker/DB stay permanently down or workers stay stopped.

## 17. Observability for Outboxes and Relays

Never watch only `messages_ready` in RabbitMQ. During a broker outage, RabbitMQ queues may look empty **while tens of thousands of `PENDING` rows pile up inside PostgreSQL**.

### 17.1. Suggested metrics

| Metric | Operational question |
|---|---|
| `outbox_pending_rows` | How many intents remain unpublished? |
| `outbox_oldest_pending_age_seconds` | How far behind business commit is publication? |
| `outbox_sending_rows` | How many rows currently hold active leases? |
| `outbox_expired_lease_rows` | Are workers dying or stalling? |
| `outbox_publish_attempts_total` | Is a retry storm occurring? |
| `outbox_publish_confirm_ack_total` | How many publish attempts received ACKs? |
| `outbox_publish_confirm_nack_total` | How many attempts did the broker reject? |
| `outbox_publish_return_total` | Missing bindings / `NO_ROUTE` occurrences? |
| `outbox_publish_unknown_total` | How many publish outcomes ended ambiguously? |
| `outbox_retries_scheduled_total` | Is retry capacity keeping up? |
| `outbox_quarantined_rows` | How many events require manual triage? |
| `outbox_mark_sent_conflicts_total` | Lost leases/fencing or DB races? |
| `outbox_relay_batch_duration_seconds` | Are relay batches running too slowly? |
| `outbox_relay_inflight_messages` | Is the bounded in-flight window saturated? |
| `outbox_event_bytes_total` | Payload growth / disk cost of backlog? |
| `consumer_duplicate_suppressed_total` | Are publisher retries/ACK losses causing duplicates? |
| `consumer_business_version_gap_total` | Are relays/consumers reordering event versions? |
| `queue_messages_ready` / `queue_messages_unacknowledged` | Broker queue backlog? |
| `db_pool_wait_seconds` / `db_deadlocks_total` | Is the relay saturating the DB? |
| `cdc_connector_lag_seconds` | Is the CDC pipeline lagging behind? |

These are **suggested metric names** for instrumentation, **not claims that broker exporters provide all of them out of the box**. Never attach `eventId`, `aggregateId`, or `traceId` as high-cardinality Prometheus labels; keep them in access-controlled logs and traces.

### 17.2. Dashboards should separate states cleanly

```text
Business:
  committed aggregate count, version lag

Outbox:
  PENDING / SENDING / SENT / QUARANTINED
  oldest pending age, attempts, leasing

Broker:
  publish ACK/NACK/RETURN/UNKNOWN
  exchange routing, queue Ready/Unacked
  quorum availability / disk-memory alarms

Consumer:
  processed_events dedup, DB committed effects
  retry/DLQ, business version gaps
```

Never lump everything into a single "messages delivered" chart, because sending, broker delivery, and consumer processing are three distinct layers.

### 17.3. Structured audit record

```json
{
  "eventId": "evt-8dc4e242",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 2,
  "eventType": "OrderPaid",
  "outboxStatus": "SENDING",
  "attemptCount": 3,
  "claimGeneration": 4,
  "relayOwner": "orders-relay-2",
  "exchange": "orders.events",
  "routingKey": "order.paid",
  "publishOutcome": "UNKNOWN",
  "nextAttemptAt": "2026-11-28T09:30:00Z",
  "lastErrorCode": "CONFIRM_TIMEOUT"
}
```

Do not log raw sensitive payloads, tokens, card details, or RabbitMQ secrets. Use trace/correlation IDs to join events across DB, relay, and consumers.

### 17.4. Recommended alerts

- `outbox_oldest_pending_age_seconds` breaches the publication SLO (e.g., 60s for order events).
- `SENDING` rows with expired leases steadily climbing.
- `publisher_returns_total > 0` right after a topology deployment.
- `quarantined_rows > 0` for mandatory events.
- `outbox_publish_unknown_total` spiking alongside connection resets.
- Rapid DB table/WAL/index growth or autovacuum lag.
- Rising consumer version gaps while relay confirms keep ACKing (reordering or missing route).
- `processed_events` payload-hash conflicts on the same `eventId` (producer bug or data corruption).

## 18. Capacity Planning, Cleanup, and Data Safety

### 18.1. An outbox is a queue living inside your database

If a service produces 5,000 events/second while the relay sends only 3,000/second for 30 minutes:

\[
backlogGrowth = (5000-3000) \times 1800 = 3{,}600{,}000\text{ rows}
\]

Budget for:

- Average row size and JSONB/TOAST overhead.
- B-tree indexes, WAL, backups, and replication lag.
- Batch sizes, polling intervals, and DB pool budgets.
- Publisher in-flight windows and broker flow control.
- Retention of `SENT` rows and dedup markers.
- Quotas/admission control during extended outages.

Do not crank polling frequency sky-high while the DB is already saturated. You can pair **LISTEN/NOTIFY as a wakeup hint** with fallback polling, yet NOTIFY **cannot replace** durable outbox rows since notifications aren't a persistent event log.

### 18.2. Cleanup without destroying investigative trails

Example policy:

```text
SENT rows:
  keep 7 days for audit/replay window
  then archive metadata to cold storage
  delete in small batches with checkpoints

PENDING/SENDING/QUARANTINED:
  NEVER auto-delete just because a row is old
  alert and triage per data retention policy
```

If strict per-aggregate ordering relies on "all smaller versions are `SENT`," deleting `SENT` rows requires an aggregate **high-water mark/checkpoint** or equivalent contract; otherwise new relays could lose per-key order context.

Never run `TRUNCATE outbox_events` to "free disk space" while unsent events remain.

### 18.3. Read replicas cannot replace primary transaction state

A relay querying a read replica experiencing replication lag might miss new rows or stale status transitions. That breaks claim/lease correctness unless writes and locks target the authoritative DB.

Claim/`SENT` updates and lock/version checks must run against a source supporting **atomic writes/locking**; never run `FOR UPDATE` against a read-only replica and assume safety.

### 18.4. Quorum queues and publisher confirms

When node-failure durability is required, consider RabbitMQ **quorum queues** aligned with your replication/HA policy and publisher confirms. Still keep in mind:

- Quorum availability requires a majority of replicas.
- Publisher confirms can time out if quorum is lost.
- At-least-once publishing still causes duplicates on `UNKNOWN` outcomes.
- Lost consumer ACKs still cause redeliveries.
- An outbox never replaces broker backups/DR and retention policies.

## 19. Security, Access Control, and Ownership

A transactional outbox stores business payloads in at least two places: **database** and **broker**, so security must cover both.

- API DB credentials should only write required tables; relay users only need privileges to claim/update outbox rows and read fields needed for publishing.
- RabbitMQ relay users need `write` only on designated exchanges/vhosts—never cluster-wide `.*` wildcards.
- Consumers need `read` on their queues and ACK/NACK on their channels; publishers should not hold admin rights over production queues.
- Validate `exchange_name` and `routing_key` from the outbox against an allowlist so external payloads cannot steer topology.
- Enforce TLS, secret rotation, and config change audits; keep secrets/sensitive payloads out of logs.
- Multi-tenancy: include `tenantId` in ordering keys/dedupe scopes and never route cross-tenant.
- Retention/PII: both outbox and inbox store data copies; define read access, retention periods, and erasure procedures.
- With CDC, replication slots, connector credentials, and sinks carry elevated privileges; monitor WAL growth and encrypt transport paths.

**Never call "it landed in the DLQ" completely safe.** DLQs are queues too, with their own retention, permissions, and failure modes; govern and back them up commensurate with business criticality.

## 20. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Putting `@Transactional` around save + convertAndSend makes them atomic" | Spring DB transactions do not span RabbitMQ |
| "Publisher confirms solve DB + broker dual writes" | Confirms only report broker publish outcomes |
| "An outbox `PENDING` row means RabbitMQ got the message" | `PENDING` is only unconfirmed durable intent |
| "With a single relay, the outbox will never duplicate" | Crashing after confirm before marking `SENT` still duplicates |
| "`SKIP LOCKED` preserves publish ordering" | It only avoids claiming the same row concurrently; no per-key order |
| "RabbitMQ automatically drops duplicate messages with the same `eventId`" | RabbitMQ queues do not dedupe by `messageId` by default |
| "Confirm ACK always guarantees routing to the intended queue" | Mandatory returns can arrive followed by confirm ACK |
| "No `basic.return` guarantees the right consumer got it" | It could have hit an alternate exchange/queue, or `publisherReturns` was off |
| "`SENT` means consumers succeeded" | `SENT` is only a relay transport milestone |
| "If DB committed and consumer ACK is lost, reprocessing is harmless anyway" | Durable dedupe / idempotent side effects are mandatory |
| "Leases + fencing stop all duplicate publishes" | Fencing stops stale DB writes, not messages already on the wire |
| "An outbox guarantees strict ordering across multi-threaded relays" | Requires ordered per-key relays and/or consumer version gates |
| "CDC natively publishes straight to RabbitMQ out of the box" | Needs a dedicated sink/bridge, checkpoints, and confirms |
| "Debezium EventRouter works with mutable outbox tables" | The SMT defaults to insert-only; UPDATE/DELETE have distinct semantics |
| "Outbox replaces Sagas" | Outbox is a local-transaction messaging pattern |
| "Quorum queues deliver exactly once" | Redeliveries/duplicates still occur; idempotency is required |
| "Purge old `PENDING` rows to shrink the backlog" | Drops committed events and breaks consistency |
| "Keeping the relay inside a long DB TX is safer" | Causes lock contention without making broker writes atomic |
| "Publishing `OrderCreated` first ensures `OrderPaid` commits after" | Delivery/consumer concurrency and retries can reorder them |
| "A message vanished from queues despite `SENT`, so the consumer must be broken" | Check bindings, AE, returns, and confirm policies first |

## 21. Exercises and Testing Guide

### Exercise A — Two dual-write gaps

Draw sequence diagrams for:

1. `DB COMMIT → crash → no publish`.
2. `Publish confirmed → DB ROLLBACK`.

Explain why swapping the calls fails to cure both, then replace with an `orders + outbox` transaction and relay.

### Exercise B — Transaction rollback

Suppose `INSERT orders` succeeds while `INSERT outbox` hits a unique constraint violation. Prove both roll back within one transaction and zero ghost orders remain.

**Oracle:** Order count delta 0, outbox count delta 0; independent of RabbitMQ.

### Exercise C — Confirm ACK without routing

Exchange `orders.events` exists with no binding for `order.created`. Relay publishes with `mandatory=true`, receiving `basic.return NO_ROUTE` followed by publisher confirm ACK.

1. Should it mark `SENT`?
2. What breaks if code only calls `waitForConfirmsOrDie`?
3. When an AE routes to a fallback queue, what extra check is required?

**Answer:** No under contracts requiring the business queue; handle returns and inspect topology/alternate routing.

### Exercise D — Crash after confirm

Relay publishes E1, broker ACKs, then the process crashes before marking `SENT`. Upon restart, the relay resends E1.

- Why is retrying valid?
- Why must `eventId` stay identical?
- How do consumers protect business side effects?
- Can you promise "exactly-once publish"?

### Exercise E — Stale lease and fencing

Worker A claims gen=7 and pauses for 45s; B reclaims gen=8 and publishes. A wakes up and runs `UPDATE status='SENT'` with gen=7.

**Oracle:** A's UPDATE touches 0 rows; B retains authority under gen=8. Yet **two publish attempts** may still hit the wire; downstream idempotency remains mandatory.

### Exercise F — `SKIP LOCKED` and business ordering

Two outbox events share one `orderId`: E1/v1, E2/v2. Relay A claims v1 and stalls; Relay B claims v2.

1. Does `ORDER BY created_at` guarantee v1 reaches RabbitMQ before v2?
2. What condition in the claim SQL restricts v2 until v1 is `SENT`?
3. If v1 becomes `QUARANTINED`, what should the liveness policy do?
4. When cleanup removes `SENT` v1, what checkpoint is needed?

### Exercise G — Java lab

Run `TransactionalOutboxRabbitLab` in an isolated environment and capture:

- `orders`/`outbox_events` rows immediately after COMMIT before publishing.
- Publisher confirm and `SENT` state after relay.
- Two deliveries carrying the same `messageId`.
- Exactly one marker in `processed_events`.
- `order_projection.apply_count` equal to 1.
- Extended scenario: crash after confirm before marking `SENT`.

### Exercise H — Spring configuration

Configure `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`. Test with a missing binding:

- Can `CorrelationData.getFuture().get(...)` still return ACK?
- When is `getReturn()` populated?
- How must relay code distinguish `RETURN` from `ACK`?

### Exercise I — CDC bridge

Design a PostgreSQL CDC → bridge → RabbitMQ pipeline covering:

1. Append-only outbox inserts in DB.
2. Connector offsets/checkpoints.
3. Mapping `aggregateid`/eventId/routing.
4. RabbitMQ publisher confirms/returns and sink error handling.
5. Retry behavior if the bridge crashes after publish before checkpointing.
6. Consumer idempotency and WAL lag monitoring.

### Exercise J — Controlled chaos test

Build a three-kill-point matrix:

```text
K1: after DB COMMIT, before publish
K2: after publisher ACK, before outbox SENT
K3: after consumer business COMMIT, before consumer ACK
```

Expected: K1 eventual event emission, K2 duplicate possible / no duplicate effect, K3 redelivery possible / no duplicate effect.

### Exercise K — Capacity planning

A producer writes 1,500 events/s while the relay only publishes 1,000 events/s continuously for 40 minutes. Calculate generated backlog:

\[
(1500-1000) \times (40 \times 60) = 1{,}200{,}000\text{ rows}
\]

Propose indexes, batch sizing, retention, backpressure, WAL/disk alarms, and early-warning dashboards.

### Exercise L — `SENT` policy vs. consumer ACK

An outbox event shows `SENT` and RabbitMQ queue Ready=0, yet consumer `processed_events` lacks the `eventId`. List at least four causes: un-ACKed delivery held by consumer, TTL/overflow expiration, dead-lettered to DLQ, wrong binding/AE, or consumed by a different subscription. Explain why Ready=0 never proves the event was processed.

### Exercise M — Correctness under external API timeouts

A Billing consumer charges with `idempotencyKey=eventId` and hits a response timeout. Since the provider may have committed, query/reconcile before dispatching another request. If the provider lacks idempotency support, design compensation workflows and manual review rather than assuming exactly-once.

### Exercise N — Designing a production checklist

Create a table with columns:

```text
Invariant | Owner | Durable source | Failure window |
Detection | Retry/Recovery | Duplicate policy | Test evidence
```

Populate at least 10 invariants covering atomic DB intent, confirms, returns, fencing, ordering, consumer effects, DLQs, and cleanup.

## 22. Production Checklist

- [ ] Business state and outbox share the same **database/transaction manager**, committing/rolling back atomically.
- [ ] Never publish to RabbitMQ directly inside the business DB transaction and call it atomic.
- [ ] Outbox stores stable `eventId`, `aggregateId`, `aggregateVersion`, and schema/routing metadata.
- [ ] Unique constraints cover logical events and per-aggregate versions within the right scope.
- [ ] Producer commands enforce idempotency when API calls can retry.
- [ ] Relay reads **only COMMITTED rows**, indexed by status and next attempt time.
- [ ] Batch claims use `SKIP LOCKED`/locking/leases across multiple instances.
- [ ] Leases carry `claim_generation`/fencing so stale workers never overwrite newer DB owners.
- [ ] Never hold DB transactions or row locks open while awaiting publisher confirms.
- [ ] Enforce `nextAttemptAt`, exponential backoff/jitter, retry budgets, and quotas.
- [ ] Persistent schema/routing errors quarantine and alert instead of spinning hot retries.
- [ ] Publishes are persistent and exchanges/queues match contract durability.
- [ ] Publishers use confirms, handling ACK, NACK, and `UNKNOWN` timeouts.
- [ ] `mandatory=true` and returns are enabled when routability proof is required.
- [ ] Verify expected routing/topology, including alternate exchanges where relevant.
- [ ] `SENT` requires confirm + routing criteria, never just `basicPublish` returning.
- [ ] Outbox rows stay retryable on `UNKNOWN` confirms, keeping `eventId` unchanged.
- [ ] Enforce bounded in-flight windows and backpressure when RabbitMQ blocks or drops.
- [ ] Never equate publisher ACK with consumer ACK or DB business effects.
- [ ] Consumers maintain idempotent inbox/`processed_events` keyed by `(subscription,eventId)`.
- [ ] Processed markers and DB side effects execute in the same consumer transaction.
- [ ] Consumers manually ACK after COMMIT or durable handoff, handling redeliveries.
- [ ] External API side effects enforce provider idempotency/reconciliation.
- [ ] Where per-aggregate order matters, relay claims enforce gating/sharding and consumers check versions.
- [ ] Never treat `ORDER BY created_at` + `SKIP LOCKED` as proof of global FIFO.
- [ ] If using CDC, design RabbitMQ sinks/bridges and offset/checkpoint recovery explicitly.
- [ ] Respect CDC Event Router insert-only semantics.
- [ ] Outbox cleanup retention never drops unsent or quarantined events.
- [ ] Per-aggregate ordering checkpoints survive `SENT` row cleanup.
- [ ] Metrics expose `PENDING` age, `SENDING` leases, confirms, `RETURN`, `UNKNOWN`, retries, and `QUARANTINED`.
- [ ] Alerts watch backlog growth, disk/WAL/CDC replication lag, queue retention, and consumer DLQs.
- [ ] RabbitMQ vhosts/TLS/ACLs, payload validation, and PII protections are enforced.
- [ ] Fault-injection tests validate K1/K2/K3 right on transaction boundaries.
- [ ] Quorum/network failure drills run strictly on authorized test clusters.
- [ ] Never purge/delete production queues or outbox rows just to clean dashboards.
- [ ] Replay runbooks enforce **stable `eventId`**, operator audits, and business-state checks.

## 23. Summary and References

**Seven core takeaways:**

1. **A transactional outbox closes the dual-write gap** by COMMITTING business state and event intent inside **one DB transaction**. A separate relay forwards rows to RabbitMQ afterward.
2. **The relay is not part of that atomic commit.** Crashes can occur after publisher ACK before marking `SENT`, causing retries to duplicate. Hence outboxes deliver **at-least-once publication**, not exactly-once.
3. **Publisher confirms and mandatory returns both need careful interpretation.** Confirm ACK can coincide with `basic.return NO_ROUTE`; both reflect transport status, not consumer processing.
4. **Polling relays need concurrency control and durability.** `SKIP LOCKED` avoids simultaneous claims on the same row, while leases/fencing prevent stale DB overwrites—yet duplicates remain possible.
5. **Per-aggregate ordering requires explicit design.** Concurrent relays/channels can dispatch `v2` ahead of `v1`; version gates and per-key ordering preserve invariants.
6. **Consumers need idempotency and post-COMMIT ACKs.** Publisher retries and lost consumer ACKs cause multiple deliveries of one logical event. Local DB exactly-once effects require markers and business writes inside one transaction.
7. **Polling and CDC are two transport options, not replacements for the source pattern.** CDC→RabbitMQ demands bridges/sinks with publisher confirms, offset recovery, and tracing; never mistake Debezium's Kafka EventRouter for a direct RabbitMQ publisher.

Official references and pattern sources:

1. [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): dual-write problem, transactionally persisting message intent, polling publishers/log tailing, and duplicates.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, `basic.return` order, publisher ACK/NACK, and independence from consumer ACKs.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): AMQP publish lifecycle, mandatory returns, flow control, and publisher data safety.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network/connection failures, at-least-once delivery, redeliveries, and recovery.
5. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange routing, bindings, and alternate exchanges.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queue semantics, majority availability, and confirm implications.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, returns, confirms, thread safety, and automatic recovery.
8. [Spring AMQP — RabbitTemplate/AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, publisher returns, mandatory flags, and correlated confirms.
9. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel lifecycles, and publisher connections.
10. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): local DB/Rabbit transaction boundaries and limitations.
11. [PostgreSQL — SELECT with SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): row locking and concurrent work-queue claims.
12. [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction behavior and concurrency correctness.
13. [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints and atomic idempotency markers.
14. [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html): append-only outbox structure, eventId/aggregateId keys, and CDC event routing.
15. [Debezium — Change Data Capture](https://debezium.io/documentation/reference/stable/): connectors/source logs, offsets, and operating CDC pipelines.

**Closing thought:** Treat database COMMIT as the business truth, the outbox as durable proof an event must be emitted, the relay as a **retryable** forwarder, RabbitMQ as the transport layer, and consumers as the place where effects are confirmed. Consistency emerges when **every layer honors its contract with idempotency and tested failure windows**, rather than expecting a single annotation or publisher confirm to fuse everything into one distributed transaction.
