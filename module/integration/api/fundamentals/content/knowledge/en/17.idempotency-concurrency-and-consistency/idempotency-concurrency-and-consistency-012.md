# Designing Verifiable Business Invariants at API Boundaries

## 1. A “Valid Request” Does Not Guarantee a Valid Business Outcome

An application calls an API to reserve three items:

```http
POST /v1/stock-reservations HTTP/1.1
Host: inventory.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: reserve-order-1042

{
  "orderId": "ORD-1042",
  "sku": "SKU-07",
  "quantity": 3
}
```

Another request, for a different order, requests three units of that same SKU simultaneously. Only five units remain available in stock. Both payloads satisfy JSON Schema, `quantity=3` is a positive integer, tokens are valid, and both orders are genuine. Yet **both reservations must not be allowed**, because total reserved quantity would exceed available supply.

A common bug:

```text
Request A: reads available = 5
Request B: reads available = 5
Request A: checks 5 >= 3 → allowed
Request B: checks 5 >= 3 → allowed
Request A: writes reservation quantity = 3
Request B: writes reservation quantity = 3
Result: 6 units reserved when only 5 exist
```

Here, **input validation passed, yet a business invariant was violated**. The flaw is not in JSON, the HTTP method, or a single `if` check; it lies in failing to maintain the condition under concurrent execution schedules.

Within the **Idempotency, Concurrency, and Consistency** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, this lesson focuses on **designing business invariants that can be stated, enforced, and verified at API boundaries**. We connect them to request–response contracts, HTTP preconditions, idempotency, transactions, consistency, security, performance, and integration failure modes.

**Core message:** An invariant is not merely a sentence in documentation. It is a **promise about business state and effects** that the system must uphold even when two callers hit simultaneously, responses drop, services restart, or events redeliver.

## 2. What Is an Invariant? Distinguishing from Validation and Business Rules

A **business invariant** is a predicate that must remain true across specified states or milestones in the business model. Examples:

- No two accepted orders share the same partner order code within a tenant scope.
- Total reserved units never exceed allocatable stock under the inventory model.
- A refund request never refunds more than the remaining refundable captured amount.
- State transitions occur only along valid edges of the order lifecycle.
- Retrying a business operation creates no extra debit or duplicate business event beyond intent.

**An invariant is not a per-field validation rule.**

| Concept | Question answered | Example | Typical enforcement point |
| --- | --- | --- | --- |
| **Syntactic validation** | Is the payload parseable? | Valid JSON, `quantity` is an integer. | HTTP parsing, schema validation. |
| **Semantic input validation** | Are values valid per contract? | `quantity` within 1–100. | Boundary / service validation. |
| **Precondition** | What conditions allow the transition from current state? | Order is `confirmed`, version is still 7. | Transaction or conditional write. |
| **Business invariant** | What **must never be broken** by outcomes of permitted transitions? | `reserved <= onHand`; total refunds never exceed captured funds. | Data model, transactions, workflows. |
| **Postcondition** | When the operation succeeds, what must hold afterward? | Exactly one active reservation exists carrying that operation ID. | At commit and on response/reconciliation. |
| **Authorization policy** | Who may perform which operation on which object? | Caller holds rights in that specific tenant and order. | Resource server / transaction. |
| **SLO / operational constraint** | What operational quality is expected? | P99 latency below target threshold. | Monitoring, capacity/limit controls. |

A validation rule like `quantity > 0` can be verified on the request alone; the invariant `reserved <= available` requires **protected state and atomic checks**. Authorization checks are sometimes viewed as security invariants (“no caller may mutate outside their authorized tenant”), yet must be modeled properly inside permission models and trust boundaries.

### 2.1. Invariants Are Scoped

Saying “each order code must be unique” is too vague. It might mean:

```text
UNIQUE(externalOrderId)                            // System-wide?
UNIQUE(tenantId, externalOrderId)                  // Per tenant?
UNIQUE(partnerId, externalOrderId, orderType)      // Per partner and type?
```

These invariants **differ in business meaning**. Before writing code or unique constraints, determine the exact **identity scope and authoritative source of tenant/partner**.

### 2.2. Invariants Have Verification Points

“Reservations never exceed stock” may hold at transaction **commit** yet look shifted on a lagging read replica moments later. “Balanced ledger entries” typically must hold **immediately after the posting transaction finishes**, not just at month-end. In multi-service workflows, some conditions can only be promised at **completion state** or after a published reconciliation deadline.

Thus each invariant must specify **for which states, at which boundary, and after what timeframe** it holds.

## 3. Stating an Invariant Clearly Enough to Test

A specification template for design docs:

| Component | What to state |
| --- | --- |
| **ID and name** | `INV-STOCK-001 — Never reserve beyond allocatable stock`. |
| **Scope** | By `(tenantId, warehouseId, sku)`. |
| **Quantities / sources** | `onHand`, `reservedActive`, `safetyStock` from authoritative data. |
| **Predicate** | `reservedActive + safetyStock <= onHand` across committed states. |
| **Mutating operations** | Create/cancel reservation, stock receipts/issues/adjustments, hold expiry. |
| **Preconditions** | Authorized caller, valid order, positive quantity, sufficient stock, matching version. |
| **Enforcement point** | Transactions and conditional updates in storage guarding the same dataset. |
| **Violation outcome** | Reject writing reservation; return conflict error with stable code. |
| **Success postcondition** | Reservation ID and held quantity are queryable; invariant remains true. |
| **Testing / observability** | Concurrent stress tests, property tests, audit sums, and alerts. |
| **Allowed exceptions** | If controlled overselling is permitted, model it as an explicit policy rather than silently breaking the invariant. |

Not every project needs such a long table; however, if you cannot state **scope, predicate, and enforcement point**, you likely do not yet have a testable invariant.

### 3.1. Conceptual Formulation

Let `S` be authoritative state, `R` be the request, `C` be authenticated caller context, and `T(S,R,C)` be the transition.

```text
Invariant: I(S) = true

If operation is accepted and commits:
  P(S, R, C) = true
  S' = T(S, R, C)
  I(S') = true
  Q(S, S', R, C) = true

If P fails:
  do not commit forbidden business effect
  return error per contract
```

`P` is the precondition, `I` the invariant, `Q` the postcondition. This is **modeling notation**, not semantics enforced automatically by HTTP. For async workflows, distinguish “accepted for processing” from “business transition committed.”

### 3.2. Write Testable Predicates, Not Vague Promises

| Vague | More testable |
| --- | --- |
| “Never create duplicate orders.” | “At most one active order per `(tenantId, externalOrderId)`; replaying the same idempotency key creates no second order.” |
| “Stock never goes negative.” | “Upon reservation commit, `available >= 0` under the defined formula and warehouse scope.” |
| “Never over-refund.” | “Total succeeded plus currently held refunds never exceeds payment's `capturedAmount` in the same currency/precision.” |
| “Only the owner can cancel.” | “Cancel commits only if the authenticated identity owns/has rights on the order in its tenant and state is cancelable.” |
| “Safe API retries.” | “Matching idempotency key, payload fingerprint, and scope within TTL create no extra business effect; replays return defined results.” |
| “Events aren't processed twice.” | “Each `eventId` in consumer scope triggers at most one business-effect write to storage.” |

## 4. Major Invariant Categories in API Integration

