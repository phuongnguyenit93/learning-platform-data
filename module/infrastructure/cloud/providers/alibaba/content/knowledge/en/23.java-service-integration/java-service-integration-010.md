# Recording Business Events Consistently with the Transactional Outbox on Alibaba Cloud

A user pays for an order in a Spring Boot application running on Alibaba Cloud ACK. The backend must **persist the order status to ApsaraDB RDS for MySQL** while **publishing `OrderPaid` to ApsaraMQ for RocketMQ** for logistics, loyalty points, and notifications. If the database write succeeds and the broker fails, the event can be lost. If the message is published first and the RDS transaction rolls back, downstream services may ship an unpaid order. This is the **dual-write problem**: two independent stores cannot participate in a single ACID transaction automatically.

The **Transactional Outbox** pattern solves this by writing **the business state change and a pending event record inside the same local database transaction**. An independent relay reads committed events and publishes them to the broker; once publishing succeeds, the relay marks/checkpoints the record. Valid events can therefore be **eventually delivered once the broker recovers**, without dragging the broker into the RDS transaction.

However, an Outbox generally guarantees **at-least-once delivery**, not **exactly-once side effects**: the broker may store a message whose acknowledgment gets lost, causing the relay to republish and consumers to receive duplicates. Accordingly, this lesson covers **producer outbox, relay mechanics, RocketMQ consumer idempotency, ordering, observability, reconciliation**, and operational limits.

This lesson belongs to the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module: integrating Java/Spring Boot systems with RDS, VPC, ECS/ACK, ApsaraMQ, Data Transmission Service (DTS), RAM, SLS, ARMS, and cost governance. The design targets safe, scalable, recoverable, testable deployments without sacrificing business correctness for tidy dashboards.

> **Scope and Reference Date: 2026-11-29.** Examples use Java 17+, Spring Boot 3.x, MySQL 8–compatible RDS MySQL, RocketMQ 5.x, and conditional DTS capabilities. Verify versions, regions, instance types, broker topic `MessageType`, IAM/ACLs, and pricing against actual products. All examples target **lab environments**; never drop tables, emit production messages, or alter production RDS settings without approval.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Analyze the **DB → MQ dual-write** failure mode and distinguish an Outbox from publishing inside a transaction or right after commit.
2. Design an Outbox schema with **`eventId`, `aggregateId`, `aggregateVersion`, `payload`, `schemaVersion`, transition states, `attempts`, and lease/fencing**.
3. Write **`orders` + `outbox_events`** in a single ApsaraDB RDS transaction using Spring **`@Transactional` and `JdbcTemplate`/JPA**.
4. Explain why **`@TransactionalEventListener(AFTER_COMMIT)`** or post-commit RocketMQ callbacks **do not automatically form a durable Outbox**.
5. Build a safe **polling relay** using **`SELECT ... FOR UPDATE SKIP LOCKED`**, bounded batches, retry/backoff, leases, and optimistic fencing.
6. Prove that a **lost broker ACK** can still produce duplicates even with a proper Outbox; implement idempotent consumers with unique `eventId` constraints.
7. Handle **per-aggregate ordering** across multiple publishers and understand why `SKIP LOCKED` can publish **version 2 before version 1**.
8. Compare an **application poller** against **DTS RDS MySQL → RocketMQ CDC**, understanding binlog retention, topic types, and ordering constraints.
9. Distinguish **RocketMQ normal/ordered/transactional messages**, 5.x `MessageGroup`, and choose appropriately for an Outbox.
10. Design **retries, poison events, DLQ, replays, retention, reconciliation, metrics, SLOs, RAM/VPC/security, cost**, and fault-injection tests.

## 2. Why Do We Need a Transactional Outbox?

### 2.1 Failure When Writing DB First, Publishing Message Second

~~~mermaid
sequenceDiagram
  participant C as Client
  participant API as Spring Boot Order API
  participant DB as RDS MySQL
  participant MQ as RocketMQ
  C->>API: Confirm payment
  API->>DB: BEGIN + UPDATE order=PAID
  DB-->>API: COMMIT OK
  API->>MQ: Send OrderPaid
  MQ--xAPI: Broker unavailable / timeout
  Note over API,DB: Order PAID persists
  Note over MQ: No reliable event handoff
~~~

If the process crashes after **COMMIT** and before `send`, no durable record remains to retry `OrderPaid`. Relying on the client request to retry is **unreliable**: the user may see an HTTP timeout and not retry, or retrying may trigger unwanted side effects.

### 2.2 Failure When Publishing Message First, Committing DB Second

~~~mermaid
sequenceDiagram
  participant API as Spring Boot Order API
  participant MQ as RocketMQ
  participant LOG as Logistics Consumer
  participant DB as RDS MySQL
  API->>MQ: Send OrderPaid
  MQ-->>API: Send ACK
  MQ->>LOG: Deliver OrderPaid
  LOG->>LOG: Create shipment
  API->>DB: Update order in transaction
  DB--xAPI: Rollback (deadlock / invalid invariant)
  Note over LOG: Shipment created for unpaid order
~~~

Publishing before commit also cannot guarantee downstream sees consistent data. If a consumer queries RDS, it may read stale state or find no row yet.

### 2.3 Publishing to MQ Inside `@Transactional` Does Not Enroll It in the RDS Transaction

~~~java
@Transactional
public void payOrder(String orderId) {
    orderRepository.markPaid(orderId);
    rocketMqPublisher.publishOrderPaid(orderId);
}
~~~

`@Transactional` covers only database resources managed by the active transaction manager. A standard RocketMQ client **does not participate in the local JDBC transaction**. Three typical failures follow:

- **Broker ACKs then DB rolls back:** phantom event leaks outside the transaction.
- **DB commits after MQ send times out:** ambiguous broker side effect, or the app rolls back DB even though the broker already persisted the message.
- **Network I/O holds DB row locks:** long transactions raise lock waits, spike p99 latency, and trigger cascading failures.

### 2.4 Publishing from `AFTER_COMMIT` Still Has a Gap

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void whenPaid(OrderPaidEvent event) {
    rocketMqPublisher.send(event);
}
~~~

A post-commit listener prevents firing for rolled-back transactions, **yet it is not durable**: the process can crash between DB commit and the callback, or the send itself can fail while the payload exists only in memory. Adding `@Async` makes it even less of a durable queue. Persist an **Outbox row in the same commit as the domain write** (or use a transactionally equivalent CDC pattern).

## 3. End-to-End Outbox Architecture on Alibaba Cloud

~~~mermaid
flowchart LR
  CLIENT["Web / Mobile"] --> API["orders-api Spring Boot on ACK/ECS"]
  API --> TX["RDS ACID transaction"]
  TX --> ORD["orders table"]
  TX --> OUT["outbox_events table"]
  OUT --> RELAY["Outbox relay: Spring Boot poller"]
  RELAY --> MQ["ApsaraMQ for RocketMQ 5.x"]
  MQ --> SHIP["shipping-consumer"]
  MQ --> POINTS["loyalty-consumer"]
  MQ --> NOTIF["notification-consumer"]
  SHIP --> DEDUP1["RDS consumer inbox / idempotent state"]
  POINTS --> DEDUP2["RDS consumer inbox / ledger"]
  NOTIF --> DEDUP3["Provider send ledger"]
  OUT -. "Optional alternative" .-> DTS["DTS CDC relay"]
  DTS -. "One path only" .-> MQ
  API -. "Traces" .-> OBS["ARMS / SLS / CloudMonitor"]
  RELAY -. "Lag, retries" .-> OBS
  MQ -. "Retries / DLQ" .-> OBS
~~~

The **poller** path and **DTS CDC** path are **mutually exclusive relay options**—never run both on the same source unless you explicitly coordinate transitions and deduplication. If both poller and DTS publish the same outbox insert into the same topic, every event gets duplicated.

### 3.1 Guarantees at Each Boundary

| Boundary | Conditionally Guaranteed | Not Guaranteed Automatically |
| --- | --- | --- |
| Spring Boot → RDS | Domain `UPDATE` and outbox `INSERT` commit/roll back atomically | RocketMQ availability or publish |
| RDS → relay | Committed rows survive for retries given proper retention/backups | Continuous relay uptime or zero delay |
| Relay → RocketMQ | Relay can retry until receiving a broker send ACK | Exactly-once broker publication |
| RocketMQ → consumer | Delivery/retries within topic/consumer-group retention and limits | Exactly-once business side effects |
| Consumer → RDS/downstream | Local transaction + dedupe prevent duplicate DB writes | Exactly-once external HTTP/email calls |
| End-to-end | Eventual consistency with deadlines and bounded failure modes | Distributed ACID, zero lag, global ordering |

### 3.2 What Identifiers Does a Logical Event Need?

