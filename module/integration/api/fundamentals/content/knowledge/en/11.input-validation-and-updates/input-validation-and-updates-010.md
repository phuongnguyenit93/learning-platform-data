# Validating and Publishing Disallowed State Transitions

An API receiving an update request that is valid JSON is not necessarily permitted to execute that update. For example, transitioning an order from **draft** to **confirmed** may be valid, whereas jumping directly from **draft** to **delivered** skips multiple business steps. Likewise, canceling an already-delivered order may require a dedicated return workflow instead of editing the **status** field.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a communication contract between systems. Therefore, the contract must specify **states**, **allowed state transitions**, **execution preconditions**, **error responses on rejection**, and **how concurrent requests are handled**. Client-side UI checks alone are insufficient: every integrating system must be validated by the server under the exact same rules.

## 1. States and State Transitions Are Part of the Contract

A **state** describes a resource's current lifecycle stage; a **state transition** is an operation changing that stage according to business rules. A property named **status** is merely a representation of state. The real meaning lies in the transition rules committed by the API.

Suppose an order management system has five states:

| State | Business meaning | Example next actions |
| --- | --- | --- |
| **draft** | Order is still being edited | Confirm or cancel |
| **confirmed** | Order has been accepted for processing | Start shipping or cancel if still eligible |
| **shipping** | Order has been handed over to the carrier | Mark delivered |
| **delivered** | Order delivery completed | No ordinary state transitions in this model |
| **cancelled** | Order has been canceled | No ordinary state transitions in this model |

This is an **illustrative model**, not a mandatory lifecycle for every order system. Real systems may track payment, refund, return, failed delivery, or hold states; separate those into appropriate states or workflows instead of cramming every meaning into one field.

State diagram:

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> shipping: start_shipping
    confirmed --> cancelled: cancel
    shipping --> delivered: mark_delivered
    delivered --> [*]
    cancelled --> [*]
~~~

Each arrow represents **one model-permitted transition**. Arrows do not depict every business precondition: **confirmed → shipping** can still be rejected if warehouse fulfillment conditions are not yet met.

### 1.1. State Transition Table

A state transition table helps designers, developers, testers, and integrators share the exact same understanding:

| Current state | Action | Target state | Additional conditions |
| --- | --- | --- | --- |
| **draft** | **confirm** | **confirmed** | At least one line item, valid pricing, complete shipping address |
| **draft** | **cancel** | **cancelled** | Caller has permission to cancel order |
| **confirmed** | **start_shipping** | **shipping** | Payment/warehouse prerequisites completed per policy |
| **confirmed** | **cancel** | **cancelled** | Not yet handed over to shipping and caller has permission |
| **shipping** | **mark_delivered** | **delivered** | Valid delivery confirmation |
| **delivered**, **cancelled** | Any action above | No transition | Terminal states in this example model |

Pairs absent from the table must be handled per published rules. For example, **draft → shipping**, **shipping → draft**, and **delivered → cancelled** are disallowed transitions in this model. To support exceptions such as returns or refunds, the API should provide **dedicated operations** with their own preconditions and history.

### 1.2. Distinguishing “No Arrow Exists” from “Preconditions Not Met”

Both situations cause an update to be rejected, yet carry different meanings:

- **Undefined transition:** The order is **draft**, and the client requests **mark_delivered**. No such direct transition exists in the lifecycle.
- **Defined transition with unsatisfied guard:** The order is **confirmed**, and the client requests **start_shipping**, yet inventory has not been reserved in the warehouse. The transition is supported, though current prerequisites are unmet.

A **guard** is a condition that must hold before a transition executes. Guards may depend on resource fields, caller permissions, related resources, time, or external system outcomes. Error codes and remediation hints should help clients distinguish these two cases.

## 2. What the Server Must Verify Before Transitioning

Transition validation is one step in the request verification chain. Checking only that **status** belongs to a valid value set is never enough.

