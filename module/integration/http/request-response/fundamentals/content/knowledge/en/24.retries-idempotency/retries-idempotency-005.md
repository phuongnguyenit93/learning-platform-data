# POST Requests, Idempotency Keys, and Application-Defined Contracts

## Lesson Objectives

After this lesson, you can:

1. Explain why **`POST` is not guaranteed idempotent by HTTP by default**, even when two requests have the same method, URI, headers, and body.
2. Distinguish a **retry of a business intent** from a **new intent with identical data**, thereby determining when to preserve or mint a new idempotency key.
3. Understand the role of `Idempotency-Key`, payload fingerprinting, scoping by user/tenant/endpoint, retention period (TTL), and in-progress/completed/failed states.
4. Describe the client–server contract for initial requests, retries, concurrent duplicates, same-key different-payload cases, missing keys, and expired keys.
5. Design server-side deduplication resilient against race conditions, crashes, post-commit timeouts, and queue message redelivery.
6. Build a `POST` retry policy grounded in transient failures, `Retry-After`, backoff, jitter, deadlines, and reconciliation for indeterminate outcomes.
7. Read HTTP, Java `HttpClient`, and `curl` examples; test **actual business effect counts**, not just two status codes.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. This module examines the complete HTTP request–response lifecycle: URLs, methods, status codes, headers, bodies, protocol versions, connections, caching, redirects, content negotiation, and transport errors. Here, the problem narrows to **a `POST` request resent because the client is unsure whether the previous attempt completed**.

> **Central principle:** An idempotency key is not HTTP magic. It is meaningful only when **the application defines a logical operation, the server actually stores and verifies the key, and the contract specifies how duplicates are handled**. A client cannot make an endpoint idempotent merely by adding a header on its own.

---

## 1. Scenario: One "Place Order" Click, Two POSTs

Suppose a user clicks to create an order. The client sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-42","quantity":1}
```

The server writes order `#101` successfully, yet the response is lost:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant S as Orders API
    participant D as Database
    U->>C: Clicks place one order
    C->>S: POST /orders, body B
    S->>D: Create order 101
    D-->>S: Commit OK
    S--xC: 201 Created lost
    Note over C: Sees only read timeout
    C->>S: Retry POST /orders, body B
    S->>D: Create order 102
    D-->>S: Commit OK
    S-->>C: 201 Created, order 102
```

To the client, the first attempt looks like a failure; to the database, the first attempt **succeeded**. If every `POST` means "create another new order," the retry can create order `#102`.

At the moment of the read timeout, the client **cannot conclude the server did not execute the operation**. This situation is called an **unknown outcome** on the client side.

### Three Outcomes That Look Alike When the Client Sees a Timeout

| What actually happened | What the client observes | Consequence of blind retry |
| --- | --- | --- |
| Request never reached server | Timeout/connection error | Resending may process it for the first time |
| Server received and is still processing | Timeout | Two attempts may run concurrently |
| Server committed, response lost | Timeout | New attempt may create a duplicate |

Relying solely on `IOException`, `504 Gateway Timeout`, or the absence of `201` cannot distinguish these three cases. **You need an identifier for the same business intent** or an outcome-reconciliation endpoint.

## 2. `POST` in HTTP: Identical Content Does Not Equal Identical Intent

HTTP provides different method semantics:

| Method | Safe? | Idempotent per HTTP semantics? | Example effect |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Retrieve resource state |
| `HEAD` | Yes | Yes | Retrieve metadata with no response content |
| `PUT` | No | Yes | Set desired state of target resource |
| `DELETE` | No | Yes | Remove binding to target resource |
| `POST` | No | **Not by default** | Process payload per endpoint business logic |
| `PATCH` | No | **Not by default** | Apply partial update instructions |

**Idempotent** means multiple identical requests have an **intended server effect equivalent to one request**. It does not require identical response codes or bodies across calls.

`POST` can represent many kinds of actions:

- `POST /orders`: create a new order each time.
- `POST /payments`: request recording or executing a payment.
- `POST /emails/send`: send an email.
- `POST /reports/calculate`: compute and return results without write effects, per contract.
- `POST /jobs`: accept a job for asynchronous processing.

Because of this variety, **HTTP does not promise that repeating any `POST` preserves the same business effect**.

### Two Byte-Identical Requests Can Still Be Two Valid Intents

```text
Intent A: User orders one copy of BOOK-42.
    POST body {"sku":"BOOK-42","quantity":1}

Intent B: User wants to order another identical copy.
    POST body {"sku":"BOOK-42","quantity":1}
```

If the server simply compares bodies and drops duplicates automatically, it could **mistakenly discard valid Intent B**. We must distinguish:

- **Duplicate attempt:** resending to complete or verify the **same intent**.
- **New operation:** an independent operation, despite matching inputs.

**An idempotency key should bind to intent, not merely body content.**

## 3. What Is an Idempotency Key?

A common pattern is for the client to generate an **idempotency key** for a logical operation and send it alongside `POST`:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

Hypothetical contract: the server treats requests sharing **the same scope, same key, and same valid content** as attempts of **one order-creation operation**, not multiple independent orders.

If the first attempt created order `#101` and the response was lost, the client retries:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

The server can look up the completed operation details and **avoid creating a second order**.

### Idempotency Keys Do Not Work Automatically

Sending `Idempotency-Key` helps only if the endpoint:

1. **Documents** that it accepts this header.
2. Defines the key **scope**: user/tenant, method, URI, or business type.
3. **Persists** operation state durably enough to recognize repeats.
4. **Matches payload/intent** to reject reusing the same key for two different operations.
5. **Coordinates concurrent requests** bearing the same key.
6. **Prevents effect duplication** across the database and related business components.
7. Publishes **retention duration**, duplicate responses, and recovery steps when outcomes are unknown.

