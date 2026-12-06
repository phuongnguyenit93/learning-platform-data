# Distinguishing Local JMS Transactions from Database Transactions

> **Chapter:** Acknowledgments and Transactions  
> **Scope:** Java applications using JMS with Apache ActiveMQ Classic or Apache ActiveMQ Artemis while reading/writing a relational database via JDBC/Spring. Focuses on commit boundaries, failure windows, and design patterns ensuring business correctness.  
> **Learning Outcome:** Explain why JMS `session.commit()` does not commit JDBC data; pinpoint exactly where lost or duplicate work can happen; and choose idempotency, transactional outbox, or XA/JTA according to requirements.

## 1. One Business Action, Two Resources, Two Transactions

The Billing service receives a command from queue `billing.commands`, inserts an invoice issuance request into PostgreSQL, and then acknowledges the message:

```text
1. MessageConsumer.receive() -> InvoiceRequested(eventId=evt-42)
2. INSERT invoice_requests into PostgreSQL
3. dbConnection.commit()
4. jmsSession.commit()
```

At first glance, this is “one invoice processing step”. However, **step 3 and step 4 are two independent commits**:

- `dbConnection.commit()` commits only changes inside the **PostgreSQL connection's transaction**.
- `jmsSession.commit()` commits only the **JMS Session's local transaction**: for a consumer, the broker is told that deliveries in the transaction are finished; for a producer, messages sent in the transaction are committed per the JMS provider's contract.
- If the process dies **after step 3 and before step 4**, the database may have already recorded the invoice while the broker has not been acknowledged. The message can be redelivered; a consumer lacking idempotency will issue the invoice a second time.

```mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant C as Billing consumer
    participant DB as PostgreSQL
    B->>C: Deliver evt-42
    C->>DB: INSERT invoice_request + processed_event
    DB-->>C: COMMIT succeeds
    Note over C: JVM may crash here
    C->>B: JMS session.commit()
    B-->>C: Message acknowledged
```

**Most important point:** enabling `SESSION_TRANSACTED`, `DeliveryMode.PERSISTENT`, redelivery, or DLQ **does not automatically create an atomic transaction between JMS and the database**. They solve different parts of the system.

## 2. The Actual Scope of JMS and JDBC Transactions

| Property | JMS Local Transaction | JDBC Local Transaction |
|---|---|---|
| Created via | `connection.createSession(true, Session.SESSION_TRANSACTED)` | `db.setAutoCommit(false)` or DB transaction manager |
| Unit owning state | **One JMS Session** | **One JDBC Connection / DB transaction context** |
| Participating operations | `send` and `receive` within the same JMS Session | SQL `INSERT/UPDATE/DELETE/SELECT ... FOR UPDATE` on the same DB connection |
| Commit | `session.commit()` | `db.commit()` |
| Rollback | `session.rollback()` | `db.rollback()` |
| Effect when receiving | Completes acknowledgment of deliveries in the JMS transaction | Does not acknowledge messages to the broker |
| Effect when sending | Commits messages sent in the JMS transaction | Does not publish events to the broker |
| Data durability | Per persistence, journal/store, and broker config | Per DBMS, transaction isolation, WAL/fsync/replication |
| Automatically merges with the other transaction? | **No** | **No** |

Even when the JMS broker and database run on the same host, the two commits remain independent. A JMS Connection with multiple Sessions also **does not create a shared transaction across all Sessions**. A local JMS transaction belongs to the Session used.

### 2.1. When Only JMS Operations Are Involved

If a worker **receives message A and sends message B using the same transacted Session**, `session.commit()` can commit receiving A and sending B as **one local JMS transaction**, according to provider/broker capabilities:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Queue commands = session.createQueue("orders.commands");
Topic events = session.createTopic("orders.events");
MessageConsumer consumer = session.createConsumer(commands);
MessageProducer producer = session.createProducer(events);

