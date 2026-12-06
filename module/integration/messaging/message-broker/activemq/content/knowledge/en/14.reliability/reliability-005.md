# Idempotent consumer with inbox table, unique constraint, and database transaction

> **Chapter:** Reliability  
> **Context:** Java/JMS consumer reading messages from ActiveMQ Classic or ActiveMQ Artemis; business data stored in PostgreSQL. The focus is on **preventing duplicate application of side effects** via an inbox table, unique constraint, and database transaction — not general ACK or DLQ configuration.

## 1. Real-world requirement: messages may repeat, but reward points must not be credited twice

The system publishes a `LoyaltyPointsCredited` event to increase customer points. A message contains these fields:

```json
{
  "eventId": "11111111-1111-1111-1111-111111111111",
  "eventType": "LoyaltyPointsCredited",
  "schemaVersion": 1,
  "accountId": "00000000-0000-0000-0000-000000000001",
  "points": 50
}
```

Suppose the consumer receives the event, adds 50 points, and commits PostgreSQL successfully. Immediately afterward, the process crashes **before the broker records the ACK**. The broker does not know the business work finished, so it may redeliver the same message. If the consumer runs `UPDATE accounts SET points = points + 50` again, the account ends up credited with 100 points.

This is not a broker bug: **at-least-once delivery** can result in multiple deliveries for the same event. What we need to guarantee is:

> For a valid **(processing group, eventId)** pair, the side effect written to that group's database is **committed at most once**, regardless of how many times the event is delivered.

The scope of this claim matters: we control the **shared database storing the inbox and business data**, without magically turning the network, JMS, or external HTTP calls into an exactly-once system.

### 1.1. Three identities often confused

| Identifier | Created by | Used for what? | Should it be the inbox key? |
|---|---|---|---|
| `eventId` | Producer/domain, stable across resends of the same event | Identifying the **unique business event** | **Yes**, combined with consumer namespace and, when needed, source |
| `JMSMessageID` | Assigned by JMS provider upon send | Tracing a message at the JMS level | **Insufficient**: a producer resend of the event can receive a new JMSMessageID |
| `JMSXDeliveryCount` / `JMSRedelivered` | Provider/broker | Hints about delivery count and redelivery | **No**: does not distinguish all business duplicates |

If the producer generates a new `eventId` on each retry of the same event, the inbox cannot tell it is a duplicate. Thus, a **stable identifier from the producer is a mandatory part of the contract**.

## 2. Inbox pattern: keeping processed markers in the same transaction as the business effect

The **inbox** table stores events that a consumer group has already successfully applied. In this example, the processing group is named `loyalty-projector`.

```mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant C as JMS consumer
    participant D as PostgreSQL
    B->>C: Deliver event E42
    C->>D: BEGIN
    C->>D: INSERT inbox (loyalty-projector, E42)
    D-->>C: Inserted (new event)
    C->>D: UPDATE loyalty_accounts +50
    C->>D: COMMIT database
    D-->>C: Commit OK
    C-->>B: JMS commit / ACK
```

What matters is not specifically whether `INSERT` comes before or after `UPDATE`, but that **both succeed or roll back in the same database transaction**. Recommended flow:

1. Validate the message, extract `consumerName`, `eventId`, and business data.
2. Start a DB transaction.
3. Attempt to **INSERT the inbox record** under a unique constraint.
4. If INSERT succeeds, apply the business change **inside that same DB transaction**.
5. If a previously committed duplicate exists, **do not apply the side effect again**; optionally verify a fingerprint to detect `eventId` reuse with mismatched payload.
6. Commit the DB transaction.
7. **Only after the DB commit succeeds**, acknowledge the JMS delivery (`Session.commit()` in this example).
8. If the DB transaction fails or its outcome is indeterminate, **do not ACK success**; let the broker redeliver and rely on the inbox to arbitrate.

### 2.1. Two invariants to prove