| Check layer | Question | Example |
| --- | --- | --- |
| **Syntax and schema** | Is JSON readable, with right field types and formats? | **status** must be a string; payload contains no unknown fields if forbidden |
| **Domain values** | Is the state or action name supported? | Reject **status: "teleported"** |
| **Authentication & authorization** | Who is calling, and may they act on this resource? | Buyer cannot mark an order delivered |
| **Source state** | Is the action allowed from the current state? | Cannot **confirm** when order is already **cancelled** |
| **Business conditions (guard)** | Are the resource and related systems ready? | Cannot ship when address or stock is invalid |
| **Version and concurrency** | Did the resource change since the client's last read? | Request carries **If-Match** but ETag is stale |
| **Integrity and side effects** | Can the transition commit consistently and emit events at the right time? | Never emit shipping events when the state update fails |

Exact check order may vary by security policy. For instance, an API may hide unauthorized resources behind **404 Not Found**. However, **every update path must enforce all relevant invariants**; never rely solely on hiding buttons in the UI.

An **invariant** is a condition the system must continuously uphold—for example, “an order in **shipping** must have at least one valid carrier handoff record”. Guards check eligibility to start an operation; invariants must remain true after the transaction completes.

### 2.1. Do Not Trust Client-Declared State

A client might send:

~~~json
{
  "expected_status": "draft",
  "target_status": "confirmed"
}
~~~

**expected_status** is merely what the client expects, not proof the order is currently **draft**. The server must read the current state from the authoritative source and validate it at write time. If two actors concurrently confirm and cancel an order, checking at request start followed by an unconditional write produces corrupted results.

### 2.2. Action Permissions Do Not Mean Direct `status` Edit Rights

An account allowed to edit a shipping address while an order is **draft** is not automatically allowed to send **status: "delivered"**. Update contracts should state clearly which fields are directly editable and which business actions require dedicated endpoints.

## 3. Publishing State Transitions in API Design

Two styles are common; choose consistently per business domain:

### 3.1. Business Action Endpoints

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"expected_version": 7}
~~~

The **confirm** endpoint explicitly expresses the action, letting the server check guards, record history, and trigger post-confirmation workflows. **expected_version** is an **application-contract-defined** precondition: the server proceeds only if the order version is still 7. If an API chooses another mechanism, the body can change or be omitted. URI naming is a design choice, not an HTTP mandate.

Example success response on confirmation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "version": 8,
    "confirmed_at": "2026-11-27T08:00:00Z"
  }
}
~~~

If the action creates a new sub-resource, such as a shipment request, the API can also represent the outcome via that resource and return the matching HTTP status. If work is accepted yet unfinished, use an async contract like **202 Accepted** with a tracking resource rather than reporting **delivered** before delivery happens.

### 3.2. State Updates via PATCH

Some APIs use:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{"status": "confirmed"}
~~~

This can fit if the API defines **status** as PATCH-updatable and still enforces all guards. Content-Type **application/merge-patch+json** carries specific JSON Merge Patch semantics; do not use it for arbitrary bodies without following that contract. Because the PATCH target URI is **/v1/orders/ord_901**, **If-Match** can be checked directly against the order ETag returned by GET on the same URI.

**Note on HTTP preconditions:** **If-Match** is evaluated against the representation of the **target resource of the request**. When sending **POST /v1/orders/ord_901/confirm**, the target URI is **/confirm**; you cannot assume an ETag from **GET /v1/orders/ord_901** serves as a standard HTTP precondition for a different URI. That is why the action endpoint example above uses **expected_version** and must publish its own semantics. For PATCH on the order resource itself, standard HTTP **If-Match** works directly.

| Criterion | **POST /orders/{id}/confirm** | **PATCH /orders/{id}** |
| --- | --- | --- |
| Primary meaning | Specific business action | Updating resource state or fields |
| Action-specific inputs | Easy to express, e.g., cancellation reason | Requires clear update schema and semantics |
| State control | Checked per action | Must still enforce identical rules |
| Risk when misused | Endpoint sprawl if too many tiny actions | Easily turns into arbitrary **status** editing without guards |

