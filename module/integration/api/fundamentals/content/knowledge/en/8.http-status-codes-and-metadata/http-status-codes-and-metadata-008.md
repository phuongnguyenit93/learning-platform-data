# Distinguishing 409 and 412 for State or Precondition Conflicts

Suppose a sales application and a warehouse system operate on the same inventory reservation. The sales application just read the state `reserved`, yet immediately afterward another task cancelled that reservation. When the application sends a confirmation request, should the API return **`409 Conflict`** or **`412 Precondition Failed`**? Both codes belong to the `4xx` error class and both can appear during state contention, yet they answer **two different questions**.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**: beyond request–response payloads and business data, provider and consumer must agree on error representation, metadata, concurrency control, and post-failure recovery. This lesson belongs to the **HTTP Status Codes and Response Metadata** chapter. Its goal is to help you decide accurately when to use `409`, when to use `412`, and how applications should handle each response.

> **Quick rule:** `409` usually says **“The operation conflicts with the resource's current state”**. `412` says **“The HTTP precondition sent with the request is no longer true”**. Both can relate to concurrency, yet **must not be used interchangeably merely because data changed**.

## 1. Overview

| Perspective | `409 Conflict` | `412 Precondition Failed` |
| --- | --- | --- |
| HTTP meaning | Request cannot be completed due to a conflict with the **current state of the target resource** | One or more **conditions given in conditional request header fields** evaluated to false |
| Common indicators | Disallowed state transition, duplicate business key, resource constraint collision | `If-Match` mismatches current ETag; `If-Unmodified-Since` fails; `If-None-Match: *` when resource already exists for write operation |
| Must client send conditional header? | **No** | In typical cases, **an HTTP precondition was evaluated and failed** |
| Example | Reservation is already `cancelled` and cannot be `confirmed` | Client requests update **only if** ETag is still `"v7"`, yet current is `"v8"` |
| What should consumer do? | Read business error code, understand current state, and adjust action | Fetch fresh representation/validator, compare changes, decide whether to resubmit with new precondition |
| Retry identically right away? | Usually **no** | Usually **no**; the stale precondition will keep failing without relevant changes |
| Broken server error? | Not by default | No; this is a precondition check outcome, not `5xx` |

In this lesson's scenario, the very same object can produce **both codes at different moments**:

1. Client holds a stale ETag and sends `If-Match: "res-v7"` after the resource changed to `"res-v8"` → **`412`**.
2. Client re-reads `"res-v8"`, sees the resource was cancelled, yet still tries transitioning from `cancelled` to `confirmed`—a forbidden transition → **`409`**, even though `If-Match: "res-v8"` matched.

## 2. `409 Conflict`: request incompatible with current resource state

`409 Conflict` reflects that the server cannot complete the request due to a **conflict with the target resource's current state**. The provider should return enough information for the consumer to identify the conflict source and decide how to resolve it, without leaking unauthorized data.

### 2.1. Example: invalid state transition

Suppose a reservation is modeled as a state machine:

```mermaid
stateDiagram-v2
    [*] --> Reserved: Create and reserve stock successfully
    Reserved --> Confirmed: Confirm
    Reserved --> Cancelled: Cancel reservation
    Confirmed --> [*]
    Cancelled --> [*]
```

In this illustrative contract, **only the `reserved` state** may transition to `confirmed` or `cancelled`. Once `cancelled`, a confirmation request is invalid.

Request:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