**Invariant 1 — uniqueness:** within the same consumer namespace, an `eventId` cannot have two committed inbox records.

**Invariant 2 — atomicity:** there is **no** state where "the inbox committed without the business change" or vice versa. They belong to the same transaction.

Combining both invariants, along with never ACKing JMS before DB commit, lets us survive most crashes/replays **without double-crediting points in the database**.

There is no shared transaction between JMS and PostgreSQL here. The design condition is: **DB commit first → JMS ACK second**, allowing some messages to be redelivered while blocking duplicate processing via the inbox.

## 3. PostgreSQL schema: unique key as the final arbiter

The example uses PostgreSQL to leverage `INSERT ... ON CONFLICT DO NOTHING`. This SQL **is not universal ANSI SQL**; MySQL, SQL Server, and other RDBMSs handle conflicts with different syntax.

```sql
CREATE TABLE loyalty_accounts (
    account_id UUID PRIMARY KEY,
    points BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT chk_points_nonnegative CHECK (points >= 0)
);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_consumer_inbox
        PRIMARY KEY (consumer_name, event_id)
);

-- Seed test data.
INSERT INTO loyalty_accounts (account_id, points)
VALUES ('00000000-0000-0000-0000-000000000001', 0)
ON CONFLICT (account_id) DO NOTHING;
```

### 3.1. Why is the key `(consumer_name, event_id)`?

The same `OrderPaid` event may be consumed by two subscriptions for **two different projections**, such as `billing-ledger` and `analytics-projector`. If the system-wide unique key were only `eventId`, the second consumer could assume the event was already processed and skip its work.

```text
eventId = E42
  |
  +--> consumerName=billing-ledger      -> processed once
  |
  +--> consumerName=analytics-projector -> processed once
```

**The idempotency boundary is each side effect to be guarded**, not necessarily the entire topic. Instances performing the same function (for example, three `loyalty-projector` workers) must use the **same `consumer_name`** to share deduplication state.

If `eventId` is only unique **within a producer's scope**, add `producer_id`/`source_system` to the primary key and keep it consistent across the contract. Do not change the key arbitrarily, as that would make old events look new.

### 3.2. Why add `payload_hash`?

An `eventId` reappearing with a **different** `accountId` or `points` is not a safe duplicate: the producer may have wrongly reused an ID, data may have been modified, or the message may have been tampered with.

Storing a fingerprint of **canonicalized** business fields enables detecting:

- **Same ID + same payload:** valid duplicate, skip side effect and ACK.
- **Same ID + different payload:** contract violation; **do not** silently ACK as a benign duplicate; raise an alert/quarantine.

A fingerprint does not replace digital signatures or producer authentication. It protects **consistency when an event ID is reused**.

### 3.3. Do not use `SELECT` followed by `INSERT` to arbitrate

A very common mistake:

```sql
-- BOTH workers may read "not found".
SELECT 1
FROM consumer_inbox
WHERE consumer_name = 'loyalty-projector'
  AND event_id = '11111111-1111-1111-1111-111111111111';

-- Then both execute the side effect before either INSERTs.
```

Between `SELECT` and `INSERT` lies a **race condition (TOCTOU)**. Even if code checks "event does not exist", two workers can both pass that check.

The right approach is to let the **unique index** decide inside the DB transaction:

```sql
INSERT INTO consumer_inbox (
    consumer_name, event_id, payload_hash
)
VALUES (
    'loyalty-projector',
    '11111111-1111-1111-1111-111111111111',
    '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef'
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

The application checks the **INSERTed row count**:

- `1`: this process won the right to process the event in this transaction.
- `0`: event already exists; **do not UPDATE business state again**.

**Never commit the inbox record early.** If the inbox insert commits independently and the business UPDATE then fails, the record will block redeliveries forever even though the work never completed.

## 4. Why is the unique constraint safe when two consumers process concurrently?

Consider two PostgreSQL transactions `T1` and `T2` at **READ COMMITTED** isolation, for the same event `E42` and same consumer namespace.

```mermaid
sequenceDiagram
    participant T1 as Worker 1 / T1
    participant DB as PostgreSQL unique index
    participant T2 as Worker 2 / T2
    T1->>DB: INSERT inbox(E42)
    DB-->>T1: 1 row inserted (uncommitted)
    T2->>DB: INSERT inbox(E42) ON CONFLICT DO NOTHING
    Note over T2,DB: Waits for T1's unique conflict outcome
    T1->>DB: UPDATE account +50; COMMIT
    DB-->>T1: Commit OK
    DB-->>T2: 0 rows inserted
    T2->>DB: SELECT hash, COMMIT (no UPDATE)
    DB-->>T2: Duplicate confirmed
```

If **T1 rolls back** instead of committing: T2 can proceed with a successful insert and T2 performs the UPDATE. Thus, an event is never "marked done" by a failed transaction.

**PostgreSQL note:** `INSERT ... ON CONFLICT DO NOTHING` may have to wait on another transaction inserting the same key. Under `READ COMMITTED`, a **separate `SELECT` after INSERT** can see the row just committed by the other transaction. Do not build solutions assuming identical behavior across all isolation levels or DBMSs; test against the actual database.

### 4.1. Locks and performance

A unique constraint solves **correctness**, but duplicates sharing an ID can contend on the same index key and wait on commits. Avoid holding transactions open too long:

- Validate the payload before opening the DB transaction.
- Perform only **internal database operations needing atomicity** inside the transaction.
- Avoid calling external APIs, waiting on HTTP, or sleeping while holding locks.
- Use connection pools, sensible timeouts, and monitor `lock wait`/deadlocks.
- On deadlock/serialization errors, roll back and let the message retry; never ACK early.

If one message generates too many DB writes, consider tuning batch sizes or reshaping data, but never split the inbox and the protected change into two separate transactions.

## 5. ACK boundary: database commit first, JMS commit second

The example uses a **JMS transacted session** to confirm consumption. `Session.commit()` here only commits the JMS part; it **does not** include `java.sql.Connection.commit()`.

```mermaid
flowchart TD
    R["JMS receives E42"] --> V["Validate data"]
    V --> TX["DB BEGIN"]
    TX --> INS{"INSERT inbox<br/>ON CONFLICT?"}
    INS -->|"New (1 row)"| UPDATE["UPDATE business data"]
    INS -->|"Duplicate (0 rows)"| CHECK["Verify payload_hash"]
    UPDATE --> DBC["DB COMMIT"]
    CHECK --> DBC
    DBC --> JMS["JMS Session.commit(): ACK"]
    UPDATE -->|"Error"| RB["DB ROLLBACK;<br/>JMS rollback"]
    CHECK -->|"Hash mismatch"| RB
    DBC -->|"Error / unknown"| RB
    JMS -->|"Error / disconnect"| RETRY["May redeliver;<br/>inbox blocks duplicate effect"]
