# Representing Business Operations That Do Not Fit CRUD

## 1. When business logic is more than create, read, update, delete

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. Resource and URI design help both sides understand managed objects, yet many real-world business processes cannot be fully expressed by the four words **Create – Read – Update – Delete (CRUD)**.

Consider these requirements:

- **Approve** or **reject** a refund request.
- **Reserve inventory** for a shopping cart, with an expiration time and release mechanism.
- **Cancel an order** depending on shipping status and payment policy.
- **Close** an accounting period, then forbid edits to closed vouchers.
- **Capture** an authorized payment, requiring no double-charging.
- **Export a report** running for several minutes and track completion.

Simply using `PUT /orders/{id}` with body `{"status":"cancelled"}` everywhere easily obscures **business intent**, **state transition rules**, **multi-step side effects**, and **execution permissions**.

Conversely, turning every operation into `POST /doSomething` forfeits the benefits of **resource modeling**, URI identification, and HTTP semantics. This lesson presents a balanced approach: **identify the resources and business outcomes first, then choose how to represent the action**.

### Distinguishing three layers

| Layer | Question | Example |
| --- | --- | --- |
| **Resource** | What needs identity, state, and a lifecycle? | `/orders/ORD-42`, `/reservations/RSV-81` |
| **Business operation** | What does the caller want to change or compute? | Cancel order, approve refund, reserve inventory |
| **HTTP representation** | How do method, URI, body, and status express the contract? | `POST /orders/ORD-42/cancellation-requests` |

**Resource-oriented REST does not mean every business operation must be updating a status column.** HTTP also does not prohibit URIs from expressing actions. What matters is a disciplined design with accurate semantics and clean evolvability.

## 2. Start from intent, conditions, and outcomes

Before choosing a URI, describe an operation using these elements:

1. **Intent:** what does the caller want the system to do? E.g., cancel an order, not just "change status".
2. **Target:** which resource does the operation affect? One order or multiple orders?
3. **Preconditions:** who is allowed to call, what must the current state be, is a version condition needed?
4. **Side effects:** which data changes, are there refunds, inventory reservations/releases, emitted events, or partner calls?
5. **Completion boundary:** does a success response confirm the request was accepted or that the operation finished?
6. **Trackable outcome:** is there an ID, URI, progress state, decision history, or audit proof?
7. **Resubmission safety:** if a timeout occurs after the server already processed it, how can the client avoid duplicate execution?

Example description of `CancelOrder`:

> Only the order owner or operations team may request cancellation. Shipped orders cannot be cancelled; unshipped orders may need reserved inventory released, and captured orders may need a refund workflow. Clients need to see whether the request was rejected, is processing, or completed, and must never trigger two refunds on retry.

That description shows a `status` field is **a representation of state**, while `CancelOrder` is **an intent triggering rules and consequences**.

## 3. Three common patterns for representing operations

No single URI style fits every system. Three patterns can be weighed:

| Pattern | Idea | Example | Suitable when |
| --- | --- | --- | --- |
| **A. Resource update** | Modify representation via PUT/PATCH | `PATCH /v1/orders/ORD-42` | Field or status change with clear semantics, needing no separate operation object |
| **B. Create resource representing action/outcome** | POST creates a business entity with URI, state, or history | `POST /v1/orders/ORD-42/cancellation-requests` | Need to track requests, audits, outcomes, or async tasks |
| **C. Explicitly named operation endpoint** | POST to an action endpoint | `POST /v1/orders/ORD-42:cancel` | Specialized action without a natural resource and no need to track a separate action object |

These examples are **illustrative design conventions**. The `:cancel` suffix is not mandatory HTTP action syntax; if chosen, the design team must standardize naming and OpenAPI documentation. Some organizations use `/orders/{id}/cancel` or `/orders/{id}/actions/cancel` instead.

### Practical decision tree

~~~mermaid
flowchart TD
    A["Describe business intent"] --> B{"Is there an outcome/request entity<br/>needing identity and tracking?"}
    B -- "Yes" --> C["POST creates business resource<br/>/orders/{id}/cancellation-requests"]
    B -- "No" --> D{"Only updating resource representation<br/>under clear rules?"}
    D -- "Yes" --> E["PUT/PATCH existing resource"]
    D -- "No" --> F["POST meaningful action endpoint"]
    C --> G["Finalize response, states,<br/>idempotency, and permissions"]
    E --> G
    F --> G
