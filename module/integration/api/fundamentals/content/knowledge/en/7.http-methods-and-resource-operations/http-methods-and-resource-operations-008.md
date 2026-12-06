# Distinguishing Safe Methods from Idempotent Methods

A sales application sends a stock reservation request to the warehouse service but **times out** before receiving a response. Should it call again? What if it called `GET` to read inventory, what if it called `PUT` to update status, and what if it called `POST` to create a reservation? The answer depends on **HTTP method semantics** and **the business contract the server actually guarantees**, not solely on whether the request was sent successfully.

In the **INTEGRATION_API_FUNDAMENTALS** module, APIs are designed as a **communication contract between systems**, covering the request–response model, resource operations, error handling, reliability, security, performance, and compatibility. This lesson belongs to the **HTTP Method Semantics and Resource Operations** chapter, focusing on distinguishing two foundational properties:

- **Safe:** a method is not used by the client to request a change to resource state on the server.
- **Idempotent:** multiple **identical** requests using that method have the same **intended effect on the server** as executing it once.

The two properties are **not synonymous**. A method can be **unsafe yet still idempotent**; classic examples are `PUT` and `DELETE`. Understanding the distinction helps consumers avoid creating duplicate transactions, allows proxies or HTTP clients to perform valid optimizations, and informs accurate retry design.

> Endpoints, SKU codes, reservation requests, and numbers in this lesson are **illustrative examples only**. Method semantics follow HTTP Semantics (RFC 9110), while detailed behavior of each endpoint must still be published in the API contract.

## 1. Definitions and Quick Litmus Questions

### 1.1. Safe methods — the client does not request a state change

A method is considered **safe** if its defined semantics are essentially **read-only**: the client does not request and does not expect the server to alter resource state merely because the request was made.

Example:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

The intent is **viewing available stock**, not creating a reservation, deducting stock, or marking delivered. If a client needs an action with business side effects, it must choose a method and endpoint expressing that action.

**Safe does not mean the server changes zero bytes of data.** The server can write access logs, metrics, or increment hit counters as **incidental side effects** not requested by the client. What matters is that the request does not ask to alter the target resource's business state. Automated side effects of this sort must never turn a read operation into a business transaction such as charging money or placing an order.

A practical litmus question:

> "If a browser, crawler, or prefetch system automatically calls this URI with `GET`, could it accidentally place an order, delete data, or send a money-transfer command?"

If **yes**, the API is violating `GET`'s safety expectation.

### 1.2. Idempotent methods — repeating does not accumulate intended effects

A method is **idempotent** if the **intended effect** on the server of multiple identical requests is the same as that of a single request. One can picture a state transformation `f`:

```text
f(f(state)) = f(state)
```

The formula is a simplified model: it speaks to **intended effect per method semantics**, not that every byte of system state stays immutable. The server can still record distinct logs or metrics for each received request.

