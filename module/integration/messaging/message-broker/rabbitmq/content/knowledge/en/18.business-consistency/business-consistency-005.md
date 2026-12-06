# Failure Windows of Combined Database Writes and RabbitMQ Publishes

## 1. Context: An Order Is Created Without an Event

Suppose the Order Service receives an HTTP `POST /orders`. Business requirements demand **creating the order in PostgreSQL** and sending `OrderCreated` over RabbitMQ to Billing and Inventory:

~~~java
orderRepository.save(order);
rabbitTemplate.convertAndSend(
    "orders.events", "order.created", event
);
~~~

If the application crashes **after PostgreSQL has COMMITTED but before RabbitMQ receives the event**, the database holds the order while Billing never hears about it. Swapping the two lines is equally unsafe: if RabbitMQ receives the event and then the DB transaction rolls back, Billing receives an **event for an order that does not exist**.

This is the **dual-write** problem (*two write operations across two independent systems*). RabbitMQ publisher confirms, Spring `@Transactional`, and database transactions are all important, yet **none of them creates an atomic commit spanning both PostgreSQL and RabbitMQ**.

This lesson belongs to the **Business Consistency** chapter of the RabbitMQ module: exchanges/queues/bindings/routing, asynchronous send/receive with Java and Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations.

### Learning Objectives

After this lesson, you will be able to:

1. Pinpoint the **failure windows** of DB-first and broker-first approaches.
2. Distinguish DB commit, publisher confirm ACK/NACK, `basic.return`, consumer ACK, and business completion.
3. Explain why a publisher timeout is **UNKNOWN**, not guaranteed failure.
4. Write **order + outbox event in the same transaction** so publishing intent is never forgotten.
5. Design a dispatcher with claim/lease, retries, confirm handling, and fencing tokens.
6. Explain why a transactional outbox provides **at-least-once publication**, not end-to-end exactly-once.
7. Use an inbox/idempotency check to block duplicate processing on the consumer side.
8. Preserve business ordering per aggregate ID/version when required.
9. Design DLQs, reconciliation, monitoring, and failure-injection tests.
10. Evaluate Spring transaction patterns, Sagas, CDC outboxes, and AMQP transactions within their true boundaries.

> **Key rule:** The intent to publish must be **durably persisted alongside business state**, then a dispatcher sends to RabbitMQ and checks the result. Whenever it is unknown whether the broker received the message, **preserve the event ID and retry**, while ensuring consumers are idempotent.

## 2. Independent Transaction Boundaries

~~~mermaid
flowchart LR
    H["HTTP client"] --> API["Order Service"]
    API --> DB["PostgreSQL<br/>orders + outbox"]
    API --> P["RabbitMQ publisher"]
    P --> E["orders.events exchange"]
    E --> Q1["billing.orders queue"]
    E --> Q2["inventory.orders queue"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Inventory consumer"]
    C1 --> DB1["Billing DB"]
    C2 --> DB2["Inventory DB"]
~~~

| Transaction / confirmation | Covers | Does NOT cover |
| --- | --- | --- |
| PostgreSQL `COMMIT` | Writes inside the DB transaction | RabbitMQ receiving the event |
| Spring `@Transactional` with JPA/JDBC | DB resources enlisted in the transaction | Automatically forming a distributed commit with the broker |
| Publisher confirm ACK | RabbitMQ handling the publication per confirm semantics | Order DB having COMMITTED or consumer execution |
| RabbitMQ `basic.return` with `mandatory=true` | Publication unroutable to any queue under mandatory rules | DB transaction or business status |
| RabbitMQ AMQP `tx.commit` | Transactional operations on an AMQP channel | PostgreSQL transaction |
| Consumer `basicAck` | Broker settling delivery for a consumer | External API side effects or other event IDs |
| HTTP 201 | Order API returned a response | Client definitely receiving 201, or Billing completion |

### 2.1. An ACK for a publication can still fail to route

An exchange that exists without matching bindings can still emit a publisher confirm `basic.ack` even though zero queues received the message. When `mandatory=true` is enabled, RabbitMQ sends `basic.return` for an unroutable message before the confirm ACK.

Therefore, the dispatcher should only mark an outbox row `SENT` when:

~~~text
Publisher confirm ACK
AND no mandatory basic.return received
AND published to a topology with matching durability
~~~

With fanout/topic exchanges, `mandatory` only verifies that the publication reached at least one matching target—it **does not prove every critical subscriber has a queue and received the event**. Separate topology governance and subscriber monitoring are required.

## 3. DB-First: Commit Order, Then Publish

~~~text
T1 BEGIN DB transaction
T2 INSERT orders
T3 COMMIT
T4 basic.publish(order.created)
T5 Broker accepts/routes publication
T6 Publisher confirm ACK
T7 HTTP 201
~~~

| Where does the process die? | Database | RabbitMQ | Consequence |
| --- | --- | --- | --- |
| Before T3 | Rolled back | Not published | No committed order; HTTP retry can handle it |
| **T3 → T4** | **COMMITTED** | **Never sent** | **Missing event if publish intent was not persisted durably** |
| T4 → T5 | COMMITTED | Broker may not have received it | Publisher outcome UNKNOWN |
| T5 → T6 | COMMITTED | Broker may have received it | Lost confirm; retry creates duplicate |
| T6 → T7 | COMMITTED | Broker confirmed | HTTP timeout may cause duplicate client request |
| After T7 | COMMITTED | Confirmed | Consumer can still fail, retry, or receive duplicates |

**Publisher confirms do not close the T3 → T4 window:** `basic.publish` hasn't even been called yet, so RabbitMQ has nothing to confirm.

### 3.1. HTTP retries do not replace an outbox

You cannot assume the client will retry after losing the connection. Even if it does, a POST without an idempotency key can create two orders. HTTP idempotency solves **request duplication**, but it does not automatically recover missing notifications for an order committed on the first attempt.

## 4. Broker-First: Publish Before DB Commit

~~~text
T1 basic.publish(order.created)
T2 RabbitMQ publisher confirm ACK
T3 BEGIN DB transaction
T4 INSERT orders
T5 COMMIT
~~~

If the process dies between T2 and T5 or a DB constraint violation triggers a rollback, the event is already in RabbitMQ while the database has no order. Consumers can process it early and act on a **ghost event**.

| Failure window | RabbitMQ | Database | Consequence |
| --- | --- | --- | --- |
| Before publish | Absent | Absent | Safe to retry |
| **Broker accepts → before DB COMMIT** | **Event already exists** | **Order does not exist yet** | **Ghost event** |
| DB rolls back after confirm | Event exists | No order | Business consistency broken |
| DB commit succeeds | Event exists | Order exists | Still needs consumer idempotency |
| Publisher confirm lost | Uncertain | Unclear if written | Complex retries, duplicates |

Having a consumer "wait a few seconds if the order isn't found yet" **does not cure a permanent rollback**. It only delays the race and can create an expensive retry loop.

## 5. Is Publishing Inside `@Transactional` Safe?

~~~java
@Service
public class OrderService {
    @Transactional
    public void create(CreateOrder cmd) {
        orders.save(map(cmd));
        rabbitTemplate.convertAndSend(
            "orders.events", "order.created", toEvent(cmd));
    }
}
~~~

Spring's database `@Transactional` does not turn RabbitMQ into a participant of an **atomic DB transaction**. The broker can receive the event **before the SQL transaction commits**, or publishing can fail while the DB hasn't committed yet.

### 5.1. `@TransactionalEventListener(AFTER_COMMIT)` only narrows one window

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreated event) {
    rabbitTemplate.convertAndSend(
        "orders.events", "order.created", event);
}
~~~

This avoids publishing from rolled-back transactions under normal flow, yet a crash window still exists between **COMMIT → callback**. If the callback fails or the host dies before it executes, there is no durable pending record left to recover.

### 5.2. AMQP transactions do not cover PostgreSQL

`channel.txSelect(); ... channel.txCommit();` is transactional only over the AMQP channel. If the DB commits and broker `txCommit` fails, a dual-write gap remains; if the broker commits first and the DB rolls back, a ghost event occurs. Spring's resource synchronization does not default to XA/two-phase commit across PostgreSQL and RabbitMQ.

## 6. Lost Publisher Confirms: Outcome UNKNOWN

~~~mermaid
sequenceDiagram
    participant D as Dispatcher
    participant B as RabbitMQ
    participant DB as Outbox DB
    D->>DB: Claim evt-101
    DB-->>D: Row + claim token
    D->>B: Publish evt-101
    B--xD: Publisher confirm ACK lost
    Note over D: Outcome UNKNOWN
    D->>DB: Lease expires; row kept
    D->>B: Retry same event ID
    B-->>D: Publisher confirm ACK
    Note over B: Broker may hold two messages
