# Saga, Compensation, and Handling Failed Workflows on Alibaba Cloud

## 1. Problem Statement: An Order Transaction Does Not Live Inside One Database

An e-commerce application running **Spring Boot on Alibaba Cloud ECS/ACK** has the following services:

- **Order Service:** stores orders in **ApsaraDB RDS/PolarDB**.
- **Inventory Service:** reserves product quantities in a separate RDS instance.
- **Payment Service:** asks the payment gateway to **authorize/hold** funds.
- **Shipping Service:** reserves a delivery slot in the logistics system.
- **Notification Service:** emits events through **ApsaraMQ for RocketMQ** to send email/SMS.
- **Orchestrator:** coordinates execution using **CloudFlow (Serverless Workflow)** and **Function Compute**, or a self-managed orchestration application.

When each service owns its own database or API, you cannot wrap the whole process in a single MySQL **`BEGIN ... COMMIT/ROLLBACK`** transaction. A flow can succeed on three operations and fail on the fourth. In the cloud, failures also take the form of **ambiguous timeouts**, **network partitions**, **duplicate task runs**, **late webhooks**, **aborted workflows**, **resource throttling**, or **temporary dependency outages**. Retrying alone cannot fix every failure, and "rollback" in a Saga **is not equivalent to ACID rollback**.

**Saga** is a pattern for structuring a **sequence of local transactions** paired with **compensating actions** when the flow cannot complete. Instead of holding a global distributed lock across multiple services, a Saga accepts intermediate states and works toward **eventual consistency** through durable progress tracking, retries, compensation, reconciliation, and manual intervention where needed.

This **"Saga, Compensation, and Handling Failed Workflows"** lesson is part of the **API and Workflow Orchestration** chapter of **CLOUD_PROVIDERS_ALIBABA**. It aligns with building and operating Alibaba Cloud systems: accounts/RAM, VPC, ECS/ACK, RDS, OSS, Function Compute, CloudFlow, EventBridge/ApsaraMQ, testing, security, observability, and cost control.

### 1.1. Learning Outcomes

After completing this lesson, learners will be able to:

1. Distinguish **ACID transactions, Sagas, compensation, TCC, outbox/inbox, retries, and distributed locks**.
2. Choose **orchestration** or **choreography** based on step count, complexity, audit/approval needs, and failure domains.
3. Map out a **forward flow and reverse compensation plan**, understanding that compensation is an **inverse business operation**, not turning back time.
4. Manage **durable workflow state**, transaction IDs, step ledgers, idempotency keys, and checks for uncertain outcomes.
5. Use **CloudFlow new FDL** with Task, Retry, Catch, Choice/Fail where appropriate, while distinguishing new vs. legacy syntax.
6. Safely integrate **Function Compute, RocketMQ, EventBridge, RDS, OSS, and external systems**.
7. Handle **transient errors, permanent errors, timeouts, duplicate callbacks, late successes, and partial compensations**.
8. Apply **timeouts, exponential backoff, retry budgets, circuit breakers, DLQs, and human escalation** at the appropriate layers.
9. Measure **business success, saga duration, compensation success, stuck executions, and cost per workflow**.
10. Practice an order Saga with synthetic fault injection, expected outcomes, and sandbox rollback/cleanup.

### 1.2. Knowledge and Environment Boundaries

- Implementation focuses on **CloudFlow new version** (2026 new FDL) and **Function Compute**, yet **Saga is a design pattern**, not an Alibaba Cloud button that automatically resolves all distributed transactions.
- **CloudFlow Retry** only retries the state; **Catch** transitions to a configured error-handling state. CloudFlow **does not automatically supply business compensation** for already-committed steps.
- **Legacy** FDL syntax uses lowercase fields such as **version/type/steps/goto**. **New** FDL uses **`Type: StateMachine`, `SpecVersion`, `StartAt`, `States`, `Next`, `Retry`, `Catch`**. Never mix both versions in the same YAML.
- Function and SQL snippets are **educational samples**; combine them with production SDK/auth, timeouts, IAM, schemas, and policies before deploying.
- Never execute real payment charges, real refund requests, or production inventory deletions to test a Saga.

## 2. Why Traditional ACID Transactions Are Insufficient

### 2.1. A Transaction Only Protects Its Own Resource Scope

Inside **one** MySQL/InnoDB database, a local transaction works:

~~~sql
START TRANSACTION;

UPDATE inventory SET available = available - 1
WHERE sku = 'SKU-DEMO-1' AND available >= 1;

INSERT INTO inventory_reservation (reservation_id, order_id, sku, qty)
VALUES ('res-001','ord-001','SKU-DEMO-1',1);

COMMIT;
~~~

This guarantees **atomicity** when schemas, row locks, constraints, and transaction boundaries are sound. However, if after COMMIT you call a payment gateway API, RDS **has no visibility** into whether the gateway authorized funds. An RDS `ROLLBACK` **cannot refund money, unsend emails, or cancel a partner shipment**.

### 2.2. Why Not Simply Use Distributed XA/2PC?

**Two-phase commit (2PC)/XA** can coordinate protocol-compliant resource managers, provided you accept consensus overhead, held locks/state, coordinator recovery, compatibility limits, and performance impact. External logistics or payment APIs are typically **not XA participants**. Workflows spanning minutes or hours cannot safely hold RDS row locks throughout.

Saga takes another path: **commit each local step**, and if a downstream step fails, run **compensating steps**. This requires handling intermediate states and accepting that there is no instant ACID rollback.

### 2.3. Example of Five Local Transactions

| Forward Step | Local Transaction / Side Effect | Corresponding Compensation |
|---|---|---|
| T1 — `CreatePendingOrder` | RDS Orders: `NEW` → `PENDING` | C1 — `MarkOrderCancelled` |
| T2 — `ReserveInventory` | RDS Inventory: hold 1 SKU | C2 — `ReleaseReservation` |
| T3 — `AuthorizePayment` | Payment gateway holds funds (uncaptured) | C3 — `VoidAuthorization` |
| T4 — `ReserveShipment` | Logistics partner reserves delivery slot | C4 — `CancelShipmentReservation` |
| T5 — `ConfirmOrder` | RDS Orders: `PENDING` → `CONFIRMED` | C5 — Status transition / contract cancellation workflow |

If **T4** fails after T1–T3 committed, flows usually execute **C3 → C2 → C1**. If T4 times out, look up the **shipment reservation ID** first: the partner may have booked the slot despite the lost ACK, requiring **C4** as well. Never drive compensation solely off an HTTP status code.

**Ordering note:** C4, C3, C2, C1 applies **when those forward side effects exist**. Never blindly apply C5 after an order is already `CONFIRMED`; run a dedicated cancellation workflow so active fulfillment/settlement contracts are not broken.

## 3. Essential Terminology and Guarantee Boundaries

| Term | Explanation | Common Mistake |
|---|---|---|
| **Saga ID** | Business workflow identifier durable across retries/replays | Using a per-retry HTTP `requestId` |
| **Local transaction** | ACID state change inside one resource | Calling external APIs inside a long DB transaction |
| **Compensation** | Action creating an inverse business effect to restore invariants | Believing a sent email can be "undone" |
| **Orchestrator** | Component deciding next steps and persisting progress | An in-memory sequential REST controller |
| **Choreography** | Services reacting to emitted/received events independently | No clear owner for the end-to-end flow |
| **TCC** | Try–Confirm–Cancel built around explicit resource reservations | Confusing TCC with refund-after-capture |
| **Idempotency** | Repeating the same keyed request avoids duplicate business effects | Assuming the broker guarantees strictly-once delivery |
| **Inbox/outbox** | Recording inbound/outbound events atomically with local state | Publishing to a broker after DB commit without recovery |
| **Timeout ambiguity** | Wait timed out, yet the side effect may still have executed | Treating timeout = guaranteed failure |
| **Retry budget** | Cap on attempts/duration for retries | Infinite retries taking down a struggling dependency |
| **Compensation ledger** | History of completed steps requiring/undergoing compensation | Storing only the order's latest status enum |
| **Eventual consistency** | Subsystems converge after completion or remediation | Expecting every read screen to reflect truth right after HTTP 202 |
| **Business invariant** | Condition enforced continuously or at convergence | Negative stock, held funds with a lost order |
| **Quarantine/manual review** | State requiring human action when automation is unsafe | Swallowing errors and marking the Saga succeeded |

### 3.1. There Is No "Automatic Global Rollback"

Suppose an "Order Confirmed" email goes out and shipping later fails. Sending a compensating "Order Cancelled" email **does not erase the earlier email**. If payment was already **captured**, refunding may take days, incur fees, and even fail. Always **place hard-to-reverse actions as late as possible**.

### 3.2. `PENDING` Is a Feature, Not a Bug

In a Saga, an API may respond:

~~~json
{
  "orderId": "ord-001",
  "sagaId": "saga-001",
  "status": "PENDING",
  "statusUrl": "/orders/ord-001/status"
}
~~~

HTTP **202 Accepted** means the request was accepted for processing; it does **not** mean the Saga succeeded. Clients and UIs must poll progress or subscribe to **`CONFIRMED`/`CANCELLED`/`NEEDS_ATTENTION`** events instead of displaying "Payment Successful" before the gateway outcome is known.

## 4. Two Saga Models: Orchestration and Choreography

### 4.1. Orchestration — Centralized Coordination

~~~mermaid
flowchart TD
  START["Start Saga\nOrderPending"] --> INV["Reserve Inventory T2"]
  INV --> PAY["Authorize Payment T3"]
  PAY --> SHIP["Reserve Shipment T4"]
  SHIP --> CONF["Confirm Order T5"]
  CONF --> DONE["COMPLETED"]
  SHIP -->|fail| CSHIP["CancelShipment if created"]
  PAY -->|fail| CPAY["VoidAuthorization if created"]
  INV -->|fail| CINV["ReleaseReservation if created"]
  CSHIP --> CPAY
  CPAY --> CINV
  CINV --> CORDER["MarkOrderCancelled C1"]
  CORDER --> END["COMPENSATED or MANUAL_REVIEW"]
~~~

The orchestrator chooses branches and records progress. On Alibaba Cloud, **CloudFlow** can invoke Function Compute or service APIs. Pros: clear end-to-end flow, auditing, branching, timeouts, error handling, and human approvals. Cons: the coordinator holds flow logic and version migrations; without durable journaling, coordinator failures can still obscure business truth.

### 4.2. Choreography — Event-Reactive Services

~~~mermaid
sequenceDiagram
  participant O as Order Service
  participant MQ as ApsaraMQ RocketMQ
  participant I as Inventory
  participant P as Payment
  participant S as Shipping
  O->>MQ: OrderCreated
  MQ->>I: OrderCreated
  I->>MQ: InventoryReserved
  MQ->>P: InventoryReserved
  P->>MQ: PaymentAuthorized
  MQ->>S: PaymentAuthorized
  S->>MQ: ShipmentReservationFailed
  MQ->>P: ShipmentReservationFailed -> VoidAuthorization
  MQ->>I: PaymentVoided -> ReleaseStock
  MQ->>O: InventoryReleased -> CancelOrder
~~~

Choreography avoids a central coordinator by letting services react over an event bus. However, **tracing state and coordinating failures across many consumers is harder**, often causing event-name coupling and "event spaghetti." It requires **correlation/saga IDs, ownership, schema contracts, dead-letter queues/replays, and end-to-end monitoring**. Seeing a failure event alone does not mean compensation finished—verify **`PaymentVoided` and `InventoryReleased`** confirmations too.

### 4.3. Choosing a Model

| Criterion | CloudFlow Orchestration | Event Choreography |
|---|---|---|
| Few steps, single service | Likely overkill | Also likely overkill |
| Many steps, explicit error branches | Visual, straightforward auditing | Logic scattered across services |
| Human approval / waits | Well suited to callback/wait states | Must build custom timers/state coordination |
| Multi-team independent domains | Risk of coupling into coordinator | Teams own consumers; needs strict contracts |
| Failure path analysis | Clear execution history | Cross-MQ tracing/correlation mandatory |
| Versioning in-flight flows | Manage versions and live executions | Maintain event schema backward compatibility |
| Ultra-low latency | Express mode is one option | Broker/API hops add latency |
| High volume & long-running ops | Weigh step transitions/cost, Standard mode | Weigh broker costs and retries |
| Complex compensating side effects | Explicit compensation branches easy to inspect | Saga state must be aggregated from events |

**Practical choice:** for a 4–6 step order flow with a clear business owner, start with **orchestration**. Once multiple independent subsystems communicate over stable contracts, choreography or a **hybrid** (CloudFlow for core order lifecycle, MQ for notifications/analytics) often fits best.

## 5. How Saga Differs from TCC, Transactional Messages, and Jobs

### 5.1. Saga Compensation vs. TCC

**TCC — Try, Confirm, Cancel**:

- **Try:** reserve resources cleanly (e.g., an inventory hold token or payment authorization).
- **Confirm:** finalize consumption of the reserved resource.
- **Cancel:** release the reservation if aborted.

TCC shines when participants natively support **reservation semantics**, clarifying isolation and hold TTLs. Saga is broader: each step is a local transaction that may already have committed, compensated by a **new reverse business action** (refund, cancellation). Not every API with a "delete/cancel" method qualifies as TCC.

### 5.2. What Do RocketMQ Transactional Messages Solve?

**ApsaraMQ for RocketMQ 5.x transactional messages** couple message publishing with one producer's **local transaction** via half-messages and checkbacks. They **do not cover an entire Saga spanning Inventory RDS, a payment gateway, shipping APIs, and OSS**. Developers still must build downstream idempotency, retries, business state guards, and compensation.

### 5.3. Outbox Protects State Transitions, Not Full Sagas

An Order Service transaction can write both:

1. Order status = `PENDING`.
2. Outbox event = `OrderCreated`.

A relay/CDC reads the outbox and retries publishing on broker outages, preventing **DB commit with lost event**. Yet if payment fails after inventory succeeds, you still need **Saga compensation**—an outbox alone cannot roll back earlier steps.

## 6. Designing an Order Saga: State Machine and Business Invariants

### 6.1. Overall Saga Statuses

