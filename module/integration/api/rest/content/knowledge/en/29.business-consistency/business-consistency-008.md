# Sagas, Compensation, and Operation Progress Resources

## Learning Objectives

After this lesson, you will be able to:

- Explain why a REST API orchestrating business logic across multiple services requires **eventual consistency** instead of assuming a single shared ACID transaction.
- Design a **Saga** composed of local transactions and **compensation** actions, and recognize cases that cannot be completely undone.
- Distinguish **orchestration** from **choreography** in terms of coordination responsibility, progress tracking, and error handling.
- Design REST progress-tracking resources using `202 Accepted`, `Location`, `GET /api/operations/{id}`, and terminal states.
- Apply Java/Spring, transactional outboxes, idempotency, retries, timeouts, and optimistic locking to prevent lost events, duplicate execution, and invalid state transitions.
- Test fault injection, partial compensation, crash/restart recovery, and access control on progress resources.

## 1. Scenario: Order Creation Is a Multi-Step Workflow

Suppose an order API executes these steps:

1. **Order Service** creates an order record in `PENDING` status.
2. **Inventory Service** reserves stock and returns `reservationId`.
3. **Payment Service** authorizes payment and returns `authorizationId`.
4. **Shipping Service** creates a shipment request.
5. Order Service marks the order `CONFIRMED`.

Each service owns its own database. If Inventory reserves stock successfully yet Payment declines, rolling back Order Service's transaction **does not automatically** release stock in Inventory Service. If Payment authorized the charge and the connection to Shipping Service drops, the system must verify whether a shipment was already created.

Spring's `@Transactional` normally manages only resources participating in the same transaction manager. **It does not turn HTTP calls to other services into a distributed ACID transaction.** When spanning independent services and datastores, engineering teams must design recovery paths upfront.

### Why Not Just Call Sequentially and Return `201`?

```java
// Error-prone pattern if treating the entire chain as atomic.
orderRepository.save(pendingOrder);
inventoryClient.reserve(orderId, items);
paymentClient.authorize(orderId, amount);
shippingClient.createShipment(orderId);
return ResponseEntity.status(201).body(orderId);
```

If the controller loses connectivity right after payment authorization succeeds, the client sees an error even though **side effects already happened**. Retrying the sequence without idempotency can create duplicate orders, reservations, or payment authorizations. If the process crashes mid-chain without durably saved progress, there is no way to know how to resume.

## 2. What Is a Saga?

A **Saga** is a sequence of local transactions `T1, T2, ..., Tn`. Each step commits within its own resource boundary and emits an outcome triggering the next step. If a later step fails, the Saga executes compensating business actions `Ck, ..., C1` for previously committed steps, typically in reverse order.

```mermaid
flowchart LR
    A["T1: Create PENDING order"] --> B["T2: Reserve inventory"]
    B --> C["T3: Authorize payment"]
    C --> D["T4: Create shipment"]
    D --> E["Confirm order"]
    C -. "Payment declined" .-> F["C2: Release inventory"]
    F --> G["C1: Mark order CANCELLED"]
```

Sagas provide **eventual business consistency**, not instant rollback and not the isolation of a single database transaction. While a Saga is running, the order is `PENDING`, stock is reserved, and payment is still pending. Both the API contract and UI must model these intermediate states.

| Property | Local ACID Transaction | Saga |
| --- | --- | --- |
| Commit scope | One DB / participating resources | Multiple independent local commits |
| Failure after an earlier step | Rolls back uncommitted work | Compensation or operational remediation |
| Client-observed consistency | Relatively atomic operation | Exposes intermediate states; final outcome arrives later |
| Isolation | Guaranteed by DB/isolation level | Must explicitly guard against races and oversells |
| Crash/restart | Managed by DB for open transactions | Requires durable state, events, and resume logic |

Sagas suit order checkout, ticketing, provisioning, approval workflows, and multi-minute processes. They are **unnecessary** when a business action can complete in a single transaction on one database.