If current state is `cancelled`, the server can return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "Cannot confirm reservation",
  "status": 409,
  "detail": "The reservation has already been cancelled.",
  "code": "RESERVATION_ALREADY_CANCELLED",
  "currentStatus": "cancelled",
  "allowedTransitions": []
}
```

This is a design choice grounded in the business model, not a mandatory HTTP error schema. `code`, `currentStatus`, and `allowedTransitions` are **Problem Details JSON extension fields** in this example. They let consumers handle the cause programmatically instead of parsing localized prose.

**Key takeaway:** The API does not need `If-Match` to know an action conflicts with business state. Whether to return `409` also depends on resource modeling and contract, yet you should not return `412` merely because “the state wasn't what the client wanted”.

### 2.2. Cases where 409 may apply

| Scenario | Why `409` can fit | What to consider |
| --- | --- | --- |
| Creating an order with `externalOrderId` already assigned to another order | Duplicate business identity constraint | If contract treats repeated requests as the same transaction, may return old result instead of `409` |
| Confirming an already `cancelled` reservation | Forbidden state transition | Return business error code and allowed state info |
| Moving a `legalHold` document to deleted | Conflicts with active constraint on resource | Distinguish `409` from `403` if actually lacking permission |
| Adding a member when group constraint forbids it | Conflicts with current domain constraint | Could also fit `422` depending on contract and data nature |
| Reusing `Idempotency-Key` with different payload | Provider may define this as a key conflict | Must publish convention; header alone does not force one status across all APIs |

**There is no single universal mapping for all business errors.** `409` does not replace `400 Bad Request` (malformed request syntax), `422 Unprocessable Content` (syntactically valid content unprocessable semantically), or `403 Forbidden` (not permitted). Examine the **nature of the failure** and standardize behavior per contract.

### 2.3. Not every “already exists” error is 409

For example, a `PUT` with `If-None-Match: *` states: “Create only if no resource exists at this URI.” If the resource already exists, that is a **failed HTTP precondition** and may return **`412`**, even though in everyday speech that also sounds like an “existence conflict”. Conversely, a `POST` creating an order with a duplicate business key without conditional request headers is typically handled as **`409` or another business behavior** per contract.

## 3. `412 Precondition Failed`: HTTP condition not met

`412` is used when the server evaluates **one or more preconditions in request headers** and finds them false, preventing the request from being processed as asked. This is a core mechanism of HTTP **conditional requests**.

Common preconditions include:

| Request header | Typical intent | When condition fails |
| --- | --- | --- |
| `If-Match: "res-v7"` | Modify/delete resource only if current validator matches read value | On applying operation, typically **`412`** |
| `If-Match: *` | Operate only when a current representation exists for the resource | May return `412` if no matching current representation exists |
| `If-Unmodified-Since: <HTTP-date>` | Operate only if resource has not changed since specified time | Typically **`412`** if false; timestamp resolution has limits |
| `If-None-Match: *` on write operation | Create only if no current representation exists | **`412`** when resource already exists |
| `If-None-Match: "etag"` on `GET`/`HEAD` | Conditional read to save bandwidth | On match, typically **`304 Not Modified`**, **not `412`** |

In practice, servers obey HTTP evaluation order and rules; never assume every conditional header uses identical matching semantics or yields the same status. `If-Match` uses **strong ETag comparison**, whereas `If-None-Match` uses **weak comparison** per HTTP semantics.

### 3.1. ETag is the representation validator

The provider may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "res_8472-v7"

{
  "id": "res_8472",
  "status": "reserved",
  "warehouseId": "WH-HCM"
}
```

`ETag` is an **entity tag** validating a representation. It is **not** an HTTP status code, a TCP sequence number, nor automatically the database `version` column. The server decides how to generate and update validators so they accurately reflect meaningful changes to the protected representation.

When a client wants to ensure an update builds on the representation it just read, it sends **`If-Match`** with the received ETag:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
If-Match: "res_8472-v7"
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

**When the ETag still matches** and the request is valid, the server processes it and returns the new representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "res_8472-v8"

{
  "id": "res_8472",
  "status": "confirmed",
  "warehouseId": "WH-HCM"
}
```

**When the ETag has changed**, the precondition fails:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/etag-mismatch",
  "title": "Data version no longer matches",
  "status": 412,
  "detail": "The resource changed since your last read.",
  "code": "ETAG_MISMATCH"
}
```

The message says: “The server **could not perform the request under the client-specified precondition**.” It **does not yet conclude** whether the action is business-valid against the new state. The consumer must **re-read**, inspect current state, and decide whether to issue a new request.

Certain special cases in the HTTP specification permit returning success when the server verifies the change requested by the client **has already been applied**; do not teach “stale If-Match always returns 412” while ignoring normative exceptions. Still, in typical optimistic concurrency models, **precondition mismatch → `412`, skip update** is a simple, testable contract.

