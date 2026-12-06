# Storing Results by Key and Validating Content on Key Reuse

## Lesson Objectives

After this lesson, you can:

1. Explain why the server must **store processing results linked to an idempotency key** instead of merely recording that the key was seen before.
2. Design recognition of **the same logical operation** using `Idempotency-Key`, *scope*, and **request fingerprint**.
3. Distinguish a **new key**, an **existing key with equivalent content**, an **existing key with different content**, and an **in-progress key**, choosing the right response behavior per API contract.
4. Store, recover, and return **status, data, and result metadata** without inadvertently re-executing the business effect.
5. Understand requirements around **transactions**, atomic key claims, crash consistency, TTL, and side effects in other systems.
6. State clearly the difference between **replaying a stored result**, **returning the current resource state**, and **actually re-running the processing operation**.
7. Test thoroughly using HTTP request–response exchanges, `curl`, Java, decision tables, and verification of final business effect counts.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module examines the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, connections, and mechanisms like caching, redirects, content negotiation, and transport error handling. The focus here is **how to recognize whether a resent request genuinely belongs to a previous operation and reply to it without executing that effect again**.

> **Core principle:** The **`(scope, idempotency key)`** pair looks up a known operation; the **fingerprint** checks whether content remains equivalent; **processing state and stored results** determine what to respond. Seeing an identical key alone **is not enough** to assume the new request is a valid duplicate.

---

## 1. Problem: The Server Completed Work, Yet the Response Was Lost

Suppose a user confirms an order. The client sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

The server creates order `#101`, saves data, and prepares to return:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

However, the connection closes before the client receives the response. The client observes only a **read timeout**. From the client's perspective, the outcome of the first send is **uncertain**, not confirmed failed.

When the client retries with the same `Idempotency-Key` and body, there are different designs:

| Handling approach | What can happen | Achieves deduplication goal? |
| --- | --- | --- |
| **Re-process `POST` from scratch** | Creates extra order `#102` | **No** |
| **Look up key, verify request, return stored result** | Returns order `#101` details | **Yes**, if no side effects repeat |
| **Look up key, return current order data** | Returns order `#101` in its latest state | Possibly, if contract permits |
| **See existing key and return generic error** | Avoids duplicate, but client struggles to learn outcome | Partial dedup, poor recovery UX |

To solve the problem completely, the API must know **what the first request intended**, **how far it progressed**, **what outcome was recorded**, and **whether the current request truly repeats that intent**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    participant I as Idempotency Store
    participant D as Database
    C->>A: POST /orders, key K, payload P
    A->>I: Claim (scope, K), fingerprint(P)
    I-->>A: New key, IN_PROGRESS
    A->>D: Create order 101
    D-->>A: Commit succeeded
    A->>I: Store COMPLETED + order 101 result
    A--xC: 201 lost
    C->>A: Retry POST, same key K and payload P
    A->>I: Find K, compare fingerprint
    I-->>A: Match, COMPLETED, order 101 result
    A-->>C: Return order 101 result, no new order created
```

The diagram shows the **design target**. In real implementations, writing business results and idempotency records must be transactionally coordinated to avoid crash gaps, as analyzed in later sections.

## 2. Why Simply "Recording Key as Used" Is Insufficient

A naive implementation:

```text
if key does not exist:
    execute business logic
    write key = USED
    return response
else:
    return "Duplicate request"
```

This approach has at least three flaws:

1. **No result to return:** if the client lost the `201` response, it lacks the order ID to proceed.
2. **No check on matching content:** the client might reuse a key while changing quantity or destination account; silently returning "duplicate" hides a serious bug.
3. **Transaction gap:** if the server creates the order and crashes before writing the key, a retry can create a second order.

A useful idempotency record should store or enable determining:

| Data group | Example | Purpose |
| --- | --- | --- |
| **Scope** | Tenant A, `POST /orders` | Prevent mixing operations across accounts/endpoints |
| **Key** | `order-op-9ac71b` | Identify intent across attempts |
| **Request fingerprint** | Digest of request content per deterministic rule | Detect key reuse with differing content |
| **Processing state** | `IN_PROGRESS` / `COMPLETED` | Distinguish unfinished from finished |
| **Business reference** | `orderId=101` | Query/reconcile effect |
| **Stored result** | `201`, `Location`, body, or reconstruction data | Return useful response on retry |
| **Lifetime** | `createdAt`, `expiresAt` | Define deduplication time window |
| **Recovery metadata** | Version, lease, attempt owner if used | Recover from crashes and stuck operations |

Not every API needs to save the **entire response body**. It can save **resource identifiers and immutable business outcomes**, then rebuild the response per contract. However, if an API promises to return **the exact initial response**, it must store or reconstruct enough data to keep that promise.

## 3. Distinguishing the Idempotency Key from Request Data

Two distinct concepts:

- **Idempotency key:** created by the client for **one logical operation** and retained across retries of that operation.
- **Fingerprint:** generated or verified by the server from **intent-relevant request content** to verify whether the key is being reused with the same valid data.

Example:

```text
Intent A: order one copy of BOOK-42
    key K1, payload {"sku":"BOOK-42","quantity":1}

Retry of A:
    key K1, payload matches A -> can match

Intent B: order another copy of BOOK-42
    key K2, payload matches A -> valid new operation

Client bug:
    key K1, payload {"sku":"BOOK-42","quantity":2}
    -> old key, content changed
```

A **body hash** cannot replace an operation key: two distinct orders can share identical JSON. Conversely, an operation key cannot replace a fingerprint: it does not prove the client sent the same data.

### Four-Case Foundation Table

| Key | Content/fingerprint | Key state in store | Handling |
| --- | --- | --- | --- |
| New | Valid payload | Not present | Claim and execute new operation |
| Existing | **Matches** | `COMPLETED` | Return stored result or follow duplicate policy |
| Existing | **Matches** | `IN_PROGRESS` | Do not run in parallel; report processing/wait |
| Existing | **Mismatches** | Any claimed state | Reject reusing key for a different intent |

Exact HTTP status codes for each row belong to the **application contract**; no single status table applies universally to every endpoint.

## 4. Scope: Within What Boundary Is a Key Interpreted?

A key like `order-op-9ac71b` does not mean the entire system can use it only once under all circumstances.

For instance, two tenants send:

```text
Tenant A -> POST /orders, key K
Tenant B -> POST /orders, key K
```

If storage looks up solely by `K`, B's request could see A's result, causing **data leakage or false operation blocking**.

A common scope pattern:

```text
scope = authenticatedTenant + ":" + operationName
lookupKey = (scope, idempotencyKey)
```

Example:

```text
("tenant-A:POST:/orders", "order-op-9ac71b")
```

### What Can Scope Include?

| Factor | When to include? |
| --- | --- |
| Authenticated tenant or account | Almost always essential for multi-tenant APIs |
| User ID | When keys are defined per user |
| Method + endpoint/operation | When the same key across two distinct operations must remain independent |
| API version | When schemas or business meanings change across versions |
| Business entity / merchant | When payment/order keys must be isolated per partner/account |
| Region or service | When multiple processing regions and storage sync exist |
| Staging/production environment | Never mix data across environments |

There is no mandatory universal scope formula. Define it **by contract** and apply it consistently across key generation, record storage, duplicate lookup, and reconciliation.

**Important:** Never treat an idempotency key as an **authorization token**. Retries must still pass authentication, authorization, and result-access checks. Guessing a key must never expose someone else's order or transaction.

## 5. Fingerprint: Comparing Bytes or Comparing Meaning?

Suppose the first request is:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: K-1001

{"sku":"BOOK-42","quantity":1}
```