| Status | Meaning | Valid Next States |
|---|---|---|
| **NEW** | Valid request, not started | `PENDING` |
| **PENDING** | Executing forward steps | `CONFIRMED` / `COMPENSATING` / `NEEDS_REVIEW` |
| **CONFIRMED** | All required forward steps verified | Handed off to fulfillment lifecycle |
| **COMPENSATING** | Rolling back recorded side effects | `COMPENSATED` / `NEEDS_REVIEW` |
| **COMPENSATED** | Required compensations complete; order cancelled | Saga terminal state |
| **NEEDS_REVIEW** | Uncertain outcome or incomplete compensation | Operator resolution |
| **FAILED** | Unrecoverable failure per policy with recorded cause | Controlled manual remediation/restart |

**`FAILED` must never imply "zero side effects remain."** Record failure codes and compensation statuses, or track separate **`forwardStatus` / `compensationStatus` / `businessOutcome`** fields instead of overloading one enum.

### 6.2. Per-Step Status Tracking

| Field | Example | Role |
|---|---|---|
| `saga_id` | `saga-20261129-001` | Cross-service correlation |
| `step_name` | `AUTHORIZE_PAYMENT` | Named business action |
| `step_status` | `NOT_STARTED` / `IN_PROGRESS` / `SUCCEEDED` / `UNCERTAIN` / `FAILED` | Guides progression vs. reconciliation |
| `attempt` | `2` | Tracks retries and enforces limits |
| `idempotency_key` | `saga-id + step-name` | Stable key across retries |
| `external_reference` | `auth-9821` | Enables void, lookup, and reconciliation |
| `result_hash`/reference | SHA-256 of protected output | Verifies matches without logging PII |
| `compensation_name` | `VOID_AUTHORIZATION` | Inverse action if step succeeded |
| `compensation_status` | `NOT_NEEDED` / `PENDING` / `SUCCEEDED` / `FAILED` | Independent compensation tracking |
| `timeout_at` | `2026-11-29T08:15:00Z` | Business deadline |
| `occurred_at`/`updated_at` | UTC timestamp | Auditing and timeout sweeper |
| `owner` / `error_code` | `payment-team` / `GATEWAY_TIMEOUT` | Incident routing |

### 6.3. Four Minimum Invariants

1. **Never deduct stock twice:** one `reservation_id`/`saga_id` deducts inventory at most once.
2. **Never capture before preconditions hold:** capture only after verified readiness states.
3. **Never cancel a captured payment with void:** post-capture requires a dedicated refund workflow with `PENDING_REFUND`.
4. **Never report `CONFIRMED` while any mandatory step is still `UNCERTAIN` or `COMPENSATING`.**

Subsystems may be **temporarily inconsistent**, yet every path must lead explicitly to completion, compensation, or manual review. Defining only `CONFIRMED`/`FAILED` cannot model stuck in-flight jobs.

## 7. Compensation Is Not Turning Back Time

### 7.1. Classifying Side Effects by Compensatability

| Step | Reversible? | Safe Compensation |
|---|---|---|
| Reserve inventory | Usually yes | Release exact reservation token; never increment stock arbitrarily |
| Authorize payment | Usually yes before capture | Void exact authorization ID |
| Reserve shipping slot | Often yes before cutoff | Cancel hold; look up status on timeout |
| Write temporary OSS object | Deletable within owned scope | Delete or versioned rollback by key + checksum without touching others' data |
| Write staging table rows | Usually yes when isolated | Mark invalid / lifecycle-clean rather than uncontrolled `DELETE` |
| Capture funds | Cannot "uncapture" cleanly | **Refund** is a new compensating transaction with fees/latency |
| Send email/SMS | Cannot unsend | Send correction notice and audit |
| Dispatched shipment | Usually cannot cancel immediately | Return Merchandise Authorization (RMA) / return order |

**Compensation must target business identities, not naive arithmetic inverses.** After holding 2 SKUs, call **release by `reservation_id`** rather than unconditionally running `available + 2`: if retried twice, blind `+ 2` invents phantom stock.

### 7.2. Reverse-Order Compensation

If T1 → T2 → T3 → T4 succeed and T5 fails, run **C4 → C3 → C2 → C1**. Each compensation must check:

- Did the forward step **actually create a side effect**?
- Can compensation run **multiple times** safely?
- Did downstream steps depend on the forward output?
- If compensation hits a transient error, should it **retry** or escalate to humans?
- If the side effect is irreversible, what **business remediation** applies?
- Does any cutoff forbid late compensation?

~~~mermaid
sequenceDiagram
  participant W as Workflow/CloudFlow
  participant O as Orders RDS
  participant I as Inventory
  participant P as Payment
  participant S as Shipping
  W->>O: T1 Create PENDING
  O-->>W: OK
  W->>I: T2 Reserve stock
  I-->>W: reservation-001
  W->>P: T3 Authorize payment
  P-->>W: auth-001
  W->>S: T4 Reserve shipping
  S-->>W: Permanent failure
  W->>P: C3 Void authorization auth-001
  P-->>W: Voided
  W->>I: C2 Release reservation-001
  I-->>W: Released
  W->>O: C1 Mark CANCELLED
  O-->>W: COMPENSATED
~~~

**Only compensate steps that may have produced side effects**; if payment never authorized, C3 is a no-op. **However**, if payment timed out after silently authorizing, C3 must look up and void by **idempotency key or external reference** rather than assuming nothing happened.

### 7.3. Compensation Must Be Idempotent

For inventory reservations:

- Attempt 1 calls `ReleaseReservation(reservation_id)` successfully, then the workflow crashes before recording `SUCCEEDED`.
- Attempt 2 retries with the same `reservation_id` and must return "already released" without crediting stock a second time.
- If `reservation_id` does not exist: verify whether it was **never reserved** (safe no-op) or lost/corrupted (`NEEDS_REVIEW`).
- If the reservation was already **`CONSUMED`/`SHIPPED`**: forbid release and route to return/adjustment workflows.

Design `POST /reservations/{id}/release` with idempotency keys and state guards rather than `POST /inventory/+2`.

### 7.4. Compensation Can Fail

Suppose `VoidAuthorization` hits HTTP 503. Never immediately mark the Saga `COMPENSATED`. Transition to **`COMPENSATION_PENDING`** or **`NEEDS_REVIEW`**, then:

1. Retry transient failures within policy.
2. Look up payment state via idempotency/external ID if responses are ambiguous.
3. Once budgets exhaust, file an incident/ticket without clearing failure state.
4. Decide whether stock can be released independently while payment void awaits recovery.
5. Continue safe independent compensations to limit damage while retaining **pending liabilities**.
6. Reconcile after recovery and close the Saga only when all conditions settle.

**There is no guarantee every compensation eventually succeeds**, especially if third-party authorizations expire, accounts lock, or regional outages occur.

## 8. Ordering Steps to Minimize Compensation Cost

### 8.1. Put Hardest-to-Reverse Steps Last

Recommended sequence:

1. **Validate** order, tenant, schema, and quotas (zero side effects).
2. **Reserve inventory** (releasable).
3. **Authorize payment** (hold before capture, voidable).
4. **Reserve shipping slot** (cancellable before pickup cutoff).
5. **Confirm/capture** once prerequisites pass.
6. **Publish notifications** after final state is durable, backed by outbox.

Even here, **capture** carries refund friction; if business rules permit capturing only once stock is packed, reflect that explicitly. Never assume instant free refunds.

### 8.2. When Can Steps Run in Parallel?

Read-only inventory checks and shipping quotes **can run in parallel**, whereas running **reserve inventory** and **authorize payment** in parallel means one branch may finish late after the other fails. Wait for deterministic outcomes on both branches before compensating.

~~~mermaid
flowchart TD
    A["Start parallel reservations"] --> I["Inventory reserve"]
    A --> P["Payment authorize"]
    I --> JOIN["Join / reconcile outcomes"]
    P --> JOIN
    JOIN --> CHK{"Both confirmed?"}
    CHK -->|Yes| NEXT["Confirm order"]
    CHK -->|No or timeout| WAIT["Inspect both results including late success"]
    WAIT --> COMP["Void existing auth, release existing reservation"]
    COMP --> FIN["COMPENSATED or NEEDS_REVIEW"]
~~~

A **Parallel branch failing** does not stop sibling branches from committing. Because CloudFlow stop/cancel is best-effort, query external resources before transitioning the Saga to `CANCELLED`.

### 8.3. Business-Deadline-Aligned Timeouts

| Step | Request Timeout | Retry Budget | Illustrative Business Deadline |
|---|---:|---|---|
| Reserve inventory | 2–3s | 2–3 transient tries | 30s |
| Authorize payment | 5–10s | Per provider idempotency | 2 min |
| Reserve shipping | 3–5s | Per provider | 2 min |
| Confirm order | 2–3s | Internal retry | 3 min |
| Void/Release | Service-dependent | May exceed forward step | Escalate after 5 min |

**These figures are illustrative, not Alibaba Cloud limits.** Owners must approve budgets accounting for gateway timeouts, SLOs, hold expirations, and total time = **execution + backoff + callbacks + compensation**.

## 9. Error Classification: Not Every Error Should Retry

### 9.1. Decision Matrix

| Error Class | Examples | Action |
|---|---|---|
| Transient network | FC timeout to RDS, HTTP 503 | Bounded retry, then query state |
| Throttling/quota | `FC.ResourceThrottled`, RocketMQ quota | Backoff + jitter; lower concurrency |
| Permanent validation | Bad schema, missing `orderId` | Fail fast with zero side effects |
| Business rejection | Out of stock, card declined | Compensate prior steps; mark rejected |
| Timeout ambiguous | Payment authorize timeout | Query provider by idempotency key before void/retry |
| Retryable conflict | RDS deadlock / optimistic version conflict | Brief transaction retry with backoff |
| Security violation | Tenant mismatch, invalid token | Never retry blindly; audit/quarantine |
| Parallel branch failure | Inventory fails while payment runs | Join/inspect completion states, then compensate |
| Compensation failure | Void/Release returns 503 | Retry then move to `NEEDS_REVIEW` |
| Workflow stopped | Operator called `StopExecution` | Check external tasks for side effects; sweeper |
| Duplicate invocation | HTTP retry, MQ redelivery | Idempotency keys + DB unique constraints |
| Late callback | Payment success after `CANCELLED` | Reconcile and void/refund/alert per policy |
| Poison message | Unsupported event schema version | Send to valid DLQ and repair |

**Rule:** classify errors before retrying; retrying a **non-self-healing data fault** only inflates latency and cost.

### 9.2. Retry, Catch, Compensation, and DLQ Are Distinct

- **Retry:** re-runs **the same action** for errors likely to clear quickly.
- **Catch:** after retries exhaust, transitions execution to **another state** (such as `BeginCompensation`).
- **Compensation:** an idempotent **inverse business action**.
- **DLQ:** dead-letter queue storing unprocessable broker messages; **not a Saga rollback state**.
- **Manual review:** human intervention when states are ambiguous or auto-recovery is unsafe.

A Saga may employ all five mechanisms, provided each tier enforces an **independent retry budget** so **CloudFlow retry × FC async retry × MQ retry × HTTP SDK retry** cannot multiply into hundreds of calls.

## 10. Timeouts and Uncertainty: "No ACK" Does Not Mean "Nothing Happened"

### 10.1. Two Real Outcomes of a Timeout

~~~mermaid
sequenceDiagram
  participant W as CloudFlow
  participant F as Payment Function
  participant G as Payment Gateway
  W->>F: Authorize(saga-001)
  F->>G: HTTP POST with stable idempotency key
  G-->>F: authorization-9821 created
  Note over F,W: Function timed out before returning output
  W-->>W: FnF.TaskTimeout or retry or catch
  W->>G: Lookup by merchant reference / key
  G-->>W: AUTHORIZED auth-9821
  W->>G: VoidAuthorization(auth-9821)
  G-->>W: VOIDED
~~~

If **no lookup API exists** and the response disappears, the system cannot know whether funds were held. Never immediately mark "Payment FAILED" and cancel blindly. Transition to **`UNCERTAIN` → `NEEDS_REVIEW`** and reconcile via webhooks, statements, or scheduled jobs after an appropriate grace window.

### 10.2. Idempotency Keys Must Be Stable

Derive keys from the business operation:

~~~text
sagaId:     saga-20261129-001
operation:  AUTHORIZE_PAYMENT
key:        saga-20261129-001:AUTHORIZE_PAYMENT:v1

Retry 1: same key
Retry 2: same key
Intentional re-execution creates a new operation version: reconcile first
~~~

Never generate a **fresh random request ID per retry** against a payment gateway, or the provider may treat each retry as a new charge. Scope keys by **tenant/merchant/account** and verify provider key-retention windows rather than assuming infinite memory.

### 10.3. Race Conditions: Forward Steps Can Finish Late After Compensation Starts

Suppose `PaymentAuthorize` times out, the Saga starts Voiding, and a delayed `Authorized` webhook arrives. Prevent races using:

- **State version / CAS:** once state is `COMPENSATING`, refuse transitioning backward to `AUTHORIZED`.
- **Fencing tokens / execution attempts:** downstream accepts only valid execution versions.
- **External reference lookup:** target the exact authorization ID that was created.
- **Pending-compensation reconciliation:** on a late success callback, confirm the auth was voided or schedule a new void task.
- **Never mark `DONE` while liabilities remain:** refuse `CONFIRMED` if payment, stock, and shipping disagree.

Use **optimistic locking** in RDS (`saga_id` + `version` / state guard); never trust HTTP callback arrival order as business order.

### 10.4. Timeouts Across Layers

| Timeout | What It Actually Means | Auto-Cancels Side Effect? |
|---|---|---|
| HTTP client connect timeout | Failed to connect within deadline | Does not prove request never arrived |
| HTTP read timeout | Response wait exceeded limit | **No** |
| Function Compute invocation timeout | Runtime stopped before replying | External API may have committed |
| CloudFlow Task Timeout | Workflow received no success in time | Uncertain; reconcile |
| CloudFlow overall Timeout | Execution exceeded business/runtime limit | Does not roll back prior steps |
| MQ visibility timeout | Message becomes visible for redelivery | Prior worker may still be running |
| Provider hold expiry | Reservation/payment hold expired | Must query authoritative state |

When timers stack, the **shortest timeout** aborts before the provider returns, provoking duplicate retries. Align timeout budgets from API Gateway/ALB/CloudFlow through FC to third parties, paired with idempotency.

## 11. Durable Saga Journal: Progress Must Survive Restarts

### 11.1. Minimal RDS Schema