### 3.2. Strong ETag vs. weak ETag

```text
ETag: "res_8472-v7"       Strong entity tag (in example)
ETag: W/"res_8472-v7"     Weak entity tag
```

`If-Match` uses **strong comparison**: weak ETags fail strong comparison. To use `If-Match` against lost updates, providers should issue **strong ETags appropriate to the representation**, rather than casually using weak validators meant for cache checks.

If a resource has multiple representations by language, media type, or content coding, ETag generation must account for the selected representation and conditional request semantics. **Do not equate ETag with an `updatedAt` column** if doing so misses meaningful changes or produces an unsuitable validator.

### 3.3. `If-None-Match: *` to prevent overwriting on creation

Suppose a client chooses the URI for a configuration resource:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
If-None-Match: *
Content-Type: application/json

{"displayName":"Southern Warehouse"}
```

The intent is **create only if no resource exists at this URI yet**. If absent, the server can return `201 Created`. If it already exists, the `If-None-Match: *` precondition fails and the server can return **`412 Precondition Failed`**. This prevents accidentally overwriting a resource created by someone else.

This is a crystal-clear distinction:

- `409` for **state or domain-rule conflicts** per contract.
- `412` for a **specific HTTP condition requested by the client** failing.

### 3.4. Where do `304 Not Modified` and `428 Precondition Required` fit?

**`304 Not Modified`** applies to conditional read requests. Example:

```http
GET /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-None-Match: "res_8472-v7"
```

If the selected representation still matches the validator, `GET` can return:

```http
HTTP/1.1 304 Not Modified
ETag: "res_8472-v7"
```

`304` **has no response body** and lets caches/clients reuse a valid stored representation; it does not signal an update conflict. Using `If-None-Match` on a write operation when the condition fails typically yields `412`.

**`428 Precondition Required`** is another case: the server **requires the request to be conditional** to prevent lost updates, yet the client omitted a suitable precondition. For instance, `PATCH` missing `If-Match` on an endpoint mandating optimistic concurrency can return:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.warehouse.example/problems/precondition-required",
  "title": "Update precondition required",
  "status": 428,
  "detail": "Read the current ETag and send If-Match."
}
```

**Distinction:** `428` = **required precondition missing**; `412` = **precondition supplied yet failed**; `409` = **resource state or rule conflict**. `428` is an HTTP conditional-request extension and not every API requires clients to supply preconditions.

## 4. Two systems operating concurrently: why 412 first and then 409?

Suppose reservation `res_8472` starts as `reserved` with ETag `"res_8472-v7"`.

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant S as Warehouse API
    A->>S: GET res_8472
    S-->>A: 200 reserved, ETag "v7"
    B->>S: PATCH status=cancelled, If-Match "v7"
    S-->>B: 200 cancelled, ETag "v8"
    A->>S: PATCH status=confirmed, If-Match "v7"
    S-->>A: 412 Precondition Failed
    Note over A,S: Client A must re-read the resource
    A->>S: GET res_8472
    S-->>A: 200 cancelled, ETag "v8"
    A->>S: PATCH status=confirmed, If-Match "v8"
    S-->>A: 409 Conflict - invalid transition
```

These are **two consecutive failure types**:

1. Client A's first request carries the **stale precondition** `If-Match: "v7"`. Seeing the new ETag `"v8"`, the server skips the update and returns **`412`**.
2. A fetches ETag `"v8"` and requests transitioning from `cancelled` to `confirmed`. **The new precondition passes**, yet business rules forbid the transition, returning **`409`**.

**Never blindly swap `If-Match` from `"v7"` to `"v8"` and retry without reading the new state.** ETag is a guard against overwriting others' changes, not a lock token to increment just to appease the server. The client must decide: abort the action, surface the conflict to a user, or start another valid business flow.

### 4.1. What if there is no `If-Match`?

If the API allows unconditional operations, when A requests confirmation after B cancelled, the server must still enforce **state transition rules**. The sensible outcome can be **`409`**, since the resource is currently `cancelled` and the action is invalid.

If the API **mandates** optimistic concurrency, a request omitting `If-Match` can receive **`428`** before executing. **`412` should not be used to report a missing header** when the intended meaning is *precondition required*.

### 4.2. When multiple issues coexist

A request might simultaneously carry a stale ETag, a schema-violating body, and an expired token. A server must not naively apply “always return 412 before every other error”. Under HTTP, preconditions have **timing and evaluation precedence rules** and are normally evaluated when an unconditional request would otherwise succeed or fail precondition checks. Authentication and authorization remain mandatory; implementations must never leak data to unauthorized callers.

In an authorized, syntactically valid update flow, a common design is:

```text
1. Authenticate, authorize, locate resource, and validate required request syntax.
2. If endpoint mandates conditional update yet precondition is missing: 428.
3. Evaluate HTTP preconditions per standard rules.
   If failed: 412 (for applicable write methods).
