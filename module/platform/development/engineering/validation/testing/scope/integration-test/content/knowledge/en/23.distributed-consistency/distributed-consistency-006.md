# Handling Partial Success Across Multiple Services

## Learning Objectives

A customer clicks **Place Order**. The Order Service persists the order, the Inventory Service reserves stock, and then the Payment Service times out. The hardest question is not “did the request fail?” but: **was the customer charged or not, should the reserved stock be released immediately, what status must be shown, and how will the system recover?**

This is **partial success** in a distributed system. Every service has its own transactions and availability; a committed step does not roll back automatically when a later step fails. HTTP statuses, message broker acknowledgments, and database states each describe different facts. If integration tests only check `201 Created` or verify mock calls, the riskiest failure modes remain unproven.

This lesson belongs to the **Distributed Consistency** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. It helps you design integration tests for real interactions across APIs, services, databases, messaging, and external dependencies. Examples use **JUnit 5, Spring TestContext, Spring Boot, PostgreSQL Testcontainers, Kafka Testcontainers, WireMock, fixtures, transactions, and data isolation** to build a reliable CI test suite.

After this lesson, you will be able to:

- Distinguish **full success**, **full failure**, **partial success**, and **unknown outcome** of a distributed operation.
- Identify commit/ack boundaries, compensatable steps, and irreversible steps.
- Design Sagas via orchestration or choreography, state machines, and **business invariants** instead of assuming a global transaction.
- Combine **transactional outbox, inbox/deduplication, idempotency keys, retries, deadlines, reconciliation, and compensation**.
- Write integration tests verifying final states, side effects, and recovery paths across real HTTP, PostgreSQL, and brokers.
- Prove there are no double charges, orphaned reservations, false success events, or cross-tenant data leaks after retries/replays.

## 1. What Does “Partial Success” Mean Precisely?

Let us split order placement into three steps:

1. `OrderService` creates the order in PostgreSQL.
2. `InventoryService` reserves inventory for the order.
3. `PaymentService` collects payment.

Assume each service owns a separate database and external service calls use HTTP, not participating in `OrderService`'s transaction.

| Status | Order DB | Inventory | Payment | Conclusion |
| --- | --- | --- | --- | --- |
| Complete | Written | Stock reserved | Payment collected | Safe to proceed to order completion |
| Early failure | Order pending or cancelled | Not reserved | Not charged | Safe to mark unable to proceed |
| **Partial success** | Written | **Reserved** | **Declined** | Must release stock or act per policy |
| **Unknown outcome** | Written | Reserved | **Timeout** | Must not assume payment failed |
| Partial compensation | Order half-cancelled | Release stock failed | Payment confirmed failed | Needs compensation retry/investigation |
| Paid before downstream incident | Order needs cancellation | Reserved | **Charged**, shipping step failed | Needs refund/void + release per contract |

**Unknown outcome differs from failure.** A timeout only says the client did not receive a reliable reply within the deadline; it does not prove the remote server never processed the request. The provider may have charged the card before the response dropped.

A sound integration test preserves this distinction rather than mapping every timeout to `FAILED` and firing premature `refund` or `release` calls.

## 2. Diagram of a Distributed Workflow

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order API / Orchestrator
    participant DB as Order PostgreSQL + Outbox
    participant K as Kafka
    participant I as Inventory Service
    participant P as Payment Service
    U->>O: POST /orders (Idempotency-Key)
    O->>DB: BEGIN, create saga + ReserveInventory command
    DB-->>O: COMMIT
    O-->>U: 202 Accepted, workflowId
    DB->>K: Outbox relay publishes ReserveInventory
    K->>I: Deliver command
    I-->>K: InventoryReserved result
    K->>O: Consume result
    O->>DB: Update saga + ChargePayment command
    DB-->>O: COMMIT
    DB->>K: Outbox relay publishes ChargePayment
    K->>P: Deliver command
    alt Payment succeeds
        P-->>K: PaymentSucceeded
        K->>O: Consume result
        O->>DB: COMMIT COMPLETED
    else Payment definitively declined
        P-->>K: PaymentDeclined
        K->>O: Consume result
        O->>DB: COMMIT COMPENSATING + ReleaseInventory
    else Timeout / lost response
        O->>DB: Record PAYMENT_OUTCOME_UNKNOWN
        Note over O,P: Query status by operationId before compensating
    end
~~~

The diagram combines message commands/events with an HTTP operation that can time out. In real systems, choose the protocol per edge: Kafka commands + results, or HTTP adapters with outbox jobs. **What tests must verify stays constant:** receiving one reply is insufficient to deduce commits or side effects across the remaining components.

### Each Boundary Has Its Own Guarantee

| Boundary | What “success” proves | What it does not prove |
| --- | --- | --- |
| HTTP client → Order API | API accepted/completed part of the request contract | Saga completed or stock/payment settled |
| Order DB commit | Order state and outbox are durably persisted together | Broker received the command |
| Producer → Kafka ack | Broker accepted record per config | Consumer processed business logic |
| Consumer → Inventory | Reservation confirmed | Payment will succeed |
| HTTP call to Payment times out | No reliable final result | Cannot conclude “card was not charged” |
| Compensation returns success | One compensation step finished per contract | All other compensation steps finished |
| Consumer commits offset | Group recorded Kafka progress | An external HTTP side effect was automatically undone |

**No single Spring `@Transactional` rollback covers all of these boundaries.**

## 3. Local Transactions, Distributed Transactions, and Sagas

### 3.1. ACID Applies Only Within the Managed Resource

A `@Transactional` on a Java service normally manages a database transaction tied to its transaction manager. It ensures two SQL statements in the same database commit or roll back together. It **does not manage**:

- Inventory Service's transaction in another database.
- The Payment provider's transaction.
- Message brokers or outbound emails.
- Object storage, already-sent HTTP responses, or other consumer threads.
- Records already committed by a `REQUIRES_NEW` transaction.

Once an external HTTP request executes a side effect, throwing an exception in the caller **does not roll back that remote side effect**.

### 3.2. 2PC/XA Is Not the Default Solution

Two-phase commit / XA can coordinate participating resource managers supporting distributed transactions, yet it adds coupling, complexity, operational overhead, and blocking risks under failure. Most payment providers, external HTTP APIs, and SaaS systems do not participate in XA with your database.

Sagas offer a practical alternative: a chain of **local transactions** paired with **forward recovery** or **compensating actions** when a step fails. Sagas do not promise the isolation or atomic rollback of a global ACID transaction.

### 3.3. Compensation Is Not Rollback

Examples:

- `reserveInventory(orderId)` → `releaseInventory(orderId)`.
- `authorizePayment(operationId)` → `voidAuthorization(operationId)`.
- `capturePayment(operationId)` → `refundPayment(operationId)`.

A `refund` is **a new transaction**, not erasing the charge from history; it may carry fees, delays, pending states, or provider rejections. A sent email cannot be “unsent.” Shipped goods cannot be physically reversed by flipping a flag.

| Step | Compensatable? | Key considerations |
| --- | --- | --- |
| Reserve stock before dispatch | Usually yes | Release must be idempotent, keyed by `reservationId` |
| Card authorization | Can be voided | Time limits, provider policies |
| Payment capture/charge | Usually refunded, not rolled back | Refund has its own workflow and outcome |
| Send email | Not reliably recallable | Can send a corrective notice |
| Hand off to shipping carrier | Cancellable before pickup | After pickup requires return/reverse logistics |
| Write event to Kafka | Cannot delete consumed records | Emit compensating event or new version |

Tests must follow the **real semantics of compensation**, not merely assert that a `cancel()` method was invoked.

## 4. Two Saga Styles: Orchestration and Choreography

### Orchestration: Centralized Coordination

A **Saga Orchestrator** persists a state machine and decides the next command:

~~~mermaid
flowchart TD
    S["OrderSaga Orchestrator"] -->|ReserveInventory| I["Inventory"]
    I -->|Reserved / Rejected| S
    S -->|ChargePayment| P["Payment"]
    P -->|Succeeded / Declined / Unknown| S
    S -->|ReleaseInventory when needed| I
    S -->|Update state + outbox| D["Order DB"]
~~~

Pros: decision flow is easy to inspect; transitions and deadlines are managed centrally; well suited for workflows with complex compensation branches.

Cons: the orchestrator can grow complex, requiring high availability, scaling, and care not to become a synchronous bottleneck across services.

### Choreography: Services React via Events

~~~mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory Service"]
    I --> IR["InventoryReserved"]
    IR --> P["Payment Service"]
    P --> PS["PaymentSucceeded/Declined"]
    PS --> S["Order Service"]
    PS --> C["Inventory release handler when needed"]
~~~

Pros: less central coordination; fits event-driven decomposition.

