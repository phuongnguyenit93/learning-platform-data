# Compensation and Business Recovery Without a Shared Cross-System Transaction

A customer places an online order. **Order Service** records the order, **Inventory Service** reserves stock, **Payment Service** calls the payment gateway, and **Shipping Service** creates a shipment. If all of this happened inside a single database and a single transaction, the system could commit or roll back changes along that transaction boundary. Here, however, each system owns its own database, boundaries, and response timing. When Payment Service has already captured funds and Shipping Service fails, there is no single **ROLLBACK** statement that restores every system cleanly to its prior state.

In the **Designing APIs at Multi-System Boundaries** chapter of module **INTEGRATION_API_FUNDAMENTALS**, APIs are treated as **communication contracts between systems**, spanning request–response, HTTP, and data formats through security, errors, reliability, and performance. This lesson focuses on a central design question: **When a business workflow spans multiple services and earlier steps succeeded while a later step failed or returned an unknown outcome, how do you compensate, continue, reconcile, and recover safely?**

The goal is not dropping in a Saga library and assuming all failures vanish. Designers must define **business invariants**, **local commit points**, **reversible vs. non-reversible actions**, **compensations that themselves can fail**, **retry conditions**, **proof of completion**, and **the states clients must observe**.

## 1. Why Is the Lack of a Shared Transaction a Business Problem?

Consider a checkout workflow:

~~~mermaid
flowchart LR
    C[Client] --> O[Order Service]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> S[Shipping Service]
    O --> OD[(Order DB)]
    I --> ID[(Inventory DB)]
    P --> PD[(Payment DB / Provider)]
    S --> SD[(Shipping DB / Carrier)]
~~~

Suppose:

1. Order Service creates order **ord_901** in **pending** state in Order DB.
2. Inventory Service holds two units of **sku_101**, creating reservation **res_901**.
3. Payment Service confirms payment **pay_901**.
4. Shipping Service attempts to create a shipment; this step fails.

The first two systems now hold durable side effects. An HTTP **500** at shipment creation **does not delete the reservation** and **does not refund the money**. Returning **"Order failed"** directly to the client without resolving prior steps leaves the customer charged for an incomplete order; blind retries can create duplicate shipments or double charges.

### 1.1. Distinguish Transaction Scopes

| Scope | Available Mechanisms | What the Mechanism Does **Not** Automatically Guarantee |
| --- | --- | --- |
| **Single transaction in Order DB** | ACID commit/rollback of records within that database transaction | Cannot roll back an external Payment Provider |
| **Single transaction in Inventory DB** | Atomic local updates to quantities/reservations | Does not automatically confirm the order in Order DB |
| **HTTP call from Order to Payment** | Request, timeout, HTTP response, idempotency per contract | No shared atomic commit with the caller's DB |
| **Messages over a broker** | Producer publish and consumer delivery semantics | Does not atomically commit producer and consumer DBs together |
| **Multi-system workflow** | Sequence of local transactions, compensating commands, orchestration state, reconciliation | No global atomicity unless specialized distributed protocols and infrastructure guarantee it |

**Local transaction success** and **business workflow success** are two distinct propositions. Likewise, an HTTP **200/201/202** at one step confirms only what that step's contract defines; it says nothing about the remaining steps.

### 1.2. From ACID to Invariants and Eventual Consistency

Having no shared transaction does not mean accepting arbitrary data states. Systems still uphold critical **invariants**:

- A valid order must never **collect more money than authorized**.
- A reservation must never exceed sellable stock under inventory policy.
- Retrying the same payment intent must never produce **two real charges**.
- An order must never report **completed** unless mandatory delivery/payment preconditions are verified.
- Any captured funds for an unfulfillable order must be **refunded, reconciled, or routed to exception handling** per business rules.
- Compensating actions must never mutate another tenant's or customer's data.

These invariants are protected via **local transactions**, unique constraints, idempotency, state machines, reservations, reconciliation, and compensation workflows. In between steps, systems temporarily hold differing states; what is required is **well-defined intermediate states, clear forward/recovery paths, and zero invariant violations**.

### 1.3. "No Shared Transaction" Does Not Mean All Systems Behave Identically

Distributed transaction protocols like two-phase commit exist in certain environments, yet require participant support, introduce coordination overhead, blocking/availability trade-offs, and operational constraints. Payment providers, SaaS tools, and partner APIs typically **do not** let callers enlist their changes inside your database transaction.

Without reliable global atomic commits, a common pattern coordinates **local transactions** alongside **recovery/compensating actions**. Never promise global atomicity when the underlying architecture only provides eventual consistency and compensation.

## 2. Compensation Is Not a Technical "Undo"

**Compensation** is a new business action designed to counteract the effects of a previously committed step. It can transition state into an acceptable outcome, **but it does not erase history or restore the exact prior state of the world**.

Consider a captured payment:

~~~text
T0: No charge exists
T1: Capture 500,000 VND -> SUCCESS
T2: Create shipment -> FAILED
T3: Submit refund 500,000 VND -> PENDING
T4: Refund confirmed -> SUCCEEDED
~~~

The **refund** at T3/T4 is not a database rollback of T1's capture. Payment networks, ledgers, fees, bank settlement delays, and audit trails may still record **both the capture and the refund**. If the refund fails, the unresolved obligation **still exists**.

### 2.1. Classify Actions by Reversibility

| Original Action | Possible Recovery | Precautions Needed |
| --- | --- | --- |
| Timed inventory hold | **Release reservation** | Never mistakenly release committed/shipped stock; prevent double-release |
| Uncaptured payment authorization | **Void/cancel authorization** if provider supports | Authorizations may expire or already be captured |
| Completed payment capture | **Controlled refund** | Refunds can be slow, fail, or exclude fees; require reconciliation |
| Create draft order | Mark **cancelled** or **compensation_pending** | Never delete audits or mark cancelled before money is settled |
| Create un-handed-over shipment | Cancel label/shipment if allowed | Often uncancellable once handed to carrier |
| Send email/notification | Send follow-up correction | Cannot "unsend" information already read |
| Physical shipment dispatch | Return/recall or customer support | Cannot roll back physical world instantly |
| Grant entitlements or vouchers | Revoke/reverse or apply adjustment | Entitlement/voucher may already be redeemed |

**The label "compensate" does not magically erase side effects.** Before coding workflows, classify every action: reversible, financially compensable only, irreversible, or requiring manual handling.

### 2.2. Forward Actions, Compensation, and Preconditions

A practical design table maps:

| Step | Forward Action | Success Condition | Compensation | Compensation Precondition |
| --- | --- | --- | --- | --- |
| A | Create draft order | Order ID persisted durably | Cancel draft | No unresolved downstream obligations |
| B | Reserve stock | Reservation ID, state held | Release stock | Reservation still held, not consumed |
| C | Authorize payment | Provider authorization ID | Void authorization | Not yet captured/settled per policy |
| D | Capture payment | Capture ID and authoritative proof | Refund | Valid capture exists and refundable per policy |
| E | Create shipment | Confirmed shipment ID | Cancel shipment | Not yet handed over / carrier permits cancel |

**Compensation preconditions are part of the contract.** Releasing a reservation after an order was packed and deducted from physical stock corrupts inventory invariants. Refunding without verifying capture IDs risks double-refunds or over-refunding.

### 2.3. Compensation Often Runs in Reverse Order—Though Never Blindly

Suppose steps A → B → C committed and D fails. Compensating **C → B → A**—voiding payment authorization first, releasing inventory next, then cancelling the order—reduces dependencies when later effects rely on earlier ones.

However, specific constraints like **waiting for refund confirmation before freeing reservations**, or a shipment already handed to a carrier, alter ordering and prerequisites. **Do not blindly reverse steps just because a textbook Saga diagram does**; verify invariants and feasibility at each step.

### 2.4. Do Not "Roll Back" Valid Completed Partial Outcomes

An order split across multiple shipments may succeed partially while only one shipment fails. Two business models exist:

- **All-or-nothing checkout:** if any part fails, the entire intent must be compensated per contract.
- **Partial fulfillment:** succeeded shipments stand; only the failed portion is cancelled/refunded proportionally.

You cannot infer "refund the entire order" solely from an HTTP **500**. API docs must specify whether **partial success**, partial compensation, amount calculations, and per-item final states apply.

## 3. Sagas: Coordinating Local Transactions into One Workflow

A **Saga** organizes a workflow across multiple local transactions; each step maintains its own state and pairs with compensating actions where needed. A Saga is not a distributed database transaction providing automatic global atomic commits.

~~~mermaid
flowchart LR
    A[Order: create pending] --> B[Inventory: reserve]
    B --> C[Payment: authorize/capture]
    C --> D[Shipping: create]
    D --> E[Order: confirmed]
    C -. if later step cannot continue .-> R[Compensation workflow]
    R --> R1[Refund/void if needed]
    R1 --> R2[Release inventory]
    R2 --> R3[Mark order cancelled / recovery]
~~~

Not every system needs all four steps or this exact sequence. For instance, **capturing after shipment acceptance** cuts refund risk, whereas holding inventory long before payment reduces sellable stock. Step ordering is a **business trade-off**, not purely a technical choice.

### 3.1. Two Saga Coordination Styles

| Criterion | **Orchestration** | **Choreography** |
| --- | --- | --- |
| Mechanism | A coordinator/process manager directs next steps | Services react to events and decide local actions independently |
| Global visibility | Coordinator holds saga state and transitions | Distributed across services; demands strong correlation and observability |
| Best fit | Multi-step workflows, complex conditions, ordered compensation, audits | Simple domain events, loosely coupled participants |
| Risks | Coordinator becomes central durability/recovery point | Hard to trace global state, hidden coupling, event loops/cycles |
| Compensation | Coordinator issues compensating commands per state | Services emit/consume compensating events with aligned rules |
| Scalability | Clear flow, requires coordinator HA/throughput | Less central coordination, higher distributed complexity |

Both patterns can mix: e.g., a **Checkout Orchestrator** directs reserve/capture/ship while services emit domain events broadcasting state changes. What matters is having **one authoritative source deciding next workflow actions** and **preventing two coordinators from racing over the same saga**.