```

### 5.1. Crash matrix to remember

| Failure timing | Possible DB state | What must the next delivery do? |
|---|---|---|
| Before INSERT inbox | Nothing written | Try processing as a new message |
| After INSERT but **before DB commit** | Transaction uncommitted; DB rolls back if connection dies | Retry; no committed inbox blocks it wrongly |
| After DB commit, **before JMS ACK** | Both inbox **and** business update committed | Receive duplicate, verify hash, **do not update again**, ACK |
| During `Session.commit()`, ACK outcome unknown | DB committed; JMS ACK may or may not have succeeded | If redelivered, inbox blocks duplication |
| After successful JMS ACK | DB committed | Broker no longer needs to redeliver from the queue because delivery completed |

**Never reverse the order to JMS ACK first → DB commit second.** If the worker dies between the two steps, the message may have left the queue while the DB remains un-updated — hard to recover via redelivery.

**No need** to pretend the two commits are an XA transaction: the inbox turns the non-atomic gap between DB and JMS into something **replay-safe** for DB side effects.

## 6. Java code: PostgreSQL inbox + JMS consumer

The example runs with this setup:

- Broker: ActiveMQ Classic or Artemis with an **OpenWire acceptor**, queue `loyalty.credit`.
- Client: `activemq-client` 5.x and `javax.jms` API.
- Database: PostgreSQL, schema from section 3.
- Producer sends a `MapMessage` with `eventId`, `accountId`, `points`; real applications may use `TextMessage` JSON/Protobuf while keeping the exact same inbox algorithm.
- DB transaction at `READ COMMITTED` isolation; one message is processed per dedicated DB transaction.
- Consumer uses `SESSION_TRANSACTED` to ACK after DB commit. Do not use `AUTO_ACKNOWLEDGE` because ACK may occur before DB business logic finishes.

### 6.1. Maven dependencies

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.5</version>
  </dependency>

  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
  </dependency>
</dependencies>
```

These are **pinned illustrative versions**, not claims of being the latest releases. Check compatibility/security against your project's JDK and broker. The code uses Java 11+ and `javax.jms`.