~~~

| Publisher outcome | What is known | Correct action |
| --- | --- | --- |
| Confirm **ACK** + routable | Broker accepted publication | Mark SENT if claim token is still valid |
| **NACK** | Broker declined responsibility for publication | Schedule retry/backoff and record error |
| **basic.return** (mandatory) | Unroutable | Block marking SENT, alert topology |
| **Timeout / connection lost** | **UNKNOWN**: broker may have received it | Keep outbox row and retry with the **same event ID** |

Publisher confirm sequence numbers are **channel-scoped**, not business IDs. A new connection starts a new sequence counter, so sequence numbers cannot act as dedupe keys across restarts.

### 6.1. Using persistent messages and durable queues in their proper role

Persistent messages sent to durable queues or quorum queues with publisher confirms allow the broker to confirm the publication was durably accepted according to queue semantics. Yet this **does not** attach Order Service's database commit or prove Billing processed the message.

## 7. Transactional Outbox: Putting Publish Intent Inside the Same SQL COMMIT

Instead of calling RabbitMQ directly in the request, write:

~~~sql
BEGIN;
INSERT INTO orders (...);
INSERT INTO outbox_events (..., status) VALUES (..., 'PENDING');
COMMIT;
~~~

If the transaction rolls back, **both the order and the outbox event roll back**. If it commits, **both survive together**. Then the dispatcher:

~~~text
1. Selects and claims eligible PENDING outbox rows.
2. Publishes messages to RabbitMQ, persistent + mandatory.
3. Waits for publisher confirms and checks returned messages.
4. ACK+routable -> mark SENT under the claim token.
5. NACK/return/timeout -> keep row; retry with backoff.
6. Crash -> lease expires; another worker reclaims.
~~~

~~~mermaid
flowchart LR
    HTTP["POST /orders"] --> S["Order Service"]
    S --> TX["One DB transaction"]
    TX --> ORD["orders"]
    TX --> OB["outbox PENDING"]
    OB --> DISP["Dispatcher"]
    DISP --> PUB["RabbitMQ publish + confirms"]
    PUB --> EX["orders.events"]
    EX --> B["Billing"]
    EX --> I["Inventory"]
    DISP -->|"ACK+routable"| SENT["Outbox SENT"]
    DISP -->|"NACK/UNKNOWN"| RET["Retry/lease recovery"]
    RET --> DISP
~~~

### 7.1. What does an outbox guarantee?

Given a durable DB and an operating dispatcher:

- Order COMMIT ⇒ publish intent durably exists for recovery.
- Eliminates the window where "order committed, event only exists in RAM."
- Broker unavailable ⇒ outbox backlog grows, but event intent is not lost.
- Publisher timeout ⇒ row stays available for retry.
- Allows auditing which events have not yet been published successfully.

### 7.2. What does an outbox NOT guarantee on its own?

- Not exactly-once publishing (lost confirms ⇒ duplicates).
- Does not dedupe or ACK on behalf of consumers.
- Does not guarantee all subscribers received/committed.
- Does not guarantee ordering when multiple dispatcher instances run concurrently.
- Does not fix invalid exchanges/routing keys or incompatible schemas.
- Does not replace database backups, retention, alerting, or reconciliation.

## 8. Invariants to Verify

1. **Atomic intent:** Every committed order requiring an event has a corresponding outbox row from the same transaction.
2. **Stable identity:** Event ID, aggregate ID/version, payload snapshot, exchange, and routing key remain stable across retries.
3. **Never mark SENT prematurely:** Only mark after confirm ACK and no mandatory return.
4. **Lease recovery:** Expired `IN_FLIGHT` leases must be reclaimable.
5. **At-least-once dispatch:** `UNKNOWN` outcomes are retried, accepting broker duplicates.
6. **Consumer idempotency:** Same event ID never double-applies business effects.
7. **Ordering rule:** Consumers check version when event dependencies matter.
8. **Operator visibility:** Stuck/invalid events trigger alerts and have owners.
9. **No implicit deletion:** Never delete pending outbox rows just to free disk during broker errors.
10. **HTTP semantics:** 201 means order + outbox intent committed, not that payment has completed.

## 9. "Quick Fixes" That Leave Failure Windows Open

| Approach | What does it help with? | Remaining risk |
| --- | --- | --- |
| Retry publish inside the HTTP request | Recovers some transient faults | Process dies after DB COMMIT before publish |
| Dispatch task to `@Async`/executor | Faster HTTP response | In-memory task lost on process crash |
| `@TransactionalEventListener(AFTER_COMMIT)` | Avoids publishing when DB rolls back | Gap still exists between COMMIT → callback |
| Broker-first | Never forgets publish after DB commit | Ghost event if DB rolls back |
| DB-first | Avoids emitting on rolled-back TX under happy flow | Missing event before publish |
| RabbitMQ AMQP `tx.commit` | Channel transactional semantics | Not atomic with PostgreSQL |
| Publisher confirms | Distinguishes ACK/NACK/UNKNOWN after publish | Cannot fix the gap prior to `basic.publish` |
| Polling `orders` and reconciling with Billing | Useful reconciliation | Lacks point-in-time event snapshot/version |
| **Transactional outbox** | **Event intent lives with business COMMIT** | Must operate dispatcher and idempotent consumers |

A failure window that strikes once in a million requests can still cause lasting drift if there is no recovery path. Treat recovery paths as core design requirements, not last-minute edge cases.

## 10. PostgreSQL Schema: Orders and Outbox in the Same Database

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    exchange_name VARCHAR(200) NOT NULL,
    routing_key VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    claim_token UUID NULL,
    lease_until TIMESTAMPTZ NULL,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ NULL,
    CONSTRAINT outbox_state_chk
       CHECK (state IN ('PENDING', 'IN_FLIGHT', 'SENT', 'ERROR'))
);

CREATE INDEX idx_outbox_claim
ON outbox_events (next_attempt_at, created_at, id)
WHERE state IN ('PENDING', 'IN_FLIGHT');

CREATE INDEX idx_outbox_unsent_age
ON outbox_events (created_at)
WHERE state <> 'SENT';
~~~

### 10.1. Columns you should not omit

| Column | Purpose |
| --- | --- |
| `event_id` | **Stable logical ID** across all publication retries |
| `aggregate_id` + `aggregate_version` | Business identity/ordering |
| `event_type` + `schema_version` | Contract for consumers |
| `exchange_name` + `routing_key` | Destination snapshot at commit time |
| `payload` | Event snapshot—never re-read current order and pretend it is a past event |
| `state` | `PENDING`/`IN_FLIGHT`/`SENT`/`ERROR` |
| `attempts` | Dispatch claim attempts, **not** consumer deliveries |
| `claim_token` + `lease_until` | Ownership/fencing across multiple dispatchers |
| `next_attempt_at` | Backoff to avoid busy loops |
| `sent_at` | Timestamp when dispatcher learned the broker confirmed publication |

You can add uniqueness on `(aggregate_id, aggregate_version, event_type)` **only when your business contract guarantees at most one event of that type per version**. Do not force an artificial rule onto workflows that validly emit multiple events.

### 10.2. What should the event envelope contain?

~~~json
{
  "eventId": "c4d2320c-08a1-4f3c-8f5b-b8510b593d90",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "c7cc1fdd-2737-419c-85be-1c693d9c1a29",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "customerId": "48da351c-9ced-4022-9903-642e1ba4396b"
}
~~~

Payloads must match the COMMITTED state and declare explicit schemas/versions. If an event holds PII, apply data minimization, encryption, and retention limits; never treat outboxes/DLQs as unlimited storage for sensitive data.

## 11. Spring Service: One `@Transactional` Writing Both Order and Event Intent

Java 17+, Spring Boot 3+, Spring JDBC:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderApplicationService(
            JdbcTemplate jdbc,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID createOrder(UUID customerId) {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("eventId", eventId.toString());
        event.put("eventType", "OrderCreated");
        event.put("schemaVersion", 1);
        event.put("aggregateId", orderId.toString());
        event.put("aggregateVersion", 1);
        event.put("occurredAt", Instant.now().toString());
        event.put("customerId", customerId.toString());

        String json;
        try {
            json = mapper.writeValueAsString(event);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize OrderCreated", e);
        }

        jdbc.update(
            "INSERT INTO orders " +
            "(id, customer_id, status, version) " +
            "VALUES (?, ?, ?, ?)",
            orderId, customerId, "PENDING_PAYMENT", 1L);

        jdbc.update(
            "INSERT INTO outbox_events (" +
            "id, event_id, aggregate_id, aggregate_version, " +
            "event_type, schema_version, exchange_name, " +
            "routing_key, payload, state) VALUES " +
            "(?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS jsonb), ?)",
            UUID.randomUUID(), eventId, orderId, 1L,
            "OrderCreated", 1, "orders.events",
            "order.created", json, "PENDING");

        // Spring transaction interceptor COMMITs after method
        // finishes; do not publish to RabbitMQ here.
        return orderId;
    }
}
~~~