Message received = consumer.receive(5000);
if (received != null) {
    try {
        TextMessage output = session.createTextMessage("OrderAccepted");
        output.setStringProperty(
                "eventId", received.getStringProperty("eventId"));
        producer.send(output);
        session.commit(); // JMS receive + JMS send of this same Session.
    } catch (JMSException | RuntimeException error) {
        session.rollback();
        throw error;
    }
}
```

This pattern does not include any `INSERT` into PostgreSQL. If a local JMS transaction must span both send and receive, **you must use the same transacted Session**; two different Sessions do not automatically join one local transaction.

### 2.2. Local Transaction Differs from Other Acknowledgment Modes

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
```

When `transacted=true`, the acknowledge mode argument is ignored per JMS semantics; `Session.SESSION_TRANSACTED` is usually passed for clarity. `message.acknowledge()` does not replace `session.commit()` on a transacted Session.

With `AUTO_ACKNOWLEDGE` in synchronous receive, a message may already be acknowledged when `receive()` returns successfully. If the DB write fails afterward, you cannot assume the broker will redeliver. With `CLIENT_ACKNOWLEDGE`, acking is Session-scoped, not scoped to a single Java object. These differences explain why a consumer requiring reliable business logic often chooses **a separate JMS transaction paired with DB idempotency**.

## 3. Both Commit Orders Have a Failure Window

Suppose a consumer must **both write to a DB and ack a message**. Without a shared transaction coordinator, we are forced to pick an order.

### 3.1. Write DB First, Ack JMS Second

```text
JMS receive -> DB BEGIN -> business UPDATE -> DB COMMIT
                                     |
                                     | crash before JMS commit
                                     v
                                 JMS rollback/redelivery
                                 => DB may be updated again
```

| Failure | DB State | JMS State | Consequence |
|---|---|---|---|
| Crash before DB commit | DB rolled back or uncommitted | JMS unacked | Redelivery; usually safely reprocessable |
| Crash after DB commit, before JMS commit | **DB committed** | JMS unacked | **Redelivery**; easy to produce duplicate side effects |
| Crash during JMS commit/response timeout | DB committed | **JMS outcome may be unknown** from client | Retry must tolerate duplicates |
| Both commits succeed | DB committed | Acked/committed | Completed normally |

This is usually **the better order** for consumers with DB side effects when combined with idempotent processing. When the broker redelivers, the DB sees `eventId` was already processed and skips repeating the side effect.

### 3.2. Ack JMS First, Write DB Second

```text
JMS receive -> JMS COMMIT -> DB BEGIN -> business UPDATE -> DB COMMIT
                    |
                    | crash before DB commit
                    v
              Broker considers message complete
              => DB did not execute business work
```

This order has a **lost-work** window: the message is acked while the DB has not written. Therefore, do not use “commit JMS immediately on receipt and then process DB” for mandatory business commands, unless the work has already been saved to **another durable source** before acking.

**There is no way to reorder two local commits to eliminate both lost messages and duplicate messages.** The problem must be solved via one of two strategies: accept at-least-once with **idempotency**, or use a genuine **transaction coordinator** if atomicity across multiple resource managers is required.

## 4. Producers Also Have Two Failure Windows: DB State and Outgoing Event

An API request transitions an order to `PAID` and then sends `OrderPaid`:

### 4.1. DB Commit First, JMS Send/Commit Second

```text
DB UPDATE orders SET status='PAID'
DB COMMIT
        <-- crash -->
JMS send OrderPaid
JMS COMMIT
```

The DB is updated, but the event **is never published**. Billing, Inventory, or Notification may never learn of the new state. HTTP retries can sometimes compensate, but are not a reliable guarantee.

### 4.2. JMS Send/Commit First, DB Commit Second

```text
JMS send OrderPaid
JMS COMMIT
        <-- crash or DB rollback -->
DB UPDATE orders SET status='PAID'
DB COMMIT
```

