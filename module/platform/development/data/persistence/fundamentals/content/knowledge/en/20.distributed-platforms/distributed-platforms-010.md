# The Dual-Write Problem

A Java order service writes an order to PostgreSQL and publishes an `OrderCreated` message to a message broker. If the database commits while the broker never receives the message, the shipping service may never learn about the new order. If the message is sent first and the database transaction rolls back, shipping may process a **non-existent** order. Swapping the order of the two calls merely trades one failure mode for another without making them an atomic transaction.

That is **dual write**: a single business action must produce effects in **two independent systems**—such as a database and a broker, a database and Redis, two databases, or a database and a payment service—without a single commit boundary automatically spanning both.

This lesson belongs to the **Distributed Foundations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners connect Java persistence, transactions, durability, concurrency control, and error handling to understand why dual writes are hard, design **transactional outbox**, **inbox/deduplication**, retries, and reconciliation, and recognize when sagas or distributed transaction protocols are required.

**Core message:** two consecutive successful `write()` calls **do not** prove the system provides *all-or-nothing* guarantees. Correctness requires defining **the source of truth**, **what commits atomically**, **what happens on crash at each point**, and **how to recover safely**.

## 1. Where Do Dual Writes Appear?

| Need | First system | Second system | Consequence if only one side succeeds |
| --- | --- | --- | --- |
| Create order and notify | PostgreSQL: `orders` | Kafka/RabbitMQ: `OrderCreated` | Order exists without downstream processing; or event emitted for an uncommitted order |
| Update price and evict cache | Product database | Redis/Caffeine | Cache serves stale prices or invalidates prematurely |
| Update profile and search index | Profile database | OpenSearch/Elasticsearch | Users cannot find saved profiles, or search shows rolled-back data |
| Place order and charge payment | Orders database | Payment provider over HTTP | Order saved without payment; or customer charged with no saved order |
| Write primary and analytics | Transactional store | Analytics/warehouse store | Reporting metrics miss or duplicate records |
| Write two databases across services | Database A | Database B | One side reflects new state while the other stays stale |

Dual writes need not happen on one thread or inside one method. Whenever a request triggers effects across two separate storage domains and **the business expects them to correspond**, the synchronization problem exists.

Also distinguish:

- **Two SQL statements in one transaction of the same database** are usually not a dual write in this sense: the database can commit/roll back both atomically.
- **Two connections to two independent databases** do not share a transaction automatically, even if both use JDBC.
- **One database transaction and one HTTP call** almost always sit in separate atomicity boundaries.
- **A broker having its own transactions** does not mean that transaction wraps another database.

## 2. Commit Boundaries: Why `@Transactional` Is Not Enough

In Spring, the following method looks safe:

~~~java
@Transactional
public void placeOrder(PlaceOrder command) {
    Order order = orderRepository.insert(command);
    eventPublisher.publish(new OrderCreated(order.id()));
}
~~~

Suppose `orderRepository` joins the PostgreSQL transaction while `eventPublisher` publishes directly to a broker. `@Transactional` normally manages **one transaction manager and properly enlisted resources**. The broker call here is **not automatically** rolled back when the PostgreSQL transaction rolls back.

~~~mermaid
flowchart LR
    A[Application Service] --> B[PostgreSQL Transaction]
    A --> C[Broker publish]
    B --> D[(Orders DB)]
    C --> E[(Message Broker)]
    D -.- F[Two independent commit points]
    E -.- F
~~~

Even if the event-publish call returns success, that only reflects **the broker/client's acknowledgment contract** (e.g., accepted by the broker per config), not proof PostgreSQL committed. Conversely, `entityManager.flush()` only pushes ORM changes to the database within the active transaction; it neither commits nor syncs with the broker.

### Three Layers to Keep Distinct

1. **Write API invoked:** the client may only have buffered data or sent bytes onto the network.
2. **Target system acknowledged write:** exact meaning depends on write concern, acknowledgment, replication, and target durability settings.
3. **Business workflow consistently completed:** all required preconditions met or recovery mechanisms handle incomplete state.

Never rename `publish()` to `publishReliably()` and assume layer three is guaranteed.

## 3. Failure Matrix of "Write DB Then Publish Event"

Consider this common sequence:

~~~text
BEGIN DB TRANSACTION
  INSERT orders
COMMIT DB
PUBLISH OrderCreated TO broker
RETURN HTTP 201
~~~

| Failure point | DB | Broker | Consequence |
| --- | --- | --- | --- |
| Before DB commit, rollback succeeds | No committed order | No event | No order created; safe to retry |
| **After commit, before publish** | Order exists | **No event** | Downstream may never execute |
| Publish timeout, broker actually received it | Order exists | **May** have received it | Retrying publish can emit duplicate events |
| Publish succeeds, HTTP response lost | Order exists | Event exists | Client retry creates duplicate orders/events without idempotency |
| Process crashes right after commit | Order exists | Publish state unknown | Cannot recover from in-memory process state alone |