4. If preconditions pass: check state transitions / business constraints.
   If conflicting: 409 (if appropriate per contract).
5. If valid: perform atomic mutation and return appropriate 2xx.
```

This is a **mental model for a typical update endpoint**, not a replacement for the full conditional-request precedence rules in RFC 9110. Specifically, never assume every validation check occurs in this exact order across all methods, states, or systems.

```mermaid
flowchart TD
    S["Resource update request"]
    A{"Request authorized and valid<br/>to evaluate processing?"}
    X["Return appropriate auth / permission / input error"]
    R{"Endpoint requires precondition<br/>yet client omitted it?"}
    H["428 Precondition Required"]
    P{"Applicable HTTP precondition<br/>satisfied?"}
    F["412 Precondition Failed"]
    B{"State transition and business<br/>constraints valid?"}
    C["409 Conflict"]
    O["Execute atomic operation<br/>200 / 201 / 204..."]
    S --> A
    A -->|"No"| X
    A -->|"Yes"| R
    R -->|"Yes"| H
    R -->|"No"| P
    P -->|"No"| F
    P -->|"Yes or N/A"| B
    B -->|"No"| C
    B -->|"Yes"| O
```

## 5. How do ETag and HTTP metadata prevent overwrites?

### 5.1. Optimistic concurrency differs from resource locking

With **optimistic concurrency**, the client reads the resource with its validator, prepares edits based on that snapshot, and attaches a condition stating the resource **is still at that version**. The server must evaluate the condition **atomically with the write**, avoiding a gap between “checking ETag” and “writing data”.

If an implementation merely does:

```text
SELECT version                --> sees v7
... time passes ...
UPDATE resource               --> writes without checking version
```

another request can write between the two steps. This is a **time-of-check to time-of-use** (*TOCTOU*) bug, risking lost updates despite advertising `If-Match`.

Conceptual concurrency check idea:

```sql
UPDATE reservations
SET status = 'confirmed',
    version = version + 1
WHERE id = 'res_8472'
  AND version = 7
  AND status = 'reserved';
