# Considering Atomic Scope for Single Requests and Multi-Resource Operations

An API accepting requests to **create an order**, **reserve stock**, **deduct loyalty points**, and **collect payment** can look like a single action: the user clicks “Place Order” once, the client sends one HTTP request, and the server returns one response. Yet the underlying mutations may span multiple tables, multiple databases, or multiple independent services. If the system creates the order yet payment fails, do all changes automatically revert to their initial state?

**No. One HTTP request is not automatically an atomic transaction.** Atomicity is a guarantee that a group of changes either all happen or none happen, and that guarantee is meaningful only when its **boundary** and **enforcement mechanism** are specified. This lesson belongs to the **Idempotency, Concurrency, and Consistency** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. The goal is designing APIs as contracts between systems: selecting sensible atomic boundaries, expressing success/failure outcomes clearly, handling concurrency and retries, and avoiding promises beyond what the architecture can uphold.

## 1. What Is Atomicity?

**Atomicity** in transactions means a group of mutations within the same boundary executes **all-or-nothing**. For example, a database transaction transferring funds between two accounts must record both the debit and the credit within that supported transaction; it must never persist only half and call it complete.

The pivotal question is: **What is included in “all” here?**

| Boundary under consideration | What can be promised? | What is not automatically promised |
| --- | --- | --- |
| **Single SQL statement** | Statement atomicity per DB mechanics | Other statements in the request committing together |
| **Single-database transaction** | Changes inside that transaction commit or roll back together | HTTP calls to external services or emails rolling back too |
| **Single HTTP request** | Server returns one protocol outcome for the call | All side effects across multiple systems acting as one transaction |
| **Multi-item batch** | Depends on contract: whole batch or independent items | Batch being atomic by default |
| **Multi-service workflow** | Can complete step-by-step and compensate on errors | Every service and side effect rolling back instantaneously together |
| **Asynchronous operation** | Contract publishes state and final outcome | HTTP 202 meaning the task succeeded |

### 1.1. Distinguishing Atomicity, Consistency, Isolation, and Durability

In relational databases, **ACID** describes transaction properties:

- **Atomicity:** a group of changes commits or rolls back at one boundary.
- **Consistency:** data invariants and constraints hold per enforced rules.
- **Isolation:** concurrent transactions observe and affect each other according to the chosen isolation level; not every level prevents every anomaly.
- **Durability:** committed changes persist per storage guarantees.

**An atomic transaction does not automatically make all business conditions valid.** For instance, a single transaction can still create an order with a wrong price if the application omits checking authoritative pricing tables. Conversely, a workflow can be business-consistent at completion without being atomic across services.

### 1.2. Atomic Does Not Mean Idempotent

An **idempotent** request has the same intended effect when sent multiple times as when sent once, per operation semantics. **Atomic** concerns whether the parts of **one single execution** commit together.

Example:

| Scenario | Atomic? | Idempotent? |
| --- | --- | --- |
| Transaction creating two rows committed together | Yes, within DB | Not necessarily: repeating POST can create two more rows |
| PUT setting a config value to a fixed constant | Possibly, if single-step write | Typically has idempotent semantics when properly implemented |
| Workflow reserving stock then charging an external service | Not atomic across services by default | Can use idempotency keys to guard against duplicate execution |
| Batch updating independent items individually | Not all-or-nothing | Individual items can still be designed idempotently |

To keep operations reliable under timeouts or client retries, many systems need **local atomic boundaries, idempotency policies, and recovery mechanisms together**.

## 2. One Request Can Mutate Multiple Resources

Consider an ordering flow across resources:

| Resource | Owning unit | Intended mutation |
| --- | --- | --- |
| **Order** | Order Service | Create order, pending state |
| **Inventory reservation** | Inventory Service | Reserve item quantities |
| **Payment** | Payment Service or external provider | Capture/record payment |
| **Loyalty balance** | Loyalty Service | Deduct or credit points |
| **Notification** | Email/SMS provider | Send confirmation notification |

Client sends:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: checkout-client42-req001
Content-Type: application/json

{
  "cart_id": "cart_901",
  "payment_method_id": "pm_7",
  "use_points": 100
}
~~~

**This is a contract illustration only.** Real APIs must verify identity/tenant, payment authorization, price sources, point-redemption rights, security rules, and idempotency-key lifetimes; never take sensitive values like final totals solely from the client.

~~~mermaid
flowchart TD
    C[Client: POST /checkouts] --> O[Order Service]
    O --> D[(Order Database)]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> L[Loyalty Service]
    O --> N[Notification Provider]
    I --> ID[(Inventory Database)]
    P --> PD[(Payment Data / Provider)]
    L --> LD[(Loyalty Database)]
~~~

Suppose the Order Database supports transactions. That transaction can atomically **create the order and record a pending state** within the same DB. Yet the Order Service cannot automatically roll back a charge confirmed by an external payment provider, nor “unsend” a dispatched email through a database rollback.

### 2.1. State Transaction Boundaries Explicitly

Instead of vaguely claiming **“POST /checkouts is atomic”**, publish explicitly:

> For an accepted request, the API atomically persists the checkout record and orchestration state in the Order Database; stock reservation and payment are handled by a separate workflow with published states and recovery.

Or, when all edits live in one database:

> For **POST /v1/orders/{id}/items**, adding multiple line items and updating the order total commit in one transaction. If any line item is invalid, no line items from the request are written.

Those two contracts serve two different models. **Never use the same word “success” for both accepting a job and completing business fulfillment.**

## 3. When Resources Reside in the Same Database

This is usually the best boundary for **all-or-nothing**. Example: creating an invoice and its line items in one database with foreign keys and constraints.

~~~sql
BEGIN;

INSERT INTO invoices (id, tenant_id, status, total_amount)
VALUES (:invoice_id, :tenant_id, 'draft', :total_amount);

INSERT INTO invoice_lines
  (invoice_id, tenant_id, line_no, product_id, quantity, unit_price)
VALUES
  (:invoice_id, :tenant_id, 1, :product_a, 2, :price_a),
  (:invoice_id, :tenant_id, 2, :product_b, 1, :price_b);

-- COMMIT only after all checks and writes succeed.
COMMIT;
~~~

Illustrative SQL: **tenant permissions, monetary values, relational constraints, and total calculations** must be enforced properly before or within the transaction. If an INSERT fails, application code must ensure the transaction **ROLLBACK**s; never commit after an error as though everything were valid. Error-handling syntax varies across DBMSs and drivers.

### 3.1. Pre- and Post-Transaction Invariants

An add-line-items API may need to protect:

1. All lines belong to the same **tenant** and same invoice.
2. Product IDs exist and are sellable within allowed scope.
3. Quantities are positive integers within bounds.
4. Totals are computed from lines and authoritative pricing policies, not raw client figures.
5. When the entire request is rejected, **no new lines** exist and the total stays unchanged.
6. Statuses or versions used in update preconditions have not been altered by another request.

If such rules sit outside native DB constraints, the application must enforce them **within suitable concurrency boundaries**. Reading stock and updating it across separate requests/transactions allows both to see “enough stock.”

### 3.2. Atomicity Alone Does Not Solve Race Conditions

Suppose inventory holds **5 units**. Two concurrent requests each want **4 units**:

~~~text
T1 reads available = 5
T2 reads available = 5
T1 writes available = 1
T2 also writes available = 1
Outcome: two orders promised 4 units each, while stock only had 5
~~~

Each request runs in its own transaction, yet read-check-write still breaks without proper concurrency control. One solution for DBs supporting conditional updates:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :authorized_tenant_id
  AND sku = :sku
  AND available >= :quantity;
~~~

Treat reservation as successful only when **exactly one row updated**; otherwise report insufficient stock or unsatisfied condition. DBMSs differ in locking and isolation semantics; test on your target engine. When reserving multiple SKUs together, use **transactions and consistent lock ordering** to avoid reserving one SKU without the other.

### 3.3. Conditional Updates and Versions

When users edit an order based on an earlier read, use optimistic concurrency:

~~~sql
UPDATE orders
SET shipping_note = :note,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND version = :expected_version
  AND status = 'draft';
~~~

If affected rows equals **0**, respond per allowable disclosure rules: resource missing in tenant, version changed, or status forbids edits. Contracts can use **409 Conflict** for application conflicts.

With HTTP **If-Match** and ETags, remember **preconditions evaluate on the exact target resource of the HTTP request**. For example, GET `/v1/orders/ord_901` returns an ETag and PATCH to **that same URI `/v1/orders/ord_901`** sends If-Match; if unsatisfied, **412 Precondition Failed** fits. Do not assume an order URI's ETag automatically makes HTTP check preconditions on a different **/confirm** action URI. If an action API needs versioning, publish **expected_version** in the body or another explicitly defined precondition.

## 4. All-or-Nothing vs. Partial Success

When a request carries **multiple items**, the server has two key contract choices:

| Policy | Meaning | Best when |
| --- | --- | --- |
| **All-or-nothing** | If one item fails, zero items within the boundary are written | Cross-item invariants, tight reconciliation, data within a supporting transaction |
| **Partial success** | Items succeed/fail independently and API returns per-item outcomes | Large data imports, loosely coupled items, maximizing throughput |

Example importing three products:

~~~json
{
  "items": [
    {"client_ref": "A", "sku": "SKU-1", "quantity": 2},
    {"client_ref": "B", "sku": "SKU-2", "quantity": -3},
    {"client_ref": "C", "sku": "SKU-3", "quantity": 1}
  ]
}
~~~

Because item B has an invalid quantity, two contracts exist:

**Option A — Reject the whole batch:**

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/batch-validation",
  "title": "Batch validation failed",
  "status": 422,
  "invalid_items": [
    {"client_ref": "B", "code": "QUANTITY_MUST_BE_POSITIVE"}
  ]
}
~~~

The contract states **none of A, B, or C are persisted**. Pre-write validation lowers failure rates yet does not replace transactions, because data state can change between validation and commit.

**Option B — Process item-by-item:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"client_ref": "A", "outcome": "created", "id": "item_101"},
    {"client_ref": "B", "outcome": "rejected", "code": "QUANTITY_MUST_BE_POSITIVE"},
    {"client_ref": "C", "outcome": "created", "id": "item_103"}
  ],
  "summary": {
    "created": 2,
    "rejected": 1
  }
}
~~~

Here **HTTP 200** means the endpoint **successfully processed the batch request and produced a report**, not that every item succeeded. Clients must inspect **results**. Alternative status codes or envelopes can be used if clearly documented. **207 Multi-Status** originates from WebDAV, not a mandatory convention for REST batches; if used outside WebDAV, specify exact semantics so clients understand.

