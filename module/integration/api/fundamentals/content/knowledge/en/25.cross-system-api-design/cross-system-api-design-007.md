# Designing Multi-Step Workflows with Observable Intermediate States

## 1. Why Does an API Accepting a Request Not Mean Business Completion?

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: request–response, data, HTTP, errors, versioning, security, reliability, and performance all define what clients can rely on. When a business process spans multiple systems, that contract must also describe **what is happening while waiting**.

Suppose a customer places an order involving three steps:

1. **Inventory Service** reserves stock.
2. **Payment Service** confirms payment.
3. **Fulfillment Service** creates a shipping request.

Afterward, **Notification Service** sends a notification. These four services do not share a database transaction. Each has its own timeouts, retries, data versions, and failure modes.

~~~mermaid
flowchart LR
    C["Client"] --> A["Orders API"]
    A --> I["Inventory"]
    A --> P["Payment"]
    A --> F["Fulfillment"]
    A --> N["Notification"]
    A --> O["Operation store"]
    I --> O
    P --> O
    F --> O
~~~

An API returning:

~~~http
HTTP/1.1 202 Accepted
~~~

only states that **the request was accepted per API semantics**; it **does not prove** Inventory reserved stock, Payment confirmed funds, or Fulfillment created a shipment. If the client has no way to check progress, the result is ambiguity: users click again, and the system risks double-charging or creating duplicate orders.

The solution is not holding HTTP connections open indefinitely. Design a **workflow with durably persisted, observable, and business-meaningful intermediate states**.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish **business resource state**, **operation state**, **step state**, and **attempt state**.
- Design **state machines**, transitions, invariants, and terminal states for a multi-step workflow.
- Return `202 Accepted` with an **operation resource** so clients can poll, receive webhooks, or look up status later.
- Choose between **orchestration and choreography** and understand limits of distributed transactions/sagas.
- Handle **unknown-outcome timeouts, retries, idempotency, at-least-once delivery, outboxes, and compensation**.
- Expose **progress, last update, blocked reason, correlation IDs, and per-step outcomes** without leaking sensitive data.
- Test successes, partial failures, cancellations, race conditions, worker restarts, and post-commit outcomes.

## 2. Define Business Boundaries Before Drawing States

Before naming states `processing` or `completed`, understand what the user actually wants.

### 2.1. Example Goals and Completion Criteria

The user wants a **deliverable order**, not merely an API accepting JSON.

| Step | Responsible System | Success Condition |
| --- | --- | --- |
| Validate/reconcile input | Orders API | Caller authorized, data valid |
| Reserve stock | Inventory | Valid reservation reference exists |
| Confirm payment | Payment | Provider-confirmed authorization/capture per policy |
| Create fulfillment | Fulfillment | Accepted shipment request exists |
| Notify | Notification | Notification queued or sent per contract |

One business might define an **order as created** right after reservation + payment, while shipment and email continue afterward. Another requires shipment creation before declaring success. **There is no universal default definition of `completed` for every workflow.**

### 2.2. List Mandatory vs. Supplemental Conditions

Example policy:

~~~text
OrderCreation.required:
  inventoryReserved = true
  paymentAuthorized = true
  fulfillmentRequestAccepted = true

OrderCreation.bestEffort:
  notificationScheduled = true
~~~

If the email fails, the order creation operation **does not necessarily** need to become `failed`. Notifications can be a secondary workflow with separate retries.

### 2.3. Step Contracts Must Clarify Sources of Truth

"Payment returned 200" does not always mean "money was collected." The API might only have accepted a payment request and returned a separate operation.

Distinguish:

~~~text
Payment request accepted
Payment authorization pending
Payment authorization confirmed
Payment capture confirmed
Payment settlement reconciled
~~~

When steps carry distinct semantics, intermediate states must **preserve crucial distinctions**. Never collapse everything into a boolean `paymentOk`.

## 3. Sync, Async, and the Threshold for Moving to Operation Resources

### 3.1. When Synchronous Request–Response Still Fits

An operation touching only a local database, finishing predictably within latency budgets, with minimal side effects and clear failure semantics can return results immediately:

~~~http
POST /v1/preferences HTTP/1.1
Content-Type: application/json

{"language":"vi"}

HTTP/1.1 200 OK
Content-Type: application/json

{"language":"vi"}
~~~

There is no need to create an `operationId` for every minor update.

### 3.2. When to Consider Asynchronous Processing

- Work routinely outlasts HTTP/client timeouts.
- Calls span multiple systems with independent latencies and availabilities.
- Steps await partners, human approvals, or callbacks.
- Prolonged retries/backoff or downstream rate limits apply.
- Results can arrive after the initial HTTP response.
- Progress auditing or recovery across process restarts is needed.

### 3.3. `202 Accepted` Requires a Continuation Contract

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/order-operations/OP-81
Retry-After: 3

{
  "operationId":"OP-81",
  "state":"queued",
  "statusUrl":"/v1/order-operations/OP-81"
}
~~~

`Location` and `Retry-After` in this example are **design choices**, not mandatory headers on every 202 response. Yet if the API promises work continues, clients must know **how to observe progress and final outcomes**.

### 3.4. Do Not Return 201 When Merely Enqueued

If `POST /v1/orders` only enqueues a command without creating an `Order` resource yet, returning `201 Created` with `Location: /orders/ORD-81` is misleading. `202` with `Location` pointing to an **operation resource** is usually clearer.

If the API actually **created an order resource in a pending state** before enqueueing, `201` can fit under a different contract. What matters is publishing **which resource was created** and which states remain incomplete.

## 4. Four State Layers That Must Be Distinguished

### 4.1. Business Resource State

This is the state of the **order**, for example:

~~~text
order.status =
  draft | awaiting_payment | confirmed | fulfillment_pending |
  fulfilled | cancelled
~~~

This state answers: "What business stage is the order in?"

### 4.2. Operation State

This is the state of **a workflow execution request**, for example:

~~~text
operation.state =
  queued | running | waiting_external |
  compensating | succeeded | failed | cancelled
~~~

This state answers: "Is the submitted request still running, or has it finished?"

### 4.3. Step State

Each step inside an operation can have its own state:

~~~text
step.inventory = succeeded
step.payment = waiting_external
step.fulfillment = not_started
~~~

Step states answer: "Which stages passed, and where is it blocked?"

### 4.4. Attempt State

One step may involve multiple network attempts:

~~~text
payment step:
  attempt 1: timeout_unknown
  attempt 2: reconciliation_pending
  final step state: waiting_external
~~~

**An attempt timeout does not automatically mark the step failed** if the provider may have committed. Distinguish technical signals (timeouts, 5xx) from business outcomes (payment authorized/declined).

### 4.5. Summary Table

| Layer | Identifier Key | Lifespan | Should It Be the Final Decision Source? |
| --- | --- | --- | --- |
| Business resource | `orderId` | Order lifecycle | Yes, for Order status |
| Operation | `operationId` | Workflow retention | Yes, for operation progress/outcome |
| Step | `operationId + stepName` | Within operation | Yes, for step checkpoints |
| Attempt | `stepId + attemptNumber` | Retry/audit policy | No, requires reconciliation |
| Trace span | `traceId + spanId` | Telemetry retention | **No** for business commits |

## 5. State Machine for a Multi-Step Workflow

### 5.1. Choose Meaningful States

An order creation workflow might follow:

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: Worker claims operation
    running --> waiting_external: Provider outcome pending
    waiting_external --> running: Callback or reconciliation
    running --> compensating: Irrecoverable step failure
    compensating --> failed: Compensation completed
    compensating --> requires_attention: Compensation incomplete
    running --> succeeded: Business invariants satisfied
    queued --> cancelled: Cancel before execution
    running --> cancelling: Cancel accepted
    cancelling --> cancelled: Cleanup confirmed
    cancelling --> requires_attention: Cleanup unresolved
    requires_attention --> compensating: Operator resumes cleanup
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
~~~

This is an **illustrative state machine**, not a mandatory state set. In this model, `requires_attention` **is not terminal yet** because unverified cleanup obligations remain; an operator can let the workflow resume into `compensating`. If another design ends an attempt in a needs-assistance state, explicitly document the **recovery operation** and lookup links instead of silently treating cleanup as finished.

### 5.2. Terminal Does Not Mean Every Side Effect Vanished

An operation may finish `failed` while an Inventory reservation persists until its TTL expires; or `cancelled` after a refund while a carrier hasn't confirmed shipment cancellation. Assign terminal states only when **the contract's terminal criteria are satisfied**.

If cleanup tasks remain uncertain, expose:

~~~text
state = requires_attention
reason = COMPENSATION_PENDING
~~~

or an equivalent documented state, rather than declaring `cancelled` completely without proof.

### 5.3. Define Transition Rules

Example:

| From | To | Condition |
| --- | --- | --- |
| queued | running | Valid worker claim |
| running | waiting_external | Request sent, outcome not yet verified |
| waiting_external | running | Valid callback received or reconciliation confirmed |
| running | succeeded | All required success conditions met |
| running | compensating | Non-safely-retryable failure, compensation needed |
| compensating | failed | Mandatory cleanups confirmed |
| compensating | requires_attention | Compensation incomplete, intervention needed |
| queued | cancelled | Cancellation confirmed prior to side effects |

An invalid transition like `succeeded -> running` must never happen due to a delayed worker retry. Use versions/CAS to prevent it.

## 6. Overall State and Step States: Beyond Percentages

### 6.1. Sample Operation Snapshot

~~~json
{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"waiting_external",
  "phase":"payment_confirmation",
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:32Z",
  "version":7,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"waiting_external","attempts":2},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ],
  "links":{
    "self":"/v1/order-operations/OP-81"
  }
}
~~~

Clients see Inventory passed, Payment awaits confirmation, and Fulfillment hasn't started. There is no need to expose provider specifics or internal stack traces.

### 6.2. Why 67% Progress Can Mislead

If two of three steps finish while the third awaits manual approval for three days, `progress:67` fails to predict remaining time.

Do not use:

~~~text
progress = completedSteps / totalSteps * 100
~~~

to promise "almost done" when steps are uneven or branch into retries.

### 6.3. When Are Percentages Useful?

If work has a **consistent unit of measurement** (e.g., processing 800/1000 records), return:

~~~json
{
  "state":"running",
  "progress":{
    "unit":"records",
    "completed":800,
    "total":1000
  }
}
~~~

If `total` can change, state so explicitly. Never assume 80% progress means 20% time left.

### 6.4. Explicit States Beat Percentages When External Dependencies Exist

Instead of "72%," provide:

~~~json
{
  "state":"waiting_external",
  "phase":"partner_approval",
  "messageCode":"WAITING_FOR_PARTNER_CONFIRMATION",
  "nextCheckAfterSeconds":30
}
~~~

Use **stable codes** for client control flow rather than parsing localized prose messages.

## 7. Setting Public Data Boundaries: Internal Engine State Is Not API State

### 7.1. Do Not Return Raw Workflow Engine Internals

An engine may track dozens of internal states:

~~~text
activity scheduled
worker locked
lease renewing
outbox flush pending
provider poll timer fired
retry backoff slot claimed
~~~

The Public API does not need to expose all of these. Users seeing `lease_renewing` will have no idea whether any action is required.

### 7.2. Three-Audience Projection

| Audience | Needs to See | Must Not See |
| --- | --- | --- |
| End user | Operation state, action required, outcome | Secrets, stack traces |
| Integration client | Machine-readable state, error code, retry guidance | Raw provider credentials |
| On-call/operator | Step attempts, correlation IDs, safe diagnostics | Unnecessary unredacted PII |

### 7.3. Choosing Sustainable Public States

A compact enum might be:

~~~text
queued
running
waiting_external
requires_action
compensating
succeeded
failed
cancelled
~~~

Each value needs an **explicit meaning and rules**. Adding new values later can break older clients with closed enums. Establish a **compatibility policy** and safe handling for unknown states.

### 7.4. Provide Clear Next-Action Guidance

Example:

~~~json
{
  "state":"requires_action",
  "action":{
    "type":"verify_identity",
    "href":"/v1/order-operations/OP-81/verification"
  }
}
~~~

Clients must know whether action links remain valid, what authentication and permissions apply, and expiration deadlines. **Action URLs never replace authorization.**

## 8. State Invariants: What Must Never Go Wrong?

State machines need **invariants** that hold regardless of retries.

### 8.1. Financial Invariant

~~~text
For one order creation intent:
  at most one effective charge/capture under policy
~~~

Seeing two Payment attempts in a trace is not necessarily wrong; what is wrong is **two actual charges** when the contract allows only one.

### 8.2. Inventory Invariant

~~~text
if order creation terminal failed:
  inventory reservation is released
  OR an explicit cleanup/reconciliation state is retained
~~~

Never claim released if a release request timed out and you do not know whether the provider executed it.

### 8.3. Completion Invariant

~~~text
operation.state == succeeded
  => inventory reservation confirmed
  AND payment required outcome confirmed
  AND fulfillment required outcome confirmed
~~~

This is a hypothetical contract; another system might define Order success earlier. Once published, however, **client and server must agree on the exact same meaning**.

### 8.4. Tenant and Permission Invariant

~~~text
All operation steps:
  use authorized tenant context from operation record
  never trust a mutable tenantId supplied by later callbacks
~~~

Every step, including background workers/service accounts, must remain bound to the right tenant/resource. Long-running workflows never exempt actions from authorization.

### 8.5. Reasonable Monotonicity Invariant

A terminal operation must never revert to running due to late events. However, certain **step states** can transition from `succeeded` to `compensated` during compensation, so never blindly force "every state moves strictly forward" onto the entire model.

## 9. Operations as Independent API Resources

### 9.1. URIs with Stable Identifiers

Example:

~~~text
POST /v1/orders
GET  /v1/order-operations/{operationId}
POST /v1/order-operations/{operationId}/cancel
~~~

`operationId` identifies the **workflow request**, while `orderId` identifies the **order**. Before creation finishes, `orderId` may not exist yet.

### 9.2. Initiating an Operation

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: order-intent-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}

HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json
Retry-After: 3