### 11.1. Both INSERTs must COMMIT or roll back together

~~~mermaid
sequenceDiagram
    participant H as HTTP/API
    participant S as OrderApplicationService
    participant DB as PostgreSQL
    H->>S: createOrder(customerId)
    S->>DB: BEGIN
    S->>DB: INSERT orders
    S->>DB: INSERT outbox_events(PENDING)
    alt Both succeed
        DB-->>S: COMMIT
        S-->>H: Order ID
    else Constraint error / transaction failure
        DB-->>S: ROLLBACK
        S-->>H: Error or ambiguous HTTP outcome
    end
~~~

`@Transactional` on a public method works when invoked through the Spring proxy under the right transaction configuration; self-invocation can bypass the proxy. Use the same DataSource/transaction manager for both `jdbc.update` calls.

### 11.2. Do not call RabbitTemplate inside this method

The order creation request depends only on the DB COMMIT. Afterward, an independent dispatcher publishes asynchronously. HTTP 201 indicates the order and **event emission intent** were durably persisted, **not** that Billing or Inventory finished.

### 11.3. HTTP idempotency still needs a separate layer

The example uses `UUID.randomUUID()` per request for simplicity. Production requires a POST idempotency key / unique request key to avoid creating duplicate orders if a client times out after DB COMMIT and retries. An outbox protects notifications for each committed order; it **does not block duplicate HTTP business commands**.

## 12. Dispatcher Claiming via `FOR UPDATE SKIP LOCKED`

If multiple dispatcher pods run `SELECT state='PENDING'` and then publish, one row can be published repeatedly simply from a race. You need an atomic claim without holding DB row locks across network waits.

~~~sql
WITH picked AS (
    SELECT id
    FROM outbox_events
    WHERE (
        state = 'PENDING'
        OR (state = 'IN_FLIGHT' AND lease_until < now())
    )
      AND next_attempt_at <= now()
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET state = 'IN_FLIGHT',
    claim_token = :new_token,
    lease_until = now() + interval '45 seconds',
    attempts = attempts + 1
FROM picked
WHERE o.id = picked.id
RETURNING o.id, o.event_id, o.exchange_name,
    o.routing_key, o.payload::text, o.claim_token, o.attempts;
~~~

- `SKIP LOCKED` lets multiple workers claim distinct rows concurrently.
- `UPDATE ... RETURNING` is a single atomic statement, eliminating the SELECT-then-UPDATE race.
- `claim_token` provides fencing when marking SENT or scheduling retry.
- `lease_until` allows another worker to recover an `IN_FLIGHT` row if the owning process crashes.
- `next_attempt_at` enforces backoff between attempts.
- `attempts` here counts row claims, not RabbitMQ failed delivery counts.

### 12.1. Leases do not create exactly-once

If worker A waits for confirm longer than 45 seconds, its lease expires and worker B can reclaim the same row. Both A and B **can publish**. The token only stops A from modifying status after losing ownership; it cannot recall messages already sent to the broker.

Production needs sufficiently long leases, heartbeat renewals, and bounded in-flight counts. **Consumer inbox/idempotency is mandatory** for duplicates that can still arise.

## 13. Spring JDBC: Repository Claim and Fenced Mark SENT

To avoid keeping a DB transaction open while waiting on the broker, put short DB operations in a separate Spring bean. Java 17+ example using `record` and PostgreSQL SQL:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class OutboxStore {

    private final JdbcTemplate jdbc;

    public OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Claim(
        UUID id, UUID eventId, String exchange,
        String routingKey, String payload,
        UUID token, int attempts
    ) {}

    @Transactional
    public Optional<Claim> claimOne() {
        UUID token = UUID.randomUUID();

        String sql = """
            WITH picked AS (
                SELECT id FROM outbox_events
                WHERE (
                    state = 'PENDING'
                    OR (state = 'IN_FLIGHT'
                        AND lease_until < now())
                )
                  AND next_attempt_at <= now()
                ORDER BY created_at, id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events AS o
            SET state = 'IN_FLIGHT',
                claim_token = ?,
                lease_until = now() + interval '45 seconds',
                attempts = attempts + 1
            FROM picked
            WHERE o.id = picked.id
            RETURNING o.id, o.event_id,
                o.exchange_name, o.routing_key,
                o.payload::text, o.claim_token, o.attempts
            """;

        List<Claim> claims = jdbc.query(
            sql,
            (rs, rowNum) -> new Claim(
                rs.getObject("id", UUID.class),
                rs.getObject("event_id", UUID.class),
                rs.getString("exchange_name"),
                rs.getString("routing_key"),
                rs.getString("payload"),
                rs.getObject("claim_token", UUID.class),
                rs.getInt("attempts")),
            token
        );
        return claims.stream().findFirst();
    }

    @Transactional
    public boolean markSent(Claim c) {
        int updated = jdbc.update(
            "UPDATE outbox_events SET " +
            "state='SENT', sent_at=now(), " +
            "claim_token=NULL, lease_until=NULL, " +
            "last_error=NULL " +
            "WHERE id=? AND state='IN_FLIGHT' " +
            "AND claim_token=?",
            c.id(), c.token()
        );
        return updated == 1;
    }

    @Transactional
    public boolean retryLater(
            Claim c, int delaySeconds, String reason) {
        int updated = jdbc.update(
            "UPDATE outbox_events SET " +
            "state='PENDING', " +
            "next_attempt_at=now() + (? * interval '1 second'), " +
            "claim_token=NULL, lease_until=NULL, " +
            "last_error=? " +
            "WHERE id=? AND state='IN_FLIGHT' " +
            "AND claim_token=?",
            delaySeconds, reason, c.id(), c.token()
        );
        return updated == 1;
    }
}
~~~

### 13.1. Why does `WHERE claim_token=?` matter?

Worker A claims and publishes, then hits a JVM pause before marking SENT. Its lease expires; worker B claims the row and re-sends. If A wakes up and executes `UPDATE WHERE id=?` without the token check, A can overwrite state while B is actively handling it. With the token, A sees `updated=0` and is fenced out from modifying ownership.

Tokens still **cannot prevent two broker copies** if both workers already sent publications. Consumer idempotency handles that side.

### 13.2. Delay and max retries

`attempts` here counts how many times dispatchers **claimed** the row, not consumer redeliveries. During a broker outage, use exponential backoff with cap/jitter and alert on oldest age. Once a retry limit is exceeded, you can move the row to `ERROR` with an owner/ticket, **never deleting the event**. Depending on the business case, some failures deserve continued retries until an operator fixes topology.

## 14. Spring Publisher: Confirms + Returns + Stable Event ID

Spring Boot lab config:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
app:
  outbox:
    poll-ms: 500
~~~

This is a **lab** config; production uses secrets/TLS, least-privilege vhost permissions, and proper topology provisioning. With `publisher-confirm-type=correlated`, Spring's `CorrelationData.getFuture()` returns the confirm future, and `getReturn()` holds the returned message if a mandatory route fails.

### 14.1. Java 17+ dispatcher

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Component
public class OutboxDispatcher {

    private final OutboxStore store;
    private final RabbitTemplate rabbit;

    public OutboxDispatcher(
            OutboxStore store,
            RabbitTemplate rabbit) {
        this.store = store;
        this.rabbit = rabbit;
    }

    @Scheduled(fixedDelay = 500)
    public void runOnce() {
        store.claimOne().ifPresent(this::sendOne);
    }

    private void sendOne(OutboxStore.Claim c) {
        try {
            MessageProperties props = new MessageProperties();
            props.setMessageId(c.eventId().toString());
            props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
            props.setContentEncoding("utf-8");
            props.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);

            Message msg = new Message(
                c.payload().getBytes(StandardCharsets.UTF_8),
                props);

            CorrelationData corr = new CorrelationData(
                c.eventId() + ":" + c.token());

            rabbit.send(
                c.exchange(), c.routingKey(), msg, corr);

            // Publisher-side confirm, not consumer ACK.
            var confirm = corr.getFuture()
                .get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                store.retryLater(
                    c, backoff(c.attempts()),
                    "publisher NACK: " + confirm.getReason());
                return;
            }

            // Mandatory return can still accompany an ACK.
            if (corr.getReturn() != null) {
                store.retryLater(
                    c, 30, "NO_ROUTE from broker");
                // Production: alert routing/topology.
                return;
            }

            if (!store.markSent(c)) {
                // Lease was taken over by another worker.
                // Event may have been sent twice.
                System.err.println(
                    "Stale outbox claim: " + c.eventId());
            }
        } catch (TimeoutException timeout) {
            // Outcome UNKNOWN, do not mark SENT.
            store.retryLater(
                c, backoff(c.attempts()),
                "publisher confirm UNKNOWN");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            // Let lease expire so another worker recovers.
        } catch (Exception error) {
            // Connection/DB errors: if state update fails,
            // lease recovery will recover later.
            store.retryLater(
                c, backoff(c.attempts()),
                "publish/confirm error: " + error);
        }
    }

    private int backoff(int attempts) {
        int exp = Math.min(6, Math.max(0, attempts - 1));
        return Math.min(60, 1 << exp);
    }
}
~~~

