# Designing Business Workflows with Compensating Steps and Verification Conditions

In a real-world NoSQL system, a business request rarely modifies only a single record. Checkout may need to **create an order**, **reserve inventory**, **authorize payment**, **confirm the outcome**, and **emit events** to update UIs, fulfillment, and reporting. Related data may sit in separate documents, items, partitions, or independent services. One operation succeeding does not mean all the others succeeded.

For example, the system successfully deducts stock, then the payment request fails. Simply returning HTTP 500 and moving on can leave three books held forever without any valid order. Trying to “roll back” by adding stock back without safeguards can credit stock twice if the release request arrives twice. If payment succeeded yet the network response was lost, refunding or charging again without checking the outcome can cause real damage.

The solution is rarely cramming everything into one giant transaction, because one database's transaction cannot arbitrarily span **other databases, payment gateways, email providers, or shipping carriers**. Instead, design business workflows with:

1. Clearly stated **invariants and valid states**.
2. **Preconditions** for each step.
3. **Postconditions** verified against the authoritative source.
4. **Compensating actions** when part of the work succeeded yet the workflow cannot complete.
5. **Compensation eligibility conditions and post-compensation verification**, preventing wrong-state reversals or duplicate compensation.
6. **Durable workflow state, idempotency, retries, and reconciliation** to recover from crashes, timeouts, or redelivered events.

This lesson places these principles in the **Transactions and Atomicity** chapter of Database NoSQL, illustrating with Sagas, reservations, MongoDB, DynamoDB, Redis, Cassandra, and workflows involving external services. Code snippets are educational illustrations; production implementations must verify engine versions, access controls, durability, isolation, and exact service contracts.

## 1. When Is a Local Transaction No Longer Enough?

Consider a checkout flow:

~~~text
Customer sends checkoutRequestId = req-9001

Order Service:
  create PENDING order

Inventory Service:
  hold 3 units of BOOK-01

Payment Service:
  request authorize/capture per provider contract

Order Service:
  confirm order

Event/Notification:
  emit OrderConfirmed and send notification
~~~

If all changes lived inside one document and the engine supported atomic updates, one atomic operation might suffice. Once inventory lives in a separate item, orders in another collection, and payments over an HTTPS call, there is no natural global commit unit.

Suppose each step can succeed or fail independently:

| Step | Can Succeed Independently? | Can Appear Failed After Actually Succeeding? |
|---|---|---|
| Create PENDING order | Yes | Yes, e.g., lost response after commit |
| Reserve stock | Yes | Yes, worker crashes after reserving |
| Authorize payment | Yes | Yes, provider approves then network times out |
| Confirm order | Yes | Yes, write succeeds while event not yet emitted |
| Send notification | Yes | Yes, email sent before worker acks |

**Local atomicity** remains vital for each individual step. Yet handling the full sequence requires defining intermediate states and recovery paths when a step stops short. That is why distributed systems use **Sagas** or equivalent workflows.

### Pragmatic Definition

A **Saga** is a sequence of local transactions/actions in which progress persists durable state to resume, retry, or execute compensating actions when the overall goal cannot be reached. A Saga generally does not guarantee global isolation or global atomic commits like a database transaction. While running, intermediate states are observable, so **business invariants** and authorization must be enforced at each step.

## 2. Compensation Is Not a Perfect Inverse of a Command

On a numeric variable, inversion looks easy:

~~~text
Forward: balance -= 100
Inverse: balance += 100
~~~

Real business operations are rarely that simple:

- The customer already received an email; you cannot un-read it for them.
- Funds were captured; issuing a refund takes time and may leave fees behind.
- Goods were handed to a carrier; “cancelling the order” does not teleport parcels back to the shelf.
- Seats were re-allocated after an old reservation expired; you cannot seize them back with a bare `SET`.
- Promotional prices and stock moved on; a fresh checkout cannot restore the exact prior environment.

**Compensation** is **an intentional business action addressing the consequences of an earlier step**, not necessarily restoring the entire world byte-for-byte to its prior state.

| Forward Action | Candidate Compensating Action | Why It Is Not a Pure Inverse |
|---|---|---|
| Hold 3 stock units | Release reservation if still `HELD` | Valid only before transitioning to `COMMITTED`/`SHIPPED` |
| Create `PENDING` order | Transition order to `CANCELLED` | Preserves order audit trail instead of erasing history |
| Authorize funds | Void/cancel authorization if supported | Outcome and window depend on provider |
| Capture funds | Request refund, track refund status | Refunds can be async, fail, or incur fees |
| Schedule shipment | Cancel pickup if carrier has not accepted | Once picked up, requires a return workflow |
| Send confirmation email | Send adjustment/cancellation notice | Original email cannot reliably be unsent |
| Update read model | Apply adjustment event / new version | Never overwrite state that advanced further |

A sound compensating step answers: **exactly which effect am I compensating, under what preconditions, with what identifier, has it already run, and how do I verify completion?**

## 3. Model Workflows with States, Not Just Command Lists

First, model the **order lifecycle**:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> STOCK_HELD: stock hold verified
    PENDING --> CANCELLED: invalid data/preconditions
    STOCK_HELD --> PAYMENT_AUTHORIZED: provider confirmed
    STOCK_HELD --> RELEASE_PENDING: payment cannot proceed
    PAYMENT_AUTHORIZED --> CONFIRMED: order confirmed
    PAYMENT_AUTHORIZED --> VOID_PENDING: cannot confirm order
    RELEASE_PENDING --> CANCELLED: release verified
    VOID_PENDING --> RELEASE_PENDING: authorization void verified
    CONFIRMED --> REFUND_PENDING: post-confirmation cancellation flow
    REFUND_PENDING --> REFUNDED: refund verified
~~~

This is an **illustrative state machine**. Not every system authorizes before capturing; some providers capture immediately, others capture at shipment. Pick states matching your real payment contract. A **`CONFIRMED`** order being cancelled/refunded usually enters a distinct post-confirmation workflow rather than jumping back to `PENDING` as if it never existed.

A Saga also needs **execution state for the orchestration itself**:

~~~text
NEW
RUNNING
WAITING_EXTERNAL_CONFIRMATION
COMPENSATING
COMPLETED
COMPENSATION_PENDING
FAILED_NEEDS_REVIEW
~~~

Never rely on a single boolean **`success`**. When a worker crashes after calling payment, **`WAITING_EXTERNAL_CONFIRMATION`** is far more useful than returning `false`: it signals **verify with the provider before retrying or compensating**.

### Separate Order State from Saga Execution State

~~~javascript
// Order domain state — source of truth for the order.
{
  _id: "order-9001",
  tenantId: "shop-a",
  status: "STOCK_HELD",
  checkoutRequestId: "req-9001",
  reservationId: "res-9001",
  revision: 4
}

// Saga execution state — workflow progress.
{
  _id: "saga-9001",
  tenantId: "shop-a",
  orderId: "order-9001",
  status: "RUNNING",
  nextStep: "AUTHORIZE_PAYMENT",
  attempt: 1,
  updatedAt: ISODate("2026-11-14T09:10:00Z")
}
~~~

Separating them keeps the order's business history clean while workers retry technical steps. Define one authoritative owner for each state and update them consistently—never maintain two competing “final status” fields.

## 4. State Business Invariants Before Choosing Databases

An **invariant** is a condition that must always hold across valid states. Examples:

1. **Never over-reserve:** `availableStock` is never negative when accepting a reservation.
2. **One checkout intent never creates two orders:** each `(tenantId, checkoutRequestId)` yields one business outcome.
3. **Never capture funds twice for one payment intent.**
4. **Never release stock twice for one reservation.**
5. **Never confirm an order unless its reservation is validly held and still active.**
6. **Never mark a refund complete merely because a refund API call was sent.**
7. **Never ship an order cancelled prior to handoff per contract.**
8. **All sensitive decisions use authenticated tenant/owner identity.**

Invariants must be concrete enough to test:

~~~text
Invariant:
  For inventory BOOK-01,
  each reservationId has at most one valid stock-hold effect.

Hold Preconditions:
  qty is a positive integer
  available >= qty
  reservationId does not yet exist at authoritative source

Hold Postconditions:
  reservation status is HELD,
  quantity = qty,
  stock deducted available / incremented reserved once,
  reconcilable by reservationId
