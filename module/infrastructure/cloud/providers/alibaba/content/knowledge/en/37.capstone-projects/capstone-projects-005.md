# Building an Asynchronous Order Flow with RocketMQ and Outbox on Alibaba Cloud

## 1. Capstone Problem Statement and Expected Outcomes

In the `CLOUD_PROVIDERS_ALIBABA` module, learners have explored building and operating applications on **Alibaba Cloud**: accounts, RAM, VPC, ECS, OSS, databases, ACK, event integration, monitoring, security, backups, and cost control. This capstone project connects those pieces into a system capable of testing **asynchronous behavior and data correctness**.

**Problem statement:** build `order-platform` using **Java 21 + Spring Boot 3**, storing orders in **ApsaraDB RDS for MySQL**, recording events to be published in a **transactional outbox** within the same order transaction, and sending **normal messages** through **ApsaraMQ for RocketMQ 5.x**. A consumer processes `order.created`, creates an **idempotent** fulfillment/shipment record, and may initiate an invoice-generation step via a subsequent outbox entry. The applications run on **ACK** or ECS, are observed via **ARMS, SLS, and CloudMonitor**, apply least-privilege IAM/RAM, and include runbooks for growing backlogs.

The question to prove experimentally: **"If the API commits an order successfully and the process crashes before sending the message, or if a message is sent/delivered multiple times, does the system lose an order or create duplicate shipments?"**

**Upon completing the project, learners must demonstrate:**

1. `POST /api/orders` creates the **order and outbox event in the same local DB transaction**. No committed order exists without its corresponding outbox record.
2. The API returns **`202 Accepted`** after the database commit, without claiming that shipment, email, or payment is complete.
3. The **relay** polls unpublished outbox records, sends them to RocketMQ, and updates durable status, with retries, concurrency control, and recovery after worker crashes.
4. Consumers process messages **at-least-once while keeping internal side effects idempotent** via ledgers/unique constraints, returning ACK only after the processing transaction commits.
5. The system prevents **duplicate API requests** via `Idempotency-Key` and **duplicate messages** via `business event ID`, without conflating the two layers.
6. **Event contracts/versioning**, trace IDs, correlation, data reconciliation, and poison-message/DLQ handling are in place.
7. Evidence covers backlog measurements, end-to-end latency, retry amplification, processing rates, dependency errors, alerts, and costs.
8. Safe fault-injection demos cover at least three failure windows alongside an acceptance report against the final criteria.

**Out of scope for the minimal build:** real payment processing, handling real customer PII, complex multi-microservice orchestration, exactly-once guarantees over external systems, multi-region active-active architecture, or unapproved production deployments. Extensions are marked separately.

> **Safety constraint:** all IDs, IPs, amounts, load targets, endpoints, and tokens shown are for lab use. Never create real payment records, expose RDS/RocketMQ broadly to the Internet, or store AccessKeys, passwords, or sensitive payloads in Git/logs. RocketMQ pricing, quotas, and features depend on region, edition, and SDK; verify in the console and documentation when executing.

## 2. Business and Non-Functional Requirements

### 2.1. User Stories

| ID | As a | I Want To | Acceptance Condition |
| --- | --- | --- | --- |
| US-01 | Client | Submit an order creation request with an idempotency key | Receive a stable `orderId`; retries do not create a second order |
| US-02 | Client | Query order status | See `ACCEPTED`, `FULFILLMENT_PENDING`, `FULFILLED`, or `FAILED_REVIEW` per flow |
| US-03 | Order service | Persist order and event atomically in RDS | No committed order lacks an outbox row |
| US-04 | Relay | Publish undelivered outbox events | No drops after crash; transient errors retried within limits |
| US-05 | Fulfillment consumer | Receive `order.created` and create a logical shipment | Redelivery does not create a second shipment |
| US-06 | Ops | Trace message lineage by `eventId/orderId/traceId` | Observability and audit records available without reading personal payloads |
| US-07 | Ops | Recover when broker/RDS/consumer fails | Backlog drains after recovery without skipping events or breaking data integrity |
| US-08 | QA | Re-run failure scenarios | Tests prove semantics rather than relying on a "lucky one-off demo" |

### 2.2. Critical Invariants

- **I1 — Internal atomicity:** every accepted order must have valid `order_items` rows and an `order.created` outbox row in the same RDS transaction.
- **I2 — HTTP idempotency:** the same `(clientId, idempotencyKey)` with the same canonical payload returns the same order ID; the same key with a different payload must return a conflict error.
- **I3 — Single logical shipment:** an order experiencing multiple delivery attempts still produces only one logical shipment per the defined business key.
- **I4 — ACK after commit:** never acknowledge a RocketMQ message as complete before the DB transaction commits.
- **I5 — Event identity:** `eventId` is generated by the business domain and remains unchanged across relay sends; the **RocketMQ message ID** may differ across sends.
- **I6 — No false success:** `ACCEPTED` must not be equated with `FULFILLED`; failures in OSS/payment/external services must clearly surface as `PENDING/FAILED_REVIEW`.
- **I7 — Observability:** zero lag is not success if orders remain unfulfilled or messages sit abandoned in the DLQ.
- **I8 — Recoverability:** every `PENDING/CLAIMED` record has a recovery path or owned quarantine state, never silently vanishing.

### 2.3. Illustrative Staging SLOs

| SLI | Practice SLO | Measurement |
| --- | --- | --- |
| Valid `POST /api/orders` responses | ≥ 99.5% of lab requests | HTTP 202/200/409 per contract; excludes malformed requests |
| API accept latency | p95 ≤ 400 ms at target load | Gateway/ARMS |
| Time from `ACCEPTED → FULFILLMENT_PENDING` | p95 ≤ 10 seconds when broker/RDS are healthy | `event.createdAt` → `shipment.createdAt` |
| Duplicate shipments | **0** across all test scenarios | Unique key + reconciliation |
| Lost order/outbox events | **0** | Anti-join/reconciliation against source of truth |
| Outbox oldest pending age | < 30 seconds under normal load | RDS query + dashboard |
| RocketMQ consumer lag age | < 60 seconds under normal load | CloudMonitor |
| Recovery after 2-minute broker outage | Backlog returns to baseline per measured capacity | Time-series + invariant checks |

All numbers are **training assumptions**, not Alibaba Cloud SLAs. Re-measure whenever payloads, load, editions, or RDS tiers change. Collect enough samples for meaningful percentiles.

## 3. Overall Architecture

### 3.1. Data Flow

```mermaid
flowchart LR
    C["Client / ALB"] --> API["order-api on ACK"]
    API -->|"TX: order + outbox"| DB[("RDS MySQL")]
    RELAY["Outbox Relay on ACK/ECS"] -->|"poll/lease"| DB
    RELAY -->|"normal message"| MQ["ApsaraMQ for RocketMQ 5.x"]
    RELAY -->|"mark PUBLISHED"| DB
    MQ -->|"PushConsumer"| WORK["fulfillment-worker on ACK/ECS"]
    WORK -->|"TX: inbox dedupe + shipment + next outbox"| DB
    DB --> READ["GET /api/orders/{id}"]
    WORK -.-> OBS["ARMS + SLS + CloudMonitor"]
    API -.-> OBS
    RELAY -.-> OBS
    MQ -.-> OBS
    NEXT["Optional invoice dispatcher"] --> OSS["OSS / external provider"]
    DB --> NEXT
```

**Two transaction boundaries:**

1. The `order-api` RDS transaction spans **order + outbox**, excluding the RocketMQ send.
2. The `fulfillment-worker` RDS transaction spans **consumer dedupe + shipment + next outbox**, excluding the RocketMQ ACK or OSS API call.

Consequently, the system **has no single distributed transaction** spanning RDS, RocketMQ, and OSS. The transactional outbox turns "DB committed before publish" crashes into a **replayable record**; consumer idempotency turns "DB committed before ACK" crashes into **harmless redelivery at the internal data layer**.

### 3.2. Why Use an Outbox Instead of Publishing Directly?

| Naive Sequence | Failure Window | Consequence |
| --- | --- | --- |
| `INSERT order → COMMIT → send RocketMQ` | Process crashes between commit and send | Order exists without any message |
| `send RocketMQ → INSERT order → COMMIT` | Broker accepts message, DB rolls back | Consumer sees an event for a nonexistent order |
| `INSERT order + outbox in same DB TX → relay send` | Relay crashes | Outbox persists for retry; no event lost |
| `relay send → mark PUBLISHED` | Relay crashes between send and mark | May send twice; consumer must be idempotent |

**Do not confuse this with RocketMQ Transactional Messages.** RocketMQ 5.x provides **transactional messages** with transaction-check callbacks, which represent a **different design**. This lesson deliberately chooses **normal messages + RDS transactional outbox** to demonstrate atomic persistence of business data and outbox rows in one local transaction. Do not mix the two mechanisms arbitrarily or assume broker transactions cover every local DB operation.

### 3.3. Services Used in the System

| Component | Role | Deployment Suggestion |
| --- | --- | --- |
| **ACK managed cluster** or ECS | Runs API, relay, worker | Dedicated staging namespace, limits/requests, readiness |
| **ApsaraDB RDS for MySQL** | Orders, outbox, inbox, shipments | InnoDB, backup/PITR as supported, private endpoint |
| **ApsaraMQ for RocketMQ 5.x** | Asynchronous delivery | **Normal** topic, dedicated consumer group, gRPC SDK |
| **ACR** | Immutable image registry | Pin digests; never use `latest` for acceptance |
| **VPC/vSwitch/Security Groups** | Private connectivity | Open only required ports from workloads to RDS/RocketMQ |
| **RAM / Secrets Manager / KMS** | Identities and credentials | Least privilege, secret rotation, encryption |
| **ALB/SLB** | Expose HTTP API | TLS, health checks; never expose worker/relay |
| **CloudMonitor, ARMS, SLS** | Metrics, tracing, logs | Correlation IDs; alert on backlog/outbox/retries |
| **Cloud Backup/RDS backup** | Recovery | Restore drills, retention, DR per requirements |
| **OSS** (extension) | Invoice files | Deterministic object keys, checksums, separate retries |

**Minimal scope:** without a cloud account, you can practice **MySQL + RocketMQ 5.x in local/container environments** keeping identical API/SQL/contracts; reports must explicitly note **simulation** and never claim real ACK/RDS/ApsaraMQ verification.

## 4. Preparation and Role Assignment

### 4.1. Cloud Preflight

1. Choose a region, sandbox account, budget, `environment` name, owner, and lab resource expiration date.
2. Provision VPC/vSwitch, security groups/private connectivity, and staging RDS MySQL; verify the DB account has `SELECT/INSERT/UPDATE` on the lab schema.
3. Create a RocketMQ 5.x instance in a supported region; retrieve the **exact gRPC endpoint** and configure networking/identity per instance type.
4. Create topic `order-events` with **`MessageType = Normal`**, group `fulfillment-staging`, configure retries, and **enable Retain Dead-letter Messages to preserve failures**.
5. Provision the ACK namespace or ECS, ACR registry, and workload identities for reading secrets and reaching RDS/broker.
6. Enable CloudMonitor/SLS/ARMS as available; verify loggers never output SQL passwords, request PII, or sensitive message payloads.
7. Enable RDS backups/retention and verify a restore plan; never run poison-event tests against a DB containing real data.
8. Confirm pricing/quota baselines and an **allowlisted ID cleanup plan**—never delete resources via wildcard name matching.