Retry attempt:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: K-1001

{"quantity":1,"sku":"BOOK-42"}
```

The two JSON payloads order fields differently yet express **the same JSON object**. They are **not byte-for-byte identical**.

The server must pick one matching approach explicitly:

| Strategy | What is compared | Consequence |
| --- | --- | --- |
| **Raw-byte fingerprint** | Hash of actual body bytes | Simple, yet differing whitespace/field order counts as mismatch |
| **Canonical JSON fingerprint** | Parse JSON and normalize deterministically | Can treat byte-different but equivalent forms as the same request |
| **Business-input fingerprint** | Normalized set of business-meaningful fields | Ignores irrelevant metadata, yet risks bugs if key fields are omitted |
| **Explicit operation reference** | Immutable business ID plus input bindings | Useful with independent identifiers; still needs payload mismatch policy |

### Raw-Byte Fingerprint

For example, the server hashes received body bytes:

```text
body1 = {"sku":"BOOK-42","quantity":1}
body2 = {"quantity":1,"sku":"BOOK-42"}

Hash(body1) != Hash(body2) in most cases
```

This is a **strict, deterministic** policy when the contract requires retries to resend the exact original bytes.

### Canonical JSON Fingerprint

To treat both JSON payloads above as equivalent, the server needs a clear canonicalization process:

1. Parse JSON with the chosen parser.
2. Reject syntax errors and schema violations.
3. Sort object keys deterministically.
4. Define representations for numbers, Unicode, nulls, absent fields, and nested data.
5. Preserve **array order** where order is meaningful.
6. Serialize into the defined canonical format.
7. Hash the canonical bytes along with required request attributes.

**Do not assume all JSON serializers share one canonical form.** Cases like `1` vs. `1.0`, multiple Unicode encodings, or duplicate object keys need explicit policies so different languages/libraries agree.

### Business-Input Fingerprint

An order API might compute the fingerprint from:

```text
tenant = A
operation = create-order
sku = BOOK-42
quantity = 1
currency = VND
shippingDestination = ...
pricingContext = ...
```

However, omitting a field that alters total price, shipping address, recipient, or payment method can cause the server to **falsely match two distinct operations as duplicates**. Business-input fingerprints must align with **schema and business constraints**, not just a convenient subset of fields.

## 6. Which Request Components Must Enter the Comparison?

Not every header affects intent; nor is hashing only the body sufficient for every API.

| Component | Can it affect intent? | Design guidance |
| --- | --- | --- |
| HTTP method | Yes | Isolate by operation/method |
| Target URI/path | Yes | Avoid sharing keys across endpoints creating different resources |
| Business query parameters | Yes | Include or normalize deterministically |
| Request body | Usually yes | Verify via fingerprint |
| `Content-Type` | Possibly | Media type/schema governs byte interpretation |
| `Content-Encoding` | Possibly | Decide whether to hash compressed bytes or decoded data |
| `API-Version` (if app-defined) | Possibly | Avoid mistaking identical bytes under different schemas |
| Authenticated user/tenant info | Yes | Put in **scope**; never trust self-declared client headers |
| `Accept` | Usually concerns **response format** | Needs replay/negotiation policy; do not assume business payload |
| `Accept-Language` | Can change response localization | Must decide whether to return snapshot or re-render |
| `Date`, trace ID, request ID | Usually does not define intent | Should not cause fingerprint mismatch per attempt |
| `Authorization` token string | Concerns auth, should not hash token as intent payload | Re-authenticate; use stable principal/scope |

### `Content-Encoding` Poses an Important Choice

A client might send JSON with identical decoded content, uncompressed once and gzip-compressed on retry.

- Hashing **wire bytes** yields different digests.
- Hashing **decoded representation data** can treat them as equivalent.

The server must pick a rule. If a request uses an **unsupported** content coding, respond appropriately (e.g., `415 Unsupported Media Type`) before canonicalization. Never blindly decompress untrusted payloads without size/depth/CPU bounds.

### Changing `Accept` on Retry

Suppose the initial request asks for JSON, and the retry asks for HTML. Order creation **may share the same intent**, while the **response representation differs**.

The API needs one explicit policy:

1. **Replay snapshot of original response:** require clients to keep relevant negotiation headers stable; otherwise return a contract error or document that the original snapshot is returned.
2. **Recover business outcome and render a new response:** do not recreate the order, yet select media type/language matching the new request.
3. **Return resource reference only:** client issues `GET` to negotiate representation afterward.

Never return conflicting body/`Content-Type` pairs. **Storing results by key does not exempt the server from honoring `Accept`, `Content-Type`, `Content-Language`, `Content-Encoding`, and caching policies.**

## 7. Designing the State and Result Storage Table

Reference record:

| Field | Conceptual type | Meaning |
| --- | --- | --- |
| `scope` | String / structured ID | Operation isolation boundary |
| `idem_key` | String | Client-sent key |
| `request_fingerprint` | Digest | Verifies repeated requests |
| `fingerprint_version` | Number or algorithm name | Prevents silent canonicalization changes |
| `state` | Enum | `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL`, `UNKNOWN` ... |
| `business_ref` | ID | Order ID, payment reference, job ID |
| `stored_status` | HTTP status | Supports response replay policy |
| `stored_content_type` | Media type | Describes stored body |
| `stored_location` | URI | Directs client to created resource |
| `stored_result` | Result data/snapshot | Body or reconstruction payload |
| `created_at` | Timestamp | Tracks lifecycle |
| `completed_at` | Timestamp | Starts TTL if policy anchors here |
| `expires_at` | Timestamp | Bounds deduplication window |
| `lease_until` | Optional timestamp | Recovers stalled operations |

Minimum constraint:

```sql
UNIQUE (scope, idem_key)
```

This table is the **application's idempotency store**, **not a standard HTTP cache**. `Cache-Control: no-store` prevents HTTP caches from storing responses, yet does not forbid the application from retaining internal transaction records required by its contract and data retention/security policies.

### Two Invariants to Protect

**Invariant 1 — do not change intent under the same key:**

```text
Within a scope and validity window:
    if key K is bound to fingerprint F,
    then a request with key K and fingerprint G != F
    must not silently reuse F's result
    or launch a new business effect as a retry of F.
