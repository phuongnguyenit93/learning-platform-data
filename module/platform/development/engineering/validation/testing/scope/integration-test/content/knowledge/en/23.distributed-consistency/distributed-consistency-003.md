# Transactional Outbox and Delivering Events to the Broker

> **Chapter:** Distributed Consistency  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Learning scope:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for a stable CI test suite.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **dual-write** problem when a single request writes to PostgreSQL and emits a Kafka event; distinguish **missing events**, **ghost events**, **duplicate publications**, and **inverted ordering**.
2. Design a **transactional outbox** to persist business changes and **event-publishing intent** inside **the same database transaction**, then forward events to the broker with a separate publisher.
3. Describe the **PENDING → IN_FLIGHT → PUBLISHED** lifecycle, batch claiming with **FOR UPDATE SKIP LOCKED**, leases/timeouts, retries/backoff, conditional acknowledgment, and crash recovery.
4. Understand the limits of **at-least-once delivery**, **Kafka producer acknowledgments**, ambiguous outcomes, **consumer inbox/idempotency**, aggregate ordering, and version checks.
5. Compare **polling publishers** with **Change Data Capture (CDC)/Debezium**, knowing when to test connectors, transaction logs, checkpoints, and schema evolution.
6. Write **JUnit/Spring TestContext/Testcontainers** tests proving committed or rolled-back transactions produce the exact outbox rows, the publisher sends real Kafka records, consumers process without duplication, and race cases preserve invariants.
7. Plan failure injection, observability, fixtures, cleanup, CI, and outbox backlog operations without claiming system-wide exactly-once.

## 1. The Dual-Write Problem: One Request, Two Independent Systems

Suppose the Inventory Service receives:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-501",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

It must:

- Decrement **available** in PostgreSQL and insert a reservation to hold the stock.
- Emit **ReservationConfirmed** to Kafka so the Order Service updates the order.

A naive implementation:

~~~java
@Transactional
public Reservation reserve(ReserveCommand command) {
    Reservation saved = repository.save(...);
    kafkaTemplate.send("reservations.confirmed", saved.orderId(), ...);
    return saved;
}
~~~

**@Transactional** normally protects the **PostgreSQL** transaction. Calling **KafkaTemplate.send(...)** does not automatically become atomic with the SQL transaction merely by sitting inside the method. The two resources have separate commit paths, network failure modes, and lifecycles.

### 1.1. DB Commits First, Kafka Sends Later: Risk of Missing Events

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Inventory Service
    participant DB as PostgreSQL
    participant K as Kafka
    C->>S: POST reserve
    S->>DB: BEGIN, UPDATE stock, INSERT reservation
    DB-->>S: COMMIT succeeded
    Note over S: Process crashes before Kafka send
    S-xK: Unable to publish event
    Note over DB,K: DB has reservation, Kafka lacks event
~~~

This is a **missing event**: Order Service may never learn the reservation was created. HTTP client retries can help in some cases, yet cannot serve as a guarantee: the client may already have received a success response or not retry.

### 1.2. Kafka Sends First, DB Commits Later: Risk of Ghost Events

~~~mermaid
sequenceDiagram
    participant S as Inventory Service
    participant K as Kafka
    participant DB as PostgreSQL
    S->>K: publish ReservationConfirmed
    K-->>S: broker acknowledgment
    S->>DB: UPDATE stock, INSERT reservation
    DB-->>S: ROLLBACK due to constraint/timeout
    Note over K,DB: Kafka has event, DB has no reservation
~~~

This is a **ghost event**: consumers see notification of an action that never committed. A Kafka acknowledgment cannot force PostgreSQL to roll back or unpublish a record already appended to the broker.

### 1.3. Retries Alone Do Not Solve Dual-Write

When the database commits yet the HTTP response or Kafka ACK is lost, the system does not always know whether an operation succeeded. Retrying “the whole command” can **deduct stock twice** without idempotency. Retrying “only the event send” can produce **duplicate Kafka records**.

**Two distinct mechanisms must work together:**

1. **Transactional outbox:** persist event-publishing intent **atomically alongside business state** in the database.
2. **Idempotency:** ensure **re-running a command** or **reprocessing an event** does not duplicate side effects.

## 2. What Does a Transactional Outbox Actually Guarantee?

### 2.1. Core Idea

Instead of calling Kafka inside the business transaction, the Inventory Service inserts into **outbox_events**:

~~~text
BEGIN PostgreSQL TRANSACTION
  UPDATE stock
  INSERT reservation
  INSERT outbox_events(eventId, eventType, aggregateId, payload)
COMMIT PostgreSQL

Outbox publisher (separate process)
  SELECT unpublished outbox
  SEND event → Kafka
  Receive broker ACK
  UPDATE outbox = PUBLISHED
~~~

If the PostgreSQL transaction rolls back, both the reservation and the outbox insert **roll back together**. If it commits, the outbox row remains for the publisher to resume after crashes/restarts, provided DB storage is durable and the publisher has retry/monitoring mechanisms.

~~~mermaid
flowchart LR
    API[HTTP command] --> TX[PostgreSQL transaction]
    TX --> STOCK[(Stock & reservation)]
    TX --> OUTBOX[(Outbox event)]
    OUTBOX --> POLLER[Polling publisher]
    POLLER --> K[(Kafka broker)]
    K --> CONSUMER[Order consumer]
    CONSUMER --> INBOX[(Inbox + Order state)]
~~~

Arrows from the transaction to stock and outbox represent **the same commit**, while forwarding outbox rows to Kafka is a **decoupled asynchronous step**.

### 2.2. Table of Invariants to Verify

| Invariant | Meaning | Integration test evidence |
|---|---|---|
| **Committed business write ⇒ outbox intent exists** | Successful reservation always has a matching outbox row | Query PostgreSQL after commit |
| **Rolled-back write ⇒ no outbox intent** | Failures produce no ghost events | Query stock, reservations, and outbox |
| **Event ID stable across retries** | Publisher never mints a new ID when resending the same intent | Compare `eventId` in DB vs. Kafka |
| **Never delete intent before broker ACK** | Publish failure does not lose the event | Inject publish failure, verify row stays retryable |
| **ACK then crash ⇒ possible redelivery** | Never claim exactly-once | Write ambiguous acknowledgment test |
| **Idempotent consumer** | Duplicate events cause no duplicate side effects | Replay same `eventId`, assert target DB |
| **Policy-driven ordering** | Older events do not overwrite newer state | Check per-aggregate version/sequence |
| **Do not use Redis/Kafka as transaction authority** | Stock invariants live in PostgreSQL | Test concurrent commands against real DB |

### 2.3. Delivery Semantics: State the Minimum Accurately

A transactional outbox is commonly used to achieve **at-least-once publication** while the publisher keeps running, DB/broker eventually recover, and retries continue long enough:

- Never drop a committed outbox row just because a process crashed between DB and broker.
- **Duplicates are possible** whenever the publisher is uncertain whether the broker received the record.
- There is **latency** between DB commit and consumer visibility.
- There is no automatic distributed ACID transaction across PostgreSQL, Kafka, and consumer databases.

**Never claim “end-to-end exactly once”** merely because you use an outbox, Kafka idempotent producers, or Kafka transactions. Each mechanism covers a distinct scope.

## 3. Business Contracts and Event Envelopes

### 3.1. Name Events After Facts That Occurred

For a stock reservation, the event should reflect a committed business fact:

~~~json
{
  "eventId": "018ecb67-eab7-7e2c-8c97-b7d3d2cc0101",
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 1,
  "aggregateType": "Stock",
  "aggregateId": "tenant-A:SKU-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-12T03:15:00Z",
  "tenantId": "tenant-A",
  "data": {
    "reservationId": "a364234d-5f0a-4ee3-9560-d62539b8d028",
    "orderId": "ORD-501",
    "sku": "SKU-42",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

This is an **illustrative** JSON event; UUIDs/timestamps are for explanation only. Production must choose schemas, names, versioning, and personal data handling per producer/consumer contracts.

| Field | Why it is needed |
|---|---|
| **eventId** | Consumer dedup/idempotency key; never changes on publisher retries |
| **eventType** | Tells consumers what business fact occurred |
| **schemaVersion** | Controlled payload evolution |
| **aggregateType/aggregateId** | Routing/partitioning, reconciliation, and tracing |
| **aggregateVersion** | Determines logical state order of an aggregate when policy requires |
| **occurredAt** | When the business fact was recorded, not synonymous with send time |
| **tenantId** | Assists routing/authorization if permitted; must be validated by consumers |
| **data** | Only the fields consumers genuinely require |

Never put **passwords, JWTs, refresh tokens, API keys, sensitive payment details**, or whole JPA entities into events simply because a serializer can dump them to JSON.

### 3.2. Kafka Event Keys

A Kafka record may carry:

~~~text
topic = inventory.events.v1
key   = tenant-A:SKU-42
value = JSON event envelope
header event-id = 018ecb67-...
~~~

Using **`aggregateId`** as the Kafka key routes records of the same aggregate to **the same partition** within a topic under stable key partitioning. Kafka preserves **record order within a partition**, yet publisher send ordering must still be controlled separately.

**Sharing a key does not automatically guarantee aggregate order** if multiple pollers can publish version 9 before version 8. Ordering starts at **event creation and the publisher**, not solely inside Kafka.

### 3.3. Command Idempotency Differs from Event Idempotency

- **Command key:** **`tenantId + orderId`** can identify a processed reservation request. A UNIQUE constraint guarantees we never reserve twice.
- **Event key:** **`eventId`** identifies a business fact produced when the command committed. Publishing **the same `eventId`** twice must be handled as a replay by consumers.
- **Aggregate version:** compares state ordering for one entity. Does not replace `eventId` if one aggregate version can emit multiple event types or intents.

A single system may use all three across different tables/records to address **three distinct forms of duplication and reordering**.

## 4. Designing the PostgreSQL Schema for Business State and Outbox

### 4.1. Source-of-Truth Tables: Stock and Reservations

Assuming SQL migrations are managed by Flyway or Liquibase:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('RESERVED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservations_tenant_order
        UNIQUE (tenant_id, order_id),
    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Here, **`tenant_id + sku`** identifies the stock aggregate. If your domain defines aggregates by reservation or order instead of stock, align **`aggregateId`/`version`** consistently with your ordering policy.

### 4.2. Outbox Table for a Polling Publisher

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(140) NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'IN_FLIGHT', 'PUBLISHED', 'DEAD')),
    delivery_attempts INTEGER NOT NULL DEFAULT 0
        CHECK (delivery_attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code VARCHAR(80),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_outbox_pending
    ON outbox_events(next_attempt_at, created_at, event_id)
    WHERE status = 'PENDING';

CREATE INDEX idx_outbox_expired_leases
    ON outbox_events(lease_until, created_at, event_id)
    WHERE status = 'IN_FLIGHT';

CREATE INDEX idx_outbox_aggregate
    ON outbox_events(aggregate_type, aggregate_id, aggregate_version);
~~~

**Do not reuse an outbox table name in the same project if Debezium already manages a table with a different schema and retention.** The schema above serves **polling with status/leases**, whereas CDC outbox routers typically rely on **append-only INSERTs** and dedicated event transformation config.

### 4.3. Outbox States

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: INSERT with business COMMIT
    PENDING --> IN_FLIGHT: Claim + lease in DB transaction
    IN_FLIGHT --> PUBLISHED: Kafka ACK and valid owner update
    IN_FLIGHT --> PENDING: Publish error + retry/backoff
    IN_FLIGHT --> IN_FLIGHT: Lease expired, another worker reclaims
    IN_FLIGHT --> DEAD: Unrecoverable error / retry policy exhausted
    DEAD --> PENDING: Controlled operator replay
    PUBLISHED --> [*]: Retention/archival policy
~~~

Meanings:

- **PENDING:** a committed intent awaiting a publisher.
- **IN_FLIGHT:** a worker claimed the row with an owner and lease deadline. Does not mean the broker received it.
- **PUBLISHED:** the worker received a successful Kafka send acknowledgment and **updated the DB row**.
- **DEAD:** quarantined after errors not retried automatically per policy; requires alerts and replay procedures. Does not mean Kafka received the event.

**Never delete rows immediately upon claiming.** If the worker crashes before broker ACK, the row must remain for reclaim/retry. **PUBLISHED** rows also need long enough retention for audits/troubleshooting while preventing unbounded table bloat.

### 4.4. Outbox Rows Must Have Stable IDs and Immutable Payloads

**`eventId`** should be created **once when the business transaction decides to emit the event**. Publishers read that exact payload/`eventId` to send; never alter `eventId` or JSON based on retry time. If serializers/payload schemas change across deployments, older pending rows must still be emitted under compatible contracts.

**Never let mutable fields on a business entity be reloaded and overwrite an older payload** during retry: `ReservationConfirmed` must depict the reservation as of that commit, never silently mutating into the entity's later state.

## 5. Business Transaction: Writing Reservation and Outbox Atomically

### 5.1. Data Transfer Objects and Business Exceptions

Example using **Spring Boot 3.x**, **Spring JDBC**, **PostgreSQL**, **Jackson**, Java records, and an appropriate transaction manager:

~~~java
import java.util.UUID;

record ReserveCommand(
    String tenantId,
    String orderId,
    String sku,
    int quantity
) {}

record ReservationReceipt(
    UUID reservationId,
    String tenantId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

record StockAfterWrite(int available, long version) {}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("orderId already used with another payload: " + orderId);
    }
}
~~~

**Important:** **`tenantId`** in an HTTP endpoint must come from the verified identity/security context, never blindly trusted from a JSON body. This lesson illustrates the service receiving an already-authorized `tenantId`; full controller/authentication tests belong whenever the HTTP path is in scope.

### 5.2. Saving Reservation and Outbox in the Same `@Transactional` Method

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    ReservationCommandService(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public ReservationReceipt reserve(ReserveCommand input) {
        if (input.quantity() <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
        if (input.tenantId() == null || input.tenantId().isBlank()
                || input.orderId() == null || input.orderId().isBlank()
                || input.sku() == null || input.sku().isBlank()) {
            throw new IllegalArgumentException("required key is blank");
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, order_id,
                sku, quantity, status
            )
            VALUES (?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, order_id) DO NOTHING
            """,
            reservationId,
            input.tenantId(), input.orderId(),
            input.sku(), input.quantity()
        );

        if (inserted == 0) {
            ReservationReceipt prior = jdbc.query(
                """
                SELECT reservation_id, tenant_id, order_id,
                       sku, quantity, status
                FROM reservations
                WHERE tenant_id = ? AND order_id = ?
                """,
                (rs, row) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("tenant_id"),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getString("status")
                ),
                input.tenantId(), input.orderId()
            ).stream().findFirst().orElseThrow(
                () -> new IllegalStateException(
                    "Idempotency row not visible after conflict"
                )
            );

            if (!prior.sku().equals(input.sku())
                    || prior.quantity() != input.quantity()) {
                throw new IdempotencyConflictException(input.orderId());
            }

            // Equivalent retry: do not deduct stock,
            // do not create another outbox event.
            return prior;
        }

        List<StockAfterWrite> changed = jdbc.query(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            RETURNING available, version
            """,
            (rs, row) -> new StockAfterWrite(
                rs.getInt("available"),
                rs.getLong("version")
            ),
            input.quantity(),
            input.tenantId(),
            input.sku(),
            input.quantity()
        );

        if (changed.size() != 1) {
            // RuntimeException rolls back INSERT reservation.
            throw new OutOfStockException(input.sku());
        }

        StockAfterWrite stock = changed.get(0);
        UUID eventId = UUID.randomUUID();
        String aggregateId =
            input.tenantId() + ":" + input.sku();

        Map<String, Object> event = Map.of(
            "eventId", eventId.toString(),
            "eventType", "inventory.reservation.confirmed",
            "schemaVersion", 1,
            "aggregateType", "Stock",
            "aggregateId", aggregateId,
            "aggregateVersion", stock.version(),
            "occurredAt", Instant.now().toString(),
            "tenantId", input.tenantId(),
            "data", Map.of(
                "reservationId", reservationId.toString(),
                "orderId", input.orderId(),
                "sku", input.sku(),
                "quantity", input.quantity(),
                "remaining", stock.available()
            )
        );

        jdbc.update(
            """
            INSERT INTO outbox_events(
                event_id, tenant_id, aggregate_type,
                aggregate_id, aggregate_version,
                event_type, schema_version, payload
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, CAST(? AS jsonb))
            """,
            eventId,
            input.tenantId(),
            "Stock",
            aggregateId,
            stock.version(),
            "inventory.reservation.confirmed",
            1,
            encode(event)
        );

        // Never call Kafka here.
        return new ReservationReceipt(
            reservationId,
            input.tenantId(), input.orderId(),
            input.sku(), input.quantity(),
            "RESERVED"
        );
    }

    private String encode(Map<String, Object> event) {
        try {
            return json.writeValueAsString(event);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
~~~

### 5.3. Reading the Transaction Boundary Accurately

In this example:

1. **INSERT reservation** checks `UNIQUE` on **`tenant_id + order_id`**; an equivalent replay returns the existing reservation.
2. **UPDATE stock ... WHERE available >= quantity** deducts stock conditionally directly in PostgreSQL rather than reading Redis to decide.
3. **INSERT outbox_event** occurs before commit, sharing the same `DataSource` and transaction.
4. If any step throws a default `RuntimeException`, the transaction rolls back **stock, reservation, and outbox**.
5. Once committed, the outbox row is **PENDING**. Kafka does not necessarily have the event when the method returns.

**`@Transactional` is not a distributed transaction**: it covers JDBC operations using the same transaction manager/connection. If the outbox writes to a different database, or the service calls HTTP/Kafka inside the same method, those external side effects do not automatically roll back with PostgreSQL.

**Avoid self-invocation** when relying on Spring proxy `@Transactional`. Tests should call the real Spring bean from another bean/JUnit context rather than calling internal methods directly.

### 5.4. Three Directly Observable Failure Cases

| Failure point | After rollback/commit | PostgreSQL | Kafka |
|---|---|---|---|
| `quantity <= 0` before INSERT | Request rejected | Unchanged | Not sent |
| INSERT reservation succeeds, UPDATE stock insufficient | Same transaction rolls back | No new reservation; stock/outbox unchanged | Not sent |
| INSERT outbox fails (JSON/constraint/DB unavailable) | Same transaction rolls back | No new business commit | Not sent |
| All three SQL operations succeed and commit | Durable PENDING intent | Reservation + stock + outbox present | May still be unsent |

**Crucial test practice:** asserting HTTP status or return values alone is insufficient. `SELECT` from **all three tables** over an independent connection/transaction after the service finishes to verify which rows actually committed.

### 5.5. Idempotency Keys and Outbox Event IDs Serve Different Roles

Two requests sharing `orderId`/payload can be deduplicated via a database `UNIQUE` constraint and return **the same `reservationId`** without creating two outbox rows. Meanwhile, when a publisher retries that reservation's event, it must resend with **the same `eventId`** rather than generating a new one.

If the application permits canceling a reservation and later re-reserving with the same `orderId`, the business contract must define whether idempotency keys may be reused. Never delete unique rows to “resolve conflicts” if older clients might still retry and double-apply.

## 6. The Publisher Is a State Machine Independent of Business Requests

### 6.1. Why Not Hold a Database Transaction Open While Sending to Kafka?

A poorly designed publisher:

~~~text
BEGIN PostgreSQL transaction
  SELECT outbox FOR UPDATE
  kafkaTemplate.send(...).get(timeout)
  UPDATE outbox status = PUBLISHED
COMMIT
~~~

If the broker stalls for seconds, the worker holds **row locks and DB connections** throughout the network wait. Scaling workers turns connection pools and lock contention into a bottleneck. Receiving Kafka ACK before DB commit still risks duplicates on crash/rollback.

A better polling design:

1. **Short claim transaction:** select a batch of rows, attach lease owner/deadline, commit.
2. **Publish outside the PostgreSQL transaction:** send to Kafka, wait for acknowledgment with a deadline.
3. **Short mark transaction:** update status only if lease/attempt still belongs to this worker.

This avoids holding row locks across network I/O. Splitting transactions is precisely why duplicates can occur in certain failure windows and must be tolerated.

### 6.2. Leases, Owners, and Attempt Numbers

Example row:

~~~text
event_id          = EVT-1
status            = IN_FLIGHT
lease_owner       = publisher-5
lease_until       = 2026-12-12T03:15:30Z
delivery_attempts = 2
~~~

Meanings:

- **`lease_owner`** identifies the worker instance/claim granted by the system.
- **`lease_until`** is the deadline after which another worker may reclaim the row.
- **`delivery_attempts`** increments on each claim and acts as a **claim-generation fencing check** in status `UPDATE`s.

If worker A holds a 30-second lease while Kafka send takes 40 seconds, worker B can reclaim the same event. Both A and B can end up sending to the broker. Conditional acknowledgment protects **the DB row state** from being overwritten by a stale owner, **not recalling the Kafka record A already sent**.

### 6.3. Row Lifecycle on Process Crash

| When process crashes | What DB sees | Action after restart | Risk |
|---|---|---|---|
| Before claim | `PENDING` | New worker claims | No lost intent |
| After claim commit, before send | `IN_FLIGHT`, valid lease | Reclaimed after lease expires | Delay until lease expiry |
| After send, before Kafka ACK | `IN_FLIGHT` | Reclaim and retry | Unknown whether broker received it |
| After Kafka ACK, before `markPublished` | `IN_FLIGHT` | Reclaim and retry | **Duplicate record** may occur |
| After `markPublished` commits | `PUBLISHED` | Not republished per policy | Consumer may not have processed yet |

Status **PUBLISHED** only means a publisher received broker acknowledgment per policy and updated the DB. It **does not prove consumers processed it**, or that all broker replicas survived every catastrophe. Choose appropriate **`acks`** and Kafka durability configuration.

## 7. Safely Claiming Multiple Outbox Rows with PostgreSQL

### 7.1. Why Not `SELECT` Then `UPDATE` Without Locking?

Broken pattern with two workers:

~~~text
Worker A: SELECT event WHERE status=PENDING → EVT-1
Worker B: SELECT event WHERE status=PENDING → EVT-1
Worker A: UPDATE EVT-1 status=IN_FLIGHT
Worker B: UPDATE EVT-1 status=IN_FLIGHT
Both workers immediately send the same event.
~~~

Coordinate claiming inside PostgreSQL. **`SELECT ... FOR UPDATE SKIP LOCKED`** lets multiple workers skip rows locked by concurrent transactions, yet **`SKIP LOCKED` does not guarantee strict FIFO** nor reclaim abandoned leases from dead workers by itself.

### 7.2. Claim SQL in a Short Transaction

~~~sql
WITH eligible AS (
    SELECT event_id
    FROM outbox_events
    WHERE
        (
            status = 'PENDING'
            AND next_attempt_at <= clock_timestamp()
        )
        OR (
            status = 'IN_FLIGHT'
            AND lease_until < clock_timestamp()
        )
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE outbox_events AS o
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_until =
        clock_timestamp() + (:lease_seconds * INTERVAL '1 second'),
    delivery_attempts = delivery_attempts + 1,
    updated_at = clock_timestamp()
FROM eligible
WHERE o.event_id = eligible.event_id
RETURNING
    o.event_id,
    o.tenant_id,
    o.aggregate_id,
    o.aggregate_version,
    o.event_type,
    o.payload::text AS payload_json,
    o.delivery_attempts;
~~~

This is PostgreSQL SQL using named parameters for **`NamedParameterJdbcTemplate`** or an equivalent framework; you cannot paste **`:batch_size`** raw into `psql` without binding values.

**Characteristics:**

- Claiming and updating happen in one SQL statement and one short DB transaction.
- Each active claimant holds row locks during selection; concurrent workers skip locked rows via `SKIP LOCKED`.
- Expired `IN_FLIGHT` rows can be reclaimed.
- **`delivery_attempts`** increments and returns for use in acknowledgment fencing.
- Timestamps come from **PostgreSQL `clock_timestamp()`**, reducing dependence on clock skew across workers.

**Limitation:** when multiple publishers claim concurrently, you cannot assume events for the same aggregate are sent **in exact version order**. `ORDER BY` only guides relative selection; it does not serialize per-aggregate dispatch across workers. Section 10 addresses ordering directly.

### 7.3. Marking `PUBLISHED` with Ownership Fencing

Mark success only after receiving a **successful Kafka send future acknowledgment**:

~~~sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = clock_timestamp(),
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = clock_timestamp()
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id
  AND delivery_attempts = :attempt;
~~~

If affected rows = **0**, the worker no longer owns a valid claim or the row changed state. Emit a **metric/log correlated by `eventId`**, and never report “sent+marked” when the DB row did not update. Even so, Kafka may have received the event, and a subsequent worker may resend it.

### 7.4. Marking Retryable Failures with Backoff

~~~sql
UPDATE outbox_events
SET status = 'PENDING',
    lease_owner = NULL,
    lease_until = NULL,
    next_attempt_at =
        clock_timestamp() + (:backoff_seconds * INTERVAL '1 second'),
    last_error_code = :safe_error_code,
    updated_at = clock_timestamp()
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :worker_id
  AND delivery_attempts = :attempt;
~~~

**`last_error_code`** should be a controlled short enum/code such as **`KAFKA_TIMEOUT`** or **`SERIALIZATION_ERROR`**, never raw exception text containing credentials, customer payloads, or internal hosts.

For permanent errors (unserializable payload, unsupported schema version), transition to **`DEAD`/quarantine** and alert instead of retrying endlessly. Replaying from `DEAD` requires review procedures, preserved `eventId`, and operator audits.

### 7.5. Leases and Timeouts Must Be Designed Together

If Kafka send timeout is **10 seconds** while the lease is only **2 seconds**, another worker can reclaim while the first is still waiting, increasing duplicate rates.

Sound design typically ensures:

- Lease comfortably exceeds send timeout, processing overhead, and jitter.
- Batch size/concurrency stay bounded by Kafka producer capacity.
- For very slow publishes, either use **lease renewal** (also fenced by owner/attempt) or shrink batch sizes/timeouts.
- Every network wait has a finite deadline; never block workers indefinitely.
- Crashes recover via DB-clock-based lease reclaim.

You cannot simply set a huge lease and call it safe: on a process crash, events wait the full lease before reclaim, inflating **outbox lag**.

## 8. Implementing `OutboxStore` with Spring JDBC

### 8.1. Record Representing a Claim

~~~java
import java.util.UUID;

record OutboxClaim(
    UUID eventId,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String payloadJson,
    int attempt
) {}
~~~

**`attempt`** comes from **`delivery_attempts`** returned by the claim SQL, not a JVM-local retry counter. Another worker reclaiming increments `attempt` while keeping the same **`eventId`**.

### 8.2. Repository for Claiming and Conditional Status Updates

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class OutboxStore {
    private final NamedParameterJdbcTemplate jdbc;

    OutboxStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<OutboxClaim> claimBatch(
            String workerId, int batchSize, int leaseSeconds) {
        if (batchSize < 1 || batchSize > 500 || leaseSeconds < 1) {
            throw new IllegalArgumentException(
                "Invalid claim parameters"
            );
        }

        return jdbc.query(
            """
            WITH eligible AS (
                SELECT event_id
                FROM outbox_events
                WHERE
                    (status = 'PENDING'
                     AND next_attempt_at <= clock_timestamp())
                    OR
                    (status = 'IN_FLIGHT'
                     AND lease_until < clock_timestamp())
                ORDER BY created_at, event_id
                FOR UPDATE SKIP LOCKED
                LIMIT :batchSize
            )
            UPDATE outbox_events AS o
            SET status = 'IN_FLIGHT',
                lease_owner = :workerId,
                lease_until = clock_timestamp()
                    + (:leaseSeconds * INTERVAL '1 second'),
                delivery_attempts = delivery_attempts + 1,
                updated_at = clock_timestamp()
            FROM eligible
            WHERE o.event_id = eligible.event_id
            RETURNING
                o.event_id,
                o.tenant_id,
                o.aggregate_id,
                o.aggregate_version,
                o.event_type,
                o.payload::text AS payload_json,
                o.delivery_attempts
            """,
            Map.of(
                "workerId", workerId,
                "batchSize", batchSize,
                "leaseSeconds", leaseSeconds
            ),
            (rs, row) -> new OutboxClaim(
                rs.getObject("event_id", java.util.UUID.class),
                rs.getString("tenant_id"),
                rs.getString("aggregate_id"),
                rs.getLong("aggregate_version"),
                rs.getString("event_type"),
                rs.getString("payload_json"),
                rs.getInt("delivery_attempts")
            )
        );
    }

    @Transactional
    public int markPublished(String workerId, OutboxClaim claim) {
        return jdbc.update(
            """
            UPDATE outbox_events
            SET status = 'PUBLISHED',
                published_at = clock_timestamp(),
                lease_owner = NULL,
                lease_until = NULL,
                updated_at = clock_timestamp()
            WHERE event_id = :id
              AND status = 'IN_FLIGHT'
              AND lease_owner = :workerId
              AND delivery_attempts = :attempt
            """,
            Map.of(
                "id", claim.eventId(),
                "workerId", workerId,
                "attempt", claim.attempt()
            )
        );
    }

    @Transactional
    public int scheduleRetry(
            String workerId,
            OutboxClaim claim,
            int backoffSeconds,
            String safeErrorCode) {
        if (backoffSeconds < 0) {
            throw new IllegalArgumentException(
                "backoffSeconds must not be negative"
            );
        }
        return jdbc.update(
            """
            UPDATE outbox_events
            SET status = 'PENDING',
                lease_owner = NULL,
                lease_until = NULL,
                next_attempt_at = clock_timestamp()
                    + (:backoffSeconds * INTERVAL '1 second'),
                last_error_code = :errorCode,
                updated_at = clock_timestamp()
            WHERE event_id = :id
              AND status = 'IN_FLIGHT'
              AND lease_owner = :workerId
              AND delivery_attempts = :attempt
            """,
            Map.of(
                "id", claim.eventId(),
                "workerId", workerId,
                "attempt", claim.attempt(),
                "backoffSeconds", backoffSeconds,
                "errorCode", safeErrorCode
            )
        );
    }
}
~~~

**Watch out with `@Transactional`:** these methods must be called via the **Spring-managed bean proxy** from a separate publisher bean. Never call **`this.claimBatch(...)`** internally expecting the annotation to open a fresh transaction.

**Why commit the claim before publishing?** **`claimBatch`**'s transaction ends as soon as the method returns to the publisher; Kafka sends run afterward outside any DB transaction. A poller optimizing throughput may publish claims concurrently, while still bounding concurrency and guarding per-aggregate order.

### 8.3. Returning 0 from `markPublished` Does Not Mean the Broker Missed It

If worker A's lease expired and worker B reclaimed with a higher attempt, A might receive a broker ACK and still get **`markPublished(A, oldAttempt) = 0`**. That merely means A **no longer owns the outbox row**. B will likely resend the event. Never “fix” this by removing attempt/owner guards so A can force-mark it, as that overwrites another worker's active state.

### 8.4. Retries, Backoff, and `DEAD`/Quarantine

A publisher needs explicit policies for:

- Transient Kafka timeouts/network unavailability: bounded **exponential backoff + jitter**.
- Broker config errors, missing topics, permission denied: alert; operator intervention may be required rather than infinite retries.
- Invalid payload/schema: never mutate the event arbitrarily into new data; route to **`DEAD`/quarantine** with audits once retries exhaust.
- Kafka ACK succeeded yet PostgreSQL update fails: row stays `IN_FLIGHT`; let lease reclaim handle it and accept potential duplicates.

**`scheduleRetry`** above illustrates the retryable path; production code needs **transient/permanent** classification, attempt caps, `DEAD` status transitions, and alerts. Never persist **`exception.toString()`** if it can leak payloads, PII, or secrets.

## 9. Kafka Publisher: Sending Outside Transactions and Awaiting Acknowledgments

### 9.1. Producer Settings Aligned with Durability Goals

Illustrative Spring Kafka configuration:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 10000
        request.timeout.ms: 5000
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
~~~

These timeouts are examples; **always verify compatibility across `delivery.timeout`, `request.timeout`, `linger`, retries, lease duration, and broker configuration**. Kafka enforces cross-property constraints depending on client/broker versions. **`acks=all`** with proper replication/`min.insync.replicas` improves durability, yet does not eliminate end-to-end duplicates if DB status updates fail.

**Idempotent producer** helps Kafka reduce duplicates from **internal producer retries** within a producer session/partition. It **does not** equate a retry in a restarted process to the same Kafka producer sequence; consumers still need deduplication by **`eventId`**.

### 9.2. `OutboxPublisher` Using a Real `KafkaTemplate`

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OutboxPublisher {
    static final String TOPIC = "inventory.events.v1";

    private final OutboxStore store;
    private final KafkaTemplate<String, String> kafka;
    private final String workerId =
        "publisher-" + UUID.randomUUID();

    OutboxPublisher(
            OutboxStore store,
            KafkaTemplate<String, String> kafka) {
        this.store = store;
        this.kafka = kafka;
    }

    public int publishBatch() {
        // Each claim transaction committed before this publish loop.
        var batch = store.claimBatch(workerId, 4, 60);
        int acknowledged = 0;

        for (OutboxClaim claim : batch) {
            boolean published = publishOne(claim);
            if (published) {
                acknowledged++;
            }
        }
        return acknowledged;
    }

    private boolean publishOne(OutboxClaim claim) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>(
                TOPIC,
                claim.aggregateId(),
                claim.payloadJson()
            );
        record.headers().add(
            "event-id",
            claim.eventId().toString()
                .getBytes(StandardCharsets.UTF_8)
        );
        record.headers().add(
            "event-type",
            claim.eventType()
                .getBytes(StandardCharsets.UTF_8)
        );

        try {
            // Bounded blocking ONLY on dedicated worker threads;
            // never on Netty event loops or HTTP handlers.
            kafka.send(record).get(8, TimeUnit.SECONDS);

            int changed = store.markPublished(workerId, claim);
            return changed == 1;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            tryScheduleRetry(claim, "PUBLISH_INTERRUPTED");
            return false;

        } catch (ExecutionException | TimeoutException error) {
            tryScheduleRetry(claim, "KAFKA_SEND_FAILED");
            return false;

        } catch (RuntimeException error) {
            // May fail in Kafka send OR DB markPublished.
            // If DB is unavailable, retry update may also fail.
            tryScheduleRetry(claim, "OUTBOX_PUBLISH_FAILED");
            return false;
        }
    }

    private void tryScheduleRetry(
            OutboxClaim claim, String safeCode) {
        try {
            int seconds = Math.min(
                60, Math.max(1, claim.attempt() * 2)
            );
            store.scheduleRetry(
                workerId, claim, seconds, safeCode
            );
        } catch (RuntimeException storeUnavailable) {
            // Needs metric/alert/redacted log in production.
            // Lease expiry enables reclaim once DB recovers.
        }
    }
}
~~~

**This is a minimal publisher with clear boundaries**, not a complete production implementation:

- **`publishBatch`** runs on demand. Periodic execution requires **`@Scheduled`** or a managed scheduler with backpressure and leader/worker policies if needed.
- **`KafkaTemplate.send`** returns a future in Spring Kafka 3.x. **`get(8, TimeUnit.SECONDS)`** awaits acknowledgment with a deadline **outside** any JDBC transaction.
- **`markPublished`** runs only after future completion; DB mark failures can still lead to duplicates.
- Worker ID is generated per instance; claim attempt + `workerId` provide DB fencing.
- Production must add **structured metrics/logs**, dead-letter policies, header/schema validation, retry jitter, and graceful shutdown.
- Because a batch claims multiple rows and sends sequentially, items late in the batch can outlive the lease before their turn. Size **batch size × worst-case send time** within the lease, or renew leases / parallelize carefully. Using batch 4, 8s max send per event, and a 60s lease provides illustrative headroom; under real load, still measure DB latency, GC, producer retries, and concurrency and align timeouts.

### 9.3. Configuring the Scheduler to Stay Off in Certain Integration Tests

To drive tests deterministically, decouple the scheduler:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.outbox.scheduler-enabled",
    havingValue = "true"
)
class ScheduledOutboxJob {
    private final OutboxPublisher publisher;

    ScheduledOutboxJob(OutboxPublisher publisher) {
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 500)
    void tick() {
        publisher.publishBatch();
    }
}
~~~

The application requires **`@EnableScheduling`** in appropriate config when enabled. In JUnit integration tests, set **`app.outbox.scheduler-enabled=false`** so tests invoke **`publishBatch()`** at exact moments. In production, ensure the config turns the job on; never ship a publisher whose scheduler never runs.

### 9.4. What Is a Kafka ACK Confirming?

In the producer model:

~~~text
Inventory DB commits
  → outbox PENDING
  → Kafka broker writes record per acks policy
  → producer future completes successfully
  → DB updates status=PUBLISHED
  → consumer reads record
  → consumer DB COMMIT
  → Kafka offset acked/committed per policy
~~~

**Producer future success** does not equal **consumer DB commit**. Knowing the Order Service processed the event requires a separate signal such as an inbox row, projection state, business callback/ack, or a status contract.

### 9.5. Polling Intervals and Latency

Polling every 500 ms means an event can wait nearly a full cycle before being claimed; under load, queueing, broker latency, and consumer lag add further delay. **Polling interval is not end-to-end SLA.** Measure:

- Time from DB commit to claim.
- Claim to Kafka ACK.
- Kafka ACK to outbox `markPublished`.
- Kafka append to consumer commit.
- Total time from business commit to downstream business projection.

Seeing a Kafka record in 2 seconds in a test **does not prove** 99.9% of production events arrive within 2 seconds. That is functional/latency behavior in the test topology, not a performance SLA.

## 10. Event Ordering and Aggregate Versions

### 10.1. PostgreSQL Updates Order Versions

When updating the same stock row, the SQL:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity
RETURNING available, version;
~~~

returns the **new version**. Two transactions updating the same row are serialized by PostgreSQL locking/isolation; committed updates sequentially yield version 8, then version 9.

With both outbox inserts in the same transactions as those updates, the database holds rows for versions 8 and 9 respectively.

### 10.2. Multiple Pollers Can Still Send Version 9 Before Version 8

~~~text
T1: Worker A claims EVT-v8, Kafka stalls
T2: Worker B claims EVT-v9, Kafka fast
T3: Kafka appends EVT-v9
T4: Kafka appends EVT-v8
~~~

Despite sharing a Kafka key, the broker appends records in **actual send order**, never sorting by **`aggregateVersion`**. If the consumer applies v8's **`available=3`** after v9's **`available=1`**, the projection regresses.

**`FOR UPDATE SKIP LOCKED`** does not enforce per-aggregate ordering when multiple rows of one aggregate can be claimed concurrently.

### 10.3. Three Strategies Depending on Domain Needs

| Approach | Best suited for | Limitations |
|---|---|---|
| **Per-aggregate ordered dispatch** | Consumers handling delta events requiring strict sequence | Must prevent concurrent workers overlapping on one aggregate; can limit throughput |
| **Consumer version-aware projection** | Events carrying absolute snapshots (available/version), letting stale updates be dropped | Insufficient if events carry non-commutative effects or cannot skip intermediate events |
| **CDC from DB commit log** | Streaming changes in DB commit order | Connector/partitioning/SMT/consumer topology still governs end-to-end order |

For projections storing **absolute values** and versions:

~~~sql
INSERT INTO stock_projection(
    tenant_id, sku, available, version
)
VALUES (:tenant_id, :sku, :available, :version)
ON CONFLICT (tenant_id, sku)
DO UPDATE
SET available = EXCLUDED.available,
    version = EXCLUDED.version
WHERE stock_projection.version < EXCLUDED.version;
~~~

If the projection holds version 9, version 8 **will not overwrite** it. However, if the event means **“decrease available by 2 units”** instead of a snapshot, skipping version 8 loses a side effect; enforce **completeness and ordering** or design commutative/idempotent operations.

### 10.4. Keys, Partitions, and Rebalancing

In multi-partition Kafka topics, a stable aggregate key routes records with the same key to one partition at a given time per partitioner. Still:

- Changing partition counts remaps keys to different partitions for future records.
- Concurrent publishers or retries can append records out of business order.
- Consumers dispatching to async thread pools can commit out of order despite reading from one partition.
- Replays after topic delete/recreate or multi-topic splits alter assumptions.

If ordering is a **hard business invariant**, model keys/partitions, publisher serialization, and consumer application ordering explicitly, and test with concurrent workers and rebalances.

## 11. Consumer Inbox: Deduplicating Events in the Target Database Transaction

### 11.1. Why Producer-Side Deduplication Is Never Enough

An outbox event can arrive in Kafka twice:

~~~text
Publisher → Kafka send EVT-100
Kafka ACK succeeds
Publisher crashes before markPublished
Outbox EVT-100 stays IN_FLIGHT
Another worker reclaims and resends EVT-100
Kafka contains two records with the same eventId
~~~

The consumer must recognize **same `eventId` = same business event**, never issuing two order updates, two emails, or double increments/decrements. Kafka consumer groups/offsets and producer idempotence cannot protect transactions in a separate database.

### 11.2. Inbox and Projection Tables

In the **consumer** database (e.g., Order Projection Service), create:

~~~sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE stock_projection (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);
~~~

**`consumer_name`** should independently identify each consumer with distinct side effects. If two services/processors apply the same event, never share an unscoped inbox key that causes the second processor to skip it.

In production, **`consumer_inbox`** and **`stock_projection`** typically live in the consumer's own database. So that the integration tests in sections 14 and 16 can share one Testcontainers database for clarity, **test migrations must also create these two consumer tables** alongside the three source tables; this is an intentional topology simplification, not a requirement that source and consumer share one DB.

### 11.3. Consumer Processing Inbox and Projection in One Transaction

~~~java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockProjectionHandler {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    StockProjectionHandler(
            JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public void apply(String eventJson) {
        JsonNode event;
        try {
            event = json.readTree(eventJson);
        } catch (Exception ex) {
            throw new IllegalArgumentException(
                "Unsupported event JSON", ex
            );
        }

        if (!"inventory.reservation.confirmed".equals(
                event.path("eventType").asText()
            )) {
            throw new IllegalArgumentException(
                "Unsupported event type"
            );
        }
        if (event.path("schemaVersion").asInt() != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema version"
            );
        }

        UUID eventId = UUID.fromString(
            event.path("eventId").asText()
        );
        String tenantId = event.path("tenantId").asText();
        String sku = event.path("data").path("sku").asText();
        long version = event.path("aggregateVersion").asLong();
        int remaining =
            event.path("data").path("remaining").asInt();

        // In production: add schema validation,
        // topic/producer/tenant trust verification, and domain constraints.
        int inserted = jdbc.update(
            """
            INSERT INTO consumer_inbox(consumer_name, event_id)
            VALUES ('stock-projection', ?)
            ON CONFLICT DO NOTHING
            """,
            eventId
        );
        if (inserted == 0) {
            return; // Replay of same eventId: apply no side effect.
        }

        jdbc.update(
            """
            INSERT INTO stock_projection(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT (tenant_id, sku)
            DO UPDATE
            SET available = EXCLUDED.available,
                version = EXCLUDED.version
            WHERE stock_projection.version < EXCLUDED.version
            """,
            tenantId, sku, remaining, version
        );
        // If projection update fails, inbox INSERT rolls back too.
    }
}
~~~

**Two distinct layers of protection:**

1. **Inbox `PRIMARY KEY (consumer_name, event_id)`:** the same `eventId` never applies twice.
2. **Projection upsert `WHERE` version increases:** an older event with a **different `eventId`** but lower `aggregateVersion` never overwrites a newer snapshot.

Here, the projection is an **absolute snapshot** of remaining stock. If the consumer also sends emails, calls external APIs, or triggers irreversible side effects, DB inbox/transactions **cannot guarantee** external side effects occur once. Consumer-side outboxes, remote API idempotency keys, or compensating workflows may be needed.

### 11.4. Wiring the Kafka Listener and Offset Acknowledgment

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class StockProjectionListener {
    private final StockProjectionHandler handler;

    StockProjectionListener(StockProjectionHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "inventory.events.v1",
        groupId = "stock-projection"
    )
    public void onEvent(ConsumerRecord<String, String> record) {
        handler.apply(record.value());
        // Returns successfully only after @Transactional handler completes.
        // Container acknowledgment policy must be configured accordingly.
    }
}
~~~

**Required ordering:** consumers must not mark offsets complete before **handler DB commit**. If the offset commits before the DB write completes and the process crashes, the record may never be reprocessed. If the DB commits and the process crashes before offset commit, the record may be redelivered; **`consumer_inbox`** safely ignores the duplicate.

In Spring Kafka, default ack modes, manual acknowledgments, error handlers/retries/DLTs, and transaction settings vary by container config. **Tests must verify actual listener container behavior in the project**, never treating a method comment as proof offsets commit at the right instant.

### 11.5. Consumer DLQ Differs from Producer `DEAD`

A record already **`PUBLISHED`** successfully whose **`schemaVersion`** a consumer does not understand may be routed to a consumer Kafka DLT or quarantine. That **does not** mean the producer outbox should revert to **`PENDING`** and keep resending it.

Two places have separate failure policies:

| Location | Example failure | Status/handling |
|---|---|---|
| Publisher | Cannot send to Kafka | Outbox retry/backoff/DEAD |
| Kafka broker | Topic/ACL/replication error | Producer future fails/times out |
| Consumer | Unsupported payload schema | Consumer retry/DLT/alert |
| Consumer DB | Transaction rolls back | No inbox/offset commit; retry per policy |
| External API inside consumer | Ambiguous response | Remote idempotency/outbox or Saga logic |

Never use a single **`"event processed = true"`** flag to conclude producer, broker, consumer, and business projection have all completed.

## 12. CDC/Debezium: An Alternative Path from Outbox to Broker

### 12.1. How Polling Publishers Differ from CDC

A **polling publisher** is a Java worker actively `SELECT`ing `PENDING` rows, sending to Kafka, and updating statuses. **Change Data Capture** uses a connector such as Debezium reading the database's **transaction log/WAL**, transforming committed DB changes into events.

~~~mermaid
flowchart TD
    A[Business transaction] --> B[(PostgreSQL outbox INSERT)]
    B --> C{Publication strategy}
    C -->|Polling| P[Worker SELECT/claim/send]
    C -->|CDC| W[PostgreSQL WAL / logical decoding]
    W --> D[Debezium connector]
    P --> K[(Kafka)]
    D --> SMT[Outbox Event Router / transform]
    SMT --> K
    K --> CON[Idempotent consumers]
~~~

A Debezium outbox event router typically uses an **outbox table designed for immutable INSERTs** carrying ID, aggregate type/key, event type, and payload per SMT config. It does not necessarily keep **`status`/`lease`/`published_at`** like the polling table in section 4.

### 12.2. Tradeoffs

| Criterion | Polling publisher | CDC/Debezium |
|---|---|---|
| DB dependency | JDBC queries and row locks | WAL/logical replication, slot/connector |
| Operational footprint | App worker/scheduler | Debezium/Connect or embedded engine |
| Order signals | Selection/claim order; must guard per aggregate manually | DB change log/commit order as source; routing/consumer still need guards |
| Crash recovery | Lease reclaim / re-poll | Connector resumes from offset/checkpoint |
| Row cleanup | Status/retention logic | Retention/cleanup interacts with snapshots/WAL and connector |
| Key risks | DB polling load, leases/duplicates | Replication slot/WAL growth, connector lag, snapshots, offset state |
| Required tests | JDBC + broker + worker | PostgreSQL WAL + connector + Kafka + SMT |

Never claim CDC automatically provides end-to-end exactly-once. Connectors can replay records upon restarts, task rebalances, or when offset checkpoints trail deliveries. Consumers must still be idempotent.

### 12.3. CDC Configuration Details to Understand Before Deployment

For PostgreSQL:

- Logical replication/WAL settings, publications, replication slots, and connector user permissions.
- Connector offset storage and restart/recovery procedures.
- Snapshot policy when a connector initializes or loses offsets.
- Outbox table routing/transform schema, key, `eventId`, and payload.
- Outbox schema migrations; will the connector/SMT pick up new fields?
- Table retention and cleanup: when can rows be deleted without losing events before the connector catches up?
- Monitoring **replication slot lag / WAL disk growth** if the connector stops running.

These are **different operational concerns** from polling leases/statuses. Never run **both a polling sender and a CDC sender on the same outbox inserts** without an explicit strategy: two pipelines would emit duplicate events.

### 12.4. Dedicated Integration Test Evidence for CDC

A test that only runs:

~~~text
BEGIN → INSERT outbox → COMMIT
SELECT outbox → row exists
~~~

**does not prove Debezium read the WAL or routed the event to Kafka.** For CDC, suites require:

1. A PostgreSQL test instance with logical replication enabled for the target version.
2. Connector/SMT with real configuration.
3. Kafka broker/test topic.
4. Writing outbox rows in a committed transaction.
5. Bounded polling of the topic asserting **`eventId`/key/payload**.
6. Rolling back another transaction and asserting **no event corresponds to the rollback** within the controlled observation scope.
7. Restarting/recreating the connector per scenario to test replays/offsets and consumer dedup.

**Not seeing a record on a Kafka topic for 2 seconds is insufficient to prove “never published”** if the connector is lagging. Negative asynchronous tests need a signal confirming the connector caught up to the WAL/offset watermark, or controlled execution with clear evidence rather than sleeping and hoping nothing shows up.

### 12.5. What If the Broker Is RabbitMQ or Another Messaging System?

Transactional outbox does not depend solely on Kafka: **business transaction + outbox insert** remains unchanged. Yet publication/ack must use the **real broker's mechanisms**:

- With **RabbitMQ**, publishers must handle **publisher confirms**, mandatory publishing/returned messages on unroutable keys, exchange/queue bindings, and consumer acknowledgments. **Publisher confirm** still does not mean a business consumer committed its DB.
- With **managed queues** such as Amazon SQS, account for send acknowledgments, visibility timeouts, redelivery, queue-type deduplication windows, and consumer delete/ack semantics.
- With Kafka, producer futures/acks, partition keys, offsets, consumer groups, and transactional/idempotent producers have their own scope.

Never copy **`KafkaTemplate.send(...).get(...)`** or Kafka partition-ordering claims verbatim onto RabbitMQ/SQS. Preserve the core invariant: **never mark outbox sent before an appropriate broker publish confirmation**, accept ambiguous outcomes/duplicates, and enforce consumer idempotency.

## 13. End-to-End Failure Windows Matrix

| Fault location | Business DB | Outbox DB | Kafka | Consumer DB | Expected recovery |
|---|---|---|---|---|---|
| Error before business COMMIT | Rolled back | Rolled back | Not sent | Unchanged | Client fixes request / retries per contract |
| COMMIT succeeds, publisher hasn't run | Committed | `PENDING` | Absent | Unchanged | Subsequent worker run sends it |
| Publisher claims then crashes before send | Committed | `IN_FLIGHT` lease | Absent | Unchanged | Reclaimed after lease expiry |
| Send timeout, broker did not receive | Committed | Retryable | Absent | Unchanged | Resent with same `eventId` |
| Send timeout yet broker received | Committed | Retryable | May exist | May be processed | Resent; consumer deduplicates |
| Broker ACK, DB `markPublished` fails | Committed | `IN_FLIGHT`/retryable | Present | May be processed | Resent; deduplicated |
| DB `markPublished` succeeds | Committed | `PUBLISHED` | ACKed | May still be unprocessed | Consumer catches up |
| Consumer DB commits, offset uncommitted | Committed | `PUBLISHED` | Record present | Applied once | Redelivery → inbox skips |
| Consumer writes inbox then projection fails | Committed | `PUBLISHED` | Record present | Entire tx rolls back | Retry reprocesses cleanly |
| Event version 8 arrives after version 9 | Committed | `PUBLISHED` | Both present | Already at v9 | Watermark blocks v8 overwrite |
| Consumer DLQ due to invalid schema | Committed | `PUBLISHED` | Record present | Not applied | Operator fixes schema / audited replay |

**Read the matrix boundary by boundary:** one component marking “success” never implies every other component finished. Sound testing **injects faults immediately before and after each commit/ack boundary** and reads real state from every involved component.

## 14. JUnit + Spring TestContext + PostgreSQL Testcontainers: Proving Atomicity

### 14.1. Scope of the DB Integration Test

The first test suite **disables the outbox scheduler** and **needs no Kafka broker**. It requires:

- A real Spring Boot application context.
- Flyway/Liquibase migrations creating the three source tables in section 4; to run the inbox test in section 16 inside the same class, the test schema also needs the two consumer tables from section 11.
- Real **`ReservationCommandService`**, without mocking JDBC/repositories.
- **`PostgreSQLContainer`** and dynamic datasource properties.
- **`JdbcTemplate`** reading state after the service returns/throws.
- Isolated fixtures per test method and controlled cleanup.

The goal is proving **business writes and outbox intent commit/roll back together**, not Kafka delivery. Passing DB tests alone never entitles claiming the publisher connects to Kafka.

### 14.2. Full DB Integration Test

~~~java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(properties = {
    "app.outbox.scheduler-enabled=false",
    "spring.kafka.listener.auto-startup=false",
    "spring.kafka.admin.auto-create=false"
})
class ReservationOutboxDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired ReservationCommandService commands;
    @Autowired JdbcTemplate jdbc;
    @Autowired OutboxStore outbox;

    private final String token = UUID.randomUUID().toString();
    private final String tenant = "tenant-it-" + token;
    private final String sku = "SKU-IT-" + token;
    private final String order = "ORD-IT-" + token;

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            """
            DELETE FROM consumer_inbox
            WHERE event_id IN (
                SELECT event_id FROM outbox_events
                WHERE tenant_id = ?
            )
            """,
            tenant
        );
        jdbc.update(
            "DELETE FROM stock_projection WHERE tenant_id = ?",
            tenant
        );
        // Only rows created by this test, respecting FK ownership order.
        jdbc.update(
            "DELETE FROM outbox_events WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    private long stockVersion() {
        return jdbc.queryForObject(
            """
            SELECT version FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE tenant_id = ?",
            Integer.class, tenant
        );
    }

    private int outboxCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE tenant_id = ?",
            Integer.class, tenant
        );
    }

    @Test
    void successfulCommandAtomicallyCreatesBusinessAndOutboxRows() {
        ReservationReceipt receipt = commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );

        assertEquals("RESERVED", receipt.status());
        assertEquals(1, available());
        assertEquals(1, stockVersion());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());

        String status = jdbc.queryForObject(
            """
            SELECT status FROM outbox_events
            WHERE tenant_id = ?
            """,
            String.class, tenant
        );
        assertEquals("PENDING", status);

        String payload = jdbc.queryForObject(
            """
            SELECT payload::text FROM outbox_events
            WHERE tenant_id = ?
            """,
            String.class, tenant
        );
        assertTrue(payload.contains(receipt.reservationId().toString()));
        assertTrue(payload.contains(order));
        assertTrue(payload.contains("\"aggregateVersion\": 1")
            || payload.contains("\"aggregateVersion\":1"));
    }

    @Test
    void outOfStockRollsBackReservationAndOutbox() {
        assertThrows(
            OutOfStockException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 4)
            )
        );

        assertEquals(3, available());
        assertEquals(0, stockVersion());
        assertEquals(0, reservationCount());
        assertEquals(0, outboxCount());
    }

    @Test
    void invalidQuantityDoesNotCreateIntent() {
        assertThrows(
            IllegalArgumentException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 0)
            )
        );
        assertEquals(3, available());
        assertEquals(0, reservationCount());
        assertEquals(0, outboxCount());
    }

    @Test
    void retrySameCommandDoesNotCreateSecondEvent() {
        ReserveCommand command =
            new ReserveCommand(tenant, order, sku, 2);

        ReservationReceipt first = commands.reserve(command);
        UUID eventId = jdbc.queryForObject(
            "SELECT event_id FROM outbox_events WHERE tenant_id = ?",
            UUID.class, tenant
        );
        ReservationReceipt second = commands.reserve(command);

        assertEquals(
            first.reservationId(), second.reservationId()
        );
        assertEquals(
            eventId,
            jdbc.queryForObject(
                """
                SELECT event_id FROM outbox_events
                WHERE tenant_id = ?
                """,
                UUID.class, tenant
            )
        );
        assertEquals(1, available());
        assertEquals(1, stockVersion());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    }

    @Test
    void sameKeyWithDifferentPayloadIsRejected() {
        commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );

        assertThrows(
            IdempotencyConflictException.class,
            () -> commands.reserve(
                new ReserveCommand(tenant, order, sku, 1)
            )
        );

        assertEquals(1, available());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    }

    @Test
    void claimHasOwnershipAndAttemptFencing() {
        commands.reserve(
            new ReserveCommand(tenant, order, sku, 1)
        );

        OutboxClaim first = outbox
            .claimBatch("publisher-A", 1, 30)
            .get(0);

        assertEquals(1, first.attempt());
        assertTrue(
            outbox.claimBatch("publisher-B", 1, 30).isEmpty()
        );

        // Simulate A dying / lease expiring deterministically
        // without sleeping 30 seconds in CI.
        jdbc.update(
            """
            UPDATE outbox_events
            SET lease_until =
                clock_timestamp() - INTERVAL '1 second'
            WHERE event_id = ?
            """,
            first.eventId()
        );

        OutboxClaim second = outbox
            .claimBatch("publisher-B", 1, 30)
            .get(0);

        assertEquals(first.eventId(), second.eventId());
        assertEquals(2, second.attempt());
        assertEquals(
            0, outbox.markPublished("publisher-A", first)
        );
        assertEquals(
            1, outbox.markPublished("publisher-B", second)
        );

        String persisted = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, first.eventId()
        );
        assertEquals("PUBLISHED", persisted);
    }
}
~~~

### 14.3. What the Tests Prove and Do Not Prove

**`successfulCommand...`** proves PostgreSQL commits reservation, stock, and outbox **together at the DB level**. **`outOfStock...`** proves all three changes roll back.

**`retrySameCommand...`** proves business-key idempotency **does not create a second outbox row**. **`claimHasOwnership...`** tests outbox leases/reclaims and attempt fencing **without a Kafka broker**: the test calling **`markPublished`** directly checks only the SQL update, **not** broker acknowledgment.

**Do not put `@Transactional` on JUnit test methods** in this suite. If a test-managed transaction auto-rolls back after the method, a `SELECT` inside that same transaction sees uncommitted writes and conflates **flushing** with **durable commits**.

### 14.4. Testing Two Concurrent Requests

An additional test method uses two Java worker threads calling the service bean:

~~~java
@Test
void twoCommandsForLastUnitCannotBothCommit()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock SET available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch begin = new CountDownLatch(1);

    Callable<Boolean> taskA = () ->
        attemptReserve(ready, begin, "ORD-A-" + token);
    Callable<Boolean> taskB = () ->
        attemptReserve(ready, begin, "ORD-B-" + token);

    try {
        Future<Boolean> a = pool.submit(taskA);
        Future<Boolean> b = pool.submit(taskB);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        begin.countDown();

        int successes = (a.get(15, TimeUnit.SECONDS) ? 1 : 0)
            + (b.get(15, TimeUnit.SECONDS) ? 1 : 0);

        assertEquals(1, successes);
        assertEquals(0, available());
        assertEquals(1, reservationCount());
        assertEquals(1, outboxCount());
    } finally {
        begin.countDown();
        pool.shutdownNow();
    }
}

private boolean attemptReserve(
        CountDownLatch ready,
        CountDownLatch begin,
        String chosenOrder) throws Exception {
    ready.countDown();
    if (!begin.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Barrier timed out");
    }
    try {
        commands.reserve(
            new ReserveCommand(tenant, chosenOrder, sku, 1)
        );
        return true;
    } catch (OutOfStockException expected) {
        return false;
    }
}
~~~

This is an **additional method and helper** inside **`ReservationOutboxDatabaseIT`**, reusing existing imports. Both tasks start nearly concurrently, though a barrier before method invocation **does not force the two transactions to overlap right at the SQL `UPDATE`**. To force a specific interleaving, add a test hook at the exact transaction/lock boundary with safe timeouts and `finally` cleanup.

When a test times out, never delete fixtures while background workers may still commit. Ensure tasks have stopped or destroy the exclusive test environment so the next method does not suffer false positives.

### 14.5. Do Not Confuse Outbox Atomicity with Full Distributed Workflow Atomicity

The DB test above proves:

~~~text
Inventory PostgreSQL:
  stock + reservation + outbox
  COMMIT/ROLLBACK together
~~~

It **does not** prove:

~~~text
Inventory PostgreSQL + Kafka broker + Order PostgreSQL
  share one distributed COMMIT
~~~

To measure end-to-end, add a real Kafka broker/consumer and verify the consumer DB state. The following sections do so tier by tier without collapsing all statuses into one assertion.

## 15. Kafka Testcontainers: Proving the Publisher Actually Delivers Events

### 15.1. Scope and Dependencies

At this tier, tests use:

- PostgreSQL Testcontainers holding **business tables/outbox** and real migrations.
- Kafka Testcontainers running a **real broker**, never mocking `KafkaTemplate`.
- Spring Boot context with real **`KafkaTemplate`**, **`OutboxStore`**, and **`OutboxPublisher`**.
- Outbox scheduler **disabled** so tests control exact send timing.
- A **test `KafkaConsumer`** reading the topic and checking `eventId`, key, and payload.

In current Testcontainers releases, you can use module **`org.testcontainers.kafka.KafkaContainer`** with a compatible **`apache/kafka`** image. Older Testcontainers versions differ in package/constructor names; pick versions from your project BOM and verify image support. No single `KafkaContainer` package fits every Testcontainers major version.

### 15.2. Kafka Topic Setup in the Application

With the fixed topic name in the illustrative publisher:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InventoryKafkaTopicConfig {
    @Bean
    NewTopic inventoryEventsTopic() {
        return new NewTopic(
            OutboxPublisher.TOPIC,
            1,
            (short) 1
        );
    }
}
~~~

In a single-broker **standalone test Kafka**, replication factor = 1 is reasonable. **Never** take this as production durability guidance: production generally requires replication, `min.insync.replicas`, ACLs, and dedicated topic/broker management. If your organization provisions topics externally, do not necessarily let the app auto-create them; have tests create topics the matching way.

### 15.3. JUnit Test from DB Outbox to Kafka Record

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(properties = {
    "app.outbox.scheduler-enabled=false",
    "spring.kafka.listener.auto-startup=false"
})
class OutboxKafkaPublisherIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
        );

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired ReservationCommandService commands;
    @Autowired OutboxPublisher publisher;
    @Autowired JdbcTemplate jdbc;

    private final String token = UUID.randomUUID().toString();
    private final String tenant = "TENANT-KAFKA-" + token;
    private final String sku = "SKU-KAFKA-" + token;
    private final String order = "ORD-KAFKA-" + token;

    @BeforeEach
    void seed() {
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            )
            VALUES (?, ?, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanup() {
        jdbc.update(
            "DELETE FROM outbox_events WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    private KafkaConsumer<String, String> newObserver() {
        Map<String, Object> props = new HashMap<>();
        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "observer-" + UUID.randomUUID()
        );
        props.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );
        props.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        return new KafkaConsumer<>(props);
    }

    private ConsumerRecord<String, String> pollForEvent(
            KafkaConsumer<String, String> consumer,
            UUID expectedEventId) {

        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);
        while (System.nanoTime() < deadline) {
            ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(250));

            for (ConsumerRecord<String, String> record : records) {
                var header = record.headers()
                    .lastHeader("event-id");
                if (header != null && expectedEventId.toString()
                        .equals(new String(
                            header.value(),
                            StandardCharsets.UTF_8
                        ))) {
                    return record;
                }
            }
        }
        throw new AssertionError(
            "Kafka did not deliver expected eventId"
        );
    }

    @Test
    void publisherMovesCommittedOutboxRowToRealKafka() {
        ReservationReceipt receipt = commands.reserve(
            new ReserveCommand(tenant, order, sku, 2)
        );
        UUID eventId = jdbc.queryForObject(
            "SELECT event_id FROM outbox_events WHERE tenant_id = ?",
            UUID.class, tenant
        );

        String before = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, eventId
        );
        assertEquals("PENDING", before);

        try (KafkaConsumer<String, String> observer = newObserver()) {
            observer.subscribe(List.of(OutboxPublisher.TOPIC));

            int published = publisher.publishBatch();
            assertEquals(1, published);

            ConsumerRecord<String, String> record =
                pollForEvent(observer, eventId);

            assertEquals(
                tenant + ":" + sku,
                record.key()
            );
            assertTrue(
                record.value().contains(
                    receipt.reservationId().toString()
                )
            );
            assertTrue(
                record.value().contains(eventId.toString())
            );
        }

        String after = jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, eventId
        );
        assertEquals("PUBLISHED", after);
        assertEquals(
            1,
            jdbc.queryForObject(
                """
                SELECT count(*) FROM reservations
                WHERE tenant_id = ? AND order_id = ?
                """,
                Integer.class, tenant, order
            )
        );
    }
}
~~~

### 15.4. What the Kafka Test Proves

This test exercises the path:

~~~text
ReservationCommandService → PostgreSQL COMMIT
PostgreSQL outbox row PENDING
OutboxPublisher claim/send
Real Kafka broker receives record
Publisher marks PUBLISHED after send future succeeds
~~~

Assertions verify:

- The broker topic receives the record with the **exact `eventId`** from the DB.
- The key uses the aggregate ID matching tenant + SKU.
- Payload carries the expected `reservationId` and `eventId`.
- Outbox status transitions **`PENDING → PUBLISHED`** after Kafka acknowledgment.
- Business reservation persists after publication.

**Out of scope:** an automatic production consumer reading the event, consumer DB commit, Kafka failover, multi-broker replication factors, and crashes in every window. The test uses an **observer `KafkaConsumer`** to verify broker delivery rather than treating the observer as the real Order Service.

### 15.5. Ensuring Topic Readiness and Independent Fixtures

The example uses a **`NewTopic` bean** so Spring `KafkaAdmin` creates the topic on context startup. If your project omits `KafkaAdmin` or provisions topics externally, create topics via **`AdminClient`** and await `createTopics` completion before invoking the publisher.

Kafka Testcontainers isolates the broker externally, yet a fixed topic name can still hold events from **earlier test methods** in the same class. The observer uses a fresh `groupId`/`earliest` and **filters by exact `eventId`**, never blindly grabbing “the first record on the topic.”

If a suite runs multiple classes with separate Kafka containers while Spring TestContext cache reuses an older context, producers can point at a stopped broker. Keep **context/container lifecycles** and dynamic properties synchronized.

### 15.6. Testing That No Event Is Emitted When the Business Transaction Rolls Back

The DB test in section 14 proved rollback creates no outbox row. Extending to Kafka:

1. Generate a **unique `eventId`/command ID** for the failing scenario.
2. Execute a reservation exceeding stock and assert rollback.
3. Trigger the publisher.
4. Confirm no record carrying that `eventId`/command ID exists in the controlled topology.

**Be careful:** not seeing a record within 500 ms does not prove an async system will **never** emit one. With a polling publisher **triggered manually by the test and scheduler disabled**, you can prove the batch had no row to send and the `eventId` does not exist in the DB. With automatic Kafka/CDC, use explicit progress/checkpoint signals instead of arbitrary sleeps.

## 16. Failure Injection: ACK Then Crash, Leases, and Duplicate Events

### 16.1. Simulating Crash After Broker ACK Before DB `markPublished`

This is the most important failure window for understanding **at-least-once**:

~~~text
1. PostgreSQL: EVT-1 PENDING.
2. Worker A claims EVT-1: IN_FLIGHT, attempt=1.
3. Worker A sends EVT-1, Kafka ACKs.
4. Worker A crashes before calling markPublished.
5. Lease A expires.
6. Worker B reclaims EVT-1, attempt=2.
7. Worker B resends EVT-1, Kafka ACKs.
8. Outbox transitions PUBLISHED; broker may hold 2 records.
~~~

You do not need to actually kill a JVM between two statements when testing this exact interleaving: the test can **send the record via a real `KafkaTemplate` and intentionally skip `markPublished`**, expire the lease in the test database, and then run the publisher as a new worker.

### 16.2. JUnit Pattern for Intentional Duplicate Publication

The snippet below extends **`OutboxKafkaPublisherIT`** from section 15; add two fields:

~~~java
@Autowired OutboxStore outbox;
@Autowired org.springframework.kafka.core.KafkaTemplate<String, String> kafkaTemplate;
~~~

and method:

~~~java
@Test
void ackBeforeDbMarkCanCauseDuplicateKafkaRecords()
        throws Exception {
    commands.reserve(
        new ReserveCommand(tenant, order, sku, 1)
    );
    OutboxClaim first = outbox
        .claimBatch("crashing-worker", 1, 30).get(0);

    // Worker A sent successfully yet simulates crashing
    // by NOT calling outbox.markPublished.
    kafkaTemplate.send(
        OutboxPublisher.TOPIC,
        first.aggregateId(),
        first.payloadJson()
    ).get(10, TimeUnit.SECONDS);

    // Expire lease deterministically to avoid sleeping 30s.
    jdbc.update(
        """
        UPDATE outbox_events
        SET lease_until = clock_timestamp() - INTERVAL '1 second'
        WHERE event_id = ?
        """,
        first.eventId()
    );

    // Worker B is the OutboxPublisher bean with a distinct owner.
    assertEquals(1, publisher.publishBatch());

    // Both sends have identical payload/eventId. Read real Kafka.
    int copies = 0;
    try (KafkaConsumer<String, String> observer = newObserver()) {
        observer.subscribe(List.of(OutboxPublisher.TOPIC));
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);

        while (System.nanoTime() < deadline && copies < 2) {
            for (ConsumerRecord<String, String> record :
                    observer.poll(Duration.ofMillis(250))) {
                if (record.value().contains(
                        first.eventId().toString())) {
                    copies++;
                }
            }
        }
    }
    assertEquals(2, copies);

    assertEquals(
        "PUBLISHED",
        jdbc.queryForObject(
            "SELECT status FROM outbox_events WHERE event_id = ?",
            String.class, first.eventId()
        )
    );
}
~~~

**Test scope:** it accurately reproduces the state between broker ACK and DB status update, without killing a real OS process or testing automatic restart. The first send uses **`KafkaTemplate`** directly and the second uses **`OutboxPublisher`**. Because both carry the same JSON containing `eventId`, the test observes two real copies in the broker.

Notice the first send in the snippet **omits the `event-id` header** whereas the publisher attaches it, so the test filters by **`eventId` in the payload**. Real systems should always emit identical headers/envelope schemas across all sends; the example separates the calls solely to isolate the failure window.

### 16.3. Testing Inbox Handling of Replays and Inverted Versions

The following is **an additional method for `ReservationOutboxDatabaseIT`** (after adding `consumer_inbox`/`stock_projection` cleanup in the fixture), injecting **`StockProjectionHandler`**:

~~~java
@Autowired StockProjectionHandler projection;

@Test
void consumerInboxDedupsAndProjectionNeverRegresses() {
    commands.reserve(
        new ReserveCommand(tenant, order, sku, 1)
    );
    String eventV1 = jdbc.queryForObject(
        """
        SELECT payload::text FROM outbox_events
        WHERE tenant_id = ? AND aggregate_version = 1
        """,
        String.class, tenant
    );

    commands.reserve(
        new ReserveCommand(
            tenant, "ORD-SECOND-" + token, sku, 1
        )
    );
    String eventV2 = jdbc.queryForObject(
        """
        SELECT payload::text FROM outbox_events
        WHERE tenant_id = ? AND aggregate_version = 2
        """,
        String.class, tenant
    );

    // Newer event arrives before older event.
    projection.apply(eventV2);
    projection.apply(eventV1);
    projection.apply(eventV2); // Replay exact same eventId.

    Integer availableAtConsumer = jdbc.queryForObject(
        """
        SELECT available FROM stock_projection
        WHERE tenant_id = ? AND sku = ?
        """,
        Integer.class, tenant, sku
    );
    Long consumerVersion = jdbc.queryForObject(
        """
        SELECT version FROM stock_projection
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );
    Integer processedEvents = jdbc.queryForObject(
        """
        SELECT count(*) FROM consumer_inbox
        WHERE consumer_name = 'stock-projection'
          AND event_id IN (
              SELECT event_id FROM outbox_events
              WHERE tenant_id = ?
          )
        """,
        Integer.class, tenant
    );

    assertEquals(1, availableAtConsumer);
    assertEquals(2, consumerVersion);
    assertEquals(2, processedEvents);
}
~~~

**What is proven:** the handler executes **inbox insert + projection upsert in the same PostgreSQL transaction**, never reapplies the same `eventId`, and never regresses snapshot v2 back to v1.

**Limitation:** in this test, source tables and consumer tables share one PostgreSQL Testcontainers database to focus on the handler, which **is not an independent cross-service topology**. To verify the actual Kafka listener, offset handling, or an Order Service with a separate database, run a full Kafka + consumer integration test against a real broker and **consumer database/connection** matching the architecture.

### 16.4. End-to-End Consumer Listener Tests

An extended suite can enable:

~~~text
spring.kafka.listener.auto-startup=true
app.outbox.scheduler-enabled=false
~~~

and provision the **Kafka topic via `NewTopic`/`AdminClient` before the test**, then:

1. Commit a reservation/outbox transaction in source PostgreSQL.
2. Call the publisher manually and confirm the broker ACKed the event.
3. Use bounded polling on the **consumer DB** waiting for **`stock_projection.version`** to reach the expected version.
4. Resend **the same `eventId`** via `KafkaTemplate` to exercise real listener replay.
5. Wait for consumer processing/commit and verify inbox row count = 1 with no incorrect projection change.
6. To test offset commits, use container settings and controlled restart/rebalance scenarios rather than looking solely at the projection.

For asynchronous systems, never use **`Thread.sleep(5000)`** and conclude the event was processed. Use await/polling with deadlines, assert states, and collect Kafka/DB logs on expiry. **If the event reached the broker yet the consumer has not processed it**, the fault lies downstream of the publisher.

### 16.5. Faults You Can Inject Deterministically

| Fault injection point | Test technique | What to assert |
|---|---|---|
| Inside business DB transaction | Insufficient stock / constraint failure | Zero reservations/outbox rows |
| Right after business commit | Disable scheduler first, check `PENDING` | Intent remains persisted |
| After claim before send | Claim without sending, force lease expiry | Another worker reclaims |
| After broker ACK before DB mark | Send to Kafka without marking | Duplicate record, same `eventId` preserved |
| During send when broker unavailable | Network proxy/fault injection or isolated test broker | Retryable status; intent never deleted |
| During `markPublished` when DB unavailable | Fault injection at repository/DB connection | Broker may have record; DB reclaims |
| Consumer after inbox INSERT before business update | Throw inside `@Transactional` handler | Inbox rolls back with projection |
| Consumer after DB commit before offset commit | Simulate redelivery/restart | Inbox skips duplicate |
| Out-of-order event | Apply v2 before v1 | Version watermark never regresses |
| Unknown event schema | Send unsupported `schemaVersion` | Quarantine/DLT per policy |

**Strength of evidence varies:** updating the lease via SQL is enough to test **reclaim logic**, yet does not test long network partitions. To test real broker outages, use Kafka Testcontainers with a fault proxy or an exclusive test instance; never stop a shared broker/container while other test classes are using it.

### 16.6. Be Careful Around Kafka ACK Timing and Outcomes

Under send timeouts, the outcome may be:

- The broker truly never wrote the event.
- The broker wrote it yet the response/ACK never reached the producer.
- The producer received the ACK yet the DB connection failed during status update.

**Never catch a `TimeoutException` and conclude the broker definitely did not receive the message.** The publisher must retry with the same `eventId`, and the consumer must deduplicate. This is precisely why you must test the ambiguous **ACK received but DB unmarked** scenario.

## 17. Operating and Securing an Outbox in a Multi-Tenant System

### 17.1. Outbox Holds Business Data, Not a Debug Dump

Outbox payloads are often persisted **as `JSONB`** in the database, sent to Kafka, and retained for days per retention policies. Serializing entire HTTP requests, headers, or JPA entities can store:

- **Authorization Bearer JWTs**, refresh tokens, or API keys.
- Emails, addresses, phone numbers, or payment details unneeded by consumers.
- Unauthorized tenant IDs, user IDs, or audit metadata.
- Internal URLs/hosts/stack traces inside failure events.
- New JPA entity fields added automatically upon future deployments.

Therefore **design explicit event DTOs/envelopes**, allowlist needed fields, version schemas, and enforce **data minimization**. Outbox tables, Kafka topics, object storage/logs, and consumer DLQs all need proper access control and retention.

### 17.2. Tenant Isolation in Producers and Consumers

Using **`aggregateId = tenantId + ":" + sku`** prevents colliding SKUs across tenants, yet does not automatically enforce authorization:

- HTTP commands must derive the tenant from the verified security context.
- SQL in the source service must enforce **`tenant_id` guards** and DB constraints.
- Consumers must have a trust model for producers/topics rather than trusting an arbitrary JSON `tenantId` from unverified sources.
- Projection/inbox keys must include tenant wherever required by business identity.
- Dead-letter inspection and replay tools must never expose tenant-A payloads to tenant-B operators without authorization.

A **multi-tenant** Kafka topic can fit certain architectures, though ACLs/topic partitions do not replace application-level tenant authorization. Separate per-tenant topics introduce topic/partition count and lifecycle overhead.

### 17.3. Restricting Information in `last_error_code` and Logs

Persist:

~~~text
event_id=...
attempt=3
status=PENDING
error_code=KAFKA_ACK_TIMEOUT
worker_id=publisher-5
duration_ms=...
~~~

Never persist verbatim:

~~~text
Authorization=Bearer eyJ...
payload={"customerEmail":"...", "paymentCard":"..."}
JDBC URL=jdbc:postgresql://prod-db.internal/...
SQLException: full SQL with secrets
~~~

In HTTP API error responses, never echo Kafka broker hosts, outbox table names, or exact retry state. A committed business request can return success per contract while delivery proceeds asynchronously; publisher errors belong in **monitoring, metrics, and outbox state**, not HTTP response stack traces.

### 17.4. Event Schema Evolution

Suppose version 1 is:

~~~json
{
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 1,
  "data": {
    "sku": "SKU-42",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

Version 2 adds **`warehouseId`**:

~~~json
{
  "eventType": "inventory.reservation.confirmed",
  "schemaVersion": 2,
  "data": {
    "sku": "SKU-42",
    "warehouseId": "WH-1",
    "quantity": 2,
    "remaining": 1
  }
}
~~~

Outbox rows left **`PENDING` from before deployment** still carry `schemaVersion=1`. Publishers should not silently rewrite them into v2 by deserializing and writing a different envelope without an explicit migration/contract. Consumers must read all versions valid within the **delivery + replay window**, or follow a controlled migration/quarantine process.

**Changing a field's type or meaning** is far riskier than adding an optional field: older consumers may interpret `quantity` in different units. Evaluate event schema governance alongside DB schema migrations.

### 17.5. External Consumer Side Effects Outside the Database

If Order Service consumes **`ReservationConfirmed`** and calls a payment API, an inbox row committed alongside the projection does not make the remote charge “exactly once”:

~~~text
Consumer calls Payment API → timeout
Payment API collected funds, yet caller received no response
Consumer rolls back inbox and retries
Payment API is called a second time
~~~

Use an **idempotency key** honored by the Payment API, or design a compensating/Saga workflow with explicit business state. Inventory's outbox solves **atomic business state + event intent** in Inventory; it does not eliminate dual-write problems inside consumers.

### 17.6. Retention and Replay Permissions

Retaining `PUBLISHED` rows too long bloats the outbox table and slows indexes/vacuuming. An operational policy should define:

- How long to retain **`PUBLISHED`** rows for reconciliation and recovery.
- How long to retain **`DEAD`** rows and who is authorized to replay them.
- Whether time/partition archival is needed at high volume.
- Never deleting **`PENDING`/`IN_FLIGHT`** rows merely for being “old” while unprocessed.
- Whether replays from Kafka/topics or outbox can repeat `eventId` and how consumers handle them.
- Audit records: operator, reason, timestamp, `eventId`, and action.

**Purging outbox rows is a data and compliance decision**, not identical “cleanup” across CI and production.

## 18. Observability: Measure Latency and Backlog, Not Just Send Throughput

### 18.1. Crucial Metrics

| Metric | Purpose | Signal requiring investigation |
|---|---|---|
| **outbox_pending_count** | Count of unsent intents | Sustained growth suggests overloaded poller/broker |
| **outbox_oldest_pending_age_seconds** | Age of oldest waiting intent | Event SLA beginning to breach |
| **outbox_inflight_expired_count** | Expired leases | Worker crashes, timeouts, or too-short leases |
| **outbox_publish_attempts_total** | Total claim/send attempts | Rising retry rate |
| **outbox_publish_success_total** | ACK + `markPublished` | Compare against ingress throughput |
| **outbox_publish_failures_total{code}** | Error classification | Broker/permissions/serialization |
| **outbox_dead_count** | Quarantined events | Needs alerts and controlled replay |
| **kafka_producer_request_latency** | Broker ACK latency | Lease timeouts, producer congestion |
| **kafka_consumer_lag** | Consumer falling behind | Broker has events yet projection is stale |
| **inbox_duplicate_event_total** | Skipped replays/duplicates | Retry/ack issue or expected redeliveries |
| **projection_version_rejected_total** | Out-of-order stale snapshots skipped | Publishing/ordering topology |

Do not measure only **publisher throughput**: a system sending 10,000 events/s while inserting 20,000 intents/s still accumulates a growing backlog and rising tail latency.

### 18.2. SQL for Inspecting Backlog

~~~sql
SELECT status, count(*) AS total
FROM outbox_events
GROUP BY status
ORDER BY status;
~~~

~~~sql
SELECT
    count(*) AS pending,
    EXTRACT(EPOCH FROM (
        clock_timestamp() - MIN(created_at)
    )) AS oldest_pending_age_seconds
FROM outbox_events
WHERE status = 'PENDING';
~~~

~~~sql
SELECT
    count(*) AS expired_inflight
FROM outbox_events
WHERE status = 'IN_FLIGHT'
  AND lease_until < clock_timestamp();
~~~

When no `PENDING` rows exist, **`MIN(created_at)`** is `NULL` and age is `NULL`; monitoring must handle `NULL` cleanly instead of treating it as infinite age or breaking dashboards.

### 18.3. Cross-System Correlation IDs

A flow can carry:

~~~text
HTTP requestId
  → reservationId / orderId
  → outbox.eventId
  → Kafka record header event-id
  → consumer inbox.eventId
  → consumer projection/audit
~~~

**`eventId`** must stay unchanged across publish attempts and redeliveries. When consumer logs include `eventId`, you can trace why stock was reserved while Order Service has not updated: publisher `PENDING`? Kafka ACK? Consumer lag? Inbox conflict? Or business handler failure?

Never stuff JWTs or sensitive raw payloads into trace baggage or HTTP responses for correlation. Use secret-free IDs in logs with proper access controls and retention.

### 18.4. Alert on Age, Not Only Immediate Errors

A brief broker outage triggers send errors and recovers. Yet a silently disabled connector or scheduler can **throw zero errors** while `PENDING` outbox rows pile up. Alerts should monitor:

- **Oldest pending age** exceeding targets per priority tier.
- Abnormal pending counts or growth rates.
- Sustained expired leases.
- Appearance of `DEAD` rows.
- Kafka consumer lag exceeding budget.
- Producer/consumer error rates and dependency health.

Every alert needs a runbook covering source DB, outbox status, broker state, consumer offsets, duplicate records, and safe replay rules.

### 18.5. Backpressure and Fairness

A poller claiming 500 rows and blocking on a slow broker can:

- Tie up many database rows/leases while sending sequentially.
- Let a high-volume tenant starve other tenants' outbox events.
- Cause DB write amplification from repeated status/attempt updates.
- Increase duplicates if leases expire before reaching the tail of the batch.

Mitigations depend on workload: smaller batches, bounded concurrency, per-aggregate/tenant partitioning, fairness policies, conditional lease renewal, per-tenant metrics, and backlog alerts.

**Never let RabbitMQ/Kafka send times hold a PostgreSQL transaction open for minutes**; that is the whole reason claim, send, and mark are separated.

## 19. Organizing Integration Suites and CI

### 19.1. Test Matrix by Evidence Level

| Suite | Real components | Proven | Not proven |
|---|---|---|---|
| **Business unit** | Java logic; dependencies may be mocked | Input validation, payload building | DB transactions and Kafka |
| **DB outbox integration** | Spring TestContext + PostgreSQL Testcontainers | Shared commit/rollback, UNIQUE, claim/lease SQL | Broker receipt |
| **Kafka publisher integration** | PostgreSQL + Kafka Testcontainers + `KafkaTemplate` | ACK/record/`eventId`/key + outbox `PUBLISHED` | Business consumer processed |
| **Consumer inbox integration** | Consumer PostgreSQL + real handler | Dedup/transactions/version projection | Kafka listener/offsets if calling handler directly |
| **Full broker-to-consumer** | Real Kafka listener + consumer DB | Redelivery and projection after consumer commit | All production broker failovers |
| **CDC integration** | PostgreSQL WAL + Debezium + Kafka | Outbox INSERT turned into broker record | End-to-end consumer if not run |
| **Fault injection** | DB/Kafka/proxy/hooks per scenario | Retry/crash/ambiguous ACK handling | Every possible failure window |
| **Performance/resilience** | Representative workload/topology | Lag/throughput/backpressure/p95 | Exact behavior for all production datasets |

### 19.2. Gradle Test Tasks

A project may organize tests as:

~~~text
src/test/java/
  ReservationDomainTest.java

src/integrationTest/java/
  ReservationOutboxDatabaseIT.java
  OutboxKafkaPublisherIT.java
  StockProjectionListenerIT.java

src/test/resources/
  application-integration.yml
~~~

**This is a suggested layout, not a requirement to create extra files right now.** Gradle recognizes an **`integrationTest`** task only when the project configures a JVM Test Suite / source set / task for it. Reference CI command:

~~~bash
./gradlew test integrationTest
~~~

If the project lacks an `integrationTest` task, configure one or place tests in the active task. CI should fail whenever SQL/Kafka assertions fail; never enable **`ignoreFailures`** on critical gates.

### 19.3. CI Requirements for PostgreSQL and Kafka Testcontainers

- CI runners must have a working container runtime with sufficient disk/RAM/CPU for PostgreSQL and Kafka.
- Pin images/versions in a compatibility matrix; never pull uncontrolled **`latest`** tags.
- Inject Kafka bootstrap servers and PostgreSQL URLs/credentials **dynamically** from containers.
- Run real Flyway/Liquibase migrations on a fresh test database.
- Create topics deterministically (`NewTopic`/`AdminClient`) instead of relying on topic auto-creation when ordering matters.
- Disable the outbox scheduler in tests controlling interleavings manually; enable consumer listeners only where needed.
- Give each test its own tenant/SKU/`orderId`/`eventId`, and give Kafka observers unique `groupId`s.
- Never run **`TRUNCATE`** or shared Kafka topic deletions across parallel test classes.
- JUnit HTTP/DB tests must not wrap calls in an outer test transaction hiding fixtures from servers/workers.
- Async tests use bounded polling with meaningful termination conditions, never fixed sleeps as primary assertions.
- Logs/CI artifacts must redact secrets, PII, or full sensitive payloads per policy.

### 19.4. Spring TestContext Caching and Container Lifecycles

Spring TestContext can reuse one `ApplicationContext` across classes with matching config. If class A's static PostgreSQL/Kafka container stops while the cached context retains a `DataSource`/`ProducerFactory` pointing to the old URL, class B fails mysteriously with **connection refused**.

Synchronize **context cache lifecycles with Testcontainers lifecycles**—for example, using suite/module-scoped shared containers, or ensuring contexts are not reused across stopped container ports. **`@DirtiesContext`** only evicts the context; it **never** deletes committed outbox rows or Kafka records.

### 19.5. Transactions in JUnit vs. Servers/Workers

A test method annotated **`@Transactional`** holds fixtures in an uncommitted transaction invisible to **`@Scheduled OutboxPublisher`** or Kafka consumers on separate threads. Tests can fail or “wait forever” even though the publisher works.

For full integration tests with background publishers/HTTP/Kafka listeners:

1. Seed fixtures and **commit** before triggering workers.
2. Never rely on test-managed transaction rollback to clean up side effects in Kafka or other threads.
3. Clean up by ownership/foreign keys after waiting for async consumers to finish.
4. Read back from the database on a fresh connection/transaction after workers complete.

### 19.6. Balancing Stability and Speed

Do not boot Kafka + PostgreSQL + Debezium in a heavy JVM class just to test Java input validation. Split suites by scope:

- Fast tests on every frequent pull request.
- DB/Kafka integration tests guarding contract regressions.
- CDC/chaos/resilience suites on release gates or dedicated pipelines.

Good JUnit tests use **timeouts to prevent hangs**, never asserting tight absolute latencies like “Kafka must receive within 10 ms” on shared CI runners. Measure speed and SLAs using controlled workload/performance tests.

## 20. Anti-Patterns and Diagnostics

### 20.1. Common Mistakes

| Anti-pattern | Consequence | Better approach |
|---|---|---|
| Sending to Kafka inside `@Transactional` JDBC expecting shared commit | Ghost/missing events on crash | `INSERT` outbox in the business transaction |
| DB COMMIT then Kafka send without outbox | Crash loses event | Durable outbox intent |
| Kafka send then DB UPDATE | Event announces rolled-back action | Never emit business facts before commit |
| Deleting outbox row right after `SELECT` | Crash before send loses intent | Claim with lease; retain row |
| Marking `PUBLISHED` before Kafka ACK | Broker failed yet DB says sent | Mark only after future ACK succeeds |
| Catching `TimeoutException` and assuming never sent | Broker may already have appended | Retry with same `eventId`; consumer dedup |
| Minting a new `eventId` on retry | Consumer cannot recognize duplicate | Immutable `eventId` from outbox `INSERT` |
| Treating Kafka idempotent producer as end-to-end exactly-once | Consumer can apply side effects twice | Inbox/idempotency and DB transactions |
| Consumer committing offset before DB commit | Crash loses business update | Ack after processing per listener policy |
| Consumer writing inbox outside projection transaction | Marker committed yet side effect lost | Inbox + projection in same DB transaction |
| Only `SELECT EXISTS` inbox then `INSERT` | Two consumers can process concurrently | `UNIQUE` + `INSERT ... ON CONFLICT` |
| Assuming `SKIP LOCKED` gives global FIFO | Concurrent workers can invert versions | Ordered dispatch or version-aware consumer |
| Assuming same Kafka key suffices for version order | Publishers may send out of order | Control ordering upstream of broker |
| Assuming expired lease means old worker stopped | Old worker can still send | DB owner+attempt fencing + consumer dedup |
| Sending 500 messages sequentially with a 10s lease | Tail claims expire while waiting | Align batch/timeout/lease/backpressure |
| Storing raw exceptions in `last_error_code` | Data leaks, index/DB bloat | Safe error codes, redacted logs |
| Treating Kafka record ACK as proof Order DB committed | Consumer may be lagging | Inspect consumer inbox/projection |
| Running Debezium + polling on the same outbox inserts | Two pipelines double-emit events | Pick one publication strategy or dedup clearly |
| Purging WAL/outbox while CDC lags | Changes lost before connector reads | Monitor offset/slot lag and retention |
| Only `SELECT`ing outbox and reporting Kafka integration PASS | Broker never exercised | Real Kafka Testcontainers + observer/consumer |
| `@Transactional` JUnit hiding fixtures from publisher | Uncommitted data invisible to worker threads | Commit fixtures before workers run |
| Relying solely on `Thread.sleep` for async tests | Flaky CI, no progress proof | Bounded polling + state/offset signals |
| Flushing/deleting whole outbox across CI workers | Wipes other parallel tests' data | Ownership fixtures and isolation |

### 20.2. Symptom-Based Troubleshooting Table

| Symptom | Possible cause | First step to check |
|---|---|---|
| Reservation in DB, no outbox row | Outbox `INSERT` outside transaction / buggy branch | Inspect service transaction and SQL paths |
| Outbox `PENDING` growing, Kafka empty | Scheduler off, publisher failing, wrong topic/ACL | Poller health, pending age, broker config |
| Outbox `IN_FLIGHT` stuck | Worker crashed, lease too long, deadlock | `lease_until`, worker logs, DB clock |
| Outbox `PUBLISHED` yet consumer DB unchanged | Consumer lag, parse/schema error, DLQ | Topic records, consumer group offsets, inbox |
| Event arrived in Kafka twice | ACK then DB mark failed, lease reclaim | Same `eventId`? Check attempt/owner logs |
| Projection version older than source | Out-of-order events, consumer bug | `aggregateVersion`/key/partition/inbox |
| Kafka send timed out yet record exists | Lost ACK / unknown delivery outcome | Broker observer, retry dedup |
| Poller sending very slowly | DB claim contention, blocking sends, exhausted pool | Query timing, locks, Kafka send latency |
| `PUBLISHED` rows bloating DB | Missing archival/retention | Row counts/index bloat/cleanup policy |
| CDC WAL disk growing | Replication slot stuck, connector lag | Debezium connector state, slot retained WAL |
| Consumer replay duplicates reservation | Missing inbox/business unique key | Consumer DB constraints/offset ordering |
| Kafka test passes alone, suite fails with Connection refused | Cached context holds old bootstrap URL | Testcontainers lifecycle + Spring context cache |
| Parser error on old events after deploy | Incompatible schema evolution | `schemaVersion` and older pending outbox rows |

### 20.3. Investigating a Concrete Incident

**Scenario:** `POST reserve` returned success. Inventory PostgreSQL has the reservation, yet Order Service has not updated minutes later.

Effective investigation sequence:

1. Confirm **`reservationId`/`orderId`** committed by querying the authoritative DB.
2. Find the corresponding **outbox `eventId`**. If missing, check the writer transaction/exception paths.
3. Inspect **`status`, `attempts`, `next_attempt_at`, `lease_until`, `published_at`** on the event.
4. If `PENDING`/`IN_FLIGHT`, inspect publisher scheduler, DB locks, retries, and Kafka connectivity.
5. If `PUBLISHED`, search Kafka records by **`eventId`** on the expected topic/key.
6. Check consumer group lag/offsets and container errors.
7. Check **`consumer_inbox`** and **`stock_projection`/order state** in the target database.
8. If the event was replayed, verify identical **`eventId`** and idempotent behavior.
9. If events arrived out of version order, inspect publisher concurrency, partition keys, and projection versions.
10. When replaying, follow an audited runbook; never manually flip outbox status just to make dashboards green.

**Do not conclude everything succeeded from an HTTP 200 alone:** it proves the reservation committed, yet under eventual delivery you must verify separately when Order Service finished.

### 20.4. When Outbox Backlog Grows With Zero Errors

Zero exceptions does not mean a healthy pipeline. A scheduler might be disabled, a connector stopped, Kafka credentials rotated, or a consumer advancing offsets without processing business events.

Maintain appropriate **heartbeats/synthetic events** and alert on **`oldest_pending_age`**, while ensuring synthetic events trigger no real business side effects or skew metrics.

### 20.5. Never Edit Flyway History, Outbox Status, or Kafka Offsets Arbitrarily

During failure recovery:

- **Flyway history** records applied migrations, not a place to edit away errors.
- **Outbox status** tracks attempts/ACKs per policy, not a flag for operators to set `PUBLISHED` manually without verifying the broker.
- **Kafka offsets** track consumer progress; resets can replay many records and depend on inbox/idempotency.

Any direct DB/offset adjustment in production requires a runbook, approval, and impact monitoring—never treat it as a “quick fix” learned from a failing CI test.

## 21. Practice Exercises

### Exercise A — Identify the Two Failure Windows of Dual-Write

Inventory Service executes:

~~~text
BEGIN PostgreSQL
  UPDATE stock
  INSERT reservation
COMMIT
kafkaTemplate.send("reservation-confirmed", event)
~~~

Tasks:

1. Draw a sequence diagram where the process crashes **right after `COMMIT` before `send`**.
2. Swap the order to send Kafka **before `COMMIT`**, showing the ghost event when SQL rolls back.
3. Design an outbox migration persisting the intent in the same transaction.
4. Write Given–When–Then for one successful commit test and one rollback test.
5. Contrast client command idempotency with consumer event idempotency.

**Passing criterion:** never claim “putting `@Transactional` on the method solves both PostgreSQL and Kafka.”

### Exercise B — Design Claims with `SKIP LOCKED` and Leases

Two publishers **P-A** and **P-B** each claim batches of 20 events. A publisher may die after claiming.

Design:

- Outbox DDL with `status`, `lease_owner`, `lease_until`, `delivery_attempts`.
- Short claim SQL transaction using **`FOR UPDATE SKIP LOCKED`**.
- `markPublished` SQL succeeding only for the matching owner/attempt.
- Retry/backoff SQL on Kafka send failures.
- A test proving two workers never concurrently claim a row with an active lease.
- A test proving worker B reclaims after A's lease expires and A cannot `markPublished` with its stale attempt.

Explain why a lease does not guarantee the old worker stopped sending to Kafka.

### Exercise C — Kafka ACKed Yet PostgreSQL Status Unupdated

Given:

~~~text
Outbox eventId=EVT-42, status=IN_FLIGHT
Kafka ACKed EVT-42
Publisher crashes before UPDATE status=PUBLISHED
Another worker retries EVT-42
~~~

Determine:

1. How many times can the event be sent in a valid execution?
2. Why does **producer idempotence** not block all duplicates after a process restart?
3. What unique key must the consumer inbox schema enforce?
4. Using Kafka Testcontainers, write a test observing two records with the same `eventId` yielding one side effect.
5. State the exact delivery semantics proven.

### Exercise D — Transaction Rollback Creates No Ghost Events

Available stock = 1. Request asks to reserve quantity = 2.

Write a JUnit integration test on PostgreSQL Testcontainers asserting:

~~~text
stock.available = 1
reservations for new orderId = 0
outbox_events for new orderId = 0
~~~

Then trigger the publisher with the scheduler disabled per test policy and confirm zero events emitted for the failed command. Do not assert only a Java exception while skipping SQL readbacks.

### Exercise E — Event v2 Arrives Before v1

A stock aggregate has:

~~~text
v1: available=2
v2: available=1
~~~

Kafka/consumer receives v2 before v1.

Design:

1. A versioned projection table.
2. SQL UPSERT preventing lower versions from overwriting higher versions.
3. `eventId` inbox dedup.
4. A v2 → v1 → v2 replay test with DB assertions.
5. Explain why this solution is **insufficient** when payloads are deltas like “decrease by 1.”
6. Identify when per-aggregate ordered dispatch or rebuilding from the authoritative source is required.

### Exercise F — Comparing Polling and Debezium

A system using a polling publisher considers migrating to Debezium to cut DB polling queries.

Evaluate:

- Does outbox DDL need to change from status/lease to insert-only?
- What permissions/settings do PostgreSQL logical replication/WAL/slots need?
- How do connector offsets/restarts/snapshots behave?
- Why can WAL disk usage grow if the connector stays down?
- If both publication paths run during migration, can consumers handle the duplicates?
- Which tests prove CDC actually forwards **committed inserts** to Kafka while rollbacks emit nothing?

### Exercise G — Outbox Backlog and Alerts

A system produces 3,000 intents/minute while the publisher dispatches 2,000 events/minute. After one hour, assuming everything else stays constant, how large is the backlog?

1. Compute backlog growth per minute and per hour.
2. Design metrics **`pending_count`**, **`oldest_pending_age`**, and **`expired_lease_count`**.
3. Propose age-based alerts rather than exception-rate alerts alone.
4. Analyze how increasing batch size/concurrency affects locks, leases, ordering, and DB pressure.
5. Describe how to pinpoint whether the bottleneck is PostgreSQL claiming or the Kafka producer.

### Exercise H — Consumer Calling a Payment API

Order Consumer receives an event and calls a Payment API; the API times out after already charging. Consumer retries, risking a double charge.

Tasks:

- Explain why a PostgreSQL inbox alone cannot guarantee a remote charge happens exactly once.
- Design an idempotency key for the Payment API or an appropriate Saga compensation flow.
- Identify transaction boundaries in Order DB and any new outbox.
- Write an integration test against a remote test server simulating “processed yet response lost.”
- Explain the difference between **at-least-once event delivery** and **at-most-once business effect**.

### Exercise I — Detecting Data Leakage in the Outbox

A developer serializes an entire HTTP request into the outbox:

~~~json
{
  "authorization": "Bearer eyJ...",
  "customerEmail": "alice@example.invalid",
  "cardNumber": "4111...",
  "quantity": 2
}
~~~

Tasks:

1. Identify which fields do not belong in Kafka/outbox.
2. Design an explicit event DTO containing the minimum fields consumers need.
3. Propose synthetic-marker fixtures to test that payloads never leak secrets.
4. Identify every place to check for leakage: PostgreSQL JSONB, Kafka records, consumer logs, DLQ, CI artifacts.
5. Propose appropriate retention and ACLs.

### Exercise J — Designing a Release Gate

A change adds **`warehouseId`** to the `ReservationConfirmed` schema. Plan:

- Unit tests validating the event builder.
- DB integration tests checking outbox JSON `schemaVersion`.
- Kafka integration tests reading real events.
- Contract tests with legacy consumers reading pending `schemaVersion=1`.
- Consumer inbox/dedup replay tests.
- Multi-instance tests when publishers emit per-aggregate versions.
- CDC connector tests if using WAL.
- Observability and rollback/replay plans if downstream is unready.

**Passing criterion:** never declare “the new JSON schema is valid” and assume full compatibility with every consumer.

## 22. Review Checklist for Transactional Outbox and Event Delivery to the Broker

### 22.1. Business Transaction and Intent

- [ ] Both resources in the dual-write problem are explicitly identified: **business database** and **message broker**.
- [ ] **Reservation/stock and outbox insert** share the same PostgreSQL database transaction and transaction manager.
- [ ] Kafka is never called before the business transaction commits (avoiding ghost events).
- [ ] Kafka is never called after commit without a durable intent (avoiding missing events).
- [ ] When the business transaction rolls back, reservation/stock and outbox both roll back.
- [ ] After `COMMIT`, the outbox has a `PENDING` row before the publisher sends.
- [ ] Event IDs are generated once and **immutable across retries**.
- [ ] Business commands have idempotency keys/`UNIQUE` constraints; duplicate `orderId`/payload never emits two reservations or events.
- [ ] Atomic conditional `UPDATE`s or concurrency controls protect stock invariants.
- [ ] Event payloads capture business facts at commit time rather than reloading newer mutable state on retry.
- [ ] Event type, aggregate key, version, and `schemaVersion` have explicit contracts.

### 22.2. Publisher and Broker

- [ ] Claim SQL uses **`FOR UPDATE SKIP LOCKED`** in a short DB transaction when multiple publishers run.
- [ ] Claims track **`lease_owner`, `lease_until`, `delivery_attempts`** and reclaim after worker crashes.
- [ ] Publishers never hold PostgreSQL transactions open while awaiting Kafka network ACKs.
- [ ] **`PUBLISHED`** is set only after a successful broker acknowledgment.
- [ ] `markPublished`/`scheduleRetry` enforce **owner+attempt fencing** so stale workers cannot overwrite rows.
- [ ] Lease durations account for batch size, send timeouts, latency, and backpressure; workers have finite deadlines.
- [ ] On Kafka timeouts, **never assume the broker definitely missed the message**.
- [ ] Retries emit **the same `eventId`** with backoff/jitter and transient/permanent error classification.
- [ ] `DEAD`/quarantine has alerts, retry policies, and audited replay procedures.
- [ ] Kafka producer `acks`/idempotence/retries/serialization/ACLs match broker and client versions.
- [ ] Topics/keys/partitions and publisher ordering match aggregate ordering contracts.
- [ ] Kafka producer idempotence is never used to claim system-wide exactly-once side effects.
- [ ] Retention/archival policies cover `PUBLISHED` rows and aging `PENDING`/`IN_FLIGHT` rows.

### 22.3. Consumer and Versioning

- [ ] Consumers identify events by **`eventId`**, never solely by Kafka offset.
- [ ] Inbox has **`UNIQUE (consumer_name, event_id)`** or an equivalent scoped dedup key.
- [ ] Inbox insert and business/projection update run in **the same consumer DB transaction**.
- [ ] Kafka offsets/ACKs commit only after business commit per listener policy.
- [ ] Redelivery after consumer DB commit never duplicates side effects.
- [ ] Out-of-order snapshot payloads have version/high-watermark guards where needed.
- [ ] Delta events or strict-order workflows enforce sufficiently strong ordered delivery.
- [ ] Consumers reject/quarantine unknown `schemaVersion`s instead of silently misprocessing them.
- [ ] Consumer DLTs, inbox dedup, and producer `DEAD` states are kept distinct.
- [ ] External API side effects inside consumers have dedicated idempotency/Saga policies.

### 22.4. CDC and Operations

- [ ] When using Debezium, PostgreSQL WAL/logical replication, connectors, offsets, and SMTs are tested against real instances.
- [ ] Polling publishers and CDC are never enabled simultaneously for the same inserts without an explicit dedup plan.
- [ ] Replication slot/WAL retention is monitored when connectors lag.
- [ ] Outbox JSON/event schema evolution stays compatible with pending rows and live consumers.
- [ ] Tokens, passwords, payment details, and unnecessary PII are never written to outbox/Kafka/logs.
- [ ] Tenant context is verified, and routing/projected data enforces tenant isolation.
- [ ] Metrics track `pending_count`, `oldest_pending_age`, `expired_leases`, attempts, `dead_count`, publisher failures, and consumer lag.
- [ ] Correlation links requests/`orderId`s to outbox `eventId`s, Kafka records, and consumer inboxes.
- [ ] Runbooks exist for backlog spikes, broker outages, replay/retention, and duplicate incidents.

### 22.5. JUnit, Testcontainers, and CI

- [ ] DB integration tests prove **business state + outbox** commit/roll back together on real PostgreSQL.
- [ ] Negative tests cover insufficient stock and constraint failures, reading back all related tables.
- [ ] Retrying the same command is tested to produce one reservation and one outbox intent.
- [ ] SQL claim tests cover two workers, lease expiry, reclaim, and stale-owner fencing.
- [ ] Kafka Testcontainers tests read real **`eventId`/key/payload** from the topic and check `PUBLISHED` after ACK.
- [ ] Tests cover **Kafka ACK before DB mark** proving duplicates can happen and consumers handle them properly.
- [ ] Inbox replay and out-of-order version tests run against a real database.
- [ ] End-to-end listener/CDC tests spin up real brokers/connectors/consumers instead of mocks alone.
- [ ] Async assertions use bounded polling and progress signals instead of sleeps as primary proof.
- [ ] Schedulers/consumer auto-startup are scoped cleanly per suite.
- [ ] Fixtures isolate tenant/`orderId`/`eventId`, with ownership- and transaction-boundary-aware cleanup.
- [ ] Spring TestContext caching aligns with PostgreSQL/Kafka Testcontainers lifecycles.
- [ ] CI runs the exact Gradle/JUnit tasks with Docker runtime, pinned images, and JUnit reports.
- [ ] Logs/test artifacts leak no sensitive event payloads or credentials.
- [ ] Test conclusions clearly separate **DB atomicity**, **Kafka publication**, **consumer processing**, and **resilience/ordering**.

**Takeaway:** **Transactional outbox does not turn PostgreSQL and Kafka into one distributed transaction.** It guarantees **business state and event-publishing intent** commit in **a single database transaction**. Afterward, **polling publishers or CDC** forward intents to the broker with retries, typically yielding **at-least-once delivery**. Consequently, **stable `eventId`s, inbox idempotency, aggregate ordering/versions, lease fencing, metrics, and recovery policies** matter just as much as the outbox table itself. Use **JUnit, Spring TestContext, and PostgreSQL/Kafka Testcontainers** to verify every commit, acknowledgment, rollback, and replay boundary on real infrastructure, while keeping fixtures isolated and claims tightly scoped in CI.
