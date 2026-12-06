# Combining Business Updates and Processed Markers in One Transaction

## 1. Why Does One RabbitMQ Delivery Not Equal One Business Update?

Suppose the `order-payment-projector` service receives a `PaymentRecorded` event via RabbitMQ. Upon receiving the message, the consumer updates an order from `UNPAID` to `PAID`, increments `paid_transition_count`, and then sends an acknowledgement (ACK) back to the broker. Even when using a **durable queue**, publisher confirms, and manual consumer ACKs, the system can still encounter this scenario:

```text
RabbitMQ delivers evt-pay-501
  → Consumer writes to DB: ORD-501 transitions to PAID
  → Database COMMIT succeeds
  → Consumer dies right before RabbitMQ receives basic.ack
  → RabbitMQ redelivers evt-pay-501
  → New consumer risks applying the side effect a second time
```

RabbitMQ does not participate in an atomic transaction with PostgreSQL. Publisher confirms verify that the broker handled the **publish**, consumer acknowledgement verifies that a **delivery** was processed by the consumer, and database commit represents the **business** state. These three boundaries are independent.

The core technique in this lesson is the **transactional inbox (or processed-message table)**: within a **single database transaction**, the application:

1. Records a marker that `eventId` has been processed using a **unique constraint**.
2. Applies the corresponding business data changes.
3. **COMMITs both together**, or **ROLLBACKs both together** on error.
4. Sends the consumer ACK only after the commit succeeds.

If the message is redelivered, the processed marker lets the consumer identify the duplicate and **skip re-applying the business effect**. This makes it possible for the **business effect to apply once within the designed database/invariant scope**, even though RabbitMQ may deliver the message multiple times.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish delivery acknowledgement, transaction commit, and business idempotency.
- Explain why writing a marker before or after a business update **in two separate transactions** leaves failure windows.
- Design an inbox table with a unique key scoped by consumer, tenant, and event, verifying fingerprints to avoid hiding data conflicts.
- Write an atomic PostgreSQL transaction using `INSERT ... ON CONFLICT DO NOTHING`, conditional `UPDATE`, and `COMMIT/ROLLBACK`.
- Implement a consumer using Java JDBC + RabbitMQ Java Client or Spring AMQP + `@Transactional`.
- Verify duplicate deliveries, crashes before/after commit, and two consumers running concurrently.
- Understand the boundaries of this transaction with payment providers, emails, outbound broker publishes, retries/DLX, quorum queues, and ordering.

This lesson belongs to the **Business Consistency** chapter of the **RabbitMQ** module: building asynchronous messaging flows with exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, load limiting, and security.

## 2. Which Changes Must a Single Transaction Cover?

### 2.1. Defining the invariant to protect

For example, an event with these fields:

```json
{
  "eventId": "evt-pay-501",
  "tenantId": "tenant-a",
  "orderId": "ORD-501",
  "paymentOperationId": "payop-501",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Goals:

- No matter how many times the same `eventId` arrives, it produces only **one** `UNPAID → PAID` transition in the database.
- Two events with different `eventId` values but the same `paymentOperationId` also do not apply the **same operation twice**.
- If an event is missing fields, has the wrong tenant, wrong amount/currency, missing order, or the order is not in the expected state, **do not** commit a "processed successfully" marker.
- If the database transaction rolls back, subsequent deliveries can retry from the beginning without being blocked by an erroneously committed inbox record.
- For a valid duplicate, the consumer may ACK the new delivery **after verifying** the inbox/business operation markers without altering business state.

### 2.2. The right processing path

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ queue
    participant C as Java/Spring consumer
    participant DB as PostgreSQL
    R->>C: basic.deliver(eventId)
    C->>DB: BEGIN
    C->>DB: INSERT inbox + unique key
    DB-->>C: New INSERT or CONFLICT
    alt Valid new event
        C->>DB: Conditional business UPDATE
        DB-->>C: One row updated
        C->>DB: COMMIT both inbox and UPDATE
    else Valid duplicate
        C->>DB: Verify stored identity/fingerprint
        C->>DB: COMMIT read-only/no-op transaction
    else Error or invariant violation
        C->>DB: ROLLBACK
        Note over C: Do not ACK as success
    end
    opt Only when processing completed safely
        C-->>R: basic.ack(deliveryTag)
    end
```

**Database atomicity does not mean RabbitMQ and the database form a distributed transaction.** The gap between `COMMIT` and `basic.ack` still exists; message redelivery is precisely why an inbox is needed.

### 2.3. Transaction scope

| Operation | Inside the same PostgreSQL transaction? | Meaning |
|---|---|---|
| `INSERT processed_events` | Yes | Dedupe marker is persisted atomically with state |
| `UPDATE orders` | Yes | Business state changes or rolls back together |
| `INSERT payment_applications` | Yes | Protects a single payment operation even if event ID changes |
| `INSERT outbox_events` if forwarding events | Yes | Prepares downstream events so they are not lost after commit |
| `channel.basicAck` | **No** | ACK sent to RabbitMQ after commit |
| `RabbitTemplate.convertAndSend` | **Not automatically** | Publishing to the broker is outside the PostgreSQL transaction |
| HTTP `capturePayment` | **No** | External side effect outside DB; requires separate idempotency/reconciliation |

"Same transaction" requires the database steps to actually share **the same connection/transaction manager and a single transactional data source**. Two tables in two separate databases or managed by two different transaction managers are not atomic just because Java calls them from the same method.

## 3. Three Wrong Approaches and Their Failure Windows

### 3.1. Wrong: committing the success marker before running business logic

```text
TX 1: INSERT processed_events(evt-501) → COMMIT
                 ↓
       Consumer process crashes
                 ↓
TX 2: UPDATE orders SET status='PAID'  (not yet run)
                 ↓
       RabbitMQ redelivers
                 ↓
       Inbox already has evt-501 → skips UPDATE
```

Result: the message is **marked as processed even though the business effect never happened**. This is **lost work** despite having consumer deduplication.

### 3.2. Wrong: updating business state first, then writing the inbox in another transaction

```text
TX 1: UPDATE orders → COMMIT
                 ↓
       Consumer crashes
                 ↓
TX 2: INSERT processed_events(evt-501) (not yet run)
                 ↓
       RabbitMQ redelivers
                 ↓
       No inbox entry found → UPDATE runs a second time
```

Result: the business effect can **repeat**, such as deducting inventory twice or crediting money/reward points twice. A strict conditional state transition on `UPDATE` may block some repeats, but that is an **extra business invariant**, not proof that splitting transactions is safe.

### 3.3. Wrong: ACKing before transaction commit

```java
// ANTI-PATTERN: INTENTIONALLY WRONG.
channel.basicAck(deliveryTag, false);
businessService.updateDatabase();
```

If the broker processes the ACK and the process crashes before the database commits, the broker can remove the delivery from the queue; **there is no automatic redelivery** to recover the missing effect.

### 3.4. Right: one DB transaction, ACK after commit

```text
BEGIN
  INSERT inbox(evt-501)
  UPDATE business state
COMMIT
basic.ack
```

- Crash **before commit**: database rolls back both inbox and business UPDATE; RabbitMQ can redeliver → retry applies cleanly.
- Crash **after commit, before ACK**: database already holds both inbox and business UPDATE; RabbitMQ can redeliver → duplicate branch skips UPDATE.
- Lost ACK or closed connection: unknown whether the broker received the ACK; the inbox makes either outcome safe for DB business effects.

This technique is commonly known as **idempotent consumer / transactional inbox**. It relies on **database atomicity + uniqueness**, not on RabbitMQ eliminating duplicates.

## 4. Designing Deduplication Keys and the Event Contract

### 4.1. Do not use delivery tag as an event ID

| Value | Scope and role | Suitable as a business dedup key? |
|---|---|---|
| `eventId` in event payload | Stable identifier generated by producer | **Yes**, with a clear uniqueness contract |
| AMQP `BasicProperties.messageId` | Metadata set by publisher | Usable if the contract guarantees it is **stable and trustworthy** |
| `paymentOperationId` | Business payment intent | **Yes** for the business operation, especially if event IDs vary |
| RabbitMQ delivery tag | Identifier for a **delivery on a channel** | **No**, changes on redelivery or different channels |
| Publisher confirm sequence | Identifies one publish attempt on a publisher channel | **No**, does not represent a business event |
| `redelivered` flag | Broker hint of a prior delivery | **No**, a newly published duplicate can have `redelivered=false` |
| Timestamp / arrival time | Timing metadata | **Insufficient**, clock skew and collisions |

A single event may trigger **multiple distinct side effects** across consumers: for example, `billing-projector` updates revenue while `email-notifier` sends an invoice. Thus, inbox keys typically include `consumer_name`/subscription identity; a PK on `eventId` alone would accidentally block other consumers that must process the same event.

### 4.2. Tenant scope and business operation key

If `eventId` is only unique per tenant, a key like:

```text
(tenant_id, consumer_name, event_id)
```

makes sense. When a single operation can appear under **two event IDs** due to producer mistakes, an event-ID-only inbox is insufficient; you need a **unique business-operation key** `(tenant_id, payment_operation_id)` or conditional state transitions to prevent double charges or double reservations.

Never blindly trust `tenantId` inside the JSON payload as authenticated. Consumers must rely on broker/vhost permissions, trusted event sources, schema validation, and authorization/ownership checks when applying state.

### 4.3. Detecting the same event ID with a different payload

If a consumer receives:

```json
{"eventId":"evt-501","orderId":"ORD-501","amountMinor":250000}
```

and later receives:

```json
{"eventId":"evt-501","orderId":"ORD-999","amountMinor":999999}
```

simply seeing `evt-501` in the inbox and ACKing right away can **mask conflicts or tampering**. Store a `payload_hash`/canonical business fields and compare them on duplicates:

- **Same key + same canonical payload**: valid duplicate, no side effect.
- **Same key + different canonical payload**: conflict; audit/terminal quarantine; do not treat as a successful repeat.
- **Different event ID + same business operation ID**: check the operation ledger; do not re-apply the business effect.

Hashes must be computed on a stable/canonical format: identical JSON with reordered fields or whitespace yields different byte hashes if hashed raw. Choose canonicalization defined by the event schema or store and compare **critical business fields**.

### 4.4. Processed markers must live long enough

If a DLQ is replayed after 30 days while inbox entries are purged after 24 hours, old events look brand new. Retention policies must consider:

- Maximum retry/backoff window.
- Outbox/consumer lag, manual replays, and recovery windows.
- How long a business operation could be resent.
- Audit/legal retention and sensitive data constraints.
- Invariants that remain durable even after inbox compaction.

For payments or inventory, you may need a **durable business operation ledger** outliving raw-event inbox retention. Never use `redelivered=false` to guess that dedup markers are safe to delete.

## 5. PostgreSQL DDL: Three Tables Sharing One Invariant

Consider an `OrderPaid` event **emitted after a payment source has confirmed the result**, where the consumer only updates a **PostgreSQL read model**; it does **not perform an HTTP charge**.

### 5.1. Orders table