Even if an environment uses a header named `Idempotency-Key`, that **does not force every endpoint to have deduplication automatically**. The application contract is the source of truth for actual capabilities.

## 4. Client-Side Key Lifecycle: Create Once, Keep Long Enough

A user confirms an order creation action:

```text
User clicks "Place Order"
    |
    +-- Generate operationKey K once
    +-- Construct fixed payload B
    +-- Send POST with K + B
          |
          +-- If response succeeds: save result
          +-- If timeout and server supports dedup:
          |       resend same K + B per retry policy
          +-- If outcome remains unclear:
                  query status / reconcile
```

### Key Usage Rules

| Scenario | Which key to use? | Why? |
| --- | --- | --- |
| First send of intent A | Generate key `K-A` | Identifies the logical operation |
| Retry of intent A after read timeout | **Keep `K-A`** | Server recognizes duplicate attempt |
| Retry of intent A after `503` | **Keep `K-A`** | Avoids turning a retry into a new operation |
| App restarts while A is still pending | Restore persisted `K-A` safely | Avoids losing reconciliation capability |
| User creates new intent B identical to A | Generate new key `K-B` | Two independent operations |
| User edits quantity from 1 to 2 | **Do not reuse `K-A` as retry of B** | Payload/intent changed |
| Key A exceeds TTL | Do not assume safe retry | Server may have forgotten A |

Keys should be **unpredictable, high-entropy, and free of sensitive data**, such as a random UUID. That is a design recommendation; exact key syntax, length, and format must follow the specific API contract.

### Key Persistence Across Restarts or Long Outages

A mobile app might:

1. Send `POST`, hit a timeout.
2. Be terminated by the OS.
3. Relaunch minutes later and want to verify the outcome.

If the key lived only in a transient variable and was lost, the client loses the operation identifier needed to query or safely retry. For critical operations, the app must durably persist the **operation key, payload identifier, pending state, and business reference** with appropriate data protection.

Never write keys into public logs or embed tokens, card numbers, or personal data in them. An idempotency key **is not an authentication credential**.

## 5. Server Must Understand "Same Operation" by Scope

Comparing `Idempotency-Key` globally is usually insufficient or overly broad.

Suppose two accounts happen to use the same key `K`:

```text
Account A: POST /orders, key K
Account B: POST /orders, key K
```

The server must never let A's key cross into B's results. A typical scope to consider is:

```text
authenticated tenant/account
+ operation or endpoint
+ idempotency key
```

A conceptual identifier:

```text
(scope, key) = ("tenant-A:POST:/orders", "order-op-8d3f41")
```

**The exact scope is an application choice.** It can include user/tenant, billing account, operation type, method, and endpoint. If a logical operation spans multiple URIs or services, the contract must specify how IDs are propagated across layers.

### Security Must Never Rely on the Key

- Still **authenticate and authorize** every request, including duplicates.
- Do not allow one user to fetch another user's outcome by guessing a key.
- Never treat the key alone as proof of order/payment ownership.
- Avoid comparing keys against another tenant's data and leaking it via error bodies.
- Apply rate limits, quotas, and retention bounds to prevent unbounded dedup record growth.

Storing `POST` results by key **differs from HTTP shared caching**. Personalized responses must still follow `Cache-Control` and privacy policies; `Idempotency-Key` does not turn a sensitive response into publicly cacheable content.

## 6. Payload Fingerprinting: What If the Same Key Has Different Data?

One key must not blindly merge **arbitrary** bodies sent with it.

First call:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":1}
```

Later call with the same key but different quantity:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-8d3f41

{"sku":"BOOK-42","quantity":2}
```

This is **no longer a retry of the same payload**. The contract should require the server to **reject key reuse with different content**, rather than silently returning the old result or creating a second order.

Example **API-chosen** status:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Idempotency key reused with different payload",
  "status": 422,
  "code": "KEY_PAYLOAD_MISMATCH",
  "detail": "Key is already bound to an operation with different data."
}
```

Another API might choose `409 Conflict` or another contract-appropriate error status. **There is no universal rule that "same key, different payload is always 422" across all APIs.**

### Where Does the Fingerprint Come From?

Options include:

- Hash of raw request body bytes when **byte-for-byte** equality is required.
- Hash of a canonicalized representation if JSON with different field order should be considered equivalent.
- Normalized set of meaningful business attributes, such as product ID, quantity, currency, destination, and related parameters.

These choices are **not equivalent**. For instance:

```json
{"sku":"BOOK-42","quantity":1}
```

and:

```json
{"quantity":1,"sku":"BOOK-42"}
```

can represent the same JSON object, yet their body bytes differ. If the fingerprint hashes raw bytes, the server treats them as different. If canonicalized, the server must explicitly define rules for encoding, numbers, Unicode, nulls, missing fields, and ignored metadata.

**Never reuse a key with a modified payload expecting the server to treat it as a retry.** Clients should keep a logical operation's payload stable and follow published matching rules.

## 7. Response Contract When the Same Key Is Resent

Consider an illustrative contract for `POST /orders`:

| Server key state | New request | Possible handling |
| --- | --- | --- |
| Does not exist | Valid key + payload | Claim key, process once |
| `IN_PROGRESS`, same fingerprint | Retry arrives before first attempt finishes | Wait, return pending status, or conflict-in-progress error |
| `COMPLETED`, same fingerprint | Retry after commit | Return stored result or current resource representation |
| `FAILED`, same fingerprint | Retry after recorded failure | Replay error or allow re-execution per documented rules |
| Key exists, different fingerprint | Same key but changed data | Return contract error, do not run another operation under old key |
| Missing key when required | `POST` without key | Return appropriate error such as `400` per API |
| Expired key whose record was purged | Late retry | May be treated as new operation; reconciliation needed |

A concrete example contract might specify:

- **First success:** `201 Created`, `Location`, and order body.
- **Same key already completed:** return **the exact prior `201` and body**.
- **Same key still processing:** `409 Conflict` with an application error code; client may query status via a documented URI.
- **Same key, different fingerprint:** `422`.
- **Missing key:** `400`.
- **24-hour key retention:** no dedup guarantee afterward.

This is only **one illustrative contract**. An API can equally return `200 OK` for a completed duplicate or `202 Accepted` for a pending operation. Never guess a mandatory standard status from the `Idempotency-Key` name alone.

### First Attempt Success Response

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

### Retry Response Under Replay Policy

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

Receiving `201` both times **does not prove the server created two orders**; inspect the order ID and final business state.

### Retry Response Under Current-Resource Policy

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"orderId":101,"state":"CREATED"}
```