**Never return HTTP 500** just because one item failed business validation; nor return HTTP 200 without per-item status, tricking callers into thinking the whole batch succeeded. Bind HTTP status cleanly to **envelope-level request outcome**, and item results to **element level**.

### 4.1. Why Avoid Huge All-or-Nothing Batches?

A transaction spanning hundreds of thousands of rows can:

- Hold locks for long durations, blocking other requests.
- Inflate latency, transaction logs, and timeout risks.
- Raise deadlock and concurrency-conflict odds.
- Force massive rollbacks when a row near the end fails.
- Struggle to coordinate with external service side effects.

Often it is better to split into **smaller batches with partial outcomes** or checkpointed async jobs. Balance business invariants, performance, retryability, and tolerance for partial success.

### 4.2. Partial Success Still Needs Clear Atomic Boundaries

For batches with independent elements, you might publish:

> Each item is applied atomically within that item's own transaction scope. One item failing does not roll back previously succeeded items. The response reports outcomes per `client_ref`, and clients may retry failed items individually under the idempotency policy.

If two items in one batch touch the same resource, “independent” processing can conflict by execution order. Contracts must specify **ordering**, **parallelism**, and **conflict rules**; never let clients assume sequential JSON order unless promised.

## 5. When Operations Span Multiple Databases or Services

Suppose Checkout Service calls Inventory Service and Payment Service; each owns its own DB, latency profile, and retry policy. An Order DB transaction **does not automatically span** the other DBs. A request may mutate state in order:

~~~text
1. Create checkout in Order Database           -> succeeded
2. Reserve stock in Inventory Database         -> succeeded
3. Send charge command to Payment Provider     -> timeout
4. Send customer confirmation                  -> not yet executed
~~~

If step 3 misses a response, the system **cannot tell from timeout alone** whether the provider charged. Rolling back Order Database reverts only changes **inside that DB's transaction**; it does not revert external stock holds or bank charges.

### 5.1. Strategy Comparison

| Strategy | Principle | Advantages | Costs and limits |
| --- | --- | --- | --- |
| **Single local DB transaction** | Execute all-or-nothing changes within one DB boundary | Easy invariants and rollbacks | Does not cover external systems |
| **Saga / stateful workflow** | Multiple local commits; failures trigger compensating actions and recovery | Fits multiple independent services | Intermediate states exist; compensation can fail |
| **Transactional outbox** | Write business change and outbound message in same DB transaction | Eliminates DB commit forgetting event publish | Consumers still handle duplicate and out-of-order messages |
| **Distributed transaction / 2PC** | Coordinate commit across protocol-supporting participants | Can give distributed atomicity in managed scopes | Complexity, lock waits, coordinator failures, participant support |
| **Async job + status** | Accept request, then execute, monitor, and reconcile steps | Avoids holding HTTP requests and long locks | Clients poll outcomes, accept eventual completion |

No single strategy fits every domain. One larger DB often enforces multi-table atomicity better than fragmented services; conversely, forcing external APIs into one transaction is usually impossible. **Service boundaries should align with invariants requiring protection**, not merely code layout.

### 5.2. Why Not Hold a DB Transaction Open Across Outbound HTTP Calls?

A common flawed pattern:

~~~text
BEGIN transaction on Order Database
UPDATE order status = pending_payment
POST payment-provider /charge     # waits seconds or times out
UPDATE order status = paid
COMMIT
~~~

While waiting on the payment provider, the transaction holds DB locks and connections; network hiccups stretch durations unpredictably. If the provider charged yet the local transaction rolls back, **the two systems diverge**. Never wrap a DB transaction around an HTTP call pretending an external service joins that transaction.

Instead, design a **state machine** using short local transactions, queryable transaction IDs, idempotency, and compensation or reconciliation.

## 6. Transactional Outbox: Bridging DB Commits and Event Emission

A classic multi-resource bug:

~~~text
UPDATE orders SET status = 'confirmed' ...;  # DB commits
publish event OrderConfirmed ...;            # message broker fails
~~~

Result: the order is confirmed in the DB, yet other services never hear about it. Reversing order is equally dangerous: the broker gets the event first, then the DB rolls back, leaving consumers acting on state that never existed.

**Transactional outbox** records the business mutation and the intended outbound message **inside the same local DB transaction**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'draft';

-- Application MUST verify UPDATE affected exactly one row.
-- Insert outbox event only when the business mutation succeeded.
INSERT INTO outbox_events
  (event_id, aggregate_id, tenant_id, event_type, payload, created_at)
VALUES
  (:event_id, :order_id, :authorized_tenant_id,
   'OrderConfirmed', :event_payload, CURRENT_TIMESTAMP);

COMMIT;
~~~

This SQL is a **conceptual sketch**, not a full transaction with row-count validation: applications must roll back if UPDATE didn't match, never emitting outbox events for confirmations that didn't happen. Column names, payload storage, and locking vary by system.

A separate worker reads the outbox and publishes to the broker. If it publishes and crashes **before marking sent**, the message will publish again. Hence:

- Outbox prevents **dropping event-emission intent across split commit/publish**, under proper operational assumptions.
- It **does not guarantee exactly-once delivery** to consumers.
- Every event needs a stable **`event_id`**; consumers use **inboxes/dedup** or conditional updates to avoid applying side effects twice.
- For ordering-sensitive flows, design **aggregate versions, partition keys, or ordering mechanisms**.
- Never purge outbox records before delivery and monitoring confirm recoverable state.

### 6.1. At Which Boundary Is Atomicity Guaranteed?

Here **order status and the outbox row** commit together in the Order Database. Yet **broker delivery** happens post-commit. Consumers may update seconds later and may observe duplicates. This is an **eventual consistency** contract across services, not a single system-wide atomic transaction.

## 7. Sagas: Multi-Step Workflows and Compensation

A **Saga** models a sequence of local transactions. After each succeeds, the workflow advances. If a later step fails, **compensating actions** attempt to return the system to an acceptable business state.

Example:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> StockReserved: Stock reservation succeeded
    Requested --> Rejected: Insufficient stock
    StockReserved --> PaymentPending: Send payment request
    PaymentPending --> Completed: Payment confirmed
    PaymentPending --> PaymentUnknown: Timeout / outcome unclear
    PaymentPending --> ReleasingStock: Payment definitively failed
    PaymentUnknown --> Completed: Reconcile: paid
    PaymentUnknown --> ReleasingStock: Reconcile: unpaid
    ReleasingStock --> Cancelled: Stock release succeeded
    ReleasingStock --> RecoveryRequired: Compensation needs retry/intervention
~~~

Key insight: **compensation is not a physical rollback of an earlier transaction**. Once an email is sent, a parcel shipped, or a partner charged, “undoing” is a **new business event** (sending a correction email, creating a refund, requesting shipment recall) that takes time and can itself fail.

### 7.1. Meaningful Intermediate States Are Essential

An unpaid checkout must not report completion merely because a record exists. States may include:

| State | Published meaning | Appropriate action |
| --- | --- | --- |
| **requested** | Checkout intent received | Wait or query status |
| **stock_reserved** | Stock held in inventory scope | Not yet paid |
| **payment_pending** | Payment command sent or queued | Do not blindly issue a new payment |
| **payment_unknown** | Payment outcome uncertain after timeout | Query provider / reconcile; avoid blind retries |
| **completed** | Completion conditions confirmed | Safe to display successful order |
| **compensating** | Undoing in business terms | Not yet fully canceled |
| **cancelled** | Committed cancellation steps done | Return final contractual status |
| **recovery_required** | Automated recovery exhausted limits | Escalate to controlled incident handling |

Endpoints need not expose every internal state. However, states affecting caller decisions (like **do not resend payment**, or **outcome needs verification**) must be clearly surfaced.

### 7.2. Orchestration vs. Choreography

Two common saga styles:

- **Orchestration:** a coordinator holds workflow state and commands next steps. Centralizes decisions and status tracking, though the coordinator must be durable and recoverable.
- **Choreography:** services react to each other's events per contract. Reduces central coordination, yet global flow becomes harder to observe and sensitive to event versioning/ordering.

Never pick by buzzword alone. Answer who owns **timeouts**, **compensation**, **idempotency**, **completion criteria**, and **dead-consumer handling**. A workflow with no clear end-to-end owner struggles to stay consistent on failures.

### 7.3. Compensating Actions Also Need Idempotency

For instance, **release-reservation** may be retried by a worker. If every attempt increments inventory without checking reservation ID and status, a second compensation falsely inflates stock.

Good design gives each reservation a **stable ID** and its own state machine; releasing transitions the reservation from **active** to **released** once via atomic preconditions, adjusting stock in the same local transaction. Once released, duplicate release commands never add stock again.

## 8. Should You Use Distributed Transactions and Two-Phase Commit?

Some databases and middleware support **two-phase commit (2PC)** to coordinate transactions across compatible participants. Briefly:

1. **Prepare:** each participant verifies commit readiness and holds required locks/state.
2. **Commit/abort:** the coordinator decides globally and participants finalize per protocol.

When supported and properly deployed in a well-defined scope, 2PC offers distributed atomicity. Yet not all services or HTTP APIs can participate, and coordinator or network outages leave participants blocked awaiting decisions, tying up resources and complicating operations.

**You cannot simply drop an external payment HTTP POST into 2PC** if the provider lacks the transaction protocol. Nor should you claim “microservices can never use 2PC”: feasibility depends on participants, infrastructure, and system goals.

### 8.1. Boundary Selection Criteria

| Question | If “yes” |
| --- | --- |
| Changes sit in one DB needing strong constraints? | Prefer local transactions where feasible |
| Participants genuinely support distributed commit? | Evaluate 2PC against cost, availability, and recovery |
| External payment/email/services cannot roll back? | Use stateful workflows, idempotency, compensation, or reconciliation |
| Final outcome takes seconds/minutes? | Design async tasks and status resources |
| Batch items are large and independent? | Consider partial success, chunking, and checkpoints |
| Mid-workflow failure is unacceptable to domain? | Redesign data ownership boundaries or processes; don't just add retries |

**Favor simplicity at the boundary that actually needs protection.** Avoid turning everything into a distributed transaction just to make “one request look atomic” when business really needs clear status and non-duplicate side effects.

## 9. Publishing HTTP Contracts Matching Execution Boundaries