A single crash between **DB commit** and **broker publish** suffices to cause divergence. Wrapping `publish()` in `try/catch` with a few retries **does not solve** the process dying permanently before retries are scheduled.

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant DB as PostgreSQL
    participant B as Broker
    A->>DB: INSERT order 125
    A->>DB: COMMIT
    DB-->>A: Commit succeeded
    Note over A: Crash before publish
    Note over DB: Order 125 exists
    Note over B: No OrderCreated(125)
~~~

## 4. Publishing Before DB Commit Fails Too

Someone might suggest reversing the order:

~~~text
BEGIN DB TRANSACTION
  INSERT orders
PUBLISH OrderCreated TO broker
COMMIT DB
~~~

This avoids "DB committed without publishing" in some cases, yet creates another hazard:

~~~mermaid
sequenceDiagram
    participant A as Java Service
    participant B as Broker
    participant DB as PostgreSQL
    A->>DB: BEGIN; INSERT order 126
    A->>B: PUBLISH OrderCreated(126)
    B-->>A: Acknowledged
    A->>DB: COMMIT
    DB-->>A: Error; transaction rolled back
    Note over B: Event exists, order does not
~~~

Consumers may receive the event **before the order is visible in the database**, or receive an event for a rolled-back order. Sleeping briefly before reading the DB only masks symptoms without solving atomicity.

| Order | Typical failure window | Common outcome |
| --- | --- | --- |
| DB commit → publish | Crash after commit before publish | **Missing event** |
| Publish → DB commit | DB rollback after publish | **Phantom / premature event** |
| DB write → cache update before commit | DB rollback after cache update | **Cache reflects uncommitted data** |
| DB commit → cache update | Crash after commit before cache update | **Stale cache** |

No ordering of two direct calls guarantees *all-or-nothing* when the two systems do not share a commit protocol.

## 5. You Cannot Infer Write Outcome from a Timeout

A network failure during a write produces an **ambiguous outcome**:

~~~text
Java ---- send PUBLISH ----> Broker
Java <---- [response lost] ---- Broker persisted message?
~~~

The application can hit a timeout because:

- The request never reached the broker.
- The broker received it but has not acknowledged yet.
- The broker persisted and acknowledged, yet the response packet dropped.
- The connection dropped during a failover.

In many cases, Java **cannot tell for sure** whether the remote side applied the write. Retrying risks duplicates; skipping risks lost events.

This applies equally to a DB `COMMIT` with a lost response, HTTP calls to payment providers, writes to secondary stores, and marking events processed in consumers. Proper design does not merely say "retry on error"; it answers **whether retries cause duplicate side effects and how to reconcile unknown outcomes**.

## 6. Transactional Outbox: Combining Two *Critical* Writes into One DB Transaction

The **transactional outbox** pattern replaces the direct broker call with **a record requesting event publication stored in the same database** as business data:

~~~text
BEGIN DB TRANSACTION
  INSERT orders (...)
  INSERT outbox_events (event_id, aggregate_id, type, payload, ...)
COMMIT DB

After commit:
  Worker reads outbox_events
  Worker sends event to broker
  Worker marks published per policy
~~~

Because `orders` and `outbox_events` sit inside **the same database transaction**, a rollback cancels both the order and the publish request. A successful commit persists both in the DB.

~~~mermaid
flowchart TD
    A[Java Application Service] --> B[BEGIN DB transaction]
    B --> C[Business INSERT / UPDATE]
    C --> D[INSERT outbox event]
    D --> E{COMMIT?}
    E -- Error / ROLLBACK --> F[No business change, no pending event]
    E -- Success --> G[(DB: business data + outbox)]
    G --> H[Outbox worker / CDC]
    H --> I[(Message Broker)]
    I --> J[Consumer]
~~~

**Outbox does not make the broker and database commit atomically together.** It converts the problem from "two unrecoverable sequential writes" into "one atomic DB write plus a retryable background task." Delay still exists between commit and publish; workers require retries and monitoring.

### Which Guarantees Are Actually Achieved?

When fully designed:

- **Local atomicity:** business changes and the *intent to publish an event* commit or roll back together.
- **No silent dropping of committed events:** outbox rows survive crashes for workers to process, subject to DB durability and retention policies.
- **Re-publishability:** workers can retry unacknowledged events.
- **Possible duplicate sends:** if the broker accepted the message and the worker crashed before marking published, the event will be re-sent.
- **Conditional eventual delivery:** only holds while workers run, errors are retried, outbox rows aren't lost, and infrastructure recovers.

Therefore, outbox architectures generally provide **at-least-once publication**, not "every event is guaranteed delivered exactly once end-to-end."

## 7. Designing the Outbox Table and Event Identity

PostgreSQL example:

~~~sql
CREATE TABLE orders (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id  UUID NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    total       NUMERIC(18, 2) NOT NULL CHECK (total > 0),
    status      VARCHAR(20) NOT NULL
);

CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_type   VARCHAR(80) NOT NULL,
    aggregate_id     VARCHAR(120) NOT NULL,
    aggregate_version BIGINT,
    event_type       VARCHAR(100) NOT NULL,
    payload          JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at     TIMESTAMPTZ,
    attempt_count    INTEGER NOT NULL DEFAULT 0,
    lease_owner      UUID,
    lease_until      TIMESTAMPTZ
);

CREATE INDEX outbox_unpublished_created_idx
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
~~~

| Field | Purpose |
| --- | --- |
| `event_id` | Unique ID, stable across all publishes/retries; consumers use it to deduplicate |
| `aggregate_type`, `aggregate_id` | Identifies the event source and partition/routing key when needed |
| `aggregate_version` | Helps detect out-of-order events and enforce version control |
| `event_type` | Semantic contract such as `OrderPlaced`, not merely "row updated" |
| `payload` | Data needed by consumers per versioned event schema |
| `created_at` | Observe lag from DB commit/outbox write to publish |
| `published_at` | Timestamp when the worker received broker confirmation per policy |
| `attempt_count` | Diagnose retries and repeated failures |
| `lease_owner`, `lease_until` | Enables multiple workers to claim rows safely when using polling |

This is an **illustrative schema**, not a mandatory layout. Production schemas may add `schema_version`, `tenant_id`, `correlation_id`, `next_attempt_at`, fencing/generation keys, last error codes, partitioning, or alternative storage. Do not store unnecessary sensitive data in payloads; enforce retention, permissions, and encryption as needed.

### Event ID Differs from Business ID

`event_id` identifies **one event**. `order_id` identifies the order. One order can emit multiple events over time. `request_id` identifies **one order-creation intent** and prevents HTTP retries from creating duplicate orders. These three keys relate yet serve distinct roles:

~~~text
request_id = R-123       (one ordering intent)
order_id   = 125         (one business entity)
event_id   = E-777       (OrderPlaced event for order 125)
event_id   = E-778       (OrderConfirmed event for order 125)
~~~

When retrying `OrderPlaced`, keep the exact same `E-777`; never generate a different event ID for a redelivery.

## 8. Java/JDBC Example: Writing Order and Outbox in One Transaction

The example below uses PostgreSQL, `DataSource`, and plain JDBC. Assumes the request is authenticated and `customerId` comes from an authorized context. `requestId` is supplied stably by the client or caller to guard against HTTP retries creating duplicate orders.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderApplicationService {
    private final DataSource dataSource;

    public OrderApplicationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record PlacedOrder(long orderId, UUID eventId) {}

    public PlacedOrder placeOrder(
            UUID requestId, long customerId, BigDecimal total)
            throws SQLException {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(total);
        if (customerId <= 0 || total.signum() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID eventId = UUID.randomUUID();

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                long orderId = insertOrder(
                        c, requestId, customerId, total);
                insertOutbox(c, eventId, orderId);

                // Both INSERTs share the same single-DB transaction.
                c.commit();
                return new PlacedOrder(orderId, eventId);
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private long insertOrder(Connection c, UUID requestId,
                             long customerId, BigDecimal total)
            throws SQLException {
        String sql = "INSERT INTO orders " +
                "(request_id, customer_id, total, status) " +
                "VALUES (?, ?, ?, 'PENDING') RETURNING id";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, requestId);
            ps.setLong(2, customerId);
            ps.setBigDecimal(3, total);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("No order ID returned");
                }
                return rs.getLong(1);
            }
        }
    }

    private void insertOutbox(Connection c, UUID eventId, long orderId)
            throws SQLException {
        String payload = "{\"orderId\":" + orderId + "}";
        String sql = "INSERT INTO outbox_events " +
                "(event_id, aggregate_type, aggregate_id, " +
                "aggregate_version, event_type, payload) " +
                "VALUES (?, 'Order', ?, 1, 'OrderPlaced', CAST(? AS jsonb))";

        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, eventId);
            ps.setString(2, Long.toString(orderId));
            ps.setString(3, payload);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Failed to persist outbox event");
            }
        }
    }
}
~~~

**What is right in this code:**

1. One **`Connection`**, `autoCommit=false`, and one transaction.
2. `orders` and `outbox_events` are two tables **in the same PostgreSQL database**.
3. If inserting the event fails, `rollback()` cancels the uncommitted order too; if commit succeeds, both persist together.
4. Zero broker calls inside the transaction; another worker publishes afterward.
5. `try-with-resources` closes `ResultSet`/`PreparedStatement` and returns the connection on exit; closing resources does not replace committing.