### 14.2. Requirements to run the example

1. Enable Spring scheduling with `@EnableScheduling`.
2. Create the PostgreSQL schema from Section 10 with a proper DataSource + transaction manager.
3. Declare exchange `orders.events` and bind `order.created` to at least one queue.
4. Ensure Spring `publisher-confirm-type=correlated`, `publisher-returns=true`, and `mandatory=true` are active.
5. Persistent messages and durable or quorum queues matching your delivery SLA.
6. UTF-8 JSON event payload with message ID set to the stable `eventId`.
7. Broker user has publish permissions on the exchange and appropriate vhost permissions.
8. When RabbitMQ blocks connections, ensure the dispatcher does not accumulate unbounded outstanding futures.

### 14.3. Why check `getReturn()` after confirm?

Per Spring AMQP documentation, when both confirms and returns are enabled, a correlated return is populated on `CorrelationData` before the confirm future completes under the relevant contract. A publisher confirm ACK **alone** does not tell you a target queue existed. Checking both catches unroutable messages.

If the target exchange does not exist, the broker can close the channel and callbacks report an error/exception; **do not** mark SENT. With fanout or multiple subscribers, mandatory only indicates at least one route existed—it does not prove **all** expected queues have bindings.

### 14.4. Limitations of the demo code

- Polling one row and waiting synchronously on its future keeps the code readable; production throughput demands asynchronous confirms, batching, bounded concurrency, and backpressure.
- `@Scheduled(fixedDelay=500)` uses a fixed literal; `app.outbox.poll-ms` in YAML above is an example setting not wired into the scheduled expression in this snippet.
- The 45-second lease exceeds the 5-second confirm wait in the lab, yet GC pauses or DB outages can still expire leases and trigger duplicates.
- `retryLater` itself can throw a DB error; log/alert and rely on lease recovery rather than assuming the event vanished.
- Bound `last_error` length, redact secrets, and add audits/metrics.
- The snippet illustrates the publication pipeline; production needs integration tests against real RabbitMQ/PostgreSQL, configuration error handling, and alert thresholds.
- When retrying after `UNKNOWN`, **never mint a new `eventId`**.

## 15. Crash-Window Matrix for Transactional Outbox

Verification flow:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant DB as PostgreSQL
    participant D as Dispatcher
    participant R as RabbitMQ
    O->>DB: INSERT order + outbox PENDING
    DB-->>O: COMMIT
    D->>DB: Claim PENDING (token)
    DB-->>D: IN_FLIGHT + payload
    D->>R: Publish
    R-->>D: Confirm ACK
    D->>DB: Mark SENT (token matches)
~~~

| Point where process fails | Durable state | Recovery | Can duplicate? |
| --- | --- | --- | --- |
| Before DB COMMIT | Both order and outbox roll back | Idempotent HTTP retry | HTTP duplicates if key missing |
| After DB COMMIT, before dispatcher claim | Outbox PENDING | Polled after restart | Not from dispatcher at this step |
| After claim, before publish | Outbox IN_FLIGHT | Lease expires → re-claim | Possible if publish fired unknowingly |
| After publish, before broker ACK | Outbox IN_FLIGHT | Retried on lease/backoff | **Yes** |
| Broker ACK arrives, before mark SENT | Outbox IN_FLIGHT | Retried | **Yes** |
| DB mark SENT fails after broker ACK | Outbox IN_FLIGHT | Retried | **Yes** |
| DB mark SENT COMMITS | Outbox SENT | Not normally re-dispatched | Earlier attempts may still duplicate |
| Consumer commits, then ACK is lost | Outbox SENT, broker redelivers | Consumer inbox suppresses repeat | **Duplicate delivery possible** |

Conclusion: An outbox turns the window of **not knowing what to publish** into a window of **safely re-publishing**. In return, duplicates are an expected design consequence.

## 16. Message Status Is Not Business Status

Outbox `SENT` only means the dispatcher confirmed publication under broker/routing criteria. It does **not** mean:

- Billing succeeded in charging.
- Inventory reserved stock.
- Consumers ACKed.
- The Saga completed.
- Every subscriber received the event.
- The order can immediately transition to `PAID`.

Domain state should stay `PENDING_PAYMENT`/`PAID`/`FAILED`, driven by business result events in their own transactions. Never treat `outbox.sent_at` as a business completion flag.

### 16.1. When guaranteed Billing completion is required

Billing processes the request and emits `PaymentAuthorized` or `PaymentFailed` using **Billing's own outbox**. Order Service consumes the result, idempotently updates order state, and ACKs. This is a multi-local-transaction workflow commonly orchestrated via a Saga or process manager. Publisher confirms cannot substitute for callback/result events.

## 17. Not Every "Successful Publish" Reaches the Right Subscriber

Consider a topic exchange with:

~~~text
Exchange orders.events (topic)
Binding order.* -> audit.orders
Binding order.created -> billing.orders

If billing.orders binding is deleted:
  Publishing order.created still routes to audit.orders
  mandatory=true does NOT return basic.return
  publisher confirm ACK still succeeds
  yet Billing misses the notification.
~~~

Therefore:

- Provision queues/bindings via IaC or controlled ownership.
- Run canary/health checks for mandatory subscriptions.
- Monitor consumer lag, queue ready/unacked, and flow completion.
- Establish an application-level required-subscriber contract when Billing must receive every event.
- Verify topology/routing independently before declaring end-to-end business success.
- Never interpret the absence of mandatory returns as proof a fanout reached **every** queue.

### 17.1. Retrying a broken route forever unchanged

If a hardcoded exchange or routing key is wrong, the outbox row can retry endlessly to no avail. Classify `NO_ROUTE` as a **configuration/contract error**, alert promptly, and move to `ERROR` with an owner rather than spinning infinite exponential retries; preserve the record and payload so an operator can fix routing and replay.

## 18. Consumer Inbox: Events Can Arrive Twice, Yet DB Effect Happens Once

Suppose a dispatcher sends the same `eventId` twice because the first confirm ACK was lost. Billing can receive two broker messages **both with `redelivered=false`** because they are two independent publications.

**Never use `redelivered`, delivery tag, consumer tag, or x-death for business deduplication.** Use a producer-assigned stable `eventId`, a unique constraint, and a DB transaction.

### 18.1. Billing database schema

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_projection (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    state VARCHAR(32) NOT NULL,
    last_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

`processed_events` lives in the **Billing DB**, not necessarily the same database as Order Service. The key includes consumer scope because both Billing and Inventory validly process the same `evt-101` independently.

### 18.2. Transactional `applyOnce()`

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class BillingEventApplicationService {

    public record OrderCreated(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID aggregateId,
        long aggregateVersion,
        String occurredAt,
        UUID customerId
    ) {}

    private final JdbcTemplate jdbc;

    public BillingEventApplicationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderCreated event) {
        if (!"OrderCreated".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null
                || event.aggregateId() == null
                || event.customerId() == null
                || event.aggregateVersion() != 1) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated contract");
        }

        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id) VALUES (?, ?) " +
            "ON CONFLICT DO NOTHING",
            "billing-order-created", event.eventId()
        );

        if (inserted == 0) {
            // Logical duplicate: business side effect committed.
            return;
        }

        jdbc.update(
            "INSERT INTO billing_projection " +
            "(order_id, customer_id, state, last_version) " +
            "VALUES (?, ?, ?, ?) " +
            "ON CONFLICT (order_id) DO NOTHING",
            event.aggregateId(),
            event.customerId(),
            "PENDING_PAYMENT", event.aggregateVersion()
        );
    }
}
~~~

**Two writes inside one DB transaction.** If inserting into `billing_projection` fails and rolls back the transaction, the `processed_events` row rolls back too. Redelivered messages can retry instead of being falsely marked "processed."

### 18.3. Business uniqueness goes beyond event ID

`ON CONFLICT (order_id) DO NOTHING` on the projection keeps the example simple for **OrderCreated version 1**. Production must verify whether an already-existing order in a different state is a benign duplicate or data corruption; never silently swallow all conflicts and report success.

