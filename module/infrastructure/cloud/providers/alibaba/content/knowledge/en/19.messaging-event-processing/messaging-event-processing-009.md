# Transactional Messages and the Transactional Outbox Pattern on Alibaba Cloud

> **Chapter:** Messaging and Event Processing  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building and operating Java/Spring Boot applications on Alibaba Cloud using RDS for transactional data, Cloud Message Queue for asynchronous event delivery, OSS for object storage, ECS/ACK/SAE for compute, RAM/VPC to secure connectivity, and CloudMonitor/SLS/ARMS for observability. This lesson focuses on **consistent state persistence and event publication** when two independent systems share no single ACID transaction.

## 1. Opening Problem: Order Saved, Event Missing

An `order-service` runs:

```java
// PSEUDOCODE: illustrates the dual-write bug, NOT a safe implementation.
orderRepository.save(order);       // Writes to RDS
rocketMqProducer.send(orderEvent); // Sends to broker
```

If RDS commits and the process crashes right before sending the message, the system holds **a new order with no event**. Inventory, payment, and reporting services may never learn about the order.

Flipping the order does not fix it either:

```java
// PSEUDOCODE: reversing order opens a different failure window.
rocketMqProducer.send(orderEvent); // Broker acknowledges
orderRepository.save(order);       // RDS transaction may fail
```

Now consumers can receive **`OrderCreated` for an order that never existed**. Beyond crashes, network timeouts, dropped ACKs, DB deadlocks, retries, and duplicate deliveries all break naive code.

**Core question:** How do you ensure a committed business state change **eventually gets published**, and consumers apply its effects safely, when RDS and the message broker are independent transactional resources?

Two primary techniques address this:

1. **Broker transactional messages** where supported by the service/edition, exemplified by **half messages + local transactions + transaction checkbacks** in Alibaba Cloud Message Queue for Apache RocketMQ.
2. **Transactional outbox**: inserting both the business row **and an outbox event within the same RDS transaction**, followed by a relay/CDC publisher forwarding events to the broker.

Both techniques relate closely yet are **not identical, never automatically deliver end-to-end exactly-once semantics**, and must never be swapped blindly.

## 2. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the **dual-write bug**, its failure windows, and why Spring Boot `@Transactional` alone cannot cover both DB and broker.
2. Differentiate **local DB transactions**, **broker transactional messages**, **outbox**, **inbox**, **idempotent consumers**, **Sagas**, and **distributed 2PC**.
3. Describe the RocketMQ transactional/half-message lifecycle and broker checkback callbacks.
4. Design transaction checkers grounded in **durable evidence** rather than volatile producer RAM.
5. Design outbox schemas and commit orders alongside events in a single MySQL/PostgreSQL transaction.
6. Build relays with leases/claims, publish ACKs, retries, recovery, and duplicate-safe semantics.
7. Apply consumer inbox/deduplication guards protecting inventory and payment side effects.
8. Analyze eventual consistency, ordering, fan-out, schema versioning, lag, DLQs, and replays.
9. Define SLOs, dashboards, alerts, runbooks, and Alibaba Cloud disaster-recovery plans.
10. Practice crash, timeout, broker-outage, and duplicate-delivery labs safely.

**Version boundaries:** Alibaba Cloud messaging products follow distinct semantics across **Cloud Message Queue for Apache RocketMQ**, Kafka-compatible services, Simple Message Queue (SMQ/MNS), and EventBridge. Never assume "transactional message" means the same thing everywhere. RocketMQ 4.x/5.x APIs, instance editions, Regions, SDKs, checkers, retries, topic types, and quotas differ; verify SDK specifics against official docs for your exact version. This lesson uses **pseudocode** wherever exact SDK method signatures depend on version.

## 3. Foundations: Business Transactions vs. Integration Events

**Business transaction:** an authoritative state mutation in RDS—creating an order, deducting loyalty points, or writing a payment ledger entry—governed by ACID semantics.

**Integration event:** an announcement to other services that a business fact occurred, e.g., `OrderCreated`, `OrderPaid`, or `InventoryReserved`. Events record what happened rather than promising every downstream service finished.

**Command:** an instruction asking a service to act, e.g., `ReserveInventory`. Events and commands differ in retries, ownership, and idempotency; name them deliberately so consumers never misinterpret intent.

### 3.1. Business Invariants

For example, the commerce team mandates:

- `OrderCreated` publishes only if the order actually committed.
- Every committed order has a reliable path to publish its event eventually.
- Inventory is never deducted twice if the same event redelivers.
- Payment charges never duplicate because a consumer timed out.
- An older `version=3` update never overwrites `version=4`.
- Routing keys and payloads never leak cross-tenant data.

These are **business invariants**, far stronger than "the broker returned ACK."

### 3.2. Where Exactly Does "Exactly Once" Apply?

Be precise:

| Claim | Exact reality to clarify |
|---|---|
| Producer sends one request | Can fail before or while receiving the ACK |
| Broker stores one message | Depends on dedupe/transaction/SDK scope; says nothing about consumers |
| Consumer receives once | Retries, redeliveries, and rebalances routinely cause repeats |
| Consumer writes DB once | Achievable per local effect using a DB transaction + idempotency |
| Whole system runs exactly once | Requires proving every side effect across all failure domains; never assume from marketing labels |

In real event-driven architectures, **at-least-once delivery + idempotent consumers** is the standard operational model. "Effectively-once business effects" can be achieved **locally inside a single DB transaction** with unique keys/inboxes, never magically extending across email, SMS, or external payment gateways.

## 4. Alibaba Cloud Reference Architecture

```mermaid
flowchart LR
    Client["Client"] --> API["Spring Boot order-service\nECS/ACK/SAE"]
    API --> RDS[("RDS MySQL/PostgreSQL\norders + outbox")]
    RDS --> Relay["Relay / CDC publisher"]
    Relay --> MQ["Cloud Message Queue\nfor Apache RocketMQ"]
    MQ --> Inventory["Inventory consumer"]
    MQ --> Payment["Payment consumer"]
    MQ --> Analytics["Analytics consumer"]
    Inventory --> IRDS[("Inventory RDS\n+ inbox")]
    Payment --> PRDS[("Payment RDS\n+ inbox")]
    Analytics --> Lake["OSS / DataWorks / BI"]
    Ops["CloudMonitor / SLS / ARMS"] -. "Lag / errors / traces" .-> API
    Ops -. "Outbox / consumer metrics" .-> Relay
    Ops -. "Queue / DLQ alerts" .-> MQ
```

In the outbox path, **RDS is the source of truth** for orders and outbox records. The broker transports events while consumers execute local transactions in their own databases **asynchronously**, without a cross-service ACID transaction.

### 4.1. Never Assume the Broker Holds Complete Business Truth

- `orders` and payment ledgers in RDS own transactional correctness.
- Outbox rows record committed publish intent.
- Brokers enforce bounded retention, retries, DLQs, and throughput limits by SKU.
- OSS/Data Lakes retain analytics and audit archives under separate retention policies.
- Redis/Tair accelerates reads/state caches, never replacing durable queues or RDS transactions.

## 5. Dual-Write Problem: Failure Matrix

| Order | Failure point | Outcome |
|---|---|---|
| DB commit → publish | Crash after commit before send | Order exists, event missing |
| DB commit → publish | Send succeeded, ACK dropped | App uncertain; retry risks duplicate |
| Publish → DB commit | DB rolls back after broker ACK | Consumers receive a "phantom" event |
| Publish → DB commit | Consumer runs too fast | Consumer queries DB before row commits |
| DB + broker inside one Spring method | `@Transactional` wraps method | DB transaction manager never includes the broker |
| Consumer writes DB then ACKs | Crash before broker ACK | DB committed; message redelivered |
| Consumer ACKs before writing DB | Crash before DB commit | Broker moves on; business effect lost |
| Unbounded retries | Extended outage | Retry storm inflates bills and crushes dependencies |

**Key point:** wrapping a Spring method in `@Transactional` coordinates only the configured resource `TransactionManager`. A JDBC `TransactionManager` never wraps a RocketMQ `send()` inside an RDS commit.

## 6. Why Avoid Distributed 2PC by Default?

Two-phase commit (2PC/XA) tries to coordinate multiple resources via prepare/commit, yet:

- Not all brokers, APIs, and RDS topologies support identical XA specs.
- It increases latency, holds locks longer, and leaves in-doubt transactions when coordinators fail.
- It couples independent microservices and fails completely on non-DB external APIs.
- Managed services frequently limit distributed coordinators or privileged XA commands.
- 2PC does not cover external HTTP payments, emails, or partner inventory APIs.

**Transactional messages** and **transactional outboxes** solve this differently: pick one durable commit boundary to lock in publish intent, then accept eventual consistency and downstream idempotency.

## 7. Picking the Right Alibaba Cloud Messaging/Event Service

| Service | Typical role | Transaction considerations |
|---|---|---|
| **Cloud Message Queue for Apache RocketMQ** | Application event pub/sub and consumer groups | Provides half-message transactional messages + checkbacks on supported versions/features |
| **Cloud Message Queue for Apache Kafka** | High-volume event streaming logs | Kafka transactions/idempotence carry Kafka-only semantics; never atomic with RDS |
| **Simple Message Queue (SMQ/MNS)** | Lightweight managed queues/topics | No RocketMQ half-message API |
| **EventBridge** | Event routing, filtering, SaaS/cloud integrations | Cannot wrap multiple resource writes into one transaction |
| **RDS** | Authoritative business transactions | Does not auto-publish broker events without outbox/CDC |
| **DTS / CDC** | Change data capture and synchronization | Formats, DDL support, and ordering depend on source engine/task |

**Decision guidance:** when you want **atomicity between business rows and publish intent**, a **transactional outbox in the same RDS DB** is the easiest to prove because it rests on **one local DB transaction**. When already committed to RocketMQ with clean checkback capability and operational maturity, **RocketMQ transactional messages** work well too. Never rely on the label "transactional" without closing crash windows.

## 8. RocketMQ Transactional Messages: The Half-Message Concept

In RocketMQ's transactional message flow, the producer first sends a **half (prepared) message**. The broker stores it **invisible to consumers** until the producer confirms local transaction outcome:

- **`COMMIT`:** message becomes visible for consumption.
- **`ROLLBACK`:** message is discarded and never released as a committed event.
- **`UNKNOWN` / pending:** broker invokes transaction status checkbacks per schedule.

Logical flow:

```mermaid
sequenceDiagram
    participant P as Spring Boot producer
    participant B as RocketMQ broker
    participant DB as RDS
    participant C as Consumer
    P->>B: Send half / prepared message
    B-->>P: Half message accepted
    P->>DB: Execute local business transaction
    alt DB transaction commits
        DB-->>P: COMMITTED
        P->>B: COMMIT message transaction
        B->>C: Deliver visible message
    else DB transaction rolls back
        DB-->>P: ROLLED BACK
        P->>B: ROLLBACK message transaction
    else Result uncertain / producer crash
        B->>P: Transaction status checkback
        P->>DB: Query durable business result
        DB-->>P: COMMITTED / ABSENT / UNKNOWN
        P-->>B: COMMIT / ROLLBACK / UNKNOWN
    end
```

**This shows the conceptual workflow**, not exact callback method signatures across every Alibaba Cloud RocketMQ SDK. Versions 4.x and 5.x have distinct APIs, producer lifecycles, and transaction limits.

### 8.1. Strengths

- Half messages stage at the broker prior to running the local DB transaction per supported flow.
- Local rollbacks can clean up staged messages immediately.
- Producer crashes after local commit are resolved asynchronously via broker checkbacks.
- Prevents the "DB committed, send never started" gap in properly structured flows.

### 8.2. Limitations

- Does not force consumers to receive exactly once.
- Never merges producer RDS + all downstream consumers into one global atomic commit.
- Requires an **operational transaction checker reading durable state**.
- Brokers enforce checkback limits, timeouts, retention, topic types, and edition eligibility.
- Returning `UNKNOWN` forever is unsafe—monitor unresolved transactions and reconcile.
- An RDS rollback cannot undo external emails/API calls triggered prematurely.
- If a checker reads a lagging read replica and mistakenly answers `ROLLBACK` for a committed order, valid events are permanently lost.

## 9. Transaction Checkers Must Read Durable Authoritative State

**Wrong:**

```java
// WRONG PSEUDOCODE: in-memory producer state disappears on restart.
boolean committed = localMap.get(eventId);
return committed ? COMMIT : ROLLBACK;
```

If the producer restarts, `localMap` empties; a recovering instance sees `false` and returns `ROLLBACK`, dropping an event for an already committed order!

**Correct principles:**

1. Assign a unique, deterministic `event_id` or `business_transaction_id`.
2. Let the local transaction persist both the business row **and durable transaction evidence** in RDS.
3. Have the checker query **authoritative primary DB state**, never lagging read replicas to infer absence.
4. Return `COMMIT` when durable `COMMITTED` evidence exists.
5. Return `ROLLBACK` only upon clear durable evidence of abort/impossibility.
6. On timeouts, read failures, or ambiguity, return `UNKNOWN`/retry per SDK contract—never treat "DB unreachable" as `ROLLBACK`.
7. Track checkback caps/timeouts per broker docs and alert before windows expire.

### 9.1. "Row Not Seen Yet" Does Not Always Mean Rollback

While a slow DB transaction is still executing, a checker query will not see the uncommitted row yet. Returning `ROLLBACK` on an empty `SELECT` can erase an event right before the TX commits. Model a strict **state and timing contract**:

```text
PREPARING -> COMMITTED
          -> ABORTED

UNKNOWN/IN_PROGRESS: not enough evidence, retry/check within allowed window
COMMITTED: authoritative DB evidence
ABORTED: explicit durable cancellation or a proven non-commit condition
```

Without durable abort records, be conservative distinguishing "still inflight" from "definitely rolled back."

### 9.2. Never Make Irreversible Decisions from Eventual Reads

Querying an async read replica for transaction checks is hazardous: replication lag hides committed rows, tricking checkers into rolling back live messages. Route correctness-critical checks to authoritative primary reads and test failovers/lag explicitly.

## 10. RocketMQ Transactional Flow Pseudocode

Because RocketMQ 4.x and 5.x SDK APIs differ, the snippet below uses **lesson-defined pseudocode**, not compilable SDK calls:

```java
// PSEUDOCODE, NOT actual RocketMQ SDK APIs.
eventId = newStableEventId();
prepared = rocketMq.prepareTransactionalMessage(
    topic = "commerce.order.events",
    key = eventId,
    body = serialize(OrderCreated(eventId, orderId, schemaVersion))
);

if (!prepared.confirmed()) {
    // No confirmation broker accepted the half message;
    // do not start local transaction under this flow.
    return failure;
}

try {
    businessTx.commitOrderAndTransactionEvidence(orderId, eventId);
    rocketMq.commitPreparedTransaction(prepared.transactionId());
} catch (KnownBusinessRollback e) {
    rocketMq.rollbackPreparedTransaction(prepared.transactionId());
} catch (UncertainOutcome e) {
    // Never guess COMMIT/ROLLBACK when RDS or broker state is uncertain.
    rocketMq.deferToTransactionCheck(prepared.transactionId());
}
```

**Important caveat:** methods like `prepareTransactionalMessage`, `commitPreparedTransaction`, and `deferToTransactionCheck` are purely illustrative and will not compile against any SDK. Consult exact Alibaba Cloud RocketMQ 4.x/5.x docs to wire real listeners, checkers, and producer lifecycles.

### 10.1. What Happens if Broker `COMMIT` Times Out?

If local RDS committed cleanly while the broker's `COMMIT` response timed out, the producer does not know whether consumers will see the message. Never fabricate a new `eventId`; let checkbacks/reconciliation resolve using the original `event_id` while consumers deduplicate safely.

## 11. RocketMQ Transactional Message Failure Matrix

| Failure point | Observation | Safe mitigation |
|---|---|---|
| Half send unconfirmed | Uncertain whether broker staged half message | Do not commit local TX under half-first flow; investigate send |
| Local TX rolls back | No business state persisted | Roll back half message |
| Local TX commits, `COMMIT` reply lost | DB committed, broker visibility uncertain | Checkback/reconcile from authoritative DB |
| Producer crashes after DB commit | Final decision never sent | New instance checker queries DB and returns `COMMIT` |
| Checker cannot reach RDS | Cannot verify commit | Return `UNKNOWN` if supported; bounded retries + alert |
| Checker hits lagging replica | Row absent temporarily | Never infer rollback from stale replica reads |
| Broker checkback window expires | Unresolved messages follow broker expiry policy | Monitor unresolved age; backstop with outbox/reconciliation |
| Broker commits, consumer fails | Message retries / enters DLQ | Consumer idempotency + DLQ runbook |
| Invalid topic/quota/config | Broker rejects half message | Do not execute unprepared business transaction |

**Never assume exact broker unresolved-message disposition** without verifying edition/version docs—max checks, intervals, and final disposition vary.

## 12. Transactional Message vs. Transactional Outbox

| Criterion | RocketMQ transactional message | Transactional outbox |
|---|---|---|
| Primary durability anchor | Broker half message + DB evidence for checkbacks | Business row + outbox row inside one DB transaction |
| Needs broker online at TX time? | Usually needs half send to succeed first | No; API commits RDS even during broker outages |
| SDK/broker lock-in | High | Minimal in business TX; relay isolates broker adapter |
| Operational complexity | Checker logic, `UNKNOWN` lifecycle, checkback windows | Relay/CDC, leases, table growth, duplicates |
| Switching brokers | Redesign transaction flow | Keep outbox table; swap relay adapter |
| Long-term durability | Bounded by broker/checkback limits | Persists in DB per retention policy until published |
| Exactly-once consumption | No | No; needs consumer inbox/idempotency |
| Delivery latency | Right after local TX decision | Depends on polling interval / CDC lag |
| Extended broker outages | May force rejecting new orders | Accepts orders and buffers safely up to DB capacity |
| Top failure risk | Buggy checker or unresolved expiry | Relay crash/backlog or unpruned table growth |

Complex platforms can combine patterns, yet **combining them never magically creates cross-service exactly-once**. Keep one authoritative source of truth, clear ownership, and end-to-end reconciliation.

## 13. Transactional Outbox: Writing Business State and Event in One Transaction

**Core idea:** whenever an order is created, one RDS transaction executes:

1. Insert into `orders`.
2. Insert into `outbox_events` with `event_id`, aggregate metadata, payload, and version.
3. Commit both or roll back both together.

An asynchronous relay/publisher reads unpublished rows and sends them to the broker. During broker downtime, orders **still commit cleanly** while events wait in the outbox until connectivity returns.

```mermaid
sequenceDiagram
    participant API as Spring Boot order-service
    participant DB as RDS
    participant Relay as Outbox relay
    participant MQ as RocketMQ
    participant C as Consumer
    API->>DB: BEGIN
    API->>DB: INSERT orders
    API->>DB: INSERT outbox_events
    API->>DB: COMMIT
    DB-->>API: Business transaction committed
    Relay->>DB: Claim unpublished outbox rows
    DB-->>Relay: Event with event_id
    Relay->>MQ: Publish integration event
    MQ-->>Relay: ACK (when received)
    Relay->>DB: Mark published / preserve audit
    MQ->>C: Deliver event (can retry)
    C->>C: Idempotent business processing
```

**Internal guarantee:** when `orders` and `outbox_events` share the **same database, `DataSource`, and transaction manager**, RDS atomicity ensures no committed order lacks an outbox row. **Broker publication still remains asynchronous outside that transaction.**

### 13.1. Conditions for "Eventual Publication"

An outbox protects **publish intent** across app crashes, yet achieves eventual delivery only if:

- The DB remains intact and outbox rows are never purged prematurely.
- Relays/CDC stay healthy with backlog alerts and retries.
- Broker permissions, topics, and network paths work.
- Permanent serialization errors are flagged rather than swallowed silently.
- Poison rows and orphan records have remediation workflows.
- Broker retention and consumers stay healthy.

Never promise "100% guaranteed delivery" if rows can be purged or silent errors ignored.

## 14. MySQL Schema Design for Orders and Outbox

Sample **MySQL 8.x lab** DDL; adapt types, charsets, and constraints for your RDS version and business domain.

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    currency CHAR(3) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    updated_at_utc DATETIME(6) NOT NULL
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;