## 3. Designing Forward Steps and Compensating Steps

Each step needs **an identifiable outcome**, a compensation definition, and explicit idempotency rules:

| Forward Step | Result to Persist | Compensation | Limitations |
| --- | --- | --- | --- |
| `T1: createPendingOrder` | `orderId`, `PENDING` status | `C1: cancelPendingOrder` | Updates status, keeps audit trail; never hard-deletes history |
| `T2: reserveInventory` | `reservationId` | `C2: releaseReservation` | Reservation may already have expired |
| `T3: authorizePayment` | `authorizationId` | `C3: voidAuthorization` | If already captured, requires refund/reconciliation |
| `T4: createShipment` | `shipmentId` | `C4: cancelShipment` | Cannot cancel once handed off to carrier |
| `T5: confirmOrder` | Order `CONFIRMED` | May require a separate return/cancellation flow | Final success steps are not always reversible |

If `T4` definitely fails after `T2` and `T3` succeeded, the compensation chain is `C3 → C2 → C1`. If `T4` might have created the shipment before the response dropped, verify the outcome first to see whether `C4` is needed. **Timeouts never mean "nothing happened."**

### Compensation Is Not Data Rollback

- `voidAuthorization` cancels an **uncaptured** authorization. Once funds are captured, a **refund** is a new transaction with its own latency and fees.
- `releaseReservation` must be idempotent. Releasing an already released reservation must never increment stock a second time.
- Sent emails, delivered parcels, settled bank transfers, and viewed notifications may be **irreversible**. Provide business remediation or manual handling workflows.
- Compensations themselves can time out, run repeatedly, or fail. The Saga must persist compensation progress and retry safely; never mark `COMPENSATED` simply because a compensation command was **sent**.

Identify the **pivot point**: past that point, unwinding via the prior compensation path is no longer valid. For example, once a carrier picks up a parcel, "cancel shipment" must switch to a return workflow.

## 4. Orchestration vs Choreography

### Orchestration: A Coordinator Drives Progress

A **Saga orchestrator** maintains workflow state, sends commands to services, receives results, and decides the next forward or compensating step:

```mermaid
flowchart TD
    O["Order Saga Orchestrator"] -->|"ReserveInventory"| I["Inventory"]
    I -->|"Reserved / Rejected"| O
    O -->|"AuthorizePayment"| P["Payment"]
    P -->|"Authorized / Declined"| O
    O -->|"CreateShipment"| S["Shipping"]
    S -->|"Created / Failed"| O
    O -->|"Persist state + outbox"| DB[("Saga database")]
```

Orchestration fits flows needing clear control, complex error branches, timeouts, cancellation, reconciliation, and status endpoints. The orchestrator itself must be reliable: state must persist durably, and concurrent workers must never execute the same step simultaneously.

### Choreography: Services React to Events

No central coordinator dictates the flow. Inventory listens for `OrderPending`, reserves stock, and emits `InventoryReserved`; Payment reacts and emits `PaymentAuthorized`; Shipping reacts next. On failure, services emit failure events triggering compensation.

**Strengths:** less direct coupling to a central orchestrator; works well for relatively straightforward event pipelines. **Trade-offs:** harder to inspect overall progress, easy to introduce hidden cyclic dependencies, and unclear ownership when multiple compensations fail.

Even with choreography, a **progress projector** can aggregate events by `operationId` to serve `GET /api/operations/{id}`. Since events can duplicate, arrive late, or reorder, the projector needs versions/sequences and durable storage.

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Who decides next step | Orchestrator | Handlers in each service |
| Progress tracking | Centralized, easy to observe | Requires correlation and projection |
| Complex error branching | Explicit state machine | Logic spread across many handlers |
| Coupling | Orchestrator knows step contracts | Services depend on event semantics |
| Best suited for | Multi-branch order/payment/shipping flows | Relatively linear event pipelines |

Neither option fits every system. The hands-on examples use **orchestration** to keep compensation paths and API states clear; the same outbox, idempotency, and tracking principles apply to choreography.

