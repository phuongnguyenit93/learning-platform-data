# Designing Errors for Nonexistent Resources, Duplicates, and Invalid States

## 1. Errors Are Part of the Communication Contract, Not a Side Case

Suppose a sales application calls an order management API:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

If the order exists and the caller is permitted to view it, the server returns `200 OK` with its representation. Yet if the order does not exist, was deleted, belongs to another tenant, or the order ID is malformed, the client must be guided **according to the exact semantics of each case**, rather than merely receiving `"Something went wrong"`.

Similarly, when a caller creates an order with an already-used code, or requests cancelling an already-delivered order, the API must distinguish:

- **Not found**: the targeted resource has no current representation or the server chooses not to disclose its existence.
- **Duplicate**: an identifier, business key, or operation has already been used within a uniqueness scope.
- **Invalid state / state conflict**: the resource exists, yet the requested action is disallowed under its current business state.

In the **Designing Errors as Part of the Contract** chapter of `INTEGRATION_API_FUNDAMENTALS`, the goal is building an error model where integrating systems can predict **status codes**, **headers**, **bodies**, **stable error codes**, **retryability**, **recovery paths**, and **business side effects**. This design directly impacts reliability, security, performance, and API compatibility.

**Foundational principle:** HTTP status expresses the protocol-layer request outcome; error codes and details clarify the problem kind under the application contract. Never return `200` and hide every failure inside `{"success":false}`, nor collapse every case into `400` or `500`.

## 2. Status Code Selection Map

Several HTTP codes are frequently misused when an API encounters missing resources, duplicate data, or incompatible states.

| HTTP Status | Primary Meaning | Typical Scenario | What Should the Client Do? |
| --- | --- | --- | --- |
| `400 Bad Request` | Server cannot or will not process the request due to a perceived client request error. | Malformed URI/query syntax, corrupted JSON, request condition invalid per contract. | Fix request; do not auto-retry identically. |
| `401 Unauthorized` | Missing valid credentials for the requested resource. | Missing or invalid access token. | Handle authentication per `WWW-Authenticate`; do not treat as not-found. |
| `403 Forbidden` | Server understood the request yet refuses to authorize it. | User cannot cancel the order even though it exists. | Check permissions; do not swap IDs or retry blindly. |
| `404 Not Found` | No current representation for the target resource, or server declines to disclose existence. | `GET /orders/O-MISSING`; resource hidden by policy. | Verify ID, scope, permissions, and eventual consistency rules if published. |
| `409 Conflict` | Request conflicts with the current state of the target resource. | Duplicate business key; cancelling delivered order; business conflict. | Inspect conflict details, reconcile/fetch latest state. |
| `410 Gone` | Resource is no longer at origin and the condition is likely permanent. | Resource removed, server knows and wishes to advertise it. | Update references; do not blindly replace every `404`. |
| `412 Precondition Failed` | Client-supplied HTTP precondition evaluated to false. | Stale `If-Match` version; `If-None-Match: *` when resource already exists. | Fetch fresh validator/state and decide again. |
| `422 Unprocessable Content` | Media type and syntax understood, yet contained instructions cannot be processed semantically. | Field has valid type yet fails business validation. | Fix data per field errors; do not treat as a server exception. |
| `428 Precondition Required` | Origin requires the request to be conditional before executing. | API mandates `If-Match` for updates. | Fetch validator then send conditional request. |
| `429 Too Many Requests` | Request rate limit exceeded. | Caller hit rate limit. | Slow down; respect `Retry-After`, backoff, and deadlines. |
| `500/502/503/504` | Server or intermediary failure. | Unclassified exception, upstream/gateway issue. | Handle infrastructure failure; exercise caution with side-effecting calls. |

**There is no universal formula "each business exception = one exact HTTP status" across all APIs.** However, a given API must define consistent, published, and testable mappings rather than letting each endpoint improvise arbitrarily.

### 2.1. Prioritize Root Cause Over Body Shape

A syntactically valid JSON body does not mean the request is valid in business terms. A well-formatted order ID that does not exist typically yields `404` on a specific resource GET; an existing order already delivered yields `409` on cancellation; a stale version under `If-Match` typically yields `412`. These cases must stay distinct even when all emit JSON Problem Details.

## 3. Nonexistent Resources: Designing `404` Around the Target Resource

`404 Not Found` states that the origin server did not find a current representation for the **target resource**, or is unwilling to disclose that one exists. It is a status about **the resource targeted by the request**, not a label for every "list returned zero records" outcome.

### 3.1. `GET` on a Specific Nonexistent Resource

```http
GET /v1/orders/ORD-MISSING HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/problem+json
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-72ae

{
  "type": "https://api.shop.example/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No matching order was found for the request.",
  "code": "ORDER_NOT_FOUND"
}
```

In this example, `code` is a **custom API extension**. `X-Request-ID` is a correlation/tracing convention, **not a required HTTP header**. `Cache-Control: no-store` is an illustrative policy choice to prevent caching this response; HTTP RFCs allow caching certain `404`s unless directives prevent it.

Not every `404` must include Problem Details. On `HEAD` requests, responses carry no content. Gateways or proxies may also emit `404` with another representation; clients must check status and `Content-Type` before parsing.

### 3.2. An Empty Collection Is Not a Nonexistent Resource

```http
GET /v1/orders?status=cancelled HTTP/1.1
Host: api.shop.example
```