When Billing executes a charge, the **database inbox does not atomically include external API calls**. You need idempotency keys at the payment gateway, operation status/reconciliation, and an outbox/saga for `PaymentAuthorized`.

## 19. Spring AMQP Listener: ACK After DB Commit

Example `@RabbitListener` using AMQP manual acknowledgements:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class BillingOrderCreatedListener {

    private final ObjectMapper mapper;
    private final BillingEventApplicationService service;

    public BillingOrderCreatedListener(
            ObjectMapper mapper,
            BillingEventApplicationService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = "billing.orders",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();

        try {
            var event = mapper.readValue(
                message.getBody(),
                BillingEventApplicationService.OrderCreated.class);

            // Spring transaction has finished COMMIT
            // once service.applyOnce() returns cleanly.
            service.applyOnce(event);

            // ACK must use the same channel that received delivery.
            channel.basicAck(tag, false);

        } catch (JsonProcessingException |
                 IllegalArgumentException badEvent) {
            // Schema/permanent error: DLX or dropped if no DLX.
            channel.basicReject(tag, false);

        } catch (RuntimeException failure) {
            // Demo: send application failure to owned DLX.
            // Transient retries need a DLX retry policy
            // or durable retry coordinator instead of a hot loop.
            channel.basicReject(tag, false);
        }
    }
}
~~~

### 19.1. Preconditions and limitations

- Queue `billing.orders` must exist with an effective DLX and binding to an appropriate parking or retry destination.
- If the source lacks a DLX, `basicReject(tag,false)` can **drop** messages; production must audit topology before accepting traffic.
- `MANUAL` puts settlement responsibility on the application, avoiding broker autoAck whenever losing work on process crashes is unacceptable.
- For transient handler errors, the sample **also dead-letters**; multi-tier retries require an explicit classifier/router rather than endless `basicNack(requeue=true)`.
- Exceptions from `basicAck`/`basicReject` are typically I/O/channel errors: never attempt a second ACK on a broken channel.
- `ObjectMapper` requires compatible JSON schemas; on malformed payloads, safely log event metadata and route to DLQ.
- `@Transactional` on `applyOnce()` must be invoked via the Spring bean proxy and return after commit completes.
- If the listener thread offloads to an async handler, ACKing before the async task commits breaks the invariant.

### 19.2. Crash after DB commit before consumer ACK

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing DB
    B-->>C: Deliver evt-42
    C->>DB: INSERT inbox + projection
    DB-->>C: COMMIT
    Note over C: JVM dies before basicAck
    B-->>C: Redeliver evt-42 after recovery
    C->>DB: Inbox unique conflict
    DB-->>C: Already processed
    C->>B: basicAck duplicate
~~~

The inbox turns a **duplicate delivery** into a **verified no-op**, ensuring the DB business side effect applies once when transactions and inbox are designed properly.

## 20. Separate "Order's Transaction" from "Billing's Transaction"

~~~text
Order Service DB:
  orders + outbox event -> COMMIT

RabbitMQ:
  publish -> confirm -> route -> deliver

Billing Service DB:
  inbox + projection/payment intent -> COMMIT

Billing:
  ACK delivery -> may emit result event via its own outbox
~~~

No single database transaction spans both services. **Eventual consistency** is the natural state: an order can sit in `PENDING_PAYMENT` while Billing processes it. APIs and users should see that state clearly.

### 20.1. Does a Saga replace an outbox?

No. A Saga coordinates **sequences of business transitions and compensations**. Yet each transition still needs reliable event publication; a saga step that both COMMITs a DB and publishes directly to a broker still suffers the dual-write problem without an outbox or equivalent mechanism.

### 20.2. Payment UNKNOWN differs from publish UNKNOWN

- `Publish UNKNOWN`: uncertain whether the broker received the message.
- `Payment UNKNOWN`: uncertain whether the provider captured the charge.
- Each recovers differently. Publish UNKNOWN retries the **same event ID**; payment UNKNOWN requires an **idempotency key / transaction lookup** before sending any new charge.

## 21. Event Ordering: Outbox Does Not Automatically Preserve Parallel Order

An order with `aggregateId=O-7` has two changes:

~~~text
OrderCreated(version=1)
OrderCancelled(version=2)
~~~

Both rows COMMIT in version order, yet dispatcher A claims version 1 and hits a broker timeout; dispatcher B claims version 2 and publishes first. Consumers may receive version 2 ahead of version 1.

### 21.1. When business logic requires ordering

- Emit stable `aggregateId` and `aggregateVersion` inside event payloads/headers.
- On consumers, check `currentVersion` and **do not apply version 2 before version 1** if the event protocol forbids it.
- Use optimistic concurrency or per-aggregate DB row locks.
- For publisher serialization, shard dispatchers by aggregate key with fencing / single active owner.
- Hold version gaps in a parked/deferred state with TTLs and alerts; avoid infinite hot retries.
- RabbitMQ FIFO holds only under narrow conditions; multi-publisher channels, multiple consumers, redeliveries, and retries alter observed business completion order.

### 21.2. Example consumer version gate

~~~sql
-- Only update when the current version is the immediate predecessor.
UPDATE order_projection
SET state = :new_state,
    last_version = :new_version
WHERE order_id = :order_id
  AND last_version = :new_version - 1;
~~~

When update count = 0, distinguish **duplicate/stale events** from **missing predecessors** using event ID, version, and state. Never ACK past a version gap just because messages arrived "out of order."

### 21.3. Does a CDC outbox guarantee order?

CDC from the PostgreSQL WAL preserves commit order within the source log, yet once events flow through connectors, partitions, retries, RabbitMQ exchanges, and consumers, **end-to-end business ordering cannot be assumed automatically**. Define per-aggregate contracts and test the entire path.

## 22. When Do You Need Separate Subscriber Awareness Beyond the Outbox?

An `OrderCreated` event is published to a topic exchange; Billing and Inventory have their own queues. Outbox row `SENT` proves the broker accepted the publication under publisher-confirm rules—it **never says** Billing or Inventory finished.

If the business requires **both outcomes**:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> WAITING: Outbox OrderCreated committed
    WAITING --> BILLED: PaymentAuthorized received
    WAITING --> RESERVED: InventoryReserved received
    BILLED --> COMPLETE: InventoryReserved received
    RESERVED --> COMPLETE: PaymentAuthorized received
    WAITING --> CANCELLED: Timeout / failure policy
    BILLED --> COMPENSATING: InventoryFailed
    COMPENSATING --> CANCELLED: Refund/compensation
~~~

This state machine is illustrative; production state models must handle concurrent completions and races using transactions/version checks rather than relying on message arrival order.

### 22.1. Terms to keep distinct

| Term | What it proves |
| --- | --- |
| Outbox `SENT` | Producer publish accepted per broker rules |
| Queue Ready/Unacked | Transport backlog for a subscriber |
| Consumer ACK | Delivery settled |
| Inbox processed | Consumer business transaction executed once |
| `PaymentAuthorized` event | Billing reports business outcome |
| Saga `COMPLETE` | Workflow satisfied all business conditions |

## 23. What Impact Does Database Unavailability Have?

A transactional outbox deliberately places **correctness of order + intent** under PostgreSQL's durability. When PostgreSQL is unavailable before commit, **do not return 201 as if the order were saved**. When DB COMMIT succeeds and the response is lost, the client needs idempotency/retrieval.

Failures to distinguish:

| Failure | Impact | Recovery |
| --- | --- | --- |
| DB unavailable during POST | No guaranteed committed order/outbox | Retry request with idempotency |
| DB commit UNKNOWN due to network | May have committed | Query by request key / order ID; do not blindly create a new order |
| Broker unavailable | Outbox PENDING grows | Dispatcher retries with backoff |
| DB unavailable after publish, before mark SENT | Broker may have received it | Lease/retry → duplicates |
| DB failover while old worker still holds lease token | Lease validity must be verified | Fencing/clock + new claim |
| Prolonged broker cluster outage | Outbox backlog needs disk capacity | Rate limiting, age/lag alerts |

### 23.1. PostgreSQL durability/backups remain foundational

An outbox cannot save publish intent if the DB itself loses committed data from a storage catastrophe or flawed backup/restore. Plan WAL durability, replication, backups, and reconciliation aligned with your SLA. Never declare "exactly once" merely because an SQL table exists.

## 24. Broker Blocked, Retry Budgets, and Backlog Growth

If RabbitMQ triggers disk or memory alarms, publishing connections can be blocked or confirms slowed. The dispatcher must not accumulate millions of pending futures or claim rows endlessly while the broker rejects writes.

### 24.1. Backpressure

