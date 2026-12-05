# Tracking Processing Markers Using Unique Constraints or an Inbox

In **Spring AMQP**, a `@RabbitListener` method returning normally does not mean a message will be processed only once across the system's lifetime. For example, a consumer might write changes to PostgreSQL, then the process stops before RabbitMQ receives the ACK: the broker can redeliver the message, even to a different instance. If the listener keeps running `UPDATE stock SET reserved = reserved + 1`, the reserved count increases again even though there was only one business request.

This lesson belongs to the **End-to-End Reliability** chapter of the **SPRING_AMQP** module. The goal is to build an *idempotent* consumer using a **unique constraint** or a **durable inbox**, combining `@RabbitListener`, ACK/NACK, retries, dead-lettering, transactions, and observability. The two approaches have different levels of complexity; which one fits depends on whether processing can finish immediately in one database transaction or needs to decouple message receipt from longer business execution.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a message can still be redelivered after a successful database write.
2. Choose a **stable business event ID** and distinguish it from `deliveryTag`, `redelivered`, and `messageId`.
3. Use a **unique constraint** on a business table or `processed_messages` table to prevent duplicate effects, even under concurrent consumers.
4. Place **recording the processed marker** and **applying business changes** inside **the same database transaction**.
5. Build a **durable inbox** that persists messages before ACKing, then processes them with a stateful worker using retries and leases.
6. Analyze crash points, partial failures, side effects outside the database, and marker retention/cleanup policies.
7. Verify behavior with hands-on exercises involving retries, concurrency, and simulated crashes between commit and ACK.

## 2. The Problem: Broker ACK and Database COMMIT Are Two Separate Steps

Suppose a producer emits `InventoryReservationRequested` with `eventId=evt-1042`. The consumer receives the message, increments the reserved unit count in the `inventory` table, and sends an ACK.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as RabbitMQ
    participant C as Spring @RabbitListener
    participant D as Database
    P->>Q: Publish eventId=evt-1042
    Q->>C: Deliver event
    C->>D: BEGIN; UPDATE inventory; COMMIT
    D-->>C: COMMIT succeeded
    Note over C,Q: Consumer disconnects before ACK reaches broker
    Q-->>C: Redelivery eventId=evt-1042
    C->>D: UPDATE again if idempotency is missing