`201 → 200` can also represent **one logical order**. The contract must document this so clients do not misread differing statuses as distinct operations.

## 8. Distinguishing Duplicate Retries from Brand-New POSTs

```mermaid
flowchart TD
    A[User starts intent A] --> B[Create key K1 and payload P1]
    B --> C[POST K1 P1]
    C --> D{Certain response received?}
    D -- Success --> E[Save orderId, complete A]
    D -- Unknown outcome --> F{API has active dedup?}
    F -- Yes --> G[Retry K1 P1 or query status]
    G --> E
    F -- No --> H[Reconcile A, do not blind POST]
    E --> I[User starts new intent B]
    I --> J[Create new key K2, even if P2 matches P1]
```

Common mistakes:

- **Minting a new key on every retry:** server mistakes it for a new operation.
- **Reusing an old key for a different order:** server may return the old result and skip creating the new order.
- **Hashing only the body as the key:** two distinct intents with identical payloads get merged into one.
- **Sharing one key across an account/day:** overly broad keys cause unrelated operations to collide.
- **Mutating the body between attempts:** fingerprint mismatch; start a new intent or follow business amendment workflows.

Clients should keep three identifiers distinct:

| Identifier | Purpose | Change on retry of same intent? |
| --- | --- | --- |
| **Idempotency key / operation ID** | Identify one logical intent for deduplication | **Keep identical** |
| **Attempt ID** | Label a specific send attempt for reliability telemetry | Can be generated fresh per attempt |
| **Trace/correlation ID** | Link client, gateway, and service logs | Follows tracing strategy; does not replace key |
| **Business reference** | Query order/payment status | Usually kept stable per intent |

## 9. Server Must Claim Keys Atomically: Avoiding Concurrent Races

Flawed model:

```text
if key K does not exist:
    create order
    save K
else:
    return old order
```

Two requests can run concurrently:

```text
Request A: check K -> not found
Request B: check K -> not found
Request A: create order 101
Request B: create order 102
Request A: save K -> order 101
Request B: save K -> order 102 or unique constraint error
```

Even if the second key save fails, **order 102 may already have been created** if the operation was not wrapped in a suitable transaction. This is a *check-then-act race*.

### What Can the Key Store Record Contain?

Conceptual table:

| Field | Purpose |
| --- | --- |
| `scope` | Tenant/user/endpoint/operation type |
| `idempotency_key` | Client-supplied identifier value |
| `payload_fingerprint` | Detect improper key reuse |
| `processing_state` | `IN_PROGRESS`, `COMPLETED`, `FAILED` |
| `business_resource_id` | `orderId` or transaction reference |
| `response_status` / `response_body` | Supports result replay policies |
| `created_at` / `expires_at` | Manages TTL |
| `lease_owner` / `lease_expires_at` if used | Recovers crashed attempts per design |

A conceptual unique constraint:

```sql
UNIQUE (scope, idempotency_key)
```

prevents two identical key records in the same scope, yet **a unique constraint alone does not protect every side effect**. Key claiming, business execution, and result commit must be coordinated.

### Reference Server Flow

```mermaid
flowchart TD
    A[Receive POST with K and P] --> B[Authenticate, compute scope and fingerprint]
    B --> C{Atomically claim K}
    C -- Not present --> D[Write IN_PROGRESS]
    D --> E[Execute controlled business logic]
    E --> F[Commit result and COMPLETED state]
    F --> G[Return response per contract]
    C -- Already exists --> H{Fingerprint matches?}
    H -- No --> I[Error: key reused with different payload]
    H -- Yes --> J{Processing state}
    J -- COMPLETED --> K[Return stored result or existing order]
    J -- IN_PROGRESS --> L[Wait/return pending status per contract]
    J -- FAILED --> M[Apply published failure rules]
```

This is a **design diagram**, not a standard HTTP algorithm or a single transaction runnable on every database.

### Claim, Process, and Commit Must Stay Consistent

Two failure windows must be addressed:

1. **Crash after claiming `IN_PROGRESS` but before writing the order.** The key gets stuck; leases, timeouts, and safe retry/recovery procedures are needed.
2. **Crash after committing the order but before saving the result in the key table.** A retry might not realize the order already exists; transactions or unique business identifier constraints are needed.

If orders and idempotency records live in the same database, the application can use transactions and unique constraints to keep them consistent. If processing spans multiple services or external providers, extra mechanisms (outbox, downstream dedup, reconciliation) are required.

## 10. When a Duplicate Arrives While the First Attempt Is Still Running

Suppose two requests with the same key and payload arrive almost simultaneously:

```mermaid
sequenceDiagram
    participant A as Attempt 1
    participant B as Attempt 2
    participant S as Orders API
    participant D as Idempotency Store
    A->>S: POST /orders K P
    S->>D: Claim K = IN_PROGRESS
    D-->>S: Claimed
    B->>S: POST /orders K P
    S->>D: Read K
    D-->>S: IN_PROGRESS, fingerprint P
    S-->>B: 409/202/pending status per contract
    S->>D: Commit order 101, K = COMPLETED
    S-->>A: 201 Created order 101
    B->>S: Query or bounded retry per policy
    S-->>B: Result order 101
```