- Bound outbox poll batch sizes and in-flight publishes.
- Apply exponential backoff + jitter on NACKs/timeouts.
- Slow or pause publisher throughput on `connection.blocked`.
- Add circuit breakers and alerts on outbox oldest age.
- Never delete PENDING rows just to make dashboards look clean.
- If events carry business deadlines, enforce explicit terminal states/reconciliation rather than silent deletion.
- Use fair scheduling so a broken tenant/schema cannot starve the entire backlog.

### 24.2. Estimating backlog growth

If Order Service commits 500 events/second across a 10-minute broker outage:

\[
N \approx 500 \times 600 = 300{,}000\text{ outbox rows}
\]

At ~4 KiB average payload plus index/row overhead per event, logical data alone reaches nearly 1.2 GiB before WAL, indexes, vacuum, and replication overhead. This sizing is **illustrative**—always measure in reality. After broker recovery, the dispatcher must drain with throttling rather than firing the entire backlog simultaneously and causing a retry storm.

## 25. Retention and Cleaning Up `SENT` Rows

`SENT` rows remain useful for audits and explaining publisher retries. Keeping them forever in an OLTP table bloats indexes, slows autovacuum, and degrades queries.

Strategy:

1. Clean up `SENT` rows only after the approved retention/SLA window.
2. Never delete `PENDING`/`IN_FLIGHT`/`ERROR` rows before reconciliation.
3. Retain event IDs long enough to investigate duplicates/replays.
4. If required, archive to cold/audit storage with matching retention and access controls.
5. Partition the outbox by time at high volumes and use batched/partition-based cleanup.
6. Handle GDPR/PII minimization and erasure per policy rather than archiving raw payloads indefinitely.

The **consumer inbox dedupe window** must span the entire period an event can be redelivered or replayed. Deleting inbox markers early and replaying an old event can trigger a second side effect.

## 26. How Does Outbox Polling Differ from CDC?

| Criterion | SQL polling | CDC from DB log |
| --- | --- | --- |
| Setup | Straightforward with Spring/JDBC | Requires connectors, streams, and offsets |
| DB load | Polling queries, indexes, locks | WAL/change stream/connector overhead |
| Latency | Driven by poll interval and DB load | Often lower when connectors are healthy |
| Delivery | At-least-once, duplicates | Also must handle at-least-once/duplicates |
| Ordering | Multiple `SKIP LOCKED` workers can reorder | Log preserves commit order, though downstream may still reorder |
| Recovery | Leases and row statuses | Connector offsets, snapshots, retries |
| Operational complexity | Schema/jobs/metrics | CDC infrastructure, version changes, rebalances |
| Broker confirms | Dispatcher handles them | Connector/sink must implement equivalent delivery guarantees |
| Missing event before DB commit | Prevented if written in same TX | Prevented if connector reads committed outbox changes properly |

**CDC does not mean "skip the outbox"**: a common pattern writes the outbox row transactionally and has CDC stream those row changes instead of SQL polling. Publishing directly from `orders` via CDC requires explicit event schemas, versions, and action semantics rather than treating every row update as a business event.

## 27. Metrics: Turning Dual-Write Gaps into Observable Backlogs

An outbox turns silent "didn't know what needed publishing" incidents into **measurable pending records and backlog age**. Instrument producer, broker, and business workflow layers together.

| Suggested metric | Meaning | When abnormal |
| --- | --- | --- |
| `outbox_pending_rows` | Events waiting to be claimed | Dispatcher lagging or broker down |
| `outbox_in_flight_rows` | Events currently leased | Stuck leases or slow callbacks |
| `outbox_oldest_unsent_age_seconds` | Longest publication delay | Publication SLO breached |
| `outbox_claim_attempts_total` | Row claim counts | Frequent timeouts/retries |
| `outbox_confirm_ack_total` | Broker ACKs | Never a substitute for business completion |
| `outbox_confirm_nack_total` | Broker NACKs | Broker/publish failure |
| `outbox_publish_unknown_total` | Timeouts / connection drops | Duplicates possible |
| `outbox_returned_total` | Mandatory `NO_ROUTE` | Missing binding/exchange rule |
| `outbox_stale_claim_total` | Invalid token when marking SENT | Lease duration too short |
| `outbox_mark_sent_db_failure_total` | Broker ACKed but DB update failed | Republish likely |
| `consumer_inbox_conflict_total` | Logical event already processed | Dedupe active |
| `consumer_redelivered_total` | Broker redeliveries | Consumer crashes / lost ACKs |
| `business_pending_payment_oldest_age` | Orders waiting long on Billing | Do not infer from outbox SENT |
| `broker_disk_free_bytes` | Broker disk headroom | Resource alarms |
| `queue_ready/unacked` | Subscriber backlogs | Slow or offline consumers |

These are **suggested metric names**, not guarantees that RabbitMQ exposes them verbatim. Combine RabbitMQ Management/Prometheus metrics, application telemetry, DB queries, and traces. Avoid putting `eventId` in Prometheus labels due to unbounded cardinality.

### 27.1. Structured logs per event ID

~~~text
service=order
eventId=evt-101
aggregateId=order-778
aggregateVersion=3
outboxRowId=outbox-55
publishAttempt=2
exchange=orders.events
routingKey=order.cancelled
publisherOutcome=UNKNOWN
outboxState=IN_FLIGHT
~~~

Consumer log:

~~~text
service=billing
eventId=evt-101
queue=billing.orders
redelivered=false
inboxOutcome=DUPLICATE
businessCommit=ALREADY_APPLIED
consumerAck=SENT
~~~

Log only correlation IDs and essential metadata; keep payment tokens, PII, and raw payloads out of metrics and public tickets.

## 28. Fault-Injection Matrix: Testing Every COMMIT Boundary

| ID | Fault point | Expected outcome |
| --- | --- | --- |
| F1 | Throw before INSERT order | No order, no outbox |
| F2 | Throw after INSERT order, before INSERT outbox | DB rolls back both |
| F3 | Throw after INSERT outbox, before COMMIT | DB rolls back both |
| F4 | JVM killed right after DB COMMIT | Order + PENDING outbox survive; dispatcher recovers |
| F5 | Dispatcher killed after claim, before publish | `IN_FLIGHT` lease expires, reclaimed |
| F6 | Publisher drops connection after publish, before confirm | Outcome UNKNOWN, retried with same event ID |
| F7 | Broker ACKs, DB mark SENT hasn't run yet | Retry may duplicate; inbox blocks repeat |
| F8 | Unroutable exchange/binding | Mandatory return; outbox not marked SENT |
| F9 | DB update SENT fails after broker ACK | Outbox retries; duplicate possible |
| F10 | Worker pauses past lease, another claims | Old token mark SENT returns 0 rows |
| F11 | Consumer commits then loses ACK | Redelivery, inbox executes no-op |
| F12 | Publisher republishes same event ID cleanly | One business effect enforced by unique inbox |
| F13 | Event version 2 arrives before version 1 | Consumer version guard refuses out-of-order apply |
| F14 | RabbitMQ blocked | Outbox stays PENDING with backoff, no flood |
| F15 | Client HTTP times out after order COMMIT | HTTP idempotency key returns existing order |
| F16 | Billing binding lost while Audit binding remains | Mandatory sends no return; caught by subscription health checks |

### 28.1. Automatable assertions

- F2/F3: DB has neither the order nor the outbox row.
- F4: every committed order has durable event intent, and the dispatcher eventually publishes.
- F6/F7/F9: at least one publication reaches the broker; duplicates may occur yet inbox commits only once.
- F8: `SENT` is never recorded when `getReturn()` indicates `NO_ROUTE`.
- F10: `UPDATE ... WHERE claim_token=oldToken` modifies 0 rows.
- F11: redelivery does not double-insert billing projections or charges.
- F13: version gaps are deferred/reconciled.
- F15: one idempotency key never creates two orders.

### 28.2. Use barrier hooks instead of sleeps

Place **fault hooks/latches** at exact boundaries: just after COMMIT, just after claim, before publish, after broker acceptance, before marking SENT, and before consumer ACK. Kill processes or drop connections cleanly in a disposable environment. `Thread.sleep(100)` yields flaky tests that rarely hit the exact failure window.

**Never kill cluster nodes, fill disks, or alter bindings in shared production/staging environments to test.** Use isolated Testcontainers / lab RabbitMQ & PostgreSQL instances.

## 29. Lab A — Reproducing the Dual-Write Gap

INTENTIONALLY UNSAFE example, for learning only:

~~~java
public void unsafeCreateOrder(
        UUID orderId, UUID customerId) {
    jdbc.update(
        "INSERT INTO orders " +
        "(id,customer_id,status,version) " +
        "VALUES (?,?,?,?)",
        orderId, customerId, "PENDING_PAYMENT", 1L);

    // Fault hook: crash after DB commit,
    // before RabbitMQ is invoked.
    rabbitTemplate.convertAndSend(
        "orders.events", "order.created",
        "OrderCreated:" + orderId);
}
~~~