| Category | Typical predicate | Risk if missed |
| --- | --- | --- |
| **Uniqueness** | An external reference maps to at most one resource in scope. | Duplicate orders, customers, or payments. |
| **Bounds** | Stock quantities, credit limits, seat counts stay within limits. | Overselling, spending past limits. |
| **Conservation** | Debits and credits balance per currency/ledger rules. | Skewed ledgers, broken reconciliation. |
| **State transitions** | Progresses only along allowed edges. | Canceling after delivery, paying twice. |
| **Temporal** | Rejects expired transactions or backdated timestamps violating policy. | Expired tokens or holds still redeemed. |
| **Referential** | Related resources exist and remain valid at commit. | Order references wrong or locked SKU. |
| **Authorization / isolation** | Never reads or mutates across tenant/permission boundaries. | BOLA, data leakage, unauthorized edits. |
| **Idempotent business effect** | One logical operation mutates at most once on retries. | Double shipping, double refunds, distinct duplicate events. |
| **Ordering / monotonicity** | Versions/sequences never regress; old events never clobber newer state. | Final state rolled back by delayed messages. |
| **Cross-system settlement** | Intermediate steps reconcile to complete/recoverable states. | Systems hold conflicting states long-term. |

One API often enforces **multiple invariants simultaneously**. Creating a refund must verify permissions, amount currency/precision, remaining captured balance, valid payment state, non-misused idempotency key, and balanced ledger entries.

## 5. Designing Around Business Commands Rather Than Pure CRUD

A resource API can use REST-style URIs without forcing every transition into a generic `PATCH /orders/{id}` letting callers freely assign `status`.

### 5.1. Ambiguous API

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"cancelled"}
```

If the server only validates `status` against an enum, a caller might alter an already-delivered order, bypassing refund conditions or required side effects.

### 5.2. API Expressing Actions and Invariants

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: cancel-ORD-1042
Content-Type: application/json

{"reason":"customer_requested"}
```

The `cancel` operation contract can promise:

1. Caller is authorized to cancel this order.
2. Current state belongs to `{created, confirmed}`.
3. No equivalent cancellation operation has already succeeded.
4. Stock release / refund steps execute per published workflow.
5. Once accepted, a trackable cancellation ID / operation ID is returned.

Command endpoints are **not mandatory** in REST; systems can model creating a cancellation resource, conditional PATCH transitions, or other operation styles. What matters is **contracts expressing preconditions and business effects**, never letting callers mutate state unchecked.

## 6. Choosing Enforcement Boundaries: Aggregates, Transactions, Services, and Workflows

Not every invariant should be checked globally across the entire distributed system on every request. Pick an **authoritative decision point** (*single writer* or equivalent transaction/consensus mechanism) for each critical invariant.

```mermaid
flowchart TD
    C["HTTP request"] --> A["Authenticate and validate"]
    A --> B["Authorize resource and operation"]
    B --> D["Business command handler"]
    D --> E["Atomic transition at storage"]
    E --> F["Commit + outbox event"]
    F --> G["HTTP response"]
    F --> H["Async workers/consumers"]
    H --> I["Reconciliation and cross-service invariants"]
```

Layers hold distinct duties:

- **Boundary:** parse, validate, authenticate, authorize, and resolve request intent.
- **Domain/transaction:** enforce pre/post-transition invariants using appropriate storage, not controllers alone.
- **Integration:** detect and handle retries, duplicate messages, timeouts, and partial failures.
- **Observation/reconciliation:** spot unexpected anomalies, cross-system drift, and compensate/recover.

### 6.1. Aggregates Bound Invariant Scope

In domain design, *aggregate boundaries* group data so strong invariants execute in one transaction. For example, a stock-balance record per `(warehouse, sku)` holding `onHand` and `reserved` checks availability atomically.

When an invariant spans **multiple independent databases**, choose between transaction coordination, reservation/escrow, sagas, or workflows with intermediate states. Never claim two separate successful HTTP calls form a global atomic transaction.

## 7. Stock Invariant: From Expression to Conditional Update

Suppose a warehouse holds:

```text
onHand = 10
reserved = 6
safetyStock = 1
available = onHand - reserved - safetyStock = 3
```

To reserve `quantity=3`, invariants are:

```text
onHand >= 0
reserved >= 0
safetyStock >= 0
onHand - reserved - safetyStock >= 0
```

If the model allows controlled overselling, **that is a different invariant** with an explicit threshold (e.g., `available >= -oversellLimit`), not skipping checks when stock runs out.

### 7.1. The Check-Then-Write Mistake

```typescript
// Anti-pattern: two requests can both read stale available stock.
const stock = await repository.findStock(warehouseId, sku);
if (stock.onHand - stock.reserved - stock.safetyStock < quantity) {
  throw conflict("INSUFFICIENT_STOCK");
}
await repository.incrementReserved(warehouseId, sku, quantity);
```

Even if `findStock` is fast, another request can mutate state between those two calls. That is a *check-then-act* race.

### 7.2. Atomic Conditional Updates

Illustrative SQL for storage supporting atomic conditional updates:

```sql
UPDATE stock_balances
SET reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND warehouse_id = :warehouse_id
  AND sku = :sku
  AND :quantity > 0
  AND on_hand - reserved - safety_stock >= :quantity;
```

If exactly **one row** updates, the reservation passed the check **at that row's atomic update point**, assuming suitable storage isolation. If **0 rows**, never assume “out of stock” automatically: the stock row may be missing, wrong tenant, locked SKU, or invalid quantity. After authorization checks, map causes safely.

To insert a reservation record alongside incrementing `reserved`, wrap both in **one transaction**; incrementing the counter and then failing the insert leaves inconsistent data.

```sql
BEGIN;

-- Check/update balance as above.
-- Proceed ONLY when exactly one row updated.

INSERT INTO stock_reservations (
  id, tenant_id, order_id, warehouse_id, sku, quantity, status
) VALUES (
  :reservation_id, :tenant_id, :order_id, :warehouse_id,
  :sku, :quantity, 'active'
);

COMMIT;
```

This is a **skeleton**, not a production-ready script. Applications must inspect updated row counts, roll back on failure, enforce FK/uniqueness constraints, manage isolation and lock ordering, and retry transactions on deadlocks/serialization failures.

### 7.3. Every Other Mutator Must Uphold the Same Invariant

Guarding `reserve` while leaving an `adjustStock` admin API free to slash `onHand` unchecked still creates `available < 0`. List **every write command** touching `onHand`, `reserved`, or `safetyStock` (stock intake, dispatch, returns, hold cancellation, expiry, cycle-count adjustments) and enforce the same invariant across all of them.

## 8. Monetary Invariants: Refund Caps and Ledger Conservation

Suppose payment `PAY-9` captured 500,000 VND. Multiple refund requests arrive concurrently. If both see 300,000 VND remaining and each requests 200,000 VND, check-then-write overshoots the captured amount.

### 8.1. Do Not Count Only Completed Refunds

A conservative model uses:

```text
capturedMinor = 500000
refundedSucceededMinor = 200000
refundReservedOrProcessingMinor = 100000

refundableMinor =
  capturedMinor
  - refundedSucceededMinor
  - refundReservedOrProcessingMinor
  = 200000
```

Counting only **completed** refunds while ignoring **in-progress refunds holding funds** lets two requests pass and later both succeed beyond `capturedAmount`. Models must specify which statuses hold refund budget and when holds release.

### 8.2. Transitions Must Control Held Amounts

```text
I_PAYMENT:
  capturedMinor >= 0
  refundedSucceededMinor >= 0
  refundReservedOrProcessingMinor >= 0
  refundedSucceededMinor + refundReservedOrProcessingMinor
      <= capturedMinor
```

Upon accepting `refundAmountMinor`, atomically reserve the amount within payment scope using transactions/conditional updates or equivalent storage guarantees. Also protect transaction/refund identities and idempotency operations against replay.

### 8.3. Unit and Currency Precision

Never use binary floating-point numbers to enforce financial bounds. Use integer minor units or exact decimals **per currency/scale contract**. Never add USD and VND in the same balance invariant without explicit FX and unit conversion rules.

### 8.4. Balanced Ledgers Are Another Invariant