### 3.2. Step-by-Step Orchestration Example

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Checkout Orchestrator
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    C->>O: POST checkout (Idempotency-Key K)
    O-->>C: 202 + operation_id op_901
    O->>I: Reserve(saga_id, step_id)
    I-->>O: Reserved res_901
    O->>P: Capture(saga_id, step_id)
    P-->>O: Captured pay_901
    O->>S: Create shipment
    S-->>O: Definitive failure
    O->>P: Refund(pay_901, compensation_key)
    P-->>O: Refund pending
    O->>I: Release(res_901)
    I-->>O: Released
    Note over O: Saga RECOVERY_PENDING until refund verified
    C->>O: GET /operations/op_901
    O-->>C: 200 + recovery_pending
~~~

This diagram shows only the case where **Shipping returned a verified failure confirming no shipment was created**. If Shipping **timed out with unknown outcome**, the orchestrator **must not assume no shipment exists**: verify by reference/idempotency key or reconcile before launching compensation.

### 3.3. Choreography Example

~~~text
OrderCreated
  -> Inventory service: Reserve
  -> InventoryReserved
  -> Payment service: Capture
  -> PaymentCaptured
  -> Shipping service: Create
  -> ShipmentCreationFailed
  -> Payment service: Refund
  -> Inventory service: Release
  -> Order service: Mark recovery outcome
~~~

Events must carry **event_id, saga/correlation ID, aggregate ID, trusted tenant context, and schema/version**, plus deduplication rules. Guard against **duplicate, delayed, or out-of-order** events. If multiple services trigger compensations independently without an aligned state machine, you risk **double refunds** or releasing stock while another branch confirmed.

## 4. State Machines: Modeling "In Progress," "Unknown," and "Recovering" Explicitly

A common workflow flaw is having only **SUCCESS/FAILED** states, ignoring intermediate committed steps, missing responses, or ongoing compensations. Explicit state machines prevent marking an order **failed** while funds remain held or shipments might still finish.

### 4.1. Separate Saga State from Per-Step States

A Saga may track:

| Saga State | Meaning | Next Action |
| --- | --- | --- |
| **ACCEPTED** | Valid intent durably recorded | Begin business steps |
| **RUNNING** | Executing forward actions | Evaluate steps and transitions |
| **WAITING_EXTERNAL** | Awaiting external outcome | Poll/callback/reconcile per deadline |
| **OUTCOME_UNKNOWN** | Command may have committed without final proof | Do not blindly reverse; query by reference |
| **COMPENSATING** | Forward path halted; running compensations | Execute eligible compensations |
| **RECOVERY_PENDING** | Compensation accepted but completion unverified | Retry/reconcile under budget and schedule |
| **MANUAL_REVIEW** | Cannot safely self-recover | Hand off to operations with evidence and authority |
| **SUCCEEDED** | All workflow success conditions met | Expose authoritative result |
| **CANCELLED_COMPENSATED** | Workflow stopped and mandatory obligations resolved | Record terminal state and audit |

This is an **illustrative state set**; real systems may rename or refine states. Crucially, **MANUAL_REVIEW** must not masquerade as "cancelled successfully" while refund or stock-release duties remain open.

Each step maintains independent state:

~~~json
{
  "saga_id": "saga_901",
  "status": "RECOVERY_PENDING",
  "steps": [
    {
      "name": "inventory.reserve",
      "state": "SUCCEEDED",
      "resource_id": "res_901"
    },
    {
      "name": "payment.capture",
      "state": "SUCCEEDED",
      "resource_id": "pay_901"
    },
    {
      "name": "shipping.create",
      "state": "FAILED_DEFINITIVE"
    },
    {
      "name": "payment.refund",
      "state": "PENDING",
      "resource_id": "refund_901"
    },
    {
      "name": "inventory.release",
      "state": "SUCCEEDED"
    }
  ]
}
~~~

This JSON illustrates **internal/permission-filtered state**, not a default public payload exposing payment/infrastructure details. Saga status **RECOVERY_PENDING** accurately reflects that release finished while refund still lacks final proof.

### 4.2. Never Transition State Based on HTTP Status Alone

Suppose Payment Service calls a provider and receives:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "payment_id": "pay_901",
  "status": "processing"
}
~~~

**202** means the request was accepted for processing per contract—not that funds were captured. If the Orchestrator jumps straight to **payment.captured**, it risks shipping without verified payment. Wait for **final authoritative payment status** or verified, reconciled callbacks/events.

Similarly, an **HTTP 200** from **GET /payments/pay_901** can contain **status: failed**, since 200 only confirms the lookup succeeded. Observe both **transport outcome** and **business outcome**.

### 4.3. Recovery Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING
    RUNNING --> WAITING_EXTERNAL: Command sent, awaiting outcome
    WAITING_EXTERNAL --> RUNNING: Valid outcome to proceed
    WAITING_EXTERNAL --> OUTCOME_UNKNOWN: Timed out with unknown outcome
    OUTCOME_UNKNOWN --> RUNNING: Verified step completed
    OUTCOME_UNKNOWN --> COMPENSATING: Verified unable to continue
    RUNNING --> COMPENSATING: Definitive failure
    RUNNING --> SUCCEEDED: Completion criteria satisfied
    COMPENSATING --> RECOVERY_PENDING: Compensation still pending
    RECOVERY_PENDING --> CANCELLED_COMPENSATED: All obligations confirmed
    RECOVERY_PENDING --> MANUAL_REVIEW: Cannot self-recover
    COMPENSATING --> CANCELLED_COMPENSATED: Compensation finished
    SUCCEEDED --> [*]
    CANCELLED_COMPENSATED --> [*]
~~~

This state machine illustrates common paths, **not every possible transition**. For example, `MANUAL_REVIEW` can transition back to `RECOVERY_PENDING` when an authorized operator triggers reconciliation. Terminal **SUCCEEDED** also does not eliminate post-transaction obligations (returns, chargebacks, warranties).

### 4.4. Every Transition Requires Evidence and Preconditions

A reliable transition executes only when:

- **Saga ID** and **step ID** are uniquely identified.
- Prior state matches conditionally so two workers cannot advance concurrently.
- Completion proof exists: final response, verified event, or authoritative lookup.
- Side effects are recorded and subsequent outbound messages are durably persisted.
- Permissions and tenant match the business operation.
- Timestamps, attempts, error causes, and event correlations are captured for reconciliation.

**Never use an ungrounded boolean `"payment_done=true"` lacking references/evidence** to authorize refunds.

## 5. API Contract for an Asynchronous Saga

Clients should not connect directly to individual services or understand internal Saga step tables. Expose a clean API to **submit intent, query operation status, and read final outcomes**.

### 5.1. Submitting Checkout Intent

~~~http
POST /v1/checkouts HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-client42-901

{
  "order_id": "ord_901",
  "payment_method_id": "pm_test_901",
  "shipping_address_id": "addr_901"
}
~~~

Preconditions: caller is authorized to check out **ord_901** in the verified tenant; order is in a checkout-eligible state; server fetches authoritative prices, stock, and totals itself. **Never accept a client-declared amount and charge it blindly.**

### 5.2. Returning 202 Only After Intent Is Durably Persisted

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 3
Cache-Control: no-store

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "accepted",
  "submitted_at": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/operations/op_901",
    "order": "/v1/orders/ord_901"
  }
}
~~~

This assumes the system **durably persisted the intent/operation** before returning 202. That is an application guarantee to implement, **not something HTTP 202 provides automatically**. 202 never implies payment and shipping finished.

If the idempotency key was already used for the **same intent and caller scope**, return the prior operation/result per policy. If reused with a different body or intent, reject with **409 Conflict** without overwriting the existing operation.

### 5.3. Polling Outcomes, Including During Compensation

~~~http
GET /v1/operations/op_901 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "recovery_pending",
  "phase": "refund_processing",
  "updated_at": "2026-11-27T08:02:00Z",
  "retry_after_seconds": 10,
  "message": "The order could not continue and the system is verifying the refund."
}
~~~

**200** indicates the **operation lookup** succeeded, not that checkout succeeded. Clients must not show "order cancelled and refunded" while **status: recovery_pending**.

A final compensated result might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "cancelled_compensated",
  "completed_at": "2026-11-27T08:07:00Z",
  "outcome": {
    "order_status": "cancelled",
    "inventory_reservation": "released",
    "payment_refund": "succeeded"
  }
}
~~~

This represents a hypothetical outcome where **refund completion was verified per provider rules**. For certain payment methods, "refund succeeded" at the provider may precede funds landing in the customer's bank account; documentation must reflect **exact outcome definitions and settlement timelines**.

### 5.4. Error Responses That Must Be Distinguished

| Scenario | Possible HTTP Status | Expected Caller Behavior |
| --- | --- | --- |
| Missing fields/malformed JSON | 400 | Fix syntax or formatting |
| Syntactically valid intent violating validation | 422 | Fix input; do not retry verbatim |
| Missing authentication | 401 with proper challenge | Re-authenticate |
| Unauthorized for order/operation | 403 or 404 per policy | Do not probe IDs; obtain permissions |
| Order already checking out under another intent | 409 | Query current state; avoid duplicate payment |
| Reused idempotency key with different intent | 409 per example contract | Generate a fresh key for genuinely new intents |
| Quota exceeded or excessive rate | 429 | Respect Retry-After/backoff |
| System unable to persist intent durably | 503 | Never assume commit/no-commit from timeout alone |
| GET operation returns failed/recovery_pending | 200 with explicit business status | Read code/state; react per workflow |

HTTP status is one contract layer. **Business state** and **error codes** are another; never collapse both into a single "is status in 2xx" check.

### 5.5. Retry and Retention Contracts Are Mandatory

Saga-backed API documentation should specify:

- Whether **Idempotency-Key** is required or optional, and its client/tenant/operation scope.
- How identical key + payload vs. identical key + differing payload are handled.
- Retention duration for idempotency records and post-expiry reconciliation rules.
- How long operation IDs and terminal statuses remain queryable, plus post-expiry errors.
- Polling cadence, deadlines, and backoff guidance.
- How clients recover from timeouts/lost POST responses without generating duplicate intents.
- Webhook notification rules (if offered) and duplicate/delayed delivery handling.
- Expected resolution SLAs for **manual_review/recovery_pending** and support/reconciliation channels.

### 5.6. Do Not Expose Sensitive Internal State to Every Caller

Operation status often contains payment references, shipping addresses, and provider logic. Return only fields permitted by **role and tenant**. Even with opaque URLs like **/v1/operations/op_901**, enforce **authorization on every GET**; IDs are never credentials. For shared caches, private transactional status responses normally require **no-store** or verified isolation policies.

## 6. Timeouts and Unknown Outcomes: More Important Than "Just Retry"

In distributed systems, callers often cannot distinguish:

~~~text
Case A: Request never reached the Payment Provider.
Case B: Provider received request but hasn't processed it yet.
Case C: Provider captured funds, response dropped on the network.
Case D: Provider returned error after partial side effect occurred.
Case E: Request succeeded and final result arrives via delayed webhook after timeout.
~~~

An **HTTP timeout, 502, 503, or 504** does not prove Case A happened. "Retrying capture" with a fresh request ID risks double-charging. "Refunding immediately" while capture is uncertain risks improper payouts or failing on non-existent captures.

### 6.1. Capture Committed While Response Was Lost

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant P as Payment Service / Provider
    participant L as Ledger
    O->>P: Capture(pay-intent-901, key capture-901)
    P->>L: Commit charge pay_901
    L-->>P: COMMIT succeeded
    Note over P,O: Response lost or connection timed out
    O--xP: Timeout, outcome UNKNOWN
    O->>P: Query by key / payment reference
    P-->>O: pay_901 CAPTURED
    O->>O: Record verified outcome, decide next step
~~~

The proper action is **querying the provider by supported reference/idempotency key**, reconciling webhooks/ledgers, and then deciding. Never blindly submit a refund before verifying whether capture succeeded.

### 6.2. "At-Least-Once" Plus Idempotency Does Not Equal "Exactly-Once"

When requests or messages can be redelivered, systems typically achieve **at-least-once delivery** or bounded retries. Preventing duplicate side effects requires **idempotency at the side-effect-executing receiver**:

~~~text
Caller:      sends capture with stable intent key
Provider:    validates key within proper scope
Provider:    atomically binds key to one outcome/operation
Caller:      retries same key when outcome is unknown
Provider:    returns outcome for same intent without charging again
~~~

This requires the provider to genuinely enforce idempotency and retain keys long enough. Sending an **Idempotency-Key** header alone proves nothing if the receiver ignores it or expires it prematurely.

### 6.3. Decision Matrix for Lost Outcomes

| Available Evidence | Do Not Do | Safer Action |
| --- | --- | --- |
| Timeout, no response, no payment ID | Send new capture with different key | Query or retry using original reference/key per contract |
| Provider confirms capture succeeded | Assume unpaid | Record proof; proceed or refund if justified |
| Provider authoritatively confirms capture absent | Mark paid | Decide retry after accounting for query consistency |
| Unverified webhook claims succeeded | Trust event and advance state | Verify signature/proof, tenant, ID, amount, currency, and order link |
| Two sources disagree | Pick newest timestamp arbitrarily | Reconcile using authoritative precedence/version rules |
| Refund still pending | Mark refunded immediately | Continue monitoring/refund reconciliation |
| Automated retries exhausted | Abandon Saga or fire uncontrolled retries | Route to recovery queue/manual review with owner and evidence |

### 6.4. Timeouts Are Observation Signals, Not Business Conclusions

In API contracts, separate:

- **transport_timeout**: response did not arrive within deadline.
- **operation_pending**: work recorded, outcome not yet available.
- **definitive_failure**: proof that step did not run or was definitively declined per policy.
- **unknown_outcome**: uncertain whether step committed.
- **compensation_pending**: compensation initiated, not yet confirmed.

Collapsing all five into a single **FAILED** code leads clients and workers into wrong retries or erroneous refunds.

## 7. Durable Saga Persistence and Reliable Command Dispatch

An Orchestrator holding step state only in RAM loses all progress on pod restart. Rebooting may **restart from scratch** even after Payment Provider processed steps. Sagas require **durable state** and safe **replayability** from persisted checkpoints.

### 7.1. What to Store in the Saga Log

| Attribute | Example | Why It Matters |
| --- | --- | --- |
| **saga_id** | saga_901 | Identifies one workflow instance |
| **business_intent_id** | checkout-client42-901 | Binds one caller intent |
| **tenant_id / actor context** | org_sun | Isolation and authorization |
| **aggregate_id** | ord_901 | Links to business resource |
| **saga_state / state_version** | RECOVERY_PENDING / 9 | Prevents racing transitions and supports recovery |
| **step_id / attempt / state** | payment.capture / 2 / OUTCOME_UNKNOWN | Tracks which step needs lookup or retry |
| **external_reference** | pay_901 | Reconciliation key with provider |
| **idempotency_key per step** | capture-saga901-v1 | Ensures retries of same step don't duplicate effects |
| **last_error / retry_after** | PROVIDER_TIMEOUT / timestamp | Schedules retries without infinite tight loops |
| **compensation obligation** | refund 500000 VND | Tracks open financial/inventory obligations |
| **created_at / updated_at** | RFC 3339 timestamp | Monitors age and deadlines |

Do not store raw **access tokens, payment cards, private keys, or sensitive payloads** in Saga logs. Store only what is needed for recovery and reconciliation, with encryption and access control as needed.

### 7.2. Atomic Claims/Transitions Prevent Dual Worker Dispatch

Suppose two workers simultaneously observe a Saga in **PAYMENT_READY** and prepare to send capture. Unconditional **SELECT then UPDATE** lets both fire:

~~~sql
-- Illustrative conditional claim using optimistic concurrency.
UPDATE saga_instances
SET state = 'CAPTURE_DISPATCH_PENDING',
    version = version + 1
WHERE saga_id = :saga_id
  AND state = 'PAYMENT_READY'
  AND version = :expected_version;
~~~

Only the worker observing **exactly one row updated** owns the transition. With worker leases, pair expiry and fencing tokens to stop stalled workers from waking up late and sending stale commands. **Claims do not replace Payment Provider idempotency**: messages can still redeliver after crashes post-commit.

### 7.3. Transactional Outbox Closes the "DB Write Then Publish" Gap

A classic bug:

~~~text
1. Order DB COMMIT: Saga advances to INVENTORY_RESERVED.
2. Process crashes.
3. PaymentCaptureRequested event/command never publishes.
4. Saga hangs forever despite valid DB state.
~~~

Persisting **Saga state and outbox events** inside **one local database transaction** prevents committing a transition without leaving a durable record of the outbound command.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant D as Saga DB + Outbox
    participant R as Outbox Relay
    participant B as Broker
    participant W as Payment Worker
    O->>D: Local transaction: update saga + insert outbox
    D-->>O: COMMIT
    R->>D: Load unpublished outbox rows
    R->>B: Publish CaptureRequested
    B-->>R: ACK publish
    R->>D: Mark published
    B->>W: Deliver command/event
    W->>W: Dedup + execute with stable key
~~~

Outbox provides **atomicity between state persistence and message-dispatch intent within one database**. It **does not deliver exactly-once**: relays can crash after publishing before marking rows sent, causing redeliveries. Consumers must **deduplicate and execute idempotently**.

### 7.4. Consumer Inbox for Handling Duplicates

A consumer can persist:

~~~text
inbox key:
  (source_system, message_id)

inbox record:
  received_at
  payload_schema_version
  processing_state
  business_result_reference
~~~

For mutations confined to **that same local database**, consumers transactionally record inbox + business mutation + reply outbox, minimizing duplicate processing. When side effects hit **external payment providers**, local inbox records cannot span remote commits: stable provider idempotency keys and query/reconciliation remain essential.

When an inbox row stays **PROCESSING** across a worker crash, enforce safe lease/timeout/reclaim rules; never assume every existing message ID means **business completion succeeded**. **Delivery deduplication** differs from **business effect commitment**.

### 7.5. Recovery After Restarts

Upon worker/coordinator restart:

1. Scan non-terminal Sagas or read from durable schedulers/outboxes.
2. Verify **state/version**, worker authorization, and lease state.
3. For **OUTCOME_UNKNOWN** steps, query references before issuing new side effects.
4. For **RETRYABLE** steps, retry with the same key within budget/backoff.
5. For **PENDING** compensations, look up outcomes first before retrying.
6. Commit transitions and emit next events consistently.
7. Route unrecoverable cases to **manual review** with evidence and clear ownership.

A reliable workflow proves that **crashes at any point across transactions, publishing, HTTP calls, and responses** uphold core invariants.

## 8. Idempotency for Both Forward Actions and Compensation

A common oversight is requiring `Idempotency-Key` on **POST checkout** at the gateway while omitting stable keys on **capture, refund, stock release, and shipment creation**. When Sagas retry, downstream services still duplicate side effects.

### 8.1. Three Layers of Idempotency

| Layer | Key Represents | Risk If Missing |
| --- | --- | --- |
| **API intent** | One caller checkout intent within tenant/scope | Client timeout creates two Sagas |
| **Saga step** | One specific step of one Saga | Worker crash dispatches same command twice |
| **External provider operation** | One side-effecting capture/refund/shipment | Provider executes duplicate action across HTTP retries |

Illustrative key format:

~~~text
Checkout intent: checkout-client42-901
Reserve stock:   saga901:inventory:reserve:1
Capture payment: saga901:payment:capture:1
Refund payment:  saga901:payment:refund:1
Release stock:   saga901:inventory:release:1
Create shipment: saga901:shipping:create:1
~~~

Keys must carry **scope and uniqueness** fitting the receiver; prevent collisions across tenants or providers. When retrying the same action, **never generate a fresh key per attempt** if that creates a new provider transaction. If the business genuinely needs a **second partial refund**, that is a **new intent bounded by remaining refundable amount**, not a retry of the first refund step.