{
  "operationId":"OP-81",
  "state":"queued",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

Here the server must **durably persist the operation or command intent** before promising acceptance per the reliability contract. Putting a job only in RAM, returning 202, and crashing loses client visibility completely.

### 9.3. Querying Status

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Authorization: Bearer <redacted>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "op-81-v7"

{
  "operationId":"OP-81",
  "state":"waiting_external",
  "version":7,
  "phase":"payment_confirmation",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

Status resources also require **authentication, tenant/object authorization, and cache policies**. `ETag` is not an access credential.

### 9.4. Final Outcome

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId":"OP-81",
  "state":"succeeded",
  "result":{
    "resourceType":"order",
    "orderId":"ORD-81",
    "href":"/v1/orders/ORD-81"
  },
  "finishedAt":"2026-11-27T08:02:15Z"
}
~~~

A succeeded operation can return a **link to the business resource** instead of duplicating all order fields. Clients still undergo permission checks when GETting the target resource; never treat the URL as an unlimited bearer capability.

### 9.5. Machine-Readable Failure States

~~~json
{
  "operationId":"OP-81",
  "state":"failed",
  "failure":{
    "code":"INVENTORY_UNAVAILABLE",
    "retryable":false,
    "summary":"The order could not be created."
  },
  "finishedAt":"2026-11-27T08:04:00Z"
}
~~~

`retryable:false` is valid only when the server can determine it per contract. A "provider outcome unknown" error must not be labeled final failed with advice to start a fresh payment request.

## 10. Status Polling: Clients Observe Without Triggering Business Work

### 10.1. GET Status Must Be Read-Only

Clients may poll:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Authorization: Bearer <redacted>
~~~

Each GET must **never re-trigger payment, stock reservation, or shipment creation**. Repeated polling is normal behavior; servers must never use status reads as signals to execute side effects.

### 10.2. Polling Frequency

A design might suggest:

~~~http
HTTP/1.1 200 OK
Retry-After: 5
Content-Type: application/json

{"operationId":"OP-81","state":"running"}
~~~

`Retry-After` in this example is an **operational hint from the API** for the next poll; not every 200 polling response needs this header. If returning `nextPollAfterSeconds` in the body as well, keep it consistent with headers and clarify precedence if they differ.

### 10.3. Clients Need Their Own Backoff, Jitter, and Deadlines

~~~text
pollDelay = max(serverHint, clientMinimum)
pollDelay = min(pollDelay, clientMaximum)
sleep(pollDelay + boundedJitter)

repeat until:
  state in terminalStates
  OR user closes the workflow
  OR client observation deadline reached
~~~

This is pseudocode. Stopping polling does not mean the server cancels the operation; cancellation requires an explicit **cancel command**.

### 10.4. Conditional GET with ETag

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
If-None-Match: "op-81-v7"

HTTP/1.1 304 Not Modified
ETag: "op-81-v7"
~~~

`304` returns no response body; the client uses its prior snapshot if caching/revalidation policy permits. Since operation status may be sensitive, **enforce AuthZ before returning 304**, never treating ETag as an access pass.

### 10.5. Reading After Terminal Completion

Terminal operations should remain queryable for a **published retention window**. Once purged after retention, return `410 Gone` or `404` per contract; clients should know where to look up the resulting business resource if created.

### 10.6. Polling Must Not Trigger a Thundering Herd

If one million clients poll every second, the status endpoint can overload even when workflows change state only every 30 seconds. Use:

- Sensible polling hints.
- Backoff + jitter.
- Appropriate rate limits/throttling.
- Efficient read models/caches within authorization scopes.
- Push notifications where helpful.

## 11. Webhooks, SSE, and Polling: Choosing the Right Observation Mechanism

### 11.1. Comparison

| Mechanism | Best Fit | Watch Outs |
| --- | --- | --- |
| **Polling** | Simple clients, strict firewalls, infrequent state changes | Query load, backoff, retention |
| **Webhook** | Server-to-server, change event delivery | At-least-once, signatures, retries, ordering |
| **SSE** | Web UIs needing unidirectional server → client updates | Reconnects, event IDs, auth, proxy timeouts |
| **WebSocket** | Specialized bidirectional/real-time communication | Connection management, backpressure |
| **Message broker** | Internal/partner consumers under contract | Acks, dedup, schema evolution |

No push mechanism eliminates the need for **durable operation state**. Push events can arrive late, drop on networks, or happen while clients are offline; clients still need **GET status for reconciliation**.

### 11.2. Webhooks Are State Notifications, Not the Sole Source of Truth

~~~json
{
  "eventId":"EVT-901",
  "eventType":"operation.status_changed",
  "operationId":"OP-81",
  "version":8,
  "state":"succeeded",
  "occurredAt":"2026-11-27T08:02:15Z"
}
~~~

Consumers should use `eventId` for deduplication per policy, `version` for per-operation ordering, and call GET status when verifying latest state.

### 11.3. Delivery Order Can Differ from Actual Order

~~~text
Event v7: waiting_external (delivery delayed)
Event v8: succeeded (arrives first)
Event v7: waiting_external (arrives later)
~~~

Clients must never flip UI from `succeeded` back to `waiting_external` just because event v7 arrived late. Use **monotonic operation versions** and current snapshots.

### 11.4. SSE and Reconnection

With SSE, the server can stream:

~~~text
id: 8
event: operation.updated
data: {"operationId":"OP-81","version":8,"state":"succeeded"}
~~~

On reconnect, `Last-Event-ID` helps only if the server **genuinely supports replay** per contract and retention. Otherwise, clients must GET a fresh snapshot rather than assuming no events were missed.

### 11.5. Webhook Security

A tenant's webhook payloads/statuses must go only to that tenant's authorized subscriptions. Enforce signatures/authentication, replay protection per contract, SSRF defenses on destination URLs, retry handling, and audits. **An event carrying an operation ID does not grant GET access to that operation.**

## 12. Designing the Contract of an Operation Snapshot

### 12.1. Minimal Required Fields

~~~json
{
  "id":"OP-81",
  "type":"order.create",
  "state":"running",
  "version":5,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:12Z",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

These fields let clients track **whether the resource exists, its current state, and whether updates occurred**.

### 12.2. Useful Optional Fields

| Field | Purpose | Risk to Control |
| --- | --- | --- |
| `phase` | User-meaningful step | Do not leak internal workflow details |
| `steps[]` | Shows which steps finished/wait | Do not leak providers or secrets |
| `version` | Ignore stale events/snapshots | Must increment monotonically |
| `nextPollAfterSeconds` | Reduce polling load | Do not promise completion times |
| `startedAt/finishedAt` | Timeline | Consistent clock/semantics |
| `result` | Link/ID of created resource | Enforce permissions on target resource |
| `failure.code` | Structured client error handling | Do not leak sensitive details |
| `actionRequired` | Directs user to required action | Action endpoint needs AuthZ |
| `correlationId` | Aids investigation | Never use as access token |

### 12.3. Do Not Force Clients to Decode Internal Errors

Bad:

~~~json
{
  "state":"failed",
  "error":"java.sql.SQLIntegrityConstraintViolationException at ..."
}
~~~

Better:

~~~json
{
  "state":"failed",
  "failure":{
    "code":"ORDER_CREATION_CONFLICT",
    "message":"The order could not be created.",
    "retryPolicy":"create_new_intent_after_review"
  }
}
~~~

`retryPolicy` is a **custom API field** requiring documented enums/semantics if used. Never force clients to guess retryability from HTTP 5xx or arbitrary error strings.

### 12.4. Snapshots and History Are Different Interfaces

`GET /operations/{id}` usually returns the **current snapshot**. If auditing individual transitions is required, expose:

~~~text
GET /v1/order-operations/{id}/history
~~~

Provide history only if durably stored with access control and retention. A current snapshot **is not a complete audit trail by itself**.

## 13. Choosing Orchestration vs. Choreography for Distributed Workflows

### 13.1. Orchestration

A **coordinator/orchestrator** directs step order:

~~~mermaid
flowchart TD
    O["Order Workflow Coordinator"] --> I["Reserve Inventory"]
    I --> P["Authorize Payment"]
    P --> F["Request Fulfillment"]
    F --> S["Mark Succeeded"]
    P -->|"failure/unknown"| R["Reconcile or Compensate"]
    I -->|"failure"| R
~~~

Pros:

- Easy to inspect the **central state machine**.
- Straightforward to expose an operation status API.
- Centralizes retry/cancel/compensation policies.

Trade-offs:

- Coordinator needs durability, high availability, and recovery.
- Risk of becoming overly centralized.
- Must keep workflow definitions and business responsibilities clear.

### 13.2. Choreography

Services react to events:

~~~mermaid
flowchart LR
    A["OrderRequested"] --> I["Inventory Service"]
    I --> B["InventoryReserved"]
    B --> P["Payment Service"]
    P --> C["PaymentAuthorized"]
    C --> F["Fulfillment Service"]
    F --> D["FulfillmentAccepted"]
~~~

Pros:

- Producers/consumers are less coupled to a single coordinator.
- Fits certain event-driven architectures with clear domain ownership.

Risks:

- Hard to see global ordering/invariants.
- Services can form **hard-to-manage event cycles**.
- Hard to build progress views without an aggregated read model.
- Compensation/recovery logic scatters across services.

### 13.3. Choreography Still Needs a Status Projection

To expose a progress API, build a **Workflow Status Projector**:

~~~text
InventoryReserved event
PaymentAuthorized event
FulfillmentAccepted event
            |
            v
Operation status projection
            |
            v
GET /v1/order-operations/OP-81
~~~

The projector must handle duplicates, out-of-order events, and retention. Projection states can lag behind sources; document **eventual consistency** and versions clearly.

### 13.4. No Absolute Right Choice

| Criterion | Orchestration | Choreography |
| --- | --- | --- |
| Complex ordering and retries | Easy to centralize policies | Must align across events |
| Intermediate states | Coordinator records directly | Requires aggregated projection |
| Service independence | Coordinator adds dependency | Events create semantic coupling |
| Workflow debugging | Single place to view full logic | Requires tracing/event graphs |
| Compensation | Coordinated centrally | Distributed via compensating events |

Choose based on **ownership boundaries, step count, failure modes, latency, and operational maturity**, not architectural buzzwords.

## 14. Sagas and the Limits of Distributed Transactions

### 14.1. Why Can't One SQL Transaction Cover Everything?

Inventory, Payment Provider, and Fulfillment may:

- Belong to different companies.
- Lack distributed commit protocols.
- Have independent retry mechanics.
- Accept requests and return outcomes asynchronously.

There is no shared ACID transaction across all systems.

### 14.2. Sagas Conceptually

A **saga** is a sequence of local transactions paired with appropriate compensating actions when a later step fails.

~~~text
T1: Reserve inventory   -> C1: Release reservation
T2: Authorize payment   -> C2: Void/refund under policy
T3: Create shipment     -> C3: Cancel shipment if permitted
~~~

**Compensation is not an ACID rollback.** Refunds incur fees, shipments may already be with the carrier, or cancellations may be rejected.

### 14.3. Compensation Ordering

If T1 and T2 succeed yet T3 fails:

~~~text
T1 succeeded
T2 succeeded
T3 failed
    |
    v
C2 payment reversal/void
C1 release inventory
    |
    v
terminal failed only when required cleanup confirmed
~~~

Exact ordering follows business rules; you may need to hold reservations until refunds confirm or coordinate parallel steps safely. Never assume reverse order is always safe by default.

### 14.4. Compensation Also Has States

~~~json
{
  "state":"compensating",
  "phase":"payment_reversal",
  "steps":[
    {"name":"fulfillment_request","state":"failed"},
    {"name":"payment_authorization","state":"succeeded"},
    {"name":"payment_reversal","state":"waiting_external"},
    {"name":"inventory_release","state":"not_started"}
  ]
}
~~~

Without exposing `compensating`, clients might assume the workflow stopped while the system is still resolving side effects.

### 14.5. Failed Compensation Must Not Be Silently Hidden

For instance, a refund times out after the provider may have received it. Expose:

~~~text
state = requires_attention
reason = REVERSAL_OUTCOME_UNKNOWN
reconciliation_required = true
~~~

Never issue a second refund with a new key until transaction status is determined. Duplicate compensation causes financial errors too.

## 15. What Must Be Durably Persisted to Recover?

### 15.1. Operation Record

A durable record may store:

~~~text
operation_id
tenant_id (trusted)
actor/context reference
business_intent_hash
state
current_phase
version
created_at / updated_at
result_resource_id (when known)
failure_code (when terminal)
~~~

Do not store surplus plaintext tokens/PII in the operation store just for status tracking.

### 15.2. Step Checkpoints

~~~text
step_name
state
attempt_count
provider_operation_reference
last_attempt_at
next_retry_at
last_error_category
transition_version
~~~

Keep **provider operation references** or required idempotency correlations for reconciliation; losing references leaves restarted workers unable to determine whether prior steps committed.

### 15.3. Crash Before vs. After Side Effects

Two situations:

~~~text
A. Worker writes "about to call provider" then crashes before calling
B. Worker calls provider successfully then crashes before saving response
~~~

After restart, the local DB looks identical yet reality differs. Incrementing attempt counters cannot resolve this alone. You need **provider idempotency keys, query/reconciliation APIs, or appropriate exchange protocols**.

### 15.4. Leases and Worker Claims

A coordinator can claim an operation using:

~~~text
lease_owner = worker-1
lease_until = 08:03:00Z
version = 7
~~~

When a worker dies, the lease expires and a new worker takes over. Yet **a lease alone does not stop an old worker** from waking up late and sending duplicate side effects. Pair fencing tokens/version checks at critical points with downstream idempotency.

### 15.5. Operation Status Is Durable Data, Not an In-Memory Progress Bar

Storing only:

~~~text
inMemoryMap[operationId] = "running"
~~~

loses status on restart. An API claiming long-running execution must have a **recovery strategy** backed by durable message stores/operation DBs/queues matching published guarantees.

## 16. Transactional Outbox and Event Publishing After State Changes

### 16.1. Common Dual-Write Bug

~~~text
1. Save order in database          -> committed
2. Publish OrderCreated to broker  -> failed
~~~

The order exists, yet Fulfillment never receives the event. Reversing the order risks emitting the event while the database rolls back.

### 16.2. Outbox Pattern

Within the same local DB transaction:

~~~sql
BEGIN;

UPDATE order_operations
SET state = 'running', version = version + 1
WHERE id = :operation_id AND version = :expected_version;

INSERT INTO outbox_events (
  event_id, operation_id, event_type, payload
) VALUES (
  :event_id, :operation_id, 'OrderStepRequested', :payload
);

COMMIT;
~~~

An outbox publisher then reads unsent rows and publishes them to the broker.

### 16.3. Outbox Does Not Guarantee Exactly-Once Consumer Side Effects

The publisher can:

~~~text
publish event
crash before marking outbox sent
restart and publish again
~~~

Consumers must therefore handle **duplicate deliveries** using event/operation identities and business guards. Outbox closes the gap between local DB commits and event publishing; it does not make the whole system exactly-once.

### 16.4. State When an Event Committed Locally but Hasn't Delivered Yet

The operation can show:

~~~json
{
  "state":"running",
  "phase":"fulfillment_dispatch",
  "updatedAt":"2026-11-27T08:00:20Z"
}
~~~

If the broker lags, monitor **outbox pending age** and queue backlogs. Never declare downstream received the event just because an outbox row exists.

## 17. At-Least-Once Delivery and Idempotent Step Handlers

### 17.1. Message Brokers Rarely Guarantee "Only Once"

Messages can arrive twice due to:

- Consumer finishes processing yet ACK fails.
- Lease/visibility timeout expires before completion.
- Broker redelivery.
- Producer retries.

Therefore:

~~~text
same event ID delivered twice
  -> business step must not apply forbidden duplicate effect
~~~

### 17.2. Inbox/Dedup Records

A consumer can persist:

~~~sql
BEGIN;

INSERT INTO processed_messages(consumer_name, event_id)
VALUES (:consumer, :event_id)
ON CONFLICT DO NOTHING;

-- Only the first accepted processing path performs local mutation.

COMMIT;
~~~

This is **illustrative SQL pseudocode**. Ensure the dedup insert and local side effects share the **appropriate transaction**, handling concurrent workers, transaction errors, and retries. Never just INSERT and proceed to mutate unconditionally.

### 17.3. Downstream Providers Also Need Idempotency

When a worker calls Payment outside a DB transaction, local deduplication cannot cover remote commits. Use **provider idempotency keys / transaction references** and status queries when supported.

### 17.4. Each Step Needs Its Own Idempotency Scope

One approach:

~~~text
Reserve inventory key = OP-81:inventory
Authorize payment key = OP-81:payment
Create fulfillment key= OP-81:fulfillment
~~~

Scope keys by tenant/integration and operation per provider contract. Never reuse one key across **two different logical actions**, or reuse keys past retention windows without understanding the risks.

### 17.5. Do Not Promise "Exactly-Once" Casually

A system can achieve "effectively once" business effects via deduplication, idempotency, and conditional transitions, yet that does not mean **the network never sends duplicates** or all services share one atomic commit.

Contracts should state **verifiable guarantees**, such as "retrying with the same key and normalized intent within the retention window will not create a second capture," rather than vague "exactly-once" slogans.

## 18. Retries, Timeouts, and Unknown Outcomes at Each Step

### 18.1. Classify Errors Before Retrying

| Outcome | Situation | Handling |
| --- | --- | --- |
| Explicit validation reject | Invalid input | Do not blind-retry; fix input |
| AuthZ denied | Missing permission | Do not retry as a network error |
| Provider unavailable before sending | Request not executed | Retry within budget/policy |
| Timeout after sending request | Unknown outcome | Query/reconcile, retain idempotency key |
| Provider confirmed decline | Business failure | Transition to failed or compensate |
| HTTP 429 | Overload/throttling | Retry-After, budgets, backoff |
| HTTP 5xx | Upstream error, possibly post-commit | Do not assume side effect didn't happen |
| Permanent policy conflict | Conditions prevent continuing | Fail/compensate per contract |

### 18.2. Unknown Outcomes Must Be Explicitly Modeled

~~~json
{
  "state":"waiting_external",
  "phase":"payment_reconciliation",
  "steps":[
    {
      "name":"payment_authorization",
      "state":"outcome_unknown",
      "attempts":1
    }
  ]
}
~~~

Without `outcome_unknown` or an equivalent state, workers treat timeouts as failures and create fresh payment requests, causing double charges.

### 18.3. Retry Budgets and Deadlines

A step policy might define:

~~~text
maxAttempts = 5
backoff = exponential + jitter
perAttemptTimeout = 3 seconds
overallDeadline = 2 minutes
onBudgetExhaustion = reconcile or require_attention
~~~

Values are illustrative, not universal standards for Payment or Inventory. Exhausting retries **does not automatically mean failing** if the remote outcome remains unknown.

### 18.4. Circuit Breakers Are Not Business States

If the Payment circuit breaker opens, the coordinator can record:

~~~text
payment step = retry_scheduled
operation = waiting_dependency
reasonCode = PAYMENT_DEPENDENCY_UNAVAILABLE
~~~

Circuit breakers shield dependencies; operations still need observable states and deadlines.

### 18.5. Avoid Retry Amplification

If the gateway, Orders coordinator, and Payment SDK each retry 3 times, total network attempts escalate rapidly. Assign clear retry ownership, propagate deadlines, and cap total attempts instead of letting every layer multiply retries unchecked.

## 19. Compensation Is a Failable Workflow, Not an Undo Button

### 19.1. Every Compensating Action Needs Preconditions and Outcomes

Example:

~~~text
Inventory.reserve(orderId) -> reservationId=RSV-81
Inventory.release(reservationId) -> release outcome
~~~

If the reservation already expired, `release` can be a valid no-op. If inventory has already shipped, `release` is no longer valid. Document **preconditions and post-compensation invariants**, not just API names.

### 19.2. Never Assume Compensation Reverses Everything Completely

| Original Action | Feasible Compensation | Limitation |
| --- | --- | --- |
| Reserve stock | Release reservation | Items may already be picked |
| Authorize payment | Void authorization | Provider enforces time windows |
| Capture payment | Refund | Refund is not an undo of capture |
| Book shipment | Cancel shipment | Carrier may already have parcel |
| Send email | No real undo | Can send follow-up correction |

### 19.3. Expose Recovery States Publicly

~~~json
{
  "operationId":"OP-81",
  "state":"compensating",
  "phase":"reversing_payment",
  "updatedAt":"2026-11-27T08:03:30Z",
  "failure":{
    "code":"FULFILLMENT_REJECTED",
    "summary":"Shipment was not accepted."
  }
}
~~~

Customers see an issue occurred and recovery is underway. Do not expose provider transaction references, internal details, or monetary figures to callers lacking permission.

### 19.4. Compensation Requires Idempotency and Reconciliation

If a refund request times out, never issue a second refund with a new key. Rely on provider-supported idempotency/reconciliation, transaction references, and states for unknown outcomes.

### 19.5. Terminal Rules When Compensation Fails

A contract can define:

~~~text
failed = original intent not completed AND required compensations confirmed
requires_attention = cleanup/refund uncertain or manual handling required
~~~

If you choose differently, state it clearly. **Never hide outstanding cleanup debt under a `failed` label just to stop a UI spinner.**

## 20. Workflow Cancellation Is a Separate Asynchronous Command

### 20.1. Cancellation May Not Happen Instantly

Request:

~~~http
POST /v1/order-operations/OP-81/cancel HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: cancel-OP-81
Content-Type: application/json

{"reasonCode":"CUSTOMER_REQUEST"}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"cancelling"
}
~~~

This means the cancel request **was accepted**, not that all reservations, payments, and shipments have been reversed.

### 20.2. Define When Cancellation Is Permitted

| Current State | Cancel Command |
| --- | --- |
| queued | Can cancel immediately before side effects |
| running | Can transition to cancelling per policy |
| waiting_external | Must resolve remote outcome beforehand or concurrently |
| compensating | Do not trigger a duplicate compensation |
| succeeded | Usually requires separate post-sale/return/refund workflow |
| failed/cancelled | Can return current terminal state without repeating side effects |

This is an illustrative policy. Systems may allow post-success cancellation via a separate business flow, but **never reuse the pre-completion cancel command as if nothing shipped**.

### 20.3. Cancel and Complete Can Race

~~~text
T1: Fulfillment confirms accepted
T2: User requests cancel
T3: Coordinator receives events in opposite order
~~~

The state machine must establish a **winner/priority** via versions, transactional ordering, and semantics. Accepting a cancel request cannot guarantee shipment cancellation if the provider already committed.

### 20.4. Provide a "Cancellation Requested" State

When immediate rollback is impossible:

~~~json
{
  "state":"cancelling",
  "cancelRequestedAt":"2026-11-27T08:01:55Z",
  "cancelOutcome":"pending"
}
~~~

Clients need not poll a separate endpoint if the main operation resource communicates this clearly. If a separate cancel operation exists, document how the two operations relate.

### 20.5. Cancellation Permissions and Audits

Having `orders:read` does not imply `orders:cancel`. Cancel commands need **tenant, owner, role, and resource-state authorization**. Audits should capture actor, action, timestamp, and policy decision with minimal data and zero secret leakage.

## 21. Concurrency: Operation States Require Versions and Conditional Transitions

### 21.1. Two Workers Processing One Operation

Workers A and B may both receive an event:

~~~text
A reads state=running, version=7
B reads state=running, version=7
A attempts payment
B attempts payment
~~~

In-memory status strings alone do not prevent duplicate side effects.

### 21.2. Compare-and-Swap on State Version

Example:

~~~sql
UPDATE order_operations
SET state = 'waiting_external',
    phase = 'payment_confirmation',
    version = version + 1
WHERE operation_id = :operation_id
  AND version = :expected_version
  AND state = 'running';
~~~

The application must verify affected row count. If 0, the transition **did not apply** because version/state changed; stop processing rather than acting as if the claim succeeded.

### 21.3. DB CAS Alone Is Insufficient If Remote Side Effects Already Sent

If A and B both call Payment before running CAS, both trigger side effects even though only one DB update wins. Therefore:

- Claim/fence before sending.
- Use remote idempotency keys per **logical step**.
- Reconcile outcomes after timeouts.
- Bound concurrent dispatches.

### 21.4. Out-of-Order Callbacks

~~~text
Callback A: PaymentAuthorized(version 4)
Callback B: PaymentReversed(version 5)
Network delivers B before A
~~~

Never treat "last callback received is latest." Use provider event sequences/versions when available, business identity keys, and reconciliation. If the provider offers no ordering guarantees, query authoritative provider state or apply published convergence rules.

### 21.5. ETags on Status Resources

If `GET /operations/OP-81` returns:

~~~http
ETag: "op-81-v7"
~~~

clients can perform conditional GETs, yet **must not** use ETags to push unauthorized state transitions. If an API permits direct updates to operation resources (rarely recommended for workflow state), enforce authorization and transition validation separately.

## 22. Timeouts, Deadlines, and Observable Wait Points

### 22.1. HTTP Deadlines Differ from Workflow Deadlines

~~~text
HTTP gateway timeout = 10 seconds
Payment provider timeout = 3 seconds per attempt
Order operation deadline = 15 minutes
Inventory reservation TTL = 20 minutes
~~~

All values are **illustrative assumptions**, serving distinct purposes. When an HTTP call times out, the workflow may legitimately continue running per contract.

### 22.2. Wait Points Need Reasons

Example:

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"inventory_partner",
  "wait":{
    "code":"PARTNER_CONFIRMATION_PENDING",
    "startedAt":"2026-11-27T08:00:20Z",
    "nextCheckAfterSeconds":30
  }
}
~~~