In double-entry ledgers, a typical invariant:

```text
For every committed journal entry, per currency:
sum(debits) = sum(credits)
```

Each journal entry must commit atomically with all its legs; never send a debit to one service and credit to another and claim global balance if one fails. For multi-currency transfers, model FX legs and balances per accounting rules; adding differing currencies directly is a unit error.

**API contracts should express business effects** (“refund accepted,” “refund succeeded,” “refund declined”), while ledger balancing is enforced inside the authoritative accounting store.

## 9. State Invariants: Forbid Arbitrary Enum Updates

Illustrative order lifecycle:

```mermaid
stateDiagram-v2
    [*] --> created
    created --> confirmed: confirm
    created --> cancelled: cancel
    confirmed --> shipped: ship
    confirmed --> cancelled: cancel
    shipped --> delivered: deliver
    cancelled --> [*]
    delivered --> [*]
```

The invariant is not “`status` is a valid enum value”; it is:

```text
On every committed transition:
  (oldStatus, command, newStatus) belongs to the permitted edge set.
```

Examples:

- `confirmed + ship -> shipped` is valid when stocked, authorized, and uncanceled.
- `delivered + cancel -> cancelled` is **invalid** under this state machine.
- `cancelled + ship -> shipped` is **invalid**.
- A repeated `confirm` may be a **recognized retry** or rejected per contract; never infer from the HTTP method.

### 9.1. State Transitions Must Check Current State at Commit

```sql
UPDATE orders
SET status = 'shipped',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'confirmed'
  AND version = :expected_version;
```

With **0 rows**, never emit `OrderShipped`. Distinguish missing/unauthorized, stale version, and invalid state **without leaking unauthorized data**.

### 9.2. Multi-Condition Transitions

`confirm` may require payment authorized, reservation active, and valid shipping address. If those live in separate services, the state machine needs an intermediate state like `confirmation_pending` or coordination. Never mark “confirmed” complete when only part of its prerequisites succeeded.

## 10. Uniqueness: Enforce in Storage, Not Just Pre-Create Queries

Two requests creating an order with the same code:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: request-A

{"externalOrderId":"WEB-1001","items":[{"sku":"SKU-07","quantity":1}]}
```

and another with `Idempotency-Key: request-B` yet the **same** `externalOrderId` in the same tenant.

Two separate operations can race:

```text
T1: SELECT... WHERE externalOrderId = WEB-1001 → none
T2: SELECT... WHERE externalOrderId = WEB-1001 → none
T1: INSERT order
T2: INSERT order
```

`SELECT` before `INSERT` races. A schema can enforce:

```sql
CREATE TABLE orders (
  id VARCHAR(80) PRIMARY KEY,
  tenant_id VARCHAR(80) NOT NULL,
  external_order_id VARCHAR(120) NOT NULL,
  status VARCHAR(32) NOT NULL,
  version BIGINT NOT NULL,
  UNIQUE (tenant_id, external_order_id)
);
```

If business keys are unique only across **active orders**, design partial uniqueness or lifecycle-aware storage mechanisms. Never slap `UNIQUE(tenant, key)` on and silently forbid reuse if the contract allows reusing codes after cancellation.

**A unique constraint violation does not prove a valid replay.** Check operation identity and request fingerprint to tell two colliding callers/operations apart from a retry of one operation.

## 11. Concurrency and Lost Updates: HTTP Preconditions

Clients A and B both read version 7:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"confirmed","shippingNote":"Morning delivery"}
```

Client A sends:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Deliver after 18:00"}
```

Client B edits atop the same stale version. If A commits first and the new representation carries strong ETag `"order-v8"`, B's `If-Match: "order-v7"` fails the HTTP precondition; per RFC 9110 precondition evaluation, **`412 Precondition Failed`** is the standard response.

### 11.1. Version Checks and Business Invariants Serve Two Goals

- **Version/ETag preconditions:** stop clients from clobbering changes committed since their last read.
- **Business invariants:** ensure that even with the latest version, transitions remain valid (e.g., never transitioning `delivered` to `cancelled`).

Holding the newest ETag **never bypasses** quantity or state rules. Conversely, checking `status == confirmed` alone does not always prevent lost updates across independent fields needing version coordination.

### 11.2. Missing `If-Match`

An API requiring conditional updates can return **`428 Precondition Required`** per contract when preconditions are omitted. With a mismatched `If-Match`, **`412`** differs from **`409 Conflict`** for business-state violations. Never collapse all concurrency cases into one status code, or clients won't know whether to refetch versions or alter workflows.

### 11.3. ETag Is Not a Version Integer Clients May Increment

ETags are **opaque** server-managed validators. Clients must not edit `"order-v7"` to `"order-v8"`. For `If-Match`, HTTP uses **strong comparison**; weak ETags like `W/"order-v7"` fail strong comparison. Bind ETags accurately to protected representations and versions per HTTP semantics, never allowing loose strings that cause false matches.

## 12. Idempotency at API Boundaries: Protecting Business Effects

A refund-creation request may be retried when its response is lost:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Refund API
    participant D as Storage
    C->>R: POST /refunds + Idempotency-Key K
    R->>D: Atomic: reserve amount, save operation K
    D-->>R: Commit
    R--xC: 201 or 202 lost on network
    Note over C: Uncertain whether operation was accepted?
    C->>R: POST /refunds + same key K and payload
    R->>D: Look up operation K
    D-->>R: K already accepted/completed
    R-->>C: Outcome per replay contract
```

**API-layer idempotency** promises that retrying one logical operation per rules causes no extra unintended business effects. It differs from **idempotent HTTP methods**: `PUT`/`DELETE` are method-idempotent in intended effect per HTTP semantics, yet do not mandate identical responses or prevent arbitrary unguarded side effects from duplicating.

### 12.1. A Sufficiently Clear Idempotency Contract

| Property | Decision to document |
| --- | --- |
| **Key** | Client generates one key per logical operation; format and length published. |
| **Scope** | Bound to tenant/merchant, endpoint or operation type, and trusted identity. |
| **Fingerprint** | Which parts of method/URI/body/semantic params must match on retry? |
| **TTL** | How long does the server retain results; what happens after TTL? |
| **States** | Semantics of `in_progress`, `accepted`, `succeeded`, `failed`? |
| **Replay** | Returns original status/body/Location or current equivalent per contract? |
| **Key reuse with different payload** | Returns conflict error, never silently accepts as old request. |
| **Races** | How are two concurrent same-key requests arbitrated atomically? |
| **Downstream** | How are side effects deduplicated across payment providers, outboxes, ledgers, and consumers? |

**No single default fits all APIs.** Providers may replay stored results for completed operations, return `409` while the same key runs, or expose an operation-status resource. Publish clearly so clients never guess.

### 12.2. Do Not Fingerprint Raw JSON Without Contracts

Two payloads with different key order may carry identical semantics, whereas `"000123"` and `"123"` may be **distinct** IDs. Fingerprint canonicalization must follow **contract-defined rules**, never auto-coercing types, stripping leading zeros, or lowercasing business IDs. For JSON with duplicate keys, parsers diverge; reject ambiguous inputs lacking safe semantics.

### 12.3. Store the Operation Record with the Transition

Pattern:

```text
BEGIN TRANSACTION
  INSERT operation(scope, key, fingerprint, status='processing')
      with UNIQUE(scope, key)
  CHECK payment refundable amount / reserve amount atomically
  INSERT refund reservation / business resource
  INSERT outbox event for committed transition
  UPDATE operation status='accepted', result reference
COMMIT
```

If inserting the operation and committing the business effect happen in uncoordinated commits, a crash causes “refunded without remembering idempotency key” or “remembered key without refund.” Design transactions/operation recovery to close those gaps.

## 13. Put Business Invariants and Idempotency on the Same Write Path