For example, a client wants to set a configuration's display name to `"South Warehouse"`:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "displayName": "South Warehouse",
  "allowBackorder": false
}
```

If the `PUT` endpoint is designed properly to replace resource state per the published representation, resending **the exact same request** does not mean "rename one more time," nor must it toggle `allowBackorder`. The final goal remains the requested configuration.

However, **responses can differ**: the first time `201 Created` if the resource is new, and later `200 OK` or `204 No Content` when the resource already exists. Idempotency does not mean "response status/body is always identical."

### 1.3. Comparison table of both properties

| Criterion | Safe | Idempotent |
| --- | --- | --- |
| Question | Does the client **request changing** resource state? | Does **resending the same request** multiply/accumulate the intended effect? |
| Primary focus | **Read-only** intent, avoiding unwanted side effects | Behavior when requests are **repeated**, especially on retry |
| Allowed to write access logs/metrics? | Possible, even on safe methods | Possible, even on idempotent methods |
| Requires responses across calls to match? | No | No |
| Automatically guarantees access permission? | No | No |
| Automatically guarantees transaction success? | No | No |
| Relationship | **Every safe method is idempotent** per HTTP | **Not every idempotent method is safe** |

**Keep in mind:** HTTP defines properties at the **method level**. A poorly implemented endpoint can violate standard expectations, yet that does not make us call `GET` an unsafe method; we must fix the contract or implementation of the offending endpoint.

## 2. Matrix of HTTP Methods

| Method | Safe per HTTP? | Idempotent per HTTP? | Common Intent | Points of Attention |
| --- | --- | --- | --- | --- |
| `GET` | **Yes** | **Yes** | Read representation | Data can change between two reads due to another actor |
| `HEAD` | **Yes** | **Yes** | Fetch metadata like `GET` without response body | Server may still inspect resource, create logs |
| `OPTIONS` | **Yes** | **Yes** | Query communication options | Can be used in CORS preflight |
| `TRACE` | **Yes** | **Yes** | HTTP request loopback diagnostics | Often disabled for security reasons; not needed for APIs |
| `PUT` | **No** | **Yes** | Create/replace resource state at chosen URI | Modifies resource, yet repeating same request preserves intended effect |
| `DELETE` | **No** | **Yes** | Request removing resource link/state | Subsequent calls may return `404` and stay idempotent |
| `POST` | **No** | **Not by default** | Submit data to create/process tasks | Can create multiple transactions if resent |
| `PATCH` | **No** | **Not by default** | Partially modify a resource | Specific patch types can be designed idempotent or not |
| `CONNECT` | **No** | **No** | Request establishing a tunnel | Not a typical JSON resource-manipulation method |

The table reflects **standard method semantics**, not a claim that every real-world server implements them properly. Specifically:

- **Safe implies idempotent**: repeating an action that requests no state change produces no cumulative business effect from that request.
- **`PUT` and `DELETE` are idempotent yet not safe**: they are permitted to request modifying or removing resources.
- **`POST` and `PATCH` are not guaranteed idempotent by the method**: applications **can add** mechanisms to make a specific request type safe to repeat.
- `TRACE` is safe/idempotent per HTTP semantics, yet should be restricted or disabled without a clear need; semantic safety **does not mean security safety**.

## 3. Practical Example: GET Is Safe Yet Read Results Can Differ

Suppose the warehouse holds 12 units of `SKU-101`. The client sends:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

First read:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "inventory-v12"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12
}
```

Between two calls, **another system** may reserve 3 units. The second `GET` returns `availableQuantity: 9` and a new `ETag`. That **does not strip `GET` of safety/idempotency**, because the read request did not ask to alter the quantity.

Distinguish three sources of change:

1. Changes **requested by the caller**: e.g., a reservation `POST` reducing available stock.
2. Changes caused by **another actor or time**: another user ordering, a reservation timer expiring.
3. **Auxiliary** side effects: access logs, request counters, tracing.

`GET`'s safety and idempotency address **(1)**; they do not mean **(2)** or **(3)** cannot occur.

### 3.1. Anti-pattern: using GET to execute an action

Do not design:

```http
GET /v1/orders/order-1042/confirm HTTP/1.1
Host: api.sales.example
```

when the real behavior is **confirming an order, charging money, or emitting shipping events**. Similarly:

```text
GET /v1/reservations?sku=SKU-101&quantity=2&action=reserve
GET /v1/users/u-123?delete=true
GET /v1/payments/p-1?retryCharge=true
```

These requests can be sent by **browser prefetchers, crawlers, cache refreshes, monitoring tools, or link-preview generators** with no intent to execute a transaction. Turning them into business mutations violates method safety expectations.

A better design:

```http
POST /v1/orders/order-1042/confirm HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Idempotency-Key: confirm-order-1042
```

This is an example of a **resource action** using `POST`. If the API decides to model order status as an updatable resource, `PUT`/`PATCH` with preconditions can also be reasonable. The core point: **do not use a safe method to request business side effects**.

### 3.2. Safe does not mean "anyone may read"

`GET` is safe regarding **state semantics**, not regarding **security**. `GET /v1/customers/123` still requires authentication and per-resource authorization; URLs containing tokens or secrets can still be captured in logs, browser history, proxies, and analytics.

An API using HTTPS, CORS, and `GET` does not automatically guarantee zero data leaks. Likewise, calling `GET` repeatedly can incur resource costs or hit rate limits. **Safe does not mean free, error-proof, or always safe to retry infinitely**.

## 4. PUT: Modifies State Yet Is Idempotent

### 4.1. Same PUT request establishes the same desired state

Suppose a client manages a configuration resource:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "displayName": "South Warehouse",
  "allowBackorder": false,
  "reservationTimeoutMinutes": 30
}
```

An illustrative sequence:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Warehouse Config API
    participant D as Database
    C->>A: PUT /warehouse-settings/WH-HCM (config A)
    A->>D: Set resource state to A
    D-->>A: Success
    A--xC: Response lost due to network
    C->>A: Retry same PUT (still config A)
    A->>D: Ensure desired state remains A
    D-->>A: Success
    A-->>C: 200 / 204 per contract
```