If collection `/v1/orders` exists, the caller is authorized, and zero orders match the filter, a clean response is:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items": [], "total": 0}
```

Never switch to `404` merely because a filter matched zero rows. Endpoints returning bare arrays can equally return `200` + `[]`; what matters is **preserving the collection schema**. Conversely, if a parent resource does not exist—such as `GET /v1/customers/C-MISSING/orders`—returning `404` can make sense under the resource model.

### 3.3. Not Found, Deleted, and `410 Gone`

A resource may never have existed, be soft-deleted, permanently removed, or hidden by policy. An API can choose:

| Scenario | Option to Consider | Condition |
| --- | --- | --- |
| ID never existed or has no current representation | `404` | Standard for an unlocated resource. |
| Resource removed, server knows it is likely permanent and wishes to announce it | `410 Gone` | Not mandatory after every DELETE. |
| Resource exists but caller lacks permission | `403` or `404` | Per information-hiding security policy. |
| Newly created resource not yet visible on read replica | Transient `404` possible in some architectures | Document consistency, read-your-writes, or lookup paths; never turn every `404` into infinite retries. |

If an API advertises `410` for permanently deleted resources, define tombstone retention and **avoid disclosing information** about resources the caller is not permitted to know about. Never assume `410` guarantees data was purged from all backups or downstream systems; that is a separate lifecycle/retention concern.

## 4. Nonexistence in the Context of Each HTTP Method

The same missing resource ID can produce different valid outcomes depending on **method and contract**.

| Request | Contract Question | Statuses to Consider |
| --- | --- | --- |
| `GET /orders/O-X` | Is there a resource to read and permission to access? | `404` if missing/undisclosed. |
| `PATCH /orders/O-X` | Only updates existing resources? | `404` if missing; `412` if precondition fails per rules. |
| `PUT /orders/O-X` | Allows creation at client-chosen URI or replace-only? | `201` if creation allowed, or reject per contract if disallowed. |
| `DELETE /drafts/D-X` | What does API return once already deleted? | `204` or `404` per clear rule; DELETE remains idempotent in intended effect. |
| `POST /orders/O-X/cancellations` | Does parent resource exist and allow cancellation? | `404` if parent missing; `409` if parent delivered/uncancellable. |

### 4.1. `PUT` Does Not Automatically Mean "Upsert Anything"

`PUT` can create a resource at the target URI when permitted by the server; on creation success, `201 Created` is appropriate. Yet an API may restrict creation per business lifecycle rules. For *update-only-if-exists* semantics, clients may use precondition `If-Match: *` when supported; if the target resource has no current representation, the failed condition typically yields `412 Precondition Failed` per HTTP. Distinguish precondition checks from unsupported operations or missing permissions.

### 4.2. Idempotent `DELETE` Does Not Mean Repeated Responses Must Match

The first `DELETE /v1/drafts/D-19` may return `204 No Content`, while the next returns `404 Not Found` because the draft is gone. The intended effect ("no draft remains at that URI") is equivalent. Never trigger an implicit new refund email on every repeated `DELETE`; protect associated business side effects as well.

## 5. Duplicates: One Word Covering Multiple Root Causes

"Duplicate" is not a single error type. Distinguish:

1. **Duplicate resource ID**: client attempts to create a resource at a URI that already has a representation.
2. **Duplicate business key**: repeated partner order code, voucher number, username, or external reference within a uniqueness scope.
3. **Duplicate request from retry**: the same business operation resent because the earlier response was lost.
4. **Duplicate event**: event broker/webhook delivers the same `eventId` multiple times, potentially outside the original HTTP exchange.
5. **Duplicate data under business rules**: matching names, emails, or products; not always a duplicate that must be rejected.

| Cause | Should It Return 409? | Key Handling Guidance |
| --- | --- | --- |
| Business key claimed by another resource | Typically `409 Conflict` | Publish uniqueness scope and resolution path. |
| Create-only PUT with `If-None-Match: *`, target already exists | `412 Precondition Failed` | This is a **failed HTTP precondition**, no need to force into `409`. |
| POST retry with same idempotency key and same payload, operation already finished | Not an error by default | Replay stored outcome per contract without creating a second resource. |
| POST with same idempotency key but different payload | Typically a contract conflict error | Never silently treat two distinct requests as identical. |
| Two events with same ID delivered again | No new HTTP client response necessarily involved | Event consumer deduplicates by scope and storage mechanism. |
| Two people with the same name but different IDs | Not necessarily duplicate | Do not place uniqueness constraints on non-unique attributes. |

**Important:** `409` reflects a **conflict with current resource state**, not a mechanical rule "any database unique violation automatically means `409`." The API layer must know which unique constraint failed and whether it is a publishable business data conflict or an operational issue.

## 6. Example: Creating a Resource with a Duplicate Business Key

Suppose Partner A creates orders with an `externalOrderId` unique **within Partner A's scope**.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ]
}
```

If Partner A already has an order using `WEB-1042` and this request is not a recognized idempotent replay, the server can return:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-9b18

{
  "type": "https://api.shop.example/problems/external-order-id-conflict",
  "title": "Partner order ID already used",
  "status": 409,
  "detail": "The order code cannot be used to create another resource.",
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "field": "externalOrderId"
}
```

`field` is an illustrative extension, not a standard RFC 9457 member. Never include the internal ID, customer name, or sensitive attributes of the conflicting resource in the response unless the caller has access rights.

### 6.1. Uniqueness Scope Can Be a Composite Key

Two partners can use the exact same code `WEB-1042` without referring to **the same order**:

```text
(partner-a, WEB-1042) -> ORD-A-91
(partner-b, WEB-1042) -> ORD-B-12
```

The constraint can look like:

```sql
CREATE TABLE orders (
  id                 VARCHAR(80) PRIMARY KEY,
  partner_id         VARCHAR(80) NOT NULL,
  external_order_id  VARCHAR(120) NOT NULL,
  status             VARCHAR(32) NOT NULL,
  version            BIGINT NOT NULL,
  UNIQUE (partner_id, external_order_id)
);
```

`partner_id` must come from verified identity/authorization or an authorized path binding—never trust an unchecked `partnerId` field sent in the body. Enforce uniqueness **inside storage/transactions** so two concurrent requests cannot both pass application-level checks.

### 6.2. Collision in Another Tenant's Scope Is Not the Current Caller's Fault

If an accidental global unique constraint blocks Partner B from using a code Partner A already used, that is a **data model or contract bug**, never to be "fixed" by disclosing Partner A's code to Partner B. When changing uniqueness scopes, plan migrations, legacy data, cache keys, and access controls.

## 7. Duplicate Resource ID and Create-Only via HTTP Preconditions

If clients are allowed to choose IDs, an API can publish:

```http
PUT /v1/partners/partner-a/orders/WEB-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-None-Match: *
Content-Type: application/json

