# Duplicate Messages Due to Timeout, Reconnect, Rollback, or Missing Business Deduplication

> **Chapter:** Troubleshooting  
> **Scope:** Apache ActiveMQ Classic and Artemis; producer send/commit, consumer acknowledgment, transaction rollback, reconnect/failover, redelivery, duplicate detection, and business-layer idempotency.  
> **Goal:** Distinguish message redelivery from duplicate production; identify indeterminate outcome windows after timeouts; use stable event IDs, broker duplicate detection where appropriate, and database inbox/outbox patterns to protect side effects.

## 1. Why Can a Message Appear Multiple Times?

"Duplicate messages" often refers to several distinct situations. You must determine whether **the same business event** was created once and delivered multiple times by the broker, or whether the producer actually created and sent multiple distinct messages for the same business action.

Four common causes:

1. **Producer timeout after broker accepted the message:** the broker recorded send/commit, yet the response was lost. The producer does not know the outcome, and retrying can create a second message.
2. **Consumer finished work before the broker recorded ACK:** the broker sees an incomplete delivery and redelivers. External side effects may already have happened on the first pass.
3. **Transaction rollback or session loss before commit:** unacknowledged received messages return to the queue for redelivery.
4. **Reconnect/failover creates indeterminate operation outcomes:** the connection drops while send, commit, or ACK is in flight; the client restores connectivity, yet the application must handle the in-doubt state.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database

    P->>B: send(eventId=order-42:paid)
    B->>B: Persist / accept
    B--xP: Response lost
    P->>B: Retry same business event
    B->>C: Possible duplicate delivery
    C->>DB: Write side effect
    DB-->>C: Commit succeeds
    C--xB: ACK/commit response lost
    B->>C: Redelivery
    C->>DB: Receive same eventId again
    DB-->>C: Inbox reports already processed
    C->>B: ACK this delivery
```

A messaging system must generally accept **at-least-once processing** across failure windows. The practical goal is making duplicate processing safe via idempotency rather than assuming a message can only ever appear once under all conditions.

## 2. Distinguish Duplicate Types

| Phenomenon | What actually happened | Evidence to inspect |
| --- | --- | --- |
| Redelivery | Broker re-delivers the same message after missing ACK/commit | Same business `eventId`, `JMSRedelivered=true`, rising delivery count |
| Duplicate production | Producer resent the same business event after timeout/unknown commit | Possibly two distinct `JMSMessageID`s with the same `eventId` |
| Consumer side-effect duplicate | Consumer executed the same business action multiple times before ACK succeeded | Logs/DB/API show the same idempotency key |
| Broken retry generating new event | Each retry generates a new UUID for the same business action | Nearly identical payloads with different `eventId`s |
| Bridge/forward duplicate | Message resent when bridge/reconnect did not know whether target received it | Duplicates at target destination; inspect bridge and duplicate detection |
| Intentional replay | Outbox, operator, or replay tool re-emits historical events | Same event ID emitted within a replay window |

**Do not conclude duplicate production solely from queue message count.** One message may be redelivered repeatedly while still being a single pending record. Conversely, two messages sent separately by a producer can carry two provider message IDs yet represent the same business event.

### 2.1. `JMSMessageID` is not a business idempotency key

`JMSMessageID` is assigned by the provider to a sent message. When an application retries the same business action via a fresh send, the provider can assign a new `JMSMessageID`. Therefore, do not use it as the business deduplication key.

`JMSCorrelationID` serves request/reply correlation or message linking. It can serve as an idempotency key only if the application explicitly defines that contract; JMS does not guarantee correlation ID uniqueness.

Generate the business event ID **once**, when the business event is confirmed, and preserve it across every retry:

```text
eventId          = order-42:payment-authorized:v1
aggregateId      = order-42
aggregateVersion = 7
producerId       = payment-service
correlationId    = checkout-request-991
```

If retrying the payment event, `eventId` remains `order-42:payment-authorized:v1`. Never generate a new UUID on each `send` attempt.

## 3. Producer Failure Windows: Timeout Does Not Prove the Broker Did Not Receive

### 3.1. Send timeout after broker acceptance

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker

    P->>B: SEND event-123
    B->>B: Route / persist
    B--xP: SEND response lost
    Note over P: Timeout: outcome unknown
    P->>B: Retry event-123
    B->>B: May route a second time
```

