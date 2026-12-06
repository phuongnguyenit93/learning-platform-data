# Practicing Outbox and Inbox to Handle Failures Between Data and JMS

> **Chapter:** Hands-on Exercises  
> **Scope:** Build an order flow with a transactional outbox on the producer and a transactional inbox on the consumer using Java, JDBC, PostgreSQL, and JMS. This exercise focuses on the failure windows when the database and broker are not in the same transaction, embracing at-least-once delivery, preventing duplicates at the business boundary, and preserving per-aggregate event ordering.

An application often needs to update a database and then emit a JMS message. If it commits the database first, the process can crash before sending; the data changed, yet the consumer never receives the event. If it sends first and then rolls back the database, the consumer may process an event for a transaction that does not exist. Calling two operations sequentially does not form an atomic transaction.

**Transactional outbox** records the business change and the event to emit in the same database transaction. A separate publisher reads the outbox and sends via JMS after the transaction has committed. **Transactional inbox** records processed events in the same transaction as the consumer's business side effect. If the broker redelivers an event after the consumer loses connection, the inbox detects the duplicate and avoids repeating side effects.

This flow provides **at-least-once** recovery semantics: events are not lost after a database commit, though they may be sent/delivered multiple times. Inbox/idempotency makes business effects safe to repeat. Do not call this end-to-end exactly-once.

## 1. Lab Objective and Architecture

Build the flow `Create Order → Outbox Publisher → JMS Queue → Order Projection Consumer`:

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction"]
    TX --> ORDERS[("orders")]
    TX --> OUTBOX[("outbox_event")]
    OUTBOX --> PUB["Outbox publisher"]
    PUB --> JMS["JMS broker / orders.events"]
    JMS --> CON["Projection consumer"]
    CON --> CTX["DB transaction"]
    CTX --> INBOX[("inbox_event")]
    CTX --> PROJ[("order_projection")]
```

| Component | Responsibility | Owned Transaction |
|---|---|---|
| Order API | Update the order and record the event to emit. | Single PostgreSQL transaction writing `orders` + `outbox_event`. |
| Outbox publisher | Claim events, send persistent JMS messages, mark as published. | Separate DB lease transaction and JMS local transaction. |
| Broker | Store, dispatch, and redeliver messages per queue/ACK policy. | Producer/consumer JMS transactions. |
| Projection consumer | Deduplicate events, validate sequence, update projection. | Single PostgreSQL transaction writing `inbox_event` + `order_projection`. |

### 1.1. Technologies and Assumptions

- Java 17.
- PostgreSQL 15 or later.
- Jakarta JMS 2.0 client for Artemis 2.x.
- ActiveMQ Artemis broker running separately in a lab environment.
- Maven and JUnit 5 for testing.

This lab uses Artemis Jakarta JMS as the primary path to leverage `JMSContext`. With ActiveMQ Classic 5.x using `javax.jms`/JMS 1.1, the outbox/inbox architecture and transaction boundaries remain unchanged; the connection API switches to `Connection`/`Session` as noted in section 9. Do not mix `javax.jms` and `jakarta.jms` in the same source set.

### 1.2. Destination and Test Broker

Create anycast address/queue `orders.events` on the Artemis test broker. Example `broker.xml` snippet:

```xml
<addresses>
    <address name="orders.events">
        <anycast>
            <queue name="orders.events" durable="true"/>
        </anycast>
    </address>
</addresses>
```

The producer will send persistent messages to this queue. Use a dedicated lab broker; do not use production queues. Create a user with send/consume permissions on the appropriate destination and supply connection details via environment variables or a secret store.

## 2. Creating the Database Schema

The schema below stores orders, outbox, and inbox. `aggregate_sequence` enforces event ordering within an order; unique constraints catch publishers generating duplicate sequences.

```sql
CREATE TABLE orders (
    order_id       UUID PRIMARY KEY,
    status         VARCHAR(40) NOT NULL,
    last_sequence  BIGINT NOT NULL DEFAULT 0,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_event (
    id                  BIGSERIAL PRIMARY KEY,
    event_id            UUID NOT NULL UNIQUE,
    aggregate_id        UUID NOT NULL,
    aggregate_sequence  BIGINT NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    destination         VARCHAR(200) NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'NEW'
                        CHECK (status IN
                          ('NEW', 'IN_FLIGHT', 'PUBLISHED', 'DEAD')),
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner         VARCHAR(120),
    lease_until         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at        TIMESTAMPTZ,
    last_error          TEXT,
    UNIQUE (aggregate_id, aggregate_sequence)
);

CREATE INDEX outbox_ready_idx
    ON outbox_event(status, next_attempt_at, created_at);

CREATE INDEX outbox_aggregate_idx
    ON outbox_event(aggregate_id, aggregate_sequence, status);

CREATE TABLE inbox_event (
    consumer_name       VARCHAR(120) NOT NULL,
    event_id            UUID NOT NULL,
    aggregate_id        UUID NOT NULL,
    aggregate_sequence  BIGINT NOT NULL,
    outcome             VARCHAR(20) NOT NULL,
    processed_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, aggregate_sequence)
);