```sql
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    expected_amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    paid_transition_count INTEGER NOT NULL DEFAULT 0,
    last_payment_operation_id TEXT,
    PRIMARY KEY (tenant_id, order_id),
    CHECK (expected_amount_minor > 0),
    CHECK (paid_transition_count >= 0),
    CHECK (payment_status IN ('UNPAID', 'PAID', 'CANCELLED'))
);
```

`paid_transition_count` is used solely to **prove** side effects do not repeat in the lab. In production, a business state machine needs valid states, an audit trail, amount/currency constraints, and separate refund/chargeback logic.

### 5.2. Processed events table (transactional inbox)

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    consumer_name TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    payment_operation_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, tenant_id, event_id)
);
```

Uniqueness is enforced via a **PostgreSQL index/constraint**, not merely `if (!cache.contains(eventId))` in Java. Two instances in two pods share the constraint to arbitrate concurrent inserts.

### 5.3. Business table preventing duplicate operation IDs

```sql
CREATE TABLE IF NOT EXISTS payment_applications (
    tenant_id TEXT NOT NULL,
    payment_operation_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    applied_event_id TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, payment_operation_id)
);
```

A `payment_operation_id` cannot be applied twice for the same tenant, even if a producer emits an event with a different `eventId` pointing to the same payment operation. On conflict, the consumer must **read back the recorded order/amount/currency** to distinguish a valid duplicate from conflicting data.

### 5.4. Preparing test records

```sql
INSERT INTO orders (
    tenant_id, order_id, payment_status,
    expected_amount_minor, currency,
    paid_transition_count
) VALUES (
    'tenant-a', 'ORD-501', 'UNPAID',
    250000, 'VND', 0
)
ON CONFLICT (tenant_id, order_id) DO NOTHING;
```

**Run only on the lab DB** and verify `orders` has one UNPAID row before testing. If the lab was run previously, do not rely on `ON CONFLICT DO NOTHING` assuming the row was reset.

### 5.5. Verification invariants after processing

```sql
SELECT tenant_id, order_id, payment_status,
       paid_transition_count, last_payment_operation_id
FROM orders
WHERE tenant_id='tenant-a' AND order_id='ORD-501';

SELECT consumer_name, tenant_id, event_id,
       payment_operation_id, processed_at
FROM processed_events
WHERE tenant_id='tenant-a'
ORDER BY processed_at;

SELECT tenant_id, payment_operation_id, order_id,
       amount_minor, currency
FROM payment_applications
WHERE tenant_id='tenant-a';
```

After processing multiple duplicate copies of the **same** event/operation, `paid_transition_count` must equal **1**, not the number of broker deliveries. If the business transaction fails, there must **never** be a committed inbox record without the corresponding order transition.

## 6. Transaction Algorithm and Outcome Branches

### 6.1. Outcomes to distinguish

| Outcome | What happened in the DB | What the consumer should do |
|---|---|---|
| `APPLIED` | New inbox row, new operation, UPDATE succeeded, all COMMITTED | ACK after commit |
| `DUPLICATE_EVENT` | Inbox already has `eventId`, fingerprint/business fields match; no UPDATE | ACK duplicate delivery |
| `DUPLICATE_OPERATION` | New event ID, but `paymentOperationId` exists with matching order/amount/currency | Commit the new event ID in inbox, ACK |
| `CONFLICT` | Same ID with different payload, wrong order/tenant/amount, or rejected state transition | ROLLBACK, classify error, route to terminal/reconcile; never fake-ACK success |
| `TRANSIENT_DB_FAILURE` | Transaction commit unconfirmed, connection/lock/timeout error | Treat outcome as uncertain; do not ACK blindly, use bounded retries and idempotency |

**Uncertain commit scenario:** PostgreSQL may have executed `COMMIT` before the response was lost on the wire to JDBC. The consumer cannot safely assume rollback. The safe action is **not to ACK as success**, allowing redelivery; the next transaction sees the inbox/operation if the prior commit succeeded, or executes if it did not.

### 6.2. Complete pseudocode

```text
handle(event):
  validate event schema + trusted tenant + signature/ownership
  BEGIN single DB transaction

  insertedInbox = INSERT processed_events(eventId, fingerprint)
                  ON CONFLICT (consumer,tenant,eventId) DO NOTHING

  if not insertedInbox:
      compare stored fingerprint, orderId, paymentOperationId
      if mismatch: ROLLBACK; raise conflict
      COMMIT
      return DUPLICATE_EVENT

  insertedOperation = INSERT payment_applications(operationId,...)
                      ON CONFLICT (tenant,operationId) DO NOTHING

  if not insertedOperation:
      compare existing operation order/amount/currency
      if mismatch: ROLLBACK; raise conflict
      COMMIT newly inserted inbox record
      return DUPLICATE_OPERATION

  updated = UPDATE orders
            SET status='PAID', count=count+1
            WHERE tenant/order match
              AND status='UNPAID'
              AND expected_amount/currency match

  if updated != 1:
      ROLLBACK entire transaction (inbox + operation)
      raise business conflict

  COMMIT entire transaction
  return APPLIED

consumer:
  result = handle(event)
  basicAck(tag,false)       # only after successful COMMIT
```

Notably, the `DUPLICATE_OPERATION` branch **may** commit a new inbox record for the second event ID without modifying the order or operation again. This only makes sense after confirming the existing business operation record matches the same intent and critical data.

### 6.3. Why INSERT before UPDATE?

`INSERT ... ON CONFLICT DO NOTHING` on a unique key achieves:

1. Arbitration of concurrent consumers with the **same event ID** via database constraint.
2. Early duplicate rejection before UPDATE.
3. Single DB transaction; if UPDATE fails, the uncommitted inbox INSERT rolls back.

Updating before inserting within the **same transaction** can still be atomic, but demands extra care with side-effect races and row locking. **Claim inbox first, apply effect second** is generally easier to prove correct, provided no separate transaction commits a `PROCESSING` marker before the effect.

### 6.4. Do not use in-memory check-then-act

```java
// ANTI-PATTERN: two processes can both observe the event is missing.
if (!localCache.contains(eventId)) {
    updateOrder();
    localCache.add(eventId);
}
```

Two consumers on two pods do not share local caches. Even with shared Redis, a `SETNX` outside the PostgreSQL transaction does not make `UPDATE orders` atomic with the dedup marker. Do not rely on distributed locks as a sole replacement; **database uniqueness, conditional updates, and transactions** are the durable guardrails within this DB scope.

## 7. Java JDBC: A Runnable Transactional Inbox

The example uses **Java 17+, PostgreSQL JDBC Driver 42.x**, and RabbitMQ Java Client 5.x in the next section. `PaymentEvent` uses a simple `|`-delimited format **for lab use only**. Production should use JSON/Avro/Protobuf with clear schema/versioning and canonicalization.

### 7.1. Event structure and input validation

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;

public final class TransactionalInboxJdbc {
    public static final String CONSUMER =
        "order-payment-projector";

    public record PaymentEvent(
        String tenantId,
        String eventId,
        String orderId,
        String paymentOperationId,
        long amountMinor,
        String currency
    ) {
        public String encode() {
            return String.join("|",
                tenantId, eventId, orderId,
                paymentOperationId,
                Long.toString(amountMinor), currency
            );
        }

        public static PaymentEvent parse(String wire) {
            String[] fields = wire.split("[|]", -1);
            if (fields.length != 6) {
                throw new IllegalArgumentException(
                    "Invalid field count in message"
                );
            }
            long amount = Long.parseLong(fields[4]);
            PaymentEvent e = new PaymentEvent(
                fields[0], fields[1], fields[2],
                fields[3], amount, fields[5]
            );
            for (String id : new String[] {
                    e.tenantId(), e.eventId(), e.orderId(),
                    e.paymentOperationId()
                }) {
                if (!id.matches("[A-Za-z0-9._:-]{1,100}")) {
                    throw new IllegalArgumentException(
                        "Invalid ID"
                    );
                }
            }
            if (e.amountMinor() <= 0 ||
                !e.currency().matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid amount/currency"
                );
            }
            return e;
        }
    }

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public static final class BusinessConflict
            extends RuntimeException {
        public BusinessConflict(String message) {
            super(message);
        }
    }

    private static String sha256(String canonical) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public Outcome applyOnce(
        String jdbcUrl,
        String dbUser,
        String dbPassword,
        PaymentEvent event
    ) throws SQLException {
        // Demo opens a connection per message with DriverManager;
        // production uses a bounded DataSource/connection pool.
        try (Connection db = DriverManager.getConnection(
                jdbcUrl, dbUser, dbPassword
             )) {
            db.setAutoCommit(false);
            try {
                Outcome outcome = inTransaction(db, event);
                db.commit(); // RabbitMQ ACK must come AFTER this line
                return outcome;
            } catch (SQLException | RuntimeException failure) {
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private Outcome inTransaction(
        Connection db, PaymentEvent e
    ) throws SQLException {
        final String hash = sha256(e.encode());

        int newInbox;
        try (PreparedStatement ps = db.prepareStatement(
                "INSERT INTO processed_events " +
                "(consumer_name, tenant_id, event_id, " +
                "order_id, payment_operation_id, payload_hash) " +
                "VALUES (?,?,?,?,?,?) " +
                "ON CONFLICT (consumer_name,tenant_id,event_id) " +
                "DO NOTHING"
             )) {
            ps.setString(1, CONSUMER);
            ps.setString(2, e.tenantId());
            ps.setString(3, e.eventId());
            ps.setString(4, e.orderId());
            ps.setString(5, e.paymentOperationId());
            ps.setString(6, hash);
            newInbox = ps.executeUpdate();
        }

        if (newInbox == 0) {
            // Inbox marker already COMMITTED from a prior attempt.
            // Must verify payload/event identity.
            try (PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id,payment_operation_id,payload_hash " +
                    "FROM processed_events " +
                    "WHERE consumer_name=? AND tenant_id=? " +
                    "AND event_id=?"
                 )) {
                ps.setString(1, CONSUMER);
                ps.setString(2, e.tenantId());
                ps.setString(3, e.eventId());
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next() ||
                        !e.orderId().equals(rs.getString(1)) ||
                        !e.paymentOperationId().equals(rs.getString(2)) ||
                        !hash.equals(rs.getString(3))) {
                        throw new BusinessConflict(
                            "Duplicate Event ID with conflicting payload"
                        );
                    }
                }
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int newOperation;
        try (PreparedStatement ps = db.prepareStatement(
                "INSERT INTO payment_applications " +
                "(tenant_id,payment_operation_id,order_id," +
                "amount_minor,currency,applied_event_id) " +
                "VALUES (?,?,?,?,?,?) " +
                "ON CONFLICT (tenant_id,payment_operation_id) " +
                "DO NOTHING"
             )) {
            ps.setString(1, e.tenantId());
            ps.setString(2, e.paymentOperationId());
            ps.setString(3, e.orderId());
            ps.setLong(4, e.amountMinor());
            ps.setString(5, e.currency());
            ps.setString(6, e.eventId());
            newOperation = ps.executeUpdate();
        }

        if (newOperation == 0) {
            try (PreparedStatement ps = db.prepareStatement(
                    "SELECT order_id,amount_minor,currency " +
                    "FROM payment_applications " +
                    "WHERE tenant_id=? AND payment_operation_id=?"
                 )) {
                ps.setString(1, e.tenantId());
                ps.setString(2, e.paymentOperationId());
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next() ||
                        !e.orderId().equals(rs.getString(1)) ||
                        e.amountMinor() != rs.getLong(2) ||
                        !e.currency().equals(rs.getString(3).trim())) {
                        throw new BusinessConflict(
                            "Duplicate Operation ID with mismatched amount/order"
                        );
                    }
                }
            }
            // Commit new inbox row for the different event ID of the same operation.
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated;
        try (PreparedStatement ps = db.prepareStatement(
                "UPDATE orders SET " +
                "payment_status='PAID', " +
                "paid_transition_count=paid_transition_count+1, " +
                "last_payment_operation_id=? " +
                "WHERE tenant_id=? AND order_id=? " +
                "AND payment_status='UNPAID' " +
                "AND expected_amount_minor=? AND currency=?"
             )) {
            ps.setString(1, e.paymentOperationId());
            ps.setString(2, e.tenantId());
            ps.setString(3, e.orderId());
            ps.setLong(4, e.amountMinor());
            ps.setString(5, e.currency());
            updated = ps.executeUpdate();
        }
        if (updated != 1) {
            // ROLLBACK discards both uncommitted inbox and operation rows.
            throw new BusinessConflict(
                "Cannot apply: invalid order/state/amount/currency"
            );
        }
        return Outcome.APPLIED;
    }
}
```

