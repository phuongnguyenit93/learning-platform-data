# Handling indeterminate commit outcomes when connections drop

## 1. Network failures can lose the reply even when the transaction committed

In a JMS system using Apache ActiveMQ Classic or Artemis, a producer calls **Session.commit()** to finish sending **OrderPaid**. The broker may have received and committed the message, yet the connection drops before the success reply reaches the client. The client sees an exception or timeout and **does not know whether the commit occurred**.

This is an **ambiguous commit outcome**, meaning an **indeterminate commit result** on the caller side. The two true states on the broker can be **COMMITTED** or **NOT COMMITTED**, yet the client only observes **UNKNOWN**. Never equate an exception with a rollback.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as JMS producer
    participant B as ActiveMQ broker
    participant J as Broker journal
    P->>B: send(OrderPaid) in transacted Session
    P->>B: commit()
    B->>J: Record commit
    J-->>B: Commit completed
    B--xP: Commit reply lost
    Note over P: Exception/timeout: outcome UNKNOWN
    Note over B: Message may already be in queue
~~~

If you **retry with a new message**, the same business event can appear twice. If you drop the event assuming it was sent, you can lose the event permanently when the broker actually did not commit. This article belongs to the **Reliability** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**, focusing on handling ambiguous commit outcomes across **producers**, **consumers**, databases, and recovery paths after disconnects.

### Milestones to distinguish

~~~text
T0  Business event occurs, eventId is persisted
T1  Create transacted JMS Session
T2  Call send()
T3  Call commit()
T4  Broker decides/records transaction outcome
T5  Client receives successful commit reply
~~~

| Disconnect point | What the client actually knows | Correct action |
| --- | --- | --- |
| Before sending | No send result | Keep event in durable source for retry |
| During send or after send, before commit | No confirmed commit | Close broken session; retry with same `eventId` |
| During commit, before reply | **UNKNOWN**: may already have committed | Idempotent retry; do not mark definitely failed |
| Broker committed but response lost | Broker committed, client still UNKNOWN | Must tolerate duplicate send on retry |
| Commit returned normally | JMS provider confirmed transaction per contract | Can mark publish succeeded; still does not prove consumer processed |

In real incidents, you cannot determine T4 from the exception alone. **Successful automatic connection reconnect** does not tell you whether the previous transaction committed. **Queue depth = 0** also does not prove the message was never sent: it may have been ACKed, in-flight, expired, moved to DLQ, or routed to a subscription.

Therefore, when **commit() throws a transport error**, do not call **rollback()** and claim the transaction was undone. Rollback does not reverse a broker commit that already completed. Broken Sessions/Connections should be closed or discarded per client contract; retries must rely on **durable business records**.

## 2. Distinguishing technical outcomes from business outcomes

Three things are different:

| Outcome | Meaning |
| --- | --- |
| **JMS send/commit succeeded** | Broker/provider confirmed the send transaction |
| **Consumer JMS ACK/commit succeeded** | Broker/provider confirmed the receive transaction |
| **Business effect committed** | Database or external service executed the business operation |

A JMS local transaction does not cover JDBC transactions or HTTP APIs. A producer may see commit UNKNOWN even though the broker received the message; a consumer may commit the database successfully while JMS commit goes UNKNOWN; both create risks of duplicate publishing or processing.

**JMSMessageID** is assigned by the provider for a single JMS message; a producer retrying with a new JMS message may get a different `JMSMessageID`. **JMSRedelivered** only describes provider delivery state; a duplicate send from a producer may carry `JMSRedelivered=false`. Hence you must maintain a **stable business `eventId`** preserved across all attempts.

Example:

~~~json
{
  "eventId": "payment-ORD-932-v1",
  "eventType": "OrderPaid",
  "orderId": "ORD-932",
  "schemaVersion": 1,
  "occurredAt": "2026-11-17T10:15:00Z"
}
~~~