Consumers may see `OrderPaid` even though the DB never committed `PAID`: a **ghost event**. This can lead to false payment confirmation emails or recording nonexistent revenue.

### 4.3. Four Distinct Cases to Recognize

| Flow | Order | Failure Between the Two Commits | Primary Consequence |
|---|---|---|---|
| **Consumer** | DB -> JMS ack | DB done, JMS not yet | **Duplicate side effect** if not idempotent |
| **Consumer** | JMS ack -> DB | JMS done, DB not yet | **Lost work** |
| **Producer** | DB -> JMS publish | DB done, message uncommitted | **Missing event** |
| **Producer** | JMS publish -> DB | Event visible, DB not yet | **Ghost event** |

Both Classic and Artemis guarantee message persistence, acknowledgment, and transactions **within the broker domain**, but cannot substitute `session.commit()` for PostgreSQL's `COMMIT`.

## 5. Consumer Pattern: DB Idempotency Before JMS Commit

When a message can be redelivered, a consumer must answer **“has this event already caused its business side effect?”** using durable storage. Keying by `(consumer_name, event_id)` lets multiple independent consumer groups process the same event without interfering with one another.

### 5.1. DB Table with a Unique Constraint

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name text NOT NULL,
    event_id text NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoice_requests (
    order_id text PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);
```

Each business event created by a producer must carry an `eventId` **stable across retries, redeliveries, DLQ, and redrive**. Do not use `JMSMessageID` as a deduplication key across republishes, because a new message may be assigned a different ID by the provider.

### 5.2. Inside One DB Transaction: Record Processed Marker and Business Effect

The PostgreSQL snippet below uses `ON CONFLICT DO NOTHING` as a deduplication guard. Two consumers receiving the same `eventId` are serialized/coordinated by the DB unique constraint:

```sql
BEGIN;