CREATE TABLE order_projection (
    order_id       UUID PRIMARY KEY,
    status         VARCHAR(40) NOT NULL,
    last_sequence  BIGINT NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Operational column explanations:

- `NEW`: event committed with business data, awaiting the publisher.
- `IN_FLIGHT`: claimed by a publisher with a lease; other publishers must not reclaim it before the lease expires.
- `PUBLISHED`: the JMS producer transaction committed and the publisher recorded the status in the database.
- `DEAD`: the publisher exhausted its retry policy; the event requires operator intervention. This status intentionally blocks subsequent event sequences for the same aggregate.
- `lease_owner`, `lease_until`: allow another worker to reclaim work if a publisher dies.
- `event_id`: business identity invariant across retries; do not use `JMSMessageID` in its place.

`inbox_event` has a unique key on consumer and event ID for deduplication. The unique key on aggregate/sequence detects two distinct events attempting to claim the same sequence. If multiple independent consumer types exist, each uses its own `consumer_name` because the same event can validly be processed by multiple projections.

## 3. Producer: Updating Business State and Outbox in the Same Transaction

Do not do the following:

```java
// WRONG: database and JMS commit independently, leaving a lost-event window.
orderRepository.save(order);
jmsTemplate.convertAndSend("orders.events", event);
```

If the process stops after `save()` but before `convertAndSend()`, the order is committed but the event is never sent. If it sends first and the DB rolls back, the consumer may see an event with no corresponding order.

### 3.1. Order API SQL Transaction

Within a single database transaction:

1. Create or update the order.
2. Increment `last_sequence` for the aggregate.
3. Generate `event_id` once.
4. Insert the event into the outbox.
5. Commit both changes.

Example SQL for creating an order:

```sql
BEGIN;

INSERT INTO orders(order_id, status, last_sequence)
VALUES (:order_id, 'CREATED', 1);

INSERT INTO outbox_event(
    event_id, aggregate_id, aggregate_sequence,
    event_type, destination, payload
)
VALUES (
    :event_id, :order_id, 1,
    'OrderCreated', 'orders.events',
    jsonb_build_object(
        'eventId', :event_id,
        'orderId', :order_id,
        'sequence', 1,
        'status', 'CREATED'
    )
);

COMMIT;
```

If any statement fails, rollback removes both the new order and the outbox event. If the commit succeeds, the event remains in the outbox even if the application crashes immediately afterward.

### 3.2. Java JDBC Service

The snippet below illustrates transaction boundaries; `DataSource` is configured by the application's pool. The UUID and sequence must be generated/read inside the transaction; do not regenerate the event ID when a client retries the same request.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.util.Map;
import java.util.UUID;

public final class OrderCommandService {
    private final DataSource dataSource;
    private final ObjectMapper json;

    public OrderCommandService(DataSource dataSource, ObjectMapper json) {
        this.dataSource = dataSource;
        this.json = json;
    }

    public UUID createOrder(UUID orderId) throws Exception {
        UUID eventId = UUID.randomUUID();
        String payload = json.writeValueAsString(Map.of(
                "eventId", eventId,
                "orderId", orderId,
                "sequence", 1,
                "status", "CREATED"));

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement order = connection.prepareStatement(
                        """
                        INSERT INTO orders(order_id, status, last_sequence)
                        VALUES (?, 'CREATED', 1)
                        """)) {
                    order.setObject(1, orderId);
                    order.executeUpdate();
                }

                try (PreparedStatement outbox = connection.prepareStatement(
                        """
                        INSERT INTO outbox_event(
                            event_id, aggregate_id, aggregate_sequence,
                            event_type, destination, payload
                        )
                        VALUES (?, ?, 1, 'OrderCreated', 'orders.events',
                                CAST(? AS jsonb))
                        """)) {
                    outbox.setObject(1, eventId);
                    outbox.setObject(2, orderId);
                    outbox.setString(3, payload);
                    outbox.executeUpdate();
                }

                connection.commit();
                return eventId;
            } catch (Exception error) {
                connection.rollback();
                throw error;
            }
        }
    }
}
```

In a real system, the API should also have an idempotency key for the create-order command. If a client times out after the database commit and retries the request, the service must return the already-created order/event rather than generating a new order and event. The outbox solves database/JMS dual-write; it does not automatically deduplicate HTTP requests.

## 4. Outbox Publisher: Lease-Claim, Send JMS, Then Mark Published

The publisher does not hold database row locks for the duration of broker calls. Instead:

1. Claim a small batch in a DB transaction and set a lease.
2. Commit the lease transaction.
3. Send the batch using a JMS transacted session/context and commit the broker transaction.
4. After the JMS commit succeeds, open another DB transaction to mark `PUBLISHED`.

A failure window still exists between step 3 and step 4: the broker committed, but the process died before updating the outbox. The lease expires and another worker resends the same event. This is an intentional duplicate under at-least-once semantics; the consumer inbox must handle it safely.

### 4.1. Claiming Events in Aggregate Order

The following PostgreSQL query claims at most one unpublished event per aggregate in a batch. The next sequence event is only claimed after the previous sequence has status `PUBLISHED`:

```sql
WITH candidates AS (
    SELECT current_event.id
    FROM outbox_event AS current_event
    WHERE (
        current_event.status = 'NEW'
        OR (
            current_event.status = 'IN_FLIGHT'
            AND current_event.lease_until < now()
        )
    )
      AND current_event.next_attempt_at <= now()
      AND NOT EXISTS (
          SELECT 1
          FROM outbox_event AS previous_event
          WHERE previous_event.aggregate_id = current_event.aggregate_id
            AND previous_event.aggregate_sequence
                < current_event.aggregate_sequence
            AND previous_event.status <> 'PUBLISHED'
      )
    ORDER BY current_event.created_at, current_event.id
    LIMIT :batch_size
    FOR UPDATE OF current_event SKIP LOCKED
)
UPDATE outbox_event AS event
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM candidates
WHERE event.id = candidates.id
RETURNING event.*;
```

`SKIP LOCKED` allows multiple publisher workers to claim different aggregates without blocking one another. The `NOT EXISTS` condition prevents a later sequence from overtaking an earlier sequence still in `NEW`, `IN_FLIGHT`, or `DEAD`. If a prior event is `DEAD`, an operator must resolve/reconcile it before unblocking subsequent sequences. `:batch_size` and `:name` parameters in the SQL are illustrative named placeholders; when using plain JDBC, replace them with `?` and bind positionally.

The lease must be longer than the expected batch send time and should be renewed if processing takes long. If a lease expires while an old worker is still running, a new worker may resend the event. If the old worker sends late after the next sequence event has already been published, the broker may receive an old duplicate after a newer event; the consumer's sequence guard must classify the older copy as duplicate/stale. The inbox protects side effects; to minimize this scenario, keep batches small, renew leases, and avoid having two workers publish the same aggregate concurrently.

### 4.2. Maven Dependencies

Example dependencies for the Artemis and PostgreSQL publisher/consumer:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.38.0</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.4</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.5</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

These are illustrative versions for the lab; use your application's dependency management/BOM when integrating into an existing project and update patch releases accordingly.

### 4.3. Artemis Connection Factory

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

String brokerUrl = System.getenv().getOrDefault(
        "ARTEMIS_URL", "tcp://127.0.0.1:61616");
String user = System.getenv("ARTEMIS_USER");
String password = System.getenv("ARTEMIS_PASSWORD");

ActiveMQConnectionFactory connectionFactory =
        new ActiveMQConnectionFactory(brokerUrl, user, password);
```

