# Analyzing failure points across sending, storing, delivering, updating data, and acknowledging

> **Chapter:** Reliability  
> **Scope:** Flow from producer → Apache ActiveMQ Classic/Artemis → consumer → database → JMS acknowledgment. The article focuses on **failure windows**, uncertain states after timeouts/crashes, and measures to preserve correct business outcomes.

## 1. Which boundaries does a message cross?

For example: the payment service records status `PAID` for order `O-1001` and publishes an `OrderPaid` event via queue `orders.paid`. A consumer receives the event to update the `order_projection` table in another database. The system can fail at **any interval** between two consecutive operations.

```mermaid
flowchart LR
    A["A. Update source DB"] --> B["B. Producer sends"]
    B --> C["C. Broker receives and stores"]
    C --> D["D. Broker delivers message"]
    D --> E["E. Consumer updates target DB"]
    E --> F["F. Consumer acknowledges JMS"]
    F --> G["G. Broker finalizes ACK"]
```

These points have **different confirmation contracts**:

- `DB commit` confirms changes in **that database**; it does not confirm that a message has been stored at the broker.
- A `send()` call returning does not always mean data has been synced to storage: it depends on delivery mode, transaction, provider, journal settings, and confirmation path.
- `Broker accepted/stored` does not mean the consumer has received it, nor that business state has been updated successfully.
- `Consumer receive` only indicates the message was delivered to the client; the database may not have changed yet.
- `JMS commit/ack` marks delivery progress on the broker; it does not automatically commit a business database in another process.

**Design goal:** analyze every boundary, preserve *retry* capability, and prevent duplicate business effects. Do not conclude "exactly once" merely because persistent messages, transactions, or `AUTO_ACKNOWLEDGE` are in use.

## 2. End-to-end matrix of failure windows

| Failure point | State that may already have occurred | Risk | Recovery approach |
| --- | --- | --- | --- |
| **A. Source DB not yet committed** | Neither status update nor outbox in the same transaction is finalized | If JMS is sent before DB commit, consumers may see an event for a change that never existed | Write **business row + outbox** in one DB transaction; publish afterward |
| **B. Source DB committed, before send** | Business state changed, broker does not have the message | Event loss if process crashes and there is no replay source | Transactional outbox still has a `pending` row for the dispatcher to send later |
| **C. Broker received message, producer has not received confirmation** | Message **may** already be committed by the broker | Timeout leaves producer unsure whether to retry; retrying can create duplicates | Stable event ID, replay, and idempotent consumer |
| **D. Broker received but not yet durably persisted per policy** | Message may only be in an unsynced buffer/cache/journal | Broker/host crash can lose the message | Persistent delivery, durable queue, journal sync/HA, and real testing |
| **E. Broker stored, not yet delivered** | Message sits in queue | Backlog, TTL expiration, disk full, or no consumer | Monitor queue, expiry, paging, and resources |
| **F. Delivered, target DB not yet committed** | Consumer holds un-ACKed message in transaction | Consumer crash → message redelivered; no DB effect if rolled back | Rollback JMS, retry, and handle transient errors |
| **G. Target DB committed, JMS not yet ACKed/committed** | Business effect occurred, broker may still view message as incomplete | **Redelivery and duplicate processing** | Record `processed_event` marker in the same business DB transaction |
| **H. JMS ACK before DB commit** | Broker treats message as processed, DB not necessarily updated | **Loss of business effect** if DB fails after ACK | Reverse order: DB commit first, then JMS commit/ACK |
| **I. ACK/commit processed at broker, response to client lost** | Client does not know final state | Unclear what retry or reconnect should do | Do not infer from an exception that the operation definitely rolled back; reconcile by event ID |
| **J. Message exceeds redelivery limit** | Message may be moved to DLQ per policy | Business flow remains incomplete even though broker no longer retries original queue | Monitor DLQ, retain error context, and define reprocessing workflow |

The matrix describes **possibilities**; it does not claim a failure always takes one fixed branch. For example, the broker may have confirmed to the producer under a specific durable policy, or rolled back the transaction when the socket died before commit. What matters is knowing **what evidence the application side has** to decide on recovery.