`PUT` is **not safe** because the client requests modifying data. Yet it is **idempotent** if two identical submissions guide the resource toward the same desired state `A`, without stacking effects like "adding 30 more minutes" each time.

When `PUT` creates a new resource, `201 Created` is suitable; when replacing an existing resource, `200 OK` or `204 No Content` can be used. **Statuses between the first and subsequent calls do not have to match**.

### 4.2. Designs that break idempotency

It is semantically wrong if a `PUT` endpoint executes:

```text
PUT /v1/warehouses/WH-HCM/stock
{"quantity":2}

Internal meaning: availableQuantity += 2
```

Calling twice **adds 4**, unlike adding 2 once. This is an **increment** operation, not "set quantity to 2." You should use a different operation contract (usually `POST` for adjustment transactions, with deduplication) or design `PUT` to **set an explicitly identified state**.

Even when the server writes an audit log on each `PUT`, method idempotency still focuses on the **intended effect** on the resource. However, if each repeated submission charges more money, issues another shipping command, or creates another new order as the primary business effect, the design fails to uphold idempotency expectations.

### 4.3. Idempotent PUT still risks overwriting someone else's update

Example:

1. Client A reads config at version `"v3"`.
2. Client B updates config to `"v4"`.
3. Client A retries an unconditional stale `PUT` and overwrites B's change.

`PUT` can remain idempotent for **request A**, yet it does not **automatically resolve concurrent conflicts**. When it matters, use **ETag + `If-Match`** or an equivalent concurrency mechanism:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
If-Match: "v3"
Content-Type: application/json

{"displayName":"South Warehouse","allowBackorder":false,"reservationTimeoutMinutes":30}
```

If the current ETag differs from `"v3"`, `412 Precondition Failed` can be returned so the client re-reads and handles the conflict. If the provider mandates preconditions on updates, `428 Precondition Required` can fit when `If-Match` is omitted. Repeating a conditional request can also yield different responses after the first attempt; **idempotency does not demand repeated success**.

## 5. DELETE: Idempotent Does Not Mean Returning the Same Code

Suppose an API publishes that:

```http
DELETE /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
```

will **cancel a stock reservation** (possibly a logical delete, not necessarily physical deletion). Two calls:

| Call | State Before | State After | Possible Response |
| --- | --- | --- | --- |
| Call 1 | `active` | `cancelled` | `204 No Content` |
| Call 2 | `cancelled` | Still `cancelled` | `404 Not Found`, `410 Gone`, or `204` per contract |

The **intended effect** of repeated calls does not "cancel the reservation one more time" or deduct stock again; that is idempotent. Yet the two responses **do not have to look alike**.

### 5.1. Clearly publish what "delete" means

The `DELETE` method **does not automatically guarantee physical erasure of all copies**. The server can unlink the URI from data, mark a logical delete, cancel a reservation request, or enqueue deletion per contract. Thus a `204` response merely signals the request was processed successfully without a body; **it does not prove backups/logs were purged**.

If cancellation takes time, the API can use `202 Accepted` and provide a job resource to track results. Never claim "completed" when only the command was received.

### 5.2. Watch side effects when DELETE is retried

A flawed implementation might "add 2 units back to stock every time DELETE arrives" without checking whether the reservation was already cancelled. The second call inflates inventory incorrectly. To preserve idempotency, the server must ensure **cancelling the reservation and releasing stock** only apply on a valid state transition, e.g., `active → cancelled`, and perform nothing further once the resource is already `cancelled`.

In distributed systems, this may demand atomic state updates, locks/contention control, and event deduplication; you cannot rely solely on the method name.

## 6. POST: Not Idempotent by Default and the Duplicate-Submission Problem

`POST` is very commonly used to create a new resource or ask the system to execute a business operation. Example:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku":"SKU-101","quantity":2}]
}
```

Suppose the server creates `res_8472` and sends `201 Created`, but the response is lost:

```mermaid
sequenceDiagram
    autonumber
    participant C as Sales System
    participant S as Warehouse API
    participant D as Data Store
    C->>S: POST create reservation order-1042
    S->>D: Create res_8472
    D-->>S: Commit
    S--xC: 201 Created lost
    Note over C: Timeout = outcome unknown
    C->>S: Retry POST (without deduplication)
    S->>D: May create res_8473 again
    D-->>S: Commit
    S-->>C: 201 Created res_8473
```