### 6.2. Complete consumer: `InboxConsumer.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.MapMessage;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Session;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class InboxConsumer {
    private static final String CONSUMER_NAME = "loyalty-projector";
    private static final String QUEUE = "loyalty.credit";

    private static final class Event {
        final UUID eventId;
        final UUID accountId;
        final long points;
        final String payloadHash;

        Event(UUID eventId, UUID accountId, long points) throws Exception {
            this.eventId = eventId;
            this.accountId = accountId;
            this.points = points;
            // Align canonical format with producer/schema.
            String canonical = "LoyaltyPointsCredited|1|"
                    + accountId + "|" + points;
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(
                    canonical.getBytes(StandardCharsets.UTF_8));
            StringBuilder hex = new StringBuilder(64);
            for (byte b : digest) {
                int n = b & 0xff;
                hex.append(Character.forDigit(n >>> 4, 16));
                hex.append(Character.forDigit(n & 0x0f, 16));
            }
            this.payloadHash = hex.toString();
        }
    }

    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String jdbcUrl = requiredEnv("JDBC_URL");
        String dbUser = requiredEnv("DB_USER");
        String dbPass = requiredEnv("DB_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        String brokerUser = System.getenv("BROKER_USER");
        String brokerPass = System.getenv("BROKER_PASSWORD");

        Connection jms = (brokerUser == null || brokerUser.isEmpty())
                ? factory.createConnection()
                : factory.createConnection(brokerUser, brokerPass);

        try {
            Session session = jms.createSession(
                    true, Session.SESSION_TRANSACTED);
            MessageConsumer consumer =
                    session.createConsumer(session.createQueue(QUEUE));
            try {
                jms.start();

                while (!Thread.currentThread().isInterrupted()) {
                    Message message = consumer.receive(5000);
                    if (message == null) {
                        continue;
                    }

                    try {
                        Event event = decodeAndValidate(message);
                        boolean fresh = applyToDatabase(
                                jdbcUrl, dbUser, dbPass, event);

                        // DB committed or duplicate verified.
                        session.commit(); // JMS ACK delivery.
                        System.out.println(
                                "eventId=" + event.eventId
                                + " applied=" + fresh);
                    } catch (Exception failure) {
                        System.err.println(
                                "Processing failed: " + failure);

                        // Do not ACK a message whose DB transaction failed.
                        try {
                            session.rollback();
                        } catch (JMSException rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                            throw failure; // Restart consumer/connection.
                        }

                        // JMS connection/session may be broken or
                        // commit outcome unknown: terminate process.
                        if (failure instanceof JMSException) {
                            throw failure;
                        }

                        // Production: classify permanent errors and
                        // bound retries; do not roll back infinitely.
                    }
                }
            } finally {
                try {
                    consumer.close();
                } finally {
                    session.close();
                }
            }
        } finally {
            jms.close();
        }
    }

    private static Event decodeAndValidate(Message message)
            throws Exception {
        if (!(message instanceof MapMessage)) {
            throw new IllegalArgumentException("Expected MapMessage");
        }

        if (!"LoyaltyPointsCredited".equals(
                message.getStringProperty("eventType"))
                || !message.propertyExists("schemaVersion")
                || message.getIntProperty("schemaVersion") != 1) {
            throw new IllegalArgumentException(
                    "Unsupported event contract");
        }

        MapMessage map = (MapMessage) message;
        Object eventId = map.getObject("eventId");
        Object accountId = map.getObject("accountId");
        Object points = map.getObject("points");

        if (!(eventId instanceof String)
                || !(accountId instanceof String)
                || !(points instanceof Long)) {
            throw new IllegalArgumentException("Invalid body types");
        }

        long n = (Long) points;
        if (n <= 0 || n > 100_000) {
            throw new IllegalArgumentException("Invalid points");
        }

        return new Event(
                UUID.fromString((String) eventId),
                UUID.fromString((String) accountId), n);
    }

    private static boolean applyToDatabase(
            String url, String user, String password, Event event)
            throws Exception {
        try (java.sql.Connection db =
                     DriverManager.getConnection(url, user, password)) {
            db.setTransactionIsolation(
                    java.sql.Connection.TRANSACTION_READ_COMMITTED);
            db.setAutoCommit(false);

            try {
                boolean fresh = reserveInbox(db, event);
                if (fresh) {
                    creditPoints(db, event);
                }
                db.commit(); // Inbox and point change commit together.
                return fresh;
            } catch (Exception failure) {
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static boolean reserveInbox(
            java.sql.Connection db, Event event) throws SQLException {
        String insert =
                "INSERT INTO consumer_inbox "
                + "(consumer_name, event_id, payload_hash) "
                + "VALUES (?, ?, ?) "
                + "ON CONFLICT (consumer_name, event_id) DO NOTHING";

        try (PreparedStatement ps = db.prepareStatement(insert)) {
            ps.setString(1, CONSUMER_NAME);
            ps.setObject(2, event.eventId);
            ps.setString(3, event.payloadHash);

            if (ps.executeUpdate() == 1) {
                return true; // Won processing right for new event.
            }
        }

        // Fresh SELECT under READ COMMITTED, after conflict
        // resolved; re-verify payload consistency.
        try (PreparedStatement ps = db.prepareStatement(
                "SELECT payload_hash FROM consumer_inbox "
                + "WHERE consumer_name = ? AND event_id = ?")) {
            ps.setString(1, CONSUMER_NAME);
            ps.setObject(2, event.eventId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                            "Inbox conflict but row not visible");
                }
                String storedHash = rs.getString(1).trim();
                if (!storedHash.equals(event.payloadHash)) {
                    throw new IllegalStateException(
                            "Same eventId with different payload");
                }
            }
        }
        return false; // Duplicate; do not credit points.
    }

    private static void creditPoints(
            java.sql.Connection db, Event event) throws SQLException {
        try (PreparedStatement ps = db.prepareStatement(
                "UPDATE loyalty_accounts "
                + "SET points = points + ? "
                + "WHERE account_id = ?")) {
            ps.setLong(1, event.points);
            ps.setObject(2, event.accountId);
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Account not found: " + event.accountId);
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalArgumentException(
                    "Missing environment variable " + name);
        }
        return value;
    }
}
```

**Important points to read in the code:**

- `decodeAndValidate` checks types, version, and values **before opening the DB transaction**. This contract is illustrative only; real applications must also authenticate producers, guard against oversized payloads, and enforce formal schemas.
- `reserveInbox` does not run `SELECT` before `INSERT`; the unique constraint arbitrates when multiple workers run concurrently.
- For a duplicate with a matching hash, the method **does not call** `creditPoints` yet still allows `session.commit()` to clear the duplicate delivery.
- If the account is not found, PostgreSQL rolls back **the inbox record as well**, so a retry after the account appears can still apply the event.
- If the DB commits but `session.commit()` fails, redelivery will see the inbox record and will not credit points again.
- The code intentionally opens a new DB connection per message to highlight transaction boundaries. Production should use connection pooling, timeouts, and transaction monitoring.
- **Invalid schema or same ID with different payload** cases require a quarantine/alerting policy. The catch block in the example rolls back to avoid falsely ACKing, but **you should not deploy infinite retries** for permanent errors.

### 6.3. Minimal producer for verification

Use a JMS producer like the one below (assuming `Connection`, `Session`, and queue `loyalty.credit` already exist):

```java
// Send session can also use transactions to commit explicitly.
Session sendSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);