{"items":[{"sku":"SKU-01","quantity":2}]}
```

`If-None-Match: *` expresses the intent to **write only if the target resource has no current representation**, per HTTP precondition evaluation rules. If the resource already exists:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/resource-already-exists",
  "title": "Resource already exists at selected URI",
  "status": 412,
  "code": "CREATE_PRECONDITION_FAILED"
}
```

If the resource does not yet exist, the request is valid, authorized, and PUT creation is permitted, creation typically returns `201 Created`. This cleanly separates **HTTP conditional ID collisions** from server-detected business key duplicates during POST.

**Do not replace `412` with `409` merely because both "look like duplicates"** if the API committed to standard `If-None-Match` semantics. Nor should preconditions be mistaken for security controls: clients still need namespace and resource authorization.

### 7.1. Do Not Misapply `If-None-Match: *` on a POST Collection

A common design mistake is attaching `If-None-Match: *` to `POST /v1/orders` thinking "create only if `externalOrderId` is not yet taken." That precondition evaluates against **the request's target resource**—here the `/v1/orders` collection itself—not individual `externalOrderId` values inside JSON payloads. Preventing duplicate business keys on POST requires **application-level rules plus unique constraints/idempotency**.

## 8. Duplicates from Retries Are Not Necessarily Errors

A client sends `POST /orders`, the server commits successfully and emits `201`, yet the response drops. The client sees only a **network timeout**, unsure whether the order was created.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /orders + Idempotency-Key K
    A->>D: Record operation K and create ORD-1042
    D-->>A: Commit succeeded
    A--xC: 201 + Location lost
    Note over C: Sees timeout only
    C->>A: POST /orders + same K, same payload
    A->>D: Look up stored operation K
    D-->>A: K -> ORD-1042
    A-->>C: Replay result per contract, no second order created
```

When a provider supports application-layer idempotency:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Idempotency-Key: tenant-a-create-order-1042
Content-Type: application/json

{"externalOrderId":"WEB-1042","items":[{"sku":"SKU-01","quantity":2}]}
```

The provider can return the stored status/body of the creation result or an equivalent documented response; never treat every resent request as "a duplicate order requiring `409`" when a valid replay mechanism exists for the same business operation.

### 8.1. Idempotency Rules That Must Be Written Explicitly

| Rule | Questions to Decide |
| --- | --- |
| Key scope | Unique per tenant, endpoint, operation type, account, or system-wide? |
| Payload consistency | Will reusing a key with a different body, business headers, or target resource be rejected? |
| Retention TTL | After how long does a key expire? How are retries past TTL handled? |
| In-flight state | Do two concurrent requests with the same key return an in-progress result or specific conflict? |
| Replay output | Replays original status, `Location`, body/operation ID, or another specified response? |
| Downstream side effects | Are inventory holds, emails, payment captures, or events guarded against duplication? |

`Idempotency-Key` **is not magic**: the server must durably persist the link between key, payload fingerprint, operation, and outcome while handling concurrency races. A valid key paired with a different payload must never replay the old payload's outcome as if the new request executed.

### 8.2. A Duplicate Business Key Does Not Prove the First Request Succeeded

After a POST timeout, if the client retries and receives `409 EXTERNAL_ORDER_ID_CONFLICT`, two possibilities exist:

- The client's earlier request did create the order, and the response was lost.
- Another operation, actor, or pre-existing record already claimed the business key.

**Never automatically treat `409` as "success"** without checking the operation ID, idempotency key, or querying the resource under proper authorization and comparing key attributes. That is the difference between a **collision** and a **recognized replay**.

## 9. Invalid State: Resource Exists, Yet the Action Is Disallowed

An order has a defined lifecycle:

```mermaid
stateDiagram-v2
    [*] --> created
    created --> confirmed: Confirm
    confirmed --> shipped: Hand over to carrier
    shipped --> delivered: Delivered successfully
    created --> cancelled: Cancel before confirm
    confirmed --> cancelled: Cancel before shipping
    delivered --> [*]
    cancelled --> [*]
```

Under **illustrative rules**, an order can be cancelled in `created` or `confirmed`, yet cannot be cancelled after reaching `shipped` or `delivered`. When a caller tries to cancel a delivered order:

```http
POST /v1/orders/ORD-1042/cancellations HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-ORD-1042-1

{"reason":"customer_request"}
```

If the resource exists and the caller is authorized, yet the current state is `delivered`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Order state does not allow cancellation",
  "status": 409,
  "detail": "Cannot cancel an order that has already been delivered.",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "delivered",
  "allowedStates": ["created", "confirmed"]
}
```

`currentState` and `allowedStates` are **API-defined extensions**. Return them only when the caller is authorized to know; APIs may omit or minimize details to prevent disclosure. Clients must rely on `code` or problem `type` for machine handling, **never parsing `detail` strings** to infer state.

### 9.1. Do Not Confuse `409` with `404` or `422`

- `404`: order does not exist or is undisclosed for the operation.
- `409`: order exists, yet its **current state** conflicts with the cancellation request.
- `422`: request content is understood yet fails semantic validation; e.g., `reason` accepts a fixed enum and the client passed an unsupported value.

In specific APIs, some business rule errors may be modeled as `422` instead of `409`; what matters is **separating "payload itself is invalid" from "payload is valid yet inapplicable in the current state"** while keeping policies consistent and documented.

### 9.2. The State Machine Is Part of the Contract

If an API allows cancelling in `created` and `confirmed`, explain:

- Which states are terminal and irreversible?
- Who is authorized to execute each transition?
- Is the operation synchronous or does it spawn an async job?
- When two transitions arrive simultaneously, which wins?
- Does success return `200`/`201`/`202`/`204`, and what code returns on rejection?
- Once cancellation succeeded, is resending the same cancellation request a **recognized retry** or a new invalid-state operation?

Never publish a `status` enum list without documenting valid transitions and guards.

## 10. Invalid State on Updates: `409` and `412` Differ

Another cause of conflict is **concurrent updates**, not necessarily a state-machine transition.

Client A reads an order and receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ORD-1042","status":"confirmed","shippingNote":"Morning delivery"}
```