From the producer's perspective, a timeout only tells you **the client did not receive a result within the deadline**. It does not distinguish among:
- Broker never received the request.
- Broker received it but has not finished processing.
- Broker processed successfully, yet the response was lost on the network.
- Broker processed successfully, then the connection reset before the client read the response.

Therefore, retrying immediately with a new message lacking an idempotency key can create duplicates.

### 3.2. Lost commit response

In a transacted JMS session, `send` enqueues messages into the transaction. `session.commit()` requests transaction commit. If the connection drops during commit:
- Commit may not have reached the broker.
- Broker may have committed, yet the response was lost.
- Client may receive an exception/timeout without knowing for sure whether the transaction persisted.

This is an **unknown outcome** and must not be automatically interpreted as "commit definitely rolled back." Safe retry requires a stable event ID and deduplication at the broker or consumer.

### 3.3. ActiveMQ Classic Failover Transport

Classic Failover Transport provides reconnect across a URI list. Example:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false&initialReconnectDelay=100&maxReconnectDelay=5000&useExponentialBackOff=true&timeout=3000
```

- `randomize=false`: tries URIs in declared order.
- `initialReconnectDelay`, `maxReconnectDelay`, `useExponentialBackOff`: control reconnect pacing.
- `timeout=3000`: send operations may fail after waiting 3 seconds; timeout does not mean the connection was destroyed or the broker definitely did not process the message.
- `maxReconnectAttempts`: bounds reconnects after an initial connection succeeded; `startupMaxReconnectAttempts` governs initial startup separately.
- `trackMessages=true`: Failover Transport caches in-flight messages to flush upon reconnect. This is transport recovery, not a substitute for business idempotency; if the broker already received a message whose response was lost, resends must still be handled safely.

Classic Failover Transport tracks transactions and replays them on reconnect in supported cases. If failover occurs while a commit is in flight, the transaction may be **in-doubt**. Classic documentation notes that failed commits can throw `TransactionRolledBackException` to tell the application the transaction must be retried; with multiple consumers/connections, redelivery ordering and outstanding ACKs require dedicated testing.

### 3.4. Artemis client reconnect also does not resolve business side effects

The Artemis Core client has reconnect/failover options to reconnect and recreate sessions/consumers as configured. Even when client recovery succeeds:
- In-flight send/commit calls may still have unknown outcomes to the application.
- Consumers may receive unACKed messages again.
- Databases or HTTP calls already executed do not roll back just because the JMS connection dropped.

Distinguish **client reconnect** from **business transaction recovery**. Reconnect keeps transport running; idempotency handles the same event executing again.

## 4. Consumer Failure Windows: DB Commit and JMS ACK Are Not One Transaction by Default

### 4.1. DB committed, JMS ACK not committed yet

This is the most common cause of duplicate side effects:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Database

    B->>C: Deliver event-123
    C->>DB: UPDATE orders / INSERT payment
    DB-->>C: COMMIT OK
    C->>B: JMS session.commit (ACK)
    B--xC: Connection lost before response
    Note over B: Delivery not confirmed with certainty
    B->>C: Redeliver event-123
    C->>DB: Re-process
```

The database and the broker have two independent transaction managers. `session.commit()` commits only the JMS session; it does not commit or roll back the JDBC transaction.

If a consumer simply does:
1. Write DB.
2. Call `session.commit()`.

then crashing between those two steps leaves DB changes persisted while the message redelivers. The consumer must recognize the event was already processed.

### 4.2. ACKing before DB commit risks losing business work

Reversing the order is also unsafe:

1. ACK/commit JMS.
2. Write DB.
3. DB transaction fails or process crashes.

The broker marks the message complete and will not redeliver; the business update can be lost. For database side effects, typically choose **DB commit first, JMS ACK second**, paired with an inbox to make redelivery safe.

### 4.3. `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, and transacted sessions

| Mode | Acknowledgment point | Risk during business processing |
| --- | --- | --- |
| `AUTO_ACKNOWLEDGE` | Provider ACKs per `receive()`/listener callback semantics | With synchronous receive, ACK may occur when `receive` returns before business code finishes |
| `CLIENT_ACKNOWLEDGE` | Application calls `Message.acknowledge()` | Within a session, acknowledge may confirm all messages delivered by that session; requires clear batch/session scope |
| Transacted session | `session.commit()` confirms receives in transaction; `rollback()` redelivers | Easy to place ACK after processing, yet JMS transactions do not include JDBC by default |
| XA/JTA | Transaction manager coordinates XA resources | Adds overhead and in-doubt recovery procedures; does not cover arbitrary HTTP side effects |