javax.jms.Queue queue =
        sendSession.createQueue("loyalty.credit");
javax.jms.MessageProducer producer =
        sendSession.createProducer(queue);
producer.setDeliveryMode(javax.jms.DeliveryMode.PERSISTENT);

javax.jms.MapMessage event = sendSession.createMapMessage();
event.setString(
        "eventId", "11111111-1111-1111-1111-111111111111");
event.setString(
        "accountId", "00000000-0000-0000-0000-000000000001");
event.setLong("points", 50L);
event.setStringProperty(
        "eventType", "LoyaltyPointsCredited");
event.setIntProperty("schemaVersion", 1);

producer.send(event);
sendSession.commit();
```

This snippet is an illustrative producer fragment, **not a standalone Java file**; `connection` must be created and closed per the application's lifecycle, just like the consumer. To test producer-side duplicates, create a **new message with the same business fields and same `eventId`** and send it a second time. Do not simply call `producer.send(event)` after silently mutating `eventId`.

### 6.4. Verification results via SQL

After sending the same event twice and letting the consumer finish processing:

```sql
SELECT account_id, points
FROM loyalty_accounts
WHERE account_id = '00000000-0000-0000-0000-000000000001';

SELECT consumer_name, event_id, payload_hash, processed_at
FROM consumer_inbox
WHERE consumer_name = 'loyalty-projector'
  AND event_id = '11111111-1111-1111-1111-111111111111';
```

Expected with initial seed data `points=0`:

| Table | Result |
|---|---|
| `loyalty_accounts` | Final points **50**, not 100 |
| `consumer_inbox` | Exactly **1 row** for `(loyalty-projector, eventId)` |
| First processing log | `applied=true` |
| Duplicate delivery log | `applied=false` |

Results depend on conditions: clean queue, no other events updating the same account, and no out-of-scope consumers. If multiple distinct valid events credit points, a total exceeding 50 is right; reconciliation must rely on **event ID**, not solely on the final balance.

## 7. Fault and concurrency testing

### 7.1. Injecting crashes at exact boundaries

In an isolated test environment, you can construct these scenarios:

1. **Crash right after INSERT inbox before UPDATE:** stop the process or roll back the DB. After reconnecting, there is no committed inbox record; the event can be processed again.
2. **Crash after UPDATE but before DB commit:** PostgreSQL rolls back both UPDATE and INSERT; the event is not considered finished.
3. **Crash after DB commit but before JMS commit:** the event is redelivered, `reserveInbox` returns false, and no further UPDATE runs.
4. **Indeterminate DB commit outcome:** the driver throws after a dropped connection. Never ACK JMS; on replay, use the unique key to determine whether the DB committed or not.
5. **Two workers concurrently receive two messages with the same eventId:** run two consumer processes against the same DB. One transaction applies the side effect; the other waits on the unique conflict and skips.

**How to verify:** query inbox row count by key and the final points balance; do not rely solely on `JMSRedelivered`. Duplicates from producer resends can be **brand-new messages** with `JMSRedelivered=false`.

### 7.2. A test matrix for catching design flaws

| Scenario | Messages with same eventId | Inbox outcome | DB side effect |
|---|---:|---:|---|
| Initial send | 1 | 1 row | Points credited exactly once |
| Resend same eventId, same payload | 2+ | Still 1 row | No additional points |
| Two concurrent consumers, same eventId | 2 | Still 1 row | Only 1 transaction applied |
| DB error before commit | 1 | 0 committed rows | 0 committed changes |
| Crash after DB commit, before JMS ACK | Replay | 1 row | No duplicate credit |
| Same eventId but different `points` | 2 | 1 row | Second detects hash mismatch, applies nothing more |
| Two different consumer names | 1 event to 2 subscriptions | 2 rows (1 per namespace) | Each projection can apply its own side effect |

### 7.3. High-volume and concurrency testing

Send 100 physical messages sharing one `eventId` (with identical payload) and run multiple instances. Criteria: ultimately only **one** inbox record, account credited `points` exactly once, and no "duplicate key" errors misinterpreted as events needing re-crediting.

Do not test by having multiple threads share **a single JMS Session**; JMS sessions normally require sequential use. Each worker should manage its own session/connection lifecycle while sharing the database and consumer namespace.

## 8. Crucial pitfalls in real-world deployment

### 8.1. "Marking processed" in a separate transaction

**Wrong:**

```text
Transaction A:
  INSERT inbox(E42)
  COMMIT