~~~

In distributed systems, not every invariant can be verified with a transient multi-replica read. Choose **conditional write units**, **transactions**, or **effect ledgers** providing strong evidence.

## 5. Standard Contract Template for Forward and Compensating Steps

Each step should define a specification:

| Attribute | Question to Answer |
|---|---|
| **`stepId`** | Which step of which Saga is this, and is its ID stable? |
| **`precondition`** | When is execution permitted? Based on which state/version? |
| **`forward action`** | Which concrete operation applies the effect? |
| **`forward idempotency key`** | Will retries avoid applying the effect a second time? |
| **`success evidence`** | Which evidence confirms the step truly succeeded? |
| **`compensation trigger`** | Which failures/contexts allow or require compensation? |
| **`compensation precondition`** | Is the effect still in a compensable state? |
| **`compensation action`** | Which business action addresses the prior effect? |
| **`compensation idempotency key`** | Are compensation retries safe? |
| **`compensation evidence`** | When is compensation considered complete? |
| **`timeout / unknown outcome`** | When outcome is unclear, which authoritative source do we query? |
| **`escalation`** | When must this route to manual intervention? |

Stock-hold contract example:

~~~yaml
# Illustrative specification, not an executable config
step: RESERVE_STOCK
stepId: "saga-9001:reserve:BOOK-01"
sourceOfTruth: inventory-service
identity:
  reservationId: "res-9001-BOOK-01"
  tenantId: "shop-a"
preconditions:
  - "quantity > 0"
  - "availableStock >= quantity"
  - "reservationId not yet applied, or replay with matching payload"
forward:
  operation: "conditional reserve"
  idempotencyKey: "reserve:res-9001-BOOK-01"
verifyForward:
  - "reservationId exists with state = HELD"
  - "quantity and orderId match original intent"
onFailure:
  - "known-no-stock: no release needed"
  - "unknown-result: query reservation by reservationId"
compensation:
  precondition: "reservation state = HELD"
  operation: "transition HELD -> RELEASED and restore stock once"
  idempotencyKey: "release:res-9001-BOOK-01"
verifyCompensation:
  - "reservation state = RELEASED"
  - "release effect recorded once"
~~~

Key insight: **a stock-reservation failure does not automatically require releasing stock**. If insufficient stock definitively rejected the write without mutating state, there is nothing to compensate. If the request timed out, outcome is uncertain—**verify** before acting.

## 6. Classify Every Step Outcome into Three Categories

An inter-service call should never return just success/failure. Distinguish at least:

| Outcome | Meaning | Next Action |
|---|---|---|
| **`CONFIRMED_SUCCESS`** | Evidence proves the step applied its effect | Advance to next step, or compensate if Saga aborts |
| **`CONFIRMED_NO_EFFECT`** | Evidence proves the step applied nothing | Do not compensate this step; handle failure cause |
| **`UNKNOWN`** | Timeout, dropped response, ambiguous commit | Query/reconcile by stable ID; never guess |

Example:

~~~text
HTTP 409 from inventory with clear reason:
  reservation rejected due to insufficient stock
  -> CONFIRMED_NO_EFFECT if contract guarantees it

HTTP 200 with reservation state HELD:
  -> CONFIRMED_SUCCESS after validating response

Timeout after sending request:
  -> UNKNOWN
  -> GET /reservations/{reservationId} or query authoritative source
~~~

Even **HTTP 200** must be interpreted per contract: some APIs return “request accepted” while background work is still pending. That is not proof that **the business action completed**.

## 7. Complete Example: Creating Order, Reserving Stock, and Processing Payment

Suppose a customer orders 3 copies of `BOOK-01` for 240,000 VND.

~~~text
Intent details:
  tenantId           shop-a
  checkoutRequestId  req-9001
  orderId            order-9001
  reservationId      res-9001
  paymentIntentId    pay-9001
  amountMinor        240000
  currency           VND
~~~

These IDs belong to a **stable business intent**. Never mint a **new `paymentIntentId`** on retry after a timeout if doing so can cause the provider to create multiple charges.

| Step | Forward Action | Verification Condition | Compensation If Needed |
|---|---|---|---|
| 1 | Create `PENDING` order | Order exists; `checkoutRequestId` and payload fingerprint match | Mark `CANCELLED`, keep audit trail |
| 2 | Hold stock via `reservationId` | Reservation `HELD` with matching qty and `orderId` | Conditional release if still `HELD` |
| 3 | Authorize payment | Provider confirms authorized for matching intent, amount/currency | Void authorization if contract allows |
| 4 | Confirm order | Order `CONFIRMED`, reservation transitions to `COMMITTED` | Once past simple reversal point, use cancellation/refund workflow |
| 5 | Emit `OrderConfirmed` | Outbox event persisted and consumers process with checkpoints | Adjustment/cancellation event if needed |

**Never assume steps 4 and 5 are one atomic network call.** You can commit **order `CONFIRMED` + outbox event** inside the same DB transaction if engine and schema support it, while consumers handle at-least-once delivery idempotently.

### Forward Sequence Diagram

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Saga Coordinator
    participant O as Orders
    participant I as Inventory
    participant P as Payment Provider
    U->>S: Checkout(req-9001)
    S->>O: Create PENDING (unique requestId)
    O-->>S: Order exists / verified
    S->>I: Reserve(res-9001, qty=3)
    I-->>S: HELD / verified
    S->>P: Authorize(pay-9001)
    P-->>S: AUTHORIZED / verified
    S->>O: Confirm order + outbox event
    O-->>S: CONFIRMED / verified
    S-->>U: Confirmed result
~~~

This diagram depicts the **happy path**; errors at any point can route to **`WAITING_CONFIRMATION`** or **`COMPENSATING`** rather than terminating instantaneously.

## 8. Compensate in Appropriate Order, Usually Reverse of Forward Steps

Suppose:

~~~text
T1: create PENDING order    -> succeeds
T2: hold stock              -> succeeds
T3: authorize payment       -> succeeds
T4: confirm order           -> cannot complete
~~~

A compensation plan could be:

~~~text
C3: void payment authorization
    -> verify provider reports voided/expired or uncapturable

C2: release reservation
    -> verify reservation RELEASED and stock restored once

C1: mark order CANCELLED
    -> verify order reached valid terminal state
~~~

**Reverse order** fits well when steps depend on one another, though it is not a blind universal law regardless of business state. Once payment is captured or goods shipped, compensation requires **refunds/returns** asynchronously rather than instant “transaction reversal.”

During compensation, persist:

~~~text
Saga status: COMPENSATING
Compensation step: VOID_PAYMENT
Compensation attempt: 2
Last observed provider state: AUTHORIZED
Next retry at: ...
~~~

When a compensating step fails, **never mark the entire Saga cleanly `CANCELLED`** while uncompensated effects remain.

## 9. Compensating Steps Can Also Fail, Time Out, and Be Retried

Suppose a release-stock command succeeds, yet the worker loses the response:

~~~text
Worker -> Inventory:
  Release(res-9001)

Inventory:
  HELD -> RELEASED
  available += 3
  reserved -= 3

Network:
  response lost

Worker:
  retries Release(res-9001)
~~~

If release was coded unconditionally as **`available += 3`**, the retry restores stock a second time.

The proper design uses a **conditional state transition**:

~~~text
If state = HELD:
  transition HELD -> RELEASED
  apply stock restoration once

If state = RELEASED:
  return already-completed result; do not add again

If state = COMMITTED:
  do not release as a hold cancellation;
  route to return/cancellation workflow

If not found:
  check history/tombstone; never guess stock is unchanged
~~~

**Compensating steps must be idempotent in business effect**, not merely “callable multiple times without throwing an exception.”

## 10. Protect Effects with Durable Identifiers and State

A reservation record might look like:

~~~javascript
{
  _id: "res-9001",
  tenantId: "shop-a",
  orderId: "order-9001",
  sku: "BOOK-01",
  quantity: 3,
  status: "HELD",
  version: 1,
  expiresAt: ISODate("2026-11-14T09:30:00Z"),
  releasedAt: null
}
~~~

**`reservationId`** is the unique key for one hold, never a random ID regenerated on each retry. **`version`** supports compare-and-set; **`status`** governs legal transitions.