Why not just wait indefinitely?

- The first attempt might run slowly or hang.
- Clients/gateways have deadlines.
- Avoid tying up threads and connection pools too long.
- Do not spawn another concurrent execution for the same key just because an immediate response wasn't ready.

The API must document how `IN_PROGRESS` is signaled. For example, `409` can signal conflict while a request with the same key is running; `202` can describe accepted work if the endpoint uses an async workflow. **Do not assume every `409` allows retries**, as `409` can also indicate other business conflicts.

When polling is offered, return a **genuinely existing** status URI and enforce access control. Do not force clients to resend `POST` just to check whether a job finished if a status endpoint exists.

## 11. Failure Policy: Should Errors Be Saved in the Idempotency Record?

Many APIs overlook this in documentation.

### Rejected Before Acceptance

Examples:

- `400 Bad Request` for malformed JSON.
- `415 Unsupported Media Type` because an XML request body is unsupported by the endpoint.
- `401 Unauthorized`/`403 Forbidden` for auth or permission failure.

An API may choose **not to claim the key** before passing validation/authentication. This is an **application convention** requiring documentation and testing.

### Failed After Processing Began

Examples:

- Server created the order but failed while constructing the response.
- Payment provider timed out after possibly debiting funds.
- Database transaction rolled back completely.
- Queue worker crashed after executing side effects.

These cases **cannot be lumped under one generic `FAILED` label as definitely safe to retry**.

| Actual state | What should the system record? | Risk if done wrong |
| --- | --- | --- |
| No business effect occurred | Can confirm rollback/unprocessed | Holding the key forever could block valid operations |
| Committed successfully | Resource ID/final outcome | Retrying creates duplicates if result isn't saved |
| External effect uncertain | Reference ID for lookup/reconciliation | Retrying calls third party twice |
| Still processing | Lease/progress status | Two workers process concurrently on retry |
| Permanent validation failure | Error code/request-fix contract | Retrying unchanged achieves nothing |

**You cannot conclude from a `500` or `504` response that the server rolled back.** The contract must define how the client determines the operation's final status.

### Replay Error Responses Too?

Some APIs store and replay both **final success or terminal error results** for the same key. Others store only committed results and allow recovery from certain transient errors. Either can be an intentional design.

What matters is ensuring:

- No new business effects happen when returning a stored result.
- Clients know when errors are terminal vs. when to query status.
- A `FAILED` status never causes the server to repeat an already-executed side effect endlessly.

## 12. TTL: Keys Only Protect Within the Published Window

Suppose the server retains keys for 24 hours:

```text
Day 1, 10:00: POST /orders K -> order 101
Day 1, 10:01: POST /orders K -> returns order 101
Day 2, 11:00: POST /orders K -> record K may have been purged
```

The final send may be treated as a **new operation** if the server purged the key history and has no other business reference check.

### Factors That Must Be Published

- Is TTL measured from **first receipt**, completion, or last access?
- Does the server guarantee the key persists for at least a minimum duration?
- After expiration, should the client **query by business reference** or create a new operation?
- Do API responses expose expiry/retention policies?
- How are operations running longer than TTL protected?
- Across multiple instances/regions, is storage consistent for keys and timestamps?

**Never assume:** resending after 7 days with the same key will definitely avoid duplicates. Key expiration marks the boundary of the application's promise; critical transactions need lookup/reconciliation mechanisms **independent of key TTL**.

## 13. Distributed Side Effects: API-Level Deduplication Is Not Enough

Order creation can involve:

```text
POST /orders
    |
    +-- Write order to database
    +-- Deduct inventory
    +-- Call payment provider
    +-- Publish OrderCreated message
    +-- Send confirmation email
```

The server might create strictly **one order row** yet still:

- Send two payment requests due to payment-service retries.
- Send two emails because `OrderCreated` was redelivered.
- Deduct inventory twice because a worker crashed after the side effect and before acking.
- Emit duplicate webhooks to partners.

### Boundary-by-Boundary Protection

| Boundary | Possible approach | What to verify |
| --- | --- | --- |
| `POST`-receiving API | Scoped idempotency key and fingerprint | Does not create two logical orders |
| Database | Unique constraint, transaction, state machine | No race creating duplicate records |
| Order write & event publish | Transactional outbox | Events are not lost; consumers tolerate redelivery |
| Message broker/consumer | Event ID and dedup/inbox | Reprocessed events do not multiply effects |
| Payment provider | Provider-supported payment ID/key | Does not debit twice |
| Email/webhook | Dedup by event or notification ID | Does not send duplicate notifications when contract forbids |
| Reconciliation system | Transaction reference and status query | Detects/resolves uncertain outcomes |

An *at-least-once delivery* mechanism may redeliver messages; that is **not necessarily a bug** if consumers are designed to be idempotent.

### Do Not Promise "System-Wide Exactly Once" Based Solely on Keys

When properly designed, an idempotency key can guarantee **at most one business effect within the key scope**, yet does not automatically guarantee:

- The entire workflow will definitely finish.
- All third parties interpret the key identically.
- No crashes occur between commit and message dispatch.
- No side effects happen outside the scope.
- Retries after TTL are recognized.

Document the exact **scope, duration, and types of effects** deduplicated. A vague claim that "this POST is exactly once" misleads clients.

## 14. Idempotency Keys Differ from Preconditions and Client-Chosen URIs

Some designs avoid `Idempotency-Key` while still making resource creation easier to reconcile.

### `PUT` with a Client-Specified URI

