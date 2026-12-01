# Sagas, Compensating Actions, and Recoverable Business Preconditions

An order in a NoSQL system may require coordinating **Orders DB**, **Inventory Service**, **Payment Provider**, and **Shipping Service**. Each owns its own data, transactions, network, and retry policies. If writing the order succeeds while inventory reservation fails, or the payment gateway captures funds before the app times out, **no rollback statement in Orders DB can automatically undo the outside world**.

A **Saga** organizes a long-running business process into **local transactional steps** paired with compensating actions (*compensations*), forward-progress rules, durable state, and failure recovery mechanisms. A Saga does not turn independent services into an ACID transaction; it gives the workflow **a clear path from incomplete states to a business-acceptable terminal state**.

This lesson belongs to the **Integration and Architecture** chapter of the **Database No SQL** module. The focus goes beyond sketching "order → pay → ship" to answering:

1. Which steps may run first, and what are their preconditions?
2. Which steps are reversible in business terms, and can reversal itself fail?
3. When a command times out, do we know for sure it failed or is **the outcome unknown**?
4. What evidence permits transitioning to `CONFIRMED`, `CANCELLED`, or `REFUNDED`?
5. Who owns retries, reconciliation, and driving incomplete workflows to a final state?
6. Which invariants **must never be traded away** just to "keep the system moving"?

> **Principle:** a recoverable saga is not one that "never fails," but one that **persists progress, knows who holds coordination authority, verifies each side effect's outcome, and provides a safe path out of every incomplete state**.

---

## 1. Opening Problem: One Business Process Across Many Systems

Consider an event ticket purchase workflow:

```text
                           Checkout API
                                |
                +---------------+----------------+
                |               |                |
                v               v                v
            Orders DB      Seat Service      Payment API
             (NoSQL)      (reservation)     (third party)
                |               |                |
                +---------------+----------------+
                                |
                                v
                         Ticket Service
                                |
                                v
                       Email/Notification
```

Business goals:

- Never confirm two tickets for the same seat.
- Never report "paid" without evidence from the provider.
- Never issue a usable ticket before preconditions hold.
- Never charge twice merely because of timeouts or retries.
- If the final step fails, the customer knows the status and has a support path.

Simple-looking code:

```java
saveOrder();
reserveSeat();
chargeCard();
issueTicket();
sendEmail();
```

provides none of those guarantees. Each call may have **taken effect while the response was lost**, or failed before executing. Between any two calls, the process can always crash.

### 1.1. Where can it stop?

```text
Orders DB: order CREATED
Seat Service: seat RESERVED
Payment API: charge SUCCESS
Ticket Service: ticket not yet issued
```

This is not a natural ACID rollback state. The application must decide:

- **Move forward:** retry issuing the ticket.
- **Compensate:** request a refund, release the seat, mark failed.
- **Reconcile / wait:** if payment outcome is still unknown.
- **Escalate manually:** if refund or ticketing authority is uncertain.

The decision must be defined **before an incident occurs**, not left to a catch-all `catch` block.

---

## 2. How Do Local Transactions and Sagas Differ?

| Characteristic | Local DB transaction | Saga |
| --- | --- | --- |
| Scope | Resources managed by the transactional database | Multiple independent services/systems |
| Commit style | Commit/abort per transaction engine | Sequential local commits |
| External effects | Does not automatically span HTTP/other providers | Orchestrated as steps with explicit outcomes |
| Intermediate states | Usually hidden according to isolation level | Observable; must be managed |
| On failure | Local rollback before commit; handle unknown commits | Forward retry, compensation, or reconciliation |
| End-to-end atomicity | Holds within exact transaction scope | **Not automatic** |
| Overhead | Locks/MVCC/DB transaction coordination | State machine, outbox/inbox, retries, monitoring |
| Best suited for | Multi-document updates supported by the engine | Inventory + payment + shipping + DB |

A local transaction can serve as **one step of a saga**, yet a saga does not replace that step's local atomicity.

### 2.1. NoSQL does not mean no transactions

MongoDB has multi-document transactions in supported deployments; DynamoDB has transaction APIs within supported scopes; Cassandra has its own semantics for batches, conditional operations, and lightweight transactions; Redis has atomic commands, Lua, and transaction semantics per architecture.

What you must never infer is that these mechanisms **automatically span an independent HTTP payment API**.

### 2.2. Quorum/consensus still stays inside the engine

Orders DB achieving a majority write does not commit Inventory Service or the Payment Provider. Each participant retains its own authority.

---

## 3. Core Saga Terminology

- **Saga instance:** one workflow execution, e.g. `sagaId=checkout-order-1001`.
- **Step / local transaction \(T_i\):** an operation with a commit boundary inside one participant.
- **Compensation \(C_i\):** a business action addressing the impact of \(T_i\) when the workflow cannot finish along the initial path.
- **Orchestrator:** a component persisting state and deciding the next step.
- **Choreography:** participants reacting via events under coordination contracts.
- **Pivot:** the business decision point after which **forward recovery** is usually preferred over rolling back.
- **Forward recovery:** continuing/retrying subsequent steps to complete the outcome.
- **Backward recovery / compensation:** triggering compensating steps to return the system to a business-acceptable state.
- **Idempotency key:** identifier for one logical operation so retries never duplicate effects.
- **Unknown outcome:** an effect may have occurred, yet no confirmation evidence exists yet.
- **Reconciliation:** cross-checking truth across systems to resolve inconsistent states.

### 3.1. Do not confuse compensation with transaction rollback

DB `ROLLBACK` discards uncommitted changes within one transaction.

`REFUND` is **a brand-new monetary transaction**. `CancelShipment` is a new request sent to a carrier; once a parcel is delivered, you cannot "erase delivery" from physical reality.

### 3.2. Not every step has a clean compensation

Some effects are irreversible: delivered emails, public announcements, parcels that left the warehouse, consumed promo codes. Sagas must model **these limits rather than promising absolute rollback**.

---

## 4. Why Is There No Cross-System ACID Transaction Everywhere?

Suppose you try:

```text
BEGIN Orders DB transaction
  Create order
  Call Payment API
COMMIT Orders DB
```

Failure windows appear immediately:

1. Provider charges the card, yet the DB transaction aborts.
2. Provider charges the card, response times out, app does not know the outcome.
3. DB commits after provider success, yet app crashes before replying to the client.
4. Transaction holds locks/resources across slow HTTP calls.
5. Transaction retries may call the provider a second time.

**Putting an HTTP call inside a DB transaction does not enlist the HTTP API into the transaction.**

### 4.1. Can two-phase commit be used?

**2PC** requires participants to support prepare/commit/abort under a coordinated protocol. Compatible data stores can sometimes use distributed transactions, yet SaaS APIs, email gateways, shipping carriers, and payment endpoints **cannot execute atomic `PREPARE` and `ROLLBACK`**.

Sagas fit when **intermediate states and eventual resolution** are acceptable under business rules. Never claim 2PC is always wrong or sagas are always better: the choice depends on participants, availability, latency, and true atomicity requirements.

---

## 5. Simple Mathematical Model: Forward Steps and Compensations

A saga has steps:

\[
T_1 \rightarrow T_2 \rightarrow T_3 \rightarrow T_4.
\]

If \(T_3\) fails **definitively** after \(T_1,T_2\) executed, a compensating path might be:

\[
C_2 \rightarrow C_1.
\]

Yet that is only a conceptual sketch. To be genuinely sound:

- \(C_2\) must target **the exact resource created by \(T_2\)**.
- The outcome of \(T_2\) must be known, or looked up before compensating.
- \(C_2\) itself can time out, fail, or need retries.
- Other events may have mutated the resource between \(T_2\) and \(C_2\).
- \(C_1\) is valid only when step dependencies allow it.
- Some steps cannot be compensated; the workflow must push forward or escalate manually.

### 5.1. Is reverse order an absolute law?

Many saga examples compensate in reverse order because later steps depend on earlier ones. In workflows with parallel branches, compensation order must follow the **dependency graph**, not blindly reverse a flat list.

### 5.2. "Recovery" is defined by business conditions

If a customer was charged and then refunded, the final business state might be `CANCELLED_REFUNDED`. It is **not identical to the historical state prior to charging**: the ledger still records both capture and refund, audit trails remain, and fees may apply.

---

## 6. Preconditions for a Step to Be Compensatable

Before calling a step *compensatable*, ask:

| Question | Inventory hold example | Payment example |
| --- | --- | --- |
| Can the original resource be identified? | `reservationId` | `paymentAttemptId/providerChargeId` |
| Is a compensating API supported? | `release(reservationId)` | `voidAuthorization/refund(chargeId)` |
| Are there time limits? | Hold expires after 15 minutes | Void only before settlement; refund has rules |
| Can outcomes be queried? | Lookup reservation | Lookup payment/refund |
| Are retries idempotent? | Releasing same ID never double-releases | Refunding same refund ID never double-refunds |
| Can later events invalidate compensation? | Seat issued/transferred | Charge settled/disputed |
| What if compensation itself times out? | `RELEASE_UNKNOWN` | `REFUND_UNKNOWN` |
| Who holds final authority? | Inventory authority | Authoritative provider/ledger |