Suppose a client sends two requests with different idempotency keys for the same refund source and amount. **Key-based idempotency does not block** two distinct logical operations from exceeding `capturedAmount`. Conversely, `totalRefund <= captured` cannot tell whether a call is a replay of one operation or a valid second refund.

Three layers coexist:

1. **Operation identity:** one key in scope never creates two operation records.
2. **Business uniqueness:** a source reference cannot duplicate when forbidden by contract.
3. **Resource invariants:** across any number of valid logical operations, total amounts never exceed bounds.

Never replace all three with “POST has Idempotency-Key so it's safe.” Test each layer separately under races.

## 14. Outboxes, Duplicate Events, and Invariants in Async Integration

An order commits `shipped` and must emit an event to delivery. If DB commits first yet publishing fails, downstream misses the shipment. If published before commit and DB rolls back, downstream acts on a transition that never occurred.

### 14.1. Transactional Outbox

Implemented inside one DB transaction:

```text
BEGIN
  UPDATE order status/version with atomic condition
  INSERT outbox(eventId, aggregateId, version, type, payload)
COMMIT

Background publisher:
  Read unpublished outbox rows
  Publish event
  Mark sent per policy
```

Outboxes **bind state changes to event-emission intent** in one transaction. Publishers may still emit **duplicates** if ACKs drop, so consumers need idempotent handling keyed by `eventId`, business key, or aggregate version.

### 14.2. Consumer Inboxes / Deduplication

```sql
BEGIN;

INSERT INTO processed_events(consumer_name, event_id)
VALUES (:consumer_name, :event_id)
ON CONFLICT DO NOTHING;

-- ONLY if INSERT actually created a new row:
--   apply event's business transition in the same transaction.

COMMIT;
```

**PostgreSQL-style SQL pseudocode** where application code must verify inserted row counts before writing business effects. Separating marking “processed” and updating resources into two transactions risks dropping event logic if crashing in between.

### 14.3. “Exactly Once” Must State Its Scope

In distributed systems, never promise “events deliver literally once” solely on account of a message broker. You can guarantee **a business effect is written at most once in specific storage** via unique constraints, transactions, and dedup, even while multiple deliveries/attempts happen. For emails, outbound HTTP calls, or external payments, use downstream idempotency/reconciliation to control side effects.

## 15. Cross-Service Invariants Need Intermediate States and Recovery

A checkout spans Payments, Inventory, and Orders:

```mermaid
flowchart LR
    A["Create checkout"] --> B["Reserve stock"]
    B --> C["Authorize payment"]
    C --> D["Confirm order"]
    B -->|Insufficient stock| X["Reject checkout"]
    C -->|Payment failed| Y["Release reservation"]
    D -->|Commit failed| Z["Reconcile / retry / compensate"]
```

Without a distributed transaction enforcing atomicity across all three services, they cannot be assumed **always synchronized at every instant**. Contracts should express:

```text
checkout.status:
  pending
  reserving_stock
  authorizing_payment
  confirmed
  rejected
  compensation_pending
  failed_needs_reconciliation
```

### 15.1. Strong Invariants vs. Convergent Invariants

- **Strong invariant:** never approve two refunds exceeding captured funds **at the payment ledger**; enforce atomically at the authoritative store.
- **Convergent consistency goal:** analytics Orders projections eventually receive all events and align within a defined window.
- **Workflow guarantee:** if payment authorized yet order fails to confirm, the system **will retry or void authorization** per rules/timeouts, stating completion semantics, failure reporting, and manual-intervention paths.

Never describe an “eventual” consistency goal as an invariant that holds at every instant. Define **valid intermediate states, verification points, deadlines, and recovery paths**.

### 15.2. Compensation Is Not Always a Perfect Undo

A saga can compensate to release stock or void a payment authorization, yet a sent email cannot be “pulled back” from an inbox. Captured money may require a **new refund transaction**, not erasing past ledger rows. Thus compensation is an **additional business action** with its own invariants and audits, not mathematical reversal of every side effect.

## 16. Temporal and Event-Ordering Invariants

Some invariants depend on time:

- Never redeem a reservation after `expiresAt`.
- Never accept a discount after a promotion ends.
- An event with a lower sequence than applied state must never roll back newer state.
- A settlement must never record before mandatory business prerequisites complete.

### 16.1. Use Authoritative Time Sources

Suppose a client sends:

```json
{
  "reservationId": "RES-17",
  "clientOccurredAt": "2026-11-27T08:10:00Z"
}
```

If the rule is “reservation unexpired **when accepted by the server**,” the server must not trust `clientOccurredAt` as authoritative. Clients can be offline, clock-skewed, or forged. Check against the authoritative component's clock or agreed policy at the transaction boundary.

### 16.2. Races Between Expiry Jobs and Confirmations

An expiry worker and a confirm command can both see reservation `active`. If both use read-then-write, both can trigger side effects. Conditional updates prevent this:

```sql
UPDATE reservations
SET status = 'confirmed',
    version = version + 1
WHERE id = :id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP;
```

Similarly, the expiry worker transitions `active -> expired` only once past deadline. Storage atomicity ensures only one transition commits; account for DB transaction-timestamp semantics and boundary-edge policies.

### 16.3. Event Ordering and Versions

If a consumer receives `OrderDelivered(version=12)` followed by `OrderShipped(version=11)`, it must never revert final state from `delivered` to `shipped`. Use aggregate versions, expected versions, causal ordering, or state-machine guards per system. Relying solely on client timestamps to determine “newer” fails under clock skew.

## 17. Authorization Is a Security Invariant Across the Entire Operation

A caller holds an `orders:write` token yet targets another tenant's order. Checking scope before writing **is not enough**:

```http
POST /v1/orders/ORD-OTHER-TENANT/cancellations HTTP/1.1
Authorization: Bearer <caller-token>
Content-Type: application/json

{"reason":"requested"}
```

Minimum checks:

1. Valid credential for the API, correct audience and issuer.
2. Identity/tenant from authenticated sources, never trusting self-declared `tenantId`.
3. Caller authorized for `cancel` on that **specific order**.
4. Resource in a cancelable state.
5. Side effects and outboxes apply solely within the authorized tenant.

### 17.1. Include Permission Scope in Conditional Writes Where Appropriate

```sql
UPDATE orders
SET status = 'cancelled',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND status IN ('created', 'confirmed');
```

This alone is not a complete authorization policy: a user might only cancel **their own orders**, whereas tenant predicates only isolate tenants. Still, predicates shrink blast radius during races.

### 17.2. Never Leak Data Through Error Classification

If an order belongs to another tenant, return `404` per non-disclosure policy. Never return `409 ORDER_ALREADY_DELIVERED` for an order the caller **is forbidden to know about**. Error codes, `currentState`, and response timings can all leak information.

## 18. Separating Validation Errors, Precondition Errors, and Invariant Conflicts

An operation can be rejected for distinct reasons. Accurate HTTP codes help clients choose recovery behavior.

| Situation | HTTP typically considered | Reason | What should the client do? |
| --- | --- | --- | --- |
| Malformed JSON syntax | `400 Bad Request` | Request unparseable. | Fix payload. |
| Negative `amountMinor` or wrong type | `400`/`422` per contract | Invalid request content. | Fix value. |
| Resource absent / undisclosed | `404 Not Found` | No usable target. | Verify ID / permissions. |
| Resource exists, state forbids action | `409 Conflict` | Conflicts with current state. | Fetch fresh state, switch workflow. |
| Business key used by another operation | `409 Conflict` | Violates uniqueness rule. | Reconcile / choose another reference. |
| `If-Match` mismatches | `412 Precondition Failed` | HTTP precondition failed. | Re-fetch version and decide again. |
| Missing required `If-Match` | `428 Precondition Required` | API requires conditional request. | Fetch validator and resend header. |
| Rate quota exceeded | `429 Too Many Requests` | Caller traffic exceeded limit. | Backoff/defer per contract. |
| Service overloaded / unavailable | `503 Service Unavailable` | Temporary capacity failure. | Controlled retry, check idempotency. |
| Unclassified code / transaction failure | `500`/`503` or suitable error | Do not assume bad input. | Investigate and recover per policy. |