Cons: business flow can be harder to trace in code; multiple consumers must agree on compensation, idempotency, and versioning; risk of **event loops** or duplicate side effects.

**Integration testing differs:** orchestrator tests focus on state transitions and command outboxes; choreography tests must verify event routing, causal correlation, and that no consumer triggers infinite loops. Either way, a workflow needs **durable state and a single source for tracing**.

## 5. Define Business Invariants Before Designing Tests

Strong integration tests begin with **invariants**, not `verify(mock)` statements.

Example order-placement invariants:

1. A valid `Idempotency-Key` from the same caller/tenant with the same payload never creates two orders.
2. Never mark `COMPLETED` unless Inventory confirmed the reservation **and** Payment confirmed success.
3. Never emit an `OrderCompleted` success event before the business decision is committed.
4. When Payment definitively declines, the workflow must reach `COMPENSATING` and then `CANCELLED` once Inventory release is confirmed.
5. A Payment timeout must not immediately emit `PaymentDeclined`; it must record `PAYMENT_OUTCOME_UNKNOWN` and trigger reconciliation.
6. Duplicate `InventoryReserved`, `PaymentSucceeded`, or retried commands must never cause double charges or double releases.
7. When compensation fails, state must stay `COMPENSATION_FAILED`/`COMPENSATING` with retries/alerts, never flipping falsely to `CANCELLED`.
8. Every transition must bind the exact `workflowId`, `tenantId`, and `operationId` without mutating another workflow.
9. Once a workflow is terminal, duplicate or out-of-order events must never “revert” state.
10. To clients, `202 Accepted` means **request accepted**, not workflow completed.

### Distinguishing Types of Status

| Status category | Examples | Scope |
| --- | --- | --- |
| HTTP status | `202 Accepted`, `409 Conflict`, `503 Service Unavailable` | Single request/response |
| Local DB state | `RESERVE_PENDING`, `CHARGE_UNKNOWN` | Durable workflow/aggregate |
| Message status | Published, delivered, retried, DLT | Broker/consumer processing |
| Remote operation status | `AUTHORIZED`, `CAPTURED`, `DECLINED` | Resource at an external service |
| Business outcome | `COMPLETED`, `CANCELLED`, `MANUAL_REVIEW` | Final user-facing contract |

Never turn “HTTP 200 from one downstream call” into “order is completed” when additional steps remain—especially when the downstream itself only returned `202` or pending.

## 6. Explicit State Machine Design

A minimal example has these states:

- `RESERVE_PENDING`: stock reservation needed; success not yet established.
- `INVENTORY_RESERVED`: Inventory confirmed the hold.
- `CHARGE_PENDING`: charge command emitted.
- `PAYMENT_OUTCOME_UNKNOWN`: unknown whether payment processed.
- `COMPENSATING`: inventory release or payment refund/void required based on prior steps.
- `COMPENSATION_FAILED`: compensation step failing; needs retry/alert.
- `COMPLETED`: all success conditions confirmed.
- `CANCELLED`: failure outcome confirmed and compensation completed.
- `MANUAL_REVIEW`: unable to determine or recover automatically within policy deadline.

~~~mermaid
stateDiagram-v2
    [*] --> RESERVE_PENDING
    RESERVE_PENDING --> INVENTORY_RESERVED: ReserveSucceeded
    RESERVE_PENDING --> CANCELLED: ReserveRejected
    INVENTORY_RESERVED --> CHARGE_PENDING: IssueCharge
    CHARGE_PENDING --> COMPLETED: ChargeSucceeded
    CHARGE_PENDING --> COMPENSATING: ChargeDeclined
    CHARGE_PENDING --> PAYMENT_OUTCOME_UNKNOWN: Timeout / no trusted outcome
    PAYMENT_OUTCOME_UNKNOWN --> COMPLETED: Reconciled succeeded
    PAYMENT_OUTCOME_UNKNOWN --> COMPENSATING: Reconciled declined / not charged
    PAYMENT_OUTCOME_UNKNOWN --> MANUAL_REVIEW: Cannot reconcile within policy
    COMPENSATING --> CANCELLED: Release/refund confirmed
    COMPENSATING --> COMPENSATION_FAILED: Compensation failed
    COMPENSATION_FAILED --> COMPENSATING: Retry scheduled
    COMPENSATION_FAILED --> MANUAL_REVIEW: Retry budget exhausted
    COMPLETED --> [*]
    CANCELLED --> [*]
    MANUAL_REVIEW --> [*]
~~~

A state transition is valid only when:

- Event source and `workflowId` are valid.
- Current state permits the transition.
- Event was not already processed, or duplicates are safely ignored.
- Updating state and emitting the next command/event happen in the proper transaction.
- None of the business invariants in section 5 are violated.

### Key Transition Table

| Current | Input | Next | Next side effect |
| --- | --- | --- | --- |
| `RESERVE_PENDING` | `InventoryReserved` | `CHARGE_PENDING` | Outbox `ChargePayment` |
| `RESERVE_PENDING` | `InventoryRejected` | `CANCELLED` | Outbox `OrderCancelled` if specified |
| `CHARGE_PENDING` | `PaymentSucceeded` | `COMPLETED` | Outbox `OrderCompleted` |
| `CHARGE_PENDING` | `PaymentDeclined` | `COMPENSATING` | Outbox `ReleaseInventory` |
| `CHARGE_PENDING` | Payment timeout | `PAYMENT_OUTCOME_UNKNOWN` | Schedule/query payment status |
| `PAYMENT_OUTCOME_UNKNOWN` | Remote confirms succeeded | `COMPLETED` | Do not release inventory |
| `PAYMENT_OUTCOME_UNKNOWN` | Remote confirms declined/not charged | `COMPENSATING` | Release inventory |
| `COMPENSATING` | `InventoryReleased` and all compensations done | `CANCELLED` | No active reservation remains |
| `COMPENSATING` | Release HTTP 503/timeout | `COMPENSATION_FAILED` or keep pending | Retry with same release operation ID |
| `COMPLETED` | Duplicate `PaymentSucceeded` | Unchanged | Do not emit another `OrderCompleted` |

When both payment capture and shipping are involved, compensation needs **multiple steps** with per-step progress rather than a single boolean `compensated`.

## 7. Error Classification: Definite Failure vs. Unknown Outcome

One of the most dangerous mistakes is confusing “received no response” with “downstream did nothing.”

| Situation | Is remote outcome known? | Safe action |
| --- | --- | --- |
| Inventory returns `409 OUT_OF_STOCK` per contract | Yes, reservation rejected | Cancel or return rejection outcome |
| Payment returns well-defined business error `DECLINED` | Yes, not charged | Begin releasing inventory |
| Payment returns `200 CAPTURED` with valid `operationId` | Yes, charged | Advance to next step |
| Payment times out after request was sent | **No** | Reconcile by `operationId`/idempotency key |
| Connection failed before send—certain never sent? | Possibly, yet depends on client/retries/proxies | Follow policy; do not guess without evidence |
| HTTP 503 from reverse proxy after remote processed | Outcome may be uncertain | Reconcile or inquire status |
| Payment returns `202 PROCESSING` | No final outcome yet | Wait for callback / status polling |
| Partner returns malformed success body or lacks transaction ID | Outcome untrusted | Record unknown, query status |

**Golden rule:** if an operation may already have executed a side effect, a timeout or HTTP 5xx **is never permission to submit a new operation under a new key**. Retry with the exact same idempotency key when contractually supported by the provider, or use status lookup/reconciliation.

### Why Not Release Immediately on Payment Timeout?

Suppose the provider already charged the card before the response timed out. If the service immediately releases inventory, the customer is charged with no stock held. If it later retries charging under a new key, the customer can be charged twice. The `PAYMENT_OUTCOME_UNKNOWN` state prevents taking irreversible compensation prematurely.

If a provider supports neither lookup nor idempotency, the workflow may require `MANUAL_REVIEW`; never mark it `CANCELLED` just to keep the UI “clean.”

## 8. Idempotency Keys: Preventing Duplicate Commands and Client Retries

Multiple IDs serve distinct purposes:

| Identifier | Example | Purpose |
| --- | --- | --- |
| `requestId`/`Idempotency-Key` | `checkout-tenant-a-9f...` | One business request submitted/retried by a client |
| `workflowId` | UUID | One durable Saga instance |
| `orderId` | UUID | Business aggregate/resource |
| `commandId` | Stable UUID per command | Deduplicates command emission from outbox |
| `operationId` | `charge-{workflowId}` | Stable key for remote payment/reserve/refund calls |
| `eventId` | UUID | Deduplicates an event redelivered by broker |
| `correlationId`/`traceId` | trace identifier | Tracing; **never** replaces unique business identity |