In production, manage the connection factory lifecycle and close it on application shutdown. Never log passwords or URIs containing credentials.

### 4.4. Sending a Batch with a JMS Local Transaction

The publisher uses a transacted JMSContext for the batch. Each message carries the event ID and aggregate metadata so the consumer can deduplicate and check ordering:

```java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import java.util.List;

import java.util.UUID;

record OutboxRecord(
        long id,
        UUID eventId,
        UUID aggregateId,
        long aggregateSequence,
        String eventType,
        String destination,
        String payload) {}

public final class JmsOutboxSender {
    private final ActiveMQConnectionFactory factory;

    public JmsOutboxSender(ActiveMQConnectionFactory factory) {
        this.factory = factory;
    }

    public void sendBatch(List<OutboxRecord> records) throws Exception {
        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            try {
                for (OutboxRecord record : records) {
                    Queue destination =
                            context.createQueue(record.destination());
                    TextMessage message =
                            context.createTextMessage(record.payload());
                    message.setStringProperty(
                            "eventId", record.eventId().toString());
                    message.setStringProperty(
                            "aggregateId", record.aggregateId().toString());
                    message.setLongProperty(
                            "aggregateSequence", record.aggregateSequence());
                    message.setStringProperty("eventType", record.eventType());
                    message.setStringProperty(
                            "JMSXGroupID", record.aggregateId().toString());

                    context.createProducer()
                            .setDeliveryMode(DeliveryMode.PERSISTENT)
                            .send(destination, message);
                }
                context.commit();
            } catch (Exception error) {
                try {
                    context.rollback();
                } catch (RuntimeException rollbackFailure) {
                    error.addSuppressed(rollbackFailure);
                }
                throw error;
            }
        }
    }
}
```

`OutboxRecord` is a DTO mapping the claimed columns. Only allow destinations on an application-configured allowlist; do not accept an arbitrary destination from untrusted data. `commit()` confirms all sends in the JMS transaction; if send/commit fails, the publisher rolls back while the session is still active and does not mark the outbox as `PUBLISHED`. If the commit response is lost, the broker outcome may be indeterminate; let the lease expire and resend with the same event ID.

### 4.5. Marking Published After Broker Commit

After `sendBatch` returns successfully, update the status in a DB transaction:

```sql
UPDATE outbox_event
SET status = 'PUBLISHED',
    published_at = now(),
    lease_owner = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE id = :id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id;
```