**Limitations of this snippet:** it is not a full production endpoint. If a request with the same `request_id` retries, the unique constraint fails the second insert; the API/service layer must catch and classify the conflict post-rollback, **query order state by request ID in a new transaction**, and replay the prior result if payloads match. Persist a payload fingerprint to detect reused request IDs with changed parameters. Furthermore, a network error right at `commit()` leaves the outcome **indeterminate**; calling `rollback()` in `catch` does not prove the transaction rolled back. Query/reconcile by `request_id` before re-executing.

A Spring service can replace manual `Connection` handling with `@Transactional` on the application service, provided the business write and outbox insert **join the transaction manager for the same DB**. Starting a separate transaction inside an outbox adapter breaks atomicity.

## 9. Outbox Relay: Polling vs. Change Data Capture

After DB commit, the system needs an **outbox relay** to forward events to the broker.

### Approach A — Polling Publisher

Workers periodically read unpublished records, claim a batch, send to the broker, and mark completion:

~~~text
1. Safely claim N unpublished events under concurrency.
2. Release the DB transaction used for claiming.
3. Publish events, preserving event_id.
4. Wait for broker acknowledgment per config.
5. Update published_at under owner/lease if still authorized.
6. On failure, retry with backoff; handle poison events.
~~~

In PostgreSQL, claiming can use a transaction with `SELECT ... FOR UPDATE SKIP LOCKED`, or optimistic versions/leases. Illustrative claim query:

~~~sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY created_at, event_id
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events o
SET lease_owner = :workerToken,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds',
    attempt_count = attempt_count + 1
FROM candidates c
WHERE o.event_id = c.event_id
RETURNING o.event_id, o.event_type, o.payload, o.aggregate_id;
~~~

This SQL must run inside a **claim transaction** and commit before the worker publishes so DB locks are not held across network calls. Other workers skip rows with active leases. If a worker crashes, the lease expires so another worker takes over.

Once the broker acknowledges, the worker marks published only if it still owns the claim:

~~~sql
UPDATE outbox_events
SET published_at = CURRENT_TIMESTAMP,
    lease_owner = NULL,
    lease_until = NULL
WHERE event_id = :eventId
  AND lease_owner = :workerToken
  AND published_at IS NULL;
~~~

This is a **mechanism pattern**, incomplete for production without row-count checks, lease renewal, backoff, timeouts, retry limits, and contention guards. If a lease expires while publishing is still slow, two workers can **both publish the same event**. Checking the owner prevents the old worker from overwriting the new worker's state, yet **does not stop the broker from receiving a duplicate**; consumers must still be idempotent.

### Approach B — Change Data Capture (CDC)

A CDC system reads committed changes from the DB's transaction log/WAL, extracts outbox rows, and forwards them to the broker. Architectures often use a CDC connector (such as Debezium where supported) instead of hand-written polling loops.

~~~mermaid
flowchart LR
    A[App: orders + outbox transaction] --> B[(PostgreSQL)]
    B --> C[WAL / CDC connector]
    C --> D[(Broker topic)]
    D --> E[Consumers]
~~~

CDC avoids repeated table scans and leverages the source's commit log order. However, it carries its own operational demands: log-reading privileges, replication slots/log retention, schema evolution, snapshots/restarts, lag, connector checkpoints, and restart duplicates. **CDC does not make the broker and DB commit atomically together** nor exempt consumers from deduplication.

### Polling or CDC?

| Criterion | Polling outbox | CDC/outbox |
| --- | --- | --- |
| App code complexity | Worker claim/retry/ack logic | Less polling code, more connector infrastructure dependency |
| Latency | Depends on poll interval and load | Usually tracks the log closely, still has connector lag |
| Ordering | Must manage across concurrent workers | Can leverage log order; still consider partitions and consumers |
| Recoverability | Outbox rows, leases, retries | WAL/log offsets, checkpoints, replay |
| Operational risks | Lock contention, backlogs, table bloat | Log retention, connector config, snapshots, schema drift |
| Duplicate sends | Yes | Still possible depending on transport and restart modes |

Choose based on SLOs, operational maturity, and system semantics—not the myth that "CDC is always exactly once."

## 10. The Duplicate-Send Window Cannot Be Removed by Marking Published

Suppose a worker processes event `E-777`:

~~~mermaid
sequenceDiagram
    participant W as Outbox Worker
    participant B as Broker
    participant DB as Outbox DB
    W->>B: Publish E-777
    B-->>W: Acknowledged
    Note over W: Worker crashes before UPDATE published_at
    Note over DB: E-777 remains pending
    Note over W: New worker starts or lease expires
    W->>DB: Read unpublished E-777
    W->>B: Republish E-777
    Note over B: Two copies of E-777 may exist
~~~

Marking published **before publishing** risks **lost events** if the process dies in between. Marking published **after publishing** risks **duplicate events** if the process dies in between. Without a shared atomic transaction, prioritizing zero lost messages accepts **at-least-once delivery** and requires safe duplicate handling downstream.