The result can be **two reservations for the same order**. This does not contradict HTTP because `POST` is **not defined as idempotent by default**. A client seeing only a timeout cannot know whether the first transaction committed.

### 6.1. Idempotency-Key adds contract-level guarantees

An API can publish a mechanism:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-order-1042

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku":"SKU-101","quantity":2}]
}
```

When **the same key and same payload** are resent within the validity window, the provider can guarantee **not creating another business transaction**, while returning the original result or a specified status.

However, merely having a header name **does not create the guarantee**. The contract must define at least:

1. **Key scope** — per tenant, caller, endpoint, action type, or system-wide?
2. **Definition of "same request"** — byte-for-byte identical body, canonicalized meaning, or which fingerprint? Do method/URI participate?
3. **Retention duration** — how long is the key recognized? What happens if resent after expiry?
4. **Concurrent requests** — how are two simultaneous requests with the same key executed once atomically?
5. **Same key, different payload** — return `409` or published behavior, never silently reuse another transaction's result.
6. **First attempt still processing** — return `202`, `409`, short wait, or what tracking mechanism? Does it distinguish completion/failure?
7. **Returned result** — same ID/response, or fetch current state via read API?
8. **Crash recovery** — if the server dies after commit but before recording the deduplication outcome, how is it handled?

Example of **application convention**, not fixed status codes for every system:

| Request | Expected Outcome |
| --- | --- |
| New key + valid payload | Create exactly one `reservation`, return `201 Created` |
| Same key + same payload, first completed | Return result matching original transaction, no second copy created |
| Same key + different payload | `409 Conflict` with error code `IDEMPOTENCY_KEY_REUSED` |
| Same key while first request is processing | Return in-progress status or documented waiting mechanism |
| Key validity expired | May be treated as a new request; consumer must understand risk and reconcile |

Note: unique business keys like `externalOrderId`, database uniqueness constraints, or order-code lookup APIs can supplement deduplication. **An idempotency header does not replace atomic data transactions and business rules.**

### 6.2. Deduplication does not mean an "exactly-once" guarantee

In distributed networks, requests can repeat at clients, proxies, message brokers, or workers. Idempotency mechanisms aim to ensure **the corresponding business effect is not multiplied** within the committed scope. It does not prove a request traveled the network once, that every external side effect ran once, or that the client received the result.

If an API creates a reservation and emits an event to an ERP, **writing state**, **persisting the deduplication key**, and **emitting the event** must all be designed consistently. Transactions combined with an outbox and consumer deduplication can be used when appropriate. Do not advertise "end-to-end exactly-once" merely because the server has an `idempotency_keys` table.

## 7. PATCH: Not Idempotent by Default Yet Can Be Designed Idempotent

`PATCH` expresses a **partial modification** of a resource per a patch document and API-supported media type. Two patches with different syntaxes can yield very different properties.

### 7.1. Value-setting PATCH: can be idempotent

Example using JSON Merge Patch:

```http
PATCH /v1/orders/order-1042 HTTP/1.1
Host: api.sales.example
Content-Type: application/merge-patch+json

{"deliveryNote":"Deliver after 6 PM"}
```

If the contract says the operation merely **sets `deliveryNote` to a fixed string**, resending the same patch normally does not change the desired outcome. Still, check side effects such as emitting events, bumping versions, or marking updated: if those are business effects that must not repeat, the provider must guard them per spec. Do not declare an entire `PATCH` endpoint idempotent just because one value-setting example happens to be repeatable.

### 7.2. Accumulative PATCH: not idempotent

Example of JSON Patch (RFC 6902) appending an element to the end of an array:

```http
PATCH /v1/orders/order-1042 HTTP/1.1
Host: api.sales.example
Content-Type: application/json-patch+json