INSERT INTO processed_events(consumer_name, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT DO NOTHING;

-- Execute the business effect ONLY when the INSERT above added 1 row:
INSERT INTO invoice_requests(order_id)
VALUES ('ORD-42')
ON CONFLICT (order_id) DO NOTHING;

COMMIT;
```

This SQL only illustrates the flow; **in code you must check the row count inserted by the first statement** before running the business effect statement. If it is a duplicate (0 rows), skip the side effect and still commit the DB so JMS can be acked. If the business effect fails, roll back **the `processed_events` marker too** within the same transaction; never mark “processed” and commit before writing the invoice.

This pattern protects **side effects in the same DB**. If the handler calls a payment REST API, sends an email, or writes to another database, appropriate idempotency/transactions are needed in those external systems; a local DB constraint does not automatically roll back external side effects.

### 5.3. Complete Java JMS + JDBC Example for One Message

This example uses `javax.jms` and `javax.sql.DataSource`, fitting Classic/Artemis clients that provide that namespace. A worker uses **one transacted JMS Session** and **one JDBC transaction**; they commit in two separate steps.

```java
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.sql.DataSource;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InvoiceConsumer {

    public static void receiveOne(ConnectionFactory cf, DataSource ds)
            throws JMSException, SQLException {

        javax.jms.Connection jms = cf.createConnection();
        try {
            Session session = jms.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue("billing.commands");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    jms.start();
                    Message message = consumer.receive(5_000L);
                    if (message == null) {
                        return;
                    }

                    try {
                        if (!(message instanceof TextMessage)) {
                            throw new IllegalArgumentException("Text expected");
                        }
                        String eventId =
                                message.getStringProperty("eventId");
                        String orderId =
                                ((TextMessage) message).getText();

                        if (eventId == null || eventId.isEmpty()) {
                            throw new IllegalArgumentException("Missing eventId");
                        }

                        processInDatabase(ds, eventId, orderId);
                        // DB has committed; JMS is still a separate transaction.
                        session.commit();
                    } catch (JMSException | SQLException |
                             RuntimeException error) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            error.addSuppressed(rollbackError);
                        }
                        throw error;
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

    private static void processInDatabase(
            DataSource ds, String eventId, String orderId)
            throws SQLException {

        try (java.sql.Connection db = ds.getConnection()) {
            db.setAutoCommit(false);

            try {
                int newlyClaimed;
                try (PreparedStatement insert = db.prepareStatement(
                        "INSERT INTO processed_events" +
                        "(consumer_name, event_id) VALUES ('billing', ?) " +
                        "ON CONFLICT DO NOTHING")) {
                    insert.setString(1, eventId);
                    newlyClaimed = insert.executeUpdate();
                }

                if (newlyClaimed == 1) {
                    try (PreparedStatement write = db.prepareStatement(
                            "INSERT INTO invoice_requests(order_id) " +
                            "VALUES (?) ON CONFLICT (order_id) DO NOTHING")) {
                        write.setString(1, orderId);
                        write.executeUpdate();
                    }
                }
                // If already processed, do not create a second invoice.
                db.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    db.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

**Accurate Boundary Analysis:**

1. `receive()` places the message into the JMS Session's transaction.
2. `processInDatabase` checks `eventId` and writes changes inside **the same DB transaction**.
3. `db.commit()` succeeds while `session.commit()` has not run yet: there is a **redelivery window**.
4. If JMS commit fails or has an unknown outcome, the next delivery finds `eventId` already present in the DB and **does not repeat the side effect**.
5. If JDBC rolls back before JMS commit, the handler calls JMS rollback; the broker may redeliver per policy.

**Do not treat this sample as a complete invoice processor.** The payload here is just `orderId` inside a `TextMessage`; real applications must validate schemas and permissions. JDBC commit can also lose connectivity and yield an unknown outcome; uniqueness/idempotency is still required. If the domain allows multiple distinct events to affect the same order, design appropriate business constraints rather than arbitrary `ON CONFLICT DO NOTHING`.

### 5.4. When a Duplicate Is Detected

If the first attempt committed the DB but failed to complete the JMS commit, the consumer receives it again:

```text
Redeliver evt-42
  -> INSERT processed_events ON CONFLICT DO NOTHING
  -> affected rows = 0
  -> do not INSERT invoice_requests a second time
  -> DB COMMIT
  -> JMS COMMIT (ack the redelivered copy)
```

Record a `deduplicated_events_total` metric and `JMSRedelivered`/`JMSXDeliveryCount` if available for investigation; do not classify valid duplicates as poison messages and keep rolling back until DLQ.

## 6. Pattern for Publishing Events After DB Commit: Transactional Outbox

An idempotent consumer handles **redeliveries**, but does not fix a producer **forgetting to publish an event** after the DB commits. The **transactional outbox** pattern solves this by writing business state and the event to publish into **the same DB transaction**.

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction"]
    TX --> O[("orders")]
    TX --> OUT[("outbox_events")]
    OUT --> RELAY["Relay/CDC/poller"]
    RELAY --> MQ["ActiveMQ queue/topic"]
    MQ --> C["Idempotent consumer"]
```

### 6.1. One DB Commit for State and Intent to Publish

PostgreSQL example:

```sql
CREATE TABLE outbox_events (
    event_id uuid PRIMARY KEY,
    aggregate_id text NOT NULL,
    destination text NOT NULL,
    payload_json jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);

BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 'ORD-42';

INSERT INTO outbox_events (
    event_id, aggregate_id, destination, payload_json
) VALUES (
    'f0e37da6-a4d5-4e7e-9d80-e1cf2f0df443',
    'ORD-42',
    'orders.events',
    '{"eventType":"OrderPaid","orderId":"ORD-42"}'
);

COMMIT;
```

If the DB transaction rolls back, neither the order status nor the outbox record is persisted. If the DB commits, **durable proof** remains that the event must be published, even if the JVM dies right afterward.

In production, verify `UPDATE` actually changed the order from a valid state (e.g., `WHERE status='PENDING'`) and only insert into the outbox when the business transition is accepted. `event_id` must be generated **once** for that logical event, not regenerated on each relay retry.

### 6.2. Relay Publishes to JMS with At-Least-Once Semantics

A typical relay:

1. **Claims** unpublished outbox rows safely across multiple instances (row lock, timed lease, `FOR UPDATE SKIP LOCKED`, or CDC offset).
2. Publishes each event to JMS at the appropriate destination, carrying the original `eventId`.
3. Commits the JMS send; waits for result per provider contract.
4. Marks outbox `published_at` or advances the offset in a **separate DB transaction**.
5. If the relay dies, releases the claim/lease and retries events lacking durable confirmation.

There is a reverse window:

```text
JMS COMMIT succeeds
   | crash before UPDATE outbox.published_at
   v
Outbox still NEW -> next relay pass republishes the same eventId
```

**Outbox guarantees not dropping a publish intent committed with the DB, while generally accepting duplicate publications.** Consumers use `eventId` for idempotency. When a JMS commit times out, the relay does not assume “not sent”; it safely retries with the same business ID.

If multiple relays run in parallel, handle lock/lease expiration and per-aggregate ordering. Some systems use CDC instead of polling; both must still handle retries, duplicates, and backlog monitoring. Never hold a DB transaction open indefinitely waiting for a broker reconnect.

### 6.3. Minimal Java Producer Inside an Outbox Relay

```java
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

public final class OutboxJmsPublisher {

    public static void publish(
            ConnectionFactory cf, String eventId, String payloadJson)
            throws JMSException {

        javax.jms.Connection conn = cf.createConnection();
        try {
            Session session = conn.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic("orders.events");
                MessageProducer producer = session.createProducer(topic);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message =
                            session.createTextMessage(payloadJson);
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderPaid");

                    try {
                        producer.send(message);
                        session.commit(); // Commits only the JMS send.
                    } catch (JMSException | RuntimeException error) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            error.addSuppressed(rollbackError);
                        }
                        throw error;
                    }
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            conn.close();
        }
    }
}
```

This is the **sending component** of a relay, not the full claim/lease/mark-published scheduler. Only when it returns successfully should the DB mark the row sent; on error/timeout, do not delete the outbox row and retry with the same `eventId`. Use the Classic or Artemis client matching your broker/protocol and the `javax.jms` namespace; for Jakarta Messaging, update imports and choose the matching client artifact.

## 7. When to Use XA/JTA for a Coordinated Transaction

If business requirements demand an **atomic commit between the JMS resource manager and the database**, **XA** (a multi-resource coordination protocol) under a **JTA transaction manager** can be used. This is a different architectural solution, not merely flipping a flag on a local `Session`.

```mermaid
flowchart TD
    TM["JTA Transaction Manager"] --> X["XA transaction"]
    X --> DB["XA DataSource / PostgreSQL"]
    X --> JMS["XA JMS ConnectionFactory / ActiveMQ"]
    DB --> P1["prepare"]
    JMS --> P2["prepare"]
    P1 --> DEC{"Global commit / rollback"}
    P2 --> DEC
```

In a typical two-phase commit (2PC):

1. **Begin global transaction:** coordinator creates a global transaction and enlists XA resources.
2. **Prepare:** each resource confirms it can commit and persists recovery state.
3. **Decision:** coordinator persists the commit/rollback decision.
4. **Commit/rollback:** coordinator instructs each resource to finish; if a crash occurs, recovery resolves *in-doubt* transactions.

With JMS+DB XA, both JMS acknowledgment/send and SQL changes sit inside the **global transaction** when properly enlisted. If prepare or commit fails, the transaction manager coordinates the outcome and recovers per protocol.

**Practical Limits of XA:**

- Broker, client, JDBC driver, DataSource, transaction manager, and deployment topology must all properly support XA.
- Adds prepare, locking, logging, and recovery overhead; long transactions easily cause lock contention.
- Requires operating **recovery logs, XA resource identities, restart/failover, and in-doubt transactions**. Losing coordinator state makes recovery difficult.
- XA does not automatically turn HTTP calls, email sending, cache invalidations, or external side effects outside DB/JMS into XA resources.
- Even when XA guarantees atomic outcomes across participating resources, consumers should still be **idempotent** against retries, upstream duplicates, redrive, or workflows outside the global transaction.

Do not choose XA simply because you vaguely “want exactly once”. Define which invariants must be atomic, RTO/RPO, and operational readiness for 2PC first.

### 7.1. How to Distinguish by API

**Local JMS:**

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
session.commit(); // Only this Session's local transaction.
```

**Global transaction:**

```text
JTA begin
  enlist XA JDBC resource
  enlist XA JMS resource
  update DB
  send/receive JMS
JTA commit
  -> transaction manager coordinates both DB and broker
```

The global snippet is **architectural pseudocode**: container-managed applications must not manually mix local Session `session.commit()` inside a framework-managed JTA transaction. You must configure XA-capable `ConnectionFactory`/`DataSource` and recovery with a compatible transaction manager (e.g., inside an application server or supporting framework).

## 8. Does Spring `@Transactional` Mean DB + JMS Are Atomic?

Not by default. Pay attention to **which transaction manager** backs the annotation.

Example:

```java
@Transactional // Typically manages a single DB transaction manager.
public void payOrder(String orderId) {
    orderRepository.markPaid(orderId);
    jmsTemplate.convertAndSend("orders.events", orderId);
}
```

If `@Transactional` selects a **JDBC/JPA transaction manager**, SQL work commits with the DB transaction. The JMS send may use an independent JMS Session and not participate in that DB transaction. Thus, if JMS sends before the DB commits, a consumer can see the event and then the DB rolls back.

If a listener container is configured with `sessionTransacted=true` and the handler has `@Transactional` for the DB:

```text
JMS listener receives message
  -> @Transactional DB begin
  -> DB work
  -> @Transactional DB commit when method returns
  -> JMS container commits session after callback
```

This is typically **two sequential local transactions**, not a global XA transaction. A crash between DB commit and JMS commit can still cause broker redelivery; idempotent DB processing is required.

**Code Review Rules:**

- Explicitly verify which `PlatformTransactionManager` applies to `@Transactional` on each method.
- Check what connection/session/ack mode `JmsTemplate`/listener container uses; the container itself may be calling `commit()`.
- If a true global transaction is desired, confirm **both JDBC and JMS resources are enlisted in the same JTA transaction**.
- Do not manually call `session.commit()` inside a callback when the container manages the transaction.
- With Spring Boot 3 and Jakarta Messaging, pick `jakarta.jms` clients and compatible dependencies/providers; do not mix `javax.jms` and `jakarta.jms`.

“Chained transaction managers” or invoking two transaction managers sequentially does not turn two local commits into **atomic 2PC**. Where commit failure windows exist, design compensation or idempotency.

## 9. Choosing the Solution per Requirement

| Context | Appropriate Design | Invariant Protected | Remaining Risk to Handle |
|---|---|---|---|
| Consume message and write **one** DB | DB transaction + unique `eventId` + JMS commit after DB | No duplicate DB side effects even on message redelivery | Retries and DLQ; unknown DB/JMS commit outcome |
| Write DB and emit event | **Transactional outbox** + relay | Never forget to publish an event durably recorded | May publish duplicate events; idempotent consumer |
| Receive JMS A and send JMS B, **no DB write** | Same transacted JMS Session | Receive/send belong to one local JMS transaction | Provider/broker availability; upstream duplicates |
| Atomic JDBC + JMS required by architectural constraint | JTA/XA with 2PC and recovery | Atomic outcome across participating XA resources | Operational overhead, locks, in-doubt recovery |
| Send email/HTTP call after DB write | DB outbox + idempotent worker/external API | DB durably records execution intent | External service may succeed while client times out |
| Analytics tolerating reprocessing | At-least-once + deterministic upsert | Final state can converge | Ordering, duplicates, rebuild/retention |

**Correct definition of “exactly once”:** many architectures achieve **“one observable side effect in the DB”** via unique constraints despite messages being delivered multiple times. That differs from claiming **the network delivers messages only once** or that duplicate publications never occur.

## 10. Verifying with Fault Injection at the Exact Boundaries

Testing only the happy path **does not prove** transactions between broker and DB are safe. You must intentionally inject failures right before/after commit.

### 10.1. Practice Exercise Matrix

| Case | Fault Injection Point | Expectation if Designed Correctly |
|---|---|---|
| C1 | Consumer crashes **before DB commit** | DB has no side effect; JMS may redeliver |
| C2 | Consumer crashes **after DB commit, before JMS commit** | JMS redelivers; DB unique `eventId` prevents duplicate side effect |
| C3 | Network drops **during JMS commit** | Client may not know commit succeeded; retry safely without doubling DB effect |
| C4 | Consumer intentionally rolls back 5 times | Broker applies redelivery policy then moves to DLQ per config; does not treat every retry as a new DB transaction |
| P1 | Producer crashes **after DB commit, before JMS publish** | Outbox keeps record; relay publishes event after recovery |
| P2 | Relay crashes **after JMS commit, before outbox mark sent** | Republish may create duplicate; consumer dedupes by `eventId` |
| P3 | Two relays contend for the same outbox row | Claim/lease/row locking prevents unauthorized concurrent processing; retries stay managed |
| X1 | With XA: kill coordinator during prepare/commit | Recovery resolves in-doubt transactions, never arbitrarily calling local commit |
| S1 | Spring listener with DB transaction and local JMS transaction | Observe commit order and demonstrate redelivery window still exists |

### 10.2. Guide to Reproducing Case C2

1. Create test queue `billing.commands` and clean it **per test procedure**; enable persistence.
2. Send a message with `eventId=evt-42` and body `ORD-42`.
3. Add a controlled pause **right after `db.commit()` and before `session.commit()`** in the test worker.
4. Kill the consumer JVM; start another worker on the same queue.
5. Verify: `invoice_requests` has only **one row** for `ORD-42`; `processed_events` has only one `(billing, evt-42)` key; message is acked after successful redelivery.
6. Log `eventId`, `JMSRedelivered`, and `JMSXDeliveryCount` when supported by the provider; do not use delivery count as proof of single side effect.

### 10.3. Guide to Reproducing Case P2

1. In the DB, write order `PAID` and an outbox record `eventId=evt-99` in the same transaction.
2. Let the relay publish the event and commit JMS successfully.
3. Kill the relay before it updates `published_at`.
4. Restart the relay and let it republish the outbox record.
5. The consumer may receive the event twice, yet produces only **one side effect** thanks to unique `eventId`.
6. Verify the outbox is eventually marked sent and does not accumulate endlessly.

**Do not rehearse process kills or disk-full scenarios in production.** Use staging with isolated database/broker instances; document client versions, protocol, broker persistence, retry config, and queue/outbox state.

## 11. Operations and Post-Failure Reconciliation

Reliability does not end at `commit()`. Monitor state in both DB and broker:

| Source | Metric/Reconciliation | Purpose |
|---|---|---|
| DB `processed_events` | Duplicate `eventId` rate, unique conflict errors, business effect count | Prove consumer idempotency |
| DB `outbox_events` | Pending count, oldest pending age, retry attempts, stuck leases, publish latency | Detect DB commits whose events haven't reached the broker |
| JMS broker | Queue pending/delivering, commits/rollbacks, redeliveries, DLQ count, disk pressure | Detect delivery errors and consumer failures |
| App logs/tracing | `eventId`, `JMSMessageID`, correlation/trace ID, DB commit phase, JMS commit phase | Correlate one event across sends/receives |
| Reconciliation job | Compare business transitions with outbox/events and consumer outcomes | Find stuck messages, schema errors, or dropped workflows |

If messages land in the DLQ, **do not blindly delete or redrive them**. Inspect SQL errors, schema errors, permissions, or business validation; preserve `eventId` when resending to avoid duplicate side effects. Retention, data encryption, TLS, ACLs, and payload access permissions in the DLQ must match the main message path.

### 11.1. Common Code Review Mistakes

| False Assumption | Reality |
|---|---|
| “`SESSION_TRANSACTED` is enabled, so DB and JMS commit together” | JMS local transaction only covers operations in that Session |
| “Swapping commit order gives exactly-once” | DB-first has a duplicate window; JMS-first has a lost-work window |
| “Sending persistent messages ensures the consumer processes once” | Persistence does not replace DB idempotency or consumer ack |
| “Marking event processed before calling DB” | A crash can record success without creating the business effect |
| “Using `JMSMessageID` as dedupe key across outbox retries” | Republishes may assign a different JMSMessageID; use business `eventId` |
| “`@Transactional` always wraps both JmsTemplate and JPA” | Depends on the actual transaction manager/enlistment |
| “Outbox means the broker never receives duplicates” | Relay can republish after JMS commit and before DB mark |
| “XA needs no recovery operations” | 2PC has in-doubt states, transaction logs, and recovery requirements |

## 12. Pre-Production Decision Checklist

- [ ] Clearly identified which resources belong to **JMS local transactions** and which belong to **DB transactions**.
- [ ] Diagrammed both commits and the crash points between them for both consumers and producers.
- [ ] DB-first consumers persist `eventId` with a unique constraint alongside business side effects in **one DB transaction**.
- [ ] Message redelivery after DB commit causes no duplicate side effects; tested by killing the JVM.
- [ ] When a DB mutation must emit an event, an **outbox record** is written in the same DB transaction.
- [ ] Relays preserve stable `eventId` across retries, handle unknown commit outcomes, and use claim/lease mechanisms.
- [ ] DLQ/retries are configured and redrive preserves IDs; processed duplicates do not roll back infinitely.
- [ ] With Spring, verified `@Transactional` selects the right transaction manager and the listener container owns ack/commit.
- [ ] If XA/JTA was chosen, verified both JDBC and JMS are XA resources, with recovery/failover tests.
- [ ] Metrics exist for outbox age, dedupe rate, JMS redelivery/DLQ, and a reconciliation job.
- [ ] Distinguished **DB/JMS atomicity**, **message durability**, **at-least-once delivery**, and **once-only business side effects**.

## 13. References

1. [JMS `Session` API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html) — local transacted Session, `commit`, `rollback`, and acknowledgment.
2. [Jakarta Messaging specification](https://jakarta.ee/specifications/messaging/3.1/) — transaction scope and requirements of the modern Messaging API.
3. [Jakarta Transactions specification](https://jakarta.ee/specifications/transactions/2.0/) — transaction manager, JTA/XA, and coordinating multiple resource managers.
4. [Apache ActiveMQ Classic — Message Redelivery and DLQ](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — reprocessing uncommitted/unacked messages.
5. [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html) — redelivery and dead-letter addresses.
6. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html) — listener containers, transacted sessions, and transaction management.
7. [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html) — persisting state and publish intent in the same DB transaction.

> **Remember:** `JMS Session commit` and `JDBC Connection commit` are **two independent local transactions**. For a consumer writing to one database, use **DB-first + idempotent side effects + JMS ack afterward**; for a producer updating a DB and emitting events, use **transactional outbox**; only use **XA/JTA** when true atomicity across two resources is required and you can operate recovery. The proper way to prove correctness is crash testing between the two commits, not just testing the happy path.