### Key Invariants

- Client retries with the same idempotency key **and same payload** → return the same `workflowId`/outcome without starting a second Saga.
- Same key with a different payload → controlled rejection (e.g., `409 IdempotencyConflict`), never silent reuse.
- Retrying the same command preserves **`operationId`** per provider contract; never issue a fresh transaction ID per attempt.
- One `eventId` represents one event content; if a producer reuses an `eventId` for a different payload, detect protocol corruption.
- Scope keys by tenant/caller and operation type to avoid cross-tenant collisions or data leaks.
- Dedup markers need appropriate TTL/retention: purging too early allows duplicates on delayed replays.

### Example HTTP Request

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: checkout-4c82fb
Content-Type: application/json

{
  "sku": "SKU-101",
  "quantity": 1,
  "amount": "149.90"
}
~~~

Initial response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/order-workflows/84e0caa8-1c54-4a64-8ee1-40a30bdce816
Content-Type: application/json

{
  "workflowId": "84e0caa8-1c54-4a64-8ee1-40a30bdce816",
  "status": "RESERVE_PENDING"
}
~~~

**202 only confirms the system accepted asynchronous processing**, not that stock is reserved or payment succeeded. The API can expose `GET /api/order-workflows/{workflowId}` for client polling or use webhooks/subscriptions per contract.

## 9. Transactional Outbox and Inbox: Bridging Two Commit Worlds

### 9.1. The Dual-Write Problem

Anti-pattern:

~~~java
@Transactional
public void createOrder(Command command) {
    orderRepository.save(new OrderEntity(...));
    kafkaTemplate.send("order-events", someEvent);
}
~~~

DB and Kafka do not automatically share a single transaction. The broker can receive the event before the DB commits and rolls back; or the DB commits yet a crash prevents the producer from sending.

**Transactional outbox** writes the order/state and outgoing message in **the same DB transaction**; a relay publishes after commit.

~~~mermaid
flowchart LR
    A["Local @Transactional"] --> B["UPDATE saga state"]
    A --> C["INSERT outbox command"]
    B --> D["PostgreSQL COMMIT"]
    C --> D
    D --> E["Outbox relay"]
    E --> F["Kafka broker"]
    F --> G["Consumer/inbox"]
    G --> H["External service / DB"]
~~~

The relay can crash after Kafka ack and before marking `published_at`, causing redelivery. Outbox reduces message loss; it **does not automatically guarantee end-to-end exactly-once**.

### 9.2. Consumer Inbox / Deduplication

The consumer writes a `processed_messages` marker and the business transition inside the same transaction. If Kafka redelivers a record after a crash prior to offset commit, the marker prevents applying the transition twice.

| Crash window | With proper outbox/inbox | Without them |
| --- | --- | --- |
| DB commits order, producer hasn't sent | Outbox relay sends later | Lost event |
| Kafka acked, relay hasn't marked published | Can resend same `commandId` | Uncontrolled duplicate command |
| Consumer DB committed, Kafka offset uncommitted | Redelivery sees inbox marker | Repeated side effect |
| Consumer writes marker before business SQL yet DB fails | Both marker and state roll back if same tx | Orphan marker causes lost processing |
| Compensation ran yet response lost | Stable `operationId` + safe reconcile/retry | Double release/refund |

The inbox must scope by `consumerName + eventId`, because distinct consumers may need to process the same event independently.

## 10. PostgreSQL Schema for Sagas and Outbox

Minimal PostgreSQL migration example:

~~~sql
CREATE TABLE order_sagas (
    workflow_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    tenant_id VARCHAR(80) NOT NULL,
    principal_sub VARCHAR(120) NOT NULL,
    request_key VARCHAR(160) NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    status VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    inventory_reservation_id VARCHAR(120),
    payment_operation_id VARCHAR(120),
    last_error_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_saga_request
        UNIQUE (tenant_id, principal_sub, request_key)
);

CREATE TABLE saga_outbox (
    message_id UUID PRIMARY KEY,
    workflow_id UUID NOT NULL REFERENCES order_sagas(workflow_id),
    message_type VARCHAR(80) NOT NULL,
    aggregate_key VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    CONSTRAINT uq_saga_command_type
        UNIQUE (workflow_id, message_type)
);

CREATE INDEX idx_saga_outbox_pending
    ON saga_outbox(created_at, message_id)
    WHERE published_at IS NULL;