### 18.1. 409 Does Not Mean Clients Should Retry Continuously

If `REFUND_LIMIT_EXCEEDED` occurs because no refundable balance remains, retrying every second just adds load. Conversely, a `409` due to an in-progress idempotency key **may** recover via polling/status lookup per contract, needing a **distinct code**.

### 18.2. 412 Does Not Mean an Invariant Was Broken

`412` means the **request failed an HTTP precondition**; the server need not determine whether the transition would violate invariants absent preconditions. Clients must never swap ETags or force overrides just to clear a conflict.

### 18.3. Never Turn Every Error into 500

A stock reservation failing because inventory ran out is a **predictable business outcome**, not broken infrastructure. Returning `500` makes retry middleware loop needlessly and overload the system. Separate **business rejections** from **system failures** in error catalogs and metrics.

## 19. Problem Details: Clarifying Which Invariant Rejected the Request

RFC 9457 provides `application/problem+json` for structured HTTP errors:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-92c1

{
  "type": "https://inventory.example.org/problems/insufficient-stock",
  "title": "Cannot reserve due to insufficient available stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "detail": "Requested quantity exceeds allocatable stock.",
  "operation": "reserve_stock"
}
```

`code`, `operation`, and `X-Request-ID` are API extensions/conventions, **not mandatory members of RFC 9457**. `type` identifies the problem type stably for consumers; `title`/`detail` are human-readable text that may be localized.

### 19.1. Should Remaining Stock Be Returned?

A `409 INSUFFICIENT_STOCK` may return `availableQuantity` if the caller **is permitted to know it** and the snapshot is meaningful. Yet that figure can change immediately after the response under concurrency; it is not a reservation. For external tenants or sensitive catalogs, disclosing stock counts may violate privacy or trade secrets. **More error metadata is not always better.**

### 19.2. An Invariant-Keyed Error Catalog

| Invariant / code | Illustrative HTTP | Condition | Recovery path |
| --- | --- | --- | --- |
| `INSUFFICIENT_STOCK` | `409` | Insufficient reservable quantity remaining. | Lower quantity / pick another warehouse; no blind retries. |
| `EXTERNAL_REFERENCE_CONFLICT` | `409` | Business key already owned by another resource. | Reconcile or pick another valid key. |
| `INVALID_ORDER_TRANSITION` | `409` | Current state forbids command. | Fetch fresh state / switch workflow. |
| `REFUND_LIMIT_EXCEEDED` | `409` | Total refunds + holds exceed captured funds. | Reduce amount / reconcile. |
| `STALE_RESOURCE_VERSION` | `412` | `If-Match` unsatisfied. | Re-fetch, review, and decide again. |
| `PRECONDITION_REQUIRED` | `428` | Missing required conditional header. | Fetch validator and include header. |
| `IDEMPOTENCY_KEY_REUSED` | `409` per contract | Same key with different request fingerprint. | Start a new operation with a new key if genuinely intended. |
| `INVALID_AMOUNT` | `422` per contract | Wrong type/range/currency/precision for amount. | Fix input. |

**Never write client business logic by parsing `detail` strings.** Branch on status and committed `type`/`code`, and handle non-JSON error bodies when failures originate at gateways.

## 20. HTTP Responses Must Reflect the Stage Reached

In workflows with async steps, **received**, **accepted**, **committed**, and **settled** differ.

| Stage | How to publish | What the provider actually promises |
| --- | --- | --- |
| HTTP bytes received | Not necessarily a success response. | Traffic reached gateway, no operation yet. |
| Validated and job durably accepted | `202 Accepted` + operation ID/status URL. | Job accepted for processing, not guaranteed to succeed. |
| Transaction resource durably created | `201 Created` + `Location`. | Resource exists per contract, business postconditions true up to committed level. |
| Update succeeded without needing body | `204 No Content`. | Update finished per API contract; no body returned. |
| Business invariant blocked | `409`, `412`, `422`... | Forbidden effect not committed per policy; accurate error mapping. |
| No HTTP response due to timeout | Network failure. | Client **does not know** whether transaction committed. |

### 20.1. 202 Does Not Assert Business Success

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json

{
  "operationId": "OP-1042",
  "status": "pending",
  "links": {"self":"/v1/operations/OP-1042"}
}
```

Clients can poll `GET /v1/operations/OP-1042` or receive webhooks per contract. Later the operation becomes `succeeded`, `rejected`, `failed`, or `compensation_pending`. **Never send a new business command just because a job isn't done yet** once the API accepted the original operation.

### 20.2. Never Hide Failure Conditions Behind 200 Responses

Patterns like `HTTP 200 {"success":false,"error":"insufficient_stock"}` confuse HTTP intermediaries and retry logic. When business logic rejects a request, use an appropriate error status and structured error body. An exception is an **operation resource** holding `status: rejected` whose GET returns `200`; there `200` means querying the operation succeeded, **not that the business operation succeeded**.

## 21. Designing a Sample Refund Contract: Request, Effects, and Errors

Suppose the Refund API creates refunds against a captured payment:

```http
POST /v1/payments/PAY-9/refunds HTTP/1.1
Host: payments.example.org
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: refund-order-1042-partial-1

{
  "amountMinor": 200000,
  "currency": "VND",
  "reason": "returned_items"
}
```

**Illustrative contract** for the operation:

1. `PAY-9` belongs to the authenticated merchant/tenant and the caller holds refund permissions.
2. `amountMinor` is a positive integer in valid matching currency without silent precision conversion.
3. Payment is captured and in a refundable domain state.
4. `refunded + reservedRefunds + requestedAmount <= capturedAmount` at reservation commit.
5. Same `Idempotency-Key` in scope with matching request fingerprint creates no second refund.
6. Upon creating the refund record, return refund/operation ID, meaningful status, and lookup path.
7. If settled asynchronously downstream, the refund may be `pending`; **never call it completed** prior to settlement.

### 21.1. Response When the Operation Is Created

```http
HTTP/1.1 201 Created
Location: /v1/refunds/RF-19
Content-Type: application/json

{
  "id": "RF-19",
  "paymentId": "PAY-9",
  "amountMinor": 200000,
  "currency": "VND",
  "status": "pending"
}
```

`201` here promises the **refund resource was created**, **not** that funds finished settling. If the API runs as a job without immediately creating a refund resource, `202` fits better. Clarify the distinction in the contract.

