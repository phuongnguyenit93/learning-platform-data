# Outbox Logs and Idempotent Processing for Coordinating Changes

A Java transaction can update a database successfully yet fail to deliver an event to a message broker, or deliver the event and fail to record that it was sent. Simply writing `UPDATE` followed by `publish()` can leave **database state and messages out of sync**. This is the *dual write* problem: one business request must modify two systems, each with its own commit mechanism.

**Transactional outbox** solves the core of this problem by persisting **the business change and an event-to-send record** within the *same single-database transaction*. A separate worker reads committed outbox rows and publishes them externally. **Idempotent processing** ensures that reprocessing the same request or event does not multiply business effects.

In the **Distributed Foundations** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson connects transactions, data durability, retries, Java persistence boundaries, and multi-service coordination. The goal is to design a reliable flow **despite process crashes, dropped connections, broker delays, or repeated message deliveries**, while knowing precisely what an outbox does *not* promise.

## 1. Why Is Emitting Events Directly Inside a Transaction Insufficient?

Suppose an order service performs two actions:

1. Write `orders.status = 'CONFIRMED'` in PostgreSQL.
2. Publish `ORDER_CONFIRMED` to the broker for notifications and inventory.

If executed as two independent steps, there is always a window where only one side completed:

```text
Option A: DB first
  UPDATE orders -> COMMIT DB -> publish broker
                       |             |
                       +---- crash --+  => DB updated, event may never be sent

Option B: broker first
  publish broker -> UPDATE orders -> COMMIT DB
         |                |
         +----- crash ----+           => Event may arrive, DB unchanged
```

Holding a DB transaction open while calling the broker does not make both sides **commit atomically** either: the broker does not automatically roll back because PostgreSQL rolled back, and vice versa. Worse, waiting on network calls inside a transaction prolongs connection and lock holds.

Different failure points demand different recovery decisions:

| Failure moment | Possible consequence | What not to do |
| --- | --- | --- |
| DB rolls back, broker received event | Consumers observe a business event never committed | Do not treat pre-DB publishing as a safe protocol |
| DB commits, process dies before publish | Event lost unless publish intent was persisted | Do not rely solely on an in-request publish call |
| Broker receives, response drops | Publisher does not know whether send succeeded | Do not infer from timeout that the broker never received it |
| Broker ACKs, DB not marked sent | After restart, same event may be re-published | Do not assume every event appears only once |
| Consumer updates DB then dies before broker ACK | Broker may redeliver the same message | Do not apply the same business effect a second time |

**Outbox + idempotency** is not a two-phase distributed transaction (2PC). Instead, it coordinates **over time** with potentially repeated delivery, trading immediate atomicity for state tracking and recoverability.

## 2. How Does the Transactional Outbox Pattern Work?

The minimal flow comprises two independent DB transactions and one network operation:

```text
              Order confirmation request
                       |
                       v
       +-----------------------------------+
       | TX1: PostgreSQL                   |
       |   UPDATE orders                   |
       |   INSERT outbox_events            |
       |   COMMIT                          |
       +-----------------------------------+
                       |
                       v
              Durable outbox row
                       |
                 Poller / CDC
                       |
          [short claim work unit]
                       |
              Return DB connection
                       |
                       v
              Publish to broker
                       |
                Broker confirms
                       |
                       v
         [TX2: mark SENT in DB]
                       |
                       v
               Consumer receives
                       |
          Dedupe and update DB
                       |
                 ACK message
```

Key invariants:

- **Source DB atomicity:** state change and outbox row commit or roll back together. One cannot commit while the other does not within the same transaction.
- **Publisher never holds TX1:** broker calls occur post-commit, typically in background workers, without holding business transaction connections/locks.
- **Stable event identity:** each event carries an `event_id` unchanged across all republish attempts.
- **Duplicate sends permitted:** publishers may resend when uncertain whether the broker received it; consumers must be idempotent.
- **ACK only after durable outcome:** mark `SENT` only after the broker/producer protocol confirms storage or acceptance at the chosen durability level; buffering in client memory is not sent.