CREATE TABLE saga_inbox (
    consumer_name VARCHAR(80) NOT NULL,
    message_id UUID NOT NULL,
    workflow_id UUID NOT NULL,
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE external_operations (
    operation_id VARCHAR(160) PRIMARY KEY,
    workflow_id UUID NOT NULL REFERENCES order_sagas(workflow_id),
    operation_type VARCHAR(40) NOT NULL,
    remote_reference VARCHAR(160),
    remote_status VARCHAR(40) NOT NULL,
    last_checked_at TIMESTAMPTZ
);
~~~

### Design Rationale

- `uq_saga_request` blocks races between two HTTP requests sharing an idempotency key; always compare `payload_hash` and never return the prior workflow for a different payload.
- `version` enforces optimistic concurrency / compare-and-swap when concurrent consumers update the same Saga.
- `saga_outbox` holds outgoing messages so local state + command commit atomically.
- `UNIQUE(workflow_id, message_type)` in **this example** assumes each command type is emitted once per workflow, with retries reusing that command/message ID. Complex Sagas repeating the same operation type should key by business step ID or command sequence (`workflow_id, step_id, command_type`) so valid commands are not blocked.
- `saga_inbox` blocks duplicate events; markers must commit alongside transitions.
- `external_operations` reconciles external requests using stable operation IDs.

**Testing note:** inspect the physical schema after migrations in PostgreSQL Testcontainers; never rely on Hibernate `ddl-auto=update` to mask broken migrations. Production Sagas also require workload-appropriate indexes, retention, cleanup, and partitioning.

## 11. Versioned Event/Command Envelope

Use an explicit message envelope:

~~~json
{
  "messageId": "38e19616-4fee-4b43-b647-c09aab747983",
  "workflowId": "84e0caa8-1c54-4a64-8ee1-40a30bdce816",
  "orderId": "10ed6701-dda3-4996-b723-7e30a075fc2b",
  "tenantId": "tenant-a",
  "messageType": "payment.charge.requested",
  "schemaVersion": 1,
  "stepId": "charge-1",
  "operationId": "charge-84e0caa8",
  "occurredAt": "2026-06-01T08:30:00Z",
  "payload": {
    "amount": "149.90",
    "currency": "USD"
  }
}
~~~

### Message Contract Checks

- Every message carries `messageId`, `workflowId`, `tenantId`, and `schemaVersion`.
- `operationId` stays stable across retries/redrives rather than regenerating after a timeout.
- Kafka key is `workflowId` or `orderId` when per-aggregate ordering is desired.
- Messages are versioned; consumers reject/route unsupported versions per policy.
- Monetary values use `BigDecimal`/explicit decimal strings rather than `double` precision errors.
- Timestamps are UTC instants; never use host clocks to establish ordering across multiple producers.
- Correlation/tracing headers are separate from business identity and never grant tenant access.

Never serialize JPA entities directly into event contracts. Entities can leak lazy associations, sensitive columns, and migration-coupled schemas.

## 12. Transitions and Outbox Must Be Atomic and Race-Guarded

A service updating a Saga in **one database** can combine Spring `@Transactional` and SQL compare-and-swap:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SagaTransitionStore {
    private final JdbcTemplate jdbc;

    SagaTransitionStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean markInventoryReservedAndQueueCharge(
            UUID workflowId, long expectedVersion,
            UUID resultMessageId,
            UUID chargeCommandId,
            String chargeCommandJson) {

        // Inbox marker + business transition in the same DB transaction.
        int fresh = jdbc.update("""
            INSERT INTO saga_inbox
                (consumer_name, message_id, workflow_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, message_id) DO NOTHING
            """, "order-saga", resultMessageId, workflowId);

        if (fresh == 0) {
            return false; // Redelivery of the same result event, already handled.
        }

        int updated = jdbc.update("""
            UPDATE order_sagas
               SET status = 'CHARGE_PENDING',
                   version = version + 1,
                   updated_at = NOW()
             WHERE workflow_id = ?
               AND status = 'RESERVE_PENDING'
               AND version = ?
            """, workflowId, expectedVersion);

        if (updated != 1) {
            // Must roll back the inbox marker when transition is invalid.
            throw new IllegalStateException(
                "Concurrent or invalid Saga transition");
        }

        jdbc.update("""
            INSERT INTO saga_outbox
                (message_id, workflow_id, message_type,
                 aggregate_key, payload)
            VALUES (?, ?, 'payment.charge.requested', ?,
                    CAST(? AS jsonb))
            """,
            chargeCommandId, workflowId,
            workflowId.toString(), chargeCommandJson);

        return true;
    }
}
~~~

**Assumptions:** the method is invoked via a Spring bean proxy with a PostgreSQL transaction manager; JSON is already serialized/validated before calling; `expectedVersion` came from a valid state read. This **illustrates a single transition**, not a full state machine. Real systems must also store `reservationId`/`operationId` and enforce tenant, event signature/source, and status dependency checks per policy.

Crucially, marker, state update, and outbox share **the same transaction**. If the update fails due to an out-of-order event or concurrent worker, throwing a runtime exception rolls back the inbox insert too; the consumer can retry/re-read fresh state and safely ignore truly stale events. Never leave the inbox marked processed while the outbox command was not created.

### Why `synchronized` Alone Fails

Java's `synchronized` does not coordinate across multiple application instances/pods or listener groups. Database optimistic locks/unique constraints, transactional state transitions, and idempotency control concurrency across processes.

## 13. Coordinating Partial-Success Compensation

When payment **definitively declines**, state moves to `COMPENSATING` and outbox emits `inventory.release.requested`. Inventory processes the command using the **stable `reservationId`/`operationId`** and replies `InventoryReleased` once released.

~~~mermaid
sequenceDiagram
    participant P as Payment result consumer
    participant D as Saga DB
    participant O as Outbox relay
    participant I as Inventory
    P->>D: Transaction: CHARGE_PENDING -> COMPENSATING + ReleaseInventory
    D-->>P: COMMIT
    O->>I: ReleaseInventory(operationId)
    alt Release succeeds
        I-->>P: InventoryReleased
        P->>D: Transaction: COMPENSATING -> CANCELLED
    else Release times out
        P->>D: Record COMPENSATION_FAILED / pending retry
        Note over I: May already be released; lookup/retry with same operation ID
    end
~~~

### Compensation Must Be Idempotent

Suppose Inventory released the stock yet the response dropped; the relay resends `ReleaseInventory`. Inventory must return an equivalent “already released” outcome for the same `operationId`/`reservationId` rather than double-incrementing available stock. If Inventory lacks idempotency, the orchestrator needs safe status lookup/reconciliation/compensation; deduplicating only on the Order side does not fully protect external side effects.

### Never Transition to `CANCELLED` Too Early

If payment was declined while inventory release keeps failing, Order must remain in `COMPENSATING` or `COMPENSATION_FAILED`. Issuing a release command **does not prove stock was released**.

When payment was captured before shipping failed, refund/void must be considered. You may need to execute **refund and release** in order while tracking each step separately. `CANCELLED` is valid only after final compensation conditions are confirmed, or the contract explicitly allows a controlled exception state.

## 14. Choosing Forward Recovery vs. Compensation

When a step fails, two common recovery paths exist:

- **Forward recovery:** continue toward the original goal via retries or reconciliation. For example, Inventory already reserved stock and Payment API temporarily returns `503`, so the system retries charging with the same stable operation ID.
- **Backward recovery / compensation:** execute offsetting actions for previously completed steps. For example, Payment definitively returns `DECLINED`, so release the reservation and mark the order cancelled.

There is no universal rule “on any error, compensate.” The choice depends on whether remote outcomes can be confirmed and the cost/risk of side effects.

| Observation | Forward recovery | Compensation | Intermediate state |
| --- | --- | --- | --- |
| Inventory returns transient `503` before reserve outcome known | Retry/lookup reservation by `operationId` | Do not release blindly | `RESERVE_PENDING` or `RESERVE_UNKNOWN` |
| Inventory confirms out of stock | No | No reservation to release | `CANCELLED` |
| Inventory reserved, Payment returns contractual `DECLINED` | Do not retry charge fruitlessly | Release inventory | `COMPENSATING` |
| Inventory reserved, Payment read timeout | Lookup/retry with same idempotency key | **Not yet**, may have charged | `PAYMENT_OUTCOME_UNKNOWN` |
| Payment captured, shipping allocation fails | Retry shipping if safe | Refund/void + release per policy | `SHIP_RETRY_PENDING` or `COMPENSATING` |
| Release inventory times out | Lookup/retry release with same `operationId` | Compensation still unconfirmed | `COMPENSATION_FAILED`/pending |
| Refund accepted by provider yet unsettled | Track refund to terminal state | Do not treat as refunded instantly | `REFUND_PENDING` |

### Policy Decisions Around Cost and Reversibility

Some side effects revert immediately; others only **create a counter-action**. When compensation involves money, inventory, or shipping, define precisely what counts as final success: provider accepted request, transaction settled, or funds returned? Public status must never outpace confirmed reality.

In delivery systems, **forward recovery** may be preferred when payment is captured and shipping hits a transient error. In time-bounded ticketing, expiration deadlines may require refunds. Tests must verify actual business policies rather than applying a Saga pattern mechanically.

## 15. Why `try/catch` Cannot Create a “Distributed Transaction”

Common anti-pattern:

~~~java
@Transactional
public void placeOrder(CreateOrder request) {
    repository.save(new OrderEntity(...));

    inventory.reserve(request);   // External HTTP
    payment.charge(request);      // External HTTP

    // If payment throws, we assume everything rolls back.
}
~~~

Suppose Inventory committed its reservation and Payment throws. Spring rolls back `OrderService`'s SQL, yet Inventory's reservation **still exists**. If Payment already charged before timing out, it is even worse because the local DB holds no workflow record.

Boundary-separated design:

1. HTTP handler validates input/idempotency and inserts `order_sagas` + outbox command in a short DB transaction.
2. Outbox relay publishes the command; a worker calls downstream **outside** any long DB transaction.
3. Worker persists **evidenced results** and emits a result outbox event or authenticated callback.
4. Orchestrator updates the Saga in a short DB transaction with transition guards.
5. On step failure, persist retry/compensation plans so the process can recover after crashes.
6. Status endpoints read persisted workflow state instead of relying on the original HTTP request thread staying alive.

An “in-memory only” Saga or `CompletableFuture` lacking durable state cannot survive restarts. Never tie critical business progress to an HTTP connection the client might close.

### Proper Boundary Worker Diagram

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["DB tx: create saga + outbox"]
    B --> C["202 + workflowId"]
    B --> D["Outbox relay"]
    D --> E["Kafka command"]
    E --> F["Command worker"]
    F --> G["HTTP call external service (outside long DB tx)"]
    G --> H["Persist remote result / callback"]
    H --> I["DB tx: transition + next outbox"]
    I --> J["Query final status / event notification"]
~~~

At steps 7–9, an HTTP callback must also verify origin, prevent replays, and map cleanly to the exact `operationId`/`workflowId`; otherwise spoofed callbacks could push a workflow into `COMPLETED`.

## 16. Payment Adapter: Accept Only Unambiguous Results

An HTTP adapter should distinguish at least three outcomes:

~~~java
enum ChargeDecision {
    SUCCEEDED, DECLINED, UNKNOWN
}

record ChargeRequest(
        String operationId,
        String amount,
        String currency
) {}

record ChargeResponse(
        String operationId,
        String state,
        String paymentReference
) {}

record ChargeOutcome(
        ChargeDecision decision,
        String paymentReference
) {}
~~~

Suppose the Payment Provider specifies:

- `POST /v1/charges` with header `Idempotency-Key` and body containing `operationId`, `amount`, and `currency`.
- `200` with `state=CAPTURED` and a `paymentReference` means **definitively captured**.
- `409` + `code=PAYMENT_DECLINED` means **definitively declined without charge** per contract.
- `202` with `state=PENDING` means accepted without a final outcome yet.
- Timeouts, HTTP `5xx`, malformed bodies, or unknown statuses are **unknown** and require reconciliation.

Configuring `RestClient` with finite timeouts (Spring Framework 6.1+):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class PaymentHttpConfiguration {

    @Bean("paymentRestClient")
    RestClient paymentRestClient(Environment env) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1000);
        factory.setReadTimeout(1500);

        return RestClient.builder()
                .baseUrl(env.getRequiredProperty(
                        "app.payments.base-url"))
                .requestFactory(factory)
                .build();
    }
}
~~~

Illustrative adapter:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

@Component
class PaymentGatewayClient {
    private final RestClient http;

    PaymentGatewayClient(
            @Qualifier("paymentRestClient") RestClient http) {
        this.http = http;
    }