~~~json
{
  "eventId": "7f4f62d4-2a1f-4a77-9ab5-441b10101010",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T05:30:00Z",
  "correlationId": "req-1001",
  "causationId": "payment-confirm-1001",
  "payload": {
    "orderId": "order-1001",
    "paymentStatus": "PAID",
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

**`eventId`** identifies the **logical event** across broker retries and replays; the **broker message ID** identifies only a single broker delivery attempt and changes on republish. **`aggregateId` + `aggregateVersion`** detect out-of-order arrivals and gaps; **`correlationId`** stitches distributed traces together and is not a consumer idempotency key.

## 4. Business Invariants to Protect

For an Order:

~~~text
PENDING --(payment confirmed)--> PAID --(shipping confirmed)--> SHIPPED

Business invariants:
  - One order cannot be charged twice for same operationId.
  - OrderPaid exists only if canonical order status became PAID.
  - Each logical state transition has stable aggregateVersion.
  - Consumers cannot apply a stale version over a newer one.
  - Notification failure must not roll back an already-paid order.
~~~

### 4.1 An Event Must Not Exist Before Domain State Commits

Inside the order update transaction, **derive the event payload from verified committed state**, never raw unvalidated client fields. If an order is already `PAID` and a client sends a duplicate paid callback, do not insert another `OrderPaid` event when business rules permit only one state transition.

### 4.2 Business Facts vs. Commands

| Kind | Examples | Meaning |
| --- | --- | --- |
| **Domain event/fact** | `OrderPaid`, `InventoryReserved` | A committed business fact |
| **Command** | `ReserveInventory`, `CapturePayment` | Request asking a recipient to attempt work |
| **Integration event** | `OrderPaidV1` | Public contract for external/other consumers |
| **Audit event** | `UserChangedAddress` | Historical trail; may contain sensitive data with separate retention |

Emit **`OrderPaid`** only when the authoritative payment source confirms payment succeeded. If the PSP capture response times out, transition the domain state to **`PAYMENT_RECONCILING`** rather than emitting a speculative `OrderPaid` just to "keep things moving."

### 4.3 Correctness Depends on Multiple Layers

**Outbox** ensures publish intent survives once the domain transaction commits. **Broker retry/retention** handles transport delivery. **Inbox/dedupe + state guards** protect side effects. **Reconciliation** catches edge cases exceeding retention or skipped deliveries.

No single Spring annotation, RocketMQ flag, or database index replaces all four layers.

## 5. ApsaraDB RDS MySQL Schema Design

### 5.1 `orders` and Request Deduplication Table

~~~sql
-- MySQL 8 lab only. Do not run on production RDS.
CREATE TABLE orders_demo (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  client_request_id VARCHAR(128) NOT NULL,
  status VARCHAR(24) NOT NULL,
  version BIGINT NOT NULL DEFAULT 0,
  total_minor BIGINT NOT NULL,
  currency CHAR(3) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_request (tenant_id, client_request_id),
  KEY idx_status (status)
) ENGINE=InnoDB;
~~~

**`client_request_id`** prevents two retried HTTP POSTs from creating two separate orders; in real systems, authenticate the tenant and **compare a request spec hash** so reusing the same key with a different payload returns `409 Conflict` rather than silently succeeding.

### 5.2 `outbox_events` Table

~~~sql
CREATE TABLE outbox_events_demo (
  event_id CHAR(36) COLLATE utf8mb4_bin NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  aggregate_type VARCHAR(64) NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  correlation_id VARCHAR(128) NULL,
  traceparent VARCHAR(128) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'NEW',
  attempts INT NOT NULL DEFAULT 0,
  available_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  claim_owner VARCHAR(128) NULL,
  claim_until DATETIME(6) NULL,
  fencing_version BIGINT NOT NULL DEFAULT 0,
  broker_message_id VARCHAR(128) NULL,
  last_error_code VARCHAR(80) NULL,
  last_error_summary VARCHAR(500) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  published_at DATETIME(6) NULL,
  UNIQUE KEY uq_event_version
    (tenant_id, aggregate_type, aggregate_id, aggregate_version, event_type),
  KEY idx_dispatch (status, available_at, created_at),
  KEY idx_claim (status, claim_until),
  KEY idx_aggregate_version
    (tenant_id, aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB;
~~~

**This schema targets a polling relay**, not strictly a **CDC-only relay**. For CDC, an **append-only** outbox emitting purely on `INSERT` avoids `PUBLISHED` `UPDATE` mutations that generate unwanted binlog update events. The **unique key** `(tenant_id, aggregate_type, aggregate_id, aggregate_version, event_type)` assumes each transition emits at most one event of a given type; if a transition can emit multiple events of the same type on one version, include an **event sequence** or `event_id` per business contract.

### 5.3 Relay States

| State | Meaning | Transition |
| --- | --- | --- |
| **NEW** | Committed row, not yet claimed | Picked up by relay |
| **CLAIMED** | Worker holds a lease and fencing version | Publish to broker |
| **RETRY** | Failed or ambiguous attempt waiting for backoff | Retried after `available_at` |
| **PUBLISHED** | Relay received broker send receipt/ACK and persisted it | Retained for audit, then archived per policy |
| **QUARANTINED** | Unrecoverable payload/schema/config error | Reviewed and replayed with operator approval |

**`PUBLISHED` does not mean all consumers have finished processing.** A consumer may still retry or land in a DLQ after the relay marks a row `PUBLISHED`. Monitor producer delivery and consumer business completion separately.

### 5.4 Transaction Constraints

- Business tables and the outbox table must live under the **same transaction manager and same RDS primary transactional database**.
- Use InnoDB transactional tables; never write the outbox through a **second `DataSource`** with its own transaction and pretend it is atomic.
- Never issue outbound RocketMQ sends inside the RDS transaction.
- Build/serialize the payload before or inside the transaction so serialization errors **roll back both the domain update and the outbox `INSERT`**.
- Keep RDS transactions short—no remote API calls or long locks that inflate p99 latency.
- Enforce least-privilege DB accounts across writer, relay, and consumer inbox; restrict `SELECT` on PII-bearing payloads.

## 6. Spring Boot `@Transactional`: Committing Domain and Outbox Together

### 6.1 Illustrative Maven Dependencies

~~~xml
<!-- POM assumes Spring Boot parent/BOM versions are pinned and security-reviewed. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

If using JPA, add `spring-boot-starter-data-jpa` and ensure **domain and outbox repositories** share the same `EntityManager` and transaction manager. We use Spring JDBC here to keep both SQL statements explicit. Never put DB passwords or RocketMQ credentials in `pom.xml`.

### 6.2 Sample Command Handler

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.Map;
import java.util.UUID;

@Service
public class PayOrderService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public PayOrderService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public String confirmPaid(String tenantId, String orderId,
                              String paymentOperationId) {
        // Business preconditions and PSP reconciliation are required
        // before calling this method; do not trust an unauthenticated callback.
        int updated = jdbc.update(
            "UPDATE orders_demo SET status='PAID', version=version+1 " +
            "WHERE tenant_id=? AND order_id=? AND status='PENDING'",
            tenantId, orderId);

        if (updated != 1) {
            throw new IllegalStateException(
                "Order missing or not in PENDING state");
        }

        Long version = jdbc.queryForObject(
            "SELECT version FROM orders_demo WHERE tenant_id=? AND order_id=?",
            Long.class, tenantId, orderId);

        Long amountMinor = jdbc.queryForObject(
            "SELECT total_minor FROM orders_demo " +
            "WHERE tenant_id=? AND order_id=?",
            Long.class, tenantId, orderId);
        String currency = jdbc.queryForObject(
            "SELECT currency FROM orders_demo " +
            "WHERE tenant_id=? AND order_id=?",
            String.class, tenantId, orderId);

        String eventId = UUID.randomUUID().toString();
        String payload;
        try {
            payload = mapper.writeValueAsString(Map.of(
                "eventId", eventId,
                "eventType", "OrderPaid",
                "schemaVersion", 1,
                "orderId", orderId,
                "aggregateVersion", version,
                "amountMinor", amountMinor,
                "currency", currency,
                "paymentOperationId", paymentOperationId));
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Serialize event failed", e);
        }

        jdbc.update(
            "INSERT INTO outbox_events_demo " +
            "(event_id,tenant_id,aggregate_type,aggregate_id," +
            "aggregate_version,event_type,schema_version,payload_json,status) " +
            "VALUES (?,?, 'Order', ?,?,'OrderPaid',1,?,'NEW')",
            eventId, tenantId, orderId, version, payload);

        return eventId;
    }
}
~~~

**Production hardening needed:** verify callback signatures and **`paymentOperationId` uniqueness** before marking `PAID`; handle duplicate callbacks idempotently; enforce tenant ownership/authorization. The snippet throws when status is not `PENDING` so both `UPDATE` and `INSERT` roll back; production code should return **already processed** when the same `paymentOperationId` matches verified state.

### 6.3 Why Sharing One Transaction Is Truly Atomic

~~~text
BEGIN
  UPDATE orders_demo SET status='PAID', version=version+1 ...
  INSERT outbox_events_demo(eventId, aggregateVersion, payload, NEW)
COMMIT

If UPDATE or INSERT fails:
  ROLLBACK both.

If process crashes after COMMIT:
  Both rows are durable and relay may publish later.
~~~

**Spring `@Transactional`** must execute through a real Spring proxy: public method invoked from another bean, never self-invocation, and never spawning an `@Async` thread expecting the transaction context to tag along. Also verify **rollback rules**: by default `RuntimeException`/`Error` roll back, whereas checked exceptions require explicit configuration.

### 6.4 Payload Snapshot vs. Aggregate ID Only

| Style | Pros | Risks |
| --- | --- | --- |
| **Event-carried state** | Consumer acts directly on the event without querying source DB | Larger schemas/PII exposure, stale snapshots on replay |
| **Thin event (ID/version)** | Minimal payload, better privacy | Consumers must call back to API/DB, adding coupling and latency |
| **Hybrid** | ID/version plus normalized essential fields | Requires versioning and access control |

`OrderPaid` should include **facts needed at commit time**, such as `orderId`, payment status, `amountMinor`, `currency`, and `aggregateVersion`—never card numbers, full addresses, or secrets. When consumers do query authoritative state back, they still must handle **races between an older event version and newer live state**.

## 7. Outbox Crash-Point Matrix

| Failure Point | Domain Row | Outbox Row | Broker | Recovery |
| --- | --- | --- | --- | --- |
| Before transaction | Unchanged | Absent | Not sent | Client retries with request idempotency |
| After `UPDATE`, before `INSERT` | Uncommitted | Uncommitted | Not sent | RDS rolls back both |
| After `INSERT`, before `COMMIT` | Uncommitted | Uncommitted | Not sent | RDS rolls back both |
| After `COMMIT`, before relay claim | Updated | `NEW` durable | Not sent | Relay picks up and sends |
| After relay claim, before send | Updated | `CLAIMED` | Not sent | Lease expires, reclaimed |
| Broker stores message, ACK lost | Updated | `CLAIMED`/`RETRY` | Received | Relay resends; consumer dedupes |
| Broker ACKs, relay crashes before `UPDATE` | Updated | `CLAIMED` | Received | Lease expires, resends; consumer dedupes |
| Relay `UPDATE PUBLISHED` succeeds | Updated | `PUBLISHED` | Received | Consumer processes or retries independently |
| Consumer commits DB, broker ACK lost | Updated | `PUBLISHED` | Redelivery | Consumer dedupes and ACKs next time |
| Consumer ACKs before external email sends | Updated | `PUBLISHED` | Redelivery uncertain | Design bug; use consumer outbox or ACK after durable handoff |

**Essential trade-off:** An Outbox cannot always tell a **lost broker ACK** apart from **broker never received it**. To avoid losing events, the relay republishes, yielding **duplicate delivery** resolved at the consumer via **`eventId`**.

### 7.1 At-Most-Once vs. At-Least-Once

~~~text
Mark PUBLISHED before send:
  Crash between mark and send -> message LOST

Send then mark PUBLISHED:
  Crash between send and mark -> message may DUPLICATE
  No permanent loss if event retained + replay worker works

Correct outbox delivery baseline:
  Send first, persist ACK marker second, accept duplicates.
~~~

**Never mark `PUBLISHED` merely upon enqueuing a `Future`** or before an async callback confirms the broker ACK. If publishing asynchronously, await the corresponding **`SendReceipt`** and handle timeouts/exceptions rather than equating local acceptance with broker durability.

### 7.2 Broker ACK Does Not Mean Consumer Commit

A RocketMQ `SendReceipt` returns a **Message ID**, indicating the broker accepted the message under your SDK/edition contract; it does not mean `shipping-service` created a shipment or sent an email. `PUBLISHED` is strictly a **producer-side** milestone; **consumer state** must be tracked separately.

## 8. Relay Polling with `SKIP LOCKED`

### 8.1 Why Must Workers Claim Rows Before Publishing?

If five ACK replicas run a scheduled query for `status=NEW` without locking or leasing, all five can grab and publish the same events simultaneously. Consumers can dedupe them, yet doing so **wastes QPS, budget, and creates lock contention**. Pollers must claim batches inside a short transaction, then publish to the broker outside any DB transaction.

### 8.2 Short-Transaction Batch Claim SQL

~~~sql
-- Poller for MySQL 8 / InnoDB. Must execute in explicit transaction.
START TRANSACTION;

SELECT event_id
FROM outbox_events_demo
WHERE
  (status IN ('NEW', 'RETRY') AND available_at <= UTC_TIMESTAMP(6))
  OR (status = 'CLAIMED' AND claim_until < UTC_TIMESTAMP(6))
ORDER BY created_at, event_id
LIMIT 50
FOR UPDATE SKIP LOCKED;

-- App loops selected event_id list, assigns same worker claim:
-- UPDATE ... SET status='CLAIMED', claim_owner=:worker,
-- claim_until=UTC_TIMESTAMP(6) + INTERVAL 30 SECOND,
-- fencing_version=fencing_version+1 WHERE event_id=:eventId;

COMMIT;
~~~

**`SKIP LOCKED`** avoids waiting on rows locked by another worker, fitting **queue-like tables** per the [MySQL SELECT reference](https://dev.mysql.com/doc/refman/8.0/en/select.html). However, by design it returns an **inconsistent view** and **does not preserve strict FIFO order**. Check replication mode and engine version, as MySQL warns `SKIP LOCKED` is unsafe under statement-based replication.

### 8.3 Reclaiming Expired Leases

If a worker crashes after claiming rows, they must not stay `CLAIMED` forever; once **`claim_until`** expires, another worker can reclaim the **same `eventId`**. `fencing_version` increments so the old owner cannot overwrite the new owner's completion status—though it cannot recall a message already sent to the broker.

~~~sql
-- Inside claim transaction:
UPDATE outbox_events_demo
SET status = 'CLAIMED',
    claim_owner = ?,
    claim_until = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 30 SECOND),
    fencing_version = fencing_version + 1,
    attempts = attempts + 1
WHERE event_id = ?;
~~~

In production, **standardize on UTC** across application, JDBC, and RDS sessions. Only issue this update for rows just locked via `SELECT ... FOR UPDATE` in the same transaction. Lease duration must exceed worst-case send timeouts/batch duration, or the worker must run **lease renewal**.

### 8.4 Never Hold a DB Transaction Open While Waiting on the Broker

~~~text
Claim transaction:
  SELECT FOR UPDATE SKIP LOCKED
  UPDATE lease/fence/attempts
  COMMIT (<short milliseconds>)

Outside DB transaction:
  RocketMQ send with bounded timeout

Completion transaction:
  UPDATE ... WHERE owner/fence matches
  COMMIT
~~~

Holding row locks across TCP send I/O means a broker outage can **exhaust RDS connections and trigger SQL lock waits**, cascading failures back into `orders-api`.

### 8.5 Completion SQL Guarded by Fencing

~~~sql
-- After broker send ACK; only the current owner/lease attempt may update.
UPDATE outbox_events_demo
SET status = 'PUBLISHED',
    published_at = UTC_TIMESTAMP(6),
    broker_message_id = ?,
    claim_owner = NULL,
    claim_until = NULL,
    last_error_code = NULL
WHERE event_id = ?
  AND status = 'CLAIMED'
  AND claim_owner = ?
  AND fencing_version = ?;
~~~

If `rowsUpdated == 0`, this worker was fenced out or another owner already finished the event; **do not overwrite**, increment a `stale_claim_completion` metric, and let reconciliation verify. Because the stale worker may still have sent a copy to the broker, consumers must handle duplicates.

### 8.6 When Send Fails or Times Out

~~~sql
-- Retry with backoff, conditional on same current claim.
UPDATE outbox_events_demo
SET status = 'RETRY',
    claim_owner = NULL,
    claim_until = NULL,
    available_at = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 15 SECOND),
    last_error_code = ?,
    last_error_summary = ?
WHERE event_id = ?
  AND status = 'CLAIMED'
  AND claim_owner = ?
  AND fencing_version = ?;
~~~

**15 seconds is illustrative**, not a RocketMQ default; production relays need exponential backoff with jitter, a max attempt/age threshold, and transition to **`QUARANTINED`** for unrecoverable errors. On a broker timeout, receipt is unknown; **keep the exact `eventId`** across every retry.

## 9. Spring Boot Relay Implementation: Transaction Boundaries

### 9.1 Abstractions

~~~java
public record ClaimedOutboxEvent(
    String eventId,
    String aggregateId,
    String eventType,
    String payloadJson,
    long aggregateVersion,
    long fencingVersion,
    String claimOwner) {}

public interface EventPublisher {
    // Throws if broker receipt was not conclusively observed.
    // Timeout may still mean broker accepted the message.
    String send(ClaimedOutboxEvent event) throws Exception;
}

public interface OutboxRepository {
    java.util.List<ClaimedOutboxEvent> claimBatch(
        String workerId, int maxItems);
    boolean markPublished(ClaimedOutboxEvent event, String brokerId);
    boolean scheduleRetry(
        ClaimedOutboxEvent event, String errorCode, long delayMillis);
}
~~~

A **broker abstraction** makes lost-ACK testing straightforward and cleanly separates Spring JDBC transactions from RocketMQ I/O. **`eventId`** never changes; `brokerId` may change on every send attempt.

### 9.2 Scheduler Relay: Sending Outside Transactions

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import java.util.List;
import java.util.UUID;

@Component
public final class OutboxRelay {
    private final String workerId = UUID.randomUUID().toString();
    private final OutboxRepository repository;
    private final EventPublisher publisher;

    public OutboxRelay(
            OutboxRepository repository, EventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "PT1S")
    public void publishPending() {
        List<ClaimedOutboxEvent> batch =
            repository.claimBatch(workerId, 50);
        for (ClaimedOutboxEvent event : batch) {
            try {
                String brokerId = publisher.send(event);
                if (!repository.markPublished(event, brokerId)) {
                    recordStaleCompletion(event.eventId());
                }
            } catch (Exception ex) {
                long delayMs = computeBoundedBackoffWithJitter(event);
                repository.scheduleRetry(
                    event, "BROKER_SEND_ERROR", delayMs);
            }
        }
    }

    private long computeBoundedBackoffWithJitter(
            ClaimedOutboxEvent event) {
        return 5000L; // Lab only; production uses persisted attempt count.
    }
    private void recordStaleCompletion(String eventId) {
        // Emit structured metric/log, without raw PII.
    }
}
~~~

**This is a skeleton with unimplemented interfaces**, not standalone runnable code. Scheduling requires `@EnableScheduling` or equivalent auto-configuration. Notice the timing pitfall: if a 50-event batch hits a 10-second send timeout per item, the loop can take 500 seconds—**a 30-second claim lease will expire long before the last item is sent**. Production code must **claim small batches / claim per item / renew leases** and bound send concurrency rather than copying these numbers verbatim.

### 9.3 `JdbcTemplate` Claim Gateway Skeleton

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.support.TransactionTemplate;
import java.util.ArrayList;
import java.util.List;

@Repository
public final class OutboxClaimGateway {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public OutboxClaimGateway(
            JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    public List<String> claimIds(String owner, int limit) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid batch size");
        }
        return tx.execute(status -> {
            List<String> ids = jdbc.queryForList(
                "SELECT event_id FROM outbox_events_demo " +
                "WHERE status IN ('NEW','RETRY') " +
                "  AND available_at <= UTC_TIMESTAMP(6) " +
                "ORDER BY created_at,event_id LIMIT " + limit +
                " FOR UPDATE SKIP LOCKED",
                String.class);
            for (String id : ids) {
                jdbc.update(
                    "UPDATE outbox_events_demo " +
                    "SET status='CLAIMED', claim_owner=?, " +
                    "    claim_until=DATE_ADD(UTC_TIMESTAMP(6), " +
                    "       INTERVAL 30 SECOND), " +
                    "    attempts=attempts+1, " +
                    "    fencing_version=fencing_version+1 " +
                    "WHERE event_id=?",
                    owner, id);
            }
            return new ArrayList<>(ids);
        });
    }
}
~~~

**This snippet only demos claiming IDs**: it omits reclaiming expired leases, loading full event payloads/fencing versions in the same snapshot, and production batch/lease math. Interpolating `limit` directly into SQL is safe in this example only because `1..50` is strictly validated as an integer; prefer bound SQL parameters where supported by the dialect/driver. The 30-second interval should align with real deadlines and lease renewal. Inside one transaction, `FOR UPDATE` guards claims from competing DB pollers, though it does not preserve aggregate ordering.

### 9.4 Keeping the Publisher Outside Domain Transactions

Run the relay on a **separate Deployment/worker pool** or dedicated Spring Boot scheduler service. The worker only needs read/write access on the outbox table and MQ publish permissions—**not write access to `orders`**. Separate DB accounts and RocketMQ permissions; use ACK RAM Roles for Service Accounts (RRSA) where IAM APIs are needed, and secrets/ACLs for brokers per edition and protocol.

## 10. RocketMQ 5.x Java Producer: `eventId`, Topics, and Keys

Per [RocketMQ 5.x Java examples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code), the gRPC SDK uses `org.apache.rocketmq:rocketmq-client-java` with `ClientServiceProvider`, `ClientConfiguration`, `Producer`, `Message`, and `SendReceipt`. Topics must exist beforehand with the matching **`MessageType`**. RocketMQ 4.x Remoting/HTTP SDKs have different APIs.

### 10.1 Minimal gRPC Producer

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import java.nio.charset.StandardCharsets;

public final class RocketMqEventPublisher
        implements EventPublisher, AutoCloseable {
    private final ClientServiceProvider provider =
        ClientServiceProvider.loadService();
    private final String topic;
    private final Producer producer;

    public RocketMqEventPublisher(String endpoints, String topic)
            throws ClientException {
        this.topic = topic;
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoints)
            // Public endpoints may require a credential provider according
            // to instance auth mode; never hardcode secrets in source.
            .build();
        this.producer = provider.newProducerBuilder()
            .setClientConfiguration(config)
            .setTopics(topic)
            .build();
    }

    @Override
    public String send(ClaimedOutboxEvent event) throws ClientException {
        Message msg = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(event.eventId())
            .setTag(event.eventType())
            .setBody(event.payloadJson().getBytes(StandardCharsets.UTF_8))
            .build();
        SendReceipt receipt = producer.send(msg);
        return receipt.getMessageId().toString();
    }

    @Override
    public void close() throws Exception {
        producer.close();
    }
}
~~~