### 8.2. Preconditions for Idempotent Actions

For **ReleaseReservation(res_901)**, a contract may specify:

~~~text
If reservation is HELD:
  atomically transition HELD -> RELEASED and return outcome.

If reservation is already RELEASED by same intent:
  return already-released status without adding stock twice.

If reservation is CONSUMED:
  reject release and indicate return/adjustment workflow needed.
~~~

**Never implement release as an unconditional `inventory.available += quantity`.** Duplicate calls double available stock. Use **conditional reservation state transitions** and unique constraints instead.

### 8.3. Conditions for Safe Refunds

Refunds must reference a **specific capture/payment** and eligible amount. Example:

~~~http
POST /internal/payments/pay_901/refunds HTTP/1.1
Idempotency-Key: saga901-payment-refund-1
Content-Type: application/json

{
  "amount_minor_units": 500000,
  "currency": "VND",
  "reason_code": "CHECKOUT_SHIPPING_FAILED",
  "saga_id": "saga_901"
}
~~~

Payment Service must:

- Verify the caller is an authorized service and saga/tenant/payment references match.
- Verify the capture exists with sufficient **unrefunded** balance.
- Bind the stable intent key to one refund result/operation.
- Prevent over-refunding if two Sagas/workers request concurrently.
- Return **pending/unknown/succeeded/failed** matching provider semantics—never infer from 2xx.
- Persist evidence for reconciliation and auditing.

When a Payment Provider processes refunds asynchronously, HTTP **202** on refund means only accepted. The Saga must not transition to **CANCELLED_COMPENSATED** before fulfilling the refund obligation per contract.

### 8.4. Same-Intent Retry vs. New Intent

~~~text
Retry:
  Same saga_id + step + payload semantics + idempotency key.
  Goal: verify/complete the same task.

New business intent:
  New business decision with new conditions/limits.
  New key, separate audit, never overwrites old intent's outcome.
~~~

Docs must state each provider's key retention window. Once keys expire or purge, never assume old retries are safe; **reconcile by resource reference or route to manual review**.

## 9. Reservations, TCC, and Points of No Return

Not every Saga must **capture first and refund later**. When business rules and providers support it, prepare resources before committing final effects.

### 9.1. Reserve–Confirm–Release

Inventory Service commonly supports:

~~~text
AVAILABLE -> HELD (TTL-bound reservation)
HELD -> CONSUMED (confirm/capture inventory)
HELD -> RELEASED (cancel reservation)
HELD -> EXPIRED (TTL elapsed per policy)
~~~

The key point is tracking reservations with **IDs and states**, rather than decrementing stock counts blindly and hoping increments restore them cleanly. Clarify:

- Reservation TTL and what happens if the Saga runs slowly.
- When confirm and expire race, which wins per transaction/constraint.
- What happens if stock releases while payment already captured.
- Concurrency controls when multiple checkouts target the same SKU.
- Distinctions among **physical stock, available stock, and reserved stock**.

### 9.2. TCC (Try–Confirm–Cancel) vs. Post-Commit Saga Compensation

**Try–Confirm–Cancel** coordinates services supporting **hold/prepare**, followed by **confirm** or **cancel** on held resources. This differs from executing permanent side effects and undoing them via separate actions afterward.

| Criterion | Try–Confirm–Cancel | Post-Commit Saga Compensation |
| --- | --- | --- |
| First phase | Try/hold resources | Execute local business transaction |
| Completion phase | Confirm held resources | Advance subsequent steps |
| On abort | Cancel uncommitted holds | Run compensation for committed effects |
| Prerequisite | Services support hold/reservation semantics | Valid forward and compensating actions |
| Risks | Holds expire, confirm/cancel races, tied-up capacity | Compensations can fail or reverse incompletely |

TCC lowers refund frequency when payments support **authorize then capture on eligibility**. Still, authorizations can expire, fail capture, or hit policy limits; TCC **does not turn distributed steps into one atomic transaction**.

### 9.3. Place the "Pivot" at the Least Reversible Step

Workflows often separate into:

- **Preparatory/compensable steps:** stock holds, price checks, draft orders.
- **Hard-to-reverse pivot step:** capturing funds, handing parcels to carriers, issuing non-revocable certificates.
- **Retryable completion steps:** recording statuses/syncing records once committed.

Designs can defer **capture or carrier handover** until prerequisites are verified. Still, if business rules require collecting money before warehouse prep begins, refunds remain unavoidable. **Choose pivot points** based on real risk costs and publish transition states.

### 9.4. Past the Point of No Return, Recovery May Mean "Forward Recovery"

Once a parcel reaches the carrier, **cancel shipment** may be rejected. Accurate states become **shipment_in_transit**, **return_requested**, **return_pending**, or **manual_review**—never reverting to "order uncreated."

Many workflows have steps beyond which the safest path is **forward recovery**: fixing downstream errors or reconciling to completion instead of rolling back irreversible commitments. Enforce strict rules preventing issuing refunds and shipping simultaneously down conflicting branches.

## 10. Retries, Backoff, Circuit Breakers, and Dead-Letter Queues

A failed step does not always call for immediate compensation. Separate **retryable errors**, **definitive business rejections**, and **unknown outcomes**:

| Category | Examples | Typical Appropriate Action |
| --- | --- | --- |
| **Transient transport failure** | 503, connection reset, 429 | Bounded retry/backoff if idempotent |
| **Unknown commit outcome** | Timeout after sending capture | Query/reconcile or retry same key per contract |
| **Definitive business rejection** | Out of stock; evidenced card decline | Do not retry verbatim; branch per business flow |
| **State conflict** | Reservation consumed; order cancelled | Re-read state, apply legal transition |
| **Permanent authorization error** | Service account lacks scope | Fix config/permissions; stop endless retries |
| **Compensation pending** | Refund returned 202 | Monitor operation/ledger; do not mark refunded yet |
| **Compensation rejected** | Provider permanently rejects refund | Route to reconciliation and authorized intervention |

### 10.1. Retry Budgets and Schedules

A retry policy typically defines:

- Maximum attempts or **total deadline** per step.
- **Exponential backoff with jitter**, honoring `Retry-After` when present and fitting.
- Concurrency caps, rate limits, and circuit breakers.
- Reusing the exact same idempotency key per side effect, never minting fresh keys per attempt.
- Escalation threshold for pending/unknown items entering reconciliation.
- Policy when provider downtime outlasts key retention.

Never let **client → gateway → orchestrator → payment service** each retry infinitely or hold independent overlapping budgets; layered retries **multiply requests massively**, triggering retry storms. Assign **retry ownership clearly** and instrument per saga/step.

### 10.2. Dead-Letter Queues Do Not Mean Work Is Finished

An event routed to a **DLQ** after repeated failures still carries **unresolved business obligations**. For refunds, a DLQ record must never allow marking a Saga **CANCELLED_COMPENSATED**.

A DLQ/runbook must define:

- Who receives alerts, priority, and resolution SLA.
- Minimal replay metadata: saga ID, step ID, event ID, references, attempts, and error.
- How to check whether side effects already occurred before replaying.
- Safe redrive procedures preventing duplicates or state regressions.
- Criteria for closing obligations and auditing manual overrides.

### 10.3. There Is No "Just Retry Long Enough"

If a refund fails due to a business constraint, 100 retries won't fix it. If a provider captured funds yet lacks lookup/idempotency past key expiry, retrying becomes hazardous. **Systems must route failures to accountable human workflows** and reconciliation rather than assuming every error self-heals.

## 11. Reconciliation: Evidence-Based Recovery, Never Guesswork

**Reconciliation** compares states across systems—or between workflow state logs and authoritative sources—detects discrepancies, and applies safe adjustments. It is vital when responses drop, webhooks lag/duplicate, and side effects commit independently.

### 11.1. Questions Reconciliation Must Answer

For a non-terminal checkout Saga:

1. In Order DB, what are the approved intent, amount, and currency?
2. Does Inventory hold a matching reservation, and is it **held/consumed/released/expired**?
3. Does the Provider hold an **authorization, capture, or refund** matching the stable business reference?
4. Was any shipment created or handed over to a carrier?
5. Which events/callbacks arrived, passed source verification, and ran?
6. Does Saga log state match all authoritative evidence above?
7. What obligations stay open: delivery, void, refund, release, or customer outreach?
8. Could the next action trigger duplicate side effects or violate permissions?

**Never treat "no webhook seen" as proof no capture occurred.** Webhooks drop, lag, or fail due to integration bugs. Likewise, `payment_unknown` must never count as refunded money.

### 11.2. Evidence Source Matrix

| State to Verify | Usable Sources | Limitations |
| --- | --- | --- |
| Order created | Order DB/Order Service contract | Does not prove Payment Provider collected money |
| Inventory reserved | Inventory reservation API/DB | Does not prove physical fulfillment |
| Payment captured | Payment Provider query/ledger and verified events | Pending/authorized events do not equal captured |
| Refund succeeded | Provider refund state and periodic settlement reports | Technical success may precede bank deposit timing |
| Shipment handed over | Authoritative Shipping/Carrier status | Label created does not equal package shipped |
| Saga completed | Saga state + per-step proof | Guard against premature terminal writes |

Source precedence and replication lag must be **explicit per integration**. If a provider query is eventually consistent and shows no capture seconds after a timeout, a single **"not found"** may not prove the request never executed.

### 11.3. Refund Reconciliation Example After Timeout

~~~text
Saga: saga_901
Expected obligation: refund 500,000 VND for capture pay_901
Local refund command: refund-intent-901
Provider response: timeout
Saga state: REFUND_OUTCOME_UNKNOWN

Reconciler:
  1. Query provider by refund-intent-901 / capture reference.
  2. If provider confirms refund succeeded:
       record evidence, mark refund complete.
  3. If provider returns processing/pending:
       keep recovery pending, schedule next check.
  4. If provider confirms definitive failure:
       classify retryable/permanent by cause.
  5. If provider offers no verification path:
       never issue an arbitrary new refund; escalate to manual review.
~~~