    ChargeOutcome charge(UUID workflowId, BigDecimal amount) {
        String operationId = "charge-" + workflowId;

        try {
            ResponseEntity<ChargeResponse> response = http.post()
                .uri("/v1/charges")
                .header("Idempotency-Key", operationId)
                .contentType(MediaType.APPLICATION_JSON)
                .body(new ChargeRequest(
                    operationId, amount.toPlainString(), "USD"))
                .retrieve()
                .toEntity(ChargeResponse.class);

            ChargeResponse body = response.getBody();
            if (response.getStatusCode().value() == 200
                    && body != null
                    && operationId.equals(body.operationId())
                    && "CAPTURED".equals(body.state())
                    && body.paymentReference() != null
                    && !body.paymentReference().isBlank()) {
                return new ChargeOutcome(
                    ChargeDecision.SUCCEEDED,
                    body.paymentReference());
            }

            // E.g., 202 PENDING or malformed success body must
            // not be treated as confirmed capture.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 409
                    && confirmedDecline(ex.getResponseBodyAsString(),
                                        operationId)) {
                return new ChargeOutcome(
                    ChargeDecision.DECLINED, null);
            }
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (ResourceAccessException ex) {
            // Read/connect timeout or network failure:
            // never infer remote did not process request.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (RestClientException ex) {
            // E.g., 200 response with unparseable JSON.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);
        }
    }

    private boolean confirmedDecline(
            String rawBody, String operationId) {
        // Pseudocode contract validator: parse JSON with size cap,
        // verify status/code=PAYMENT_DECLINED and matching operationId.
        // Unparseable or missing evidence -> false.
        return PaymentErrorContract.isDefinitiveDecline(
                rawBody, operationId);
    }
}
~~~

`PaymentErrorContract` is a **hypothetical helper** to implement per partner schema (JSON parsing, body size cap, code, and `operationId` check), not a built-in Spring class. The sample illustrates mapping principles; production also needs response byte limits, redacted logging, authorization, and explicit `429`/`Retry-After` handling.

Crucially:

- `UNKNOWN` **is not** `DECLINED`. The orchestrator persists it and routes to reconciliation.
- Never retry with a **new** `operationId` after a timeout.
- If the provider does not support idempotency, never retry charging blindly just to convert UNKNOWN into success.
- Persist every outcome via guarded DB state transitions rather than holding it only in Java memory before returning HTTP.

### How to Test with WireMock

Stub `409` definitive declines, timeouts using a fixed delay exceeding read timeout, and HTTP `200` with a mismatched `operationId` to verify the adapter never falsely concludes success. Tests should verify the `Idempotency-Key` header stays stable across all calls for the workflow.

## 17. Reconciliation: Recovering When the Remote Outcome Is Unknown

After a timeout, check payment status using the stable operation ID:

~~~http
GET /v1/charges/by-operation/charge-84e0caa8 HTTP/1.1
Authorization: Bearer <service-credential>
Accept: application/json
~~~

The provider may return:

~~~json
{
  "operationId": "charge-84e0caa8",
  "state": "CAPTURED",
  "paymentReference": "pay_923a"
}
~~~

or `DECLINED`, `PENDING`, or `NOT_FOUND` per contract. **Never assume `NOT_FOUND` means “definitely never charged”** if the provider has eventual visibility or replication lag. Understand the provider's consistency window and lookup guarantees.

### Reconciliation Policy

| Lookup outcome | Action | Saga state |
| --- | --- | --- |
| `CAPTURED` + matching `operationId` | Store `paymentReference`, complete or advance step | `COMPLETED` / next step |
| Confirmed `DECLINED` | Trigger compensation | `COMPENSATING` |
| `NOT_FOUND` shortly after timeout | Wait/retry lookup within consistency window | `PAYMENT_OUTCOME_UNKNOWN` |
| `PENDING` | Poll/callback with deadline | `PAYMENT_OUTCOME_UNKNOWN` |
| Lookup `503`/timeout | Bounded lookup retry | `PAYMENT_OUTCOME_UNKNOWN` |
| Deadline exceeded, still unresolved | Emit alert, escalate to manual handling | `MANUAL_REVIEW` |

Some providers offer webhooks/callbacks. Webhooks must validate signatures, anti-replay timestamps, tenant/operation mapping, and event ID dedup. Callbacks can arrive **before** the HTTP response or multiple times; state transitions must prevent races and never let a stale callback revert a final state to pending.

### Deadlines Are Not Magic

When the business timeout expires, the workflow may enter `MANUAL_REVIEW` and stop issuing new charges, yet it must never fabricate an unverified claim about whether money was charged. Tests must verify states, alerts, and invariants—not just that a method returned when the timeout elapsed.

## 18. Kafka and Consumers: Offsets Are Not DB Transactions

Events such as `InventoryReserved` or `PaymentSucceeded` can be redelivered after broker rebalances or consumer restarts.

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant L as Result listener
    participant D as Saga PostgreSQL
    K->>L: PaymentSucceeded(eventId)
    L->>D: BEGIN, inbox insert, transition, outbox event
    D-->>L: COMMIT
    Note over L,K: Crash before offset commit: record may replay
    L-->>K: Commit offset
    K->>L: Redelivery if offset uncommitted
    L->>D: Inbox checks old eventId
    D-->>L: Duplicate, no additional side effect
~~~

### Spring Kafka Listener Sample

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;

@Component
class SagaResultListener {
    private final ObjectMapper json;
    private final SagaResultService results;

    SagaResultListener(
            ObjectMapper json, SagaResultService results) {
        this.json = json;
        this.results = results;
    }

    @KafkaListener(
        topics = "${app.saga.results-topic}",
        groupId = "${app.saga.group-id}"
    )
    void consume(String raw) {
        SagaResultEvent event;
        try {
            event = json.readValue(raw, SagaResultEvent.class);
        } catch (JsonProcessingException ex) {
            throw new InvalidSagaResultException(
                "Invalid Saga result event", ex);
        }

        results.apply(event); // Spring bean proxy + local DB tx.
    }
}
~~~

In this example, `SagaResultEvent`, `SagaResultService`, and `InvalidSagaResultException` are application types to implement. `results.apply` must perform signature/producer-identity checks, tenant checks, inbox dedup, version/state guards, and outbox writes inside the transaction. The Kafka container commits/acks per policy only when the listener succeeds.

**Never** leave `enable-auto-commit=true` when at-least-once with DB side effects is required. In Spring Kafka, verify ack mode, error handler, retry, and DLT behavior for your framework version.

### Retries and Dead-Lettering Must Not Lose Business State

An out-of-order event might be:

- A valid early event that needs to **wait for a prerequisite** before processing.
- A stale event arriving after a terminal state that must be ignored.
- An invalid/security-violating event needing DLT/quarantine.

Do not infinitely retry every `IllegalStateException`. Classify based on state machine, event version, and recoverability. When routing a record to the DLT, the Saga must still preserve status/alerts so it does not stall silently.

## 19. Distinguishing Failure Injection from Fault Simulation

Integration tests can induce failures in several ways, so state explicitly what was simulated:

| Goal | How fault is induced | Evidence confidence |
| --- | --- | --- |
| Inventory returns business rejection | WireMock `409` with contractual error code | Verifies HTTP adapter → Saga compensation |
| Payment definitively declines | WireMock response with matching code & `operationId` | Verifies definite-failure path |
| Payment read timeout | WireMock delay longer than client timeout | Verifies `UNKNOWN`, no premature failure |
| Payment API connection refused | Controlled socket/host close on test server | Verifies transport error handling |
| Payment charged yet response lost | WireMock/stateful fake stores operation + times out response | Verifies reconciliation/idempotency behavior |
| Kafka rejects/misses message | Stop broker/producer failure in isolated test | Verifies pending outbox + retries |
| Relay crashes after broker ack | Inject failure right before `markPublished` | Verifies duplicate publish + consumer dedup |
| Consumer crashes after DB commit | Failpoint before ack/offset | Verifies redelivery + inbox |
| Inventory release fails | WireMock `503`/timeout | Verifies `COMPENSATION_FAILED` + recovery |
| Two simultaneous callbacks | Concurrent Kafka publishes / test executor | Verifies CAS/version/unique constraints |
| Event tenant mismatch | Publish raw event with wrong tenant | Verifies rejection, no wrong-workflow mutation |
| Unsupported schema version | Fixture with another version | Verifies DLT/quarantine and no transition |
| Deadline elapsed | Injected clock or scheduler trigger | Verifies `MANUAL_REVIEW`, no infinite pending |

**Note:** WireMock returning HTTP 200 simulates payment only **under the assumption the real provider follows the modeled contract**; it does not prove the live payment provider behaves identically. For payment-critical flows, add sanctioned contract/sandbox integration and operational monitoring.

## 20. Setting Up Spring TestContext with PostgreSQL, Kafka, and WireMock