## 3. Three states to distinguish when a producer sends

A producer does not have only two states, `success` / `failed`. After a `send` or `commit`, there can be:

1. **Confirmed success:** The API returns normally under the transport/transaction contract in use. The outbox state can transition to `published`, provided the provider's guarantees are accepted.
2. **Confirmed failure before broker acceptance:** e.g., payload rejected due to validation/configuration; fix the root cause or route to error handling.
3. **Indeterminate outcome:** Connection lost/timeout right as the broker is receiving or committing. The producer **cannot prove** the message was not accepted by the broker.

The third case creates the **lost confirmation problem**:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    P->>B: send eventId=evt-1001
    P->>B: commit()
    B-->>B: Journal/transaction commit
    B--xP: ACK/response lost
    Note over P: Exception or timeout
    Note over P: Cannot infer broker rolled back
    P->>B: Replay eventId=evt-1001
    Note over B: 2 messages with the same eventId may appear
```

Choosing **not to retry** risks losing the message if the broker genuinely did not receive it. Choosing **to retry** risks duplicates if the broker already received it. For workflows requiring reliability, the practical approach is **at-least-once transport/replay + idempotent business processing**.

### 3.1. `JMSMessageID` is insufficient for business deduplication

`JMSMessageID` is generated by the provider for a single send attempt and can differ when resending the same event. Instead, generate an `eventId` at the **time the business event originates**, persist it durably, and keep it unchanged when replaying.

```text
Business event: evt-1001
  Attempt 1 → JMSMessageID=ID:broker:...:101
  Attempt 2 → JMSMessageID=ID:broker:...:102
  Both attempts still carry eventId=evt-1001
```

`JMSXDeliveryCount`, if present, helps observe *message redelivery within the broker*. It does not identify two **different** JMS messages caused by duplicate producer sends. Therefore, consumers should not use `JMSMessageID` or `JMSXDeliveryCount` as the sole uniqueness key protecting business logic.

## 4. Closing the gap between source DB and broker with transactional outbox

Typical faulty scenario:

```text
UPDATE orders SET status='PAID'
DB COMMIT               ← Succeeded
process crash           ← Died before JMS send
JMS send                ← Not executed
```

There is no way to call `send` after `DB COMMIT` and guarantee it always runs when the JVM can crash. **Transactional outbox** turns a message-send request into replayable data:

```mermaid
flowchart TB
    API["Payment API"] --> TX["One DB transaction\n1. Update orders\n2. Insert outbox event"]
    TX -->|"commit"| DB[("Orders DB + outbox")]
    DB -->|"poll pending"| D["Outbox Dispatcher"]
    D -->|"JMS send + JMS commit"| B[("Artemis broker\norders.paid")]
    D -->|"mark published"| DB
```

Required properties:

- **Same DB transaction:** if the status update and outbox insert do not commit together, an event-loss window remains.
- **Durable event source:** the dispatcher can restart after a crash and continue from outbox rows without `published_at`.
- **Unchanged event ID:** each retry sends the same `eventId`; do not generate a new UUID inside the dispatcher.
- **Tolerate duplicate sends:** if the broker commits JMS and the dispatcher dies before marking published in the DB, the outbox row is sent again; the consumer side must be idempotent.

### 4.1. PostgreSQL schema example

```sql
CREATE TABLE orders (
    order_id     text PRIMARY KEY,
    status       text NOT NULL
);