CREATE TABLE outbox_events (
    event_id CHAR(36) PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(128) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    payload JSON NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    created_at_utc DATETIME(6) NOT NULL,
    available_at_utc DATETIME(6) NOT NULL,
    claimed_by VARCHAR(128) NULL,
    claim_until_utc DATETIME(6) NULL,
    published_at_utc DATETIME(6) NULL,
    last_error_code VARCHAR(80) NULL,
    INDEX idx_outbox_pending (status, available_at_utc, created_at_utc),
    INDEX idx_outbox_aggregate (aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;
```

**Do not treat this as production-tuned DDL:** evaluate `JSON`, `CHAR(36)` UUID vs. `BINARY(16)`, indexing overhead, status constraints, partitioning, and collations against your workload.

### 14.1. Mandatory Preconditions

- `orders` and `outbox_events` live on the same transactional DB resource.
- Stable unique `event_id` generated deterministically before persistence.
- Payload captures committed **business facts** with zero secrets.
- `aggregate_version` enables downstream order/version detection.
- Explicit outbox retention and archival policies exist.
- Indexes speed pending polling without excessive write amplification.
- Audit columns record delivery attempts and failures.

### 14.2. Never Dump Entire JPA Entities into Payloads

JPA entities harbor lazy proxies, PII, and internal fields unfit for public contracts. Serialize explicit minimal event DTOs carrying `schemaVersion`:

```json
{
  "eventId": "4ac7128d-0891-4e98-b65f-0f3dd4d46e32",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "9001001",
  "aggregateVersion": 1,
  "tenantId": "tenant-demo",
  "occurredAtUtc": "2026-11-29T02:00:00Z",
  "data": {
    "orderId": "9001001",
    "status": "CREATED",
    "totalAmount": "125000.00",
    "currency": "VND"
  }
}
```

This JSON illustrates an event contract, not a mandatory Alibaba Cloud RocketMQ wire format. Omit shipping addresses, emails, tokens, and card numbers unless strictly required.

## 15. Spring Boot: Writing Order and Outbox in One Transaction

Practical **JDBC-layer** MySQL example with `NamedParameterJdbcTemplate`:

```java
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CreateOrderService {
    private final NamedParameterJdbcTemplate jdbc;
    private final EventJsonSerializer events;

    public CreateOrderService(
            NamedParameterJdbcTemplate jdbc,
            EventJsonSerializer events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void createOrder(long id, String trustedTenantId, String currency,
                            String amount) {
        String eventId = UUID.randomUUID().toString();
        // DATETIME(6) assumes verified UTC convention across JDBC/session;
        // domain timestamps originate from Clock/Instant.
        Instant occurredAt = Instant.now();

        jdbc.update("""
            INSERT INTO orders
              (id, tenant_id, status, total_amount, currency,
               aggregate_version, created_at_utc, updated_at_utc)
            VALUES
              (:id, :tenant, 'CREATED', :amount, :currency, 1,
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "id", id,
                "tenant", trustedTenantId,
                "amount", amount,
                "currency", currency));

        String eventJson = events.orderCreated(
            eventId, id, trustedTenantId, amount, currency, occurredAt);

        jdbc.update("""
            INSERT INTO outbox_events
              (event_id, aggregate_type, aggregate_id, aggregate_version,
               event_type, schema_version, tenant_id, payload, status,
               created_at_utc, available_at_utc)
            VALUES
              (:eid, 'Order', :agg, 1,
               'OrderCreated', 1, :tenant, :payload, 'NEW',
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "eid", eventId,
                "agg", Long.toString(id),
                "tenant", trustedTenantId,
                "payload", eventJson));
    }
}
```

**Assumptions and limits:**

- `EventJsonSerializer` is app-defined; code illustrates transaction boundaries rather than a complete project build.
- `amount` avoids binary floating-point drift; production code parses/validates `BigDecimal` precision and currency rules.
- Both `jdbc.update` calls must bind to the **exact same `DataSource` and `TransactionManager`**—never accidentally writing outbox rows via a separate DB pool.
- Calls must traverse the Spring proxy (`@Transactional`); self-invocation within the same bean bypasses transactions.
- On PostgreSQL, adapt SQL/timestamp/`JSONB` syntax rather than copying MySQL `UTC_TIMESTAMP(6)`.
- Zero broker network calls execute inside this DB transaction.
- Outbox insert failures must roll back the entire order—never swallow exceptions and commit an orphan order.

### 15.1. Testing Atomicity

Inject a deliberate failure on outbox insertion (e.g., duplicate `event_id` or runtime exception before commit). Expected result:

```text
orders row committed?       NO
outbox event committed?     NO
business result?            Failure; client retry by idempotency policy
```

If `orders` persists without `outbox_events`, inspect your `TransactionManager`/`DataSource` wiring, autocommit defaults, self-invocation, exception catching, or async boundaries.

## 16. `@Transactional` Boundaries to Remember

### 16.1. Proxies Do Not Intercept Internal Self-Calls

Calling `this.createOrder()` from another method on the same class skips Spring AOP proxies. Verify transaction behavior with real DB integration tests rather than mocked repository unit tests.

### 16.2. Checked Exceptions and Rollback Rules

By default, Spring `@Transactional` rolls back on unchecked exceptions; checked exceptions often require explicit `rollbackFor`. Swallowing an outbox write exception lets the order commit without its event. Always test failure paths, not just happy paths.

### 16.3. Never Send to the Broker Ahead of Commit in an Outbox Flow

Anti-pattern:

```java
@Transactional
public void createOrder() {
    orderRepository.save(order);
    rocketMq.send(event);  // Consumers may observe the event before DB commits.
    outboxRepository.save(event);
}
```

Sending synchronously inside the transaction reintroduces the dual-write hazard. Any fast-path optimization must execute **after commit** (e.g., `TransactionSynchronization.afterCommit`) while keeping the durable relay as recovery backstop—retaining identical `event_id`s for downstream deduplication.

### 16.4. Never Verify Recent Commits Against RDS Read Replicas

Relay and checker logic needing authoritative correctness must query the primary endpoint; replica lag causes false negatives.

## 17. Outbox Relay / Publisher: Responsibilities and State Machine

The relay must:

1. Poll eligible `NEW` or retryable rows whose `available_at_utc` is due.
2. Claim batches cleanly so multiple relay workers avoid overlapping sends.
3. Publish to the target topic/queue carrying stable `event_id`/routing keys.
4. Update outbox status in RDS only upon broker ACK.
5. Apply bounded retries with backoff, recording error codes and attempt counts.
6. Reclaim stale leases when workers crash.
7. Move permanent poison rows to `BLOCKED`/manual triage instead of silent deletion or endless spinning.
8. Emit metrics for oldest pending age, publish rate, error counts, and DB growth.

State machine:

```mermaid
flowchart LR
    New["NEW"] --> Claimed["CLAIMED\nwith lease"]
    Claimed --> Published["PUBLISHED\nbroker ACK observed"]
    Claimed --> Retry["RETRY\nnext eligible time"]
    Retry --> Claimed
    Claimed --> Blocked["BLOCKED\noperator review"]
    Claimed -. "Lease expires\nworker crash" .-> Retry
    Blocked --> Retry
```

**Key insight:** leases minimize overlap across relays, yet cannot eliminate duplicates when sends time out, leases expire during slow broker calls, or ACKs drop. Consumer idempotency stays mandatory.

### 17.1. Never Turn the Outbox into an Unbounded Queue

Extended broker outages grow outbox tables until disk fills and OLTP performance collapses. Enforce capacity headroom, alerts, circuit breakers, and backpressure/shedding policies—never delete unsent critical events merely to free disk.

## 18. Batch Claiming with MySQL 8.x and `SKIP LOCKED`

Claim a batch inside a brief DB transaction:

```sql
-- MySQL 8.x lab; confirm syntax and lock semantics on your RDS version.
START TRANSACTION;

SELECT event_id
FROM outbox_events
WHERE status IN ('NEW', 'RETRY')
  AND available_at_utc <= UTC_TIMESTAMP(6)
ORDER BY created_at_utc, event_id
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- App binds the locked event IDs and updates them:
-- UPDATE outbox_events
-- SET status = 'CLAIMED',
--     claimed_by = :worker,
--     claim_until_utc = DATE_ADD(UTC_TIMESTAMP(6), INTERVAL 60 SECOND),
--     attempts = attempts + 1
-- WHERE event_id IN (... locked IDs ...);

COMMIT;
```

**Illustrative SQL flow only** (not a literal stored procedure; bind parameters properly). Commit the claim lease **before** sending over the network to the broker so DB row locks never hang across network I/O.

### 18.1. Why Use `SKIP LOCKED`?

Parallel relay instances grab disjoint batches without blocking behind another worker's locks. Caveats:

- Older MySQL 5.7 deployments lack `SKIP LOCKED` and need alternative claiming strategies.
- Reads reflect queue-claiming snapshots unsuitable for consistent audit reporting.
- Retried or locked rows can experience relative starvation.
- `ORDER BY` on polled batches alone does not ensure global publish order across concurrent relays.
- Requires proper indexing and tested isolation behavior.

### 18.2. Reclaiming Expired Leases

A recovery sweep detects stalled claims:

```sql
-- MySQL example; batch safely in lab.
SELECT event_id
FROM outbox_events
WHERE status = 'CLAIMED'
  AND claim_until_utc < UTC_TIMESTAMP(6);
```

Avoid resetting claims aggressively while a healthy worker is merely waiting on a slow broker ACK; incorporate worker tokens/fencing, lease heartbeats, and conservative timeouts. Because reclaims can cause duplicate publishes, consumers must remain idempotent.

### 18.3. PostgreSQL Alternative

Modern PostgreSQL also supports `FOR UPDATE SKIP LOCKED`, though timestamp functions, MVCC conflict behavior, isolation levels, and `JSONB` differ—never run MySQL-specific `DATETIME(6)` / `UTC_TIMESTAMP(6)` syntax verbatim on PostgreSQL.

## 19. Relay Crash Windows: Why Duplicates Still Occur

```text
T0  Outbox event E is NEW
T1  Relay A claims E
T2  Relay A sends E to RocketMQ
T3  Broker ACKs E
T4  Relay A crashes before UPDATE outbox status=PUBLISHED
T5  Lease expires; Relay B claims and resends E
T6  Consumer sees E at least once, possibly twice
```

This reflects a fundamental boundary: **no single atomic transaction spans broker ACK and RDS `PUBLISHED` updates.** Flipping them—marking `PUBLISHED` before broker ACK—is worse, risking lost events if sends fail afterward.

### 19.1. When to Mark `PUBLISHED`?

Only after receiving a valid SDK/broker ACK. Never mark `PUBLISHED` on uncertain timeouts. Retry using the **same `event_id`** and rely on consumer deduplication.

### 19.2. What `PUBLISHED` Means—and What It Does Not

- `PUBLISHED`: the relay received a protocol-level broker ACK.
- Does **not** mean consumers processed the event.
- Does **not** mean BI tables updated.
- Does **not** protect the message past broker retention expiry.
- Does **not** establish downstream exactly-once execution.

End-to-end SLIs require tracking consumer completion state independently.

## 20. Outbox Relay Polling vs. CDC

| Criterion | DB polling | CDC / binlog / WAL |
|---|---|---|
| Event source | SQL queries on `outbox_events` | Database transaction log stream |
| Latency | Tied to poll interval / backlog | Potentially lower with healthy connectors |
| RDS load | Index scans and status updates | Log reading + sink pipeline |
| Complexity | Worker leases, retries, sweeps | Connectors, checkpoints, schemas, DLQs |
| Ordering | Needs explicit per-aggregate design | Follows source log order yet still needs end-to-end guards |
| Failure modes | Worker crashes, stale leases, DB lock contention | Binlog retention expiry, connector lag, resnapshots, duplicates |
| Broker portability | Easy adapter swap inside relay | Tightly coupled to sink connector capabilities |
| Auditing | Visible state directly in outbox table | Pipeline offsets + outbox table |
| Scaling | Bounded by concurrent poll contention | Bounded by partition/connector throughput |

On Alibaba Cloud, evaluate **DTS/CDC or supported connectors** where engine, sink, and Region match. Never assume DTS automatically maps raw outbox rows into exact RocketMQ event envelopes, routing keys, and error contracts without explicit transforms and deduplication.

### 20.1. CDC Log Retention Risks

If a CDC connector pauses longer than binlog/WAL retention, checkpoints age out and incremental resume breaks. Maintain snapshots and reconciliation—never fast-forward offsets blindly while pretending zero events were dropped.

### 20.2. Polling Is Not Automatically Inferior to CDC

For moderate throughput and operational simplicity, indexed batch polling with leases is predictable and easy to debug. CDC shines at high volume or sub-second latency, adding infrastructure dependencies and operational complexity. Decide via **measured p95 lag, RDS load, failure recovery, cost, and team skill**.

## 21. Preserving Event Order Per Aggregate

One order emits:

```text
OrderCreated(order=42, version=1)
OrderPaid(order=42, version=2)
OrderCancelled(order=42, version=3)
```

Global ordering across partitions and workers does not exist automatically; concurrent relays claiming batches can send `version=2` ahead of `version=1`.

### 21.1. Ordering Principles

- Include monotonic per-transaction `aggregate_id` and `aggregate_version`.
- Map `aggregate_id` to broker partition/message groups where supported, verifying exact RocketMQ edition/version semantics.
- Serialize relay publishing per aggregate when causal order is strictly required without locking unrelated aggregates.
- Track durable `last_processed_version` in consumers to handle duplicates and out-of-order arrivals.
- Never jump straight to version 3 when version 2 has not applied (unless events are self-contained idempotent state snapshots).
- Enforce version guards on DLQ replays just as strictly as live streams.

### 21.2. How Consumers Handle Out-of-Order Events

| Condition | Recommended reaction |
|---|---|
| Re-received already applied version | Idempotent no-op by `event_id`/version |
| Received `currentVersion + 1` | Apply transaction and advance version |
| Future version skipping a gap | Defer/retry/reconcile; never skip silently |
| Full state snapshot event | Upsert strictly if `incomingVersion > currentVersion` per contract |
| Delta event (e.g., `+5`) | Requires strict ordered application without repeats |

Independent aggregates never need global single-threaded bottlenecks.

## 22. Consumer Inbox: The Idempotent Boundary

Consumers receive duplicate `event_id`s due to:

- Broker redeliveries after dropped ACKs.
- Relay republishes after crashes or lease expiries.
- Consumer group rebalances.
- Operator DLQ replays.
- Manual retries on uncertain outcomes.
- Network partitions or expired visibility timeouts.

Prevent double execution with an **inbox table** enforcing uniqueness on `(consumer_name, event_id)`:

```sql
-- MySQL lab:
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id CHAR(36) NOT NULL,
    processed_at_utc DATETIME(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET utf8mb4;
```

Uniqueness covers only marked records: **inserting the inbox row must share one local transaction** with the business DB update so an inbox marker never commits if the business mutation failed.

### 22.1. Consumer Transaction Flow

```mermaid
sequenceDiagram
    participant MQ as RocketMQ
    participant C as Inventory consumer
    participant DB as Inventory RDS
    MQ->>C: Deliver event E
    C->>DB: BEGIN
    C->>DB: Insert unique inbox (consumer, E)
    alt Event not processed
        C->>DB: Apply inventory business effect
        C->>DB: COMMIT
        C-->>MQ: ACK
    else Event already processed
        C->>DB: No-op / finish transaction
        C-->>MQ: ACK
    else DB failure
        C->>DB: ROLLBACK
        C-->>MQ: NACK / retry according to SDK
    end
```

Thus, **multiple broker deliveries yield one local DB commit** whenever unique constraints, transaction boundaries, and ACKs line up properly. Lost ACKs merely generate harmless no-op redeliveries.

## 23. MySQL Idempotent Consumer: Practical Example

Spring JDBC sample scoped strictly inside **one MySQL database** (event types/parsers app-defined; broker SDK adapter omitted):

```java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReserveInventoryHandler {
    private final NamedParameterJdbcTemplate jdbc;

    public ReserveInventoryHandler(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean handle(ReserveInventoryEvent event) {
        // MySQL-only lab: inbox primary key covers (consumer_name, event_id).
        int inserted = jdbc.update("""
            INSERT IGNORE INTO consumer_inbox
              (consumer_name, event_id, processed_at_utc)
            VALUES (:consumer, :event, UTC_TIMESTAMP(6))
            """, Map.of(
                "consumer", "inventory-reserver-v1",
                "event", event.eventId()));

        if (inserted == 0) {
            // Already processed (or ignored due to another error—check warnings).
            return false;
        }

        int updated = jdbc.update("""
            UPDATE inventory
               SET available = available - :units
             WHERE tenant_id = :tenant
               AND sku = :sku
               AND available >= :units
            """, Map.of(
                "units", event.units(),
                "tenant", event.tenantId(),
                "sku", event.sku()));

        if (updated != 1) {
            throw new IllegalStateException("Inventory not reservable");
            // Transaction rolls back inbox insert as well.
        }
        return true;
    }
}
```

**Design warnings:**

- `ReserveInventoryEvent` and `inventory` DDL are omitted here; code illustrates transaction boundaries rather than a buildable project.
- `INSERT IGNORE` is **MySQL-specific** and downgrades certain data errors to warnings; production code should inspect exact SQL error codes / duplicate-key exceptions rather than treating every `inserted == 0` as a duplicate.
- Configure `TransactionManager` and rollback rules on the matching `DataSource`.
- Inbox and `inventory` must live in the same DB resource; cross-DB updates demand Sagas/compensations.
- Insufficient stock is a valid business rejection, not an error to retry forever—persist `InventoryReservationRejected` or durable rejection state instead.
- `eventId` must remain invariant across retries; validate tenant and schema before applying.
- Call the broker SDK **ACK strictly after the `@Transactional` method commits**—never mid-transaction.
- When distinct `eventId`s could represent one business action, guard with an additional **business idempotency key** (e.g., `order_id`).

### 23.1. Version Updates Require Locks or Conditional Checks

For sequential order versions, read and update `last_seen_version` inside the same transaction via row locks or optimistic compare-and-set. Inboxes stop repeated identical `event_id`s, not conflicting IDs or out-of-order events.

## 24. Idempotency Beyond the Inbox: HTTP, Payments, and Emails

When a consumer triggers external APIs after `OrderPaid`:

```text
T0  Consumer calls payment provider
T1  Provider executes charge
T2  HTTP response times out
T3  Consumer retries charge
T4  Customer gets charged twice
```

An RDS inbox **cannot pull an external provider into your DB transaction**. Safeguards:

- Pass deterministic provider **idempotency keys** tied to the business operation.
- Query provider status before retrying uncertain outcomes.
- Persist an internal state ledger: `REQUESTED → SUCCEEDED / FAILED / UNKNOWN`.
- Reconcile with the provider instead of firing unguarded repeat charges.
- For email/SMS, log deliveries durably and align duplicates with notification policy.
- Use Sagas and compensations across multi-service side effects.

### 24.1. Business Keys Beat Event IDs in Upstream Retries

If a caller retries `POST /orders` twice without an HTTP idempotency key, the API creates two valid orders with two distinct `event_id`s—and a consumer inbox happily processes both! Enforce business idempotency keys, unique constraints, and rules **ahead of emitting events**.

## 25. Event Schemas, Compatibility, and Versioning

Integration events are **inter-service contracts**. Never alter fields arbitrarily without testing consumers.

### 25.1. Recommended Envelope Fields

- Stable, unique `event_id`.
- `event_type` and `schema_version`.
- `aggregate_type`, `aggregate_id`, and `aggregate_version`.
- `tenant_id` derived from trusted auth context.
- `occurred_at_utc` (and `published_at` if helpful).
- Clean `trace_id`/`correlation_id` without PII.
- Minimal contract `data`.
- Optional `causation_id` linking commands and events.
- Retention/routing metadata if required.

### 25.2. Evolve Schemas via Expand-and-Contract

Version 1:

```json
{"eventType":"OrderCreated","schemaVersion":1,"data":{"orderId":"42"}}
```

Version 2 adds a nullable field:

```json
{"eventType":"OrderCreated","schemaVersion":2,"data":{"orderId":"42","currency":"VND"}}
```

Consumers must handle older versions gracefully or reject/quarantine cleanly—never assuming new fields always exist on historical events, and never redefining `orderId` semantics or monetary precision in place.

### 25.3. Event Schemas Differ from DB Schemas

Renaming an RDS column need not alter the external event contract, whereas evolving an integration event affects downstream consumers even if the database stays static. Keep schemas and compatibility tests decoupled.

## 26. Routing Keys, Topics, and Consumer Groups

On event brokers, **topics** act as logical channels while **consumer groups** and **subscriptions** determine fan-out vs. shared load balancing.

Example commerce layout:

```text
Topic: commerce.order.events
  Message key: event_id or aggregate_id per purpose
  Event types:
    OrderCreated
    OrderPaid
    OrderCancelled

Consumer groups:
  inventory-reservation
  payment-orchestration
  analytics-projection
  notification-dispatch
```

Never place user emails or phone numbers in message keys, as routing keys surface in consoles and logs. Align topic retention, permissions, and throughput sizing.

### 26.1. Fan-Out Means Distinct Consumer Groups, Not One Shared Group

Typically, instances inside the **same consumer group** load-share messages, while **separate consumer groups** receive independent logical copies—always verify exact subscription semantics on your RocketMQ edition/model. Putting `inventory` and `analytics` in one shared group accidentally starves both services of half the events. Give **each bounded context its own consumer group** and scale instances within each group independently.

### 26.2. Message Keys vs. Ordering Keys

- `event_id` drives deduplication and tracing.
- `aggregate_id` groups/orders per entity where supported.
- `tenant_id` aids domain authorization/routing (avoid creating unbounded per-tenant topics by default).
- `trace_id` aids observability, never business identity.

Keep each field dedicated to its role and respect broker header/property limits.

## 27. Retries, Backoff, and Dead-Letter Queues

Tailor reactions by error type:

| Error | Classification | Action |
|---|---|---|
| Broker temporarily unavailable | Transient | Bounded retry + exponential backoff/jitter |
| DB deadlock / connection timeout | Possibly transient | Safe transaction-bounded retry |
| Schema validation failure | Permanent for current version | Quarantine/DLQ + fix producer/mapping |
| Consumer lacks topic/DB access | Config / security | Alert; apply least-privilege fix |
| Insufficient inventory | Business decision | Record durable rejection; stop retrying |
| Already-processed duplicate | Expected redelivery | No-op and ACK |
| Arrived ahead of dependency | Temporal / ordering | Bounded defer/retry; reconcile if prolonged |
| Payment gateway timeout | Uncertain external state | Query idempotency key / provider status |
| Slow outbox backlog drain | Capacity | Scale/throttle relays; never drop unsent events |

### 27.1. Exponential Backoff

Illustrative formula:

```text
delay_attempt_n = min(max_delay, base_delay * 2^(n-1)) + random_jitter

base_delay = 1s
max_delay  = 60s
jitter     = 0..500ms
```

This illustrates app/relay backoff rather than RocketMQ defaults. Broker retry schedules vary by SDK and consumer mode; never layer competing application loops blindly atop broker retries without checking cumulative delays.

### 27.2. A DLQ Is Not a Trash Can to Ignore

DLQs capture exhausted or quarantined events where configured:

- Alert on `DLQ growth` and oldest unreviewed message age.
- Store reason codes, `eventId`, `schemaVersion`, and an owner.
- Enforce authorized, audited replay tooling with dry-runs and idempotency.
- Check `aggregate_version` ordering whenever replaying aged events.
- Never log raw PII payloads publicly.
- Remember DLQ retention is finite—back up critical events externally if needed.

Never discard an outbox event after 10 serialization errors; flag it **`BLOCKED`**, alert an owner, fix the root issue, and replay safely.

## 28. Replays, TTL, Retention, and Poison Messages

Data lifetimes span multiple tiers:

- Outbox rows live in RDS until ACKed, then follow audit pruning policies.
- Broker topics retain messages per SKU/config.
- Consumer inboxes must retain keys **at least as long as your replay horizon**—or backstop with durable business uniqueness constraints.
- DLQs carry separate retention bounds.
- BI/OSS archives live longest, though payloads must remain schema-compatible for replay.

### 28.1. Common Trap: Pruning Inbox Tables Too Early

If `consumer_inbox` prunes after 7 days while an operator replays 30-day-old events, forgotten `event_id`s re-execute and double-deduct inventory! Protect against this by:

1. Matching inbox retention to backfill/replay windows.
2. Enforcing durable unique business constraints in core tables.
3. Filtering replays against current business state before acting.
4. Requiring reconciliation and approval before replaying irreversible actions.

Never size inbox retention from "the broker keeps 3 days" if archives permit longer replays.

### 28.2. Replaying Older Event Schemas

Replays must deserialize legacy schema versions cleanly. Maintain upcasters or compatibility adapters when replaying v1 archives into v3 consumers, and never purge aged legal/audit records blindly.

## 29. Eventual Consistency and User Experience

Post-order-creation lifecycle:

```text
T0: order committed RDS; outbox NEW
T1: API returns 201 with orderId, status=PENDING_RESERVATION
T2: relay sends OrderCreated
T3: inventory consumer reserves stock
T4: inventory publishes InventoryReserved
T5: order-service updates order status
T6: client GET order sees RESERVED
```

**Never tell the buyer at T1 that stock and payment already completed.** Expose clear workflow states plus timeouts/reconciliation:

- `CREATED`: RDS committed.
- `PENDING_INVENTORY`: awaiting warehouse.
- `RESERVED`: inventory confirmed.
- `REJECTED`: out of stock.
- `PAYMENT_PENDING`: awaiting payment confirmation.
- `COMPLETED`: business workflow fulfilled.
- `FAILED_COMPENSATION_REQUIRED`: needs compensation/manual intervention.

Where UX strictly demands synchronous confirmation at response time, design explicit synchronous boundaries after weighing timeout and failure impacts.

### 29.1. Read-Your-Writes and Authoritative Sources

Immediately querying an eventual read projection after `POST /orders` can yield a transient `404`. Mitigate via bounded client polling, authoritative primary fallback reads where appropriate, or `202 Accepted` status endpoints—recognizing eventual consistency as a bounded architectural trade-off rather than a bug.

## 30. Sagas and Compensation Across Multi-Service Workflows

An outbox guarantees publishing after one local commit, without coordinating across services. Multi-service orders use **Saga** workflows:

```mermaid
flowchart TD
    Create["Order CREATED"] --> Event["OrderCreated event"]
    Event --> Reserve["Inventory reserve"]
    Reserve --> Stock{"Stock available?"}
    Stock -->|No| Reject["InventoryRejected"]
    Stock -->|Yes| Pay["Payment request"]
    Pay --> Paid{"Payment confirmed?"}
    Paid -->|Yes| Confirm["Order CONFIRMED"]
    Paid -->|No| Release["Release inventory"]
    Reject --> Cancel["Order CANCELLED"]
    Release --> Cancel
```

Every step has its own local transaction, outbox, and idempotency. Failing downstream triggers explicit **compensating actions** (e.g., releasing reserved inventory)—there is no distributed `ROLLBACK` spanning RDS, RocketMQ, and payment gateways.

### 30.1. Compensation Does Not Rewrite History

Issuing a refund does not erase the original charge—both belong in the audit ledger. Likewise, shipped packages may require return workflows rather than instant cancellation. Design business-accurate compensations plus manual fallback states when automation cannot reverse an external step.

### 30.2. Choreography vs. Orchestration

- **Choreography:** services react to events cleanly with no central coordinator, at the cost of harder end-to-end lineage debugging.
- **Orchestration:** a stateful coordinator tracks progress and issues commands, improving visibility while introducing a component requiring HA and recovery.

Never hide multi-step orchestration state inside ephemeral memory across event handlers; persist Saga state cleanly.

## 31. Shielding APIs from Client Retries Generating Duplicate Orders

Outboxes bind one order row to one outbox row, yet client HTTP retries on `POST /orders` can still create **two separate orders**, each emitting valid events.

### 31.1. HTTP Idempotency Keys

API contract:

```text
POST /orders
Idempotency-Key: checkout-5ca3b...

Body: {...}

Same key + same payload -> same business result
Same key + conflicting payload -> conflict
```

Persist the key → order/result mapping under a **unique constraint in RDS inside the same order-creation transaction**, retaining keys across retry windows. Never trust volatile Redis TTLs alone when duplicate orders risk financial charges.

### 31.2. Every Layer Needs Its Own Idempotency Anchor

| Layer | Key | Risk mitigated |
|---|---|---|
| HTTP API | Client `Idempotency-Key` | Duplicate order creation |
| Outbox | `event_id` | Duplicate publish retries |
| Consumer inbox | `consumer_name` + `event_id` | Duplicate DB side effects |
| Business aggregate | Order/operation ID + version | Distinct `event_id`s repeating one business action |
| External payment | Provider idempotency key | Double charging |
| Reporting | Business ID + event version | Double counting |

No single key layer replaces the others.

## 32. Enforcing Order via Optimistic Concurrency

Suppose `InventoryReserved(order=42, version=2)` arrives ahead of `OrderCreated(version=1)`:

- For **delta** events, never apply stale version 1 to roll state backward.
- For **full state snapshots**, ignore older versions below current state.
- For sequential dependencies, defer version 2 until version 1 resolves.
- On prolonged gaps, reconcile from authoritative sources or escalate via DLQ.

**MySQL lab** optimistic update:

```sql
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :expected_previous_version;
```

Zero updated rows does not imply broken logic—check durable state to distinguish duplicates, gaps, missing aggregates, or concurrent races. Always bind SQL parameters via JDBC rather than pasting into shells.

### 32.1. Ordering Inside Outbox Relays

Concurrent relay workers polling the same aggregate can invert publish order. Preserve strict per-aggregate order via:

- Consistent partition/queue hashing per `aggregate_id` with serial production.
- Serial claiming per aggregate or sticky shard-to-worker ownership.
- Consumer-side causal version checks/deferrals.
- Versioned snapshot events allowing stale drops.

**Carrying `aggregate_version` in payloads alone never makes the broker enforce ordering**—it equips consumers to detect violations.

## 33. RocketMQ Transactional Messages in Spring Boot: Integration Structure

Confirm SDK/version details before coding. Recommended layering:

```text
OrderApplicationService
  -> RocketMqTransactionalPublisher (version-specific adapter)
      -> transaction lifecycle (half/commit/rollback)
      -> OrderLocalTransactionService
      -> OrderTransactionChecker
          -> authoritative RDS state
          -> retry/UNKNOWN when uncertain
  -> Metrics / audit / tracing
```

### 33.1. Never Execute Business Mutations Inside Checkers

Checkers **read committed state** to decide `COMMIT`/`ROLLBACK`/`UNKNOWN`—never creating orders or re-charging cards. Any fresh instance receiving a checkback must resolve exclusively from durable IDs in RDS.

### 33.2. Tracking the `UNKNOWN` Lifecycle

Illustrative app metrics:

```text
rocketmq_transaction_half_accepted_total
rocketmq_transaction_local_commit_total
rocketmq_transaction_local_rollback_total
rocketmq_transaction_check_total
rocketmq_transaction_check_unknown_total
rocketmq_transaction_unresolved_age_seconds
```

These are **illustrative custom metric names**, not default Alibaba Cloud metrics. Check exact broker checkback caps and timeout behaviors in edition docs.

### 33.3. Testing Producer Restarts and Checker Recovery

Lab tests:

1. Send half message.
2. Commit local DB transaction.
3. Terminate the producer before sending final commit/rollback.
4. Start a fresh producer/checker instance via supported SDK paths.
5. Confirm checker queries authoritative RDS and returns `COMMIT`.
6. Confirm consumer receives and handles idempotently.
7. Simulate unreachable DB during checkback: verify `UNKNOWN`, never false `ROLLBACK`.
8. Observe retry caps, elapsed limits, and final state.

**Never simulate crashes by wiping broker metadata or killing live cloud instances**—use clean SDK callbacks and isolated test fault injection.

## 34. Comparing Broker-Outage Business Policies

Transactional messages and outboxes trade off write availability differently.

### 34.1. Transactional Messages

When half-message ACK is required before committing locally, broker outages **pause or reject new orders**. That suits strict policies forbidding orders without prepared broker events, though business availability couples directly to the broker.

### 34.2. Transactional Outbox

While RDS stays healthy during a RocketMQ outage:

- APIs continue committing orders + outbox rows.
- Relays buffer and retry safely.
- Downstream inventory/payment fulfillment lags behind.
- Outbox storage grows steadily.
- Enforce flow-control thresholds if outages stretch excessively.

### 34.3. Backpressure Sizing

```text
Incoming orders per second = 300
Outbox events per order    = 2
New events per second      = 600

Broker outage duration     = 2 hours
Approx. queued events      = 600 × 7200
                            = 4,320,000 events

If avg event row footprint ~ 1 KiB (simplifying):
Raw payload alone ~ 4.1 GiB
Actual RDS disk usage > payload
(indexes, logs, fragmentation, metadata, backups)
```

During a 24-hour outage, backlog grows roughly 12x—never leave outbox growth unbounded trusting "RDS auto-scaling" to protect budgets and SLAs.

## 35. End-to-End Observability: DB Commit to Consumer Effect

Stitch traces and metrics across every hop:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as RDS
    participant Relay as Outbox relay
    participant MQ as RocketMQ
    participant Consumer as Inventory
    API->>DB: Commit order + outbox E
    Note over API,DB: committed_at_utc
    Relay->>DB: Fetch/claim E
    Relay->>MQ: Publish E
    Note over Relay,MQ: published_at_utc
    MQ->>Consumer: Deliver E
    Consumer->>Consumer: Inbox + inventory DB commit
    Note over MQ,Consumer: processed_at_utc
```

### 35.1. Signal Groups

| Group | Recommended SLIs / metrics | Alert condition |
|---|---|---|
| Outbox | Pending count, oldest age, retries, blocked count | Backlog or age climbing |
| Relay | Publish success/error, p95 publish latency | Broker/network/quota faults |
| Broker | Queue lag, backlog, retry/DLQ counts | Consumers falling behind |
| Consumer | Process p95, error rate, duplicate no-ops | Downstream DB slowness or poison events |
| Business | Commit-to-processed latency per event | E2E workflow misses SLO |
| RDS | CPU/IOPS/disk, deadlocks, lock waits | Outbox/consumer contention hitting OLTP |
| Security | Auth failures, anomalous topic access | IAM/ACL/network drift |
| Durability | Unsent outbox older than retention/replay limits | Risk of lost history |
| Cost | Messages/s, storage, retries, cross-Zone traffic | Unexpected spend spikes |

### 35.2. Measuring Latency Accurately

```text
publish_lag = published_at_utc - committed_at_utc
consume_lag = processed_at_utc - published_at_utc
end_to_end_lag = processed_at_utc - committed_at_utc
```

Because host clocks drift, prefer authoritative DB timestamps or properly correlated instrumentation. Never add `p95(publish_lag) + p95(consume_lag)` as `p95(end_to_end_lag)`—measure actual per-event completion distributions directly.

### 35.3. Correlation IDs Are Not Event IDs

Trace IDs follow call graphs while `event_id`s anchor deduplication and replays. Delayed consumer retries spawn fresh trace spans while carrying the original `event_id` and causation metadata. Never attach customer emails or payment cards to trace tags.

## 36. SLAs, SLOs, and Data Quality Indicators

Sample internal SLOs:

- 99% of committed `OrderCreated` events are **processed or validly rejected** by inventory within 60 s.
- 99.9% of outbox rows publish within 5 minutes.
- Zero `BLOCKED` outbox rows remain unalerted beyond 15 minutes.
- 100% of payment transitions reconcile against provider/ledger records.
- Duplicate events cause zero extra inventory deductions or charges.

**These targets are illustrative**, not Alibaba Cloud RocketMQ or RDS SLAs.

### 36.1. Distinguishing Processing Outcomes

- `ACK_SUCCESS`: consumer confirmed protocol receipt.
- `DB_COMMITTED`: consumer persisted the business mutation.
- `BUSINESS_REJECTED`: valid technical execution rejecting out-of-stock orders.
- `RETRY_PENDING`: awaiting transient resolution.
- `DLQ/BLOCKED`: requires intervention.

Handling `OrderCreated` and emitting `InventoryRejected` represents **technical processing success** even when the business order cancels—dashboards must separate both.

### 36.2. Always Use the Right SLO Denominator

If a crashed relay stops publishing entirely, counting messages delivered to consumers hides silent gaps. Anchor delivery SLO denominators on **committed RDS outbox rows** inside each time window.

## 37. Throughput and Capacity Planning

Hypothetical load:

```text
Peak API writes:         500 orders/s
Average emitted events:  2.5/order
Outbox input rate:       1,250 events/s

Average payload bytes:   1,000 B
Payload ingestion:       ~1.25 MB/s (decimal)

Relay sustainable send:  1,800 events/s
Consumer effective cap:  1,000 events/s
```

Even with relays outpacing ingress (`1,800 >= 1,250`), consumers lag behind (`1,000 < 1,250`), growing broker backlog by **~250 events/s** before retries and partition skew. An empty outbox alone never guarantees downstream health.

### 37.1. Multi-Dimensional Bottlenecks

- Relay poll scans, batch sizes, and RDS connections.
- Broker throughput/quotas, topic types, and network bandwidth.
- Partition/queue counts, ordering locks, and hot keys.
- Consumer CPU/RAM and DB pools on ECS/ACK/SAE.
- DB write IOPS, row locks, indexes, and inbox table growth.
- Serialization and compression CPU overhead.
- DLQ/retry traffic plus replay bursts.
- Cross-Zone/Region RTT and VPC endpoints.
- Tail latency SLOs rather than flat averages.

### 37.2. Tune by Measurement, Not Blind Worker Scaling

Adding 10 relay pods worsens an RDS-bound bottleneck; adding consumer replicas fails when one hot aggregate serializes on one queue. Measure per-stage latency and enforce rate caps and backpressure before scaling blindly.

## 38. Costs on Alibaba Cloud

| Component | Cost drivers |
|---|---|
| RDS outbox | Inserts, indexes, polling queries, deletes/archival, binlogs, backups |
| RDS consumer inbox | Unique checks, updates, retention/storage |
| RocketMQ | Message calls/traffic, instances, queues, storage/retention per billing SKU |
| ECS / ACK / SAE | Relay and consumer compute plus autoscaling |
| Network | VPC/cross-Zone/cross-Region/egress charges where billed |
| DTS / CDC | Sync tasks, retention, and throughput |
| SLS / ARMS / CloudMonitor | Logs, metrics, traces, alerting |
| OSS archive | Historical payloads, storage tiers, retention |
| Retries / DLQ | Republishes, extra compute, extra storage |
| Operations | On-call time, incident recovery, reconciliation |

Unit pricing varies across products, editions, Regions, and billing modes. Never declare RocketMQ transactional messages inherently cheaper or costlier than outboxes without accounting for full RDS, relay, retry, observability, and engineering costs.

### 38.1. Retention Math

At 1M events/day averaging 1 KiB payload, **raw payload alone** adds ~0.95 GiB/day (`GiB`) before indexes, metadata, binlogs, and backups. Holding 90 days of `PUBLISHED` rows inside transactional RDS bloats OLTP storage—prune or archive to OSS per retention policy, while **never deleting unconfirmed `NEW`/`CLAIMED` rows**.

### 38.2. FinOps Guardrails

- Tag cloud resources by team, service, and environment where supported.
- Track cost per 1M verified business events including retries.
- Enforce concurrency caps, retention limits, and payload budgets.
- Archive cold audit payloads to OSS instead of live OLTP RDS tables.
- Audit actual autoscaler utilization instead of granting unlimited `maxReplicas`.
- Factor cross-Region egress into DR designs.

## 39. Security, Tenant Isolation, and Sensitive Data

Event pipelines broadcast state widely across services, amplifying access-control risks.

### 39.1. Security Layers

- **VPC / private endpoints:** keep RDS, RocketMQ endpoints, and apps in managed private networks with tight SGs, allowlists, and routes.
- **RAM and credentials:** assign least-privilege per-topic/per-group identities and ACLs—never root/account-wide AccessKeys.
- **TLS:** enable transport encryption and strict certificate validation where supported.
- **Encryption at rest:** protect RDS backups/storage, broker persistence, and archives with KMS where supported.
- **Payload minimization:** strip unnecessary PII, secrets, and payment credentials before publishing.
- **Tenant authorization:** bind `tenant_id` from verified caller context and verify ownership at consumer DB writes.
- **Schema validation:** enforce payload sizes and schemas to block malformed/malicious injections.
- **Auditing:** log producer/consumer identities, schema versions, `event_id`s, statuses, and config changes.
- **Deletion / retention compliance:** account for brokers, DLQs, outboxes, and OSS archives when honoring data-deletion mandates.

### 39.2. Never Let Broker ACLs Bypass Business Authorization

A shipping consumer should not blindly ship orders upon seeing `InventoryReserved` from any authorized publisher if order invariants forbid it—validate origin, signatures/routing where applicable, and authoritative state.

### 39.3. Credential Rotation Mid-Flight

Unplanned rotations disrupt live publishers and consumers; coordinate dual-user rollouts, monitor auth failures, bound retries, and never bypass broken rotations by opening public brokers or wildcard permissions.

## 40. Multi-Zone and Multi-Region HA/DR

Inspect each failure domain explicitly:

| Failure | Potential impact | Recovery |
|---|---|---|
| Spring Boot API crash | Caller gets ambiguous response | HTTP `Idempotency-Key` + authoritative RDS lookup |
| RDS primary failover | Open TXs abort, connections reset | Retry TX at safe boundaries; verify commits |
| Relay crash | Lease expires; duplicate sends | Reclaim lease + consumer inbox |
| Broker outage | Outbox grows or half-sends fail | Backpressure + reconnect once healthy |
| Consumer crash | Message redelivery | Inbox + local transaction |
| Read replica lag | Stale checkers / lookups | Route correctness checks to primary |
| OSS / BI outage | Delayed analytics | Replay/rebuild from archives |
| Zone outage | Multi-component disruption | Multi-AZ HA + sync/async replication per edition |
| Region outage | Compute, RDS, MQ, identity, network down | Cross-region DR plan matching RPO/RTO |
| Accidental purge of unsent outbox rows | Lost publish intent | Restore/reconcile from business orders |

**Multi-AZ HA does not equal cross-Region zero-RPO.** If a DR Region restores RDS to an earlier point-in-time while broker replication holds slightly different events, reconcile versions and idempotency explicitly—never merely flip DNS and declare consistency.

### 40.1. Cross-Region DR Requires Reconciliation from Business Truth

If Region A's RDS committed `OrderCreated` and replicated the event to Region B's broker ahead of DB replication, Region B consumers receive an order absent from DB B (or vice versa). Plan **consistent cutoffs, ordered replays, and idempotent reconciliation**.

## 41. Runbook: Rising Outbox Backlog

### 41.1. Triage

1. Record UTC timestamp, Region, RDS/broker instances, topics, and app/relay versions.
2. Inspect counts of `NEW`, `RETRY`, expired `CLAIMED`, `BLOCKED`, and oldest pending age.
3. Check relay heartbeats and producer connection/auth/quota errors.
4. Check RDS CPU/IOPS/locks/storage and slow queries.
5. Inspect broker health and consumer lag.
6. Identify the earliest failing event, `schemaVersion`, and recent change tickets.

### 41.2. Stabilization

- On expired credentials, rotate/restore least-privilege identities (never root).
- On broker outages, curb retry storms with backoff/jitter and ingress throttling.
- On RDS overload, shrink relay poll batches/concurrency to prioritize live OLTP orders.
- Move poison payloads to `BLOCKED`, file incidents, and preserve audits.
- Fix broken lease/reclaim timers deliberately—never clear pending backlogs by deletion.
- Enforce ingress backpressure ahead of storage exhaustion; never purge unsent events.

### 41.3. Recovery

1. Cap backlog drain rates inside broker and consumer limits.
2. Confirm `event_id`s stay intact and duplicates deduplicate cleanly.
3. Monitor end-to-end lag to consumer DB commits.
4. Verify zero `aggregateVersion` gaps remain.
5. Record drained counts, recovery duration, cost, and remaining `BLOCKED` items.
6. Audit SLO/RPO compliance and root cause post-incident.

## 42. Runbook: Duplicate or Out-of-Order Consumer Effects

### 42.1. Duplicate Side Effects

1. Determine whether repeats share **one `event_id`** or carry two `event_id`s for one business action.
2. Audit `consumer_inbox` unique constraints and transaction boundaries.
3. Verify consumer ACKs happen strictly *after* DB commits.
4. Confirm external API idempotency keys stay deterministic across retries.
5. Reconcile payments and inventory directly against authoritative ledgers.
6. Never simply purge duplicate broker records and close the ticket.

### 42.2. Out-of-Order Execution

1. Inspect `aggregate_id`, `aggregate_version`, and `event_id` history.
2. Check routing keys, partition/queue assignments, and relay/producer concurrency.
3. Check consumer `last_processed_version` and missing predecessors.
4. Drop truly stale snapshots safely if contract allows.
5. For missing predecessors, defer and replay/reconcile from outbox/source.
6. Never overwrite newer state with older versions merely to silence errors.

## 43. Runbook: Prolonged RocketMQ `UNKNOWN` Checkbacks

1. Record half/transaction IDs, `event_id`, producer group/instance/version, and broker state via supported APIs.
2. Query local RDS transaction evidence against the authoritative primary endpoint.
3. Inspect checker exceptions, timeouts, and broker checkback metrics.
4. Classify definitively into `COMMITTED`, `ABORTED`, or `IN_PROGRESS`/`UNCERTAIN`.
5. Never conclude rollback because a read replica lacked the row.
6. Confirm transaction checker registration/lifecycle across restarts.
7. Cross-check broker timeout/checkback ceilings in exact RocketMQ version docs.
8. If an order committed after broker checkback windows expired, reconcile and republish safely with the **same stable `event_id`** for idempotent consumers.
9. Escalate indeterminate cases to data owners—never guess.
10. Record postmortem and harden monitoring/DR.

Never attempt ad-hoc broker metadata edits via raw shells; use provider APIs/console under change control.

## 44. Runbook: DLQ, Replay, and Recovery After Retention Expiry

1. Identify topic, group, message IDs, retry counts, and DLQ retention bounds.
2. Classify failures: schema, auth, business rejection, permanent bug, or transient outage.
3. Patch consumers/adapters and verify against synthetic matching schemas.
4. Scope approved replays tightly by `event_id` and time range.
5. Verify consumer inbox and business idempotency cover the replay age.
6. Guard `aggregate_version` ordering when injecting aged events.
7. Dry-run or test a minimal batch in staging/lab.
8. Monitor DB writes, no-op skips, p95, and outbox/DLQ lag.
9. If broker retention expired, reconstruct events strictly matching schema contracts from authoritative RDS/outbox/OSS archives.
10. Log replay run IDs, operators, before/after counts, and reconciliation verification.

**Never assume expired broker messages are recoverable without an external source of truth.** Align outbox/archive retention directly with recovery objectives.

## 45. Lab 1 — Atomic Order + Outbox in RDS

**Environment:** authorized MySQL 8.x lab or test RDS, Spring Boot app, synthetic data—zero production orders/payments. Works with local RDS transactions even without live RocketMQ access.

### 45.1. Steps

1. Create `orders` and `outbox_events` per Section 14 DDL inside the lab schema.
2. Add unique constraints / HTTP idempotency policy for order creation as appropriate.
3. Run `createOrder` for 1 synthetic order.
4. Verify exactly 1 order row and 1 `outbox_events` row exist.
5. Force an outbox insert error inside the same transaction and re-run.
6. Confirm both `orders` and `outbox_events` rolled back cleanly.
7. Terminate the app right after DB commit; verify the event remains `NEW`.

### 45.2. Verification Queries

```sql
SELECT o.id, o.status, e.event_id, e.event_type, e.status
FROM orders o
JOIN outbox_events e
  ON e.aggregate_type = 'Order'
 AND e.aggregate_id = CAST(o.id AS CHAR)
WHERE o.tenant_id = 'tenant-demo';

SELECT status, COUNT(*) AS event_count
FROM outbox_events
GROUP BY status;
```

Unpublished rows must read `NEW` post-commit prior to relay startup. Any committed order lacking its outbox row fails the lab.

### 45.3. Required Evidence

- DDL and transaction code.
- 1:1 mapping across order, version, and `event_id`.
- Pre/post-rollback output and exception details.
- Confirmation of zero broker calls inside the DB transaction.
- Explanation of how publish intent survives process crashes.

## 46. Lab 2 — Relay Crash, Retries, and Duplicate Publishes

**Environment:** lab RocketMQ instance or mock publisher capable of simulating ACKs—never disrupt production brokers.

### 46.1. Scenario

1. Seed 20 `NEW` outbox rows in lab RDS.
2. Relay claims a batch in a short transaction and commits its lease.
3. Publish events carrying stable `event_id`s.
4. Simulate a relay crash **after broker ACK but prior to marking `PUBLISHED`**.
5. Observe rows left `CLAIMED` until lease expiry transitions them to retryable.
6. After lease expiry, run a second relay to republish.
7. Confirm identical `event_id`s are preserved.
8. Confirm the consumer inbox catches duplicates and mutates DB state once.
9. Track `attempts`, oldest backlog age, and broker receive counts.
10. Clean up test rows after capturing evidence.

### 46.2. Expected Outcome

**Zero events are forgotten**, even though broker deliveries exceed 1. Prove single business effects via DB queries on `inventory`/`inbox`, not merely "skipped duplicate" log lines.

## 47. Lab 3 — Idempotent Consumer Under Duplicate Events

Provision `consumer_inbox` and `inventory` in lab RDS.

### 47.1. Test Cases

| Case | Expected outcome |
|---|---|
| New event `E`, sufficient stock | Stock deducts once; inbox records `E` |
| Repeat delivery of `E` (same `event_id`) | No-op/ACK; stock unchanged |
| DB exception pre-commit | Both inbox and stock roll back |
| Crash after DB commit, before ACK | Redelivery treated as inbox no-op |
| Event `E'` (different ID, same order) | Business key/constraint blocks repeat side effect |
| Insufficient stock | Durable rejection recorded; no infinite retry |
| Out-of-order version | Version guard flags gap or stale event |
| Lagging read replica | Absence never treated as authoritative non-existence |
| Concurrent consumers | Unique constraints defeat race conditions |

### 47.2. Never Rely Purely on Mocked Unit Tests

Unique constraints, transaction rollbacks, and row locks require real engine integration tests—`Mockito.verify(repository).save()` never proves DB-level exactly-once protection.

## 48. Lab 4 — RocketMQ Transactional Messages and Checkbacks

**Preconditions:** lab RocketMQ instance **supporting transactional messages**, approved SDK version, and matching docs. If unavailable, document flow diagrams and scenarios rather than running unsupported commands.

### 48.1. Checklist

1. Confirm topic type, producer group, edition, and transactional capability.
2. Define `event_id`, durable TX evidence, and transaction checker.
3. Verify half-message acceptance per SDK.
4. Test local DB commit → `COMMIT` → consumer receives event.
5. Test local DB rollback → `ROLLBACK` → consumers never see event.
6. Simulate producer crash after DB commit before decision → checker queries RDS and commits.
7. Simulate checker DB timeout → returns `UNKNOWN`, never false `ROLLBACK`.
8. Simulate stale replica → verify authoritative primary reads.
9. Measure checkback counts, elapsed timing, unresolved limits, and broker caps.
10. Verify zero duplicate business effects and archive results.

**Never corrupt broker metadata or kill shared cloud instances**—use clean SDK fault injection in an isolated lab.

## 49. Lab 5 — Broker Outages, Backpressure, and DLQ

### 49.1. Broker Outage

1. Generate synthetic 100 events/s lab load.
2. Block publisher egress via a controlled test proxy/adapter without harming shared brokers.
3. Verify APIs keep committing RDS + outbox cleanly per policy.
4. Measure backlog growth rate and RDS storage headroom.
5. Restore broker connectivity and drain under rate caps.
6. Measure p95 `commit-to-publish` and `commit-to-process`.
7. Confirm zero lost events and clean duplicate no-ops.

### 49.2. Poison Events and DLQ

1. Publish an invalid-schema payload to a test topic safely.
2. Consumer rejects with explicit reason codes.
3. Verify arrival in DLQ per retry/retention config.
4. Trigger DLQ growth alerts and assign owner.
5. Patch consumer/adapter schema handling in lab.
6. Replay keeping stable `event_id`; confirm inbox/state accuracy.
7. Never enable infinite retries or delete un-reconciled failures.

### 49.3. Hypothetical Cost Measurement

Track event volumes, publish attempts, deliveries, relay/consumer CPU, RDS ops, broker metrics, and log volumes against live billing meters rather than inventing unit prices.

## 50. Production Checklist

- [ ] Identified authoritative sources of truth for business state and events.
- [ ] Audited all dual-write failure windows.
- [ ] If using RocketMQ transactional messages: verified instance/topic/SDK support.
- [ ] Transaction checkers query durable authoritative state, never volatile RAM.
- [ ] Checkers separate `COMMITTED`, `ABORTED`, and `UNKNOWN` without blind rollbacks.
- [ ] Documented checkback caps/timeouts and alerted on unresolved transactions.
- [ ] If using outbox: business row and outbox row share **one local RDS transaction**.
- [ ] Zero pre-commit broker sends inside outbox business methods.
- [ ] Stable `event_id`, `aggregate_id`, `aggregate_version`, and `schema_version` enforced.
- [ ] Client retries guarded with HTTP/API `Idempotency-Key`s where needed.
- [ ] Outbox DDL includes appropriate indexes, statuses, attempts, leases, timestamps, and error codes.
- [ ] Relays enforce clear ownership and never hold DB locks across broker I/O.
- [ ] Relays mark `PUBLISHED` strictly after broker ACK.
- [ ] Relays handle uncertain ACKs, crashes, lease expiries, and duplicate sends cleanly.
- [ ] Poison outbox rows and backlog storage growth have explicit policies.
- [ ] Consumer inboxes/idempotency run inside the same local DB transaction as mutations.
- [ ] Consumers ACK strictly after DB commits; failures retry per SDK contract.
- [ ] External HTTP/payment/email calls protected separately beyond the RDS inbox.
- [ ] Monetary operations pair provider idempotency keys with ledgers and reconciliation.
- [ ] Inventory reservations enforce unique business keys and stock invariants.
- [ ] Routing, consumer groups, and fan-out tested on actual target broker editions.
- [ ] Per-aggregate ordering, gaps, and out-of-order rules explicitly handled.
- [ ] Schemas versioned cleanly with PII minimization reviewed.
- [ ] Broker, outbox, inbox, and DLQ retention cover full replay horizons.
- [ ] Retries bounded with backoff/jitter without retry storms.
- [ ] DLQs carry owners, alerts, runbooks, and authorized replay controls.
- [ ] Outbox pending counts/oldest age monitored; unsent events never purged arbitrarily.
- [ ] E2E business SLIs measure from RDS commit to consumer DB effect.
- [ ] Correlation IDs, metrics, and traces sanitize all PII.
- [ ] RDS, broker, relay, and consumer capacities include headroom and guardrails.
- [ ] VPC/private endpoints, RAM/ACLs, TLS, and secrets adhere to least privilege.
- [ ] Backup/restore/DR plans align DB, outbox, broker, and consumer reconciliation.
- [ ] Crash tests executed before and after every DB commit, broker ACK, and consumer ACK boundary.
- [ ] Broker outages and RDS failovers rehearsed in staging.
- [ ] Estimated costs covering messaging, DB storage/indexes, retries, logs, and DR.
- [ ] Zero false claims of system-wide exactly-once from broker ACKs or producer TXs alone.
- [ ] Replay/reconciliation runbooks and ownership assigned for missing/duplicate events.

## 51. Review Questions

1. Why can't Spring's `@Transactional` make RDS + message broker commits atomic together?
2. Which two failure windows appear under naive DB-then-send vs. send-then-DB ordering?
3. How does an integration event differ from a business command?
4. When is a business event truly considered "having occurred"?
5. What is a RocketMQ half message, and when does it become visible to consumers?
6. How do `COMMIT`, `ROLLBACK`, and `UNKNOWN` behave in transactional messages?
7. Why must a transaction checker never trust an in-memory Java `Map`?
8. Why can querying a lagging read replica inside a checker cause data loss?
9. When a producer crashes after local commit before finalizing the broker decision, how does RocketMQ recover?
10. Which SDK/edition limits must be checked before choosing RocketMQ transactional messages?
11. At what exact boundary does a transactional outbox guarantee atomicity?
12. Why doesn't an outbox guarantee the broker receives an event at most once?
13. Why does marking `PUBLISHED` before broker ACK risk losing events?
14. Why does marking `PUBLISHED` *after* broker ACK still allow duplicates?
15. What problem does `FOR UPDATE SKIP LOCKED` solve, and what are its limits?
16. How can lease expiry let two relays emit the same event?
17. Contrast polling outbox relays with CDC/binlog streaming.
18. When is a business idempotency key needed in addition to `event_id`?
19. Which transaction must wrap inserting into `consumer_inbox`?
20. Why does consumer ACK before DB commit risk lost business side effects?
21. How do you retry safely when a payment provider times out after charging?
22. Why can blindly retrying stock deductions (`available - units`) corrupt inventory?
23. How must outbox and inbox retention tie to replay horizons?
24. How do DLQs differ from standard broker retries?
25. Why can replaying a 30-day-old event become dangerous?
26. Why doesn't putting `aggregate_version` in a JSON field make the broker deliver in order?
27. How should consumers handle version gaps when processing delta events?
28. When should Sagas and compensations replace simple DB rollbacks?
29. How do outboxes keep APIs accepting writes across broker outages?
30. What database risk arises during prolonged broker outages with an outbox?
31. Where must the denominator start for true end-to-end delivery SLIs?
32. Why do publish lag and processing lag measure separate bottlenecks?
33. Does multi-AZ HA guarantee zero-data-loss cross-Region DR?
34. When RDS fails back to a DR snapshot, how must event streams be reconciled?
35. Why exclude PII from routing keys and trace tags?
36. Can an outbox publish to Kafka or EventBridge instead of RocketMQ, and what changes?
37. Why does putting two services in one consumer group break expected fan-out?
38. How do you isolate a poison event without silently losing business data?
39. Distinguish duplicate message delivery from duplicate business operations.
40. What evidence suffices to prove inventory only deducted once per order?

## 52. Capstone Project: `order-service` with Transactional Outbox and RocketMQ

**Scenario:** a Spring Boot `order-service` on Alibaba Cloud SAE/ACK/ECS persisting to RDS MySQL, integrated with `inventory-service`, `payment-service`, and `analytics-service` over **Cloud Message Queue for Apache RocketMQ**, with reporting to OSS/DataWorks. Orders must survive broker failures without double-deducting inventory or double-charging buyers.

### 52.1. Design Deliverables

1. Architecture diagram spanning API → RDS orders/outbox → relay → RocketMQ → 3 consumer groups.
2. Formal invariants for order, inventory, payment, and analytics.
3. Trade-off comparison between RocketMQ transactional messages and outbox across every failure window.
4. Durable transaction evidence + checker design (if selecting transactional messages).
5. `orders`/`outbox_events` DDL, atomic insert TX, and optimal indexes (if selecting outbox).
6. Deterministic `event_id`s, `aggregate_id`/`version`, and versioned JSON contracts.
7. Relay claim/lease/publish-ACK/retry/reclaim flow highlighting duplicate windows.
8. Consumer inbox unique constraints and local DB transaction logic.
9. HTTP `Idempotency-Key` enforcement on order creation.
10. Unique inventory reservation keys and explicit out-of-stock rejection handling.
11. Payment gateway idempotency, state machine, and reconciliation.
12. Per-order ordering/version guards across `OrderCreated` / `OrderPaid` / `OrderCancelled`.
13. Retry policies, DLQ alerts, poison-event triage, and replay runbooks.
14. Outbox backpressure and timeout ceilings for prolonged broker outages.
15. Observability covering oldest outbox age, broker lag, consumer p95, and E2E SLOs.
16. IAM/ACL/VPC/TLS setup, data classification, and secret rotation plans.
17. Cost and capacity models across RDS, MQ, compute, and observability.
18. DR runbooks for RDS failovers, broker outages, and full Region loss.
19. Crash test plan exercising **before/after every DB commit, broker ACK, and consumer ACK boundary**.
20. Proof demonstrating zero lost events across app crashes and zero duplicate DB effects across replays.

### 52.2. Acceptance Matrix

| Scenario | Expected outcome |
|---|---|
| Outbox insert fails | Order rolls back |
| RDS commits, app crashes | Outbox holds row for relay publication |
| 15-min broker outage | Bounded backlog; clear API policy |
| Dropped broker ACK | Relay may re-send; consumer treats as no-op |
| Relay crashes post-send | Lease reclaims cleanly; `event_id` preserved |
| Consumer crashes pre-DB commit | Inbox/effect roll back; safe redelivery |
| Consumer crashes post-commit pre-ACK | Redelivery executes zero extra effects |
| Two order calls share `Idempotency-Key` | Single business order and result |
| Event `v3` arrives before `v2` | Never overwrites or corrupts state out of order |
| Payment gateway timeout | Provider key + reconciliation; never blind-charge |
| DLQ event replay | Schema-valid with zero duplicate effects |
| RDS failover / replica lag | Checker never rolls back committed orders |
| Backlog exceeds headroom | Backpressure/alerts engage; zero deleted unsent rows |
| Regional recovery | Reconciled RDS, outbox, broker, and consumer state |

**Passing bar:** consistent commit boundary established for state + events, clean recovery across crashes/broker failures, safe duplicate handling on consumers, idempotency/reconciliation on external calls, and no false claims equating broker features with global exactly-once execution.

## 53. Official Documentation to Cross-Check

Prior to production on Alibaba Cloud, verify documentation matching your **exact service, edition/version, Region, and SDK**:

- **Alibaba Cloud Message Queue for Apache RocketMQ — Transactional Messages:** half messages, producer lifecycle, local transactions, transaction checkers, checkback limits/timeouts, retries, and topic/instance constraints.
- **Alibaba Cloud Message Queue for Apache RocketMQ — SDK 4.x/5.x Client Guides:** producer/consumer lifecycles, checker callback syntax, message keys, groups, ordered delivery, ACK/retry/DLQ mechanics, and metrics.
- **Alibaba Cloud RocketMQ — Instance/Topic/Consumer Group Management:** quotas, TPS, subscriptions, topology, retention, and billing.
- **Alibaba Cloud ApsaraDB RDS for MySQL/PostgreSQL:** transaction isolation, locking, `SKIP LOCKED` support, replication lag, PITR/backups, and failover.
- **Alibaba Cloud Data Transmission Service (DTS):** CDC, data sync, checkpoints/binlog retention, supported sinks, and replay constraints for CDC outboxes.
- **Alibaba Cloud SMQ / EventBridge / Kafka Guides:** match abstractions correctly without mapping RocketMQ transactions blindly across services.
- **Alibaba Cloud RAM / VPC / KMS:** least privilege, private networking, credentials, and encryption.
- **Alibaba CloudMonitor / SLS / ARMS / ActionTrail:** queue lag, alarms, traces, audit logs, and usage/billing.
- **Spring Framework Transaction Management:** `@Transactional` propagation, rollback rules, proxy boundaries, `DataSource`/`TransactionManager` wiring.
- **Spring JDBC / JPA / Spring Data:** local transactions, idempotent consumers, parameterized queries, integration transaction tests.
- **MySQL Reference Manual / PostgreSQL Docs:** row locking, `FOR UPDATE SKIP LOCKED`, unique indexes, isolation levels, deadlocks.
- **Microservices Patterns — Transactional Outbox / Idempotent Consumer / Saga:** distinguishing commits, publishing, deduplication, and compensation cleanly.

**Final Principle:** **"Database committed" does not automatically mean "event published," and "broker accepted event" does not mean "consumers executed once."** RocketMQ transactional messages bridge the producer boundary via half messages and local-transaction checkbacks; transactional outboxes anchor publish intent inside a single local RDS transaction. Both still demand idempotency, bounded retries, observability, security, and reconciliation to safeguard business state whenever failures strike right at commit and ACK boundaries.