```

**Invariant 2 — a committed effect is not repeated by duplicates:**

```text
Within the API's guarantee scope:
    a valid (scope, K) maps to at most
    one operation producing the intended business effect.
```

The second invariant **does not come automatically from a unique key**; it requires tying together transactions, recovery, and downstream side effects.

## 8. State Machine: New, In-Progress, Completed, Failed

A possible state model:

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim new key
    IN_PROGRESS --> COMPLETED: Commit business logic and result
    IN_PROGRESS --> FAILED_FINAL: Terminal failure per contract
    IN_PROGRESS --> UNKNOWN: Reconcile after uncertain error
    UNKNOWN --> COMPLETED: Found committed result
    UNKNOWN --> FAILED_FINAL: Confirmed cannot complete
    COMPLETED --> [*]: Retention expired, after retention checks
    FAILED_FINAL --> [*]: Retention expired
```

**This is an illustrative state machine**; not every API requires all states. Another design might use `RECEIVED`, `PROCESSING`, `SUCCEEDED`, `FAILED`, or add `CANCELLED`.

### Why Are States Needed?

If keys are written only after processing completes:

```text
Request A: key K does not exist, starts creating order
Request B: key K does not exist, also starts creating order
```

Two attempts can trigger two effects **before any result record is saved**.

Hence, **atomically claim the key before executing effects**, so concurrent duplicates observe `IN_PROGRESS`.

### State Decision Matrix

| Record state | Fingerprint matches? | Client-facing response |
| --- | --- | --- |
| Absent | — | Claim and process initially |
| `IN_PROGRESS` | Yes | Report in-progress/bounded wait; **do not run business logic a second time** |
| `IN_PROGRESS` | No | Reject mismatch |
| `COMPLETED` | Yes | Replay result or return current-resource per policy |
| `COMPLETED` | No | Reject mismatch |
| `FAILED_FINAL` | Yes | Replay terminal error or follow post-failure retry rules |
| `UNKNOWN` | Yes | Reconcile/query, do not unconditionally start new execution |
| Expired record | — | Contract defines handling; may be treated as new operation |

An overly generic `FAILED` status can blur the line between **failing before any effect** and **failing when side effects are uncertain**. For payments, those two cases require different recovery paths.

## 9. Atomic Claim and Content Verification in One Decision

Flawed pattern:

```text
read key K
if not found:
    process order
    write key K
```

When two requests execute concurrently, both can observe `K` missing. That is a *check-then-act* bug.

Conceptually sound pattern:

1. Authenticate request and resolve scope.
2. Validate request sufficiently to compute contract fingerprint.
3. Attempt to **atomically claim `(scope, K)`** via unique constraint/transaction.
4. If claim succeeds, this request owns execution.
5. If claim fails because the key exists, **load the existing record**, verify fingerprint, then act per state; never run effects before matching.
6. Commit the business outcome and result record consistently.
7. Return response to the client.

### Pseudocode

```text
handlePost(request):
    principal = authenticate(request)
    authorize(principal, operation)
    validateRequiredIdempotencyKey(request)

    scope = resolveScope(principal, request.method, request.target)
    decoded = validateAndDecode(request)
    fingerprint = fingerprintAccordingToContract(decoded, request)

    record, claimed = atomicClaimOrLoad(scope, key, fingerprint)

    if not claimed:
        if record.fingerprint != fingerprint:
            return contractError(KEY_PAYLOAD_MISMATCH)

        if record.state == COMPLETED:
            return replayOrRebuildResponse(record, request)

        if record.state == IN_PROGRESS:
            return contractResponse(OPERATION_IN_PROGRESS)

        return handleKnownFailureOrUnknown(record)

    result = executeBusinessOperationWithRecovery(scope, key, decoded)
    commitResultAndIdempotencyRecord(result)
    return buildInitialResponse(result)
```

These functions form a **conceptual model**, not a standard library. In particular, `atomicClaimOrLoad` must be race-free and never return another tenant's data.

### Validation Order May Vary

One API might reject malformed JSON before claiming the key. Another might record terminal validation errors for replay. What matters is **documenting which errors consume the key**, and never letting the same key execute two different effects due to changing validation rules across attempts.

## 10. Transactions: When Must Results Be Saved Alongside Business Effects?

Consider four milestones:

```text
A. Claim key K = IN_PROGRESS
B. Commit order 101
C. Save K = COMPLETED, orderId=101, response
D. Send HTTP response
```

If a crash occurs between **B and C**, the server created the order while the key stays `IN_PROGRESS`. A naive recovery worker could re-run the logic and create order `102`.

### When the Same Database Can Share One Transaction

A commonly considered design:

```text
BEGIN TRANSACTION

    claim/lock idempotency record K
    check fingerprint, state

    INSERT order with unique operation reference
    UPDATE idempotency record:
        state = COMPLETED
        business_ref = orderId
        stored_result = ...

COMMIT
```

If the order write and record update share a transaction with appropriate constraints, upon crash the database ensures **either both commit or neither commits**. Still, **claiming/marking `IN_PROGRESS`** across transactions so concurrent clients see the status requires proper crash- and timeout-recovery protocols.

A secondary business constraint:

```sql
UNIQUE (tenant_id, operation_reference)
```

provides extra protection if multiple workers try creating the same operation. This schema is purely illustrative; select identifiers fitting your business domain.

### Never Hold a Database Transaction Open Waiting Indefinitely on External Services

If processing an order requires calling a payment provider, do not hold a database transaction open for seconds or minutes around an external HTTP call. A standard database transaction **cannot roll back an external provider's side effects**.

Distributed workflows typically require:

- Transactional outbox for events to publish.
- Downstream idempotency keys/references when calling payment providers.
- Inbox/consumer deduplication when processing redeliverable events.
- State machines and reconciliation capabilities.
- Bounded per-step timeout/retry policies.