HTTP statuses describe protocol-level request outcomes. They **do not imply all backing services committed together**. APIs must specify **when responses are sent** and **what is complete at that moment**.

| Case | Common response approach | What clients may conclude |
| --- | --- | --- |
| Resource creation committed successfully | **201 Created**, Location if applicable | Resource exists per endpoint contract |
| Valid request accepted for later work | **202 Accepted** and status tracking path | Server accepted it; final business outcome **not yet guaranteed** |
| Synchronous operation finished | **200 OK** or **204 No Content** per design | Promised work done; not automatically effects outside boundary |
| Validation failed before writing | **400** or **422** per policy | Rejected; side-effect guarantee depends on atomic contract |
| State or application-version conflict | **409 Conflict** where appropriate | Re-read state or revise operation |
| HTTP If-Match unsatisfied at target URI | **412 Precondition Failed** | Conditional edit did not execute |
| Unable to process due to dependency outage | **503 Service Unavailable** or defined error | Never infer whole-system rollback from 5xx alone |
| Partial batch | **200** with per-item results, or clear alternative | Must inspect every item status; never assume all succeeded |

These are **design suggestions**, not rigid mappings for every domain. Specifically, **202 only signals acceptance for processing**, not payment success. **504 Gateway Timeout** or client timeouts likewise do not imply rollback: a downstream service may have committed before failing to return a response.

### 9.1. Example Async API Publishing Boundaries

Client sends:

~~~http
POST /v1/checkouts HTTP/1.1
Idempotency-Key: client-42-checkout-901
Content-Type: application/json

{
  "cart_id": "cart_901",
  "payment_method_id": "pm_7"
}
~~~

Server **durably records work within the defined boundary**, then returns:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "processing",
  "links": {
    "self": "/v1/operations/op_901"
  }
}
~~~

Client polls:

~~~http
GET /v1/operations/op_901 HTTP/1.1
Accept: application/json
~~~

Upon completion:

~~~json
{
  "operation_id": "op_901",
  "status": "succeeded",
  "result": {
    "checkout_id": "chk_901",
    "order_id": "ord_901",
    "payment_id": "pay_901"
  },
  "completed_at": "2026-11-27T08:04:00Z"
}
~~~

A terminal failure outcome might be:

~~~json
{
  "operation_id": "op_901",
  "status": "failed",
  "error": {
    "code": "PAYMENT_DECLINED",
    "message": "Payment was declined."
  },
  "compensation": {
    "status": "completed"
  }
}
~~~

**This is a custom schema for the example API**, not a mandatory async standard. Operations may pass through **compensating**, **recovery_required**, or **pending_confirmation** before finishing; contracts must list values and explain how clients handle new or unrecognized statuses.

### 9.2. How Durable Must “Accepted” Be?

If an API returns 202 right after pushing to an **in-memory-only queue**, and a node crash drops the job, **Accepted** sets misleading expectations. Contracts should clarify where operations persist, whether they remain queryable across restarts, status retention, recovery on broker errors, and completion guarantees after the HTTP call closes.

You needn't expose DB internals, yet **observable reliability** must be clear: will a returned operation ID remain queryable? If rejected downstream, what status does the client see and who retries?

### 9.3. Timeout Does Not Mean Uncommitted

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Database
    C->>API: POST create operation, Idempotency-Key K
    API->>DB: COMMIT changes and operation K
    DB-->>API: Commit succeeded
    Note over API,C: Connection drops before response reaches client
    C--xAPI: Timeout or disconnect
    C->>API: Retry same K per contract
    API->>DB: Look up K and recorded state
    DB-->>API: Operation already exists
    API-->>C: Return result or status of the same operation
~~~

For **POST creating a payment**, the second request **must never automatically create a second payment**. Idempotency keys and durable states let clients resend the same intent without repeating side effects within contractual scope and TTL.

## 10. Designing Idempotency Alongside Atomicity

If an endpoint is retryable, an **idempotency record** may key by:

~~~text
(authenticated_client_id, tenant_id, operation_name, idempotency_key)
~~~

The record also stores a **fingerprint of business parameters**, **operation ID**, **processing state**, and **recorded outcome**. Define fingerprints to ignore irrelevant headers while catching reuse of the same key for a different intent.

A minimal model:

~~~json
{
  "idempotency_key": "client-42-checkout-901",
  "client_id": "client_42",
  "tenant_id": "org_sun",
  "operation": "checkout.create",
  "request_fingerprint": "sha256-placeholder",
  "operation_id": "op_901",
  "state": "processing"
}
~~~

**sha256-placeholder** only illustrates a fingerprint, not a real hash. For sensitive or low-entropy data, never assume plain hashes are safe to expose publicly; protect records with proper authorization.

Contracts must specify:

- One key represents **one business intent** and stays identical across retries of that intent.
- **Same key, same payload** returns the prior operation's status/result rather than creating new side effects.
- **Same key, different payload** is rejected clearly, e.g., 409 per API convention.
- **Processing keys** have clear behavior (return operation ID or in-progress error), never launching a parallel copy.
- Record retention window and post-expiry behavior; financial operations often need durable business constraints outliving API TTLs.
- Client, tenant, and operation belong to the identity scope; two tenants using the same key must never see each other's outcomes.

### 10.1. Claiming Operations Must Be Atomic

Two same-key requests can hit two nodes simultaneously. Never do:

~~~text
if not found(idempotency_key):
    create_payment()
    save(idempotency_key)
~~~

Both nodes can read “not found” before creating payments. Use a **unique constraint** or atomic conditional write on the idempotency record before executing. Yet **writing the idempotency record before side effects** opens a crash gap between steps; design processing states and recovery workflows, or commit in the same local transaction where possible.

Carrying an idempotency key **does not automatically ensure an external provider's side effect executes once**. When calling a payment provider, pass the provider's own supported ID or idempotency key and implement status lookup/reconciliation; never spawn a fresh charge on timeout without checking outcome.

### 10.2. Retry Behavior by Task Type

| Task type | Retry guidance on timeout | Conditions |
| --- | --- | --- |
| Pure-read GET | Usually safe for bounded retries | Server/client tolerate load, timeouts/backoff apply |
| PATCH with If-Match | Re-read, decide atop new ETag/version | Never drop preconditions or overwrite newer state |
| Order-creating POST | Retry with same Idempotency-Key if API supports | Record and duplicate rules clearly scoped |
| Payment-charging POST | Look up payment ID and use provider deduplication | Prevent double charging |
| Partial batch | Retry only failed items by dedicated ID/key | Do not recreate already-succeeded items |
| Compensating saga | Never launch another checkout | Monitor workflow state and compensation policy |

Not every 5xx is safe to retry; errors may persist due to bad data, config, or partner outages. Enforce max retries, exponential backoff, jitter, deadlines, and terminal failure reporting.

## 11. Concurrency and Consistency When Multiple Related Resources Interact

A single request may mutate multiple resources **even inside one database**, yet under concurrency cross-resource invariants can still break if transaction isolation or locking is inadequate.

### 11.1. Example Transferring Points Between Two Wallets

Suppose loyalty wallets A and B share one database. Transferring 100 points requires:

1. Resolving both wallets within the authorized tenant scope.
2. Ensuring wallet A holds enough points.
3. Debiting A and crediting B **in the same transaction**.
4. Recording a ledger/transaction ID for traceability and duplicate prevention.

If two requests simultaneously deduct from A, unguarded read-then-write causes negative balances or lost updates. Use **conditional updates or proper locking**, maintain consistent lock ordering to minimize deadlocks, and inspect affected rows. If cross-tenant or cross-organization transfers are permitted, publish permission/ledger controls and reconciliation rules.

### 11.2. Lost Updates and Write Skew

- **Lost update:** two requests read an old version and write; one edit masks the other. Use optimistic versions/ETags or locks.
- **Write skew:** two transactions read a shared condition and update different rows, violating a composite invariant under certain isolation levels. Example: rule “at least one on-call engineer” broken when two engineers simultaneously request leave after seeing each other on call. Use isolation/locking/constraints matching the invariant.
- **Deadlock:** two transactions lock multiple resources in opposite orders. The DBMS aborts one; the API must safely retry or report conflict, never ignoring the error and returning success.

**Transaction atomicity does not mean all transactions execute serially.** Isolation levels, data layout, and write preconditions determine whether invariants survive concurrency.

### 11.3. A Successful Response Does Not Mean All Readers See It Immediately

After the Order Service commits, a Search Index or Reporting Service may lag. Immediate search queries might miss the new order. That fits an **eventual consistency** contract, yet surprises consumers if undocumented.

Answer:

- Does **GET by ID** guarantee *read-your-writes* after a successful response?
- Do search and reporting endpoints read from lagging replicas or indexes?
- Is there a version token or checkpoint letting clients **wait until projections catch up**?
- Are there latency SLOs, alerts, and threshold-breach policies?
- When endpoints show differing states, which is the **source of truth**?

Never claim all reads are immediately consistent merely because the write-side transaction committed.

## 12. Edge Cases Where Atomic Contracts Are Misunderstood

### 12.1. One Request Touching Resources Outside the Same Data Store

Example: an endpoint updating a customer profile and uploading a contract file:

~~~text
UPDATE customer in database -> commit
Upload file to object storage -> fails
~~~

If the API promises “both profile and file save together” without coordination/recovery, that promise breaks. Designs include:

- Persist **pending_document**, upload asynchronously, and expose **ready** only once downloadable.
- Stage the object temporarily first, verify, write DB, and run **garbage collection** on orphaned objects if DB fails.
- Use a tracked workflow ID supporting compensating deletes/updates, accounting for object-storage latency and retention policies.

Never treat **file existence** and **DB metadata commit** as one atomic event if two independent systems share no transaction protocol.

### 12.2. Sending Emails or Webhooks Before Commit

If an “order confirmed” email fires before DB commit and the transaction rolls back, users receive false confirmation. Never emit external effects before local transaction decisions persist durably. Use outboxes or equivalents to record **post-commit emission intent**, while handling possible duplicates.

Even post-commit emails can fail to return provider ACKs, prompting retries. Decide whether provider notification IDs deduplicate, rare duplicates are tolerable, or alternative workflows apply; never promise “emails sent literally once” without supporting mechanics.

### 12.3. Compensation Fails or Is Impossible

A captured payment cannot be undone by deleting a row. Refunds are **new transactions** with provider processing times, fees, and limits. If a refund fails, the system needs real states and workflows like **refund_pending** or **manual_review**; never claim checkout canceled cleanly.