[
  {"op":"add","path":"/tags/-","value":"priority"}
]
```

If the server allows duplicate array items, the first call adds one tag and the second adds another. **This is not an idempotent operation.** Operations like incrementing `quantity += 2`, appending a history entry, or adding a transaction can also accumulate effects.

Evaluate **the semantics of the patch document**, not just the method name. When conflict risk exists, clients can use `If-Match`; however, **preconditions do not automatically turn every edit into an idempotent operation**. They help detect changed state to avoid applying an inappropriate patch.

## 8. On Timeout, Which Requests Should Be Retried?

Safety/idempotency is **an important input** for setting a retry policy, not a license for infinite retries. You also need **error type, whether outcome is known, deadlines, load, and deduplication mechanisms**.

```mermaid
flowchart TD
    S["Request hit network error / timeout"]
    R{"Confirmed final outcome received?"}
    F["Handle outcome per status and contract"]
    I{"Is method idempotent or does endpoint commit to deduplication?"}
    K{"Can outcome be looked up by business key?"}
    Q["Look up / reconcile state before deciding"]
    N["Do not retry blindly; report unknown status"]
    B["Bounded retry, backoff + jitter,<br/>timeout/deadline and quota check"]
    S --> R
    R -->|"Yes"| F
    R -->|"Not yet"| I
    I -->|"Yes"| B
    I -->|"No"| K
    K -->|"Yes"| Q
    K -->|"No"| N
```

### 8.1. Preliminary decision matrix

| Operation | When response is lost after sending | Handling |
| --- | --- | --- |
| `GET` reading inventory | Requests no business side effects | Can re-read when needed, bounded retries; data may have changed |
| `HEAD` checking metadata | Safe/idempotent | Can retry with appropriate limits |
| `PUT` setting config | Method-idempotent, yet may overwrite another actor | Consider retrying same request, especially with `If-Match` for concurrency |
| `DELETE` cancelling a resource | Method-idempotent | Can retry per policy; accept differing statuses across calls |
| `POST` creating reservation without deduplication | Outcome may have committed, unknown | **Do not retry blindly**; prefer lookup by order code/reconciliation |
| `POST` creating reservation with reliable deduplication key | Committed not to duplicate within key scope | Can retry **same key and payload** while valid, per policy |
| `PATCH` value-setting update with proper preconditions | Can be designed idempotent | Verify exact semantics and concurrency controls before retrying |
| `PATCH` incrementing quantity/appending items | Can multiply effect | Do not retry blindly; use dedicated deduplicated operation or status lookup |

### 8.2. Not every HTTP status should be retried

- `400`, `415`, `422` due to bad payload/schema: **fix the request**, do not resend identically.
- `401`, `403`: resolve authentication/permissions; do not retry continuously just because the method is idempotent.
- `404` on `GET`: may mean non-existent resource, wrong route, or not yet created; follow application semantics.
- `409` or `412`: handle conflict/state or precondition; retrying the same request infinitely rarely resolves it.
- `429 Too Many Requests`: respect quota/`Retry-After` if present, reasonable backoff; stop if deadline is exceeded.
- `503 Service Unavailable` or some gateway errors `502`/`504`: consider retrying per policy, **never assume the request's side effects did not happen**.
- Connection refused **before the request was sent** differs from a timeout **after the server may have processed it**. Use what the HTTP client actually knows, do not guess.

`Retry-After` can specify wait duration as seconds or an HTTP-date where applicable; whether an operation with side effects can be retried **still depends on idempotency**.

### 8.3. A bounded retry policy

```text
Input: request, overall deadline, retry policy, idempotency contract

1. Send request, set per-attempt timeout.
2. If clear final outcome received: handle per contract; do not retry out of habit.
3. If transient error and safe retry basis exists:
   - confirm method or endpoint has needed guarantees;
   - keep identical method, target, payload, and idempotency key for retry;
   - check if deadline/attempt limit is exhausted;
   - delay with exponential backoff + jitter, honoring Retry-After;
   - retry with identical semantic information.
4. If no safe retry basis exists:
   - look up status by transaction ID or idempotency key if supported;
   - if still undetermined, record "unknown" state for reconciliation.