**A result saved in the DB does not automatically guarantee emails, payments, or webhooks run only once.**

## 11. How to Store Results: Snapshot or Reference?

Two common strategies:

### Strategy A — Store Response Snapshot (*response snapshot*)

The record can store:

```text
status = 201
Location = /orders/101
Content-Type = application/json
body = {"orderId":101,"state":"CREATED"}
```

When a valid duplicate arrives, the server returns the contract-guaranteed parts without re-running `createOrder`.

**Advantages:**

- Easy to reproduce the exact outcome the client should have received.
- Guarantees fields like ID and price at creation time stay unchanged.
- Easy to return a response for a retry after connection loss.

**Caveats:**

- Do not blindly store/replay every raw HTTP header. `Date`, trace IDs, connection headers, and per-attempt headers may need regeneration.
- `Content-Length` must match the response bytes sent **this time**.
- `Content-Encoding` must match the actual encoded response body.
- `Set-Cookie`, auth data, and sensitive fields need dedicated rules; never blindly replay stale snapshots.
- A response snapshot may no longer reflect the **current state** of the order minutes later.
- Storing huge bodies incurs storage cost and data risk; enforce size limits and retention.

### Strategy B — Store Business Reference and Build Fresh Response

The record stores:

```text
state = COMPLETED
business_ref = orderId 101
result_version = v1
```

On retry, the server:

1. Finds the record for `(scope, K)`.
2. Verifies the fingerprint.
3. **Does not re-execute order creation**.
4. Queries order `101` and constructs the response per contract.

The response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":101,"state":"SHIPPED"}
```

If initially `201` with `state="CREATED"` and now the order is `SHIPPED`, returning current state can be correct **if the contract explicitly states duplicates return the current resource**, rather than promising snapshot replay.

**Do not call this "replaying the exact original response"** because status and body may evolve.

### Strategy C — Store Immutable Domain Result to Reconstruct

A middle ground:

- Store order ID, creation timestamp, finalized total, and immutable result fields.
- Use a versioned template/serializer to rebuild the response.
- Avoid storing large body snapshots while preserving original result semantics.

Which strategy fits depends on schema stability, storage cost, recoverability, and promises made to clients.

## 12. Two HTTP Responses with Different Statuses Can Still Map to One Business Outcome

First call:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

On retry:

- Under a **replay snapshot** contract, the server can return `201 Created` and similar data.
- Under a **current-resource** contract, the server can return `200 OK` and the current state of order `101`.
- While the operation is running, the server can return a pending status or API-defined in-progress conflict error.

| First call | Retry | Necessarily creates two orders? |
| --- | --- | --- |
| `201` | `201` | **No**: may be replaying the exact prior result |
| `201` | `200` | **No**: may be returning existing resource |
| No response due to timeout | `201` | **No**: first result may have committed |
| No response due to timeout | `409` in progress | **No**: prior request may still be running |
| `201` | `422` payload mismatch | Does not necessarily create another order; reports key misuse |
| `201` | `201` with **different** order ID | **Suspicious**: check for duplicate effect |

**Matching statuses do not prove zero duplication; differing statuses do not prove duplication.** Inspect `business_ref` and side effects.

## 13. In-Progress Duplicate: Do Not Return a Fabricated "Success Result"

While the first request is still running, the server has no final result to replay yet.

Example:

```mermaid
sequenceDiagram
    participant A as Attempt 1
    participant B as Retry
    participant S as Server
    participant I as Idempotency Store
    A->>S: POST K P
    S->>I: Claim K
    I-->>S: IN_PROGRESS
    B->>S: POST K P
    S->>I: Read K, fingerprint matches
    I-->>S: IN_PROGRESS
    S-->>B: 409 or 202 per contract, do not process twice
    S->>I: Commit COMPLETED, order 101
    S-->>A: 201 order 101
    B->>S: Poll status or retry safely
    S-->>B: Order 101 result
```

### Two Contract Approaches

**Approach 1: return in-progress conflict**

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Operation in progress",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

**Approach 2: use asynchronous workflow**

```http
HTTP/1.1 202 Accepted
Location: /operations/op-101
Content-Type: application/json

{"operationId":"op-101","state":"IN_PROGRESS"}
```

With `202`, the contract must genuinely accept work for execution and provide a status-query mechanism if exposing `Location` as shown. Never treat `202` as "done," and never send another POST merely to check progress.

**There is no universal mandatory status for `IN_PROGRESS`** across all APIs. Clients must rely on documented error codes/metadata and workflows, avoiding endless blind retries of arbitrary `409`s.

## 14. Same Key, Different Payload: Mismatch Must Be Detected Before Replay

First call:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

Erroneous retry:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-9ac71b

{"sku":"BOOK-42","quantity":2}
```

If the server simply sees the existing key and returns order `101`, the client may mistakenly believe `quantity=2` was created. That is a dangerous silent bug.

An illustrative API can return:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Idempotency key payload mismatch",
  "status": 422,
  "code": "KEY_PAYLOAD_MISMATCH",
  "detail": "This key is already associated with a different request payload."
}
```

Another API might choose `409 Conflict`, per contract. **Do not mandate `422`** every time a key is reused with a different payload.

### Must Match Before Returning Results

Decision order:

```text
Look up K in scope
    |
    +-- Absent: proceed down new-key path
    |
    +-- Present:
          compare fingerprint
              |
              +-- Different: return mismatch error
              |
              +-- Matches:
                    check state and stored result