In a typical outbox design, the goal is **at-least-once delivery** provided components stay recoverable, outbox data is not lost, and retries operate properly. It **does not automatically provide end-to-end exactly-once** across database, broker, and all consumers.

## 3. Schema Design: Business State, Request Receipts, and Outbox

Examples throughout use **PostgreSQL** and Java 17+. An order-confirmation request carries a UUID `request_id` generated by the caller **once and preserved across retries**; in this example each request emits one event reusing that UUID as `event_id`.

```sql
CREATE TABLE orders (
    order_id     BIGINT PRIMARY KEY,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('PENDING', 'CONFIRMED', 'CANCELLED')),
    version      BIGINT NOT NULL DEFAULT 0,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Prevents re-executing the same business request.
CREATE TABLE command_receipts (
    request_id   UUID PRIMARY KEY,
    order_id     BIGINT NOT NULL REFERENCES orders(order_id),
    action       VARCHAR(40) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Event queue co-located in the same transactional database as orders.
CREATE TABLE outbox_events (
    event_id        UUID PRIMARY KEY,
    aggregate_id    BIGINT NOT NULL,
    aggregate_ver   BIGINT NOT NULL,
    event_type      VARCHAR(80) NOT NULL,
    payload         JSONB NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'IN_PROGRESS', 'SENT', 'FAILED')),
    attempts        INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    claim_token     UUID,
    lease_until     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at         TIMESTAMPTZ
);

CREATE INDEX outbox_pending_idx
    ON outbox_events(status, next_attempt_at, created_at)
    WHERE status IN ('PENDING', 'IN_PROGRESS');
```

An outbox row must contain enough context for consumers to understand the event hours or days later: `event_id`, event type, aggregate ID, version, and payload per **schema contract**. Add `schema_version`, correlation/causation IDs, tenant IDs, or trace metadata as required.

Design notes:

1. **Never use the outbox as the sole store of business data.** `orders` holds business state; the outbox records **message delivery intent** committed alongside that state.
2. **Do not confuse outbox with the engine's WAL.** WAL serves internal DB crash recovery/replication; outbox holds schema-bound business events for consumers or integration commands. **CDC** can read the outbox from DB logs without polling.
3. **Keep unnecessary secrets out of payloads.** Events can be broadcast, logged, or retained long-term; apply access controls and mask/encrypt sensitive fields per policy.
4. **Plan data cleanup.** Outbox tables grow with traffic; once delivery is confirmed and audit retention expires, archive/partition/purge safely. Never delete rows still pending or whose broker delivery is unknown.

## 4. Writing Changes and Events in One JDBC Transaction

The confirmation service must ensure together: (a) the order is still `PENDING`, (b) only the first valid request executes, and (c) an outbox row is created if the update succeeded.

Conceptual transaction SQL:

```sql
BEGIN;

INSERT INTO command_receipts(request_id, order_id, action)
VALUES (:request_id, :order_id, 'CONFIRM_ORDER')
ON CONFLICT (request_id) DO NOTHING;
-- If 0 rows inserted, verify prior receipt and do not re-execute.

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id AND status = 'PENDING'
RETURNING version;
-- If no row returned, roll back and report business rejection.

INSERT INTO outbox_events(
    event_id, aggregate_id, aggregate_ver, event_type, payload)
VALUES (:request_id, :order_id, :version, 'ORDER_CONFIRMED', :payload);

COMMIT;
```

This is **SQL pseudocode** using `:name` placeholders for clarity. Plain JDBC uses `?` or library parameter binding. Do not run `:request_id` verbatim in a PostgreSQL console lacking named-parameter support.

### 4.1. Java/JDBC Example