Transaction B:
  UPDATE loyalty_accounts +50
  -- crash before COMMIT
```

Replays see `E42` in the inbox and skip the UPDATE even though points were never credited. This is a **false duplicate**. The fix is putting INSERT inbox and UPDATE in the **same transaction**.

### 8.2. Business effects in systems outside the database

If the consumer:

1. INSERTs inbox into PostgreSQL;
2. calls a payment API, sends an email, or writes to another database;
3. COMMITs PostgreSQL;

then the **PostgreSQL transaction does not encompass HTTP or other databases**. If the API succeeds but the DB rolls back, a replay can call the API a second time.

Solutions:

- External API supports an **idempotency key** derived from the event ID;
- persist the intent to perform the side effect in a **transactional outbox**, committed alongside inbox/business data; another worker sends to the external system with retries and idempotency;
- use a state machine/saga with compensation if the side effect cannot be made fully idempotent.

Never claim that an inbox table guarantees exactly-once for **every** side effect outside the transaction boundary.

### 8.3. Purging the inbox too early

The inbox grows continuously so retention/partitioning is needed, yet deleting records before messages might be replayed **opens the door to old duplicates**.

Example:

```text
Day 1: E42 succeeds, inbox stores E42.
Day 8: Job deletes E42 after 7 days.
Day 10: A DLQ is redriven, replaying E42.
Day 10: E42 missing from inbox -> side effect applied again.
```

Retention must cover the **entire possible replay window**: broker lag, DLQ, backup restores, manual redrive schedules, and producer retries. If a finite safe limit cannot be set, use long-lived identifiers/tombstones or another business uniqueness mechanism.

### 8.4. Inbox does not solve ordering by itself

Two events with **different** IDs can arrive out of order, such as `AccountCreated` and `PointsCredited`. The inbox only removes duplicates with the **same ID**; it does not prevent a newer event from arriving before an older event.

If correctness depends on ordering, use `aggregateId`, `sequence`/version, and version-checked updates, or broker-supported partitioning/ordering keys. Never treat the inbox as a substitute for domain ordering.

### 8.5. Same event ID, different meaning

A source might accidentally emit two messages with the same ID but different payloads. If you merely run `ON CONFLICT DO NOTHING` and ACK, the consumer will **silently drop changes** or hide producer bugs. The lab uses `payload_hash` to catch discrepancies, though you still need alerting/quarantine and explicit resolution rules; do not let permanent exceptions spin infinitely in a hot queue.

### 8.6. Sensitive data and multi-tenancy

Avoid storing entire payloads containing sensitive data in the inbox when the sole purpose is deduplication. Store `eventId`, consumer namespace, fingerprint, timestamp, and minimal tracing metadata.

In multi-tenant setups, if `eventId` is only unique per tenant or source, add `tenant_id`/`source_system` to the unique key; use parameterized SQL and proper DB permissions. Avoid logging account balances, tokens, or PII in duplicate logs unnecessarily.

## 9. Observing and operating the inbox

Measure at minimum:

| Metric / event | Meaning |
|---|---|
| `inbox_inserted_total` | New events actually applied |
| `inbox_duplicate_total` | Replayed or duplicate events safely skipped |
| `inbox_payload_conflict_total` | Same ID with different business payload — requires alert |
| `inbox_tx_failure_total` | DB transaction errors, message not ACKed |
| `inbox_db_commit_latency` | Transaction latency including unique index + business update |
| `inbox_lock_wait` | Contention when multiple workers process the same key |
| `jms_redelivery_total` | Hint of broker redeliveries; does not replace business duplicate counts |
| `inbox_oldest_processed_at`, table size | Basis for safe retention/purging |

A diagnostic checklist when "points were credited twice":

1. Pull both business-effect logs and check whether **`eventId`** matches.
2. If IDs differ: check whether the producer regenerated events/IDs on retry; the inbox cannot tell two IDs represent the same transaction.
3. If IDs match: verify **`consumer_name`**, tenant/source namespace, and actual DB keys.
4. Verify whether inbox INSERT and business UPDATE shared the same DB connection/transaction.
5. Check whether any purge/restore job removed the inbox row.
6. Check whether the side effect happened via HTTP or another database.
7. Verify workers share the same primary DB and unique index; a read replica cannot arbitrate deduplication writes.

Keep sufficient logs to reconcile against broker deliveries without turning `JMSXDeliveryCount` into the sole source of truth for business duplication.

## 10. Applied questions

1. Why is `SELECT inbox` followed by `INSERT inbox` unsafe when two workers run in parallel, even if each uses a transaction?
2. A consumer INSERTs into the inbox and COMMITs, then executes the business UPDATE afterward. It dies between the two steps. When the broker redelivers, what happens?
3. The DB commits, then `Session.commit()` throws `JMSException` due to a lost connection. Should you ACK, roll back, or exit and reconnect? What is the inbox's role?
4. Two services, `billing-ledger` and `analytics-projector`, both receive an event. Why might a unique key on `eventId` alone cause one service to miss the event?
5. Same `eventId` but different `points`. If the system only uses `ON CONFLICT DO NOTHING`, what business error gets masked?
6. A payment API outside PostgreSQL succeeded, but the consumer crashed before DB commit. Does the inbox guarantee the API will not be called again? What mechanism must be added?
7. Why can purging the inbox after 7 days be dangerous if a DLQ is redriven after 30 days?
8. Write a test with two JVM consumers and 100 duplicate-ID messages proving that only one business update commits.

## 11. References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — JMS/Jakarta acknowledgment and transacted sessions; align `javax.jms`/`jakarta.jms` namespace with client.
- [PostgreSQL — INSERT, ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — atomic insert and unique conflict handling.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — `READ COMMITTED`, concurrent transactions, and visibility.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — primary key, unique, and check constraints.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — cases where the broker can redeliver messages.
- [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — redelivery and dead-letter behavior.

**Conclusion:** An idempotent consumer does not need to prevent the broker from delivering duplicates. What must be guaranteed is **a stable event ID**, a **properly scoped unique constraint**, and **INSERTing the inbox alongside the business UPDATE in one DB transaction**. Only ACK JMS after the DB commits. When a crash or worker contention occurs, subsequent processing sees the committed inbox record and skips the side effect, enabling the system to achieve an **effectively-once database effect** within its designed boundaries — not exactly-once delivery or atomic transactions across all external systems.