```

Protect state reading and decision-making against races. Avoid any gap between checking the fingerprint and running business effects where another request could alter owner/state uncontrollably.

### What If the Key Expired?

Once a record is purged per TTL, the server **may no longer hold the original fingerprint to compare**. Never claim "reusing a key with a different payload is always caught forever." The contract must specify retention and late-retry behavior.

## 15. Errors Before Processing vs. Errors After Effects: Should Error Responses Be Stored?

A design should not treat all HTTP errors identically.

### A. Requests Failing Validation

Examples:

- `400 Bad Request` for malformed JSON.
- `415 Unsupported Media Type` for unsupported request content coding/media type.
- `401 Unauthorized` or `403 Forbidden` for auth/permission errors.
- `422` for invalid business data prior to executing effects.

An API may choose **not to claim the key** for requests rejected before business execution, or **store terminal error results** for replay; either way, specify and enforce it consistently.

Never store/expose error results in a way that bypasses re-authentication or lets another user read a prior tenant's record.

### B. Transient Failures Before Creating Effects

Suppose the server returns `503 Service Unavailable` before accepting work. The client can wait per `Retry-After` and retry with the same key if allowed by the API.

If every `503` were stored forever and replayed as `503`, retries could **never benefit from server recovery**. A contract can stipulate that transient failures prior to effects **are not recorded as final replayable outcomes**.

### C. Errors After Commit

Suppose the order was created, yet the server fails while sending an email or building the response and returns `500`. Replaying a `500` without reconciliation details can trick the client into thinking the business action failed even though the order exists.

A sound contract saves the **business reference and effect state** so subsequent lookups recover or report the true outcome without re-creating the order.

### D. Indeterminate External Outcomes

Calling a payment provider times out: the server does not know whether funds were captured. Do not mark `FAILED` and let the client retry as a fresh transaction without querying the provider. Use an `UNKNOWN` or `RECONCILING` state, a transaction reference, and a proper verification workflow.

### Recommendation Table

| Scenario | Store as final result? | Recommendation |
| --- | --- | --- |
| Malformed JSON, key unclaimed | Per contract | Return validation error; state whether key was consumed |
| `503` before processing starts | Usually not as final business outcome | Allow retry with backoff per contract |
| `201` after order commit | **Has result/ID to retain** | Replay or current-resource per policy |
| `500` after order commit | Do not save only "500" and forget order | Store reference/reconcile state |
| Payment provider timeout | Cannot conclude yet | Hold reconciling state; never double-charge |
| In-progress duplicate | No final result to replay yet | Wait, `409`, or `202` per contract |
| Fingerprint mismatch | Not a valid duplicate | Return error; never reuse old result |

## 16. Java: Generating a Consistent Fingerprint from Request Data

The following snippet illustrates a **raw-byte request fingerprint** using HMAC-SHA-256 in Java. It does not replace idempotency records or transactions. HMAC helps prevent guessing request contents from digests when the secret is properly managed.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public class RequestFingerprint {
    private static void updatePart(Mac mac, byte[] part) {
        // Length prefix avoids ambiguity when concatenating parts.
        byte[] len = ByteBuffer.allocate(4)
            .putInt(part.length)
            .array();
        mac.update(len);
        mac.update(part);
    }

    static String fingerprint(
            byte[] secret,
            String operation,
            String contentType,
            byte[] rawBody) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        updatePart(mac, operation.getBytes(StandardCharsets.UTF_8));
        updatePart(mac, contentType.toLowerCase(Locale.ROOT)
            .getBytes(StandardCharsets.UTF_8));
        updatePart(mac, rawBody);

        return HexFormat.of().formatHex(mac.doFinal());
    }

    public static void main(String[] args) throws Exception {
        // Demo: in production load secret from a secret manager;
        // never hardcode or log it.
        byte[] secret = "demo-secret-32-bytes-not-for-prod"
            .getBytes(StandardCharsets.UTF_8);

        byte[] body1 = "{\"sku\":\"BOOK-42\",\"quantity\":1}"
            .getBytes(StandardCharsets.UTF_8);
        byte[] body2 = "{\"sku\":\"BOOK-42\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);

        String f1 = fingerprint(
            secret, "POST:/orders", "application/json", body1
        );
        String f2 = fingerprint(
            secret, "POST:/orders", "application/json", body2
        );

        System.out.println("Body 1 fingerprint: " + f1);
        System.out.println("Body 2 fingerprint: " + f2);
        System.out.println("Equal? " + f1.equals(f2));
    }
}
```

The code uses `HexFormat` (Java 17+) and the Java standard library. For two bodies with different quantities, the fingerprints differ.

### Required Limitations to Understand

- This performs **raw-byte comparison**, not JSON canonicalization. Two semantically identical JSON payloads with reordered fields can produce different fingerprints.
- `operation` and `Content-Type` are **caller-supplied inputs**; real systems must derive them from authenticated routing/metadata and normalize per policy.
- Scope such as tenant/account belongs in the record identifier, never from unverified client-supplied tenant strings.
- The demo secret is **unsafe for production**. Fetch from a secret manager, rotate controllably, and support reading previously stored fingerprints across key rotations.
- Bound body size, parse, and validate before hashing per policy; never read unbounded data from clients.
- Hashing does not replace verifying business fields when schemas evolve or metadata affects intent.
- An HMAC digest **must never be treated as an authorization token** or handed to callers as proof of operation ownership.

### Versioning the Fingerprint Algorithm

If v1 computes fingerprints from raw bytes and v2 switches to canonical JSON, identical requests will yield different digests. To avoid falsely rejecting valid in-flight retries within retention, store:

```text
fingerprint_version = "raw-v1"
request_fingerprint = HMAC(...)
```

When looking up old records, the server applies the matching algorithm/version or runs a controlled migration path. **Never change the algorithm silently** while old keys remain active.

## 17. Java `HttpClient`: Client Resending the Same Key and Payload

The example below is **solely for a test API with a published deduplication guarantee**. It constructs a request with a stable key and shows how to keep data unchanged across attempts without blindly looping forever.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class OrderClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Generate strictly once per logical operation.
        String operationKey = UUID.randomUUID().toString();
        String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Operation key: " + operationKey);
        System.out.println("Body: " + response.body());

        // If response is lost:
        // - retry only when API truly supports deduplication,
        // - with same key and same payload,
        // - within TTL, retry budget, and deadline,
        // - or query status/reconcile.
        //
        // Never generate a new UUID just because the first send timed out.
    }
}
```

The code deliberately **does not auto-retry a `POST` with unknown outcome**, because the HTTP client layer **cannot guarantee the server actually implemented deduplication**. In production, retries must rest on the **endpoint contract** and bounded status/transport handling.

## 18. Sample API Contract: Explicit Outcomes per Case

A contract for a hypothetical `POST /orders` endpoint might read:

| Item | Illustrative specification |
| --- | --- |
| Method and URI | `POST /orders` |
| Request media type | `application/json` |
| Deduplication header | Mandatory `Idempotency-Key` |
| Key scope | Tenant + operation + key |
| Fingerprint | Canonical JSON per published algorithm/version |
| Fingerprinted fields | SKU, quantity, currency, delivery target, and business parameters |
| TTL | At least 24 hours from `COMPLETED` |
| In-progress state | `IN_PROGRESS`; duplicates return `409` with code `OPERATION_IN_PROGRESS` |
| First success | `201 Created`, `Location` + order JSON |
| Completed duplicate | Replay original `201`, `Location`, and result JSON |
| Old key, different fingerprint | `422` with code `KEY_PAYLOAD_MISMATCH` |
| Missing key | `400` with code `IDEMPOTENCY_KEY_REQUIRED` |
| Malformed JSON | `400`, handled before claiming key |
| Unsupported media type | `415`, handled before claiming key |
| Transient error before side effects | Allows retry with same key per policy |
| Uncertain outcome | Query `GET /operations/{id}` if actually provided by API |
| Post-TTL state | No duplicate detection guaranteed; client must reconcile |
| Security | Re-authenticate every request; no cross-tenant result access |
| HTTP cache | Order responses use `Cache-Control: no-store` per example policy |

This is **not a universal default HTTP rule set**. Another API may use raw-byte fingerprints, `200` for duplicates, or a different TTL. What matters is **consistent publication** so clients know when keys remain effective.

### Example Error for Key Reuse with Wrong Content

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Idempotency key reused",
  "status": 422,
  "code": "KEY_PAYLOAD_MISMATCH",
  "detail": "The same key was already used with different content."
}
```