**Having a `cancel()` API does not guarantee a step is compensatable.** It still depends on current state, deadlines, authority, and outcome evidence.

### 6.1. Compensatability is not static

A shipment in `LABEL_CREATED` can be cancelled. Once `IN_TRANSIT`, "cancellation" may become a very different return workflow.

A payment authorization can be voided before capture. After capture, a refund is needed. For the same business action, **compensation windows shift over time**.

### 6.2. Design steps in pairs from the start

Before integrating a provider, write:

```text
Step: ReserveInventory
Input: orderId, sku, quantity, reservationId
Success evidence: reservation.status = HELD
Compensation: ReleaseInventory(reservationId)
Compensation success evidence: status = RELEASED / EXPIRED
Idempotency: stable reservationId
Deadline: holdExpiresAt
Unknown resolution: GET /reservations/{reservationId}
```

If you cannot fill in **success evidence** and **unknown resolution**, the system will struggle to recover under network failures.

---

## 7. Classifying Steps: Compensatable, Pivot, and Retryable

Architecture docs often group saga steps into:

1. **Compensatable steps:** can execute compensating actions under defined preconditions.
2. **Pivot step:** the decision point after which the workflow commits to moving forward or handles exceptions under tight control.
3. **Retryable/forward steps:** post-pivot operations designed to **move forward and retry safely** without relying on full rollback.

Illustrative flow:

```text
Reserve inventory (compensatable)
        |
        v
Authorize payment (voidable within a window)
        |
        v
Commit business decision / pivot
        |
        v
Issue ticket (idempotent/retryable)
        |
        v
Send notification (bounded retryable)
```

### 7.1. A pivot is not a database command

A pivot is a **business decision boundary**, not a generic NoSQL opcode. In another workflow, capturing payment or handing over a parcel may be the point where handling flips completely.

### 7.2. Post-pivot does not mean errors vanish automatically

If the ticket provider goes down for days, the workflow may require escalation and manual resolution. A "retryable step" is safe only with **idempotency, outcome checks, backoff, deadlines, and escalation policies when forward progress stalls**.

### 7.3. Never place the pivot too early

Capturing payment before securing the ticket forces frequent refunds. Issuing tickets before payment proof risks giving away inventory for free. Order steps according to **compensation risk cost and critical invariants**.

---

## 8. Running Example: Ordering with Inventory and Payment

Assume a system with:

- **Order Service:** MongoDB storing orders and saga state.
- **Inventory Service:** reserves/releases stock by reservation ID, with its own database.
- **Payment Provider:** authorize/capture/void/refund via API/contract.
- **Shipping Service:** creates shipments and manages handoff.
- **Notification Service:** sends notifications, may deliver duplicates.
- **Broker:** transports events, outside the MongoDB transaction.

An order:

```json
{
  "_id": "order-1001",
  "tenantId": "tenant-a",
  "clientRequestId": "checkout-req-1001",
  "status": "CREATED",
  "amountMinorUnits": 125000,
  "currency": "VND",
  "version": 1
}
```

**Identifiers in this example are illustrative, not mandatory product formats.**

### 8.1. Invariants to enforce

- One `clientRequestId` creates at most one logical order.
- Inventory never confirms sales exceeding available stock.
- One logical payment attempt is never unintentionally captured twice.
- Orders never become `CONFIRMED` before key precondition evidence arrives.
- No valid shipment is created for an order still awaiting payment preconditions.
- Stale callbacks must never flip `REFUNDED` back to `PAID`.
- Every `UNKNOWN`/`PENDING` state has a query and resolution path.
- Every compensation can retry without over-compensating.

### 8.2. There is no single "success" event

Distinct milestones:

```text
ORDER_ACCEPTED
STOCK_RESERVED
PAYMENT_AUTHORIZED
PAYMENT_CAPTURED
ORDER_CONFIRMED
SHIPMENT_CREATED
SHIPMENT_IN_TRANSIT
ORDER_FULFILLED
```

Returning `ORDER_CONFIRMED` to the customer when only `STOCK_RESERVED` completed overpromises.

---

## 9. Happy Path Flow

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Order Orchestrator
    participant D as Orders DB
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    U->>O: Checkout(requestId=R)
    O->>D: Commit order + saga + outbox
    D-->>O: Order CREATED
    O-->>U: PENDING (orderId, operationId)
    O->>I: Reserve(reservationId=R-stock)
    I-->>O: HELD
    O->>D: Persist STOCK_RESERVED
    O->>P: Authorize(paymentAttemptId=R-pay)
    P-->>O: AUTHORIZED
    O->>D: Persist PAYMENT_AUTHORIZED
    O->>P: Capture(idempotencyKey=R-capture)
    P-->>O: CAPTURED
    O->>D: Persist PAYMENT_CAPTURED
    O->>S: CreateShipment(shipmentRequestId=R-ship)
    S-->>O: SHIPMENT_CREATED
    O->>D: Persist CONFIRMED/SHIPPING_PENDING
```

This is a **logical diagram**—it does not mean the orchestrator holds one HTTP connection and one DB transaction open across the entire chain. In practice, use **durable state and commands/events** between steps.

### 9.1. Uncaptured does not mean collected

`AUTHORIZED` and `CAPTURED` are distinct milestones when the provider distinguishes them. Never record collected revenue simply because authorization succeeded.

### 9.2. Step order can vary

Some businesses suit hold → authorize → confirm → capture; others require capture before issuing tickets. Each ordering carries different compensation risks; never force one flow onto every provider.

---

## 10. Order Saga Failure Matrix

| Failure point | What may have happened | Appropriate recovery path |
| --- | --- | --- |
| Order creation definitively fails | No order created | Return error or retry with stable ID |
| Orders DB commit times out | May have committed | Read by `clientRequestId` / reconcile |
| Reserve stock rejected | No stock held | Mark `OUT_OF_STOCK` |
| Reserve stock times out | May have held | Query reservation ID; never reserve again with new ID |
| Payment authorize rejected | Stock still held | Release stock, mark failed |
| Payment authorize times out | May be authorized | Query provider / hold `PAYMENT_UNKNOWN` |
| Capture succeeded, DB state write fails | Money may be collected | Query charge by stable ID, update state accurately |
| Capture confirmed, shipment transiently fails | Money settled | Retry shipment creation with same request ID or escalate |
| Shipment created, callback lost | Waybill may exist | Look up by shipment ID; never blindly create a second |
| Release stock times out | May have released | Query status, retry idempotently |
| Refund times out | May have refunded | `REFUND_UNKNOWN`, reconciliation |
| Saga worker crashes | Step incomplete | Resume from persisted state; never restart blindly |
| Broker redelivers event | Consumer sees it twice | Inbox/dedup + idempotent commands |

### 10.1. Separate two failure classes

- **Definitive failure:** participant explicitly rejected per contract.
- **Unknown outcome:** client lacks proof of whether the effect happened.

Compensations must never trigger solely from an **unresolved request timeout**. If payment succeeded while the app assumed failure, releasing stock creates "charged customer, no inventory."

---

## 11. Durable Saga State Machine

Instead of storing a boolean `success`, use explicit states:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> STOCK_PENDING
    STOCK_PENDING --> STOCK_RESERVED
    STOCK_PENDING --> STOCK_UNKNOWN
    STOCK_PENDING --> FAILED
    STOCK_UNKNOWN --> STOCK_RESERVED
    STOCK_UNKNOWN --> FAILED
    STOCK_RESERVED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAYMENT_AUTHORIZED
    PAYMENT_PENDING --> PAYMENT_UNKNOWN
    PAYMENT_PENDING --> COMPENSATING
    PAYMENT_UNKNOWN --> PAYMENT_AUTHORIZED
    PAYMENT_UNKNOWN --> COMPENSATING
    PAYMENT_AUTHORIZED --> CAPTURE_PENDING
    CAPTURE_PENDING --> CAPTURED
    CAPTURE_PENDING --> CAPTURE_UNKNOWN
    CAPTURE_UNKNOWN --> CAPTURED
    CAPTURED --> SHIPPING_PENDING
    SHIPPING_PENDING --> CONFIRMED
    SHIPPING_PENDING --> MANUAL_REVIEW
    COMPENSATING --> COMPENSATED
    COMPENSATING --> COMPENSATION_UNKNOWN
    COMPENSATION_UNKNOWN --> COMPENSATED
```

This diagram covers a subset of states. Production systems also need cancellations, expirations, partial shipments, refunds, disputes, and domain specifics.

### 11.1. Never store only an overall status

Alongside `sagaStatus`, store per-step outcomes:

```json
{
  "_id": "saga-order-1001",
  "orderId": "order-1001",
  "revision": 5,
  "status": "PAYMENT_UNKNOWN",
  "steps": {
    "reserveStock": {
      "operationId": "reserve-order-1001",
      "status": "SUCCEEDED",
      "externalId": "resv-777"
    },
    "authorizePayment": {
      "operationId": "auth-order-1001",
      "status": "UNKNOWN",
      "externalId": null
    },
    "createShipment": {
      "operationId": "shipment-order-1001",
      "status": "NOT_STARTED"
    }
  },
  "nextRetryAt": "2026-11-14T10:01:00Z"
}
```

### 11.2. Each step needs its own status

Possible step statuses:

- `NOT_STARTED`
- `REQUESTED`
- `IN_FLIGHT`
- `SUCCEEDED`
- `FAILED_FINAL`
- `UNKNOWN`
- `COMPENSATION_REQUESTED`
- `COMPENSATED`
- `COMPENSATION_UNKNOWN`

Never transition straight from `REQUESTED` to `FAILED` simply because an HTTP call timed out.

### 11.3. Terminal states must be well defined

Example terminal states:

- `COMPLETED`
- `CANCELLED_COMPENSATED`
- `FAILED_NO_EFFECT`
- `MANUAL_RESOLUTION_REQUIRED` (still carries operational obligations)

If a saga enters `MANUAL_RESOLUTION_REQUIRED`, never treat the case as fully resolved while payment, refund, or stock status remains unknown.

---

## 12. Progress Durability: Process Crashes Must Not Wipe History

Workers can die between steps. On restart, the system needs to know:

1. Which sagas are still pending?
2. Which steps already committed internally?
3. What are the external operation IDs?
4. Were commands sent whose responses were not yet persisted?
5. Who currently holds processing ownership?
6. Which deadlines have arrived?
7. Is the next path forward, compensating, or reconciling?

Never keep this solely in RAM:

```java
boolean stockReserved = true;
boolean paid = false;
// process dies -> state disappears
```

Instead, persist **durable state transitions** in NoSQL with revision / compare-and-set so multiple workers never make conflicting state updates.

### 12.1. Saga instances are business data

State records require backups, monitoring, adequate retention, and versioned schema evolution. They are not disposable debug logs.

### 12.2. Logs support debugging, not primary durable state

Application logs can drop, reorder, or rotate away. Audits and traces help, yet workflow progress needs a **queryable, recoverable source of truth**.

---

## 13. Atomicity Between State Transition and Next-Step Command

A familiar bug:

```text
1. Update order = STOCK_RESERVED in DB.
2. Publish PaymentRequested to broker.
```

If the process crashes after step 1, the saga gets stuck in `STOCK_RESERVED` forever because no event goes out.

Reversing the order also fails:

```text
1. Publish PaymentRequested.
2. Update order = STOCK_RESERVED.
```

Consumers may process payment before internal state is valid.

### 13.1. Transactional outbox

Inside **one local transaction** supported by the NoSQL engine:

```text
BEGIN LOCAL TRANSACTION
  CAS saga STOCK_PENDING -> STOCK_RESERVED
  INSERT outbox PaymentRequested(E2)
COMMIT
```

On commit:

- If the transition is invalid, no new event commits.
- If commit succeeds, dispatch intent persists atomically with saga progress.
- The relay publishes afterward and retries on failures.

### 13.2. Outbox does not promise single-delivery to the broker

The relay can publish successfully and crash before marking sent. Brokers can receive duplicate events. Consumers still need deduplication and idempotency.

### 13.3. What if the database lacks multi-record transactions?

Use **one aggregate document holding both state and pending commands** if single-document updates are atomic in that engine, or an event-log/CDC design suited to it. Prove durability and command extraction against the storage API—never treat two sequential writes as atomic.

---

## 14. MongoDB Code: Transitioning Saga and Writing Outbox in One Transaction

Example using `mongosh` on a MongoDB replica set or sharded cluster **with transaction support**. Practice only in a lab database; production requires complete retry logic.

### 14.1. Seed data

```javascript
const lab = db.getSiblingDB("saga_lesson_lab");

lab.sagas.insertOne({
  _id: "saga-order-1001",
  orderId: "order-1001",
  status: "STOCK_RESERVED",
  revision: 2,
  stockReservationId: "resv-order-1001",
  paymentAttemptId: "auth-order-1001"
});

lab.outbox.createIndex({
  status: 1,
  nextAttemptAt: 1
});
```

This is one-shot lab seed data; clean up or use fresh IDs cleanly on re-runs.

### 14.2. Conditional transaction

```javascript
const session = db.getMongo().startSession();
const sdb = session.getDatabase("saga_lesson_lab");

try {
  session.startTransaction({
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });

  const changed = sdb.sagas.updateOne(
    {
      _id: "saga-order-1001",
      status: "STOCK_RESERVED",
      revision: 2
    },
    {
      $set: { status: "PAYMENT_PENDING" },
      $inc: { revision: 1 }
    }
  );

  if (changed.matchedCount !== 1) {
    throw new Error("Saga state changed concurrently");
  }

  sdb.outbox.insertOne({
    _id: "event-order-1001-authorize-v3",
    sagaId: "saga-order-1001",
    step: "AUTHORIZE_PAYMENT",
    operationId: "auth-order-1001",
    status: "READY",
    attempts: 0,
    nextAttemptAt: new Date(),
    createdAt: new Date()
  });

  session.commitTransaction();
  print("Saga state + outbox committed");
} catch (error) {
  print("Transaction requires resolution: " + error.message);
  // In production: handle TransientTransactionError,
  // UnknownTransactionCommitResult, and protocol-compliant retry/lookup.
  // Never assume the transaction definitely aborted after a commit timeout.
  try { session.abortTransaction(); } catch (_) {}
} finally {
  session.endSession();
}
```

**Note:** if commit outcome is unknown, never submit a brand-new payment attempt merely because the transaction timed out. Query saga/outbox by stable ID or retry commit per driver/version docs.

### 14.3. An outbox record is not proof of payment

`PAYMENT_PENDING` and `AUTHORIZE_PAYMENT` only prove an **intent** to call the payment provider. Moving to `PAYMENT_AUTHORIZED` requires provider confirmation or reconciliation.

---

## 15. Consumer Deduplication: Inboxes and Idempotent Steps

Brokers and event deliveries often repeat. Each logical step needs stable IDs:

```text
sagaId: saga-order-1001
stepId: authorize-payment
operationId: auth-order-1001
messageId: event-order-1001-authorize-v3
```

### 15.1. Local inbox

A consumer can store:

```json
{
  "_id": "payment-worker|event-order-1001-authorize-v3",
  "consumer": "payment-worker",
  "eventId": "event-order-1001-authorize-v3",
  "status": "DONE",
  "processedAt": "2026-11-14T10:00:00Z"
}
```

When the consumer mutates its own database, commit the inbox record together with the business mutation inside a local transaction.

### 15.2. An inbox alone is not enough for HTTP providers

If the consumer runs:

```text
Call provider -> SUCCESS
Crash before saving inbox DONE
```

redelivery can call the provider again. You need **provider-side idempotency, lookup/reconciliation, or an authoritative gateway**.

Saving `DONE` before calling the provider and then crashing risks **dropping the external effect altogether**.

### 15.3. Distinct IDs must keep distinct roles

- `eventId`: deduplicates a published event.
- `operationId`: deduplicates a logical side effect at a participant.
- `attemptId`: identifies an individual network attempt for tracing; must not create a new payment.
- `sagaId`: ties the overall workflow together.
- `resourceId`: concrete object like reservation, charge, or shipment.

One step may be dispatched across multiple event/retry attempts while keeping **the same `operationId`**.

---

## 16. Idempotency of Compensating Actions

Many teams guard `ChargePayment` against double charging yet forget `Refund` can also be sent repeatedly.

For example:

```text
Capture operation ID: capture-order-1001
Refund operation ID:  refund-capture-order-1001-cancel-v1
```

When a refund times out, retry with **the exact same refund operation ID** if the provider supports it.

### 16.1. Never generate infinite fresh refunds

If every retry creates a new `refundId`, the provider may process multiple refunds or partial refunds, corrupting balances, ledgers, and audits.

### 16.2. Repeated compensations must produce consistent outcomes

`ReleaseReservation(reservationId=R)` should return a success-equivalent outcome when the reservation is already released or expired per policy, rather than incrementing available stock a second time.

### 16.3. Check payload consistency for the same key

If the same `refundOperationId` arrives twice with two different amounts, the participant must reject with a conflict or handle per contract—never silently accept both.

### 16.4. Key retention must be long enough

Providers may retain idempotency keys only for a bounded window. Sagas spanning days need external transaction ID lookups, audit/ledgers, and reconciliation rather than treating short dedup TTLs as permanent guarantees.