**Never generate a new event ID when retrying.** If every retry mints a new UUID, consumers lose any simple way to recognize the duplicate.

## 11. Inbox / Processed-Message: Safe Consumer Deduplication

Under **at-least-once delivery**, a consumer can receive the same message repeatedly after crashes, timeouts, or lost acknowledgments. Consumer deduplication commonly uses an **inbox** or `processed_messages` table with a unique constraint.

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

A consumer updating **a single local database** can execute:

~~~text
BEGIN TRANSACTION
  INSERT processed_messages(consumer_name, event_id)
  ON CONFLICT DO NOTHING;

  If INSERT added 1 row:
      Run business UPDATE/INSERT in the same transaction.
  If 0 rows added:
      Skip side effects; message already processed.

COMMIT
ACK message to broker after COMMIT.
~~~

If the consumer crashes **before commit**, both the inbox marker and business update roll back, so redelivery processes it. If it crashes **after commit and before ACK**, the broker redelivers; the unique constraint sees the event was processed and skips repeating side effects.

SQL example:

~~~sql
BEGIN;
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('shipping-service', :eventId)
ON CONFLICT DO NOTHING;
-- Execute shipment update ONLY if INSERT affected 1 row.
-- Persist shipment changes in this same transaction.
COMMIT;
-- ACK message to broker only AFTER commit.
~~~

**Critical condition:** the marker and side effect share **the same transaction in the same store**. If the consumer sends an email or calls a payment provider outside that transaction, the inbox does not make that external call atomic; pair it with provider idempotency, a downstream outbox, or reconciliation.

### Idempotent Effects vs. Delivery Deduplication

- **Duplicate delivery:** broker delivers two messages sharing `event_id`.
- **Duplicate processing:** code applies side effects twice for identical messages.
- **Business idempotency:** repeating the same business intent does not multiply effects.

An inbox prevents duplicate processing scoped to a specific consumer/database. If two independent features consume the same event, use separate `consumer_name`s or namespaces so each maintains its own marker.

## 12. Ordering: "At-Least-Once" Alone Does Not Preserve State

Suppose two events are emitted for the same order:

~~~text
E1: OrderCreated, aggregate_version=1
E2: OrderCancelled, aggregate_version=2
~~~

If E2 arrives before E1 (due to multiple workers, different partitions, retries, or parallel consumers), a consumer blindly overwriting status on arrival can finish wrongly in `CREATED` even though the order is `CANCELLED`.

Solutions depend on requirements:

- Attach **aggregate ID** and **monotonically increasing revision** at the change source.
- Route messages for the same aggregate to **the same partition/key** when the broker supports it, while avoiding parallel processing that reorders within a partition.
- Have consumers check `aggregate_version` and **prevent older events from overwriting newer versions**.
- If a workflow requires every consecutive step, consumers need hold/gap-recovery mechanisms rather than blindly dropping late arrivals.
- If events are deltas (e.g., `increaseBy(1)`), you cannot drop an older event merely because a higher version arrived; replay in order or switch to snapshots/commutative updates.

~~~sql
UPDATE order_projections
SET status = :status,
    revision = :incomingRevision
WHERE order_id = :orderId
  AND revision < :incomingRevision;
~~~

This SQL illustrates **blocking stale snapshots** when events carry **full state** at that revision. It does not handle an initially absent projection row (use an equivalent conditional upsert), nor replace missing-event handling for incremental multi-step projections.

Even an outbox `ORDER BY created_at` **does not guarantee final processing order**, especially with multiple workers, partitions, commit times differing from row-creation times, lease retries, and network reordering.

## 13. When Both Systems Hold Business State: Sagas Instead of Faking One Commit

Transactional outbox works well for publishing **events about a committed change**. Yet an order workflow often spans stateful services:

1. Order Service creates the order in `PENDING_PAYMENT` and emits an event.
2. Payment Service charges or declines, using its own data store and provider API.
3. Inventory Service reserves stock on success, or releases on cancellation.
4. Order Service moves to `CONFIRMED`, `CANCELLED`, or a reconciliation-needed state.

This is a **saga**: a chain of local transactions linked via messages/commands with **compensation or reconciliation** if a step fails.

~~~mermaid
flowchart TD
    A[Order PENDING_PAYMENT] --> B[Payment requested via outbox]
    B --> C{Payment outcome?}
    C -- Success --> D[Payment recorded]
    D --> E[Reserve inventory]
    E --> F{Reserved?}
    F -- Yes --> G[Order CONFIRMED]
    F -- No --> H[Refund / cancel payment]
    H --> I[Order CANCELLED / check reconciliation]
    C -- Failed --> I
    C -- Indeterminate --> J[Query provider, safe retry]
    J --> C
~~~