| Key | Where generated | Role |
| --- | --- | --- |
| eventId | Producer before first send | Identifies the same event across retries, inbox, reconciliation |
| JMSMessageID | JMS provider on send | Traces individual JMS messages; not a business ID |
| JMSCorrelationID | Application | Correlates workflows/requests when needed |
| Artemis duplicate ID | Producer-set Artemis-specific property | Reduces duplicate sends within broker cache scope |

**Do not generate a new UUID when retrying the same event.** A new identifier will make downstream services treat it as a new business operation.

## 3. Transactional outbox lets producers retry without losing events

If Order Service writes an order to the database and then sends JMS, the two commits belong to two independent systems. Put the **order update and outbox event in the same DB transaction**, and have a relay publish JMS using the outbox's `eventId`.

~~~mermaid
flowchart LR
    O[Order Service] --> TX[DB transaction]
    TX --> ORD[(orders)]
    TX --> OUT[(outbox_events)]
    OUT --> R[Relay reads and retries]
    R -->|send + JMS commit| MQ[(ActiveMQ)]
    MQ --> C[Idempotent consumer]
~~~

PostgreSQL example:

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    destination VARCHAR(120) NOT NULL,
    payload TEXT NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Business transaction:

~~~text
BEGIN DB TRANSACTION
  UPDATE orders SET status = 'PAID' WHERE order_id = :orderId
  INSERT INTO outbox_events(event_id, destination, payload, state)
  VALUES (:stableEventId, 'orders.in', :payload, 'PENDING')
COMMIT DB TRANSACTION
~~~

The relay uses states **PENDING**, **IN_FLIGHT**, and **SENT**; **UNCERTAIN** can be added to track an errored commit. Most importantly: **mark SENT only after JMS commit is confirmed**. When the outcome is unknown, keep the event in the outbox to retry with the same `eventId`.

~~~text
claim outbox row with lease/lock
  create transacted Session
  send message with stable eventId
  commit JMS
  if commit confirmed:
      mark outbox SENT
  if commit outcome UNKNOWN:
      keep outbox pending retry/reconciliation
release lease
~~~

| Where relay dies | Outbox | Broker | Recovery |
| --- | --- | --- | --- |
| Before send | Not SENT | Probably not received | Retry |
| During JMS commit | Not SENT | **UNKNOWN** | Retry with same `eventId` |
| JMS commit finished, outbox not yet updated | Not SENT | Message may be on broker/already consumed | Retry with same `eventId`; consumer deduplicates |
| Update SENT succeeded | SENT | JMS provider confirmed send | Stop outbox retries on happy path |

**Outbox does not merge DB and JMS into one atomic transaction.** It turns the gap into a safely retryable state. You still need **consumer inbox/idempotency** because the relay can publish duplicates even when outbox is implemented properly.

To stop dead relays from holding rows forever, use expiring leases and batch claims like **SELECT ... FOR UPDATE SKIP LOCKED** where appropriate; retry with **backoff and jitter**, concurrency limits, and outbox-age alerts. Avoid tight hot-retry loops.

## 4. Artemis duplicate detection is a bounded deduplication layer

Artemis lets producers attach the provider-specific property **_AMQ_DUPL_ID**, using a fixed ID across resends. The broker can use its cache to recognize duplicate messages within the same address scope per its rules:

~~~java
TextMessage msg = context.createTextMessage(payload);
msg.setStringProperty("eventId", stableEventId);
msg.setStringProperty("_AMQ_DUPL_ID", stableEventId);
~~~

Example cache options in Artemis **broker.xml** (merge properly into your running broker layout):

~~~xml
<id-cache-size>20000</id-cache-size>
<persist-id-cache>true</persist-id-cache>
~~~

The cache has finite size, persistence config, and address/topology scope. An event replayed after its ID is evicted from the cache **may not be recognized as a duplicate by the broker**. Duplicate detection also does not prove the consumer committed business state.

Property **_AMQ_DUPL_ID** is an Artemis extension, not portable JMS; do not assume ActiveMQ Classic behaves identically. With Classic, provider-specific audit/producer-sequence mechanisms also do not replace **eventId + idempotent consumer**.