~~~sql
-- Sandbox MySQL/InnoDB database only; never run directly in production.
CREATE TABLE saga_instance (
  saga_id VARCHAR(128) NOT NULL PRIMARY KEY,
  order_id VARCHAR(128) NOT NULL,
  status VARCHAR(40) NOT NULL,
  version BIGINT NOT NULL DEFAULT 0,
  deadline_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_saga_order (order_id)
) ENGINE=InnoDB;

CREATE TABLE saga_step (
  saga_id VARCHAR(128) NOT NULL,
  step_name VARCHAR(80) NOT NULL,
  forward_status VARCHAR(32) NOT NULL,
  compensation_status VARCHAR(32) NOT NULL DEFAULT 'NOT_NEEDED',
  attempt_count INT NOT NULL DEFAULT 0,
  operation_key VARCHAR(255) NOT NULL,
  external_reference VARCHAR(255) NULL,
  error_code VARCHAR(100) NULL,
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (saga_id, step_name),
  UNIQUE KEY uk_step_operation (operation_key)
) ENGINE=InnoDB;
~~~

**Add for production:** `tenant_id`, data masking, encryption, audit retention, ownership/region, outbox table, lookup indexes, partitioning/TTL, and credential rotation policies. Never store card tokens, card numbers, or raw PII in `saga_step`.

### 11.2. Optimistic Transitions

~~~sql
-- Update only when still in the expected status and version.
UPDATE saga_instance
SET status='COMPENSATING', version=version+1
WHERE saga_id='saga-20261129-001'
  AND status='PENDING'
  AND version=3;

-- Check ROW_COUNT on the same connection immediately after UPDATE.
SELECT ROW_COUNT() AS affected_rows;
~~~

In **MySQL**, `ROW_COUNT()` must be queried immediately after `UPDATE` on **the same connection**. If `affected_rows=0`, re-read current state to decide between retry, duplicate, or conflict—never overwrite regardless of version. Never hold an open DB transaction while waiting minutes for FC to invoke external APIs.

### 11.3. The Journal Is Not Just Logging

CloudFlow keeps service execution history, yet the **business ledger** serves different goals:

- Look up the Order by **`saga_id`** when an HTTP call fails even though the workflow kept running.
- Identify **which steps produced side effects** and hold the external references needed to compensate.
- Prevent running compensation twice when operators restart workflows.
- Reconcile with RDS/partners after workflow history expires or metadata is incomplete.
- Record **manual review** decisions and approvers.
- Guard invariants when concurrent executions or callbacks race on one order.

Never store full JSON payloads or secrets inside CloudFlow state inputs/outputs. Pass only **IDs, statuses, checksums, and references**; fetch sensitive fields from private RDS/OSS under strict authorization.

### 11.4. Keep Journal Writes Atomic with Local Business Effects

Suppose Inventory Service keeps `inventory_reservation` and `inbox_event` in one RDS database. A handler should:

1. Start a local transaction.
2. `INSERT` the idempotency key into `inbox` (unique constraint).
3. Check available quantity and reservation state.
4. Reserve stock and `INSERT` the reservation record.
5. Write the Saga step result/reply outbox **within the same transaction if sharing the DB**.
6. `COMMIT`.
7. Return the reference/ACK to the orchestrator.
8. If the response is lost, retry with the same key and return the stored reservation ID.

If the Saga journal lives in a separate DB from the committed resource, there is **no automatic cross-DB atomicity**; rely on outbox/reconciliation and **`UNCERTAIN`** states instead of assuming dual commits succeed atomically.

### 11.5. Keep Compensation Status Independent

A `saga_step` table can show:

~~~text
step=RESERVE_STOCK
forward_status=SUCCEEDED
compensation_status=SUCCEEDED

step=AUTHORIZE_PAYMENT
forward_status=SUCCEEDED
compensation_status=FAILED
error_code=PAYMENT_GATEWAY_503

saga_instance.status=NEEDS_REVIEW
~~~

Never mark the whole Saga `COMPENSATED` while one compensation step remains failed. Successful `ReleaseStock` does not imply `PaymentVoid` succeeded; operators must inspect every outstanding **liability**.

## 12. CloudFlow (Serverless Workflow) as Orchestrator on Alibaba Cloud

### 12.1. What CloudFlow Solves

**CloudFlow** manages workflow state and execution on Alibaba Cloud. Flows compose Task, Choice, Parallel/Map, Wait, Succeed/Fail states, and Retry/Catch rules. Tasks can invoke **Function Compute** or integrated Alibaba Cloud APIs, while persisting execution history and step progress per product capabilities.

Reference architecture:

~~~mermaid
flowchart LR
    USER["User / Client"] --> GATE["API Gateway / ALB"]
    GATE --> ORDER["Spring Boot Order API\nRDS PENDING + outbox"]
    ORDER --> START["StartExecution\nsagaId/orderId"]
    START --> FLOW["CloudFlow execution\nstate machine"]
    FLOW --> FC["Function Compute\nbusiness adapters"]
    FC --> RDS["RDS/PolarDB\nSaga journal + local TX"]
    FC --> PAY["Payment provider API"]
    FC --> SHIP["Logistics API"]
    FC --> OSS["OSS / encrypted evidence"]
    FLOW --> MQ["ApsaraMQ / EventBridge\nstatus events"]
    FLOW -.-> OBS["CloudMonitor + SLS/ARMS"]
    MQ --> WORKER["ACK/ECS consumers\nidempotent inbox"]
~~~

**CloudFlow's role:** decide paths and retry/catch transitions, and persist execution state. **Function Compute / Service role:** enforce business invariants, write local transactions, call external APIs, and run compensation. **RDS Saga Journal role:** maintain durable business/side-effect state sufficient to recover independently of workflow execution history.

### 12.2. New FDL vs. Legacy FDL

Per Alibaba Cloud docs updated 03/2026, CloudFlow upgraded its FDL:

| Purpose | Legacy FDL | New FDL |
|---|---|---|
| Flow declaration | `type: flow` | **`Type: StateMachine`** |
| Version | `version: v1` | **`SpecVersion: v1`** |
| Steps | `steps` | **`States`** and **`StartAt`** |
| Next step | `goto` | **`Next`** |
| Input data | `inputMappings` | **`InputConstructor`** |
| Output data | `outputMappings` | **`OutputConstructor`** |
| Loop | `foreach` | **`Map`** |
| Retry scaling | `multiplier` | **`BackoffRate`** |
| Error fields | `error`/`cause` | **`Code`/`Detail`** |

**Never mix syntaxes:** older docs contain lowercase legacy FnF YAML. This lesson uses **new FDL `Type: StateMachine`**; if converting an older Console flow, use the migration tool and verify inside Workflow Studio before editing.

### 12.3. State Types and Where Error Handling Belongs

| State | Role | Saga Notes |
|---|---|---|
| **Task** | Calls FC or service APIs | Attach Retry/Catch per error class |
| **Choice** | Branches on state/result | Distinguish verified success from unknown |
| **Parallel** | Runs branches concurrently | One failing branch does not undo side effects in siblings |
| **Map** | Loops over item lists | Compensate per item; keep per-item ledger |
| **Wait** | Pauses for duration/callback | Never hold RDS transactions open |
| **Pass** | Reshapes/passes data | Does not replace writing business state |
| **Succeed** | Ends in success | Only once all invariants pass |
| **Fail** | Ends in failure | Can carry `NEEDS_REVIEW` or `SAGA_COMPENSATED` codes |

**Pitfall:** CloudFlow Retry/Catch apply to **Task, Parallel, and Map** per docs. Whole-flow timeouts or `StopExecution` require a complementary **operator/sweeper**; never expect every abnormal termination to enter a compensation branch automatically.

## 13. New CloudFlow FDL Example: Inventory Reservation and Payment Saga

The example below illustrates **orchestration flow** across reserving inventory, authorizing payment, confirming the order, and compensating. It assumes the **Order was durably created as `PENDING` before `StartExecution`**, and each FC adapter queries the Saga journal by `sagaId` with proper idempotency and permissions.

~~~yaml
# New CloudFlow FDL (2026). Use strictly with SANDBOX FC functions.
# Replace ARN placeholders with real region/account ARNs and proper roles.
Type: StateMachine
Name: order-saga-009
SpecVersion: v1
Description: Reserve, authorize and compensate a demo order
Timeout: 900
StartAt: ReserveStock
States:
  - Type: Task
    Name: ReserveStock
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/reserve-stock/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.ResourceExhausted
          - FC.InternalServerError
        Description: retry transient reserve errors
        MaxAttempts: 2
        IntervalSeconds: 2
        BackoffRate: 2
        MaxBackoffSeconds: 8
    Catch:
      - Errors:
          - FnF.ALL
        Description: reserve failed or its outcome is uncertain
        OutputConstructor:
          reason: RESERVE_FAILED
        Next: ReleaseStockIfPresent
    Next: AuthorizePayment

  - Type: Task
    Name: AuthorizePayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/authorize-payment/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.ResourceExhausted
        Description: retry before invocation only
        MaxAttempts: 2
        IntervalSeconds: 3
        BackoffRate: 2
    Catch:
      - Errors:
          - FnF.ALL
        Description: reconcile possible authorization and compensate
        OutputConstructor:
          reason: AUTHORIZE_FAILED_OR_UNCERTAIN
        Next: VoidAuthorizationIfPresent
    Next: ConfirmOrder

  - Type: Task
    Name: ConfirmOrder
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/confirm-order/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: confirm outcome uncertain; inspect before any refund
        OutputConstructor:
          reason: CONFIRM_UNCERTAIN
        Next: RecordManualReview
    Next: Finished

  - Type: Task
    Name: VoidAuthorizationIfPresent
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/void-auth-if-present/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: bounded void retry
        MaxAttempts: 3
        IntervalSeconds: 5
        BackoffRate: 2
    Catch:
      - Errors:
          - FnF.ALL
        Description: leave liability for manual investigation
        Next: RecordManualReview
    Next: ReleaseStockIfPresent

  - Type: Task
    Name: ReleaseStockIfPresent
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/release-stock-if-present/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: release or inventory status unknown
        Next: RecordManualReview
    Next: MarkCancelled

  - Type: Task
    Name: MarkCancelled
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/mark-order-cancelled/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Catch:
      - Errors:
          - FnF.ALL
        Description: status update failed
        Next: RecordManualReview
    Next: CompensationFinished

  - Type: Task
    Name: RecordManualReview
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/record-manual-review/LATEST
      invocationType: Sync
      body.$: $Context.Execution.Input
    Next: ManualFailure

  - Type: Fail
    Name: ManualFailure
    Code: SAGA_NEEDS_REVIEW
    Detail: Saga requires reconciliation or manual compensation
    End: true

  - Type: Fail
    Name: CompensationFinished
    Code: SAGA_COMPENSATED
    Detail: Forward operations cancelled by compensations
    End: true

  - Type: Pass
    Name: Finished
    End: true
~~~

### 13.1. What This Example Demonstrates

- After **`ReserveStock`**, if reservation status is unsure, **`ReleaseStockIfPresent`** must **look up** and release idempotently rather than incrementing stock blindly.
- After **`AuthorizePayment`**, on failure/timeout, **`VoidAuthorizationIfPresent`** checks authorization by stable key before voiding, returning a safe no-op if none exists.
- After **`ConfirmOrder`**, a timeout could mean the **order actually committed `CONFIRMED`**; the sample transitions to **`NEEDS_REVIEW`** instead of auto-voiding payment. Production flows can insert an FC `ReconcileOrderConfirmation` state plus Choice to continue or compensate.
- **`RecordManualReview`** must write a durable state/ticket. If it also fails, the CloudFlow execution fails, so a **periodic sweeper** still detects unclosed Sagas in RDS.
- **`CompensationFinished`** uses a **`Fail`** state so engine metrics separate business cancellations from happy completions. A `Fail` state here does not imply compensation failed; the Saga journal records the true business outcome.
- **CloudFlow has no built-in awareness of your Saga journal**; FC functions must implement the actual checks and state updates. Naming a function `IfPresent` does not automatically make it idempotent.

### 13.2. What One YAML File Alone Does Not Guarantee

- That FC functions exist, ARNs match, and RAM roles hold invocation permissions.
- That the Saga journal updates **atomically with local transactions** (or reconciles when split across stores).
- Zero duplicate side effects when FC/CloudFlow retries or operators restart workflows.
- That Catch does not turn a business decline into transient retries.
- That total deadlines and retries preserve `sagaId` for clients.
- That callback/payment responses undergo signature validation.
- That step outputs **exclude secrets/PII** and conform to schemas.
- That manual review has an owner/on-call rotation, durable ticket queue, and remediation plan.
- Resource cleanup and deletion of lab artifacts upon completion.

### 13.3. `InputConstructor`/`OutputConstructor` Pitfalls

**CloudFlow new FDL** passes **Input, Output, Context, and Global** scopes. A Task's Catch block can construct a fresh output; **a failed Task produces no normal success output**. Without **Catch `OutputConstructor`**, downstream steps may lack error details. This example pulls original inputs from **`$Context.Execution.Input`**, while **Catch `OutputConstructor.reason`** supplies metadata for observation/branching. Never assume a Task preserves all input fields automatically through arbitrary mappings.

Common Task parameter pattern:

~~~yaml
Parameters:
  resourceArn: acs:fc:{regionId}:{accountId}:functions/myfunction/LATEST
  invocationType: Sync
  body.$: $Context.Execution.Input
~~~

When passing **`reservationId`/`authorizationId`**, retrieve them from the **RDS Saga journal** or use `Input`/`Output` constructors validated in Workflow Studio. Never put payment tokens or customer data into Execution input because execution history can be read by operators.

## 14. CloudFlow Retry and Catch: Order, Errors, and Boundaries

### 14.1. Retry Is Always Evaluated Before Catch

Per official **CloudFlow Error handling** docs updated 03/2026:

1. A Task/Parallel/Map throws an error.
2. Evaluate **Retry** rules in declared order.
3. On match, retry per **`MaxAttempts`, `IntervalSeconds`, `BackoffRate`, `MaxBackoffSeconds`**.
4. Once retries are exhausted, evaluate **Catch** rules in declared order.
5. Transition to the matching **`Next`** state; if none match, fail the execution per runtime semantics.

**Place specific rules ahead of `FnF.ALL`** so validation errors are never retried accidentally. Only configure retries for errors **safe to re-invoke**; ambiguous payment timeouts require idempotency + lookup before retrying.

### 14.2. Separate Retry and Catch Example