Never expose provider credentials, raw exceptions, or internal network addresses.

### 22.3. Waiting Does Not Mean Holding Worker Threads

A long-running workflow should be able to:

~~~text
persist state = waiting_external
schedule wakeup / await callback
release worker resources
resume later using durable operation ID
~~~

Avoid holding HTTP connections or blocking threads for hours. This design supports scaling and recovery across restarts.

### 22.4. Timeouts Can Trigger Reconciliation

When Payment wait exceeds its threshold:

~~~text
if provider outcome unknown:
  state = waiting_external/reconciling
  query provider by stable transaction reference
  do not create another payment intent with a new key
~~~

If the provider lacks a query API, move to manual reconciliation with **`requires_attention`**, never auto-marking `"failed"`.

### 22.5. Avoid Deadlines Unintentionally Outliving Reservation TTLs

If Inventory reservations expire after 10 minutes while Payment can wait 30 minutes, the workflow might receive payment success after stock is no longer reserved. Align **time budgets and compensation strategies** across steps.

## 23. Eventual Consistency and Reading Across Multiple Systems

### 23.1. Do Not Promise Strong Read-After-Write If Unimplemented

The operation store reports:

~~~json
{"state":"succeeded","result":{"orderId":"ORD-81"}}
~~~

Yet search indexes or cached list GETs might not show `ORD-81` immediately. Clarify:

- Is the primary order resource readable right after success?
- How much lag can collection indexes exhibit?
- Are consistency tokens or monotonic-read guarantees supported?
- Should clients prefer `GET /orders/ORD-81` over polling the search index?

### 23.2. Sources of Truth and Read Projections

~~~mermaid
flowchart LR
    E["Step events"] --> S["Durable operation store"]
    E --> R["Read projection/search index"]
    S --> A["GET operation status"]
    R --> B["GET orders collection"]
~~~

Two read paths can exhibit **different data freshness**. If `GET operation` reflects authoritative state while lists are eventually consistent, document it clearly.

### 23.3. Use Versions to Prevent State Regression

A projection might receive events:

~~~text
v9: succeeded
v8: waiting_external (arrives late)
~~~

If the projector lets v8 overwrite v9, clients see the operation "go backward." Use ordered sequences/versions and conditional idempotent updates:

~~~sql
UPDATE operation_views
SET state = :new_state,
    version = :new_version
WHERE operation_id = :id
  AND version < :new_version;
~~~