~~~

This decision tree is a **heuristic**, not a substitute for examining side effects, atomicity, status reads, and client needs.

## 4. Pattern A: Updating a resource with PUT or PATCH

For a simple change where the client is allowed to decide the new state, **PUT/PATCH** can express the state update directly.

Example updating an order's delivery note:

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"deliveryNote":"Deliver during business hours"}
~~~

The server checks permissions, version precondition, and editable-field rules, then may respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"

{
  "id":"ORD-42",
  "status":"confirmed",
  "deliveryNote":"Deliver during business hours"
}
~~~

Here, **PATCH** makes sense because the client describes **the changed portion of the representation**. `If-Match` with ETag guards against overwriting a stale version; when the condition fails, **412 Precondition Failed** is the appropriate response.

### When updating status directly makes sense

Suppose a device has an `enabled` attribute toggled by an admin, and the contract defines that action as adjusting solely that attribute:

~~~http
PATCH /v1/devices/DEV-08 HTTP/1.1
Content-Type: application/merge-patch+json

{"enabled":false}
~~~

If disabling a device is purely updating a permitted state without creating a separately tracked request, PATCH can be clear and direct.

### When updating status directly is misleading

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"cancelled"}
~~~

If cancelling an order also requires **releasing inventory, calculating cancellation fees, refunding, and sending notifications**, that endpoint hints that clients can freely write the `status` field. In reality the server must enforce and execute a **rule-governed state transition**.

Having side effects does not automatically make PATCH wrong. However, if consumers need to initiate an **independent workflow** with reasons, outcomes, processing time, and history, modeling it as a separate resource or action can be far clearer.

### PUT and PATCH are not equivalent

- **PUT** requests creating or replacing the state of the resource at the target URI with the sent representation; this method is **idempotent per HTTP semantics**.
- **PATCH** applies a set of changes described in a patch document. PATCH is **not inherently idempotent**; semantics depend on the patch format and server logic.
- **POST** triggers processing according to the target resource's semantics; **not inherently idempotent**.

For instance, a PATCH incrementing `quantity += 1` will increment again on every retry, whereas a PATCH setting `quantity = 5` generally has a stable repeated effect if no other side effects occur.

## 5. Pattern B: Turning an action into a resource with identity

Many business operations naturally produce a **request**, **receipt**, **transaction**, **reservation**, **report export command**, or **job**. In such cases, creating a resource is often the richest and easiest-to-integrate representation.

### 5.1. Cancellation request

~~~http
POST /v1/orders/ORD-42/cancellation-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: cancel-ord42-attempt-1

{
  "reason":"CUSTOMER_REQUEST",
  "comment":"Customer changed delivery address"
}
~~~

If the server **has created a cancellation request resource** with its own identity, even if actual cancellation awaits approval, it can return **201 Created**:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42/cancellation-requests/CR-09
Content-Type: application/json

{
  "id":"CR-09",
  "orderId":"ORD-42",
  "state":"pending_review",
  "reason":"CUSTOMER_REQUEST"
}
~~~

The client can follow up with:

~~~http
GET /v1/orders/ORD-42/cancellation-requests/CR-09 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Here:

- **201** confirms **the cancellation request resource was created**.
- `pending_review` is the **business state of the cancellation request**.
- 201 does **not** mean the order has already finished cancelling.
- If the server merely accepted a background task without **yet creating the corresponding outcome resource**, **202 Accepted** with a contract-defined progress lookup can be considered.

The crucial point is documenting clearly **which object was created** and **what remains pending**.

### 5.2. Refund as a resource

A refund carries an amount, reason, timestamp, status, reconciliation code, and processing history. Therefore it deserves its own identity:

~~~http
POST /v1/payments/PAY-52/refunds HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: refund-pay52-case18

{"amountMinor":250000,"currency":"VND","reason":"RETURNED_ITEM"}
~~~

Example if the system has created **refund request RF-18**:

~~~http
HTTP/1.1 201 Created
Location: /v1/payments/PAY-52/refunds/RF-18
Content-Type: application/json

{
  "id":"RF-18",
  "paymentId":"PAY-52",
  "state":"processing",
  "amountMinor":250000,
  "currency":"VND"
}
~~~

Creating a refund request does not mean funds have reached the customer's account. Clients monitor `state` and handle terminal states per contract. Monetary amounts need clear rules for **minor currency units**, rounding, currency, and partial/multiple refund limits.

### 5.3. Inventory reservation as an independent resource

Instead of an endpoint directly decrementing stock counts:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: application/json

{"sku":"BOOK-42","quantity":2,"orderId":"ORD-42"}
~~~

The system can return `/v1/inventory-reservations/RSV-81` with `expiresAt`, `state`, and a release mechanism. This model clarifies that **a reservation has its own lifecycle**: created, expired, consumed, or released.

### 5.4. Jobs for long-running tasks

Report exports rarely fit a synchronous request lasting several minutes:

~~~http
POST /v1/report-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: report-2026-11-tenant81

{"reportType":"monthly-sales","period":"2026-11"}
~~~

If the job resource is durably stored, a **201** response can return `Location: /v1/report-jobs/JOB-19` and `state: queued`. If the API merely confirms the request was **accepted for processing** without creating a resource immediately, it can return **202** with a status monitor URI where appropriate.

Example querying the job:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"JOB-19",
  "state":"succeeded",
  "resultUrl":"/v1/reports/REP-19"
}
~~~

A **successful job GET** can return 200 even when the body contains `state: failed` for the earlier background task. HTTP status describes **the outcome of the GET request**, while `state` describes **the business outcome of the job**.

## 6. Pattern C: Operation endpoints with explicit verbs

Not every action needs its own request resource. When the business action is a clear command, **POST to an action endpoint** can be used.

Example:

~~~http
POST /v1/invoices/INV-81:finalize HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: finalize-inv81-1

{"expectedVersion":7}
~~~

If finalizing the invoice finishes immediately and the API wants to return the new representation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "invoice-v8"

{"id":"INV-81","state":"finalized","version":8}
~~~

Or if the operation finishes and no body is needed, **204 No Content** is a fitting choice.

### Advantages

- Operation name expresses **intent**: `finalize`, `approve`, `reject`, `publish`.
- Provides a dedicated place to enforce action-specific permissions and validation.
- Allows specifying tailored inputs like `reason`, `approvalCode`, or `expectedVersion`.
- Prevents clients from arbitrarily writing states that only the server has authority to determine.

### Limitations

- Easy to spawn many inconsistent paths without naming conventions.
- POST is not inherently idempotent; retries must be explicitly designed.
- Action history is harder to query if the server does not create a separate resource/result.
- When an action runs long, status tracking must be added rather than making clients wait indefinitely.

### How to name action URIs?

Pick one convention and apply it consistently:

| Convention | Example |
| --- | --- |
| Action suffix | `POST /v1/invoices/INV-81:finalize` |
| Action segment | `POST /v1/invoices/INV-81/finalize` |
| Action group | `POST /v1/invoices/INV-81/actions/finalize` |

Never arbitrarily mix all three in one API. With `/finalize` segments, documentation must clarify it is a **POST processing target**, not necessarily a GET-able resource. Pay attention to routing and special characters when using colons `:`; not every framework or gateway parses routes identically.

## 7. Choosing between status updates and state-transition execution

An application may read an order with:

~~~json
{
  "id":"ORD-42",
  "state":"awaiting_payment",
  "totalMinor":450000,
  "currency":"VND"
}
~~~

Yet if the client sends `{"state":"paid"}`, does that mean the server verified funds were actually collected? No. **Stored state** should be the result of a valid action, not an arbitrary string chosen by the client.

### State machine model

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> paid: capture payment
    confirmed --> cancelled: cancel
    paid --> fulfilling: start fulfillment
    fulfilling --> shipped: dispatch
    shipped --> delivered: confirm delivery
~~~

The diagram illustrates one order flow; not every system shares the same states or cancellation policies. For each transition, specify:

- Valid **From state → to state**.
- **Who can execute** and what verification conditions apply.
- Whether the **operation can be retried** without generating new side effects.
- Additional **input data**: reason, verification code, version, payment details.
- **Side effects**: emitting events, reserving/releasing stock, calling carriers.
- **Outcome**: immediate completion, pending, or rejected.

Example transition table:

| Operation | Allowed states | Outcome | What must be guaranteed |
| --- | --- | --- | --- |
| `ConfirmOrder` | `draft` | `confirmed` | Validate order data |
| `CancelOrder` | `draft`, `confirmed` | `cancelled` or `cancellation_pending` | Authorized, no duplicate stock release/refund |
| `CapturePayment` | `authorized` | `captured` | Never charge twice |
| `DispatchShipment` | `ready_to_ship` | `shipped` | Proof of dispatch, no duplicate shipping labels by accident |

When updating a `state` field alone cannot express all these rules, an **action endpoint** or **transaction/request resource** is usually clearer.

## 8. Designing methods and status codes around real outcomes

When introducing a new URI, pick the **HTTP method** by semantics rather than merely whether the operation name sounds like CRUD.

| Situation | Typically suitable method/response | Meaning |
| --- | --- | --- |
| Read status of an approval request | **GET** → **200 OK** | Query must not intentionally cause business mutations |
| Edit resource attributes | **PATCH/PUT** → **200/204** | Change completed, with/without representation |
| Create refund request with new ID | **POST** → **201 Created** | Request resource exists; can provide `Location` |
| Run action finishing immediately, return result | **POST** → **200 OK** | Action completed and has body |
| Run action finishing immediately, no body needed | **POST** → **204 No Content** | Action completed, no response body |
| Task request accepted to run later | **POST** → **202 Accepted** | Does not yet commit that task finished |
| Target missing or unauthorized | **404/403** per policy | Invalid resource/permissions per contract |
| State transition conflicts with current state | **409 Conflict** | Current state disallows the request |
| `If-Match` precondition mismatch | **412 Precondition Failed** | Client needs to re-read version |
| Syntactically valid data failing validation rules | **422 Unprocessable Content** or agreed code | Client must fix input |

**201 differs from 202:** If the server has **created a request/operation resource**, 201 describes creating that resource, even if the underlying business process is still `pending`. If it merely accepted the request without completing the work, 202 expresses acceptance for processing. The API must clarify **which resource was created**, rather than using the two codes arbitrarily.

**204 has no body.** If returning JSON `{"success":true}`, pick an appropriate response with a body, typically 200.

### Never place mutating actions on GET

Example to avoid:

~~~http
GET /v1/orders/ORD-42/cancel HTTP/1.1
Host: api.example.com
~~~

Per HTTP semantics, **GET is safe**: clients, caches, prefetchers, or crawlers may send GET expecting no user-requested state changes. A `GET /cancel` URI that cancels an order is dangerous. Use a POST action or create a cancellation resource; if you only need to check cancellation eligibility, GET can return **cancellability info** without executing cancellation.

## 9. Inputs and bodies for business operations

URIs should identify the **target** and **primary intent**; bodies carry necessary business parameters. Do not stuff large payloads or sensitive data into query strings.

Example approving an application:

~~~http
POST /v1/applications/APP-84:approve HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: approve-app84-rev2
If-Match: "application-v12"

{
  "decisionReason":"DOCUMENTS_VERIFIED",
  "reviewerNote":"Information verified"
}
~~~

The contract should specify:

| Field/condition | Must be finalized |
| --- | --- |
| `decisionReason` | Valid values, meaning of each reason code |
| `reviewerNote` | Max length, whether PII is permitted |
| `If-Match` | Whether the approved version matches what was just reviewed |
| `Idempotency-Key` | Scope, key retention period, duplicate-key handling |
| Approval permissions | Which role/scope can approve this application |
| Outcome | Approved immediately or sent to another verification step |

### URI caution for sensitive operations

Never put **tokens, OTP codes, card numbers, passwords, secret keys, or private info** into paths/queries, because URIs can appear in logs, browser history, or observability systems. Sensitive data must traverse authenticated, protected channels; bodies are not automatically safe without TLS and proper access control.