Client A updates the note with a precondition:

```http
PATCH /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"shippingNote":"Deliver after 18:00"}
```

Meanwhile, Client B updated the representation, advancing the ETag to `"order-v8"`. Since `If-Match` fails, `412 Precondition Failed` applies:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/stale-resource-version",
  "title": "Resource changed since last read",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION"
}
```

Here the request was blocked by an **HTTP precondition**, not because the shipping note itself was disallowed.

### 10.1. What If `If-Match` Is Omitted?

If a request carries no precondition yet business logic detects a version or state conflict, the API can select `409 Conflict` per contract. An API requiring conditional updates can return `428 Precondition Required` when the client omits `If-Match`, and `412` when the client passes a stale validator.

Never auto-retry by fetching the new ETag and blindly resending **the exact same edit** without checking user intent. Once state changed, the write may no longer make sense; the client must surface the conflict, diff data, or ask the user to decide.

### 10.2. ETag Is a Validator, Not an Arbitrary Version Number

Never parse `"order-v8"` into integer `8` unless the API explicitly documents an ETag scheme. Clients should treat validators as **opaque values** and echo them verbatim in `If-Match`. For strong-comparison updates, use strong ETags; weak validators fail strong comparison in `If-Match` under HTTP rules.

## 11. Avoiding Race Conditions: Check-and-Update Must Be Atomic

A commonly broken handler:

```text
1. SELECT order WHERE id = ORD-1042
2. If state = confirmed then allow cancellation
3. UPDATE state = cancelled
4. Emit OrderCancelled event
```

Between steps 2 and 3, another request can transition the order from `confirmed` to `shipped`. Unless step 3 checks the concurrent condition, the API can cancel an order already handed to the carrier after seeing a stale "valid state."

### 11.1. Conditional Update by State/Version

Illustrative SQL pattern:

```sql
UPDATE orders
SET status = 'cancelled',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status IN ('created', 'confirmed')
  AND version = :expected_version;
```

When **0 rows** are updated, safely determine why:

- No resource exists in the authorized scope?
- Resource exists yet version changed?
- Resource exists yet state no longer permits cancellation?

The outcome determines whether to return `404`/`412`/`409` per contract. Never assume a single cause solely from `0 rows` when the query combines multiple predicates.

To coordinate side effects such as event emission, use a **transactional outbox** updating the resource and recording the outbox event in the same transaction. Outbox workers can deliver duplicates; consumers must still be idempotent. Sending duplicate refund emails on retries is a far worse business bug than returning identical JSON twice.

### 11.2. Duplicate IDs Under Concurrent Creation

Two `POST /orders` requests with the same `(tenant, externalOrderId)` can **both pass** a pre-insert `SELECT` check. Enforce `UNIQUE(tenant_id, external_order_id)` or equivalent storage guarantee. Then map **the exact violated constraint** to the published problem code; never leak raw SQL messages or constraint names in the body.

### 11.3. Do Not Replace Atomicity with More Retries

Retrying merely raises the odds of hitting races if operations are non-atomic. Use proper transactions, isolation/locking/compare-and-swap, and unique constraints; retries are an **extra layer** for network glitches and availability, never a substitute for integrity constraints.

## 12. Problem Details: A Structured Format to Unify Contracts

[RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) defines a problem representation usable with media type `application/problem+json`.

### 12.1. Standard Members

| Member | Meaning | Mandatory per RFC? |
| --- | --- | --- |
| `type` | URI identifying the problem type; defaults to `about:blank` if absent. | Not required to be present. |
| `title` | Short, human-readable summary of the problem type. | Not required to be present. |
| `status` | HTTP status code included for reference in the body. | Not required to be present; should match actual HTTP status. |
| `detail` | Specific explanation for this occurrence of the problem. | Not required to be present. |
| `instance` | URI reference identifying this specific problem occurrence. | Not required to be present. |

`type` can be a stable documentation URI without needing to act as a live API endpoint. `instance` does not automatically mean a `GET`-able link. With `about:blank`, `title` normally matches the standard HTTP status description. Fields like `code`, `field`, `currentState`, and `retryable` in examples **are API-defined extensions**.

### 12.2. One Consistent Error Envelope Without Forcing Identical Statuses

```json
{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Order state does not allow operation",
  "status": 409,
  "detail": "Order has transitioned to delivered.",
  "instance": "/v1/operations/OP-718",
  "code": "ORDER_NOT_CANCELLABLE"
}
```

The body shares the same Problem Details *format* as `404`, `412`, or `422`, yet **does not force** all errors onto one HTTP status. Status plus `type`/`code` let clients pick the right handling path.

Never write client code like:

```javascript
if (problem.detail.includes("delivered")) {
  // Fragile because wording can change or be localized.
}
```

Instead, use the committed problem `type` or extension code:

```javascript
if (problem.code === "ORDER_NOT_CANCELLABLE") {
  // Show appropriate UI, do not retry endlessly.
}
```

### 12.3. Stable Error Codes Have Their Own Lifecycle

An error catalog should document:

| Error Code | HTTP | Category | Auto-Retry? | Recovery Path |
| --- | --- | --- | --- | --- |
| `ORDER_NOT_FOUND` | `404` | Not found | Usually no | Verify ID, permissions, resource lifecycle. |
| `EXTERNAL_ORDER_ID_CONFLICT` | `409` | Duplicate | Not identical request | Reconcile existing resource or pick another valid ID. |
| `ORDER_NOT_CANCELLABLE` | `409` | Wrong state | No | Fetch latest state, offer alternative action. |
| `STALE_RESOURCE_VERSION` | `412` | Precondition | Not identical request | Re-fetch, diff, and re-decide update. |
| `PRECONDITION_REQUIRED` | `428` | Missing precondition | Not identical request | Fetch validator and include required header. |
| `INVALID_ORDER_DATA` | `422` | Validation | Not identical request | Fix fields per schema. |

"Retryable" rules are only **business hints** and must account for method, idempotency, deadline, network failures, resource version, and current state. Never attach `"retryable": true` to every `409` expecting clients to keep retrying.

## 13. Rules for Picking an Error When Multiple Causes Apply Simultaneously

One request can simultaneously have invalid data, missing permissions, and a duplicate business key. Servers must never leak sensitive data before resolving authorization, nor have an erratic check order that makes responses unpredictable for consumers.

Conceptual evaluation flow:

```mermaid
flowchart TD
    A["Request arrives at API"] --> B["Parsing / protocol valid?"]
    B -->|No| E400["400 / 415 / appropriate error"]
    B -->|Yes| C["Authenticate caller"]
    C -->|No| E401["401 + matching challenge"]
    C -->|Yes| D["Check namespace/resource permissions"]
    D -->|No| EAUTH["403 or 404 per policy"]
    D -->|Yes| E["Resolve target and operation"]
    E -->|Required resource missing| E404["404 / 410 if applicable"]
    E -->|Exists| F["Evaluate HTTP preconditions"]
    F -->|Not met| E412["412 / 428 if mandatory condition missing"]
    F -->|Met| G["Validate data and business rules"]
    G -->|Invalid input| E422["400 / 422 per contract"]
    G -->|Duplicate or wrong state| E409["409 with specific code"]
    G -->|Valid| H["Execute transaction atomically"]
    H --> I["2xx or classified error"]