State machine:

~~~mermaid
stateDiagram-v2
    [*] --> HELD: conditional reserve
    HELD --> COMMITTED: confirm consumption
    HELD --> RELEASED: compensate / expire
    COMMITTED --> [*]
    RELEASED --> [*]
~~~

Key rules:

- Never allow **`RELEASED -> HELD`** via replayed old events.
- Never allow **`COMMITTED -> RELEASED`** as though goods were never consumed.
- To return goods after `COMMITTED`, create a distinct **return/restock workflow** with its own identifier.
- Never merge two distinct reservations merely because they share an `orderId` if business rules permit multiple holds per SKU; keep keys and boundaries explicit.

## 11. MongoDB: Ensuring Reservation Creation and Stock Deduction in One Database

MongoDB guarantees atomicity for a single write operation on **one document**. When reservation and inventory sit in **two separate documents**, two separate writes are not automatically all-or-nothing.

Sample structure:

~~~javascript
// inventory
{
  _id: "shop-a:BOOK-01",
  tenantId: "shop-a",
  sku: "BOOK-01",
  available: 10,
  reserved: 0
}

// reservations
{
  _id: "res-9001",
  tenantId: "shop-a",
  inventoryId: "shop-a:BOOK-01",
  orderId: "order-9001",
  quantity: 3,
  status: "HELD"
}
~~~

To make **reservation creation and stock deduction succeed together in the same database**, use a multi-document transaction on a supported deployment:

~~~javascript
// Illustrative Node.js MongoDB driver snippet.
const session = client.startSession();
const db = client.db("shop");

try {
  await session.withTransaction(async () => {
    const reservations = db.collection("reservations");
    const inventory = db.collection("inventory");

    // Reservation _id is unique. Retrying with the same ID
    // must not create a second reservation.
    await reservations.insertOne(
      {
        _id: "res-9001",
        tenantId: "shop-a",
        orderId: "order-9001",
        inventoryId: "shop-a:BOOK-01",
        quantity: 3,
        status: "HELD",
        version: 1
      },
      { session }
    );

    const stock = await inventory.updateOne(
      {
        _id: "shop-a:BOOK-01",
        tenantId: "shop-a",
        available: { $gte: 3 }
      },
      {
        $inc: {
          available: -3,
          reserved: 3
        }
      },
      { session }
    );

    if (stock.modifiedCount !== 1) {
      throw new Error("NO_STOCK_OR_MISSING_ITEM");
    }
  });
} finally {
  await session.endSession();
}
~~~

If stock is insufficient, the transaction will not commit either change under MongoDB's mechanics. If inserting the reservation hits a duplicate key, the transaction likewise cannot pass as a fresh hold; the app reads **`res-9001`** from the authoritative source to tell **same-payload retry** from **reused ID with differing payload**.

### Limits to Remember

- **Pass `session` to every operation inside the transaction**, and configure driver/deployment properly.
- Because callbacks may be retried by the driver, **never call payment providers or send emails inside transaction callbacks**. Those side effects do not auto-roll back and can run twice.
- Two inventory items in two documents need a transaction or reservation workflow if an order requires holding all of them together.
- Long transactions inflate contention, resource usage, and aborts; never hold them open waiting on users or external services.
- When commit outcomes are unclear due to network errors, use proper driver commit-retry/reconciliation—never mint a new `reservationId`.
- Pick write concern, read concern, and replica topology to meet durability and visibility needs.

## 12. MongoDB: Compensating Stock Release via Conditional Transaction

Suppose a worker wants to release **`res-9001`**. Transitioning reservation state and restoring stock must share the same protected scope:

~~~javascript
const session = client.startSession();
const db = client.db("shop");

try {
  await session.withTransaction(async () => {
    const reservations = db.collection("reservations");
    const inventory = db.collection("inventory");

    const reservation = await reservations.findOne(
      {
        _id: "res-9001",
        tenantId: "shop-a",
        status: "HELD"
      },
      { session }
    );

    // If no longer HELD, never restore stock again.
    if (!reservation) {
      return;
    }

    const transition = await reservations.updateOne(
      {
        _id: reservation._id,
        tenantId: reservation.tenantId,
        status: "HELD",
        version: reservation.version
      },
      {
        $set: {
          status: "RELEASED",
          releasedAt: new Date()
        },
        $inc: { version: 1 }
      },
      { session }
    );

    if (transition.modifiedCount !== 1) {
      throw new Error("RESERVATION_STATE_CHANGED");
    }

    const stock = await inventory.updateOne(
      {
        _id: reservation.inventoryId,
        tenantId: reservation.tenantId,
        reserved: { $gte: reservation.quantity }
      },
      {
        $inc: {
          available: reservation.quantity,
          reserved: -reservation.quantity
        }
      },
      { session }
    );

    if (stock.modifiedCount !== 1) {
      throw new Error("INVENTORY_RECONCILIATION_REQUIRED");
    }
  });
} finally {
  await session.endSession();
}
~~~

This code **explains transaction structure**, not a complete service. Production needs error retry handling, quantity/`inventoryId` validation, driver-version checks, and handling pre-existing data skew. Specifically:

- A record **no longer `HELD`** does not automatically mean `RELEASED`: it may be `COMMITTED`, missing due to an error, or belong to another tenant; the workflow must **read, classify, and verify final state** after the transaction.
- **`new Date()`** inside a callback can differ across callback retries; if a fixed business timestamp is needed, compute it from a stable source/ID.
- Update correctness also relies on **all writers** respecting reservation states and inventory update rules.
- Stock restoration here handles **a single SKU**. Multi-warehouse, multi-shipment, or serialized-item systems require richer invariants.

**Final verification** is not “the command didn't throw”; it is confirming the reservation holds a valid state and the stock effect applied exactly once.

## 13. When One DB Transaction Isn't Enough: Sagas Remember Completed Steps

Suppose stock holds and orders live in MongoDB, while authorization happens at a payment provider. The DB transaction does not cover the provider. Persist a **durable Saga instance**:

~~~javascript
{
  _id: "saga-9001",
  tenantId: "shop-a",
  checkoutRequestId: "req-9001",
  orderId: "order-9001",
  status: "WAITING_EXTERNAL_CONFIRMATION",
  stepStates: {
    createOrder: "VERIFIED",
    reserveStock: "VERIFIED",
    authorizePayment: "UNKNOWN",
    confirmOrder: "NOT_STARTED"
  },
  paymentIntentId: "pay-9001",
  version: 5,
  nextAttemptAt: ISODate("2026-11-14T09:12:00Z")
}
~~~

If the worker restarts, it **does not start over with fresh IDs**. It loads the saga, queries the `UNKNOWN` payment step at the provider via `paymentIntentId`, and decides whether to **continue, compensate, or keep waiting**.

Recovery contract:

~~~text
If payment is AUTHORIZED:
  proceed to confirm order

If payment is DECLINED with verified no-effect:
  begin releasing stock

If provider is still PROCESSING or unreachable:
  stay in UNKNOWN/WAITING,
  retry status query with backoff;
  never capture a second time

If already CAPTURED yet order cannot confirm:
  route to refund/exception workflow;
  never assume void authorization still works
~~~

These are the **verification conditions guiding the Saga**. Without them, retries turn into guesswork alternating between forward and compensating commands.

## 14. Orchestration and Choreography: Two Ways to Coordinate Sagas

### Orchestration

A coordinator persists state and decides the next step:

~~~mermaid
flowchart TD
    S["Saga Coordinator"] --> O["Order Service"]
    S --> I["Inventory Service"]
    S --> P["Payment Service"]
    O --> S
    I --> S
    P --> S
    S --> L["Saga state + retry schedule"]
~~~

Advantages:

- One place expresses **the entire flow** and compensation rules.
- Easy to see where any Saga is stuck.
- Easy to implement retries, timeouts, escalation, and ordering rules.

Trade-offs:

- Coordinator becomes a high-reliability component.
- Risk of creating a bloated central flow if one Saga absorbs too much business logic.
- Must guard against **concurrent coordinators** driving the same Saga out of order.

### Choreography

Each service emits/consumes events and decides its next step independently:

~~~mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory handler"]
    I --> H["StockReserved / StockRejected"]
    H --> P["Payment handler"]
    P --> R["PaymentAuthorized / PaymentFailed"]
    R --> C["Order state handler"]