### 7.2. Analyzing the lines that must stay together

1. `db.setAutoCommit(false)`: JDBC defaults to auto-committing each statement; omit this and you **lose** atomicity between inbox and UPDATE.
2. `INSERT ... ON CONFLICT (consumer_name,tenant_id,event_id) DO NOTHING`: leverages the database unique constraint to arbitrate duplicates across processes/instances.
3. `newInbox==0`: **read and verify** fingerprint/order/operation; never ACK a reused event ID carrying a different body.
4. `payment_applications`: a business operation ID cannot apply twice, even if the producer generates two event IDs.
5. `UPDATE ... WHERE payment_status='UNPAID' AND expected_amount_minor=? AND currency=?`: conditional transition protects the business invariant rather than blindly incrementing a counter.
6. `db.commit()`: only upon successful return does the consumer send the RabbitMQ ACK.
7. `catch` and `rollback()`: **all** uncommitted inbox/operation markers are discarded on business conflicts or SQL errors.

The demo hashes the lab's **fixed-format canonical string**. When reading JSON in production, apply schema normalization/canonicalization and choose the fields that truly define identity; do not hash arbitrary whitespace/field ordering as proof that two events match.

### 7.3. Why uncommitted data from another consumer cannot fool the inbox

When two PostgreSQL transactions concurrently try to `INSERT` the same `eventId` into the unique index, the database resolves the conflict **inside the transaction/unique-constraint engine**. One transaction waits for the other to commit or roll back. Afterward:

- **Transaction A commits** inbox + UPDATE → B gets `ON CONFLICT DO NOTHING`, reads the committed row, and skips UPDATE.
- **Transaction A rolls back** → B succeeds on INSERT and executes its own UPDATE.

This is stronger than `SELECT COUNT(*)` followed by `INSERT`, because two readers can both observe `COUNT=0` before either row commits. PostgreSQL can still raise deadlocks/serialization errors on complex workloads; consumers must enforce bounded retries and idempotency rather than assuming every transaction always succeeds.

### 7.4. An intentional scope boundary

In the example code, `payment_applications` is a business ledger inside the **same PostgreSQL database**. It does **not** record real financial vouchers or execute HTTP charges. If a trusted `PaymentRecorded` event was emitted by the payment service, the consumer projection is protected. If the consumer directly calls a payment gateway, additional mechanisms from Section 12 are required; a single DB transaction cannot guarantee a remote gateway is called only once.

## 8. RabbitMQ Java Client: ACK After JDBC Has COMMITTED

The goal here is to **wire a real AMQP consumer to `TransactionalInboxJdbc.applyOnce`**. To avoid colliding with other queues, run only on a **dedicated lab RabbitMQ vhost**. Examples use RabbitMQ Java Client 5.x, Java 17+, and `org.postgresql:postgresql` JDBC Driver.

### 8.1. One exchange, one main queue, and one terminal DLQ

```text
Direct exchange : lab.inbox.events.x
Routing key     : order.paid
Main queue      : lab.inbox.order-paid.q
Dead exchange   : lab.inbox.failed.x
Terminal DLQ    : lab.inbox.failed.q
```

The main queue uses a DLX pointing to a **terminal DLQ** so schema errors or business contract violations go to an inspection queue. The example does not enable automatic retry loops for all SQL errors: when the database is temporarily down, the lab **leaves the message un-ACKed and stops the consumer** so the broker redelivers after the connection closes. Production needs error-taxonomy-based retries/backoff/quorum/DLX rather than infinite hot restarts.