## 5. State Machines: Saga Status vs Order Status

Separate three layers:

- **Order status**: `PENDING`, `CONFIRMED`, `CANCELLED`... — the business resource's state.
- **Operation/Saga status**: `PENDING`, `RUNNING`, `COMPENSATING`, `SUCCEEDED`, `COMPENSATED`, `NEEDS_ATTENTION` — the execution state of one workflow request.
- **Step status**: `NOT_STARTED`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, `COMPENSATING`, `COMPENSATED`, `UNKNOWN` when downstream outcomes remain unverified.

```mermaid
stateDiagram-v2
    [*] --> PENDING: Request persisted
    PENDING --> RUNNING: Worker claims
    RUNNING --> SUCCEEDED: All steps succeeded
    RUNNING --> COMPENSATING: Deterministic failure / valid cancel
    COMPENSATING --> COMPENSATED: All compensations completed
    RUNNING --> NEEDS_ATTENTION: Ambiguous outcome
    COMPENSATING --> NEEDS_ATTENTION: Compensation budget exceeded
    NEEDS_ATTENTION --> RUNNING: Reconciled, resume forward
    NEEDS_ATTENTION --> COMPENSATING: Reconciled, compensate
    SUCCEEDED --> [*]
    COMPENSATED --> [*]
```

`NEEDS_ATTENTION` here is **not a final business outcome**. It signals the Saga needs reconciliation or manual intervention. If your system defines a terminal `FAILED` state, explicitly document any remaining side effects and recovery procedures; never mark `COMPENSATED` while compensations remain incomplete.

When returning `202`, ensure `GET /api/operations/{id}` uses a consistent read path. Reading immediately from a lagging replica and returning `404` prevents clients from tracking an operation the server just accepted. Read from the primary or enforce equivalent read-your-writes guarantees.

## 6. Designing REST Resources to Track Progress

### 6.1. Accepting the Order Command

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 2ca243f8-6bc8-4a73-ac2a-af0b5a273250

{
  "productId": "22222222-2222-2222-2222-222222222222",
  "quantity": 2
}
```

This simplified example assumes shipping address and buyer identity come from the authenticated backend profile—never arbitrary client-supplied privilege data.

Once **the operation and durable work/outbox have committed**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/operations/op-8a91
Cache-Control: no-store

{
  "id": "op-8a91",
  "kind": "CREATE_ORDER",
  "status": "PENDING",
  "submittedAt": "2026-11-18T13:00:00Z",
  "pollAfterSeconds": 2,
  "links": {"self": "/api/operations/op-8a91"}
}
```

`202` means **accepted for processing**, with no guarantee of success. Pushing tasks only to an in-memory queue before returning `202` loses work on process crashes. If the design immediately creates a `PENDING` order resource with `201`, define its semantics and read visibility explicitly.

**Idempotency-Key** protects clients when timeouts occur after the server accepted the command:

- Same tenant/principal, operation, key, and **same business payload** must return the **same operation**.
- Same key with a different payload must return a conflict error, e.g., `409 Conflict` per contract.
- The backend needs key scope/TTL, a canonicalized payload fingerprint, and a **durable** unique constraint.
- Clients reuse the same key for the **same intent**—never minting a new key on retry.

A header alone does not guarantee idempotency: the server must handle races when two requests with the same key arrive simultaneously.

### 6.2. Polling While Running

```http
GET /api/operations/op-8a91 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op-8a91",
  "kind": "CREATE_ORDER",
  "status": "RUNNING",
  "updatedAt": "2026-11-18T13:00:02Z",
  "currentStep": "AUTHORIZE_PAYMENT",
  "steps": [
    {"name": "CREATE_PENDING_ORDER", "status": "SUCCEEDED"},
    {"name": "RESERVE_INVENTORY", "status": "SUCCEEDED"},
    {"name": "AUTHORIZE_PAYMENT", "status": "IN_PROGRESS"},
    {"name": "CREATE_SHIPMENT", "status": "NOT_STARTED"}
  ],
  "pollAfterSeconds": 2
}
```