~~~

Advantages include avoiding a central orchestrator and letting services own local logic. Trade-offs include harder visibility into overall flow, event loops, timeouts, and cross-service compensation.

**Both approaches require durable state, idempotency, outcome verification, and reconciliation.** Switching from sequential APIs to an event bus does not magically create atomicity or business exactly-once.

## 15. Orchestration Pseudocode: Actions Driven by Evidence

Never write:

~~~text
try:
    reserve()
    pay()
    confirm()
catch:
    release()
    refund()
~~~

Because **`catch`** can trigger when reserve never wrote, pay succeeded yet dropped its response, or confirm committed before the worker saw the ack. Blind compensation creates new bugs.

A structure closer to sound requirements:

~~~typescript
type StepOutcome = "SUCCESS" | "NO_EFFECT" | "UNKNOWN";

async function runCheckout(sagaId: string) {
  const saga = await loadSagaAuthoritatively(sagaId);

  // Ownership enforced via CAS/lease/fencing;
  // never allow two workers to drive the same Saga unchecked.
  await assertOrAcquireExecutionOwnership(saga);

  const reserve = await ensureStockReservation(saga);
  if (reserve === "UNKNOWN") {
    await markWaitingAndScheduleVerification(sagaId, "RESERVE");
    return;
  }
  if (reserve === "NO_EFFECT") {
    await cancelPendingOrderIfEligible(saga);
    return;
  }

  const payment = await ensurePaymentAuthorization(saga);
  if (payment === "UNKNOWN") {
    await markWaitingAndScheduleVerification(sagaId, "PAYMENT");
    return;
  }
  if (payment === "NO_EFFECT") {
    await requestReleaseWithIdempotency(saga.reservationId);
    await verifyReleaseAndCancelIfEligible(saga);
    return;
  }

  await confirmOrderWithConditionalWrite(saga);
  await verifyOrderAndPublishThroughOutbox(saga);
}
~~~

These functions are **conceptual contracts**, not runnable SDK code. The hard logic lives inside:

- **`ensureStockReservation`** must query by `reservationId` when outcomes are unknown.
- **`ensurePaymentAuthorization`** must reuse the same `paymentIntentId` / idempotency key.
- **`requestReleaseWithIdempotency`** must prevent restoring stock twice.
- **`verifyReleaseAndCancelIfEligible`** must distinguish `HELD`, `RELEASED`, and `COMMITTED`.
- **`confirmOrderWithConditionalWrite`** must verify valid state and block stale-version overwrites.
- **`verifyOrderAndPublishThroughOutbox`** must never emit unverified events or lose events between commit and publish.

**Never rely on an in-memory mutex assuming exclusive orchestration.** Multiple instances, restarts, and expired leases let two workers overlap; use CAS/version or reliable fencing tokens at the authoritative store.

## 16. Preconditions and Postconditions: Formalize Enough to Test

For a forward step **`T`**, we can express:

\[
P(S) \xrightarrow{T} Q(S')
\]

where **`P`** is the precondition on source state **`S`**, and **`Q`** is the verification postcondition on state **`S'`** after the operation.

For compensating step **`C`**:

\[
Q(S') \land E(S') \xrightarrow{C} R(S'')
\]

**`E`** is the compensation eligibility condition; **`R`** is the valid post-compensation state. **`S'' = S`** is not required because audit history, refund records, or fees may remain.

Example:

~~~text
T = ReserveStock
P = available >= 3 and reservationId absent
Q = reservation HELD; deduction of 3 recorded

C = ReleaseStock
E = reservation still HELD and not COMMITTED
R = reservation RELEASED; restoration of 3 recorded once
~~~

Merely writing “step T threw no error” is not a **strong postcondition**. Express it using fields, identities, and versions verifiable from the authoritative source.

## 17. Never Read a Lagging Replica to Approve Compensation

Suppose a reservation moved from **`HELD -> COMMITTED`**, yet a lagging read replica still returns `HELD`. A compensation worker reading that replica concludes it can set `RELEASED`.

If the release write lacks **a condition at the authoritative write target**, it can restore already-consumed stock.

Safeguards:

1. **Read the source with appropriate consistency** for verification, depending on the engine.
2. **More importantly, put the precondition inside the conditional write itself**, e.g., `status = HELD` and expected `version`.
3. If the conditional write fails, re-read the new state and **classify** rather than blindly retrying the effect.
4. Log events, versions, and outcomes to distinguish **compensation already done** from **no longer eligible for compensation**.

A read before write does not prevent races if another writer changes state between the two operations. **Verification conditions must culminate in atomic write conditions at the decision authority.**

## 18. DynamoDB: Multi-Item Compensation via Conditional Transactions

Suppose **`Inventory`** and **`Reservation`** are two items in DynamoDB. The stock hold path uses:

~~~text
Inventory item:
  PK = INVENTORY#shop-a#BOOK-01
  available = 10
  reserved = 0

Reservation item:
  PK = RESERVATION#res-9001
  state = HELD
  qty = 3
  inventoryKey = INVENTORY#shop-a#BOOK-01
~~~

**`TransactWriteItems`** is an option when both items must update together within supported limits:

~~~text
Reserve transaction:
  Update inventory item:
    condition available >= 3
    SET available = available - 3,
        reserved = reserved + 3

  Put reservation item:
    condition attribute_not_exists(PK)
    state = HELD
    quantity = 3
~~~

Compensation path:

~~~text
Release transaction:
  Update reservation item:
    condition state = HELD AND version = expectedVersion
    SET state = RELEASED, version = version + 1

  Update inventory item:
    condition reserved >= 3
    SET available = available + 3,
        reserved = reserved - 3
~~~

In DynamoDB, transactions obey service conditions and limits—they do not span Redis or payment providers. If a transaction is rejected on a condition, **never assume stock was restored**. On uncertain timeouts, verify `reservationId` before applying new effects.

Use the transaction API's **`ClientRequestToken`**/idempotency within its documented time window and payload constraints, paired with a **durable business logical ID** outliving the API token window. Never rely solely on short-lived SDK idempotency for multi-day workflows.

## 19. Redis: Atomic Scripts Apply Only Within Supported Redis Scope

If inventory lives in a Redis key:

~~~redis
SET inventory:shop-a:BOOK-01 10
~~~

Two clients running **`GET -> subtract -> SET`** can lose updates. Lua/Redis Functions or `WATCH/MULTI` help check and mutate the key without interleaving under Redis guarantees.

~~~lua
-- KEYS[1] = stock key
-- ARGV[1] = positive integer quantity
local qty = tonumber(ARGV[1])
local raw = redis.call('GET', KEYS[1])
local current = tonumber(raw)

if not qty or qty <= 0 or qty % 1 ~= 0 then
  return {err = "INVALID_QUANTITY"}
end
if not current then
  return {err = "INVALID_STOCK"}
end
if current < qty then
  return 0
end

redis.call('DECRBY', KEYS[1], qty)
return 1
~~~

This script enforces **non-negative stock** on that key during server execution, yet **still leaves unresolved**:

- Retrying twice with the same `reservationId` deducts twice, because the script stores no `reservationId`.
- A Reservation in MongoDB may remain uncreated if the worker crashes.
- Redis failover/persistence requires appropriate durability settings.
- Multi-key scripts in Redis Cluster face hash-slot restrictions.
- Scripts encountering a runtime error after prior writes **lack SQL-style rollback**.

For truly idempotent reserve/release, persist a **reservation/transition ledger** inside an appropriately guaranteed boundary, or keep the authoritative source in a durable database and treat Redis as a cache/read model. Never store only a bare stock integer expecting a script to infer which events already applied.

### TTL Is Not a Compensating Step

Suppose **`hold:res-9001`** expires by TTL and Redis deletes it. That **does not restore** stock in MongoDB/DynamoDB, nor guarantee stock held in another service is released. Expiration needs a **business workflow** with durable states and verification conditions; TTL handles only storage eviction.

## 20. Cassandra: LWT Guards One State Transition, Not a Global Saga

In Cassandra, a reservation keyed by ID:

~~~sql
CREATE TABLE reservations_by_id (
  tenant_id text,
  reservation_id text,
  order_id text,
  state text,
  quantity int,
  version bigint,
  PRIMARY KEY ((tenant_id, reservation_id))
);
~~~

You can use **`INSERT ... IF NOT EXISTS`** to create a reservation only if the key is absent:

~~~sql
INSERT INTO reservations_by_id
  (tenant_id, reservation_id, order_id, state, quantity, version)
VALUES
  ('shop-a', 'res-9001', 'order-9001', 'HELD', 3, 1)
IF NOT EXISTS;
~~~

Compensating transition:

~~~sql
UPDATE reservations_by_id
SET state = 'RELEASED',
    version = 2
WHERE tenant_id = 'shop-a'
  AND reservation_id = 'res-9001'
IF state = 'HELD' AND version = 1;
~~~

The application must inspect **`[applied]`**, never assuming success if the condition failed. LWTs incur dedicated coordination overhead; test under contention, read/write consistency levels, and your Cassandra version.

**Transitioning `HELD -> RELEASED` on one row does not automatically restore stock in another table.** If stock and reservations live in different tables/partitions, design coordination, limits, or compensating/reconciliation workflows matching engine guarantees. Ordinary **`BATCH`** must never be assumed to be a SQL transaction with global isolation and rollback across partitions.

## 21. Outbox: Never Lose Events After Writing Source State

Classic bug:

~~~text
1. Commit order.status = CONFIRMED succeeds
2. Process crashes before publishing OrderConfirmed
3. Shipping/notification never receives the event
~~~

If code simply does:

~~~text
update order
publish event
~~~

those two actions touch two separate systems with no shared atomic commit.

**Transactional outbox** persists the event to emit inside the same commit as the source change, where the database supports it:

~~~javascript
// Order state, illustrative
{
  _id: "order-9001",
  status: "CONFIRMED",
  version: 8
}

// Outbox event committed in the same source transaction
{
  _id: "order-9001:confirmed:v8",
  aggregateId: "order-9001",
  aggregateVersion: 8,
  type: "OrderConfirmed",
  payload: { orderId: "order-9001" },
  status: "PENDING"
}
~~~

A worker reads the outbox, publishes, and marks progress. If the worker crashes after publishing yet before marking, the event can be republished. Therefore:

> **An outbox reduces the risk of losing events on crashes between commit and publish, yet does not guarantee consumers receive events once.**

Consumers need an **inbox/dedup mechanism** and idempotent processing. **“Each business effect applies exactly once”** comes from combining uniqueness, transactions/conditional updates, deduplication, and reconciliation—not from messaging delivery settings alone.

## 22. Inbox: Preventing Duplicate Event Application on Consumer Retries

Suppose a consumer receives **`StockReleaseRequested`** twice:

~~~text
eventId = "release:res-9001:v1"
reservationId = "res-9001"
~~~

An inbox record:

~~~javascript
{
  _id: "inventory-consumer:release:res-9001:v1",
  consumer: "inventory-consumer",
  eventId: "release:res-9001:v1",
  status: "APPLIED",
  appliedAt: ISODate("2026-11-14T09:20:00Z")
}
~~~

However, **marking inbox `APPLIED` before restoring stock** fails if a crash happens in between. Likewise, **restoring stock before writing inbox** can duplicate on retries.

Solutions must wrap **recording the event and applying its effect** in a strong enough transaction/update unit, or build a stateful workflow supporting retries and reconciliation without double-applying effects. You can use **`reservationId` + state transitions** as the primary guard, with the inbox as a supporting layer.

An inbox record alone does not prove external side effects in other databases/services finished. Explicitly model **`RECEIVED`**, **`PROCESSING`**, **`APPLIED`**, **`FAILED_RETRYABLE`**, or equivalent states.

## 23. Out-of-Order Events: Never Let Stale Compensation Clobber Newer Outcomes

Timeline:

~~~text
Version 4: reservation HELD
Version 5: reservation COMMITTED

Events arriving at consumer:
  Commit v5 -> arrives first
  ReleaseRequested v4 -> arrives second
~~~

If the consumer blindly overwrites **`state = RELEASED`** based on arrival order, a `COMMITTED` reservation resurrects as eligible to restore stock.

Rely on:

- **State machine:** `COMMITTED` never transitions to `RELEASED` via hold-compensation logic.
- **Versions:** update only when `version` matches expected state.
- **Event semantics:** `ReleaseRequested` does not mean `ReleaseApplied`.
- **Effect identity:** the same `reservationId` never restores stock twice.
- **Authoritative source:** if a stale event is no longer valid, ignore it or record it as superseded.

In particular, never substitute **sender wall-clock timestamps** for reliable versions/ordering across all cases. Clocks skew across services; a delayed older event does not always carry an accurate smaller commit timestamp.

## 24. Payments: Distinguish Authorize, Capture, Void, and Refund

Payments are where **compensation can rarely be a simple negative adjustment**.

| State / Action | General Meaning | Handling If Checkout Cancels |
|---|---|---|
| **Payment intent created** | Payment request identifier exists | Cancel intent if provider allows; verify status |
| **Authorized** | Provider reserved funds for capture | Void/cancel authorization per provider rules |
| **Captured / settled** | Funds were collected/settled | Refund if eligible; never blindly call void |
| **Refund requested** | Refund submitted | Track webhook/poll until terminal state |
| **Refund succeeded** | Provider confirmed refund per contract | Record ledger/status and reconcile |
| **Unknown** | Timeout or conflicting provider data | Query by `paymentIntentId`; never issue a blind new command |

Suppose a payment provider times out after capture. **Never call capture a second time with a new ID** and **never assume it failed**. Instead:

1. Query status from the provider using the stable ID.
2. Verify amount, currency, merchant/tenant, `orderId`, or authoritative metadata.
3. If captured, record the effect and continue or run post-capture cancellation.
4. If definitively no effect, retry with the confirmed idempotency key.
5. If still `UNKNOWN`, stay in waiting state and alert per business deadlines.

Refunds can be asynchronous, bounded, or multi-attempt. **Payment compensation needs a sub-Saga or dedicated state machine when effects do not settle immediately.**

## 25. Where Should Non-Compensable Steps Sit?

Examples:

- Sending external emails or SMS.
- Issuing legally binding certificates.
- Handing physical parcels to carriers.
- Deleting personal data under non-recoverable policies.
- Posting finalized accounting journal entries.

These steps may be **impossible to undo directly**. Design strategies:

1. Defer **irreversible** effects until all compensable failure-prone steps are verified.
2. Use **intermediate states**: `DRAFT`, `PREPARED`, `AUTHORIZED` before `COMMITTED`/`SHIPPED`.
3. Once applied, use **corrective actions**: correction notices, refunds, returns, offsetting ledger entries—never erase history.
4. Define the **point of no return** separating pre-confirmation Saga cancellation from **post-sale return/refund workflows**.
5. Record audit trails with actor, timestamp, reason, references, and evidence.

Non-compensable does not mean accepting wrong data. It means **recovery targets** a new valid state rather than pretending an observed effect never happened.

## 26. Verification Conditions Must Query Authoritative Sources

An application may contain:

~~~text
orders              -> authoritative order status
reservations        -> authoritative inventory holds
payment provider    -> authoritative money status
Redis cache         -> customer display card
search index        -> order search
analytics warehouse -> hourly/daily reporting
~~~

To verify **“was payment collected?”**, a Redis card showing `paymentStatus=PAID` is insufficient for critical decisions. Use reconciled payment status/records from the provider per contract.

To verify **“was stock restored?”**, inspect the reservation transition and inventory effect at the inventory source, rather than trusting that a `ReleaseRequested` event was emitted.

To verify **“was notification sent?”**, distinguish **message published**, **delivered to provider**, and **received/read by user**—never equate them.

Strong verification takes the form:

~~~text
Verify(reservationId):
  record belongs to expected tenant/order
  quantity and sku match intent
  status matches state machine
  version/transitionId proves latest effect
  read path uses sufficient consistency
~~~

Lagging read replicas, event queues, and caches provide observational signals, while **write-protection predicates** still belong at the mutation authority using atomic/conditional writes.

## 27. Timeouts Are Not Automatic Permission to Compensate

Suppose:

~~~text
reserve stock -> HTTP timeout
~~~

Two possibilities:

~~~text
Possibility A:
  request was never applied

Possibility B:
  request was applied, response was lost
~~~

If you immediately trigger release:

- Under A, release may return not found—or cause logic bugs if IDs are unguarded.
- Under B, release may be valid **if the Saga decided to cancel**, yet if a late callback resumes the Saga, you risk confirming and releasing at the same time.

A safer algorithm:

~~~mermaid
flowchart TD
    A["Forward step times out"] --> B["Mark outcome UNKNOWN"]
    B --> C["Query authoritative state by stable ID"]
    C --> D{"What evidence?"}
    D -->|"Applied"| E["Record SUCCESS then proceed or compensate conditionally"]
    D -->|"Confirmed not applied"| F["Record NO_EFFECT, decide retry/cancel"]
    D -->|"Still unclear"| G["Backoff, retry verification, alert/escalate"]
    E --> H["Apply CAS and state machine"]
    F --> H
    G --> C
~~~

**Verification retries** may repeat several times while providers remain eventual or processing. Enforce deadlines and escalation, yet hitting a deadline never justifies arbitrarily declaring **no-effect**. Monetary `UNKNOWN` states require dedicated reconciliation.

## 28. Avoiding Races Between Cancellation and Confirmation

A customer clicks **Cancel** right as a payment webhook reports **`AUTHORIZED`**.

~~~text
Cancel worker:
  reads order STOCK_HELD
  wants to set CANCEL_PENDING

Payment worker:
  reads order STOCK_HELD
  wants to set CONFIRMED
~~~

If both issue unconditional **`$set status`**, the later arrival overwrites the earlier one.

A MongoDB update conditioned on expected state:

~~~javascript
const result = db.orders.updateOne(
  {
    _id: "order-9001",
    tenantId: "shop-a",
    status: "STOCK_HELD",
    revision: 4
  },
  {
    $set: {
      status: "CANCEL_PENDING"
    },
    $inc: { revision: 1 }
  }
);

if (result.matchedCount !== 1) {
  print("Status changed; re-read and decide per state machine");
}
~~~

The confirmation worker needs matching guards too. **Only one transition from revision 4 can win**; the loser must never enable upsert, overwrite, or blindly trigger compensation before reading the new state.

If the payment provider already authorized externally before the confirmation worker lost the race, that authorization still exists and requires **void/compensation** per verified state—never pretend a failed local CAS means the provider did nothing.

## 29. Execution Ownership: Leases and Fencing Tokens

A Saga may be picked up by different workers across restarts or failovers. Tracking “worker A is running” only in memory lets A and B run the same Saga concurrently if A stalls and B takes over.

One pattern:

~~~javascript
{
  _id: "saga-9001",
  status: "RUNNING",
  leaseOwner: "worker-b",
  leaseUntil: ISODate("2026-11-14T09:15:00Z"),
  fencingToken: NumberLong("42"),
  revision: 12
}
~~~

**Leases** expire so another worker can recover when an owner dies. Yet stale worker A can wake up and still fire old commands.

**Fencing tokens** are monotonically increasing ownership versions; target systems capable of checking them must reject stale tokens. If an external target does not understand fencing tokens, coordinator leases alone **do not protect external side effects**. In that case, rely on target-side idempotency keys, conditional version transitions, and verification.

Rule:

~~~text
Worker A holds token 41 and pauses.
Worker B receives token 42, executes, and commits.
Worker A wakes up and sends token 41.
Target rejects stale token if fencing is supported.
~~~

Never treat a **lock TTL** as sole protection against double payments. Final guarantees must anchor in logical `paymentIntentId` and provider/source conditions.

## 30. Versioning Sagas and Preventing Backward State Transitions

State progresses:

~~~text
RUNNING v5 -> COMPENSATING v6 -> CANCELLED v7
~~~

A stale **`ReserveSucceeded`** event must never flip a Saga from `CANCELLED` back to `RUNNING`. Guard with:

1. A transition table specifying legal state transitions.
2. Compare-and-set on **`status + revision`** at every write.
3. Stable `eventId` and source versions blocking replays and out-of-order events.
4. Persisted transition/attempt history for investigations.
5. Never treating “arrived later” as newer than committed business order.

Version-aware update example:

~~~javascript
db.sagas.updateOne(
  {
    _id: "saga-9001",
    status: "RUNNING",
    revision: 5
  },
  {
    $set: {
      status: "COMPENSATING",
      nextStep: "RELEASE_STOCK"
    },
    $inc: { revision: 1 }
  }
);
~~~

If **`matchedCount = 0`**, re-read the Saga instead of creating a new record. Enabling upsert on a `status/version` filter creates bogus duplicate documents whenever the record exists in another state.

## 31. Managing Progress State and Attempt History

A Saga needs enough state to recover without turning into an unbounded document. Candidate structure:

~~~javascript
// sagas collection: current state
{
  _id: "saga-9001",
  tenantId: "shop-a",
  type: "CHECKOUT",
  status: "COMPENSATING",
  orderId: "order-9001",
  checkoutRequestId: "req-9001",
  revision: 9,
  nextStep: "RELEASE_STOCK",
  nextAttemptAt: ISODate("2026-11-14T09:25:00Z")
}

// saga_attempts collection: separately keyed history
{
  _id: "saga-9001:release-stock:attempt-2",
  sagaId: "saga-9001",
  step: "RELEASE_STOCK",
  effectId: "release:res-9001",
  outcome: "UNKNOWN",
  observedAt: ISODate("2026-11-14T09:20:00Z"),
  reasonCode: "NETWORK_TIMEOUT"
}
~~~

Storing attempts separately keeps the Saga document bounded over time while supporting audits, debugging, and reconciliation. Define retention, allowed fields, and querying by `sagaId`.

Never store **full credit-card payloads**, secrets, or unnecessary PII in saga logs. Store only reference IDs and minimal verification metadata.

## 32. Retry Policy: Repeat the Step, Never Repeat the Effect

Not every error is retryable:

| Outcome Type | Example | Action |
|---|---|---|
| **Transient, uncertain** | Timeout, 503, dropped connection | Verify outcome; retry with stable ID and backoff where appropriate |
| **Write condition unmet** | Insufficient stock, revision changed | Do not blind-retry; read state and decide |
| **Invalid payload** | Negative quantity, bad currency | Reject/fix input; never retry infinitely |
| **Duplicate ID, same payload** | Replay of same `checkoutRequestId` | Return prior outcome or resume Saga |
| **Duplicate ID, different payload** | Same key with altered amount | Conflict; investigate intent |
| **Rate limit / throttling** | Provider throttles requests | Backoff, jitter, honor `Retry-After` if provided |
| **Compensation in progress** | Refund `PROCESSING` | Poll / consume webhook; never create a new refund |
| **Non-recoverable error** | Corrupted ledger history, missing mapping | Quarantine / `FAILED_NEEDS_REVIEW` and alert on-call |

Exponential backoff with jitter stops workers from slamming recovering services simultaneously, yet always pair it with business-SLA bounds and deadlines. Stock compensation may need fast execution so inventory returns for sale, while refunds may take longer with transparent customer updates.

**Technical retries** and **new business requests** are two distinct things. Retrying the same `paymentIntentId` must never spawn two payment intents.

## 33. Deadlines, Timeouts, and Cancellation Requests

A Saga might track:

~~~text
checkoutStartedAt = 09:00
reservationExpiresAt = 09:15
paymentVerificationDeadline = 09:20
manualEscalationAt = 09:30
~~~

Each milestone has a distinct role:

- **`reservationExpiresAt`** governs whether the hold remains valid, not just when a TTL sweeps a key.
- **`paymentVerificationDeadline`** triggers escalated alerts/reconciliation, not proof that payment failed.
- **`manualEscalationAt`** indicates when human intervention or dedicated reconciliation jobs step in.

A timeout never automatically deletes records or triggers refunds. Cancellation eligibility must evaluate verified Saga, order, stock, and payment states per rules.

If a **late `PaymentAuthorized`** event arrives after the Saga started compensating, the handler checks latest state and routes toward **void/refund or conditional recovery**—never blindly flipping the order back to `CONFIRMED` regardless of cancellation progress.

## 34. Reconciliation Is a Mandatory Safety Net

Even when every API has retries and event IDs, gaps still happen:

- Consumers stay down longer than event-log retention.
- Application bugs omit emitting certain events.
- A downstream service returns `UNKNOWN` for an extended period.
- Read models rebuild incompletely.
- Migration jobs skip a few records.
- Operators run manual fixes outside the pipeline.

Therefore, run **reconciliation jobs** cross-checking critical states across sources:

~~~text
Order CONFIRMED
  -> matching COMMITTED reservation for order/sku/quantity?
  -> matching AUTHORIZED/CAPTURED payment per contract?
  -> confirmation event persisted/published?

Order CANCELLED
  -> any reservation still HELD?
  -> any unvoided payment or incomplete refund?

Reservation RELEASED
  -> stock restoration effect recorded once?

Saga WAITING too long
  -> has any source confirmed an outcome?
~~~

Reconciliation must never silently “fix” discrepancies with guessed values. For money, permissions, or inventory, enforce **source precedence**, event/ledger trails, and clear approval rules.

### Classify Reconciliation Findings

| Category | Meaning | Example Action |
|---|---|---|
| **`CONSISTENT`** | Sources uphold invariants | No repair |
| **`EXPECTED_LAG`** | Not yet converged, within SLO | Monitor and wait |
| **`RETRYABLE_DRIFT`** | Missing event or rebuildable read model | Controlled replay / backfill |
| **`REQUIRES_COMPENSATION`** | Real effect persists and is eligible to compensate | Open / resume compensation workflow |
| **`AMBIGUOUS`** | Authoritative source or money state unclear | Halt automation, investigate |
| **`VIOLATION`** | Invariant broken; money/stock/access risk | Urgent alert, audited remediation |

## 35. Measure Correctness via Metrics, Not Just HTTP 200 Counts

| Candidate Metric | Question |
|---|---|
| **`saga_started_total`** | How many new business intents started? |
| **`saga_completed_total`** | How many Sagas reached a valid terminal state? |
| **`saga_compensating_total`** | How many Sagas are currently compensating? |
| **`saga_failed_needs_review_total`** | How many need manual intervention? |
| **`step_unknown_outcome_total`** | How many ambiguous outcomes need verification? |
| **`step_verification_latency`** | How long does resolving true outcomes take? |
| **`compensation_attempt_total`** | How many attempts do compensations require? |
| **`compensation_duplicate_suppressed_total`** | How many duplicate compensation retries were blocked? |
| **`reservation_orphan_count`** | Any `HELD` reservations lacking live orders? |
| **`confirmed_order_without_payment_count`** | Any confirmed orders lacking contracted payment? |
| **`payment_unknown_age`** | How long have monetary outcomes remained unknown? |
| **`outbox_backlog / inbox_retry_count`** | How much event backlog or reprocessing exists? |
| **`reconciliation_mismatch_count`** | How many invariant/state drifts remain? |
| **`workflow_p95/p99_completion_time`** | Customer experience and SLA compliance |

Engines do not emit these metrics automatically. Instrument them in Saga coordinators, inventory/payment services, and reconciliation jobs. Use **`tenantId`, `sagaId`, `orderId`, `reservationId`, `paymentIntentId`, `stepId`** in traces per security policy; keep high-cardinality or sensitive fields out of metric labels.

**A fast Saga that restores stock twice is a far worse failure than a Saga a few seconds slower that upholds every invariant.**

## 36. Sample Failure and Handling Matrix

| Failure Point | Available Evidence | What to Do | What Never to Do |
|---|---|---|---|
| Before order creation | No order/request ID exists | Retry create-only with same logical ID | Generate a fresh ID each retry |
| After order commit, lost response | Order may already exist | Look up by `checkoutRequestId`, verify payload | Unconditionally insert a new order |
| Reserve rejected for stock | Verified no-effect | Cancel `PENDING` order cleanly | Release stock that was never held |
| Reserve times out | State unclear | Query `reservationId` | Deduct stock again under a different ID |
| Payment declined | Verified no-effect/declined | Conditionally release reservation | Refund uncaptured funds |
| Payment times out | `UNKNOWN` | Query provider with stable intent | Retry charge with a fresh ID |
| Payment authorized, confirm order fails | Provider authorized | Retry confirm or void if cancelling, per state | Pretend payment had no effect |
| Order `CONFIRMED`, publish event fails | Outbox recorded if properly designed | Republish from outbox, inbox dedup | Roll back order because broker lagged |
| Release times out | Unclear if release applied | Inspect reservation state/effect | Blindly add stock back a second time |
| Refund processing slowly | Provider not terminal | Poll/webhook/reconcile, report status | Mark `REFUNDED` right on send |
| Late stale event | Version lower than source state | Ignore or log stale, reconcile | Overwrite newer version |
| Worker lease expired | Ownership may have changed | Stop, use fencing/CAS | Let stale worker continue unchecked |

This matrix translates directly into **runbooks and automated decision tables**, with each branch explicitly defining “sufficient evidence” per data source.

## 37. Security, Multi-Tenancy, and Saga Worker Privileges

A workflow worker holds high privileges: creating orders, adjusting inventory, voiding/refunding payments, and mutating statuses. Without strict controls, compensation can become an unauthorized data-modification vector.

Principles:

1. Saga **`tenantId`/`merchantId`** must originate from authenticated context, never trusting raw fields from unverified external messages.
2. Every compensating command verifies **the target resource belongs to the matching tenant and order**, not just a matching `reservationId` string.
3. **`PaymentIntent`** checks merchant, amount, currency, and order reference before voiding or refunding.
4. Workers hold **least privilege** for assigned steps; manual overrides require audit logs and risk-appropriate approvals.
5. **Idempotency keys** must prevent cross-tenant collisions via tenant-scoped unique constraints.
6. Log IDs, statuses, and reason codes while redacting PII, tokens, card data, and secrets.
7. PII deletion or retention expiry must not strip minimal replay-protection markers permitted by policy.

**Transactions and atomicity do not replace authorization.** A cross-tenant update executes cleanly and atomically if filters and permissions are omitted.

## 38. Common Misconceptions

| Misconception | Why It Is Dangerous | Sound Understanding |
|---|---|---|
| “Sagas auto-roll back everything done so far” | Payments, emails, and shipping have no clean inverse | Compensation is a separate business action |
| “Whenever a step times out, run compensation” | The step may or may not have succeeded | Classify `UNKNOWN`, query source first |
| “Compensation just adds back the subtracted count” | Retries can restore stock twice | Guard `HELD -> RELEASED` and track effect ID |
| “Local transactions make the whole checkout atomic” | External HTTP/payments/services sit outside the DB transaction | Use Sagas and reconciliation externally |
| “Writing Saga `SUCCESS` means every effect succeeded” | Status writes can outpace real effects | Require postcondition evidence |
| “With an outbox, consumers receive events once” | Publishers can redeliver after crashes | Use consumer inbox/dedup + idempotent effects |
| “Inbox recorded means the effect applied” | Crashes between inbox write and business write | Share transaction or verification workflow |
| “Later-arriving events are always newer” | Events arrive out of order | Enforce state/version/CAS |
| “Calling refund means money was refunded” | Provider may still be processing or fail | Track terminal provider status |
| “Payment timeout means no charge happened” | Response may drop right after capture | Query provider by intent ID |
| “Cache shows `HELD`, so go ahead and release” | Caches and replicas can lag | Conditional transition at the authoritative source |
| “TTL expiring a hold restores stock automatically” | TTL evicts keys; it runs no cross-system compensation | Explicit reservation-expiry workflow |
| “One TTL lock guarantees only one worker runs” | Leases expire and stalled workers resume | Fencing/CAS/idempotency at target |
| “Infinite retries always recover eventually” | Permanent errors, fees, and backlogs pile up | Error classes, backoff, deadlines, escalation |
| “Cancelling an order means deleting its document” | Loses audit trails, breaks refunds/reconciliation | Cancelled status + effect history |
| “`COMMITTED` compensates just like `HELD`” | Goods/seats may already be consumed | Separate return/refund workflow |
| “Compensation must always run in strict reverse order” | External dependencies and states vary | Define order by business semantics |
| “Testing only happy paths is enough” | Real bugs hide in timeouts, retries, and concurrency | Fault injection and invariant-based tests |

## 39. Reusable Design Workflow

~~~mermaid
flowchart TD
    A["List business effects"] --> B["Write invariants, sources of truth, identities"]
    B --> C["Define atomic/transaction boundary per step"]
    C --> D["Specify preconditions and verifiable postconditions"]
    D --> E["Define state machine and point of no return"]
    E --> F["Design compensation + eligibility guards"]
    F --> G["Stable keys + CAS + idempotency"]
    G --> H["Durable Saga state + outbox/inbox"]
    H --> I["Timeouts: SUCCESS / NO_EFFECT / UNKNOWN"]
    I --> J["Retries, compensation, escalation"]
    J --> K["Fault injection + reconciliation + metrics"]
~~~

Implementation steps:

1. **Map steps with real side effects:** order creation, stock holds, authorize/capture, shipment creation, event emission.
2. **List every authoritative source:** who owns inventory, payments, order status, and delivery status.
3. **Write testable invariants:** no overselling, no double charges, no double releases, no unverified confirmations.
4. **Pick the smallest atomic boundary sufficient** for each step: single document/item, conditional write, multi-item transaction, or idempotent service.
5. **Assign stable IDs:** `checkoutRequestId`, `orderId`, `reservationId`, `paymentIntentId`, `stepId`, `compensationId`.
6. **Define preconditions, success evidence, and `UNKNOWN` handling** before writing code.
7. **Design compensation for every actually applied effect**, with conditions, versions, and verification.
8. **Separate compensable steps from irreversible ones**, defining refund, return, and escalation states.
9. **Persist Saga/attempts/outbox/inbox durably**, never relying on worker RAM.
10. **Guard concurrent writes:** CAS, unique keys, state machines, and ownership/fencing where suitable.
11. **Inject faults at every boundary:** pre/post-commit crashes, timeouts, duplicates, out-of-order events, failovers.
12. **Run periodic reconciliation and track metrics**, backed by runbooks for stuck Sagas.

## 40. Practice Exercises

### Exercise 1 — Determine Transaction Scope

A system stores orders in MongoDB, inventory in DynamoDB, and payments over HTTPS. Identify which steps can be protected by local transactions or conditional writes, and which require a cross-service workflow. Explain why a MongoDB transaction cannot automatically refund funds at the provider.

### Exercise 2 — Forward and Compensation Table

For **create order → hold stock → authorize payment → confirm order**, build a table listing **precondition, forward action, postcondition, compensation trigger, compensation precondition, compensation effect, and verification** for each step.

### Exercise 3 — Reserving Stock When Supply Is Low

Inventory has `available=5`. Two concurrent checkouts each request 4. Design the conditional reservation command and stable `reservationId`. Explain why `GET` then `SET` or two unconditional `$inc` calls can oversell.

### Exercise 4 — Retrying Release

Reservation `res-101` is already `RELEASED`, yet the worker missed the response and retries. Write the state transition/condition ensuring stock restores at most once, and describe the correct outcome for **`HELD`**, **`RELEASED`**, **`COMMITTED`**, and **`UNKNOWN`**.

### Exercise 5 — Payment Timeout

The provider stops responding after receiving **`capture(pay-9001)`**. Design a verification workflow using `paymentIntentId`. Cover **`CAPTURED`**, **`DECLINED/NO_EFFECT`**, **`PROCESSING`**, and **provider unreachable**, plus when issuing a refund is permitted.

### Exercise 6 — Irreversible Email

A confirmation email was sent, then the order had to be cancelled. Why can't sending email have a rollback? Propose a follow-up notice step, audit trail, and where notifications belong in the workflow.

### Exercise 7 — MongoDB Transaction

Design a transaction creating a reservation and decrementing `available` across two documents. Explain what happens when stock is insufficient, when inserting a duplicate reservation ID, and when the callback retries. Explain why payment providers must not be called inside the transaction callback.

### Exercise 8 — DynamoDB Items and Compensation

Inventory and Reservation live in two items. Sketch **`TransactWriteItems`** for reserve and release with appropriate `ConditionExpression`s. If release is rejected because the reservation is already `COMMITTED`, how must the application decide?

### Exercise 9 — Cassandra LWT

A reservation has `state=HELD, version=3`. Write CQL **`UPDATE ... IF state='HELD' AND version=3`** to transition to `RELEASED`. Explain checking `[applied]` and why an LWT on the reservation does not restore stock in another service.

### Exercise 10 — Redis Scripts and TTL

Redis stores `available` by key while reservations live in another database. Write Lua logic checking sufficient stock before deducting. Identify two risks on script retries and reservation TTL expiration, and how to structure authoritative sources to prevent double releases.

### Exercise 11 — Outbox Crash Window

An order is `COMMITTED`, yet the process dies before publishing **`OrderConfirmed`**. Describe how an outbox commits with the source transaction, retries publishing, and pairs with consumer inboxes. Why does “outbox delivers at least once” still require consumer idempotency?

### Exercise 12 — Inbox Crash Window

A consumer marks an event `APPLIED` before updating inventory, then crashes. Explain the dropped-effect bug. Redesign using a transaction or verified idempotent transition.

### Exercise 13 — Out-of-Order Events

A consumer receives **`CommitReservation v5`** followed by **`ReleaseReservation v4`**. Define state machine and version checks so a `COMMITTED` reservation never restores stock. If an event is merely a **`Request`**, why must it never be treated automatically as **`Applied`**?

### Exercise 14 — Concurrent Cancel and Confirm

An order is `STOCK_HELD` at revision 7. A cancel worker and payment webhook both try to change status. Write two competing conditional updates on revision 7 and describe how the losing worker handles the mismatch. How must an externally authorized payment be handled?

### Exercise 15 — Leases and Fencing

Worker A holds `fencingToken=10` and pauses. Worker B acquires `token=11` and finishes the reserve step. Then A wakes up. Explain why lease TTLs are insufficient, what targets must verify, and how idempotency keys help when a provider lacks fencing support.

### Exercise 16 — Post-Compensation Verification

A Saga marks the order `CANCELLED`, yet inventory still shows a `HELD` reservation and payment is `PROCESSING`. Write conditions **forbidding marking the Saga fully compensated** and design a reconciliation job.

### Exercise 17 — Error Classification

Classify these events as **`NO_EFFECT`**, **`UNKNOWN`**, **`RETRYABLE`**, **`CONFLICT`**, or **`REQUIRES_REVIEW`**, along with next actions: insufficient stock, request timeout, provider 429, duplicate `reservationId` with different quantity, refund `PROCESSING`, MongoDB revision mismatch.

### Exercise 18 — Designing Saga State

Write schemas for **`sagas`** and **`saga_attempts`** including `sagaId`, `tenantId`, `orderId`, `status`, step states, `effectId`, `revision`, `nextAttemptAt`, lease/fencing, and outcomes. Identify fields needing unique indexes or conditional updates, and how to avoid unbounded documents.

### Exercise 19 — Fault Injection

Create a test plan injecting crashes at six moments: before reserve, after reserve before response, after payment authorize, after order confirm before outbox publish, after release before ack, and during duplicate event delivery to a consumer. For each, specify **allowed terminal state** and **verification evidence**.

### Exercise 20 — Designing an Operations Runbook

Write a runbook for a checkout Saga stuck in **`WAITING_EXTERNAL_CONFIRMATION`** for over 30 minutes. Include querying authoritative sources, checking IDs/payloads, priority order protecting funds and stock, criteria for retry/compensate/escalate, audit logging, customer messaging, and final reconciliation.

---

**Conclusion:** Designing business workflows with compensating steps in NoSQL is not wrapping everything in a **`catch -> rollback`** block. It means **modeling effects that can exist independently**, explicitly defining **invariants and sources of truth**, and protecting each mutation with **atomic/conditional writes** within suitable boundaries. Beyond single-transaction scope, a Saga must persist durable state and rely on **stable IDs, preconditions, postconditions, conditional compensation, idempotency, outboxes/inboxes, and reconciliation**. On ambiguous outcomes, **verify before advancing or compensating**; on irreversible effects, design **refunds, returns, or corrective entries** rather than pretending to undo history. A reliable workflow is not one that never fails—it is one that **knows what it has done, holds evidence of current state, never duplicates effects on retries, and has a clean recovery path back to a valid business state**.