### 8.2. Complete Java consumer

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public final class InboxConsumerLab {
    static final String EVENTS_X = "lab.inbox.events.x";
    static final String MAIN_Q = "lab.inbox.order-paid.q";
    static final String FAILED_X = "lab.inbox.failed.x";
    static final String FAILED_Q = "lab.inbox.failed.q";
    static final String ROUTING_KEY = "order.paid";

    static void declare(Channel channel) throws Exception {
        channel.exchangeDeclare(
            EVENTS_X, BuiltinExchangeType.DIRECT, true
        );
        channel.exchangeDeclare(
            FAILED_X, BuiltinExchangeType.DIRECT, true
        );
        channel.queueDeclare(
            MAIN_Q, true, false, false,
            Map.of(
                "x-queue-type", "classic",
                "x-dead-letter-exchange", FAILED_X,
                "x-dead-letter-routing-key", "failed"
            )
        );
        channel.queueDeclare(
            FAILED_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );
        channel.queueBind(MAIN_Q, EVENTS_X, ROUTING_KEY);
        channel.queueBind(FAILED_Q, FAILED_X, "failed");
    }

    public static void main(String[] args) throws Exception {
        String amqpUri = System.getenv("RABBITMQ_URI");
        String jdbcUrl = System.getenv("JDBC_URL");
        String dbUser = System.getenv("DB_USER");
        String dbPassword = System.getenv("DB_PASSWORD");
        if (amqpUri == null || jdbcUrl == null ||
            dbUser == null || dbPassword == null) {
            throw new IllegalStateException(
                "Missing RABBITMQ_URI or JDBC_URL/DB_USER/DB_PASSWORD"
            );
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(amqpUri);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(false); // lab only

        TransactionalInboxJdbc processor =
            new TransactionalInboxJdbc();
        AtomicReference<Exception> fatal =
            new AtomicReference<>();
        CountDownLatch stop = new CountDownLatch(1);

        try (Connection rabbit =
                 factory.newConnection("inbox-consumer-lab");
             Channel channel = rabbit.createChannel()) {
            declare(channel);
            channel.basicQos(4);
            channel.basicConsume(
                MAIN_Q,
                false, // AMQP manual consumer ACK
                (consumerTag, delivery) -> {
                    long tag =
                        delivery.getEnvelope().getDeliveryTag();
                    try {
                        String wire = new String(
                            delivery.getBody(),
                            StandardCharsets.UTF_8
                        );
                        var event =
                            TransactionalInboxJdbc
                                .PaymentEvent.parse(wire);
                        String messageId =
                            delivery.getProperties().getMessageId();
                        if (!event.eventId().equals(messageId)) {
                            throw new IllegalArgumentException(
                                "messageId differs from eventId"
                            );
                        }

                        var outcome = processor.applyOnce(
                            jdbcUrl, dbUser, dbPassword, event
                        );
                        // APPLY/DEDUP has COMMITTED in PostgreSQL.
                        // ACK must use the delivery tag on the same channel.
                        channel.basicAck(tag, false);
                        System.out.println(
                            event.eventId() + " → " + outcome
                        );
                    } catch (
                        IllegalArgumentException |
                        TransactionalInboxJdbc.BusinessConflict bad
                    ) {
                        // LAB: permanent error → terminal DLX.
                        // Production: persist reason safely,
                        // check permissions, do not log full payload.
                        System.err.println(
                            "Message conflict/invalid: " +
                            bad.getClass().getSimpleName()
                        );
                        channel.basicNack(tag, false, false);
                    } catch (SQLException dbFailure) {
                        // Possibly COMMIT UNKNOWN; DO NOT ACK.
                        // Stop lab consumer to close channel so
                        // broker redelivers once connection closes.
                        fatal.compareAndSet(null, dbFailure);
                        stop.countDown();
                    } catch (Exception unexpected) {
                        fatal.compareAndSet(null, unexpected);
                        stop.countDown();
                    }
                },
                consumerTag -> {
                    System.err.println(
                        "Consumer cancelled: " + consumerTag
                    );
                    stop.countDown();
                }
            );

            System.out.println(
                "Consuming " + MAIN_Q +
                "; terminate process to stop lab"
            );
            stop.await(); // wait for error/stop; Ctrl+C also stops process
            if (fatal.get() != null) {
                throw new IllegalStateException(
                    "DB/channel outcome needs reconciliation",
                    fatal.get()
                );
            }
        }
    }
}
```

**Safety boundaries:**

- Each delivery calls `applyOnce` and **waits for JDBC to return after `COMMIT`** before ACKing.
- On clear business conflicts (e.g., same eventId with a different payload), the code rejects without requeue into the terminal queue. Investigation/replay must verify root cause first.
- On `SQLException` or uncertain `COMMIT` outcome, the code **does not ACK**. Once the app closes the connection, the broker can requeue Unacked deliveries. The idempotent consumer handles the next attempt safely.
- The demo disables automatic connection recovery so failure windows are clearly visible; production requires a supervisor, backoff, and version-appropriate reconnect strategy.
- `basicQos(4)` caps un-ACKed deliveries per consumer; it does not spin up four concurrent transaction workers here.
- The code opens one JDBC connection per delivery for isolation and clarity; production uses a **bounded connection pool**, timeouts, metrics, and avoids holding DB transactions across external API calls.

### 8.3. Lab publisher with confirms and mandatory returns

Use a second Java process to publish three messages (two distinct `eventId`s sharing one `paymentOperationId`):

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public final class InboxPublisherLab {
    static void send(
        Channel channel,
        AtomicBoolean returned,
        TransactionalInboxJdbc.PaymentEvent event
    ) throws Exception {
        returned.set(false); // Single outstanding publish in lab
        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .messageId(event.eventId())
                .contentType("text/plain")
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            InboxConsumerLab.EVENTS_X,
            InboxConsumerLab.ROUTING_KEY,
            true, // mandatory
            properties,
            event.encode().getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        if (returned.get()) {
            throw new IllegalStateException(
                "Unroutable: " + event.eventId()
            );
        }
        System.out.println("PUBLISHED " + event.eventId());
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection conn =
                 factory.newConnection("inbox-publisher-lab");
             Channel channel = conn.createChannel()) {
            InboxConsumerLab.declare(channel);
            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean();
            channel.addReturnListener(
                r -> returned.set(true)
            );

            var e = new TransactionalInboxJdbc.PaymentEvent(
                "tenant-a", "evt-pay-501", "ORD-501",
                "payop-501", 250000L, "VND"
            );
            send(channel, returned, e);
            send(channel, returned, e); // second publish

            var sameOp = new TransactionalInboxJdbc.PaymentEvent(
                "tenant-a", "evt-pay-501-copy", "ORD-501",
                "payop-501", 250000L, "VND"
            );
            send(channel, returned, sameOp);
        }
    }
}
```

**Expected DB state after all three publishes:** one `orders` row transitioned to `PAID` with `paid_transition_count=1`, two inbox rows (`evt-pay-501` and `evt-pay-501-copy`), and one `payment_applications` row `payop-501`. RabbitMQ delivery/callback count may be three or more if redelivery occurred, yet the business transition never increments again.

### 8.4. Inbound publisher reliability

Publisher confirm ACK does not mean the consumer COMMITTED. Conversely, if a publisher loses confirm after sending, it may **retry with the same eventId**, leaving two copies on the broker. The consumer uses its transactional inbox to block duplicate side effects. When events originate from a business transaction on the producer side, use a **transactional outbox** so events are not lost between producer DB commit and publish.

For production use of the example above, add bounded publisher confirms/outbox, backoff retries, durable/quorum queues as appropriate, and avoid sharing one `AtomicBoolean` across concurrent publishes. Here each `send` waits for confirm before starting the next, keeping routing checks simple.

## 9. Spring AMQP: `@Transactional` on Service, ACK After Listener Returns

In Spring Boot/Spring AMQP, the common pattern is for a listener to **synchronously call a transactional service** that updates the database, then return normally. With **Spring container `AcknowledgeMode.AUTO`**, the ACK is typically sent **after the listener method completes without throwing**. `AUTO` here is **not** AMQP `autoAck=true` (fire-and-forget).

### 9.1. Separating the service transaction from the listener

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant L as @RabbitListener
    participant S as @Transactional service bean
    participant DB as PostgreSQL
    R->>L: Deliver PaymentRecorded
    L->>S: apply(event) via Spring proxy
    S->>DB: BEGIN + INSERT inbox
    S->>DB: INSERT operation + UPDATE orders
    S->>DB: COMMIT
    DB-->>S: Commit succeeded
    S-->>L: APPLIED / DUPLICATE
    L-->>R: Listener returns → Spring container ACK
```

Correct relationships:

- The DB transaction covers **both inbox and business UPDATE**.
- The listener invokes the service bean through the **Spring AOP proxy** so `@Transactional` actually begins and commits the transaction.
- The listener **must not swallow transaction exceptions** and return normally; if DB rollback/commit fails, let the container see the exception so it does not ACK as success.
- Consumer error configuration must prevent **hot requeueing**; choose retry/DLX routing based on transient vs. permanent errors rather than relying on `@Transactional` alone.

### 9.2. Spring JDBC transactional service example

The snippet below is **a standalone class in a Spring application with a properly configured `JdbcTemplate`, DataSource, and PostgreSQL transaction manager**. To avoid repeating the long Java JDBC code from Section 7, it reuses the lab record `TransactionalInboxJdbc.PaymentEvent` (or replace it with a real DTO/schema validation).

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringOrderPaymentService {
    private final JdbcTemplate jdbc;
    private static final String NAME = "order-payment-projector";

    public SpringOrderPaymentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static String fingerprint(String wire) {
        try {
            byte[] bytes = MessageDigest.getInstance("SHA-256")
                .digest(wire.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (Exception impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public static final class Conflict extends RuntimeException {
        public Conflict(String reason) { super(reason); }
    }

    @Transactional
    public Outcome apply(TransactionalInboxJdbc.PaymentEvent e) {
        String hash = fingerprint(e.encode());

        int inbox = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name,tenant_id,event_id,order_id," +
            "payment_operation_id,payload_hash) " +
            "VALUES (?,?,?,?,?,?) " +
            "ON CONFLICT (consumer_name,tenant_id,event_id) " +
            "DO NOTHING",
            NAME, e.tenantId(), e.eventId(), e.orderId(),
            e.paymentOperationId(), hash
        );
        if (inbox == 0) {
            var old = jdbc.queryForObject(
                "SELECT order_id,payment_operation_id,payload_hash " +
                "FROM processed_events " +
                "WHERE consumer_name=? AND tenant_id=? AND event_id=?",
                (rs, row) -> new String[] {
                    rs.getString(1), rs.getString(2), rs.getString(3)
                },
                NAME, e.tenantId(), e.eventId()
            );
            if (old == null ||
                !e.orderId().equals(old[0]) ||
                !e.paymentOperationId().equals(old[1]) ||
                !hash.equals(old[2])) {
                throw new Conflict("Duplicate Event ID, different payload");
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int operation = jdbc.update(
            "INSERT INTO payment_applications " +
            "(tenant_id,payment_operation_id,order_id," +
            "amount_minor,currency,applied_event_id) " +
            "VALUES (?,?,?,?,?,?) " +
            "ON CONFLICT (tenant_id,payment_operation_id) " +
            "DO NOTHING",
            e.tenantId(), e.paymentOperationId(), e.orderId(),
            e.amountMinor(), e.currency(), e.eventId()
        );
        if (operation == 0) {
            var old = jdbc.queryForObject(
                "SELECT order_id,amount_minor,currency " +
                "FROM payment_applications " +
                "WHERE tenant_id=? AND payment_operation_id=?",
                (rs, row) -> new Object[] {
                    rs.getString(1), rs.getLong(2),
                    rs.getString(3).trim()
                },
                e.tenantId(), e.paymentOperationId()
            );
            if (old == null ||
                !Objects.equals(old[0], e.orderId()) ||
                !Objects.equals(old[1], e.amountMinor()) ||
                !Objects.equals(old[2], e.currency())) {
                throw new Conflict("Operation ID has different data");
            }
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID', " +
            "paid_transition_count=paid_transition_count+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? " +
            "AND payment_status='UNPAID' " +
            "AND expected_amount_minor=? AND currency=?",
            e.paymentOperationId(), e.tenantId(), e.orderId(),
            e.amountMinor(), e.currency()
        );
        if (updated != 1) {
            // RuntimeException => Spring transaction rollback.
            throw new Conflict("Invalid business invariant");
        }
        return Outcome.APPLIED;
    }
}
```

This is a **transaction on a single PostgreSQL DataSource**. Every `JdbcTemplate` statement running under the corresponding Spring transaction manager must use the **same transactional connection**. Avoid `REQUIRES_NEW` for the inbox INSERT or the UPDATE when the goal is one atomic transaction; a separate transaction can commit the marker and the business update at different times.

**Inbox marker must not commit early:** throwing `new Conflict(...)` triggers Spring's default rollback for unchecked exceptions, rolling back both uncommitted inbox and operation INSERTs. If using checked exceptions, understand Spring's rollback rules and configure `rollbackFor` appropriately.

### 9.3. Spring listener and container factory

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class InboxListenerConfig {
    @Bean("inboxListenerFactory")
    SimpleRabbitListenerContainerFactory inboxFactory(
        ConnectionFactory cf
    ) {
        var f = new SimpleRabbitListenerContainerFactory();
        f.setConnectionFactory(cf);
        f.setConcurrentConsumers(2);
        f.setMaxConcurrentConsumers(2);
        f.setPrefetchCount(8);
        f.setAcknowledgeMode(AcknowledgeMode.AUTO);
        // LAB: do not hot-requeue errors; terminal DLX is declared.
        // Production: classify transient SQL errors for delayed retry.
        f.setDefaultRequeueRejected(false);
        return f;
    }
}

@Component
class OrderPaidSpringListener {
    private final SpringOrderPaymentService service;

    OrderPaidSpringListener(SpringOrderPaymentService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "lab.inbox.order-paid.q",
        containerFactory = "inboxListenerFactory"
    )
    public void onMessage(Message message) {
        String wire = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        var event =
            TransactionalInboxJdbc.PaymentEvent.parse(wire);
        if (!event.eventId().equals(
                message.getMessageProperties().getMessageId()
            )) {
            throw new IllegalArgumentException("messageId mismatch");
        }
        // Spring proxy commits before this call returns.
        service.apply(event);
        // DO NOT call basicAck manually in AUTO mode.
    }
}
```

`AcknowledgeMode.AUTO` is **container-managed auto acknowledgement after the handler completes**, not RabbitMQ `autoAck=true`. To avoid hot retries during DB outages, the example sets `defaultRequeueRejected=false` with a terminal DLX on the main queue. **In production**, SQL timeouts are typically transient and should route to **bounded delayed retries** rather than dumping every DB error straight into a permanent DLQ.

### 9.4. Spring integration mistakes to avoid

| Mistake | Consequence | How to avoid |
|---|---|---|
| `@Transactional` on a private method or calling `this.apply()` | Spring proxy may not start a transaction | Inject a service bean and call a public proxied method |
| `@Transactional` covers only inbox INSERT; UPDATE uses another transaction | Marker and effect are not atomic | Share the same transaction manager and connection |
| Catching DB exception in listener and returning | AUTO container may ACK uncommitted work | Propagate exception and use proper error policy |
| Listener calls async `executor.submit` and returns | ACKs before the task actually COMMITs | Wait for completion or use durable handoff / framework async ACK |
| Using `AcknowledgeMode.NONE` | Broker autoAcks on delivery; crashes lose work | Use AUTO or MANUAL appropriately |
| Using `RabbitTransactionManager` assuming DB is also atomic | RabbitMQ and DB remain two resource managers | Separate DB transactions from consumer ACKs; use inbox/outbox |
| Two consumers using a check-then-act cache | Race across instances | DB unique constraints and conditional updates |
| DB errors trigger immediate continuous requeue | Retry storm / worsens DB outage | Delay/backoff, circuit breaker, terminal policy |

### 9.5. Is `channelTransacted=true` needed?

Spring AMQP supports AMQP channel transactions, yet **RabbitMQ channel transactions do not automatically form an XA transaction with PostgreSQL**. Even in Spring configurations coordinating a database transaction and channel transaction via **best-efforts one-phase commit**, failure windows between the two resource managers still remain.

For this lesson's focus, a clearer and more common pattern is:

```text
DB @Transactional {
   INSERT inbox
   UPDATE business
}
Spring AUTO ACK after the service has committed
```

Do not treat `channelTransacted` as a substitute for idempotency. If a business workflow genuinely needs distributed transactions, evaluate XA/2PC or sagas/outboxes against infrastructure capabilities and SLAs; never assume `@Transactional` on a Java method spans both broker and DB.

## 10. Two Consumers Processing One Event Concurrently: How Does the DB Arbitrate?

### 10.1. Race with the same `eventId`

```mermaid
sequenceDiagram
    autonumber
    participant A as Consumer A / Pod 1
    participant DB as PostgreSQL unique index
    participant B as Consumer B / Pod 2
    A->>DB: BEGIN; INSERT inbox(evt-pay-501)
    B->>DB: BEGIN; INSERT inbox(evt-pay-501)
    Note over DB,B: B may wait for A to COMMIT or ROLLBACK
    A->>DB: INSERT operation; UPDATE ORD-501
    A->>DB: COMMIT inbox + operation + order
    DB-->>B: ON CONFLICT DO NOTHING
    B->>DB: SELECT existing fingerprint/order/op
    B->>DB: COMMIT no-op
    A-->>A: ACK A's delivery
    B-->>B: ACK B's delivery
```

Two deliveries may stem from two publishes sharing the same event ID or from a redelivery. The database will **never** let two transactions commit the same primary key. Correctness hinges on the **chosen unique key** and keeping all related side effects **inside the same transaction**.

### 10.2. If transaction A rolls back

If A INSERTs into inbox, then detects an invalid `amountMinor` and rolls back, A's inbox marker disappears as well. B can then succeed on INSERT or handle the error on B's own copy of the event. Never derive a "processed" state from an **uncommitted** row.

**Conversely**, if A opened `REQUIRES_NEW` to write and commit the inbox separately and the business UPDATE later rolled back, Consumer B would see the inbox entry and skip the event → lost work. That is a transaction-boundary bug, not a RabbitMQ bug.

### 10.3. Race with two `eventId`s sharing the same `paymentOperationId`

```text
evt-pay-501       → operationId=payop-501
evt-pay-501-copy  → operationId=payop-501
```

The two inbox inserts do not collide because their event IDs differ. However, `payment_applications`'s unique key `(tenant_id,payment_operation_id)` lets only one operation insert win. After commit:

- One transaction wins and applies `UNPAID → PAID`.
- The other finds the existing operation, verifies order/amount/currency match, and returns `DUPLICATE_OPERATION`; it may commit the inbox row for the second event ID **without** updating the order again.
- If the operation ID was reused with a different amount or order, that is a **business conflict**, requiring rollback and investigation.

Without an operation ledger, a conditional `UPDATE status='UNPAID'` could still stop a second counter increment, yet you could hardly tell a benign duplicate apart from a conflicting charge intent.

### 10.4. Isolation level and expected SQL errors

Standard PostgreSQL **READ COMMITTED** with `ON CONFLICT` fits this example. You do not need `SERIALIZABLE` on every event merely to dedupe by unique key, though production systems still must:

1. Use proper primary/unique constraints, not `SELECT COUNT(*)` in memory as a lock.
2. Check **affected row counts** when executing business state transitions.
3. Handle deadlocks `40P01`, serialization failures `40001`, and timeout/connection errors via bounded retries.
4. Respect `COMMIT UNKNOWN`: after connection loss, allow consumer redelivery/reconciliation instead of assuming rollback.
5. Keep transactions short and never perform external HTTP calls or retry sleeps while holding DB row locks.

**Boundary:** an inbox/idempotency check only stops duplicate execution of the same identified event/operation. It does not stop two **genuinely distinct** business operations from overdrawing a balance. Invariants like non-negative inventory, valid state transitions, and spending limits must be enforced via constraints, conditional updates, and proper locking.

## 11. Failure Windows: Which Outcomes Are Safe When Crashes Happen?

### 11.1. Sequence-of-events matrix

| Failure point | Inbox in DB | Business effect in DB | RabbitMQ state | On redelivery |
|---|---|---|---|---|
| Before `BEGIN` | Absent | Absent | Delivery un-ACKed | Processed from start |
| After inbox INSERT, before UPDATE/COMMIT | **Uncommitted** | Uncommitted | Delivery un-ACKed | DB rolls back, processed from start |
| After UPDATE, before COMMIT | Uncommitted | Uncommitted | Delivery un-ACKed | DB rolls back, committed effect not duplicated |
| During COMMIT, JDBC loses response | **UNKNOWN** | **UNKNOWN** | Un-ACKed if ACK not sent | Inspected via inbox/unique key on next attempt |
| After COMMIT, before ACK | **Committed** | **Committed** | Broker may redeliver | Duplicate branch, no UPDATE |
| ACK sent, connection lost before confirmation | Committed | Committed | Either ACKed or redelivered | Safe for DB effect either way |
| ACK **before** COMMIT (anti-pattern) | Possibly absent | Possibly absent | Broker may discard delivery | **Risk of losing business effect** |

### 11.2. The most critical timeline

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    R->>A: Deliver evt-pay-501
    A->>DB: BEGIN, INSERT inbox + UPDATE order
    DB-->>A: COMMIT OK
    Note over A: Crash before basic.ack
    R->>B: Redeliver evt-pay-501
    B->>DB: INSERT inbox ON CONFLICT DO NOTHING
    DB-->>B: Duplicate + matching fingerprint
    B-->>R: basic.ack new delivery
```

You cannot completely eliminate the failure window between DB commit and broker ACK without an atomic protocol across both resources. **A transactional inbox intentionally turns redelivery from a bug into a safe no-op.**

### 11.3. Distinguishing `redelivered` from duplicates

RabbitMQ's `Envelope.isRedeliver()` indicates prior delivery by the broker, yet:

- `redelivered=true` **does not prove** the previous attempt COMMITTED to the DB; it may have crashed beforehand.
- `redelivered=false` **does not prove** the event has never been processed; the publisher may have issued a **new publish** with the same event ID after a confirm timeout.
- The `x-death` header records **dead-letter** history, not a ledger of every time a consumer ran business logic.

The source of truth for "has this event/operation already applied its business effect?" must be the **database inbox/ledger/invariants** and downstream reconciliation, never AMQP delivery metadata.

### 11.4. Why is `basicAck` itself uncertain?

Consumer ACK is a one-way frame. The client does not receive an ACK-of-ACK for each acknowledgement. If the connection drops right after `basicAck`, the app cannot always know whether the broker processed that frame. Resending an ACK on a new channel using the old delivery tag **does not work**; delivery tags are scoped to the **receiving channel**, and ACKing on the wrong channel causes a protocol error.

With manual ACK, acknowledge **once on the right channel** after commit and accept that the broker may redeliver if the ACK is lost. Never pass `multiple=true` in parallel task handlers when earlier tags have not COMMITTED yet.

## 12. When Side Effects Live Outside PostgreSQL: Not the Same Transaction

### 12.1. Payment providers are a separate boundary

Suppose a consumer **directly calls** `capturePayment`:

```text
BEGIN PostgreSQL
  INSERT inbox(eventId)
  HTTP POST /capture(paymentOperationId)
  UPDATE order
COMMIT PostgreSQL
```

This is **not** an atomic transaction with the payment provider. If the provider captures funds, the HTTP response times out, and PostgreSQL rolls back, the inbox also rolls back; a retry could **charge a second time** without provider-side idempotency.

Distinguish clearly:

- **Duplicate event processing within one database:** protected by inbox + DB transaction + unique keys.
- **A payment operation with an external provider:** requires **provider idempotency keys, status lookup/reconciliation, a state machine, and an audit trail**.
- **An outbound email:** you cannot roll back a sent email just because a DB transaction rolled back; use an outbox to persist the send intent and receiver-side dedup/idempotency where available.

### 12.2. Operation state machine model

```text
NEW → REQUESTED → UNKNOWN → CONFIRMED / FAILED
             ↘ CONFIRMED / FAILED
```

When an HTTP call times out after dispatching the request, record state `UNKNOWN` and query the provider using the **same** `paymentOperationId`/idempotency key; never mint a fresh operation ID and blindly re-charge. If a provider supports neither idempotency nor status queries, accept that **RabbitMQ and PostgreSQL alone cannot guarantee exactly-once external effects**.

### 12.3. When a consumer must publish follow-up events: transactional outbox

For example, after applying `OrderPaid`, the system must emit `OrderReadyForShipment`. Avoid doing this inside one transaction method:

```java
// ANTI-PATTERN: database and RabbitMQ publish are not atomic.
database.updateOrderPaid();
rabbitTemplate.convertAndSend("shipping.x", "ship.ready", event);
```

If the DB commits and the process dies before publishing, the shipment event is lost. If it publishes before DB commit and the transaction rolls back, downstream sees an event for state that does not exist.

Instead, write an **outbox row in the same transaction as the inbox + business UPDATE**:

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    exchange_name TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    publish_status TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```text
BEGIN DB TRANSACTION
  INSERT processed_events  (inbox)
  UPDATE orders             (business)
  INSERT outbox_events      (follow-up event to publish)
COMMIT all
ACK source message

Outbox dispatcher:
  fetch bounded PENDING rows
  publish persistent event + mandatory/returns + publisher confirms
  update to SENT once broker confirms
```

A dispatcher can crash after publisher confirm and before marking `SENT`, causing the outbox event to be published again. Downstream consumers must still be idempotent; the outbox prevents **losing events after DB commit**, not publishing strictly one copy.

### 12.4. Sagas and compensation across multiple systems

When a workflow spans `Order DB → Inventory DB → Payment Provider → Shipment Service`, never pretend one PostgreSQL transaction spans all of them. Use saga/compensation steps, inbox/outbox at every boundary, idempotency keys, and audited **pending/confirmed/compensated** states.

Compensation is not always a true rollback: "refunding after capture" is a **new transaction** with its own identity, error handling, and reconciliation. Never assume dead-letter/retry queues or inbox rollbacks automatically undo external side effects.

## 13. RabbitMQ Retries, Dead-Lettering, Quorum Queues, and Business Ordering

### 13.1. Retries do not replace transactions

When PostgreSQL times out, a consumer can:

1. Leave the delivery un-ACKed and close/recover the channel cleanly so the broker redelivers.
2. Reject without requeue to a **retry queue with TTL + DLX**, routing back to the main queue afterward.
3. Use an application retry interceptor with finite delay or a quorum queue's built-in delayed retry where supported.
4. Pause/stop the consumer and trip a circuit breaker during a real DB outage to avoid worsening load.

Every strategy still relies on a **transactional inbox**, because a prior attempt might have committed and lost its ACK. Retries increase the likelihood of duplicate deliveries; they never prove a side effect hasn't happened yet.

### 13.2. DLX, `nack`, and terminal DLQ

```mermaid
flowchart TD
    Q[("Main orders.paid.q")] --> C["Consumer / DB transaction"]
    C -->|"Commit or valid duplicate"| ACK["ACK source"]
    C -->|"Transient DB error"| DECIDE{"Retry budget + backoff"}
    DECIDE -->|"budget remaining"| WAIT[("Retry wait queue<br/>TTL + DLX")]
    WAIT --> Q
    DECIDE -->|"budget exhausted"| FAIL[("Terminal DLQ / reconcile")]
    C -->|"Payload/tenant conflict"| FAIL
```

If a main queue has a **single** fixed DLX, `basicNack(tag,false,false)` always routes to that DLX; it cannot conditionally choose retry-wait vs. terminal by error type on its own. To branch properly, use application-managed republishing with confirms + source ACK after handoff, separate topology, or appropriate broker features.

Never loop `basicNack(tag,false,true)` infinitely when the DB is down: RabbitMQ can redeliver immediately and trigger a **hot redelivery loop**. Choose bounded retries, delays, circuit breakers, queue/consumer capacity limits, and a terminal runbook.

### 13.3. Why do quorum queues still need an inbox?

Quorum queues use replication/leader/majority consensus to increase **queue state** durability under proper configuration. However:

- They do not join PostgreSQL transactions.
- When a consumer commits and loses its ACK, redelivery still occurs.
- Failovers or leader transitions can redeliver unacknowledged messages.
- Delivery limits and dead-letter strategies govern poison message handling, not exactly-once business effects.
- With quorum at-least-once dead-lettering, the broker retains messages pending when the target is unavailable for safety, which can also introduce duplicates at the target and requires resource monitoring.

Thus, **quorum replication protects message storage**, while a **transactional inbox protects business database effects**. The two layers complement each other.

### 13.4. When messages arrive out of business order

For example:

```text
OrderCreated(orderId=ORD-501, version=1) → delayed 30 seconds in retry
OrderPaid(orderId=ORD-501, version=2)    → reaches consumer immediately
```

A transactional inbox only records whether version 2 has already been processed; it does **not** magically create the order row or enforce business order. In the JDBC example, `UPDATE orders` affects 0 rows if the order doesn't exist or isn't UNPAID, rolling back the transaction. Handling this properly requires:

- Versioned aggregates and **conditional `last_version = incoming_version - 1`**.
- Parking/reconciling out-of-order events by key with bounded retries rather than hot-looping.
- Sharding or single active serial processing per `orderId` when the domain demands strict ordering.
- Having the publisher/outbox dispatcher emit events in version order per key.

Never skip version 1 just because version 2 arrived and isn't in the inbox yet, unless the domain uses full-state snapshots rather than mandatory side-effect events.

### 13.5. Prefetch and concurrent consumers only control concurrency in flight

`basicQos(8)` allows one consumer to hold eight un-ACKed deliveries; two consumers hold up to ~16. When the database requires sequential processing per business key, raising prefetch or pod counts never replaces version guards or transactions.

Conversely, unique indexes and PostgreSQL row locks preserve correctness even when multiple consumers handle concurrent duplicates, yet **actual throughput** still depends on DB latency, transaction length, connection pool size, CPU, quorum queue I/O, and network. Excessive concurrency can cause lock contention, deadlocks, or DB pool starvation.

## 14. Operations: Observing DB Commits Differently from Broker ACKs

### 14.1. Recommended metrics

| Metric / signal | Source | What it tells you |
|---|---|---|
| `messages_ready` | RabbitMQ queue | Messages waiting to be delivered |
| `messages_unacknowledged` | RabbitMQ queue | Deliveries awaiting consumer ACK |
| Consumer deliver/ACK/redelivery rates | RabbitMQ | Delivery and settlement throughput |
| `inbox_insert_applied_total` | Application/DB | New event IDs committed in DB transactions |
| `inbox_duplicate_event_total` | Application/DB | Deliveries confirmed as duplicate events |
| `inbox_duplicate_operation_total` | Application/DB | Different event IDs sharing one business operation |
| `inbox_payload_conflict_total` | Application | Duplicate keys carrying conflicting data |
| `business_transition_committed_total` | Application/DB | Genuine business transitions committed |
| `business_transaction_rollback_total` | Application/DB | Rollbacks caused by transient errors or invariant conflicts |
| `db_transaction_latency_seconds` | Application/DB | Whether DB latency keeps up with traffic |
| `db_lock_wait_seconds` | PostgreSQL | Whether concurrency creates contention on unique indexes/order rows |
| `consumer_commit_unknown_total` | Application | Dropped connections / unknown COMMIT outcomes |
| `outbox_pending_age_seconds` | Application/DB | How long committed follow-up events sit unpublished |
| DLQ age/terminal count | RabbitMQ/app | Unfinished events needing investigation |
| Provider UNKNOWN/reconciled counts | External integration | External side effects with uncertain status |

Names like `inbox_duplicate_event_total` are **suggested application metrics**, not built-in RabbitMQ defaults. Never put `eventId`, `orderId`, or account IDs into real-time metric labels due to high cardinality; record them in structured logs/traces with retention and access controls.

### 14.2. A successful transaction can still see RabbitMQ redeliveries

If `business_transition_committed_total=1` while `consumer_delivery_total=3`, do not immediately assume a bug: an event may have been published twice and one ACK lost. Check:

1. Whether the two/three deliveries share the same `eventId`.
2. How the inbox and `payment_applications` committed.
3. Whether the order's `paid_transition_count` still equals 1.
4. Whether the publisher experienced a confirm timeout/retry/outbox replay.
5. Whether there were consumer reconnects, lost ACKs, or quorum failovers.

**Success does not mean delivery count is always one.** Success means **no duplicate or lost business state**, verified through DB invariants, audits, and reconciliation.

### 14.3. What if Ready=0 yet the database is still wrong?

Queue Ready=0 can happen because:

- Messages are sitting in `Unacked`.
- The consumer ACKed prematurely and the transaction later rolled back.
- Messages were rejected, dead-lettered, TTL-expired, overflowed, or purged.
- Events were unroutable (publisher lacked mandatory return handling).
- Another worker consumed the messages or a business transaction failed silently.

Never delete inbox/DLQ data or manually patch production state merely to clear a queue. Investigate via publisher outbox, broker routing/ACK metrics, transactional logs, DB queries, and business references.

### 14.4. Diagnostic matrix

| Symptom | Possible cause | Check |
|---|---|---|
| One `eventId` increments counter twice | Missing inbox unique constraint, split transactions, flawed duplicate skip | DDL, transaction boundaries, ACK timing |
| Inbox has event but order stayed unpaid | Inbox marker committed separately; or code ran before UPDATE rollback | SQL transaction logs, Spring `REQUIRES_NEW`, JDBC auto-commit |
| Order is PAID with no inbox row | Split DB transaction, manual SQL edit, migration bug | Payment ledger, audit logs, external triggers/jobs |
| New event with same op ID repeats state | Dedupe only by event ID; producer emits multiple event IDs | Unique operation ledger, business op key |
| Same event ID, different payload ignored | Duplicate branch skipped fingerprint verification | Hash/canonicalization, producer contract |
| SQL timeout triggers hot requeue loop | Default listener error handler or manual nack requeue=true | Container mode, retry/backoff/DLX policy |
| Frequent deadlocks under scale | Inconsistent lock order, overly long transactions | PostgreSQL deadlock/lock wait logs, query plans |
| Business committed yet broker reports redelivery | Lost ACK / channel closed before broker processed it | Inbox, connection logs, delivery timeline |
| Outbox event published twice | Lost confirm / dispatcher crashed before marking SENT | Outbox status, publish attempt logs, downstream inbox |
| Provider charged twice despite unique inbox | Remote call ran outside transaction without provider idempotency key | Payment operation ID, provider refs, reconciliation |

### 14.5. Runbook for suspected "duplicate processing"

1. **Determine scope:** same `eventId`, same `paymentOperationId`, same `orderId`, or two distinct valid operations?
2. **Cross-check publisher:** how many publish attempts, confirms/returns, and did event identity stay identical across retries?
3. **Cross-check broker:** deliver/ACK/redelivery counts, queue type, consumer count, DLQ/replays, connection drops.
4. **Cross-check DB:** inbox row counts, operation ledger, business transitions, and commit/rollback history.
5. **Verify payload/tenant:** fingerprint, amount/currency, tenant ownership, schema version.
6. **Locate the failure window:** disconnect after commit before ACK, or misconfigured split DB transactions.
7. **Check downstream:** did external payment providers/services use operation idempotency or leave UNKNOWN states?
8. **Isolate and remediate:** fix broken producers, enforce business invariants/migrations, perform **controlled** replays; never blindly purge data or boost consumer concurrency.

### 14.6. Sensitive data and access control

Inbox tables, operation ledgers, and logs can hold event IDs, order IDs, tenant IDs, timestamps, fingerprints, and payment references. Never store tokens, CVVs, or passwords in the inbox; apply least-privilege DB permissions, encryption/TLS, retention rules, and audit trails for manual redrives.

If two tenants use the same `evt-501`, keying on `eventId` alone causes tenant B to be falsely flagged as a duplicate of tenant A. Tenant identity must come from **authenticated, trusted sources**; a RabbitMQ routing key is no substitute for authorization.

## 15. Hands-On Lab: Reproducing Duplicates, Rollbacks, and Crash Windows

### 15.1. Safe preparation

Run experiments only on a **dedicated lab RabbitMQ vhost and PostgreSQL database**—never use real payment data, never kill production consumers, and never purge shared queues. RabbitMQ Management UI is typically at `http://localhost:15672` with management enabled; AMQP is typically port `5672`, though TLS setups differ.

Prerequisites:

1. Java 17+, RabbitMQ Java Client 5.x, and PostgreSQL JDBC Driver 42.x.
2. Lab database populated with the `orders`, `processed_events`, and `payment_applications` DDL from Section 5.
3. Seed order `tenant-a / ORD-501`, `UNPAID`, `250000 VND`, counter 0.
4. Environment variables `RABBITMQ_URI`, `JDBC_URL`, `DB_USER`, `DB_PASSWORD`. Do not print secrets to logs.
5. RabbitMQ topology declared via `InboxConsumerLab.declare`, with broker/user permissions on the exchange/queue/bindings.
6. Two terminals: one running `InboxConsumerLab`, one running `InboxPublisherLab`. Avoid extra consumers on the same queue for straightforward measurement.

```text
Local environment example (placeholders only):
RABBITMQ_URI = amqp://<user>:<password>@localhost:5672/%2F
JDBC_URL     = jdbc:postgresql://localhost:5432/inbox_lab
DB_USER      = <lab_database_user>
DB_PASSWORD  = <secret>
```

RabbitMQ URIs must properly URL-encode vhost and password and enforce TLS/CA/hostname verification outside trusted localhost environments. Never copy placeholders as production credentials.

**Dependencies note:** the Java classes in Sections 7–8 belong in the same source set/module with RabbitMQ Client and PostgreSQL JDBC Driver on the classpath; the Spring variant requires Spring AMQP, Spring JDBC, Spring Tx, and the JDBC driver. This guide does not create or edit build files automatically.

### 15.2. Test A — Publishing three messages representing one business operation

1. Start `InboxConsumerLab`.
2. Run `InboxPublisherLab`, which sends:

```text
evt-pay-501       → payop-501
evt-pay-501       → payop-501  (duplicate publish)
evt-pay-501-copy  → payop-501  (different eventId, same operation)
```

3. Inspect consumer logs: expect `APPLIED`, `DUPLICATE_EVENT`, `DUPLICATE_OPERATION` (order depends on concurrency).
4. Inspect the DB:

```sql
SELECT payment_status, paid_transition_count,
       last_payment_operation_id
FROM orders
WHERE tenant_id='tenant-a' AND order_id='ORD-501';

SELECT event_id, payment_operation_id
FROM processed_events
WHERE tenant_id='tenant-a'
  AND consumer_name='order-payment-projector'
ORDER BY event_id;

SELECT payment_operation_id, order_id, amount_minor, currency
FROM payment_applications
WHERE tenant_id='tenant-a';
```

**Expected:** `PAID`, `paid_transition_count=1`, two inbox event IDs, and one operation ledger record. This is a single business effect, **not RabbitMQ delivering exactly once**.

### 15.3. Test B — Same event ID, different payload

Only after Test A succeeds, have the publisher lab send:

```java
// LAB ONLY: old eventId with modified amount → conflict.
var conflicting = new TransactionalInboxJdbc.PaymentEvent(
    "tenant-a", "evt-pay-501", "ORD-501",
    "payop-501", 999999L, "VND"
);
```

Send via `send(channel, returned, conflicting)` with confirms enabled. The consumer sees the existing unique inbox row with a mismatched fingerprint, throws `BusinessConflict`, **skips UPDATE**, and NACKs without requeue to the terminal DLQ.

**Expected:** counter stays 1, the conflicting message sits in the terminal queue for analysis, and it is never silently skipped as a benign duplicate.

### 15.4. Test C — Same operation ID pointing to another order

Create a new event ID keeping `paymentOperationId=payop-501` while changing `orderId=ORD-999`. Because the operation ledger already has `payop-501` tied to `ORD-501`, the service must detect an **operation ID conflict**, roll back the new inbox entry, and route the message for investigation.

**Expected:** no committed inbox row for the conflicting event, and no UPDATE on `ORD-999`. Same operation ID with different data must never be rubber-stamped by a naive SELECT.

### 15.5. Test D — Transaction rollback before ACK

To avoid deleting data, seed a **new test order**:

```sql
INSERT INTO orders(
    tenant_id, order_id, payment_status,
    expected_amount_minor, currency, paid_transition_count
) VALUES (
    'tenant-a', 'ORD-502', 'UNPAID',
    100000, 'VND', 0
);
```

Send `evt-pay-502` for `ORD-502` with **wrong amount** `200000` and operation ID `payop-502`.

**Expected:** `UPDATE orders` affects 0 rows; the transaction rolls back both inbox/operation, the consumer does not ACK as success, and classifies it as a conflict. Querying `processed_events` and `payment_applications` yields zero committed records for `evt-pay-502/payop-502`.

Afterward, send a **valid new event ID** for the same order with the right amount and an operation ID permitted by the business contract; confirm the transition applies. If you ever need to **fix the same event ID** after a payload conflict, treat it as a producer contract/canonicalization issue—never silently overwrite the body of an already-emitted event.

### 15.6. Test E — Crash before COMMIT

1. Create a fresh lab order `ORD-503` in `UNPAID` state with the expected amount.
2. Set a breakpoint in `TransactionalInboxJdbc.applyOnce` **right before `db.commit()`**.
3. Publish a new event for `ORD-503`; once the debugger pauses, the transaction holds **uncommitted** inbox/UPDATE rows.
4. Force-stop **only the lab consumer** before commit so PostgreSQL closes the session and rolls back the transaction.
5. Restart the consumer and let RabbitMQ redeliver the un-ACKed message.

**Expected:** before redelivery, zero inbox/operation rows are committed and the order is still UNPAID; after redelivery, **one** COMMIT creates all three changes. `redelivered` may be true, though never rely on that flag instead of DB state.

### 15.7. Test F — Crash after COMMIT but before ACK

1. Create `ORD-504` and send `evt-pay-504`.
2. Set a breakpoint in `InboxConsumerLab` **after `processor.applyOnce(...)` returns and right before `channel.basicAck(tag,false)`**.
3. Verify the DB already shows inbox + operation + PAID state, counter=1.
4. Force-stop **only the lab consumer** before ACK executes.
5. Restart the consumer and wait for the broker to redeliver the un-ACKed message.

**Expected:** the redelivered message hits `DUPLICATE_EVENT` without incrementing `paid_transition_count`. This is the key test proving **delivery can repeat while the business effect occurs only once**.

### 15.8. Test G — Two competing consumers

1. Create a fresh order `ORD-505` and `paymentOperationId=payop-505`.
2. Run **two instances** of `InboxConsumerLab` in two separate processes on the same RabbitMQ queue and PostgreSQL DB.
3. Rapidly publish two copies with the same `eventId`, or two distinct event IDs with the same `paymentOperationId`.
4. Observe log outcomes, DB unique conflicts, and transaction commit counts.

**Expected:** only one transaction executes the business transition; the other detects a duplicate event/operation. Which specific consumer "wins" is runtime DB scheduling, not deterministic.

### 15.9. Test H — ACK before COMMIT (intentionally wrong)

In an **isolated test consumer** using disposable test orders only:

```java
channel.basicAck(deliveryTag, false); // INTENTIONALLY WRONG
// Crash before invoking the database update:
processor.applyOnce(jdbcUrl, dbUser, password, event);
```

If the broker processes the ACK and the process dies before the DB transaction commits, the queue will not redeliver the event while the order stays UNPAID. **Conclusion:** early ACK risks losing work, not safely reducing duplicates.

### 15.10. Test I — Retention expiry and DLQ replay

Without deleting tables outright, **simulate a retention policy** and examine what happens if an old `eventId` returns after its inbox row was purged:

- If state/operation ledger still holds the `paymentOperationId`, it can still block re-application.
- If **both inbox and operation ledger** were purged, the consumer loses durable proof of the business effect on broker redelivery or manual DLQ replay.
- If business state validly moved on (refund/chargeback), a simple `status='UNPAID'` predicate may not reconstruct prior history.

**Conclusion:** retention must align with replay horizons and audit obligations; never purge dedup markers solely to shrink DB size without a migration/compaction/ledger plan.

### 15.11. Result table to record

| Test | Valid business transitions | Inbox/operation ledger | What it proves |
|---|---:|---|---|
| A: duplicate publishes | **1** | 2 event IDs / 1 operation | Deduplication across event + operation |
| B: same event ID, different payload | No addition | Conflict rollback, terminal | Prevents hiding data tampering |
| C: same operation ID, different order | No addition | Conflict rollback | Operation uniqueness carries business semantics |
| D: UPDATE wrong amount → rollback | 0 for failed order | No processed marker | Inbox and business UPDATE share one transaction |
| E: crash before COMMIT | 1 after retry | Committed only on valid run | Rollback leaves no false markers |
| F: crash after COMMIT before ACK | 1 | Prior marker enables no-op | Resilience against duplicate deliveries |
| G: two consumers | 1 | DB unique key arbitrates race | Independent of local caches/processes |
| H: ACK before COMMIT | **Potentially 0** | Potentially missing | Risk of lost business work |
| I: replay past retention | Depends on surviving ledger | Evidence may be lost | Retention is part of correctness |

**Experiment scope:** never run in production, never test against real customer data, and never mistake one clean run as proof that non-DB failure modes are solved. This lab focuses strictly on the single-PostgreSQL transaction + RabbitMQ manual ACK boundary.

## 16. Self-Assessment: Scenario Questions and Answers

### Question 1 — Why not write a `processed` marker in Redis before updating PostgreSQL?

**Answer:** A Redis write and a PostgreSQL UPDATE are **not inside one atomic transaction**. If Redis succeeds and the app crashes before PostgreSQL commits, the event is marked processed while the business effect never occurred. Keep the unique inbox and business UPDATE in the **same DB transaction**; Redis can serve as an optimization cache, never the sole source of truth.

### Question 2 — If SQL INSERT into inbox succeeds but UPDATE orders fails, what should happen to the inbox marker?

**Answer:** It must **ROLLBACK** with the transaction so no committed inbox marker remains. On retry, the consumer can apply the business operation if state later becomes valid.

### Question 3 — The database committed `PAID`, but the consumer died before `basicAck`. Can the message return?

**Answer:** Yes. Because the broker never received an ACK, it can redeliver. The new consumer finds the committed inbox marker, validates identity, and ACKs the new delivery **without incrementing the counter a second time**.

### Question 4 — Why can `redelivered=false` not replace an inbox lookup?

**Answer:** A publisher can emit a **new publish** with the same `eventId` after a confirm timeout; that publish can have `redelivered=false`. Only business identity / inbox / operation ledger proves whether the side effect was already applied.

### Question 5 — Two consumers concurrently run `SELECT COUNT(*)` and see the event missing. What happens without a unique constraint?

**Answer:** Both can run the UPDATE and write their own markers. A `SELECT` before `INSERT` is not atomic across concurrent transactions. Enforce a DB unique key and use `INSERT ... ON CONFLICT` inside the business transaction.

### Question 6 — Two messages have different `eventId`s but identical `paymentOperationId`. Is an event-ID-only inbox enough?

**Answer:** No. You need a unique **business operation ID** or strong domain invariant. For example, `payment_applications(tenant_id,payment_operation_id)` stops the same payment operation from applying twice; compare amount/order/currency before accepting it as a valid duplicate.

### Question 7 — Same `eventId`, second message changes the amount, and the inbox already has the ID. Safe to ACK immediately?

**Answer:** Do not ACK as a valid duplicate. That is an event identity conflict; verify the fingerprint and authoritative fields, roll back/route to terminal/audit for investigation, and never silently ignore potential data corruption.

### Question 8 — Inserting inbox then running UPDATE in the same Java method with `autoCommit=true`. Safe?

**Answer:** No. JDBC can COMMIT each statement independently. Call `setAutoCommit(false)` and commit/rollback together; in Spring, ensure `@Transactional` uses the same transaction manager and connection.

### Question 9 — Does `@Transactional` on a `private` method called via `this.method()` reliably start a transaction?

**Answer:** No in standard Spring AOP proxies. Self-invocation bypasses the proxy. Put the business transaction on a **public method of an injected service bean** and verify transaction manager and rollback rules.

### Question 10 — Does Spring `AcknowledgeMode.AUTO` mean the same thing as AMQP `autoAck=true`?

**Answer:** No. Spring's AUTO container usually ACKs **after the listener returns cleanly**. AMQP `autoAck=true` settles the delivery upon dispatch without waiting for business commit. Their semantics differ fundamentally.

### Question 11 — After `COMMIT`, the consumer sends `basicAck` and loses TCP. Can it ACK the old tag on a new channel?

**Answer:** No. RabbitMQ delivery tags are **channel-scoped**. ACKing on the wrong channel causes `unknown delivery tag`. Let the broker redeliver instead, relying on the inbox to keep business effects idempotent.

### Question 12 — Quorum queues replicate via majority consensus; does that make PostgreSQL transactions and broker ACKs atomic?

**Answer:** No. Quorum protects queue state across majority replicas; DB commit remains a separate resource. A consumer can still commit DB and lose its ACK, so a transactional inbox is still mandatory.

### Question 13 — Consumer inserts inbox and calls an HTTP payment gateway inside a PostgreSQL transaction. Does that achieve exactly-once charging?

**Answer:** No. External HTTP side effects do not roll back with PostgreSQL. The provider might charge and time out on response. Use **provider idempotency keys, status lookups/reconciliation, and a state machine**; never retry blindly with a new operation ID.

### Question 14 — Consumer updates an order and wants to publish `OrderReadyForShipment`. What is the risk of publishing after DB commit before ACK?

**Answer:** Crashing before publish loses the downstream event even though the order is PAID. Use a **transactional outbox** written in the same transaction as inbox + UPDATE; let a dispatcher publish later with confirms/returns and safe retries.

### Question 15 — Why not purge inbox markers after one day when the DLQ retains messages for thirty days?

**Answer:** Replaying a message after a week finds no dedup marker, making it appear new. Dedupe retention must span the **retry/replay horizon**, or be backed by a longer-lived durable business operation ledger and invariants.

### Question 16 — If the DB updated the order once while a publisher lost confirms and resent three times, is the system failing?

**Answer:** No, if the contract is **at-least-once delivery + idempotent business effect** allowing duplicate deliveries. Measure business outcomes, counters, and inbox consistency rather than expecting delivery counts to stay at one.

### Question 17 — If `PaymentRecorded(v3)` arrives before `OrderCreated(v1)`, does the inbox automatically reorder them?

**Answer:** No. An inbox only stops duplicate execution; ordering requires aggregate versions/conditional state machines or per-key processing/reconciliation. An atomic transaction can still reject events whose preconditions are unmet.

### Question 18 — Why isn't `ON CONFLICT DO NOTHING` alone a complete transactional inbox?

**Answer:** You must also ensure **business UPDATE runs in the same transaction**, use the right unique scope, validate payloads on conflicting IDs, roll back on invariant failures, and ACK **after commit**. Simply doing INSERT/DO NOTHING and ACKing risks dropped work or hidden conflicts.

### Design Exercise

Design an `InventoryReservationApplied` consumer supporting multiple tenants and SKUs. Event shape:

```json
{
  "eventId": "evt-stock-1001",
  "tenantId": "tenant-a",
  "warehouseId": "WH-01",
  "sku": "SKU-ABC",
  "reservationOperationId": "reserve-551",
  "quantity": 2,
  "aggregateVersion": 17
}
```

Requirements:

1. One `reservationOperationId` must never deduct stock twice even under two different event IDs.
2. If only 1 unit remains when 2 are requested, roll back **both inbox and the inventory operation ledger**.
3. If version 17 arrives before version 16, never corrupt state.
4. If DB commits and ACK is lost, redelivery must safely no-op.
5. If `InventoryReserved` must be published to another exchange, never lose it after DB commit.

**Suggested solution:** a single DB transaction containing `INSERT inbox`, `INSERT reservation_operations` keyed uniquely on `(tenant,operationId)`, conditional `UPDATE inventory SET available=available-quantity WHERE available>=quantity AND last_version=version-1`, and `INSERT outbox` if downstream events are required. If affected rows do not match, roll back everything; version gaps should park/reconcile with bounded retries. ACK the consumer after commit; external warehouse/partner APIs still need separate idempotency and reconciliation.

## 17. Design Flaws to Keep Out of Production

| Anti-pattern | Consequence | Replace with |
|---|---|---|
| `ack` before SQL commit | Crashes risk losing business effects | ACK after commit / safe no-op duplicate |
| Writing inbox with `REQUIRES_NEW` before business UPDATE | Marks processed even if business rolls back | One unified transaction |
| Business UPDATE commits first, separate inbox commit follows | Crash in between causes duplicate side effects | One unified transaction |
| `SELECT NOT EXISTS` + UPDATE without unique constraint | Concurrent consumer race | Unique DB constraint + atomic INSERT |
| Deduping by `deliveryTag` or `redelivered` | Redeliveries/publisher retries still duplicate | Stable event/business operation IDs |
| Deduping same `eventId` without comparing fingerprint | Masks payload corruption or tenant spoofing | Identity/payload conflict detection |
| Deduping eventId without checking operation ID | Two event IDs for one payment operation duplicate | Business operation ledger / conditional invariant |
| Writing inbox and UPDATE in two separate DBs | No simple atomic transaction | Co-located atomic state or saga/outbox |
| Listener catches exception and returns success | Spring AUTO ACKs uncommitted state | Propagate errors, use retry taxonomy |
| Using AMQP autoAck for critical business flows | Crash after delivery loses work | Manual ACK or Spring AUTO after listener |
| Calling external payment API inside DB transaction | HTTP side effect won't roll back; holds locks | Operation idempotency + state machine/reconciliation |
| Publishing follow-up event expecting DB rollback to undo it | Downstream receives events for uncommitted state | Transactional outbox |
| Combining Spring Retry and DLX retries without a global budget | Multiplies handler invocations | Single bounded retry budget and finite backoff |
| Infinite `NACK requeue=true` during DB outage | Hot loop worsening outage | Delayed retry/circuit breaker with terminal path |
| Assuming Quorum queue = exactly-once DB update | Ignores consumer redeliveries | Inbox/idempotency alongside quorum replication |
| Purging inbox markers before DLQ replay horizon | Replays cause duplicate side effects | Retention tied to business ledger/audit |
| Logging raw payment payloads verbatim | Leaks PII/secrets and breaks tenant boundaries | Masking, least privilege, audits |

**Operational rule:** never use queue purges, overly short TTLs, or "ACK everything in Unacked" to resolve a business consistency incident. An empty queue does not prove business operations were applied properly.

## 18. Deployment Checklist, References, and Conclusion

### 18.1. Atomic business transaction checklist

- [ ] Clearly define the **business effect** to apply once, not merely "one message delivery."
- [ ] Assign stable, properly scoped `eventId` and `paymentOperationId`/business operation ID where applicable.
- [ ] Include `consumer_name` and `tenant_id` in the inbox unique key when consumer/tenant isolation is needed.
- [ ] Duplicate branch **verifies payload identity/fingerprint** and business fields; never accepts conflicting content for the same ID.
- [ ] Business operation ledger / conditional UPDATE prevents two event IDs representing one operation from repeating effects.
- [ ] **Inbox INSERT + business UPDATE (+ operation ledger/outbox if needed) run inside one database transaction.**
- [ ] Transaction manager and connection are genuinely shared; no accidental auto-commit or `REQUIRES_NEW`.
- [ ] SQL relies on unique constraints, `ON CONFLICT`, conditional UPDATE, and checks `affectedRows`.
- [ ] Business invariant failures roll back the inbox marker too, leaving no false `processed` rows.
- [ ] Consumer ACKs RabbitMQ **after** DB commit—never before, and never on the wrong channel/tag.
- [ ] Handle commit-ACK failure windows and `COMMIT UNKNOWN` idempotently; never assume "lost response = rollback."

### 18.2. RabbitMQ and Spring integration checklist

- [ ] Publishers use confirms and mandatory returns, routing to valid exchanges/queues/bindings/vhosts.
- [ ] Consumers use manual ACK or Spring `AcknowledgeMode.AUTO` properly; never confuse with AMQP autoAck.
- [ ] In Spring, `@Transactional` executes via proxy; exceptions actually trigger rollbacks.
- [ ] Listeners never return before async business tasks finish or achieve a durable handoff.
- [ ] Transient errors have bounded backoff retries without hot requeues; permanent conflicts route to terminal quarantine.
- [ ] Quorum/DLX policies match durability requirements, yet **broker replication is never mistaken for a DB transaction**.
- [ ] When forwarding events, write a transactional outbox in the **same transaction**; dispatch with confirms and downstream idempotency.
- [ ] Bound prefetch, DB connection pools, thread concurrency, and in-flight publishes to curb overload.
- [ ] Events requiring ordering employ version guards, per-key scheduling, or reconciliation.

### 18.3. Operations and security checklist

- [ ] Tested duplicate publishes, concurrent consumers, rollbacks, crashes before/after commit, ACK loss, and conflicting payloads in a dedicated lab.
- [ ] Dedicated metrics track inbox inserts, duplicate events, duplicate operations, conflicts, committed business transitions, rollbacks, and `COMMIT UNKNOWN`.
- [ ] Dashboards cover RabbitMQ `Ready`/`Unacked`/redeliveries/DLQ and PostgreSQL lock/transaction latency.
- [ ] Dedupe retention covers retries and DLQ/manual replays, or relies on a longer-lived durable operation ledger.
- [ ] Tenant identity and authorization are verified from trusted sources—never trust arbitrary JSON fields or routing keys.
- [ ] Use a secret manager, TLS, least-privilege DB/RabbitMQ accounts; never log payment credentials or raw sensitive payloads.
- [ ] Maintain a terminal redrive/reconciliation runbook and audit who replays events and their business outcomes.
- [ ] Never claim exactly-once for external APIs/payments/emails unless the provider supports idempotency and status reconciliation.

### 18.4. Official references

Verify all details below against your **actual RabbitMQ, Spring AMQP, PostgreSQL, and driver versions**:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, delivery tags, redelivery on connection/channel close, independence from publisher confirms.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network failures, uncertain publisher confirm outcomes, consumer recovery, data safety.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, callbacks/concurrency, acknowledgement timeouts.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting un-ACKed deliveries and throughput tuning.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): NACK/reject, DLX routing, at-most-once vs. at-least-once dead-lettering.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, leader transitions, and dead-letter strategies.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): channel transactions, external transaction managers, best-efforts one-phase commit, and rollback behavior.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener container acknowledgements, concurrency, error handling.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, transaction managers, propagation, proxies, and rollback rules.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraint conflict handling and atomic inserts.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): READ COMMITTED, concurrent transactions, and concurrency anomalies.