Even if a refund request crossed the network twice, provider idempotency under the same key maps both to one refund intent. Reconcilers must reuse the step's exact key/scope rather than starting a second refund before checking whether the first committed.

### 11.4. Periodic vs. Event-Driven Reconciliation

Both complement each other:

- **Event-driven:** on verified webhooks/events, verify proof and invariants, update state, and wake the Saga.
- **Periodic:** sweep stuck/unknown Sagas, overdue pending payments/refunds, and drifted records to self-heal or escalate.

Events alone miss dropped notifications; pure polling is slow and expensive. Combine both with defined **deadlines, retention, and provider query cost limits**. Monitor **oldest unresolved obligation age**, not just queue length.

### 11.5. Manual Reconciliation Needs Its Own Contract

Support staff should never get an unconditional **"Mark Success"** button. Manual workflows need:

- Role-based permissions and separation of duties for money movements.
- Display of authoritative source evidence, prior state, and remaining refundable balance.
- Business precondition validation before executing adjustments.
- Recording approver, reason, ticket/reference, and timestamp.
- Same idempotency/conditional transition guards as automated flows.
- Rollback/adjustment paths if manual intervention errs.

**Manual review is a governed state, not a graveyard for broken Sagas.**

## 12. Concurrency and Contention: Two Sagas Touching One Resource

Recovery does not happen in isolation. Concurrent Sagas compete over a **SKU**, **payment**, **order**, or **voucher**, while expired workers may wake up mid-flight.

### 12.1. Two Checkouts Competing for the Last Stock Unit

If Inventory Service executes:

~~~text
READ available = 1
Saga A: reserve 1
Saga B: reserve 1
WRITE available = 0 from both threads
~~~

both think they reserved stock, causing overselling without transactions/constraints. Use **atomic local reservations**, e.g. row locks, conditional updates, or store-appropriate primitives:

~~~sql
-- Illustrative partial atomic local update.
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
~~~

Confirm reservation only when the **updated row count** matches expectations and the reservation row persists in the **same transaction**. Guard release/confirm invariants so stock is never double-credited. This simplified SQL omits warehouses, batches, multi-SKU carts, and complex constraints.

### 12.2. Two Refund Commands Against One Capture

Suppose two processes both see a **500,000 VND** unrefunded capture:

~~~text
Saga A: refund 500,000
Saga B: refund 500,000
~~~

Without synchronization or constraints, checking refundable balance and calling the provider lets both fire. **Different idempotency keys** make the provider treat them as two separate refunds.

Payment Service must enforce **total refunded + pending-refund amounts never exceed captured amount**, using ledger transactions/constraints and locking pending refund budgets until outcomes settle or release safely.

### 12.3. Cancel and Confirm Happening Concurrently

A user clicks cancel while the Orchestrator confirms the order:

~~~text
Worker A: receives confirm order command
Worker B: receives cancel order command
~~~

If both read **status=pending** and write **confirmed** and **cancelled** unconditionally, final state depends on commit luck while side effects conflict. Enforce atomic state-machine transitions:

~~~text
PENDING -> CONFIRMING -> CONFIRMED
PENDING -> CANCELLING -> CANCELLED_COMPENSATED
CONFIRMING -> CANCELLING? only if policy permits and compensation exists
CONFIRMED -> CANCELLING? likely needs separate return/refund workflow
~~~

**Never execute forward progress and compensation concurrently for the same step without explicit arbitration.** Use version columns, compare-and-swap, per-order workflow locks, or serialized command processing depending on architecture. Locks only work when every writer honors them.

### 12.4. Worker Leases, Fencing, and "Zombie Workers"

Suppose Worker A claims a Saga and stalls in a long GC pause. Its lease expires and Worker B takes over. Worker A wakes up and sends an old capture command.

Mitigations:

- Issue a **lease/version/fencing token** per claim where storage and downstreams support it.
- Guard Saga transitions with **expected state/version** before recording outcomes.
- Give downstream calls **stable step IDs/idempotency keys** so stale workers cannot produce fresh side effects.
- Match late results against **step instance and attempt semantics**, never overwriting newer states.
- Never assume distributed locks alone protect external side effects.

A fencing token works only if **the receiver genuinely rejects stale tokens**. Where external providers lack fencing, idempotency and reconciliation remain indispensable.

### 12.5. Delayed or Out-of-Order Events

A **PaymentFailed** event can arrive after **PaymentSucceeded** due to broker redeliveries or lagging sources. Never update Sagas using "last event wins" without inspecting **event IDs, provider transaction references, authoritative sequences/`occurred_at`, and valid transitions**.

Example:

~~~text
Event A: payment.processing
Event B: payment.succeeded
Event A redelivered after B
~~~

A handler blindly setting `payment.status = event.status` regresses payment from succeeded back to processing. Enforce **monotonic state transitions** where appropriate and represent legitimate post-success reversals like refunds/chargebacks with **distinct event types/states**, never pretending the capture never happened.

## 13. Security at System Boundaries and During Compensation

Compensation executes operations even more sensitive than initial requests: **refunding money, freeing stock, cancelling shipments, revoking access**. Compensating commands require strict authentication, authorization, and auditing just like normal business actions.

### 13.1. Never Trust Caller-Declared Tenant IDs

Suppose a client sends:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token-of-org-sun>
Content-Type: application/json

{
  "order_id": "ord_901",
  "tenant_id": "org_moon"
}
~~~

Order Service **must ignore the self-declared `tenant_id`** and never run Sagas inside `org_moon`. Verify caller permissions over the target order and establish a **trusted tenant context** from auth/authz context. Propagate identity and scopes to Inventory/Payment strictly across protected boundaries.

### 13.2. Service Privileges Do Not Replace Business Checks

Payment Service may grant Checkout Orchestrator permission to call refund, yet must still check:

- The Saga genuinely links to that capture ID.
- Tenant/customer and currency match the capture.
- Remaining refundable balance suffices.
- No refund already executed for that intent.
- Reason/approval level complies with policy.
- Workflow state hasn't invalidated the operation.

Never allow an internal service holding broad credentials to **refund arbitrary capture IDs** merely because the call came from an internal network.

### 13.3. Webhooks Are Evidence Only After Verification

Verify `PaymentSucceeded` webhooks per provider profile: signatures/HMAC or supported auth, raw body/canonicalization, timestamp/replay checks, and event-to-transaction linkage. **A valid signature alone does not prove an event belongs to the right order, tenant, or amount**; cross-check all fields against the saga intent and authoritative records.

### 13.4. Secrets and PII in Saga Logs

Saga logs aid recovery yet often outlive normal request logs. Therefore:

- Store references/tokens instead of raw card data and full addresses wherever possible.
- Restrict read/write permissions on Saga stores, outboxes/inboxes, and DLQs.
- Never log `Authorization` headers, API keys, webhook secrets, CVVs, or access tokens.
- Apply retention, redaction, encryption, and auditing per data policies.
- Avoid putting saga IDs, customer IDs, or payment IDs into high-cardinality metric labels.

Documentation samples use dummy IDs/tokens. A **correlation ID** aids debugging without proving authorization; operation lookup APIs still enforce authorization on every call.

### 13.5. Manual Overrides and Separation of Duties

A "force complete" button rescues stuck Sagas yet can also conceal unrefunded money. For irreversible or high-value actions, require **proper approvals, evidence display, amount limits, and immutable audit logs**. Never allow the same person to request a refund and self-approve marking it succeeded without provider proof.

## 14. Observability: Seeing Unresolved Obligations

An API steadily returning 202 with 99.9% HTTP success could still have thousands of Sagas stuck in **REFUND_OUTCOME_UNKNOWN**. Observability must measure **transport**, **workflow state**, and **business outcome** together.

### 14.1. Useful Metrics

| Metric/SLI | Question Answered |
| --- | --- |
| **saga_started_total** | How many new workflows were accepted? |
| **saga_terminal_success_total** | How many workflows reached terminal success? |
| **saga_compensation_started_total** | How many workflows triggered compensation, and why? |
| **saga_compensation_completed_total** | How many compensations genuinely finished? |
| **saga_recovery_pending_age** | How old is the oldest unresolved obligation? |
| **saga_unknown_outcome_count** | How many steps remain uncertain whether committed? |
| **reconciliation_lag / mismatch_count** | How long/how often Saga state diverges from authoritative sources? |
| **outbox_backlog_age** | How long have committed commands/events awaited publishing? |
| **inbox_duplicate_count** | How many duplicate messages were safely suppressed? |
| **payment_refund_pending_amount** | Value of pending refund obligations by currency |
| **retry_attempts / DLQ depth** | Are retry storms or persistent errors occurring? |
| **time_to_terminal_outcome** | Total time from 202 acceptance to final outcome? |

Never sum amounts across currencies without units/conversion rules; report VND and USD separately or convert under explicit financial policies. Do not track only **queue length**; a single job stuck for 2 days in a 1-item queue is still severe.

### 14.2. Cross-System Correlation and Tracing

Illustrative logical trace:

~~~text
trace_id: trace_abc
saga_id: saga_901
intent_id: checkout-client42-901
order_id: ord_901

span A: POST /v1/checkouts accepted
span B: inventory.reserve res_901 succeeded
span C: payment.capture pay_901 outcome_unknown
span D: payment.lookup pay_901 captured
span E: shipping.create failed_definitive
span F: payment.refund refund_901 pending
span G: inventory.release res_901 succeeded
span H: reconciliation refund_901 succeeded
span I: saga cancelled_compensated
~~~

Do not promise one distributed trace survives seamlessly across multi-day workflows; link via **saga ID, operation ID, causation ID, and business references** across logs/spans/events. Propagate trace context per infrastructure standards, without treating caller-supplied `traceparent` headers as authorization proof.

### 14.3. Alert by Business Impact

Alerts should distinguish:

- **Infrastructure/transient:** worker restarted, Saga re-leased and continued.
- **Service degraded:** provider timeouts rising, completion latency breaching SLO.
- **Business obligation:** pending refunds past deadline, un-reconciled `payment_unknown`.
- **Integrity/security:** over-refunds, duplicate captures, cross-tenant access, broken order invariants.