This works when event versions are genuinely **monotonic and comparable** for an operation. If independent producers use unsynchronized clocks, use a different ordering/convergence mechanism.

### 23.4. Do Not Use `updatedAt` Instead of Version When Clocks Are Unreliable

Two services can suffer clock skew. `updatedAt` helps UI display and operations, yet is insufficient for determining event recency. **Logical versions/sequences** are far safer when a single owner/coordinator controls state.

### 23.5. An Operation Can Succeed While Notifications Remain Pending

When Notifications are best-effort:

~~~json
{
  "state":"succeeded",
  "result":{"orderId":"ORD-81"},
  "followUp":{
    "notificationState":"pending"
  }
}
~~~

This is valid if the contract excludes notifications from **mandatory completion criteria**. Otherwise, keep them inside required steps. Avoid blurring business goals ambiguously.

## 24. Security, Privacy, and Tenant Isolation for Operation Status

### 24.1. An Operation ID Is Not an Access Token

Knowing `OP-81` does not entitle a client to:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
~~~

The API must verify the principal and permissions against **operation owner/tenant/resource**. Hard-to-guess IDs are merely supplementary defense.

### 24.2. Workers Must Use Trusted Tenant Context

The operation record should store the tenant identifier verified at creation, and workers resuming later must:

~~~text
trusted operation tenant -> authorize local action/service call
~~~

Never extract tenants from untrusted webhook bodies or client headers to write into another tenant's data.

### 24.3. Step Details Can Leak Sensitive Data

Bad:

~~~json
{
  "phase":"payment",
  "providerToken":"secret",
  "failure":"card 4111... rejected by provider account ...",
  "internalHost":"payment-db.internal"
}
~~~

Status APIs should return only **codes and information needed for legitimate client action**. Keep debug data in protected telemetry with redaction and access controls.

### 24.4. Authorization Can Change While an Operation Runs

Suppose a user's permissions are revoked after an operation was accepted:

- Should the operation continue under the original context?
- Should unexecuted side effects halt?
- Should the user lose read access to status?
- Can an admin/new owner take over?

There is no universal answer; define a **revocation/delegation policy** and test it. Never let an expired token prevent **administrative control or operation cleanup**.

### 24.5. Status Caches Also Require Tenant Scoping

If `GET /operations/OP-81` holds private data, set appropriate cache policies (e.g., `Cache-Control: no-store`). Redis/application cache keys must scope by verified tenant and operation; **shared caches** must never serve ACME's status to BETA.

### 24.6. Webhook and Callback Authentication

Provider callbacks mutate operation state, so:

- Verify signatures/mTLS/credentials per provider.
- Map provider references to genuine existing operations.
- Block replays/tampering per contract.
- Never trust self-declared `tenantId` in payloads.
- Handle duplicate/out-of-order callbacks safely.

If a spoofed callback can flip an operation to `succeeded`, even the cleanest state machine is broken.

## 25. Two-Tier Observability: Customer-Visible vs. Operator-Visible

### 25.1. Customer-Facing Layer

Clients may need:

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"payment_confirmation",
  "updatedAt":"2026-11-27T08:01:00Z",
  "version":9,
  "nextPollAfterSeconds":10
}
~~~

Focus on **outcome, progress, and required actions**, without leaking secrets or internals.

### 25.2. Operator-Facing Layer for On-Call

Operator dashboards may need:

- Step names/states, attempt counts, next retries.
- Queue age and outbox backlogs.
- Provider error categories, latencies, rate limits.
- Correlation IDs, trace IDs, operation IDs.
- Transition history and lease owners.
- Compensation/reconciliation ages.

Dashboard access requires separate permissions. **Never dump full operator diagnostics into public status JSON.**

### 25.3. Correlation IDs Do Not Guarantee Authoritative State

Traces/logs can drop records due to sampling or export failures. The **operation DB** and durable event history determine workflow state. Correlation IDs merely link requests across services.

### 25.4. Structured Logs for Transitions

~~~json
{
  "timestamp":"2026-11-27T08:00:32Z",
  "level":"INFO",
  "service":"order-coordinator",
  "operation_id":"OP-81",
  "correlation_id":"corr-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "transition":"payment_authorization.waiting_external",
  "operation_version":7,
  "attempt":2,
  "reason_code":"PROVIDER_OUTCOME_PENDING"
}
~~~

Never log raw tokens, card numbers, or customer payloads. In multi-tenant setups, enforce log access policies and never trust tenant IDs from client-supplied trace baggage.

### 25.5. Essential Metrics

| Metric/SLI | Question Answered |
| --- | --- |
| `workflow_started_total` | How many valid requests were accepted? |
| `workflow_terminal_total{state}` | Ratio of succeeded/failed/cancelled? |
| `workflow_duration_seconds` | End-to-end duration from accepted to terminal? |
| `workflow_state_age_seconds` | Are operations stuck long in a state? |
| `workflow_step_attempts_total` | Is retry amplification occurring? |
| `workflow_compensation_pending` | Is cleanup work piling up? |
| `outbox_oldest_event_age_seconds` | Is event publishing lagging? |
| `queue_message_age_seconds` | Is the broker/consumer lagging? |
| `reconciliation_backlog` | How many outcomes remain unknown? |

Avoid `operationId`, `orderId`, or `traceId` as **high-cardinality metric labels**. Put those IDs in access-controlled logs, traces, or exemplars.

## 26. Performance and Capacity: Rich Workflow States Do Not Mean Holding Resources Long

### 26.1. Wait Steps Should Release Workers

Never keep a thread running for 30 minutes just awaiting a Payment callback. Persist wait states and schedule wakeups to free CPU/memory.

### 26.2. Status Endpoints Must Handle Polling Load

Consider:

- Efficient indexed lookups by operation ID + tenant.
- Bounded snapshot sizes; do not return full attempt logs on every poll.
- Pagination for history endpoints.
- Conditional GETs where caching policies allow.
- Request rate limits, retry hints, and jitter.

### 26.3. Backpressure When Downstream Slows Down

If Payment slows down:

~~~text
inbound order rate > payment throughput
       -> growing queue
       -> growing operation waiting time
~~~

APIs must not accept unbounded requests if they cannot process them within published limits. Apply admission control, `429`/`503` with `Retry-After`, or per-tenant quotas.

### 26.4. Queue Dwell Time Is Part of User Experience

Do not measure only worker CPU time:

~~~text
workflow total latency =
  queue delay + step execution + external waiting +
  retries/backoff + compensation (if any)
~~~

If a user waits 10 minutes while services consume only 2 seconds of compute, end-to-end latency is still 10 minutes.

### 26.5. Limiting Backlog Accumulation and Cleanup

Long-lived systems need:

- Retention policies for terminal operations/history.
- Dead-letter/reconciliation queues with clear owners.
- Alerts for overdue state age.
- Policy-governed retry/cancel/recovery tools.
- Controlled cleanup of reservation/payment references.

Never delete non-terminal operations solely to reclaim storage without resolving side effects.

## 27. OpenAPI 3.1 Example: Starting, Monitoring, and Cancelling Workflows

This is an illustrative specification for an **Orders API**. The focus is **operation status as a resource** and client-understandable intermediate states. Authorization, idempotency, and transactional side-effect controls must still be implemented at runtime.

### 27.1. Sample Contract

~~~yaml
openapi: 3.1.0
info:
  title: Asynchronous Order Workflow API
  version: 1.0.0
  description: >
    Accepts order creation requests and provides an operation
    resource to inspect multi-system processing step states.

servers:
  - url: https://api.example.com

security:
  - bearerAuth: []

paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Accept order creation workflow
      description: >
        Validates input, authorization and idempotency scope.
        On durable acceptance returns 202 with operation status URL.
        202 does not mean the Order resource is completed.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            examples:
              normalOrder:
                value:
                  customerId: CUS-81
                  items:
                    - sku: BOOK-42
                      quantity: 2
      responses:
        '202':
          description: Order creation operation durably accepted
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
            Retry-After:
              description: Suggested delay before a status poll
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/UnprocessableContent'
        '429':
          $ref: '#/components/responses/TooManyRequests'
        '503':
          $ref: '#/components/responses/Unavailable'

  /v1/order-operations/{operationId}:
    parameters:
      - $ref: '#/components/parameters/OperationId'

    get:
      operationId: getOrderOperation
      summary: Get current durable workflow state
      description: >
        Returns an authorized snapshot. The caller must have
        permission to view the operation within its tenant.
        The result may include intermediate states and failure codes.
      parameters:
        - name: If-None-Match
          in: header
          required: false
          description: Conditional read using an earlier operation ETag
          schema:
            type: string
      responses:
        '200':
          description: Current operation status
          headers:
            ETag:
              description: Validator of this status representation
              schema:
                type: string
            Retry-After:
              description: Suggested next poll delay when not terminal
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '304':
          description: Not modified under conditional request; no body
          headers:
            ETag:
              description: Current representation validator
              schema:
                type: string
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

  /v1/order-operations/{operationId}/cancel:
    parameters:
      - $ref: '#/components/parameters/OperationId'
    post:
      operationId: requestOrderOperationCancellation
      summary: Request cancellation
      description: >
        Accepting cancellation does not guarantee that all
        external side effects have already been reversed.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: false
        content:
          application/json:
            schema:
              type: object
              properties:
                reasonCode:
                  type: string
                  enum: [CUSTOMER_REQUEST, DUPLICATE_INTENT, OTHER]
      responses:
        '202':
          description: Cancellation requested; watch operation status
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer

  parameters:
    OperationId:
      name: operationId
      in: path
      required: true
      description: Opaque operation identifier
      schema:
        type: string
        minLength: 1
      example: OP-81

    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Stable key for one logical intent in a scoped retention window.
        Reuse with incompatible normalized input is rejected.
      schema:
        type: string
        minLength: 8
        maxLength: 255
      example: order-create-intent-81

  schemas:
    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
      additionalProperties: false

    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderLine'
      additionalProperties: false

    OperationStep:
      type: object
      required: [name, state]
      properties:
        name:
          type: string
        state:
          type: string
          enum:
            - not_started
            - running
            - waiting_external
            - outcome_unknown
            - succeeded
            - failed
            - compensating
            - compensated
        attempts:
          type: integer
          minimum: 0

    OperationFailure:
      type: object
      required: [code]
      properties:
        code:
          type: string
        summary:
          type: string
        retryable:
          type: boolean

    OperationResult:
      type: object
      required: [resourceType, href]
      properties:
        resourceType:
          type: string
          enum: [order]
        orderId:
          type: string
        href:
          type: string

    OperationLinks:
      type: object
      required: [self]
      properties:
        self:
          type: string
        result:
          type: string
        cancel:
          type: string

    OrderOperation:
      type: object
      required: [operationId, type, state, version, createdAt, updatedAt, links]
      properties:
        operationId:
          type: string
        type:
          type: string
          enum: [order.create]
        state:
          type: string
          enum:
            - queued
            - running
            - waiting_external
            - requires_action
            - compensating
            - cancelling
            - requires_attention
            - succeeded
            - failed
            - cancelled
        phase:
          type: string
        version:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        finishedAt:
          type: string
          format: date-time
        nextPollAfterSeconds:
          type: integer
          minimum: 1
        steps:
          type: array
          items:
            $ref: '#/components/schemas/OperationStep'
        failure:
          $ref: '#/components/schemas/OperationFailure'
        result:
          $ref: '#/components/schemas/OperationResult'
        links:
          $ref: '#/components/schemas/OperationLinks'

    Problem:
      type: object
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
      additionalProperties: true

  responses:
    BadRequest:
      description: Malformed request or invalid parameters
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Missing or invalid authentication
      headers:
        WWW-Authenticate:
          description: Authentication challenge
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Forbidden:
      description: Caller not authorized for the action or operation
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    NotFound:
      description: Operation not found or not visible
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Conflict:
      description: Conflicting state or incompatible idempotency replay
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    UnprocessableContent:
      description: Semantically invalid creation input
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    TooManyRequests:
      description: Admission limit or rate limit reached
      headers:
        Retry-After:
          description: Retry delay or HTTP-date when supplied
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unavailable:
      description: Service temporarily unable to accept new work
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
~~~