## 5. Java producer: do not equate a JMS commit exception with rollback

This example uses **Jakarta Messaging** with **org.apache.activemq:artemis-jakarta-client** matching the broker version. In Maven, a reference dependency looks like:

~~~xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.42.0</version>
</dependency>
~~~

Pull **eventId** from the durable outbox record; the code only illustrates **one publish attempt** and returns its status. Outbox DB management belongs to the relay.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CommitAwarePublisher {
    enum Outcome { CONFIRMED, UNKNOWN }

    public static Outcome publish(
            ActiveMQConnectionFactory factory,
            String user, String password,
            String stableEventId, String orderId) {

        try (JMSContext jms = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = jms.createQueue("orders.in");
            TextMessage msg =
                    jms.createTextMessage("OrderPaid:" + orderId);
            msg.setStringProperty("eventId", stableEventId);
            msg.setStringProperty("orderId", orderId);
            msg.setStringProperty("eventType", "OrderPaid");

            // Artemis-only, optional broker duplicate detection.
            msg.setStringProperty("_AMQ_DUPL_ID", stableEventId);

            jms.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, msg);

            jms.commit(); // May already have committed even if client gets an exception.
            return Outcome.CONFIRMED;
        } catch (Exception failure) {
            System.err.println("JMS outcome UNKNOWN eventId="
                    + stableEventId + ": " + failure.getMessage());
            return Outcome.UNKNOWN;
        }
    }
}
~~~

Call it with a **stableEventId re-read from the outbox on each retry**:

~~~java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61617");

CommitAwarePublisher.Outcome result =
        CommitAwarePublisher.publish(
                factory, brokerUser, brokerPassword,
                "payment-ORD-932-v1", "ORD-932");
~~~

- **CONFIRMED**: the commit call returned normally; the relay can update the outbox to `SENT`.
- **UNKNOWN**: do not mark `SENT`. Retry with the same `eventId` in a fresh JMS context, with backoff and monitoring.
- Some pre-commit errors definitely did not send; this example deliberately returns UNKNOWN for all exceptions to **avoid falsely marking SENT**. Production systems can classify errors more finely, yet must never guess when a transport error hits during commit.
- **Do not use rollback on a failed session to conclude the transaction does not exist on the broker.**

With ActiveMQ Classic, still use **transacted Session + commit()**, choosing the appropriate client and JMS package (Classic 5.x typically uses **javax.jms**) and omitting Artemis-specific properties. The outbox/inbox solution does not depend on any single broker.

## 6. Consumer: database committed while JMS ACK remains UNKNOWN

Consumers face a similar failure window. One receives `OrderPaid`, updates the database, and then **commits the JMS Session** to ACK. If the DB commits and the broker connection drops during JMS commit, two cases can occur:

1. The broker **received the ACK and committed**, so the message will not be redelivered.
2. The broker **did not commit the ACK**, so the message may be redelivered when the consumer session recovers.

The application **must not undo a committed business effect** just because it missed the JMS reply. If redelivered, it must recognize the event as already processed and ACK without re-applying the side effect.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as ActiveMQ broker
    participant C as Inventory consumer
    participant D as PostgreSQL
    B-->>C: Deliver E1
    C->>D: BEGIN + INSERT inbox + business effect
    D-->>C: DB COMMIT succeeded
    C->>B: JMS Session.commit() / ACK
    B--xC: Commit reply lost
    Note over C: DB committed, ACK outcome UNKNOWN
    Note over B,C: E1 may or may not redeliver
~~~

| DB commit | JMS commit | Action |
| --- | --- | --- |
| DB definitely rolled back | JMS commit not called | Roll back JMS if Session is still valid, allowing redelivery |
| DB commit succeeded | JMS commit succeeded | Message and business processing complete |
| DB commit succeeded | **JMS commit UNKNOWN** | Keep DB effect; on redelivery, deduplicate and ACK |
| **DB commit UNKNOWN** | JMS commit not called | Recover/reconcile DB via unique key; idempotent retry |
| DB commit succeeded | Consumer dies before JMS commit | Redelivery may occur; inbox handles safely |