```

This SQL snippet is a **conceptual illustration**, not a complete implementation: the server must verify tenant/permissions, map validators cleanly to representations, handle transactions and side effects, re-read state to classify failure causes, and not blindly treat every `0 rows` outcome as `412`. For example, `0 rows` could mean missing resource, changed version, or already-cancelled state; the API must classify accurately after reliable checks.

If an operation touches multiple records or emits events, design transactions/outboxes or equivalent mechanisms so state updates and side effects never diverge.

### 5.2. Is `If-Unmodified-Since` the same as `If-Match`?

`If-Unmodified-Since` uses a timestamp instead of an ETag:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-Unmodified-Since: Fri, 27 Nov 2026 09:00:00 GMT
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

This is a conditional option when the server supplies and honors `Last-Modified`. However, HTTP timestamps have limited resolution and can miss closely spaced updates; **strong ETags are generally better for preventing lost updates**. If a request carries both `If-Match` and `If-Unmodified-Since`, HTTP specifies precedence rules; do not invent custom “AND everything together” logic violating the spec.

### 5.3. Distinguishing ETag from business version fields

| Value | Example | Purpose |
| --- | --- | --- |
| `ETag` | `"res_8472-v8"` | HTTP validator for the selected representation |
| `If-Match` | `"res_8472-v8"` | Precondition requiring current validator to match before updating |
| `lifecycleVersion` in JSON | `8` | Application-defined business version field |
| `Idempotency-Key` | `checkout-1042` | Identifies side-effecting request to reduce duplicate execution per contract |
| `X-Request-Id` | `req-09ab` | Log/trace correlation; not a validator |

These values **are not interchangeable**. If a client sends only `{"expectedVersion":7}` in the JSON body, that is an **application-level condition**; the server can define `409` for version conflict per contract, yet **it does not automatically become `412`** like evaluating a standard HTTP conditional request header.

To leverage standard semantics understood by proxies, SDKs, and HTTP clients, prefer `ETag`/`If-Match` rather than inventing a custom `X-Expected-Version` header without special cause. Still, ETags must be generated and verified properly, not treated as decorative strings in responses.

## 6. Structuring error responses so consumers can act

Status `409` and `412` classify the error only at the HTTP level. An integrating application usually needs a **machine-readable error code**, sufficient description, and a way to fetch fresh state.

### 6.1. Problem Details and metadata

An API can use `application/problem+json` per **RFC 9457**:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-09ab

{
  "type": "https://api.warehouse.example/problems/etag-mismatch",
  "title": "Precondition failed",
  "status": 412,
  "detail": "The reservation validator has changed.",
  "instance": "/v1/requests/req-09ab",
  "code": "ETAG_MISMATCH"
}
```

`type`, `title`, `status`, `detail`, and `instance` belong to the Problem Details model; `code` is an **illustrative extension field** defined by the provider. `X-Request-Id` is likewise a tracing convention in the example system, not what differentiates `409` from `412`. Clients should branch on **HTTP status**, stable `type`/`code`, and contract fields, never parsing localized prose.

For `409`, you can publish:

```json
{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "State conflict",
  "status": 409,
  "code": "RESERVATION_ALREADY_CANCELLED",
  "currentStatus": "cancelled",
  "allowedTransitions": []
}
```

Current state may contain sensitive info, so expose only fields the caller is authorized to see. `currentStatus` may fit authorized internal consumers, yet should not be indiscriminately exposed across tenants.

### 6.2. Should 412 responses include the new ETag?

The server **may** supply helpful metadata per policy, yet clients **must never assume `412` always carries the new ETag**. A clear recovery strategy is:

1. Receive `412`.
2. `GET` the authorized URI again to fetch the **current representation and ETag**.
3. Compare the new state against the intended change; resolve conflicts if any.
4. If business rules still permit, send a **new request** with `If-Match` set to the fresh snapshot.

Never use an ETag from an error body as an excuse to **skip reviewing the updated data**. Matching ETag satisfies only an HTTP precondition; it does not prove the business action remains valid.

### 6.3. Avoiding infinite retry loops

For `409` or `412`, retrying identically merely repeats the failure. Classify actions:

| Scenario | Consumer action |
| --- | --- |
| `412` due to stale ETag | Re-read, compare, and decide whether to submit a fresh update or abort |
| `409` due to cancelled resource | Stop confirming; adjust business flow or prompt user decision |
| `409` due to duplicate business key | Look up existing record, avoid unintended duplicate |
| `428` due to missing precondition | Read current ETag and resend conditional request |
| `304` on conditional read | Reuse stored representation if client holds a valid cached copy |
| Write timeout | Do not assume failure; use idempotency/outcome lookup before retrying |

## 7. Security, reliability, and performance impacts

### 7.1. Never disclose unauthorized resources

If a client lacks permission to view `res_8472`, the server must not expose `currentStatus` or `ETag` just to explain `409`/`412`. Enforce authentication and authorization **per tenant and resource**. In some designs, `404 Not Found` is used to avoid disclosing the existence of objects the caller cannot view.

`If-Match` **is not an authentication mechanism**: knowing a valid ETag confers no permission to modify a resource. Tokens, action permissions, tenant boundaries, and state checks remain mandatory.

### 7.2. Never trade correctness for low latency

When multiple clients update the same object, optimistic concurrency can increase `412` rates. That can be a **sign of legitimate contention**, not proof the API is broken. Depending on business goals, reduce contention by:

- Separating independently updatable resources.
- Using explicit conditional business commands.
- Avoiding re-submitting stale requests after long delays.
- Designing coalescing, queues, or controlled locking when too many actors write concurrently.
- Tracking latency and `409`/`412` by endpoint and cause rather than lumping them into “5xx failures”.

If a system prioritizes “returning success” by ignoring `If-Match`, data can suffer **lost updates** or illegal state transitions. A reliable API preserves **contract correctness**, not merely a high `2xx` ratio.

### 7.3. Compatibility when changing the contract

If an earlier version allowed `PATCH` without preconditions while a newer version mandates `If-Match`, older consumers will start receiving `428`. That is a **significant behavioral change** requiring notice, guidance on fetching ETags, and client testing.

Similarly, turning every `409` into `412` just to “standardize concurrency” breaks consumers branching on business error status codes. Distinguish:

- **Semantic changes:** which actions are allowed, when retries apply, which preconditions are required.
- **Error representation changes:** status, `Content-Type`, Problem Details schema, `type`/`code`.
- **Metadata changes:** issuing strong ETags, supporting `If-Match`, cacheability, and extra headers.

All of these affect the provider–consumer contract and warrant integration tests and compatibility migration plans.

## 8. Contract test matrix

Example API requiring `If-Match` on `PATCH /v1/reservations/{id}` updates and allowing confirmation only from `reserved`.

| ID | Pre-test state | Request | Expected outcome |
| --- | --- | --- | --- |
| COND-01 | `reserved`, ETag `"v7"` | `PATCH` confirm + `If-Match: "v7"` | `200`/`204` per contract, state becomes `confirmed` exactly once |
| COND-02 | Resource changed to ETag `"v8"` | `PATCH` confirm + `If-Match: "v7"` | **`412`**, new update not applied |
| COND-03 | `cancelled`, ETag `"v8"` | `PATCH` confirm + `If-Match: "v8"` | **`409`**, code `RESERVATION_ALREADY_CANCELLED` |
| COND-04 | Endpoint mandates precondition | `PATCH` without `If-Match` | **`428`** per contract |
| COND-05 | `reserved`, ETag `"v7"` | `GET` + `If-None-Match: "v7"` | **`304`**, no representation body sent |
| COND-06 | Config URI already exists | `PUT` + `If-None-Match: *` | **`412`**, no overwrite |
| COND-07 | `externalOrderId` collides with another record | `POST` create order, no HTTP precondition | Potentially **`409`** per published uniqueness rules |
| COND-08 | Current strong ETag `"v7"` | `PATCH` + `If-Match: W/"v7"` | Strong comparison fails; **`412`** in standard check flow |
| COND-09 | Client authorized only in tenant A | Request updates tenant B URI, even with matching ETag | Rejected per authorization policy; no tenant B update or disclosure |
| COND-10 | Two competing requests on same snapshot `"v7"` | Concurrent `PATCH` with two different edits, `If-Match: "v7"` | No lost update; at most one edit wins the old version under atomic check |
| COND-11 | Client sends invalid schema body and stale ETag | `PATCH` bad payload + stale `If-Match` | Responds per published request/condition evaluation rules and HTTP standard; resource unaltered |
| COND-12 | Server commits, client misses response | Resubmit per idempotency/precondition policy | No unintended side effects; way exists to verify final outcome |

In tests, assert **before/after state, new ETag, side-effect counts, and logs/traces**—not just HTTP status. For COND-10, run true concurrent tests, not sequential calls, since atomicity bugs often manifest only when two requests pass validation simultaneously.

### 8.1. Given–When–Then acceptance criteria template

```text
AC-409:
Given  reservation res_8472 is cancelled and current ETag is "v8"
When   authorized client sends PATCH status=confirmed, If-Match: "v8"
Then   receives 409 with code RESERVATION_ALREADY_CANCELLED
And    state remains cancelled; no confirmation event is emitted

AC-412:
Given  reservation res_8472 currently has ETag "v8"
When   authorized client sends PATCH status=confirmed, If-Match: "v7"
Then   receives 412 with code ETAG_MISMATCH
And    this request does not mutate the resource or emit a confirmation event
```