## 10. Idempotency and failures after server processing

An operation such as **approve**, **close period**, **reserve stock**, or **capture payment** may have already succeeded before the client receives the response. When a gateway times out, automatically resending POST as a fresh request can trigger side effects a second time.

### Payment capture scenario

~~~mermaid
sequenceDiagram
    participant C as OrderService
    participant A as Payment API
    participant P as Payment Provider
    C->>A: POST /payments/PAY-52:capture (key K)
    A->>P: Capture transaction
    P-->>A: Capture succeeded
    A--xC: Response lost
    C->>A: Retry with key K
    A-->>C: Return result for same intent
~~~

For this diagram to work reliably, both the Payment API and the payment provider must genuinely support **deduplication identifiers** or transaction lookup. Sending an idempotency header alone does not create that guarantee.

### Minimum rules

1. **One intent = one stable key**: clients keep the same `Idempotency-Key` or `clientRequestId` when retrying the same operation.
2. **Key scope**: separate by tenant, consumer, operation, and resource to avoid returning the wrong result.
3. **Do not reuse keys with different payloads**: the server should detect and return an error per contract.
4. **Concurrency handling**: two simultaneous requests with the same key must not slip past a non-atomic check and create duplicate side effects.
5. **Persist results and states**: the server needs a sufficiently reliable data boundary to look up prior executions.
6. **Bounded retries**: deadlines, backoff, jitter, and outcome-verification mechanisms must be defined.

For operations that are idempotent per HTTP semantics, responses **need not be byte-for-byte identical** across calls. For example, a creating PUT can return 201 the first time and 200/204 when reapplied; idempotency refers to **the intended effect**.

### When the same command has already triggered side effects

If `ApproveApplication` triggers sending emails, writing audit logs, and emitting events, retries must not send duplicate emails or write duplicate business audit rows. Depending on architecture, use **operation IDs**, unique constraints, transactional outbox, and consumer deduplication. A single database transaction does not automatically govern external systems.

## 11. Long-running workflows and asynchronous processing

Some operations do not fit CRUD because they are **multi-step workflows**, not short atomic operations:

~~~mermaid
flowchart LR
    R["Cancellation request"] --> V["Validate preconditions"]
    V --> I["Release inventory reservation"]
    I --> P["Process refund"]
    P --> N["Notify and finish"]
~~~

If this takes minutes, do not hold an HTTP connection open waiting for the whole workflow. Create an **operation resource**:

~~~http
POST /v1/orders/ORD-42/cancellation-requests HTTP/1.1
Content-Type: application/json

{"reason":"CUSTOMER_REQUEST"}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-42/cancellation-requests/CR-09
Content-Type: application/json

{
  "id":"CR-09",
  "state":"processing",
  "orderId":"ORD-42"
}
~~~

Subsequently:

~~~http
GET /v1/orders/ORD-42/cancellation-requests/CR-09 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"CR-09",
  "state":"succeeded",
  "resultingOrderState":"cancelled"
}
~~~

The contract must publish:

- Which states exist: `queued`, `running`, `succeeded`, `failed`, `cancelled`...
- When results can be read, polling approach, retention period of the operation resource.
- If a failure occurs mid-way, whether compensation/reconciliation or manual intervention applies.
- Whether retrying creation spawns two workflows.
- Which webhooks/events consumers receive, and whether they can drop, duplicate, or arrive out of order.
- Whether a success response confirms **request created**, **accepted**, or **entire business workflow completed**.

**HTTP status codes and workflow states are two different layers.** For example, `GET .../CR-09` receiving HTTP 200 with `"state":"failed"` means **the GET request succeeded**, while the prior workflow failed.

## 12. Batch processing and multi-resource operations

Many business processes act on a **set of resources**: approve 500 applications, lock 2,000 accounts, sync 10,000 SKUs, or reprice multiple items.

A suitable pattern is creating a **batch operation**:

~~~http
POST /v1/batch-approval-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: approve-batch-2026-11-27

{
  "applicationIds":["APP-81","APP-82","APP-83"],
  "reason":"POLICY_CHECK_PASSED"
}
~~~