`GET` must be a pure read **that never re-triggers payment**. `200 OK` with `RUNNING` is completely valid: the HTTP status reports that **reading the operation succeeded**, while `status` reports **business progress**.

### 6.3. Succeeded or Fully Compensated

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op-8a91",
  "status": "SUCCEEDED",
  "completedAt": "2026-11-18T13:00:04Z",
  "result": {
    "orderId": "ord-508",
    "url": "/api/orders/ord-508"
  }
}
```

The frontend can navigate to `GET /api/orders/ord-508`. If the order resource existed from the start as `PENDING`, the API must still clarify when it transitions to `CONFIRMED`.

If payment declined and all compensations succeeded:

```json
{
  "id": "op-8a91",
  "status": "COMPENSATED",
  "completedAt": "2026-11-18T13:00:06Z",
  "failure": {
    "code": "PAYMENT_DECLINED",
    "message": "Unable to authorize payment.",
    "retryable": false
  }
}
```

When the operation exists and is read successfully, `GET` still returns `200` even though the **business outcome failed**. Never return `500` every time a user polls a legitimately failed workflow.

When the outcome has not yet been reconciled:

```json
{
  "id": "op-8a91",
  "status": "NEEDS_ATTENTION",
  "failure": {
    "code": "PAYMENT_STATUS_UNKNOWN",
    "message": "Reconciling payment status.",
    "retryable": false
  },
  "pollAfterSeconds": 10
}
```

Never expose stack traces, payment credentials, or sensitive internal messages. `retryable` in the response is **guidance on whether the client can safely submit a new intent**, not the worker's technical retry policy. While an outcome remains uncertain, clients typically should not create a new order.

### 6.4. Polling, Cancellation, and Resource Retention

Frontends poll at server-suggested intervals, stopping when the operation settles or the user navigates away:

```javascript
async function readUntilSettled(url, token, signal) {
  for (;;) {
    const response = await fetch(url, {
      headers: { Authorization: "Bearer " + token },
      signal
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const op = await response.json();

    if (["SUCCEEDED", "COMPENSATED", "NEEDS_ATTENTION"]
        .includes(op.status)) return op;

    const delay = Math.max(1000, Math.min(
      10000, (op.pollAfterSeconds ?? 2) * 1000
    ));
    await new Promise((resolve) => setTimeout(resolve, delay));
  }
}
```

For production, enhance this sketch to cancel sleep timers when `signal` aborts, enforce an overall deadline, apply backoff on network errors, slow down when tabs are hidden, and avoid excessive polling. Server-Sent Events or WebSockets can cut latency, yet keep durable `GET` endpoints for recovery after disconnects.

If cancellation is supported, use an **asynchronous cancellation command** like `POST /api/operations/{id}/cancellation` returning `202` once accepted. Cancellation may trigger compensation and is **not guaranteed** to succeed past irreversible steps. Reject invalid cancellations with `409` per policy; do not abuse `DELETE /operations/{id}` to mean deleting history and magically undoing external transactions.

Operation resources need a retention policy: after expiration, return `404` or `410 Gone` per contract. All `GET`s, cancellations, and result accesses must enforce tenant/owner authorization; `404` is often preferred over `403` to hide existence. For frequent polling, consider `ETag`/conditional GETs and rate limiting.

## 7. Durable Progress Persistence: Transactional Outbox and Idempotency

A foundational principle is **persisting command acceptance and work signals in the same local transaction**:

```text
BEGIN DB TRANSACTION
    INSERT operation(
        status='PENDING', idempotency_key, request_hash, ...)
    INSERT outbox(
        event_type='ORDER_SAGA_REQUESTED', operation_id, ...)
COMMIT

Outbox publisher -> broker/worker -> Saga orchestrator
```

If the server crashes **after commit and before publish**, the outbox retains the work for the publisher to pick up. If the publisher sends the message and dies before marking `published`, the event may redeliver. Transactional outbox guarantees **atomic local DB persistence of data and event intent**, typically yielding **at-least-once delivery** to consumers—not automatic cross-service exactly-once effects.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE api_operation (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    actor_id TEXT NOT NULL,
    operation_kind TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    result_resource_id TEXT,
    failure_code TEXT,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, actor_id, operation_kind, idempotency_key)
);

CREATE TABLE saga_step (
    operation_id UUID NOT NULL REFERENCES api_operation(id),
    step_name TEXT NOT NULL,
    status VARCHAR(32) NOT NULL,
    command_key TEXT NOT NULL UNIQUE,
    external_reference TEXT,
    attempts INT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_name)
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    operation_id UUID NOT NULL REFERENCES api_operation(id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

This is a directional schema. Production also needs indexes for dequeuing, claim/lease columns, retention, partitioning, access controls, and payload protection. Never store raw payment cards, access tokens, or login secrets in the outbox or operation logs.

### Preventing Two Workers from Advancing the Same Step

Two workers might both receive `ORDER_SAGA_REQUESTED`. Use row locks, leases, or optimistic locking:

```sql
UPDATE api_operation
SET status = 'RUNNING',
    version = version + 1,
    updated_at = now()
WHERE id = :operation_id
  AND status = 'PENDING'
  AND version = :expected_version;
```

Only the worker observing **1 row updated** may start from `PENDING`. However, an initial CAS **is not enough**: if a worker crashes while `RUNNING`, you need leases/heartbeats or recovery schedulers; each step transition must also check current state and version. Late events must never flip a compensated Saga back to `SUCCEEDED`.

### Idempotency at Three Boundaries

1. **HTTP client → Order API:** same request and `Idempotency-Key` returns the same operation without creating a new order.
2. **Orchestrator → Inventory/Payment/Shipping:** each step sends commands with a stable key so retries never execute side effects twice.
3. **Event consumer → Saga state:** duplicate or out-of-order messages never apply a transition twice or emit duplicate commands.

Example durable command keys:

```text
op-8a91:reserve-inventory
op-8a91:authorize-payment
op-8a91:create-shipment
op-8a91:void-payment
op-8a91:release-reservation
```

Downstream services must persist command keys or external references with unique constraints, verify payloads, and replay stored results on duplicates. External providers require following their exact idempotency contract, including key scope and retention—never assume two providers behave identically.

## 8. Java/Spring: Fast Command Acceptance, Worker Orchestration

A Spring Boot controller can return `202` right after the application service saves the operation and outbox:

```java
import java.net.URI;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(@NotNull UUID productId, @Min(1) int quantity) {}
record OperationView(
    UUID id, String kind, String status, String statusUrl
) {}

@RestController
@RequestMapping("/api")
class OrderWorkflowController {
    private final OrderWorkflowService workflow;
    private final TenantResolver tenantResolver;

    OrderWorkflowController(
            OrderWorkflowService workflow, TenantResolver tenantResolver) {
        this.workflow = workflow;
        this.tenantResolver = tenantResolver;
    }

    @PostMapping("/orders")
    ResponseEntity<OperationView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest body,
            Authentication authentication) {

        UUID tenantId = tenantResolver.fromVerifiedIdentity(authentication);
        OperationView op = workflow.accept(
            tenantId, authentication.getName(), key, body);

        return ResponseEntity.accepted()
            .location(URI.create(op.statusUrl()))
            .cacheControl(CacheControl.noStore())
            .body(op);
    }

    @GetMapping("/operations/{id}")
    ResponseEntity<OperationView> get(
            @PathVariable UUID id,
            Authentication authentication) {

        UUID tenantId = tenantResolver.fromVerifiedIdentity(authentication);
        OperationView op = workflow.findVisibleTo(
            id, tenantId, authentication.getName());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(op);
    }
}
```

This is an **illustrative code skeleton**, not standalone compilable source: `OrderWorkflowService` and `TenantResolver` are application components to implement, and `statusUrl` is a server-constructed relative path. Spring Security must validate tokens/sessions and derive tenant from **verified identity**, never trusting arbitrary request-body tenants. Map `404/403`, `409` on key reuse with altered payload, and `422` on business validation failures to Problem Details (RFC 9457) per contract.

### Command Acceptance + Outbox Transaction

The application service can look like:

```java
@Transactional
public OperationView accept(
        UUID tenantId, String actorId,
        String key, CreateOrderRequest request) {

    String fingerprint = canonicalRequestSha256(request);
    UUID proposedId = UUID.randomUUID();

    // Repository uses INSERT ... ON CONFLICT DO NOTHING
    // on UNIQUE (tenant_id, actor_id, operation_kind, idempotency_key).
    int inserted = operationRepository.insertIfAbsent(
        proposedId, tenantId, actorId, "CREATE_ORDER",
        key, fingerprint, "PENDING");

    if (inserted == 1) {
        outboxRepository.enqueue(
            UUID.randomUUID(), proposedId, "ORDER_SAGA_REQUESTED",
            request);
    }

    OperationRecord stored =
        operationRepository.findByClientKey(
            tenantId, actorId, "CREATE_ORDER", key)
        .orElseThrow();

    if (!stored.requestHash().equals(fingerprint)) {
        throw new IdempotencyConflictException();
    }

    return toOperationView(stored);
}
```

This is **illustrative service code** requiring repository, type, and helper implementations. `insertIfAbsent` must rely on a real unique constraint rather than an unlocked `SELECT` then `INSERT`. Outbox and operation must share the **same transaction**; if `enqueue` fails, acceptance rolls back entirely. Under PostgreSQL `READ COMMITTED`, test concurrent calls with the same key and conflict handling—never map unique violations blindly to `500`.

Compute fingerprints from semantically canonicalized data (so JSON key ordering does not alter hashes) alongside key TTL and scope rules. Hashing **does not replace** input validation or authorization.

### Workers Must Not Hold DB Transactions Across HTTP Calls

Common mistake:

```java
// AVOID: holding a DB transaction open across network calls.
@Transactional
void executeSaga() {
    inventoryClient.reserve(...);
    paymentClient.authorize(...);
    shippingClient.createShipment(...);
    operationRepository.markSucceeded(...);
}
```

Long DB transactions tie up locks and connections, and rolling back local data will not undo downstream side effects. Instead, break execution into **short** transactions to claim steps, save outcomes, emit durable commands/events, and record responses:

```text
claim(operation, expectedStep/version)         # short DB transaction
send reserveInventory(stableCommandKey)        # HTTP/event outside DB TX
persist reservationId, step=SUCCEEDED          # DB transaction + outbox

claim(nextStep/version)                        # short DB transaction
send authorizePayment(stableCommandKey)        # HTTP/event outside DB TX
persist authorizationId, step=SUCCEEDED        # DB transaction + outbox

claim(nextStep/version)
send createShipment(stableCommandKey)
persist shipmentId, step=SUCCEEDED
mark order CONFIRMED + saga SUCCEEDED          # per actual state owner
```

If the worker dies **after sending a command and before saving the result**, the local DB does not know whether the side effect ran. **Resend with the same idempotency key** or **look up the external reference** to verify—never generate a new key and blindly repeat the transaction. For providers lacking query or idempotency APIs, recovery may require manual reconciliation and business acceptance of indeterminate states.

If Payment explicitly returns `DECLINED`, the Saga can start compensating. If Payment **times out** and you do not know whether it authorized, keep the Saga in `UNKNOWN` or `NEEDS_ATTENTION` until reconciled—never assume it is safe to release inventory and ignore a potentially live authorization.

## 9. Retries, Timeouts, Compensation, and Reconciliation

### Distinguishing Transient Errors, Business Errors, and Ambiguous Outcomes

| Scenario | Appropriate Handling |
| --- | --- |
| Inventory clearly returns `OUT_OF_STOCK` | Halt forward flow; compensate committed steps; report business error |
| Payment returns `DECLINED` | Do not blindly retry; release inventory and cancel order |
| Payment returns `503` with idempotency contract | Retry with **same key**, jittered backoff within budget |
| Payment times out after sending request | Query status by key/external reference or retry idempotently; outcome unknown |
| Inventory compensation fails transiently | Keep `COMPENSATING`; retry compensation with stable key |
| Carrier picked up parcel or compensation exceeded retry policy | `NEEDS_ATTENTION`, alert, and reconcile per runbook |

**Retries require budgets:** overall deadlines, max attempts, exponential backoff + jitter, connect/read timeouts, and concurrency caps. Never retry endlessly on validation or `DECLINED` errors. Run a periodic **reconciliation job** to find stale `RUNNING`/`COMPENSATING` Sagas, query external systems, and drive workflows to safe states.

### Race Between Completion and Cancellation Request

Suppose a user requests cancellation right as `CreateShipment` is sent. Enforce locking/versioning:

1. Durably persist `CANCELLATION_REQUESTED`.
2. If shipment has not been created yet, stop the next step and run compensation.
3. If shipment was created and is still cancellable, send `CancelShipment` with a stable key and await confirmation.
4. If the carrier already picked up the parcel, switch to a return workflow or reject cancellation per contract; never mark `CANCELLED` falsely.

Clients observe intermediate states; `cancel` is not an instant undo. Accept late events only when they match the current step and version. Audit logs should capture actor, `operationId`, `commandId`, `correlationId`, timestamp, and state transition.

## 10. Security and Observability for Progress Resources

Operation URLs can reveal payment states, order details, or workflow steps. Therefore:

- **Enforce object/tenant authn and authz** on every `GET /api/operations/{id}`, cancellation request, and result lookup; hard-to-guess UUIDs are not authorization.
- Keep raw access tokens, card details, unnecessary PII, provider secrets, and stack traces out of responses and outboxes.
- Set `Cache-Control: private, no-store` for sensitive data; verify gateway and browser caching behavior.
- Rate-limit polling and repeated cancellations per principal/operation; return `429` with retry guidance when throttled.
- Propagate trace/correlation IDs across services for investigation, never treating them as idempotency keys.

Metrics to track:

| Metric | Operational Meaning |
| --- | --- |
| Saga started/succeeded/compensated/needs-attention | Success, failure, and manual-intervention rates |
| Saga duration `p50/p95/p99` | How long users wait for a final outcome |
| In-flight Sagas by state | How many flows are stuck in `RUNNING`/`COMPENSATING` |
| Step latency/timeout/retry count | Which steps slow down or trigger retry storms |
| Compensation attempts / oldest pending | Unreconciled inventory, funds, or shipments |
| Outbox lag, publish failures, consumer redeliveries | Event pipeline delays or duplicates |
| Operation GET/polling rate and unauthorized attempts | Over-aggressive UI polling or privilege probing |

Returning `202` immediately does not prove workflows complete. Alert on **Sagas non-terminal past SLA**, provide reconciliation dashboards, and enforce audited operator actions for safe resume or compensation.

## 11. Failure-Point Testing

### 11.1. Fault-Injection Matrix

| Failure Point | Behavior to Verify |
| --- | --- |
| Inventory rejects | Payment never authorized; order never confirmed |
| Payment declined after reserve | Exact reservation released and order cancelled; no duplicate side effects |
| Shipping fails after authorize | Payment voided, inventory released, order cancelled |
| Payment times out yet provider authorized | Reconcile/retry with same key; never authorized twice |
| Crash after outbox commit before publish | Publisher recovers and emits event |
| Duplicate `InventoryReserved` event | Never transitions twice; never sends two distinct payment commands |
| Crash after downstream call before persisting | Resumes via external reference/idempotency key |
| Persistent compensation failure | Enters `COMPENSATING`/`NEEDS_ATTENTION`, alerts, never claims compensated |
| Two `POST`s with same idempotency key | One operation and outbox entry; different payload conflicts |
| Tenant B accesses Tenant A's operation | Rejected per policy; zero data leaked |

### 11.2. MockMvc: Verifying `202` and `Location` Contract

With the controller above and Spring Security Test:

```java
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void createOrderReturnsTrackingResource() throws Exception {
    UUID opId = UUID.fromString(
        "11111111-1111-1111-1111-111111111111");

    when(workflow.accept(any(), anyString(), anyString(), any()))
        .thenReturn(new OperationView(
            opId, "CREATE_ORDER", "PENDING",
            "/api/operations/" + opId));

    mockMvc.perform(post("/api/orders")
            .with(jwt())
            .header("Idempotency-Key", "customer-command-1")
            .contentType("application/json")
            .content("""
                {"productId":"22222222-2222-2222-2222-222222222222",
                 "quantity":2}
                """))
        .andExpect(status().isAccepted())
        .andExpect(header().string(
            "Location", "/api/operations/" + opId))
        .andExpect(jsonPath("$.status").value("PENDING"));
}
```

This is a **test snippet** needing `@Test`, `mockMvc`, mocked `workflow`, `TenantResolver` setup, security filter chain, and project imports. `with(jwt())` fits JWT Resource Server configs. If protecting endpoints with session cookies and CSRF, include valid CSRF tokens in tests rather than disabling CSRF to force tests green.

Controller tests cover only the HTTP contract. Integration tests need a real database and controllable fake downstreams:

1. Send two concurrent `POST`s with the same key; unique constraints and transactions produce one operation/outbox.
2. Crash **after commit**, **after sending a command**, and **after receiving a response**; restart workers and prove state recovers.
3. Deliver duplicate and out-of-order events; assert state versions/command keys prevent repeated side effects.
4. Poll `GET` repeatedly; assert no new commands are triggered and only authorized actors can read.
5. Simulate long-running compensation failures; verify alerts, reconciliation, and `NEEDS_ATTENTION`.

Use controllable clocks, fake downstreams, or latches instead of `Thread.sleep()` to construct races. Verify **actual downstream side effects**, not merely message counts.

## 12. Hands-on Exercises

**Exercise 1 — Design a Saga.** An API must reserve inventory, authorize payment, create a shipment, and confirm the order. Draw the state machine, listing commands, outcomes, external references, and compensations per step. Mark the pivot point after which the shipment can no longer be cancelled.

**Exercise 2 — REST Contract.** Write HTTP requests/responses for `POST /api/orders` with `Idempotency-Key`, `202 + Location`; `GET /api/operations/{id}` while `RUNNING`; `SUCCEEDED` with an order link; and `COMPENSATED` with `PAYMENT_DECLINED`. Predict what happens when retrying with matching vs altered payloads.

**Exercise 3 — Ambiguous Timeout.** Payment Provider authorized 500,000 VND, but the response dropped. The Saga did not record `authorizationId`. Propose recovery via command keys and reconciliation lookups; explain why you **must not create a fresh authorization** or declare a clean cancellation while payment status is unknown.

**Exercise 4 — Crash/Restart.** Using Spring Boot, PostgreSQL, an outbox, and an idempotent fake payment service, kill the worker right after sending authorize and before saving state. Restart and prove only one payment side effect exists, the Saga resumes, and clients can still inspect `GET /api/operations/{id}`.

**Exercise 5 — Inventory Race.** Two Sagas concurrently order a product with only 1 unit left. Both operations are created before Inventory responds. Design atomic reservation (conditional update/locks), explain why Sagas do not automatically provide isolation, and determine which Saga must compensate or fail cleanly.

**Self-assessment criteria:** Designs must cover forward steps, compensations, uncertain outcomes, tracking resources, and worker-crash recovery. Any request given `202` must remain trackable/reconcilable; retries and duplicate events must never produce unintended side effects.

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html)
- [Microservices.io — Saga](https://microservices.io/patterns/data/saga.html)
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html)