Note: **early auto-ack** before business commit causes the reverse bug: the broker considers the message handled while the DB has no result. For critical work requiring boundary control, use a transacted Session or an appropriate acknowledge mode/framework and verify exact ordering.

## 7. Inbox: protecting side effects even under duplicate sends/deliveries

The consumer records processed events in the **same database transaction** as the business change. PostgreSQL example:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    event_id VARCHAR(120) PRIMARY KEY,
    order_id VARCHAR(120) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Processing pattern:

~~~text
BEGIN DB TRANSACTION
  inserted = INSERT processed_events(consumer_name, event_id)
             VALUES ('inventory-service', :eventId)
             ON CONFLICT DO NOTHING

  IF inserted == 1:
      INSERT inventory_reservations(event_id, order_id)
      VALUES (:eventId, :orderId)
      -- Update inventory (if any) in the SAME DB transaction.
  ELSE:
      skip side effect because event already processed
COMMIT DB TRANSACTION

COMMIT JMS SESSION
~~~

Use the key **(consumer_name, event_id)** because the same event can be processed independently by Inventory, Notification, and Audit. If one consumer group finds the inbox record already present, it only needs to acknowledge the message without re-running its side effect.

**`processed_events` must never commit before the side effect**: if the side effect fails, a pre-committed inbox record causes retries to skip unfinished business work. When calling APIs outside the DB such as sending emails or charging payments, a PostgreSQL transaction cannot make that API idempotent by itself; use an **idempotency key at the target service**, a downstream outbox, or separate reconciliation.

### What if the DB commit itself loses its reply?

The DB can also produce an UNKNOWN outcome when a connection drops right around COMMIT. When the DB transaction creates the **inbox record and side effect atomically**, retry by **eventId** over a new DB connection:

- The old transaction committed: the unique key exists; no additional side effect is created.
- The old transaction did not commit: the insert can succeed and the side effect is created for the first time.
- The old transaction is still in progress/unclear: manage timeouts/locks and reconcile via DB mechanisms; never assume rollback from an `IOException` alone.

The proper technique is making operations **idempotent**, rather than guessing outcomes from exceptions.

## 8. Java/JMS + JDBC: placing DB commit before JMS commit

The snippet below uses the **Artemis Jakarta JMS client**, **PostgreSQL JDBC**, and the tables from section 7. Its purpose is highlighting **indeterminate JMS commit** after the DB is durable; the code omits full reconnect frameworks, schedulers, or DLQ management logic.

Reference dependencies (pick versions compatible with your environment):

~~~xml
<dependencies>
  <dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.42.0</version>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
  </dependency>
</dependencies>
~~~