**Pin the SDK version per the product version guide.** This adapter targets a **Normal message topic**, not FIFO. If strict per-order delivery is required, create a **FIFO topic** and call **`setMessageGroup(orderId)`**, enforcing the production ordering rules in Section 13. Never put usernames or passwords directly in Java source; internal VPC auth differs from public endpoints depending on edition—verify in the Console.

### 10.2 RocketMQ Message ID Is Not `eventId`

**`setKeys(eventId)`** helps Console lookup/correlation; **`eventId` must also live inside the JSON body/contract** because broker keys may not be exposed identically across all SDKs. When the relay republishes, the broker generates a **new `MessageId`**; consumers must deduplicate on the **logical `eventId`**.

~~~text
RDS Outbox eventId: e-1001
Broker send attempt 1: MessageId m-1 (ACK lost)
Broker send attempt 2: MessageId m-2 (ACK received)

Consumer may receive:
  m-1 with eventId=e-1001
  m-2 with eventId=e-1001

Inbox dedup key = (consumerName, e-1001)
NOT (consumerName, brokerMessageId)
~~~

### 10.3 Producer Lifecycle and Quotas

**Reuse the `Producer`** across sends instead of creating and closing one per outbox row; Alibaba Cloud RocketMQ 5.x docs recommend keeping producer counts minimal per topic/permissions. On ACK deploy/shutdown, **`preStop`/`SIGTERM`** must stop claiming new events, drain in-flight sends, persist fenced outcomes, and then close the producer.

Do not stack multi-layer SDK retries without multiplying **attempts × publish requests × duplicate probability**; both SDK producer retries and relay retries can compound. When an adapter hits a **send timeout**, treat the result as **`UNKNOWN`**, **do not mark `PUBLISHED`**, and retry with the same `eventId` within budget.

## 11. Consumer Idempotency: Inbox and Local Transactions

### 11.1 Broker Redelivery Is Normal

Per [RocketMQ 5.x Consumption Retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries), consumers receive redeliveries on failures or timeouts according to retry policies and consumer modes. Beyond broker retries, duplicates come from **producer retries, deploys/rebalances, cross-region failovers, and manual replays**. Thus **`eventId` must be the consumer's idempotency key**; never rely on the broker delivering once.

### 11.2 Inbox Schema and Projection

~~~sql
-- RDS MySQL lab. Each consumer business group keeps its own checkpoint.
CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id CHAR(36) COLLATE utf8mb4_bin NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  applied_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id),
  KEY idx_aggregate_version (consumer_name, aggregate_id, aggregate_version)
) ENGINE=InnoDB;

CREATE TABLE order_shipping_projection_demo (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  last_applied_version BIGINT NOT NULL DEFAULT 0,
  payment_state VARCHAR(24) NOT NULL,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

The **inbox** records processed events; the **projection** stores business state. Both must **commit in the same local transaction** when the side effect targets the database; when side effects span another system, add a **consumer outbox or remote idempotency key** to close the gap.

### 11.3 Consumer Processor Pattern

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ShippingEventHandler {
    private final JdbcTemplate jdbc;

    public ShippingEventHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderPaid event) {
        int inserted = jdbc.update(
            "INSERT IGNORE INTO consumed_events_demo " +
            "(consumer_name,event_id,aggregate_id,aggregate_version) " +
            "VALUES ('shipping',?,?,?)",
            event.eventId(), event.orderId(), event.aggregateVersion());

        if (inserted == 0) {
            // Duplicate logical event; previous transaction already committed.
            // In production validate prior record/body hash if conflict suspected.
            return;
        }

        // Simplified: update existing projection. If a projection can be absent,
        // create it atomically under unique key before applying.
        int updated = jdbc.update(
            "UPDATE order_shipping_projection_demo " +
            "SET payment_state='PAID', " +
            "    last_applied_version=? " +
            "WHERE order_id=? AND last_applied_version < ?",
            event.aggregateVersion(), event.orderId(),
            event.aggregateVersion());
        if (updated != 1) {
            // Transaction rolls back INSERT IGNORE as well.
            throw new IllegalStateException(
                "Projection missing or event stale/version mismatch");
        }
    }

    public record OrderPaid(
        String eventId, String orderId, long aggregateVersion) {}
}
~~~

**This is an educational demo**: `INSERT IGNORE` in MySQL can suppress non-duplicate warnings/constraint errors; production code should rely on **strict unique constraints + exact `DuplicateKeyException` handling** (or a verified UPSERT) and **validate the prior payload hash/aggregate version**. Furthermore, checking `last_applied_version < incoming` rejects stale events but **does not catch sequence gaps**; Section 13–14 address strict version sequencing. Ensure the projection row exists and ownership matches.

### 11.4 Why Inbox `INSERT` and Projection `UPDATE` Must Be Atomic

~~~text
Wrong:
  INSERT inbox COMMIT
  UPDATE projection (fails)
  Broker redelivers
  Inbox indicates already processed -> permanently skips effect

Correct:
  BEGIN
    INSERT inbox unique marker
    APPLY projection/ledger transaction
  COMMIT
  ACK broker
~~~

If `UPDATE projection` fails, transaction rollback also removes the inbox row so broker retries reprocess it cleanly. Conversely, if you **ACK before DB commit**, a crash marks the event done while the state update is lost.

### 11.5 External Side Effects: Email/SMS Are Outside the RDS Transaction

If a consumer inserts the inbox row and then calls an SMS provider inside the same RDS transaction:

- SMS sends, DB rolls back → broker retries → duplicate SMS sent.
- DB commits before the SMS call, process crashes → SMS never sends, yet inbox marks it done.

Better pattern: the consumer receives `OrderPaid` and writes **`notification_job` + inbox in one transaction**, and a notification worker calls the provider using a **provider idempotency key and reconciliation**. When a provider lacks deduplication/lookup APIs, outcomes can remain `UNKNOWN` requiring manual review—never promise "exactly-once email."

## 12. RocketMQ 5.x `PushConsumer`: ACK After Business Commit

### 12.1 Listener Adapter Wired to a Spring Service

~~~java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.consumer.ConsumeResult;
import org.apache.rocketmq.client.apis.consumer.FilterExpression;
import org.apache.rocketmq.client.apis.consumer.FilterExpressionType;
import org.apache.rocketmq.client.apis.consumer.PushConsumer;
import org.apache.rocketmq.client.apis.message.MessageView;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

public final class RocketMqShippingConsumer {
    public static PushConsumer start(
            String endpoints, String topic, String group,
            ShippingEventHandler handler,
            com.fasterxml.jackson.databind.ObjectMapper mapper)
            throws ClientException {
        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoints)
            .build();
        return provider.newPushConsumerBuilder()
            .setClientConfiguration(config)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(Collections.singletonMap(
                topic, new FilterExpression("*", FilterExpressionType.TAG)))
            .setMessageListener(view -> {
                try {
                    ByteBuffer data = view.getBody();
                    byte[] bytes = new byte[data.remaining()];
                    data.get(bytes);
                    String json = new String(bytes, StandardCharsets.UTF_8);
                    ShippingEventHandler.OrderPaid event =
                        mapper.readValue(json,
                            ShippingEventHandler.OrderPaid.class);
                    handler.apply(event);  // DB @Transactional completes here.
                    return ConsumeResult.SUCCESS;
                } catch (Exception ex) {
                    // Emit sanitized error metrics/logs. Do not ACK early.
                    return ConsumeResult.FAILURE;
                }
            })
            .build();
    }
}
~~~

This is a **5.x SDK API integration sample**; register the `PushConsumer` lifecycle (closing on shutdown), map JSON/schemas, and match endpoint authentication. **Never dispatch an async `Future` and return `SUCCESS` immediately**, or business commit failures happen after the broker thinks delivery succeeded. For FIFO topics, configure **ordered delivery** on the consumer group in the Console and process sequentially per group.

### 12.2 Retry Policies and Dead Letters

Returning **`FAILURE`** triggers 5.x retries. Notably, per [RocketMQ 5.x Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) (06/2026), **dead-letter message retention is OFF by default**, meaning messages exceeding max retries **may be discarded**. Therefore:

- Enable **Retain Dead-letter Messages** on the consumer group whenever recovery is required.
- Configure max retries/backoff to match downstream capacity, separating transient vs. permanent errors.
- Govern the DLQ topic/retention, permissions, owners, and alerts.
- **Replays preserve the original `eventId`** even though the broker assigns a new Message ID; never invent a new business event.
- Do not blindly loop replays back into the same topic while the schema is still broken—that creates a retry storm.
- Monitor **oldest pending / last applied `aggregateVersion`**, because skipping a poisoned event can leave a projection missing a step.

### 12.3 ACK Semantics

~~~text
Broker -> Consumer listener
  Deserialize and validate schema
  BEGIN local DB transaction
    Check/insert inbox eventId
    Apply business effect / projection guarded by version
  COMMIT local DB transaction
  return ConsumeResult.SUCCESS

If DB commit fails:
  return FAILURE, expect retry.
~~~

If the **client returns `SUCCESS` but the ACK packet drops**, the broker redelivers and the inbox deduplicates cleanly. Consumer processing modes and retry limits differ between `PushConsumer`/`SimpleConsumer` and gRPC vs. Remoting; never copy 4.x config into 5.x without testing.

## 13. Enforcing Per-Aggregate Ordering and the `SKIP LOCKED` Trap

### 13.1 Domain Order vs. Broker Order

An order progresses:

~~~text
DB commits:
  order-1001 v7 -> OrderPaid
  order-1001 v8 -> OrderShipped

Outbox rows:
  e7 aggregateVersion=7
  e8 aggregateVersion=8

Desired consumer application:
  v7 applied before v8
~~~

If two pollers claim and publish concurrently:

~~~mermaid
sequenceDiagram
  participant RDS as RDS Outbox
  participant A as Relay A
  participant B as Relay B
  participant MQ as RocketMQ FIFO
  A->>RDS: Claim e7
  Note over A: slow network / timed out
  B->>RDS: SKIP LOCKED e7; claim e8
  B->>MQ: Publish e8 (group order-1001)
  MQ-->>B: ACK
  A->>MQ: Publish e7 (same group)
  MQ-->>A: ACK
  Note over MQ: Broker stored e8 before e7
~~~

**A FIFO topic cannot repair out-of-order publishing.** Per [RocketMQ 5.x Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1), strict production order requires **the same `MessageGroup`, a single producer, and serial sending** for that group. Concurrent producers/threads on one group do not guarantee broker arrival order.

### 13.2 Design Options

| Strategy | Benefits | Trade-Offs |
| --- | --- | --- |
| **No strict ordering needed**: normal MQ + version guard | Simple, high throughput | Consumers handle stale/gap/reconciliation |
| **Single sequential relay** for all events | Easy publish order control | Bottleneck, lower availability |
| **Partitioned relay by `aggregateId`** | Parallel across aggregates, serial within each | Complex shard leasing/ordering/fencing/cutover |
| **CDC/DTS routing per aggregate** | Removes app poller, tracks DB commit stream | DTS ordering limits, binlog retention, cost |
| **Consumer sequence guard + retry holding area** | Prevents stale overwrites despite broker reordering | Requires pending holding storage / gap recovery |