---

## 17. Orchestration: One Durable Coordinator

In **orchestration**, a coordinator decides the next step based on saga state:

```mermaid
flowchart TD
    A[Order request] --> B[Durable Saga State]
    B --> C[Command ReserveStock]
    C --> D{Inventory result}
    D -->|Held| E[Persist STOCK_RESERVED + outbox]
    D -->|Denied| F[Fail order]
    D -->|Unknown| G[Lookup/reconciliation]
    E --> H[Command AuthorizePayment]
    H --> I{Payment result}
    I -->|Authorized| J[Proceed safely]
    I -->|Rejected| K[Compensate stock]
    I -->|Unknown| L[Payment reconciliation]
    K --> M[COMPENSATED when confirmed]
```

### 17.1. Pros

- Single place to inspect overall progress.
- Easy to specify timeouts, pivots, and compensation order.
- Convenient for debugging, auditing, and customer support.
- Easy to spot stuck sagas.

### 17.2. Costs

- Coordinator requires durable state and recovery.
- Can become a bottleneck if one node handles everything.
- Must prevent two orchestrators from driving the same saga simultaneously.
- Introduces coordination coupling across services.

### 17.3. An orchestrator need not be a single process

You can run multiple replicas using claims/leases/CAS and partitioned saga IDs. Protect **exclusive state transitions**, while remembering a stale worker waking up after lease expiry can still fire an external call.

---

## 18. Choreography: Services React to Events

Another design:

```text
OrderCreated
  -> Inventory consumes -> StockReserved
  -> Payment consumes   -> PaymentAuthorized
  -> Order consumes     -> OrderConfirmed
  -> Shipping consumes  -> ShipmentCreated
```

Services emit events when their local steps succeed.

### 18.1. Pros

- Removes dependency on a central coordinator.
- Fits simple workflows and relatively independent bounded contexts.
- Participants cleanly own their local transactions and events.

### 18.2. Risks

- Business flow logic scatters across many consumers.
- Easy to introduce event loops or opaque partial states.
- Compensation chains must be engineered explicitly—they do not appear by magic.
- Changing workflows may require updating many services.
- A missing or late event can strand the workflow.

### 18.3. Choreography still needs saga-wide observability

Even without a commanding orchestrator, you often need a **workflow projection/audit state** and reconciliation to detect stalled sagas.

### 18.4. Never abuse event semantics

`PaymentRequested` and `PaymentSucceeded` differ. A command expresses **intent**; an event expresses **a committed fact**. Misnaming causes consumers to mistake outgoing requests for confirmed outcomes.

---

## 19. Choosing Orchestration or Choreography?

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Multi-branch / compensation logic | Usually clearer in the coordinator | Scattered and harder to trace |
| Changing flows | One primary coordination point | May require changing multiple consumers |
| Service autonomy | Coordinator owns sequence | Services react autonomously to events |
| Observability | Central saga state | Needs strong projections and tracing |
| Failure point | Coordinator must be durable/recoverable | Event pipeline and complex coordination |
| Best fit | Multi-step checkouts, pivots, manual review | Auxiliary side effects, simple pipelines |

You can combine both:

- **Orchestrator** for reserve, payment, and confirmation.
- **Choreography** for analytics, search indexing, and non-blocking emails.

Choose based on **complexity of business conditions and compensations**, not a trend that "everything must be event-driven."

---

## 20. Forward Recovery and Backward Recovery

When a step fails, two major strategies apply.

### 20.1. Forward recovery

Finish the remaining step:

```text
Payment captured
Shipment creation temporarily unavailable
       |
       v
Keep SHIPPING_PENDING
Retry CreateShipment with same operationId
       |
       v
Shipment created -> continue
```

Fits when:

- Remaining steps can retry idempotently.
- The business tolerates delay.
- Prior data is sound.
- No hard business deadline has passed.
- An escalation path exists if delays drag on.

### 20.2. Backward recovery via compensation

```text
Stock reserved
Payment definitively rejected
       |
       v
Release stock
       |
       v
Order FAILED / CANCELLED_COMPENSATED
```

Fits when:

- Executed steps have valid compensations.
- Compensation outcomes can be queried.
- Business rules allow cancelling.
- Compensation creates no new invariant violations.

### 20.3. Hybrid

A saga may retry forward a few times, switch to compensation after a business timeout, and hold `COMPENSATION_PENDING` with reconciliation if compensation fails.

Never treat every technical error as a signal to compensate immediately. A transient provider 503 often calls for controlled forward retries.

---

## 21. Timeouts Must Never Become Wrong Conclusions

Example:

```text
Orchestrator -> Payment Provider: Capture(P)
Provider records CAPTURED successfully
Provider -> Orchestrator: response lost
Orchestrator sees timeout
```

The system **does not know** whether capture succeeded without a lookup mechanism.

### 21.1. Three essential states

- `SUCCEEDED`: evidence of success per provider contract.
- `FAILED_FINAL`: evidence the provider did not apply it and retries cannot/should not proceed.
- `UNKNOWN`: insufficient evidence either way.

### 21.2. What to do on `UNKNOWN`?

1. Preserve the stable operation ID.
2. Persist the indeterminate state durably.
3. Query the provider by operation ID / external transaction ID.
4. If the provider supports idempotent retries, retry with **the same key** per policy.
5. Cross-check callbacks/webhooks.
6. Once evidence arrives, advance the saga state machine.
7. If unprovable within SLA, escalate to manual review.

### 21.3. Never mis-compensate while outcomes are unknown

If capture succeeded yet confirmation was lost, rushing to release stock produces "paid customer, sold-out order." The saga may need to **pause next steps** and prioritize verification.

---

## 22. Reservations and TCC Make Compensation Easier

A major source of hard compensations is executing **final side effects too early**.

For inventory, instead of permanently deducting stock immediately, use a reservation:

```text
AVAILABLE
   |
   v
HELD(reservationId=R, expiresAt=T)
   |
   +--> CONFIRMED
   |
   +--> RELEASED
   |
   +--> EXPIRED
```

### 22.1. Try–Confirm–Cancel (TCC)

- `Try`: hold permission to consume a resource.
- `Confirm`: commit consumption once preconditions pass.
- `Cancel`: release the hold.

TCC is a coordination style usable **inside a saga**. However, every participant must genuinely support hold/confirm/cancel—you cannot apply TCC to an API that only "sends SMS immediately."

### 22.2. Holds must prevent double allocation

Inventory must guarantee two active reservations cannot claim the same single unit. Use atomic conditional writes, transactions, or escrow—never read `available > 0` in one service and write in another.

### 22.3. Expiration changes state

If a reservation expires at 10:15 and payment arrives at 10:16, never confirm the order from stale state. Re-verify that the hold remains valid or run a valid replacement flow.

### 22.4. Cancellation must never add stock twice

Repeated `Release(R)` calls must be handled idempotently. Blindly adding `+quantity` on every retry inflates inventory artificially.

---

## 23. Semantic Locks: Intermediate States Blocking Conflicting Operations

Sagas lack long-lived locks spanning all data. Instead, use a **semantic lock**: a business state signaling a resource is mid-flight so conflicting operations are rejected.

For example:

```text
Order status:
PENDING_PAYMENT
CONFIRMED
CANCEL_PENDING
CANCELLED
```

While an order is `PENDING_PAYMENT`, `shipOrder` must reject because preconditions are unmet. Once `CANCEL_PENDING`, an old payment callback must not flip the order to `CONFIRMED` and ignore cancellation.

### 23.1. A semantic lock differs from a mutex

`status=PENDING` protects only when **every command evaluates it via an atomic precondition** at the source of truth.

### 23.2. Conditional transitions

In MongoDB:

```javascript
const result = db.orders.updateOne(
  {
    _id: "order-1001",
    status: "PENDING_PAYMENT",
    version: 5
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);

if (result.matchedCount !== 1) {
  print("Transition rejected or state already changed");
}
```

This illustrates CAS. **In production, verify payment/stock evidence before moving to `CONFIRMED`**, and write next-step events to an outbox inside the local transaction.

### 23.3. Never hold semantic locks indefinitely

If a worker dies, `PENDING` states need deadlines and reconciliation jobs to resume or compensate. Otherwise semantic locks strand records forever.

---

## 24. Irreversible Steps: Designing Forward Paths and Exception Handling

### 24.1. Sending emails

An email already in a recipient's inbox cannot be reliably recalled. If sent by mistake, only a **follow-up correction email** can go out—never a "rollback" of the user reading it.

Send emails after business state is confirmed, and treat them as non-blocking side effects for fulfillment when the business allows.

### 24.2. Shipping parcels

Once handed to a carrier, `CancelShipment` becomes a return request rather than restoring pre-shipment state.

Model `SHIPMENT_CANCEL_REQUESTED`, `RETURN_IN_PROGRESS`, `RETURN_COMPLETED`, and customer-support workflows.