**ReliableInventoryConsumer.java**:

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class ReliableInventoryConsumer {
    public static void main(String[] args) throws Exception {
        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String brokerUser = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String brokerPassword = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");
        String dbUrl = Objects.requireNonNull(
                System.getenv("DB_URL"), "Missing DB_URL");
        String dbUser = Objects.requireNonNull(
                System.getenv("DB_USER"), "Missing DB_USER");
        String dbPassword = Objects.requireNonNull(
                System.getenv("DB_PASSWORD"), "Missing DB_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext jms = factory.createContext(
                brokerUser, brokerPassword,
                JMSContext.SESSION_TRANSACTED)) {
            JMSConsumer consumer = jms.createConsumer(
                    jms.createQueue("orders.in"));

            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(5000L);
                if (message == null) {
                    continue;
                }

                String eventId;
                try {
                    eventId = required(message, "eventId");
                    String orderId = required(message, "orderId");
                    applyDbOnce(
                            dbUrl, dbUser, dbPassword, eventId, orderId);
                } catch (Exception dbOrBusinessFailure) {
                    System.err.println("DB/business failure: "
                            + dbOrBusinessFailure.getMessage());
                    try {
                        jms.rollback();
                    } catch (JMSRuntimeException rollbackFailure) {
                        System.err.println(
                                "JMS rollback failed; recreate session");
                        break;
                    }
                    continue;
                }

                try {
                    jms.commit(); // ACK after DB is durable.
                    System.out.println("JMS ACK confirmed " + eventId);
                } catch (JMSRuntimeException commitFailure) {
                    System.err.println("UNKNOWN JMS commit " + eventId
                            + ": " + commitFailure.getMessage());
                    // Do not conclude rolled back and do not re-execute DB.
                    break; // Session broken; connection manager recreates it.
                }
            }
        }
    }

    private static String required(Message msg, String key)
            throws Exception {
        String value = msg.getStringProperty(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing JMS property: " + key);
        }
        return value;
    }

    private static void applyDbOnce(
            String url, String user, String password,
            String eventId, String orderId) throws SQLException {
        try (Connection db = DriverManager.getConnection(
                url, user, password)) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement dedup = db.prepareStatement(
                        "INSERT INTO processed_events "
                        + "(consumer_name, event_id) "
                        + "VALUES ('inventory-service', ?) "
                        + "ON CONFLICT DO NOTHING")) {
                    dedup.setString(1, eventId);
                    inserted = dedup.executeUpdate();
                }

                if (inserted == 1) {
                    try (PreparedStatement effect = db.prepareStatement(
                            "INSERT INTO inventory_reservations "
                            + "(event_id, order_id) VALUES (?, ?)")) {
                        effect.setString(1, eventId);
                        effect.setString(2, orderId);
                        effect.executeUpdate();
                    }
                    System.out.println("New business effect " + eventId);
                } else {
                    System.out.println("Already processed " + eventId);
                }
                db.commit();
            } catch (SQLException dbFailure) {
                try {
                    db.rollback();
                } catch (SQLException rollbackFailure) {
                    dbFailure.addSuppressed(rollbackFailure);
                }
                // DB commit may still be UNKNOWN, yet the unique key
                // prevents subsequent retries from repeating side effects.
                throw dbFailure;
            }
        }
    }
}
~~~

The producer must set **orderId** as a JMS property:

~~~java
message.setStringProperty("orderId", orderId);
~~~

In the lab, create the two PostgreSQL tables, configure **BROKER_URL/BROKER_USER/BROKER_PASSWORD** and **DB_URL/DB_USER/DB_PASSWORD**, and run the consumer alongside a properly configured producer. To demo actual inventory reservation, add stock updates with quantity checks in the **same DB transaction**; the reservation table here merely simulates a uniquely keyed side effect.

**Boundaries demonstrated:**

- The DB transaction covers both the **inbox marker** and the **reservation**, so the marker cannot commit while omitting the reservation.
- **`jms.commit()`** runs only after the DB commit succeeds or a duplicate is detected.
- When **`jms.commit()`** throws, the program does not call rollback as proof of undoing the ACK; it breaks out of the indeterminate JMS session so orchestration starts a fresh session.
- If the message is redelivered, the inbox record ensures it is only ACKed without creating a second reservation.
- For permanently malformed payloads, use bounded retries and DLQ/quarantine; never roll back infinitely in production.

## 9. Reconnect and failover fix the channel, not past commit outcomes

ActiveMQ Classic and Artemis provide reconnect/failover depending on client, transport, and HA configuration. **Recovering TCP/Connection does not tell you whether the previous JMS transaction committed or rolled back.**

| Mechanism | What it helps solve | Limitations |
| --- | --- | --- |
| Reconnect/failover | Re-establishes or restores transport when broker/connection fails | No portable API reports the outcome of a lost-reply commit |
| Persistent message | Retains backlog per policy/storage | Does not mean the consumer processed it |
| JMS local transaction | Groups sends/receives per session | Does not automatically span JDBC/HTTP |
| Artemis duplicate detection | Reduces duplicate sends inside broker cache | Does not prove side effects happened; finite cache |
| Outbox | Enables safe retries for publishing events | Does not prevent sending two JMS messages |
| Consumer inbox/unique key | Prevents duplicate side effects per `eventId` | Does not guarantee producer will publish the event |
| XA/JTA when supported | Coordinates commits across multiple resources | Can leave in-doubt transactions requiring recovery |