An illustrative full-context test configuration using Spring Boot 3.x, Java 17+, PostgreSQL and Kafka Testcontainers, and WireMock on dynamic HTTP ports.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPartialSuccessIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    static final WireMockServer inventory =
            new WireMockServer(options().dynamicPort());
    static final WireMockServer payment =
            new WireMockServer(options().dynamicPort());

    static {
        inventory.start();
        payment.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.inventory.base-url",
                inventory::baseUrl);
        registry.add("app.payments.base-url",
                payment::baseUrl);
        registry.add("app.saga.commands-topic",
                () -> "saga.commands.it");
        registry.add("app.saga.results-topic",
                () -> "saga.results.it");
        registry.add("app.saga.group-id",
                () -> "order-saga-it");
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @BeforeEach
    void clearPartnerStubs() {
        inventory.resetAll();
        payment.resetAll();
    }

    @AfterAll
    static void closePartners() {
        inventory.stop();
        payment.stop();
    }

    // Test methods below share this context.
}
~~~

**Run prerequisites:** requires Spring Boot JPA/JDBC/test, Spring Kafka, PostgreSQL driver, Testcontainers PostgreSQL/Kafka/JUnit, WireMock 3.x, Awaitility, and valid migrations for the tables. `@ServiceConnection` for PostgreSQL requires Boot 3.1+; namespace `org.testcontainers.kafka.KafkaContainer` and the Apache Kafka native image require a compatible Testcontainers version. Never blindly mix old/new Testcontainers APIs.

This is an **integration test skeleton**: the project must implement the controllers, orchestration workers, producers/consumers/relays, and business beans. The HTTP paths and payloads in the following examples are **illustrative contracts** chosen for this lesson, not assertions about an existing codebase.

### Lifecycle Management and Parallel Tests

- If a cached `ApplicationContext` holds HTTP clients pointing to static WireMock servers, those WireMock servers must outlive the cached context. Stopping servers while another test class reuses the context causes flakiness.
- Calling `resetAll()` on a shared WireMock instance is unsafe across parallel tests. Run classes sequentially or give each test its own server/namespace.
- Kafka topics/groups must belong to the test environment, never production groups; observer consumers must not share a group ID with the business listener.
- IDs/operation keys must be unique per test. Clean up **after async workflows settle**, or use isolated DBs/schemas/containers.
- Never run integration tests against shared production DBs or brokers. Never store real API keys/secrets in test source.

## 21. Test 1: Payment Declined and Inventory Released

Assume the business contract:

- `POST /v1/reservations` with an idempotency key returns `200` with `reservationId` when reserved.
- `POST /v1/charges` returns `409` + `PAYMENT_DECLINED` per error contract.
- `POST /v1/reservations/{reservationId}/release` returns `200` or `204` once released.
- `POST /api/orders` returns `202` with `workflowId` and provides a GET status endpoint.

**Configure stubs before creating the workflow** so workers never hit unconfigured mocks:

~~~java
inventory.stubFor(post(urlEqualTo("/v1/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-test-41","state":"RESERVED"}
        """)));

payment.stubFor(post(urlEqualTo("/v1/charges"))
    .willReturn(aResponse()
        .withStatus(409)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "code":"PAYMENT_DECLINED",
              "operationId":"{{jsonPath request.body '$.operationId'}}"
            }
            """)
        .withTransformers("response-template")));

inventory.stubFor(post(
        urlEqualTo("/v1/reservations/res-test-41/release"))
    .willReturn(okJson("""
        {"reservationId":"res-test-41","state":"RELEASED"}
        """)));
~~~

In the adapter from section 16, a decline response is treated as definite only when `PaymentErrorContract` verifies the `operationId` matches. The stub uses WireMock 3 response templating to echo `operationId` from the request body; enable the `response-template` extension if your server setup does not enable it automatically. Thus the example validates the exact status + error code + `operationId` combination rather than guessing from HTTP `409` alone.

### Request and Final-State Assertions

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.time.Duration;
import java.util.UUID;
import org.springframework.http.MediaType;