A “compensated” state also need not restore the **exact prior state**. Reserving and releasing stock can shift queue priorities, allocation policies, or audit trails. Sagas guarantee **business correctness per compensation rules**, not DB-transaction rollbacks.

### 12.4. API Returns Error Yet Side Effects Still Occurred

Suppose the payment provider succeeds yet the gateway returns 504. If the client assumes 504 means “unpaid” and sends a fresh request with a new key, the customer gets double-charged.

Contracts must provide recovery via one of:

- Retrying **same idempotency key** within supported retention.
- Querying a stable **operation ID / payment ID**.
- Looking up by non-colliding **client reference**.
- Async reconciliation via verified webhooks and status APIs.

Never tell clients “just send a new request” when side-effect state is uncertain.

### 12.5. Skipping One Item Error Can Corrupt Data

In a batch updating **price and tax** on an invoice, two items tightly depend on each other. Updating price while tax fails leaves corrupted figures even if items look technically separate. Pick **invariant-aligned atomic units** (e.g., invoice lines and tax totals in one transaction) rather than assuming partial success fits every batch.

### 12.6. One Request Can Execute Twice Even Without Two Responses

Client retries, load-balancer retries, queue redeliveries, timeouts, or operator job reruns all produce duplicates. A request with a neat atomic transaction can still run **a second atomic transaction** creating a duplicate resource. Beyond atomicity, enforce **business identifiers, idempotency, and deduplication** at every retryable boundary.

## 13. Design Checklist for Multi-Resource API Contracts

When adding an endpoint, decide each point explicitly instead of labeling it “atomic API”:

| Design question | Decision to publish or enforce |
| --- | --- |
| **What is the business unit?** | One order, one shipment, one refund, or a multi-item batch? |
| **Which resources mutate?** | Identify every table, service, provider, and side effect |
| **Which invariants must hold immediately?** | Totals, stock, tenant, balances, relations, and statuses |
| **Where are physical atomic boundaries?** | One transaction, multiple transactions, compensated tasks, or partial |
| **What happens on mid-way failure?** | Rollback, intermediate state, compensating, recovery_required |
| **When does the server send the HTTP response?** | After local commit, after workflow completion, or after durable acceptance |
| **How do clients observe outcomes?** | Resource URI, operation ID, status endpoint, verified webhook |
| **Are retries safe?** | Idempotency keys, unique constraints, expected versions, downstream dedup |
| **How are concurrent requests handled?** | Isolation levels, locks, conditional writes, ordering, or conflicts |
| **Is partial success possible?** | Per-item statuses, batch rules, checkpoints |
| **Are compensations guaranteed to succeed?** | Retries, dedup, terminal failure states, operational support |
| **Can messages duplicate or reorder?** | Event IDs, inbox/outbox, versions, consumer invariant checks |
| **Are post-write reads consistent?** | Source of truth, read replicas, search indexes, and lag |
| **Where are permissions and tenants checked?** | Every transaction, message, and cross-resource call |
| **How does it behave when dependencies fail?** | Timeouts, circuit breakers, dead-letter queues, fail-safe, reconciliation |

### 13.1. Execution Strategy Matrix

| Context | Often suitable choice | Why |
| --- | --- | --- |
| Creating an invoice and its lines in one DB | **Single DB transaction**, validation, and constraints | Cross-table invariants, rollback feasible |
| Debiting and crediting two wallets in one DB | **Single transaction** with concurrency control | Never commit only one side |
| Importing 50,000 independent records | **Chunking and partial results** or async job | Huge transactions are expensive; allows retrying failures |
| Creating order, reserving stock, charging across 3 services | **Saga + states + idempotency**, with outbox if needed | No default shared transaction |
| Saving DB state and emitting reporting event | **Transactional outbox + idempotent consumer** | Avoids committing DB yet losing emission intent |
| Multiple clients updating one resource | **Version/If-Match/conditional write** | Prevents lost updates, preserves caller intent |
| Multi-minute task | **202 + operation resource + deadline/compensation** | HTTP requests shouldn't hang until workflow ends |

These are **starting guidelines**, not substitutes for analyzing actual workloads, transaction traits, recoverability, and legal/business constraints.

## 14. Testing Atomicity and Recoverability

Good tests verify **database state, messages, side effects, observed outputs, and retry paths**. Checking HTTP 200/500 alone does not prove zero half-updates.

| Test case | Expectation |
| --- | --- |
| One invalid invoice line in all-or-nothing batch | Zero invoice lines or totals partially persisted |
| DB constraint fails after first write | Transaction rolls back every change inside boundary |
| Two concurrent requests reserve scarce remaining stock | Zero overselling; write conditions/isolation hold |
| Two PATCHes with same If-Match from one ETag | Only valid conditional write succeeds; other gets 412 |
| Two POSTs with same Idempotency-Key hitting two nodes | Only one operation created; other gets matching result/status |
| Same key with different payload | Rejects key reuse for different business action |
| Request times out after DB commit | Client queries/retries same key without creating duplicate resources |
| Outbox worker crashes before publish | Event remains publishable upon recovery |
| Outbox worker crashes after publish before marking | Consumer skips duplicate side effects on redelivery |
| Payment provider times out after possible charge | Does not start new charge; reconciles or uses provider idempotency |
| Stock reserved, payment declined | Compensates stock hold and updates status, or flags recovery_required |
| Release compensation retried | Does not inflate stock multiple times |
| Partial batch has failing item | Succeeded items stay valid; response clearly reports each item |
| All-or-nothing batch has failing item | Zero side effects from earlier validated items |
| Duplicate or reordered messages | Consumer never regresses newer state with old events |
| API returns 202 then worker dies | Operation remains in recoverable state; never vanishes silently |
| Other tenant probes operation ID | Forbidden from reading or controlling unauthorized tasks |
| Immediate search-index read after DB commit | Lag/consistency matches published contract |
| DB deadlock or transaction serialization failure | Safe rollback and bounded retry / policy-compliant HTTP error |