### 21.2. Response When the Invariant Rejects

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://payments.example.org/problems/refund-limit-exceeded",
  "title": "Cannot refund more than remaining allowed amount",
  "status": 409,
  "code": "REFUND_LIMIT_EXCEEDED"
}
```

Never dispatch an external “attempt refund with provider” **before** atomically holding refund budget. If a downstream can decline after reservation succeeds, release or adjust the hold cleanly via state transitions so balances never stay trapped.

## 22. OpenAPI 3.1: Documenting Invariants via Preconditions and Responses

OpenAPI describes request/response schemas, yet cannot enforce runtime data invariants by itself. Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Refunds API
  version: 1.0.0
servers:
  - url: https://payments.example.org/v1
paths:
  /payments/{paymentId}/refunds:
    post:
      summary: Create a refund request
      description: >
        Accepted only when the caller is authorized on the payment,
        amountMinor is a positive integer in matching currency, and
        total refunded + currently held + requested amount does not
        exceed capturedAmount. Verified atomically at reservation commit.
        Idempotency-Key identifies one logical operation within merchant
        and endpoint scope under published TTL policy.
      parameters:
        - name: paymentId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Reuse same key and request for retries; reusing key for
            a different request is rejected per contract.
          schema:
            type: string
            minLength: 1
            maxLength: 255
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [amountMinor, currency, reason]
              properties:
                amountMinor:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  enum: [VND]
                reason:
                  type: string
                  enum: [returned_items, duplicate_charge, other]
      responses:
        "201":
          description: Refund resource created; may be pending
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Refund"
        "404":
          description: Payment absent or undisclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "409":
          description: Business invariant, state, or idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Semantically invalid input data
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Refund:
      type: object
      required: [id, paymentId, amountMinor, currency, status]
      properties:
        id:
          type: string
        paymentId:
          type: string
        amountMinor:
          type: integer
        currency:
          type: string
        status:
          type: string
          enum: [pending, succeeded, failed]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Stable extension defined by the API.
```

This is **illustrative API documentation**, not something deployable by pasting YAML. `description` documents invariants, while transactions, uniqueness, auth, and idempotency must be enforced at runtime. For currencies other than VND or different scales, adapt schemas and rules to your product rather than treating `enum: [VND]` as universal.

### 22.1. What Schemas Can—and Cannot—Do

- `type: integer` and `minimum: 1` check individual fields.
- `required` catches missing fields in JSON objects.
- `enum` restricts supported values.
- `responses` help clients recognize expected error shapes.
- **JSON Schema alone cannot** verify `refunded+reserved+amount <= captured`, block concurrency races, or check whether the user has refund permissions on that resource.

## 23. Handler Design: Writing Exactly Once at the Transaction Boundary

The TypeScript pseudocode below illustrates the **implementation idea**, not production code:

```typescript
type RefundCommand = {
  paymentId: string;
  amountMinor: number;
  currency: string;
  reason: string;
  idempotencyKey: string;
};

async function createRefund(cmd: RefundCommand, auth: AuthContext) {
  validateRequestShape(cmd); // type/range/currency
  requirePermission(auth, "refunds:create");

  const fingerprint = canonicalFingerprint({
    operation: "create-refund",
    paymentId: cmd.paymentId,
    amountMinor: cmd.amountMinor,
    currency: cmd.currency,
    reason: cmd.reason
  }); // Algorithm must be defined by contract.

  return database.transaction(async (tx) => {
    // Lock or compare-and-swap matching actual payment scope.
    const payment = await tx.lockPayment({
      id: cmd.paymentId,
      merchantId: auth.merchantId
    });
    if (!payment) throw notFound();
    authorizeRefundPayment(auth, payment);

    const prior = await tx.findOperationByKey({
      merchantId: auth.merchantId,
      operationType: "create-refund",
      key: cmd.idempotencyKey,
      forUpdate: true
    });
    if (prior) {
      if (prior.fingerprint !== fingerprint) {
        throw conflict("IDEMPOTENCY_KEY_REUSED");
      }
      return prior.storedResult; // Or state/response replay per contract.
    }

    if (payment.status !== "captured") {
      throw conflict("PAYMENT_STATE_CONFLICT");
    }
    const available = payment.capturedMinor
      - payment.refundedSucceededMinor
      - payment.refundHeldMinor;
    if (available < cmd.amountMinor) {
      throw conflict("REFUND_LIMIT_EXCEEDED");
    }

    const refund = await tx.insertRefund({
      paymentId: payment.id,
      merchantId: auth.merchantId,
      amountMinor: cmd.amountMinor,
      currency: cmd.currency,
      status: "pending"
    });

    await tx.increaseRefundHeld(payment.id, cmd.amountMinor);
    await tx.insertIdempotencyOperation({
      merchantId: auth.merchantId,
      operationType: "create-refund",
      key: cmd.idempotencyKey,
      fingerprint,
      storedResult: refund
    });
    await tx.insertOutbox("RefundRequested", refund.id);
    return refund;
  });
}
```

**Warning about this example:** Calling `findOperationByKey` then `insertIdempotencyOperation` **does not sufficiently protect concurrent inserts** when two same-key requests run concurrently. Storage needs **`UNIQUE(merchantId, operationType, key)`**, proper transaction isolation/locking, and conflict handling to catch unique violations and re-read the operation. Likewise, `lockPayment` must genuinely serialize payment counter updates in the DB, not just exist as a method name; otherwise races remain.

### 23.1. What Production Needs Additionally

1. **Authentication and merchant scope:** use trusted credentials, never taking merchant ID from request bodies.
2. **Amount precision:** verify currency/units and use exact types matching system contracts.
3. **Unique constraints:** on idempotency keys, refund IDs, provider references, and business keys.
4. **Atomic writes:** balance/hold updates, refund rows, operation records, and outboxes need clear transaction semantics.
5. **Isolation:** transactions must not let two requests both exhaust balances against stale snapshots.
6. **Error mapping:** separate predictable business rejections from infrastructure errors, hiding unauthorized payment details.
7. **Downstream processing:** idempotent provider calls, settlement/reconciliation, and releasing holds on failure.
8. **Crash recovery:** workers may redeliver outbox events, and operations may stay pending longer than usual.
9. **Tracing/Audit:** log operation IDs and state transitions without raw tokens or PII.
10. **Response replay:** if an earlier response dropped, return the prior operation rather than creating a new refund.

## 24. Testing Invariants: Not Just Testing One Happy Request

Invariants govern **all valid transitions** and contention schedules. Tests need more than schema checks or JSON snapshots.

### 24.1. Test Categories

| Category | Example | What to verify |
| --- | --- | --- |
| Input boundary | `quantity=0`, `amountMinor=-1`, null, wrong type | Invalid requests rejected before business writes. |
| Precondition | Stale ETag | `412`, no update despite valid payload. |
| State machine | Cancel `delivered` | `409` and zero cancellation side effects created. |
| Unique key | Two creates sharing `(tenant, externalId)` | At most one resource in scope. |
| Concurrent stock | N reserve requests exceeding available stock | Committed reservations never exceed threshold. |
| Concurrent refunds | Two refunds summing past captured amount | Cannot both commit full amounts. |
| Retry same key | Same POST/key/payload repeated multiple times | At most one logical operation / business effect. |
| Key reuse different payload | Same key with different amount | Conflict error, never returning old operation as new request. |
| Crash after commit | Response lost after transaction commits | Replay/lookup finds operation without duplicates. |
| Crash before commit | Handler dies mid-transaction | No half-written business state remains. |
| Outbox duplicate | Event published twice | Consumer business effect never repeats outside contract. |
| Event reorder | Version 12 arrives before version 11 | Never overwrites newer state with stale state. |
| Expiry race | Confirm and expire reservation concurrently | Never both confirms and releases the same reservation. |
| Tenant crossover | Tenant A user acts on tenant B order | Neither commits nor leaks unauthorized state. |
| Downstream outage | Refund provider times out | Valid pending/reconcile state, never marks fake success. |
| Data migration | Adding unique constraint to legacy data | Collision-resolution plan before enabling constraint. |

### 24.2. Property-Based Testing

Rather than checking only a few static cases, generate conditional operation sequences:

```text
Initial state:
  onHand = 20
  reserved = 0
  safetyStock = 2

Random operations:
  reserve(q)
  release(reservationId)
  expire(reservationId)
  adjustOnHand(delta)

After every committed transition:
  reserved >= 0
  onHand - reserved - safetyStock >= 0
  every active reservation is counted exactly once
```

**Note:** generators must model permitted states, permissions, timeouts, and consistency semantics. If the system allows overselling, test against the oversell policy rather than forcing the wrong domain invariant.

### 24.3. Concurrent / Stress Testing