@Test
void declinedPaymentEventuallyReleasesInventory()
        throws Exception {
    // WireMock inventory/payment setup per chosen contract
    // must happen before the POST below.

    String requestKey = "checkout-" + UUID.randomUUID();

    var response = mvc.perform(post("/api/orders")
            .header("Idempotency-Key", requestKey)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"SKU-101","quantity":1,"amount":"149.90"}
                """))
        .andExpect(status().isAccepted())
        .andReturn();

    UUID workflowId = UUID.fromString(
            json.readTree(
                response.getResponse().getContentAsString())
                .path("workflowId").asText());

    await().atMost(Duration.ofSeconds(25))
        .untilAsserted(() -> {
            String status = jdbc.queryForObject("""
                SELECT status FROM order_sagas
                WHERE workflow_id = ?
                """, String.class, workflowId);

            assertThat(status).isEqualTo("CANCELLED");
        });

    // Final CANCELLED state is valid only once release
    // is confirmed by the system, not merely queued.
    var releaseCalls = inventory.findAll(
        postRequestedFor(urlPathMatching(
            "/v1/reservations/.*/release")));
    assertThat(releaseCalls).isNotEmpty();

    Integer completedEvents = jdbc.queryForObject("""
        SELECT COUNT(*) FROM saga_outbox
        WHERE workflow_id = ?
          AND message_type = 'order.completed'
        """, Integer.class, workflowId);
    assertThat(completedEvents).isZero();
}
~~~

**WireMock API note:** some versions provide `moreThanOrExactly(...)` for verify; if unavailable, use `findAll(postRequestedFor(...))` with AssertJ `isNotEmpty()`. Because at-least-once delivery/retries can trigger multiple HTTP attempts, **do not enforce exactly one request** unless specifically mandated and guaranteed by the implementation. Asserting that every retry carried the same `operationId`/idempotency key and the provider created only **one side effect** is far more valuable.

### Mandatory Negative Assertions

- No `OrderCompleted` event.
- Never entered `COMPLETED` state.
- Inventory reservation was genuinely released per fake provider state/response, not merely an outbound HTTP attempt.
- No successful payment capture.
- Retrying the same idempotency key does not create two Sagas.
- `tenantId`/`operationId` in commands match the original workflow.

## 22. Test 2: Payment Timeout Must Not Be Concluded as Failure

Scenario: the Payment Service **already charged** the customer, yet the `200` reply was delayed past the client's read timeout. A fake provider with durable per-`operationId` state simulates this:

1. `POST /v1/charges` receives key `charge-{workflowId}` and records `CAPTURED` in fake provider state.
2. Response is delayed long enough for the HTTP client to time out.
3. Saga records `PAYMENT_OUTCOME_UNKNOWN` and **does not release inventory**.
4. Reconciliation calls `GET /v1/charges/by-operation/{operationId}`.
5. Provider returns `CAPTURED` with matching `operationId` and `paymentReference`.
6. Saga transitions to `COMPLETED` without charging a second time under a new key.

~~~mermaid
sequenceDiagram
    participant O as Saga
    participant P as Stateful fake payment
    participant D as PostgreSQL
    participant I as Inventory
    O->>P: POST /charges Idempotency-Key=K
    P->>P: Persist CAPTURED(K)
    Note over P,O: Slow response triggers client timeout
    O->>D: PAYMENT_OUTCOME_UNKNOWN
    O->>P: GET /charges/by-operation/K
    P-->>O: CAPTURED(K, paymentRef)
    O->>D: COMPLETED
    Note over I: Must not release reservation
~~~

### Why WireMock `fixedDelay` Alone Is Not Enough

`withFixedDelay(...)` creates a timeout, yet **does not track that the provider actually charged**. Use WireMock scenarios, a stateful extension, or a fake server holding an `operationId → ChargeState` map to serve status lookups. When testing reconciliation and double-charge prevention, the fake must record operation identities and state like a real provider; verifying request counts alone is insufficient.

### Writing the Assertions

- After holding the reconciliation worker at a test gate/latch, assert state `PAYMENT_OUTCOME_UNKNOWN`.
- Assert Inventory has received no release command/call.
- Release reconciliation; await `COMPLETED` with Awaitility.
- Assert the Saga's `paymentReference` matches the provider lookup.
- Assert the provider executed **exactly one charge side effect for `operationId`**, even across multiple HTTP attempts.
- Assert no `ReleaseInventory`/`RefundPayment` was emitted.
- Resend the same `Idempotency-Key` from the client and verify `workflowId` remains unchanged.

Avoid flaky assertions demanding “observed `UNKNOWN`” when a scheduler might reconcile almost instantly. Use a test-controlled synchronization point **before reconciliation** to observe the intermediate state; never use `Thread.sleep` hoping to catch a race.

## 23. Test 3: Compensation Failure and Recovery After Retry

Payment confirmed `DECLINED`, yet Inventory release returns `503` on the first attempt. The Saga **must not** transition to `CANCELLED` before release succeeds.

Test design:

1. Stub reserve success and payment definitive decline.
2. Stub first release returning `503` and the subsequent one returning `200 RELEASED` using WireMock Scenarios or a counting fake.
3. Send `POST /api/orders`.
4. Wait for `COMPENSATION_FAILED` or `COMPENSATING` with `lastErrorCode` persisted — per published state policy.
5. Assert terminal `CANCELLED` has not occurred and no `OrderCompleted` event exists.
6. When retry/recovery runs, assert release uses **the same `operationId`**, then await `CANCELLED`.
7. Assert the fake inventory transitioned the reservation from `RESERVED` to `RELEASED` only once.

If all release attempts fail until the retry budget is exhausted:

- Saga must stay in `COMPENSATION_FAILED` or `MANUAL_REVIEW` with alert/correlation ID.
- Never delete pending outbox/repair tasks simply because the worker ran out of attempts.
- Subsequent manual or automatic backoff recovery can resume from persisted state.
- Tests must verify the state remains operable, not just a `503` response.

### Compensation Failures Also Have Unknown Outcomes

Inventory may complete the release before the response times out. Retrying release requires the same `operationId`, or a status lookup. Never increment available stock twice. That is why compensation commands must also be **idempotent**, not just forward commands.

## 24. Test 4: Retries, Duplicate Events, and Concurrent State Transitions

A consumer receives `PaymentSucceeded` twice after the DB-commit-before-offset-commit crash window.

Minimum evidence:

1. Publish `PaymentSucceeded` with the **same `messageId`, `workflowId`, and payload twice** to real Kafka.
2. Use a test-only attempt probe or offset observation to confirm the consumer genuinely saw **both deliveries**.
3. Verify `saga_inbox` has exactly one marker for `consumerName + messageId`.
4. Verify the Saga emitted only one `order.completed` outbox command/event for that step.
5. Verify the transition from `CHARGE_PENDING` to `COMPLETED` ran once.
6. Verify downstream did not charge again due to the duplicate result event.

**False-positive trap:** checking `COMPLETED` right after the first publish can pass before the second record is consumed. Use a reliable probe/barrier/offset signal before claiming duplicate handling was verified.

### Concurrency Test with Two Conflicting Outcomes

Send `PaymentSucceeded` and `PaymentDeclined` nearly simultaneously for the same `operationId`. A correct system must never emit **both** `OrderCompleted` and `ReleaseInventory` as two independent terminal branches.

Possible policies:

- Accept results only from trusted/reconciled sources.
- State + version CAS permits only one valid transition.
- Conflicting events never override terminal state; route to investigation.
- Query payment status from the provider as the tie-breaking source of truth on conflicting outcomes.

Tests must assert the final outcome obeys a clear deterministic policy rather than trusting arbitrary thread outcomes. Use concurrent executors, barriers, and DB unique/CAS constraints as real evidence instead of local `synchronized`.

## 25. Test 5: Outbox Relay Crash Without Losing Events

Two injection points are especially critical:

### Before Kafka Ack

Relay reads pending outbox while the broker is unavailable. The outbox **must not** set `published_at` without a broker acknowledgment per producer config. Once the broker recovers, the relay republishes with the same `messageId` and Kafka key.

### After Kafka Ack, Before `markPublished`

The record exists in Kafka, yet the relay crashes before updating `published_at`. Upon restart, the relay can publish a duplicate; consumer inbox/dedup keeps business effects to one.

~~~mermaid
flowchart TD
    A["Outbox pending"] --> B["Kafka send"]
    B --> C{"Broker ack?"}
    C -->|No| D["Keep pending, retry"]
    C -->|Yes| E{"Crash before published_at?"}
    E -->|Yes| F["Republish same messageId"]
    E -->|No| G["Mark published"]
    F --> H["Consumer inbox dedup"]
    G --> H
    H --> I["Single business effect"]
~~~

This separates **message accepted by broker** from **outbox marked sent**. Never treat `kafkaTemplate.send(...)` returning a future as proof of ack without awaiting/observing its outcome.

### Designing the Fault-Gate Test

Place a test-only hook between `send future completed` and `UPDATE saga_outbox`, intentionally throwing an exception or simulating process restart. Scope the hook to the test fixture's `messageId`, never a global boolean that breaks parallel tests.

After recovery, verify all of:

- The Saga's outbox row is not lost.
- Broker observer sees at least one record with the exact identity.
- If duplicated, the subscriber applies only one state transition.
- Relay eventually updates published metadata per policy.
- Kafka group/offsets are not stolen by the observer sharing the business listener's group.

## 26. Testing Data and Transactions at the Right Boundaries

Spring TestContext opens a test-managed transaction when a test method has `@Transactional`. In asynchronous Saga flows, this often causes confusion:

- HTTP requests via `RANDOM_PORT` run on server threads/transactions; test-thread rollback does not roll them back.
- Synchronous `MockMvc` runs on the test thread and joins the test transaction if the test is `@Transactional`, altering when service/outbox commits occur.
- Kafka listener/container threads use separate transactions/connections; under standard isolation they **cannot see** uncommitted test fixture rows.
- `entityManager.flush()` is not `commit()`.
- Default TestContext transaction rollbacks can prevent `@TransactionalEventListener(AFTER_COMMIT)` from firing, or create false passes.

**Lesson strategy:** omit `@Transactional` on full Saga integration tests observing service/request commits. Seed fixtures in committed transactions, trigger the workflow, and inspect the DB from fresh connections/transactions after async steps finish.

### Safe Cleanup

Example cleanup scoped by `workflowId` (on a **test-owned** database/schema):

~~~sql
-- Only after confirming workers stopped / no in-flight messages remain:
DELETE FROM saga_inbox
WHERE workflow_id = :workflowId;

DELETE FROM saga_outbox
WHERE workflow_id = :workflowId;

DELETE FROM external_operations
WHERE workflow_id = :workflowId;

DELETE FROM order_sagas
WHERE workflow_id = :workflowId;
~~~

If the database contains additional order, refund, reservation mirror, audit, or DLT metadata tables, clean up in proper FK/contract order. **Never run table-wide DELETE on a shared DB**, and never clean up while running consumers might re-insert rows; otherwise late messages cause suite flakiness.

With Kafka, you cannot “delete a published event” like a rollback. Isolate topics/groups, use unique `eventId`/`workflowId` values, filter observers by fixture, and rely on test environment TTL/retention. Block late messages from deleted fixtures via lifecycle/namespace or topic/schema isolation.

## 27. Designing a Boundary-by-Boundary Test Matrix

| Fault injection | Immediate Saga state | Recovery/compensation | Assertion to verify |
| --- | --- | --- | --- |
| Duplicate `Idempotency-Key`, same payload | Existing workflow | No new workflow created | One order/operation |
| Same key, different payload | Conflict | No workflow created | Requests never mixed |
| Inventory definitive out-of-stock | `CANCELLED` | No charge | Zero payment side effects |
| Inventory timeout after reserving | `RESERVE_PENDING`/unknown | Reconcile reservation | Never reserve again with new key |
| Inventory reserved, Payment declined | `COMPENSATING` | Release inventory | Ends `CANCELLED` |
| Inventory reserved, Payment timeout | `PAYMENT_OUTCOME_UNKNOWN` | Lookup payment | No blind release |
| Payment captured, response lost | `PAYMENT_OUTCOME_UNKNOWN` | Reconcile captured | `COMPLETED`, single charge effect |
| Payment captured, shipping fails | `COMPENSATING` | Refund/void and release | Terminal only after confirmed compensation |
| Inventory release HTTP 503 | `COMPENSATION_FAILED` or pending | Retry with same release `opId` | No false `CANCELLED` |
| Refund pending | `REFUND_PENDING` | Poll/callback | Never claim refund already done |
| Kafka broker briefly down after DB commit | Outbox pending | Relay retry | Command eventually published |
| Relay crashes after ack | Outbox pending, may republish | Inbox dedup | One effect |
| Consumer DB commit before offset | Event may redeliver | Inbox dedup | One transition |
| Duplicate callback | State unchanged | Audited no-op | No duplicate outbox |
| Out-of-order callback | Guard rejects/defers | Lookup/prerequisites | Never invalid terminal transition |
| Two conflicting callbacks | State/CAS protects | Reconcile/manual review | Never two final outcomes |
| Wrong tenant/workflow | Unchanged | Quarantine/security alert | Zero cross-tenant mutation |
| Unsupported message schema | Unchanged | DLT per policy | Never mis-deserialized/written |
| Deadline expires with outcome unknown | `MANUAL_REVIEW` | Operator/reconcile | Never assume failure |
| Compensation retries exhausted | `COMPENSATION_FAILED`/review | Alert + redrive | Repair work never lost |

This matrix can be split into smaller boundary-focused test groups to keep CI fast. Critical invariants need at least one end-to-end test across real dependencies or contract-faithful HTTP fakes, not unit mocks alone.

## 28. Observability, Operations, and Safety

A stuck Saga cannot be resolved without knowing how far the workflow progressed. Record:

- `workflowId`, `orderId`, `operationId`, `messageId`, and `tenantId` in logs/traces with appropriate access controls.
- Transition history: prior state, next state, source event, and commit timestamp.
- Metrics: counts of Sagas in `PAYMENT_OUTCOME_UNKNOWN`, `COMPENSATION_FAILED`, `MANUAL_REVIEW`, and Saga age.
- Outbox pending age, Kafka consumer lag, retry/DLT rates, compensation success rates, and reconciliation attempts.
- Alerts when stuck states exceed SLAs, with clear owners and runbooks.
- Stable public error codes without leaking raw payment errors/bodies/credentials in responses.
- Restricted redrive/force-complete permissions; manual actions audited and gated on verifying remote state.

### Never Put Sensitive Data Into Metric Labels

Avoid high-cardinality labels like `requestId`, `eventId`, customer email, or card number. Those IDs belong in properly access-controlled and retained structured logs/traces, never in global metric labels that cause cardinality explosions or PII leaks.

### Reconciliation Jobs Must Also Be Idempotent

A job scanning `PAYMENT_OUTCOME_UNKNOWN` may run concurrently across nodes. Use leases/optimistic locks, stable operation keys, bounded retries, and `lastCheckedAt` so it never spams providers or issues two compensation commands. Test concurrent runs to ensure no duplicate charges or releases occur.

## 29. Anti-Patterns That Make Integration Tests False-Pass

| Anti-pattern | Why it is dangerous | Better fix |
| --- | --- | --- |
| Mock `InventoryService` and `PaymentService` and assert call order | Never checks HTTP status, timeouts, payloads, or idempotency | WireMock + real HTTP client and request verification |
| `@Transactional` on full Saga tests | Hides commit/outbox/`AFTER_COMMIT` bugs and alters boundaries | Omit test tx, clean up committed state |
| `Thread.sleep(2000)` then assert | Racy on slow CI, wasteful on fast machines | Awaitility/bounded polling on durable state |
| Map timeout to `DECLINED` | Can wrongly compensate after remote success | `UNKNOWN` + reconciliation |
| Call refund a “charge rollback” | Refund is a new operation that can fail | Track refund separately, verify remote outcome |
| Retry charge with a fresh UUID | Risk of double charging | Stable operation ID / idempotency key |
| Outbox `markPublished` before broker ack | Crash can lose the command | Mark after ack and handle duplicates |
| Commit inbox marker before state | Replays skipped even when state did not advance | Marker/state/outbox in same transaction |
| Assert only that Kafka record exists | Unknown whether consumer processed it | Assert DB outcome and replay behavior |
| Assert only terminal `CANCELLED` | Release may never have occurred | Assert remote reservation status / compensation receipts |
| Have only happy-path tests | Misses partial-success bugs | Failure matrix and fault injection |
| Omit unique constraint for idempotency | Concurrent client retries create multiple Sagas | DB unique key + payload hash check |
| Global test boolean inducing faults | Breaks parallel tests / late workers | Gate by `workflowId`/`eventId` |
| Clean up before async workers settle | Late events recreate rows after cleanup | Wait for terminal/quiescence or isolate containers/topics |
| Share same Kafka group for test observer | Competes for partitions with main consumer | Dedicated group for observer |
| Allow terminal state to revert to pending | Stale callbacks corrupt consistency | Transition guards/versions/CAS |
| Claim end-to-end exactly-once | Broker EOS excludes external providers | Dedup, stable op IDs, and reconciliation |

## 30. Practice Exercise

**Context:** Checkout Service orchestrates an order Saga with Inventory Service, Payment Service, Kafka, and PostgreSQL. The API accepts `POST /api/orders`, returning `202 Accepted` with `workflowId`; clients poll `GET /api/order-workflows/{id}`.

Implement step by step:

1. Draw a diagram marking every commit/ack boundary across Order DB, outbox relay, Kafka, Inventory, and Payment.
2. Define the state machine with `RESERVE_PENDING`, `CHARGE_PENDING`, `PAYMENT_OUTCOME_UNKNOWN`, `COMPENSATING`, `COMPENSATION_FAILED`, `COMPLETED`, `CANCELLED`, and `MANUAL_REVIEW`.
3. Write PostgreSQL migrations for `order_sagas`, `saga_outbox`, `saga_inbox`, and `external_operations` with unique idempotency keys and version CAS.
4. Implement the API requiring `Idempotency-Key`; test same key / same payload and same key / different payload.
5. Implement local DB transactions updating state + outbox; never call Payment HTTP inside a long DB transaction.
6. Run PostgreSQL and Kafka via Testcontainers; use WireMock on dynamic ports for inventory/payment.
7. Write a happy-path test: reserve succeeds, charge succeeds, Saga reaches `COMPLETED`, one business charge effect, and `OrderCompleted` event.
8. Write a definitive payment-decline test: must release inventory before `CANCELLED`, with no success event.
9. Write a charge-timeout **after provider capture** test using a stateful fake: observe `PAYMENT_OUTCOME_UNKNOWN`, reconcile to `COMPLETED`, no release, no double charge.
10. Write a release-timeout test: compensation never falsely succeeds; use stable `operationId` and retry/reconcile.
11. Inject a crash after broker ack before outbox `markPublished`; verify duplicate Kafka records cause no duplicate transitions.
12. Send two callbacks with the same `messageId` using a barrier proving the consumer processed both; assert inbox dedup.
13. Send conflicting/out-of-order results; verify CAS prevents two terminal outcomes.
14. Add a `MANUAL_REVIEW` test when the reconciliation deadline expires; alert/repair work remains tracked.
15. Use Awaitility/bounded polling, per-`workflowId` fixtures, and cleanup after workers stop touching the fixture.
16. Run the suite repeatedly to prove independence from test order, ID sequences, or leftover state.

**Completion criteria:** tests prove **local DB commits, broker delivery, downstream outcomes, and compensation** via independent observation; unknown outcomes are never conflated with failures; retries never double-charge; Sagas end in valid states or managed pending/manual-review states; zero cross-tenant data or side effects.

## 31. Pre-Review Checklist

| Question | Expected evidence |
| --- | --- |
| Are partial successes distinguished from unknown outcomes? | Timeout → `UNKNOWN`, never automatically `DECLINED` |
| Are all commit/ack boundaries mapped? | HTTP, local DB, broker, consumer, remote operations |
| Does the Saga have durable state and version guards? | Postgres state machine, CAS, and transition tests |
| Are business invariants defined? | No `COMPLETED` lacking payment/inventory evidence |
| Is dual-write addressed? | Transactional outbox + relay retries |
| Are consumers protected against duplicates? | Inbox marker in the same transaction as state |
| Are idempotency keys used for clients and downstream? | Stable keys, unique constraints, payload hashes |
| Do payment timeouts have reconciliation? | Lookup by operation ID, stateful fake |
| Is compensation idempotent and confirmed? | Release/refund outcomes verified per contract |
| When compensation fails, are states/alerts tracked? | `COMPENSATION_FAILED` or `MANUAL_REVIEW` |
| Are conflicting/out-of-order callbacks tested? | CAS, source verification, no terminal regression |
| Is Kafka producer ack distinguished from consumer success? | Broker observer and DB assertions |
| Is relay crash after broker ack tested? | Duplicate publish + dedup |
| Are committed records checked outside the test thread? | Post-request DB queries, not test rollback |
| Are real external side effects tested? | Stateful WireMock/verify, matching `operationId` |
| Is bounded polling used instead of fixed sleeps? | Awaitility + deadlines |
| Are infinite retry/DLT loops bounded? | Retry budgets, classification, repair workflows |
| Are multi-tenancy and access controls enforced? | Tenant-scoped state/commands and security tests |
| Is event schema evolution supported? | Old/new fixtures, unsupported version handling |
| Are cleanup and broker groups isolated? | UUID fixtures, dedicated topics/groups, quiescence |
| Are Testcontainers/WireMock limitations documented? | Contract/sandbox validation when needed |
| Is observability present for stuck Sagas? | Metrics/alerts/audited transitions |

**Takeaway:** When multiple services participate in one business flow, **one step succeeding is not workflow success**. To handle partial success safely, persist Saga state, keep identities stable, reconcile unknown outcomes, compensate with true business semantics, and test every boundary across HTTP, databases, and brokers. A great integration test proves **the system never produces corrupt business outcomes when failures occur**, not merely that a request returned a status code.