**Integrity/security** errors may require halting releases or isolating features immediately even at low volume. Healthy pods do not erase customer money obligations.

### 14.4. SLOs Must Measure Cohort Outcomes

Example:

~~~text
Checkout completion SLI:
  Valid accepted checkouts reaching SUCCEEDED within 3 minutes
  ------------------------------------------------------------
  Total valid accepted checkouts eligible for deadline evaluation

Compensation completion SLI:
  Compensating workflows resolving obligations within 30 minutes
  --------------------------------------------------------------
  Total workflows entering COMPENSATING eligible for evaluation
~~~

These 3/30-minute thresholds are **illustrative definitions**, not universal payment SLAs. Bank refunds may require distinct milestones: provider refund accepted, provider refund settled, and bank posting time—never merge them into one vague status.

## 15. Failure Matrix: When Step X Fails, Which State Is Right?

Before building a Saga, map a **failure matrix** per step. Record what definitively committed, what stays ambiguous, and which recovery commands are allowed.

### 15.1. Checkout Example with Inventory, Payment, and Shipment

| Failure Point | Known Evidence | Must Not Conclude | Priority Action |
| --- | --- | --- | --- |
| Before Saga record creation | No ACK; may not be persisted | "Definitely didn't write" from timeout alone | Query/retry same intent key per contract |
| After Saga commit, before returning 202 | Operation durably saved | Client already knows operation ID | Retry same key, return same operation |
| Reserve definitively rejected (out of stock) | No reservation exists | Payment occurred | Halt forward path, return business outcome |
| Reserve timeout | Uncertain if reservation exists | Reserve failed so safe to make another | Query reservation by key; reconcile |
| Reserve succeeded, capture definitively declined | Reservation held; no capture | Refund obligation exists | Release reservation; complete once release verified |
| Capture timeout | Reservation held; capture unknown | Card wasn't charged | Query payment, retain unknown state |
| Capture confirmed, shipment definitively failed | Capture + reservation exist | Instant money "rollback" | Refund/void per capability; release; monitor |
| Shipment timeout after capture | Capture exists; shipment unknown | No shipment exists | Query shipment before compensating |
| Refund request returns 202 | Refund accepted, not yet settled | Customer already got money | Mark recovery pending and poll/reconcile |
| Refund response timeout | Uncertain if refund created | Safe to send new refund key | Query/retry with same refund key |
| Release reservation response lost | Uncertain if release committed | Safe to re-add stock | Query/retry idempotent release on reservation |
| Outbox published, then process crashes | Broker may hold event | Published exactly once | Consumer dedup; outbox relay resumes |
| Worker finishes, crashes before broker ACK | Side effect may have committed | Redelivered message is new work | Dedup by message/step, return same outcome |
| Worker A lease expires, B takes over | Both workers may run | Only B can cause side effects automatically | Conditional transitions + stable downstream idempotency |
| Compensation permanently rejected | Obligation remains open | Saga is `cancelled_compensated` | Manual review/reconciliation with owner |

**Crucial point:** Nowhere in this table may a **single hop's HTTP status** dictate state across unrelated systems. Outcomes depend on business-boundary evidence.

### 15.2. Invariants to Test Across Failures

Suppose:

~~~text
captured_amount_minor_units = 500000 VND
refunded_success_amount = 0..500000 VND
refunded_pending_amount = 0..500000 VND
~~~

Illustrative invariants:

- **Never refund more than valid captured funds**, even under concurrent refund requests.
- Never allow one **step intent** to capture twice due to retries.
- A reservation cannot simultaneously hold conflicting terminal states **RELEASED** and **CONSUMED** in the same state record.
- An order cannot be both **SUCCEEDED** and **CANCELLED_COMPENSATED** for the same saga version.
- If payment captured yet shipment cannot proceed, the system must preserve **a tracked recovery obligation** until resolved.
- Never report refund succeeded merely upon refund request acceptance.
- Never let events/payments/shipments from another tenant mutate the current Saga.

For multi-currency flows, verify units before adding/comparing; never add raw USD and VND integers together.

### 15.3. Distinguish "Zero Data Loss" from "Zero Intermediate States"

A Saga might show:

~~~text
Order: cancellation_pending
Inventory: released
Payment: refund_processing
Shipping: not_created
~~~

This **is not a bug** when it is a documented, monitored intermediate state with recovery deadlines. A severe bug is **dropping obligations**, lying about results, or leaving intermediate states stranded forever with no owner or recovery path.

## 16. Recoverable Orchestrator Pseudocode

The TypeScript snippet below demonstrates **control flow structure and guards**, not a standalone production program. Helpers like **store**, **inventory**, **payments**, and **shipping** require real transactions, auth, idempotency, and dedicated contracts; never copy pseudocode expecting automatic distributed consistency.

~~~typescript
type StepState =
  | "NOT_STARTED"
  | "DISPATCH_PENDING"
  | "SUCCEEDED"
  | "FAILED_DEFINITIVE"
  | "OUTCOME_UNKNOWN"
  | "COMPENSATION_PENDING"
  | "COMPENSATED";

type SagaState =
  | "RUNNING"
  | "OUTCOME_UNKNOWN"
  | "COMPENSATING"
  | "RECOVERY_PENDING"
  | "MANUAL_REVIEW"
  | "SUCCEEDED"
  | "CANCELLED_COMPENSATED";

type Saga = {
  id: string;
  tenantId: string;
  orderId: string;
  version: number;
  state: SagaState;
  reserve: StepState;
  capture: StepState;
  shipment: StepState;
  refund: StepState;
  release: StepState;
  reservationId?: string;
  paymentId?: string;
  shipmentId?: string;
};

function stepKey(sagaId: string, step: string): string {
  // Stable across retry of the SAME business step.
  return sagaId + ":" + step + ":v1";
}

interface SagaStore {
  load(sagaId: string): Promise<Saga>;
  // Transaction: guarded transition + outbox command in the same DB.
  transitionAndEnqueue(
    sagaId: string,
    expectedVersion: number,
    next: Partial<Saga>,
    command?: { type: string; idempotencyKey: string }
  ): Promise<boolean>;
}

async function requestCapture(s: Saga, db: SagaStore): Promise<void> {
  if (s.reserve !== "SUCCEEDED" || s.capture !== "NOT_STARTED") {
    return;
  }
  const accepted = await db.transitionAndEnqueue(
    s.id,
    s.version,
    { capture: "DISPATCH_PENDING", state: "RUNNING" },
    {
      type: "payment.capture",
      idempotencyKey: stepKey(s.id, "payment.capture")
    }
  );
  if (!accepted) {
    // Someone else changed the saga; reload instead of sending twice.
    return;
  }
  // An outbox relay publishes the command; no direct provider call here.
}

async function handleCaptureTimeout(sagaId: string, db: SagaStore) {
  const saga = await db.load(sagaId);
  if (saga.capture !== "DISPATCH_PENDING") return;

  await db.transitionAndEnqueue(
    saga.id,
    saga.version,
    { capture: "OUTCOME_UNKNOWN", state: "OUTCOME_UNKNOWN" },
    {
      type: "payment.reconcile",
      idempotencyKey: stepKey(saga.id, "payment.capture")
    }
  );
  // Do NOT issue a fresh capture intent with a new key.
}

async function beginCompensationAfterDefinitiveShippingFailure(
  saga: Saga,
  db: SagaStore
): Promise<void> {
  if (saga.shipment !== "FAILED_DEFINITIVE") return;
  if (saga.capture !== "SUCCEEDED") {
    // Unknown capture outcome must be resolved first.
    return;
  }

  await db.transitionAndEnqueue(
    saga.id,
    saga.version,
    { state: "COMPENSATING", refund: "COMPENSATION_PENDING" },
    {
      type: "payment.refund",
      idempotencyKey: stepKey(saga.id, "payment.refund")
    }
  );
  // Another transition schedules inventory release when appropriate.
  // Completion requires verified refund and release outcomes.
}
~~~

### 16.1. Intentional Limitations of the Pseudocode

This snippet only demonstrates **command scheduling**; it omits:

- Caller/tenant checks and authorization.
- Real claim/lease/fencing mechanics in the outbox relay.
- Payment provider responses and error semantics.
- Atomicity/deduplication at receiving services.
- Retries/backoff and reconciliation scheduling.
- Non-cancellable shipment branches.
- Multi-payment/partial-refund and multi-item inventory tracking.
- Cancel vs. confirm races.
- Auditing, retention, encryption, and manual overrides.

**A state enum and a bare UPDATE do not replace distributed workflow design.** They merely express decision boundaries.

### 16.2. Guards When Receiving Asynchronous Outcomes

Suppose Payment Service delivers a late capture outcome:

~~~typescript
type CaptureResult = {
  sagaId: string;
  stepId: string;
  idempotencyKey: string;
  paymentId: string;
  status: "CAPTURED" | "DECLINED" | "PROCESSING";
};

async function onCaptureResult(
  msg: CaptureResult,
  db: SagaStore
): Promise<void> {
  const s = await db.load(msg.sagaId);

  // Pseudocode: verify event source, tenant, payment/order references
  // and message dedup before this branch.
  if (msg.stepId !== "payment.capture") return;
  if (msg.idempotencyKey !== stepKey(s.id, "payment.capture")) return;

  if (msg.status === "PROCESSING") {
    // Still not a definitive capture.
    return;
  }

  if (msg.status === "CAPTURED") {
    // Must verify amount/currency and provider reference before state change.
    await db.transitionAndEnqueue(
      s.id,
      s.version,
      { capture: "SUCCEEDED", paymentId: msg.paymentId },
      { type: "workflow.advance", idempotencyKey: stepKey(s.id, "advance") }
    );
  } else {
    await db.transitionAndEnqueue(
      s.id,
      s.version,
      { capture: "FAILED_DEFINITIVE", state: "COMPENSATING" },
      { type: "inventory.release", idempotencyKey: stepKey(s.id, "inventory.release") }
    );
  }
}
~~~