### 24.3. Capturing money

Refunds are new transactions with fees, delays, and failure modes. If a payment provider lacks adequate idempotency/lookup APIs, cap retries and route to manual resolution.

### 24.4. Calling legacy systems

If an API offers no operation ID, no outcome lookup, and has irreversible effects, **perfect automatic recovery across every network partition is impossible**. Acknowledge the limit explicitly rather than wrapping it in `catch` + retry.

---

## 25. Fencing and Stale Workers: Leases Do Not Stop External Side Effects

An orchestrator may use leases to shard sagas across workers:

```text
T0: Worker A holds lease for saga-1001, epoch=41
T1: A pauses due to GC/network
T2: Lease expires
T3: Worker B acquires lease, epoch=42
T4: A wakes up and calls Payment API
```

Checking the lease only at the start still lets A fire an HTTP call at T4.

### 25.1. Fencing tokens

A monotonically increasing token like epoch/claim version lets the target reject stale workers:

```text
B: command(resource, fence=42) -> ACCEPT
A: command(resource, fence=41) -> REJECT_STALE
```

**Condition:** the target must check the token **atomically alongside the side effect**. Storing a token only in Orders DB does not stop an independent provider from accepting A's request.

### 25.2. What if the provider lacks fencing?

Use stable idempotency keys, an authoritative gateway where appropriate, bounded concurrency, and reconciliation. Never claim a lease in Redis or MongoDB alone guarantees exactly-once external effects.

### 25.3. CAS guards internal state

Even when providers cannot be fenced, updating saga state after an external call must check `expectedRevision`, `ownerEpoch`, or `claimVersion` so stale workers cannot overwrite newer state.

---

## 26. Callbacks, Webhooks, and Out-of-Order Results

Payment and shipping providers may deliver callbacks:

- Multiple times for the same event.
- After the API response.
- Before the API response.
- Out of relative order.
- After the saga already transitioned on timeout.

For example:

```text
T0: API authorize times out -> PAYMENT_UNKNOWN
T1: Webhook AUTHORIZED -> PAYMENT_AUTHORIZED
T2: Old PROCESSING webhook arrives late
T3: Duplicate AUTHORIZED webhook arrives
```

### 26.1. Processing rules

1. Verify webhook signatures and origin per provider rules.
2. Deduplicate `providerEventId` when supplied.
3. Correlate `paymentAttemptId`/external ID to the saga.
4. Validate transitions against the state machine.
5. Never use **receipt timestamp** to decide which event is newest.
6. On contradictions, query authoritative status from the provider.
7. ACK webhooks only after durably persisting outcomes per contract.
8. Never trigger next steps before business preconditions pass.

### 26.2. Stale events must never invert state

If a saga is already `REFUND_CONFIRMED`, a late `CAPTURED` callback must never flip it back to `PAID` and ship an order.

### 26.3. Authentication is not idempotency

A valid signature proves origin per contract; it does not prevent redelivery. You need authentication, deduplication, and version guards together.

---

## 27. Retry Policies and Deadlines for Sagas

Sagas outlive single HTTP requests—spanning seconds, minutes, or days.

### 27.1. Failure classification

| Error class | Action |
| --- | --- |
| Permanent validation error | Never retry blindly; compensate or fail |
| Verified insufficient stock | Take failure path; never retry indefinitely |
| Provider 429 / throttling | Backoff + jitter, cap concurrency |
| Provider 5xx / network error | Retry per policy with stable `operationId` |
| Timeout that may have executed | `UNKNOWN` + lookup/idempotent retry |
| Duplicate callback | Deduplicate, ACK per contract |
| Conflict from changed saga state | Reload state; never force stale transition |
| Malformed event schema | Quarantine/DLQ; never report complete |
| Compensation failure | Keep compensation pending, retry/reconcile |
| Hard business deadline passed | Evaluate compensation/expiry/manual path |

### 27.2. Exponential backoff

Illustrative formula:

\[
d_k = \min(d_{\max}, b \cdot 2^k) + \text{jitter}.
\]

Never treat the formula as a guarantee of completion. Combine **retry budgets, deadlines, and rate limits** so failing providers are not crushed.

### 27.3. Technical deadlines vs. business deadlines

- **Request deadline:** API must respond within a time budget.
- **Step deadline:** timeout on a single provider/DB call.
- **Reservation deadline:** when stock/ticket holds expire.
- **Saga SLA:** maximum unresolved duration before escalation.
- **Provider idempotency retention:** how long the key remains deduplicated.

Never conflate these timelines. Returning `202 PENDING` before HTTP timeout does not mean the saga finished.

---

## 28. A Compensation Step Can Fail: Compensation Sagas

Suppose:

```text
Reserve stock -> SUCCESS
Authorize payment -> REJECTED
Release stock -> TIMEOUT
```

Never mark `CANCELLED_COMPENSATED` immediately. Proper states are:

```text
PAYMENT_REJECTED
RELEASE_PENDING
RELEASE_UNKNOWN
RELEASE_CONFIRMED
CANCELLED_COMPENSATED
```

### 28.1. Who owns compensation?

The orchestrator or participant retains ownership. Publishing `ReleaseRequested` **does not prove the reservation was released**.

### 28.2. Compensations also need idempotency and outboxes

Compensating commands need their own operation IDs persisted atomically with the cancellation decision. They can redeliver and require outcome checks.

### 28.3. Is automatic expiration a valid compensation?

An expiring reservation TTL **can achieve stock release**, provided the participant enforces reliable expiry and blocks late confirmations. Never infer expiry from the app's clock without consulting the authority.

### 28.4. When compensation cannot complete

You may need:

- Control gates / manual review.
- Alerts to operations teams.
- Accounting entries/queues for unsettled financial obligations.
- Alternative customer remedies.
- Preserved reconciliation and audit histories.

The goal is an **honestly acknowledged terminal state**, never hiding failures under `status=DONE`.

---

## 29. Focused Example: Room Booking and Reservation Races

One room remains. Two sagas, A and B, both try to book it.

```text
Saga A: read availability = 1
Saga B: read availability = 1
Saga A: create order
Saga B: create order
```

If both confirm based on stale reads, double-booking happens even if each saga has compensating steps.

### 29.1. Invariants belong at the authority

Inventory/Room Service needs an atomic operation like:

```text
Reserve(roomId, timeRange, reservationId)
    IF resource is still available
```

Only one valid claim succeeds under the participant's concurrency and transaction/isolation model.

### 29.2. Compensation does not replace uniqueness

Confirming two bookings and later compensating one customer still broke the promise at confirmation time. **Enforce invariants first**; sagas coordinate cross-system steps afterward.

### 29.3. Reservation time windows

Every reservation needs a deadline. If payment misses expiry, handle recovery cleanly. Guard against late payment callbacks converting an expired booking into confirmed.

---

## 30. Multi-Tenancy and Sensitive Data in Sagas

Another mistake is using operation IDs that collide across tenants:

```text
paymentAttemptId = "order-1001"
```

If multiple tenants have `order-1001`, idempotency scoping breaks down.

### 30.1. Key scoping

Safe keys should **namespace** participant, account, tenant, and operation type per provider contract:

```text
tenant-a|capture|order-1001|attempt-1
```

If the provider scopes keys per account, align mapping explicitly—never guess which payload field the provider uses for deduplication.

### 30.2. Never leak secrets in outboxes

Outboxes are read by multiple workers and traverse brokers and logs. Never store raw payment card details, access tokens, or unnecessary sensitive fields.

### 30.3. Authorization on compensations

An admin or user must never trigger refunds or releases on another tenant simply by guessing a `sagaId`. Internal commands must authenticate service authority and verify resource scope.

### 30.4. Personal data erasure and financial audits

You may need to redact or delete sensitive payloads while keeping accounting audit records. Retention design must separate event payloads, operation IDs, saga states, and external evidence.

---

## 31. Java: An Orchestration Skeleton with Explicit Outcome Types

The code below is a **condensed Java 17 skeleton** focused on never confusing `UNKNOWN` with `REJECTED`. It omits storage, brokers, and SDKs; production code must add durable transitions, leases/claims, outboxes, and retries.