**Do not let clients write any status value merely because the schema declares status as an enum.** Enums validate the value set, not valid transition arrows or update-time preconditions.

## 4. Returning Structured Errors When Transitions Are Disallowed

Messages like **"Cannot update"** are too vague for clients to decide whether to reload, fix inputs, or contact an admin. A good error contract distinguishes **invalid transitions**, **unmet guards**, **missing permissions**, and **version conflicts**.

### 4.1. Appropriate HTTP Status Codes by Error Nature

| Situation | Common HTTP status | Handling meaning |
| --- | --- | --- |
| Malformed JSON or body syntax | **400 Bad Request** | Fix request structure |
| Missing or invalid authentication | **401 Unauthorized** | Re-authenticate |
| Authenticated yet lacks permission for action | **403 Forbidden** | Do not retry via an equivalent endpoint |
| Resource not found within allowed visibility | **404 Not Found** | Check ID/access scope |
| Current state forbids requested transition | **409 Conflict** | Read latest state and re-evaluate action |
| Syntactically valid content violates request business constraints | **422 Unprocessable Content** | Fix reported data/conditions; keep boundary with 409 consistent |
| **If-Match** mismatches target resource ETag | **412 Precondition Failed** | Re-read representation and decide whether to issue a new request |
| API requires precondition yet client omitted it | **428 Precondition Required** | Supply precondition per contract |

**409 Conflict** is especially helpful for **transitions disallowed in the current state**. **422** fits when a syntactically valid payload lacks or violates fixable business input, such as a confirm request specifying an unacceptable delivery date. Some APIs also use **409** for unmet guards because the resource is not ready. What matters is a clear, stable convention rather than arbitrary per-endpoint classification.

### 4.2. State-Transition Error Example

Client sends a confirm command when the order is already canceled:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"expected_version": 8}
~~~

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-state-transition",
  "title": "Invalid state transition",
  "status": 409,
  "detail": "Đơn hàng đã bị hủy nên không thể xác nhận.",
  "instance": "/v1/problems/req_73",
  "code": "ORDER_TRANSITION_NOT_ALLOWED",
  "current_state": "cancelled",
  "requested_action": "confirm",
  "allowed_actions": [],
  "request_id": "req_73"
}
~~~

This uses **Problem Details** per RFC 9457 with media type **application/problem+json**. Standard members **type**, **title**, **status**, **detail**, and **instance** play distinct roles from API-defined extension fields like **code**, **current_state**, **requested_action**, **allowed_actions**, and **request_id**.

In this example:

- **code** is a stable machine-readable code for client branching; **detail** is human-readable and may be localized.
- **current_state** reflects the state observed by the server at check time, explaining the conflict.
- **allowed_actions** should list only actions safe to expose to that caller in that context. If revealing permissions or states is sensitive, omit this field.
- **request_id** correlates operational logs; clients should not base business logic on it.

**type** is a URI identifying the error category per API conventions. In production, use a stable URI and document the error type; **example.test** is illustrative only.

If using a custom error format instead of Problem Details, publish an equivalent schema, media type, and stability guarantees. Never let the same error vary arbitrarily among plain text, ad-hoc JSON, and HTML.

### 4.3. Unmet Business Prerequisite Error Example

The order is **confirmed**, yet the warehouse has not confirmed stock reservation. The server can return:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/business-prerequisite",
  "title": "Business prerequisite not satisfied",
  "status": 409,
  "detail": "Chưa thể bắt đầu giao hàng vì hàng chưa được giữ trong kho.",
  "code": "INVENTORY_RESERVATION_REQUIRED",
  "current_state": "confirmed",
  "requested_action": "start_shipping"
}
~~~

This informs the caller that **the action may be valid in confirmed state**, yet the guard is unmet. Never try to work around it by directly patching **status** to **shipping**; complete the inventory step or follow the supported workflow.

## 5. Preventing Conflicts When Multiple Systems Update Simultaneously

Two requests may both read **status = draft** and submit **confirm** and **cancel** respectively. If the server checks only at request start and unconditionally writes the new status, both may believe they succeeded. The final state risks contradicting emitted events or dependent updates.