Run multiple workers hitting hot resources simultaneously. Tests need:

- Requests starting nearly simultaneously, not sequentially.
- Random delays between read/write steps to surface races.
- Handling lock contention, deadlocks, serialization errors, and transaction retries.
- Inspecting **actual database state** post-test, not just HTTP statuses.
- Inspecting outboxes, events, and downstream effects to catch double-sends.
- Running against real production-like databases/isolation, because SQLite/in-memory mocks often miss production locking semantics.

### 24.4. Fault Injection

Simulate crashes at every milestone: after inserting operation, after holding balance, before commit, after commit before sending response, before/after publishing outbox, before/after downstream ACK. **Every milestone needs a designed recovery path**, and invariants must hold at promised commit points.

## 25. Observing and Verifying Invariants in Production

Code guarantees alone aren't enough; distributed environments face bugs, migrations, manual fixes, and outages. Add **telemetry/reconciliation** for high-value invariants.

| Signal | What to monitor | Alert condition |
| --- | --- | --- |
| Stock invariant | `onHand - reserved - safetyStock` per permitted scope | Negative values outside policy. |
| Refund bound | `captured - refundedSucceeded - held` | Negative values or holds stuck too long. |
| Unique keys | Violations by scope/code | Sudden spike after client rollout or race. |
| Invalid transitions | `INVALID_ORDER_TRANSITION` per endpoint | Clients sending bad-state commands, possibly from event lag. |
| Stale versions | `412`, `428` by client versions | Lost-update protection bypassed or overly stale clients. |
| Idempotency | Replay counts, key collisions, fingerprint conflicts | Retry storms or key misuse. |
| Async workflows | Age of pending/compensation states | Stuck workflows, unrecovering downstreams. |
| Outbox/inbox | Undelivered events, duplicate deliveries | Stalled progress or non-deduplicating consumers. |
| Security | Cross-tenant attempts, auth denials | BOLA probes, scoping bugs. |
| SLO/capacity | p95/p99 latency, lock waits, DB aborts | Hot-resource contention. |

### 25.1. Do Not Turn Invariant Checkers into a New Load Source

Running full-warehouse or full-ledger reconciliation queries every second can overload the database. Instead:

- Check strong invariants instantaneously inside transactions.
- Maintain monitored commit-time assertions/counters.
- Run scheduled, sharded batch reconciliations.
- Use anomaly detection on samples or suitable read models.
- Have procedures to halt dangerous mutations and repair data on drift.

**Monitoring does not replace enforcement.** Checking `reserved <= onHand` at end-of-day lets stock oversell all day long.

### 25.2. Never Leak Security Data in Errors or Metrics

Expose only consumer-needed errors; keep raw order IDs, emails, access tokens, and payment details out of metric labels. Audits should retain operation IDs, actors, state transitions, sources, and timestamps under proper access controls and retention.

## 26. Changing an Invariant Is an API Contract Change

An invariant may tighten or relax with product needs:

| Change | Compatibility risk |
| --- | --- |
| Order IDs from globally unique to per-tenant unique | Breaks old lookups/keys, migrations, and cache keys. |
| Adding safety-stock thresholds | Reserve calls that used to pass now get `409`. |
| Allowing cancel when `shipped` | New shipping compensation/coordination workflows need guarantees. |
| Forbidding cancel after `confirmed` | Legacy clients must update flows or UIs. |
| Requiring `If-Match` on PATCH | Clients omitting preconditions get `428`. |
| Requiring mandatory `Idempotency-Key` | SDKs and retry logic must upgrade. |
| Shortening idempotency record TTL | Late retries risk creating new operations. |
| Changing refundable-balance formula | Pending refunds/holds and reconciliation behave differently. |
| Moving sync command to `202` async | Clients must track operation IDs and terminal states. |

### 26.1. Documenting Invariant Versions

You need not expose internal DB constraint names publicly, yet must publish **conditions consumers may encounter**, statuses/error codes, retry semantics, and postconditions. When tightening constraints:

1. Audit existing data for violations.
2. Identify consumers relying on legacy behavior.
3. Run data migrations/repairs before enabling enforcement.
4. Test concurrency across both old and new paths during rollout.
5. Announce error/state/precondition changes to partners.
6. Measure drift and ensure **non-destructive rollback plans**.

### 26.2. Never Drop Invariants for “Backward Compatibility”

If a legacy API had a bug allowing over-refunding, you cannot preserve over-refunding just because old clients used it. Fix enforcement, help partners migrate to valid workflows, and communicate clearly — never elevate a bug into a guaranteed contract.

## 27. Case Study: Two Individually Valid Refund Requests That Fail Together

### 27.1. Context

A payment captured 500,000 VND, of which 200,000 VND was already refunded; 300,000 VND remains refundable. Two independent systems send:

- Request A: refund 200,000 VND for returned items.
- Request B: refund 200,000 VND for misdelivered parcel.

Each carries a distinct idempotency key because they are **two distinct logical operations**. Backend checks:

```text
refundable = captured - refundedSucceeded
if requested <= refundable:
    send refund to payment provider
    insert refund row
```

Both A and B read `refundable=300000` before either commits, and both call the payment provider. Total refunded becomes 600,000 VND, exceeding the 500,000 VND captured.

### 27.2. What Failed to Save the System

- **Schema validation:** `amountMinor=200000` is a valid positive integer.
- **Authentication:** both callers hold valid tokens.
- **Idempotency-Key:** different keys mean both requests are distinct operations.
- **Check-then-act:** both read an accurate balance at read time without commit-time protection.
- **HTTP 201 response:** only states the API created a resource; doesn't prove the monetary invariant held.

### 27.3. Redesign

1. State the invariant: `refundedSucceeded + reservedOrProcessing <= captured` per payment/currency.
2. Designate the payment ledger or balance record as the **authoritative source**.
3. Atomically reserve `amountMinor` before calling the payment provider; if insufficient, return `409 REFUND_LIMIT_EXCEEDED`.
4. Persist refund resource, idempotency record, and outbox event in an appropriate transaction.
5. Publisher/worker calls downstream with a **provider idempotency key** and records outcomes; timeouts stay pending/reconciling rather than launching new operations.
6. On definitive refund failure, release the amount hold via version-controlled transitions; on success, move hold to `refundedSucceeded` without raising total past captured.
7. Prevent expired/stale workers from releasing holds of operations already succeeded or transitioned elsewhere.
8. Monitor negative `refundable`, aged pending refunds, duplicate events, and reconciliation status.

### 27.4. Re-Evaluating Under Two Concurrent Requests

```text
captured: 500000
refundedSucceeded: 200000
held: 0
available: 300000

A reserves 200000 (commits):
  held = 200000
  available = 100000

B reserves 200000 (commit-time condition):
  100000 < 200000 → rejected

Invariant holds at commit time:
  refundedSucceeded + held <= captured
```

This assumes storage enforces **atomic/serializable transitions across related updates**. If A and B run against two uncoordinated datastores, design a shared refund-budget authority or suitable quota-allocation protocol.

**Case study conclusion:** business invariants must be **enforced at the right boundary and tested under concurrent execution schedules**, not just checked for single-request validity.

## 28. Applied Exercises

**Exercise 1 — Validation vs. invariant.** `quantity=3` is a positive integer while warehouse `available=2`. Which is a validation rule, and which is an invariant/precondition? Why is JSON Schema alone insufficient?

**Exercise 2 — Scope.** Two partners both send `externalOrderId="000123"`. When is it a duplicate? If the API uses global uniqueness instead of `(partnerId, externalOrderId)`, what can break?

**Exercise 3 — Race.** Two requests both read `available=5` and reserve 3. Why do `SELECT` then `UPDATE` usually fail to preserve the invariant? Propose an atomic operation.