### 27.2. What the Specification Declares

| Operation | Published Details |
| --- | --- |
| POST orders | JSON input, `Idempotency-Key`, 202 + Location, 4xx/503 errors |
| GET operation | Current snapshot, ETag/304, authz and tenant scoping |
| POST cancel | Cancel request command, 202 on accept, 409 on conflict |
| Operation schema | State, phase, steps, version, timestamps, result/failure |
| Security | Bearer authentication across operations |

### 27.3. What the Specification Does Not Automatically Guarantee

- Whether the payment provider actually enforces idempotency.
- Whether the workflow store persists durably before returning 202.
- Whether step transitions use atomic CAS.
- Whether workers respect tenant boundaries.
- Whether `requires_attention` has operational support processes.
- Whether webhooks arrive late or duplicated.

These require **runtime design, downstream guarantees, and behavioral testing**. Never assume a code generator or OpenAPI validator has verified a distributed system.

### 27.4. Error Contracts Differ from Terminal Failures

`POST /orders` can return `422` for semantically invalid JSON **before creating an operation**. Once accepted, if Payment declines later, `GET operation` can return **HTTP 200 with `state:"failed"`** because reading the status resource itself succeeded.

Do not return HTTP 500 on status GETs simply because the **business operation** failed. HTTP 200 delivering a valid snapshot and a `failed` body belong to two different semantic layers.

### 27.5. Evolving Enums Compatibly

Adding `waiting_partner_manual_review` to response statuses can trigger unknown-enum crashes in older generated SDKs. Options:

- Design enum extensibility/unknown handling from day one.
- Use compatibility representations/new versions when meanings shift significantly.
- Test against supported SDK versions.

Never silently change `succeeded` from "paid and shipment created" to "enqueued" within the same contract.

## 28. Case Study: Order Times Out at Payment Yet Still Succeeds

### 28.1. Context

A B2B shop uses the Orders API. Business requirements:

1. Each order creation intent creates at most **one order** when the idempotency key stays constant.
2. Inventory must be reserved and payment confirmed before requesting fulfillment.
3. If fulfillment fails, execute **verifiable compensation**.
4. Clients observe intermediate states and know when to check again.
5. Never disclose Payment provider secrets to clients.

Request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: acme-order-create-81
X-Correlation-ID: corr-order-81
Content-Type: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Retry-After: 3
X-Correlation-ID: corr-order-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"queued",
  "version":1,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:00Z",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

### 28.2. Step 1 — Inventory Reserves Stock

Coordinator claims the operation:

~~~text
OP-81 queued (v1)
   -> running/inventory_reservation (v2)
~~~

Inventory returns a reservation ID:

~~~json
{
  "reservationId":"RSV-81",
  "state":"reserved",
  "expiresAt":"2026-11-27T08:20:00Z"
}
~~~

Coordinator persists the step checkpoint:

~~~json
{
  "operationId":"OP-81",
  "state":"running",
  "phase":"payment_authorization",
  "version":3,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"running","attempts":1},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ]
}
~~~

### 28.3. Step 2 — Payment Times Out with Unknown Outcome

Payment Service sent the request to the provider but lost the response:

~~~text
T+00s: Payment request sent with stable key OP-81:payment
T+03s: HTTP timeout observed
T+04s: Provider may have committed authorization
T+05s: Coordinator persists outcome_unknown
~~~

**Do not do this:**

~~~text
payment request timed out
  -> send a new charge with another key
  -> mark order failed immediately
~~~

**Do this per contract:**

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"payment_reconciliation",
  "version":4,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"outcome_unknown","attempts":1},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ],
  "nextPollAfterSeconds":10
}
~~~

The client knows **not to click buy again**, and continues polling the operation.

### 28.4. Step 3 — Reconciliation Confirms Payment

The coordinator calls the provider reference/query API:

~~~text
Payment lookup by stable operation reference:
  provider_status = authorized
  authorization_id = PAY-AUTH-81
~~~

Checkpoint persisted:

~~~text
OP-81 v4 -> v5
payment_authorization = succeeded
phase = fulfillment_request
~~~

Provider references stay stored backend-side under access controls; clients never need to know them.

### 28.5. Step 4 — Fulfillment Accepts

~~~json
{
  "shipmentRequestId":"SHP-81",
  "state":"accepted"
}
~~~

The coordinator sets `succeeded` only once **invariants** are satisfied:

~~~json
{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"succeeded",
  "phase":"completed",
  "version":7,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:02:15Z",
  "finishedAt":"2026-11-27T08:02:15Z",
  "result":{
    "resourceType":"order",
    "orderId":"ORD-81",
    "href":"/v1/orders/ORD-81"
  },
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"succeeded","attempts":1},
    {"name":"fulfillment_request","state":"succeeded","attempts":1}
  ],
  "links":{
    "self":"/v1/order-operations/OP-81",
    "result":"/v1/orders/ORD-81"
  }
}
~~~

There is no need to wait on Notification Service sending an email if notifications are **best-effort** outside completion criteria.

### 28.6. If Fulfillment Rejects

Alternative branch:

~~~mermaid
sequenceDiagram
    participant O as Coordinator
    participant I as Inventory
    participant P as Payment
    participant F as Fulfillment
    O->>I: Reserve
    I-->>O: Reserved RSV-81
    O->>P: Authorize
    P-->>O: Authorized PAY-81
    O->>F: Create shipment
    F-->>O: Rejected
    Note over O: state=compensating
    O->>P: Void authorization
    P-->>O: Void confirmed
    O->>I: Release reservation
    I-->>O: Release confirmed
    Note over O: state=failed after required cleanup
~~~

If void times out with unknown outcome, state must stay `compensating` or `requires_attention` per policy. **Never return final `failed` implying all side effects were undone** without verification.

### 28.7. If Client Resends POST

The client missed the initial 202 due to a connection drop and retries:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: acme-order-create-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

Following **idempotency policy**, the server returns the same operation or stored outcome without creating a new order or payment intent. If the same key carries a different intent body, reject with 409 per contract.

### 28.8. Observability Without Leaking Data

Public status omits:

~~~text
payment provider access token
raw credit card
supplier internal API hostname
stack trace
exact fraud/risk policy details
~~~

Operators query structured logs via:

~~~text
correlation_id=corr-order-81
operation_id=OP-81
trace_id=<current trace>
event_id=<outbox event>
~~~

Traces may drop spans due to sampling. The **operation store** still determines authoritative business outcome.

### 28.9. Distinguishing Three Truths from the Same Incident

| Source | Observation | Interpretation |
| --- | --- | --- |
| Initial HTTP attempt | Timeout/504 | Client didn't receive response in time |
| Payment trace span | Timeout | Uncertain RPC outcome |
| Final operation store | Succeeded | Workflow completed per source of truth |

From HTTP 504 alone, you cannot conclude "the customer did not place an order." That is why status APIs and idempotency are mandatory parts of the **reliability contract**.

## 29. Contract Test Matrix for Multi-Step Workflows

Tests must verify **states, invariants, side effects, and client behavior**, not just JSON schema matching.

### 29.1. Initiation and Status API Cases

| Case | Stimulus | Expectation |
| --- | --- | --- |
| 1 | Valid POST, worker hasn't run yet | 202, operation persisted durably |
| 2 | Invalid POST body | 400/422 per contract, no invalid operation created |
| 3 | Missing token | 401 with appropriate challenge |
| 4 | User lacks create permission | 403/404 per policy, zero side effects |
| 5 | Retry same key + same intent | No duplicate operation/order created |
| 6 | Same key + different intent | 409 or published conflict error |
| 7 | GET queued operation | 200 with accurate snapshot |
| 8 | GET running operation | Accurate phase/updatedAt/version |
| 9 | GET waiting_external | No fake final success/failure shown |
| 10 | GET succeeded operation | Valid result link; Order queryable per contract |
| 11 | GET failed operation | Structured failure code, zero leaked secrets |
| 12 | GET expired terminal operation | Matches retention/404/410 policy |
| 13 | Conditional GET matching ETag | 304 no body; AuthZ still enforced |
| 14 | POST under overload | Proper admission response, never silently dropped |

### 29.2. State Machine Cases

| Case | Expectation |
| --- | --- |
| 15 | queued → running: valid worker claim |
| 16 | running → waiting_external: pending outcome persisted before releasing worker |
| 17 | waiting_external → running: only upon valid callback/reconciliation |
| 18 | running → succeeded: all required-step invariants met |
| 19 | Failed provider step: proper compensation/retry branch |
| 20 | Unconfirmed compensation: never claims cleanup complete |
| 21 | Succeeded receives stale callback: never reverts to running |
| 22 | Event v8 arrives before v7: projection never regresses state/version |
| 23 | Unknown/new step state: fail-safe, never silently marks success |
| 24 | Operation requiring manual action: client receives permitted action code/link |
| 25 | Best-effort notification fails: does not fail order if contract separates them |

### 29.3. Retry, Crash, and Duplicate Cases