```

**This is an educational diagram, not a mandatory HTTP execution order for every request.** Per HTTP rules, precondition evaluation occurs under specific conditions after standard checks; a request may be rejected for permissions, invalid input, or other errors before evaluating `If-Match`. Real execution order must ensure **no data leaks, no side effects before preconditions pass, and atomic race handling**.

### 13.1. When a Resource Both Does Not Exist or Is Unauthorized

To prevent **ID enumeration**, an API may return `404` even when the resource exists if the caller lacks view permission. In such cases, never return a body like:

```json
{
  "code": "ORDER_EXISTS_BUT_BELONGS_TO_ANOTHER_TENANT"
}
```

That discloses the exact information the policy aims to protect. Reuse a single non-disclosing error code/description across causes. Backend logs can still differentiate internally under access-controlled log policies.

### 13.2. `404` and `409` Can Be Affected by Eventual Consistency

If an API creates a resource via a write service yet a read-replica GET cannot see it immediately, callers can temporarily observe `404`. Document **read-your-writes consistency**, operation-status lookups, or bounded retry guidance if immediate reads are not guaranteed.

Never emit an ambiguous `409` merely because replicas have not converged; nor tell consumers to retry every `404`. Consistency policies must match each endpoint and use case.

## 14. Error Security: Do Not Leak Data Through Responses

Error body design is part of the threat model.

| Risk | Bad Example | Mitigation |
| --- | --- | --- |
| **Existence leak** | `404`/`403` differ in wording, revealing another tenant owns the ID. | Consistent concealment policy when required. |
| **Duplicate data leak** | `409` returns the current owner's email or account number. | Report conflict only as far as caller is authorized. |
| **Business state leak** | Stranger learns order is `delivered`/`paid` via `409`. | Authorize before returning state details. |
| **Internal implementation leak** | Returning SQL exceptions, table names, or stack traces in `detail`. | Map errors to public types; log internals securely. |
| **Unsafe input reflection** | `detail` embeds raw payload into HTML or unescaped logs. | Bound/encode per output context and avoid echoing secrets. |
| **Cross-user caching** | Shared cache serves tenant-specific Problem Details. | Configure proper `Cache-Control`, `Vary`, and cache policies. |
| **Timing leaks** | "Exists" vs. "unauthorized" checks show measurably distinct latencies. | Assess timing risks; never promise eliminating all side channels without real controls. |

`401 Unauthorized` and `403 Forbidden` cannot substitute for each other: `401` relates to credentials/challenges (normally requiring `WWW-Authenticate` per HTTP), whereas `403` expresses refusal despite understanding the request. An API may use `404` to conceal existence when needed. Never use `409` to disclose details of unauthorized resources.

## 15. Retries, Backoff, and When "Errors" Are Recoverable

Some error codes remind the caller to **fix the request**, not retry immediately.

| Observed Scenario | HTTP Response? | Recovery Path |
| --- | --- | --- |
| `404 ORDER_NOT_FOUND` for stable nonexistent ID | Yes | Verify URI and scope; do not retry infinitely. |
| `409 EXTERNAL_ORDER_ID_CONFLICT` | Yes | Reconcile existing resource or choose another business key. |
| `409 ORDER_NOT_CANCELLABLE` | Yes | Fetch latest state and choose an appropriate workflow. |
| `412 STALE_RESOURCE_VERSION` | Yes | Fresh GET, diff, and re-decide; do not overwrite blindly. |
| `428 PRECONDITION_REQUIRED` | Yes | Read validator and send required header. |
| `422 INVALID_ORDER_DATA` | Yes | Fix data per contract. |
| `429 Too Many Requests` | Yes | Slow down, apply backoff and `Retry-After`. |
| `503 Service Unavailable` | Yes | Can retry **per method/idempotency**, with deadline and jitter. |
| `504 Gateway Timeout` | Yes, from gateway | Upstream may have executed request; look up/reconcile. |
| Network timeout, DNS/TCP/TLS failure | Possibly **no HTTP response** | Do not assume server never processed it; be extra careful on POST/payments. |

**Never treat HTTP `409` as a "temporary server error" across the board.** If a resource already occupies the target ID, retrying identically only adds load. If an order is already delivered, retrying cancellation 100 times will never undeliver it.

### 15.1. Retrying POST After Timeouts Must Check Idempotency

For side-effecting POSTs (order creation, payments, refunds), clients must not resend merely because no response arrived. When the contract supports `Idempotency-Key`, reuse **the same key for the same business operation and defined payload**, query operation IDs, and ensure the key is still within TTL. Without idempotency, reconcile via business references before issuing a new operation.

### 15.2. Use `Retry-After` Properly

`Retry-After` can be seconds or an HTTP-date per HTTP semantics and is generally helpful with `429` or `503`. The header never proves the next attempt will succeed, nor turns a wrong-state `409` into a retryable error. Clients still need **attempt caps**, **deadlines**, **backoff**, **jitter**, and idempotency rules for non-safe operations.

## 16. Per-Operation Error Contracts

An API should build a scenario table per endpoint rather than listing generic `400/500`.

| Operation | Case | HTTP | Illustrative Body/Code |
| --- | --- | --- | --- |
| `GET /orders/{id}` | Found and authorized | `200` | Order JSON. |
| `GET /orders/{id}` | Not found/undisclosed | `404` | `ORDER_NOT_FOUND`. |
| `GET /orders?status=x` | No matching items, valid query | `200` | `{"items":[]}`. |
| `POST /orders` | Created successfully | `201` | ID/`Location`. |
| `POST /orders` | Business key conflicts with another resource | `409` | `EXTERNAL_ORDER_ID_CONFLICT`. |
| `POST /orders` | Recognized retry, same idempotency key | Per replay contract | Does not create a second order. |
| `PUT /orders/{id}` + `If-None-Match: *` | Resource already exists | `412` | `CREATE_PRECONDITION_FAILED`. |
| `PATCH /orders/{id}` + `If-Match` | Stale version | `412` | `STALE_RESOURCE_VERSION`. |
| `PATCH /orders/{id}` (precondition required) | Missing `If-Match` | `428` when contract applies | `PRECONDITION_REQUIRED`. |
| `POST /orders/{id}/cancellations` | Order cancellable and cancelled | `200/201/204` per resource model | Response per specific contract. |
| `POST /orders/{id}/cancellations` | Order delivered, uncancellable | `409` | `ORDER_NOT_CANCELLABLE`. |
| `DELETE /drafts/{id}` | Previously deleted | `204` or `404` per contract | No repeated deletion side effects. |

Do not "decorate" docs with every conceivable status without specifying **trigger conditions, codes, and recovery behavior**. For gateway errors, document client fallbacks when HTML/plain text arrives instead of Problem Details.

## 17. Documenting in OpenAPI 3.1

The abbreviated example below specifies three error types in an orders API. This is an **illustrative spec**; production specs must include full request schemas, auth policies, quotas, and additional cases.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Created successfully
          headers:
            Location:
              schema:
                type: string
        "409":
          description: Business key conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Read order details
      responses:
        "200":
          description: Order exists
        "404":
          description: Not found or undisclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
    patch:
      summary: Update order with version control
      parameters:
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
          description: Strong validator from a previously read representation
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
      responses:
        "204":
          description: Updated successfully, no body returned
        "404":
          description: Order does not exist
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "409":
          description: Order state does not allow modification
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "412":
          description: If-Match not satisfied
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "428":
          description: API requires precondition omitted by request
components:
  schemas:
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
        instance:
          type: string
          format: uri-reference
        code:
          type: string
```