```http
PUT /orders/client-order-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

If the API allows the client to choose the URI and implements proper `PUT` semantics, resending the same request sets **the same resource state at the same URI**.

The first call may return `201 Created`; subsequent calls `200` or `204`.

### `If-None-Match: *` to Prevent Overwriting an Existing Resource

```http
PUT /orders/client-order-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"sku":"BOOK-42","quantity":1}
```

Meaning: execute only if no current representation exists at the URI. If initial creation succeeds and the response is lost, an identical request may get `412 Precondition Failed` because the URI now exists.

That **does not prove the first attempt failed**; the client must inspect the actual resource and reconcile.

### Comparing Three Mechanisms

| Mechanism | Identified by | Goal |
| --- | --- | --- |
| `PUT` to stable identifier URI | Target URI and desired state | Method-idempotent resource state setting |
| `If-None-Match: *` | Existence of current representation at URI | Create only if absent |
| `POST` + idempotency key | Application-scoped operation ID | Deduplicate an intent when server assigns IDs/resources |

They can complement each other, yet **cannot blindly replace one another**. For distributed payment/order workflows, a single URI still requires guarding downstream side effects.

## 15. Distinguishing HTTP Statuses When Working with POST and Retries

| Status/symptom | Common semantics | Well-founded handling |
| --- | --- | --- |
| `201 Created` | Server created resource, possibly with `Location` | Store order ID/reference and finish operation |
| `200 OK` | Succeeded with response content | Check contract: may be result of completed duplicate |
| `202 Accepted` | Accepted for processing, may not be done yet | Poll status per contract; do not send new POST |
| `204 No Content` | Succeeded, no response content | Do not try to parse JSON body from 204 |
| `400 Bad Request` | Invalid request | Fix request; APIs requiring a key may use this error |
| `409 Conflict` | Current conflict, possibly operation in progress | Read error code and contract; do not blindly retry every 409 |
| `415 Unsupported Media Type` | Unsupported request body media type/content coding | Fix serializer/body |
| `422 Unprocessable Content` | Server understands syntax but cannot process instructions | Fix content; may signal key-payload mismatch per API |
| `429 Too Many Requests` | Rate limit exceeded | Throttle down, honor `Retry-After` if present |
| `500 Internal Server Error` | Unexpected server error | Do not assume rollback; retry only if safe per key/contract |
| `502 Bad Gateway` | Gateway received invalid upstream response | Upstream outcome may be unknown |
| `503 Service Unavailable` | Temporary overload/maintenance | Backoff, `Retry-After`, retry same key when safe |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Does not prove operation failed to commit |
| Read timeout / connection reset | Client did not receive complete response | Treat as uncertain outcome; reconcile or retry with key |

**A 5xx status does not guarantee no effect occurred**, especially when the error response was generated **after** the database or payment provider committed.

### `Accept` Is Not an Idempotency Key

`Accept: application/json` indicates the client prefers a JSON response. `Content-Type: application/json` describes the request body being sent. They do not identify an operation and do not replace `Idempotency-Key`.

Furthermore, status codes and error bodies must be parsed according to the actual **response `Content-Type`**; an error response may use `application/problem+json`, not necessarily the same media type as a success response.

## 16. Keys Make Retries Safer, Yet Limits Are Still Required

Even when an API supports deduplication, clients must not retry `POST` endlessly.

### Policies to Include

1. **Eligible failures:** transient network errors, `408`, `429`, `502`, `503`, `504` allowed by contract; `500` only with justification.
2. **Same operation:** preserve operation key and payload/fingerprint.
3. **Replayable body:** body can be accurately reconstructed; single-use streams require redesign or resume protocols.
4. **Max attempts:** cap total send count.
5. **Overall deadline:** cap total elapsed time including requests and waits.
6. **Per-attempt timeout:** prevent a single attempt from hanging forever.
7. **Backoff and jitter:** prevent synchronized retry bursts under overload.
8. **`Retry-After`:** honor server delay hints when present.
9. **Cancellation:** stop when user/system cancels.
10. **Reconciliation:** when time runs out or key nears expiration with outcome still unknown, switch to lookup/reconciliation.

### Two Forms of `Retry-After`

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

`5` is non-negative delay seconds. The header can also carry an HTTP-date:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Clients must calculate remaining wait time for HTTP-dates, accounting for clock skew. If the server requests waiting past the deadline, the client should stop or hand off processing later per design—**do not ignore the hint to retry earlier**.

### Jitter and Retry Budgets

Sample policy:

```text
maxAttempts = 3              # includes initial send
perAttemptTimeout = 2s
overallDeadline = 8s
baseBackoff = 200ms
maxBackoff = 2000ms
jitter = full
respectRetryAfter = true
retryOnlyIfServerSupportsIdempotency = true
```

**These are illustrative parameters**, not HTTP standards or specific SDK defaults.

If SDK, gateway, and service each independently retry up to three times without coordination, one operation can turn into many requests deep in the stack. Server-side dedup prevents **duplicate effects**, yet does not eliminate CPU, connection, memory, rate-limit, and storage query costs caused by duplicate attempts.

## 17. Sample API Contract for `POST /orders`

Consider an example contract concrete enough for client and server implementation/testing.

| Item | Example API convention |
| --- | --- |
| Method + URI | `POST /orders` |
| Request `Content-Type` | `application/json` |
| Response `Accept` | Supports `application/json` |
| Request body | `sku` string, positive integer `quantity`; published schema |
| Idempotency header | Mandatory `Idempotency-Key` |
| Key scope | Tenant ID + endpoint/operation + key |
| Key generation | Client generates unique key per logical operation |
| Payload matching | Fingerprint of normalized business inputs per published rules |
| Retention | At least 24 hours from completion, for example |
| Initial success | `201 Created` + `Location` + order ID |
| Completed duplicate | Replay `201` and prior result |
| In-progress duplicate | `409 Conflict` with error code `OPERATION_IN_PROGRESS` |
| Same key, different payload | `422` with code `KEY_PAYLOAD_MISMATCH` |
| Missing key | `400` with code `IDEMPOTENCY_KEY_REQUIRED` |
| Malformed JSON | `400` per error contract |
| Error responses | `application/problem+json` with stable error codes |
| Transient failures | Possible `429`/`503` with `Retry-After` |
| Status query | `GET /operations/{id}` or by business reference **if actually implemented** |
| Security | Full authentication; tenant-scoped, no cross-tenant leakage |
| Cache | Order responses use `Cache-Control: no-store` per example policy |
| Business guarantee | At most one logical order per valid key, matching fingerprint, and scope |

**This is an illustrative design document**, not mandatory HTTP status codes/headers. When integrating a real API, replace every assumption above with the endpoint's official contract.

### A Transparent Error Message

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Operation in progress",
  "status": 409,
  "code": "OPERATION_IN_PROGRESS",
  "detail": "Operation with the same idempotency key is currently being processed."
}
```

