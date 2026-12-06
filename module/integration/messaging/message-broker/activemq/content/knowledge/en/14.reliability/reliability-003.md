# Why a persistent message does not automatically guarantee once-only business processing

> **Chapter:** Reliability  
> **Scope:** Apache ActiveMQ Classic and ActiveMQ Artemis with queues/JMS: the boundary between **durable message storage**, **message receipt acknowledgment**, and **business effects** in a database or external service. The focus is on failure points, *at-least-once*, *idempotency*, transactional outbox/inbox, and verification. Java examples use **ActiveMQ Classic 5.x + `javax.jms`** and PostgreSQL.

## 1. The problem is not whether the broker stores the message

Suppose a message `PointsAwarded(eventId=E-42, accountId=A-9, points=5)` is received. The consumer adds 5 points to the account in PostgreSQL. The producer sends with `DeliveryMode.PERSISTENT` and the broker confirms acceptance. Even if the broker saves the message on disk, there are still two **different** questions:

1. **Is the message retained by the broker and continued to be delivered according to messaging semantics?**
2. **Is account A-9 guaranteed to be credited with 5 points *once* even if the producer, consumer, or network encounters a failure?**

`PERSISTENT` mainly addresses question (1); **it does not solve question (2) by itself**. To answer (2), you must examine the **database** transaction boundary, the **JMS session** ACK/commit action, and the fact that the same **business event** can be resent by the producer.

```mermaid
flowchart LR
    A["Application creates event"] -->|"send PERSISTENT"| B[("ActiveMQ queue + store")]
    B -->|"deliver"| C["JMS consumer"]
    C -->|"BEGIN / UPDATE / COMMIT"| D[("PostgreSQL")]
    C -->|"ACK or JMS commit"| B
    A -.->|"Timeout: resend?"| B
    B -.->|"Not ACKed: redeliver"| C
```

**Early conclusion:** *at-least-once* message delivery + **idempotent** business processing is the pragmatic implementation approach for many database-backed workflows. If the business requires stronger guarantees, you must precisely describe the resources enrolled in a distributed transaction, its costs, and any effects outside it.

### 1.1 Separating three guarantees often conflated into "exactly once"

| Layer | Right question | What must not be inferred |
|---|---|---|
| **Producer → broker** | Has a `SEND` or JMS `Session.commit()` been accepted and stored by the broker under the appropriate policy/persistence? | Producer receiving success does not mean the consumer has finished processing. |
| **Broker → consumer** | Has the message been dispatched, is it in-flight, has it been ACKed, or has the receive transaction committed? | Successful delivery is not synonymous with database commit. |
| **Consumer → business** | How many times did the effect on the database, payment, email, or HTTP API actually happen? | Successful JMS ACK does not prove all effects outside the broker occurred exactly once. |

You must define **"once" at which level**: once per broker dispatch, once per consumer method call, or once per balance change recorded in the system of record. A real system may process a message **multiple times** while achieving **one business effect** through an idempotency key.

## 2. What does `DeliveryMode.PERSISTENT` protect?

In JMS, a producer can request persistent delivery:

```java
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage(payload));
```

The intent is for the broker to store the message for better recovery after a broker failure, within the scope of the provider, destination, and persistence configuration. With **ActiveMQ Classic**, the broker may use KahaDB or another persistence adapter; **Artemis** has its own journal/storage mechanism and HA/paging settings. Actual guarantees must be verified against the version, disk durability, flush/sync, connection protocol, and redundancy topology.

Conditions that change the outcome:

- **Sending in a JMS transacted session:** the message is not considered fully published before **`session.commit()` succeeds**. Calling `send()` alone and dropping out of the session does not equal commit.
- **Send succeeds but response is lost:** the broker may have stored the message while the producer only sees a timeout/disconnect. The producer cannot infer from a timeout that the broker definitely did not receive it.
- **TTL/expiration:** a persistent message can still expire per policy; it is not a promise of eternal storage.
- **Address/subscription:** a persistent topic message **does not automatically create a durable subscription** for a non-existent subscriber; queues and topics have different distribution lifecycles.
- **Storage/HA failures:** disk corruption, misconfigured persistence, improper replication, or administrative data deletion can still break recoverability.
- **Consumer ACK/commit:** once the broker records the message as consumed, the message may be removed from the queue even if external business work is not yet safe.