**Artemis:** transactions active during failover may roll back or raise client errors depending on HA/storage/provider state. If a failure hits right in the commit window, you still have to tolerate an indeterminate outcome.

**Classic:** failover transport has tracking/replay mechanisms under appropriate configs, yet it is not a certificate of exactly-once business processing. Artemis duplicate detection properties must not be copied onto Classic.

### Does XA/2PC eliminate all UNKNOWN outcomes?

An XA/JTA transaction manager can coordinate JMS and a database if **both resources support XA and are properly configured**. Yet when the coordinator/participant loses connectivity during prepare/commit, the system can end up with **in-doubt transactions** requiring recovery logs and manual/automated resolution. XA is more complex than local transactions and must be evaluated for availability, provider support, and operational cost. Outbox/inbox is often enough for asynchronous message flows, though the final choice depends on business requirements.

## 10. Reconciling when commit is UNKNOWN

When outbox event E1 enters UNCERTAIN state, not finding its `JMSMessageID` on the queue **is not proof that it did not commit**. The message might already be ACKed, in-flight, expired, in the DLQ, or routed to another subscription.

Reconciliation workflow by **eventId**:

1. **Producer:** inspect the outbox event, payload, destination, attempts, and timestamp of the error.
2. **Broker:** check logs, queue/subscription state, DLQ/expiry, and duplicate detection if instrumented; treat this as supporting evidence.
3. **Consumer:** query inbox **(consumerName, eventId)** alongside committed side effects to see which services completed.
4. **Decision:** if the consumer already processed it, do not re-run the side effect; if absent, inspect backlog/DLQ and retry publishing with the same `eventId` if needed.
5. **Replay:** cap attempt counts, keep `eventId`/causation metadata, monitor outcomes; escalate when breaching SLAs or hitting data conflicts.

| Observation | What must not be inferred |
| --- | --- |
| Queue depth equals 0 | Event was definitely not sent or was processed properly |
| A `JMSMessageID` is no longer on the queue | Broker definitely rolled back the transaction |
| `eventId` exists in Inventory's inbox | Audit and Notification have also processed it |
| Outbox marked SENT | All consumers have finished |
| `JMSRedelivered=false` | This business event was never sent before |
| Commit exception | Broker definitely does not have the message |

In systems with multiple consumer groups, the deduplication key must include **consumerName** so Inventory ACKing does not block Audit or Notification from receiving the same event.

## 11. Fault-injection experiments on the exact failure window

Merely **stopping the broker before send** only tests reconnect; it does not reproduce **broker committed but reply lost**. Test multiple cut points:

| Scenario | How to test | Criterion |
| --- | --- | --- |
| Broker down before send | Stop broker before relay publishes | Outbox holds event; relay retries once broker returns |
| Disconnect during producer commit | Use network proxy/fault injection cutting right in the commit window | Relay records UNKNOWN; retries with same `eventId` |
| JMS commit succeeds, relay dies before mark SENT | Deliberately throw after commit confirms, before updating outbox | Retry does not create a second side effect |
| Consumer dies before DB commit | Inject exception inside DB transaction | DB rolls back; broker can redeliver |
| Consumer dies after DB commit, before JMS commit | Kill/block process right at the boundary between the two commits | Inbox prevents duplicate reservation |
| JMS commit response lost after DB commit | Proxy cuts connection right on ACK commit | Consumer handles UNKNOWN, reconnects, deduplicates |
| DB commit reply lost | Cut DB connection right around COMMIT | Unique constraint makes retry idempotent |
| Broker restart with in-flight messages | Controlled restart preserving storage | No duplicate side effect after redelivery |

**Important note:** cutting TCP does not guarantee every run lands inside the exact window where the broker **committed without sending the reply**. Capture traces across broker, proxy, producer, and consumer and evaluate both **COMMITTED** and **NOT COMMITTED** branches. Never let a single exception prove which branch happened.