For a batch, execute the corresponding updates in **one DB transaction** and verify that the number of updated rows equals the number of claimed events; you may use `WHERE id = ANY(:ids)` with a driver supporting arrays. If the update count is 0 or rows are missing, the lease was reclaimed or the worker no longer owns the full batch. Do not blindly overwrite another worker's state. The broker may already have received the message; duplicates will be handled by the inbox.

### 4.6. Coordinating One Publisher Cycle

Pseudo-code showing the call sequence for repositories and sender:

```java
public void publishOnce(String workerId, int batchSize) {
    List<OutboxRecord> batch =
            outboxRepository.claim(workerId, batchSize);
    if (batch.isEmpty()) {
        return;
    }

    try {
        jmsOutboxSender.sendBatch(batch);
    } catch (Exception sendFailure) {
        outboxRepository.scheduleRetry(
                batch, workerId, sendFailure.getMessage());
        return;
    }

    try {
        outboxRepository.markPublished(batch, workerId);
    } catch (Exception databaseFailure) {
        // Broker already committed; let lease expire and retry same event IDs.
        // Consumer inbox must deduplicate redelivered/resent copies.
        logger.error("JMS committed but outbox status update failed",
                databaseFailure);
    }
}
```

This is pseudo-code; the repository must commit the claim before returning the batch and commit the status update separately after the JMS commit. If the database update fails after the broker has committed, the completed JMS transaction cannot be rolled back. Letting the lease expire provides an at-least-once retry; the inbox is the mandatory safeguard.

### 4.7. Outbox Publisher Retry and Dead-Lettering

When JMS send/commit explicitly fails, the publisher schedules a retry:

```sql
UPDATE outbox_event
SET status = CASE WHEN attempts >= 10 THEN 'DEAD' ELSE 'NEW' END,
    next_attempt_at = now()
        + make_interval(secs =>
            LEAST(300, power(2, LEAST(attempts, 8)))::double precision),
    lease_owner = NULL,
    lease_until = NULL,
    last_error = left(:error_message, 4000)
WHERE id = :id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id;
```

Add jitter when deploying multiple publishers to avoid thundering-herd retries. `DEAD` rows must not be automatically reset to `NEW` without operator action or a recovery workflow. Alert on `DEAD` row count, oldest event age, and retry count—not solely on total outbox depth.

## 5. Consumer: Inbox and Business Update in the Same Transaction

The consumer receives the JMS message, then writes the inbox and updates the projection in **one PostgreSQL transaction**. Only after the database commit succeeds does it commit the JMS transaction to ACK the message.

Operation sequence:

1. Receive message in a JMS transacted context.
2. Parse event ID, aggregate ID, sequence, and payload.
3. Begin DB transaction; lock the aggregate's projection row.
4. If the event ID is already in the inbox, conclude duplicate.
5. If the sequence is the next expected sequence, insert into inbox and update the projection.
6. If there is a sequence gap, persist the event into durable staging or roll back per policy; never ACK and drop it.
7. Commit DB.
8. Commit the JMS transaction to confirm delivery.

### 5.1. Adding a Staging Table for Sequence Gaps

To avoid keeping a message in an infinite redelivery loop when its predecessor is delayed, the lab can store out-of-order later events in a staging table:

```sql
CREATE TABLE inbox_staging (
    consumer_name       VARCHAR(120) NOT NULL,
    event_id            UUID NOT NULL,
    aggregate_id        UUID NOT NULL,
    aggregate_sequence  BIGINT NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'WAITING',
    received_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id),
    UNIQUE (consumer_name, aggregate_id, aggregate_sequence)
);
```

When a gap occurs, the consumer commits the staging row and then commits the JMS transaction. A sequencer worker reads staging by aggregate sequence and only applies events once the next expected sequence is ready. Staging must have alerts on oldest age, gap count, and `WAITING` status; it is a second operational queue that must be managed.

### 5.2. Java: Inbox Transaction Service

The snippet below shows the logic inside a single database transaction. `lastSequenceForUpdate()` must use `SELECT ... FOR UPDATE` to serialize updates for the same order; all repositories must share the same JDBC connection/transaction:

```java
public ApplyResult apply(OrderEvent event) throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            projectionRepository.ensureRow(connection, event.orderId());
            long last = projectionRepository.lastSequenceForUpdate(
                    connection, event.orderId());

            if (inboxRepository.exists(
                    connection, CONSUMER_NAME, event.eventId())) {
                connection.commit();
                return ApplyResult.DUPLICATE;
            }

            UUID sequenceOwner = inboxRepository.findEventIdForSequence(
                    connection, CONSUMER_NAME,
                    event.orderId(), event.sequence());
            if (sequenceOwner != null
                    && !sequenceOwner.equals(event.eventId())) {
                throw new SequenceConflictException(
                        "Two event IDs use the same aggregate sequence");
            }

            if (event.sequence() <= last) {
                // Stale event: do not modify projection.
                stagingRepository.markStaleIfPresent(
                        connection, CONSUMER_NAME, event.eventId());
                connection.commit();
                return ApplyResult.STALE;
            }

            if (event.sequence() > last + 1) {
                stagingRepository.insertIfAbsent(connection, event);
                connection.commit();
                return ApplyResult.STAGED;
            }

            inboxRepository.insert(
                    connection, CONSUMER_NAME, event);
            projectionRepository.apply(
                    connection, event.orderId(),
                    event.status(), event.sequence());
            stagingRepository.markAppliedIfPresent(
                    connection, CONSUMER_NAME, event.eventId());

            connection.commit();
            return ApplyResult.APPLIED;
        } catch (Exception error) {
            connection.rollback();
            throw error;
        }
    }
}
```