Therefore, the accurate statement is **"persistent delivery supports message durability inside the broker according to the semantics and configuration in use"**, not **"the broker guarantees exact-once business effects"**.

## 3. Analyzing consumer crash windows

Consider the best sequence when a consumer processes a message and updates a database:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: Deliver E-42
    C->>D: BEGIN
    C->>D: Dedupe E-42 + add points
    D-->>C: DB COMMIT succeeded
    C->>B: JMS session.commit / ACK
    B-->>C: JMS commit succeeded
```

**DB commit** and **JMS commit** are **two independent transactions** unless a genuine distributed coordinator is used. Because two ordinary calls cannot make these two actions atomic, a time gap always exists between them.

### 3.1 Scenario matrix

| Failure timing | Possible state | Risk | Solution |
|---|---|---|---|
| Consumer dies **before DB commit** | DB rolls back; JMS not ACKed | Message is redelivered, usually desirable | Explicit DB transaction, JMS rollback, bounded retries |
| DB commit succeeds, consumer dies **before JMS commit** | DB effect exists; broker has not confirmed consumption | Message redelivered → **duplicate execution** | Inbox/dedupe by `eventId` in the **same DB transaction** as the effect |
| Consumer sends JMS commit, **response lost** | Broker may or may not have committed | Uncertain whether message will return | Do not infer state from exception; idempotency tolerates both outcomes |
| JMS ACK/commit first, DB commit second and DB fails | Broker may have removed message, DB unchanged | **Loss of business effect** | Do not ACK before business updates are safe |
| Consumer receives message then TCP drops | Broker may detect dead connection late | Work may be redelivered to another consumer while old worker still runs | DB unique constraint, locks/versions/fencing if needed |
| Message retried many times then moved to DLQ | Business incomplete while main queue no longer has the message | Missed if only monitoring the main queue | DLQ alerts, triage/fix/replay workflow, reconciliation |

**Counterexample:** if a 5-point credit commits to the DB, but the JMS ACK fails, the same persistent message can be redelivered. The broker **is not wrong**: from the broker's perspective, the message has not been acknowledged. If the consumer adds another 5 points without checking `eventId`, the account receives **10 points**, even though both deliveries had delivery mode `PERSISTENT`.

### 3.2 Why changing the ACK mode is still not enough

| Receive mode | JMS/ACK boundary | Limitation with business DB |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | With synchronous `receive()`, the message is auto-ACKed per provider semantics when the receive operation completes. | May ACK **before** the application runs the DB transaction after `receive()`. |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()`. | ACK in this session mode typically carries **cumulative** semantics for messages received in the session, not an atomic DB commit. |
| `SESSION_TRANSACTED` | `session.commit()` confirms the JMS transaction; `rollback()` lets the broker redeliver per policy. | Only makes **JMS operations within the session** atomic; does not automatically include JDBC transactions. |
| XA/JTA 2PC when properly configured | Coordinator manages enlisted XA resources, e.g., XA DB + XA JMS. | Complex for availability, recovery, and performance; non-XA side effects remain uncovered. |

With a transacted session, the JMS session's `commit()` determines the ACK for messages received in that transaction. If the application reads multiple messages before committing once, the ack/rollback scope can cover **the whole batch**, so transaction boundaries must be placed appropriately. Do not interpret `Message.acknowledge()` in `SESSION_TRANSACTED` as a substitute for `session.commit()`.

## 4. Producers can also create duplicate messages

Even if the consumer never receives **the same physical message** twice, the producer can still **send two physical messages for the same event**:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    P->>B: SEND E-42 (PERSISTENT)
    B->>B: Store E-42
    B--xP: Response lost / TCP timeout
    Note over P: Unknown whether broker stored it
    P->>B: Retry SEND E-42
    B->>B: May store a second message
    B-->>P: Success