```java
import java.util.Objects;

public final class SagaDecisionExample {

    enum Outcome {
        SUCCEEDED,
        REJECTED,
        UNKNOWN
    }

    enum SagaStatus {
        STOCK_PENDING,
        PAYMENT_PENDING,
        PAYMENT_UNKNOWN,
        COMPENSATION_PENDING,
        SHIPPING_PENDING,
        COMPLETED,
        FAILED
    }

    record StepResult(
        Outcome outcome,
        String externalId,
        String reason
    ) {}

    record Decision(
        SagaStatus nextStatus,
        String command,
        String note
    ) {}

    static Decision afterReserve(StepResult result) {
        Objects.requireNonNull(result);
        return switch (result.outcome()) {
            case SUCCEEDED -> new Decision(
                SagaStatus.PAYMENT_PENDING,
                "AUTHORIZE_PAYMENT",
                "Stock hold confirmed"
            );
            case REJECTED -> new Decision(
                SagaStatus.FAILED,
                "NONE",
                "Reservation definitively rejected"
            );
            case UNKNOWN -> new Decision(
                SagaStatus.STOCK_PENDING,
                "QUERY_RESERVATION",
                "Do not create a new reservation ID"
            );
        };
    }

    static Decision afterPayment(StepResult result) {
        Objects.requireNonNull(result);
        return switch (result.outcome()) {
            case SUCCEEDED -> new Decision(
                SagaStatus.SHIPPING_PENDING,
                "CONTINUE_AFTER_PAYMENT",
                "Verify provider evidence and business preconditions"
            );
            case REJECTED -> new Decision(
                SagaStatus.COMPENSATION_PENDING,
                "RELEASE_STOCK",
                "Payment conclusively rejected"
            );
            case UNKNOWN -> new Decision(
                SagaStatus.PAYMENT_UNKNOWN,
                "QUERY_PAYMENT",
                "Do not charge with a new operation ID"
            );
        };
    }

    public static void main(String[] args) {
        StepResult timeout = new StepResult(
            Outcome.UNKNOWN, null, "network timeout"
        );

        System.out.println(afterPayment(timeout));
        // Decision[nextStatus=PAYMENT_UNKNOWN,
        //   command=QUERY_PAYMENT, ...]
    }
}
```

### 31.1. Decisions alone are not durable execution

A production orchestrator must never do:

```text
decision = afterPayment(...)
callExternal(decision.command)
saveSaga(decision.nextStatus)
```

because a crash window sits between the external call and persisting state. Persist **state + pending command** in a local transaction/outbox first, then have workers execute with stable operation IDs.

### 31.2. Domain `SUCCEEDED` requires real evidence

An HTTP 202 accepted does not prove a side effect finished. `StepResult(SUCCEEDED)` is valid only once the adapter verifies the participant's real success criteria.

### 31.3. `UNKNOWN` should capture rich metadata

Production systems store request IDs, external transaction IDs if any, dispatch timestamps, lookup deadlines, and reconciliation counts so ambiguous commands never vanish.

---

## 32. Preventing Races When Two Workers Process the Same Saga

Suppose A and B both observe `PAYMENT_AUTHORIZED` and try to advance to capture.

### 32.1. Versioned claims

A worker claims a step conditionally:

```javascript
const lab = db.getSiblingDB("saga_lesson_lab");

const claimed = lab.sagas.findOneAndUpdate(
  {
    _id: "saga-order-1001",
    status: "PAYMENT_AUTHORIZED",
    leaseUntil: { $lt: new Date() }
  },
  {
    $set: {
      claimedBy: "worker-A",
      leaseUntil: new Date(Date.now() + 30000)
    },
    $inc: { claimVersion: 1 }
  },
  { returnDocument: "after" }
);
```

This illustrates a **lease pattern**: initialize valid `leaseUntil`, handle `null`/missing fields, standardize clocks, and define expiry policies. In a lab, seed a record with a past `leaseUntil`.

### 32.2. Mark completion with CAS

After processing, updates must match:

```javascript
lab.sagas.updateOne(
  {
    _id: "saga-order-1001",
    claimedBy: "worker-A",
    claimVersion: claimed.claimVersion,
    status: "PAYMENT_AUTHORIZED"
  },
  {
    $set: { status: "CAPTURE_PENDING" }
  }
);
```

If worker B already took over with a newer `claimVersion`, A cannot overwrite B's state.

### 32.3. CAS does not prevent external double-calls

A may already have called capture before noticing it lost the lease. You still need **stable capture idempotency keys** or target-side fencing if supported. Internal leases and CAS alone are insufficient.

---

## 33. Implementing Sagas Across Different NoSQL Databases

### 33.1. MongoDB

- Store saga state as documents.
- Single-document atomic updates suit CAS cleanly.
- Multi-document transactions support local transition + outbox when deployment/version permits.
- Change streams can power CDC, requiring resume/replay/retention and consumer idempotency.
- Replica-set write concern does not extend to external providers.

### 33.2. DynamoDB

- Conditional writes guard state/version transitions.
- `TransactWriteItems` supports multi-item transactions within supported API/region limits.
- Streams feed change records to workers and projections.
- TTLs and streams have their own timing and semantics; never rely on TTL alone for reservation expiry protocols.
- Local transactions do not enlist external payment providers.

### 33.3. Cassandra

- Choose partition keys so state/command access patterns route cleanly.
- LWTs/conditional operations protect select preconditions at their specific cost and scope.
- Logged batches are not serializable multi-service transactions.
- Materialized tables and event pipelines require idempotency, consistency, and replay design.
- Never treat `QUORUM` consistency as a system-wide payment/shipping guarantee.

### 33.4. Redis

- Keys, atomic commands, and scripts within supported bounds can store progress, queues/locks, or rate limits.
- Redis Cluster imposes hash-slot constraints on multi-key operations.
- When using Redis as **primary saga state**, evaluate persistence, replica failover, and durability—not just speed.
- A Redis lease never fences a payment provider.

### 33.5. Managed workflow engines

Engines like Temporal or Step Functions offer durable execution, timeouts, and retries. Still remember:

- Activities can be re-invoked.
- External APIs still yield unknown outcomes.
- Idempotency and compensation remain application responsibilities.
- Persisting workflow history does not give emails or payments ACID rollback.

Never assume a framework labeled "durable" makes every external side effect exactly-once.

---

## 34. Backpressure and Bounding Concurrent Sagas

If a Payment Provider goes down for an hour, tens of thousands of sagas can pile up in `PAYMENT_PENDING`.

### 34.1. Consequences

- Outboxes and queues bloat.
- Worker retry storms.
- Expiring reservations.
- Databases filling with intermediate state.
- Customers left uninformed.
- Thundering-herd request bursts when the provider recovers.

### 34.2. Mitigations

- Circuit breakers on failing providers to shed futile calls.
- Retry budgets, exponential backoff with jitter.
- Per-tenant and per-provider concurrency limits.
- Bounded in-flight saga counts and admission control.
- Explicit reservation expiry management and wait caps.
- Priority separation between fresh traffic and old retries.
- Reserved capacity for reconciliation jobs.
- Gradual traffic ramping during dependency recovery.

### 34.3. Never hold reservations forever

A 15-minute TTL reservation cannot be treated as still valid after a multi-hour provider outage. Sagas must transition cleanly and handle late-arriving payments.

### 34.4. Circuit breakers do not replace state machines

Breakers only stop sending calls to a failing provider; they **do not decide** whether to compensate, wait, or verify outcomes. That remains saga logic.

---

## 35. Reconciliation: How Sagas Recover After Blind Spots

A dependable saga must recover even after lost traces, worker restarts, or dropped callbacks.

### 35.1. ID-based reconciliation

```text
Orders saga:
  payment status = UNKNOWN
  paymentAttemptId = auth-order-1001
           |
           v
Provider lookup(paymentAttemptId)
           |
      +----+----+
      |         |
      v         v
 AUTHORIZED   REJECTED/NOT_FOUND/UNKNOWN
      |         |
      v         v
 Progress     Check contract/retention,
              retry or escalate
```

**`NOT_FOUND` does not always prove "never processed"** if the provider has eventual lookup or bounded retention.

### 35.2. Two-way reconciliation

Do not merely scan `PENDING` orders and query providers. Also detect:

- Charges at the provider missing in Orders DB.
- Orders marked `PAID` with no provider capture.
- Duplicate captures/refunds for one logical order.
- Reservations still held after order cancellation.
- Real shipments existing while orders remain `SHIPPING_PENDING`.
- Outbox events stalled with no consumer progress.
- Received callbacks whose state transitions failed.

### 35.3. Age-based sweeps

Scan sagas stuck without progress past a threshold, distinguishing **step deadlines from whole-saga deadlines**.

### 35.4. Augment with event reconciliation

Event logs, ledger IDs, and provider settlement reports assist verification, while **authoritative truth for each side effect** stays with its respective participant.

---

## 36. Observability: Measure Unresolved Obligations, Not Just HTTP 200 Rates

A saga dashboard should track:

| Group | Metric | Meaning |
| --- | --- | --- |
| Progress | Saga count by state | How many workflows sit `PENDING`/`UNKNOWN` |
| Wait age | Oldest pending saga | Whether workflows are stuck |
| Success | Time-to-complete p95/p99 | Time to reach final business state |
| Failure | Final business rejection rate | True rejections vs. timeouts |
| Retries | Attempts per step | Detecting retry storms |
| External | Provider timeouts / 5xx / 429 | Failing dependencies |
| Unknown | Count/age of `UNKNOWN` outcomes | Reconciliation backlog |
| Compensation | Requested/succeeded/failed/pending | Whether compensations truly finish |
| Dedup | Duplicate event/operation rates | Retries and broker redeliveries |
| Concurrency | Active claims, stale-claim rejections | Step ownership contention |
| Outbox | Lag and oldest event age | Unsent dispatch intents |
| Inbox | Duplicate discards and retention | Consumer redelivery handling |
| Finance | Unmatched charges/refunds | Ledger discrepancies |
| Inventory | Held reservations past expiry | Resource leaks |
| Routing | Failed/late callbacks | Out-of-order arrivals |
| Security | Cross-tenant rejections | ID scope protection |

### 36.1. End-to-end SLOs differ from component SLOs

99.9% broker publish within 1 second does not prove 99.9% of orders confirm within 1 minute. **Measure from checkout to actual settled outcome.**

### 36.2. Trace and correlation IDs

Link:

```text
clientRequestId
orderId
sagaId
stepId
outboxEventId
operationId
providerTransactionId
traceId
```

Never log raw card numbers or access tokens for debugging.

### 36.3. Alert on unresolvable states

`REFUND_UNKNOWN` spikes, stalled `COMPENSATION_PENDING`, or rising `MANUAL_REVIEW` counts demand action even when HTTP health checks stay green.

---

## 37. Fault Testing: Proving "Recoverability"

Happy-path saga passes prove nothing about recoverability.

### 37.1. Test matrix

| Fault location | Simulation | Expected observation |
| --- | --- | --- |
| Before local commit | Kill worker | No half-committed state |
| After DB commit, before outbox publish | Kill relay | Outbox remains for publishing |
| After broker publish, before mark sent | Kill relay | Possible duplicate event; consumer deduplicates |
| After stock reserve, before saving response | Drop network | Lookup by `reservationId`; never reserve twice |
| After payment capture, before saving state | Kill worker | No double charge on replay |
| During stock release | Timeout | Never double-release |
| During refund | Timeout | Never double-refund |
| Duplicate callback | Replay webhook | Inbox/version guards preserve state |
| Out-of-order callback | Deliver stale event late | State never regresses |
| Lease expires while A pauses | B takes over | Internal CAS; provider idempotency/fencing |
| Reservation expires mid-payment | Delay callback | Never confirm lost resources |
| Long provider outage | HTTP 503/429 | Backoff, pending state, no retry storm |
| DB primary failover | Commit timeout | Unknown outcome / proper transaction retry |
| Broker partition | Delayed delivery | Never announce fake business completion |
| Worker restarts days later | Resume persisted state | Retention, idempotency, reconciliation hold |

### 37.2. Verify across all participants

Do not assert only `orders.status=FAILED`. Verify:

- Inventory actually released or expired cleanly.
- Provider shows zero duplicate captures.
- Provider refunds actually completed when requested.
- Unexpected tickets/shipments do not exist.
- Outbox/inbox/audit records remain intact.
- Saga terminal states carry matching evidence.

### 37.3. Test past TTL windows

If idempotency records expire in 24 hours while sagas can retry after a week, test that exact case—it breaks unspoken deduplication assumptions.

### 37.4. Test eventual reads

Participants with lagging read replicas can return stale state. Conditional authority commands must prevent double reservations or double refunds rather than trusting prior reads.

---

## 38. A Saga Step Specification Template for Technical Docs

Document each step with an explicit contract:

```yaml
# Design document template, not a MongoDB configuration.
step: AUTHORIZE_PAYMENT
owner: PaymentService
preconditions:
  - saga.state == STOCK_RESERVED
  - stockReservation.status == HELD
command:
  type: AuthorizePayment
  operationId: "auth-{orderId}-v1"
  amount: from_canonical_order
  currency: from_canonical_order
successEvidence:
  - providerPaymentId recorded
  - provider state == AUTHORIZED
outcomes:
  - SUCCEEDED
  - REJECTED_FINAL
  - UNKNOWN
onSuccess: CAPTURE_OR_CONFIRM
onRejected: RELEASE_STOCK
onUnknown: QUERY_PROVIDER
compensation:
  command: VoidAuthorization
  operationId: "void-{providerPaymentId}-v1"
  onlyWhen: provider state allows void
retry:
  stableIdempotencyKey: true
  exponentialBackoffWithJitter: true
reconciliation:
  lookupBy: operationId
  deadline: business_defined
```

### 38.1. Details to verify

- At what scope does the real provider enforce `operationId`/idempotency?
- Is there a reliable lookup API or webhook?
- How do `Void` and `Refund` differ?
- Can an authorization auto-expire?
- Are retries after deadlines still valid?
- When the provider stops responding, who decides manual review?

Never copy template fields as if they were official SDK options.

---

## 39. Mistakes That Make Sagas "Unrecoverable"

### 39.1. "Every step has an undo function"

A function named `undo` does not prove a real-world side effect can be reversed.

### 39.2. "We have compensation, so local transactions are unnecessary"

False. Every local step must still protect its own atomicity and invariants.

### 39.3. "Timeout means definitive failure"

False. Preserve `UNKNOWN` and reconcile.

### 39.4. "Retrying with a fresh ID is safe"

False for payments, reservations, and shipments. Use stable logical operation IDs.

### 39.5. "Publishing the event means the step is done"

Publishing only means the broker accepted a message; participants may not have executed side effects yet.

### 39.6. "Transactional outbox makes the whole system exactly-once"

Outboxes preserve publish intent inside local transactions; delivery and consumption can still repeat.

### 39.7. "Marking inbox DONE before calling the provider prevents duplicates"

It can **silently drop the effect** if the worker crashes before the call.

### 39.8. "After compensation, everything returns to exact initial physical state"

Refunds remain new transactions; read emails and delivered goods do not vanish.

### 39.9. "Compensations do not need idempotency"

Compensations also time out and retry, risking double refunds or double-credited stock.

### 39.10. "Orders DB quorum protects external systems"

No. External providers have their own commit and failure models.

### 39.11. "Only one orchestrator means no races"

Orchestrators restart, leases expire, callbacks arrive late, and events duplicate.

### 39.12. "A distributed lock stops stale workers from calling APIs"

Not if the target ignores fencing/idempotency and the stale worker wakes up after a pause.

### 39.13. "Saga is done once order says DONE"

True only when all obligations and evidence are verified; `DONE` must never mask `REFUND_UNKNOWN`.

### 39.14. "State machines do not need versions"

Concurrent callbacks overwrite each other; CAS/revisions and validation are required.

### 39.15. "Reservation expired, so stock is definitely free"

Verify through the reservation authority's protocol; app clocks prove nothing.

### 39.16. "Later-arriving callbacks are always newer"

Webhooks arrive out of order. Rely on provider sequences/states and state machines.

### 39.17. "Failed sagas can be ignored and deleted"

If funds were captured, stock held, or shipments created, deleting state destroys recovery and audit trails.

### 39.18. "Manual review is unnecessary because retries run forever"

Some external effects cannot be verified or reversed automatically. Cap retries and escalate.

### 39.19. "Only happy-path tests are needed"

Crash windows between writes are where sagas break; inject faults.

### 39.20. "Eventual consistency permits violating every invariant"

False. Intermediate states are fine, yet uniqueness, money, and resource claims require authority guards.

---

## 40. Practical Exercises

### Exercise 1 — Local transaction vs. saga

Orders DB creates an order in a transaction, then calls the Inventory API. Does rolling back the Orders DB transaction roll back the Inventory reservation?

**Hint:** No; Inventory is not part of that transaction.

### Exercise 2 — Step classification

Classify `ReserveSeat`, `AuthorizePayment`, `CapturePayment`, `SendEmail`, and `HandOverParcel` by compensatability and explain preconditions.

**Hint:** Holds release; authorizations void; captures refund; emails and parcel handoffs lack clean rollbacks.

### Exercise 3 — Dual write

Service commits `STOCK_RESERVED` then crashes before `PaymentRequested`. How does a transactional outbox help?

**Hint:** Persists transition and event intent in one local commit.

### Exercise 4 — At-least-once

Relay publishes an event and crashes before marking `SENT`. What happens?

**Hint:** Event can publish twice; consumers need deduplication/idempotency.

### Exercise 5 — Unknown outcome

Payment Provider captures payment yet the response drops. May you flip the order to `FAILED` and charge again with a new ID?

**Hint:** No; keep `UNKNOWN` and lookup/retry idempotently with the same ID.

### Exercise 6 — Compensation timeout

`ReleaseStock` times out. Why must you not assume the release definitely failed?

**Hint:** Release may already have applied. Query state or retry idempotently.

### Exercise 7 — Double refund

A saga cancels twice due to duplicate events. What guards are needed?

**Hint:** Stable refund operation ID, provider idempotency, inbox/CAS.

### Exercise 8 — Reservation expiry