| Case | Expectation |
| --- | --- |
| 26 | Worker crashes before provider call: resumes safely |
| 27 | Worker crashes after provider commit before checkpoint: reconciles/dedups, no duplicate charge |
| 28 | Message redelivery: local side effects not re-applied illegally |
| 29 | Publisher crashes after publish: consumer handles duplicate event |
| 30 | Payment HTTP unknown timeout: never issues new charge with fresh key |
| 31 | Reconciliation shows provider success: step advances to succeeded |
| 32 | Reconciliation shows provider declined: retries/compensates per policy |
| 33 | Retry budget exhausted while outcome unknown: stays unresolved, no fake failure |
| 34 | Lease expires, 2 workers run: CAS/fencing + remote idempotency prevent duplicates |
| 35 | Queue lag breaches SLO: surfaced in states/metrics/alerts |

### 29.4. Cancellation and Authorization Cases

| Case | Expectation |
| --- | --- |
| 36 | Cancel queued: prevents side effects afterward where possible |
| 37 | Cancel while running: state cancelling, cleanup tracked |
| 38 | Cancel races with success: follows policy/consistency without contradiction |
| 39 | Cancel terminal operation: no duplicate side effects |
| 40 | Other-tenant caller GETs operation: denied without leaking state |
| 41 | Caller lacks cancel permission: denied, operation untouched |
| 42 | Forged webhook callback: never transitions state to succeeded |
| 43 | Duplicate/out-of-order callbacks: versions/invariants intact |
| 44 | Cached GET status across users: no cross-tenant data leakage |

### 29.5. Observability and Delivery Cases

| Case | Expectation |
| --- | --- |
| 45 | Transition to waiting_external: logs/metrics suffice for debugging |
| 46 | Prolonged compensation: pending-age alert fires |
| 47 | Event v9 arrives before v8: webhook consumer retains newest state |
| 48 | Webhook lost: GET status still provides accurate state |
| 49 | Broker disconnected: outbox retains event and retries |
| 50 | Tracing backend down: business API does not block synchronously on telemetry |
| 51 | High-volume client polling: rate limits/backoff/throttling work |
| 52 | Operation succeeds while search index lags: client has documented read path/consistency |

### 29.6. Include Positive Controls

If a test only checks "unauthorized GET status returns 404," a server returning 404 to **everyone** still passes. Tests must verify:

~~~text
owner + own operation -> 200
tenant manager + allowed operation -> 200
other tenant + operation -> 403/404 according to contract
anonymous + operation -> 401
~~~

### 29.7. Verify State Remains Untouched After Denials

A denial test must assert **zero side effects**:

~~~text
before:
  operation.version = 7
  paymentCaptureCount = 1
  outboxOrderCreatedCount = 1

unauthorized cancel request
  -> expected 403/404

after:
  operation.version = 7
  paymentCaptureCount = 1
  outboxOrderCreatedCount = 1
~~~

When a valid request returns 202, asserting the 202 response alone is insufficient. Verify the **durable operation record** and recovery path.

## 30. Fault Injection and Race Condition Testing

### 30.1. Inject Faults at Every Boundary

A workflow chain has distinct break points:

~~~text
HTTP ingress
operation DB commit
outbox commit
broker publish
worker claim
provider HTTP request
provider response
step checkpoint commit
status projection
webhook delivery
~~~

Each boundary has its own failure modes. Tests should trigger **crashes/timeouts** both before and after commits at critical boundaries.

### 30.2. Post-Commit Before Response Test

Scenario:

~~~text
1. Payment provider confirms charge
2. Network drops provider response
3. Coordinator records outcome_unknown
4. Worker reconciles by provider reference
5. No second charge is created
6. Operation eventually reaches valid state
~~~

This test is crucial for financial operations; do not test network failures only **before** requests are sent.

### 30.3. Process Restart Test

~~~text
1. POST returns 202 + OP-81
2. Worker starts inventory reservation
3. Kill worker process after reserve confirmed
4. Restart worker with same operation store
5. Recovery identifies reservation reference and continues safely
6. GET /operations/OP-81 stays available
~~~

Do not simulate recovery by wiping the DB; preserve **durable state** and actually restart the process.

### 30.4. Overlapping Workers Test

Two workers receive the same message:

~~~text
Worker A claims v7 -> succeeds
Worker B claims v7 -> CAS fails
Worker A provider step -> may continue
Worker B must not dispatch duplicate side effect
~~~

If side effects happen before CAS, tests catch the flaw. Still, **remote idempotency** remains essential if Worker A crashes right after dispatching.

### 30.5. Cancel/Complete Concurrency Test

Run two threads:

~~~text
Thread 1: FulfillmentAccepted callback
Thread 2: CancelOrder command
~~~

Exercise various arrival/commit orderings and assert terminal states follow policy with **no impossible states**—such as `cancelled` while an un-cancellable shipment went out unrecorded.

### 30.6. Out-of-Order Callback Test

~~~text
PaymentAuthorized(v5)
PaymentReversed(v6)
Replay PaymentAuthorized(v5)
~~~

After replay, state must never revert to `payment_authorized` once the source confirmed reversal per sequence. If the provider lacks versions, test that reconciliation fetches authoritative state.

### 30.7. Retention Test

After operation retention expires:

- Does the client get 404 or 410?
- Is a succeeded `orderId` still queryable?
- How does idempotency key retention differ from operation retention?
- Could an overdue retry trigger a fresh charge?

Contracts must separate these lifespans; never purge operations and idempotency records carelessly so old retries create new charges.

## 31. Operational Playbook When Workflows Get Stuck in Intermediate States

### 31.1. Warning Signs and Alert Thresholds

Example:

~~~text
workflow_state_age_seconds{state="waiting_external"} p99 > 20 minutes
reconciliation_backlog increasing
payment_provider_timeouts increasing
outbox_oldest_event_age_seconds increasing
~~~

Do not alert on `state="waiting_external"` alone if a 15-minute wait is normal. Tie alerts to **expected durations and per-phase SLOs**.

### 31.2. Diagnostic Sequence

1. Identify `operationId`, tenant, phase, version, and last update.
2. Inspect transition history and step checkpoints from durable storage.
3. Look up correlation/trace IDs in logs; check if spans are missing due to sampling.
4. Distinguish **normal waiting** from **stuck workers/queues**.
5. Check outbox backlogs, broker lag, worker leases, and DLQs.
6. For provider timeouts, **reconcile authoritative provider outcomes** before retrying.
7. Check reservation TTLs, compensation deadlines, and lingering side effects.
8. Execute an authorized, audited recovery action.
9. Verify post-recovery state—do not stop just because a command returned 200.
10. Add regression tests and update runbooks.

### 31.3. Common Root-Cause Categories

| Symptom | Possible Cause | Safe Action |
| --- | --- | --- |
| Queued too long | Missing workers or broker lag | Check queues/leases; do not enqueue duplicates blindly |
| Running with unchanging version | Worker crash or deadlock | Inspect leases, restart safely |
| Waiting_external too long | Lost callback or slow provider | Query provider, reconcile |
| Compensating too long | Unconfirmed void/refund/release | Track compensation reference, escalate |
| Requires_action stalled | User/partner hasn't acted | Send policy reminder, clear deadline |
| Succeeded yet missing from list | Read projection/search index lag | Check consistency contract |
| Failed yet reservation persists | Broken or unfinished compensation | Do not declare cleanup complete |

### 31.4. Manual Retries Must Be Controlled Commands

Never let support manually edit the database:

~~~sql
UPDATE order_operations
SET state='succeeded'
WHERE id='OP-81';
~~~

as that bypasses invariants and skips required side effects. Provide an **authorized, audited recovery operation**:

~~~http
POST /internal/operations/OP-81/reconcile HTTP/1.1
Authorization: Bearer <authorized-operator-token>
~~~

This is a hypothetical internal endpoint; during recovery, verify actor, permissions, current state/version, and references. Never expose such endpoints on the public API without strict justification and safeguards.

### 31.5. Do Not Use Trace Status for Final Decisions

Traces may show timeout/ERROR even after a provider committed. The **operation store and authoritative provider state** decide whether a workflow continues, compensates, or needs intervention.

### 31.6. SLOs Must Cover Multiple Dimensions

An API can hit p99 targets on **HTTP request admission** while performing poorly on p99 **workflow completion**. Track at minimum:

- Time from accepted → terminal.
- Ratio of succeeded/failed/needs-attention.
- Count of operations overdue per phase.
- Compensation success rate and cleanup duration.
- Time to reconcile unknown outcomes.
- Status query availability even while workers/downstreams degrade.

## 32. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning 202 without a status URL | Clients have no way to track | Operation resource + Location |
| Returning 201 when merely enqueued | Clients assume Order is created | Distinguish created resource vs. accepted command |
| Only a generic `processing` state | Cannot tell which step is blocked | Meaningful phase/step states |
| Percent completion by step count | Misleading ETAs and wait expectations | Phases, wait reasons, real units |
| Treating HTTP timeout as business failed | Retries duplicate side effects | Outcome unknown + reconcile |
| Using trace ID as operation ID | Trace sampling/retention loses state | Durable operation ID |
| Reusing one retry key across actions | Conflates distinct intended effects | Scope per logical step |
| Claiming exactly-once on redelivering brokers | Duplicate consumer side effects | Dedup + local transactions + remote idempotency |
| Writing DB then publishing without outbox | Lost events or orphaned side effects | Transactional outbox |
| Storing state only in RAM | Progress vanishes on crash | Durable operations/checkpoints |
| Worker leases without fencing | Stale worker writes after expiry | CAS/fencing + remote idempotency |
| Last-arriving callback always wins | State regresses backward | Versioning/reconciliation |
| Setting `succeeded` before required steps confirm | False success | Business invariants |
| Treating compensation as auto-rollback | Refunds/cancels aren't clean undos | Compensation states, reconcile |
| Marking failed while cleanup is unknown | Hides recovery debt | `requires_attention`/`compensating` |
| Treating 202 cancel as already cancelled | Shipments/payments still execute | `cancelling` state and status tracking |
| Terminal operation reverting to running | Late events corrupt state | Versioned transition rules |
| Polling GET re-triggers payment | Reading status causes side effects | Read-only status endpoints |
| Tight polling without jitter | Thundering herd | Retry hints, backoff, quotas |
| Webhooks completely replace status GET | Lost events cannot reconcile | Durable GET snapshots |
| Event v7 overwrites v8 | UI goes backward | Monotonic versioning |
| Best-effort notification fails order success | Conflates separate goals | Isolate secondary workflows |
| Measuring only worker CPU, skipping queue wait | Misses real user latency | End-to-end metrics |
| Changing state enums without testing old SDKs | Client deserialization breaks | Compatibility testing |
| Exposing raw provider errors in status | Leaks secrets/PII | Public error codes and safe summaries |
| Treating hard-to-guess operation IDs as AuthZ | Cross-tenant status disclosure | Tenant/resource permissions |
| Background worker trusts tenantId in message body | Confused deputy | Trusted operation context |
| Deleting state before retention/cleanup | Retries fail to recognize prior intent | Retention aligned with idempotency |
| Attempting distributed SQL across external providers | Unachievable assumptions | Sagas + local transactions |
| Skipping crash-after-remote-commit tests | Financial duplicates in production | Dual-sided commit fault injection |
| Manual SQL update to `succeeded` | Bypasses invariants/audits | Controlled recovery commands |