The `code` field is an **application extension**, not a mandatory Problem Details field. Clients use the published error schema rather than inferring mismatch causes from `422` status alone.

## 19. TTL and Purging Result Records: Bounds of the Promise

Suppose the API stores results by key for 24 hours:

```text
10:00 Day 1
  K -> order 101, COMPLETED

10:01 Day 1
  K + same payload -> replays order 101

11:00 Day 2
  Record K may have expired and been deleted
  K + same payload -> may be treated as a new operation
```

**Never promise** that the same key deduplicates forever if storage actually enforces a TTL.

### Retention Policy Questions to Answer

1. Is TTL measured from **first claim**, from `COMPLETED`, or from last access?
2. Do `IN_PROGRESS` records have a different TTL than completed results?
3. Can a record be purged while the operation is still running?
4. Are post-TTL retries rejected, treated as new keys, or forced to query status?
5. Is there a durable business reference for reconciliation once the key is gone?
6. Does deleting large snapshots affect audit/legal retention?
7. Does result data require encryption, access restrictions, and privacy deletion policies?

Too short a TTL raises duplicate risk. Too long a TTL increases storage cost and unnecessary retention of personal data. Balance according to **product contracts and client network/retry characteristics**.

### TTL Is Not the Retry Deadline

- **Retry deadline:** how long a client may keep retrying an active operation.
- **Idempotency retention:** how long the server keeps operation markers to detect duplicates.

These two durations can differ widely. A retry minutes later may still fall within TTL while exceeding the original interactive request's deadline; the application must switch to reconciliation or background workflows rather than retrying endlessly.

## 20. Cases Requiring Security or Adaptation by Language/Format

When replaying a stored response, ensure **metadata and body bytes agree**.

### `Content-Type` and Schema

If storing a JSON body:

```json
{"orderId":101,"state":"CREATED"}
```

the replayed response must declare the matching media type:

```http
Content-Type: application/json
```

If a stored error response uses Problem Details, its media type can be `application/problem+json`—not automatically `application/json` just because the client sent `Accept: application/json`.

### `Accept-Language` and Localized Content

If the client requests:

```http
Accept-Language: vi
```

but on retry changes it to:

```http
Accept-Language: en
```

the server must not replay a Vietnamese body while declaring `Content-Language: en`. Options:

- Require response-affecting headers to stay stable on retries.
- Or reconstruct the response from the **business result** and pick the new language per contract.

### `Content-Encoding`

A gzip-compressed snapshot must not be sent raw to a client that does not accept gzip. If storing uncompressed bodies, the server can recompress per the new request; if storing compressed bytes, check accepted content codings and update headers accordingly.

### `Vary` and Caching

If public responses vary by `Accept`, `Accept-Language`, or `Accept-Encoding`, `Vary` may be needed so HTTP caches do not serve wrong variants. However, **an idempotency store tracks server operation state**, not a shared `GET` cache; never substitute `Vary` for scope/key/fingerprint checks.

### Personal Data

Never replay sensitive data to a request **no longer authorized to access it**, even if key and fingerprint match. Before returning results, verify principal and authorization. `Cache-Control: private` or `no-store` may be needed per policy, alongside separate retention/encryption governance for the idempotency store.

## 21. Retries and Uncertain Outcomes: Keys Alone Are Not Enough

Statuses commonly evaluated for retry:

| Observation | Likely transient error? | What to do for `POST` with key/server dedup? |
| --- | --- | --- |
| Connect timeout before send | Possibly | Can retry if budget remains and request is replayable |
| Read timeout after send | Yes, outcome unclear | Keep key; retry/query per contract |
| `408 Request Timeout` | Possibly | Conditional retry; do not assume no effect occurred |
| `429 Too Many Requests` | Rate limit | Wait per `Retry-After` if present; do not hammer |
| `500 Internal Server Error` | Not always | Check contract and whether side effects committed |
| `502 Bad Gateway` | Possibly | Upstream may have processed; keep key and reconcile if needed |
| `503 Service Unavailable` | Often yes | Backoff, `Retry-After`, preserve key |
| `504 Gateway Timeout` | Possibly, outcome unknown | Do not mint new key; check outcome |
| `400` / `415` from bad request | Usually no | Fix request; check whether key was claimed |
| `409` / `422` from key policy | Per contract | Inspect error code; do not retry blindly |
| `201` / `200` success | Not an error | Save business reference, stop retrying |

### Retry Policies Still Need Bounds

```text
maxAttempts: 3                  # includes initial send
perAttemptTimeout: 2s
overallDeadline: 8s
backoff: exponential + jitter
respectRetryAfter: true
onlyRetryReplayableRequest: true
sameKeyAndFingerprintAcrossAttempts: true
reconcileWhenOutcomeUnknown: true
```

This is an **illustrative policy**. No HTTP standard requires every API to use these exact numbers.

If SDK, gateway, and internal services each retry without coordination, one logical operation can trigger **many attempts on secondary systems**. API-level dedup blocks certain effects, yet does not eliminate CPU, network, DB lock, rate-limit, and downstream resource consumption.

## 22. Practicing with `curl`: Four Requests and One Key

The commands below target an API **you build yourself** at `http://localhost:8080` under Section 18's hypothetical contract where `POST /orders` supports `Idempotency-Key`. Do not assume any real server exists or behaves as described solely because a header is sent.

### 22.1. First Call: New Key, Body P

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Expected under the sample contract:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

### 22.2. Retry Same Key and Body P