### Easily reproducible experiment without a network proxy

1. Write an outbox event with fixed `eventId` **payment-ORD-932-v1**.
2. Producer sends and receives **successful JMS commit**.
3. Intentionally skip **marking outbox SENT**, simulating a relay crash before recording it.
4. Let the relay retry publishing the same `eventId`.
5. If the duplicate detection cache is active, the broker may filter the resend; even if not, the **inbox must guarantee exactly one reservation**.
6. Inspect the unique constraint and side-effect row counts; do not merely count queue messages.

This scenario tests the branch where **the broker committed but the producer failed to persist the result**. It complements, rather than replaces, direct fault injection on the commit response.

### Signals to capture

~~~text
eventId=payment-ORD-932-v1
producerAttempt=3
jmsCommitOutcome=UNKNOWN
brokerDestination=orders.in
consumerName=inventory-service
dbEffect=ALREADY_PROCESSED
jmsAckOutcome=CONFIRMED
~~~

Track **outbox oldest age**, UNCERTAIN event count, JMS commit failures, reconnects/failovers, DLQ, redeliveries, inbox duplicate-hit rate, processing latency, and SLA-breaching events. Never put passwords or sensitive payloads into logs.

## 12. Anti-patterns to avoid

| Handling approach | Fundamental flaw | Safe alternative |
| --- | --- | --- |
| Catch commit exception and report definite rollback | Broker may already have committed | Outcome UNKNOWN |
| Drop event on commit error to avoid duplicates | Can lose the event | Outbox retry with same `eventId` |
| Generate a new `eventId` on each retry | Consumer cannot deduplicate | Stable ID from the first attempt |
| Call rollback after commit exception and claim undone | Rollback cannot cancel an already-completed commit | Discard broken session; retry/reconcile |
| Rely on `JMSRedelivered` to stop duplicates | Producer resend can be a brand-new JMS message | Inbox keyed by `eventId` |
| Rely solely on Artemis duplicate ID cache | Cache is finite and non-portable | Consumer idempotency |
| Mark outbox SENT before JMS commit | Relay crash leaves event unpublished | Mark after confirmed commit |
| See empty queue and resend with a new ID | Empty queue does not prove outcome | Reconcile `eventId` and retry safely |
| Reuse the same broken Session to retry commit | Transaction state is no longer trustworthy | Fresh JMS session per provider contract |
| Infer DB committed from JMS transaction | Two independent transactions | Outbox/inbox or properly configured XA |
| Infinite rollback on invalid payload | Poison message clogs the system | Bounded retries, DLQ/quarantine |

## 13. Questions to verify a design tolerates UNKNOWN

| Question | What must be proven by test or design |
| --- | --- |
| Producer does not know if JMS commit succeeded? | Event remains in outbox; retryable with same `eventId` |
| Relay dies after JMS commit, before marking SENT? | Retry creates no duplicate business effect |
| DB committed, consumer lost JMS ACK? | May redeliver without repeating side effects |
| DB commit also returns a network error? | Unique key and transaction enable safe retry/reconciliation |
| Broker duplicate cache lost the ID? | Consumer inbox still protects the outcome |
| Message is sitting in DLQ? | Process exists to fix/replay keeping original `eventId` |
| Multiple subscriber groups receive the event? | Inbox keyed on `(consumerName, eventId)` |
| Side effects over HTTP or payment gateway? | Target service has idempotency key/reconciliation |
| Reconnect succeeded? | Do not infer outcome of prior commit from reconnect |
| Queue metrics show empty? | Not used as proof that business work completed |

**An indeterminate commit outcome is a client-knowledge state, not a broker rollback state.** In ActiveMQ Classic and Artemis, the reliable way to build flows is keeping events in an **outbox**, retrying with a **stable `eventId`**, having consumers process **idempotently inside a DB transaction** before **committing JMS**, and reconciling when data fails to converge promptly. Failover, persistence, DLQ, and duplicate detection aid recoverability, while **transaction boundaries and business keys** preserve correctness even when commit replies are lost.