### 4.2. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| Backend developer | REST contract, order/outbox transaction, relay, consumer, tests |
| Cloud/platform owner | VPC/ACK/ECS/ACR, secrets, IaC, CI/CD |
| DBA | InnoDB schemas/indexes, isolation, backups, unique constraints, performance |
| SRE/observability | SLIs/SLOs, alerts, dashboards, chaos/fault drills, runbooks |
| Security reviewer | RAM, DB accounts, secret hygiene, auditing, public exposure |
| Business/QA owner | Duplicate/fulfillment rules, data reconciliation, acceptance |

### 4.3. Suggested Source Layout

```text
order-platform/
  docs/
    architecture.md
    event-contract.md
    runbooks.md
    acceptance-report.md
  migrations/
    V1__create_orders_outbox.sql
    V2__create_inbox_shipments.sql
  services/
    order-api/
      src/main/java/.../OrderController.java
      src/main/java/.../OrderService.java
    outbox-relay/
      src/main/java/.../OutboxClaimRepository.java
      src/main/java/.../RocketMqPublisher.java
      src/main/java/.../RelayScheduler.java
    fulfillment-worker/
      src/main/java/.../FulfillmentHandler.java
      src/main/java/.../RocketMqConsumer.java
  deploy/
    kustomize/base/
    kustomize/overlays/staging/
    kustomize/overlays/production/
  tests/
    integration/
    failure-injection/
    load/
```

This is a **recommended layout**, not files generated by this lesson. You can use a **monorepo** while deploying API, relay, and worker as independent Deployments to scale and roll back independently per bottleneck.

## 5. HTTP and Event Contracts

### 5.1. HTTP Endpoints

**Create order:**

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: cart-7c93-request-01
X-Request-Id: req-lab-001

{
  "clientId": "lab-client-01",
  "items": [{"sku": "SKU-001", "quantity": 2}],
  "currency": "VND"
}
```

Once order and outbox commit:

```http
HTTP/1.1 202 Accepted
Location: /api/orders/ord-lab-101
Content-Type: application/json