~~~yaml
Retry:
  - Errors:
      - FC.ResourceThrottled
      - FC.ResourceExhausted
    Description: temporary capacity retry
    MaxAttempts: 3
    IntervalSeconds: 2
    BackoffRate: 2
    MaxBackoffSeconds: 16
Catch:
  - Errors:
      - FnF.TaskTimeout
    Description: timeout may have caused external side effect
    OutputConstructor:
      reason: TIMEOUT_UNCERTAIN
    Next: ReconcileExternalOutcome
  - Errors:
      - FnF.ALL
    Description: other failures
    OutputConstructor:
      reason: UNKNOWN_ERROR
    Next: RecordManualReview
~~~

Here **`ReconcileExternalOutcome`** and **`RecordManualReview`** must exist as states in a real flow. Never paste an isolated snippet expecting it to deploy directly.

### 14.3. Mapping Error Codes to Business Logic

| Error | Recommended Handling | Retry by Default? |
|---|---|---|
| **FC.ResourceThrottled** | Lower rate/concurrency, backoff | Yes if safe |
| **FC.ResourceExhausted** | Quota/capacity; use budget/backoff | Bounded |
| **FC.InternalServerError** | Transient internal failure | Yes if idempotent |
| **FC.Unknown** | Unclassified function error | Not blindly |
| **FnF.TaskTimeout** | Task missed deadline | **Reconcile first** if side-effectful |
| **FnF.Timeout** | Whole-flow timeout | Sweeper/manual review; Catch may not run |
| **FnF.ALL** | Catch-all | Place last only |
| **Payment.Declined** | Business rejection | No retry; compensate |
| **Inventory.InsufficientStock** | Out of stock | No retry; mark terminal |
| **Order.InvalidTenant** | Access violation | No retry; security audit |
| **Payment.GatewayTimeout** | Unknown whether auth succeeded | Lookup, idempotency, then decide |

**Custom error names** work only when functions/adapters throw or map the matching error code to CloudFlow. Never assume an HTTP 200 carrying an error JSON body triggers Catch automatically: adapters must convert **business failures** into state errors or explicit Choice branches.

## 15. Choosing the Right CloudFlow Integration Mode Per Step

New CloudFlow supports three integration modes:

| Mode | When to Use | Caveat |
|---|---|---|
| **`RequestComplete`** | Short APIs, synchronous Function Compute | Response does not verify completion if FC merely enqueued async |
| **`WaitForSystemCallback`** | Supported async cloud jobs notifying completion | Stopping execution may not stop underlying job |
| **`WaitForCustomCallback`** | External systems / human approvals / task token callbacks | Protect token; handle duplicate/late callbacks and timeouts |

### 15.1. `RequestComplete`

Task calls FC synchronously, waits for the response, and advances. Only use when the function **completes the business action and persists its journal durably** before returning success. If it just publishes an event and exits, the Saga proves only **enqueue accepted**, not that payment or stock succeeded.

### 15.2. `WaitForSystemCallback`

For async jobs able to report completion automatically. Per 2026 docs, stopping the workflow triggers only a **best-effort** cancel of the underlying job. An uncancelled job continues running, **accruing charges**, and can commit side effects after compensation began. Maintain **task identity, cancellation tokens, state reconciliation, and budgets**.

### 15.3. `WaitForCustomCallback`

The orchestrator passes a **task token** to an external worker (ECS/ACK) or human approval UI and waits for **`ReportTaskSucceeded`/`ReportTaskFailed`**. Design checklist:

1. Transmit tokens strictly over authenticated channels—never put them in public URLs or logs.
2. Have workers commit local transactions and durable outboxes/results.
3. Bind callbacks to **`sagaId + stepName + attempt/fencing version`**.
4. Reject or guard late callbacks after timeout/cancellation so orders never flip back to `CONFIRMED`.
5. Make duplicate callbacks idempotent.
6. Run a sweeper over journals/job states to catch missing callbacks into `NEEDS_REVIEW`.
7. For human approvals, record approver, timestamp, decision, and deadlines; never accept expired tokens.

### 15.4. Never Call Third-Party APIs Bypassing Security

CloudFlow supports **`HTTP:Request`** in specific integrations, yet payment APIs need credential management, mTLS/TLS, tenant isolation, idempotency, and auditing. Often a **Function Compute adapter** should enforce policy, input validation, and secrets retrieval. Never store raw gateway secrets in FDL Parameters or execution history.

### 15.5. Standard Mode vs. Express Mode

Per **CloudFlow Standard mode and Express mode** updated 03/2026:

| Aspect | Standard Mode | Express Mode |
|---|---|---|
| Purpose | Long-running durable workflows | High-throughput/low-latency API orchestration |
| Documented max duration | **1 year** | **5 minutes** |
| Execution | Asynchronous; persists every step | Synchronous; returns on completion |
| Delivery | **At-least-once**; steps may run more than once | Retries system errors; client needs retry policy |
| Callback modes | `RequestComplete`, `WaitForSystemCallback`, `WaitForCustomCallback` | **`RequestComplete` only** |
| Execution history | Full history via APIs | History/query capabilities vary by release |
| Saga fit | Approvals, slow shipping, recovery across outages | Short Sagas finishing within seconds/minutes |

Because Section 13's FDL sets **`Timeout: 900` seconds (15 minutes)**, select **Standard mode**—pasting it into 5-minute-capped Express mode fails. **In Standard Sagas, idempotency is mandatory** because recovery can re-run steps. Any workflow using callbacks from ACK/ECS or humans also requires Standard mode. Verify regional quotas and duration caps prior to deploy.

## 16. Local RDS Transactions: Safe Inventory Reserve and Release

### 16.1. Inventory Reservation Schema

Bind each reservation to **`saga_id + sku`** to guarantee a single side effect per order line. Multi-SKU orders require locking or per-item ledger rows.