The methods `ensureRow`, `lastSequenceForUpdate`, `exists`, `findEventIdForSequence`, `insert`, `apply`, `insertIfAbsent`, `markAppliedIfPresent`, and `markStaleIfPresent` are repository methods to implement. `ensureRow` creates a projection with `last_sequence=0` via `INSERT ... ON CONFLICT DO NOTHING`; then `lastSequenceForUpdate` locks the row. `findEventIdForSequence` detects whether a different event ID has already claimed the same aggregate sequence in the inbox. `insertIfAbsent` must distinguish a duplicate with the same event ID from a conflict with a different event ID sharing the same aggregate sequence; do not use a blanket `ON CONFLICT DO NOTHING` that masks business conflicts. When a previously staged message now becomes the next sequence, the consumer marks the staging row `APPLIED` in the same transaction; if the projection has already moved past its sequence, mark it `STALE` so no row waits forever.

`findEventIdForSequence` should check both `inbox_event` and `WAITING` rows in `inbox_staging`. If another event ID has claimed that sequence in either table, throw a conflict; if the same event ID was already staged, allow it to proceed through the `STAGED` branch or be applied once it becomes the next sequence.

Illustrative SQL for locking/checking operations:

```sql
INSERT INTO order_projection(order_id, status, last_sequence)
VALUES (:order_id, 'UNKNOWN', 0)
ON CONFLICT (order_id) DO NOTHING;

SELECT last_sequence
FROM order_projection
WHERE order_id = :order_id
FOR UPDATE;

SELECT event_id
FROM inbox_event
WHERE consumer_name = :consumer_name
  AND aggregate_id = :aggregate_id
  AND aggregate_sequence = :sequence
UNION ALL
SELECT event_id
FROM inbox_staging
WHERE consumer_name = :consumer_name
  AND aggregate_id = :aggregate_id
  AND aggregate_sequence = :sequence
  AND status = 'WAITING';

UPDATE inbox_staging
SET status = 'APPLIED'
WHERE consumer_name = :consumer_name
  AND event_id = :event_id
  AND status = 'WAITING';
```

In a real repository, bind parameters via `PreparedStatement`; read every event ID returned by the query and if any ID differs from the current event, raise a sequence conflict and quarantine. Only update staging status inside the same transaction that updates the projection.

If an event sequence is less than or equal to `last` while its event ID is not in the inbox and no sequence owner record remains, log/audit it as a stale event per retention policy. If the sequence is already occupied by a different event ID, throw `SequenceConflictException` and quarantine the event/investigate the producer rather than treating it as a valid duplicate.

### 5.3. JMS Consumer: Commit DB First, ACK Broker After

```java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class OrderProjectionConsumer {
    private final ActiveMQConnectionFactory factory;
    private final OrderEventDecoder decoder;
    private final OrderProjectionService projection;

    public OrderProjectionConsumer(
            ActiveMQConnectionFactory factory,
            OrderEventDecoder decoder,
            OrderProjectionService projection) {
        this.factory = factory;
        this.decoder = decoder;
        this.projection = projection;
    }

    public void receiveOne() throws Exception {
        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("orders.events");
            try (JMSConsumer consumer = context.createConsumer(queue)) {
                Message message = consumer.receive(2_000);
                if (message == null) {
                    context.commit();
                    return;
                }

                try {
                    OrderEvent event = decoder.decode((TextMessage) message);
                    projection.apply(event); // DB commit happens inside.
                    context.commit();         // ACK JMS afterward.
                } catch (Exception failure) {
                    context.rollback();
                    throw failure;
                }
            }
        }
    }
}
```

For outcomes `APPLIED`, `DUPLICATE`, `STALE`, or `STAGED`, the service has committed the DB; the consumer may commit the JMS transaction. If the DB transaction fails, roll back JMS so the broker redelivers. If the DB commit succeeds but the JMS commit response is lost, the broker may redeliver; inbox/staging protects side effects. In a real application, keep a long-lived consumer/context inside a listener loop rather than recreating the connection per message as in this short example.

### 5.4. Sequencer Processing Staged Events

The staging worker only picks events whose sequence equals `last_sequence + 1`. It locks the projection row first so two workers cannot apply the same aggregate concurrently:

```sql
BEGIN;

SELECT last_sequence
FROM order_projection
WHERE order_id = :order_id
FOR UPDATE;

SELECT event_id, aggregate_sequence, payload
FROM inbox_staging
WHERE consumer_name = :consumer_name
  AND aggregate_id = :order_id
  AND status = 'WAITING'
  AND aggregate_sequence = :last_sequence + 1
FOR UPDATE;

-- If the exact next predecessor exists:
-- 1. Insert inbox_event.
-- 2. Apply projection and last_sequence.
-- 3. Mark staging row APPLIED.
-- All within the same transaction.

COMMIT;
```

If no row matches the exact next sequence, the worker ends the transaction and waits for the missing event or recovery. Do not grab the highest-sequence event and apply it early. Multiple sequencer workers can run if each worker locks the projection row and claims the staging row in the same transaction.

### 5.5. DTO and Processing Outcomes

```java
import java.util.UUID;

public record OrderEvent(
        UUID eventId,
        UUID orderId,
        long sequence,
        String status) {}

public enum ApplyResult {
    APPLIED,
    DUPLICATE,
    STALE,
    STAGED
}
```

`GAP` is not a completed outcome if the event has not been durably stored. In this lab, an event with a gap is written to `inbox_staging` and returns `STAGED`; if the staging insert fails, the DB transaction rolls back and the JMS transaction must also roll back.

## 6. Failure Windows to Test

The DB and JMS transactions do not commit atomically together. Intentionally stop the process at the following boundaries and observe the database/broker:

| Stop Point | Possible State | Correct Recovery Behavior |
|---|---|---|
| Before API DB transaction commits | Both order and outbox roll back. | No event is published. |
| After DB commit, before publisher send | Outbox row remains `NEW`. | Next publisher run claims and sends the event. |
| After JMS commit, before updating outbox to `PUBLISHED` | Broker received the message; outbox remains `IN_FLIGHT`. | Lease expires, publisher resends same event ID; consumer inbox deduplicates. |
| JMS send/commit times out | Broker outcome may be indeterminate. | Do not mark published; retry with the same event ID. |
| Consumer DB transaction fails before commit | Inbox/projection roll back. | JMS rolls back; broker redelivers. |
| After consumer DB commit, before JMS commit | Inbox/projection updated; message may not be ACKed. | Broker may redeliver; consumer sees inbox event ID and ACKs duplicate. |
| Consumer JMS commit succeeds | DB committed beforehand. | Message is ACKed; no need to rerun business effect. |
| Outbox row transitions to `DEAD` | Event unpublished and later events for same aggregate are blocked. | Operator fixes root cause, replays/requeues with audit, then unblocks sequence. |

### 6.1. Why Not Mark the Outbox Before Sending?

If the status is changed to `PUBLISHED` first and the process crashes before sending, the publisher will skip the marked row and the event will never be sent. Therefore, the correct order is:

```text
Claim outbox (DB commit)
    -> JMS send + JMS commit
        -> Mark PUBLISHED (DB commit)
```

The window between JMS commit and DB update can produce duplicates; the window between the API's DB commit and the publisher's send does not lose events because the outbox row remains intact.

### 6.2. Why Must the Inbox Be in the Same Transaction as the Business Effect?

If the inbox is written first and the projection is updated in a separate transaction, the process can crash between the two steps. A redelivered message would be marked duplicate by the inbox even though the business effect never happened. Conversely, if the projection is updated first and the inbox is written afterward in a different transaction, redelivery can run the side effect a second time.

Put the inbox insert, sequence validation, and business update in **the same database transaction**. The JMS ACK commits only after that database transaction completes.

## 7. Running the Lab in Stages

### Stage A — Verify Outbox Atomicity with Data

1. Start PostgreSQL and the Artemis test broker.
2. Run the schema from section 2.
3. Call `createOrder(orderId)` once.
4. Query `orders` and `outbox_event`; confirm each order has one sequence-1 event.
5. Inject an intentional SQL error before commit and call again; confirm neither the order nor the outbox row exists.

Expected outcome: no committed order exists without a corresponding outbox event.

### Stage B — Send Outbox to JMS

1. Run the publisher with a small batch size, e.g., 10.
2. Browse/consume queue `orders.events` using a lab consumer.
3. Confirm the payload contains event ID, aggregate ID, sequence, and event type.
4. Observe the outbox status transition `NEW → IN_FLIGHT → PUBLISHED`.
5. Stop the publisher after JMS commit but before mark-published; wait for the lease to expire and run again.
6. Confirm two copies with the same business event ID can appear; this is the scenario the inbox must handle.

### Stage C — Consumer Inbox and Projection

1. Run the projection consumer.
2. Send a valid event; confirm the projection sequence increments and inbox has one row.
3. Resend the same event ID; confirm result `DUPLICATE` and unchanged projection.
4. Send the next sequence; confirm the projection updates properly.
5. Send a skipped sequence; confirm the event is saved to staging and JMS ACK occurs only after staging commit.
6. Send the missing predecessor; run the sequencer and confirm the staged event is applied in order.

### Stage D — Fault Injection on the Consumer