### 17.1. Error Schemas Must Preserve Semantic Differences

`Problem` is reused across `404`, `409`, and `412`, yet:

- Actual HTTP statuses **differ** per case.
- `type`/`code` differ so consumers select the right behavior.
- `detail` may be localized and is not a logic key.
- `currentState` and `invalidParams` are conditional extensions that must be documented if used.
- `Location` and resource IDs on success responses must be documented if clients need them for post-retry lookups.

In a real API, `If-Match` is marked required for PATCH in the example OpenAPI; some servers still accept headerless requests and return `428`, yet **declaring `required: true` does not enforce server policy by itself**. Test both server and gateway.

## 18. Client-Side Error Handling: Branching by Status and Code

An HTTP client must never parse error bodies blindly. `204` responses have no body; a `404` from a gateway can be HTML; a network error may have **no Response object**.

Illustrative JavaScript example:

```javascript
async function updateOrderNote(url, note, etag, token) {
  let response;
  try {
    response = await fetch(url, {
      method: "PATCH",
      headers: {
        "Authorization": "Bearer " + token,
        "If-Match": etag,
        "Content-Type": "application/merge-patch+json",
        "Accept": "application/json, application/problem+json"
      },
      body: JSON.stringify({ shippingNote: note })
    });
  } catch (cause) {
    // DNS/TLS/timeout/network: there may be no HTTP response.
    throw new Error("No HTTP response received", { cause });
  }

  if (response.ok) {
    // 204: success, do not attempt to parse JSON.
    if (response.status === 204) return { kind: "updated" };
    return { kind: "updated", status: response.status };
  }

  const type = (response.headers.get("Content-Type") || "").toLowerCase();
  let problem = null;
  if (type.includes("application/problem+json")) {
    try {
      problem = await response.json();
    } catch {
      // Malformed or schema-invalid response: still preserve HTTP status.
    }
  }

  const code = problem && typeof problem.code === "string"
    ? problem.code
    : null;

  if (response.status === 404) {
    return { kind: "not-found" };
  }
  if (response.status === 412 && code === "STALE_RESOURCE_VERSION") {
    return { kind: "reload-and-review" };
  }
  if (response.status === 409 && code === "ORDER_NOT_CANCELLABLE") {
    return { kind: "wrong-state" };
  }
  return { kind: "http-error", status: response.status, code };
}
```