### 5.1. ETag and If-Match

When a client reads an order:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-901-v7"

{"data": {"id": "ord_901", "status": "draft", "version": 7}}
~~~

The client sends an update directly to **the order URI**, carrying the version of the representation it read:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-901-v7"

{"status": "confirmed"}
~~~

If another request updated the order to version 8 before this command applied, **If-Match** mismatches. The server returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-representation",
  "title": "Precondition failed",
  "status": 412,
  "code": "ORDER_VERSION_MISMATCH",
  "detail": "Đơn hàng đã thay đổi kể từ lần đọc trước."
}
~~~

**If-Match** uses HTTP ETag matching to prevent overwriting another actor's changes. The server must evaluate the condition **atomically as part of the update decision**, not check once and write unconditionally. ETags are validators of the returned representation; even if derived from an internal version, the server must ensure HTTP validator rules align with that resource/representation.

For action endpoints like **POST /orders/{id}/confirm**, the contract can use **expected_version** for the same conflict check under application rules. Do not treat **version** as display-only while expecting automatic conflict prevention; the server must check it atomically at write time. An **expected_version** mismatch can be published as **409 Conflict** with its own application code, whereas HTTP **If-Match** mismatches return **412**.

### 5.2. Distinguishing 412 and 409 in the Same Flow

- **412 Precondition Failed:** HTTP **If-Match** precondition on the target resource failed.
- **409 Conflict:** the action conflicts with resource state or guards; for application-level version checks, an API may also define a **409** code when expected version mismatches.

For example, if an order is **cancelled** at version 8 and a client sends **POST /confirm** with **expected_version: 8**, that is a **409** state conflict, not a version mismatch. With PATCH on the order URI and a current **If-Match**, an illegal transition also produces a **409** state conflict.

### 5.3. Atomic Check and Update

One implementation pattern is a conditional update inside a transaction:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1,
    confirmed_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

If **updated rows = 0**, the server inspects the cause per policy (missing resource, wrong status, stale version, or permission) and returns the matching error. The SQL statement only illustrates **checking status and version in the same write operation**; guards such as line items, access rights, inventory, and event logging must execute within an appropriate consistency boundary.

For operations with side effects—such as publishing **OrderConfirmed** to inventory—do not emit the success event before the order update commits. One option writes events to a **transactional outbox** in the same transaction and relays them post-commit. If an action spans multiple services, design orchestration and error/compensation handling properly; a single SQL transaction does not guarantee distributed atomicity.

## 6. Handling Repeated Requests and Idempotency

When a connection times out, the client does not know whether the confirm command took effect. On retry, the server may see the order is already **confirmed**. Distinguish three cases:

1. **Resending the same request that already succeeded:** the client wants the prior outcome.
2. **Sending a new request after state changed:** the new action may be invalid and must be rejected.
3. **Sending a duplicate while the first is still running:** the server must avoid running side effects multiple times.

An API using **Idempotency-Key** lets clients attach a unique key to an operation:

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Idempotency-Key: "confirm-ord_901-client_17"
Content-Type: application/json

{"expected_version": 7}
~~~

This mechanism **only works if the API actively supports and publishes its rules**: key uniqueness scope, retention TTL, payload comparison rules, response when same key has a different payload, and behavior during in-flight execution. For the same key and matching payload, the server can replay the stored result per contract, avoiding duplicate confirmations or duplicate events.

Without such a mechanism, never assume repeating POST is safe. Some endpoints may deliberately design **confirm** to be state-idempotent, yet still must guard event emission and side effects against duplication.

**Never blindly retry after 409 or 412.** The client must re-read the latest state, re-verify user intent, and send a new operation only if still appropriate.

## 7. Publishing State Transitions to Clients

Do not publish merely an enum list. Complete API documentation should provide:

| Contract element | Question the client needs answered |
| --- | --- |
| **List of states** and meanings | How does **confirmed** differ from **shipping**? |
| **Transition table** or diagram | Where can **draft** transition to? |
| **Corresponding actions** with HTTP method and URI | Which request confirms an order? |
| **Permissions and guards** | Who may cancel? Which prerequisites must finish? |
| **Input fields and schemas** | Does canceling require a reason or business code? |
| **Success/error responses** | On rejection, which codes does the client receive and how should it handle them? |
| **Concurrency conditions** | Is **If-Match** or version required? |
| **Retry behavior** | Is **Idempotency-Key** supported and for how long? |
| **Terminal/exception states** | Which workflow handles returning a delivered order? |
| **Async jobs** | When is the action considered complete? |

Illustrative OpenAPI 3.1 excerpt for the confirm operation:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}/confirm:
    post:
      summary: Confirm an order from draft state
      description: >
        The order must satisfy confirmation prerequisites and expected_version
        must match the current version. If state, guards, or version disallow
        the transition, returns 409 with the corresponding error code.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [expected_version]
              properties:
                expected_version:
                  type: integer
                  minimum: 0
      responses:
        '200':
          description: Order confirmed
        '403':
          description: Unauthorized to confirm
        '404':
          description: Accessible order not found
        '409':
          description: State, guard, or expected_version prevents confirmation
          content:
            application/problem+json:
              schema:
                type: object
                required: [type, title, status, code]
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
                  code:
                    type: string
~~~

This OpenAPI snippet only illustrates publishing actions and errors; production specs also need success response schemas, authentication, examples, and documented business rules. Never treat an **enum** alone as sufficient lifecycle documentation.

### 7.1. Allowed Actions in Responses

Some APIs return actions the client can offer at read time:

~~~json
{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "allowed_actions": ["cancel", "start_shipping"]
  }
}
~~~

**allowed_actions** helps UIs render appropriate buttons, yet is only a **hint at response time**. Permissions, state, or guards may change afterward; the server must still re-validate every request. If a guard depends on an external system not checked during read, the API should clarify whether the field shows **potential actions** or **immediately executable actions**.

Avoid letting **allowed_actions** leak administrative actions or state details the caller is not permitted to know.

### 7.2. Stable, Documented Error Codes

Machine-readable codes should state causes specifically enough, e.g.:

- **ORDER_TRANSITION_NOT_ALLOWED**: transition not in the allowed graph.
- **INVENTORY_RESERVATION_REQUIRED**: missing stock reservation prerequisite.
- **ORDER_VERSION_MISMATCH**: precondition or version mismatch.
- **ORDER_ACTION_FORBIDDEN**: caller unauthorized for the action.

Each code must document its meaning, HTTP status, and remediation. When **detail** wording changes or is translated into another language, clients can still branch reliably on **code**.

## 8. Boundary Cases Requiring Intentional Handling

| Situation | Handling principle | Risk if wrong |
| --- | --- | --- |
| **confirm** arrives twice | Define replay or idempotency policy explicitly | Duplicate events/invoices |
| **cancel** and **start_shipping** arrive concurrently | At most one valid transition commits; the other gets right state/error | Order both shipped and canceled |
| Request transitions to the current state | Define as no-op, valid replay, or error; never pick one default for all actions | Client unsure whether action occurred |
| Order already **delivered** yet needs return | Use dedicated return/adjustment workflow | Corrupts historical meaning of **delivered** |
| Non-existent status supplied | Reject per schema/domain values, e.g., 400 or 422 per contract | Creates out-of-model data |
| Supported status yet caller lacks permission | Enforce authorization and return error per published policy | Privilege escalation by editing **status** |
| Guard depends on stock in another service | Check at appropriate consistency boundary; handle changes/timeouts | Ships without sufficient stock |
| Events arrive out of order via queue | Use versions, event sequence, or monotonic transition rules | Stale state overwrites newer state |
| Long-running operation | Distinguish accepted for processing from completed | Client treats **202** as finished |
| Rules evolve over time | Version/publish rules and account for in-flight orders | Integrators unaware of changing validity |

### 8.1. Late Events Are Not Valid Update Commands