For consumers that write DB then ACK, a transacted session typically gives clean control:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Message message = consumer.receive(5000);
if (message != null) {
    // Business work + DB transaction
    // Commit JMS ACK only after DB commit.
    session.commit();
}
```

If the DB transaction fails, roll back the DB and call `session.rollback()` so the broker redelivers. If the DB committed yet the JMS commit fails, the inbox detects the duplicate upon redelivery.

## 5. Observe Redelivery Without Confusing It with Idempotency

JMS provides `JMSRedelivered` to indicate whether a message is being redelivered. Jakarta Messaging also defines `JMSXDeliveryCount`: the first delivery is 1, and 2 or higher indicates redelivery. Providers are not required to persist this exact count across every failure/restart; use it for diagnostics, not business identity.

Logging example:

```java
String eventId = message.getStringProperty("eventId");
boolean redelivered = message.getJMSRedelivered();

int deliveryCount = 1;
if (message.propertyExists("JMSXDeliveryCount")) {
    deliveryCount = message.getIntProperty("JMSXDeliveryCount");
}

log.warn("eventId={} redelivered={} deliveryCount={}",
        eventId, redelivered, deliveryCount);
```

These fields answer "might the broker have delivered this message before?", not "did the business side effect commit?". The consumer must still check the inbox by `eventId`.

## 6. Consumer Deduplication Using a Transactional Inbox

### 6.1. Inbox table with unique key

A simple PostgreSQL table:

```sql
CREATE TABLE consumer_inbox (
    consumer_name  varchar(120) NOT NULL,
    event_id       varchar(200) NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

`consumer_name` is part of the key so the same event can be processed independently by different logical consumers. If an event should only ever be processed once system-wide, the contract can use `event_id` as the primary key; choose the scope matching business requirements.

### 6.2. Processing flow

Inside a single DB transaction:
1. Attempt to insert `(consumer_name, event_id)`.
2. If the insert succeeds, execute business updates in **the same DB transaction**.
3. If the unique key already exists, the event was already processed; skip side effects.
4. Commit the DB transaction.
5. Only afterward commit the JMS transaction to ACK.

If the process crashes after step 4 and before step 5, the broker redelivers. Next time, the insert hits a conflict, the consumer skips the business update, and ACKs the message. Database side effects apply only once for that inbox key.

### 6.3. Java/Jakarta JMS + JDBC with PostgreSQL

Example using Jakarta Messaging and a preconfigured `DataSource`. `businessHandler` must use the **exact same JDBC connection** passed in so domain changes and inbox records commit/roll back together.

```java
import jakarta.jms.Connection;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import javax.sql.DataSource;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class IdempotentConsumer {

    private final DataSource dataSource;
    private final BusinessHandler businessHandler;

    public IdempotentConsumer(
            DataSource dataSource,
            BusinessHandler businessHandler) {
        this.dataSource = dataSource;
        this.businessHandler = businessHandler;
    }

    public void run(Connection connection, String queueName)
            throws Exception {

        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        Queue queue = session.createQueue(queueName);
        MessageConsumer consumer = session.createConsumer(queue);

        connection.start();

        try {
            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    continue;
                }

                try {
                    String eventId =
                            message.getStringProperty("eventId");
                    String eventType =
                            message.getStringProperty("eventType");

                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                                "Expected TextMessage");
                    }
                    if (eventId == null || eventId.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing eventId");
                    }

                    String body = ((TextMessage) message).getText();

                    processOnce(eventId, eventType, body);

                    // DB committed. Commit JMS ACK only afterward.
                    session.commit();

                } catch (Exception failure) {
                    try {
                        session.rollback();
                    } catch (Exception rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    throw failure;
                }
            }
        } finally {
            consumer.close();
            session.close();
        }
    }

    private void processOnce(
            String eventId,
            String eventType,
            String body) throws Exception {

        try (java.sql.Connection db = dataSource.getConnection()) {
            db.setAutoCommit(false);

            try {
                int inserted;
                String sql = """
                    INSERT INTO consumer_inbox
                        (consumer_name, event_id)
                    VALUES (?, ?)
                    ON CONFLICT (consumer_name, event_id) DO NOTHING
                    """;

                try (PreparedStatement ps =
                             db.prepareStatement(sql)) {
                    ps.setString(1, "order-projection-v1");
                    ps.setString(2, eventId);
                    inserted = ps.executeUpdate();
                }

                if (inserted == 1) {
                    // All business updates must use this db connection.
                    businessHandler.apply(
                            db, eventType, eventId, body);
                } else {
                    // Event already committed earlier: intentional no-op.
                    System.out.println(
                            "DUPLICATE_SKIPPED eventId=" + eventId);
                }

                db.commit();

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

    public interface BusinessHandler {
        void apply(
                java.sql.Connection db,
                String eventType,
                String eventId,
                String body) throws Exception;
    }
}
```

**Key points of the example:**

- `INSERT ... ON CONFLICT DO NOTHING` is PostgreSQL syntax. For other databases, use the corresponding unique constraint/upsert mechanism.
- Inbox insert and domain update share the **same DB transaction**; do not acquire a separate `DataSource` connection inside `businessHandler`.
- DB commits before `session.commit()` ACKs. If the JMS commit fails, the message may redeliver while the inbox prevents a second update.
- If `businessHandler` calls an HTTP/payment service, HTTP side effects are outside the JDBC transaction. Pass an idempotency key to that service or use a stateful workflow/outbox/saga.
- `consumer_name` must stay stable per logical handler/version. Renaming it arbitrarily on deploy can reprocess existing events under a new inbox scope.

### 6.4. Inbox retention is part of correctness

Never purge inbox records too early. Retention must exceed:
- Maximum producer retry duration.
- Redelivery window and DLQ replay window.
- How far back operators might replay historical events.
- How far back disaster recovery might restore brokers/stores from old backups.

If inbox records are deleted and an old message replays, side effects can run again. For financial domains, you may need long-term idempotency key retention or business ledger keys independent of message broker retention.

## 7. Producer Deduplication Using a Transactional Outbox

The inbox protects consumers. The outbox protects the **database business transaction → message publish** boundary.

### 7.1. Why is an outbox needed?

If an application does:
1. Commit order in DB.
2. Send `OrderCreated` to broker.

a crash between the two steps can create an order with no event. Reversing the order to send before DB commit can emit an event for an order that later rolls back.

An outbox writes business changes and the event row inside **one single DB transaction**:

```mermaid
flowchart LR
    API["Command/API"] --> TX["DB transaction"]
    TX --> O["Update order"]
    TX --> OB["Insert outbox event"]
    OB --> PUB["Outbox publisher"]
    PUB --> MQ["JMS broker"]
    MQ --> IN["Consumer inbox"]
    IN --> DB2["Business projection"]
```

### 7.2. Minimal outbox schema

```sql
CREATE TABLE outbox_event (
    event_id       varchar(200) PRIMARY KEY,
    aggregate_id   varchar(200) NOT NULL,
    event_type     varchar(160) NOT NULL,
    payload        jsonb NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    published_at   timestamptz,
    attempts       integer NOT NULL DEFAULT 0,
    locked_by      varchar(120),
    locked_until   timestamptz
);

CREATE INDEX outbox_unpublished_idx
    ON outbox_event (created_at)
    WHERE published_at IS NULL;
```

Transaction creating an order while inserting into the outbox:

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('order-42', 'PAID');

INSERT INTO outbox_event(
    event_id, aggregate_id, event_type, payload
) VALUES (
    'order-42:paid:v1',
    'order-42',
    'OrderPaid',
    '{"orderId":"order-42","version":7}'::jsonb
);

COMMIT;
```

The publisher reads unpublished rows, sends messages carrying the exact `event_id`, waits for broker send/commit confirmation, and then updates `published_at`.

**Publishers can still send duplicates:** the broker may accept the message while the process crashes before updating `published_at`. Upon restart, the row remains pending and gets resent. That is why an outbox must pair with a consumer inbox or broker duplicate detection—an outbox alone does not guarantee exactly-once delivery.

### 7.3. Claiming rows with multiple publishers

With PostgreSQL, multiple publishers can claim batches using `FOR UPDATE SKIP LOCKED` in a short transaction, then publish outside the DB transaction. Store lease/claim owner and lease expiry so a crashed worker does not lock rows forever.

Never hold DB row locks while waiting on slow network sends; that prolongs transactions and causes contention. A common design:
1. Claim rows and record `locked_by`, `locked_until`.
2. Commit claim.
3. Publish with the event ID.
4. Mark published after broker confirmation.
5. Once the lease expires, another worker may reclaim; duplicates are handled by event ID.

If ordering per aggregate must be preserved, claiming/dispatching must preserve sequential `aggregateVersion` for the same `aggregate_id`; multiple publishers could emit version 8 before version 7 without partitioning/locking policies.

## 8. Artemis Broker-Side Duplicate Detection

Artemis supports duplicate detection via the special message property **`_AMQ_DUPL_ID`**. In JMS, the property value must be a `String`.

Producer example:

```java
TextMessage message = session.createTextMessage(payload);

message.setStringProperty("eventId", eventId);
message.setStringProperty("_AMQ_DUPL_ID", eventId);

producer.send(message);
```

The broker maintains a circular ID cache **per address**:
- If the ID is already in the address's cache, the duplicate message is not routed to queues.
- If not present, the broker records the ID and routes the message.
- The cache has finite capacity; when full, new IDs overwrite old entries.
- Message acknowledgment or expiry does not remove IDs from the cache.
- The current default in Artemis documentation is `id-cache-size=20000`; `persist-id-cache=true` is the default, persisting the cache for recovery across restarts.

### 8.1. Cache configuration

Fragment inside `<core>`:

```xml
<core>
    <id-cache-size>100000</id-cache-size>
    <persist-id-cache>true</persist-id-cache>

    <address-settings>
        <address-setting match="orders">
            <id-cache-size>100000</id-cache-size>
        </address-setting>
    </address-settings>
</core>
```

`id-cache-size` can be set globally or per address; per-address settings override the global setting for matching addresses. Size it according to the **number of unique IDs possible within the retry/replay window**, not the current queue depth.

If a system emits 10,000 events/second and may replay an event after 30 minutes, that window can span 18 million IDs. A 20,000-entry cache cannot recognize duplicates after 30 minutes; old IDs were already overwritten. This is a cache capacity calculation, not a recommendation to hardcode one size across all brokers.

### 8.2. Limits of broker duplicate detection

- The cache is **per address**: the same ID sent to a different address is not treated as a broker-wide duplicate.
- The cache is finite: duplicates arriving after eviction can be routed again.
- Duplicate detection only prevents the broker from re-routing duplicate messages at the receiving address; it does not protect DB/HTTP side effects already executed at the consumer.
- If the producer generates a new ID per retry, the broker cannot recognize it as the same business event.
- When multiple queues route from one address, detection occurs before routing to that address's queues per broker behavior.
- `persist-id-cache=true` adds write/persistence overhead; evaluate performance under realistic load.

### 8.3. Duplicate detection in transactions

When a producer sends messages in a transaction, IDs must represent individual business events and stay stable across retries. Artemis documentation notes that if the broker detects a duplicate ID inside a transaction, the transaction may be ignored per duplicate-detection semantics; therefore, test specific batch/transaction boundaries carefully, especially when one transaction carries multiple messages and one ID is duplicate.

**Broker duplicate detection is an optimization on the ingress path. The consumer inbox remains the final safeguard for business side effects.**

## 9. ActiveMQ Classic: Redelivery Policy and Application-Layer Deduplication

Classic provides client/broker redelivery policies to control delays, exponential backoff, and retry counts. This is a **retry policy**, not business-event-ID deduplication.

Java example with Classic client:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(
            "failover:(tcp://broker-a:61616,tcp://broker-b:61616)"
            + "?randomize=false&timeout=3000");

RedeliveryPolicy policy = factory.getRedeliveryPolicy();
policy.setInitialRedeliveryDelay(1000);
policy.setUseExponentialBackOff(true);
policy.setBackOffMultiplier(2.0);
policy.setMaximumRedeliveryDelay(30000);
policy.setMaximumRedeliveries(5);
```

With this configuration, consumer retries use increasing delays capped at 30 seconds and up to 5 redeliveries before the message is treated as poison per policy. Align how initial deliveries and redelivery attempts are counted across dashboards and runbooks; do not sum receive counts arbitrarily.

Artemis address setting example:

```xml
<address-settings>
    <address-setting match="orders">
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
        <max-redelivery-delay>30000</max-redelivery-delay>
        <max-delivery-attempts>6</max-delivery-attempts>
        <dead-letter-address>DLQ</dead-letter-address>
    </address-setting>
</address-settings>
```

Artemis `max-delivery-attempts` counts delivery attempts per broker semantics; a value of 6 typically allows that total number of deliveries before routing to DLQ. Verify via tests on your exact version to align broker metrics and application logs.

**Do not use infinite retries for unrecoverable business errors.** Rapid retries thrash the broker, consume CPU/network, and can pin a failing message at the head of the queue. Use delay/backoff, bounded attempts, DLQ/quarantine, and a fix/replay procedure.

## 10. Why `JMSRedelivered` and Delivery Count Cannot Replace an Inbox

Suppose a consumer receives `event-42`, commits DB, and then the ACK never reaches the broker. On the next redelivery, `JMSRedelivered=true` lets logs show redelivery occurred. However, if the consumer skipped messages solely because `JMSRedelivered=true`, it could skip a message whose DB transaction **never committed** on the first attempt.

Conversely, duplicate production can emit a fresh message with `JMSRedelivered=false` yet the same `eventId` as a previous message. Therefore:

- `JMSRedelivered` and `JMSXDeliveryCount`: **delivery diagnostics**.
- `eventId`: **business identity**.
- Inbox unique constraint: **business deduplication**.
- `_AMQ_DUPL_ID`: **Artemis broker-side send deduplication**.
- DLQ: **isolation for failed-retry messages**, not idempotency.

## 11. Common Idempotency Mistakes

| Mistake | Why it is unsafe | Fix |
| --- | --- | --- |
| Generating a new UUID on each retry | Broker/consumer treat retries as distinct events | Generate `eventId` once and persist it |
| Using `JMSMessageID` as business key | Provider may assign a new ID upon resend | Use domain event ID |
| Checking only `JMSRedelivered` | Producer duplicates may lack the redelivered flag | Deduplicate by event ID |
| Writing inbox and committing DB, while domain update is in another transaction | Inbox may commit while side effect fails or vice versa | Same single DB transaction |
| ACKing JMS before DB commit | Crash after ACK can lose business update | DB commit first, then JMS ACK, plus inbox |
| Calling payment API before writing inbox | Crash can charge twice on retry | Pass idempotency key to payment API |
| Too-short inbox retention | Old replays arrive after records are purged | Retention exceeding replay/recovery windows |
| Too-small Artemis cache | IDs evict before producer retries | Size by peak unique ID rate × retry window |
| Retrying commit timeouts forever | Unknown outcomes continuously create duplicates | Deadlines, backoff, stable ID, reconciliation |
| Using DLQ as duplicate disposal | Valid messages may be dead-lettered by mistake | Deduplicate before business side effects |

## 12. Diagnosing Duplicates Along a Timeline

When a "duplicate order processing" report arrives, gather evidence for one specific `eventId`:

1. **Producer:** event creation time, event ID, send attempt count, commit result/timeout, connection URI, and reconnect count.
2. **Broker:** broker/address/queue, `JMSMessageID`, enqueue/dequeue, redelivery count/flag, duplicate-detection warnings, transaction outcomes, and DLQ.
3. **Consumer:** consumer instance, delivery timestamp, `JMSRedelivered`, delivery count, inbox insert result, DB commit, JMS commit/rollback.
4. **Downstream:** idempotency key sent to HTTP/payment APIs, response, request ID, and committed side effects.
5. **Replay/retry:** operator replays, outbox retries, schedulers, app retry policies, and deployment/restart timestamps.

### 12.1. Quick diagnosis matrix

| Symptom | Likely cause | Confirming evidence |
| --- | --- | --- |
| Same `eventId`, two `JMSMessageID`s, both `JMSRedelivered=false` | Producer resent after timeout or outbox retry | Producer send logs, broker enqueue count |
| Same `eventId`, `JMSRedelivered=true` | Consumer ACK/transaction incomplete | Consumer rollback, connection loss, delivery count |
| One `JMSMessageID`, multiple consumer receives | Redelivery of the same message | Broker delivery/ack logs, consumer restarts |
| DB has two side-effect rows for same event | Missing unique constraint/inbox or side effect outside transaction | DB audit, transaction boundaries |
| Duplicates only after broker restart/long replay | Artemis duplicate cache eviction/unpersisted ID cache or replay window exceeded cache | `id-cache-size`, `persist-id-cache`, broker logs |
| Duplicates appear during Classic failover | In-flight send/commit or client retry | Failover transport logs, `TransactionRolledBackException` |
| Duplicates after DLQ replay | Replay generated new ID or inbox retention expired | DLQ operator logs, event ID, and inbox retention |
| Message redelivered with no DB effect | Consumer rolled back before DB commit or validation failed | DB audit and exception stack |

### 12.2. Structured logging for correlation

Every message-processing log entry should include at minimum:

```json
{
  "eventId": "order-42:payment-authorized:v1",
  "aggregateId": "order-42",
  "aggregateVersion": 7,
  "jmsMessageId": "ID:broker-1-12345-678:1:1:1",
  "jmsRedelivered": true,
  "jmsxDeliveryCount": 2,
  "consumerName": "payment-projection-v1",
  "consumerInstance": "pod-3",
  "inboxInserted": false,
  "dbCommitted": true,
  "jmsCommitted": true
}
```

Do not log full sensitive payloads. `eventId`, broker/queue, message ID, delivery flags, consumer instance, and commit outcomes are usually enough to reconstruct the timeline; logging tokens/payment details must obey data policies.

## 13. Lab Tests: Reproducing the Four Duplicate Windows

Use a dedicated lab queue and fixed event ID `lab-order-42:paid:v1`. Never trigger real side effects like charging cards; use a counter table in a test database instead.

### Test A — Producer response lost after broker acceptance

1. Send a persistent message with a fixed event ID.
2. Use proxy/fault injection to cut the response path after the broker receives the request.
3. Producer times out and retries with the same event ID.
4. Keep broker duplicate detection disabled initially to observe duplicate production.
5. Verify the queue can hold two messages with two provider IDs and the same event ID.
6. Enable Artemis `_AMQ_DUPL_ID` or the consumer inbox, rerun, and verify only one business side effect occurs.

### Test B — Consumer DB committed, JMS ACK not committed

1. Consumer receives message in a transacted session.
2. Execute inbox insert and business update in one DB transaction, commit DB.
3. Kill the process before `session.commit()`.
4. Restart the consumer.
5. Broker redelivers the message; inbox insert conflicts and business update does not run a second time.
6. Consumer commits the JMS transaction to ACK.

### Test C — Repeated rollbacks

1. Consumer receives message.
2. Intentionally throw an exception before DB commit.
3. Roll back DB and JMS session.
4. Observe `JMSRedelivered`/`JMSXDeliveryCount`, redelivery delay, and attempt counts.
5. Once past limit, confirm the message moves to DLQ per broker policy.
6. Fix the cause and replay from DLQ with the same event ID; inbox no-ops if the event already completed earlier.

### Test D — Commit response lost during failover

1. Send/receive within a transaction.
2. Fault-inject broker/network while `commit()` is waiting.
3. Record exception and classify transaction outcome as unknown/in-doubt.
4. Reconnect and inspect the event ID in broker/inbox.
5. Retry strictly with the stable event ID.
6. Verify no second side effect is created.

### 13.1. PASS criteria

- One business event keeps the same `eventId` across all retries/replays.
- Producer timeouts are never interpreted as guaranteed send failures.
- Consumer DB updates and inbox inserts share the same transaction.
- DB commits before JMS ACK; ACK failures trigger redelivery without re-running side effects.
- `JMSRedelivered`/delivery count are logged but never used as an idempotency key.
- Artemis duplicate cache is tested for both eviction and restart behavior.
- Classic failover/transaction replay is tested on the exact deployed client version.
- DLQ replays preserve the event ID and maintain an audit trail.
- HTTP/payment side effects carry idempotency keys or dedicated reconciliation.

## 14. Design and Operations Checklist

- [ ] Business event IDs are generated once and persisted before publishing.
- [ ] Producer retries reuse the same event ID rather than generating new UUIDs.
- [ ] `JMSMessageID` is used only to trace provider messages, never as a business key.
- [ ] Producer timeouts/commit timeouts are treated as unknown outcomes until reconciled.
- [ ] Consumers enforce unique inbox constraints scoped per logical consumer.
- [ ] Inbox insert and DB domain update share one DB transaction.
- [ ] DB commit occurs before JMS ACK/commit.
- [ ] Consumer redeliveries are safe and handlers are idempotent.
- [ ] HTTP/payment side effects receive idempotency keys or have reconciliation workflows.
- [ ] Artemis `_AMQ_DUPL_ID` uses stable IDs; `id-cache-size` covers the retry/replay window.
- [ ] Artemis `persist-id-cache` is chosen according to durability/performance needs.
- [ ] Classic Failover Transport, timeout, `trackMessages`, and transaction behaviors are configured/tested per version.
- [ ] Redelivery delay/backoff and max attempts are bounded.
- [ ] DLQ has alerts, retention, auditing, and a replay runbook.
- [ ] Inbox retention exceeds retry, redelivery, DLQ replay, and disaster recovery windows.
- [ ] Logs capture event ID, provider message ID, redelivery flag/count, consumer instance, and commit result.
- [ ] Producer response loss, consumer ACK loss, rollbacks, and broker reconnects have been fault-injected.

## 15. Self-Check Questions

1. Why does a producer timeout not prove the broker never received the message?
2. Why does retrying the same business event with a new UUID break deduplication?
3. How does `JMSMessageID` differ from `eventId`?
4. What can happen if the consumer commits the DB before committing the JMS ACK?
5. Why does ACKing before DB commit risk losing business updates?
6. Can `JMSRedelivered` and `JMSXDeliveryCount` replace an inbox?
7. Which transaction must enclose both the inbox insert and the business update?
8. If the business handler calls a payment HTTP API, does a JDBC inbox automatically protect HTTP side effects?
9. What scope is Artemis `_AMQ_DUPL_ID` cached under?
10. Why does an overly small `id-cache-size` disable duplicate detection over longer intervals?
11. Does Classic Failover Transport timeout mean the connection closes immediately?
12. Does `trackMessages=true` replace consumer idempotency?
13. In which failure window can an outbox still publish duplicates?
14. Why must inbox records be retained long enough to cover DLQ replays/disaster recovery?

**Hints:** (1) response may be lost after broker committed; (2) each retry gets a new identity; (3) provider ID vs. business identity; (4) redelivery and duplicate side effects; (5) ACKing then crashing before DB commit loses the event; (6) no; (7) the DB transaction enclosing both inbox and domain updates; (8) no, APIs need idempotency keys/reconciliation; (9) per address; (10) circular cache overwrites old IDs; (11) no, timeout only fails the send operation while the connection may remain; (12) no; (13) broker accepted the message, yet publisher crashed before marking outbox published; (14) old replays must not re-run side effects.

## 16. References

- [Jakarta Messaging 3.1 — Duplicate delivery, JMSRedelivered, JMSXDeliveryCount, and acknowledgment](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): redelivery and message acknowledgment semantics.
- [Apache ActiveMQ Artemis — Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html): `_AMQ_DUPL_ID`, per-address cache, `id-cache-size`, persistence, and circular cache limits.
- [Apache ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): delayed redelivery, delivery attempts, and dead-letter addresses.
- [Apache ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference): reconnect, send timeouts, message tracking, and transaction replay.
- [Apache ActiveMQ Classic — Redelivery Policy](https://activemq.apache.org/components/classic/documentation/redelivery-policy): delays, exponential backoff, and maximum redeliveries.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): rollback, recover, connection timeouts, and DLQs.
- [Transactional Outbox pattern — microservices.io](https://microservices.io/patterns/data/transactional-outbox.html): recording business state and outbox events in one transaction.
- [Idempotent Consumer pattern — microservices.io](https://microservices.io/post/microservices/patterns/2020/10/16/idempotent-consumer.html): unique message IDs and transactional inboxes.

> **Takeaway:** Reconnects, timeouts, and rollbacks can make the same business event reappear. Keep `eventId` stable from the producer, treat timeouts/commit interruptions as uncertain outcomes, process DB updates through a transactional inbox before ACKing JMS. Artemis `_AMQ_DUPL_ID` and Classic failover/redelivery policies help at the broker/client layer; **idempotency of business side effects must still be enforced by the application and target systems**.