1. Force the DB transaction to fail before commit; confirm JMS rollback and redelivery.
2. Let the DB commit succeed, then intentionally fail the JMS commit/close the connection; confirm redelivery does not repeat the business effect.
3. Send the same event ID from two publish runs; confirm the inbox stores only one event.
4. Send two different event IDs with the same aggregate sequence; confirm the conflict is detected and quarantined.

## 8. Verifying Results with SQL

### 8.1. Outbox Backlog by Status

```sql
SELECT status,
       count(*) AS event_count,
       min(created_at) AS oldest_created_at,
       max(attempts) AS max_attempts
FROM outbox_event
GROUP BY status
ORDER BY status;
```

### 8.2. Events Holding Leases Too Long

```sql
SELECT id, event_id, aggregate_id, aggregate_sequence,
       lease_owner, lease_until, attempts
FROM outbox_event
WHERE status = 'IN_FLIGHT'
  AND lease_until < now()
ORDER BY lease_until;
```

### 8.3. Waiting Staging Gaps

```sql
SELECT aggregate_id,
       count(*) AS waiting_events,
       min(received_at) AS oldest_waiting_at,
       min(aggregate_sequence) AS first_waiting_sequence
FROM inbox_staging
WHERE status = 'WAITING'
GROUP BY aggregate_id
ORDER BY oldest_waiting_at;
```

### 8.4. Reconciling Projection and Inbox

Check the latest applied event per order:

```sql
SELECT p.order_id,
       p.last_sequence,
       max(i.aggregate_sequence) AS inbox_max_sequence
FROM order_projection AS p
LEFT JOIN inbox_event AS i
  ON i.aggregate_id = p.order_id
 AND i.consumer_name = 'order-projection-v1'
GROUP BY p.order_id, p.last_sequence
HAVING p.last_sequence <> coalesce(max(i.aggregate_sequence), 0);
```

This query is a quick check for the lab; if the inbox has retention/cleanup or stale events are recorded under a separate policy, adjust the reconciliation against retained data.

## 9. Configuration and Notes for ActiveMQ Classic

Classic 5.x uses the `javax.jms` namespace instead of `jakarta.jms.JMSContext`; the specific JMS API level depends on the client release. Outbox/inbox keeps the same schema and transaction boundaries; only connection/session creation and send/receive differ.

### 9.1. Producer Transacted Session

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
Connection connection = factory.createConnection();
try {
    Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
    MessageProducer producer = null;
    try {
        Queue queue = session.createQueue("orders.events");
        producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);

        TextMessage message = session.createTextMessage(payload);
        message.setStringProperty("eventId", eventId.toString());
        message.setStringProperty("aggregateId", aggregateId.toString());
        message.setLongProperty("aggregateSequence", sequence);
        message.setStringProperty("JMSXGroupID", aggregateId.toString());
        producer.send(message);
        session.commit();

    } catch (Exception error) {
        try {
            session.rollback();
        } catch (JMSException rollbackFailure) {
            error.addSuppressed(rollbackFailure);
        }
        throw error;
    } finally {
        if (producer != null) {
            producer.close();
        }
        session.close();
    }
} finally {
    connection.close();
}
```

This uses the Classic `javax.jms` namespace; the exact API level depends on the client release. The example uses the `Connection`/`Session` transacted API. In production code, if `rollback()` or resource close may throw, preserve the original error and attach cleanup failures as suppressed exceptions. `Session.SESSION_TRANSACTED` commits sends inside the JMS session; only mark the outbox row `PUBLISHED` after `session.commit()`.

### 9.2. Consumer Transacted Session

```java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

Connection connection = factory.createConnection();
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("orders.events");
MessageConsumer consumer = session.createConsumer(queue);
connection.start();