{
  "orderId": "ord-lab-101",
  "status": "ACCEPTED",
  "fulfillmentStatus": "PENDING",
  "statusUrl": "/api/orders/ord-lab-101"
}
```

**Query:**

```http
GET /api/orders/ord-lab-101 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-lab-101",
  "status": "FULFILLMENT_PENDING",
  "shipmentId": "ship-lab-501",
  "updatedAt": "2026-11-29T08:30:00Z"
}
```

**HTTP semantics:**

- `202 Accepted` means **the request was accepted and durably persisted**, not that shipment is finished.
- Retrying with the **same key and canonical payload** returns the same `orderId`, consistently returning `200 OK` or `202 Accepted` per contract; **never create a new order**.
- Same key with a different payload must return `409 Conflict` (or the contract's conflict code), never silently reusing the old order.
- If the DB commit outcome is **unknown due to timeout**, the client retries with the **same key** and reads status rather than generating a fresh key.
- When authentication is enabled, never trust an arbitrary `clientId` in the request body: extract it from the **authenticated principal** so clients cannot spoof other tenants. The body above simply illustrates the lab shape.

### 5.2. Durable Event Envelope

```json
{
  "eventId": "evt-lab-0001",
  "eventType": "order.created",
  "eventVersion": 1,
  "aggregateType": "order",
  "aggregateId": "ord-lab-101",
  "occurredAt": "2026-11-29T08:29:59Z",
  "correlationId": "req-lab-001",
  "producer": "order-api",
  "data": {
    "orderId": "ord-lab-101",
    "clientRef": "lab-client-01",
    "currency": "VND",
    "totalAmount": "120000.00"
  }
}
```

- `eventId` remains **stable across every send** of the same outbox row; generate it once **before commit**.
- `aggregateId` maps to the order; `eventType` and `eventVersion` support backward/forward consumer compatibility.
- Store monetary amounts as **`DECIMAL` in the DB** and **fixed-format strings** in JSON; never convert arbitrarily to floating-point.
- Keep payloads **minimal**; omit card numbers, secrets, or unnecessary PII.
- Include `correlationId/traceId`, but **never use trace IDs as idempotency keys** when a business flow spans multiple traces.
- Broker `messageId` is delivery evidence, **not a substitute for the business event ID**; attach `eventId` to RocketMQ message keys/custom properties.

## 6. RDS MySQL: Complete Schema for Transactional Outbox

### 6.1. Sample MySQL 8.0 / InnoDB DDL

Run these statements on a **fresh lab database**, never on an existing production schema. Monetary rules, identifiers, and domain logic are illustrative:

```sql
CREATE TABLE orders (
    id CHAR(36) NOT NULL,
    client_id VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_sha256 CHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    currency CHAR(3) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
        ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_order_client_key (client_id, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE order_items (
    order_id CHAR(36) NOT NULL,
    line_no INT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    KEY ix_order_items_sku (sku),
    CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT chk_item_quantity CHECK (quantity > 0),
    CONSTRAINT chk_item_price CHECK (unit_price >= 0)
) ENGINE=InnoDB;

CREATE TABLE outbox_events (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id CHAR(36) NOT NULL,
    aggregate_type VARCHAR(48) NOT NULL,
    aggregate_id VARCHAR(80) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    event_version SMALLINT NOT NULL,
    payload_json JSON NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    lease_owner VARCHAR(120) NULL,
    lease_token CHAR(36) NULL,
    lease_until TIMESTAMP(3) NULL,
    rocketmq_message_id VARCHAR(160) NULL,
    last_error_code VARCHAR(80) NULL,
    published_at TIMESTAMP(3) NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_outbox_event_id (event_id),
    KEY ix_outbox_pending (status, next_attempt_at, id),
    KEY ix_outbox_lease (status, lease_until)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id CHAR(36) NOT NULL,
    processed_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE shipments (
    id CHAR(36) NOT NULL,
    order_id CHAR(36) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
        ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY (id),
    UNIQUE KEY uk_shipment_order (order_id),
    CONSTRAINT fk_shipment_order
      FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
```

**Limitation:** if the order service and fulfillment service own **separate** databases, you cannot enforce a physical foreign key from shipments DB to orders DB; you need sagas/state projections, error controls, and eventual consistency. The basic capstone uses **one RDS schema** to focus on the outbox pattern, with database separation left as an extension.

### 6.2. Purpose of Each Constraint

| Table / Column | What It Protects |
| --- | --- |
| `orders.uk_order_client_key` | Prevents HTTP retries from creating duplicate orders for the same authenticated client/key |
| `orders.request_sha256` | Detects same key reused with a different payload |
| `outbox_events.uk_outbox_event_id` | Ensures one logical event cannot produce two outbox rows with the same ID |
| `outbox_events.status/lease` | Coordinates multiple relay workers and detects expired leases |
| `processed_events (consumer_name,event_id)` | Deduplicates per consumer group/business function |
| `shipments.uk_shipment_order` | Second line of defense if a producer generates a new event ID for the same order |
| `outbox_events.next_attempt_at` | Retry backoff to prevent send storms |
| `outbox_events.published_at/message_id` | Records confirmed broker send receipts |

**Never set a `published=true` flag in the database before calling the broker.** Doing so drops messages if the process crashes right after updating the flag.

### 6.3. Retention Policies

- Retain the processed-event ledger longer than **RocketMQ message retention, retry, and DLQ replay windows**; if old ledger rows expire while replays remain possible, the shipment unique constraint still acts as a safeguard.
- `PUBLISHED` outbox rows can be archived per retention/audit rules; **never purge `PENDING/CLAIMED` rows simply because they are old**.
- Payloads may contain business data; encrypt RDS/backups and restrict account permissions. Never store raw payment credentials.
- Run Flyway/Liquibase migrations **once via an authorized pipeline** rather than letting every Pod execute production DDL concurrently.

## 7. Order Creation Transaction: Atomic Order + Outbox

### 7.1. Single Local Database Transaction

```mermaid
sequenceDiagram
    participant C as Client
    participant A as order-api
    participant D as RDS InnoDB
    C->>A: POST /orders + Idempotency-Key
    A->>D: BEGIN
    A->>D: INSERT orders
    A->>D: INSERT outbox_events
    A->>D: COMMIT
    D-->>A: Committed
    A-->>C: 202 Accepted + orderId
    Note over A,D: RocketMQ is NOT called inside DB TX
```

Any exception before commit must roll back **both inserts**. If the HTTP connection drops after DB commit, the idempotency key lets the client query/retry safely instead of losing track of the result. **Never hold a DB transaction open while waiting on RocketMQ.**

### 7.2. Java: `TransactionTemplate` and Duplicate HTTP Requests

Abbreviated example for Spring Boot 3 + Spring JDBC. Supporting classes/helpers (DTOs, hash encoders, exception mappers) must be defined in the real project; pseudocode/skeletons do not replace unit and integration tests.

```java
@Service
public class OrderApplicationService {
    private final TransactionTemplate tx;
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public OrderApplicationService(TransactionTemplate tx,
                                   JdbcTemplate jdbc,
                                   ObjectMapper json) {
        this.tx = tx;
        this.jdbc = jdbc;
        this.json = json;
    }

    public OrderAccepted accept(String authenticatedClientId,
                                String requestKey,
                                CreateOrderRequest req) {
        String digest = sha256OfCanonicalRequest(req);
        try {
            return tx.execute(status -> {
                String orderId = UUID.randomUUID().toString();
                String eventId = UUID.randomUUID().toString();
                List<PricedItem> lines = priceAndValidateItems(req);
                BigDecimal total = lines.stream()
                    .map(line -> line.unitPrice().multiply(
                        BigDecimal.valueOf(line.quantity())))
                    .reduce(BigDecimal.ZERO, BigDecimal::add);

                jdbc.update("""
                  INSERT INTO orders
                    (id, client_id, idempotency_key, request_sha256,
                     status, currency, total_amount)
                  VALUES (?, ?, ?, ?, 'ACCEPTED', ?, ?)
                  """,
                  orderId, authenticatedClientId, requestKey,
                  digest, req.currency(), total);

                for (int i = 0; i < lines.size(); i++) {
                    PricedItem line = lines.get(i);
                    jdbc.update("""
                      INSERT INTO order_items
                        (order_id, line_no, sku, quantity, unit_price)
                      VALUES (?, ?, ?, ?, ?)
                      """, orderId, i + 1, line.sku(),
                        line.quantity(), line.unitPrice());
                }

                String payload = serializeOrderCreated(
                    json, eventId, orderId, total, req.currency());

                jdbc.update("""
                  INSERT INTO outbox_events
                    (event_id, aggregate_type, aggregate_id, event_type,
                     event_version, payload_json, status)
                  VALUES (?, 'order', ?, 'order.created', 1, ?, 'PENDING')
                  """, eventId, orderId, payload);

                return new OrderAccepted(orderId, true);
            });
        } catch (DuplicateKeyException duplicate) {
            // Query AFTER the failed insert transaction has rolled back.
            // Same key with different payload -> HTTP 409.
            ExistingOrder prev = findByClientAndRequestKey(
                authenticatedClientId, requestKey);
            if (prev == null || !prev.requestDigest().equals(digest)) {
                throw new IdempotencyConflictException();
            }
            return new OrderAccepted(prev.orderId(), false);
        }
    }

    // sha256OfCanonicalRequest, priceAndValidateItems/PricedItem,
    // serializeOrderCreated, and findByClientAndRequestKey are helpers
    // that must be implemented, validated, and tested in your project.
}
```

**Guidelines for making this code production-safe:**

1. `sha256OfCanonicalRequest` must normalize **consistently** across retries (JSON key order, item order if insignificant, currency, quantities) and never let users forge prices.
2. `Idempotency-Key` must enforce format/length/TTL alongside authenticated tenant scope. Never use a per-request gateway trace ID as the unique key.
3. The unique constraint resolves races when two HTTP requests with the same key hit two Pods simultaneously. **Never use SELECT-then-INSERT without a unique constraint.**
4. If a unique conflict triggers on a **different** constraint, treat the request as already handled only if an order with matching key **and matching hash** exists; otherwise raise an error for investigation.
5. When a timeout leaves the commit outcome unknown, clients retry with the same key rather than generating a new client-side order ID.
6. Never treat `ACCEPTED` as paid or shipped.

### 7.3. REST Controller Contract

```java
@PostMapping("/api/orders")
ResponseEntity<OrderAccepted> accept(
    @RequestHeader("Idempotency-Key") String key,
    @Valid @RequestBody CreateOrderRequest body,
    Authentication authentication
) {
    String clientId = authentication.getName();
    OrderAccepted result = service.accept(clientId, key, body);
    return ResponseEntity
        .status(result.created() ? HttpStatus.ACCEPTED : HttpStatus.OK)
        .location(URI.create("/api/orders/" + result.orderId()))
        .body(result);
}
```

Add a `@ControllerAdvice` mapping `IdempotencyConflictException` to HTTP 409, plus key/quantity/currency validation and request size limits. Read endpoints must enforce **client ownership**, blocking access to another tenant's orders.

## 8. Relay: States and Strategies That Never Drop Events

### 8.1. Lifecycle of an Outbox Record

```mermaid
stateDiagram-v2
    [*] --> PENDING: Order TX commits
    PENDING --> CLAIMED: Relay acquires lease
    CLAIMED --> PUBLISHED: Broker ACK + DB status update
    CLAIMED --> PENDING: Send failure + retry scheduled
    CLAIMED --> PENDING: Lease expired, recovery sweep
    PENDING --> QUARANTINED: Invalid schema / repeated permanent failure
    QUARANTINED --> PENDING: Reviewed fix + controlled replay
    PUBLISHED --> [*]
```

**`PUBLISHED` means the broker returned a send receipt**, not that the fulfillment consumer finished processing business logic. Track `shipment.status` and consumer metrics separately.

### 8.2. Key Rules

- The relay fetches only outbox rows **due for retry** or with **expired leases**.
- Multiple replicas must **claim** rows transactionally/with locking so two relays do not pick the same row simultaneously where avoidable.
- **Never hold a DB transaction or row lock across a RocketMQ network call**, which prolongs locks and exhausts connection pools.
- After claiming, publish outside the transaction; mark `PUBLISHED` conditioned on **`id` + `lease_token`** so a stale worker that lost its lease cannot overwrite newer state.
- On send failures, increment attempts and set `next_attempt_at` with exponential backoff + jitter; separate transient from permanent errors.
- On an **unknown send outcome** (network timeout after broker may have received it), **do not assume the message was never sent**; a relay retry may yield **two broker message IDs**, both carrying the same `eventId`.
- Cap batch size, concurrency, RAM/connection pools, and send rates to avoid message storms. Reuse **one producer per process** rather than instantiating a producer per event.
- After restarts, sweep `CLAIMED` rows with expired leases. If a slow prior worker still sends late, duplicates can occur—making an idempotent consumer mandatory by design.

### 8.3. Controlled SQL Claim and Recovery

Uses MySQL 8 `FOR UPDATE SKIP LOCKED` inside a **short transaction**. This is **process-illustrative SQL** for a repository, not a standalone copy-paste script:

```sql
-- Inside a short claim transaction holding one RDS connection.
START TRANSACTION;

SELECT id, event_id, payload_json
FROM outbox_events
WHERE
    (status = 'PENDING' AND next_attempt_at <= UTC_TIMESTAMP(3))
    OR (status = 'CLAIMED' AND lease_until < UTC_TIMESTAMP(3))
ORDER BY id
LIMIT 50
FOR UPDATE SKIP LOCKED;

-- For each selected ID (parameter binding):
UPDATE outbox_events
SET status = 'CLAIMED',
    lease_owner = :relay_instance_id,
    lease_token = :new_uuid,
    lease_until = DATE_ADD(UTC_TIMESTAMP(3), INTERVAL 30 SECOND),
    attempt_count = attempt_count + 1
WHERE id = :claimed_id;

COMMIT;
-- Call RocketMQ ONLY after COMMIT.
```

**Use a repository/transaction with bound parameters**; never concatenate event values into SQL strings. This SQL describes claiming a batch: ensure returned rows and lease tokens match the owning worker, and account for `SKIP LOCKED` isolation, indexing, and query-plan limits. For large outbox tables, consider **splitting into two queries, partitioning statuses, or optimizing indexes** instead of a wide `OR`. Lease duration must exceed normal send + status-update latency or use bounded renewal. Use DB server UTC time rather than relying on Pod clocks that may drift.

### 8.4. Updating Only While Still Holding the Lease

```sql
-- After RocketMQ returns a successful SendReceipt:
UPDATE outbox_events
SET status = 'PUBLISHED',
    rocketmq_message_id = :broker_message_id,
    published_at = UTC_TIMESTAMP(3),
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE id = :id
  AND status = 'CLAIMED'
  AND lease_token = :claim_token;

-- If updateCount = 0, lease was lost / raced.
-- DO NOT assume the row is PUBLISHED; inspect current state.

-- On temporary send failure while still holding the lease:
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = :next_retry_at_utc,
    last_error_code = :safe_error_code,
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE id = :id
  AND status = 'CLAIMED'
  AND lease_token = :claim_token;
```

**Design boundary:** a worker can publish successfully yet **lose its lease before writing `PUBLISHED`**. This can cause a resend, yet **never drops a business event**. Do not try to fake exactly-once sending by marking rows published before sending. For non-recoverable errors (bad event schema, oversized payload), move rows to `QUARANTINED` **with auditing, alerting, and replay tooling** rather than silently deleting rows.

## 9. RocketMQ 5.x SDK: Producer Sending Normal Messages from the Outbox

### 9.1. Choosing the Right Protocol and Topic

Alibaba Cloud distinguishes Java SDKs by protocol:

- **`rocketmq-client-java` (gRPC)** is the recommended SDK for new RocketMQ 5.x projects.
- **`rocketmq-client` (Remoting)** targets legacy systems with different APIs and consumer semantics.
- The matching gRPC Spring Boot starter is **`rocketmq-v5-client-spring-boot-starter`**; do not mix 4.x/ONS examples with gRPC imports.
- The topic must be created with **`MessageType=Normal`** for normal messages; never send normal messages into transactional topics or vice versa.
- Configure endpoints and credentials according to the **exact instance, VPC/public access mode, and edition**. Never assume VPC access skips authentication across all editions/environments.

Read the [Version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) and [Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) before pinning versions.

### 9.2. Reference Java gRPC Producer

Skeleton initializing **one reusable producer** following the 5.x SDK structure (add imports, lifecycle management, and error handling in your project):

```java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

// Initialized once via Spring configuration with endpoint/topic
// from config/secrets. Never instantiate a new Producer per message.
ClientServiceProvider provider = ClientServiceProvider.loadService();
ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
    .setEndpoints(approvedEndpoint)
    .build();

Producer producer = provider.newProducerBuilder()
    .setClientConfiguration(clientConfig)
    .setTopics("order-events")
    .build();

Message msg = provider.newMessageBuilder()
    .setTopic("order-events")
    .setTag("order-created")
    .setKeys(outboxEvent.eventId())
    .setBody(outboxEvent.payloadJson()
        .getBytes(StandardCharsets.UTF_8))
    .build();

SendReceipt receipt = producer.send(msg);

// Mark outbox PUBLISHED only after a successful send using
// id + lease token; failure/timeout may have an unknown outcome.
outboxRepo.markPublishedIfOwned(
    outboxEvent.id(), leaseToken, receipt.getMessageId().toString());

// Shut down Producer within Spring bean lifecycle management.
```

**Do not copy the snippet above as a standalone method**: `approvedEndpoint`, `outboxEvent`, `leaseToken`, and `outboxRepo` represent project-supplied variables/contracts, and product-specific authentication must also be configured. Use `try-with-resources` or a managed lifecycle/`@PreDestroy` hook to close the producer on shutdown, never after every send. In production, make topic names configurable instead of hardcoding across environments.

### 9.3. Retries Do Not Guarantee Single-Copy Broker Delivery

The SDK applies **sending retries** and throttling handling. When a send times out or returns an unknown outcome, the broker may **already have stored the message**. A relay retry for the same event can create a new physical message. Therefore:

- Never mark `PUBLISHED` on an exception.
- Never increment or change `eventId` across retries.
- Never use `receipt.getMessageId()` as the unique business deduplication key.
- Track `send attempts`, `send receipts`, `outbox pending age`, and broker rates to detect retry storms.
- During prolonged outbox failures, cap concurrency/rate and alert rather than spinning in a tight infinite loop.
- Use error codes, traces, and request IDs to distinguish auth/endpoint/quota issues from transient blips.

### 9.4. Relay Test Criteria

- **T1:** API process crashes right after DB commit: `PENDING` outbox row is still picked up and sent by the relay.
- **T2:** Broker unreachable due to network loss: outbox stays pending and retries with backoff, never marked published.
- **T3:** Broker receives message, relay crashes before marking: two message IDs may be sent with the **same `eventId`**, yet the consumer creates only one shipment.
- **T4:** Two relays claim concurrently: only one lease owns a row at a time; lease expiry can cause resends that are handled safely.
- **T5:** Repeated schema-invalid event: moves to quarantine with an alert, never silently deleted.
- **T6:** Relay stopped for 5 minutes: outbox backlog grows; upon restart, oldest pending age falls and all events drain or record explicit exceptions.

## 10. Consumer: ACK Only After Commit and Idempotent Processing

### 10.1. `PushConsumer` vs. `SimpleConsumer`

In **RocketMQ 5.x**:

- **`PushConsumer`:** the SDK manages fetching and concurrency; the listener returns `ConsumeResult.SUCCESS` after business logic completes, or `FAILURE` to request a retry.
- **`SimpleConsumer`:** the app calls `ReceiveMessage` and `AckMessage` explicitly, managing `InvisibleDuration` and extending it via `ChangeInvisibleDuration` for long tasks.
- `PushConsumer` can **time out and submit a failure** while the listener thread is still running, making idempotency essential under concurrent retries.
- Retry documentation specifies per-group max retries (commonly **16** by default for `PushConsumer`), varying by consumer type, protocol, and edition.

The basic capstone uses **`PushConsumer`** for simplicity; advanced extensions may switch to `SimpleConsumer` for long workflows while tracking invisible duration. Never mix `SimpleConsumer`'s `AckMessage` calls into a `PushConsumer` listener.

### 10.2. Sequence Diagram for Duplicate-Safe Processing

```mermaid
sequenceDiagram
    participant MQ as RocketMQ broker
    participant W as fulfillment-worker
    participant DB as RDS MySQL
    MQ->>W: order.created(eventId E1)
    W->>DB: BEGIN
    W->>DB: INSERT processed_events(E1)
    W->>DB: INSERT shipment(orderId O1)
    W->>DB: COMMIT
    DB-->>W: committed
    W--xMQ: SUCCESS reply lost / process crash
    MQ->>W: redelivery E1
    W->>DB: BEGIN + INSERT processed_events(E1)
    DB-->>W: Duplicate key
    W->>DB: Confirm E1 already processed
    W-->>MQ: SUCCESS (safe no-op)
```

**Guaranteed effect:** the same `E1` commits a shipment once in this flow; if a producer emits a different `E2` for the same `O1`, unique constraint `uk_shipment_order` prevents a second shipment, while the handler must **classify the error / trigger business reconciliation** rather than blindly ACKing every `DuplicateKeyException`.

### 10.3. RDS Transaction Skeleton

```java
@Service
public class FulfillmentHandler {
    private final TransactionTemplate tx;
    private final JdbcTemplate jdbc;

    public FulfillmentHandler(TransactionTemplate tx,
                              JdbcTemplate jdbc) {
        this.tx = tx;
        this.jdbc = jdbc;
    }

    public void handle(OrderCreated e) {
        validateSchemaAndBusinessId(e);
        try {
            tx.executeWithoutResult(status -> {
                jdbc.update("""
                  INSERT INTO processed_events(consumer_name, event_id)
                  VALUES (?, ?)
                  """, "fulfillment", e.eventId());

                jdbc.update("""
                  INSERT INTO shipments(id, order_id, status)
                  VALUES (?, ?, 'REQUESTED')
                  """, UUID.randomUUID().toString(), e.orderId());

                // To emit shipment.requested, insert a new outbox row
                // in THIS SAME local transaction; never call MQ here.
            });
        } catch (DuplicateKeyException duplicate) {
            // Distinguish a previously committed duplicate EVENT from a
            // unique shipment.order_id conflict caused by a different event ID.
            if (!hasCommittedEvent("fulfillment", e.eventId())) {
                throw duplicate;
            }
        }
    }

    // validateSchemaAndBusinessId and hasCommittedEvent must be
    // implemented via validation and RDS SELECT queries.
}
```

**Before production, complete:** checks that `orderId` exists and belongs to the tenant, business state validation, mismatched-payload detection, exception/rollback semantics, isolation/locking checks, deadlock retries, and output event handling. If `shipments` lives in a **separate DB**, replace the foreign key with a saga and local inbox. In this lesson, **never invoke OSS, email, or payment inside the RDS transaction**, because network side effects cannot roll back with the DB.

### 10.4. gRPC `PushConsumer` Listener

```java
PushConsumer consumer = provider.newPushConsumerBuilder()
    .setClientConfiguration(clientConfig)
    .setConsumerGroup("fulfillment-staging")
    .setSubscriptionExpressions(
        Collections.singletonMap("order-events",
                                 FilterExpression.SUB_ALL))
    .setMessageListener(messageView -> {
        try {
            OrderCreated e = decodeAndValidate(messageView);
            fulfillmentHandler.handle(e); // RDS COMMIT
            return ConsumeResult.SUCCESS; // broker ACK semantics
        } catch (Exception ex) {
            logErrorWithEventIdOnly(ex);
            return ConsumeResult.FAILURE; // retry / DLQ policy
        }
    })
    .build();
```

This is a **Spring bean initialization fragment**: add SDK-version-appropriate imports (`PushConsumer`, `ConsumeResult`, `FilterExpression`, `Collections`), inject provider/config/handler, manage shutdown, and classify errors. **Never return `SUCCESS` when merely buffering a message in RAM or launching an async background task.** For long-running work, persist a **durable work item** before ACKing, or use `SimpleConsumer` with managed invisible duration.

**Never return `FAILURE` endlessly on invalid schemas without DLQ configuration:** once the retry limit is reached without **Retain Dead-letter Messages** enabled, messages may be discarded. That is critical for auditable order events.

## 11. At-Least-Once Does Not Mean End-to-End Business Exactly-Once

### 11.1. Failure Window Matrix

| Failure Point | DB State | Broker State | Safe Handling |
| --- | --- | --- | --- |
| Before order commit | No order/outbox | No message | Retry HTTP with same key |
| After order commit, before relay send | Order + `PENDING` outbox | Absent or unknown | Relay sends |
| After send, before mark `PUBLISHED` | Outbox unmarked; broker may hold message | Potential duplicate send | Relay retries + consumer dedupes |
| After consumer commit, before `SUCCESS` reply | Shipment + ledger exist | Broker may redeliver | Duplicate no-op then `SUCCESS` |
| After ledger insert, before shipment insert | Entire transaction rolls back | Broker retries | No orphaned ledger row |
| Same order, different `eventId` | `shipment.order_id` unique blocks duplicate | Two events | Investigate producer/business conflict |
| OSS upload succeeds, worker loses response | File may exist | Task replays | HEAD/checksum/version + idempotent key |
| API times out after commit | Order/outbox saved | Relay will publish | Client retries same `Idempotency-Key` |

### 11.2. Why External Side Effects Are Harder

A payment provider or email gateway **does not participate in the RDS transaction**. Even with `processed_events`, if a consumer:

1. Calls the email provider and the provider accepts it.
2. Crashes before committing the ledger.
3. Receives a broker redelivery and calls the email provider again.

then two emails may be sent. **Never claim "the outbox guarantees exactly-once email/payment."** Additional controls are required: downstream idempotency keys (if supported by the provider), status queries, `PENDING/SENT/UNKNOWN` business workflows, reconciliation, and compensation when needed.

### 11.3. Idempotency at Three Boundaries

- **HTTP:** `(authenticatedClientId, requestKey)` → one order.
- **Message consumer:** `(consumerName, eventId)` → one internal side-effect commit.
- **Business resource:** `orderId` or `(orderId, shipmentSequence)` → one logical shipment, protecting even when event IDs differ.

These keys **do not replace one another**. In-memory JVM dedup caches are insufficient across multiple Pods, cold restarts, and DLQ replays.

## 12. Business States and Eventual Consistency

### 12.1. Order State Machine

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: POST committed
    ACCEPTED --> FULFILLMENT_PENDING: order.created processed
    FULFILLMENT_PENDING --> FULFILLED: shipment confirmed
    FULFILLMENT_PENDING --> FAILED_REVIEW: permanent business failure
    FAILED_REVIEW --> FULFILLMENT_PENDING: approved replay / compensation
    FULFILLED --> [*]
```

**Never use a single `status=SUCCESS` field for the entire flow.** API commit, event publishing, consumer processing, and fulfillment each have distinct states. Specifically:

- An `ACCEPTED` order may still be waiting in the relay, broker, or consumer.
- An outbox `PUBLISHED` status **only** confirms a send receipt, not completed fulfillment.
- A `REQUESTED` shipment does not prove invoicing or delivery succeeded.
- On permanent failure at any step, record `FAILED_REVIEW` or an investigable state rather than leaving orders `PENDING` indefinitely.

### 12.2. Querying Status from Durable Data

`GET /api/orders/{id}` can join `orders`/`shipments` or read an asynchronously updated read model. Immediately after order creation, a missing shipment is **valid**—do not return 404 for the entire order. Return fields such as:

```json
{
  "orderId": "ord-lab-101",
  "orderStatus": "ACCEPTED",
  "fulfillmentStatus": "PENDING",
  "lastTransitionAt": "2026-11-29T08:30:01Z",
  "retryAfterSeconds": 3
}
```

Avoid aggressive polling; if push updates are needed, use WebSockets/SSE with proper authentication and backpressure.

## 13. Extending to OSS Invoices and Downstream Flows

### 13.1. Keep Using an Outbox Instead of Calling OSS in the DB Transaction

After creating a shipment, the consumer can write a `shipment.requested` outbox row. An `invoice-worker` consumes that event to generate an invoice object in OSS at a deterministic key, such as:

```text
bucket: order-invoice-lab-private
objectKey: invoices/<tenant-id>/<order-id>/invoice-v1.pdf
idempotencyKey: invoice:<order-id>:v1
expectedChecksum: <sha256-of-canonical-rendered-pdf>
```

**Never assume OSS `PUT` shares a transaction with RDS.** If an upload times out after OSS received the bytes, inspect object metadata/version/checksum under authorized permissions and overwrite rules before retrying. Mark the invoice `READY` only after verifying existence and linking the business reference. If retries race on the same object key, use conditional operations/locking or versioning to avoid silently overwriting different content under the same key.

### 13.2. Distinguishing Retryable vs. Permanent Failures

| Error | Handling |
| --- | --- |
| Temporary OSS 503/timeout | Backoff + jitter retry with same business key; verify object outcome |
| OSS 403 / RAM denied | Do not storm-retry; alert on credentials/permissions and remediate |
| Invalid PDF template schema | Quarantine with payload/event ID, fix code, then replay |
| Correct invoice version already exists | Idempotent success/no-op; do not create a duplicate |
| Object exists at key with different checksum | Conflict requiring investigation; never auto-overwrite |
| RDS/queue down | Halt side effects safely; keep durable work item |
| Payment outcome unknown | Query status via provider idempotency key; never double-charge blindly |

**Advanced extensions** can implement multi-topic/multi-service sagas across ordering, payment, and shipment, provided clear ownership and compensation exist. Do not turn the baseline capstone into an ill-defined distributed transaction.

## 14. Event Versioning, Ordering, and Partitioning Choices

### 14.1. Backward-Compatible Contract Upgrades

Never publish raw Java POJOs via Java serialization forcing every consumer onto the exact same class version. Use JSON/Protobuf/Avro with explicit contract versions, schema registries, or equivalent reviews. For `order.created`:

- Producer V1 includes `eventId`, `orderId`, `occurredAt`, `totalAmount`.
- V2 can add `currency` and `sourceChannel` as **optional/additive fields** while V1 consumers ignore unknown fields.
- **Never silently change the semantics** of `totalAmount` from major currency units to minor cents, or rename required fields without a migration plan.
- Consumers must distinguish missing required fields, supported versions, unknown optional fields, and malformed payloads.
- During rollout, **deploy consumers capable of reading both V1 and V2 first**, then enable V2 emission; rolling back to a V1-only consumer once V2 events exist may no longer be safe.

JSON event versioning example:

```json
{
  "eventId": "evt-lab-0002",
  "eventType": "order.created",
  "eventVersion": 2,
  "aggregateId": "ord-lab-102",
  "occurredAt": "2026-11-29T08:45:00Z",
  "data": {
    "orderId": "ord-lab-102",
    "totalAmount": "150000.00",
    "currency": "VND",
    "sourceChannel": "mobile"
  }
}
```

Persist the source event version in `outbox_events.event_version`. Quarantine unsupported versions rather than ACKing and silently dropping them without knowing their business semantics.

### 14.2. Normal Messages Do Not Guarantee Global FIFO Ordering

A RocketMQ **normal topic** fits the baseline exercise, yet multiple outbox rows relayed concurrently can **arrive at consumers out of order**. Never assume `order.created` always arrives before `order.cancelled` merely because both sit in the same table. Mitigations:

1. Idempotent consumers and a **business state machine** handling out-of-order arrivals via state/counters.
2. Add **aggregate version/sequence** numbers to events, validate expected transitions, and defer/retry events arriving ahead of dependencies.
3. If strict per-aggregate FIFO is truly required, evaluate a **RocketMQ ordered topic** with `MessageGroup=orderId`, accepting throughput/head-of-line-blocking trade-offs and verifying topic/message types and SDK settings.
4. Never promise **global ordering** across all orders, multiple topics, or multiple producers.

### 14.3. One Event Can Feed Multiple Consumer Groups

The same `order.created` event can be consumed independently by **fulfillment**, **analytics**, and **notification** groups. Each group needs its own **ledger namespace** and SLO; fulfillment deduplication must never suppress analytics. In a shared RDS `processed_events` table, primary key `(consumer_name, event_id)` lets multiple consumer groups operate independently without collisions.

## 15. Spring Boot Configuration and Connection Pool Protection

### 15.1. Minimum Dependencies

Sample Maven declarations (**do not pin arbitrary versions**): select Spring Boot BOM, MySQL Connector/J, and RocketMQ Java SDK versions per official compatibility docs:

```xml
<!-- Dependency excerpt for a Spring Boot 3 project.
     Pin Spring Boot BOM and RocketMQ SDK versions explicitly. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>com.mysql</groupId>
    <artifactId>mysql-connector-j</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.apache.rocketmq</groupId>
    <artifactId>rocketmq-client-java</artifactId>
    <version>${rocketmq.sdk.version}</version>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

If using `rocketmq-v5-client-spring-boot-starter`, avoid creating duplicate client beans with unclear ownership. Verify JDK/SDK support and the Maven dependency tree before building. Official docs recommend the **gRPC SDK for new projects**, matching your cluster, version, and endpoint.

### 15.2. Sample Application Configuration

```yaml
spring:
  datasource:
    url: ${ORDERS_JDBC_URL}
    username: ${ORDERS_DB_USER}
    password: ${ORDERS_DB_PASSWORD}
    hikari:
      maximum-pool-size: 16
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 2000
  jpa:
    hibernate:
      ddl-auto: none

order:
  outbox:
    poll-interval-ms: 1000
    batch-size: 50
    lease-seconds: 30
    max-attempts-before-review: 20
  mq:
    endpoint: ${ROCKETMQ_GRPC_ENDPOINT}
    topic: order-events
    group: fulfillment-staging

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

**Explanation:**

- `${...}` placeholders follow **Spring environment placeholder** syntax in the real file; never store real passwords inside it.
- Hikari, relay interval, batch size, and max attempts are **staging examples**; budget total connections across API + relay + workers against the RDS limit.
- With Spring JDBC (not JPA), `spring.jpa.hibernate.ddl-auto` does not control migrations. If using Flyway, run schema migrations only in an approved pipeline.
- Expose actuator paths only inside private networks or behind authentication; **liveness** reflects process health, and **readiness** reflects traffic readiness without restarting pods endlessly during temporary RocketMQ outages.
- When TLS/SASL/instance authentication is active, configure the SDK per product docs and secret policies—never hardcode root AccessKeys in YAML.

### 15.3. Connection Budget for ACK

Suppose RDS allows **300 available app connections**, with 6 API Pods + 4 workers + 2 relays, each with `maximumPoolSize=16`:

```text
upper_bound_connections =
  (6 + 4 + 2) × 16 = 192

If HPA scales API to 14 and workers to 10:
  (14 + 10 + 2) × 16 = 416
  => exceeds the example RDS budget even before other overhead.

Never scale up worker replicas to drain backlog before checking
RDS limits, slow SQL, pending pools, and locks.
```

Not every Pod holds a full pool continuously, yet **maximum potential demand** is a vital guardrail. Reserve headroom for DBA/backups/migrations, database proxies if used, and failover spikes.

## 16. Deploying on ACK/ECS and Managing State

### 16.1. Suggested Kubernetes Deployment for the Relay

Educational **Deployment fragment** assuming a ServiceAccount and image already exist in staging. Fill in real namespaces, images, and secret bindings:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: outbox-relay
  namespace: order-staging
  labels: {app: outbox-relay}
spec:
  replicas: 2
  selector:
    matchLabels: {app: outbox-relay}
  template:
    metadata:
      labels: {app: outbox-relay}
    spec:
      serviceAccountName: outbox-relay
      terminationGracePeriodSeconds: 40
      containers:
        - name: relay
          image: <approved-acr-repo>/outbox-relay@sha256:<digest>
          imagePullPolicy: IfNotPresent
          env:
            - name: ROCKETMQ_GRPC_ENDPOINT
              valueFrom:
                secretKeyRef:
                  name: order-runtime-config
                  key: rocketmq-endpoint
            - name: ORDERS_JDBC_URL
              valueFrom:
                secretKeyRef:
                  name: order-runtime-config
                  key: jdbc-url
          resources:
            requests: {cpu: "200m", memory: "256Mi"}
            limits: {cpu: "1000m", memory: "768Mi"}
          startupProbe:
            httpGet: {path: /actuator/health/liveness, port: 8080}
            failureThreshold: 30
            periodSeconds: 3
          readinessProbe:
            httpGet: {path: /actuator/health/readiness, port: 8080}
            periodSeconds: 10
          livenessProbe:
            httpGet: {path: /actuator/health/liveness, port: 8080}
            periodSeconds: 10
          ports:
            - containerPort: 8080
```

**This fragment is not ready to apply as-is:** registry/digest values are placeholders, Secret objects must be provisioned, read-only root filesystem/NetworkPolicy/PodSecurityContext should be added, and the app needs an actuator HTTP server. **Never store DB passwords in plain Git Secret manifests**; inject via Secrets Manager/operators and IAM/RAM roles. If the relay lacks an actuator server, write probes suited to its process rather than blindly copying API readiness probes.

### 16.2. Each Component Scales Differently

| Workload | Scale Based On | What Not to Do |
| --- | --- | --- |
| `order-api` | HTTP RPS/p95, CPU, memory, and RDS connection budget | Scale indefinitely when latency comes from RDS |
| `outbox-relay` | Oldest pending age, due pending count, send rate | Over-scale and trigger broker throttling or DB lock contention |
| `fulfillment-worker` | RocketMQ lag/lag age, processing throughput, DB/OSS capacity | Scale on CPU when I/O-bound; scale past queue/`MessageGroup` parallelism |
| `invoice-worker` | Outbox age, OSS throughput, external rate limits | Retry PUT/email without idempotency |
| `RDS` | IOPS, QPS, CPU, locks, storage, and connections | Upgrade tiers as the first fix for bad queries/missing indexes |

HPA/KEDA/external metrics adapters can scale on **RocketMQ lag** only once valid metrics integration is configured; it is not a native HPA metric by default. In production, set multi-AZ min replicas, PodDisruptionBudgets, and rollout headroom matching SLOs.

### 16.3. Liveness, Readiness, and Shutdown

- **Liveness:** process/event loop is alive without deadlock; do not tie directly to every downstream dependency.
- **Readiness:** API can leave the ALB temporarily when unsafe to accept requests; workers/relays rarely need a public Service.
- **Graceful shutdown:** stop accepting new work, let in-flight transactions commit/roll back, attempt ACKs within timeout; relays stop claiming new rows and release/expire leases cleanly.
- **Pod `SIGKILL`:** lost ACKs or leases can create duplicates; correctness must hold even without graceful shutdown.
- **Multi-zone:** spread replicas across zones for reliability, without claiming a single RDS instance provides multi-region DR.

## 17. CI/CD and Quality Gates

### 17.1. Suggested Pipeline

```mermaid
flowchart TD
    PR["Pull Request + schema/event review"] --> TEST["Unit + integration + idempotency tests"]
    TEST --> SCAN["SCA/container scan/secret scan"]
    SCAN --> BUILD["Build Java + ACR image by digest"]
    BUILD --> STAGE["Deploy ACK staging"]
    STAGE --> FAULT["Crash-window + broker outage drills"]
    FAULT --> GATE{"SLO + invariants pass?"}
    GATE -->|No| FIX["Fix/retest, no promotion"]
    GATE -->|Yes| APPROVE["Approval + backup/rollback"]
    APPROVE --> CANARY["Canary production rollout"]
    CANARY --> VERIFY["Observe outbox/lag/DB/business"]
```

### 17.2. Special Review When Changing Schemas or Events

1. Are DDL changes applied **before** producer/consumer versions needing the new fields?
2. Can V1 consumers handle V2 events per policy, or were consumers rolled out first?
3. Did any migration drop dedupe/unique constraints?
4. Were relay `lease_until` or `retry` settings altered in a way that risks double-sends or poison storms?
5. Could ACK autoscaling × `maxPoolSize` exceed RDS connection limits?
6. Can old app versions roll back cleanly against the new schema, or is fix-forward required?
7. Are DLQ retention, auditing, and data reconcilers running after rollout?

**Never fake a rollback by deleting pending outbox rows** or running `DROP TABLE processed_events` to "reset" a demo. That destroys safety guards and causes silent bugs when the broker redelivers later.

## 18. Observability: Tracking an Event Across Four Layers

### 18.1. Minimum Instrumentation

An event traveling from HTTP to fulfillment should carry:

- `requestId` at the gateway.
- `orderId`, `eventId`, and `aggregateId` in the DB/outbox.
- Broker `messageId` per send attempt (potentially multiple IDs per `eventId`).
- `consumerName`, `attempt/retryCount`, `processingLatencyMs`, and transaction outcome.
- `traceId/spanId` when using OpenTelemetry/ARMS; do not assume async spans link automatically without propagation configured.
- `shipmentId` or downstream external idempotency key.
- `environment`, `region`, `instance/topic/group`, and `imageDigest` for triage.

### 18.2. Example Structured Log

```json
{
  "timestamp": "2026-11-29T10:15:00Z",
  "environment": "staging",
  "service": "fulfillment-worker",
  "topic": "order-events",
  "consumerGroup": "fulfillment-staging",
  "eventId": "evt-lab-0001",
  "orderId": "ord-lab-101",
  "brokerMessageId": "redacted-example",
  "outcome": "deduplicated",
  "dbCommitted": true,
  "brokerAckIntent": "SUCCESS",
  "processingMs": 28,
  "traceId": "sample-trace",
  "errorCode": null
}
```

**Never claim `brokerAckIntent=SUCCESS` proves the broker received the ACK**; it only shows the listener **intended** to return `SUCCESS`. Use RocketMQ message traces/delivery stats to verify broker-side acknowledgment. Never log request bodies, payments, AccessKeys, or DB credentials.

### 18.3. Mandatory Metrics

| Custom / CloudMonitor Metric | Meaning and Source | Investigate When |
| --- | --- | --- |
| `order_requests_total{status}` | API success/conflict/error rate | 5xx or duplicate-key mismatches rise |
| `order_accept_latency_seconds` | HTTP accept p95/p99 from ARMS | DB slowness, pool exhaustion |
| `outbox_due_pending_count` | SQL count by status/`next_attempt` | Relay stopped or broker failing |
| `outbox_oldest_unpublished_age_seconds` | Time from event creation to `PUBLISHED`/quarantine | Messages stuck for long periods |
| `outbox_publish_attempts_total{result}` | Send success/error/unknown | Broker throttling/auth/network issues |
| `outbox_lease_expired_total` | Count of expired claims | Relay crash/hang or lease too short |
| `rocketmq_consumer_lag` | `ConsumerLag` (ready + inflight) | Consumer processing falling behind |
| `rocketmq_consumer_lag_time` | Oldest unprocessed message age | Delivery SLO failing |
| `consumer_attempts_total{result}` | Success/retry/deduplicated/quarantined | Code bugs / retry storms |
| `shipment_duplicates_prevented_total` | Unique ledger/business-key collisions | Redelivery spike or duplicate producer emits |
| `shipments_created_total` | Completed valid business work | Lag is 0 yet fulfillment is missing |
| `dlq_incoming_total` | Messages entering DLQ | Poison events, retry policies |
| `hikaricp_connections_pending` | RDS connection saturation | Over-scaled workers |

**Measuring outbox age accurately:** filter `PENDING` and `CLAIMED`, exclude `PUBLISHED`, and **count `QUARANTINED` separately**. If pending age is 0 while 100 events sit quarantined, you cannot claim all orders were delivered.

### 18.4. Read-Only SRE SQL Queries

```sql
SELECT status, COUNT(*) AS rows_count
FROM outbox_events
GROUP BY status
ORDER BY status;

SELECT MIN(created_at) AS oldest_created_at,
       TIMESTAMPDIFF(SECOND, MIN(created_at), UTC_TIMESTAMP()) AS oldest_age_s
FROM outbox_events
WHERE status IN ('PENDING', 'CLAIMED');

SELECT COUNT(*) AS accepted_without_event
FROM orders o
LEFT JOIN outbox_events e
  ON e.aggregate_type = 'order'
 AND e.aggregate_id = o.id
 AND e.event_type = 'order.created'
WHERE e.id IS NULL;

SELECT COUNT(*) AS orders_without_shipment
FROM orders o
LEFT JOIN shipments s ON s.order_id = o.id
WHERE s.id IS NULL
  AND o.created_at < DATE_SUB(UTC_TIMESTAMP(), INTERVAL 5 MINUTE);
```

**Note:** the last query finds **candidates** experiencing delay, not guaranteed bugs if workflows allow waits longer than 5 minutes; check order status, event contracts, and business SLAs. On large tables, these queries can incur heavy I/O—add indexes, run against read replicas or aggregated metrics, and tune scan intervals to RDS capacity. The sample `orders` table assumes one `order.created` event; filter explicitly by type/version when more event types are added.

### 18.5. Sample Lab Alerts

| Condition | Illustrative Threshold | Recipient |
| --- | --- | --- |
| Oldest unpublished outbox | > 60 s across 3 checks | Backend + SRE |
| RocketMQ lag age | > 120 s with active ingress | Messaging + SRE |
| Relay publish error rate | > 5% over 5 min with sufficient samples | SRE |
| Quarantine or DLQ growth | > 0 for critical order-creation events | Business + developer |
| Confirmed duplicate shipment | **Any business duplicate error** | Incident commander |
| Order accepted without outbox | **Any record** | On-call DBA + backend |
| RDS pool pending | Sustained above baseline threshold | DBA/SRE |
| Missing telemetry | No heartbeats from relay/worker | SRE (loss of observability) |

Thresholds are training assumptions, **not Alibaba Cloud defaults**. Combine RocketMQ dashboards with **SLS structured logs, ARMS traces, and CloudMonitor metrics** to pinpoint whether the broker, consumer, app, or database is failing.

## 19. Fault-Injection Scenarios to Prove the Design

### 19.1. Mandatory Test Cases

| Case | How to Inject Fault in Test | Expected Behavior | Evidence |
| --- | --- | --- | --- |
| **F1 — API rollback before commit** | DB constraint/exception inside order transaction | 0 orders, 0 outbox rows | SQL and integration test |
| **F2 — API crashes after DB commit** | Staging-only fault hook before HTTP response | 1 order, 1 outbox; same-key retry returns existing order | RDS rows, HTTP retry |
| **F3 — Broker unavailable** | Test proxy temporarily blocks broker send on staging relay | Outbox stays pending and retries with backoff; nothing dropped | Outbox age/attempts/errors |
| **F4 — Broker ACKs, relay fails to mark** | Test hook crashes **right after send receipt** | Possibly two broker messages, but 1 shipment | RocketMQ message IDs + ledger |
| **F5 — Consumer DB commits, ACK lost** | Staging listener returns `FAILURE` once **after handler commits** | Message redelivered; only 1 shipment/ledger entry | Retry count + DB |
| **F6 — Two concurrent API POSTs, same key** | Concurrent client requests with identical payload | One order ID; conflict creates no extra order | Unique constraint + HTTP |
| **F7 — Same key, different payload** | HTTP retry with different items | 409; original data untouched | Order hash + HTTP |
| **F8 — Producer duplicate event IDs** | Publish E1 and E2 for same `orderId` in lab | Shipment unique constraint blocks business duplicate | DB errors/review |
| **F9 — Poison schema** | Unsupported event version sent to test topic | Audited retry/quarantine/DLQ; never silently dropped | DLQ trace/counter |
| **F10 — Worker scale/restart** | Rolling restart of one Pod in staging ACK | No lost orders; possible redelivery with zero duplicate shipments | ACK events + metrics |
| **F11 — Relay lease timeout** | Relay A pauses mid-send; B claims after expiry | Duplicate tolerated; never stuck `CLAIMED` | Lease tokens + messages |
| **F12 — Slow RDS** | Staging mock repository/DB with lock/I/O throttling | Bounded API/worker failures; backlog grows then recovers | Pool/latency/age |

**Never enable fault hooks in production with real data.** Gate them strictly behind test-only flags, namespaces, accounts, and identities with bounded TTLs, counts, load, and a kill switch. Never shut down region-wide broker/RDS services just to test.

### 19.2. Detailed Demo F4: Broker ACK Succeeds but Relay Fails to Update DB

1. Seed order O-101 and outbox E-101 in staging RDS.
2. Relay claims E-101, sends to RocketMQ, and receives `SendReceipt`.
3. **At the test hook**, simulate a process crash before `UPDATE outbox_events SET status='PUBLISHED'`.
4. Confirm outbox remains `CLAIMED`, then becomes eligible again after lease expiry.
5. A new relay sends the **same `eventId`** E-101, potentially receiving a different broker message ID.
6. Consumer receives one or two deliveries; verify `processed_events` has **one row** and `shipments` has **one row** for the order.
7. Once the relay marks `PUBLISHED`, the system records a duplicate attempt without business corruption.
8. Record timestamps, request IDs, and data checks.

**Expected conclusion:** network-level single delivery cannot be guaranteed in this model, yet **exact single business state** in the DB is guaranteed through idempotent processing.

### 19.3. Demo F5: Commit Followed by Lost ACK

1. Consumer processes E-101 and **commits RDS**.
2. Test-only listener returns `FAILURE` once or drops the connection before returning `SUCCESS`.
3. RocketMQ redelivers per retry policy; delivery may land on another Pod.
4. Redelivery hits the unique ledger, confirms `processed_events` already has E-101, and **returns `SUCCESS`** as a no-op.
5. SQL proves one shipment and one downstream outbox row, with no duplicate commit.
6. Verify Dashboard/Message Trace shows the retry and subsequent successful consumption.

### 19.4. Mandatory Unit and Integration Tests

- **JUnit 5:** canonical request hashing, event version validation, state transitions, retry delay/backoff.
- **Spring Boot + MySQL Testcontainers:** atomic commit/rollback, unique HTTP keys, concurrent API requests, transaction rollback when outbox insert fails.
- **Repository concurrency tests:** two relays claiming the same batch, lease expiry/renewal, fencing tokens, stale worker update count = 0.
- **RocketMQ test instance/local broker:** send/receive, retries, consumer dedupe; do not assume Mockito alone proves broker semantics.
- **Data reconciliation tests:** orders-outbox anti-join; verify `processed_events`/`shipments`; dashboard alerts when DLQ has rows.
- **Contract tests:** V1 consumer reads V2 additive events or fails/quarantines predictably.
- **Load tests:** API and relay/worker as $\lambda$ increases, respecting RDS and RocketMQ quotas.

**Cloud access is not required to write unit/integration tests**, though if run against a local broker/DB, report the test scope honestly as **local**, not "end-to-end on Alibaba Cloud."

## 20. Calculating Throughput, Backlog, and Capacity

### 20.1. Base Formulas

```text
lambda = new business events created per second
mu     = business events successfully COMMITTED + ACKed by consumers per second

backlog_growth_rate ≈ max(0, lambda - mu)
# Simplified model excluding inflight, retries, and ordered groups.

If lambda = 120 events/s, mu = 90 events/s:
  backlog grows ≈ 30 events/s
  after 10 minutes ≈ 18,000 events

Once fixed, if mu = 180 events/s, lambda = 120 events/s:
  net drain ≈ 60 events/s
  theoretical catch-up time = 18,000 / 60 = 300 s = 5 minutes.
```

Measure **successful business event completions** rather than raw receive attempts. For 100 events retried 10 times each, broker delivery rate hits 1,000 attempts while completed orders remain 100.

### 20.2. Load Test Plan

1. Start at 10 events/s for 10 minutes; capture baseline p95 and costs.
2. Ramp 30 → 60 → 120 events/s; track `outbox_pending_age`, `RocketMQ ConsumerLag`, and RDS pool usage.
3. Pause the test-only relay for 2 minutes; measure outbox backlog growth, resume, and measure catch-up.
4. Throttle fulfillment throughput to build broker backlog and observe lag age/ready/inflight metrics.
5. Scale worker replicas **gradually** after checking partition/queue parallelism, RDS/OSS QPS, and resource caps.
6. When broker/RDS are unhealthy, apply controlled producer rate limits/backpressure rather than multiplying unbounded retries.
7. Monitor business SLOs, not just HTTP accept p95.

### 20.3. Common Bottlenecks

| Symptom | Likely Cause | How to Investigate |
| --- | --- | --- |
| Outbox growing, broker lag low | Slow relay/publisher, RDS polling or send errors | Pending age, send errors, leases, RDS indexes |
| Outbox near 0, broker lag growing | Slow consumers or downstream failures | Consumer group metrics, RDS/OSS latency |
| Low consumer CPU, high lag | Waiting on DB/network, FIFO ordering, or group offline | Thread dumps, group status, connection pools |
| ACK rate up, business count flat | Duplicate deliveries / retry storm | Unique ledger, distinct event IDs |
| Duplicate sends right after scaling | Lease expiry and publisher concurrency | Lease tokens, send timestamps, publish attempts |
| RDS connections jump after HPA | Pool size × Pods exceeds budget | Hikari pending, RDS max connections |
| High oldest age with low lag count | A few stuck events | Message trace/group head, poison events |
| HTTP 202 fine, fulfillment delayed | Missing async SLIs/alerts | Outbox/broker/worker metrics, status polling |

## 21. Error Management, Retries, and Dead Letter Queues

### 21.1. Two Independent Retry Mechanisms

**Outbox relay retries** apply when a valid **send receipt has not been received** or state marking fails while data remains in RDS. **RocketMQ consumption retries** apply after the broker receives the message and the consumer fails or times out. Prevent both layers from creating retry storms by never reducing retry delays to zero.

| Failure | Relay | Consumer |
| --- | --- | --- |
| RocketMQ endpoint unreachable | Bounded/backoff retry from outbox | Nothing to consume |
| Publisher RDS down | Cannot claim/mark; job alerts | Consumer may also fail to commit and return failure |
| Consumer RDS timeout | Outbox may already be published | Return `FAILURE`; broker retries |
| Unsupported event version | Avoid publishing bad events; quarantine if caught | Fail/quarantine, DLQ retention, and alert |
| Network timeout after send | Retry same `eventId` due to unknown outcome | Dedupe if redelivered |
| External service 503 | Does not directly block `order.created` relay | Separate work item/publisher retries idempotently |

### 21.2. Dead-Letter Retention Must Be Explicitly Enabled

Per **ApsaraMQ for RocketMQ 5.x** documentation updated June 2026, **dead-letter messages are not retained by default**, and messages exceeding retry limits may be discarded; when retention is enabled, messages enter a **dedicated DLQ topic** as new messages with **new message IDs**, while preserving **user-defined payload/properties** to look up `eventId`. Requirements:

- Enable **Retain Dead-letter Messages** on the target consumer group to manage exhausted retries.
- Never use the original source topic as the dead-letter topic, to avoid infinite loops.
- Use a **separate consumer group** for DLQ auditing/replays rather than the main fulfillment group.
- Every DLQ record needs an owner, attempt history, `eventId`, error reason, deadline, and replay plan.
- Verify how your SDK/edition enforces retry policies rather than assuming the default 16 retries applies universally.
- On replay, send the **old `eventId`** per policy so the ledger can dedupe, or emit a reviewed **new correction event** if business logic genuinely requires a distinct action.

### 21.3. Poison Message Workflow

```mermaid
flowchart TD
    M["Receive event"] --> V{"Schema/version/business valid?"}
    V -->|Yes| P["Process transaction idempotently"]
    P -->|Success| ACK["Return SUCCESS"]
    P -->|Transient failure| RETRY["Return FAILURE, broker retry"]
    V -->|No| QUAR{"Durable quarantine possible?"}
    QUAR -->|Yes| KEEP["Store metadata/payload securely + owner + audit"]
    KEEP --> ACK
    QUAR -->|No| RETRY
    RETRY --> DLQ["DLQ after policy if retention enabled"]
    DLQ --> FIX["Fix event/consumer, reviewed replay"]
```

Never return `SUCCESS` for an invalid event unless **durable quarantine has committed**. Dropping poison events permanently breaks fulfillment; maintain reporting so business owners can approve fixes or replays. Never bulk-replay DLQs into production before resolving root causes.

## 22. Security and Access Control

### 22.1. Three Credential Types That Must Not Be Mixed

1. **Database credentials:** `order-api`/relay/consumer hold least-privilege SQL grants; migration/DBA accounts stay separate from runtime apps.
2. **RocketMQ credentials:** endpoints, instance permissions, topic send/consume group rights, and auth settings per instance type and VPC/public path. Never embed usernames, passwords, or AccessKeys in messages or images.
3. **Alibaba Cloud IAM/RAM:** permissions for ACK/ECS/ACR/KMS/Secrets Manager, SLS/CloudMonitor, and operations. Use RAM roles/temporary credentials or RRSA on ACK where feasible.

### 22.2. Security Checklist

- Private VPC connectivity across ECS/ACK, RDS, and RocketMQ; narrow Security Groups; never open MySQL publicly on `0.0.0.0/0`.
- TLS/credential providers matching SDK and instance mode; never assume "VPC means no credentials needed."
- RDS backup encryption/retention, KMS key permissions, and recovery plans; rotate secrets without abruptly breaking relays.
- Scope access to topics, consumer groups, DLQs, and data visibility; protect payloads, message traces, SLS logs, and dashboards under least privilege.
- Scope dedupe/`Idempotency-Key` per tenant, enforcing rate limits and key entropy/length checks.
- Use parameterized SQL queries, validate JSON payloads/schemas, and never deserialize arbitrary Java objects from messages.
- ACR image scanning, digest pinning, non-root containers, NetworkPolicies, and ACK RBAC.
- Rate limits/quotas to guard against message floods via public HTTP endpoints.
- ActionTrail/Git/audits tracking changes to topic retries, DLQ retention, RAM policies, RDS accounts, and ACK deployments.
- Align DLQ retention with data protection rules; never retain PII indefinitely just for debugging.

## 23. Reliability, Backups, Rollback, and Recovery

### 23.1. What Each Backup Protects

| Source | Backup / DR | What It Does Not Guarantee |
| --- | --- | --- |
| **RDS** | Data backup + PITR per engine/config | RDS recovery does not recreate RocketMQ groups/topics or restore ACK |
| **RocketMQ** | Retention/retries/DLQ per service/edition | Queue retention does not replace business database backups |
| **OSS invoices** | Versioning/Cloud Backup as needed | Object backups do not roll back the order DB |
| **Application** | Git SHA, ACR digest, Kubernetes manifests | Git contains no RDS/outbox bytes |
| **Secrets/KMS** | Key/identity recovery management | Ciphertext without its key cannot be decrypted |
| **Logs/metrics** | SLS/CloudMonitor/ARMS retention | Traces are not backups of business transactions |

Specifically, restoring RDS to an earlier point in time can **revert outbox rows back to `PENDING` even if messages were already sent**, while the consumer ledger may also roll back to that older timestamp. Design **data-layer RPO/RTO and restore checkpoints** alongside **business reconciliation**, external side effects, message retention, and downstream provider idempotency. A ledger table alone cannot promise exactly-once behavior across PITR restores.

### 23.2. Application Rollback Is Not Data Rollback

If a new consumer release has a bug, **roll back code** via GitOps while schemas/events remain compatible and **preserve RDS/outbox data**. Never reset consumer offsets or wipe the `processed_events` ledger. If a migration makes non-backward-compatible schema changes, use **expand–migrate–contract** with compatible versions during the rollback window.

### 23.3. Recovery Plan for Prolonged Broker Outages

1. Keep `order-api` accepting requests **only as long as RDS/outbox can store them safely**, capping rates to capacity and budgets.
2. Monitor DB disk/storage and oldest pending age, since outbox backlogs can grow to millions of rows.
3. Prevent relay retry storms with exponential backoff and circuit breakers; never fake `PUBLISHED`.
4. Inspect broker endpoints, RAM/auth/quotas, VPC connectivity, and region status.
5. Once the broker recovers, ramp relay throughput gradually while watching throttling, consumer lag, and downstream RDS/OSS load.
6. Reconcile business event IDs against orders and shipments, and review DLQs.
7. If backlog growth threatens storage exhaustion, declare an incident and expand capacity/retention rather than deleting pending outbox rows.

## 24. Cost and FinOps for Asynchronous Architectures

### 24.1. Cost Line Items

- **ACK/ECS:** API/relay/consumer Pods/nodes, plus cluster management fees if applicable.
- **RDS:** storage for orders/outbox/ledger/shipments, I/O, polling/index queries, backups, and log retention.
- **RocketMQ:** instance edition/spec, messages/throughput/storage/requests, traces, and DLQ storage per current pricing.
- **VPC/network:** ALB/NAT/EIP/egress, plus cross-zone/cross-region transfer if present.
- **Observability:** SLS ingestion/indexing/storage, ARMS spans, paid CloudMonitor features.
- **OSS:** invoice objects, request charges, versioning, and storage classes.
- **SRE/DR:** staging, load tests, fault drills, backups, on-call, and reconciliation.

### 24.2. Unit Cost Formulas

```text
monthly_TCO =
  broker_bill + compute_bill + RDS_bill
  + network + observability + backup_and_security
  + allocated_operations_cost

unit_cost_per_1000_valid_orders =
  monthly_TCO / valid_completed_orders × 1000

retry_amplification =
  delivery_attempts / distinct_business_event_ids

net_backlog_drain =
  successful_business_event_processing_rate - new_business_event_rate
```

Never use raw request or receive attempts as the sole denominator, because duplicate traffic can make per-request cost **look artificially low** while driving up bills without real revenue. Check actual bills in **Expenses and Costs** using resource tags/financial units, report **planned vs. actual**, and never assert fixed USD unit prices without region/edition quotes.

### 24.3. Scaling Guardrails

- Max replicas/node pools, per-process RDS pools, relay batch sizes/concurrency, and broker quotas.
- Producer rate limits, backoff, DLQ caps, and replay throttling.
- Reviewed SLS log sampling/retention without logging raw payloads.
- Budget alerts and inventory cleanup TTLs for test resources.
- Check **consumer lag age and SLA** before buying more nodes; if one ordered `MessageGroup` is blocked, scaling pods may not help.

## 25. Common Operational Runbooks

### 25.1. R1 — API Returns 202 but Order Has No Shipment

1. Gather `orderId`, `eventId`, UTC time, and release SHA from API/DB without collecting raw PII.
2. Verify order and outbox exist in the same RDS schema, inspecting `status`/`attempt_count`/`next_attempt_at`.
3. If outbox is `PENDING` too long: inspect relay Pods, RDS connections, broker send errors, and lease expirations.
4. If `PUBLISHED`: search RocketMQ message traces by message ID or event key; inspect group/consumer lag/DLQ.
5. If consumer received it without creating a shipment: check RDS/validation errors, transaction rollbacks, or poison versions.
6. If the ledger shows processed yet no shipment exists: suspect an invariant violation, inspect transaction design, reconcile/restore, and escalate.
7. Fix the root cause, retry/replay under a ticket, and verify one shipment and consistent order state.

### 25.2. R2 — Consumer Creates Duplicate Shipments or External Side Effects

1. **Containment:** stop the affected worker/consumer group if duplicates impact customers or costs; do not delete broker data.
2. Collect `eventId`, `orderId`, `brokerMessageId`, consumer attempts, `imageDigest`, and related transactions.
3. Determine whether the producer emitted multiple events or the broker redelivered the same event.
4. Inspect `processed_events`, shipment unique key, commit/ACK ordering, and external idempotency status.
5. For external side effects already executed outside the DB, arrange compensation/refunds/outreach per business policy—never assume SQL rollbacks undo emails or payments.
6. Deploy a fix verified with F4/F5 tests, replay in small batches, and confirm zero new duplicates.

### 25.3. R3 — Outbox Backlog Spikes After Broker Outage

1. Check `outbox_oldest_unpublished_age_seconds` and `pending`/`claimed`/`quarantine` counts.
2. Inspect RocketMQ endpoint, network, authentication, quotas, and SDK errors.
3. Inspect online relay workers, RDS/lock contention, claim batch size, and backoff.
4. Once the broker stabilizes, raise relay throughput **in steps**, monitoring send receipts and RDS/network load.
5. Watch RocketMQ consumer group lag; **never flood consumers** while downstreams remain unhealthy.
6. Reconcile all `order.created` events lacking deliveries or shipments within the cutoff window.

### 25.4. R4 — Poison Event in DLQ

1. Do not reset offsets or delete the DLQ; verify **retention and ownership**.
2. Inspect event contract/schema version, business ID, exception, retry count, and redacted payload.
3. Patch the consumer or transform the event under a change ticket and run integration tests.
4. Replay **one canary event**, keeping the original `eventId` if logically identical so the ledger dedupes or processes cleanly.
5. Watch the shipment/invoice ledger and alerts; scale up batch replay once verified.
6. Log the mapping `original DLQ message ID → replay message ID → eventId` for audit.

### 25.5. R5 — Scale-Out Breaks the Database

1. Check total Pods, `HikariCP maximumPoolSize`, RDS sessions, and lock/query times.
2. Throttle retry/relay/worker concurrency to protect the DB instead of adding Pods.
3. Inspect outbox query and `processed_events` lookup indexes, DB CPU, and IOPS.
4. Tune SQL, batching, and transaction duration; scale RDS capacity only with supporting evidence.
5. Re-measure throughput of **successful business events**, oldest age, and cost per order.

## 26. Milestone-Based Capstone Execution Plan

### Milestone 1 — Design and Foundation

**Inputs:** prompt, sandbox account, synthetic dataset. **Activities:** architecture diagram, event contract, threat model, RDS schema migrations, network/credential plan, CI pipeline, and skeleton. **Outputs:** ADR explaining the outbox + normal-message choice, resource inventory, and F1–F12 test plan.

**Gate:** contracts reviewed, no hardcoded credentials, Normal topic and consumer group ready, unique keys and indexes complete.

### Milestone 2 — API + Local Transaction

**Activities:** implement `POST/GET`, idempotency key/hash, and atomic order/outbox. Run F1, F2, F6, F7 under light load. **Outputs:** API demo and DB snapshots/reports showing one order + one event.

**Gate:** zero committed orders without outbox; same-key retries create no duplicates; conflicts return exact error codes.

### Milestone 3 — Relay + Consumer

**Activities:** claim/lease/retry/mark, RocketMQ gRPC normal messages, `PushConsumer`, processed ledger, unique shipment. Run F3, F4, F5, F8, F11. **Outputs:** message traces, logs, and reports proving duplicate business count = 0.

**Gate:** restarts, broker outages, and lost ACKs neither drop logical orders nor create duplicate shipments.

### Milestone 4 — Operations and Acceptance

**Activities:** deploy to ACK/ECS staging, configure ARMS/SLS/CloudMonitor, run F9/F10/F12, load test 10–120 events/s, DLQ and replay, R1–R5 runbooks, backup/DR tabletop, and cost report.

**Gate:** lab SLOs met or findings/known limitations documented; recovery runbooks backed by evidence; cleanup plan and owners confirmed.

## 27. Required Deliverables and Grading Rubric

### 27.1. Artifacts

| Artifact | Minimum Requirement |
| --- | --- |
| **Architecture & ADR** | Diagrams, transaction boundaries, rationale for outbox/normal messages, duplicate sources |
| **Application code** | Order REST API, outbox relay, fulfillment consumer, auth/validation |
| **Migrations** | RDS MySQL DDL + indexes/unique constraints and schema evolution plan |
| **Event contract** | JSON envelope, versioning, IDs, backward compatibility |
| **Test report** | F1–F12 with `PASS/FAIL/INCONCLUSIVE`, test data, timestamps, proof |
| **Observability** | Outbox/lag/retry/DLQ/shipment metrics, structured logs/traces, alerts |
| **Deploy** | ACK/ECS staging manifests/IaC, secret handling, image digests, rollback |
| **Operations** | R1–R5 runbooks, DLQ replay, cleanup/DR, incident ownership |
| **FinOps** | Resource inventory, load assumptions, pricing sources, cost/valid order, budgets |
| **Demo/video/README** | Reproduction steps, version info, test environment, limitations |

### 27.2. 100-Point Rubric

| Category | Points | Requirements |
| --- | ---: | --- |
| Architecture + event contract | 10 | Transaction boundaries, producer/consumer roles, envelope/versioning |
| RDS schema and HTTP idempotency | 15 | Unique keys, atomic order/outbox, 409 conflict, tests |
| Relay reliability/concurrency | 20 | Lease/fencing, retries, unknown outcomes, safe restarts |
| Consumer idempotency | 20 | DB transaction + ACK after commit, duplicate prevention |
| Fault injection and test evidence | 15 | F1–F12 prioritizing F2/F4/F5; report with measured proof |
| Observability + runbooks | 10 | Backlog/lag age, DB health, DLQ/replay/alerts |
| Security + deployment + cost | 10 | Private network, secrets, resource limits, billing/cleanup |
| **Total** | **100** | |

**Non-negotiable reliability rules:** regardless of total score, the submission **fails reliability** if confirmed orders lack outbox entries, consumers ACK before DB commit causing data loss, or dangerous duplicate side effects occur in required scenarios. Only report "end-to-end on Alibaba Cloud" if actually executed on those cloud resources; label local demos honestly as local.

### 27.3. Sample Acceptance Report

```yaml
# Illustrative data, NOT actual measured results.
project: order-platform-outbox
module: CLOUD_PROVIDERS_ALIBABA
environment: staging
runtime: ACK
db: RDS-MySQL
broker: ApsaraMQ-RocketMQ-5x
sdk_protocol: grpc
git_sha: "<approved-commit>"
image_digest: "<approved-sha256>"
test_data: "synthetic-only"
scenarios:
  F1_atomic_rollback: NOT_RUN
  F2_commit_then_api_crash: NOT_RUN
  F3_broker_unavailable: NOT_RUN
  F4_broker_ack_then_relay_crash: NOT_RUN
  F5_db_commit_then_consumer_ack_lost: NOT_RUN
  F6_concurrent_idempotency_key: NOT_RUN
  F7_key_payload_conflict: NOT_RUN
  F8_two_events_same_order: NOT_RUN
  F9_poison_and_DLQ: NOT_RUN
  F10_ack_restart: NOT_RUN
  F11_lease_expiry: NOT_RUN
  F12_rds_slow: NOT_RUN
measured:
  valid_orders: null
  accepted_without_outbox: null
  duplicate_shipments: null
  max_outbox_pending_age_seconds: null
  max_rocketmq_lag_age_seconds: null
  recovery_seconds: null
status: "DRAFT - MUST REPLACE WITH ACTUAL EVIDENCE"
approvers: [backend-owner, database-owner, sre]
```

Change `NOT_RUN` to `PASS` only with matching logs, SQL queries, and test reports. Never assume **"0 duplicates"** without sufficient event volume, concurrency, and fault injection.

## 28. Project Defense Questions

1. Why doesn't the API publish to RocketMQ directly after committing?
2. An order is saved but the relay crashes: what proves the event will not be lost?
3. The broker receives the message, but the relay fails before marking `PUBLISHED`: why can't you guarantee only a single physical message?
4. How do `eventId` and `messageId` differ, and which ID is used for idempotency?
5. If the same `Idempotency-Key` arrives with a different payload, how must the API respond?
6. Why are unique constraints needed on both `processed_events` and `shipments.order_id`?
7. When the consumer commits a shipment and the broker ACK fails, what happens upon redelivery?
8. An email was sent before the worker crashed prior to committing the ledger: why isn't the outbox/DB transaction enough for exactly-once email?
9. Two relays claim a row as the first worker's lease expires: what prevents dropping the message, and what causes the duplicate?
10. Why shouldn't `SELECT ... FOR UPDATE` locks be held across RocketMQ network calls?
11. How does a normal topic differ from an ordered topic, and when is `MessageGroup` needed?
12. Under what circumstances can an additive V2 event field break a V1 consumer?
13. How do you measure end-to-end latency if the consumer only sees the message upon broker delivery?
14. Why does `outbox pending count = 0` not prove every order was fulfilled?
15. If DLQ retention is disabled by default, what happens once the retry limit is exceeded?
16. When backlogs grow, should you scale the relay or the consumer? Which metrics guide that choice?
17. Can you achieve zero RPO if RDS undergoes PITR to an earlier point while the broker still retains newer messages?
18. What data is needed to calculate cost per 1,000 **valid completed orders**?
19. Why shouldn't an in-memory variable in each Pod be used to deduplicate HTTP requests?
20. What details must appear in the report to distinguish staging, local, and production demos?

## 29. Official Implementation References

- [Alibaba Cloud RocketMQ 5.x — Version guide, gRPC vs Remoting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10): selecting `rocketmq-client-java` and matching starters.
- [RocketMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages): message types, topics, gRPC producer/consumer examples.
- [RocketMQ 5.x — Java SDK samples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code): links to producer/`PushConsumer`/`SimpleConsumer` samples.
- [RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types): ACK semantics, SDK-managed retries, and invisible duration.
- [RocketMQ 5.x — Message sending retry/throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling): send errors/unknown outcomes and quotas.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries): retry state machine, group policies, max retries.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): default retention, DLQ topics, and replay principles.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces): send/consume attempts, outcomes, and tracing IDs.
- [RocketMQ 5.x — Observability](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/observability/): metrics, traces, and logs.
- [RocketMQ 5.x — Best practices for SLA](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla): producer retries, consumer idempotency, and message retention.
- [ApsaraDB RDS for MySQL — Documentation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/): databases, connections, backups, and performance.
- [ACK — Documentation](https://www.alibabacloud.com/help/en/ack/): deployments, node pools, security, and networking.
- [CloudMonitor — Overview](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor): alarms and product metrics.
- [ARMS — Product overview](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms): Java tracing/monitoring and observability.
- [Simple Log Service — Documentation](https://www.alibabacloud.com/help/en/sls/): structured logs, retention, and analysis.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): local transactions and propagation.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables/config and secrets.
- [MySQL 8.0 — InnoDB Locking Reads](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html): `FOR UPDATE SKIP LOCKED` and concurrency caveats.
- [Testcontainers — MySQL module](https://java.testcontainers.org/modules/databases/mysql/): local database integration testing.

*This capstone guide belongs to the `CLOUD_PROVIDERS_ALIBABA` module and references Alibaba Cloud and library documentation as of **2026-11-29**. Java/YAML/SQL snippets are examples with noted limitations and do not replace a built and tested application repository; in real projects, pin SDK versions, secure credentials, and verify regions/editions/billing. This step covers learning-material authoring; academic content QA and live system deployment are separate steps.*