This snippet alone cannot arbitrate every delayed event: production code must verify **current state, valid transitions, evidence source, and event version** before updating capture. If the Saga has already entered another compensation branch, updating capture and blindly emitting **workflow.advance** is unsafe. Thus **transitionAndEnqueue** must enforce state machine rules at the storage layer, not just version equality.

## 17. Failure Test Matrix at Exact Commit Boundaries

Testing a Saga cannot stop at running the happy path once and checking JSON responses. Inject **faults across critical commit windows**, verifying full workflow outcomes and **prohibited side effects**.

| Test ID | Fault Injection Point | Expected Behavior |
| --- | --- | --- |
| **SG-01** | All services succeed | Saga SUCCEEDED, accurate order state, one capture, one shipment |
| **SG-02** | Client times out before POST 202 | Retry with same intent key finds existing Saga or creates exactly one |
| **SG-03** | Saga commits then crashes before returning 202 | Intent persists; client retry receives same operation |
| **SG-04** | Order DB commits while outbox hasn't published | Relay resumes after restart; zero lost commands |
| **SG-05** | Outbox publishes then crashes before marking published | Command redelivers; consumer causes zero duplicate side effects |
| **SG-06** | Inventory out of stock, definitive rejection | No payment capture; accurate business outcome |
| **SG-07** | Reserve succeeds, payment declined | Reservation released, Saga finishes per policy |
| **SG-08** | Reserve times out after commit | Query/retry same key, never creates two reservations |
| **SG-09** | Two Sagas reserve last SKU unit | No oversell; one or both rejected per real stock |
| **SG-10** | Capture times out after provider commit | Reconcile finds prior capture; no second charge |
| **SG-11** | Payment returns 202 processing | Never auto-marks captured; awaits outcome |
| **SG-12** | Provider captured webhook arrives twice | Deduplicated, never advances Saga twice |
| **SG-13** | Stale processing webhook arrives after captured | Never regresses terminal state |
| **SG-14** | Definitive shipping failure after capture | Schedules refund + release, tracks obligation |
| **SG-15** | Shipping times out yet actually created shipment | Look up before refunding/cancelling; no duplicate shipment |
| **SG-16** | Refund times out after commit | Retry/query same key; no double refund |
| **SG-17** | Refund returns 202 pending | Saga RECOVERY_PENDING; never claims money returned |
| **SG-18** | Refund permanently rejected | MANUAL_REVIEW with owner/evidence; obligation stays open |
| **SG-19** | Release called twice | Stock does not double-increment; RELEASED state stays stable |
| **SG-20** | Reservation consumed before late release arrives | Refuses erroneous release; routes to adjustment workflow |
| **SG-21** | Consumer finishes then crashes before ACK | Safe redelivery; zero duplicated side effects |
| **SG-22** | Worker A pauses past lease, B takes over | Fencing/guards + idempotency stop duplicate side effects |
| **SG-23** | User cancels concurrently with confirm | One valid transition wins; no conflicting forward/compensation |
| **SG-24** | Service rolls back to older build mid-Saga | State/event schema compatibility holds; no dropped obligations |
| **SG-25** | Older event schema replayed | Decoders/adapters handle cleanly or trace remediation |
| **SG-26** | Payment amount/currency mismatches order | Never marks completed; triggers integrity alert and reconciliation |
| **SG-27** | Tenant A Saga attempts accessing tenant B | Denied; zero cross-tenant reads/writes/compensations |
| **SG-28** | Full orchestrator restart during compensation | Reads saga log, resumes exact step with original key |
| **SG-29** | Provider unavailable longer than idempotency retention | Stops blind retries; reconciles/escalates per contract |
| **SG-30** | DLQ redrives same event repeatedly | No duplicate side effects; never auto-closes Saga |
| **SG-31** | Outbox relay stalls for hours | Alerts on backlog age; intent persists safely without loss |
| **SG-32** | 20 concurrent Sagas wrongly refund same capture | Never exceeds captured amount; conflicts caught |
| **SG-33** | Queue consumers process same step concurrently | Conditional state transition succeeds once |
| **SG-34** | Saga enters manual review then operator retries | Authorized, audited, stable key, evidenced |
| **SG-35** | GET operation while refund pending | HTTP 200 with accurate `recovery_pending` business status |
| **SG-36** | Customer retries checkout with a fresh key | Double-intent policy/order lock blocks duplicate charge if contract requires |

### 17.1. Happy-Path Testing Is Not Enough: Verify Negatives

Every test must assert **what must not happen**:

~~~text
No two captures for one intent.
No two refunds for one compensation intent.
No releasing a CONSUMED reservation.
No order SUCCEEDED without verified payment.
No Saga CANCELLED_COMPENSATED while refund stays pending.
No event from another tenant mutating a Saga.
No obligations lost across worker restarts or DLQs.
~~~

A test observing the right **HTTP 409** while the system fired a capture beforehand still fails. Assert authoritative source state, inbox/outbox rows, side-effect counts, and post-recovery final states.

### 17.2. Test with Deterministic Barriers Rather Than Random Sleeps

Place test-only hooks at key points:

~~~text
pause_after_order_commit
pause_after_outbox_publish
pause_before_provider_response
pause_after_capture_commit
pause_before_compensation
pause_after_refund_requested
pause_before_worker_ack
pause_after_worker_lease_expiry
~~~

At each hook, the test runner deliberately **kills processes, severs networks, or injects duplicate messages**, then resumes execution and inspects outcomes. Keep hooks strictly inside controlled test environments—never exposed on public paths.

Tests relying on **`sleep 500 ms` hoping a crash lands mid-window** are flaky and hard to reproduce. Combine deterministic hooks, fake clocks, idempotent test providers, and side-effect inspection APIs.

### 17.3. Verify Eventual Consistency at the Contracted Level

When contracts allow asynchronous refunds, tests should not assert **refunded** immediately upon HTTP 202. Assert:

1. The Saga entered an observable state such as **RECOVERY_PENDING**.
2. The refund obligation, reference, and deadline persisted durably.
3. Once the provider transitions to **succeeded**, the Saga advances to its terminal outcome.
4. If the provider fails persistently, the Saga routes to manual review preserving the obligation.
5. No intermediate state is misinterpreted as completed by clients or accounting reports.

This validates **safety while waiting** and **liveness of recovery**, without demanding impossible instant consistency.

## 18. Saga Design Process: From Invariants to Operations

Before picking a workflow engine or broker, build a **business decision map**. Follow these steps:

1. **Define intent and final states:** what does the user want, when is success declared, and when must compensation run?
2. **List data-owning systems:** Order, Inventory, Payment, Shipping, CRM, Accounting. Which transaction does each own?
3. **Define invariants:** no double-charging, no overselling, no unverified completions, no over-refunding.
4. **Classify side effects:** retryable, compensable, requiring holds, irreversible, or manual-only.
5. **Order forward actions** to minimize compensation cost; place the pivot step and per-step success criteria.
6. **Design the state machine:** running, waiting, unknown, compensating, recovery_pending, terminal, and guarded transitions.
7. **Design the API contract:** 202/operation ID or synchronous semantics, errors, idempotency, timeouts/retries, and lookup permissions.
8. **Design local transactions:** Saga tables, outbox/inbox, unique constraints, reservation states, conditional updates, leases/fencing.
9. **Design per-service contracts:** keys/references, async statuses, outcome queries, cancel/refund rules, idempotency retention.
10. **Design reconciliation paths:** authoritative sources, polling vs. webhook triggers, manual review escalation.
11. **Build the failure matrix:** pre/post-commit faults, duplicates/delays/reordering, build rollbacks, crashes, timeouts.
12. **Wire observability and runbooks:** alerts for overdue pendings, reconciliation gaps, refund debts, security violations.
13. **Test in controlled environments:** inject faults at every commit window and assert prohibited side effects.
14. **Roll out carefully:** verify event/state schema compatibility with older workers; allow halting new intake while recovering existing work.

### 18.1. Minimal Per-Step Design Sheet

| Design Question | Example for Payment Capture |
| --- | --- |
| Who owns the data? | Payment Service/Provider |
| What inputs define the intent? | order ID, amount, currency, stable capture key |
| Proof of success? | Capture ID + captured state from authoritative source |
| Definitive failure? | Reliable final provider decline |
| On timeout? | OUTCOME_UNKNOWN; query by key/reference |
| Is the side effect retryable? | Same intent key only within provider retention |
| Does compensation exist? | Refund by capture ID, amount, and policy |
| When is compensation done? | Refund reaches business-defined final state |
| Can events duplicate/reorder? | Yes; dedup/transition guards |
| Who handles stuck items? | Payment reconciliation worker, then manual review |
| What does the client see? | Filtered operation status and final outcome per permissions |

**Filling this sheet per step beats drawing a simple A → B → C diagram.** It surfaces hidden gaps early—like "no outcome query API," "unclear whether refunds can cancel," or "no owner when compensation fails."

### 18.2. Contract Boundaries and Versioning Notes

Services deploy new builds while Sagas from older contracts are still in flight:

~~~text
Saga started under Payment API contract v1
Payment Service deploys new build supporting v1/v2
Saga continues using v1 provider references/keys
Inventory event schema adds an optional field
Outbox contains pre-rollout messages
~~~

Never alter event semantics or step-state interpretations **mid-flight for active Sagas** if older workers or historical records break. Version **workflow states, command/event schemas, and adapters**, and test replaying historical outbox/inbox/Saga rows. **Deployment versions** do not equal **API contract or data schema versions**.

### 18.3. Halting New Intakes Differs from Halting Recovery

During a Payment Provider outage, you may need to:

- Temporarily reject **new checkouts** or throttle intake per policy.
- Keep **GET operation status** available for clients.
- Keep **reconciliation and compensation** workers running safely within rate limits.
- Let authorized operators clear remaining obligations.

**Shutting down all workers** to "stop checkouts" strands pending refunds indefinitely. Separate **admission** controls from **recovery** pipelines.

## 19. Scenario Exercise: Money Collected Yet Shipment Unconfirmed

A retail platform has Order, Inventory, Payment, and Shipping Services. All four own separate databases, communicate over HTTP/message brokers, and **share no distributed transaction**.