### 18.5. Full workflow summary diagram

```mermaid
flowchart TD
    P["Publisher with confirms / outbox"] --> X{"RabbitMQ exchange"}
    X --> Q[("Queue with manual acknowledgements")]
    Q --> C["Consumer receives eventId, operationId, tenant"]
    C --> V{"Valid schema / identity / ownership?"}
    V -->|No| PARK[("Terminal quarantine / audit")]
    V -->|Yes| TX["BEGIN PostgreSQL transaction"]
    TX --> I{"INSERT inbox by unique eventId"}
    I -->|"Exists, fingerprint matches"| DUP["COMMIT no-op duplicate"]
    I -->|"Exists, fingerprint differs"| ROLLBACK["ROLLBACK, conflict"]
    I -->|"New event"| OP{"INSERT unique business operation"}
    OP -->|"Operation exists and matches"| DUP2["COMMIT new inbox row, no-op effect"]
    OP -->|"Operation duplicates with mismatch"| ROLLBACK
    OP -->|"New operation"| UP["Conditional business UPDATE"]
    UP -->|"affected rows = 1"| CM["COMMIT inbox + operation + business"]
    UP -->|"invalid"| ROLLBACK
    CM --> ACK["ACK RabbitMQ after commit"]
    DUP --> ACK
    DUP2 --> ACK
    ROLLBACK --> ERR["Bounded retry / DLQ / reconcile"]
```