**Exercise 4 — Guarding every write path.** The reservation endpoint has guards, yet an admin API can decrease `onHand` unchecked. Is the invariant safe? What must change?

**Exercise 5 — Statuses.** An order is `delivered`, and a valid caller requests `cancel`. How should it respond and which status fits? What if the caller lacks permission to view the order?

**Exercise 6 — ETag.** A client sends PATCH with `If-Match: "order-v7"` while the server holds `"order-v8"`. How does `412` differ from `409`? Should the client swap the header to v8 and retry?

**Exercise 7 — Idempotency.** A client POSTs a refund with key K and loses the response. Should retrying with the same key/payload create a new refund? What if retrying the same key with a different amount?

**Exercise 8 — Duplicate logical operations.** Two refund requests carry keys K1 and K2, each for 200,000 VND, with 300,000 VND left. Why does key-based idempotency not prevent overspending?

**Exercise 9 — Money.** Why can `0.1 + 0.2` in binary float break business checks? How should money be represented?

**Exercise 10 — Outbox.** DB commits `shipped` state yet publishing the event times out; the worker retries and emits twice. Which invariant must consumers enforce?

**Exercise 11 — Saga.** Payment authorized, yet confirming the order fails. Can we claim the three-service transaction was atomic? How should outcomes and compensation be modeled?

**Exercise 12 — Time.** A reservation expires on the server at 10:00, and a client sends `clientOccurredAt=09:59` at 10:02. Should it be accepted based solely on client time?

**Exercise 13 — 202.** An API returns `202 Accepted` and an operation ID while work is unfinished. Can the consumer assume the final business invariant passed and record “order confirmed”?

**Exercise 14 — Isolation.** A SQL update filters by `orderId` while omitting `tenantId`, using a token with write scope. Why can this still violate security invariants?

**Exercise 15 — Testing.** You wrote unit tests for one succeeding reserve and one failing reserve. Why is that insufficient? Name at least three additional test approaches.

**Exercise 16 — Policy change.** Previously the API permitted canceling when `shipped`; now it forbids it. What needs updating across contracts, tests, and consumer migration?

<details>
<summary>Answer hints</summary>

1. Validating `quantity`'s type/bounds is input validation. The `available >= 0` invariant and stock-sufficiency precondition need state and atomic writes; schemas cannot guard concurrent updates.
2. Duplication depends on published scope. If each partner has its own namespace, global uniqueness falsely rejects or leaks info about other partners; use trusted partner IDs and scoped unique constraints.
3. Both requests read the same stale state and write. Use atomic conditional UPDATEs, locks/transactions, or suitable consensus; reservation creation and balance updates must commit together.
4. No. Every command affecting `onHand`/`reserved` must enforce the same invariant, not just the reservation endpoint. Use shared authority/constraints and test admin adjustments.
5. `409 INVALID_ORDER_TRANSITION` per policy because the resource exists yet state forbids the command; if unauthorized, return `403`/`404` to avoid disclosing state.
6. `412` is a failed HTTP precondition; `409` is typically a business-state conflict. Clients must re-fetch and review fresh data rather than forcing versions to overwrite.
7. Never create a new refund while the same key/scope/fingerprint remains active; return outcome/operation state per contract. Same key with different amount must be rejected to avoid mixing two operations.
8. K1 and K2 are two distinct logical operations, each valid under its key. Enforce the amount invariant atomically, not just idempotency.
9. Binary floating point cannot represent many decimal fractions accurately; use integer minor units or exact decimal types with published currency/scale/rounding.
10. At-least-once delivery causes duplicates. Consumers need transactional dedup/inboxes so one event ID creates no extra business effects outside contract; also check versions/order.
11. No, absent coordinated transactions. Use pending/compensation/reconciling states, release/void authorizations per policy, report operation statuses, and guard invariants at each authority.
12. No, when rules depend on server acceptance time. Client time is untrusted due to offline lag/skew; server/DB must check authoritative time at transition.
13. Not yet. `202` only means accepted, not succeeded. Poll the operation/webhook and mark complete only once postconditions are confirmed.
14. Broad scope does not replace object/tenant-level authorization. Queries missing tenant predicates can mutate another organization's order, causing unauthorized changes even if business checks pass.
15. Add concurrent stress tests, property-based sequences, fault injection after commit / before response, duplicate events, and assertions on actual DB/outbox state; sequential unit tests miss races.
16. Update state machines, error codes, docs/OpenAPI, negative tests, and client handling; announce deprecation/migration for valid workflows, never keeping risky forbidden transitions.

</details>

## 29. Checklist for Designing Verifiable Invariants at APIs

1. **Definition:** Does every invariant have an ID, clear predicate, scope, units, and authoritative state source?
2. **Timing:** Must the invariant hold at commit, at terminal state, or after a reconciliation deadline?
3. **All write paths:** Are all commands, jobs, migrations, and admin tools touching related data listed?
4. **Validation:** Are input formats/types/ranges, missing/null fields, and semantic constraints checked per contract?
5. **Authorization:** Are operations, tenants, objects, fields/relationships, and blast radius verified via trusted identity?
6. **Preconditions:** Are state guards, versions, `If-Match`, or `If-None-Match` used where needed?
7. **Atomicity:** Do checks and writes happen as one atomic transition without check-then-act races?
8. **Uniqueness:** Are business keys and operation IDs enforced in storage at the right scope, handling concurrent inserts?
9. **Idempotency:** Are same-key/same-intent, fingerprints, TTLs, in-progress states, replays, and key-reuse conflicts defined?
10. **Side effects:** Are outboxes, downstream idempotency, event dedup, and external refunds/emails/shipments controlled?
11. **Money / stock:** Are units, precision, bounds, and conservation modeled properly, including pending/held amounts?
12. **State machine:** Are permitted transitions, terminal states, expiry, and stale events guarded at commit?
13. **Distributed consistency:** Are intermediate states, compensation, retries, reconciliation, and deadlines published without false atomicity claims?
14. **HTTP contract:** Do `201/202/204` reflect accurate stages, and do `409/412/422/428` plus error codes guide client recovery?
15. **Network errors:** Do clients have operation IDs / idempotency keys to reconcile timeouts and lost responses?
16. **Security / privacy:** Do conflict errors, resource states, and metadata avoid leaking other tenants' data?
17. **Testing:** Do property tests, concurrency tests, fault injection, replays, cross-tenant checks, and DB-state assertions cover everything?
18. **Observability:** Are invariant violations, pending operations, deadlocks, duplicate deliveries, and reconciliation drift monitored?
19. **Compatibility:** Do changes to invariants, scopes, TTLs, statuses/error codes, or transitions have rollout/migration plans?
20. **Review:** Can the invariant be explained and verified independently by API, domain, and operations teams?

## 30. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method idempotency, `409`, `412`, preconditions, `ETag`, and `If-Match`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` for conditional-update policies.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH and concurrency effects on partial updates.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396): update semantics for object members and `null`.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): `test`, `replace`, `remove` operations and update ordering.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error responses and machine-readable code extensions.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): describing requests, parameters, response statuses, schemas, and additional contract constraints.
- [OWASP API Security Top 10 (2023) — API1 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): protecting authorization per resource.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): distributed systems, transactions, consistency, event ordering, and authoritative data (further reading).

**Takeaway:** **A business invariant must be stated as a verifiable predicate and enforced right at the commit boundary**, not merely checked once in a controller. **Idempotency** prevents duplicating business effects by operation identity; **concurrency control** stops individually valid operations from breaking invariants when running together; **consistency design** clarifies intermediate states and cross-service recovery. A trustworthy API contract specifies **preconditions, postconditions, status/error codes, and retry/timeout behaviors**, and verifies them with transaction constraints, concurrency tests, and operational reconciliation.