The code below shows a service managing its own transaction via `DataSource`. In Spring models where the caller holds a transaction manager, delegate commit/rollback to that manager rather than nesting manual transactions.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class ConfirmOrderService {
    public enum Result { APPLIED, ALREADY_APPLIED, NOT_ALLOWED }

    private final DataSource dataSource;

    public ConfirmOrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Result confirm(long orderId, UUID requestId) throws SQLException {
        if (requestId == null) {
            throw new IllegalArgumentException("requestId is required");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                if (!claimRequest(c, orderId, requestId)) {
                    verifySameRequest(c, orderId, requestId);
                    c.rollback(); // no new changes
                    return Result.ALREADY_APPLIED;
                }

                Long newVersion = confirmPendingOrder(c, orderId);
                if (newVersion == null) {
                    c.rollback();
                    return Result.NOT_ALLOWED;
                }

                insertOutbox(c, orderId, requestId, newVersion);
                c.commit();
                return Result.APPLIED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static boolean claimRequest(
            Connection c, long orderId, UUID requestId) throws SQLException {
        String sql = """
            INSERT INTO command_receipts(request_id, order_id, action)
            VALUES (?, ?, 'CONFIRM_ORDER')
            ON CONFLICT (request_id) DO NOTHING
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, requestId);
            ps.setLong(2, orderId);
            return ps.executeUpdate() == 1;
        }
    }

    private static void verifySameRequest(
            Connection c, long orderId, UUID requestId) throws SQLException {
        String sql = """
            SELECT order_id, action
            FROM command_receipts WHERE request_id = ?
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, requestId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()
                        || rs.getLong("order_id") != orderId
                        || !"CONFIRM_ORDER".equals(rs.getString("action"))) {
                    throw new IllegalArgumentException(
                            "requestId already used with different parameters");
                }
            }
        }
    }

    private static Long confirmPendingOrder(
            Connection c, long orderId) throws SQLException {
        String sql = """
            UPDATE orders
            SET status = 'CONFIRMED',
                version = version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE order_id = ? AND status = 'PENDING'
            RETURNING version
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getLong(1) : null;
            }
        }
    }

    private static void insertOutbox(Connection c, long orderId,
                                     UUID requestId, long version)
            throws SQLException {
        String sql = """
            INSERT INTO outbox_events(
                event_id, aggregate_id, aggregate_ver, event_type, payload)
            VALUES (?, ?, ?, 'ORDER_CONFIRMED',
                    jsonb_build_object(
                        'orderId', ?::bigint,
                        'status', 'CONFIRMED',
                        'version', ?::bigint))
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, requestId);
            ps.setLong(2, orderId);
            ps.setLong(3, version);
            ps.setLong(4, orderId);
            ps.setLong(5, version);
            ps.executeUpdate();
        }
    }
}
```

**Meaning of each step:**

- `requestId` is generated **once** by the client/application per business intent; never mint a new UUID on retries. If two requests with the same ID race concurrently, the unique constraint on `command_receipts.request_id` arbitrates. Once committed, subsequent calls with the same ID skip re-updating the order.
- If `UPDATE ... WHERE status='PENDING'` affects zero rows, the transaction rolls back including the newly inserted receipt; no phantom event is written. Business rejections like "order already canceled" are not errors to retry blindly.
- After successful `COMMIT`, the application knows both order status and outbox row committed **under the configured DB durability contract**. It does not mean the broker received the message yet.
- If `commit()` throws due to a lost connection, **never infer the transaction definitely rolled back**. Retrying with the *same* request ID detects whether the prior transaction committed; reconcile on a consistent data source rather than trusting a lagging read replica.
- Reusing `event_id = request_id` works only because here **each command emits one event**. If a command emits multiple events, each needs its own deterministic ID or must be stored alongside the receipt in the transaction.

For brevity, this example omits authorization, tenant isolation, API validation, timeouts, backoff, exception mapping, and external logic. Configure the connection pool to restore clean `autoCommit` state upon borrow/return. Also bound the outer `confirm` call with deadlines; `requestId` prevents re-execution but does not guarantee external integrations never repeat.

## 5. Publisher: Claim Fast, Publish Outside Transaction, ACK After Broker

A worker can poll `outbox_events`. When multiple workers run concurrently, two workers **must never** pick the same pending row without safe claiming. PostgreSQL supports `FOR UPDATE SKIP LOCKED` so workers skip locked rows; keep claim transactions **short**.

### 5.1. Time-Bounded Claims (Leases) and Tokens

```sql
WITH candidate AS (
    SELECT event_id
    FROM outbox_events
    WHERE (status = 'PENDING'
           AND next_attempt_at <= CURRENT_TIMESTAMP)
       OR (status = 'IN_PROGRESS'
           AND lease_until < CURRENT_TIMESTAMP)
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE outbox_events AS o
SET status      = 'IN_PROGRESS',
    attempts    = attempts + 1,
    claim_token = :new_claim_token,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '30 seconds'
FROM candidate
WHERE o.event_id = candidate.event_id
RETURNING o.event_id, o.event_type, o.payload, o.claim_token;
```

Meaning:

- The worker claims one row and commits **before sending**.
- If a worker dies after claiming, `IN_PROGRESS` rows become claimable again once `lease_until` expires.
- Each claim issues a **fresh token** so a stalled old worker cannot mark `SENT` after ownership moved to a new worker.
- `SKIP LOCKED` works well for multi-worker queues, yet **does not guarantee events for the same aggregate publish in order**. Add ordering guards if order matters.

Once the broker ACKs at the required durability level, the worker marks sent:

```sql
UPDATE outbox_events
SET status = 'SENT',
    sent_at = CURRENT_TIMESTAMP,
    claim_token = NULL,
    lease_until = NULL
WHERE event_id = :event_id
  AND status = 'IN_PROGRESS'
  AND claim_token = :claim_token;
```

If this `UPDATE` affects **0 rows**, the old worker no longer owns the record or its status changed; never force an update with `WHERE event_id = ?` alone. If the broker received the message yet the DB fails marking `SENT`, the event will be re-sent: that is why consumers must be idempotent.

### 5.2. Java/JDBC Worker Example

The code below deliberately separates connection usage from broker calls. `BrokerPublisher` implies "returns only after the broker confirms per configured policy"; a fire-and-forget publish API violates this contract.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import java.util.UUID;

public final class OutboxPublisher {
    public interface BrokerPublisher {
        void publish(UUID eventId, String eventType, String payload)
                throws Exception;
    }

    public record ClaimedEvent(
            UUID eventId, String eventType, String payload,
            UUID claimToken) {}

    private final DataSource dataSource;
    private final BrokerPublisher broker;

    public OutboxPublisher(DataSource dataSource, BrokerPublisher broker) {
        this.dataSource = dataSource;
        this.broker = broker;
    }

    public void runOne() throws Exception {
        Optional<ClaimedEvent> next = claimOne();
        if (next.isEmpty()) {
            return;
        }
        ClaimedEvent event = next.get();

        // Never hold a Connection/DB transaction while calling the broker.
        // Pass the same eventId on every resend so consumers can deduplicate.
        broker.publish(event.eventId(), event.eventType(), event.payload());

        // Broker ACKed: open a new connection to record status.
        markSent(event.eventId(), event.claimToken());
    }

    private Optional<ClaimedEvent> claimOne() throws SQLException {
        UUID token = UUID.randomUUID();
        String sql = """
            WITH candidate AS (
                SELECT event_id FROM outbox_events
                WHERE (status = 'PENDING'
                       AND next_attempt_at <= CURRENT_TIMESTAMP)
                   OR (status = 'IN_PROGRESS'
                       AND lease_until < CURRENT_TIMESTAMP)
                ORDER BY created_at, event_id
                FOR UPDATE SKIP LOCKED LIMIT 1
            )
            UPDATE outbox_events o
            SET status='IN_PROGRESS',
                attempts=attempts+1,
                claim_token=?,
                lease_until=CURRENT_TIMESTAMP + INTERVAL '30 seconds'
            FROM candidate
            WHERE o.event_id = candidate.event_id
            RETURNING o.event_id, o.event_type, o.payload::text
            """;

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                Optional<ClaimedEvent> claimed;
                try (PreparedStatement ps = c.prepareStatement(sql)) {
                    ps.setObject(1, token);
                    try (ResultSet rs = ps.executeQuery()) {
                        claimed = rs.next()
                                ? Optional.of(new ClaimedEvent(
                                    rs.getObject(1, UUID.class),
                                    rs.getString(2),
                                    rs.getString(3),
                                    token))
                                : Optional.empty();
                    }
                }
                c.commit();
                return claimed;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private void markSent(UUID eventId, UUID claimToken)
            throws SQLException {
        String sql = """
            UPDATE outbox_events
            SET status='SENT',
                sent_at=CURRENT_TIMESTAMP,
                claim_token=NULL,
                lease_until=NULL
            WHERE event_id=? AND status='IN_PROGRESS'
              AND claim_token=?
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, eventId);
            ps.setObject(2, claimToken);
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Lost claim ownership or event changed state");
            }
        }
    }
}
```

**This is a learning skeleton**, not a complete production worker:

- If publishing throws or times out, `runOne()` throws and the row stays `IN_PROGRESS` until the lease expires. Production code should log errors, apply **backoff**, cap `attempts`, and transition to `FAILED` or dead-letter for *poison events*. Relying solely on fixed lease expiry can retry failing events too aggressively.
- If publishing takes **over 30 seconds**, the lease can expire mid-send. Another worker may claim and send the same event. Tune leases above max timeouts, renew leases conditionally, or tolerate duplicates via idempotency. Never hold a DB transaction open to "wait out the publish."
- Crashing between broker receipt and `markSent()` causes re-delivery as **expected behavior**; never "fix" this by marking `SENT` before broker ACK.
- `claimOne()` and `markSent()` illustrate transaction boundaries. If connectivity drops right at claim or `SENT` commit, the outcome can be ambiguous; dispatchers must recover via state/leases rather than assuming "unwritten."
- To scale throughput, claim bounded batches while managing memory, leases, partitions, and backpressure; never hold thousands of connections waiting on the broker.

## 6. Idempotent Consumers: One Event May Arrive Multiple Times

A producer outbox aims **never to drop a committed message-publish intent**, yet the producer cannot always distinguish "broker never got the message" from "broker got it, response lost." Therefore **receivers must treat redelivery as normal**.

Business definition of idempotency: processing the same `event_id` multiple times yields **a final effect equivalent to processing it once**. Do not confuse this with "HTTP handler didn't throw" or "SQL can run twice."

Wrong example:

```sql
-- CREDIT_100 delivered twice -> credited twice.
UPDATE wallets
SET balance = balance + 100
WHERE wallet_id = 42;
```

A consumer can use an **inbox/deduplication table** keyed uniquely on `(consumer_name, event_id)`, wrapping both *processed marker* and *local DB mutation* in **the same transaction**:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

-- Read model storing latest status by version of an order.
CREATE TABLE order_status_view (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL
);
```

Processing protocol:

```text
Receive event E (stable ID)
    |
    v
BEGIN transaction on consumer DB
    |
    +-- INSERT processed_events(consumer, event_id)
    |   ON CONFLICT DO NOTHING
    |
    +-- If already existed: skip re-applying business change
    |
    +-- If first time: apply change to local DB
    |
COMMIT
    |
    v
ACK broker
```

If the consumer dies **after DB commit and before broker ACK**, the broker redelivers E; the next run sees the unique key exists and skips re-applying side effects. If it dies **before DB commit**, both marker and update roll back so the next delivery processes it. This is the core invariant: **the marker and local effects share one transaction**.

### 6.1. Version-Guarded Projection Update SQL

For `ORDER_CONFIRMED` events carrying **full state** and aggregate `version`, combine the dedup table with a version-checked UPSERT:

```sql
-- Executed inside a transaction after inserting processed_events
-- and confirming this event is new.
INSERT INTO order_status_view(order_id, status, version)
VALUES (:order_id, 'CONFIRMED', :version)
ON CONFLICT (order_id) DO UPDATE
SET status = EXCLUDED.status,
    version = EXCLUDED.version
WHERE order_status_view.version < EXCLUDED.version;
```

Suppose version `7` arrives before version `6`: the table keeps `7`. This works for **events containing full replacement state**. If events are additions/subtractions, every delta must apply in proper order/protocol; **never** arbitrarily drop an older delta merely because a higher version arrived.

Java/JDBC example applying an event projection inside a local transaction with a fixed `consumerName`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class IdempotentProjectionHandler {
    private final DataSource dataSource;

    public IdempotentProjectionHandler(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void onOrderConfirmed(
            UUID eventId, long orderId, long version) throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                String marker = """
                    INSERT INTO processed_events(consumer_name, event_id)
                    VALUES ('order-status-view', ?)
                    ON CONFLICT DO NOTHING
                    """;
                int inserted;
                try (PreparedStatement ps = c.prepareStatement(marker)) {
                    ps.setObject(1, eventId);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 1) {
                    String sql = """
                        INSERT INTO order_status_view(order_id, status, version)
                        VALUES (?, 'CONFIRMED', ?)
                        ON CONFLICT (order_id) DO UPDATE
                        SET status=EXCLUDED.status, version=EXCLUDED.version
                        WHERE order_status_view.version < EXCLUDED.version
                        """;
                    try (PreparedStatement ps = c.prepareStatement(sql)) {
                        ps.setLong(1, orderId);
                        ps.setLong(2, version);
                        ps.executeUpdate();
                    }
                }
                c.commit(); // ACK broker ONLY AFTER commit succeeds.
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

This snippet assumes the message adapter already **authenticated the source**, validated payload/schema, parsed `event_id`, `order_id`, and `version`, and then invoked the handler. The broker adapter ACKs only when `onOrderConfirmed` finishes cleanly; on SQL error or ambiguous commit, withhold ACK for redelivery. Keep consumer names stable: renaming without migrating markers causes old events to reprocess.

If the consumer performs **external side effects** like sending SMS or charging payments, a DB marker **does not create atomicity** with that external system. Pair it with a consumer-side outbox, external provider idempotency keys, or reconciliation/compensation workflows.

## 7. Distinguishing Three Layers of Idempotency

| Scope | Identifier | What it guarantees | Pitfalls |
| --- | --- | --- | --- |
| **Request idempotency** | `request_id` per command | Client retries do not repeat business changes for the same request | Must verify parameters match for the same key; handle commit-unknown |
| **Publisher deduplication** | `event_id`/producer sequence per broker features | Can limit duplicate message storage within a configured scope | Does not prove consumers processed or haven't processed it |
| **Consumer idempotency** | `(consumer_name, event_id)` or business key | Repeated deliveries do not repeat local effects | Marker and effect must share a transaction; does not protect external side effects |

These three layers **complement**, never replace, one another. A broker with producer idempotence can still redeliver to a consumer after the consumer crashes; an idempotent consumer cannot rescue a **publisher that forgot to emit an event** never durably saved.

In financial flows, one unique operation ID often flows across commands, ledger entries, outbox rows, and downstream idempotency keys. Never reuse the same ID string across distinct event types without proper type/namespace scoping.

## 8. Event Ordering and Transaction Boundaries

Outbox guarantees **rows are written atomically with the source transaction**, not delivery order to consumers when multiple publishers, partitions, or retries exist. For example:

```text
Order 42:
  event E1: version 3, status CONFIRMED
  event E2: version 4, status CANCELLED

Worker A claims E1 and publishes slowly.
Worker B claims E2 and publishes immediately.
Consumer may see E2 before E1.
```

If consumers build read models from **full-state snapshots**, higher-version guards (like `order_status_view`) protect against late old events. If consumers apply **non-commutative deltas**, reordering corrupts state; partition/serialize processing by aggregate key, check sequence/`expectedVersion`, and park events on gaps.

Strategies:

- Attach `aggregate_id` and `aggregate_ver` to events, and use aggregate-based broker partition keys.
- For a given aggregate, allow only one publisher/worker to emit in version order or preserve ordering in outbox reads. `ORDER BY created_at` alone **is insufficient** when multiple workers claim and publish concurrently.
- On consumers, apply events only when valid by version/state sequence and checkpoint appropriately.
- Design safe *replays*: old messages must never revert newer states or double-count money.

**Cross-service workflows are no longer one JDBC transaction.** Each service owns its DB; outbox conveys committed intent, not atomic cross-DB rollback. Long workflows use sagas/state machines, idempotent commands, and compensations. Compensation differs from rollback: issuing a refund is a new business action requiring auditing.

## 9. Recovery by Failure Scenario

| Incident | Possible state | Safe strategy |
| --- | --- | --- |
| Error before source transaction commits | Neither `orders` nor outbox committed | Roll back; retry only when error class and business invariants allow |
| Source DB commits, then app crashes | Outbox row stays `PENDING` | Worker picks up after restart |
| Worker claims, then dies | Row `IN_PROGRESS` with bounded lease | Re-claim after lease expires; handle possible duplicates |
| Broker received, worker misses ACK | Unsure if publish succeeded | Republish with same `event_id`; consumer deduplicates |
| Broker ACKs, worker dies before `SENT` | Row still unsent | Another worker resends; never drop the row |
| Old worker finishes after new worker claims lease | Both may publish | Claim token stops old worker from overwriting claim; consumer idempotent |
| Consumer commits DB, drops before broker ACK | Broker redelivers | Dedup marker blocks repeated local effects |
| Poison event always fails | Row retries repeatedly | Bounded retries, backoff, `FAILED`/dead-letter status, alert and repair |
| Reading lagging replica when reconciling request | Misses just-committed receipt | Reconcile on sufficiently consistent source; never infer failure from replica lag |

Clarify **acceptance milestones**: broker ACK semantics depend on producer, replication, and durability settings. If a broker only buffers in memory and loses messages on restart, outbox rows already marked `SENT` will not auto-republish. Configure producers/brokers to required durability and test failovers in staging.

## 10. Operations: Keeping the Outbox from Becoming a "Dumping Ground"

Reliable deployments need at least:

1. **Backlog visibility:** counts of `PENDING`, expired `IN_PROGRESS`, `FAILED`, oldest unsent event age, DB-commit-to-broker-ACK latency (end-to-end lag), and retry rates.
2. **Alerts and manual remediation:** unprocessable events need root causes, severity, data-fix/replay procedures, and audits; never silently delete or skip.
3. **Backpressure and worker limits:** cap concurrent messages, connection pools, broker timeouts, retry budgets, and batch sizes.
4. **Retention and history cleanup:** partition or archive `SENT` rows past audit retention; purging processed records must preserve required reconciliation windows.
5. **Event schema evolution:** version event contracts and keep consumers backward-compatible; never mutate payloads of already-emitted events without migration plans.
6. **Least privilege:** publishers only read/update needed outbox fields; consumers have minimal rights; scrub sensitive data from payloads/logs/traces.
7. **Crash/failover testing:** intentionally kill processes after DB commit, after publish, before ACK/marking `SENT`, mid-consumer transaction, and on lease expiry; verify zero lost intents and zero doubled effects.

Avoid assuming "we have an outbox so we don't need backups." If the whole DB is lost before workers emit events, unpublished outbox rows can vanish alongside source data depending on durability/backups. Configure WAL/replication, backup/restore, and matching RPO/RTO. If restoring a DB from an earlier point in time, reconcile events already published before restore whose outbox rows reverted to pending.

A key performance question is whether **cleaning `SENT` rows causes bloat/locks and slows polling**. Measure cleanup frequency, partial indexes on pending rows, transaction durations, and vacuum behavior on PostgreSQL or the target engine.

## 11. Practice Exercises

### Exercise 1: Identify the Failure Window

Code runs `updateOrder(); commit(); broker.publish();`. The process crashes between `commit()` and `publish()`. Why can the event be lost?

**Answer:** no durable record saved "event needs publishing" upon DB commit. Put `INSERT outbox_events` inside the transaction with `UPDATE orders`, letting a worker publish afterward.

### Exercise 2: Broker Receives a Duplicate

A publisher sends E1 and the broker ACKs, yet the app dies before marking the outbox row `SENT`. E1 is sent again after restart. Does this violate the outbox model?

**Answer:** no; standard outbox provides **at-least-once** delivery, so duplicates are expected. Consumers use a unique `(consumer_name, event_id)` marker and persist it in the same transaction as local changes.

### Exercise 3: Sending SMS Inside a Consumer Transaction

A consumer inserts `processed_events`, sends an SMS over HTTP, and then commits. HTTP succeeds, then commit fails. Reprocessing sends the SMS a second time. Was the inbox marker sufficient?

**Answer:** no. SMS sits outside the DB transaction; put SMS intent into a local outbox, use provider idempotent request IDs if supported, or design reconciliation/compensation. Never hold DB transactions open across HTTP calls.

### Exercise 4: Out-of-Order Events

Read model receives version 9 and then version 8 for the same order. Events contain **full final state**, not deltas. Should version 8 be applied?

**Answer:** no. Enforce `incoming_version > stored_version` so only newer versions overwrite. If events are additive/subtractive deltas, enforce full ordering policies rather than dropping deltas arbitrarily.

### Exercise 5: Retried Request

A client confirms an order with `request_id=R1`. The server commits, yet the response drops. The client resends R1 with the same order ID. What goes wrong if the server mints a new event UUID every time?

**Answer:** it can emit duplicate events/effects. The service must check the receipt for R1 and return the prior outcome (or reconcile if commit status was uncertain), never creating a new change. If R1 arrives with a different order ID, reject as a conflict rather than treating them as identical.

### Outbox and Idempotency Design Checklist

- Do business changes and outbox inserts share **the same transaction and source DB**?
- Are `event_id`s stable, request IDs used for retries, and mismatched parameters rejected for reused keys?
- Do publishers send **only post-commit**, waiting for durable broker ACKs before marking `SENT`?
- Do claims use leases/tokens, worker caps, backoff, and poison-event handling?
- Do consumers persist dedup markers and **local DB** effects in one transaction, ACKing the broker post-commit?
- Are **external-to-DB** effects (email/SMS/payment) handled via separate workflows/idempotency?
- Are version ordering, late events, redeliveries, and replays explicitly governed?
- Have outbox lag/failed counts, crash tests at every milestone, backups/restores, and payload data protection been verified?

**Conclusion:** Transactional outbox turns **business changes and event-publish intent** into one durable commit unit inside the source database. Workers decouple broker publishing from business transactions; idempotent consumers prevent redelivered events from repeating local effects. Reliable coordination comes from designing **stable identities, transaction boundaries, accurate ACK points, bounded retries, deduplication, event ordering, and failure recovery**—never from assuming messages are delivered only once.