5. Log metrics/logs/traces without exposing tokens or sensitive data.
```

Bounded retries help reliability yet can **amplify load** when a service is overloaded. Client, SDK, gateway, and worker layers must not each independently retry many times without a shared budget. Automated retries combined with timeouts and backoff must be tested under realistic network latency and failovers.

## 9. Related Concepts That Differ

### 9.1. Safe differs from cacheable

`GET` and `HEAD` are safe, yet **that does not mean every response may be cached**. Cacheability depends on method, status, headers, and HTTP rules; responses containing per-user data may need `Cache-Control: private` or `no-store`.

`POST` under certain conditions can also be cached per specification if explicit conditions are published; one should not teach that "only `GET` relates to caching." **Cacheability is a separate property** from safe and idempotent.

### 9.2. Idempotent differs from atomic transactions

Idempotency guarantees the behavior of a repeated request semantically, yet does not automatically ensure:

- Two **different** operations execute atomically or in desired order.
- A transaction spanning multiple resources succeeds all-or-nothing or rolls back completely.
- Retries do not overwrite another actor's changes.
- Side effects to a third-party system are sent strictly once.

For instance, two different `PUT`s arriving at the same resource can result in **last-write-wins**; each `PUT` may be idempotent when repeated alone, yet processing order still dictates final state.

### 9.3. Idempotent differs from "identical response"

A `DELETE` can return `204` then `404`. A first creating `PUT` returns `201`, a later replacing one returns `204`. A `GET` can return different content updated by another actor. **Do not test idempotency simply by comparing response strings**; observe final state and business effects.

### 9.4. Safe does not mean no security needed

`GET` can read personal information or financial data. The server still needs authentication and authorization. An API misusing `GET` for side-effecting actions can also be triggered accidentally by visiting pages/links; CORS and SameSite cookies are no excuse for permitting state changes via `GET`. Preserving method semantics is an important layer of secure design, **not a replacement for CSRF/authorization defenses where needed**.

### 9.5. Having the same idempotency key does not guarantee it is the same request

`Idempotency-Key: order-1042` is insufficient to determine equivalence if requests differ in tenant, method, endpoint, payload, or key expiry. The server must enforce matching rules scoped properly, and never let callers use another tenant's key to retrieve transaction results they have no right to view.

## 10. Designing Contract Tests for Safe and Idempotent Behavior

Checking a single `200` response cannot prove an endpoint preserves semantics under repetition or network errors. Verify **before–after state** and **business side effects**.

### 10.1. Illustrative test case matrix

| ID | Test Condition | Action | Evidence to Verify |
| --- | --- | --- | --- |
| SAFE-01 | Warehouse has 12 units, no external changes | Send same `GET inventory` twice | Zero reservation/deduction transactions created by both requests; logs/metrics may rise |
| SAFE-02 | Order exists in `pending` state | Send `GET` to every read endpoint clients will use | No endpoint accidentally confirms order/sends payment command |
| IDEMP-01 | Warehouse config at version `v3` | Send same valid `PUT` twice | Desired state matches first call; no cumulative business changes |
| IDEMP-02 | An `active` reservation | Send same `DELETE` twice | Transitions `active → cancelled` only once; does not release stock twice |
| POST-01 | No deduplication | Send two identical resource-creating `POST`s in test environment | Observe duplicate-creation risk and identify protections to add |
| POST-02 | Has contract idempotency | Resend same key/payload after lost response | One reservation; recovery path returns result |
| POST-03 | Has contract idempotency | Send same key with different payload | Published error returned; never misuses previous transaction data |
| POST-04 | Has contract idempotency | Send two concurrent requests with same key | Only one business effect; concurrency control works |
| PATCH-01 | `note` has old value | Send patch setting `note` to new value twice | If declared idempotent, final business state is stable |
| PATCH-02 | Tag list allows duplicates | Send JSON Patch appending tag to end of array twice | Recognize accumulation; do not classify endpoint as idempotent by default |
| CONC-01 | Clients A/B concurrently edit a resource | A sends stale `If-Match` | Receives `412`, does not overwrite B's newer update |
| NET-01 | Server committed yet response was lost | Retry corresponding operation | Distinguish safe retry from case needing reconciliation |

For `POST-01`, **run only on test data/environments**; never intentionally create duplicate transactions in production.

### 10.2. Do not overlook environment and side effects

A meaningful test needs to identify:

- **Source of truth** to observe resource counts and states after calls.
- Whether there are **background jobs, events, emails, payments, inventory changes**, or other side effects.
- How to reset initial data so tests are repeatable.
- Whether any proxy, HTTP client, gateway, or worker automatically retries and increases request counts.
- Idempotency key retention duration, tenant scope, and concurrent request handling.
- Whether responses may differ because a resource was just created, deleted, changed ETag, or changed concurrently.

**The test goal is not that every repeated request returns identical JSON**, but that **no unintended business effect occurs** and consumers observe contract-compliant behavior.

## 11. Case Scenarios and Solution Guides

### Exercise 1: GET used to send confirmation emails

A system designs `GET /v1/orders/order-1042/send-confirmation-email`, sending an additional email on every call.

**Question:** Is the method safe and idempotent? How to fix it?

**Solution guide:** Standard `GET` is safe/idempotent; this endpoint **misimplements `GET` semantics** because it requests a send-email side effect. Switch to `POST` for a notification-sending command and design deduplication by event/order ID if retries are needed. Only if querying whether an email was already sent is `GET` suitable.

### Exercise 2: Second DELETE returns 404

`DELETE /v1/reservations/res_8472` returns `204` the first time and `404` the second time. The database records only one cancellation/stock release.

**Question:** Does this violate idempotency?

**Solution guide:** No. **Intended effect** on the resource is identical after one or multiple requests. HTTP status can differ because the resource is no longer in its initial state. The contract should specify how consumers interpret `404` when reconciling cancellation outcomes.

### Exercise 3: Payment creation POST times out

A client sends `POST /v1/payments`, times out waiting for the response, and does not know whether money was charged.

**Question:** Should it immediately resend an identical `POST`?

**Solution guide:** Not safely if the endpoint lacks idempotency/lookup support. Must use an idempotency key or unique payment ID and a contract lookup/reconciliation path. Payments having external side effects beyond the database makes deduplication and payment-gateway coordination even more critical.

### Exercise 4: PUT does not increment quantity yet loses a colleague's update

Client A resends a stale configuration `PUT` after B already changed the reservation hold minutes.

**Question:** `PUT` is idempotent yet caused a data bug—why?

**Solution guide:** Idempotency only concerns repeating **the exact same request**; it does not stop overwrites between **two different requests**. Use `ETag`/`If-Match`, version checks, or proper concurrency control to avoid lost updates.

### Exercise 5: PATCH incrementing loyalty points

`PATCH /v1/loyalty-accounts/a-91` has body `{"incrementPoints":10}`. Sending twice adds 20 points.

**Question:** Can PATCH be considered idempotent?

**Solution guide:** Not with this accumulative semantics. If the operation needs retries, use a command/transaction with a unique ID and deduplication, or switch to setting a target state with appropriate preconditions when domain rules allow. Do not infer idempotency from the method name.

### Exercise 6: GET returns different data after one minute

`GET inventory` returns 12 first, and 9 next because another customer just placed an order.

**Question:** Does this violate safe/idempotent?

**Solution guide:** No. Neither read requested a data change; the change was caused by **another actor**. If the consumer needs a consistent snapshot, the contract must provide versioning, ETag, snapshot tokens, or appropriate read transactions rather than expecting the `GET` method to freeze the outside world.

## 12. Checklist for Choosing Methods and Retry Policies

1. **Does the action change business state?** If yes, never use `GET`/`HEAD` to trigger it.
2. **Are the chosen resource/URI semantically accurate?** Reading, creating, replacing, partial editing, and deleting are distinct operations.
3. **If resending the same request, does the intended effect multiply?** If yes, the endpoint does not preserve idempotency; pick another method/design or add deduplication.
4. **Are there side effects outside the primary resource?** Events, inventory, invoices, emails, payments, and background jobs must be accounted for.
5. **How are same key/payload defined?** When using idempotency, define scope, retention, concurrent handling, payload mismatch, and outcome lookup.
6. **Where did the timeout happen?** Does the client know for sure the request wasn't sent, or might the server have committed?
7. **Can data from other actors change concurrently?** If yes, consider `If-Match`, versioning, and conflict handling.
8. **Are retries bounded?** Finalize total deadline, backoff, jitter, quotas, `Retry-After`, and cross-layer retry budgets.
9. **Is resource-level authorization enforced?** Safe/idempotent do not replace authentication, authorization, and leak prevention.
10. **Have repeated calls and lost responses been tested in practice?** Measure final business effects and side effects, not just status codes or JSON responses.

## Key Takeaways

**Safe = does not request changing business state. Idempotent = sending the same request multiple times has the same intended effect as sending it once.** Safe implies idempotent, whereas idempotent **does not imply** safe: `PUT` and `DELETE` are permitted to modify resources while remaining idempotent. `POST` and `PATCH` are **not idempotent by default**, although individual endpoints can have deduplication mechanisms or suitable update semantics.

In a reliable integration contract, do not rely on the method name alone to decide retries. Specify **business behavior, outcome observability, concurrency, idempotency retention, and cross-system side effects**. That ensures request–response handling, network error recovery, security, and compatibility work together rather than letting one timeout turn into two unintended transactions.