If the job resource was created, a 201 response can return `Location: /v1/batch-approval-jobs/JOB-44`. Clients query status and per-item results:

~~~json
{
  "id":"JOB-44",
  "state":"completed_with_errors",
  "total":3,
  "succeeded":2,
  "failed":1,
  "results":[
    {"applicationId":"APP-81","state":"approved"},
    {"applicationId":"APP-82","state":"approved"},
    {"applicationId":"APP-83","state":"rejected","reason":"OUTDATED_VERSION"}
  ]
}
~~~

The results above are **API-defined business data structures**, not standard HTTP statuses. Clarify **atomicity**: does the whole batch succeed or roll back, or is partial success allowed? Are there batch size limits, processing order, quotas, permissions, and per-item retry rules?

Do not default to **207 Multi-Status** for every batch API; that code carries specific WebDAV semantics and is usually unnecessary once the API models batch results cleanly via a job resource and JSON schema.

## 13. URI models should not mirror database schemas

The goal of URI design is providing **stable, understandable identifiers for consumers**, not exposing internal table names.

### 13.1. Examples to prefer

| Need | Suggested representation | Explanation |
| --- | --- | --- |
| View order | `GET /v1/orders/ORD-42` | Order resource with ID |
| Update note | `PATCH /v1/orders/ORD-42` | Representation update |
| Submit cancellation request | `POST /v1/orders/ORD-42/cancellation-requests` | Request has identity, state, and history |
| View cancellation request | `GET /v1/orders/ORD-42/cancellation-requests/CR-09` | Track operation resource |
| Capture authorized payment | `POST /v1/payments/PAY-52/captures` | Capture record may need reconciliation |
| Close accounting period | `POST /v1/accounting-periods/PER-11:close` | Clear command if no separate task resource is needed |
| Export report | `POST /v1/report-jobs` | Long-running job with state and result |
| View generated report | `GET /v1/reports/REP-19` | Output resource with its own URI |

These paths are **illustrative options**. In real designs, enforce consistent singular/plural naming, versioning, hierarchy, and canonical URIs.

### 13.2. Short, stable, state-independent URIs

Avoid URIs like `/orders/pending/ORD-42` if orders can transition to `shipped`, because state changes will force path changes or leave old URIs confusing. `/orders/ORD-42` identifies the order stably, while the body expresses current state.

### 13.3. Nest only when relationships are genuinely meaningful

`/orders/ORD-42/cancellation-requests/CR-09` shows the cancellation request belongs to that order. Yet if cancellation requests must be retrieved independently across multiple systems, a canonical URI like `/cancellation-requests/CR-09` can be issued, expressing the order relationship via `orderId` or a link.

Do not build deep paths like:

~~~text
/companies/{companyId}/branches/{branchId}/customers/{customerId}/orders/{orderId}/actions/{actionId}/attempts/{attemptId}
~~~

simply because tables have foreign-key relationships. Overly deep URIs break easily when organizational structure shifts and make resources hard to reuse from other contexts.

## 14. Discoverability: letting clients know which actions are valid

A multi-state API can help consumers understand **which actions are currently permitted** rather than forcing them to guess from state strings.

Example representation with action links:

~~~json
{
  "id":"ORD-42",
  "state":"confirmed",
  "links":{
    "self":"/v1/orders/ORD-42",
    "cancellationRequests":"/v1/orders/ORD-42/cancellation-requests"
  },
  "availableActions":["request_cancellation"]
}
~~~

`availableActions` here is an **API-defined custom field**, not an automatic HTTP mechanism. Returning links and available actions helps UIs display valid options, yet **the server must still check permissions and state at execution time**. Previously read data may be stale, and two clients may act simultaneously.

Never rely on the UI as the sole place blocking invalid operations: another client can always call the endpoint directly.

## 15. Security, reliability, performance, and compatibility

### 15.1. Action-level security

Someone permitted to **read an order** is not necessarily permitted to **cancel an order** or **issue a refund**. Putting actions inside an overly broad generic write endpoint risks allowing unintended edits to sensitive fields.

For each operation, specify:

- Authentication and specific scopes/roles.
- Authorization by **resource and tenant**; never treat IDs in URIs as proof of permission.
- Which parameters clients may supply and which fields only the server computes.
- Audit trail: who requested, who approved, reason, timestamp, and outcome.
- Replay protection, anti-tampering, secret protection, and rate limits on sensitive actions.

### 15.2. Reliability and consistency

An operation may mutate multiple systems. For example, closing an order and refunding via a payment provider do not share one database transaction. Publish **success boundaries**, intermediate states, idempotency, reconciliation, and compensation on failures.

Never let a client timeout lead to assuming "the server did nothing". For operations with side effects, provide a mechanism to **look up outcomes by operation ID or request ID** when responses are lost.

### 15.3. Performance

A complex business operation may take long due to downstream steps. Setting short timeouts while keeping HTTP requests synchronous until expiry does not make work faster. Consider:

- Returning **202** when merely accepting for later processing, with clear tracking.
- Creating a job resource with **201** if the job exists immediately.
- Using bounded **batches** instead of thousands of tiny requests where appropriate.
- Separating **acceptance latency** from **business completion time** and data freshness.
- Enforcing quotas, bounded queues, and backoff to prevent retry storms.

### 15.4. Compatibility as the API evolves

Switching from `PATCH /orders/{id}` to an action endpoint can be a **breaking change** for older clients. Determine:

1. Can the old endpoint remain active during a transition window?
2. Will changing status code from 200 to 202 mislead clients into thinking the action finished?
3. Will adding new states like `pending_review` break old client logic?
4. Are new operation versions, schemas, SDKs, or integration docs needed?
5. Are redirects/deprecations safe for POST requests with side effects?

Versioning and compatibility management **include business semantics**, not merely JSON field renames.

## 16. Complete example: designing a refund approval API

### 16.1. Context

A customer submits a refund request; the finance team reviews, approves, or rejects it. A request carries an amount, reason, status, approver, and separate history.

**Resources:**

~~~text
GET  /v1/refund-requests/RR-91
GET  /v1/refund-requests/RR-91/decisions
POST /v1/refund-requests/RR-91/decisions
GET  /v1/refund-requests/RR-91/decisions/DEC-27
~~~

In this design, making a **decision** is modeled as a `decision` resource, giving it its own audit record and ID.

### 16.2. Making a decision

~~~http
POST /v1/refund-requests/RR-91/decisions HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: decision-rr91-20261127
If-Match: "refund-request-v3"

{
  "outcome":"approved",
  "reasonCode":"MERCHANDISE_RETURNED"
}
~~~

If the decision has been saved as a resource:

~~~http
HTTP/1.1 201 Created
Location: /v1/refund-requests/RR-91/decisions/DEC-27
Content-Type: application/json

{
  "id":"DEC-27",
  "refundRequestId":"RR-91",
  "outcome":"approved",
  "state":"recorded"
}
~~~

**A created decision record** does not necessarily mean the external refund transaction has completed. If approval kicks off a refund workflow, add a `refund resource` or operation status for tracking.

### 16.3. Error scenarios

| Situation | How contract should handle |
| --- | --- |
| Request missing `outcome` | 400/422 with documented validation errors |
| Caller lacks approval permission | 403; do not disclose sensitive data |
| Request was already approved earlier | 409 or return idempotent result for same key per policy |
| `If-Match` mismatch | 412; client must re-read the request |
| Timeout after decision recorded | Retry with same key or query decision ID, avoiding duplicate decisions |
| External refund provider fails | Track workflow and reconcile; do not declare refund completed without proof |

### 16.4. Integration tests to include

- Two concurrent approvers produce only a valid outcome per concurrency rules.
- Client retry after a lost 201 response creates no duplicate business decision.
- A user allowed to read the request without approval permission cannot invoke POST.
- An "approved" decision is not treated as refunded funds while the payment transaction is still processing.
- Responses are verified for status, headers, schemas, and business boundaries.

## 17. Common design mistakes