**Compensation is not instant rollback**: captured funds may take time to refund, sent emails cannot be unsent, and reservations can expire. Workflows need observable intermediate states, timeouts, task ownership, idempotency, and escalation for prolonged failures.

### Orchestration vs. Choreography

| Model | Meaning | Trade-off |
| --- | --- | --- |
| **Orchestration** | One coordinator decides next steps and saga state | Clear flow visibility, yet the coordinator must be durable/recoverable |
| **Choreography** | Services react to events and emit subsequent events | Less central coordination, yet event-driven flows grow hard to trace with many steps |

Either way, every service must still guard its **local transactions** and ensure **redelivered messages never repeat side effects**.

## 14. Dual Writes with Caches and Search Indexes

Not every dual write needs the same machinery as payments. For **caches or search indexes rebuildable from the primary store**, eventual consistency and reconciliation often suffice:

~~~text
Primary DB = source of truth
  |
  +-- COMMIT data + outbox event
          |
          +-- worker updates/deletes Redis cache
          +-- worker updates search index
~~~

Remaining risks:

- **Delayed events:** caches/search serve stale state before the worker processes.
- **Reordered events:** an older index update overwrites a newer one without revision checks.
- **Readers reloading stale values post-invalidation:** races between cache miss, DB read, and cache fill; outbox does not eliminate this race.
- **Long-drifted indexes:** may require full DB rebuilds or reconciliation jobs.
- **Create/delete cycles:** delete and recreate events for the same ID need generation/version tags to avoid resurrecting old entries.

When data drives **critical business decisions** like inventory or authorization, never read caches/search just for speed and assume freshness. Check and update the **authoritative source** at the decision point with proper constraints.

### Does Every Cache Eviction Need an Outbox?

Not necessarily. When TTL-bounded staleness is acceptable, post-commit invalidation with expiration fallback is simpler and adequate. If missed invalidations cause severe harm or require audit trails, outbox/CDC is worth considering. Base complexity on **required consistency**, rather than applying maximum machinery to every cache.

## 15. Distributed Transactions / 2PC: Capabilities and Limits

In theory, **two-phase commit (2PC)** lets a coordinator align multiple protocol-supporting resource managers in one transaction:

~~~text
Phase 1 — PREPARE:
  Coordinator asks participants if they can commit.
  Each persists prepared state or votes abort.

Phase 2 — COMMIT/ROLLBACK:
  Coordinator decides outcome and instructs participants.
~~~

Using Java/JTA/XA across resources that genuinely support coordinated transactions achieves atomic commit per that infrastructure's contract and recovery mechanisms. **However**, arbitrary HTTP payment APIs, Redis commands, Kafka producers, or SaaS services are **not** XA participants; verify support explicitly.

Trade-offs of 2PC:

- Distributed transactions hold state and locks across systems; **blocking** can occur when coordinators/participants fail.
- Performance and availability are usually lower than local transactions.
- Recovery operations, transaction logs, and coordinator failure handling add complexity.
- Does not undo irreversible external effects like sent emails.

Thus, in microservices or integrations with external brokers/APIs, **outbox + idempotent consumers + sagas/reconciliation** are usually more practical. Still, never claim 2PC is "never usable": in fully supporting environments needing matching atomicity, it remains an option with its own costs and contracts.

### Do Kafka Transactions Solve DB + Kafka Dual Writes?

Brokers may offer transactions or "exactly-once" semantics within **the broker/stream-processing boundary alone**. That **does not automatically** turn a PostgreSQL `COMMIT` and a Kafka transaction into one atomically coordinated commit. Combining them requires architectures, connectors, or protocols proven for that exact boundary; outbox remains valuable when the DB is the primary write source.

## 16. Retries, Backoff, Dead Letters, and Reconciliation

A reliable dual-write design handles repeated failures in relays and consumers:

| Situation | Appropriate handling |
| --- | --- |
| Transient broker outage or network timeout | Bounded retries per cycle, backoff with jitter, preserve `event_id` |
| Broker received message, ACK dropped | Permit resend; consumer deduplicates |
| Payload violates consumer schema | Route to error/poison path, investigate and fix schema |
| Event fails permanently | Dead-letter/quarantine per policy; never delete by "marking succeeded" |
| Worker crashes between claim and publish | Lease expires, re-claim, accept possible duplicates |
| Consumer committed DB, broker ACK dropped | Broker redelivers; inbox prevents repeated effects |
| Event missing/unsent after days | Reconcile from source of truth and outbox/status |
| External party acted, response lost | Query status by idempotency key/provider ID before retrying |

**A dead-letter queue does not mean business work finished.** It moves troublesome messages where they can be inspected and repaired. Halting a message requires clarifying data-completeness impacts and replay mechanisms post-fix.

### Reconciliation Is Essential

Examples of checks to compare:

- Do `CONFIRMED` orders have matching valid payment records?
- Are any overdue unpublished outbox rows stuck?
- Do projections/caches/search indexes match source-of-truth revisions?
- Are there requests sent to payment providers whose DB status stays `UNKNOWN`?
- Which events reached the broker yet remain unconfirmed by consumers?

When discrepancies appear, **replay events with the same event ID**, refresh projections from authoritative snapshots, or trigger compensation/reconciliation—avoiding un-idempotent new side effects.

## 17. Observability and Key Metrics

Never monitor HTTP 200 rates alone. An endpoint can return 200 continuously while outbox events sit unsent, quietly stalling downstream for hours.

| Metric / signal | Question to answer |
| --- | --- |
| `outbox_pending_count` | How many events await publishing? |
| `oldest_outbox_age` | How long has the oldest unsent event waited since write/commit? |
| `publish_latency` | How long from outbox write to broker ACK? |
| `publish_retry_count`, error codes | Is the broker failing or are workers over-retrying? |
| `lease_expired_count` | Are workers frequently hanging/dying or running too slowly? |
| `consumer_duplicate_count` | How many duplicate deliveries did the inbox absorb? |
| `consumer_lag` | How far behind is downstream? |
| `dlq_count` and `dlq_oldest_age` | Are unrecoverable messages accumulating? |
| `aggregate_version_gap` | Are projections missing or receiving reordered events? |
| `reconciliation_mismatch` | How many business discrepancies exist across systems? |
| `commit_unknown_count` | How many client calls have uncertain outcomes? |

Logs and traces should carry `request_id`, `order_id`, `event_id`, `correlation_id`, consumer name, and status; avoid putting raw event IDs into **high-cardinality metric labels**, and never log payloads containing personal or payment details. When debugging failures, trace **an event's path across systems**, not just producer stack traces.

## 18. Testing by Injecting Failures at Exact Windows

Tests must cover **crash windows**, not just happy paths:

| Scenario | Expected behavior |
| --- | --- |
| Failure before DB commit | Neither order nor outbox event committed |
| `INSERT order` succeeds, `INSERT outbox` fails | Transaction rolls back both |
| DB commits, process crashes before worker publishes | Outbox row survives; another worker publishes |
| Publish succeeds, worker dies before marking published | Event can be re-sent; consumer avoids duplicate effects |
| Two workers claim outbox simultaneously | No cross-claim overwrite; leases and owners enforced |
| Event E2 arrives before E1 | Consumer enforces order/version per contract |
| Consumer commits change, broker ACK fails | Inbox blocks double processing on redelivery |
| HTTP create order times out after commit | Retry with same request ID does not create a second order |
| Payment provider times out after charging | Query/reconcile via provider idempotency key; never double-charge |
| Prolonged broker outage | Backlog grows, alerts fire, and publishing resumes on recovery |
| Schema-invalid payload | Event held for handling; never falsely marked complete |
| CDC connector restarts and replays | Consumers absorb duplicates and continue progressing |

### Testing Two-Table Local Atomicity

1. Start a transaction in an integration database test.
2. Insert a valid order.
3. Force the outbox insert to fail (e.g., duplicate `event_id`).
4. Catch the error and roll back.
5. In a **new transaction/connection**, assert the order **does not** exist.

Do not stop at verifying a mocked `eventPublisher.publish()` call—that never tests atomic commits.

### Testing Consumer Deduplication

1. Deliver event `E-777` to the consumer.
2. Consumer inserts inbox marker and updates projection in one transaction, then commits.
3. Simulate crash before broker ACK.
4. Redeliver the exact `E-777`.
5. Assert **one** business effect committed despite **two** deliveries.

To reproduce contention, use `CountDownLatch` or barriers with **two independent transactions**, rather than relying on `Thread.sleep()` for race timing. In distributed setups, test against production-like brokers/DBs or proper integration harnesses.

## 19. Common Mistakes When Handling Dual Writes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "We have `@Transactional`, so DB and broker roll back together" | Events appear before or despite DB rollback | Identify resource managers truly enlisted in the transaction |
| Publishing directly after commit and assuming reliability | Crash between commit and publish drops events | Write outbox in the same transaction |
| Publishing before commit "to never miss an event" | Consumers observe events for rolled-back data | Emit based on committed state |
| Marking published before broker ACK | Events can still be lost | Update status post-ACK, tolerate and deduplicate repeats |
| Thinking outbox guarantees exactly-once on its own | Crash before marking published causes resends | Stable event IDs and inbox/idempotent consumers |
| Generating a fresh event ID on every retry | Consumers cannot detect duplicates | Preserve `event_id` across the event's entire lifecycle |
| Consumer reads a duplicate and still increments counters | Business effect doubles | Inbox marker in the same transaction as side effects |
| Consumer calls external payment inside inbox transaction | Payment is unprotected by DB transactions | Provider idempotency, outbox, reconciliation |
| Publishing inside a long DB transaction | Holds locks/connections across network wait without atomicity | Commit DB first, relay separately |
| Assuming `ORDER BY created_at` guarantees consumer order | Parallelism and retries still reorder | Aggregate versions/partitioning and gap handling |
| Using Redis cache as inventory authority during sync lag | Overselling stock | Conditional checks and writes at the source of truth |
| Deleting long-failing outbox rows | Loses audit trail of unfinished business | DLQ/quarantine, alerting, and post-fix replay |
| No retention/cleanup | Outbox/inbox bloat, slow indexes and queries | Retention policies compatible with retry/replay windows |
| Testing only HTTP success | Misses crash windows and duplicates | Fault injection at every commit/ACK boundary |