### 13.3 A Production Pattern for FIFO

1. Compute **`stable shard = hash(tenantId + aggregateId) % N`** at outbox insertion time and store `shardId`.
2. Assign **one shard owner via DB lease/fencing** responsible for publishing events in that shard serially.
3. Each aggregate always maps to the **same shard**; outbox ordering comes from the **canonical RDS write sequence**, not just wall-clock timestamps.
4. Each shard owner publishes **serially**, awaiting each `SendReceipt` before sending the next event.
5. For RocketMQ 5.x FIFO, set **`MessageGroup = aggregateId`** with ordered topic and consumer group settings.
6. On owner failover, the new owner **must not skip unconfirmed events**; it may republish `e7` before sending `e8`, and consumers dedupe `e7`.
7. Scaling shards up or down requires a cutover/resharding plan; changing hashes mid-flight while an old owner is sending breaks ordering.

**Do not equate application shard count with RocketMQ physical queue count**—broker `MessageGroupHash` and physical queues have separate semantics. Application shard ID is a relay coordination boundary; RocketMQ `MessageGroup` is the broker ordering boundary.

### 13.4 Version Guards and Gap Detection at the Consumer

~~~text
Projection lastAppliedVersion = 7
Incoming:
  v7 same eventId -> duplicate, ACK
  v6 -> stale, skip or quarantine with evidence
  v8 -> apply if event schema/stream expects contiguous versions
  v9 -> GAP: missing v8; hold/retry, do not overwrite state
~~~

If the outbox emits only **a subset of domain transitions** (for instance, `v8` updated a billing address with no shipping event), a shipping consumer cannot expect contiguous `aggregateVersion` increments. Use a **per-consumer-stream event sequence** or an **explicit expected predecessor**, plus metadata for filtered transitions, rather than treating every version gap as a failure when the stream allows skips.

### 13.5 Poison Messages and Head-of-Line Blocking

An ordered FIFO consumer blocks subsequent messages in the same group while retrying a failed event. Exceeding max retries may skip/discard the event or move it to the DLQ depending on policy. Maintain **inbox gap alerts, DLQ ownership, version-guarded replay**, and downstream projection verification after recovery.

## 14. Payload Contracts: Schema Versioning and Compatibility

### 14.1 Integration Event Contract