Error codes, IDs, and states above are **conventions of the example API**. For real acceptance, record contract version, environment, test data setup, approvers, and test evidence.

## 9. Self-practice: choose status and next action

Read each scenario, choose **`409`, `412`, or another code**, and explain why.

**Scenario A — ETag changed.** Client read `ETag: "doc-v2"`, then sent `PUT` with `If-Match: "doc-v2"`; server already holds `"doc-v3"`.  
**Answer:** Typically **`412`** because `If-Match` failed. The client must re-read the document, compare changes, and update only after reconciling.

**Scenario B — Out of stock with no precondition.** Client sends `POST` to reserve inventory; stock is insufficient, and the contract models inventory shortage as a conflict.  
**Answer:** **`409`** per example contract; return a business code like `INSUFFICIENT_STOCK`. Never call it `412` just because stock levels did not meet expectations.

**Scenario C — Reservation already cancelled, ETag still matches.** Client sends confirmation with matching `If-Match`.  
**Answer:** **`409`** if `cancelled → confirmed` is forbidden. Passing a conditional request check does not make the business action valid.

**Scenario D — API requires conditional updates yet client omits the header.**  
**Answer:** **`428 Precondition Required`** per contract; instruct fetching the ETag before updating. Do not use `412` to signal “missing condition”.

**Scenario E — Conditional read and representation unchanged.** Client sends `GET` with matching `If-None-Match`.  
**Answer:** **`304 Not Modified`**; not `412`.

**Scenario F — Client creates a resource at a chosen URI with `If-None-Match: *`, yet the URI already holds a representation.**  
**Answer:** **`412`** because the “does not exist yet” condition is false. This differs from a `POST` colliding on a business key handled with `409`.

**Scenario G — No conditional header sent; JSON carries stale `expectedVersion`.** API defines versioning at the application level.  
**Answer:** Do not automatically label it `412`. Use **`409`** or another contract-defined code, since this is not a standard HTTP conditional request header. Consider adopting `If-Match` to gain standard semantics.

**Scenario H — Client receives `412` and immediately swaps `If-Match` to the new value and resends the same body without reading data.**  
**Answer:** **Unsafe**. The client must inspect the new version to prevent overwriting changes and re-verify business rules. Skipping this step can turn a `412` into a `409` or an HTTP-valid update that is wrong in business terms.

## 10. Design and integration checklist

Before publishing an API contract handling concurrency, check:

1. **Identify conflict source:** is it a failed HTTP precondition or a resource state rule?
2. **Pick statuses consistently:** `412` for failed conditional requests, `409` for applicable state conflicts, `428` for missing required preconditions, `304` for unchanged conditional reads.
3. **Document metadata:** does the API issue strong ETags and support `If-Match`/`If-None-Match` per HTTP rules?
4. **Design error schema:** are `application/problem+json`, `type`/`code`, descriptions, and handling hints stable and free of data leaks?
5. **Protect concurrent data:** are validator checks and updates atomic rather than “read then write”?
6. **Authorization and tenant scope:** is the caller permitted to see current state, ETag, or resource existence?
7. **Consumer behavior:** does it have a re-read/reconcile flow after `412` and business-state handling after `409`?
8. **Retries and timeouts:** are condition errors separated from network failures? Are idempotency/reconciliation in place for side-effecting operations?
9. **Performance:** are `409`/`412` rates measured by cause to spot hotspots and contention?
10. **Compatibility:** do changes to `If-Match` requirements, status codes, error bodies, or ETags have consumer upgrade plans and contract tests?

## Takeaway

**`409 Conflict`** describes a **conflict with the target resource's current state**, typically occurring when a business action violates agreed rules. **`412 Precondition Failed`** describes a **client-supplied HTTP precondition failing**, typically `If-Match` not matching the latest ETag.

Concurrent updates may trigger **`412` first**, followed by **`409` after the client re-reads** if the new state no longer permits the action. To handle this cleanly, providers need atomic ETag/precondition enforcement and clear business error codes; consumers must re-read, compare, and decide instead of blindly retrying. That is how **HTTP status codes and response metadata** combine into a reliable, secure, measurable, and compatible API contract when multiple systems share a resource.