This snippet illustrates **status + code branching** only; it is not a production client. Production code needs `AbortSignal`/timeouts, body size limits, schema verification, tracing, token redaction in logs, bounded retries, and handling for `401`/`403`/`429`/`503` where appropriate. `ORDER_NOT_CANCELLABLE` is not normally returned when editing a note; it is included here to show how a client handles a conflict code from the same system. For real operations, handle only the codes published for that endpoint.

**Crucial rule:** JavaScript `fetch` still resolves to a `Response` object when the server returns `404` or `409`; it does not throw on `4xx/5xx`. Conversely, timeouts or TLS failures reject the promise without any HTTP status.

## 19. Testing Error Contracts and Race Conditions

| Test Case | Input / Condition | Expectation |
| --- | --- | --- |
| GET nonexistent ID | Resource absent, valid caller | `404` and right error code, no internals leaked. |
| GET empty collection | Valid collection with zero matches | `200` + empty collection, never turned into `404`. |
| GET another tenant's resource | Unauthorized caller | No data/existence leaked per `403`/`404` policy. |
| Create duplicate business key | Same `(tenant, externalOrderId)` across two operations | One resource; the other hits conflict per contract. |
| Concurrent create | Two POSTs racing on same unique key | Unique constraint/transaction ensures no duplicate rows. |
| Valid idempotency replay | Same key + same payload | No second resource; replay response per contract. |
| Reused key with different payload | Same key, different content | Never mistakenly apply old result to new payload. |
| Create-only PUT on existing URI | `If-None-Match: *` while resource already exists | `412`, no overwrite. |
| PATCH missing If-Match when required | No precondition supplied | `428` per contract. |
| PATCH stale ETag | `If-Match` fails | `412`, resource unchanged. |
| Cancel delivered order | State `delivered` | `409 ORDER_NOT_CANCELLABLE`, no cancellation recorded. |
| Cancellation racing with shipping | Concurrent ship and cancel requests | Only one valid transition wins atomically. |
| Lost response after commit | POST succeeds while client times out | Lookup/reconciliation prevents duplicate order. |
| Gateway error | `502/504` with HTML or empty body | Client does not assume every error body is valid JSON. |
| Localization | `title`/`detail` change language | Consumers still work via stable `type`/`code`. |
| Error schema evolution | Optional extension added | Old clients ignore unknown field safely if contract allows. |

### 19.1. Do Not Just Mock Responses to Prove Correctness

A mock returning `409` does not prove your unique constraint works when two requests race concurrently. A unit test returning `412` does not prove the handler **avoids database writes before detecting a stale version**. Combine integration tests across storage, gateways, caches, and event brokers, simulating timeouts and races wherever environments allow.

### 19.2. Post-Deployment Observability

Monitor:

- `404` rates per endpoint and properly anonymized tenant; sudden spikes can indicate broken client URIs, replica lag, or ID scanning.
- `409` rates by **error code**: duplicate keys differ from wrong states; never lump them together.
- `412`/`428` by consumer version; spikes after a contract change may indicate a breaking change.
- Idempotency replay counts, collisions, and actual business side effects produced.
- `502/503/504`, network timeouts, p95/p99 latency, and trace IDs.
- Actual emails, refunds, events, or orders **emitted** compared against unique operation IDs.

Metrics must avoid putting personal IDs, account numbers, or private data into high-cardinality labels; logs keep only necessary data under access control.

## 20. Case Study: Both Duplicate Order Error and Uncancellable Error

### 20.1. Context