Run the **same command again**. The server should find the `COMPLETED` record and **not create order 102**. Depending on contract, it may replay `201`/body or return the current resource.

### 22.3. Reuse Old Key with Different Body Q

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"sku":"BOOK-42","quantity":2}' \
  http://localhost:8080/orders
```

Under the sample contract, the server returns a mismatch error and **creates no new order**.

### 22.4. New Intent with New Key and Old Body P

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-102' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

This is a **new operation**, despite matching body `P`. The server can create order `102`.

### 22.5. Semantically Equivalent JSON with Different Bytes

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-op-101' \
  --data '{"quantity":1,"sku":"BOOK-42"}' \
  http://localhost:8080/orders
```

If the contract uses a **raw-byte fingerprint**, this may mismatch. If it uses a **canonical JSON fingerprint**, it may match. **Outcomes must follow published rules**, not accidental parser field ordering.

### 22.6. Testing Concurrency and Crashes

In a fault-injection environment:

1. Send two requests with identical key/payload simultaneously.
2. Verify only one claims permission to create the order.
3. Drop the response after commit before the client receives it.
4. Retry with the same key; verify the stored result is recovered.
5. Crash a worker after claim and before commit; verify state recovery works.
6. Count orders, payments, emails, and stock mutations—**not just statuses**.

**Test only with dummy data**; never inject faults into real production payments or orders.

## 23. Test Matrix: Result Storage and Reuse Validation

| Case | Condition | What to verify |
| --- | --- | --- |
| T1 | Absent key, valid payload | Atomic claim, executes strictly one operation |
| T2 | Key `COMPLETED`, fingerprint matches | Creation handler not called again |
| T3 | Key `COMPLETED`, fingerprint differs | Returns mismatch error, does not replay wrong result |
| T4 | Key `IN_PROGRESS`, fingerprint matches | Does not execute same intent in parallel |
| T5 | Key `IN_PROGRESS`, fingerprint differs | Rejects changing content while processing |
| T6 | Two concurrent requests with same key | No race creating two business records |
| T7 | Response lost after commit | Duplicate still finds stored result |
| T8 | Crash after claim, before processing | Lease/state recovers, not stuck forever |
| T9 | Crash after business commit, before saving result | No duplicate created on retry/recovery |
| T10 | Same key, new payload has changed quantity | Business modification detected |
| T11 | Two equivalent JSONs with reordered fields | Matches published raw/canonical policy |
| T12 | Same key, different `Content-Type`/API version | Does not misinterpret same bytes |
| T13 | Same key with different business query parameter | Does not return result from another intent |
| T14 | Same key from another tenant | No cross-tenant result leakage |
| T15 | Principal loses permissions while waiting | Does not replay data if no longer authorized |
| T16 | Active key with huge response body snapshot | Storage bounds and response handled properly |
| T17 | Retry changes `Accept-Language`/`Accept-Encoding` | Body and metadata consistent per policy |
| T18 | Fingerprint algorithm version upgraded | Old keys still verified using stored version |
| T19 | Key expires past TTL | Clear behavior; no claim of eternal dedup |
| T20 | `FAILED_FINAL` record | Replays error or follows contract without multiplying effects |
| T21 | Payment provider timeout | UNKNOWN/reconciling state, never double-charged |
| T22 | Queue redelivers event | Consumer does not execute side effect twice |
| T23 | `503` error response before processing | Does not permanently lock operation after transient error per policy |
| T24 | Stored `201` + `Location` | Retry returns correct URI/resource reference |
| T25 | Stored result corrupted/missing | Recovery/reconciliation exists instead of blind re-execution |
| T26 | Request cancelled or deadline expired | Stops new attempts while preserving result lookup |
| T27 | New key with payload identical to old key | Two independent intents can execute separately |
| T28 | Malformed/missing key | Returns contract error with zero side effects |
| T29 | Idempotency store temporarily unavailable | Does not bypass dedup to run risky POSTs |
| T30 | Retries across multiple instances/regions | Same scope/key coordinated consistently |

### Do Not Assert Only Equal HTTP Statuses

Stronger assertions than `response1.status == response2.status` are:

```text
businessEffectsFor(scope, key) <= 1
allAcceptedAttemptsHaveSameFingerprint(scope, key)
duplicateCompletedDoesNotCallCreateOrderAgain()
noCrossTenantReplay()
storedResultPointsToOriginalBusinessResource()
recoveryAfterCrashCannotCreateSecondBusinessEffect()
```

These are **pseudocode assertions**, not built-in APIs of a specific test framework. In systems with asynchronous workflows, wait for a valid terminal state or appropriate quiescence before counting side effects.

## 24. Observability and Security When Storing Results

Idempotency is more than a database table. In operations, separate **request attempt count** from **actual effect count**.

| Information | Why is it needed? |
| --- | --- |
| Method, route/operation | Identify which endpoints experience retries |
| Properly anonymized tenant/scope | Isolate scopes without leaking data |
| Key fingerprint or operation reference | Group attempts of the same intent |
| Request fingerprint version | Diagnose mismatches after serializer upgrades |
| Attempt ID/trace ID | Trace across client, gateway, worker |
| `IN_PROGRESS`/`COMPLETED`/`UNKNOWN` state | Spot stuck operations |
| Stored result reference | Reconcile actual orders/payments |
| Initial vs. duplicate response statuses | Verify against contract |
| Retry count and `Retry-After` | Measure backpressure |
| Duplicate hits/mismatches | Spot client bugs or key reuse attempts |
| Crash recovery/lease timeouts | Detect stalled workers |
| Downstream effect count | Verify payments/emails/inventory never double |

### Risks to Avoid

- **Data leakage via key:** never allow result lookups without authorization.
- **Guessable keys:** generate sufficiently random keys; never embed tokens or personal info.
- **Logging sensitive raw bodies/responses:** bound logging and retention.
- **Returning stale snapshots out of contract:** data may be outdated if current state changed.
- **Storage exhaustion attacks:** attackers sending endless new keys inflate the idempotency store; enforce quotas/rate limits.
- **Proceeding when store is down:** if dedup is mandatory for `POST` safety, never silently bypass it and execute unprotected logic.
- **Digest risks:** use collision-resistant hash/HMAC appropriate to risk, versioned and with managed secrets.
- **Unsynchronized cross-region storage:** two regions independently claiming keys can produce duplicates without consistency guarantees.

`Cache-Control: no-store` belongs solely to HTTP caching semantics; internal idempotency records must still obey **application data protection and retention policies**.