CREATE TABLE outbox_events (
    event_id      uuid PRIMARY KEY,
    aggregate_id  text NOT NULL,
    event_type    text NOT NULL,
    payload_json  jsonb NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    published_at  timestamptz
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

Update business state and store the event **in one transaction**:

```sql
BEGIN;

UPDATE orders SET status = 'PAID'
WHERE order_id = 'O-1001';

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload_json
)
VALUES (
    '7e51535e-67b1-4fd5-b9c2-405ebf5a25e1',
    'O-1001',
    'OrderPaid',
    '{"eventId":"7e51535e-67b1-4fd5-b9c2-405ebf5a25e1",
      "orderId":"O-1001","type":"OrderPaid"}'::jsonb
);

COMMIT;
```

In a real application, generate `event_id` once, use prepared statements, and check the affected row count of `UPDATE`; the SQL example above illustrates the atomic boundary. The system also needs rules preventing the same payment request from creating multiple events with different IDs (idempotency at the source API).

### 4.2. Dispatcher: boundary between JMS commit and marking published

A dispatcher cycle can be described in pseudocode:

```text
claim pending outbox event (keep eventId fixed)
  |
  +-- JMS transacted send(eventId, payload)
  +-- JMS commit()
  |
  +-- UPDATE outbox SET published_at = now()
      WHERE event_id = :eventId

If JMS commit outcome is unknown:
  keep event in retryable state; do not generate a new eventId

If JMS commit succeeded but DB mark-published failed:
  event stays pending → may be sent again next time
```

**Claim/lease for multiple dispatchers:** use `SELECT ... FOR UPDATE SKIP LOCKED` in a row-claiming transaction or a claim mechanism with lease/owner/expiry. Do not let multiple workers read the same outbox row and publish endlessly; at the same time, still design for duplicate prevention because a crash can happen after `JMS commit` and before `published_at`.

Avoid holding a DB transaction locking many rows across a broker call that may wait a long time. For high throughput, implement claim leases and dedicated retry states; the outbox pattern can only be used correctly when row reclamation after a crash is defined.

### 4.3. Java Artemis JMS: publishing a stored outbox event

The Java snippet below **does not read the database**; it illustrates the dispatcher part that sends **one outbox event already fetched from the DB**, using a fixed `eventId` and a JMS transaction:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class PublishOutboxEvent {
    public static void publish(
            String brokerUrl,
            String user,
            String password,
            String eventId,
            String payloadJson) {

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        try (JMSContext jms = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = jms.createQueue("orders.paid");
            TextMessage event = jms.createTextMessage(payloadJson);
            event.setStringProperty("eventId", eventId);
            event.setStringProperty("eventType", "OrderPaid");

            try {
                jms.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(queue, event);
                jms.commit(); // Finalizes a local JMS transaction.
            } catch (RuntimeException error) {
                // Commit outcome may be indeterminate after disconnect.
                try {
                    jms.rollback();
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error; // Outbox worker decides retry timing.
            }
        }
    }
}
```

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

Choose artifacts/APIs matching your Artemis version and Jakarta stack in the application. With ActiveMQ Classic 5.x, use `javax.jms` and the corresponding Classic client; the failure-window analysis **remains the same at the business level**.

**Do not automatically mark `published_at` inside `catch`.** When `commit` throws an exception, the outbox worker must leave the event eligible for resending and record the error for monitoring. Nor can `rollback()` after an exception be treated as proof that a previously finalized transaction was undone.

## 5. Boundary between broker receipt and broker durable storage

After the producer sends, there are two distinct events:

1. The broker **receives** the message and places it in transaction/queue state.
2. The broker **completes durable persistence** according to the configured persistence, journal, sync, and replication contract.

If messages must survive a broker restart, key conditions include:

- **Message delivery mode:** `DeliveryMode.PERSISTENT`.
- **Destination:** durable queue, broker storage enabled and properly configured.
- **Commit:** transacted sends must be committed; a `send()` call alone on a transacted session is not enough.
- **Storage acknowledgment:** journal sync, storage device, filesystem, replication/HA, and recovery capability after host failure.

Artemis `broker.xml` example (excerpt of relevant configuration sections, not the whole file):

```xml
<core>
    <persistence-enabled>true</persistence-enabled>
    <journal-sync-transactional>true</journal-sync-transactional>
    <journal-sync-non-transactional>true</journal-sync-non-transactional>

    <addresses>
        <address name="orders.paid">
            <anycast>
                <queue name="orders.paid" durable="true"/>
            </anycast>
        </address>
    </addresses>
</core>
```

In a real Artemis file, elements must appear in the valid order/location per the configuration schema used by that broker version; this snippet only shows **the flags to verify**. Journal sync flags change the trade-off between durability and I/O speed; they do not guarantee zero data loss against all hardware failures (e.g., simultaneous multi-disk failure).

**Mistake to avoid:** treating `PERSISTENT` as synonymous with "message can never be lost under any circumstances." If a container's data volume is ephemeral, the journal is wiped when the pod moves, or storage lacks required fsync/HA, a broker restart may fail to recover the backlog even though the producer observed a successful send.

### Broker stored it, but consumer cannot read it

This is a **progress failure**, distinct from message loss:

- No active consumer, non-matching consumer selector, or slow worker.
- Queue is paging, disk/quota nearly full blocking send/dispatch.
- Message expired before the consumer could receive it per TTL.
- Producer sent to the wrong address/queue or routing sent the message to another destination.

At this point, inspect `messagesAdded`, `messageCount`, `deliveringCount`, `acknowledged`, expired, and DLQ metrics for your broker version. A successful `send` is not proof that the consumer has updated the DB.

## 6. Most dangerous failure point: consumer DB commits before JMS ACK

When a consumer receives a message and updates its own database, there is no default shared transaction between the **JMS local transaction** and the **JDBC database transaction**.

### 6.1. Two commit orders and two kinds of consequences

**Dangerous approach: ACK before DB commit**

```text
receive M
JMS ACK/commit      → broker removes M from backlog
DB UPDATE
DB commit fails     → business effect missing, M already ACKed
```

This can cause **permanent loss of business effect**, because the broker does not know the consumer's database was not updated.

**Common approach: DB commit then JMS ACK**

```text
receive M
DB transaction: apply business effect + insert processed_event
DB commit          → target data and marker are durable
JMS commit/ACK     → broker can remove M from queue
```

If a crash occurs right after DB commit but before JMS commit, the message may be **redelivered**, but the **`processed_event` marker** lets the consumer recognize it was already processed and ACK without repeating the business effect.

| Failure milestone | Business DB | Processed marker | JMS message | Recovery approach |
| --- | --- | --- | --- | --- |
| Before DB commit | Not committed | Not committed | Not ACKed | Redelivery, execute again |
| During DB commit, response lost | Uncertain | Uncertain, but same transaction | Not ACKed | Redelivery, check unique marker |
| After DB commit, before JMS commit | Committed | Committed | Not ACKed | Receive again, skip duplicate effect |
| After successful JMS commit | Committed | Committed | ACKed | Complete |
| After broker commit but client loses ACK response | Committed | Committed | May already be ACKed | If redelivered, still protected by marker |

**Vital condition:** writing `processed_event` and updating the business table must happen in the **same DB transaction**. If the marker is written in a separate transaction before the business update, the consumer could mark it "processed" and crash, then skip work that was never done.

## 7. Java consumer example with inbox/idempotency and JMS transaction

This is an **Artemis Jakarta JMS + PostgreSQL JDBC** example focused on the DB commit ↔ JMS commit failure window. It assumes the `OrderPaid` message has JMS properties `eventId` (UUID) and `orderId`, produced by the outbox; the payload body has its own schema. In a real application, validate the schema and verify properties against the body before processing.

### 7.1. Target DB schema

```sql
CREATE TABLE order_projection (
    order_id text PRIMARY KEY,
    status   text NOT NULL
);

CREATE TABLE processed_events (
    consumer_name text NOT NULL,
    event_id      uuid NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Make `(consumer_name, event_id)` the unique key so each consumer type determines its own business effect. One event may need independent processing by `billing-projection` and `audit-projection`, so do not put a global unique key on event ID alone when multiple business groups exist.

### 7.2. Consumer: finalize DB then finalize JMS

Illustrative Maven dependency alongside the Artemis client is the PostgreSQL JDBC driver, with the driver version managed by the project BOM. The Java code below uses `java.sql` and `jakarta.jms` APIs:

```java
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ReliableOrderPaidConsumer {
    private static final String CONSUMER = "billing-projection";

    public static void main(String[] args) {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));

        try (JMSContext jms = factory.createContext(
                required("ARTEMIS_USER"),
                required("ARTEMIS_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {

            Queue queue = jms.createQueue("orders.paid");
            JMSConsumer consumer = jms.createConsumer(queue);

            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(5_000L);
                if (message == null) {
                    continue; // Queue may simply be empty.
                }

                try {
                    String eventId = message.getStringProperty("eventId");
                    String orderId = message.getStringProperty("orderId");
                    if (eventId == null || orderId == null) {
                        throw new IllegalArgumentException(
                                "Missing eventId or orderId");
                    }

                    // SEPARATE DB transaction, finishes before JMS commit.
                    applyIdempotently(UUID.fromString(eventId), orderId);
                    jms.commit(); // ACK only after DB commit succeeds.

                } catch (Exception failure) {
                    // If DB committed but JMS commit failed, redelivery is possible.
                    // Unique processed_events protects against duplicate effects.
                    try {
                        jms.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    System.err.println(
                            "Processing failed: " + failure.getMessage());
                    // Use logs/metrics and broker redelivery policy;
                    // poison messages require separate handling to avoid infinite loops.
                }
            }
        }
    }

    private static void applyIdempotently(
            UUID eventId, String orderId) throws SQLException {

        try (java.sql.Connection db = DriverManager.getConnection(
                required("DB_URL"),
                required("DB_USER"),
                required("DB_PASSWORD"))) {

            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement mark = db.prepareStatement(
                        "INSERT INTO processed_events(consumer_name, event_id) "
                        + "VALUES (?, ?) ON CONFLICT DO NOTHING")) {
                    mark.setString(1, CONSUMER);
                    mark.setObject(2, eventId);
                    inserted = mark.executeUpdate();
                }

                if (inserted == 1) {
                    // Apply business logic only when the marker was just inserted.
                    try (PreparedStatement update = db.prepareStatement(
                            "UPDATE order_projection SET status = 'PAID' "
                            + "WHERE order_id = ?")) {
                        update.setString(1, orderId);
                        if (update.executeUpdate() != 1) {
                            throw new SQLException(
                                    "Projection row missing: " + orderId);
                        }
                    }
                }

                db.commit(); // Marker and business effect commit together.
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

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }
}
```

Also pass `orderId` in a JMS property when the dispatcher publishes the message, for example:

```java
event.setStringProperty("eventId", eventId);
event.setStringProperty("orderId", orderId);
```

For a test environment, pre-create an `order_projection` row for `O-1001`. If the row does not exist, the DB transaction rolls back, so the marker is not recorded in a false state. A message with repeatedly invalid data must be handled via retry/DLQ policy and business data correction; it cannot succeed through retries alone.

**Deduplication mechanics in the code:**

1. When the event first arrives, `INSERT ... ON CONFLICT DO NOTHING` inserts the marker and returns row count `1`; the consumer updates the projection, then **DB commits** both.
2. If the broker redelivers the **same `eventId`**, the insert returns `0`; the consumer does not update again, yet still calls `DB commit` and then `JMS commit` to complete the delivery.
3. If the DB update fails, the transaction rolls back **the marker as well**; a subsequent redelivery still has a chance to execute.
4. If the DB has committed but `jms.commit()` fails, the message may be redelivered; the marker prevents duplicate effects.
5. If `db.commit()` times out with an unknown outcome, retrying with the same `eventId` remains safe because the business effect and marker share one DB transaction; the unique key checks the actual state upon re-execution.

This example processes only **one message per JMS transaction** to keep failure boundaries easy to observe. If processing in batches, all messages in one JMS transaction will be rolled back/redelivered within that transaction scope; you must design markers per event and consider batch limits.

## 8. Why does `AUTO_ACKNOWLEDGE` easily cause errors with a database?

For a consumer using `AUTO_ACKNOWLEDGE`, the JMS provider may auto-acknowledge when a synchronous `receive` call returns normally or when `MessageListener.onMessage` returns normally (per JMS semantics). In synchronous processing outside a DB transaction, this creates an error-prone window:

```text
message = consumer.receive()
JMS auto-ack completes per provider/consumer mode
db.update(...)
db.commit()       ← may fail
```

In this flow, there is no mechanism unifying the ACK with the DB commit. Do not assume that merely wrapping the DB update in `try/catch` makes it safe. `CLIENT_ACKNOWLEDGE` also has its own behavior: `message.acknowledge()` acknowledges delivered messages in the **same session** per the JMS contract, not necessarily a single message.

When explicit control over acknowledging after DB commit is required, use a **transacted JMS session/context** or an appropriate transaction manager; do not ACK earlier than the business effect. Understand that even with separate JMS transacted and JDBC transacted sessions, **there is no atomicity across both systems**; `processed_events` is what closes the remaining failure window.

## 9. When is XA/JTA needed instead of outbox + idempotency?

**XA/two-phase commit** can be used to coordinate an XA database and an XA-capable JMS provider, provided the environment has a proper transaction manager and recovery:

```text
Global XA transaction:
  1. Prepare DB resource
  2. Prepare JMS resource
  3. Commit resources via coordinator
  4. Recovery if coordinator/participant crashes
```

However, XA adds dependencies on a transaction coordinator, recovery logs, resource configuration, and *in-doubt* transaction handling; it also has limitations in cloud/microservice architectures that do not share a transaction manager. Do not treat XA as something that happens automatically when calling `Session.commit()` and `Connection.commit()` separately.

| Requirement | Common approach | Trade-off |
| --- | --- | --- |
| Source DB must publish events without omissions | **Transactional outbox** | May publish duplicates; needs dispatcher/retry |
| Consumer must not repeat DB effects | **Inbox/processed-event marker** in DB transaction | Costs unique index/storage; needs retention management |
| Broker keeps messages across restarts | **Persistent send + durable storage** | Depends on journal/storage/HA and I/O cost |
| Coordinate DB + JMS in one atomic global transaction | **XA/JTA** when genuinely supported | Complex configuration and recovery |
| Event loss acceptable while prioritizing minimum latency | At-most-once per business decision | Business effect may be permanently missing |

**Guarantee claims should be precise:** With outbox + at-least-once delivery + idempotent marker, you can achieve **one business DB effect per eventId** within the defined processing scope. This is not "end-to-end exactly-once" for email, HTTP, file storage, or systems outside the DB unless they participate in the same transaction/idempotency boundary.

## 10. Designing observability to pinpoint failure locations

A system is hard to investigate if it only logs `"sent"` and `"processed"`. Record **meaningful milestones** along with `eventId`:

| Layer | Metric/log | Interpretation |
| --- | --- | --- |
| Source DB | `outbox_pending_count`, oldest event age | How long after DB commit an event has still not been published to the broker |
| Dispatcher | `send_attempts`, `jms_commit_success`, `commit_unknown` | Distinguishes confirmed sends from uncertain outcomes |
| Broker | `messagesAdded`, `messageCount`, `deliveringCount`, `messagesAcknowledged` | Whether messages are queued, in delivery, or completed |
| Broker storage | journal sync latency, disk free, paging, HA state | Risk of data loss or storage-induced backlog |
| Consumer | `receive_count`, `db_commit_success`, `duplicate_skipped` | Separates message receipt from DB effect |
| Retry | `JMSXDeliveryCount`, redelivery count, DLQ count | Detects messages failing repeatedly |
| End-to-end | `created_at → processed_at` per eventId | Measures true business latency, not just transport throughput |

**Note on metrics:** metric names and counting semantics in Artemis/Classic can vary across versions, consoles/JMX, and protocols. The `messagesAcknowledged` counter only reflects broker state; it cannot replace verification of the business DB.

### Three rapid investigation questions

1. **Does the source DB have an outbox row?** If not, the failure occurred before/during the business commit; if yes but unpublished, check the dispatcher.
2. **Did the broker receive and retain the message?** If the outbox sent it but the queue does not show it, check JMS commit, routing, TTL, and journal; watch for unknown commit status.
3. **Did the consumer commit the DB and ACK?** If the DB has the marker but the broker redelivers, that is the DB commit → JMS commit window. If the broker ACKed but the DB lacks the marker, inspect the ACK mode or code path that ACKed early.

## 11. Fault injection lab: breaking each point deliberately

**Setup:** an Artemis broker in a test environment with persistent queue `orders.paid`; two DB schemas per sections 4 and 7; one outbox dispatcher; one consumer. Each event has a unique `eventId`, preserved across replays. Detailed logs/metrics can be enabled temporarily for observation.

1. **Crash before source DB commit:** stop the process after `UPDATE` but before `COMMIT`; confirm both state and outbox row roll back. No event is published.
2. **Crash after source DB commit, before JMS send:** leave outbox `published_at IS NULL`; restart dispatcher, confirm the message is eventually sent.
3. **Network cut during JMS commit:** cause a network blackhole/process kill around commit. Do not infer from the exception that commit did not occur; replay the same `eventId` and observe that the broker may contain duplicates.
4. **Broker restart after producer commit:** use persistent send and configured storage; check that queue messages survive restart. Repeat in a test environment with persistence disabled to observe the difference.
5. **Consumer crash before DB commit:** process the message but kill the JVM before `db.commit()`. After restart, the DB has no marker; the broker redelivers and the consumer processes it again.
6. **Consumer crash after DB commit, before JMS commit:** intentionally stop the process right between the two calls. After restart, the broker redelivers; `processed_events` already has the marker, so business state is not updated again.
7. **Test the wrong order:** in an isolated test environment, ACK before DB and trigger a DB error. Observe the risk that the broker no longer has the message to retry, explaining why the order must be reversed.
8. **Repeatedly malformed data:** send an event missing `orderId`. Ensure retries are bounded and the message can be quarantined per DLQ policy; do not let an error loop jam the entire queue.
9. **Test duplicate outbox publication:** send two separate JMS messages with the same `eventId`; after consumer commit, only one marker and one business effect exist for that consumer group.
10. **Measure true latency:** compute elapsed time from outbox `created_at` to the processed marker, tracking `outbox_pending`/queue backlog to distinguish dispatcher delays from consumer delays.

### Verifiable expectations table

| Deliberate fault | Outbox after fault | What the broker may show | Consumer DB after recovery |
| --- | --- | --- | --- |
| Crash before DB commit | No new row | No corresponding event | Not applicable |
| Crash after outbox commit | Row pending | Not yet present or arrives after replay | One effect after successful processing |
| Lost producer commit ACK | Row may still be pending | Unclear before replay; may have duplicates | One effect per eventId if idempotent |
| Consumer crash before DB commit | Outbox unaffected | Message is redelivered | One effect after retry |
| Consumer crash after DB commit | Outbox unaffected | Message may be redelivered | **No duplicated** effect |
| JMS ACK before DB commit then DB fails | Unrelated to outbox | Message may already be gone from queue | **Missing effect**, faulty implementation pattern |

The key point of the lab is **recording evidence in all three places** — outbox DB, broker, and consumer DB — and explaining why the same client exception can correspond to multiple actual states.

## 12. Message path review checklist

- [ ] Business update and outbox event are written in the **same DB transaction**.
- [ ] Every event has a **stable eventId** across all resend attempts.
- [ ] Outbox dispatcher has retry, claim/lease, and recovery for pending events after a crash.
- [ ] Producer does not mark `published` when `JMS commit` has not been confirmed per system policy.
- [ ] Broker uses persistent delivery/durable storage and has been tested across restarts/host failures as required.
- [ ] Consumer distinguishes **received** message from **DB committed** business state.
- [ ] Consumer commits **business state + processed marker** in the same DB transaction.
- [ ] JMS ACK/commit happens **after** DB commit, with redelivery/idempotency handling logic.
- [ ] `commit timeout`/disconnect handling distinguishes **unknown outcome**.
- [ ] Processes exist for poison messages, backlog, and DLQ; DLQ is not treated as business success.
- [ ] Metrics/logs keyed by `eventId` are sufficient to pinpoint whether a failure occurred at send, persist, deliver, DB, or ACK.
- [ ] Fault-injection tests have been performed for crashes before/after both commits and producer replay.

## References

1. [Jakarta Messaging 3.1 Specification — delivery mode, local transactions, redelivery](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
2. [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html).
3. [Apache ActiveMQ Artemis — Duplicate Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html).
4. [Apache ActiveMQ Artemis — Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html).
5. [Apache ActiveMQ Classic — Redelivery and Dead Letter Queues](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq).