try {
    Message message = consumer.receive(2_000);
    if (message != null) {
        OrderEvent event = decoder.decode((TextMessage) message);
        projectionService.apply(event); // Commit DB first.
        session.commit();               // ACK JMS afterward.
    }
} catch (Exception failure) {
    session.rollback();
    throw failure;
} finally {
    consumer.close();
    session.close();
    connection.close();
}
```

When the DB commit succeeds but `session.commit()` receives no response, the message may redeliver; the inbox must deduplicate it. Never call `session.commit()` before the business transaction.

### 9.3. Points to Verify by Broker/Client Version

- Client artifact and JMS namespace must match: Classic 5.x `javax.jms`; Artemis Jakarta client `jakarta.jms`.
- The queue must be durable/provisioned properly and the producer must send `PERSISTENT`.
- A JMS transacted session commit covers only JMS operations in the session; it does not automatically cover JDBC transactions.
- If using XA/JTA, you need an XA-capable datasource and JMS resource, transaction manager, recovery logs, and appropriate broker configuration. XA is a separate architectural choice, not a prerequisite for running outbox/inbox.

## 10. Monitoring and Operations

Outbox/inbox are long-lived operational tables and must be monitored like queues:

| Metric | Meaning | Suggested Alert |
|---|---|---|
| `outbox_new_count` | Number of events awaiting publish. | Continuously growing or oldest age exceeds SLO. |
| `outbox_inflight_expired_count` | Expired leases not yet finished publishing. | Greater than 0 persistently or rising rapidly. |
| `outbox_dead_count` | Events where the publisher exhausted retries. | Greater than 0 requiring owner action. |
| `outbox_publish_attempts_total` | Number of send attempts. | Sudden spike above baseline. |
| `outbox_publish_latency_seconds` | Time from outbox creation to JMS commit. | p95/p99 exceeds SLO. |
| `inbox_duplicate_total` | Number of duplicates filtered out. | Spike after failover/reconnect or publisher retry. |
| `inbox_sequence_gap_total` | Events arriving without their predecessor. | Continuously rising per aggregate/consumer. |
| `inbox_staging_waiting_count` | Gap events waiting for the sequencer. | Oldest waiting age exceeds threshold. |

Do not attach `event_id` or `aggregate_id` as metric labels due to high cardinality. Put IDs in structured logs/traces; metric labels should use only bounded sets like service, destination, consumer name, and event type.

### 10.1. Retention and Cleanup

- Only clean up `PUBLISHED` outbox rows after an agreed audit/replay retention period.
- Never delete `NEW`, `IN_FLIGHT`, or `DEAD` rows to shrink the table.
- Do not delete inbox rows sooner than the maximum redelivery/replay window; if an inbox row is purged and an old event replays, the side effect may execute again.
- `inbox_staging` rows should only be deleted/marked complete after the event is applied or a quarantine decision has been audited.
- Partition large tables by time if needed, but retention must still account for replay and investigation windows.

## 11. Lab Completion Criteria

Completed when all of the following are demonstrated:

- [ ] Order and outbox event commit/roll back in the same transaction.
- [ ] Publisher claims rows with a lease; multiple workers do not claim the same row simultaneously.
- [ ] Publisher sends persistent JMS messages inside a transacted context/session.
- [ ] Outbox is only marked `PUBLISHED` after the JMS commit succeeds.
- [ ] Publisher retries with the same event ID when the send/commit outcome is indeterminate.
- [ ] Consumer writes the inbox and business projection in the same DB transaction.
- [ ] Consumer ACKs JMS after DB commit; DB failure triggers JMS rollback/redelivery.
- [ ] Duplicate event IDs do not repeat side effects.
- [ ] Sequence gaps are durably staged or rolled back per policy; never ACKed and dropped.
- [ ] Events with different IDs sharing an aggregate sequence are detected.
- [ ] Fault injection proves duplicates can occur while business effects remain idempotent.
- [ ] Monitoring tracks oldest age, expired leases, DEAD rows, duplicates, and staging gaps.

## 12. Questions and Extensions

**1.** Why must the outbox publisher send via JMS before marking the row `PUBLISHED`?

**Answer:** If marked first and the process crashes before sending, the event is permanently skipped. Sending first and marking afterward can produce duplicates, which the inbox can handle safely.

**2.** The broker commit succeeds, but the publisher fails to update the outbox. What happens?

**Answer:** The lease expires and the event may be resent. Keep the same `event_id`; the consumer inbox discards the duplicate.

**3.** Why must the inbox insert and projection update be in the same transaction?

**Answer:** To prevent a state where the inbox records the event as processed while the business effect never committed, or where the business effect committed without recording the inbox entry.

**4.** Can `JMSMessageID` be used as the deduplication key?

**Answer:** No. A publish retry can create a new message with a different JMSMessageID; use an immutable business event ID.

**5.** Does outbox/inbox provide end-to-end exactly-once?

**Answer:** No. It provides at-least-once delivery combined with idempotent business processing; duplicates can still appear at the transport layer.

### Extension Exercises

1. Replace the polling publisher with CDC reading the transaction log, while keeping the same event ID/inbox contract.
2. Add optimistic locking or `SELECT ... FOR UPDATE` to protect per-aggregate sequencing.
3. Run two publisher workers and two consumer instances; prove no events are lost and duplicates do not repeat side effects.
4. Add an operator command to return a `DEAD` row to `NEW` after recording an audit reason and verifying event sequence.
5. Test broker failover between the producer JMS commit and the outbox DB update, then reconcile business event counts.

## 13. Key Takeaways

Transactional outbox closes the **database committed but JMS not yet sent** window by recording events in the same transaction as business data. The publisher sends events post-commit and marks `PUBLISHED` after broker commit; the gap between those two steps can create duplicates. Transactional inbox closes the **consumer database committed but JMS ACK incomplete** window by storing the event ID alongside the business effect in one database transaction.

Outbox/inbox does not create an atomic distributed transaction between PostgreSQL and the broker. The sound design embraces at-least-once delivery, keeps business event IDs stable, deduplicates at the consumer, checks per-aggregate sequence, durably stages gaps, and operates retries/`DEAD`/retention with auditing. Once all fault-injection tests in this lab pass, the system can recover across process crashes, broker reconnects, and message redeliveries without losing events or duplicating business side effects.