~~~sql
-- Execute in sandbox database only.
CREATE TABLE inventory_balance (
  sku VARCHAR(64) PRIMARY KEY,
  on_hand BIGINT NOT NULL,
  reserved BIGINT NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE inventory_reservation (
  saga_id VARCHAR(128) NOT NULL,
  sku VARCHAR(64) NOT NULL,
  qty BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
     ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(saga_id, sku)
) ENGINE=InnoDB;

INSERT INTO inventory_balance (sku, on_hand, reserved)
VALUES ('SKU-DEMO-1', 10, 0);
~~~

**Never allow negative or zero quantities**; validate inputs prior to SQL and guard concurrency. Add constraints on balance columns alongside conditional updates to prevent overselling.

### 16.2. Reserve — Two Steps Inside One RDS Transaction

~~~text
INPUT: sagaId, sku, qty > 0
BEGIN TRANSACTION
  INSERT inventory_reservation(sagaId,sku,qty,'PENDING')
      -- On duplicate primary key:
      -- read prior reservation; same qty & status HELD => idempotent success
      -- differing qty => conflict/manual review
  UPDATE inventory_balance
      SET reserved=reserved + qty
      WHERE sku=? AND on_hand-reserved >= qty
  IF affected_rows != 1:
      ROLLBACK => business outcome OUT_OF_STOCK
  UPDATE inventory_reservation
      SET status='HELD'
      WHERE saga_id=? AND sku=? AND status='PENDING'
  COMMIT
OUTPUT: reservation key (sagaId, sku)
~~~

**Rule:** `INSERT PENDING` and the balance update share one transaction, so if the `UPDATE` fails, the reservation row rolls back automatically. Under concurrent duplicate requests, the primary key blocks the second row; handlers wait or inspect the existing row after the transaction. With **multiple line items**, enforce deterministic lock ordering to prevent deadlocks and roll back the whole order if any SKU is short.

### 16.3. Release — Exactly-Once Compensation

~~~text
INPUT: sagaId, sku
BEGIN TRANSACTION
  SELECT reservation FOR UPDATE WHERE saga_id=? AND sku=?
  IF reservation missing:
      classify never-reserved vs data inconsistency
  IF status='RELEASED':
      COMMIT => idempotent success
  IF status='HELD':
      UPDATE inventory_balance SET reserved=reserved-qty
      WHERE sku=? AND reserved >= qty
      UPDATE reservation SET status='RELEASED'
      COMMIT => compensation success
  IF status='CONSUMED'/'SHIPPED':
      ROLLBACK => cannot release; manual process
~~~

**Never** run a bare `UPDATE balance SET reserved=reserved-qty` without checking reservation state. If CloudFlow retries a release whose response timed out after commit, `reserved` would drop twice. Pairing **`SELECT ... FOR UPDATE` with `RELEASED` status** turns duplicates into safe no-ops.

### 16.4. Why Compensation Needs State Guards and Constraints

Another worker may **confirm inventory** after reserve before compensation runs. Once status becomes `HELD` → `CONSUMED`, releasing cannot restore availability without corrupting shipped stock. Enforce versioning/fencing, workflow ownership, and cancellation cutoffs. If holds carry an auto-expire TTL scheduler, release and expiration must share one atomic state transition.

### 16.5. Illustrative Java Spring Boot Service Method

Using Spring transactions and JDBC to illustrate idempotency (excluding REST controller, repository/exception classes, and DI setup):

~~~java
// Assumes Spring Boot 3.x with injected JdbcTemplate.
// Never wrap external HTTP payment or CloudFlow calls inside @Transactional.
@Transactional
public void releaseStock(String sagaId, String sku) {
    Reservation r = repository.findForUpdate(sagaId, sku);
    if (r == null) {
        throw new UnknownReservationException(sagaId);
    }
    if ("RELEASED".equals(r.status())) {
        return; // Duplicate compensation safely handled.
    }
    if (!"HELD".equals(r.status())) {
        throw new InvalidReservationStateException(r.status());
    }
    int updated = jdbc.update(
        "UPDATE inventory_balance SET reserved=reserved-? " +
        "WHERE sku=? AND reserved>=?",
        r.qty(), sku, r.qty()
    );
    if (updated != 1) {
        throw new InconsistentInventoryException(sku);
    }
    int changed = jdbc.update(
        "UPDATE inventory_reservation SET status='RELEASED' " +
        "WHERE saga_id=? AND sku=? AND status='HELD'",
        sagaId, sku
    );
    if (changed != 1) {
        throw new OptimisticLockingFailureException("State changed");
    }
}
~~~

**Precondition:** `repository.findForUpdate` executes **`SELECT ... FOR UPDATE`** on the active transaction connection, and thrown `RuntimeException`s roll back per Spring settings. An **unknown reservation** may be treated as a safe no-op only if the journal proves the step never ran—never assume missing rows are always benign.

## 17. Third-Party Payment Authorization and Compensation

### 17.1. Authorize vs. Capture

| Action | Effect | Compensation |
|---|---|---|
| **Authorize/hold** | Reserves funds temporarily | Void/release hold before capture |
| **Capture** | Executes real settlement | New refund transaction (latency + fees) |
| **Void** | Cancels uncaptured authorization | Cannot apply to captured payments |
| **Refund** | Returns captured funds | May stay pending, fail, or get rejected |
| **Lookup** | Checks status by reference/idempotency key | Read-only; crucial after timeouts |

If a gateway offers **only immediate charge**, compensation requires complex refunds, so owners should prefer **authorize-then-capture** where supported.

### 17.2. Timeout-Resilient Adapter Pseudocode

~~~java
// Illustrative pseudocode, NOT a vendor client SDK.
PaymentResult authorizePayment(Saga s) {
    String key = s.sagaId() + ":AUTHORIZE_PAYMENT:v1";
    PaymentRecord previous = repository.findPaymentByOperationKey(key);
    if (previous != null && previous.isAuthorized()) return previous.asResult();

    try {
        // Same idempotency key on every retry.
        PaymentResult response = paymentGateway.authorize(
            s.orderId(), s.totalVnd(), key);
        repository.storeAuthorizationState(s.sagaId(), key, response);
        return response;
    } catch (HttpTimeoutException uncertain) {
        PaymentResult confirmed = paymentGateway.lookupByKey(key);
        if (confirmed.isAuthorized()) {
            repository.storeAuthorizationState(s.sagaId(), key, confirmed);
            return confirmed;
        }
        if (confirmed.isDefinitelyNotCreated()) {
            throw new RetryableGatewayException("No authorization yet");
        }
        repository.markStepUncertain(s.sagaId(), "AUTHORIZE_PAYMENT");
        throw new NeedsReconciliationException("Payment outcome uncertain");
    }
}
~~~

Some payment providers **lack lookup-by-key** or have eventual consistency on queries. In that case, mark `UNCERTAIN` and await signed webhooks or reconciliation rather than sending a new key.

### 17.3. Only Void When State Permits

~~~text
voidPaymentIfPresent(sagaId):
  lookup payment operation key / authorization ID
  if NONE and source confirms never created:
      return SAFE_NOOP
  if AUTHORIZED:
      void authorization with stable compensation key
      verify VOIDED or wait for signed callback
      return SUCCESS
  if ALREADY_VOIDED:
      return IDEMPOTENT_SUCCESS
  if CAPTURED:
      return NEEDS_REFUND_WORKFLOW (not VOIDED)
  if UNKNOWN:
      return NEEDS_REVIEW (do not mark compensated)
~~~

**Never report `Payment.CAPTURED` as Void `SUCCESS`** merely to advance the workflow. Captured payments require a dedicated **refund Saga** with RDS ledgers/outboxes and customer updates.

### 17.4. Late Webhooks

Suppose the Saga enters `COMPENSATING` and an `Authorized` webhook arrives 30 seconds late. The adapter must:

1. Verify webhook signature and timestamp to block replays.
2. Map the external ID to the exact `sagaId`/tenant/merchant.
3. Log an audit event and update the journal via **CAS/version checks**.
4. If the Saga is `COMPENSATING`/`COMPENSATED` and an auth exists, issue a void (or refund if captured).
5. Never flip a Saga back to `PENDING`/`CONFIRMED` solely because a late webhook says "success."
6. Alert ops if the user saw `CANCELLED` while a hold remains open.

## 18. Designing HTTP APIs for Sagas: Never Return Misleading Semantics

### 18.1. Starting a Saga Should Not Block on All Services

Example endpoint:

~~~http
POST /v1/orders
Authorization: Bearer <access-token>
Idempotency-Key: order-client-8831
Content-Type: application/json

{
  "cartId": "cart-demo-001",
  "shippingOption": "STANDARD"
}
~~~

After authenticating/authorizing the tenant, the server writes a `PENDING` order + outbox row in RDS and triggers CloudFlow via `StartExecution` or a worker:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord-demo-001
Content-Type: application/json

{
  "orderId": "ord-demo-001",
  "sagaId": "saga-demo-001",
  "status": "PENDING",
  "pollAfterSeconds": 2
}
~~~

**202 means request accepted**, not Order `CONFIRMED`. On client retries matching **`Idempotency-Key + tenant + request fingerprint`**, return the existing order/saga; if the payload changed under the same key, return a conflict error instead of creating a second order. Design `ExecutionName` to prevent spawning two Sagas for one order.

### 18.2. `GET` Status and Uncertain States

~~~http
GET /v1/orders/ord-demo-001
Authorization: Bearer <access-token>
~~~

~~~json
{
  "orderId": "ord-demo-001",
  "sagaId": "saga-demo-001",
  "status": "NEEDS_REVIEW",
  "lastUpdatedAt": "2026-11-29T08:30:00Z",
  "actionableByCustomer": false,
  "message": "We are verifying the transaction status."
}
~~~

Never expose **internal `paymentGatewayError`/ARNs/AccessKeys/stack traces** on public APIs. Clients receive safe statuses and next-step messaging while on-call engineers inspect restricted observability systems.

### 18.3. Isolate Operational Endpoints

Actions like **`POST /internal/sagas/{id}/retry`**, **`compensate`**, **`force-close`**, and **`replay`** require:

- Private/internal network access, RBAC, and multi-party approval when touching money or inventory.
- Current state/version (CAS) validation, business invariants, and idempotency.
- Ticket IDs, actor/reason auditing, and capped retry budgets.
- Rate limits and restricted production access.
- Never use `DELETE /orders/{id}` as a "rollback" API—deleting history breaks reconciliation.

Align timeouts across API Gateway, ALB, MSE Gateway, and Spring Security with the **asynchronous lifecycle**: timeouts can happen after `PENDING` committed, so clients must query by `Idempotency-Key` or `orderId` rather than submitting a new charge.

## 19. EventBridge, RocketMQ, Outbox/Inbox, and Saga Choreography

### 19.1. Outbox Protects Publishing from the Database

Common Order Service bug:

~~~text
UPDATE orders SET status='PENDING'; COMMIT
PUBLISH OrderCreated TO RocketMQ
          ↑ Broker timeout or process crash
=> Order exists, yet the Saga never starts.
~~~

**Transactional outbox** solves this by writing inside one local transaction:

~~~sql
-- Sandbox illustrative schema only.
CREATE TABLE outbox_event (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(128) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
  publish_attempts INT NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

In the same transaction that creates the `PENDING` order, **`INSERT` into `outbox_event`** with `SagaStarted`/`OrderCreated`. A publisher/CDC reads pending rows, publishes to RocketMQ/EventBridge, and marks `PUBLISHED` after broker ACK. If the ACK is lost, retries may publish **duplicates**, so consumers need **inbox idempotency**.

### 19.2. Inbox Protects Consumers Against Duplicates

~~~sql
CREATE TABLE inbox_event (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
~~~

A consumer writes the **inbox row and business update** in one local transaction. If the broker redelivers after DB commit before ACK, the primary key prevents duplicate side effects. Never use a separate Redis `SETNX` outside the RDS transaction expecting atomicity: if Redis succeeds and RDS rolls back, future retries skip valid events.

### 19.3. Saga Event Envelope

~~~json
{
  "eventId": "evt-123",
  "sagaId": "saga-demo-001",
  "orderId": "ord-demo-001",
  "eventType": "InventoryReserved",
  "schemaVersion": 1,
  "step": "RESERVE_STOCK",
  "operationKey": "saga-demo-001:RESERVE_STOCK:v1",
  "occurredAt": "2026-11-29T08:15:00Z",
  "traceId": "trace-demo-123",
  "payload": {
    "reservationId": "res-demo-001",
    "status": "HELD"
  }
}
~~~

Fields **`eventId`, `sagaId`, `operationKey`, `schemaVersion`, `occurredAt`, `traceId`** enable deduplication, routing, and reconciliation. Exclude raw card data, full user profiles, access tokens, and plaintext secrets because events pass through **retries, DLQs, and logs**.

### 19.4. How RabbitMQ, Kafka, and RocketMQ Differ on Failures

| Product | Consumption Progress | Retry / DLQ | Relationship to Saga |
|---|---|---|---|
| **ApsaraMQ for RocketMQ 5.x** | Consumer group progress, Push `SUCCESS`/`FAILURE` or Simple ACK | Group retries; **Retain DLQ** may be off by default | Protects event delivery; does not compensate workflows |
| **ApsaraMQ for Kafka** | Committed offsets per partition/group | App/framework retry/DLQ topics | Commit after local TX; deduplicate |
| **ApsaraMQ for RabbitMQ** | AMQP ACK/NACK | Queue DLX, TTL/retry policies | No Kafka-style retained offset resets |
| **EventBridge** | Event bus/rule/delivery results | Per-target delivery retries/DLQs per config | Triggers/publishes events; does not replace Saga journal |
| **Message Integration task** | Task-level status | Dedicated retry/DLQ policy | Do not confuse with RocketMQ consumer retries |
| **Function Compute async invocation** | FC task result/status | Async retries/destinations | Distinct from CloudFlow Retry |

**ApsaraMQ retry ≠ Saga compensation.** A consumer retry merely re-attempts **the same message handler**, unaware that the broader Order switched to `COMPENSATING` or another system already refunded. Consumers must check **Saga state/version** prior to mutating state.

### 19.5. Three Stacked Retry Layers

Suppose a CloudFlow Task calls Function Compute, FC calls a payment API, and FC configures HTTP SDK retries. If:

- CloudFlow `MaxAttempts` = 3,
- HTTP client retries = 3,
- Message Integration trigger retries = 3,

a single logical action can be attempted far more often than expected: in an illustrative worst case, **`3 × 3 × 3 = 27` attempts** before counting callbacks/timeouts. Set an **end-to-end budget**, deadlines, stable operation keys, and one primary retry owner.

Per 2026 Function Compute docs, **synchronous invocations do not auto-retry**, whereas **asynchronous invocations have default retries for application errors**, and custom triggers apply their own policies. Never assume those defaults match CloudFlow Task Retry, and never blanket-enable retries on non-idempotent payment operations out of fear of lost requests.

## 20. Securing Sagas on Alibaba Cloud

### 20.1. Layered Permissions

| Layer | Identity / Permissions | Rule |
|---|---|---|
| **API Gateway/ALB** | JWT/OIDC/caller identity, throttling | Authenticate tenant before starting a Saga |
| **CloudFlow** | Execution RAM role | Only invoke required FC functions and APIs |
| **Function Compute** | Function execution role | Minimum RDS/Secrets/OSS/MQ rights |
| **RDS/PolarDB** | DB user/schema grants | Order service cannot arbitrarily mutate payment tables |
| **ApsaraMQ RocketMQ** | RAM for cloud + instance ACLs for clients | Scope producers/consumers to exact topics/groups |
| **OSS** | Bucket/prefix policies, private ACLs, KMS | Store evidence under retention; never public |
| **Secrets** | Secrets Manager/KMS integration | Never embed gateway passwords or AccessKeys in FDL |
| **External callbacks** | Signatures/mTLS/nonces/timestamps | Never trust a callback solely because it carries `sagaId` |
| **Operations** | RBAC, MFA, approvals, auditing | Reset/replay/force-compensate require accountable owners |

**The RAM role allowing CloudFlow to invoke FC does not grant SQL access to RDS or RocketMQ client ACLs.** Provision each resource plane separately, and configure VPC access for FC to reach private RDS endpoints rather than opening public RDS ingress for testing.

### 20.2. Protecting Workflow Inputs and Outputs

CloudFlow execution history stores **state inputs, outputs, and error contexts** viewable by operators with history read access. Therefore:

- Pass only **non-sensitive `sagaId`, `orderId`, `tenantId`, operation keys**, and references.
- Exclude **card PANs, CVVs, full street addresses, OAuth bearer tokens, signed raw payloads, and pre-signed OSS URLs**.
- Keep sensitive attributes inside private RDS/OSS fetched by authorized FC adapters.
- Mask logs/traces, cap retention, and audit read access.
- When PII erasure is legally required, account for copies in MQs, DLQs, CloudFlow histories, SLS, and OSS.

### 20.3. Blocking Forged Callbacks and Cross-Tenant Sagas

An attacker must never be able to submit `PaymentAuthorized` against another tenant's `sagaId`. Verify **HMAC signatures, certificates, issuers, `amount`/`currency`/`orderId`, merchant accounts, timestamps/nonces, and replay windows**, hashing external references in logs. Valid signatures still must pass **current Saga state/version checks** so late events cannot hijack cancelled transactions.

### 20.4. Least-Privilege Operational Roles

- **Developer:** reads redacted dev/test logs; cannot `ForceComplete` in production.
- **On-call:** inspects progress, files review tickets, and runs safe runbook retries.
- **Payment operator:** approves bounded voids/refunds under audit.
- **Platform admin:** manages CloudFlow/FC/RAM policies without reading raw customer data.
- **Auditor:** inspects history and approval records without accessing gateway secrets.

**Force-closing a Saga** is a financial/inventory state change that can strand holds or corrupt stock—never bundle it under generic "Admin" privileges.

## 21. Observability, SLOs, and Recovery Evidence

### 21.1. What CloudFlow Provides Out of the Box

CloudFlow 2026 CloudMonitor metrics include:

- **`ExecutionsStarted` / `ExecutionsSucceeded` / `ExecutionsFailed` / `ExecutionsTimedOut`**.
- **`StateTransitions`** (or Step Transformation Count in some views).
- **`ExecutionExecTimeMs`** / flow execution duration.
- Per-state execution history: start/end, allowed input/output, errors/causes.
- CloudFlow Console Execution Records and CloudMonitor alarms.

These track **workflow engine health**, not verified business completion. A workflow can mark `Succeeded` on HTTP 200 while a buggy adapter never committed RDS or partner updates.

### 21.2. Custom Business Saga Metrics to Instrument

| Metric | Example Labels | What It Detects |
|---|---|---|
| `saga_started_total` | `flow`, `tenant_class`, `version` | Throughput, duplicate starts |
| `saga_confirmed_total` | `flow`, `business_type` | Real completions |
| `saga_compensated_total` | `reason`, `version` | Business cancellations |
| `saga_needs_review_total` | `errorClass`, `owner` | Unresolved liabilities |
| `saga_stuck_count` | `state`, `age_bucket` | Sagas past deadline |
| `saga_duration_seconds` | `p50`/`p95`/`p99` | End-to-end SLO |
| `step_duration_seconds` | `stepName`, `outcome` | Bottlenecks |
| `step_retry_total` | `stepName`, `errorClass` | Retry storms |
| `compensation_failed_total` | `stepName`, `provider` | Stuck compensations |
| `unknown_external_outcome_total` | `provider`, `age_bucket` | Uncertain payments/bookings |
| `outbox_pending_age_seconds` | `sourceService` | Outbox publishing lag |
| `inbox_deduped_total` | `consumerName` | Duplicate deliveries |
| `finance_reconciliation_mismatch` | `payment`/`currency` | Integrity drift |
| `dlq_untriaged_age_seconds` | `eventType` | Unhandled dead letters |

**Never place high-cardinality fields like `sagaId`, `orderId`, `userId`, or payment references into metric labels.** Put them in **traces/logs** with bounded retention while aggregating metrics by flow/version/errorClass.

### 21.3. Cross-Service Tracing

~~~mermaid
flowchart LR
   API["HTTP POST /orders\ntraceId + sagaId"] --> CF["CloudFlow execution"]
   CF --> F1["FC ReserveStock\nstepId + attempt"]
   CF --> F2["FC AuthorizePayment\nstepId + attempt"]
   F1 --> RDS["RDS local TX + journal"]
   F2 --> P["Payment API + external reference"]
   CF --> MQ["RocketMQ event status"]
   MQ --> ECS["ACK/ECS consumer\ninbox dedupe"]
   API -.-> OBS["SLS / ARMS / CloudMonitor"]
   CF -.-> OBS
   F1 -.-> OBS
   F2 -.-> OBS
   ECS -.-> OBS
~~~

Emit structured logs carrying **`traceId`, `sagaId`, masked `orderId`, `stepName`, `attempt`, hashed `operationKey`, state transitions, `errorClass`, and `duration`**. Keep raw payment payloads and PII out of distributed traces viewable by operators.

### 21.4. Illustrative SLOs

| Internal SLO | Example Target | Verification Method |
|---|---|---|
| Order Saga completion | 99.9% `CONFIRMED` or `COMPENSATED` within 5 min | RDS saga journal + business status |
| Uncertain payment triage | 100% assigned owner/ticket within 10 min | `NEEDS_REVIEW` queue |
| Compensation coverage | 100% forward side effects dispositioned | Step ledger reconciliation |
| Duplicate stock deductions | 0 | Inventory reservation invariants |
| Failed compensations | Within 24h error budget | Alerts + reconciliation |
| Manual review backlog | Zero items untriaged > 1h | Ticket queue age |
| Outbox delivery | 99% of events < 30s | Outbox age + MQ ACKs |
| Secret exposure | 0 raw tokens/PII in logs | Security scans / audits |

These targets are **examples**, not CloudFlow SLAs. Business owners set deadlines matching payment gateways, carriers, and compliance. **A Saga marked `COMPENSATED` two days late** may be state-consistent yet still **breach SLO**, so measure duration end-to-end.

### 21.5. Prioritize Alerts Around Business Liability

- Surge in **`ExecutionsFailed`/`TimedOut`** or drop in success ratio.
- Rising **`NEEDS_REVIEW`** cases with unvoided payment authorizations.
- **`Compensation stuck`** in `VoidAuthorization` > 5 minutes.
- **`Outbox pending`** growing during a broker outage.
- **Late callbacks** arriving after `CANCELLED`.
- **Mismatches** between `Orders CONFIRMED` and `InventoryReservation`/`PaymentCapture`.
- **Spikes in `StateTransitions`** after a deployment (signaling retry loops or branching bugs driving up costs).

A green **"workflow executions succeeded"** dashboard is never enough; combine **RDS journals + partner reconciliation + CloudFlow metrics**.

## 22. Costs: CloudFlow, Function Compute, and Compensation

### 22.1. Orchestration Spend Goes Beyond CloudFlow Fees

| Category | Billing Drivers | Recommendation |
|---|---|---|
| **CloudFlow** | Executed **step transitions**, pay-as-you-go | Eliminate noisy loops/retries; version workflows |
| **Function Compute** | Invocations, duration/memory, mode resources | Avoid multi-minute waits inside sync FC calls |
| **RDS/PolarDB** | Instance, storage, I/O, connection pools, backups | Keep local transactions brief |
| **RocketMQ/EventBridge** | Instances, messages, retention, deliveries | Deduplicate outbox/inbox; size DLQ retention |
| **ACK/ECS** | Pods/nodes scaling under load | Bound concurrency; configure VPC paths cleanly |
| **OSS** | Storage, API requests, network | Persist minimal evidence with lifecycle expiry |
| **SLS/ARMS/CloudMonitor** | Log/trace/metric ingestion and alerts | Sample, mask, and bound retention |
| **Secrets Manager/KMS** | Secret API calls and keys | Cache responsibly; rotate regularly |
| **Third-party payment/shipping** | API calls, holds, refund/cancel fees | Never retry non-idempotently |
| **Human review / incidents** | Engineering/ops time | Cut ambiguous outcomes with clear runbooks |

**Never monitor only the CloudFlow line item.** A retry-loop bug costing \$2 in CloudFlow transitions can trigger \$2,000 in gateway fees or severe inventory drift.

### 22.2. CloudFlow Reference Pricing (2026)

Official **CloudFlow Billing Overview** updated **15/06/2026** documents:

- **Pay-as-you-go**, metered by **step transitions**.
- **5,000 free transitions/month/account** as reference quota.
- **0.25 USD / 10,000 transitions** thereafter as **reference pricing** (actual commercial rates vary by account and region).
- Each branch inside **Parallel** counts transitions separately; **Choice** counts only the executed branch.
- Integrated FC/MaxCompute/OSS/RDS services are **billed separately**.

Assuming 100,000 Sagas/month averaging **9 step transitions/Saga**:

\[
N_{\text{transitions}}=100000\times 9=900000
\]

\[
C_{\text{CloudFlow,ref}}=
\frac{\max(900000-5000,00)}{10000}\times0.25
=22.375\ \mathrm{USD/month}
\]

This covers **only reference CloudFlow transition fees**, excluding FC, RDS, MQ, partner fees, logging, networking, taxes/discounts, and mode specifics. Always quote production spend using **region/account pricing tables at purchase time**.

### 22.3. How Retries and Compensation Shift Transition Counts

If a nominal Saga uses 5 steps while a failed payment Saga adds 2 retries + VoidPayment + ReleaseStock + MarkCancelled + ManualReview/Fail, average transitions climb with **error rates and path depth**. No static "price per Saga" holds when retries, branches, and callbacks fluctuate.

Optimization checklist:

1. **Fail fast** input validation before starting a Saga.
2. Sequence easily reversible steps before costly ones.
3. Never retry validation/permanent errors.
4. Enforce bounded backoff and per-error **retry budgets**.
5. Persist idempotency to keep duplicate calls from multiplying side effects.
6. Use parallel execution **only where state reconciliation is rock-solid**.
7. Keep workflow state payloads slim using RDS/OSS references.
8. Alert on sudden rises in **`StateTransitions` per execution**.

### 22.4. Capacity Planning Around the Weakest Downstream

If ingress hits **1,000 Sagas/minute** and each authorizes payment while the gateway caps at **10 authorizations/s**, sustainable throughput caps at **600 Sagas/minute** absent contract upgrades. Adding 100 FC instances will not hit 1,000/min—it creates throttling and retry storms.

Backlog grows whenever:

\[
\lambda_{\mathrm{incoming}}>\mu_{\mathrm{completed}}
\]

At 1,000 incoming/min vs. 600 completed/min, backlog swells by **400 Sagas/min**. Solve with **admission control, rate limits, queue buffering, waiting business states, or provider capacity upgrades**, never just scaling the orchestrator.

### 22.5. Stopping Executions Can Still Incur Charges

Per CloudFlow Service Integration Modes, stopping a **`WaitForSystemCallback`** job attempts only **best-effort cancellation**; the underlying EMR/MaxCompute/FC batch job can keep executing and billing. Maintain manual cleanup procedures for external jobs, temporary OSS objects, and financial reconciliation.

## 23. Runbook for Investigating a Failed Saga

### 23.1. Safety First Before Remediation

Suppose at 12:05 an alert fires: Saga **`saga-001`** moved to **`NEEDS_REVIEW`** after `AuthorizePayment` timed out. Operator steps:

1. Confirm **`saga_id`, `order_id`, tenant, environment, region, and workflow version**.
2. Inspect canonical business state first, not just CloudFlow execution state.
3. Read execution history by **state/time/error**, alongside redacted FC logs/traces (no raw PII).
4. Inspect Saga journal **forward/compensation statuses** and external references.
5. Query the payment gateway by idempotency key/authorization ID and inspect inventory reservations.
6. Classify side effects as committed, ambiguous, or irreversible.
7. Choose **safe retry, compensate, await webhook, or manual intervention**.
8. Block **concurrent retries/replays** using CAS/leases/fencing.
9. Log a change ticket and obtain owner approval for monetary/stock updates.
10. Execute small, rate-limited actions and inspect outcomes.
11. Reconcile across stores and close only once every liability is resolved/tracked.
12. Document the incident and tune tests/alert thresholds.

**Never:** reset all MQ offsets to latest, delete production saga ledger rows, force-confirm unpaid orders, trigger unkeyed duplicate refunds, or patch DB rows directly just to turn dashboards green.

### 23.2. Operational Decision Tree

~~~mermaid
flowchart TD
    A["Saga FAILED / TIMED_OUT / NEEDS_REVIEW"] --> Q{"Can failed step outcome be verified?"}
    Q -->|No| L["Lookup external reference\nwait signed callback/reconcile"]
    L --> U{"Outcome now clear?"}
    U -->|No| M["NEEDS_REVIEW\nowner ticket + deadline"]
    U -->|Yes| B["Choose action based on state"]
    Q -->|Yes| B
    B --> S{"Forward side effects intact?"}
    S -->|Yes| C["Continue/confirm if allowed"]
    S -->|No| D["Compensate verified steps\nreverse order"]
    D --> E{"All compensations confirmed?"}
    E -->|Yes| F["COMPENSATED\nreconcile and close"]
    E -->|No| M
    C --> V["Validate invariant, status, audit"]
~~~

### 23.3. Read-Only Investigation Queries on RDS

~~~sql
-- Read-only queries on authorized database.
SELECT saga_id, order_id, status, version, deadline_at, updated_at
FROM saga_instance
WHERE saga_id='saga-001';

SELECT step_name, forward_status, compensation_status,
       attempt_count, external_reference, error_code, updated_at
FROM saga_step
WHERE saga_id='saga-001'
ORDER BY updated_at;
~~~

Use a **read replica** for broad reporting where safe, but query the primary (or confirm replication lag) during active incidents demanding fresh state. Never print sensitive payment tokens into SLS or support tickets.

### 23.4. Engine Completion Differs from Business Closure

| CloudFlow Execution | RDS Saga State | Interpretation |
|---|---|---|
| `Succeeded` | `CONFIRMED` | Normal completion with invariants satisfied |
| `Failed` (`CompensationFinished` Fail state) | `COMPENSATED` | **Business safely cancelled**; count in cancellation metrics |
| `Failed` | `NEEDS_REVIEW` | Remaining ambiguity or unresolved liability |
| `TimedOut` | `PENDING` | **Stuck**; sweeper must investigate |
| `Aborted` | `COMPENSATING` | Stopping execution did not prove side effects stopped |
| `Succeeded` | `PENDING` | **Contract/adapter bug**; investigate immediately |
| `Failed` | `CONFIRMED` | `ConfirmOrder` likely committed before lost response; verify ledger/partner |

Therefore alert on **combined execution state + business state** rather than treating every `ExecutionsFailed` metric tick as an unhandled outage.

## 24. Common Failure Matrix and Remediations

| Symptom | Likely Cause | Inspection & Remediation |
|---|---|---|
| Two orders for one POST | Client retried after HTTP timeout without idempotency | Enforce request fingerprint and unique order keys |
| Two payment authorizations | Retried with different idempotency keys | Reconcile gateway; enforce stable operation keys |
| Stock reserved twice | Duplicate reservation without unique constraint | Enforce RDS reservation state + inbox PK |
| Stock released twice | Non-idempotent release logic | Key releases by reservation ID + state guard |
| Payment authorized while Order `CANCELLED` | Lost ACK timeout, late callback | Query/void authorization; flag `NEEDS_REVIEW` |
| Payment captured yet Void reported "success" | Adapter treated `CAPTURED` as voidable | Route to separate refund Saga |
| CloudFlow Retries firing excessively | Broad Retry rules or stacked retry layers | Throttle, classify errors, enforce total budget |
| Catch runs without `sagaId` | Failed Task emits no normal output | Use `InputConstructor`/`OutputConstructor`/`Context` + journal |
| Workflow `Succeeded` while Order `PENDING` | FC returned early without committing | Enforce commit-before-ACK handlers and business state gates |
| Order `CONFIRMED` despite shipping failure | Callback race / missing CAS | Apply optimistic version + invariant checks |
| Compensation stalled at Void | Payment gateway outage | Bounded retries, `NEEDS_REVIEW`, operator handling |
| FC/EMR still running after `StopExecution` | Cancellation is best-effort | Cancel underlying jobs explicitly; reconcile side effects |
| Empty DLQ despite lost events | `Retain DLQ` disabled, premature ACK, publish error | Enable outbox, traces, and proper DLQ retention |
| Late callback "resurrects" a cancelled Saga | Missing state/version check | Reject/remediate stale callbacks with fencing |
| `MANUAL_REVIEW` items sit untouched for days | Missing sweeper, owner, or alerts | Run periodic age/severity sweeps |
| RDS deadlocks reserving multiple SKUs | Inconsistent lock acquisition order | Sort SKU lock order; keep short TX retries |
| API returned HTTP 200 on failed step | App returned 200 with error JSON | Map business faults to thrown errors or Choice states |
| Cannot locate old Saga | Short workflow log retention without business ledger | Keep durable business ledger and audit retention |
| Unexpected spike in FC costs | Retry storms hammering external APIs | Apply rate limits, backoff, and circuit breakers |
| Secrets leaked in traces | Oversized payloads / raw response logging | Redact logs, rotate secrets, run security incident |
| New flow version breaks running Sagas | Renamed states/schemas/contracts | Version workflows/adapters cleanly |
| Refund and stock release collide | Unclear compensation dependency order | Define explicit per-step ledger and compensation order |
| Parallel branch commits after failure | Best-effort cancel; detached external jobs | Inspect all sibling branches; compensate late commits |
| FC cannot reach private RDS | Bad VPC/ENI/SG/allowlist config | Fix private networking with least privilege |
| EventBridge fires workflow twice | At-least-once delivery/retries | Stable `eventId` + inbox + deterministic `ExecutionName` |
| Replay fixes bug but double-charges | Minted new key instead of reusing operation key | Preserve stable operation key and reconcile |

### 24.1. Invariant-Driven Triage Flow

If a customer reports "my card was charged but my order is still pending," never start by forcing completion. Follow this order:

1. **Payment lookup** by merchant reference.
2. **Order RDS state** and version.
3. **Saga journal** step statuses, timeouts, and compensations.
4. **CloudFlow execution history** to locate the lost ACK.
5. **Idempotency** records and signed provider webhooks to rule out duplicates.
6. Decide whether to **continue the Saga** (if all invariants still hold) or **void/refund** (if cancelled).
7. Close the ticket once both systems reconcile and update the user accurately.

## 25. Pre-Production Saga Testing: Beyond the Happy Path

### 25.1. Mandatory Test Matrix

| Test | Fault Injection | Expected Outcome |
|---|---|---|
| Happy path | None | `CONFIRMED`, zero compensation |
| Inventory rejected | Insufficient stock | C1 cancels order; payment never called |
| Payment declined | Explicit provider rejection | `ReleaseStock`, Order `CANCELLED` |
| Payment timeout before side effect | Auth never created | Lookup `NONE`, no-op void, release stock |
| Payment timeout after authorize | Provider created auth; ACK lost | Lookup auth, Void, Release |
| Confirmation ambiguous | DB committed; FC response timed out | `NEEDS_REVIEW`/lookup; no blind auto-void |
| Compensation transient 503 | Void #1 fails, Void #2 succeeds | No double void; `COMPENSATED` |
| Compensation permanent failure | Void cannot complete | `NEEDS_REVIEW` with ticket and owner |
| Duplicate `StartExecution` | Two HTTP POSTs share idempotency key | Single Order/Saga |
| Duplicate consumer event | MQ redelivery after DB commit | Inbox skips; zero extra side effects |
| Late webhook | `Authorized` arrives during `COMPENSATING` | Zero state reversal; reconciled/voided |
| Parallel branch late completion | Payment succeeds after inventory failed | Delayed auth voided; zero leaked hold |
| Workflow `StopExecution` | Stop mid-external FC call | Verifies external work isn't assumed cancelled |
| Region/network outage | FC loses reachability to RDS/Payment | Bounded retries, manual review, DR path |
| Rate limiting | Payment 429 / FC throttle | Backoff and bounded concurrency |
| RDS deadlock | Retryable TX conflict | Brief local TX retry; no duplicate reserve |
| Expired Saga | Exceeds flow deadline | Sweeper flags and reconciles side effects |
| Schema version upgrade | Old Saga running across new deploy | Backward compatibility and version pinning |

### 25.2. Test HTTP Timeouts Both Ways

In sandbox, build a mock payment adapter supporting:

- **`FailBeforeCommit`:** times out before recording authorization.
- **`CommitThenLoseResponse`:** creates `auth-xxx` cleanly, then drops the ACK.
- **`PermanentDecline`:** returns an explicit decline code.
- **`Success`:** creates auth and returns reference.
- **`DuplicateRequest`:** same idempotency key returns the original auth.
- **`LateCallback`:** sends `Authorized` webhook after timeout or during `COMPENSATING`.

Both timeout modes exhibit **identical external symptoms** yet demand opposite recovery decisions; testing only `FailBeforeCommit` lets non-idempotent bugs slip into production.

### 25.3. Testing Non-Rollback Compensations

If mock payment is **`CAPTURED`**, Void must return **`CannotVoidCapturedPayment`** instead of faking success. The Saga must enter a separate **refund flow** or `NEEDS_REVIEW`. For already-sent notifications, test issuing a correction notice and audit row rather than attempting deletion.

### 25.4. Correctness Under Concurrency

- Fire 2 concurrent requests sharing `orderId`/`idempotencyKey`.
- Call `ReleaseStock` twice with the same reservation ID.
- Deliver `Authorized` and `Void` callbacks out of order.
- Trigger retries while an operator runs manual compensation.
- Enable ACK/FC autoscaling and kill a worker between DB commit and ACK.
- Verify CAS/version checks and unique constraints block double effects.
- Reserve multiple SKUs concurrently with differing input orders to verify deadlock safety.

**Criterion:** zero doubled side effects, valid terminal states, every hold explained in the journal, zero "orphan" Sagas.

### 25.5. Security Checks

1. Tenant A user cannot read Tenant B's Saga.
2. Forged/unsigned webhooks are rejected.
3. FC execution roles lack broad delete permissions on OSS buckets.
4. Standard users cannot invoke internal manual retry or force-compensate endpoints.
5. Gateway secrets never appear in CloudFlow histories or SLS logs.
6. DLQ readers lack arbitrary PII query access without business need.
7. Error logs capture triage metadata only.
8. Audit logs preserve who/what/when for approved compensations.

## 26. Hands-On Lab: Mock Order Saga on CloudFlow + Function Compute

**Objective:** deploy or simulate a Saga with **`ReserveStock` → `AuthorizePayment` → `ConfirmOrder`** and compensations **`VoidAuthorizationIfPresent` → `ReleaseStockIfPresent` → `MarkCancelled`**, proving **happy path, timeout after side effect, duplicate requests, and failed compensation**.

### 26.1. Scope, Permissions, and Cost Controls

| Resource | Requirement |
|---|---|
| Alibaba Cloud account | **Sandbox** with approved owner, budget, and region |
| CloudFlow | Permissions to create flows/`StartExecution` and inspect history |
| Function Compute | Mock functions with least-privilege invocation roles |
| Database | Lab RDS MySQL or simulated transactional DB (never production) |
| Messaging | Optional; RocketMQ/EventBridge if desired |
| Monitoring | CloudMonitor and redacted sandbox logs |
| IAM/Networking | Private RDS endpoint, FC VPC access, Secrets Manager if used |
| Data | **Synthetic** `orderId`, `sku`, and `amount` only; never live gateways |
| Cost cap | Limits on executions, retries, FC concurrency, and retention |
| Cleanup | Delete strictly lab-created resources without touching shared assets |

If cloud provisioning permissions are unavailable, complete it as a **tabletop/paper exercise** filling out expected state transitions, SQL, and FDL error analysis—never ask users to paste AccessKeys into chat.

### 26.2. Lab Diagram and Mock APIs

~~~mermaid
flowchart TD
    START["StartExecution\nsagaId=saga-lab-001"] --> RS["FC ReserveStock"]
    RS --> PAY["FC AuthorizePayment (mock)"]
    PAY --> CONF["FC ConfirmOrder"]
    CONF --> HAPPY["CONFIRMED"]
    RS -->|fail or uncertain| RELEASE["FC ReleaseStockIfPresent"]
    PAY -->|fail or uncertain| VOID["FC VoidAuthorizationIfPresent"]
    VOID --> RELEASE
    RELEASE --> CANCEL["FC MarkCancelled"]
    CANCEL --> COMP["COMPENSATED"]
    VOID -->|compensation fail| REVIEW["NEEDS_REVIEW"]
    RELEASE -->|compensation fail| REVIEW
    CONF -->|unknown| REVIEW
~~~

**Mock adapters** read and mutate state in **sandbox RDS**; `ReserveStock` enforces unique reservation keys, mock payment uses stable operation keys, and `Void`/`Release` are idempotent. `ConfirmOrder` updates business status without charging real money.

### 26.3. Data Preparation

Create **`saga_instance`**, **`saga_step`** (Section 11), **`inventory_balance`**, and **`inventory_reservation`** (Section 16) in sandbox RDS, plus a mock payment table:

~~~sql
CREATE TABLE payment_mock_authorization (
  operation_key VARCHAR(255) NOT NULL PRIMARY KEY,
  saga_id VARCHAR(128) NOT NULL,
  amount_vnd BIGINT NOT NULL,
  auth_status VARCHAR(30) NOT NULL,
  auth_reference VARCHAR(128) NOT NULL UNIQUE,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

-- Run only on clean empty lab tables:
INSERT INTO inventory_balance(sku,on_hand,reserved)
VALUES ('SKU-DEMO-1',10,0);
~~~

**Note:** assign a fresh `sagaId`/`orderId` per test run rather than blindly running `INSERT`/`DELETE` on shared tables. Record the baseline `on_hand=10, reserved=0`. Production requires a full `orders` table and tenant indexes, though this lab may represent order state via `saga_instance`.

### 26.4. Mock Function Compute Handlers

Design every function to accept:

~~~json
{
  "sagaId": "saga-lab-001",
  "orderId": "order-lab-001",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "SUCCESS"
}
~~~

**Lab functions** (logic implemented or mocked for your sandbox runtime):

| Function | Input | Output / Side Effect |
|---|---|---|
| `reserve-stock` | `sagaId`, `sku`, `qty` | Inserts `HELD` reservation + increments `reserved` once |
| `authorize-payment` | `sagaId`, `amount` | Inserts mock `AUTHORIZED` or injects configured fault |
| `confirm-order` | `sagaId` | Marks `CONFIRMED` once reservation is `HELD` and payment `AUTHORIZED` |
| `void-auth-if-present` | `sagaId` | Looks up auth; sets `VOID` if `AUTHORIZED`, no-op if `NONE` |
| `release-stock-if-present` | `sagaId`, `sku` | Releases `HELD` once; no-op if already `RELEASED` |
| `mark-order-cancelled` | `sagaId` | Marks `COMPENSATED`/`CANCELLED` post-compensation |
| `record-manual-review` | `sagaId` | Persists `NEEDS_REVIEW` + reason/ticket |

**Fault injection** via `testScenario` inside mock functions is permitted strictly in **sandbox** and must never ship to production. Preserve a **stable operation key** across retries so no duplicate authorizations are written.

### 26.5. Creating the CloudFlow Workflow in the Console

1. Open **CloudFlow Console** in the sandbox region.
2. Select **Create Workflow → Blank Canvas** (or YAML editor) in **Standard mode** to accommodate the 900s Timeout and recovery/callbacks.
3. Choose the **new FDL Spec**; never paste legacy syntax or use Express mode for flows exceeding 5 minutes.
4. Paste the **`Type: StateMachine`** definition from Section 13, replacing ARN placeholders with sandbox FC ARNs and selecting a least-privilege execution role.
5. Inspect the Workflow Studio graph to verify every `Next`/`Catch` targets existing states.
6. Confirm `Retry` matches transient errors only while mocked permanent faults transition to Catch.
7. Validate flow Timeout, per-task timeouts, FC memory/concurrency, VPC, and Secrets.
8. Record the flow version in change tracking; **never** modify production flows.
9. Enable CloudMonitor/SLS if permitted and configure budget limits/alerts.
10. Trigger a lab execution via Console **Start Execution**.

**Without deployed FC functions**, the YAML contains placeholders and will not run end-to-end; validate structure in Workflow Studio and walk through scenarios on paper without claiming live execution.

### 26.6. Case A — Success

Input:

~~~json
{
  "sagaId": "saga-lab-a",
  "orderId": "ord-lab-a",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "SUCCESS"
}
~~~

Expected:

| Target | Expected State |
|---|---|
| `ReserveStock` | `SUCCEEDED`, reservation `HELD` |
| `AuthorizePayment` | `SUCCEEDED`, authorization `AUTHORIZED` |
| `ConfirmOrder` | `SUCCEEDED` |
| CloudFlow | Finished / Successful |
| Saga journal | `CONFIRMED` |
| Inventory (lab) | `on_hand=10`, `reserved=1` |
| Compensation | Not triggered |
| Duplicate reservations | 0 |

**Explanation:** in this lab, `CONFIRMED` only means the order was accepted; **`reserved=1`** still holds stock until fulfillment consumes or expires it. A **separate fulfillment workflow** moves `HELD` → `CONSUMED` and settles capture/shipping or expires abandoned holds. Never treat indefinite stock holds as production-complete.

### 26.7. Case B — Explicit Payment Decline

Input with a new `sagaId`:

~~~json
{
  "sagaId": "saga-lab-b",
  "orderId": "ord-lab-b",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "PAYMENT_DECLINED"
}
~~~

Expected:

1. `ReserveStock` writes a `HELD` reservation.
2. Mock payment returns permanent decline, **creating no authorization**.
3. CloudFlow Catch triggers `VoidAuthorizationIfPresent` (no-op) → `ReleaseStockIfPresent` → `MarkCancelled`.
4. Saga journal records **`COMPENSATED`**; order status becomes `CANCELLED` per contract.
5. Net inventory balance matches the case baseline (`reserved=0` in a clean/reset schema).
6. Flow terminates at **Fail state `SAGA_COMPENSATED`**, reflecting clean business compensation.
7. Zero manual-review items or dangling payment holds remain.

**Never judge Case B using an absolute `reserved` total left dirty by Case A**; isolate schemas/baselines per case and inspect **deltas**.

### 26.8. Case C — Timeout After Payment Authorization

Input:

~~~json
{
  "sagaId": "saga-lab-c",
  "orderId": "ord-lab-c",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "PAYMENT_COMMIT_THEN_TIMEOUT"
}
~~~

Mock authorize persists an **`auth-reference`** before timing out. Expected:

- Retries never invent a new key or second authorization.
- Catch invokes **`VoidAuthorizationIfPresent`**, which finds the auth via stable key and voids it.
- After Void succeeds, `ReleaseStock` and `MarkCancelled` execute.
- Saga ends **`COMPENSATED`**, mock auth status **`VOIDED`**, reservation delta returns to 0.
- If lookup fails to confirm existing auth state, workflow enters **`NEEDS_REVIEW`** instead of faking `COMPENSATED`.
- Record redacted `traceId`, step attempt counts, and reconciliation proof.

### 26.9. Case D — Compensation Failure

Input:

~~~json
{
  "sagaId": "saga-lab-d",
  "orderId": "ord-lab-d",
  "sku": "SKU-DEMO-1",
  "quantity": 1,
  "amountVnd": 150000,
  "testScenario": "VOID_FAILS"
}
~~~

Mock payment authorizes cleanly, then a downstream failure triggers compensation, where `VoidAuthorizationIfPresent` suffers sustained HTTP 503 exceeding Retry budgets:

- **`RecordManualReview`** writes Saga status **`NEEDS_REVIEW`** and opens a ticket.
- Saga is never marked `COMPENSATED`.
- Payment mock remains `AUTHORIZED`; reserved stock remains `HELD` because sample flow paused before `ReleaseStock`.
- Ops inspects both auth and reservation in the journal to complete manual/controlled recovery.
- SLO alerts catch the stuck Saga / failed compensation.
- Never "fix" it by manually flipping the RDS status to `COMPENSATED` while the money remains authorized.

### 26.10. Case E — Duplicates and Late Callbacks

1. Send two concurrent requests carrying the same **`sagaId`/`orderId`** or `Idempotency-Key`.
2. Verify **only one business Saga ID** exists and unique constraints block duplicates.
3. Call `ReleaseStockIfPresent` twice for the same reservation ID; the second returns "already released" without decrementing `reserved` again.
4. Deliver a mock `Authorized` webhook after the Saga enters `COMPENSATING`/`CANCELLED`.
5. Confirm state never reverts to `CONFIRMED`; schedule void/reconcile for any newly detected auth.
6. Export **DB row counts, versions, CloudFlow history, and redacted logs** without real PII.

### 26.11. Case F — Overall Timeout or `StopExecution`

1. Configure a mock external task in sandbox to sleep past the flow deadline without calling live gateways.
2. Call `StopExecution` or use a tight controlled overall Timeout.
3. Confirm the workflow enters **`Aborted`/`TimedOut`** even while the external mock finishes anyway.
4. Run the **sweeper/reconciliation** (or read-only SQL check against the journal) to uncover stranded states/liabilities.
5. Never expect Catch to run automatically when a workflow is forcibly stopped.
6. Document proof that **out-of-band recovery** is mandatory even after CloudFlow halts.

### 26.12. Submission Checklist and Cleanup

| Item | Required Evidence |
|---|---|
| Valid New FDL | Workflow Studio canvas & graph |
| Happy path | Order `CONFIRMED` + reservation/payment records |
| Payment decline | Compensated path with zero dangling hold |
| Timeout after side effect | Same operation key reused; auth `VOIDED` |
| Compensation failure | `NEEDS_REVIEW` exposing unresolved liability |
| Duplicates | Zero double reservations/authorizations |
| Late callback | Zero invalid backward state transitions |
| Stop/timeout | Stranded external work surfaced cleanly |
| Security | Least-privilege RAM; zero secrets/PII in logs |
| Monitoring | Business Saga states + CloudFlow metrics |
| Cost | Step transition count + FC/RDS/MQ estimates |
| Cleanup | Strictly lab resources removed without touching shared infra |

Cleanup: halt active tests/executions, ensure no mock jobs linger, archive redacted evidence, revoke temporary roles/secrets/whitelist entries, delete lab FC functions/flows/dedicated DB per owner approval, and verify bills in CloudFlow/FC/RDS/SLS. **Never delete shared flows/DBs or production Saga ledgers**, and never treat `StopExecution` as proof that side effects rolled back.

**Pass criteria:** demonstrate success, clean compensation, ambiguous timeouts, duplicates, and failed compensation; reconcile every monetary hold and reservation; and ensure zero doubled side effects from repeated compensation.

## 27. Six Real-World Scenarios and Design Trade-Offs

### 27.1. E-Commerce: Multi-SKU Hold, Payment, Shipping

**Scenario:** multi-SKU orders using international payment methods and carrier APIs taking several minutes.

- **Orchestration:** CloudFlow Standard mode for longer waits; FC adapters calling services.
- **Forward:** `ReserveAllItems` → `AuthorizePayment` → `ReserveShipment` → `ConfirmOrder`.
- **Compensation:** `CancelShipmentIfPresent` → `VoidAuthorizationIfPresent` → `ReleaseAllReservations`.
- **Constraints:** per-SKU reservation rows rolling back all holds if one SKU lacks stock.
- **Ambiguity:** if shipping times out after booking, query booking ID before attempting cancel.
- **Hard-to-undo:** if payment captured or parcel picked up, branch to refund/return workflows rather than simple voids.

**Trade-off:** higher latency and richer compensation paths; Saga is essential because external providers lack XA.

### 27.2. OSS Video Upload and Function Compute Transcoding

**Scenario:** users upload videos to **OSS**; backend scans for malware, transcodes multiple profiles, generates thumbnails, and publishes.

- **Forward:** `ReceiveOSSObject` → `Scan` → `Transcode` → `GenerateMetadata` → `Publish`.
- **Compensation:** delete **temporary** transcode objects created by that `sagaId`, roll back publish pointers, or mark upload `FAILED`.
- **Irreversible:** once CDN URLs propagate or users view the video, deleting OSS files does not purge edge caches/devices.
- **Timeout:** async transcode jobs may outlive workflow stops; track job IDs to cancel/inspect output.
- **Security:** `sagaId`/versioned OSS keys, lifecycle expiry on temp files, private buckets, least-privilege Put/DeleteObject.
- **Costs:** FC compute, OSS storage/ops, media transcoding, CloudFlow transitions, CDN invalidations.

**Trade-off:** Saga suits multi-stage compute pipelines; keep task retries idempotent by object version and content hash.

### 27.3. Provisioning ECS/ACK Infrastructure and DNS

**Scenario:** developer self-service portal creates an environment spanning ECS/ACK namespace, RDS DB, OSS bucket, and DNS.

- **Forward:** `ValidateQuota` → `CreateResources` → `ConfigureIAM`/`Network` → `DeployApp` → `HealthCheck`.
- **Compensation:** on health-check failure, tear down **only resources tagged with that `sagaId`** in inverse dependency order (DNS → app → DB → network).
- **Risk:** cloud APIs frequently time out while still creating resources; query by tags/client tokens first.
- **Shared-resource safety:** never auto-delete an RDS DB if shared across environments or holding live data.
- **Governance:** enforce resource tags, TTLs, budgets, and human approvals for destructive rollbacks.

**Trade-off:** ownership metadata and safety outweigh raw speed. CloudFlow + OpenAPI orchestrates provisioning cleanly yet **does not replace Terraform state or cloud resource tagging**.

### 27.4. Partner Onboarding via API Gateway with Human Approval

**Scenario:** onboarding a partner requires KYC, RAM/tenant provisioning, compliance sign-off, and API activation.

- **Forward:** `RegisterProfile` → `VerifyDocuments` → `RequestApproval` → `ProvisionCredentials` → `Activate`.
- **Compensation:** disable credentials/API access, revoke roles, mark `REJECTED` (retaining KYC audit logs legally rather than deleting).
- **Callback:** CloudFlow **`WaitForCustomCallback`** with token and deadline under **Standard mode**.
- **Security:** authenticated reviewers, hidden tokens, versioned checks blocking duplicate/late approvals.
- **Failure:** if credentials were issued before Activation failed, ensure revocation is idempotent and audited.

**Trade-off:** hours/days lifetime makes holding open HTTP connections or RDS transactions impossible.

### 27.5. Seat/Ticket Booking with Expiring Holds

**Scenario:** reserving multiple seats in one booking where holds expire after 10 minutes.

- **Forward:** `ReserveSeats` → `AuthorizePayment` → `ConfirmSeats`.
- **Compensation:** `CancelReservations` and `VoidAuthorization`.
- **Race:** auto-expiration fires right as `ConfirmSeats` arrives; enforce compare-and-set/versions and deadlines at the seat owner.
- **Risk:** confirmed seats must never release via a `HELD` release endpoint; route to contract cancel/refund instead.
- **SLO:** expired Sagas transition cleanly to `FAILED`/`COMPENSATING` without replaying stale booking events past cutoff.

### 27.6. Finance and Money Transfers

**Scenario:** transferring funds between independent ledgers.

Never model Saga compensation as **erasing posted financial journal entries**. Production financial flows demand double-entry ledgers, settlement states, regulatory auditing, dual authorization, reconciliation, and provider-specific clearing rules. Reversals are **new offsetting transactions**, never deletions. When strict invariants cannot rely on asynchronous reconciliation alone, build a **single source-of-truth ledger** or stronger consensus protocol with mandatory manual review.

**Trade-off:** correctness and auditability trump liveness—never copy-paste an inventory hold sample straight into money movement.

## 28. Self-Assessment Questions

1. Why can an RDS transaction not roll back an external payment gateway API call?
2. How does a Saga differ from XA/2PC?
3. Does compensation guarantee returning every system to a state as if nothing ever ran?
4. Give an example of a side effect that cannot be compensated with `DELETE`.
5. Why place the hardest-to-reverse actions at the end of a workflow?
6. How do orchestration and choreography differ in decision ownership?
7. When does CloudFlow fit better than pure event choreography?
8. How does TCC Try–Confirm–Cancel differ from general Saga compensation?
9. Do RocketMQ transactional messages span an entire RDS + payment + shipping Saga?
10. What distinct problems do transactional outboxes and Sagas solve?
11. Which fields must a Saga journal track to enable safe compensation?
12. Why can RDS `saga_step` drift out of sync with an external provider?
13. What defines an ambiguous timeout?
14. Why must payment retries reuse the **exact same idempotency key**?
15. If payment is `AUTHORIZED` yet the ACK was lost, what must happen before Void?
16. Why can `CAPTURED` payments never be treated as voidable?
17. Why must `ReleaseReservation` restore `available` at most once?
18. In what order should compensations run?
19. If one compensation step returns 503, should the Saga be marked `COMPENSATED`?
20. When can compensations run in parallel, and when must branches be joined first?
21. Why does one Parallel branch failing not ensure sibling branches haven't committed?
22. What root fields are used in CloudFlow new FDL?
23. How does legacy `type`/`steps`/`goto` syntax differ from new FDL?
24. In what order does CloudFlow evaluate Retry vs. Catch?
25. Why should `FnF.ALL` Retry rules not precede specific error types?
26. How does `FnF.TaskTimeout` differ from `FnF.Timeout`?
27. Why does Catch not automatically receive normal Task success output?
28. Does CloudFlow `StopExecution` automatically cancel all external async jobs?
29. When do you choose `RequestComplete`, `WaitForSystemCallback`, vs. `WaitForCustomCallback`?
30. How do Standard and Express modes differ on duration limits and callbacks?
31. Why keep secrets and full payment payloads out of CloudFlow execution state?
32. Does CloudFlow's RAM role for invoking FC grant RDS SQL privileges automatically?
33. Should a validly signed webhook flip a `CANCELLED` Saga back to `CONFIRMED`?
34. Does HTTP `202 Accepted` mean an Order is `CONFIRMED`?
35. How should an API handle identical `Idempotency-Key` values sent with a different payload?
36. Why do `PENDING` Sagas need deadlines and a sweeper?
37. Why can cloud workflow history not replace a business Saga journal?
38. Which business metrics diverge from engine-level CloudFlow execution success?
39. What bugs might cause a sudden spike in `StateTransitions`?
40. How do `COMPENSATED` and `NEEDS_REVIEW` differ?
41. Why might a workflow ending at Fail state `SAGA_COMPENSATED` still reflect clean business compensation?
42. Should a permanent `schemaVersion` error retry 100 times?
43. How does stacking retries across multiple tiers trigger retry storms?
44. Should a fresh `sagaId` create fresh operation keys?
45. Does a DLQ replace a compensation ledger?
46. What risks arise from placing raw PII inside messages or DLQs?
47. What authorization and auditing are required for manual `force-close` APIs?
48. In the lab, what happens to `reserved` stock after `PaymentDeclined`?
49. After commit-then-timeout in payment, why verify outcomes against the mock authorization table?
50. If `VoidAuthorization` fails in the lab, which terminal Saga state applies?

**Summary answers by group:**

| Questions | Core Points |
|---|---|
| 1–5 | Local ACID covers only local resources; Saga uses inverse business actions, not time travel |
| 6–10 | Centralized orchestration vs. events vs. TCC holds; outboxes prevent dropped events |
| 11–17 | Step journal/operation keys, uncertain timeouts, external lookups, idempotent compensation |
| 18–21 | Reverse order; failed compensation enters `NEEDS_REVIEW`; parallel branches may commit late |
| 22–27 | New FDL `StateMachine`/`States`/`StartAt`, Retry before Catch, constructors, timeouts |
| 28–33 | Stop is best-effort; integration modes & Standard/Express; IAM and callback fencing |
| 34–40 | 202 ≠ `CONFIRMED`, client idempotency, sweepers, business metrics & states |
| 41–47 | Business outcome vs. engine exit status, retry budgets, DLQs ≠ ledgers, guarded manual ops |
| 48–50 | `PaymentDeclined` → release hold; commit+timeout → lookup/void; Void fail → `NEEDS_REVIEW` |

## 29. Official Alibaba Cloud Documentation

Sources below were checked as of **29/11/2026**, focusing on CloudFlow **new FDL** and companion services. **Product doc sets may host both legacy and new FDL pages**: inspect titles, update dates, versions, modes, SDKs, and regions before copying code. Pricing, quotas, and limits vary by account, region, and edition.

### 29.1. CloudFlow New FDL and Workflow Design

- [What is CloudFlow?](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — state management, checkpoints, distributed task orchestration.
- [Flow Definition Language — New Spec](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — `Type: StateMachine`, `StartAt`, `States`, `Next`/`End`, state types.
- [Legacy vs New CloudFlow compatibility](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless) — YAML syntax migration table.
- [Create workflow via Studio/YAML](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-workflow) — creating flows, validating graphs, execution roles.
- [CloudFlow Error Handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry before Catch, `MaxAttempts`, `BackoffRate`, `OutputConstructor`, error types.
- [Task state integrations](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — `FC:InvokeFunction`, `HTTP:Request`, parameters, `TaskMode`.
- [Input/output construction](https://www.alibabacloud.com/help/en/serverless-workflow/latest/input-and-output) — `InputConstructor`, `OutputConstructor`, Context/Global.
- [Fail state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/fail) — `Code`, `Detail`, terminal failure.
- [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — conditional branching.
- [Standard and Express Modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) — 1 year vs. 5 min reference limits, callbacks, durability.
- [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — `RequestComplete`, `WaitForSystemCallback`, `WaitForCustomCallback`, best-effort cancellation.
- [CloudFlow execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole) — RAM policies/roles and resource-level permissions.
- [Alibaba Cloud OpenAPI integration](https://www.alibabacloud.com/help/en/serverless-workflow/latest/general-integration) — calling service APIs directly.

### 29.2. Execution, Observability, and Operations

- [Start and inspect CloudFlow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) — manual, scheduled, event-driven, `StartExecution`/`StartSyncExecution`/`DescribeExecution`.
- [Manage workflow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-execution-management) — execution records, `StopExecution`, state management.
- [Stop an execution](https://www.alibabacloud.com/help/en/serverless-workflow/latest/stop-an-execution) — Aborted/`StopExecution` semantics.
- [View execution history](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-the-execution-history) — execution events and state input/output history.
- [CloudFlow metrics](https://www.alibabacloud.com/help/en/serverless-workflow/latest/monitoring-indicators) — `ExecutionsStarted`/`Succeeded`/`Failed`/`TimedOut`, `StateTransitions`, and durations.
- [View metrics and configure alerts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-metrics-and-set-monitoring-alarm-rules) — CloudMonitor integration.
- [CloudFlow Billing Overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — pay-as-you-go step transitions, **reference** pricing and free quota.

### 29.3. Function Compute, Callbacks, and Retries

- [Function Compute retries](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2) — sync does not auto-retry; async retries vary by error.
- [Function Compute asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation) — async callbacks/destinations and message lifetime.
- [Function Compute asynchronous task mode](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task) — task states, idempotent task IDs, observability.
- [FC trigger advanced features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers) — retry/fault-tolerance/DLQ for custom event triggers.
- [Callbacks for asynchronous tasks](https://www.alibabacloud.com/help/en/serverless-workflow/latest/perform-callbacks-on-asynchronous-tasks) — callback patterns and token waiting (**note: page may contain legacy FDL**).
- [CloudFlow troubleshooting](https://www.alibabacloud.com/help/en/serverless-workflow/latest/troubleshooting) — FC errors, retry/catch (examples include legacy syntax).

### 29.4. ApsaraMQ and Event-Driven Transactions

- [RocketMQ 5.x transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — local transaction + delivery, downstream eventual consistency limits.
- [RocketMQ message sending retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — broker throttling, retry duplicates, app idempotency.
- [RocketMQ consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — retry state machine, attempt limits, protocol rules.
- [RocketMQ dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — **Retain Dead-letter Messages off by default**, topic restrictions, capturing failed events.
- [Message Integration task-level retry and DLQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/retry-and-dead-letter) — Message Integration retries **differ from** consumer group retries.
- [RocketMQ message retention](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup) — retention bounds replay windows.

### 29.5. Eight Operational Must-Remembers

1. **Never promise cross-service ACID transactions** merely because you run CloudFlow/Saga.
2. **Make every forward and compensating step idempotent** with stable identities.
3. **Timeouts never prove failure**; look up and reconcile external side effects.
4. **Retry runs before Catch**; Catch must transition to a **pre-designed** compensation/review path.
5. **Compensation does not erase history**; refunds and correction notices are new transactions.
6. **CloudFlow execution history and the business Saga journal complement each other** rather than substituting.
7. **Manual review is the proper state** whenever evidence is insufficient to confirm compensation.
8. **Verify Standard/Express mode, RAM roles, VPC, metrics, costs, and cleanup** prior to deployment.

**Conclusion:** A dependable Saga on Alibaba Cloud is not just a graph of API-calling Tasks—it is a **cross-system failure-handling contract**. Sound design defines **business invariants**, records every local transaction and compensation under durable IDs, embraces at-least-once event delivery, treats timeouts as ambiguous states, combines **CloudFlow Retry/Catch with Function Compute, an RDS Saga journal, outbox/inbox, and ApsaraMQ/EventBridge** in their proper roles, and backs **`NEEDS_REVIEW`** with clear runbooks. Only when compensating actions and reconciliation are testable can a system scale safely without sacrificing order, payment, and inventory accuracy.