1. Provision isolated lab PostgreSQL and RabbitMQ instances.
2. Let the SQL transaction COMMIT and abort right before `convertAndSend`.
3. Verify the order exists in DB while the queue has no message.
4. Reverse the order—publish before DB COMMIT—and force a DB rollback.
5. Observe the event lingering in RabbitMQ despite the order not existing.
6. Document both failures: **missing event** and **ghost event**.
7. Explain why publisher confirms cannot patch either window.

## 30. Lab B — Recovering via Transactional Outbox After Crash

Use the schema from Section 10 along with Spring `OrderApplicationService`, `OutboxStore`, and `OutboxDispatcher`.

1. Provision `orders.events` exchange with binding `order.created` → durable Billing queue.
2. Create an order and verify both order and `PENDING` outbox row commit together.
3. Stop the dispatcher before publishing: confirm the outbox row persists.
4. Restart the dispatcher and observe `IN_FLIGHT` → `SENT` after ACK+routable.
5. Stop the lab RabbitMQ broker and create another order; verify DB still saves order/outbox if immediate sync payment isn't required.
6. Start the broker again: dispatcher retries and eventually marks `SENT`.
7. Check that the message ID matches the stable event ID.
8. Watch outbox oldest age rise and fall without ever deleting `PENDING` rows to fake a green test.

| Milestone | Domain DB | Outbox | RabbitMQ |
| --- | --- | --- | --- |
| After COMMIT | Order present | PENDING | Possibly not yet published |
| After claim | Order present | IN_FLIGHT | Sending/waiting |
| After confirm ACK+routable | Order present | SENT | Broker accepted |
| Billing commit/ACK | Billing projection present | SENT | Consumer delivery settled |
| Broker outage | Order still saved | PENDING/IN_FLIGHT | Backlog retained in DB |

## 31. Lab C — Lost Confirm and Inbox Deduplication

1. Create outbox event `evt-42`.
2. Let the dispatcher publish, then simulate a connection drop **after the broker accepted** and before marking SENT.
3. Wait for the lease to expire and retry with the same event ID.
4. Observe two broker publications sharing `messageId=evt-42`; both initial deliveries can carry `redelivered=false`.
5. Let Billing handle both messages, verifying the unique inbox commits only one business effect.
6. Even once the dispatcher finally marks `SENT`, do not infer only one copy ever hit the broker.
7. Treat broker publisher confirms and consumer ACKs as **two independent protocols**.

## 32. Lab D — Returned Publications and Required Subscribers

1. In the lab vhost, create exchange `orders.events` with no queue bindings.
2. Publish with `mandatory=true` and correlated publisher confirms.
3. Observe that `basic.return` **and** publisher confirm ACK can both arrive.
4. `correlation.getReturn()` is non-null ⇒ **do not mark SENT**.
5. Add binding `order.created` → `billing.orders` and retry with the same event ID.
6. This time ACK+routable succeeds ⇒ mark `SENT`.
7. Add an `audit.orders` binding, then delete the `billing.orders` binding.
8. Publish again: mandatory emits no return because Audit still matches.
9. Takeaway: monitor health of **required subscriptions**, not `mandatory` alone.

## 33. Lab E — Consumer COMMIT Followed by Lost ACK

1. Create Billing inbox and projection tables from Section 18.
2. Publish `OrderCreated` with a stable event ID.
3. Let the consumer commit inbox + projection.
4. Drop the channel before `basicAck` in the lab.
5. Let the broker redeliver after recovery.
6. Verify the consumer hits the inbox unique key and skips repeating the side effect.
7. Consumer ACKs the new delivery.
8. For external payment APIs, separately verify provider idempotency keys and reconciliation.

## 34. Runbook: Order DB Has Record Yet Billing Shows Nothing

### Step 1 — Establish identity

Locate the order ID, HTTP idempotency key, `aggregateVersion`, and COMMIT timestamp. Never mint a new order merely because the client timed out.

### Step 2 — Locate the outbox row

Inspect `event_id`, `state`, `attempts`, `lease_until`, `next_attempt_at`, `sent_at`, and `last_error`. If the order committed with no outbox row, that is an **invariant violation** requiring reconciliation, not just a RabbitMQ outage.

### Step 3 — If `PENDING` or `IN_FLIGHT` too long

Check dispatcher liveness, DB locks, claim queries, lease expiration, next-attempt gating, broker connection blocks, confirm futures, and backlog depth.

### Step 4 — If `SENT` yet Billing has no business result

Inspect exchange/routing/bindings, required subscriber queues, consumer counts, Ready/Unacked counts, DLQ/TTL, inbox/projection rows, and business state. Outbox `SENT` proves only publication scope.

### Step 5 — If broker ACKed yet DB is not `SENT`

Likely a mark-SENT DB write failure or stale lease. Never manually flip `SENT` before checking duplicate risk. Retrying with the same event ID relies on the consumer inbox.

### Step 6 — If Billing received the event yet payment is `UNKNOWN`

Reconcile with the payment gateway via the business idempotency key rather than blindly re-charging. Sagas may need compensation and Billing outbox result events.

### Step 7 — Phased recovery

Rate-limit the dispatcher, run controlled replays, and monitor oldest ages, confirms, and consumer business outcomes. Never dump the entire DLQ at once after an outage.

### Step 8 — Postmortem

Document the exact failure window, which records remained durable, affected event IDs, whether loss/duplication occurred, root cause, and which fault-injection tests/assertions to add.

## 35. Symptom-Based Troubleshooting

| Symptom | Possible cause | Check or fix |
| --- | --- | --- |
| Order in DB, Billing missing event | DB-first dual-write gap | Outbox row, dispatcher, transaction boundaries |
| RabbitMQ has OrderCreated, order absent in DB | Broker-first or DB rollback | Timeline of publish vs. COMMIT |
| Ghost events despite `@Transactional` | Published to RabbitMQ before DB COMMIT | Persist event intent in outbox |
| Missing notifications despite `AFTER_COMMIT` | Crash before listener/callback ran | Durable outbox |
| Publisher confirm ACK yet target queue received nothing | Unroutable or routed elsewhere | Mandatory returns + bindings |
| Publisher confirm timeout leaves two events | Lost confirm → retry | Same event ID + consumer inbox |
| Outbox stuck `PENDING` | Dispatcher stopped / broker blocked | Poller/alarms/backoff |
| Outbox stuck `IN_FLIGHT` | Worker died, lease unrecovered | SQL claim/lease/DB clock |
| Outbox `SENT` despite `NO_ROUTE` basic.return | Flawed success check | Block `SENT` when returned |
| `markSent` returns 0 rows | Stale claim token | Lease/fencing metrics |
| Billing double-applies event | Missing inbox or written outside TX | Unique event ID + atomic DB writes |
| Consumer skips event because `redelivered=true` | Misguided boolean dedupe | Key inbox by event ID |
| OrderCancelled arrives before OrderCreated | Parallel dispatchers or retries | Aggregate version gate |
| `NO_ROUTE` retries endlessly | Bad binding/queue/config | ERROR alert + topology owner |
| Outbox table grows rapidly | Broker outage or undercapacity | Backpressure, sizing |
| Queue Ready low yet Billing `PENDING` | Messages Unacked/DLQ or business errors | Consumer logs and result events |
| Ack-on-send loses orders | Consumer ACKs before DB commit | Commit then ACK |
| HTTP retry creates two orders | Missing idempotency key | Unique request key / cached response |
| Spring transaction didn't execute | Self-invocation / wrong transaction manager | Spring proxy & DataSource |
| Marked SENT yet payment unfinished | Confused publish completion with workflow | Saga/payment status |
| DLQ replay double-charges | Skipped business state reconciliation | Idempotency key / reconciliation |
| Retry spikes trigger broker memory alarm | Unbounded outstanding publishes | Rate limits, flow control |
| Outbox cleanup purged `PENDING` | Broken retention query | Clean only terminal `SENT` carefully |

### 35.1. Three questions for fast triage

1. **Did the domain DB COMMIT?** If not, never treat the event as factual.
2. **Is there a durable outbox record?** If not, the order/event invariant broke.
3. **Did RabbitMQ accept the publication, and did the consumer process it?** Those are **two separate questions**; verify confirms/returns and inbox/business results independently.