`code` is an extension field of the example API. Clients should not assume every `409` indicates an in-progress duplicate; `409` can also describe other business conflicts.

## 18. Java `HttpClient`: Preserving the Same Key Across Attempts

The code below illustrates only a **client for a hypothetical API committed to deduplication on `POST /orders`**. It generates the key once, constructs the JSON body once, and allows up to three attempts for potentially transient errors. It includes a basic `overall deadline`, full jitter, and parses numeric-seconds `Retry-After`.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

public class CreateOrderWithIdempotency {
    private static final int MAX_ATTEMPTS = 3;

    private static boolean transientStatus(int code) {
        return code == 408 || code == 429 || code == 502
            || code == 503 || code == 504;
    }

    private static long backoffMs(int attempt) {
        long cap = Math.min(2_000L, 200L << (attempt - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    private static long retryAfterMs(HttpResponse<?> response) {
        String value = response.headers()
            .firstValue("Retry-After").orElse("");
        try {
            // Handles only delay-seconds in learning code.
            long seconds = Long.parseLong(value);
            return Math.multiplyExact(Math.max(0L, seconds), 1_000L);
        } catch (NumberFormatException | ArithmeticException ignored) {
            // Production: must support HTTP-date and fallback policy.
            return -1L;
        }
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // One key for ONE order intent, never regenerate inside loop.
        String key = UUID.randomUUID().toString();
        String body = "{\"sku\":\"BOOK-42\",\"quantity\":1}";
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", key)
            .timeout(Duration.ofSeconds(2))
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        long deadline = System.nanoTime()
            + Duration.ofSeconds(8).toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            HttpResponse<String> response = null;
            IOException transportFailure = null;

            try {
                response = client.send(
                    request, HttpResponse.BodyHandlers.ofString()
                );
            } catch (IOException ex) {
                transportFailure = ex;
            }

            if (response != null) {
                int status = response.statusCode();
                System.out.println("Attempt " + attempt + ": " + status);

                if (status >= 200 && status < 300) {
                    System.out.println("Result: " + response.body());
                    return;
                }

                if (!transientStatus(status)) {
                    // 400/409/415/422... handle per dedicated contract.
                    System.out.println("Do not retry status: " + status);
                    return;
                }
            }

            if (attempt == MAX_ATTEMPTS) {
                System.out.println("Exhausted attempts; reconcile key " + key);
                if (transportFailure != null) {
                    System.out.println(transportFailure.getClass().getSimpleName());
                }
                return;
            }

            long delay = backoffMs(attempt);
            if (response != null
                    && (response.statusCode() == 429
                        || response.statusCode() == 503)) {
                long suggested = retryAfterMs(response);
                if (suggested >= 0) {
                    delay = Math.max(delay, suggested);
                }
            }

            long remainingMs = Duration.ofNanos(
                Math.max(0L, deadline - System.nanoTime())
            ).toMillis();

            if (delay >= remainingMs) {
                System.out.println("Deadline exceeded; reconcile key " + key);
                return;
            }

            Thread.sleep(delay);
        }
    }
}
```

### Code Limitations

- **Use only when the endpoint genuinely supports `Idempotency-Key` and deduplication** across the same key/payload/scope. Never copy this loop onto an arbitrary `POST`.
- The body is built from a fixed string so it is replayable. For streams/files, verify you can recreate an equivalent data source.
- The sample parses `Retry-After` **only as delay-seconds**; production must handle HTTP-dates and invalid values per policy.
- The basic deadline does not shrink the per-attempt timeout to **remaining time**, so a single call could overshoot total budget. Production must pass remaining budget to each call and skip retries when insufficient budget remains.
- Does not classify all `IOException` subtypes (invalid TLS cert, permanent DNS...). Production should retry only truly recoverable transport errors.
- For `409 OPERATION_IN_PROGRESS`, `202`, or unresolved outcomes, separate **polling/reconciliation** logic is needed; never mint a new key.
- `UUID.randomUUID()` creates an in-process key once; applications must persist the key durably to recover operations across restarts.
- Reads response as a String; real apps verify `Content-Type` and parse JSON/schema before treating the transaction as successful.
- Omits multi-layer retry budgets, telemetry, caller cancellation, and security policies.

**Main code takeaway:** Safety does **not** come from the `for` loop; it comes from **the server contract guaranteeing one intent causes at most one business effect within a defined scope**, combined with proper retry bounds.

## 19. Practicing with `curl` Against a Test API

The following commands target a server **you build yourself** at `http://localhost:8080`. They assume `POST /orders` supports `Idempotency-Key` per Section 17's contract; there is no reason to expect an arbitrary server to deduplicate merely because you send the header.

### 19.1. Send Operation A for the First Time

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-order-A-1001' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Record `status`, `Location`, `orderId`, and the count of business records created.

### 19.2. Retry A with the Same Key and Payload

Run **the exact same command again** in the test environment. Verify:

- Does the server return the earlier `orderId`?
- Was an extra order row created?
- Were extra payment charges, inventory deductions, or emails triggered?
- Does the status match the contract, even if it differs from the first call?

Do not assume dedup succeeded simply because the same status came back.

### 19.3. Try the Same Key with a Different Payload

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-A-1001' \
  --data '{"sku":"BOOK-42","quantity":2}' \
  http://localhost:8080/orders
```

Under the illustrative contract, this is **invalid key reuse**; the API must reject it, create no new order, and not return the old result as if the payload were valid.

### 19.4. A New Intent B with the Same Content as A

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-B-1002' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

This is an independent new intent, so the API can create a new order. **Identical body does not mean duplicate.**

### 19.5. Testing Missing Key

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

If the contract mandates the key, the server should reject it with the published error code. If the endpoint does not mandate a key, the request may be processed **without equivalent deduplication guarantees**; clarify this to clients.

### 19.6. Testing Response Loss After Commit

In a fault-injection environment:

1. Send `POST` with key `K`.
2. Server commits the order and key record successfully.
3. Test harness intentionally drops the response.
4. Client resends the same `K` and payload.
5. Inspect order record count and downstream side effects.
6. Confirm **one logical operation** within the contract scope.

**Never use real payment, order, or email data for fault-injection tests.**

## 20. Test Matrix for Client and Server

| Case | Scenario | Result/condition to verify |
| --- | --- | --- |
| T1 | `POST` with new key + valid payload | One new order, status per contract |
| T2 | Retry same key + payload after completion | No second order created |
| T3 | Duplicate while `IN_PROGRESS` | No parallel execution; response matches contract |
| T4 | Two requests with same key sent **concurrently** | Atomic key claim, no race creating two orders |
| T5 | Retry after commit with lost response | Returns result or status without duplicating effects |
| T6 | Same key, different payload | Fingerprint mismatch error; new intent not executed |
| T7 | Same body, **different key** | Two independent intents can create two orders |
| T8 | Same key from **another tenant** | No cross-reference/data leak; scopes isolated |
| T9 | Missing key when required by endpoint | Contract error, not processed like a valid key |
| T10 | Key with invalid syntax/length | Rejected per published rules |
| T11 | Key expired past TTL | Do not assume dedup; reconciliation mechanism exists |
| T12 | Crash right after claiming `IN_PROGRESS` | Lease/state recovery exists, not stuck indefinitely |
| T13 | Crash after order commit before response | Retry still recognizes completed operation |
| T14 | Crash after calling payment provider before recording result | Has downstream key/reference or reconciliation, no double charge |
| T15 | Consumer redelivers event from queue | Business side effects not duplicated |
| T16 | `429` or `503` with `Retry-After` | Client honors wait time, preserves same key |
| T17 | Read timeout with unknown outcome | Does not mint a new key for retrying the old operation |
| T18 | Two server instances handle the same key | Uses shared state store, not just local memory |
| T19 | Semantically identical JSON with reordered fields | Behavior matches published fingerprint rules |
| T20 | User/permissions change between retries | Does not bypass auth/authz merely because key exists |
| T21 | Operation already `FAILED` per API | Replay/retry/reconciliation follows contract without silently multiplying effects |
| T22 | Client cancels or deadline expires | Stops new attempts, retains way to query outcome |
| T23 | Both SDK and gateway retry | No duplicate effects and no load amplification past budget |
| T24 | Non-replayable body stream | Client does not resend truncated body or mismatched fingerprint |

### Test by Business Outcomes, Not Just Statuses

Assertions more important than `response1.status == response2.status` are:

```text
count(order where operationKey = K) <= 1
count(payment effect for K) <= allowed effect count
all retries K retain the same intended payload
client can query final state after response loss
no cross-tenant result leakage
```

These are **conceptual assertions**, not directly runnable SQL or test framework syntax. In systems with asynchronous workflows, wait for a valid terminal state or use appropriate quiescence checks before counting side effects.

## 21. Observability: Count Attempts, Operations, and Side Effects Separately

A system using retries must distinguish:

- **Request count:** total incoming HTTP attempts.
- **Operation count:** number of distinct business intents received.
- **Successful business effects:** actual orders/payments/notifications applied.
- **Duplicate attempt count:** requests deduplicated or awaiting completion.
- **Mismatched key count:** requests sharing a key with a differing payload.
- **Outcome unknown count:** operations lacking a reliable terminal state after timeouts.

| Log/metric datum | Purpose |
| --- | --- |
| Method, normalized route | Know which endpoints receive retries |
| Operation ID / suitably masked key fingerprint | Correlate attempts of the same intent |
| Attempt ID and trace/span ID | Follow path across gateways/services |
| Server processing state | Distinguish IN_PROGRESS, COMPLETED, FAILED |
| Request payload fingerprint | Detect payload mismatch without logging sensitive bodies |
| HTTP status and exception | Classify transport/response errors |
| `Retry-After` and backoff | Assess backend pressure |
| Idempotency store hit/miss | Measure deduplication effectiveness |
| Business resource ID and final state | Reconcile business effects |
| Downstream transaction/event ID | Detect duplicates in payment/queue/email |

**A trace ID is not an idempotency key.** Traces aid debugging; keys identify operations for deduplication. One operation can span multiple trace spans/attempts while keeping its intent-identifying key.

Restrict logged data; avoid recording tokens, cookies, card numbers, sensitive bodies, or user-supplied keys containing private information.

## 22. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`POST` can never be retried." | POST is not idempotent by default, yet APIs can build dedup for safe retries |
| "Two POSTs with the same body are duplicates." | They could be two distinct intents |
| "Just add `Idempotency-Key` on the client." | Server must actively support and guarantee behavior |
| "Generating a new key per attempt is safer." | Loses recognition of the prior operation, risking duplicates |
| "Reusing an old key for a new order saves effort." | Server may return the old order instead of creating a new one |
| "Hashing the JSON body gives an operation key." | Two distinct intents with identical bodies must be separated |
| "Same key with different body means server infers the edit." | Must enforce mismatch contract; never treat as valid retry |
| "Checking key doesn't exist then creating order is enough." | Race conditions can cause both requests to create |
| "In-memory key storage protects all instances." | Retries can hit another instance; shared storage/coordination is needed |
| "Keys never expire." | Dedup typically has a TTL; late retries can become new operations |
| "Same key must always return the same status." | Duplicates may replay results, return current resource, or report in-progress |
| "`409` always means retry immediately." | `409` has many meanings; check the error contract |
| "`504` means the server did not commit." | Upstream may have completed while response was lost |
| "Deduplicating orders in DB means payment/email run once." | Each downstream side effect needs its own protection |
| "The key is proof of order authentication." | Still requires authentication, authorization, and scoping |
| "With idempotency, infinite retries are fine." | Retries still consume resources and amplify load; budget/backoff are required |
| "`PUT` can always replace POST + key." | Depends on URI ownership, workflow, and business side effects |

## 23. Self-Check Questions and Exercises

**Q1.** Why can two `POST /orders` requests with identical JSON not be automatically treated as the same order intent?

**Q2.** The server committed an order and the response was lost. The client observes a read timeout. Why is generating a new key on retry dangerous?

**Q3.** What data should belong in the scope or fingerprint of an idempotency record?

**Q4.** Two requests with the same key arrive concurrently. Why can `SELECT key not found → INSERT order → save key` fail?

**Q5.** Same key, yet product quantity changes from 1 to 2. How should the server behave?

**Q6.** The API returns `201 Created` initially and `200 OK` with the same `orderId` on retry with the same key. Does this contradict deduplication?

**Q7.** If an API retains keys for 24 hours and the client retries after 48 hours, is it guaranteed not to create a new order?

**Q8.** Why is successfully deduplicating an orders table insufficient to guarantee payment/email occurs only once?

**Q9.** When `POST` returns `202 Accepted`, should the client immediately resend POST until getting `201`, or consult the async job contract?

**Q10.** What value formats does `Retry-After` take? Why not retry immediately upon receiving `429`?

**Q11.** How do idempotency keys and `If-Match` differ?

**Q12.** Why must auth/authorization still be checked when the server already holds a record for that key?

**Q13.** When should an operation state be set to `IN_PROGRESS`, and how should recovery handle an instance crash?

**Q14.** When is a client allowed to generate a new key even when the body matches the old key's body?

**Q15.** List at least six mandatory test cases before publishing a `POST` API as supporting deduplication.

### Suggested Answers

1. Because identical data can correspond to two independent orders; operation identity is needed to separate intents.
2. The server may treat the new key as a new operation and create a second order even though the first attempt succeeded.
3. Scope by tenant/account, endpoint/operation/method; fingerprint captures business inputs that must remain stable per published rules.
4. Both requests can observe the key absent; atomic claim, unique constraints, and consistent transactions are required.
5. Reject with the published mismatch error code; do not silently create another order or return old results as if payloads matched.
6. No, provided the contract permits returning the existing resource and the server creates only one logical order.
7. No. TTL is the guarantee boundary; reconcile or use durable business references.
8. Queues/workers/payment providers can redeliver side effects; outbox, consumer dedup, downstream keys, and reconciliation are needed.
9. Track status per contract; `202` means accepted, yet processing may still be underway.
10. Non-negative seconds or HTTP-date; retrying immediately worsens rate limiting/overload.
11. Keys identify a logical operation for dedup; `If-Match` checks a validator before updating to prevent overwrites.
12. Keys are not credentials; skipping auth can leak data or let someone receive another tenant's results.
13. When claimed successfully while work is still unfinished; leases/timeouts, transactions, and recovery per design are needed.
14. Whenever the user/program initiates **a new independent intent**, even with an identical body.
15. Examples: retry after commit with lost response, concurrent duplicates, same key different payload, expired TTL key, cross-tenant isolation, crash at transaction boundaries, downstream duplicates, `429`/`503` handling, cancellation, body replayability.

## Remember

- **`POST` is not guaranteed idempotent by HTTP by default.** Two identical requests can produce two business effects; read timeouts or `504` do not prove the server did not commit.
- **An idempotency key represents an intent**, not just a payload. **Keep the same key for retries of the same operation; create a new key for a new operation**, even with identical bodies.
- **The application contract defines** scope, fingerprinting, TTL, in-progress/completed/failed states, duplicate status codes, missing/mismatched keys, and reconciliation support.
- **Servers must prevent races** using atomic claims/transactions/unique constraints and design for crash recovery. Checking key absence before creating resources is insufficient.
- **API-level dedup does not automatically protect the whole workflow.** Payments, queues, emails, inventory, and webhooks need separate deduplication or reconciliation.
- **Retries still require budgets**, `Retry-After`, backoff, jitter, replayable bodies, and stopping on caller cancellation. Keys do not make infinite retries harmless.
- **Test final business effect counts** and isolation across tenants/intents, not merely comparing HTTP statuses across attempts.

Across the HTTP lifecycle, always trace **method + URI → request headers/body → idempotency key + scope → server-side claim/transaction → status/response → response-loss possibility → retry/reconciliation → final business effect**. Only when these links are explicit in the contract can a temporary connection glitch be recovered from without turning one `POST` command into multiple unintended transactions.