| Practice | Problem | Improvement |
| --- | --- | --- |
| `GET /orders/{id}/cancel` mutates order | GET has safe semantics and may be auto-invoked | Use POST action or cancellation request resource |
| `PATCH {"state":"paid"}` without payment verification | Clients self-declare state without proof | Use capture/confirm operation and return server-verified state |
| `POST /execute` with body `{"action":"x"}` for all operations | Conflates permissions, schemas, and outcomes | Separate methods/URIs by domain and specific action |
| `POST /cancel` without clear order ID in URI/body | Ambiguous operation target | Use URI naming target resource or body with validated identifier |
| Returning 200 immediately upon queuing a job, with no status monitor | Clients mistakenly assume processing finished | Return 202 or appropriate job resource, document tracking |
| Returning 201 without stating which resource was created | Clients do not know where to continue | Supply Location and clear schema/ID |
| Blindly auto-retrying POST with side effects infinitely | Causes duplicate transactions and load amplification | Idempotency, state tracking, bounded retries |
| Using one `status` field with dozens of undocumented values | Clients cannot tell transitions or error handling | Define state machine and per-operation contracts |
| Overly deep nested URIs mirroring table relations | Hard to maintain, URIs break when internal layouts change | Choose stable URIs and truly meaningful relationships |

## 18. Self-check exercises

**Exercise 1 — Toggling notifications.** A user has an `emailNotificationsEnabled` field; toggling merely sets true/false. Choose resource update or separate action?

**Exercise 2 — Order cancellation with refund.** A client requests order cancellation and the refund workflow may take minutes. How do you design URI, request body, response, tracking ID, and retry handling?

**Exercise 3 — Application approval.** Why might letting clients PATCH `state: approved` directly fail to express the business logic? When should a `decision` resource exist?

**Exercise 4 — POST and GET.** A developer proposes `GET /v1/invoices/INV-81/finalize` so it is "easy to test in a browser". What is wrong with HTTP semantics here?

**Exercise 5 — Batch.** An API approving 1,000 applications returns 202. What additional contract details do clients need to know which applications succeeded or failed?

### Solution hints

1. **PATCH** on the attribute can suffice if there is no independent workflow and the server verifies permissions.
2. **POST /orders/{id}/cancellation-requests** can create a request with an ID/Location to track status; use an **idempotency key** and refund reconciliation. If merely accepting work, 202 needs a status monitor.
3. Approval may require permissions, evidence, history recording, concurrency handling, and downstream effects. `decision` fits when needing to audit/query decisions as separate objects.
4. GET must be **safe**, never intentionally causing business side effects like finalizing an invoice. Use POST or a suitable resource model.
5. Requires an **operation/job ID**, lookup endpoint, terminal states, and per-application results; clarify partial-success handling, retries, and idempotency.

## 19. Pre-publication API contract checklist

- [ ] **Business intent, target, preconditions, side effects, and final outcome** are described.
- [ ] Intentional choice made among **resource PUT/PATCH**, **POST creating request/transaction resource**, and **POST action endpoint**.
- [ ] GET/HEAD are never used to perform intentional business mutations.
- [ ] URIs are stable, clear, consistently named, and avoid exposing unnecessary DB structure.
- [ ] States and transition rules are documented, with matching server validation and authorization.
- [ ] Status codes **200/201/202/204** align with **execution boundaries**; response bodies/`Location` match contract.
- [ ] Errors **409**, **412**, **422**, **429**, and server errors are used appropriately with clear recovery info.
- [ ] Operations with side effects support **idempotency or result verification**, especially on timeouts.
- [ ] Long workflows, batch tasks, partial results, and error recovery are accounted for.
- [ ] Contract specifies security, latency, quotas, payload limits, and operational observability requirements.
- [ ] Changes to URIs, behavior, statuses, and schemas have a **version compatibility** plan.
- [ ] Concurrency, lost responses, retries, access control, and post-mutation failures are tested.

---

**Remember:** when business logic does not fit CRUD cleanly, **model intent and outcomes** first before choosing URIs. **PATCH/PUT** suits rule-governed representation changes; **POST creating a resource** suits requests, transactions, or jobs with identity and lifecycle; **POST actions** suit specialized commands needing no separate operation resource. A solid integration contract combines **HTTP semantics, business state, security, idempotency, and outcome tracking** so consumers understand what happened and can recover safely from failures.