## 36. Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Replacement |
| --- | --- | --- |
| SQL COMMIT then `basicPublish` without a durable record | Crash window loses event | Transactional outbox |
| Publishing before DB COMMIT | Ghost events | Outbox inside local transaction |
| Assuming one `@Transactional` over publish + SQL is atomic | Two separate resource managers | DB transaction for domain + outbox |
| Relying solely on `AFTER_COMMIT` callbacks | Not crash-durable | Outbox/CDC |
| Turning on publisher confirms alone | Leaves pre-publish gap open | Outbox + confirms |
| Checking confirm ACK without returns | Unroutable messages can still ACK | Mandatory returns |
| Marking `SENT` before publisher confirm | Risk of lost events | Mark after ACK + routable |
| Deleting rows after confirm timeout | `UNKNOWN` might have been accepted | Retry with stable event ID |
| Generating new `eventId` on retry | Consumers cannot dedupe | Reuse original event ID |
| Lacking lease recovery | Crashed workers strand `IN_FLIGHT` rows | Claim/lease/fencing |
| Updating `SENT` without token guard | Stale workers overwrite active owners | Compare-and-set claim token |
| Consumer ACK before DB commit | Crashes drop work | Commit then ACK |
| Deduping by `redelivered`/delivery tag | Not logical event identity | Transactional inbox |
| Storing dedupe state in RAM only | Lost on restarts | DB unique constraints |
| Equating `outbox.SENT` with `Order.PAID` | Publishing is not completion | Saga/result events |
| Ignoring aggregate versions | Event B applies before Event A | Version gate |
| Keeping outbox forever with no cleanup | Bloat on DB/indexes/autovacuum | Retention/archiving |
| Purging stale `IN_FLIGHT` rows blindly | Drops unsent events | Lease retry/reconciliation |
| Retrying broken routes silently | Permanent `NO_ROUTE` | Alert/ERROR owner |
| Releasing millions of queued events at once | Overloads broker/downstream | Throttled catch-up |
| Replaying DLQ without payment checks | Double charges | Business idempotency |
| Treating CDC as end-to-end exactly-once | Connectors and sinks retry too | Consumer inbox |
| Testing only the happy path | Misses failure windows | Fault injection |

## 37. Review Questions

1. What is a dual write in an Order Service backed by PostgreSQL and RabbitMQ?
2. Which failure window appears when DB COMMIT precedes broker publish?
3. If you publish before DB COMMIT and the DB rolls back, what can consumers observe?
4. Why doesn't Spring `@Transactional` atomically commit across RabbitMQ?
5. What does `@TransactionalEventListener(AFTER_COMMIT)` solve, and what does it leave unsolved?
6. What do publisher confirms cover? Do they cover consumer ACKs?
7. Why can a publisher ACK arrive even when zero queues received the message?
8. What failure type do `mandatory=true` and `basic.return` uncover?
9. Does `mandatory` prove all required subscribers received an event?
10. Why is a publisher timeout usually classified as **UNKNOWN**?
11. Why can retrying an `UNKNOWN` publish produce two broker messages both marked `redelivered=false`?
12. Which business object must a transactional outbox share a transaction with?
13. If the DB transaction rolls back, what must happen to the outbox record?
14. Why should event payloads be point-in-time snapshots with schema versions?
15. What responsibilities does a dispatcher have beyond calling `convertAndSend`?
16. Which race condition does `FOR UPDATE SKIP LOCKED` mitigate?
17. Why are `claim_token` and `lease_until` needed?
18. Can duplicates still be published when two workers use proper leases and fencing?
19. Does `SENT` mean Billing completed payment?
20. Should consumer manual ACK run before or after DB COMMIT?
21. What primary key does a transactional inbox need to dedupe?
22. Why shouldn't `redelivered` or delivery tags be used for business deduplication?
23. Does a database inbox prevent an external payment API from charging twice?
24. How should consumers handle version 2 arriving ahead of version 1?
25. Why can multiple dispatcher instances scramble publish order?
26. Can an HTTP idempotency key replace an outbox?
27. Does a Saga automatically solve dual writes inside individual services?
28. How does a CDC outbox differ from SQL polling outbox?
29. How does a 10-minute blocked broker affect outbox size?
30. When should an outbox row move to `ERROR` instead of retrying forever?
31. Why shouldn't `PENDING`/`IN_FLIGHT` rows be deleted merely to save disk space?
32. Which fault-injection test proves no event is lost when crashing right after DB COMMIT?
33. Which fault-injection test proves the consumer inbox works?
34. Why must teams monitor both outbox metrics and business workflow metrics?
35. Under what conditions can a system pragmatically claim **at-least-once event publication**?

## 38. Pre-Production Checklist

- [ ] Every business transaction needing an event writes the outbox in the **same DB transaction**.
- [ ] Never publish to RabbitMQ before SQL COMMIT and claim atomic consistency.
- [ ] Never rely solely on `@TransactionalEventListener(AFTER_COMMIT)` as the durable guarantee.
- [ ] Stable `eventId`, `aggregateId`/`aggregateVersion`, schema version, and payload snapshots are present.
- [ ] Unique constraints cover logical event IDs and HTTP idempotency request keys where needed.
- [ ] Outbox state machine distinguishes PENDING/IN_FLIGHT/SENT/ERROR.
- [ ] Dispatcher claims via locking/leases with fencing tokens.
- [ ] Leases include timeouts/renewals and worker crash recovery.
- [ ] Backoff/cap/jitter enforced; no tight-loop retries when broker is down.
- [ ] Correlated publisher confirms enabled.
- [ ] Mandatory returns enabled and checked; ACK + return never marks `SENT`.
- [ ] Destination exchanges/queues/bindings provisioned and explicitly versioned.
- [ ] Required subscriber routes monitored; never treat `mandatory` as all-subscriber delivery proof.
- [ ] Messages are persistent and queues are durable/quorum per SLA.
- [ ] `UNKNOWN` publish outcomes retry with the same `eventId`.
- [ ] Bounded in-flight publishes, rate limits, and flow-control handling in place.
- [ ] Dispatcher marks `SENT` only against a valid matching claim token.
- [ ] Never conflate outbox `SENT` with business `PAID`/`CONFIRMED`.
- [ ] Consumers ACK only after DB commit / durable handoff.
- [ ] Consumers implement a transactional inbox keyed by unique event ID.
- [ ] External APIs enforce provider idempotency keys and reconciliation.
- [ ] Per-aggregate ordering/version gates enforced where workflow demands order.
- [ ] DLQ/parking, retention policies, and audited replay procedures exist.
- [ ] Reconciliation monitors unfinished business workflows.
- [ ] Monitoring tracks outbox `PENDING`/`IN_FLIGHT`/`ERROR`/oldest age.
- [ ] Monitoring tracks publisher ACK/NACK/UNKNOWN/RETURN and stale claims.
- [ ] Monitoring tracks Billing/Inventory Ready/Unacked, inbox duplicates, and business completion.
- [ ] Capacity plans cover PostgreSQL WAL/outbox backlog during broker outages.
- [ ] `SENT` retention/archiving rules exist without dropping uncompleted rows.
- [ ] DB backups/replication and strict outbox access permissions configured.
- [ ] Migration plans handle schema/event contract and routing topology changes.
- [ ] Tested crashes before/after DB COMMIT, publisher ACK, and mark SENT.
- [ ] Tested lost confirms, mandatory returns, stale tokens, and lost consumer ACKs.
- [ ] Tested HTTP idempotency and event version gaps.
- [ ] Fault injection strictly restricted to isolated environments, never production or shared clusters.
- [ ] PII/secrets kept out of logs, metrics, and unmanaged DLQs.
- [ ] Runbooks, owners, and alert SLOs defined for both publication and business workflows.

## 39. Conclusion

**Writing to a database and publishing to RabbitMQ** is not a single atomic operation. If DB COMMIT happens first, the process can crash before publishing and lose the notification. If the broker accepts the message before DB COMMIT and the DB rolls back, consumers process a ghost event. Publisher confirms, channel transactions, or a standalone `@Transactional` annotation **cannot close both windows**.

Transactional outbox reframes the problem:

1. **Order state and outbox event intent COMMIT together in one SQL transaction.**
2. An independent dispatcher claims records, publishes persistent messages, and verifies **confirm ACK + no mandatory return**.
3. On ambiguous outcomes ⇒ **keep the record and retry with a stable event ID**.
4. Claim leases and fencing shield state from stale workers without eliminating duplicate publications.
5. Consumers rely on a **transactional inbox** and ACK only after DB COMMIT to avoid double-applying effects.
6. End-to-end business workflows require **result events/Sagas, version guards, and reconciliation**; outbox `SENT` is not business completion.
7. Teams monitor oldest unsent age, routing errors, duplicate ratios, backlogs, and business pending ages.

A resilient design never promises everything executes only once inside RabbitMQ. It guarantees **intent is never forgotten after commit**, ambiguous failures are safely recoverable, and retries never corrupt business state.

### Official References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — RabbitTemplate and Correlated Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — Explicit Locking (SKIP LOCKED)](https://www.postgresql.org/docs/current/explicit-locking.html)