### 14.1. Fault Injection at the Right Boundaries

To genuinely prove the contract, inject failures **before commit**, **after commit yet before response**, **before publish**, **after publish yet before ACK**, **on duplicate callbacks**, **during compensation**, and **when two workers handle the same operation**.

For a workflow:

~~~text
T0: Request authenticated and authorized
T1: Transaction writing operation and outbox commits
T2: Worker sends stock-reservation command
T3: Inventory returns reservation ID
T4: Worker sends payment command
T5: Payment provider processes or times out
T6: Order Service writes outcome status
T7: Notification Service receives event
~~~

Test crashing across every interval **T1–T7**, then resume/replay the workflow to verify zero **lost operations**, **duplicate stock holds**, **double charges**, **duplicate events**, or **missed compensations**. Each side effect needs a traceable ID and safe re-execution at its boundary.

### 14.2. Operational Observability

Track **processing** operation counts, oldest active operation age, **recovery_required** rate, retry counts, version conflicts, outbox-to-consumer lag, duplicate event counts, and failed compensations.

Logs may record **operation_id**, **request_id**, authorized tenant, prior/new states, and error classes. Keep bearer tokens, card data, sensitive idempotency keys, and full user payloads out of uncontrolled logs. Never put random high-cardinality unique IDs directly into metric labels.

## 15. Case Study Exercise: One Request, Three Kinds of Commitments

An e-commerce platform offers **POST /v1/checkouts**. Intended operations:

1. Create order in database A.
2. Reserve 3 items at Inventory Service owning database B.
3. Collect 750,000 VND via Payment Provider.
4. Credit loyalty points at Loyalty Service.
5. Send confirmation email.

During one call, the order is created and stock reserved, yet the payment call times out. The client misses the response due to a dropped connection. Three minutes later, the customer clicks “Pay Again,” sending a similar request.

Design **three options** and explain pros/cons:

**Option 1 — Attempt synchronous handling.** Server returns success only after payment and reservation confirm. When one service fails, what can genuinely roll back? Can atomicity be promised across all components? How does a response timeout leave the client handling it?

**Option 2 — Asynchronous workflow.** Server returns 202 with an operation ID after durably recording the request. Which states are required? When payment times out, how do you reconcile before canceling or completing? Who owns compensating a successful stock hold?

**Option 3 — Decompose the contract.** Client creates a cart/quote, confirms prices, requests stock reservation, and only then invokes payment across separate bounded steps. What must be guarded around expiry, price versions, reservation IDs, and permissions so steps do not clash?

Then answer:

1. Does **HTTP 202** allow the client to show “Payment succeeded” immediately?
2. If two POSTs sharing an Idempotency-Key hit two nodes concurrently, what mechanism does operation storage need?
3. Why can you not deduce payment didn't happen from a **timeout**?
4. If stock reservation committed yet Loyalty Service fails, what is the compensation and is instant rollback guaranteed?
5. If email sends post-DB-commit yet the worker crashes right after publishing, how do you curb duplicate emails?
6. If the client opens the orders list right after 202 and doesn't see the order in the search index yet, is that a contract violation or expected lag?

**Reference solution guide:** Pick local transaction boundaries to persist the operation/order and outbox; use a stateful workflow with stable IDs per checkout; keep the same idempotency key when retrying the same intent; query the payment provider before initiating a new charge; and implement idempotent compensating actions using reservation IDs. A 202 response only confirms durable acceptance, not payment completion. Immediate visibility in search depends on published read-after-write vs. eventual consistency policies; clients can prioritize querying the operation resource for workflow status.

## 16. Summary: State Precisely What Is Atomic

- **An HTTP request does not equal one transaction.** Any all-or-nothing promise must name its resources and execution boundaries.
- **Within one database**, transactions, constraints, and concurrency controls protect related changes; atomicity does not replace invariant checks or isolation.
- **Multi-item batches** must select and publish all-or-nothing vs. partial success, along with response and retry definitions.
- **Across services**, sagas, outboxes, idempotency, and async states enable recovery; compensation is not a clean DB rollback.
- **HTTP 201, 200, 202, and 5xx** must all be interpreted against the contract and real state; timeouts never reveal whether side effects occurred.
- **Retries and concurrency** require idempotency keys, unique constraints, versions/ETags or conditional updates, and downstream protections.
- **Observable consistency** can differ between write sources and search/reporting; publish completion milestones, lookup paths, and lag bounds.

**Design rule:** Before promising “this request is atomic,” ask: **atomic across which resources, enforced by what mechanism, for how long, and what must clients do upon receiving a timeout or intermediate state?** A contract answering those four questions is far more trustworthy than a simple HTTP response hiding complex steps behind the scenes.