## 20. Exercise: Orders, Inventory, and Payments

A Java application currently does:

~~~text
POST /orders
  1. BEGIN PostgreSQL
  2. INSERT order PENDING
  3. Redis SET stock:42 = stock - 1
  4. PaymentProvider.charge(card, 500000)
  5. Kafka publish OrderCreated
  6. COMMIT PostgreSQL
  7. RETURN HTTP 201
~~~

Answer:

1. If the payment provider charged at step 4 and PostgreSQL rolls back at step 6, can `connection.rollback()` reverse the charge?
2. If Kafka accepted the event at step 5 and PostgreSQL rolls back, what can consumers see?
3. If Redis updates successfully and PostgreSQL rolls back, does inventory stay consistent between them?
4. Does moving Kafka publish after DB commit completely solve the issue?
5. Rewrite the transaction boundary so **the order and event-publish intent** commit together.
6. When Kafka delivers an event twice, what must inventory or email workers do?
7. If a user retries after a timeout at step 7, how does the system avoid creating a second order and charge?

**Suggested solution:**

- (1) No. A JDBC transaction governs only enlisted databases; you need provider idempotency, status lookup, and a refund/compensation workflow.
- (2) Consumers may process an order that never existed or rolled back.
- (3) Redis does not roll back with PostgreSQL; establish an authoritative inventory source and consistent update/reconciliation mechanics.
- (4) No. Crashing right after DB commit before publish still loses the event.
- (5) One DB transaction persists `orders` and `outbox_events`. Post-commit, a relay publishes with a stable `event_id`, retries, and monitoring.
- (6) Deduplicate on `event_id` via an inbox or idempotent handling; emails/payments need separate safeguards against repeating external side effects.
- (7) Use `request_id`/idempotency keys, unique constraints, and persisted results. On lost commit responses, look up status by key before re-running.

**A cleaner design** creates `PENDING_PAYMENT` orders alongside a payment-request outbox row in the first transaction, letting a stateful payment workflow call the provider API with an idempotency key. Once payment confirms, emit events and update state in the next local transaction. Inventory holds must use atomic conditional updates at the authoritative source; steps that cannot commit atomically across systems must be compensated/reconciled.

## 21. Production Checklist for Dual-Write Handling

1. **Source of truth:** which system owns data and business invariants for each entity?
2. **Atomicity scope:** which tables share a local transaction, and which systems lie outside?
3. **Crash points:** have failures before/after commit, publish, acknowledgment, and relay updates been analyzed?
4. **Durability:** are intents/events persisted in the primary transaction rather than held in RAM?
5. **Delivery:** how do workers/CDC handle retries, backoff, leases, poison events, and recovery?
6. **Idempotency:** are request IDs, stable event IDs, inbox markers, and provider keys present where needed?
7. **Ordering:** can consumers receive reordered events, and are aggregate versions sufficient?
8. **Transactions:** do consumer effects and dedup markers commit in the same DB?
9. **Consistency:** how much downstream lag is tolerated; which checks must hit the authoritative source?
10. **Compensation:** do non-rollbackable side effects have compensation/reconciliation workflows and intermediate states?
11. **Observability:** are alerts configured for outbox lag, DLQ, consumer lag, duplicates, and unknown states?
12. **Security:** do events avoid leaking sensitive data; do broker/outbox permissions follow least privilege?
13. **Schema evolution:** remain producers/consumers compatible as event types and payloads evolve?
14. **Retention:** are inbox/outbox/CDC logs kept long enough for retries, replays, investigations, and recovery?
15. **Testing:** were crashes and retries injected right at key boundaries in integration environments?

**Conclusion:** the dual-write problem is not about statement count—it is about **two commit points lacking a single atomic mechanism**. Reordering API calls or adding `@Transactional` cannot solve it. When a database is the primary writer, **transactional outbox** keeps event-publish intent with business state; **relays/CDC** forward post-commit; and **idempotent consumers, inboxes, versioning, and reconciliation** handle redeliveries, reordering, and network errors. For multi-system effects like payments, **sagas and compensation/reconciliation** cover what a database transaction cannot roll back. Good design engineers **both the happy path and the failure-recovery path**.