## 33. Scenario Exercises and Suggested Solutions

### Exercise 1 — What Does 202 Mean?

Client POSTs an order, server returns 202 and an operation ID. Can the UI display "Order Completed"?

**Hint:** No. 202 only means the server accepted the request; the client must track the operation to a succeeded state per contract.

### Exercise 2 — Overall State vs. Step States

Operation is `waiting_external`, Inventory is `succeeded`, Payment is `outcome_unknown`. Is this contradictory?

**Hint:** No. The operation is awaiting Payment verification; step states explain why.

### Exercise 3 — Progress Percentage

Two of three steps finished, while the final step awaits a partner for three days. Should you display 67% and promise one minute left?

**Hint:** No. Show phase/wait reason and show an ETA only if grounded in data.

### Exercise 4 — Terminal States

Fulfillment failed and the refund outcome is unknown. Should you mark final `failed` and delete the operation?

**Hint:** No if the contract requires verified cleanup. Keep `compensating`/`requires_attention` and the reconciliation reference.

### Exercise 5 — Saga Compensation

Payment capture succeeded, shipping request was rejected. Is refunding identical to SQL rollback?

**Hint:** No. Refunds are separate transactions with fees/timeouts/failure risks requiring dedicated states.

### Exercise 6 — Crash After Provider Commit

Worker calls Payment, provider charges card, worker crashes before writing DB. What should happen after restart?

**Hint:** Query/reconcile using the stable provider reference/idempotency key; never blindly dispatch a new payment intent.

### Exercise 7 — Crash Before Publishing Event

Order DB commits, yet `OrderCreated` never publishes. Which pattern reduces lost events?

**Hint:** Transactional outbox: persist state and outbox record in the same local transaction; a publisher reads and dispatches.

### Exercise 8 — Outbox Redelivery

Publisher sends an event then crashes before marking it sent; the event redelivers. What must the consumer do?

**Hint:** Deduplicate/handle idempotently by event ID and business invariants.

### Exercise 9 — Retrying After Timeout

Client retries POST with the same body yet a fresh idempotency key. What is the risk?

**Hint:** Risks creating duplicate operations and side effects; reuse the same key for the same logical intent per contract.

### Exercise 10 — Polling with Side Effects

GET operation status accidentally wakes a worker and re-calls Payment. Is this acceptable?

**Hint:** No. GET status must be a query producing zero business side effects.

### Exercise 11 — Out-of-Order Events

Webhook `succeeded(v9)` arrives before `running(v8)`. What should the client do upon receiving v8 later?

**Hint:** Ignore stale snapshots via monotonic version; GET status if unsure.

### Exercise 12 — Operation vs. Order

An operation fails, yet a draft Order was created and awaits cleanup. Must both resources share the exact same state?

**Hint:** No. Business resources and operations have separate lifecycles, though invariants must align.

### Exercise 13 — Lost Webhook

Client never receives `operation.succeeded`. How can it discover the outcome?

**Hint:** GET the durable operation status rather than relying solely on push events.

### Exercise 14 — Cancelling Mid-Flight

Client POSTs cancel and gets 202 while Payment reversal is still pending. Can UI display "refunded"?

**Hint:** No. Stay in `cancelling`/`compensating` until the outcome is verified.

### Exercise 15 — ETag

GET operation returns ETag v8. Client uses `If-None-Match` and gets 304. Does ETag replace an access token?

**Hint:** No. Server must enforce AuthN/AuthZ before serving conditional responses.

### Exercise 16 — Two Workers

Workers A and B both read operation version 7. How do you stop both from dispatching the same step?

**Hint:** Claim/CAS/fencing plus remote idempotency. Running DB CAS only after calling the provider is too late.

### Exercise 17 — Tenant Isolation

Client ACME learns BETA's operation ID. Because IDs are UUIDs, may ACME GET the status?

**Hint:** No. Authorization depends on tenant/resource relationships, not ID unpredictability.

### Exercise 18 — Exposing `compensating` State to Users

Why is exposing `compensating` better than a generic `processing`?

**Hint:** It clarifies the system is undoing/resolving consequences rather than promising completion, enabling better UI messaging/actions.

### Exercise 19 — Choreography Without a Coordinator

Services emit InventoryReserved, PaymentAuthorized, and FulfillmentAccepted on separate topics. How do you serve consistent GET status?

**Hint:** Build a read projection from events with dedup, ordering/versioning, and published consistency guarantees.

### Exercise 20 — 200 or 500 When Reading a Failed Operation?

An operation is terminally failed; GET status succeeds. Must GET return HTTP 500?

**Hint:** No. 200 with snapshot `state:"failed"` is proper; HTTP GET success differs from business operation outcome.

### Exercise 21 — Completion Time

A worker uses 1 second of CPU while sitting in the queue for 9 minutes. What is the workflow latency?

**Hint:** End-to-end from accepted to terminal includes queue wait, external waits, retries, and CPU: roughly 9 minutes plus processing.

### Exercise 22 — Manual Recovery

Support edits DB state straight to `succeeded` to clear a stuck queue. What goes wrong?

**Hint:** Bypasses invariants, lacks provider proof, and skips audits. Use authorized recovery/reconciliation commands.

### Exercise 23 — Spoofed Callback

A webhook claiming `paymentStatus:"approved"` and `tenantId:"ACME"` arrives without signature validation. May it update the operation?

**Hint:** No. Authenticate callbacks, map provider transaction references, and verify tenant context from trusted records.

### Exercise 24 — Adding an Enum

Server emits `requires_attention`. Older SDKs use closed enums. Is adding this always backward-compatible?

**Hint:** No. Requires contract evolution, unknown-value handling, or versioning/capabilities.

### Exercise 25 — Idempotency Key Retention

Operations persist 30 days while idempotency records expire in 1 hour. What happens if a client retries after 2 hours?

**Hint:** If the same logical intent retries past 1 hour, duplicates risk firing; document retention and support reconciliation/operation lookups.

### Exercise 26 — Best-Effort Secondary Steps

Email delivery fails while all required steps succeeded. Should the Order operation flip to failed?

**Hint:** Not if email is defined as best-effort; track email in an independent secondary workflow.

## 34. Checklist for Designing Multi-Step Workflows with Observable States

- [ ] Define the **business goal** and completion criteria before naming states.
- [ ] Classify steps as **required** vs. **best-effort**.
- [ ] Each step has an owner system, preconditions, outputs, and failure semantics.
- [ ] Choose sync vs. async based on latency, failure/retry profiles, and observability needs.
- [ ] When returning 202, persist durable operations/intents per the reliability contract.
- [ ] Provide `Location`/status URL and operation ID where tracking is required.
- [ ] Distinguish **business resource state, operation state, step state, and attempt state**.
- [ ] State enums have clear meanings—both terminal and non-terminal—with compatibility policies.
- [ ] State machines/transitions, guards, and invariants are reviewed.
- [ ] Avoid a single vague `processing` hiding critical wait points.
- [ ] Avoid unfounded percentages/ETAs during external wait steps.
- [ ] Status snapshots include `state`, `version`, timestamps, and result/failure when relevant.
- [ ] Expose safe error codes without raw provider exceptions/secrets.
- [ ] GET status is strictly read-only, **never re-triggering side effects**.
- [ ] Polling includes retry hints, backoff, jitter, and sensible limits.
- [ ] SSE/webhooks handle reconnects/retries/dedup/ordering; GET status serves for reconciliation.
- [ ] Event versions prevent stale snapshots from overwriting newer states.
- [ ] Choose orchestration/choreography with clear ownership and status-projection capability.
- [ ] Saga compensation is designed as a workflow without assuming ACID rollback.
- [ ] Provide `compensating`/`requires_attention` states when cleanup is uncertain.
- [ ] Cancellation is an authorized command; 202 cancel never promises reversal is already done.
- [ ] Operation states, step checkpoints, and attempt references persist durably.
- [ ] Worker claims, leases, and CAS/fencing prevent concurrent state corruption.
- [ ] Remote side effects use stable idempotency keys and reconciliation.
- [ ] Use transactional outboxes or equivalent to bridge local commits and event publishing.
- [ ] Consumers tolerate duplicate deliveries and out-of-order events.
- [ ] Unknown provider outcomes **never auto-become failed** or trigger fresh payments.
- [ ] Retry budgets, per-step timeouts, and overall deadlines follow explicit policies.
- [ ] Reservation TTLs and compensation deadlines align with workflow durations.
- [ ] Enforce tenant/resource authorization on start, status, cancel, and callbacks.
- [ ] Background workers act strictly within trusted tenant/operation contexts.
- [ ] Status caches never leak data across principals/tenants.
- [ ] Correlation/trace IDs support investigation without replacing operation stores/audits.
- [ ] Metrics cover accepted→terminal latency, state age, queue lag, retries, and compensation.
- [ ] Traces/logs never expose access tokens, PII, or provider secrets.
- [ ] Playbooks exist for stuck queued/waiting_external/compensating operations.
- [ ] Authorized, audited recovery commands exist instead of ad-hoc SQL edits.
- [ ] OpenAPI accurately models 202/200/304/401/403/404/409/422 and request/response bodies.
- [ ] Test matrix covers positive/negative, duplicates, crashes, post-commit timeouts, and cancel races.
- [ ] Tests verify **side effects and authoritative states**, not merely HTTP status codes.
- [ ] Contracts state operation/idempotency retention and read-model consistency.
- [ ] Existing clients are tested before adding/changing state enums or altering `succeeded` semantics.

---

**Remember:** For workflows spanning multiple systems, **HTTP 202 is the starting point for observation, not proof of completion**. Model a **durable operation resource** with a state machine, step states, versions, update timestamps, structured errors, and links to business resources. Choose orchestration or choreography based on ownership boundaries, yet treat **retries, duplicate deliveries, unknown-outcome timeouts, compensation, and cancellation** as normal distributed-systems realities. Clients need to know **which steps finished, what is waiting, when to check next, and when action is needed**, while operators need logs/metrics/traces to recover. **Assign terminal states only once business invariants and cleanup obligations are verified per contract**, never merely because an HTTP call returned.