~~~json
{
  "eventId": "12dfb1da-0134-4a3f-b6fd-778bb4440099",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T05:30:00Z",
  "correlationId": "req-1001",
  "data": {
    "orderId": "order-1001",
    "paymentOperationId": "pay-1001",
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

Separating **metadata** from **`data`** lets consumers inspect `eventType` and `schemaVersion` before executing business logic. Represent money as **integer minor units + currency** (or exact decimals with rounding rules), never binary `float`/`double`.

### 14.2 Schema Evolution

| Change | Compatible? | Recommendation |
| --- | --- | --- |
| Add optional field with default | Usually yes | Consumers ignore unknown fields when policy permits |
| Rename field or change `orderId` type | Likely breaking | Increment `schemaVersion` / new `eventType` |
| Remove field still used by consumers | Breaking | Deprecate and dual-read before removal |
| Change meaning of amount/currency | Severely breaking | New contract version; leave historical data intact |
| Change `eventId` on replay | Breaks semantics | Always preserve logical `eventId` |
| Add `traceId`/PII | Security/retention impact | Restrict sensitive fields |

**A schema registry alone does not prove business compatibility**; maintain contract tests between producer and every consumer (logistics, points, notifications). Stored outbox rows can sit for days and **must remain readable after new code rolls out**.

### 14.3 Immutable Event Payloads

Never mutate **`payload_json`** inside `NEW`/`RETRY` outbox rows when a schema changes just to "make it match the latest version": an event is an immutable snapshot of a committed fact. If a payload contains a bug, **quarantine, audit, emit a compensating/correction event**, or replay per policy rather than silently rewriting history.

### 14.4 Event Time, Processing Time, and Timezones

- **`occurredAt`**: when the domain transition committed, in UTC ISO-8601.
- **`created_at`/outbox time**: DB insert timestamp.
- **`published_at`**: when the broker ACK was persisted; may lag `occurredAt` by hours or days.
- **`consumedAt`**: when the consumer committed its effect.

If event `e7` retries a day later, **never overwrite `occurredAt` with the retry timestamp**. Rely on `eventId`/`aggregateVersion` for causality and **end-to-end lag** for alerting.

## 15. Poller vs. DTS CDC: Two Ways to Stream Outbox Rows from RDS to RocketMQ

### 15.1 Comparison

| Criterion | **Application Poller** | **DTS RDS → RocketMQ CDC** |
| --- | --- | --- |
| Source read | SQL `SELECT`/claim on outbox table | MySQL binlog via DTS |
| Setup | Spring Boot worker, DB grants, ACK/ECS | DTS task, source/target access, mapping |
| Latency | Driven by poll interval, batch size, load | Driven by binlog stream and DTS lag |
| Publish marker | `UPDATE PUBLISHED` + receipt in RDS | DTS checkpoint + broker/consumer evidence |
| Failure recovery | Leases, retry/reclaim, quarantine | DTS task resume/restart, binlog retention |
| Ordering | Requires per-aggregate publisher design | Configurable DTS message partition routing |
| Replay | Retained RDS outbox rows | CDC offsets/backfill per DTS capabilities |
| RDS load | Explicit queries, indexes, `UPDATE`s | Binlog retention/read I/O, initial snapshot |
| Operational ownership | Java / SRE team | Data platform / DTS + messaging teams |
| Cost | ECS/ACK workers + RDS queries + MQ | DTS task fees + RDS/binlog + MQ |
| Best fit | Need custom retry/delivery/inspection logic | Want to eliminate app polling via managed CDC |

**Neither is universally "correct."** Pollers excel when you want per-event retry governance and explicit publish status in RDS; DTS shines when a data/ops team runs CDC and **DB row-to-integration-event mapping** is clean.

### 15.2 What Does DTS Support?

Alibaba Cloud documentation (updated 2026-07-17), [Synchronize data from RDS for MySQL to ApsaraMQ for RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance), notes:

- Source can be **ApsaraDB RDS for MySQL** or supported self-managed MySQL.
- Destination must be a **non-Serverless RocketMQ instance** for this documented scenario.
- RocketMQ **5.x topic type Ordered Message** (referred to as FIFO/ordered in RocketMQ docs); **4.x topic type Partitionally Ordered**.
- Source table requires an appropriate **primary key / unique key**.
- **`binlog_row_image=FULL`** is required by precheck; self-managed MySQL also requires **`binlog_format=ROW`**.
- Local binlogs on RDS MySQL must be retained at least **3 days** (**7 days recommended**); self-managed MySQL requires at least **7 days** per the docs.
- Verify region, engine version, DDL restrictions, VPC/whitelist networking, and DTS task quotas.

These constraints apply **specifically to this DTS scenario**—never assume every RocketMQ Serverless tier, region, or column type is supported.

### 15.3 CDC Should Watch Only the Outbox, Not Raw `orders`

~~~text
RDS transaction:
  UPDATE orders
  INSERT outbox_events_append_only(eventId, aggregateId, payload ...)
COMMIT

RDS binlog:
  change record for INSERT outbox event
  (other business-table updates exist, but are not subscribed here)

DTS:
  subscribe only outbox INSERT changes (where supported)
  route to appropriate ordered topic

Consumer or transformer:
  unwrap CDC envelope
  validate eventId/schemaVersion
  apply idempotently
~~~

Never sync raw PII-heavy business tables straight into RocketMQ. A **CDC outbox payload** may be a **database row-change envelope** rather than your clean Integration Event JSON; verify the mapping or deploy a **transformer** to emit the canonical contract. If the table also gets `PUBLISHED`/`RETRY` updates, DTS can emit `UPDATE` messages too; use an **append-only table** or DML filters so status updates do not turn into spurious domain events.

### 15.4 Historical Events When Creating a DTS Task

Choosing **full initialization + incremental sync** can backfill old outbox rows to the broker upon task creation, causing **mass backfill duplicates**. Always:

1. Configure **start position / initial sync policy** carefully per DTS features.
2. Establish a **cutover watermark** and exact scope to avoid publishing stale historical rows.
3. Keep consumer `eventId` deduplication active across migration.
4. Reconcile source outbox counts/checksums against broker/consumer totals.
5. Run either the poller or DTS exclusively during controlled cutover—never both publishing the same event concurrently.

### 15.5 CDC Does Not Mean Global Ordering Across All Rows

[DTS Message ordering strategies for RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/rules-of-the-ordered-messages-delivered-to-rocketmq) (03/2026) distinguishes:

| DTS Strategy | Ordering Scope | Cost / Performance |
| --- | --- | --- |
| **Unified partition 0** | All table changes/DDL in source order in a single partition | Throughput bottleneck |
| **Hash database+table** | Per-table order, no cross-table ordering guarantee | Better than single partition |
| **Hash specified column** | Per-record/key order based on column routing | High throughput, narrow ordering scope |

**Crucial detail:** If your Outbox primary key is **`eventId`** (unique per event) and DTS hashes by **primary key** by default, events `v7` and `v8` **for the same `orderId`** can route to different partitions and lose **per-order ordering**. Route by column **`aggregate_id`** where supported, or rely on application version guards and gap runbooks. DTS docs explicitly note **eventual consistency only** and warn that resizing destination instance specs can alter ordering.

### 15.6 DTS Backfill and Expired Binlogs

If a DTS task stays broken longer than local binlog retention:

- Required CDC records may be purged from RDS binlogs.
- The task cannot resume from its old checkpoint and requires controlled resync/backfill.
- If the app already deleted or archived outbox rows, reconstructing integration events may be impossible.
- Ops must align **binlog retention, task lag alerts, and durable recovery archives** with RPO/RTO.

**Never purge outbox rows merely because the DTS task shows `Running`**: `Running` does not prove consumers received or applied every event.

## 16. RocketMQ Transactional Messages vs. Transactional Outbox

### 16.1 Both Solve Dual-Write, with Different Mechanics

Alibaba Cloud ApsaraMQ for RocketMQ 5.x offers **Transactional Messages** using **half messages**, local transactions, and a **transaction status checker**. Per [RocketMQ 5.x transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) (03/2026):

~~~text
Transactional Message:
  1. Producer sends half message to RocketMQ.
  2. Broker persists half message, not visible to consumers.
  3. Producer executes local DB transaction.
  4. Producer commits/rolls back transactional message.
  5. Broker checks local transaction status if commit result is missing.

Transactional Outbox:
  1. App commits DB domain row + outbox row in one local transaction.
  2. Relay/CDC later reads committed outbox event.
  3. Relay publishes normal or ordered message.
  4. Broker/consumer retries, consumer dedups.
~~~

### 16.2 Comparison

| Criterion | Outbox | RocketMQ Transactional Message |
| --- | --- | --- |
| Durable intent record | RDS outbox row | Broker half message + local transaction status |
| Crash recovery mechanism | Relay / backfill logic | Broker transaction-check callbacks |
| Requires durable local state? | Yes, the outbox table | Yes, state queried by the checker to return commit/rollback |
| Broker portability | Flexible across adapters/CDC | Coupled to RocketMQ transactional message API |
| Consumer correctness | Still needs idempotency | Still needs idempotency |
| Observability | Outbox lag, retries, publish receipts | Half-message / transaction-check / commit metrics |
| RDS integration | Pure local transaction | Producer executes local tx + lookup on check |
| Best fit | Multi-service integration, audit/replay without MQ-coupled tx | Producers tightly bound to RocketMQ with well-tested checkers |

**Do not blindly stack both patterns**: publishing an already-committed outbox event via a RocketMQ half message adds complexity without removing consumer duplicates. Evaluate 5.x message types, retry semantics, SDK support, and operational ownership before deciding.

### 16.3 Limits to Understand

- Broker transactional messages coordinate only **broker message visibility and local transaction status**—they never make logistics, loyalty points, and SMS a single distributed ACID transaction.
- Transaction checkers must **query durable committed state** after a crash, never an in-memory thread-local flag.
- Half messages and check retries have **timeouts and caps**; verify discard/expiry policies if the broker gets no timely answer.
- With an Outbox, relays publish **`Normal` or `FIFO`** messages as needed rather than requiring a `Transaction` topic.
- In both models, consumers committing to RDS before losing an ACK still produce duplicates.

## 17. Retries, Backoff, DLQ, and Quarantine Across Layers

### 17.1 Producer Retries Differ from Consumer Retries

| Layer | Unit of Retry | Example Failure | Recovery Mechanism |
| --- | --- | --- | --- |
| **API command** | Client HTTP request | 504 after domain commit | `Idempotency-Key` + order state lookup |
| **Outbox relay** | Event publish attempt | Broker 503 / send timeout | Same `eventId`, backoff, lease/fencing |
| **RocketMQ broker** | Delivery attempt | Consumer `FAILURE` | Retry/DLQ per group policy |
| **Consumer local DB** | Transaction attempt | Deadlock / lock wait timeout | Rollback, bounded retry |
| **External provider** | SMS/email/API call | Timeout with ambiguous effect | Provider idempotency / status lookup |
| **Reconciliation** | Read/check/backfill | Missing processed event | Controlled replay / correction |

Never enable unbounded retries at **all five layers simultaneously**. One event from `orders-api` multiplied by 3 relay retries × 16 broker deliveries × 3 HTTP retries turns into unexpected load and cost. Design a cohesive **retry budget** matching correctness, latency, and downstream capacity.

### 17.2 Transient vs. Permanent Errors

| Transient | Permanent or Needs Review |
| --- | --- |
| Broker unavailable, temporary 429/throttling | Unknown `schemaVersion` |
| TCP reset, ambiguous send timeout | Unparseable JSON |
| Temporary RDS deadlock | Persistent wrong topic or producer ACL denial |
| Brief HTTP 503 | Missing required payload field |
| Brief Redis/Tair overload | Illegal business state transition |
| Consumer rebalance / pod restart | `eventId` reused with a different payload |

Move permanent errors to **quarantine after a clear retry cap** and alert owners rather than polling every second forever. Keep retrying **ambiguous broker send timeouts** with the exact same `eventId`; consumer dedupe handles broker duplicates.

### 17.3 Poison Messages in Two Places

- **Outbox poison:** producer cannot serialize payload or broker rejects due to topic/size/auth; transition row to `QUARANTINED`, alert, fix, and replay/correct.
- **Consumer poison:** message was delivered, but schema or data invariants fail; broker retries up to its cap and routes to DLQ or discards per config.

If the producer marks `PUBLISHED` while the consumer lands in DLQ, the relay did its job accurately—downstream completion requires your **consumer DLQ runbook**.

### 17.4 Never Let a Poison Event Block an Aggregate Unattended

Under strict FIFO, a failing `v8` blocks `v9` until resolved or retry-exhausted. Operations must:

1. Alert by **`MessageGroup`/`aggregateId`** where business keys allow.
2. Preserve **`eventId`, payload hash, `schemaVersion`, and broker metadata** for triage.
3. Enable **DLQ retention** so exhausted retries are not silently discarded.
4. Never replay `v8` carelessly if `v9` somehow already applied—verify version guards first.
5. If an event must be skipped via business correction, emit an audited **compensating/correction event** instead of erasing records.

### 17.5 Bounded Backoff

~~~text
Illustrative relay retry schedule (not broker default):
  attempt 1: now
  attempt 2: after 2s + jitter
  attempt 3: after 5s + jitter
  attempt 4: after 15s + jitter
  attempt 5+: exponential up to bounded max, then quarantine/review

For every retry:
  Keep eventId, event type, aggregateVersion and payload immutable.
~~~

**Never use fixed 1 ms tight retries** while RocketMQ or RDS is overloaded. Recovery time depends on SLOs and retention: if events must publish within 30 seconds yet the broker is down for 10 minutes, alert the business owner rather than faking success.

## 18. Reconciliation: Proving Events Reached Their Destination

### 18.1 Three Outcome Layers

~~~text
Layer 1: Domain committed?
  RDS orders version/status + outbox row

Layer 2: Broker published?
  Outbox status=PUBLISHED / RocketMQ message trace/receipt

Layer 3: Consumer applied?
  Consumer inbox + business projection/ledger + downstream status
~~~

**Never rely solely on broker lag = 0**: events can be DLQ'd, discarded, acked before DB commit, or filtered out. Schedule reconciliation checks across counts, ages, and versions:

| Check | Source | Remediation |
| --- | --- | --- |
| Order `PAID` missing Outbox row | RDS join `orders`/`outbox` | Transaction/callback bug; create approved correction event |
| Outbox `NEW`/`RETRY` too old | Outbox indexes | Relay outage, broker/network/RAM issue, retry |
| Expired `CLAIMED` rows | Lease/fencing | Reclaim with same `eventId` |
| `PUBLISHED` missing consumer inbox | Broker trace + inbox | Lag, DLQ, misconfigured group, replay |
| Inbox present, projection wrong | RDS local transaction evidence | Code/tx-boundary bug; run repair job |
| `aggregateVersion` gap | Projection / event stream | Backfill predecessor or manual correction |
| Orphan MQ message with no outbox row | Broker trace + metadata | Rogue producer, schema mismatch, security audit |
| Duplicate inbox `eventId` with mismatched payload hash | Consumer logs/ledger | Security or correctness incident |

### 18.2 Read-Only RDS Query for Overdue Outbox Rows

~~~sql
SELECT status, COUNT(*) AS event_count,
       TIMESTAMPDIFF(SECOND, MIN(created_at), UTC_TIMESTAMP(6))
         AS oldest_age_seconds
FROM outbox_events_demo
WHERE status IN ('NEW','RETRY','CLAIMED','QUARANTINED')
GROUP BY status;
~~~

Run this **read-only health query** at a modest frequency backed by proper indexes. If the table grows huge, partition/window or emit metrics incrementally from the relay rather than full-scanning hundreds of millions of rows every second.

### 18.3 Replay Rules

- **Replaying an existing logical event preserves `eventId` and `schemaVersion`**; new broker `MessageId`s do not change idempotency keys.
- To fix incorrect business content, emit a **new correction event** referencing the original via `causationId` instead of silently editing old payloads.
- Distinguish **redriving to the same consumer group** from **backfilling a new group**; inbox keys include `consumerName`.
- To rebuild a projection from scratch, prefer a **new projection version / `consumerName`** replaying retained history rather than casually deleting production inbox rows.
- Archive payloads independently longer than your replay window instead of relying solely on RocketMQ broker retention.

### 18.4 Reconciliation Is Not a Cleanup Cron

Seeing a 30-day-old outbox row does not make it safe to delete just to reclaim storage if consumers never confirmed processing. Deletion must be governed by **retention policy, verified completion evidence, consumer contracts, backups/archives, privacy rules, and legal/audit holds**.

## 19. Network, RAM, ACLs, and Data Protection

### 19.1 Permission Architecture

~~~mermaid
flowchart TB
  API["orders-api Pod / ECS"] --> DBWRITE["RDS writer role: orders+outbox INSERT"]
  RELAY["relay Pod / ECS"] --> DBREAD["RDS outbox read/claim/update"]
  RELAY --> MQWRITE["RocketMQ producer identity: publish topic"]
  MQ["RocketMQ broker"] --> C["shipping consumer"]
  C --> DBTARGET["Shipping RDS inbox/projection"]
  DTS["Optional DTS task"] --> BINLOG["RDS binlog read privilege"]
  DTS --> MQWRITE
  AUTH["RAM / ACL / TLS / secrets management"] -. "govern" .-> RELAY
  AUTH -. "govern" .-> C
~~~

**Distinct principals**:

| Principal | Least Privilege | Do Not Grant |
| --- | --- | --- |
| **Order API DB account** | Update `orders` per workflow, `INSERT` outbox | `DELETE` arbitrary outbox history; broker admin |
| **Outbox relay DB account** | `SELECT`/`UPDATE` claims/status on outbox | Modify payment ledgers; `DROP TABLE` |
| **RocketMQ producer identity** | Publish to target topic only | Manage all topics/groups or consume unauthorized topics |
| **RocketMQ consumer identity** | Consume from target group/topic only | Publish across topics or provision cloud instances |
| **Consumer DB account** | Local inbox/projection transactions | Mutate canonical orders owned by `order-service` |
| **DTS task identity** | Source binlog/change read + target publish | Broad superuser DB/RAM roles |
| **Operator** | Observe/replay/quarantine via approval workflow | Standing unaudited admin privileges |

On ACK, **RAM Roles for Service Accounts (RRSA)** can authenticate Alibaba Cloud OpenAPIs where supported; **RocketMQ gRPC client auth** depends on endpoint, instance, and ACL modes—**never assume RRSA automatically replaces broker credentials everywhere**. Avoid baking long-lived AccessKeys into images or ConfigMaps.

### 19.2 VPC and Connectivity

- Place RDS, ACK/ECS, and RocketMQ in VPCs/regions with approved private routing; prefer **private endpoints** wherever supported.
- Enforce **security groups, network policies, route tables, and TLS** per endpoint; never expose RDS port 3306 to the Internet.
- For DTS, run source/target connectivity prechecks and whitelist **specific DTS server IPs** per docs—never `0.0.0.0/0`.
- When public endpoints are unavoidable, account for **NAT/EIP, DNS, certificate verification, egress charges, and secret rotation**.
- Cross-region MQ/CDC adds latency, ordering/failover complexity, and egress costs; confirm data residency compliance.

### 19.3 Sensitive Data

**The outbox stores business data copies** that can outlive source edits and propagate to brokers, logs, DLQs, and backups. Accordingly:

- Omit **PAN/card tokens, passwords, credentials, access tokens, and full addresses** unless strictly required.
- Prefer **opaque IDs + minimal facts**; let authorized consumers fetch sensitive attributes via scoped APIs.
- Encrypt RDS storage/backups, OSS archives, and transport links per compliance requirements.
- Align retention policies across outbox, broker topics, DLQs, SLS logs, DTS change logs, and consumer inboxes together.
- If privacy regulations require erasure, design **event minimization or cryptographic erasure** rather than promising instant deletion across every immutable log.
- Remember **`traceparent` and `correlationId`** can reveal topology if logs leak; restrict log access.

### 19.4 Preventing Spoofed Events and Unauthorized Replays

Producers may publish only to their assigned business topics. Consumers must verify:

1. Valid event schema, type, and version.
2. Valid `eventId` not colliding with a different payload.
3. Aggregate/tenant ownership matches trusted message routing/context.
4. Business state transition does not bypass permissions or break invariants.
5. Costly or state-changing operator replays carry documented approval.

**Broker authentication alone does not prove event content is trustworthy**, because internal producers can have bugs or be compromised.

## 20. ARMS, SLS, and CloudMonitor: Measuring Outbox Reliability

### 20.1 Three Observability Paths

~~~text
Producer path:
  RDS transaction duration -> outbox insert latency -> commit rate

Relay path:
  oldest NEW/RETRY age -> claim throughput -> send latency
  -> publish success/failure -> lease expirations

Consumer path:
  RocketMQ ready/inflight/retry/DLQ -> consume processing
  -> inbox dedup -> business projection commit lag
~~~

**ARMS/OTel traces** capture request-to-DB-to-MQ hops, **SLS structured logs** index `eventId`/correlation/attempt fields, and **CloudMonitor/RocketMQ dashboards** track broker lag, retries, and errors. **Business reconciliation metrics** require custom instrumentation against RDS—ARMS will not automatically know which business events failed to apply.

### 20.2 Sample Structured Relay Log

~~~json
{
  "timestamp": "2026-11-29T05:30:11Z",
  "service": "outbox-relay",
  "environment": "staging",
  "eventId": "evt-1001",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-1001",
  "aggregateVersion": 8,
  "claimOwner": "relay-01",
  "fencingVersion": 3,
  "attempt": 2,
  "sendStatus": "UNKNOWN",
  "brokerMessageId": null,
  "elapsedMs": 812,
  "nextAction": "RETRY",
  "traceId": "trace-demo-1001"
}
~~~

**Fictional values above**: in production, never put high-cardinality IDs (`aggregateId`, `eventId`) in **Prometheus metric labels**; keep them as **indexed log fields protected by retention and ACLs**. Never log full payloads containing sensitive fields.

### 20.3 Suggested Metrics

| Logical Metric | Type | Purpose |
| --- | --- | --- |
| **`outbox_events_created_total`** | Counter | Rate of logical events committed |
| **`outbox_claimed_total`** | Counter | Relay claim throughput |
| **`outbox_publish_success_total`** | Counter | Persisted broker send receipts |
| **`outbox_publish_failures_total`** | Counter | Errors by class/topic |
| **`outbox_oldest_pending_age_seconds`** | Gauge | Early SLO warning on backlog |
| **`outbox_events_by_state`** | Gauge | Counts per `NEW`/`RETRY`/`CLAIMED`/`QUARANTINED` |
| **`outbox_claim_expired_total`** | Counter | Worker crashes or undersized leases |
| **`outbox_stale_fence_total`** | Counter | Prevented stale completion overwrites |
| **`outbox_publish_attempts_per_event`** | Histogram | Retry amplification |
| **`rocketmq_consumer_lag_seconds`** | Gauge | Broker delivery backlog |
| **`rocketmq_dlq_messages_total`** | Counter | Messages exceeding retries |
| **`consumer_duplicate_event_total`** | Counter | Idempotency dedup hits |
| **`consumer_version_gap_total`** | Counter | Out-of-order / missing predecessors |
| **`business_event_end_to_end_lag_seconds`** | Histogram | Source commit → target applied |
| **`outbox_reconciliation_unmatched_total`** | Gauge | Events missing downstream effects |

These are **suggested application metric names**, not guaranteed CloudMonitor built-ins. RocketMQ provides native metrics such as **`SendDLQMessageCountPerGidTopic`** per 2026 docs; map dashboard panels to your edition and labels.

### 20.4 Sample SLO Definition

~~~yaml
# Engineering requirements YAML, not an Alibaba Cloud API payload.
flow: order-paid-to-shipping
window: 30d
objectives:
  publish_within_seconds_p99: 30
  apply_within_seconds_p99: 120
  missing_valid_order_paid_events: 0
  duplicate_business_shipments: 0
alerts:
  - oldest_outbox_pending_over_60_seconds
  - no_publish_for_5_minutes_during_active_order_traffic
  - rocketmq_dlq_positive_for_critical_event
  - consumer_inbox_version_gap
  - mismatch_between_paid_orders_and_order_paid_events
~~~

**SLO targets and thresholds are illustrative**—calibrate against measured baselines, capacity, and traffic. Never define "missing events = 0" by checking only `PUBLISHED` rows, as consumers may still drop or DLQ them.

### 20.5 Correlating Traces Across Async Boundaries

Order HTTP requests usually finish before the relay publishes and consumers apply events. **Keeping one parent-child trace open across long delays/replays is often impractical**:

- Persist **`traceparent`/`correlationId`** in the outbox when helpful and connect async publish/consume spans via **span links**.
- Never treat `traceId` as `eventId` or a global dedupe key.
- Create fresh consumer attempt spans linked to the same `eventId`/parent link on broker redeliveries.
- Remember ARMS trace retention is shorter than operational audit/outbox records.

## 21. Backpressure, Throughput, and Batching

### 21.1 Calculating Throughput Across All Three Tiers

Suppose the app commits **500 events/sec** to RDS, while a relay has **5 workers** each claiming **50 events/sec**:

~~~text
Nominal relay throughput <= 5 × 50 / 1s = 250 events/s
Incoming events: 500 events/s
Backlog growth >= 250 events/s
After 1 hour:
  250 × 3600 = 900,000 pending events
~~~

This **illustrative upper bound** ignores send latency, DB writes, locking, scheduling overhead, and retries; real throughput may be lower. **Do not grow batch sizes infinitely**, as lease duration, RDS transactions, and RocketMQ quotas become bottlenecks.

### 21.2 Sizing Lease Deadlines

~~~text
Batch of 10 events
Per publish worst-case timeout: 5 seconds
Sequential worst-case: 10 × 5 = 50 seconds
Lease: 30 seconds

Risk:
  Claims expire before last item is even sent.
  Another worker reclaims and publishes duplicate.

Better:
  Claim smaller batches/one item near send time,
  renew leases, cap send timeout and worker concurrency.
~~~

Fencing keeps DB status clean when ownership shifts, yet **cannot prevent duplicate broker sends**. Under strict ordering, owner failover also requires **per-shard serial handoff**.

### 21.3 Optimizing RDS

- Ensure `(status, available_at, created_at)` and `(status, claim_until)` indexes match query plans via `EXPLAIN`.
- Never hold transactions open or do broker I/O inside DB transactions.
- Bound batch sizes, connection pools, and scheduler concurrency to RDS CPU/IOPS/lock capacity.
- Prevent **outbox index bloat** from slowing domain writes by archiving/purging verified rows per policy.
- Avoid running `SELECT COUNT(*)` across hundreds of millions of rows every second; use incremental metrics and bounded sampling.
- On Multi-AZ RDS, verify failover behavior and relay recovery; never poll outbox rows from a lagging read replica and update primary status from stale reads.

### 21.4 Optimizing RocketMQ

- Reuse producers/clients, use matching topic types, and keep auth consistent.
- Separate consumer groups by business domain rather than mixing different subscription filters in one group.
- Cap retries and max in-flight counts to downstream RDS/HTTP limits.
- For FIFO, choose `MessageGroup` by `aggregateId`, avoiding a global hotspot group.
- Watch topic retention, lag, retry queues, and DLQs; adding partitions/queues cannot fix a single hot FIFO key or serialized dependency.

### 21.5 When to Switch to DTS Instead of Further Tuning a Poller

If polling causes excessive **`SELECT`/`UPDATE`/lock overhead** and latency budgets are tight, DTS CDC eliminates app polling. The trade-off is DTS fees, binlog retention/I/O, envelope mapping, ordering constraints, permission management, and CDC ownership. Do not adopt CDC solely because polling feels "old"; compare **cost per verified delivered business event** and DR requirements.

## 22. Cost and Retention

### 22.1 Cost Drivers

| Layer | Cost Drivers |
| --- | --- |
| **RDS MySQL** | Outbox storage, indexes, binlogs, connections/IOPS, backups |
| **ACK/ECS relay** | Pod CPU/memory, network egress, autoscaling, logs |
| **RocketMQ** | Edition, message volume, storage/retention, FIFO/consumer group tiers |
| **DTS CDC** | Task instance, capacity, cross-network sync |
| **ARMS/SLS** | Trace spans, indexed logs, storage, retention |
| **DLQ & replays** | Retained messages, replay traffic, side effects |
| **Downstream consumers** | RDS/Tair/API gateway/external HTTP calls |
| **Human operations** | Incident response, manual reconciliation, backfills |

Exact pricing depends on account, region, and edition; verify with Alibaba Cloud Billing / Pricing Calculator. Never assume outbox row count equals billed broker messages: **every duplicate publish counts as a broker request/message** per billing rules.

### 22.2 Rough Storage Sizing

~~~text
Assume:
  1,000,000 logical events/day
  Average outbox JSON + metadata payload: ~1 KiB
  Retain in RDS for 7 days

Raw payload storage:
  ~7,000,000 KiB = ~6.7 GiB (binary units)

Actual RDS footprint is larger:
  InnoDB row overhead, secondary indexes, undo/redo/binlog,
  replication, backups and disk allocation.
~~~

This is a **simple back-of-the-envelope estimate**, not exact MySQL JSON disk usage. With **retries** and 3–4 status `UPDATE`s per event, redo/binlog volume and index churn add up quickly—monitor disk growth and archiving.

### 22.3 Cost of a Retry Storm

~~~text
If broker is down and 1 million events are pending:
  Retry each event every second:
    up to 1 million send attempts/second -> disaster.

Use:
  bounded relay concurrency + circuit breaker/backoff,
  jittered next_retry_at, backlog age alerts,
  staged catch-up after broker recovery.
~~~

**Never autoscale replicas indefinitely** while the underlying broker outage remains unresolved—you risk cascading failures across RDS, ALB, and NAT gateways. When the broker recovers, ramp catch-up gradually within budget.

### 22.4 Multi-Tier Retention Policy

- **Active outbox table:** hold unresolved `NEW`/`RETRY`/`CLAIMED` rows; archive `PUBLISHED` rows per audit/replay window.
- **RDS backups/PITR:** recover source data on an independent schedule; restoring a DB snapshot can **resurrect `PUBLISHED` rows back to `NEW`**, so consumer dedupe must outlive restore windows.
- **RocketMQ normal topic:** retention varies by edition/time; not a permanent archive.
- **RocketMQ DLQ:** 5.x dead-letter retention may default to **off**; enable and monitor when needed.
- **SLS/ARMS logs:** strip PII; retention is usually shorter than business ledgers.
- **OSS event archive:** store versioned JSON envelopes with checksums protected by IAM/KMS/lifecycle rules.

**Restoring RDS prior to a `PUBLISHED` marker** causes the relay to republish events already accepted by the broker. Consumer idempotency and inbox retention are essential post-DR safeguards.

## 23. ACK/ECS Deployment, HA, and Disaster Recovery

### 23.1 Separating API and Relay Deployments

~~~yaml
# Partial manifest for a lab relay. Not a complete production Deployment.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: outbox-relay
  namespace: orders-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: outbox-relay
  template:
    metadata:
      labels:
        app: outbox-relay
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: outbox-relay
          image: YOUR_ACR_REGISTRY/outbox-relay:LAB_VERSION
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: lab
            - name: OUTBOX_MAX_BATCH
              value: "10"
~~~

**Keep DB credentials out of YAML.** Inject secrets via approved providers/ACK mechanisms. Liveness checks process health; **never let a brief broker blip trigger a Pod restart storm**. Readiness can verify DB pool/worker health, designed carefully so MQ downtime does not amplify outages.

### 23.2 Graceful Shutdown

1. On `SIGTERM`, set **`draining=true`** and stop claiming new events.
2. Wait for in-flight sends with a timeout below `terminationGracePeriodSeconds`.
3. Persist fenced `PUBLISHED`/`RETRY` states, logging `eventId` and attempts.
4. Close RocketMQ producer and DB pools cleanly.
5. If `SIGKILL` arrives early, expired leases allow another worker to reclaim.
6. Test rolling deployments, ACK node drains, HPA scale-in, and consumer rebalances.

**Adding replicas does not automatically scale safely**: competing workers increase claim contention, break per-aggregate FIFO ordering, strain RDS pools, and hit MQ quotas—match relay ownership topology to ordering rules.

### 23.3 RDS Failover

Multi-AZ RDS failovers cause transient connection drops and ambiguous transaction commits. If a commit reply drops:

~~~text
Spring JDBC commit request sent
RDS committed transaction
App loses connection before COMMIT ACK
API returns 500/timeout but orders + outbox rows exist
Client retries POST /orders
~~~

**The outbox does not deduplicate duplicate ingress commands by itself.** APIs must enforce **`clientRequestId`/idempotency keys + immutable request hashes** so retries return the existing order or status. Generating a brand-new `orderId` on retry produces **two legitimate outbox events for two duplicate orders**—consumer `eventId` dedupe cannot detect duplicated user intent.

### 23.4 Cross-Region Disaster Recovery

During regional failover:

- Identify the **authoritative RDS primary/replica**, commit positions/binlogs, and cross-region RPO/RTO.
- **Fence off old writers/relays** before starting DR relays; two regions publishing from split copies emit duplicates and out-of-order events.
- Synchronize **outbox state, consumer inboxes, schemas, broker topic configs, and message groups**.
- Keep **`eventId`s stable** across DR/replay—never regenerate IDs for historical events.
- If using RocketMQ cross-region replication, verify **duplicate handling, ordering guarantees, egress cost, and replay windows**; never promise global FIFO.
- After failover, reconcile RDS domain state against consumer applied state before declaring recovery complete.

Simply mirroring Kubernetes YAML across two regions does not create **exactly-once DR**—controlling **who holds the fence to emit/write new versions** is what matters.

### 23.5 Backup Restoration and Compensation

After restoring RDS from an older snapshot:

1. Outbox rows may revert to `NEW` even though messages already published before restore.
2. Consumer inbox tables in target databases may hold newer versions than the restored source.
3. Execute a **reconciliation plan** aligning out-of-sync source, broker, and consumer snapshots.
4. Never blindly replay everything or wipe live customer-facing downstream state without review.
5. For payments/logistics, issue **compensating business events** alongside manual review where needed.

## 24. Transactional Outbox Incident Runbook

### 24.1 Investigation Flow

~~~text
Incoming incident: Order PAID but shipping not started
    ↓
Find orderId + paymentOperationId + order version
    ↓
RDS canonical order status and outbox event?
    ├─ Missing event → inspect source transaction/callback code
    └─ Event exists
         ↓
      Outbox status?
         ├─ NEW/RETRY too old → relay/broker/network/backoff
         ├─ CLAIMED expired → crashed worker/lease math
         ├─ QUARANTINED → malformed schema/permissions
         └─ PUBLISHED → broker message trace and consumer group
              ↓
            RocketMQ Ready/Inflight/Retry/DLQ?
              ↓
            Consumer inbox + projection last version?
              ↓
            Correct retry/replay/compensation/manual review
              ↓
            Confirm business outcome, close incident
~~~

### 24.2 Symptom-Based Runbook

| Symptom | Likely Causes | Evidence & Action |
| --- | --- | --- |
| Order `PAID` without Outbox row | Wrong `@Transactional` scope, split `DataSource`, domain bug | Audit tx boundaries, RDS commits |
| Outbox stuck `NEW` for hours | Relay crashed / scheduler disabled | Check Deployment, timers, DB pool, `EXPLAIN` |
| `CLAIMED` count never drops | Expired leases un-reclaimed, worker hung | Inspect `claim_until`, owner, fencing, send timeouts |
| Low `PUBLISHED`, rising failures | RocketMQ endpoint/ACL/topic mismatch | Producer logs, MQ Console, VPC/TLS |
| Send ACK lost, broker has copy | Dropped network response | Replay same `eventId`, idempotent consumer |
| High inbox duplicate rate | Relay retries, lost consumer ACK, failover | Separate duplicate source vs. volume |
| Low outbox output after DTS migration | Wrong binlog retention/precheck/table scope | Check DTS lag, binlogs, mappings |
| Event `v8` arrives before `v7` | Multi-poller `SKIP LOCKED` / ordering gap | Relay shard ownership, versions, FIFO topic |
| Consumer lag = 0, shipping missing | Filtered, skipped, DLQ'd, or early ACK | Inbox/projection/consumer logs, replay |
| Broker DLQ empty after max retries | 5.x DLQ retention turned off | Enable retention, check discard metrics |
| RDS CPU/locks spike after relay deploy | Too many pollers / oversized batches | Inspect query plans/indexes, cap workers |
| `PUBLISHED` table bloats | Missing conditional archive/purge | Apply retention policy, indexed batch `DELETE` |
| Traces break across MQ | Trace context not propagated | Propagate `traceparent`/correlation/span links |
| Replay sends duplicate emails | External provider lacks idempotency | Check notification ledger / provider lookup |
| Data diverges after RDS PITR | Outbox and inbox restored to different times | Reconcile + idempotent backfill |

### 24.3 Read-Only Diagnostic SQL

~~~sql
-- Inspect one order and its outbox events.
SELECT order_id, status, version, updated_at
FROM orders_demo
WHERE order_id = 'order-1001';

SELECT event_id, event_type, aggregate_version, status, attempts,
       claim_owner, claim_until, available_at, published_at
FROM outbox_events_demo
WHERE aggregate_type = 'Order' AND aggregate_id = 'order-1001'
ORDER BY aggregate_version, created_at;

-- Find expired claims (read-only).
SELECT event_id, claim_owner, claim_until, fencing_version, attempts
FROM outbox_events_demo
WHERE status = 'CLAIMED' AND claim_until < UTC_TIMESTAMP(6)
ORDER BY claim_until LIMIT 100;
~~~

Never run ad-hoc bulk `UPDATE`s flipping `PUBLISHED`/`NEW` or bulk `DELETE`s on outbox rows to "clear a backlog"—you risk **losing events or double-delivering**. Replays need an owner, ticket, exact `eventId`s, safeguards, and post-verification.

### 24.4 DLQ Redrive Procedure

1. Verify **DLQ retention is enabled** and messages have not expired.
2. Extract **original `eventId`, `schemaVersion`, `aggregateId`/version, and failure cause**.
3. Fix consumer code or schema adapter; run contract tests using redacted real payloads.
4. Inspect inbox/projection versions to classify stale vs. gap vs. unapplied.
5. Redrive using the **stable `eventId`** under a change ticket with rate limits.
6. Verify downstream business effects apply, not just broker ACKs.
7. Close the incident with processed/skipped/corrected counts and owner sign-off.

## 25. Lab A — Atomic RDS Transaction

**Goal:** Prove **`orders` + `outbox`** commit and roll back together without needing RocketMQ first.

### 25.1 Setup

1. Approved lab RDS MySQL or team test MySQL container; never production.
2. Spring Boot 3.x + JDBC starter + Flyway/Liquibase schema migrations.
3. Create `orders_demo` and `outbox_events_demo` from Section 5.
4. Seed one `PENDING` order (`version=0`, test `total_minor`, valid `requestId`).
5. Configure the test app with a single `DataSource` and verified transaction manager.

### 25.2 Testing Successful Commit

~~~sql
INSERT INTO orders_demo
  (order_id,tenant_id,client_request_id,status,version,total_minor,currency)
VALUES
  ('order-lab-1001','tenant-lab','req-lab-1001','PENDING',0,150000,'VND');

-- Call PayOrderService.confirmPaid(tenant-lab, order-lab-1001, payment-lab-1)
-- via Spring bean (not raw SQL) then inspect:
SELECT status, version FROM orders_demo WHERE order_id='order-lab-1001';
SELECT event_id, aggregate_version, status
FROM outbox_events_demo WHERE aggregate_id='order-lab-1001';
~~~

**PASS:** order is `PAID` with `version=1`, and **one** `OrderPaid` row exists in `NEW` with `aggregateVersion=1`. Without a broker relay running, `PUBLISHED` will not appear yet.

### 25.3 Testing Rollback on Outbox `INSERT` Failure

In the lab transaction, inject a failure during outbox `INSERT` (e.g., unique violation or mocked exception) and query:

~~~text
Expected:
  orders.status remains PENDING
  orders.version remains 0
  outbox rows for that transition: 0
~~~

**Never inject errors by running `DROP TABLE` on production RDS.** Unit/integration tests should mock a failing repository or run against Testcontainers/dedicated test schemas, exercising the real `@Transactional` Spring proxy.

### 25.4 Testing Rollback on Domain Invariant Violation

Once the order is `PAID`, call `confirmPaid` again with a different `paymentOperationId`:

- `UPDATE ... WHERE status='PENDING'` affects 0 rows and throws.
- The transaction rolls back and inserts no second `OrderPaid`.
- HTTP handlers must distinguish **identical duplicate payment callbacks** from **conflicting payments** for clean status codes; throwing a generic exception in a service example is not complete production handling.

### 25.5 Evidence

| Item | Pass Criterion |
| --- | --- |
| Atomic transaction | Domain and outbox commit/roll back together |
| Event content | Unique `eventId`, valid `schemaVersion`/`aggregateVersion` |
| Retried callback | No duplicate logical state transition |
| Credentials | Least-privilege DB role, zero logged secrets |
| Duration | Short transactions, zero broker I/O inside RDS tx |
| Cleanup | Test rows cleaned up per approval |

## 26. Lab B — Lost Broker ACK and Relay Crash

**Goal:** Prove Outbox at-least-once delivery and consumer idempotency without polluting production topics.

### 26.1 Test Adapter

Use a **`FakeEventPublisher`** test double supporting modes:

~~~text
send(event):
  mode = ACK_OK:
      record event in fake broker
      return messageId

  mode = DROP_ACK_AFTER_STORE:
      record event in fake broker
      throw TimeoutException

  mode = FAIL_BEFORE_STORE:
      throw ServiceUnavailable

  mode = SUCCESS_BUT_WORKER_CRASH:
      record event in fake broker
      return messageId
      [inject worker crash before markPublished]
~~~

This is a **lab fake-broker contract**, not a full model of broker internals. Inject faults strictly inside dedicated test namespaces/adapters.

### 26.2 Test Matrix

| Case | Broker Observation | Outbox State | Consumer Expectation |
| --- | --- | --- | --- |
| Normal ACK | 1 message | `PUBLISHED` | 1 applied |
| Fail before store | 0, then retry | `RETRY` → `PUBLISHED` | 1 applied |
| Store then drop ACK | Up to 2 broker messages | `RETRY` → `PUBLISHED` | **1 applied** |
| Worker crash after send | Up to 2 broker messages | `CLAIMED` expired → `PUBLISHED` | **1 applied** |
| Consumer commit then ACK lost | Redelivery | `PUBLISHED` unchanged | **1 applied** |
| Consumer DB rollback | Retry | `PUBLISHED` unchanged | Eventually 1 applied |
| Two relay workers race | Fencing blocks stale overwrite | Single valid owner | 1 applied |

**Pass indicator:** broker deliveries may exceed logical events, while **applied business transitions never exceed 1** per `(eventId, consumer)`.

### 26.3 Injecting Kills Between Steps

~~~text
Point A: After RDS COMMIT, before scheduler sees NEW
Point B: After CLAIMED, before broker send
Point C: After broker stores message, before ACK received
Point D: After broker ACK, before UPDATE PUBLISHED
Point E: After consumer DB COMMIT, before ConsumeResult.SUCCESS
~~~

Tests must restart workers/reclaim leases and confirm zero lost events. Use **`fencing_version`** to block stale worker completions rather than relying solely on `claim_until`.

### 26.4 Lab Cleanup

Purge fake messages/test DB rows and reset fault flags. Against real RocketMQ, touch only **approved lab topics/consumer groups** within budget; never push synthetic payloads to business topics.

## 27. Lab C — Ordering, `MessageGroup`, and Gap Detection

**Goal:** Demonstrate that a FIFO topic alone cannot fix out-of-order publishing from concurrent relays.

### 27.1 Defining Two Events

~~~json
{
  "eventId": "11111111-1111-4111-8111-111111111111",
  "aggregateId": "order-lab-2001",
  "aggregateVersion": 7,
  "eventType": "OrderPaid",
  "schemaVersion": 1
}
~~~

~~~json
{
  "eventId": "22222222-2222-4222-8222-222222222222",
  "aggregateId": "order-lab-2001",
  "aggregateVersion": 8,
  "eventType": "OrderShipped",
  "schemaVersion": 1
}
~~~

### 27.2 Unsafe Scenario

1. Relay A claims `v7` and stalls 3 seconds before sending.
2. Relay B uses `SKIP LOCKED` past `v7` and claims `v8` for the same order.
3. Relay B publishes `v8` first with `MessageGroup=order-lab-2001`.
4. Relay A publishes `v7` afterward.
5. Consumer observes **`v8 → v7`** despite an ordered/FIFO topic.

**Negative test PASS:** the test proves this is a producer ordering bug rather than blaming the FIFO broker. The broker preserves only the order **received from producers** per group.

### 27.3 Correct Scenario

- Partitioned relay assigns a **stable shard** by `orderId` with one active owner per shard.
- Owner publishes `v7` first and **awaits send ACK** (or resolves unknown outcome with the same `eventId`) before `v8`.
- Topic type is **FIFO/Ordered** and the consumer group enables ordered delivery.
- Consumer enforces **`aggregateVersion`/event sequence**, refusing to apply `v8` if a required predecessor is missing.
- Crash/lease takeover republishes `v7` without creating **two shipping records**.

### 27.4 What to Measure

| Check | Expectation |
| --- | --- |
| Broker arrival order | `v7` before `v8` in the same `MessageGroup` |
| Consumer application order | `v7` before `v8` |
| Duplicate logical `v7` | At most one business effect |
| Shard lease takeover | No two active serial publishers after fencing |
| Hot group | Does not stall unrelated order groups |
| Version gaps | Metrics, alerts, and runbook verified |

### 27.5 Extension Exercise

If one order emits three distinct event types at domain version 8, is the unique key `(aggregateId, aggregateVersion, eventType)` still enough? What if two events of the **same `eventType`** fire on the same version—then add an **event sequence/discriminator**. Evaluate whether **business logic truly needs strict ordering** or whether idempotent version-guarded projections avoid unnecessary bottlenecks.

## 28. Lab D — DTS CDC RDS MySQL to RocketMQ

**Goal:** Compare application polling with **managed CDC** in an approved lab account, testing real constraints rather than guessing.

### 28.1 Preflight

1. Pick a supported **RDS MySQL version** and **DTS region** per [DTS scenario docs](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance).
2. Confirm a **non-Serverless RocketMQ destination** for this scenario, using a **5.x Ordered/FIFO** (or 4.x Partitionally Ordered) topic matching instance version.
3. Confirm source tables have **primary/unique keys**, `binlog_row_image=FULL`, minimum documented binlog retention, and source grants.
4. Configure VPC/whitelists, DTS credentials, and least-privilege permissions.
5. Subscribe only to the **append-only outbox table**, not PII-containing `orders`.
6. Plan **full vs. incremental initialization** and cutover watermarks so historical events are not replayed unintentionally.
7. Choose a key-based routing strategy and confirm **`aggregate_id` column hashing** is supported.
8. Enforce a DTS task budget and cleanup checklist.

### 28.2 CDC Test

~~~text
Transaction T1:
  INSERT domain state + outbox e7
  COMMIT

Expected:
  DTS sees committed outbox row in binlog
  RocketMQ receives a change message for e7
  CDC envelope mapped to domain integration event
  Consumer inserts inbox e7 + applies effect

Transaction T2:
  INSERT outbox e8
  ROLLBACK

Expected:
  No committed CDC event e8 is delivered
~~~

**Never assume raw DTS message bodies equal clean `payload_json`**: inspect the actual broker message envelope and normalize/transform before downstream consumers read it if needed.

### 28.3 Testing Three Ordering Strategies

| Strategy | Test | Expectation |
| --- | --- | --- |
| Unified partition | Outbox `e7`/`e8` across tables | Preserves source order with lower throughput |
| Hash table | Events within one outbox table | Per-table ordering per DTS docs; check target semantics |
| Hash column `aggregate_id` | Two events for same order + multiple orders | Per-order ordering where supported; orders run in parallel |

Leaving the default **primary-key hash (`eventId`)** can scatter events from the same order across partitions; **tests must expose this risk** rather than assuming more partitions automatically improve correctness.

### 28.4 Pausing DTS

Strictly in lab:

1. Pause the DTS task (or simulate a brief target disconnect using supported controls).
2. Commit a small batch of outbox events.
3. Monitor **DTS task lag, source binlog retention window, and target backlog**.
4. Resume and confirm all `eventId`s reach consumers with **zero losses or duplicate side effects**.
5. Never pause longer than binlog retention; if the checkpoint expires, practice controlled resync/backfill.

### 28.5 Lab Outcome

~~~yaml
# Acceptance sheet; not a DTS API payload.
lab: rds-outbox-dts-cdc
source: RDS-MySQL-lab
target: RocketMQ-ordered-topic-lab
checks:
  source_key_and_binlog_precheck_pass: true
  committed_outbox_rows_delivered: true
  rolled_back_rows_not_delivered: true
  envelope_mapped_correctly: true
  duplicate_events_applied_once: true
  ordering_policy_verified: true
  task_pause_resume_reconciled: true
  cleanup_approved: true
~~~

**A check passes only with real evidence** (DTS logs/metrics, RocketMQ messages, and consumer inbox/projection state)—never solely because the DTS Console says `Running`.

## 29. Scenario Questions and Guided Answers

### A. Post-COMMIT Message Send Fails

`OrderService` commits `order=PAID` to RDS, calls MQ, and hits `SocketTimeoutException`. A developer suggests adding `@Retryable` around the entire `payOrder()` method.

1. Why could retrying the whole payment operation risk double charging?
2. Since the first commit succeeded, how should the event be recovered?
3. Where does the Outbox insert belong?
4. Does the client HTTP endpoint still need an idempotency key?
5. How do you confirm consumers applied the event?

**Guidance:** Insert into Outbox in the same transaction as the business update; let the relay retry with the same `eventId`; handle client HTTP retries with request idempotency keys and payment ledgers.

### B. Lost Send ACK

RocketMQ persisted `OrderPaid` (`eventId=e1`), yet the relay timed out. The relay resends `e1` and the broker issues a new `MessageId`.

1. Should the relay mark `PUBLISHED` immediately after a timeout?
2. Is deduplicating consumers by broker `MessageId` valid?
3. What happens if a consumer commits DB and then loses its ACK?
4. Does redriving from a DLQ create a new `eventId`?
5. How do you monitor producer vs. consumer duplicates?

**Guidance:** Timeout = unknown publish outcome; retry with the same `eventId`, deduplicate in the consumer by `(consumerName, eventId)` inside its local transaction, and never use broker `MessageId` as a business key.

### C. Two Poller Workers Flip Event Order

Worker A claims `v7` and stalls; B claims `v8` via `SKIP LOCKED` and publishes first, both using the same `MessageGroup`.

1. Can a FIFO topic fix out-of-order publishing?
2. Does `SKIP LOCKED` preserve ordering/fairness?
3. How do you design shard leases / serial publishers?
4. What should a consumer do upon seeing `v8` before `v7`?
5. If `v7` was irrelevant to shipping and filtered out, how should gap rules work?

**Guidance:** Publish ordering belongs to the relay; use per-aggregate serial publishing or version guards/gap handling. Track a **per-stream event sequence** when filtered domain transitions leave `aggregateVersion` non-contiguous.

### D. DTS Destination Is RocketMQ 5.x Serverless

A team wants DTS streaming RDS MySQL → a newly purchased RocketMQ Serverless instance because "both are on Alibaba Cloud."

1. Does the 07/2026 DTS scenario support Serverless or non-Serverless destinations?
2. Which 5.x topic type is required?
3. What `binlog_row_image` and retention rules apply?
4. If DTS cannot target Serverless, what is the fallback?
5. How should CDC envelopes map to Integration Events?

**Guidance:** Docs require a **non-Serverless destination** for this scenario, a 5.x Ordered topic, source PK, `binlog_row_image=FULL`, and minimum retention. Fall back to an application poller when unsupported; never assume every region/edition supports DTS identically.

### E. Outbox Publisher Marks `PUBLISHED` Before Sending

A team wants to avoid duplicates by running `UPDATE status='PUBLISHED'` first and then calling RocketMQ.

1. What happens if the worker crashes between the two steps?
2. Why is send-before-mark (accepting duplicates) safer?
3. How are consumer duplicates handled?
4. What if an external SMS provider is not idempotent?
5. Why must "exactly once" specify its layer?

**Guidance:** Mark-before-send causes **lost events**, defeating the Outbox. Use send-before-mark paired with consumer inboxes/ledgers and reconciliation.

### F. Poison Event Disappears Instead of Landing in DLQ

`OrderPaidV3` hits `shipping-service` before v3 schema support ships. RocketMQ exhausts retries, yet operators find nothing in the DLQ.

1. Is dead-letter retention enabled by default in RocketMQ 5.x?
2. What likely happened to the message?
3. When should alerts fire?
4. Which ID and version must stay fixed during replay?
5. If a later event already applied, how do you re-evaluate version state?

**Guidance:** 5.x DLQ retention defaults to off; enable retention before production, alert on retries/DLQ/discards, deploy schema compatibility, and replay with the original `eventId`.

### G. Restoring RDS to a Snapshot from One Hour Ago

Before restore, 10,000 outbox events were `PUBLISHED`; afterward, 2,000 rows reappear as `NEW`.

1. Should an operator immediately delete those 2,000 rows?
2. If republished, will consumers apply duplicate effects?
3. What if the consumer inbox DB was restored to a different timestamp?
4. What evidence guides reconciliation?
5. How does DR fencing help?

**Guidance:** Source, inbox, and broker checkpoints diverged; audit and reconcile before acting, keep stable `eventId`s, rely on consumer dedupe, and never delete blindly without evidence. Fencing stops old relays from dual-publishing.

### H. Outbox Emits an Event with No Matching Domain Row

A `@Transactional` service calls another `@Transactional` method on `this`, bypassing the proxy and writing to an outbox through a second `DataSource`.

1. Are both writes truly atomic?
2. How does Spring proxy self-invocation behave?
3. What must a rollback test verify?
4. When does `TransactionTemplate` help?
5. How should production instrument transaction boundaries?

**Guidance:** Self-invoked `@Transactional` is bypassed, and a separate `DataSource` does not join automatically. Enforce one transaction manager/connection and verify rollback behavior in tests.

### I. Cache Outage Overloads Consumer Downstream

A consumer updates loyalty points in RDS, Redis goes down, and retries hammer RDS while broker retries and DLQ depth climb.

1. Should consumer concurrency and retries be throttled?
2. Should you ACK early to shrink lag?
3. Does inbox dedupe still help?
4. Where do bulkheads/backpressure belong?
5. How should recovery catch up once Redis returns?

**Guidance:** Never ACK before business commit; enforce bounded concurrency/retries, slow down workers, alert on lag/retention, and throttle catch-up cleanly.

### J. One Month After Launch, Cloud Costs Spike

`PUBLISHED` outbox rows were never archived, broker retry volume is high, and SLS logs full payloads. The team proposes disabling metrics and truncating the outbox table to cut bills.

1. Where are the real cost drivers?
2. How do you cut duplicate publish volume?
3. Who owns retention and replay windows?
4. Can you delete `NEW`/`RETRY`/`QUARANTINED` rows?
5. How do you tame high-cardinality logs/metrics?

**Guidance:** Tune indexes/queries, archive verified `PUBLISHED` rows, cap retries, use structured PII-redacted logs with proper retention, and never wipe unresolved events.

## 30. Misconceptions That Cause Lost Events or Duplicate Side Effects

| Misconception | Reality |
| --- | --- |
| "`@Transactional` covers RocketMQ sends automatically." | Covers only local resources managed by the tx manager; MQ sits outside |
| "Sending before COMMIT is faster and safe." | Consumers can act on events whose DB transactions rolled back |
| "Sending inside `AFTER_COMMIT` is an Outbox." | Callbacks are not durable across crashes after COMMIT |
| "Outbox guarantees the broker receives each message once." | Lost ACKs cause relays to republish duplicates |
| "RocketMQ `messageId` is `eventId`." | `messageId` changes on republish; always use a stable logical `eventId` |
| "RocketMQ EOS guarantees one invoice/email automatically." | Business side effects still need inbox/idempotency/reconciliation |
| "`PUBLISHED` means all consumers are done." | Only proves the producer recorded a broker ACK |
| "ACKing first and writing DB later is faster." | Crashes drop business updates permanently |
| "`INSERT` inbox and `UPDATE` projection in separate transactions is fine." | Crashing between them permanently skips the effect |
| "`DuplicateKey` always means a transient error to retry." | Can indicate successful dedupe; inspect which constraint fired |
| "Dropping duplicate messages is always enough." | Reusing an `eventId` with a different payload is an integrity incident |
| "Retries should mint a fresh UUID." | Logical event replays must keep the original `eventId` |
| "A 500 error proves the broker never stored the message." | Send timeouts may reflect lost ACKs after broker persistence |
| "Marking `PUBLISHED` before send prevents all duplicates." | Causes silent event loss on crash |
| "`SKIP LOCKED` guarantees FIFO." | Skips locked rows and can pick newer versions first |
| "A FIFO topic reorders events by `aggregateVersion`." | Preserves **producer arrival order**, not semantic versions |
| "Multiple producers on one `MessageGroup` still give strict FIFO." | RocketMQ 5.x requires a single producer sending serially per group |
| "One global `MessageGroup` is safest." | Creates a hot group and head-of-line bottleneck |
| "Apply `v9` over `lastApplied=7` because newer wins." | `v8` might be missing; apply stream gap rules |
| "Every `aggregateVersion` gap is a bug." | Filtered streams omit events; use per-stream sequences where needed |
| "DLQ retains failed messages out of the box." | RocketMQ 5.x dead-letter retention defaults to off |
| "Broker retries fix permanent schema bugs eventually." | Requires schema fixes, quarantine, and controlled replay |
| "DTS only needs RDS and RocketMQ credentials." | Requires PKs, `binlog FULL`, retention, matching topic types, networking, quotas |
| "DTS RDS→RocketMQ works with any Serverless instance." | 07/2026 scenario docs require a non-Serverless destination |
| "DTS hashing by `eventId` preserves per-order order." | Hashing PK `eventId` scatters versions of the same order across partitions |
| "DTS task `Running` means consumers are caught up." | CDC checkpoint does not equal downstream applied state |
| "Adding RocketMQ partitions never impacts ordering." | Resharding/routing changes affect ordering boundaries |
| "DTS full sync won't touch old Outbox history." | Misconfigured watermarks backfill historical rows |
| "Immutable outbox rows can never be archived." | Archive verified `PUBLISHED` rows per policy; retain unresolved rows |
| "Purging all Outbox rows after an RDS backup is safe." | Restore/replay/audit/DLQ horizons differ and need coordinated retention |
| "Use Redis instead of an RDS Outbox because Redis is faster." | Atomic durability with the domain transaction is the core requirement |
| "Two DataSources under `@Transactional` share ACID." | Not distributed ACID unless configured with a real XA/2PC setup |
| "Self-invocation in Spring always starts `@Transactional`." | Proxy can be bypassed |
| "Just scale out ACK replicas when Outbox backlog grows." | Can overload RDS/broker and break per-key serial order |
| "Consumer lag = 0 proves data consistency." | Skips, early ACKs, or DLQs still cause missing projections |
| "MQ is just transport and needs no data governance." | Outbox payloads replicate to brokers, DLQs, logs, and backups |
| "Sagas/transactional messages remove consumer idempotency needs." | Redeliveries and external effects still require dedupe |

## 31. Production Checklist: Domain → Outbox → RocketMQ → Consumer

**Business Contract and RDS Transactions**

- [ ] Defined **domain invariants**; events emit strictly when business transitions commit.
- [ ] Domain writes and outbox `INSERT` share the **same RDS transactional DB and transaction manager**.
- [ ] Zero outbound RocketMQ sends inside RDS transactions; `AFTER_COMMIT` is never treated as durable.
- [ ] Client HTTP/API endpoints enforce **idempotency keys** and unique constraints against duplicate commands.
- [ ] Outbox records stable `eventId`, `aggregateId`, `aggregateVersion`/event sequence, `schemaVersion`, and `occurredAt`.
- [ ] Payloads are immutable snapshots reviewed for data minimization and business contracts.
- [ ] Guards prevent duplicate domain callbacks/state transitions from double-charging or double-shipping.
- [ ] RDS indexes match dispatch/status/lease queries with tested rollback migrations.
- [ ] Verified no accidental writes through a second `DataSource`/transaction manager.
- [ ] Tested rollbacks on outbox `INSERT` failure and dropped commit ACKs.

**Relay and Reliability**

- [ ] Relay claims rows in short transactions and publishes to MQ **outside** transactions.
- [ ] Uses `SKIP LOCKED`/leases/fencing (or equivalent coordination) compatible with MySQL version/replication.
- [ ] Expired leases reclaim cleanly; fencing blocks stale worker completions.
- [ ] Ambiguous send timeouts never mark rows `PUBLISHED` without ACK confirmation.
- [ ] Relay retries keep **the same `eventId` and payload**, with backoff, jitter, max attempts, and quarantine.
- [ ] Tested **lost ACK → republish → consumer dedupe** end-to-end.
- [ ] Batch sizes and lease TTLs exceed send timeouts; no mid-batch lease expiration.
- [ ] Producer reuse and graceful shutdown / ACK rollout behavior verified.
- [ ] Exactly **one active relay mode** (poller or CDC) runs per stream unless dual mode is explicitly coordinated.
- [ ] Owners and runbooks exist for overdue `NEW`/`RETRY`/`CLAIMED`/`QUARANTINED` outbox rows.

**Ordering and Consumers**

- [ ] Scoped **strict FIFO requirements** strictly to per-aggregate/message groups rather than entire topics.
- [ ] Strict FIFO relays enforce **single/serial producers per ordering group** and stable shard ownership.
- [ ] RocketMQ 5.x `FIFO`/Ordered topic and consumer group ordered delivery configured accurately.
- [ ] `SKIP LOCKED` is never mistaken for aggregate ordering; stream sequence/gap policies enforced.
- [ ] Consumers validate `schemaVersion`/`eventId` and **dedupe inside the local DB transaction** alongside business effects.
- [ ] Broker ACKs occur strictly after local DB commit succeeds.
- [ ] Consumers never ACK `SUCCESS` ahead of async futures or unverified handoffs.
- [ ] Ambiguous SMS/HTTP effects resolved via provider idempotency or consumer outboxes.
- [ ] Tested broker retries, DLQ retention, replays, poison events, and gap detection.
- [ ] Broker `MessageId` is never used as a business deduplication key.
- [ ] Projection rebuilds rely on archives/ledgers and new consumer names rather than wiping production inboxes.

**DTS CDC (if used)**

- [ ] Confirmed **RDS MySQL → RocketMQ DTS scenario** supports target region, versions, and editions.
- [ ] Destination is **non-Serverless** per 07/2026 docs with the required Ordered/FIFO topic type.
- [ ] Source tables have PK/unique keys, `binlog_row_image=FULL`, and binlog retention exceeding outage windows.
- [ ] DTS task uses least-privilege source/target grants and proper VPC/whitelist rules.
- [ ] Captures only relevant outbox DML; status `UPDATE`s do not emit fake domain events.
- [ ] Verified real CDC envelopes and transformer/schema mappings.
- [ ] Configured **partition routing** matching per-order/cross-table ordering needs.
- [ ] Full-sync watermarks prevent accidental historical event bursts.
- [ ] DTS task lag/retention alerts, resync runbooks, and budgets active.

**Security, SLOs, Operations, and Cost**

- [ ] RAM/DB/MQ identities separated across producers, consumers, relays, and operators.
- [ ] RDS private networking, TLS/ACLs, and secret rotation follow supported platform practices.
- [ ] Outbox, MQ, DLQs, and logs exclude unnecessary secrets, cards, and PII.
- [ ] ARMS/SLS link `traceId`, `correlationId`, and `eventId` across producer, relay, and consumers.
- [ ] Dashboards track **`oldest_pending_age`, send retries, expired `CLAIMED` rows, DLQ, version gaps, and end-to-end latency**.
- [ ] Alerts have owners, escalation paths, runbooks, and closure criteria.
- [ ] Retention across outbox, backups/PITR, OSS archives, and RocketMQ aligns with replay SLOs.
- [ ] Regional DR plans fence old writers to prevent split-brain dual publishing.
- [ ] Budgeted total cost across RDS indexes/binlogs, ACK workers, RocketMQ traffic/retries, DTS, and ARMS/SLS.
- [ ] Fault-tested **crashes before/after COMMIT, lost ACKs, stale leases, duplicates, reordering, poison events, and RDS restores**.
- [ ] Lab resources, topics, DB rows, and roles cleaned up with approval after capturing evidence.

## 32. Official Alibaba Cloud and Platform Documentation

References below align with information published up to **2026-11-29**. Because Alibaba Cloud supports distinct **RocketMQ 4.x/5.x versions, gRPC/Remoting/HTTP protocols, and regional editions**, verify exact **topic types, Java SDK versions, DTS support matrices, RAM/ACLs, and pricing** before implementation.

### RocketMQ 5.x — Delivery, Ordering, SDKs, and DLQ

- [ApsaraMQ for RocketMQ 5.x — Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — gRPC `ClientServiceProvider`, Producer/PushConsumer/SimpleConsumer, and SDK version guide.
- [RocketMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — same `MessageGroup`, single producer, serial sending, ordered groups, retry blocking, hot groups.
- [RocketMQ 5.x — Producers](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/producer) — producer reuse, normal vs. transactional/ordered semantics.
- [RocketMQ 5.x — Message definitions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — bodies, keys, tags, message types, attempts.
- [RocketMQ 5.x — Sending retry and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — ambiguous send timeouts, duplicate retries, and safe consumer design.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/SimpleConsumer behavior, retries, timeouts, and limits.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — default-off retention, DLQ topics/replay policies (06/2026).
- [RocketMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half messages, local tx/checkers vs. Outbox.
- [RocketMQ 5.x — Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — time-based retention and backlog risks.
- [RocketMQ 5.x — SLA best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla) — idempotent consumption, failover, ambiguous sends, metrics (09/2026).
- [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — quotas, retries, `PushConsumer` limits (2026).

### DTS / CDC from RDS MySQL to RocketMQ

- [DTS — Synchronize data from RDS MySQL to RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-data-from-an-apsaradb-rds-for-mysql-instance-to-an-apsaramq-for-rocketmq-instance) — non-Serverless destination, 5.x Ordered/4.x Partitionally Ordered, PK/`binlog FULL`/retention, whitelists, limits (07/2026).
- [DTS — Rules of ordered messages delivered to RocketMQ](https://www.alibabacloud.com/help/en/dts/user-guide/rules-of-the-ordered-messages-delivered-to-rocketmq) — unified partition, table hash, column hash, eventual consistency, scaling caveats (03/2026).
- [DTS — Track changes from RDS for MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/track-data-changes-from-an-apsaradb-rds-for-mysql-instance-1) — change tracking, binlogs, table scope, permissions (09/2026).
- [DTS — MySQL synchronization guide](https://www.alibabacloud.com/help/en/dts/user-guide/mysql-source-data-synchronization-operation-guide) — region/network/precheck/object mappings and CDC steps (08/2026).

### Spring Transactions, MySQL Locking, and Alibaba Cloud Operations

- [Spring Framework — Declarative transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — `@Transactional` scope, proxies, rollback semantics.
- [Spring Framework — Transaction-bound events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `@TransactionalEventListener` phases; why `AFTER_COMMIT` does not replace a durable Outbox.
- [Spring Framework — Programmatic transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — `TransactionTemplate` and local boundaries.
- [MySQL 8 — SELECT statement](https://dev.mysql.com/doc/refman/8.0/en/select.html) — `FOR UPDATE SKIP LOCKED`, queue-like tables, and limitations.
- [Alibaba Cloud — ApsaraDB RDS for MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-overview/) — relational transactions, backups/HA/monitoring.
- [Alibaba Cloud — Container Service for Kubernetes ACK](https://www.alibabacloud.com/help/en/ack/product-overview/what-is-ack) — microservice/worker deployment, security/observability.
- [Alibaba Cloud — Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — least-privilege RAM roles and policies.
- [Alibaba Cloud — Simple Log Service](https://www.alibabacloud.com/help/en/sls/) — logs, retention, access/indexing.
- [Alibaba Cloud — ARMS](https://www.alibabacloud.com/help/en/arms/) — application tracing and metrics.
- [Alibaba Cloud — Pricing Calculator](https://www.alibabacloud.com/pricing-calculator) — cost estimation for RDS, RocketMQ, ACK, DTS, storage/network.

**Design Summary:** **Commit the domain state + event record in one RDS transaction; publish to the broker after commit via relay or CDC while tolerating duplicates; validate and deduplicate in the consumer's local transaction using an inbox; enforce ordering with version guards; and cover the remaining edge cases with reconciliation and observability.** The Transactional Outbox is a **chain of conditional guarantees**, not a blanket system-wide exactly-once promise.