## 25. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "With a key, the server automatically knows the old response." | Must store results/references and state to recover |
| "Just knowing the key was used is enough." | Insufficient if clients need the order ID or mismatch checks |
| "Same key always means same request." | Must verify fingerprint per contract |
| "Same body means same intent." | Two independent orders can share a body yet require new keys |
| "Hashing JSON is enough; no need to define normalization." | Raw bytes and canonical JSON produce different comparisons |
| "Same key, different body—just return the old result." | Hides client bugs; must reject or handle explicitly per contract |
| "Every header must go into the fingerprint." | Select intent-defining headers; changing trace/date should not cause false mismatches |
| "Changing `Accept-Language` does not affect replay." | Body/metadata may differ; negotiation policy is required |
| "Storing a response means storing every header verbatim forever." | Dynamic headers, auth, and content codings require per-response handling |
| "Same key from another tenant should still return the same result." | Cross-tenant leakage and operation confusion risk |
| "Mark record completed and return 201 even before commit." | Mark completed only after effects are verified |
| "A unique key makes two orders impossible." | Crashes/transactions/downstream calls can still duplicate |
| "`IN_PROGRESS` requests can immediately re-run." | Can cause two workers to process concurrently; use leases/recovery |
| "`503` must be stored and replayed forever as the first response." | Unprocessed transient errors may need retrying per contract |
| "Keys never expire." | TTL limits duplicate recognition window |
| "Idempotency store equals HTTP cache." | One tracks application transaction state; the other reuses HTTP responses |
| "`201` then `200` means two orders created." | May be the same order returned as current-resource |
| "`201` then `201` proves only one order exists." | No; verify business ID and side effects |
| "With idempotency, retry forever." | Retries still consume resources; deadlines/backoff/budgets remain mandatory |
| "One order row proves the whole workflow ran once." | Payments/queues/emails can duplicate separately |
| "Key is an authentication token." | Must still authenticate and authorize |
| "Testing only the happy path suffices." | Hardest bugs occur in concurrency, post-commit response loss, crashes, and key expiry |

## 26. Self-Check Questions

**Q1.** Why is storing just a `USED` flag for an idempotency key inadequate when a client times out after the server creates an order?

**Q2.** A request with key `K` and quantity `1` completed. The client resends key `K` with quantity `2`. What should the server do and why?

**Q3.** Two semantically identical JSON objects have different key ordering and share `Idempotency-Key`. How can raw-byte and canonical fingerprints differ?

**Q4.** Why should an idempotency key be combined with tenant/account/endpoint in its scope?

**Q5.** A brand-new request and a retry have identical bodies. On what basis can the server tell them apart?

**Q6.** A duplicate arrives while the key is `IN_PROGRESS`. Why should the server neither re-run the business handler nor return a fake `201`?

**Q7.** How is crashing after committing an order but before saving `COMPLETED` dangerous?

**Q8.** When an API promises **snapshot replay**, can a retry response arbitrarily point `Location` to a new order?

**Q9.** When an API promises **current-resource**, why can a retry return `200` and a body different from the first `201` while remaining safe?

**Q10.** Why must `Accept-Encoding` or `Accept-Language` be handled when serving from a stored result?

**Q11.** Why does `Cache-Control: no-store` not mean the application cannot persist a necessary internal idempotency record?

**Q12.** The same key is resent after TTL expires. What may have changed, and what should the client do before retrying critical transactions?

**Q13.** If the server calls a payment provider and times out, can it record `FAILED_FINAL` and immediately let the client create a new payment?

**Q14.** A system creates only one order row yet sends two emails due to queue redelivery. Which guarantee needs checking next?

**Q15.** List at least five details to record when investigating a key flagged for payload mismatch right after an API version upgrade.

**Q16.** Why must an idempotency store have an explicit unavailability policy instead of silently bypassing key checks?

### Suggested Answers

1. The client needs to know which order was created; a `USED` flag lacks a business reference/result to return or reconcile.
2. Detect fingerprint mismatch, reject per contract, and never create a different order or replay the wrong old result.
3. Raw-byte hashes usually differ; canonical JSON can match if normalization treats both JSON objects as equivalent.
4. Prevents key collisions and data leaks across different tenants or operations.
5. A distinct operation key for a new intent; the same key for retrying the same intent, paired with payload fingerprinting.
6. No final result exists yet; re-running risks duplicates, and faking success misleads the client.
7. A retry might think the operation wasn't done and create a second order; transactions/recovery and business keys are needed.
8. No. It must point to the original order per contract.
9. The server does not create a new order, merely reads the latest state of the same order ID; evolving responses over time can be a published policy.
10. Body/metadata must match client capabilities and preferences—never replay compressed bytes or the wrong translation.
11. `no-store` is an HTTP caching directive; internal transaction records have separate purposes/retention and still require data protection.
12. The server may no longer hold the record to detect duplicates; clients need a reference or lookup/reconciliation first.
13. No. The payment may have executed; verify with the provider/downstream reference.
14. Deduplication in the consumer/email workflow, not just the API/order database.
15. Scope/tenant, endpoint/version, fingerprint algorithm version, Content-Type/body representation, payload canonicalization, key lifecycle, and record creation time.
16. Skipping deduplication can cause duplicate effects; if it is a safety requirement, reject/pause rather than running unprotected.

## Remember

- **Storing results by key means storing proof of a logical operation**: scope, key, fingerprint, state, business reference, result data, and retention boundary.
- **Verify the fingerprint before replaying.** Same key with differing content is not a valid retry; raw-byte vs. semantic/canonical matching must be explicitly defined.
- **Duplicates arriving while `IN_PROGRESS` must not re-run business logic.** Atomic claims, unique constraints, transactions, and crash recovery are foundational.
- **`COMPLETED` must correspond to a committed/verified business effect.** Saving `201` without committing or forgetting to persist results after commit breaks safety.
- **Replaying a snapshot differs from returning current-resource.** Both can be valid, provided status/body/`Location` and content negotiation rules are documented.
- **TTL bounds the deduplication promise.** Late retries require business references or reconciliation—never assume keys stay valid forever.
- **Protect the entire workflow**, including payments, queues, inventory, emails, and external services, not just one database table.
- **Retries still need bounds**, deadlines, backoff, `Retry-After`, replayable bodies, and proper authorization.

When encountering a repeated `POST` request, ask in order: **"Which scope does it belong to? Is the key known? Does the fingerprint match? What state is the operation in? Where is the committed result stored? Is this client authorized to receive that response?"**. Answering this sequence properly turns an uncertain timeout into a recoverable outcome without duplicating business effects.