**Note:** this diagram shows the logical workflow. The terminal quarantine path requires a safe handoff mechanism (especially if republishing before ACKing the source) and must never ACK invalid input as business success before error storage/investigation is guaranteed per SLA.

### 18.6. Conclusion

To process RabbitMQ messages safely across retries, redeliveries, concurrent consumers, and network faults, you **cannot simply commit a processed marker and hope the business UPDATE succeeds too**. The inbox marker and business effect must **COMMIT or ROLLBACK together inside one database transaction**. Unique constraints resolve concurrent races, conditional business UPDATEs preserve invariants, and ACKs go out **after commit** to avoid lost work.

What you achieve is **at-least-once message delivery paired with idempotent business effects within a defined scope**, not a promise that RabbitMQ delivers only once or global distributed exactly-once. If the DB committed and the ACK was lost, redelivery executes a duplicate no-op; if the transaction rolled back, the processed marker rolled back with it so the next attempt can succeed.

When workflows extend beyond a single database—publishing downstream events, charging payments, sending emails, or invoking APIs—pair this pattern with **transactional outboxes, business operation identities, provider idempotency, and reconciliation**. Combined with bounded retries, DLQs, tenant security, and business-outcome monitoring, a RabbitMQ/Java/Spring AMQP system gains practical throughput while preserving **business consistency when failures strike**.