```

JMS `JMSMessageID` can differ between two `send` calls; it is a provider-assigned message identifier, **not a reliably stable business idempotency key**. If the producer generates a new `eventId` on each retry, the consumer **cannot** tell that they represent the same logical transaction.

The design should:

1. Generate a stable `eventId` **inside the business transaction** or before the retry loop, and persist it.
2. Reuse the same `eventId` if an already-originated logical event must be resent.
3. Accept that two `send` calls may both succeed at the messaging layer.
4. Have the consumer deduplicate at the business layer and guard all critical side effects.

Some ActiveMQ versions have **broker/client** duplicate detection (e.g., Artemis supports a dedicated duplicate ID in a message property), but they have their own scope, cache state, HA rules, and limitations. **Do not use broker-side dedup as sole proof that "customers are never charged twice."** Proper business-key idempotency at storage is required.

## 5. Inbox: making database effects genuinely idempotent

The most important solution when a consumer updates **a relational database** is storing the **processed marker** and the **business change** in the **same database transaction**.

### 5.1 Minimal tables and constraints

PostgreSQL illustration:

```sql
CREATE TABLE IF NOT EXISTS loyalty_points (
    account_id VARCHAR(64) PRIMARY KEY,
    points BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS processed_events (
    handler VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (handler, event_id)
);
```

The **`(handler, event_id)`** key lets **each handler type** record its own processing state. If two *different* business consumers both need to process `E-42` (e.g., one credits points and another sends notifications), system-wide deduplication by `event_id` alone would wrongly block a legitimate handler.

### 5.2 Transaction for processing an event

```sql
BEGIN;

-- Unique claim for handler; row count = 1 if new, = 0 if already present.
INSERT INTO processed_events(handler, event_id)
VALUES ('loyalty-points-v1', :event_id)
ON CONFLICT DO NOTHING;

-- ONLY IF the insert above created exactly one row:
INSERT INTO loyalty_points(account_id, points)
VALUES (:account_id, :points)
ON CONFLICT (account_id)
DO UPDATE SET points = loyalty_points.points + EXCLUDED.points;

COMMIT;
-- Call JMS session.commit() only after a safe DB commit.
```

Both **claim** and **add points** must live in the **same transaction**. You must read the **actual inserted row count** (or `RETURNING`) to decide whether to run the update. The SQL above is a conditional illustration; **do not run it verbatim unconditionally while ignoring the row count**, as that would add points even when the event already exists.

### 5.3 Why not `SELECT` then `UPDATE` then `INSERT`?

Two consumers can both check at the same time:

```text
T1: SELECT event_id=E-42 → not seen
T2: SELECT event_id=E-42 → not seen
T1: UPDATE balance +5
T2: UPDATE balance +5
```

This is a **check-then-act** race. A DB unique constraint is a stronger coordination mechanism: only one transaction can claim the same `(handler,event_id)` successfully. The other transaction waits or receives the appropriate conflict, and then **does not execute the business effect**. Do not rely on an in-JVM mutex lock if multiple replicas run.

**ID immutability:** the same `eventId` must represent **the same event and the same business content** across all retries. If a source can send different payloads while keeping the same ID, the consumer must not silently treat the new copy as a valid duplicate; you can also store a canonicalized content hash in the inbox, compare on conflict, and raise an inconsistent-data alert. A unique key guards against duplicate effects, not against payload authenticity issues.

**Important limitation:** the inbox pattern above protects **effects belonging to the same database**. If the handler also sends an email, calls a payment API, or writes to another database **outside this transaction**, that action can still be duplicated or missed. For side effects outside the DB, you need a dedicated outbox, an idempotency key at the target API, or a workflow/saga with durable state and reconciliation.

## 6. Java 17 lab: two JMS messages, one point credit

Experiment objective: send **two physical messages with the same `eventId`** to a persistent queue; the consumer receives both, yet PostgreSQL credits points **only once**. Then simulate a crash **right after DB commit and before JMS commit**; observe that the same message can be redelivered without adding points again.

The lab uses:

- **ActiveMQ Classic 5.x** with OpenWire at `tcp://127.0.0.1:61616`.
- PostgreSQL with a test database/user and privileges to create the tables below.
- **JDK 17** and Gradle 8.x, using `javax.jms` because Classic client 5.x is used.
- Lab queue `lab.reliability.points` auto-created or pre-authorized; do **not** run against real organizational queues/DBs.

### 6.1 Structure and build

```text
reliability-once/
├── settings.gradle
├── build.gradle
└── src/main/java/lab/OnceEffectLab.java
```

`settings.gradle`:

```groovy
rootProject.name = 'reliability-once'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    runtimeOnly 'org.postgresql:postgresql:42.7.5'
}

application {
    mainClass = 'lab.OnceEffectLab'
}
```

Dependency versions are pinned as **API illustration inputs**, not claims that they are security-patched or compatible with every current broker release. Check compatibility and advisories before production use.

### 6.2 Java producer/consumer code

Create `src/main/java/lab/OnceEffectLab.java`:

```java
package lab;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class OnceEffectLab {
    private static final String QUEUE = "lab.reliability.points";
    private static final String HANDLER = "loyalty-points-v1";
    private static final ObjectMapper JSON = new ObjectMapper();

    public record PointsAwarded(
            UUID eventId, int schemaVersion, String accountId, int points) {
    }

    private OnceEffectLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && "send".equals(args[0])) {
            send(UUID.fromString(args[1]));
        } else if (args.length == 1 && "consume".equals(args[0])) {
            consume();
        } else {
            System.err.println("Usage: send <uuid> | consume");
        }
    }

    private static Connection newJmsConnection() throws JMSException {
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        if (user != null && !user.isBlank()) {
            return factory.createConnection(user, pass);
        }
        return factory.createConnection();
    }

    private static void send(UUID eventId) throws Exception {
        Connection jms = newJmsConnection();
        try {
            Session session = jms.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    PointsAwarded event =
                            new PointsAwarded(eventId, 1, "acct-demo", 5);
                    TextMessage msg = session.createTextMessage(
                            JSON.writeValueAsString(event));
                    msg.setStringProperty("eventId", eventId.toString());
                    producer.send(msg);
                    session.commit(); // Commit message to JMS broker.
                    System.out.println("JMS PUBLISHED: " + eventId);
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            jms.close();
        }
    }

    private static void consume() throws Exception {
        String dbUrl = env("DB_URL",
                "jdbc:postgresql://127.0.0.1:5432/lab");
        String dbUser = env("DB_USER", "labuser");
        String dbPassword = System.getenv("DB_PASSWORD");

        Connection jms = newJmsConnection();
        try {
            Session session = jms.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                MessageConsumer consumer = session.createConsumer(queue);
                try (java.sql.Connection db = DriverManager.getConnection(
                        dbUrl, dbUser, dbPassword)) {
                    db.setAutoCommit(false);
                    jms.start();
                    System.out.println("Listening on " + QUEUE);
                    for (;;) {
                        Message received = consumer.receive(5000);
                        if (received == null) {
                            continue;
                        }

                        boolean dbCommitted = false;
                        try {
                            if (!(received instanceof TextMessage)) {
                                throw new IllegalArgumentException(
                                        "Expected TextMessage");
                            }
                            String body = ((TextMessage) received).getText();
                            if (body == null || body.length() > 8192) {
                                throw new IllegalArgumentException(
                                        "Missing/oversized body");
                            }
                            PointsAwarded event = JSON.readValue(
                                    body, PointsAwarded.class);
                            validate(event);
                            boolean firstTime = applyOnce(db, event);
                            db.commit(); // Commit marker + points in one DB tx.
                            dbCommitted = true;
                            System.out.println("DB COMMITTED " + event.eventId()
                                    + " firstTime=" + firstTime);

                            // LAB only: simulate JVM dying after DB commit
                            // but before JMS commit. Remove this var when rerunning.
                            if ("true".equalsIgnoreCase(env(
                                    "LAB_CRASH_AFTER_DB_COMMIT", "false"))) {
                                Runtime.getRuntime().halt(77);
                            }

                            session.commit(); // ACK message via JMS tx.
                            System.out.println("JMS ACKED " + event.eventId());
                        } catch (Exception error) {
                            if (!dbCommitted) {
                                try {
                                    db.rollback();
                                } catch (Exception rollbackDb) {
                                    error.addSuppressed(rollbackDb);
                                }
                            }
                            try {
                                session.rollback();
                            } catch (JMSException rollbackJms) {
                                error.addSuppressed(rollbackJms);
                            }
                            System.err.println("FAILED: " + error.getMessage()
                                    + ", dbCommitted=" + dbCommitted);
                            Thread.sleep(500); // Avoid tight error loop.
                        }
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            jms.close();
        }
    }

    private static boolean applyOnce(
            java.sql.Connection db, PointsAwarded event) throws Exception {
        int inserted;
        try (PreparedStatement claim = db.prepareStatement(
                "INSERT INTO processed_events(handler, event_id) "
                + "VALUES (?, ?) ON CONFLICT DO NOTHING")) {
            claim.setString(1, HANDLER);
            claim.setObject(2, event.eventId());
            inserted = claim.executeUpdate();
        }
        if (inserted == 0) {
            return false; // Event already processed by this handler.
        }
        if (inserted != 1) {
            throw new IllegalStateException("Unexpected claim row count");
        }
        try (PreparedStatement update = db.prepareStatement(
                "INSERT INTO loyalty_points(account_id, points) "
                + "VALUES (?, ?) ON CONFLICT (account_id) DO UPDATE "
                + "SET points = loyalty_points.points + EXCLUDED.points")) {
            update.setString(1, event.accountId());
            update.setInt(2, event.points());
            if (update.executeUpdate() != 1) {
                throw new IllegalStateException("Point update failed");
            }
        }
        return true;
    }

    private static void validate(PointsAwarded event) {
        if (event == null
                || event.eventId() == null
                || event.schemaVersion() != 1
                || event.accountId() == null
                || !event.accountId().matches("acct-[a-z0-9-]{1,24}")
                || event.points() < 1 || event.points() > 100) {
            throw new IllegalArgumentException("Invalid event");
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**Key points in the code:**

1. `send()` uses `PERSISTENT` and **JMS `Session.commit()`**. It only finalizes the broker side and does not update `loyalty_points`.
2. The consumer receives with `SESSION_TRANSACTED` and commits **JDBC before JMS**. This prevents early ACK followed by lost business work, though it can produce redeliveries after DB commit.
3. `processed_events` has a **unique primary key** on `(handler, eventId)`. Only the transaction whose claim succeeds adds points. On duplicates, the consumer still commits JDBC and JMS, but **does not add points again**.
4. Both JDBC statements run in the **same DB transaction**. If adding points fails, the marker also rolls back, avoiding a false "processed" record.
5. `LAB_CRASH_AFTER_DB_COMMIT` is solely for inducing a crash in the **lab**; it must not appear in production. `Runtime.halt()` terminates the JVM immediately without running shutdown hooks or finally blocks, simulating process loss.
6. The program does not implement full DLQ/poison-message handling; the broker must have redelivery limits and a DLQ policy, and the consumer must classify invalid data errors rather than looping forever.

### 6.3 Running and verifying no double point credit

First create the tables from section `5.1` in the lab database and prepare the Classic broker. Set `DB_URL`, `DB_USER`, `DB_PASSWORD`, and if the broker uses authentication, `BROKER_URL`, `BROKER_USER`, `BROKER_PASSWORD` in the terminal running the consumer. Illustrative commands using an installed Gradle:

```bash
gradle run --args="send 11111111-1111-4111-8111-111111111111"
gradle run --args="send 11111111-1111-4111-8111-111111111111"
gradle run --args="consume"
```

The two sends are **two JMS messages** with the same `eventId`. In the consumer log, expect one `firstTime=true` and one `firstTime=false` (order/timing depends on the broker). Stop the consumer after reading both messages and check:

```sql
SELECT account_id, points
FROM loyalty_points
WHERE account_id = 'acct-demo';

SELECT handler, event_id, processed_at
FROM processed_events
WHERE event_id = '11111111-1111-4111-8111-111111111111';
```

Expected: `acct-demo` has **5 points**, and exactly one marker for `loyalty-points-v1`/this event, **not 10 points**. If you tested with the same event ID earlier, both runs may show `firstTime=false`: use a new event UUID or a clean lab DB environment; **do not delete production data**.

**Crash window test:** pick a new `eventId`. Run the consumer with `LAB_CRASH_AFTER_DB_COMMIT=true`, send an event, and observe the JVM exiting after the `DB COMMITTED` line but before `JMS ACKED`. Restart the consumer **without the crash variable** and wait for the broker to redeliver. Once the broker detects the lost connection and redelivers the message, `firstTime=false`; the database still credits points only once. Redelivery timing/ability depends on timeouts, prefetch, connection detection, and broker policy.

**Scope of the test:** the program demonstrates a **business effect in one PostgreSQL DB**; it does not prove effects on APIs/email, does not prove the broker can never lose data, and lacks a poison-message classifier. Never use `Runtime.halt()` in real applications or infrastructure.

## 7. Outbox: avoiding event loss when producer business state has committed

The consumer inbox only solves the **receiving side**. A similar failure occurs on the **sending side**:

```text
1. Producer DB COMMITs a new order.
2. Producer prepares to SEND OrderCreated.
3. JVM dies before the broker receives the message.
=> The order exists, but the event was never published.
```

Reversing the order to SEND before DB commit creates the opposite risk: **an event published for uncommitted work**. Therefore, **transactional outbox** writes business data and the record to be published **in the same DB transaction**, and a relay sends the message asynchronously.

```mermaid
flowchart LR
    S["Business service"] -->|"DB tx: business + outbox"| DB[("Database")]
    DB --> R["Outbox relay"]
    R -->|"PERSISTENT send"| B[("ActiveMQ")]
    B -->|"At-least-once"| C["Idempotent consumer"]
    C -->|"Inbox + business tx"| CD[("Consumer DB")]
```

Example outbox schema:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ NULL
);

BEGIN;
-- Perform INSERT/UPDATE of business data in the same transaction.
INSERT INTO outbox_events(event_id, event_type, payload)
VALUES (:event_id, 'OrderCreated', :event_json);
COMMIT;
```

The relay reads rows with `published_at IS NULL`, sends them to ActiveMQ using `PERSISTENT`, and writes `published_at` only after obtaining the publish/commit outcome per design. **A failure window still exists:** the relay commits the message to the broker but crashes before writing `published_at`; another relay will resend the **same `eventId`**. It is the **consumer inbox** that handles this duplication.

**Outbox is not exactly-once delivery.** It provides **no missed events after DB commit** assuming a working relay, durable outbox storage, retries, and proper operations; in return, deliveries may duplicate. You must plan record polling, retry/backoff limits, concurrency locks or `SKIP LOCKED`, monitoring of unpublished outbox age, and reconciliation across broker downtime.

### 7.1 There is no single transaction for every side effect

Even when DB inbox/outbox work correctly, a consumer might:

- Update the DB once and then **send an email twice** if the email is sent before recording the marker.
- Call a payment system, hit a timeout while the partner already processed it, and then **call again** without an idempotency key.
- Write to DB A but fail on DB B in a long-running workflow.

The solution depends on the effect: target APIs supporting durable **idempotency keys**, outboxes for outbound side effects, workflow/saga state, reconciliation, and compensation. Do not call everything "JMS exactly-once" when only local broker transactions exist.

## 8. Does XA/JTA make the problem disappear?

In theory, **XA/JTA two-phase commit** can coordinate an **XA JMS resource** and an **XA JDBC resource** inside the same global transaction. When both resources and the transaction manager are properly configured, the coordinator executes prepare/commit via the 2PC protocol to narrow the non-atomic boundary between JMS ACK and DB update.

However:

| Aspect | What to understand before choosing XA |
|---|---|
| Configuration | Must use proper `XAConnectionFactory`/XA-capable resources, a transaction manager, and recovery logs; ordinary `Session.SESSION_TRANSACTED` **is not** XA. |
| Failures | In-doubt transactions, recovery, heuristic outcomes, and disconnects must still be monitored and handled. |
| Performance | Extra round trips, logging, longer resource locking, and potentially reduced availability if the coordinator fails. |
| Scope | Does not automatically cover email, HTTP APIs, filesystems, or external systems not participating in XA. |
| Business duplicates | Producer retries producing **two physical events** can still occur; business identifiers/idempotency remain necessary. |

In many ActiveMQ + PostgreSQL integrations, **local transactions + inbox/outbox** are simpler and easier to operate than XA. XA remains an option when atomicity across specific XA resources is genuinely required, the team has operational capability for a transaction coordinator, and evidence shows it meets SLOs.

## 9. Classic and Artemis: verifying actual durability instead of inferring from PERSISTENT

You do not need to memorize every broker setting to answer this article's questions. You only need to recognize variables that affect test results:

| Topic | ActiveMQ Classic | ActiveMQ Artemis |
|---|---|---|
| Illustrative Java API | `org.apache.activemq:activemq-client` Classic 5.x branch, `javax.jms` | Has Core/JMS variants; Jakarta client uses `jakarta.jms` with corresponding artifact |
| Store/persistence | Typically **KahaDB** or another configured adapter | Journal and separate persistence/paging/HA configurations |
| Durable send | `DeliveryMode.PERSISTENT`, transaction commit, and store policy | JMS persistent or Core durable message per client/protocol, commit, and broker policy |
| Consumer ACK | JMS ACK/transacted session; redelivery policy may involve client/broker | JMS ACK/transacted session; address settings for redelivery/DLQ |
| Duplicate detection | Separate client/broker mechanisms/extensions depending on version; not business exactly-once | Built-in broker **duplicate detection** using a dedicated ID property; does not replace DB inbox |
| HA/restart | Must check store, failover transport, network of brokers, TTL | Must check shared-store/replication, failover, live/backup, TTL |

A verification procedure suitable for **both** brokers:

1. Send a `PERSISTENT` message to the lab queue and verify the producer observes the send/commit outcome.
2. Without running a consumer, restart the **exact broker** cleanly and check whether the message remains on the queue.
3. Run a consumer in `SESSION_TRANSACTED`, rolling back before commit; observe redelivery according to policy.
4. Let the DB commit, then terminate the consumer before JMS commit; verify redelivery occurs while the business effect **is not applied twice**.
5. Resend the **same `eventId`** as two distinct JMS messages; verify only one business effect occurs.
6. Trigger invalid-data errors up to the redelivery limit and observe the DLQ/alerting so tasks do not vanish unhandled.

**Do not** conclude "persistent is definitely safe across every failure" from a clean restart test alone. Proving durability requires testing storage failures, broker crashes, HA failover, high load, disk pressure, failover mid-commit/ACK, and measuring message loss/duplicates within acceptable bounds.

## 10. Observing the system to distinguish loss from duplication

A reliable application should expose metrics **on both the broker and the database**:

| Metric | What question does it answer? |
|---|---|
| Producer publish success/timeout/unknown | How many sends were confirmed vs indeterminate? |
| Outbox oldest unpublished age | How long since DB commit has an event remained unsent by the relay? |
| Broker enqueue/dequeue/queue depth/in-flight | Are messages waiting, dispatched, or ACKed? |
| Redelivery count, `JMSRedelivered` / delivery count | How many messages are being redelivered? |
| Inbox claimed vs duplicate/conflict | How many events produced new business effects vs were safely skipped? |
| DB transaction error/latency | Why are consumers rolling back or processing slowly? |
| DLQ depth/oldest age | Are there events needing investigation/replay or sitting forgotten? |
| Business reconciliation | Do total valid events and total DB effects match business rules? |

Do not rely solely on `JMSRedelivered=true` for idempotency: two messages resent by a producer can **both be first deliveries** with `JMSRedelivered=false`, yet share the same `eventId`. Conversely, redelivered messages do not always preserve identical metadata across every protocol/bridge. **A stable business ID + unique constraint** is the real deduplication proof at storage.

When replaying from a DLQ, keep the **logical event's** original `eventId` so deduplication works. If correcting a payload changes its business meaning, use an explicit versioning/correction process rather than assigning a new event ID and re-applying the old effect.

## 11. False claims and accurate rewrites

| False claim | Accurate understanding |
|---|---|
| "Sent PERSISTENT, so users are only credited once." | PERSISTENT governs broker message durability; business logic needs inbox/idempotency. |
| "Once the DB commits, the broker knows the job is done." | The broker only knows JMS ACK/commit; it cannot observe JDBC transactions. |
| "Switching to CLIENT_ACKNOWLEDGE gives exactly-once." | ACK remains independent of the DB; effects can still duplicate or be lost if boundaries are misplaced. |
| "A transacted JMS session shares a transaction with PostgreSQL." | A local JMS transaction does not include JDBC; proper XA/JTA is needed to enlist both. |
| "If `send()` times out, the broker definitely did not store it." | The send outcome may be **indeterminate**; retrying can create duplicates. |
| "Just check the event ID with SELECT before updating." | Check-then-act races across multiple replicas; use a unique constraint and DB transaction. |
| "No message in the queue means it processed successfully." | The message might have been ACKed before DB commit, expired, or moved to DLQ. |
| "Broker duplicate detection replaces the inbox." | Broker dedupe scope/retention cannot replace business uniqueness across multiple sources/consumers. |
| "Saving to the inbox and sending an email is enough." | Email lies outside the DB transaction; use an outbox or idempotency at the mail service. |

## 12. Exercises and design checklist

### Analysis exercises

1. Producer `send(PERSISTENT)` succeeds but loses the reply; the producer retries. Draw both broker possibilities and explain why `eventId` must remain constant.
2. A consumer reads a message, updates the database, commits the DB, and the process is killed before `session.commit()`. What does the broker do upon detecting the failure, and why should points not increase a second time?
3. If you reverse the order to **JMS commit before DB commit**, describe a scenario where the business effect never happens even though the queue is empty.
4. A producer sends two distinct physical messages with the same `eventId`. Why is `JMSRedelivered` insufficient to detect the duplicate?
5. Two handlers both receive `OrderCreated` for independent duties. Why should the inbox key consider `(handler,event_id)`?
6. An outbox relay sends a message and crashes before marking it published. Upon restart, what must the relay do to avoid both missing the event and executing the business logic twice?
7. A system updates the DB and calls a third-party API. Which part does a local DB inbox guarantee? State how to design for the API outside the transaction.
8. Does XA 2PC automatically make email or HTTP APIs atomic with JMS/DB? Explain.

### Pre-operations checklist

- [ ] Clearly define "once": which **business effect** and in which system of record?
- [ ] Producer uses persistent delivery **and** accounts for send/transaction commit boundaries and unknown outcomes on timeout.
- [ ] Logical events keep a stable `eventId` across producer retries, outbox relays, and DLQ replays.
- [ ] Consumer never ACKs before the business state is safely persisted.
- [ ] Inbox marker and business update commit **in the same DB transaction**, with a unique constraint preventing races.
- [ ] Retry/redelivery has bounds, backoff, DLQ alerts, and a replay/reconciliation workflow.
- [ ] Outbox protects event publication after source transactions; relays tolerate duplicate publishing.
- [ ] Side effects outside the DB have their own idempotency keys/workflows rather than relying on JMS ACK.
- [ ] Tested crashes **before/after DB commit**, before/after JMS commit, producer timeouts, broker restarts, and network failovers.
- [ ] Monitored outbox age, broker queue/ACK, inbox duplicates, DLQ, and business-effect reconciliation.

**Conclusion:** `DeliveryMode.PERSISTENT` helps the broker retain messages according to its durability policy, but the broker does not know whether the database has committed. **The failure window between DB commit and JMS ACK**, combined with **producer retries on uncertain send outcomes**, means the same event can be processed multiple times. Achieving **once-only business effects** requires a stable event key, a database transaction with inbox/idempotency, an outbox on the producer side when needed, and dedicated handling for side effects outside the DB. That guarantee belongs to the **end-to-end system design**, not a property of a single JMS flag.