```

**Why does this still happen?**

- RabbitMQ manages **message delivery and consumer acknowledgements**; the database manages **business data transactions**.
- The broker does not know whether an `UPDATE` has committed. If a channel/connection closes while a delivery is unacknowledged, RabbitMQ returns the message to the queue so it can be redelivered.
- Even when a publisher uses **publisher confirms**, the producer may re-emit a message after missing a confirm even though the broker already accepted the first send.
- The `redelivered=true` flag is only a hint about delivery history. You cannot use it as a criterion to discard messages: a redelivered message may still have **never** been processed successfully.

Therefore, whenever the delivery model permits redelivery, assume **an event can arrive multiple times** and design business mutations to be safe under repetition.

### Crash Timing Table

| Failure timing | Broker state | DB state | When broker redelivers |
| --- | --- | --- | --- |
| Before starting DB transaction | Un-ACKed | Unchanged | Consumer processes normally as for the first time. |
| After writing to DB but before COMMIT | Un-ACKed | Transaction rolls back if process disconnects | Safe to reprocess after rollback. |
| **After COMMIT but before broker receives ACK** | Broker may not have seen ACK | **Changed** | **Risk of duplicate effect** without idempotency. |
| After broker receives ACK | Delivery confirmed | Changed | Broker does not automatically redeliver that delivery; publisher can still send a duplicate event at another time. |

A correct processing system maintains the invariant: **each event ID causes its intended business effect at most once**, within the explicitly stated marker retention and transaction assumptions. This is an *effectively-once business effect* on the protected resource, **not** a promise that RabbitMQ delivers once at the transport layer.

## 3. Choosing a Deduplication Key: `eventId` Must Be Stable

An idempotency key must be generated **before publishing** and preserved across retries/republishes of the **same logical event**.

Example payload:

```json
{
  "eventId": "evt-1042",
  "orderId": "order-907",
  "sku": "SKU-42",
  "units": 3
}
```

Here `eventId` is the event identifier, `orderId` is a business attribute, and `sku` and `units` determine the effect. If the producer hits a timeout and resends **the same request**, it must reuse `eventId=evt-1042`; generating a new ID on every retry bypasses deduplication.

| Field | Use as dedup key? | Notes |
| --- | --- | --- |
| Business-generated `eventId`/`idempotencyKey` | **Recommended.** | Must remain stable when the same event is resent. |
| `MessageProperties.getMessageId()` | Only with an explicit contract. | Header may be absent or change when a client constructs a new message. |
| `deliveryTag` | **No.** | Delivery tag is only meaningful within an AMQP channel; does not identify business work. |
| `redelivered` | **No.** | Boolean flag; does not prove the event committed in the DB. |
| `correlationId` | Protocol-dependent. | Usually used for request–reply matching/tracing; not an idempotency key by default. |

### Deduplication Key Scope

One event can legitimately be processed by two different services, such as `inventory-reserver` holding stock and `billing-ledger` recording an entry. Do not use a single global `eventId` key that would trick the second service into thinking the event was already handled.

Use a composite key **`(consumer_name, event_id)`**, or dedicated tables/columns per projection or business capability. `consumer_name` should be the logical identifier of the processing function, not an instance/pod ID that changes on every deploy. If a new handler version introduces different semantics on the same stream, define a clear namespace/projection-rebuild strategy.

**Never assume** two payloads carrying the same `eventId` with different contents are valid. Check immutable fields or a canonical payload fingerprint; if the ID matches but content differs, record an **idempotency-key collision** for investigation instead of silently ACKing it as a valid duplicate.

## 4. Approach A — Unique Constraint Directly on the Business Table

When **one event corresponds to creating a single business record once**, a unique constraint on that table is simple and effective.

For example, a shipment confirmation event creating a shipment record:

```sql
CREATE TABLE shipments (
    shipment_id       TEXT PRIMARY KEY,
    source_event_id   TEXT NOT NULL UNIQUE,
    order_id          TEXT NOT NULL,
    carrier           TEXT NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

The consumer can execute:

```sql
INSERT INTO shipments (shipment_id, source_event_id, order_id, carrier)
VALUES (:shipmentId, :eventId, :orderId, :carrier)
ON CONFLICT (source_event_id) DO NOTHING;
```

In PostgreSQL, `ON CONFLICT ... DO NOTHING` handles duplicate events without inserting extra rows. The `UNIQUE` constraint is enforced by the database **even when two consumers execute `INSERT` concurrently**, making it superior to the race-prone pattern:

```text
if (!exists(eventId)) {   // Both Consumer A and B see "does not exist"
    insertShipment(...);  // Both try to create the record
}
```

A `SELECT` then `INSERT` pattern without uniqueness protection or proper locking **is not concurrency-safe**. The right way is to place the invariant in the database, not merely in a Java `if` statement.

**Limitation of a unique constraint directly on the business table:** when one event must perform **multiple operations** (such as incrementing reserved counts, writing history, and updating order status), there is not always a single business row representing all effects. In that case, use a **dedicated processed-markers table**, still relying on a unique constraint and one DB transaction.

## 5. The `processed_messages` Table: Processing Marker and Business Logic in One Transaction

Suppose each event reserves `units` items. Running `UPDATE inventory SET reserved_units = reserved_units + 3` twice would double the reservation. Create a guard table:

```sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    sku           TEXT NOT NULL,
    units         BIGINT NOT NULL CHECK (units > 0),
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory (
    sku            TEXT PRIMARY KEY,
    reserved_units BIGINT NOT NULL DEFAULT 0
);

INSERT INTO inventory (sku, reserved_units)
VALUES ('SKU-42', 0);
```

**Invariant:** only the transaction that successfully inserts `(consumer_name, event_id)` is allowed to mutate `reserved_units`. If the mutation fails, **both the marker and business update roll back**. Never insert the marker and COMMIT before executing the business logic.

### 5.1 Spring Boot + JDBC + PostgreSQL Example

Assumes **Java 17+**, Spring Boot with `spring-boot-starter-amqp`, `spring-boot-starter-jdbc`, Jackson, and the PostgreSQL JDBC driver. Here `@Transactional` manages the `JdbcTemplate` **database transaction** via the datasource's transaction manager.

Record expressing the payload contract:

```java
public record ReservationRequested(
        String eventId,
        String sku,
        long units
) {}
```

Service protecting business state with a unique constraint:

```java
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryReservationService {
    private static final String CONSUMER = "inventory-reserver";
    private final JdbcTemplate jdbc;

    public InventoryReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private record OriginalRequest(String sku, long units) {}

    @Transactional
    public void reserveOnce(ReservationRequested event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.sku() == null || event.sku().isBlank()
                || event.units() <= 0) {
            throw new IllegalArgumentException("Invalid reservation event");
        }

        int claimed = jdbc.update(
            """
            INSERT INTO processed_messages (consumer_name, event_id, sku, units)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId(), event.sku(), event.units()
        );

        if (claimed == 0) {
            // Same ID must carry the same business content.
            OriginalRequest original = jdbc.queryForObject(
                """
                SELECT sku, units FROM processed_messages
                WHERE consumer_name = ? AND event_id = ?
                """,
                (rs, row) -> new OriginalRequest(
                    rs.getString("sku"),
                    rs.getLong("units")
                ),
                CONSUMER, event.eventId()
            );
            if (original == null
                    || !Objects.equals(original.sku(), event.sku())
                    || original.units() != event.units()) {
                throw new IllegalStateException(
                    "Event ID collision: " + event.eventId());
            }
            return; // Event already committed previously: do not UPDATE again.
        }

        int updated = jdbc.update(
            """
            UPDATE inventory
            SET reserved_units = reserved_units + ?
            WHERE sku = ?
            """,
            event.units(), event.sku()
        );
        if (updated != 1) {
            // Exception rolls back the transaction including the inserted marker.
            throw new IllegalStateException(
                "Inventory SKU not found: " + event.sku());
        }
    }
}
```

**Why does this example withstand concurrency?** The pair `(consumer_name,event_id)` is a **PRIMARY KEY**. If two consumers contend for the same key, the database resolves it via unique index/transaction rules. Once the winning transaction commits, the other sees `claimed=0` and skips the business update; if the first transaction rolls back, the other can insert and process. The code does not split an unprotected "check if exists?" before "insert."

**Why must `@Transactional` be used?** If `UPDATE inventory` fails, transaction rollback removes the newly inserted marker too. A redelivery still has a chance to succeed. If the marker were written in a separate transaction and committed first, and then the business logic failed, retries would see the marker and skip, causing **lost business effects**.

### 5.2 Listener ACKs Only After Service Commits

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ReservationListener {
    private final ObjectMapper objectMapper;
    private final InventoryReservationService service;

    public ReservationListener(
            ObjectMapper objectMapper,
            InventoryReservationService service) {
        this.objectMapper = objectMapper;
        this.service = service;
    }

    @RabbitListener(queues = "inventory.reserve.q")
    public void onMessage(Message message)
            throws JsonProcessingException {
        ReservationRequested event = objectMapper.readValue(
            message.getBody(),
            ReservationRequested.class
        );
        service.reserveOnce(event);
        // Only returns normally after the DB transaction has committed.
    }
}
```

This snippet assumes `inventory.reserve.q`, bindings, and a publisher sending valid JSON schema already exist; exchange/routing key names can be declared according to your topology. Using `ObjectMapper` directly in the listener avoids relying on how a default converter interprets `contentType`. A separate `InventoryReservationService` bean ensures `@Transactional` goes through a Spring proxy; **self-invocation** within the same transactional bean can bypass the proxy under default AOP mode.

With `AcknowledgeMode.AUTO` on the listener container (the common default), the container sends an ACK if the listener method completes normally; if the service throws an exception, the container handles reject/requeue per configuration. Here, the DB transaction commits before the listener method returns, and only then does the container confirm the delivery. **RabbitMQ ACK and PostgreSQL COMMIT do not form a distributed transaction**; the window of losing an ACK after COMMIT still exists and is handled by the unique marker.

Do not use `AcknowledgeMode.NONE` for this problem: the broker considers the message ACKed upon dispatch, so a consumer dying before commit can lose data. If switching to `MANUAL`, the application must ACK **the exact delivery tag on the exact channel after commit**, and handle ACK/NACK failures; do not mix manual ACKs with AUTO.

### 5.3 Predicting Data State When Receiving a Duplicate

```text
Before receipt:
  inventory['SKU-42'].reserved_units = 0
  processed_messages: empty

Receive evt-1042 (units=3):
  INSERT marker -> claimed=1
  UPDATE reserved_units += 3
  COMMIT -> reserved_units=3

Redeliver evt-1042, same payload:
  INSERT marker -> claimed=0
  Verify matching payload fields
  No UPDATE -> reserved_units remains = 3
  Listener returns -> ACK duplicate
```

If `eventId=evt-1042` arrives with `units=7`, the example **throws a collision error** for investigation; the system must classify this error as **unfixable via infinite retries**, routing it to a DLQ/quarantine alongside original evidence.

## 6. Approach B — Durable Inbox to Decouple Message Receipt and Execution

For short tasks updating a single database, marker + unique constraint is usually sufficient. However, some jobs require long processing, rate limiting, or multi-stage execution. In those cases, use the **inbox pattern**: first persist the full request into the database, **ACK the message after the inbox COMMITs**, and then let an internal worker pick up items from the inbox to process.

```mermaid
flowchart LR
    P[Producer] --> Q[RabbitMQ queue]
    Q --> L[Spring @RabbitListener]
    L --> D[(inbox_messages<br/>UNIQUE consumer,eventId)]
    L --> A[ACK after inbox COMMIT]
    D --> W[Inbox worker]
    W --> B[(Business tables)]
    W --> S[PROCESSED / retry / FAILED]
```

Key differences:

- In the **synchronous marker** approach, the listener executes business logic and only then ACKs; the marker proves the **business effect completed** in the same transaction.
- In the **inbox** approach, the listener ACKs after **the request is durably stored**, even though business logic **has not yet completed**. The inbox proves the system has **accepted responsibility to continue processing**. The worker must be monitored and have its own retry/quarantine mechanism.
- The inbox still needs a **unique constraint** to prevent duplicate inserts when RabbitMQ redelivers. It does not replace uniqueness; it expands it into a **stateful durable processing workflow**.

### 6.1 Designing the Inbox Table

PostgreSQL example:

```sql
CREATE TABLE inbox_messages (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    payload       JSONB NOT NULL,
    state         TEXT NOT NULL DEFAULT 'RECEIVED'
                  CHECK (state IN ('RECEIVED', 'PROCESSING',
                                  'PROCESSED', 'FAILED')),
    attempts      INTEGER NOT NULL DEFAULT 0,
    available_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at  TIMESTAMPTZ,
    last_error    TEXT,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX inbox_ready_idx
    ON inbox_messages (available_at, created_at)
    WHERE state IN ('RECEIVED', 'PROCESSING');
```

Column meanings:

| Column | Purpose |
| --- | --- |
| `consumer_name, event_id` | Stable deduplication key for the logical consumer. |
| `payload` | Copy of payload to process; worker does not wait on RabbitMQ redelivery. |
| `state` | Durable state of the job. |
| `attempts` | Number of times a worker has **claimed** the job; **not** broker redelivery count. |
| `available_at` | Earliest eligible retry time, enabling backoff. |
| `lease_until` | Deadline for a worker holding processing ownership; detects dead workers. |
| `processed_at` | Timestamp when business processing completed. |
| `last_error` | Most recent failure reason; sanitize sensitive data before saving. |

To handle unrecoverable errors, transition records to `FAILED` or a clearly defined `QUARANTINED` state. Never leave rows stuck in `PROCESSING` forever after a worker crashes.

### 6.2 Listener Only Saves to Inbox and ACKs After COMMIT

Service writing to the inbox in a database transaction:

```java
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InboxStore {
    private static final String CONSUMER = "inventory-reserver";
    private final JdbcTemplate jdbc;

    public InboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void accept(String eventId, String rawJson) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        int inserted = jdbc.update(
            """
            INSERT INTO inbox_messages (consumer_name, event_id, payload)
            VALUES (?, ?, CAST(? AS jsonb))
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, eventId, rawJson
        );

        if (inserted == 0) {
            Boolean samePayload = jdbc.queryForObject(
                """
                SELECT payload = CAST(? AS jsonb)
                FROM inbox_messages
                WHERE consumer_name = ? AND event_id = ?
                """,
                Boolean.class,
                rawJson, CONSUMER, eventId
            );

            if (!Objects.equals(Boolean.TRUE, samePayload)) {
                throw new IllegalStateException(
                    "Inbox event ID collision: " + eventId);
            }
            // Same event already stored: skip inserting; still ACK duplicate.
        }
    }
}
```

RabbitMQ-side listener:

```java
import java.nio.charset.StandardCharsets;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InboxReceiver {
    private final ObjectMapper mapper;
    private final InboxStore inboxStore;

    public InboxReceiver(ObjectMapper mapper, InboxStore inboxStore) {
        this.mapper = mapper;
        this.inboxStore = inboxStore;
    }

    @RabbitListener(queues = "inventory.reserve.q")
    public void onMessage(Message message) throws Exception {
        JsonNode root = mapper.readTree(message.getBody());
        String eventId = root.path("eventId").asText(null);
        String rawJson = new String(
            message.getBody(), StandardCharsets.UTF_8);

        inboxStore.accept(eventId, rawJson);
        // AUTO ACK only after accept() returns (DB has COMMITted).
    }
}
```

**This is an alternative** to `ReservationListener` in section 5.2. Do not run both listeners concurrently on the same queue when testing one strategy in isolation, because RabbitMQ distributes messages across competing consumers. Both examples assume the listener container is in `AUTO` mode.

Benefits of the transaction:

1. If the database fails or `INSERT` rolls back, the listener throws an exception, allowing RabbitMQ to handle retries/redeliveries per queue policy.
2. If `INSERT` COMMITs and the process crashes before ACK, the broker can redeliver; `PRIMARY KEY` makes the next `INSERT` a no-op, and the listener ACKs the duplicate.
3. If ACK succeeds before the business worker runs, the `RECEIVED` record persists safely in the database ready to be picked up.

**Do not mark `PROCESSED` in the listener** in this inbox approach: the listener has only saved the request. Marking completion too early could make the system report business success before the worker has done anything.

### 6.3 Worker Claiming Jobs Without Contention

With multiple instances, prevent two workers from picking up the same inbox row. In PostgreSQL, use an **atomic claim** query with `FOR UPDATE SKIP LOCKED`:

```sql
WITH candidate AS (
    SELECT consumer_name, event_id
    FROM inbox_messages
    WHERE consumer_name = 'inventory-reserver'
      AND (
           (state = 'RECEIVED' AND available_at <= now())
        OR (state = 'PROCESSING' AND lease_until < now())
      )
    ORDER BY created_at
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE inbox_messages AS i
SET state = 'PROCESSING',
    attempts = i.attempts + 1,
    lease_until = now() + INTERVAL '60 seconds'
FROM candidate AS c
WHERE i.consumer_name = c.consumer_name
  AND i.event_id = c.event_id
RETURNING i.consumer_name, i.event_id, i.payload, i.attempts;
```

The worker runs this statement **in a short transaction**, COMMITs the claimed state, and only then executes business logic. `SKIP LOCKED` skips rows locked by other transactions, making it well-suited for database-backed queue workloads. If no rows qualify, the worker waits until the next poll cycle. Never hold the claim transaction open across a long HTTP call.

**A lease alone does not guarantee only one worker executes code.** If worker A stalls longer than 60 seconds, worker B can reclaim the same event. For **business effects inside the same database**, lock the inbox row again and verify a *claim token/fencing check* (such as `attempts` or a monotonically increasing `claim_version`) in **the same transaction** as the business mutation:

```text
BEGIN;
SELECT state, attempts
  FROM inbox_messages
 WHERE consumer_name = ? AND event_id = ?
 FOR UPDATE;

If state != PROCESSING or attempts != claimedAttempt:
    ROLLBACK / skip (ownership lost).

If valid:
    update business tables using idempotent logic;
    UPDATE inbox_messages
       SET state='PROCESSED', processed_at=now(), lease_until=NULL
     WHERE consumer_name=? AND event_id=?;
COMMIT;
```

If you use a conditional update instead of `SELECT FOR UPDATE`, ensure ownership is checked inside the same transaction as the business effect. **Never** mark `PROCESSED` in a separate transaction after committing side effects without extra idempotency protection; crashing in that gap can make another worker re-run the side effect.

When business logic only touches the same PostgreSQL instance, the practical pattern is keeping **ownership check**, **data update**, and **marking `PROCESSED`** in one transaction. If the process crashes before COMMIT, changes roll back; if commit succeeds and the worker disconnects right afterward, the record is already `PROCESSED` and will not be re-executed.

### 6.4 Retries, Backoff, and Error States

When a worker fails to process:

- Transient error: roll back the business transaction, then record `last_error` and set `state=RECEIVED` with `available_at` in the future in a **separate transaction** per backoff policy; apply this update only if the worker still owns the current claim.
- Worker dies unexpectedly before recording the error: the row stays `PROCESSING`; lease expiration enables retry/reclaim.
- Retries exhausted or permanent data error: transition to `FAILED`/quarantine, alert operators, and preserve enough metadata to resolve it.
- On business success: in the same transaction as data updates, set `state=PROCESSED`, `processed_at=now()`, and clear the lease.

**Do not confuse inbox retries with RabbitMQ retries:** once the listener ACKs after saving to the inbox, the broker no longer manages the worker's business execution. Therefore **a RabbitMQ DLQ will not automatically receive** errors occurring after ACK. The inbox needs its own retry schedule, failure thresholds, and investigation area. A RabbitMQ DLQ remains useful for failures occurring **before inbox COMMIT/ACK**, such as malformed messages or repeated failures during ingestion.

## 7. Comparing the Two Strategies

| Criterion | Unique constraint + synchronous processing | Durable inbox + worker |
| --- | --- | --- |
| RabbitMQ ACK timing | After the business transaction completes. | After the request is durably saved to the inbox. |
| Marker storage | Unique key on business table or `processed_messages` table. | `inbox_messages` table with payload, state, and unique key. |
| Best-suited work | Short DB operations that can commit together. | Work needing deferral, polling, backoff, progress tracking, or throughput decoupled from broker pace. |
| Service crashes after DB COMMIT before ACK | Broker redelivers; unique marker makes it a no-op. | Broker redelivers; unique inbox makes it a no-op. |
| Worker crashes after ACK | No separate worker. | Inbox keeps state and supports reclaim. |
| Retry observability | Mainly via broker, listener logs, and DLQ. | Track `state`, `attempts`, `last_error`, and inbox row age independently of the broker. |
| Complexity | Lower when operating within one DB. | Higher: requires polling, leases, claiming, fencing, cleanup, and stuck-row monitoring. |
| Side effects outside DB | Still needs external idempotency/outbox. | Still needs external idempotency/outbox; inbox does not create exactly-once by itself. |

**Selection rule:** if the business work only updates a few tables **in the same datasource**, marker + unique constraint in a single transaction is a simple starting point. If message ingestion must be fast and execution has an independent lifecycle, an inbox transparently separates **durably accepted** from **processed**.

## 8. Hard Cases: HTTP, Payments, and Publishing New Messages

PostgreSQL unique constraints and transactions only protect changes **within that PostgreSQL transaction**. For example:

```text
BEGIN database transaction
INSERT processed_messages(eventId=evt-1042)
POST /charge to payment provider      <-- side effect outside DB
COMMIT database
```

If the provider already charged the card and the database rolls back, a retry can charge a second time. An inbox alone does not solve this either: a worker could also call the provider and crash before writing `PROCESSED`.

For external side effects, use one or more of the following:

1. **Idempotency key at the target system:** pass the same `eventId` or a provider-supported business key so repeated requests produce no extra effect.
2. **Transactional outbox** when publishing messages to RabbitMQ from a DB transaction: save an outbound record in **the same transaction** as business changes, then have a separate publisher send with retries and publisher confirms. Downstream consumers must still be idempotent because the outbox publisher may resend.
3. **Saga/compensation** when a task spans multiple services with effects that cannot be wrapped in one transaction.
4. **Status lookup by operation ID** before retrying an action with an uncertain outcome, if supported by the target system.

**Inbox and outbox address opposite directions:** an inbox tracks **incoming messages**; an outbox records the intent for **outgoing messages** after a business transaction commits. A high-reliability system can combine both alongside unique constraints and idempotency keys.

## 9. Common Implementation Mistakes

| Design mistake | Consequence | Fix |
| --- | --- | --- |
| `if (!exists(eventId)) update()` without a unique key | Two consumers both see "not found" and both execute. | Enforce a unique constraint in the DB and insert/claim atomically. |
| Commit marker before business update | Business fails while duplicate is treated as already processed. | Marker and business effect must share the same transaction. |
| ACK before database COMMIT | Consumer crash loses message while DB has not saved it. | Use AUTO ACK after service transaction completes or MANUAL ACK after commit. |
| Delete markers too early | Late duplicates bypass deduplication guards. | Size retention to the replay/retry window and event ID contract. |
| Generate a new `eventId` on each retry | Same business work executes multiple times. | Keep event ID stable across all redeliveries/replays. |
| Rely on `messageId` without a stable contract | Client republish generates a new ID, breaking dedup. | Use an explicit business event ID. |
| Same `eventId`, different payload, silently ignored | Hides data corruption or producer bugs. | Verify signature/payload and quarantine collisions. |
| Inbox ACKs without active worker/retry | Inbox becomes a graveyard of unfinished work. | Provide workers, health checks, lag metrics, retries, and an operational owner. |
| Lease expires while old worker still writes | Two workers can cause duplicate side effects. | Check claim token/fencing inside the transaction alongside idempotency. |
| Infinite hot retry on DB errors | Spikes CPU/network and clogs queues. | Use backoff, retry limits, DLQ, or `FAILED` state. |
| Assuming DB transaction covers HTTP/`RabbitTemplate` publish | Can cause external effects that DB rollback cannot undo. | Target-side idempotency, outbox, or saga. |

### How long should markers be retained?

There is no universal TTL. If messages can be replayed across long histories (replays, DLQ redrives, migrations, prolonged publisher retries), deleting `processed_messages` after a few hours lets old events run a second time. Options include:

- Keep markers for at least the **maximum supported replay window**, plus a safety margin.
- Use permanent business keys (such as unique `orderId` or `paymentOperationId`) if that invariant must hold forever.
- Partition/archive old markers per policy, deleting only when another mechanism prevents historical events from re-running.
- Avoid storing payloads with unnecessary sensitive data; consider encryption, restricted read access, and retention policies.

## 10. Observability and Measurement

A pipeline using markers or an inbox must distinguish **received**, **persisted**, **processed**, and **ACKed** as separate milestones.

Useful metrics/logs:

- `consumer_name`, `event_id`, `order_id`, `messageId`, correlation ID, and source queue.
- `dedup_hits_total`: count of encounters with an already-processed/stored event ID.
- `id_collision_total`: count of duplicate event IDs with differing payloads.
- `business_processing_failed_total` and DB transaction duration.
- For inbox: row counts by `state`, age of oldest `RECEIVED` row, `attempts`, expired leases, and time from receipt to `PROCESSED`.
- For RabbitMQ: queue depth, unacked count, redeliveries, DLQ depth, consumer failures, and retry rates.

Metrics do not replace database invariants. Counting `redelivered=true` does not mean a duplicate business effect happened. When the broker redelivers and the unique marker turns the operation into a no-op, that is the **intended behavior**.

## 11. Hands-On Lab: Proving Business Effects Happen Only Once

Use a test RabbitMQ instance, PostgreSQL, and the Spring Boot application from section 5. These steps can be run with one or multiple consumer instances.

### Part A — unique marker

1. Create `inventory` and `processed_messages`, and seed `SKU-42` with `reserved_units=0`.
2. Publish JSON with `eventId=evt-1042`, `sku=SKU-42`, `units=3` via `RabbitTemplate` to `inventory.reserve.q`.
3. Wait for the listener to finish and query the tables: `reserved_units=3`, and one marker `(inventory-reserver, evt-1042)` exists.
4. Publish the **exact same** event a second time, preserving `eventId`. `reserved_units` must **still be 3**.
5. Publish `evt-1042` with `units=7`. Observe the collision error without incrementing `reserved_units`. Configure retry limits/DLQ so invalid records do not hot-loop.
6. Publish `evt-1043` with `units=2`. The new value should be `5` assuming no other operations ran.

Verification queries:

```sql
SELECT sku, reserved_units
FROM inventory
WHERE sku = 'SKU-42';

SELECT consumer_name, event_id, sku, units, processed_at
FROM processed_messages
ORDER BY processed_at;
```

### Part B — concurrency test

Run two instances of the same consumer logic, both listening on `inventory.reserve.q`. Publish multiple copies of the same `eventId`, or use a test harness to fire two concurrent transactions. Expected outcome: **only one transaction creates the marker and performs the business update**. Do not claim safety merely because two requests happened "not to overlap in time" in logs; test under true concurrency.

### Part C — crash simulation

Insert a test breakpoint **after the service transaction commits but before the delivery is ACKed**, for instance using a `MANUAL` container in an isolated test to deliberately skip ACK and close the connection. When the broker redelivers the message, the unique marker must make the business operation a no-op. Never leave ACK-skipping code in production.

| Scenario | Expected outcome |
| --- | --- |
| Crash before COMMIT | Marker and business update roll back; redelivery executes from the beginning. |
| Crash after COMMIT before ACK | Redelivery; marker already exists; **do not add units again**. |
| Two consumers running concurrently | Unique constraint allows one effect to succeed. |
| Duplicate with same payload | No new effect; listener can ACK. |
| Same ID, different payload | Report collision; do not mutate data. |

### Part D — inbox

Replace the synchronous listener with `InboxReceiver` from section 6. Publish an event and confirm a `RECEIVED` record exists **before** starting the worker. Let the worker claim and process it alongside updating `PROCESSED` in a transaction. Stop the worker while a row is `PROCESSING` and observe it get reclaimed after `lease_until`. Resend the same event after the inbox committed: only one row exists, and the business effect count does not increase.

**Self-study deliverables:** logs containing `eventId` and delivery counts; query snapshots of both tables; a table describing crash points; an explanation of why broker-level exactly-once guarantees are unnecessary for database-scoped business effects to remain idempotent.

## 12. Key Takeaways

- RabbitMQ and the database have two separate confirmation mechanisms; **COMMIT followed by a lost ACK** can still cause redelivery.
- **Stable event ID + unique constraint** is the core deduplication barrier; do not use `deliveryTag` or `redelivered` as an idempotency key.
- With **synchronous markers**, write the marker and business changes **in the same DB transaction**. Only the transaction that successfully inserts the marker may apply the effect.
- With an **inbox**, the listener ACKs after the inbox row **is durably persisted**; a separate worker executes the business logic and updates state with appropriate retries, leases, fencing, and transactions.
- **An unprocessed inbox row does not mean business work is complete.** Monitor pending rows, failed rows, and worker ownership.
- Unique constraints/inboxes do not make HTTP calls, payments, or RabbitMQ publishes atomic with the DB; pair them with **target-side idempotency**, an **outbox**, or compensating protocols.

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, redelivery, publisher confirms, and duplicate scenarios.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): designing idempotent consumers, publisher retries, and responsibility boundaries.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.AUTO`, `MANUAL`, `NONE`, and container behavior.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): RabbitMQ transactions, database transactions, and transaction synchronization limits.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints and atomic duplicate handling.
- [PostgreSQL — SELECT / FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): row locking and parallel job-claiming patterns.