Partner A sends `POST /v1/orders` with `externalOrderId="WEB-1042"`. The server creates `ORD-1042`, yet the `201` response is lost on the network. The partner resends the request with a **new idempotency key**. The API sees only a colliding business key and returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "title": "Order ID already exists",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT"
}
```

Because the consumer has no endpoint to look up by external reference and did not store an operation ID, support must investigate manually. Later, the consumer tries cancelling `ORD-1042`, yet it has already moved to `shipped` and the API returns another generic `409`:

```json
{"message":"Conflict"}
```

The client cannot tell what to do next because two errors share the same status while having **different causes and recovery paths**.

### 20.2. Contract Failure Analysis

1. Consumer failed to reuse **the same idempotency key for the same business operation**.
2. Provider failed to publish a resource/operation lookup mechanism for dropped responses.
3. Duplicate external ID error lacked a clear stable code or safe reconciliation guidance.
4. Wrong-state cancellation error failed to disclose **permitted causes** so the client could choose another flow.
5. Tests verified only status `409` without verifying business side effects and recoverability.

### 20.3. Redesign Direction

- `POST /orders` supports persisted idempotency keys per scope/TTL; replays with matching payloads do not create a second order.
- Enforce uniqueness on `(tenantId, externalOrderId)` at the storage layer.
- Publish an authorized lookup endpoint, e.g., `GET /v1/orders?externalOrderId=WEB-1042` if business rules allow.
- Distinguish `409 EXTERNAL_ORDER_ID_CONFLICT` from `409 ORDER_NOT_CANCELLABLE` via `type`/`code`, never prose.
- For transitions, check state/version transactionally; ensure cancellation events fire **at most once** per genuine operation.
- After timeouts, clients look up/reconcile before trying a new operation; after wrong-state errors, fetch current state instead of retrying `409` forever.

**Lesson:** Even an accurate status code without **a detailed error contract and recovery mechanisms** can still cause integrated systems to behave incorrectly.

## 21. Practice Exercises

**Exercise 1 — Not Found or Empty Set?** Client calls `GET /v1/orders?status=cancelled`; the query succeeds with zero orders. Should it return `404`? What about `GET /v1/orders/O-MISSING`?

**Exercise 2 — Duplicate Partner Key.** Two partners both use `externalOrderId="1001"`. The platform enforces a global unique constraint and rejects one. Where is the flaw? Propose the right scope.

**Exercise 3 — Retry After Timeout.** A POST order creation committed, yet the client missed `201`. The client resends the same body and gets `409`. Can it conclude the earlier request succeeded? What must it check?

**Exercise 4 — Invalid State.** Order `ORD-9` is already delivered; the client requests cancellation. Prefer `404`, `409`, or `500` when the caller is authorized and payload is valid? What belongs in the body?

**Exercise 5 — Precondition.** Client sends `PATCH` with `If-Match: "v3"` while the server holds `"v4"`. Choose `409` or `412`? What if the server requires the header and the client omits it?

**Exercise 6 — Create-Only PUT.** Client sends `PUT /v1/items/I-1` with `If-None-Match: *` while the resource already exists. May the server return `409` instead of `412` because "both mean duplicate"?

**Exercise 7 — Security.** User A tries GETting Tenant B's ID. The API wishes not to reveal whether the resource exists. How should status and body behave?

**Exercise 8 — Race Condition.** Two requests both observe order `confirmed` and simultaneously ship and cancel. Why is `SELECT` before `UPDATE` insufficient? Propose an update predicate.

**Exercise 9 — Client Error Parsing.** Gateway returns `504` with an HTML body while the API docs specify `application/problem+json` for controller errors. What should the client do?

**Exercise 10 — Compatibility.** An API currently returns `409 ORDER_NOT_CANCELLABLE`. A new version switches it to `422 INVALID_ORDER` without notice. Why could this be a breaking change?

**Exercise 11 — True or False.** "Idempotent DELETE means the second call must return the exact same status code as the first." Explain.

**Exercise 12 — Spike Triage.** Monitoring observes a 10x spike in `409`s after a release. Which operational signals distinguish duplicate keys, invalid states, normalization changes, or retry storms?

<details>
<summary>Suggested Answers</summary>

1. For valid collections, `200` + `[]` or empty envelope is standard; for a specific missing/undisclosed resource, `404` fits.
2. If partner order codes are unique only per partner, the unique key must be `(partnerId, externalOrderId)`, deriving partner from trusted auth and checking permissions.
3. No. It could be the earlier request, or another operation. Check idempotency key/operation ID or query the resource under authorization and compare attributes and business state.
4. `409 Conflict` fits because the resource exists yet cannot be cancelled in `delivered`; return stable `type`/`code` and safe details without leaking unauthorized data.
5. `412 Precondition Failed` when `If-Match` fails; `428 Precondition Required` when the contract requires a precondition omitted by the request.
6. When the server evaluates `If-None-Match: *` and the target already exists, `412` is the standard HTTP precondition failure outcome—never swap to `409` arbitrarily.
7. Return `404` with a body disclosing neither ownership nor existence, applied consistently per policy; always enforce object-level authorization.
8. Both operations can read the same stale state. Use conditional updates/compare-and-swap on state, version, or locks/transactions; only one valid transition commits, and side effects fire only for the confirmed operation.
9. Preserve `504`, inspect `Content-Type` before parsing, and apply a non-JSON fallback; do not assume the backend failed to execute the operation.
10. Clients branch on HTTP status and code; changing both alters recovery flows, retries, and UI. Requires migration/versioning/deprecation or compatibility contracts.
11. False. DELETE is idempotent in **intended effect**, not requiring identical response statuses across calls. First `204`, second `404` can both be valid.
12. Break down metrics by `type`/`code`, endpoint, anonymized tenant, requestId, idempotency replays, payload fingerprints, deployment version, unique constraint violations, and resource states; inspect gateway retries and timeouts.

</details>

## 22. Checklist for Building a Reliable Error Contract

1. **Target resource:** clearly define what counts as missing, undisclosed, or permanently removed; never confuse empty collections with `404`.
2. **Business keys:** define uniqueness scope (tenant/partner/parent); distinguish ID collisions, duplicate data, and valid replays.
3. **State machine:** publish allowed states, forbidden transitions, repeated-call outcomes, and when side effects execute.
4. **HTTP statuses:** pick `404/410`, `409`, `412`, `422`, `428` semantically; never dump predictable errors into `500`.
5. **Preconditions:** when using `ETag`, `If-Match`, or `If-None-Match`, evaluate per HTTP semantics before writes and return accurate errors.
6. **Error bodies:** define Problem Details or a stable schema with `type`/`code` sufficient for consumer branching without parsing `detail`.
7. **Permissions and privacy:** never leak other resources/tenants via status, body, caching, or conflict details.
8. **Retries:** clarify which errors need input fixes, state refreshes, or bounded retries with deadlines/backoff; never duplicate side effects after timeouts.
9. **Concurrency:** enforce unique constraints, atomic state transitions, version checks, and outbox/dedup patterns; never rely solely on `SELECT` then `INSERT/UPDATE`.
10. **Proxies/gateways:** ensure clients safely fall back on HTML errors, empty bodies, `502/504`, and network exceptions.
11. **Docs and tests:** OpenAPI specifies each response code and content schema; integration tests cover races, replays, and missing responses.
12. **Compatibility:** changing status codes, error codes, body shapes, disclosure rules, or retry semantics are governed contract changes.

## 23. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meanings of `404`, `409`, `410`, `412`, methods, validators, and preconditions.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, `type`, `title`, `status`, `detail`, `instance`, and extensions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching certain error responses, `Cache-Control`, and shared-cache implications.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): partial updates and conflict handling.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): declaring response codes, body schemas, headers, and API contract parameters.

**Key takeaway:** **`404`** answers missing or undisclosed resources; **`409`** describes conflicts with current state, including duplicate business keys or disallowed business transitions; **`412`** signals a failed HTTP precondition; **`422`** fits semantically unprocessable request content when applicable. A solid error contract adds **stable error codes, security, concurrency safety, and clear recovery paths** so clients know when to fix input, fetch fresh state, reconcile, or retry under strict bounds.