Reservation expires at 10:15; payment authorizes at 10:16. May you issue the ticket?

**Hint:** Not automatically; verify the hold remains valid.

### Exercise 9 — Pivot point

In a ticketing platform, you want to minimize refunds. How should you order reserve, authorize, capture, and issue ticket?

**Hint:** Capture after securing resource proof; design forward recovery if ticket issuance fails.

### Exercise 10 — Graph compensation

`ReserveStock` and `ReserveShippingSlot` run in parallel, then `CapturePayment` fails. Must compensation strictly reverse one fixed flat list?

**Hint:** Compensate per dependency graph and participant preconditions.

### Exercise 11 — Semantic lock

Order is `CANCEL_PENDING`; webhook `PaymentAuthorized` arrives. May it transition immediately to `CONFIRMED`?

**Hint:** No; enforce state machine rules and late-callback policies.

### Exercise 12 — CAS

Two workers both receive an event for saga revision 5. Write the filter intent ensuring only one transitions to revision 6.

**Hint:** Match `_id`, `status`, `revision:5` in an atomic conditional update.

### Exercise 13 — Stale worker

Worker A's lease expired yet it still sends `CreateShipment`. Worker B already took over. Is an Orders DB lease enough protection?

**Hint:** No; use stable shipment IDs and target fencing if supported.

### Exercise 14 — Choreography

Eight services listen to events independently; when failures hit, nobody knows where a saga stands. What is the architectural gap?

**Hint:** Missing state projection/correlation, recovery owner, and clear compensation path.

### Exercise 15 — Orchestration

If the orchestrator is down for 30 minutes, do sagas lose progress?

**Hint:** They should not; durable state/commands, worker takeover, and reconciliation preserve progress.

### Exercise 16 — SLOs

An event publishes in 100 ms, yet payment verification takes 30 minutes. Which SLO reflects the checkout experience?

**Hint:** Time-to-business-completion and pending age, not broker latency alone.

### Exercise 17 — 2PC

Someone wants `BEGIN Orders DB` to cover `POST /payment`. Why is that not a distributed transaction?

**Hint:** The provider is not a prepare/commit/abort transaction participant.

### Exercise 18 — TCC

Design `Try/Confirm/Cancel` for a hotel room.

**Hint:** Hold ID, expiry, atomic uniqueness, confirm guard, cancel idempotency.

### Exercise 19 — Multi-tenant IDs

Two tenants both have `order-1001`. Should `order-1001` be used as a shared payment idempotency key?

**Hint:** Scope by namespace, account, tenant, and operation.

### Exercise 20 — Retention

Provider keeps dedup keys for 24 hours, while sagas can retry after 3 days. What else is needed?

**Hint:** External transaction IDs, lookups/audits, retry caps, and manual review.

### Exercise 21 — Forward vs. compensate

Payment captured, Shipping API returns 503 for 5 minutes. Refund immediately or retry shipment?

**Hint:** Depends on SLA, pivot point, idempotent retry support, customer impact, and deadlines—no single universal answer.

### Exercise 22 — Ledger

Does a successful refund erase the prior capture row in the ledger?

**Hint:** No. Both transactions stay audited separately.

### Exercise 23 — Two-way reconciliation

Propose three queries/jobs detecting mismatches across Orders DB, Payment Provider, and Inventory.

**Hint:** Unmatched charges without orders, `PAID` orders without captures, stock held after cancellation.

### Exercise 24 — Crash test

Kill the worker right after provider `SUCCEEDED` and before Orders DB saves the outcome. What must the valid outcome verify?

**Hint:** Resume with the same operation ID, query provider, create no new side effects.

### Exercise 25 — Callback test

Send `REFUNDED`, then deliver an older `CAPTURED` callback. How must state respond?

**Hint:** Never regress; verify provider state/version.

### Exercise 26 — NoSQL scope

Does DynamoDB `TransactWriteItems` enlist an external Payment Provider in the same commit?

**Hint:** No. Only items/resources inside the supported transaction API scope participate.

### Exercise 27 — Failure matrix design

A saga has three steps T1, T2, T3. For each step, list failures before, during, and after side effects; map compensation, lookups, and forward recovery.

**Hint:** Pay special attention to failures after the effect before the ACK persists.

### Exercise 28 — Capstone design exercise

Design a room-booking saga spanning Booking DB, Availability, Payment, and Notification. Specify:

1. Room uniqueness invariant.
2. Logical IDs for booking, hold, payment, and refund.
3. Required local transactions and conditional writes.
4. Outbox and inbox.
5. State machine with `UNKNOWN` and `COMPENSATING`.
6. Pivot point.
7. Compensating actions and preconditions.
8. Reservation expiry.
9. Retry/backoff policies and deadlines.
10. Reconciliation and manual review.
11. Dashboards and alerts.
12. At least five fault-injection cases.

**Hint:** Every step that can end ambiguously needs an outcome lookup path or exception workflow.

---

## 41. Recoverable Saga Implementation Checklist

### A. Business definition

1. Describe the **actual** outcome promised to users.
2. Distinguish `ACCEPTED`, `PENDING`, `AUTHORIZED`, `CAPTURED`, `CONFIRMED`, and `FULFILLED`.
3. Write down invariants enforced at each authority.
4. Specify which intermediate states may be displayed.
5. Choose the pivot point and forward/backward transition rules.
6. Flag which effects cannot be fully compensated.

### B. Step design

7. Every step has an owner, preconditions, and success evidence.
8. Every external operation has a scoped stable idempotency key.
9. Lookup APIs/paths exist for `UNKNOWN` outcomes.
10. Compensations have distinct IDs, idempotency, and success evidence.
11. Reservations have TTLs, confirm/cancel guards, and expiry policies.
12. Hard-to-reverse effects have alternatives and triage runbooks.
13. Respect provider deadlines and business SLAs.

### C. Durability and concurrency

14. Saga state persists durably with revisions.
15. State transitions use proper CAS, conditional writes, or transactions.
16. State transitions and next-step command intents share a local commit/outbox.
17. Broker redeliveries never duplicate side effects.
18. Worker claims carry leases/epochs and never overwrite when stale.
19. External targets check fencing if supported; otherwise use idempotency and reconciliation.
20. Never infer newest state from callback arrival time.

### D. Recovery and operations

21. Retry budgets, backoff, jitter, and circuit breakers protect dependencies.
22. Periodic reconciliation jobs audit IDs and incomplete steps.
23. `UNKNOWN`/`COMPENSATION_PENDING` states alert by age.
24. Manual resolution owners and audit trails exist.
25. Never purge saga state, outbox, or inbox before replay/retention horizons.
26. End-to-end dashboards track time-to-complete, compensation success, and unmatched effects.
27. Test process crashes across every dual-write window.
28. Test duplicate/reordered callbacks, stale workers, TTL expirations, and provider outages.
29. Verify outcomes against each side effect's real authority.
30. Report final completion only once contractual evidence holds.

### Final decision table

| Situation | Handling | What to avoid |
| --- | --- | --- |
| Step definitively rejected; prior steps compensatable | Compensate per dependency graph and track outcomes | Simply deleting state in Orders DB |
| Step timed out; outcome unknown | `UNKNOWN` + lookup / idempotent retry | Calling again with a fresh operation ID |
| Step succeeded; next step transiently fails | Forward recovery with deadline | Refunding immediately without evaluating |
| Past pivot; hard-to-reverse effect | Push forward / escalate / corrective action | Promising absolute rollback |
| Compensation timed out | `COMPENSATION_UNKNOWN` + reconcile | Marking compensated without proof |
| Two workers process concurrently | CAS/claim version + idempotency/fencing | Trusting a lease alone |
| Broker redelivers event | Inbox/dedup + stable command ID | Treating each delivery as a new operation |
| Reservation expired before confirm | Revalidate / expiry branch | Confirming from cache or stale state |
| Provider lacks lookup/idempotency | Risk controls, manual review | Promising external exactly-once |
| Saga stuck after restart | Durable state + recovery scheduler | Relying on RAM variables or text logs |
| NoSQL reaches quorum yet provider fails | Preserve local correctness; drive saga | Assuming the provider committed too |
| Compensation succeeds while ledger keeps prior effect | Record accurate state and audit trail | Claiming no historical effect occurred |

**Conclusion:** A Saga structures **processes spanning multiple local transactions** across NoSQL and distributed services. Compensation is not a magical `ROLLBACK`—it is **a new business operation** with its own preconditions, identity, deadlines, failure modes, and success evidence. To make a saga genuinely **recoverable**, persist state and next-step intents durably, use **outbox/inbox**, control races with CAS/epochs, enforce **participant idempotency**, separate `UNKNOWN` from `FAILED`, support **forward recovery, compensation, reconciliation, and manual review**, and uphold **business invariants** at authoritative sources. Only when every incomplete state has an owner and a valid resolution path is a workflow truly engineered to recover from failure.