In async integrations, the shipping service might emit **ShippingStarted** after another event already marked the order **delivered**. Never blindly assign **status = shipping** in arrival order. Consumers must use source sequence/versions or proper transition logic, handling stale, duplicate, or invalid events per event contract.

### 8.2. Administrative Privileges and Special Transitions

Admins sometimes need to fix stuck records. If an override capability exists, publish it as a **separately authorized action** requiring a reason and audit log, rather than silently bypassing guards on ordinary endpoints.

### 8.3. Separating Independent State Axes

Order, payment, and shipping statuses can evolve somewhat independently. Example:

~~~json
{
  "order_status": "confirmed",
  "payment_status": "authorized",
  "shipping_status": "not_started"
}
~~~

This can be clearer than a giant enum like **confirmed_paid_unshipped**. Still, cross-state invariants must be enforced: **shipping_status = shipped** may require an appropriate **payment_status**. Separate status fields do not mean completely independent business flows.

## 9. Testing Contracts and State-Transition Logic

Testing only one happy path misses the hardest parts of the problem. With the five-state diagram above, test across the **source-state × action matrix**, combined with guard, permission, and concurrency cases.

| Test case | Expectation |
| --- | --- |
| **draft + confirm**, valid data and permission | Transitions to **confirmed** once, version increments, event recorded |
| **draft + start_shipping** | Rejected; state and version unchanged |
| **cancelled + confirm** | Returns disallowed-transition error; no confirm event emitted |
| **confirmed + start_shipping**, missing stock reservation | Returns guard error; no shipment created |
| Unauthorized caller + cancel | Rejected per authorization policy |
| Stale **If-Match** | **412**; newer data not overwritten |
| Two concurrent requests on same version | At most one transition wins; loser gets appropriate outcome |
| Repeated same **Idempotency-Key** (if supported) | No duplicate side effects; response matches replay contract |
| Same key with different payload | Rejected or errored per published idempotency policy |
| Stale/duplicate event from another system | Does not revert state or record wrong side effects |

Tests should inspect **final state**, **version**, **audit logs**, **events/outbox**, and **error codes**. Asserting only the HTTP status does not prove no bad side effects occurred.

## 10. Design Process for Adding a New State

To add an **on_hold** state to orders, start by writing down its exact business meaning. Then:

1. Define which states can enter **on_hold** and which states it can exit to; separate automatic holds from manual staff holds.
2. List **guards**, permissions, and side effects of each transition, such as requiring a reason or expiration time.
3. Pick appropriate action endpoints or PATCH, request/response schemas; publish **409**, **403**, and **412** when using HTTP preconditions, along with machine-readable error codes.
4. Ensure updates protect **concurrency**, emitted events, and cross-system integrity.
5. Decide how **older clients** handle the new state value. Adding a new enum can break clients with closed lists or switches lacking fallback branches.
6. Update state diagrams, contract docs, examples, integration tests, and runbooks before exposing it to integrators.

### Practice Exercise

An order is currently **confirmed**. The buyer sends **cancel** nearly simultaneously with the warehouse service sending **start_shipping**. Both requests are based on order version 12 (or use **If-Match: "order-901-v12"** if designed as PATCH on the same resource URI). Meanwhile, a duplicate **cancel** arrives from the mobile app due to a timeout.

Design how the server ensures no two conflicting transitions both succeed. Explain:

- Which request can win, what error code the other must receive, and why?
- At what moment must the server check **state**, **version**, **permissions**, and **guards**?
- If **Idempotency-Key** is supported, how should the retried **cancel** behave?
- What should the client do when receiving **409 Conflict** or **412 Precondition Failed**?
- Which records and events should be inspected after testing to prove shipping and cancellation did not both happen?

**Key takeaway:** A valid data type in a status field is not enough for a valid state transition. APIs must check **lifecycle arrows**, **business preconditions**, **action permissions**, and **resource versions** before writing, while clearly publishing errors and client recovery paths. Rules are truly reliable only when enforced atomically and tested against repeated, concurrent, and out-of-order requests.