Suppose:

~~~text
order_id:          ord_901
saga_id:           saga_901
tenant:            org_sun
amount:            500000 VND
inventory:         sku_101 x 2
checkout intent:   checkout-client42-901
~~~

### 19.1. Sequence of Events

| Time | Event | Authoritative Trace |
| --- | --- | --- |
| T0 | Client POSTs checkout with Idempotency-Key K | Order Service persists op_901 and Saga |
| T1 | Inventory reserve succeeds | res_901 in HELD state |
| T2 | Payment capture sent with key C1 | Provider processes pay_901 |
| T3 | Provider HTTP times out | Saga records OUTCOME_UNKNOWN |
| T4 | PaymentCaptured webhook arrives, signature verified | Provider confirms pay_901 captured 500000 VND |
| T5 | Shipping create sent with key S1 | Carrier creates shipment_901, response lost |
| T6 | Orchestrator observes Shipping timeout | Saga marks shipment OUTCOME_UNKNOWN |
| T7 | Stale worker prepares to send **new refund with key R2** | No proof shipping actually failed |
| T8 | Client retries POST checkout with **new key K'** | Risks new intent and double payment |
| T9 | Carrier lookup shows shipment_901 exists | Proof shipment did not fail |
| T10 | Stale PaymentProcessing event arrives after PaymentCaptured | Out-of-order event |

### 19.2. Analysis Questions

1. Why doesn't the timeout at T3 prove capture failed? What must happen before T4?
2. At T4, beyond a **valid webhook signature**, what must be checked before marking capture succeeded?
3. At T6, should a refund trigger immediately due to the Shipping timeout? Why or why not?
4. At T7, if the worker sends a refund with key R2 without checking old references, what problems arise?
5. At T8, how do clients retry safely when an earlier checkout POST response was lost?
6. At T9, which branch should the Saga follow if the shipment is valid and un-handed-over? What changes if the carrier confirms already delivered?
7. At T10, what must the system guard against when an older event arrives after success?
8. Which minimal identifiers and states must the Saga log retain to recover after an Orchestrator restart?
9. Design three compensating commands with **preconditions, idempotency keys, and terminal criteria**.
10. While an issued refund remains pending, which status must `GET operation` return to clients?
11. Identify at least two places where **local transaction + outbox** helps and two where **outbox is insufficient**.
12. Build a test suite of at least ten cases covering duplicate events, pre/post-publish crashes, two-worker races, cross-tenant requests, and unresolvable refunds.

### 19.3. Reference Solution Guide

**Q1:** Provider may have committed `pay_901` before losing the response; keep `OUTCOME_UNKNOWN`, query by stable payment reference/key, and/or wait for verified events. Never issue a new capture key over a network timeout.

**Q2:** Beyond webhook proof, verify **provider transaction ID, saga/order reference, tenant, amount/currency, event ID, schema version, and current state**. A valid signature does not automatically prove an event belongs to the right order.

**Q3:** No. A Shipping timeout does not prove no shipment was created. Query by shipment intent/reference; if created, continue the forward workflow or run shipment cancellation if other reasons dictate. Refunding before checking risks both refunding money and shipping goods.

**Q4:** Key R2 looks like a distinct refund intent to the provider. Create a **stable-keyed compensation intent** only once compensation is justified, and retry using that same key; Payment Service must guard total refundable amount.

**Q5:** Clients reuse **K** with identical payload per contract, or look up the operation via known references. If a new key is treated as a new intent, business uniqueness/order locks must prevent double checkout when concurrent checkouts on one order are disallowed.

**Q6:** If `shipment_901` is valid, the Orchestrator can continue confirming the order per rules rather than compensating over a timeout. If already delivered, **label cancellation** is no longer sufficient rollback; use post-delivery return/reconciliation/adjustment workflows.

**Q7:** Stale `PaymentProcessing` must never revert **CAPTURED** back to **PROCESSING**. Enforce event identity, source reference, valid state transitions, and authoritative sequence/source rules per contract.

**Q8:** Minimum: saga ID, tenant/actor context, order ID, intent key, step IDs, version/state, provider references, retry attempts, outbox/inbox linkage, compensation obligations, and timestamps.

**Q9:** Examples: **release inventory** while reservation is HELD; **void authorization** before capture; **refund capture** after capture. Each needs a stable key, state preconditions, and terminal verification; if preconditions fail, switch branches.

**Q10:** **RECOVERY_PENDING/refund_processing**; never report `CANCELLED_COMPENSATED` until the refund truly satisfies defined completion criteria.

**Q11:** Outbox helps when persisting a saga transition alongside a capture/refund command, or when Inventory commits a reservation and emits **InventoryReserved**. Outbox **cannot guarantee atomic commits with external Payment Providers or Carriers**, nor stop duplicate side effects if consumers lack idempotency.

**Q12:** Pick cases like SG-03/04/05/08/10/12/13/15/16/18/21/22/27/28/32 from the matrix; assert final states, monetary amounts, inventory, shipments, and permission boundaries.

### 19.4. Grading Criteria

A strong answer goes beyond "use a Saga" and must:

- Explicitly define **committed steps**, **unknown-outcome steps**, and **outstanding obligations**.
- Never infer business failure from timeouts or completion from HTTP 202.
- Maintain **stable idempotency keys** at every side-effect boundary.
- Never equate refund/void/release with atomic rollback.
- Give each compensation preconditions, terminal conditions, and failure handling.
- Preserve exact amounts, currencies, tenants, and capture/shipment references.
- Use Saga logs and outbox/inbox records sufficient for crash recovery.
- Guard against concurrency, duplicate/delayed events, and worker leases.
- Provide a status API so clients never guess checkout completion.
- Establish reconciliation and operational accountability for unrecoverable workflows.

## 20. Pre-Implementation Checklist for Multi-System Workflows

### 20.1. Contracts and State Models

- [ ] Data and transaction ownership per service are defined.
- [ ] Checkout contract defines **what constitutes final success**.
- [ ] 2xx/202 is never treated as proof every service finished.
- [ ] Appropriate **pending, unknown, compensating, recovery_pending, and terminal** states exist.
- [ ] Valid transitions are modeled via a guarded state machine.
- [ ] Clients have an operation/status endpoint or durable outcome lookup.
- [ ] Idempotency scopes/TTLs and key-mismatch behaviors are published.
- [ ] API, event, and state schema versions are managed across rollouts.

### 20.2. Compensation and Data Safety

- [ ] Every forward step has **commit proof** and references.
- [ ] Every compensation has **preconditions**, a stable key, side effects, and completion criteria.
- [ ] Irreversible steps vs. refund/return/manual-review steps are identified.
- [ ] Never over-refund captures or double-release inventory.
- [ ] Confirm and cancel cannot run concurrently violating the state machine.
- [ ] Timeouts are never assumed uncommitted.
- [ ] Worker restarts neither drop intents nor duplicate side effects.
- [ ] Local transactions, conditional updates, outboxes/inboxes, and dedup apply where needed.
- [ ] Query/reconciliation paths cover missing, late, or out-of-order events.
- [ ] DLQs have owners and never automatically close obligations as resolved.

### 20.3. Operations and Security

- [ ] Internal commands enforce narrow service authentication and authorization.
- [ ] Tenant, order, payment, and reservation references are cross-verified.
- [ ] Webhooks verify source, replay protection, and event deduplication per contract.
- [ ] Saga logs, outboxes/inboxes, and DLQs enforce retention, access control, and redaction.
- [ ] Retry budgets, backoff/jitter, and circuit breakers have clear owners.
- [ ] Alerts exist for **unknown outcomes, overdue pending refunds, outbox lag, and reconciliation mismatches**.
- [ ] Manual review runbooks exist with appropriate auditing/approvals.
- [ ] Tests inject faults across every commit/publish/ACK window and racing workers.
- [ ] Code rollouts/rollbacks never break older workers reading active Sagas/events.
- [ ] Incidents are never closed solely because API pods are ready while financial obligations remain unreconciled.

## 21. Summary: Design Recovery Paths, Never Promise Non-Existent Rollbacks

Without shared cross-system transactions, what you build is not a magical "undo" command, but **a workflow with explicit states, verifiable evidence, and clear recovery obligations**.

| Key Takeaway | Design Implication |
| --- | --- |
| **Local transactions lack global scope** | Order DB commit does not imply Payment or Shipping committed |
| **Compensation is a new business action** | Refunds/returns/voids can lag, fail, or reverse incompletely |
| **Sagas coordinate local steps** | Require state machines, durable logs, coordinators or event choreography |
| **Timeouts do not reveal commit outcomes** | Query/reconcile or retry same stable key; never start a fresh intent |
| **Outbox bridges DB write and publish** | Still need inboxes, dedup, and consumer/provider idempotency |
| **Compensation needs recovery for its own failures** | Track `RECOVERY_PENDING`, manual review, and open obligations |
| **Reservations/TCC reduce risk** | Must handle TTLs, confirm/cancel races, and real commit points |
| **Multiple workers run concurrently** | Conditional state transitions, fencing, and business constraints |
| **HTTP 202 is not a final outcome** | Clients need operation IDs/statuses, deadlines, and error contracts |
| **Observability must measure business outcomes** | Monitor pending age, reconciliation, completed outcomes, and side effects |

Self-check questions before declaring a workflow **completed**:

1. **Was the work accepted** and do all mandatory steps have authoritative outcomes?
2. If the forward path failed, have **all mandatory compensating obligations** been verified closed, or are any still pending/unknown?
3. Did retries, races, or replays cause any **duplicate captures, refunds, reservations, or shipments**?
4. Do permissions, tenants, and references match across every participating system?
5. Is there sufficient proof/audit for **future reconciliation** and dispute resolution?
6. Was the client informed of the **true state**, without confusing accepted with succeeded or compensation pending with cancelled?

**Core principle:** In cross-system APIs, **safety** means never producing improper side effects or dropping obligations; **recoverability** means resuming or compensating cleanly from any crash or timeout; **transparency** means users and operators know which states are verified and which remain uncertain. Designing all three yields a trustworthy integration contract without a shared transaction.
