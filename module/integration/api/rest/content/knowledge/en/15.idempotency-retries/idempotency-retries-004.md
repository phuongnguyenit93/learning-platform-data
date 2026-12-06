# Classifying Retryable Errors by Method and Contract

## 1. Retrying Is a Business Decision, Not Just an HTTP Client Setting

A REST API operates over an inherently unreliable network. Clients can hit dropped connections, timeouts, gateway `502 Bad Gateway` errors, temporary overload `503 Service Unavailable`, or rate-limiter `429 Too Many Requests` responses. A common reaction is to **retry the request**.

However, resending can have serious consequences if the initial request **was already processed by the server and only the response was lost**. For example:

```text
Client                      Payment API                  Payment provider
  | POST /payments               |                              |
  |----------------------------->| Charge succeeds              |
  |                              |----------------------------->|
  |                              |<-----------------------------|
  |   X  connection drops before 201                            |
  |                              |                              |
  | POST /payments again         |                              |
  |----------------------------->| Double-charges if unguarded  |
```

The client knows only that **no response arrived**. It **does not know** whether the server has not processed it, is currently processing it, or already finished. Without an idempotency contract, retries can duplicate payments, orders, emails, or events.

Therefore, the real question is not **"which errors should I retry?"**, but rather:

> **"Given this method, this contract, and an uncertain request state, is repeating the call safe and still worthwhile?"**

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module. It connects resource/URI design, HTTP methods and status codes, error handling, idempotency keys, timeouts, pagination/caching on reads, authentication/authorization, OpenAPI, and testing with Java/Spring or equivalent technologies.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **safe**, **idempotent**, **retryable**, and **exactly-once**.
2. Classify HTTP/network errors by transient likelihood and **safety upon repeating the request**.
3. Choose retry policies for `GET/HEAD/PUT/DELETE/PATCH/POST` and application contracts.
4. Handle `Retry-After`, exponential backoff, jitter, deadlines, and overall retry budgets.
5. Design `Idempotency-Key`, optimistic concurrency (`If-Match`), job polling, and error contracts.
6. Write controlled Spring retry clients and test lost-response and duplicate-submission scenarios.
7. Identify retry storms, multi-tier retry amplification, data leaks, and double side-effect risks.

## 2. Four Concepts That Must Be Kept Separate

| Concept | Meaning | Example | Not Synonymous With |
|---|---|---|---|
| **Safe** | Client requests only read-like behavior; requests no business state change | `GET /orders/123` | "Server never writes logs" |
| **Idempotent** | Repeating the same request has an **intended effect** equivalent to once | `PUT` setting config to A | Byte-identical responses every time |
| **Retryable** | Can be retried under **specific conditions** and remain correct and useful | `GET` after `503`, with backoff | Resend blindly on every 5xx |
| **Exactly-once** | A business effect executes once within a defined guarantee scope | Processing a payment with durable dedupe and reconciliation | One header guaranteeing everything across systems |

HTTP defines `GET`, `HEAD`, and `OPTIONS` as **safe**; safe methods are also semantically idempotent. `PUT` and `DELETE` are defined as idempotent, though not safe. `POST` and `PATCH` **carry no default idempotency guarantee**, though applications can establish contracts making specific requests safe to repeat.

### Idempotency Concerns Effect, Not Response Codes

Example:

```http
DELETE /sessions/s-9 HTTP/1.1
```

- First call: server returns `204 No Content` and invalidates the session.
- Second call: server may return `404 Not Found` because the session is gone.
- **Intended effect remains identical**: session `s-9` is no longer active.

Do not insist the second call return 204 to call `DELETE` idempotent. Conversely, if each `DELETE` deducts another cancellation fee, the implementation violates idempotent semantics and must be fixed.

### Do Not Confuse Client Retries with Network-Layer Replays

Retries in HTTP clients, SDKs, or service meshes can send **a new business request**. Replays from TLS early data, proxies, or queues carry their own conditions and risks. Regardless of the duplicate's origin, **the server must handle repetitions safely per its published contract**, especially for payments and background jobs.

## 3. Classification Model: Two Essential Axes

An error may be **transient**, yet the request remains **unsafe to resend**. Conversely, a repeat-safe request may encounter a **permanent** failure where retrying merely wastes work.

| | Potentially Transient Failure | Likely Permanent Failure |
|---|---|---|
| **Request safe to repeat** | Retry with limits, backoff, and deadline; e.g., GET hitting 503 | Do not blindly retry; fix root cause such as wrong GET URI 404 |
| **Request unsafe to repeat** | Check outcome or require an idempotency key before retrying; e.g., payment POST timeout | Do not retry; prompt user / fix input, e.g., unauthorized POST 403 |

**General decision rule:**

```text
retryAllowed =
    failureIsPotentiallyRecoverable
    AND repeatingRequestIsSafeByMethodOrContract
    AND budgetAndDeadlineAllow
    AND serverPolicyAndRetryAfterPermit
    AND requestBodyCanBeReplayedCorrectly
```

This is a **decision model**, not a standard HTTP expression. Additional factors can include circuit breakers, resource limits, current transaction state, authentication tokens, and user cancellation policies.

### Two Questions Before Writing `@Retryable`

1. **If the prior attempt succeeded and the response was lost, will repeating cause a new side effect?**
2. **If current conditions have not changed, could a retry produce a different outcome?**

If question 1 lacks a safe answer, never enable automatic retries on state-mutating operations based solely on exceptions or status codes.

## 4. Client Retry Decision Tree

```mermaid
flowchart TD
  A[Request errors or receives no response] --> B{Received success result?}
  B -->|Yes| DONE[Complete or track job if 202]
  B -->|No| C{Error recoverable per contract?}
  C -->|No| STOP[Stop and return appropriate error/action]
  C -->|Yes| D{Safe to repeat request?}
  D -->|GET/HEAD/PUT/DELETE with proper semantics| E[Evaluate further]
  D -->|POST/PATCH with idempotency contract| E
  D -->|Side effects unclear| CHECK[Query status or reconcile; no blind retry]
  E --> F{Deadline and retry budget remain?}
  F -->|No| STOP
  F -->|Yes| G[Apply Retry-After, backoff, jitter]
  G --> H{Circuit breaker / rate policy allows?}
  H -->|No| STOP
  H -->|Yes| R[Execute request again]
  R --> A
```

Note that the `POST/PATCH` branch with an idempotency contract **does not mean retrying every status**: `400`, `403`, `422`, and most `409` responses require fixing the request or business state and cannot be recovered by resending verbatim.

## 5. Matrix by HTTP Method

| Method | Safe | Idempotent in HTTP Semantics | Retry After Transient Error? | What to Verify |
|---|---|---|---|---|
| **GET** | Yes | Yes | Usually yes | GET triggers no business side effects; deadline/quota |
| **HEAD** | Yes | Yes | Usually yes | Metadata read only; no response body |
| **OPTIONS** | Yes | Yes | Possible if truly needed | Typically discovery/CORS, rarely business logic |
| **PUT** | No | Yes | Possible | Sends **target state**, never use PUT for increment commands |
| **DELETE** | No | Yes | Possible | Repeated deletes incur no fees or unintended side effects |
| **PATCH** | No | Not guaranteed | Only when patch/contract permits | Absolute `replace` differs from `increment`/`add`; `If-Match` |
| **POST** | No | Not guaranteed | Only with safety proof or idempotency contract | Resource/transaction creation; body, key, scope, dedupe, and TTL |

Some HTTP clients automatically retry only idempotent methods by default, yet **actual behavior depends on the library, adapter, proxy, and configuration**. Never assume a system is safe just because an SDK "usually doesn't retry POST"; another layer may still retry or redeliver messages.

### GET/HEAD: Safe, Not Infinite

`GET /products/p-1` after `503` can be retried with backoff. Yet 1,000 retries from thousands of clients can keep the server overloaded. **Safety is a semantic property, not a license for unbounded resource usage.**

If `GET /sendEmail?userId=42` actually sends a client-requested email, the API chose the wrong method. Never work around it by "disabling retries on all GETs" to hide bad design; fix the endpoint to use an appropriate state-changing operation.

### PUT: Set State, Do Not Accumulate

Valid:

```http
PUT /users/42/preferences HTTP/1.1
Content-Type: application/json

{"emailNotifications":false,"locale":"vi"}
```

Resending this representation converges on the same target state if no competing update intervenes. Invalid:

```http
PUT /wallets/42/increase-balance HTTP/1.1
Content-Type: application/json

{"addMinor":100000}
```

Repeating it can add funds twice. This is an **accumulative command** that violates PUT's state-setting semantics; use a different resource model or a proper idempotency contract.

### DELETE: Repeated Responses May Differ

`DELETE /tokens/t-9` returning `204` first and `404` second can still satisfy idempotency. Clients must not treat 404 on the second call as a system error when the goal is ensuring the token is gone; however, they also **must not equate every 404 with success** when unsure how the first attempt ran.

### PATCH: Distinguish Replacement from Relative Commands

Example that can be idempotent if supported by the application:

```http
PATCH /users/42/preferences HTTP/1.1
Content-Type: application/merge-patch+json

{"emailNotifications":false}
```

Example that is usually non-idempotent:

```http
PATCH /counters/visits HTTP/1.1
Content-Type: application/json

{"operation":"increment","amount":1}
```

Inspect patch format, semantics, and current state. **PATCH is not automatically safe just because its payload is small.**

## 6. Read Status Codes, Never Decide From Status Alone

### Typical Error and Action Table

| Status / Situation | Primary Meaning | Auto-Retry? | Appropriate Action |
|---|---|---|---|
| **200/201/204** | Request succeeded | No | Process result; never resend just to be sure |
| **202 Accepted** | Request accepted, processing may still be running | **Do not immediately re-POST job creation** | Poll job resource via GET per contract |
| **304 Not Modified** | Conditional GET/HEAD unchanged | No | Use valid cached representation |
| **400 Bad Request** | Malformed structure/syntax | No | Fix request |
| **401 Unauthorized** | Missing/invalid credentials | Do not retry verbatim | Authenticate / refresh token within limits |
| **403 Forbidden** | Server refuses execution | No | Review permissions; do not loop pointlessly |
| **404 Not Found** | Resource not found or hidden | Not by default | Check URI/permissions; eventual-consistency polling only per contract |
| **405 Method Not Allowed** | Method unsupported on resource | No | Fix method/URI; inspect `Allow` |
| **408 Request Timeout** | Server did not receive complete request in time | Conditional | Assess whether request caused side effects; open new connection if appropriate |
| **409 Conflict** | Resource state conflict | Not by default | Read new state/reconcile; retry only if contract defines transient conflicts |
| **410 Gone** | Resource permanently gone per code semantics | No | Do not retry old URI verbatim |
| **412 Precondition Failed** | `If-Match`/HTTP condition no longer holds | Do not blindly retry | GET new ETag/state, then decide |
| **415 Unsupported Media Type** | Body media type unsupported | No | Fix `Content-Type`/encoding |
| **422 Unprocessable Content** | Body understood, instructions unprocessable | No | Fix data; handle validation |
| **425 Too Early** | Server avoids replay risk for possible early data | Conditional | Resend **without early data**, honoring security policy |
| **428 Precondition Required** | Missing mandatory update precondition | Do not retry verbatim | Add `If-Match` per contract |
| **429 Too Many Requests** | Rate/quota exceeded right now | Conditional | Honor `Retry-After`, backoff, quota; do not increase load |
| **500 Internal Server Error** | Generic server error with no more specific code | **Not by default** | Separate permanent bugs from transient errors; check idempotency |
| **501 Not Implemented** | Server lacks required feature support | No | Fix client/deployment; not a typical transient error |
| **502 Bad Gateway** | Gateway/proxy received invalid upstream response | Conditional | Retry safe requests; treat POST side effects as unknown |
| **503 Service Unavailable** | Service temporarily unavailable | Conditional | `Retry-After`/backoff, circuit breaker, and deadline |
| **504 Gateway Timeout** | Gateway/proxy timed out waiting for upstream | Conditional | Request may **already have been processed upstream**; check side effects |

**"Conditional" does not mean "retry all requests returning that status".** A `503` on `GET` may be retried; the same `503` after `POST /payments` without an idempotency key may require querying the transaction first.

### 408 Differs From Client-Side Timeouts

`408` is an **HTTP response** from the server, typically when the server gives up waiting for an incomplete request. By contrast, an **HTTP client timeout** occurs when the client fails to receive a response within its deadline and may **have no status code at all**. Never map every timeout to "the server definitely did nothing".

### 425 Too Early

`425` relates to replay risks for requests sent inside early data. Clients using early data may handle it by retrying **over a connection without early data**. It is not a generic "server busy, wait and resend" error. Respect anti-replay protections and method contracts.

### 429 and 503

Both can carry `Retry-After`, yet their meanings differ:

- `429` usually ties to **client/quota/rate limiting**; avoid launching bursts of simultaneous retries.
- `503` reflects temporary service unavailability; prevent retry storms when the origin is already strained.

`Retry-After` gives timing guidance; it does not guarantee the next attempt will succeed or make a non-idempotent request safe.

## 7. Classifying Network Failures: No Response Does Not Prove Failure

Not every error yields an HTTP status. Clients may observe:

| Scenario | Certainty Regarding Side Effects | Rule |
|---|---|---|
| DNS lookup failed before connecting | HTTP request typically never sent to target | Can retry when reasonable; do not arbitrarily change URI |
| Failed to establish TCP/TLS to origin before sending | Request typically never sent to that origin | Can retry per network policy |
| Connection reset **before writing request bytes**, proven by library | Request never reached the server on that connection | Can retry, even some non-idempotent operations, when proof is solid |
| Connection reset **after sending request or unknown if sent** | **Unknown** how far server processed | Retry only if idempotent or protected by dedupe contract |
| Client timed out after sending body | **Unknown** whether server committed | Never assume "failed" |
| Gateway returned `504` | Upstream may have processed before gateway timed out | Evaluate contract before retrying |
| Response body truncated after status/headers | Server may have completed side effects | Never auto-resend non-idempotent POST |
| Client cancelled request | Server **may continue** processing | Client-side cancellation does not equal server rollback |

An SDK can sometimes signal that a failure happened **before writing the request**. Rely on that signal only when library/transport guarantees are rock-solid; broad exceptions like `IOException` or `TimeoutException` **do not let you conclude** whether the server received the request.

### Critical Timeline

```mermaid
sequenceDiagram
  participant C as Client
  participant G as Gateway
  participant S as Service
  participant D as Database
  C->>G: POST /orders (request body)
  G->>S: Forward request
  S->>D: Commit order
  D-->>S: Commit OK
  S-->>G: 201 Created
  Note over G,C: Gateway/client timeout, response lost
  G--xC: No HTTP result
  Note over C: Cannot deduce that order was not created
```

This exact scenario makes idempotency keys, operation status resources, and reconciliation essential requirements.

## 8. Retry-After: Server-Suggested Wait Times

Typical response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After` may contain:

- **delay-seconds**: non-negative integer seconds, e.g., `Retry-After: 30`.
- **HTTP-date**: absolute timestamp formatted per HTTP date syntax.

Example:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 18 Nov 2026 11:15:00 GMT
```

### How Clients Should Handle It

1. Parse both formats accurately and handle wall-clock/`Date` header comparisons carefully for clock skew.
2. If the header is missing or invalid, fall back to the contract's default backoff policy.
3. Never send earlier than requested when policy mandates honoring the hint.
4. Still enforce **deadlines, retry budgets, max wait caps, and user requirements**; if the wait is too long, stop and report rather than hanging indefinitely.
5. When many clients receive the exact same target time, add appropriate non-negative jitter to avoid synchronized spikes.
6. Never treat `Retry-After` as proof that a `POST` can be safely repeated.

`Retry-After` can also appear on certain redirects like `3xx` or other responses. Do not build a parser wired solely to 429 while ignoring its semantics elsewhere if your API uses it.

## 9. Exponential Backoff and Jitter

Even when a retry is valid, calling back immediately in a tight loop can worsen incidents. A common policy is **exponential backoff** with **jitter**.

Example:

\[
\operatorname{delay}_n
=
\min(\operatorname{maxDelay},\operatorname{baseDelay}\cdot 2^{n})
\cdot U(0.5,1.0)
\]

Where:

- `n=0` corresponds to the first retry, not the initial request.
- `baseDelay` is the base wait interval, e.g., 200 ms.
- `maxDelay` caps the wait interval.
- `U(0.5,1.0)` illustrates sampling uniformly to spread out retry timing.

Several valid jitter variants exist, such as full jitter from 0 to cap, equal jitter, or decorrelated jitter. Choose based on SDK/workload; no single formula is mandatory for all APIs.

### An Easy-to-Follow Bounded Example

Policy for GET against a catalog service:

- Send initial request.
- On eligible `429/502/503/504`, retry at most **2 times**.
- Backoff starting at 200 ms, growing per retry with jitter.
- Overall deadline: **3 seconds** for the whole call.
- Honor `Retry-After` within the deadline.
- Retry only requests whose body/headers replay safely; read-only GET has no business side effects.

**"2 retries" differs from "2 attempts"**: 2 retries means up to 3 total attempts including the initial call.

### Why Is Jitter Needed?

If thousands of clients hit 503 together and all retry after exactly 1 second, they form a synchronized wave. Jitter spreads retry times and dampens spikes. Yet if traffic volume is excessive or the outage is persistent, jitter **is not enough**: you also need retry budgets, rate limiting, circuit breakers, load shedding, and monitoring.

## 10. Deadlines, Timeouts, and Retry Budgets

A request with only a **per-attempt timeout** and no overall cap can drag on for tens of seconds across retries and backoffs.

### Distinguishing Three Limits

| Limit | Question Answered | Illustrative Example |
|---|---|---|
| **Connect timeout** | How long to wait for connection/TLS? | 300 ms |
| **Response/read timeout** | How long may one attempt wait for a response? | 1 second |
| **Overall deadline** | How much total time does the entire operation—initial attempt, retries, backoff, parsing, overhead—have? | 3 seconds |

Numbers are illustrative; real choices depend on SLOs, network paths, latency percentiles, and retry risk.

A retry policy should also include:

- **Maximum attempts**.
- **Maximum total elapsed time**.
- **Retry budget** by request ratio or token bucket, preventing retries from consuming all capacity.
- **Circuit breaker** halting calls when an upstream fails heavily over a short window.
- **Concurrency limits** and backpressure to avoid unbounded queues.
- **Per-operation classification**: catalog GET differs from payment POST.

### Multi-Layer Retries Amplify Load

If the external client retries up to 3 attempts, the gateway retries 3 attempts, and service A retries calls to B 3 attempts, a single logical request can generate up to:

\[
3 \times 3 \times 3 = 27
\]

attempts at the deepest layer in the worst case. This is a theoretical amplification example; actual counts depend on timeouts and conditions. Therefore:

1. Designate a clear **retry owner layer**.
2. Prevent gateway + SDK + services from blindly retrying without awareness of one another.
3. Propagate and respect deadlines across services where supported.
4. Keep attempt/retry telemetry distinct from logical requests and business operations.

### Hedged Requests Are Not Harmless Retries

Sending a duplicate request in parallel if the first is slow (hedging) can cut tail latency for certain **safe GETs**. Yet for `POST /payments`, hedging can execute business logic twice unless strict idempotency is in place. Never enable hedging as a default across all endpoints.

## 11. POST and Idempotency-Key: From Risky Operation to Contracted Retry

A payment API typically uses `POST` to create or process a business request. To let clients retry on flaky networks, the server can implement an **idempotency key**.

```http
POST /payments HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: pay-checkout-123-01

{"orderId":"123","amountMinor":850000,"currency":"VND"}
```

The server publishes the contract: **the same key within the same business scope, with the same valid request, will never create a second payment**.

### Elements an Idempotency Contract Must Lock Down

| Element | Question to Answer |
|---|---|
| **Key scope** | Scoped by which tenant, principal, endpoint/operation, or payment/order? |
| **Length/format** | Do client-generated keys require sufficient entropy, size limits, and character constraints? |
| **Request fingerprint** | How do we detect the same key sent with a different payload? |
| **Repeated result** | Return the old response, current representation, or another status? |
| **In-progress** | If two requests with the same key arrive concurrently, wait, return conflict, or return a temporary status? |
| **Retention/expiry** | How long are keys kept, and what happens after expiration? |
| **Crash/recovery** | What if the server dies after commit but before saving the response? |
| **External providers** | Are idempotency keys passed according to the payment provider's scope and rules? |
| **Authorization** | Another caller must never use a key to read or hijack another user's outcome |
| **Observability** | Track duplicate/mismatch/in-progress metrics without logging secrets or sensitive payloads |

`Idempotency-Key` is widely used, yet **never assume every server, gateway, or endpoint implements the same contract**. Check the specific API documentation for header rules, retention, error codes, in-progress behavior, and replay format.

### Three-Case Example

**First call:**

```http
HTTP/1.1 201 Created
Location: /payments/p-901
Content-Type: application/json

{"id":"p-901","status":"AUTHORIZED"}
```

**Resend same key, same payload:** server returns the contracted outcome—for example preserving `201` and the same `Location`—**without creating a new payment**.

**Resend same key, different payload:** server rejects, e.g., `409 Conflict` with code `IDEMPOTENCY_KEY_REUSED`, instead of treating the new request as another payment. No single HTTP code is mandated across all APIs; document clearly.

### Keys Do Not Enforce Safety by Themselves

If the server reads the header and creates the payment before checking for duplicates, it can still double-charge. You need **atomic, durable key reservation/storage**, plus duplicate handling at the provider, outbox, and reconciliation layers.

## 12. Server-Side Idempotency Must Handle Concurrent Requests

Two requests with the same key can arrive **almost simultaneously** from user double-clicks, SDK retries, or gateway duplicates.

```mermaid
sequenceDiagram
  participant C1 as Request 1
  participant C2 as Request 2
  participant API as Payments API
  participant DB as Idempotency store
  participant P as Payment provider
  C1->>API: POST + key K
  API->>DB: Atomically reserve (scope,K,fingerprint)
  DB-->>API: OWNER, IN_PROGRESS
  C2->>API: POST + same key K
  API->>DB: Reserve same (scope,K)
  DB-->>API: EXISTING IN_PROGRESS
  API-->>C2: Wait / 409 with contract / status link
  API->>P: Charge using stable provider key
  P-->>API: Authorized payment p-901
  API->>DB: Store result / durable business state
  DB-->>API: Complete
  API-->>C1: 201 payment p-901
  Note over C2,API: Retry same key later returns same logical payment
```

### A Minimal Key Table

```sql
CREATE TABLE idempotency_records (
    tenant_id        VARCHAR(80) NOT NULL,
    operation        VARCHAR(80) NOT NULL,
    request_key      VARCHAR(160) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(24) NOT NULL,
    result_http_code INTEGER,
    result_body      TEXT,
    created_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation, request_key)
);
```

This is an **illustrative schema**, not a production-ready drop-in. Result payloads may contain PII, tokens, or payment info, requiring encryption, retention, and access-control policies. Storing the literal response in this table is also optional: you can store a **reference to the business operation** and reconstruct an appropriate response.

### Basic Processing Algorithm

```text
process(request, identity, key):
    authenticateAndAuthorize(identity)
    scope = (trustedTenant(identity), operationName)
    fingerprint = canonicalFingerprint(relevantRequestFields)

    row = atomicReserveIfAbsent(scope, key, fingerprint)

    if row already exists:
        if row.request_hash != fingerprint:
            return 409 IDEMPOTENCY_KEY_REUSED
        if row.state == COMPLETED:
            return documentedResultForSameLogicalOperation(row)
        if row.state == IN_PROGRESS:
            return documentedInProgressBehavior(row)

    result = executeBusinessOperationWithDurableState(key)
    atomicallyPublishOrPersistFinalState(result)
    return result
```

The hard part is not `if (map.containsKey(key))`, but **atomicity, crash recovery, and side-effect boundaries outside the DB**:

- Never use a single-JVM in-memory map when running multiple instances or restarts.
- Use unique constraints/transactions/locks or a reliable distributed deduplication store.
- If the provider charged before the API crashed while saving the outcome, retries must **reconcile** or call the provider with a provider-supported idempotency key.
- You may need a **transactional outbox**, workflow state machine, and reconciler.
- On same key with a different fingerprint, reject rather than silently reusing.
- Once keys expire, the contract must state deduplication limits; never promise eternal dedupe if records get purged.

**Exactly-once at the business-effect level** is a commitment you must define and prove within your integration boundaries; plain HTTP provides no cross-service exactly-once magic.

## 13. PUT, DELETE, and If-Match: Retrying Differs from Conflict Resolution

A PUT setting resource state has idempotent semantics, yet two clients editing concurrently can cause a **lost update**.

```http
GET /orders/123 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"123","shippingAddress":"Old address"}
```

Client sends:

```http
PATCH /orders/123 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"shippingAddress":"New address"}
```

If the server updates to v8 and the response is lost, a client resending the **verbatim request with If-Match v7** may receive `412 Precondition Failed`. Never conclude "the first update failed", because that very first request may have succeeded and advanced the ETag.

### Handling `412` Properly

1. `GET` the current resource and new ETag.
2. Compare state against the client's **intended change**.
3. If the state already reflects the intent, the logical operation can be considered satisfied per contract.
4. If the state differs due to another client's update, display the conflict or merge per business rules.
5. Send a new request with the new `If-Match` only when permitted; **never swap ETags and overwrite blindly**.

`If-Match` requires proper strong validators and **atomic precondition checking paired with the update**. Checking ETag in a controller and updating without a version predicate does not prevent races.

### Distinguishing 409, 412, and 428

- **409 Conflict**: request conflicts with current business state, e.g., cancelling an already-delivered order.
- **412 Precondition Failed**: a header precondition such as `If-Match` evaluated false.
- **428 Precondition Required**: server requires conditional headers, and the client omitted them.

These signal **re-read/resolve conflicts**, not "transient glitch, retry the exact same body" like `503`.

## 14. 202 Accepted: Poll Instead of Re-Creating Operations

A report-export request takes several minutes:

```http
POST /report-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: export-2026-10-tenantA

{"month":"2026-10","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /report-jobs/j-901
Content-Type: application/json
Retry-After: 5

{"id":"j-901","status":"QUEUED"}
```

The client should **monitor**:

```http
GET /report-jobs/j-901 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"j-901","status":"RUNNING"}
```

Do not keep sending `POST /report-jobs` to "check if it's done". That can spawn duplicate jobs. If the initial POST response is lost, recover using the idempotency key, operation-identity query, or a contract-defined status lookup endpoint.

### Polling Needs Backoff Too

GETting job status is safe, yet you should not poll 20 times per second for a multi-minute job. Use `Retry-After`/polling intervals if published, backoff, and deadlines. When `status=FAILED` inside the job resource, `GET` can still return **200** because reading the status succeeded; clients must separate **business state** from HTTP status.

## 15. Cases Where 404/409 Can Be Retried—Never by Default

In eventually consistent systems, a newly created job might not appear immediately on a read replica. An API may specify:

```text
POST /jobs -> 202 Accepted + Location: /jobs/j-901
GET /jobs/j-901 -> transient 404 for a few hundred ms during replication
```

If the **contract explicitly states** that temporary 404s can occur at a newly minted job URL, clients may do bounded polling. That is an **exception per resource and workflow**, never a rule to retry every `404`.

Similarly, certain `409` responses caused by temporary locks or contention may be retried **when the server documents how and when**; a `409` for "delivered order cannot be cancelled" will never succeed by repeating the same request. Application codes like `TEMPORARY_LOCK_CONFLICT` help distinguish this from `ORDER_ALREADY_DELIVERED`, though they do not alter HTTP semantics or authorize retrying unguarded side effects.

### Handle Errors by Contract, Never by Message String

Wrong:

```javascript
if (error.message.includes("try again")) {
  retry();
}
```

Right by design:

```text
if httpStatus in contract.retryableStatuses
   and errorCode in contract.retryableBusinessCodesIfRequired
   and operation is repeatSafe
   and retryBudgetAllows:
       scheduleRetry()
else:
       return actionableResult()
```

Human-readable messages can be edited or localized; clients must rely on status codes, stable business codes, and formal preconditions.

## 16. Error Responses and Problem Details: Telling Clients Why to Stop or Wait

RFC 9457 **Problem Details** provides a standard HTTP error format using `application/problem+json`.

Example `429`:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 15
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Request limit exceeded within the current window.",
  "code": "RATE_LIMITED",
  "traceId": "req-92ac"
}
```

`type`/`title`/`status`/`detail` are Problem Details members; `code` and `traceId` are **API extensions**, not mandatory RFC fields.

### Consistency Requirements

- Actual HTTP status is `429`—never return `200` with body `{"status":429}`.
- `Retry-After` is a protocol-level header; if an extension field also reports wait time, keep the two consistent.
- Stable `code` values like `RATE_LIMITED` or `DEPENDENCY_UNAVAILABLE` let SDKs distinguish scenarios reliably.
- `detail` is for humans, never for driving retry logic.
- Never leak tokens, SQL, stack traces, other tenants' data, or sensitive request payloads inside error responses.
- `retryable: true` (if included as an extension) is only a hint; **it never overrides method/side-effect safety rules**.

### Statuses and Actions Must Be Published in OpenAPI

An API can return distinct response groups per endpoint. For instance, `POST /payments` may return `201`, `202`, `409`, `422`, `429`, and `503`. Yet **listing status codes alone is insufficient**: documentation must specify whether 503 allows retrying the POST, whether an idempotency key is required or optional, retention duration, and how to look up a payment after a lost response.

## 17. Redirects Can Also Repeat Requests: Be Extra Careful with POST

Statuses `301/302/303/307/308` deal with redirection. They **are not transient errors like 503**, and clients may follow redirects automatically.

- `303 See Other` typically directs the client to perform a `GET` at another URI to fetch the result after a POST.
- `307 Temporary Redirect` and `308 Permanent Redirect` require **preserving the method** when following, which replays the body if supported by the client.
- `301` and `302` have historical client behavior that converts POST to GET; never rely on undocumented behavior.

**Security:** never automatically follow redirects to untrusted hosts carrying `Authorization`, cookies, or sensitive bodies. In particular, `307/308` on payment POSTs requires explicit policy on destination hosts, idempotency, and replay. Redirecting a URI grants no extra permissions and changes no side-effect contract.

## 18. Retry Policies Must Be Operation-Specific

A blanket policy like "`retryOn=5xx` across the entire API" is too broad. Build a matrix per operation, method, idempotency guarantee, and failure mode.

### Reference Matrix

| Operation | Method | Safety Proof on Repeat | Candidate Statuses/Network Failures | Do Not Retry Verbatim When |
|---|---|---|---|---|
| Fetch public catalog | GET | Safe/read-only | 429, 502, 503, 504, transient connection errors | 400, 403, 404 (unless special contract) |
| Fetch order by ID | GET | Safe, yet authenticated | 429, 502, 503, 504; bounded timeouts | Unrefreshed 401, 403, standard 404 |
| Replace full config | PUT | Idempotent, full representation | 502, 503, 504 within deadline; 429 per policy | 409 business conflict, 412 stale ETag |
| Delete session | DELETE | Idempotent if properly implemented | Appropriate transient/network errors | 403; do not treat every 404 as success |
| Set notification flag | PATCH | Contract explicitly defines as idempotent | Transient errors only with proper preconditions | 412, invalid payload, relative patches |
| Increment counter | PATCH/POST | **Non-idempotent by default** | No automatic retries without key/dedupe | Timeout with unknown outcome |
| Create order | POST | Idempotency key + durable store | 429/503/504 and lost response **per contract** | Key/payload mismatch, unrecoverable conflict |
| Create payment | POST | Dedupe + provider reconciliation + operation identity | Strictly per payment contract; often prefer lookup | Uncertain whether charged and no key |
| Poll job status | GET | Safe | 429/503; temporary 404 only if contract permits | Job permanently missing/unauthorized |

These statuses are **candidates**, not default retry lists. Some `GET` requests should not retry when queries are expensive or little deadline remains. `PUT/DELETE` must still honor rate limits, concurrency preconditions, and business constraints.

### Tailoring Policy to Resource and SLA

A search API may tolerate 1 retry to smooth UX; a real-time inventory check may prefer failing fast; a payment API may prefer showing "verifying" rather than looping automatically. Policies should be set by **API/business owners**, not left to HTTP library defaults.

## 19. Spring WebClient: Retrying GET Within Scope

Below is a Spring WebFlux / Reactor example for a **side-effect-free catalog GET**. It explicitly treats only selected HTTP statuses as transient errors, caps attempts, and sets an overall deadline.

```java
import java.time.Duration;
import org.springframework.http.HttpStatusCode;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

final class TransientCatalogException extends RuntimeException {
    final int status;

    TransientCatalogException(int status, Throwable cause) {
        super("Temporary catalog HTTP failure: " + status, cause);
        this.status = status;
    }
}

record CatalogView(String version) {}

@Service
public class CatalogClient {
    private final WebClient client;

    public CatalogClient(WebClient.Builder builder) {
        this.client = builder.baseUrl("https://catalog.example.test").build();
    }

    public Mono<CatalogView> fetchPublicCatalog() {
        return client.get()
            .uri("/public/catalog")
            .retrieve()
            .onStatus(
                code -> code.value() == 429
                     || code.value() == 502
                     || code.value() == 503
                     || code.value() == 504,
                response -> response.createException()
                    .map(ex -> new TransientCatalogException(
                        ex.getStatusCode().value(), ex))
            )
            .bodyToMono(CatalogView.class)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(ex -> ex instanceof TransientCatalogException)
            )
            .timeout(Duration.ofSeconds(3));
    }
}
```

### Understanding the Limits of This Example

- `Retry.backoff(2, ...)` allows **at most two retries** in addition to the initial attempt. `timeout(3s)` sets an overall pipeline limit including retries and backoff.
- Only statuses mapped to `TransientCatalogException` are retried. **Network errors are unmapped** here and therefore not retried by default; if added, classify error phases and idempotency carefully.
- `Retry-After` **is not parsed/honored** in this simplified snippet. Production requires wait logic respecting `Retry-After`, deadlines, and upstream rate limits; if the header demands waiting longer than the deadline, stop and surface an appropriate result.
- Circuit breakers, token buckets/retry budgets, telemetry, cancellation, and authorization are omitted for brevity.
- `CatalogView` has only an illustrative `version` field; production needs full DTO schemas and media types.
- Never copy `.retryWhen(...)` onto `POST /payments` without a duplicate-prevention contract.
- Match Spring WebFlux/Reactor dependencies and SDK versions. For `RestClient`/`RestTemplate` or other HTTP clients, apply the **same classification principles** without depending solely on Reactor APIs.

### Why Filters Matter

Wrong:

```java
client.post()
    .uri("/payments")
    .bodyValue(request)
    .retrieve()
    .bodyToMono(PaymentView.class)
    .retryWhen(Retry.backoff(5, Duration.ofMillis(100)));
```

Depending on exceptions, this can retry validation failures, authorization denials, or timeouts after money was collected. This is an **anti-pattern**, not production code.

## 20. Spring Server Layer: Error Contracts and Idempotency-Key

Servers must return unambiguous statuses/headers and preserve consistent semantics. Illustrative controller backed by a service implementing durable idempotency:

```java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/payments")
class PaymentController {

    private final PaymentService service;

    PaymentController(PaymentService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<PaymentView> create(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreatePaymentRequest body,
            AuthenticatedPrincipal principal) {

        PaymentResult result = service.createIdempotently(
            principal, key, body);

        return ResponseEntity
            .status(result.responseStatus())
            .location(URI.create("/payments/" + result.payment().id()))
            .body(result.payment());
    }
}
```

This is a **contract skeleton**, not runnable standalone. `PaymentService`, `PaymentResult`, `PaymentView`, `CreatePaymentRequest`, and `AuthenticatedPrincipal` are application-defined; you must supply authentication/authorization, key/body validation, security, storage/transactions, and exception mapping.

Cases requiring explicit mapping:

- Missing/malformed `Idempotency-Key` → request error status per contract, typically `400`.
- Same key and payload currently in progress → documented status/response, such as temporary `409` or a trackable status resource.
- Same key with different payload → reject, e.g., `409` with code `IDEMPOTENCY_KEY_REUSED`.
- Payment created successfully → `201 Created` with accurate `Location`.
- Provider temporarily unavailable → `503` may fit depending on architecture, without losing the in-flight operation reference.
- Response lost, client retries same key → return stored result or status of the same logical payment per contract without creating a new payment.

**Never let the controller invoke the provider directly before service-level checking/deduplication.** Avoid races and support crash recovery.

## 21. Retry-After and Backoff in Spring: Need a Unified Policy

A production Spring client typically separates two responsibilities:

1. **HTTP adapter**: maps status codes, headers, and transport exceptions into structured outcome/error types.
2. **Retry policy**: decides whether to retry based on operation metadata, idempotency guarantees, `Retry-After`, deadlines, and budgets.

Pseudocode:

```text
attempt = 0
deadline = now + overallTimeout
while true:
    if deadlinePassed() or circuitOpen() or not budgetAvailable():
        return failureOrUnknownOutcome()
    result = sendRequestWithRemainingDeadline()

    if result.success:
        return result

    decision = policy.classify(
        method, operation, idempotencyContract,
        result.httpStatus, result.businessCode, result.transportPhase)

    if not decision.retryable or attempt >= maxRetries:
        return result

    wait = computeBackoffWithJitter(attempt)
    wait = combineWithValidRetryAfter(wait, result.retryAfter)

    if now + wait >= deadline:
        return resultOrUnknownOutcome()
    sleep(wait)
    attempt += 1
```

This is **algorithm pseudocode**, not a thread-blocking implementation suited to every runtime; reactive or async runtimes require timers/schedulers rather than blocking event loops with `Thread.sleep`.

If the server sends `Retry-After: 30` while the client has a 3-second deadline, **do not wait endlessly**. Return a controlled error outcome, provide tracking if appropriate, or let the user retry later.

## 22. How Should OpenAPI Document Retry Contracts?

Standard OpenAPI describes HTTP operations, status codes, and headers. Details on "under what conditions retries are allowed" typically live in **`description`, API-defined extensions, profiles, or accompanying guides**, because no universal standard OpenAPI field automatically expresses complete retry policies.

Condensed OpenAPI 3.1 excerpt:

```yaml
openapi: 3.1.0
info:
  title: Payments API
  version: 1.0.0
paths:
  /payments:
    post:
      summary: Create payment
      description: >
        Idempotency-Key is required. Resending the same key and request
        within the retention window does not create a second payment.
        On lost response, reuse the same key or look up payment status.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 160
          description: Deduplication key scoped by tenant and operation.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreatePaymentRequest"
      responses:
        "201":
          description: Payment created or duplicate handled per contract
          headers:
            Location:
              schema: { type: string }
              description: URI of the payment
        "409":
          description: Key/payload conflict or request currently in progress
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "429":
          description: Rate limit exceeded
          headers:
            Retry-After:
              schema: { type: string }
              description: HTTP delay-seconds or HTTP-date
        "503":
          description: Service temporarily unavailable
          headers:
            Retry-After:
              schema: { type: string }
              description: Suggested wait time if provided
```

This excerpt is **incomplete**, omitting `components` schemas, `securitySchemes`, `401/403/422`, and other responses; complete them per your real contract.

### What Documentation Must Clarify

- Which operations are **safe/idempotent** and which require an idempotency key.
- Which statuses/codes are retryable, and **under what conditions**.
- Whether the request body/key must be resent verbatim.
- Key retention duration, scope, and in-progress handling.
- Whether clients should **poll a resource** or repeat POST after a lost response.
- Rules for `Retry-After`, deadlines, and rate limits.
- Non-retryable codes such as validation/permission/conflict errors.
- Lookup/reconciliation paths when outcomes are undetermined.

Merely writing "Please retry later" in `detail` does not constitute an actionable retry contract.

## 23. Observing Retries Without Distorting SLIs

A retry that eventually succeeds after a 503 can hide user-facing errors while still adding load and system cost. Track **logical operations** and **individual attempts** separately.

| Metric/Trace | What Question Does It Answer? |
|---|---|
| `http_client_attempts_total{route,status}` | How many actual HTTP attempts were sent? |
| `retry_attempts_total{operation,reason}` | Were retries driven by status codes, timeouts, or network errors? |
| `retry_exhausted_total{operation}` | How often were budgets or deadlines exhausted? |
| `retry_delay_seconds` | How long are waits between attempts? |
| `retry_after_observed_total` | How often and how long does the server request waiting? |
| `idempotency_deduplicated_total` | How many duplicates were properly caught? |
| `idempotency_mismatch_total` | How many keys were reused with altered payloads? |
| `ambiguous_outcome_total` | How many operations ended uncertain after network timeouts? |
| `downstream_requests_per_operation` | Is multi-tier retry amplification occurring? |
| `business_effects_total` | Were any payments/orders executed multiple times? |

Never put keys, raw URLs containing user IDs, tokens, emails, or payloads into metric labels; cardinality and security risks are severe. Use correlation IDs inside access-restricted traces/logs with rules preventing exposure of sensitive contents.

### Separate HTTP-Level and Business-Level Success Rates

- An HTTP GET succeeds after one retry: the client sees success, yet upstream experienced an error worth tracking.
- A payment response is lost after the provider charges successfully: the business effect succeeded, yet the **HTTP attempt suffered a transport error**.
- A job receives `202` and later ends `FAILED`: job submission succeeded, yet the business workflow failed.

Never collapse statuses, attempt metrics, business states, and traces into a single `success=true/false` flag.

## 24. Security: Retries Must Never Leak Data or Bypass Authorization

Core principles:

1. **Never log idempotency keys alongside sensitive responses in public logs**; keys must have sufficient entropy and proper scope.
2. **Never treat a key as an access token**. When retrieving results by key/operation, always authenticate and authorize.
3. **Never retry credentials indefinitely** on `401`. Token refreshes must be bounded; `403` means forbidden, not a transient glitch cured by spamming requests.
4. **Never auto-follow redirects to untrusted hosts** carrying `Authorization` or payment bodies.
5. **Never treat `retryable:true` in error payloads as authorization**; clients must still obey method/idempotency and security policies.
6. **Never write raw PII bodies** into uncontrolled hash inputs; fingerprints need scoping, canonicalization, and data protection.
7. **Prevent replay/abuse of expensive operations** when attackers mint fresh keys; pair with rate limiting/quotas.
8. **Verify permissions on every retry**; do not assume a second call is authorized merely because the first was accepted.
9. **Enforce key expiration and retention policies**; never let eternal keys leak historical outcomes after account ownership changes.

In multi-tenant APIs, partition idempotency tables logically by **tenant/principal/operation**, ensuring Tenant B sending the same key string can never retrieve Tenant A's response.

## 25. Layered Retry Testing: A Minimum Matrix

| Scenario | Request | Expectation |
|---|---|---|
| GET sees 503 then 200 | `GET /catalog` | Client retries within budget, returns valid body |
| GET sees 400 | `GET /catalog?size=bad` | No retry |
| GET sees 429 + Retry-After | `GET /catalog` | Honors wait/deadline, avoids storm |
| GET always 503 | `GET /catalog` | Stops after max retries or deadline |
| Config-setting PUT loses response | `PUT /configs/c1` | Target state accurate, no incremental accumulation |
| DELETE returns 204 then 404 | `DELETE /sessions/s1` | Causes no new business effect |
| Increment PATCH times out | `PATCH /counters/c1` | No automatic retry without idempotency |
| PATCH with stale If-Match | `PATCH /orders/123` | `412`, never swaps ETag and overwrites |
| Payment POST loses response **after commit** | `POST /payments` same key | Never creates second payment/charge |
| Two concurrent POSTs same key | `POST /payments` | Only one logical payment created |
| Two POSTs same key, different payload | `POST /payments` | Rejected; no extra charge |
| Payment POST missing key | `POST /payments` | Contract error if key required |
| Payment POST provider timeout | `POST /payments` | Query/reconcile; never auto-recharge |
| Job-creating POST returns 202 | `POST /jobs` | Client polls GET status; stops repeating POST |
| Network timeout in unknown phase | Non-idempotent POST | Returns unknown state or looks up; no blind retry |
| 401 after token expires | Authenticated GET | Bounded refresh, no infinite loop |
| Gateway and SDK retry concurrently | Multi-layer | Total attempts remain within designed budget |
| Tenant A/B reuse same key string | Payment POST | Never leaks or hijacks other tenant's outcome |

### Fault-Injection Techniques

Use stub servers, HTTP mocks, or test proxies to simulate:

1. Origin **processes and commits successfully, then drops the connection before responding**.
2. Origin returns `503` a set number of times before returning `200`.
3. Origin returns `429 Retry-After: 2`.
4. Connection resets before vs. after writing the request body.
5. Two requests with the same key arriving simultaneously.
6. Dependency succeeds, yet the service crashes before updating the idempotency store.

**The most important test case for payment POSTs is "response lost after side effect"**, not merely "server returns 503 before processing", because that is where double charges happen.

### MockWebServer/WireMock and Spring

- Use stubs to assert **the exact number of HTTP attempts sent** and the exact headers/bodies resent.
- Use database/integration tests to assert **business effect counts** inside repositories and provider test doubles.
- Test both delay-seconds and HTTP-date `Retry-After`, plus deadlines shorter than wait hints.
- Test backoff with controllable schedulers/clocks so tests do not depend on wall-clock sleeps.
- Never assert only `HTTP 200` at the end: assert attempt counts, payment counts, and state when budgets exhaust.

## 26. Case Study: Checkout Across Order API, Payment API, and Provider

### Context

A retail app runs this flow:

```mermaid
flowchart LR
  M[Mobile Checkout] --> O[Orders API]
  O --> P[Payments API]
  P --> X[Payment provider]
  O --> DB[(Orders DB)]
  P --> ID[(Idempotency store)]
```

The user taps "Pay". Mobile sends `POST /payments` with `Idempotency-Key`. Payments API calls the provider, the provider captures funds, and then the connection to mobile drops.

### Flawed Design

The client sets `retryOn=all(5xx, timeout)`, omits keys or mints a new key on every retry. The payment service also blindly retries the provider with fresh requests. One checkout can trigger multiple charges; service metrics show high attempt counts with no way to link them to one logical operation.

### Better Design

1. **Client generates one stable key per logical checkout attempt**, keeping key and body identical across retries of that operation.
2. **Server atomically validates key and fingerprint** within the tenant/principal/operation scope.
3. **Payment provider receives a provider-compatible idempotency identifier** or has durable reconciliation support.
4. **Server persists the business operation/payment ID**, in-progress state, and final outcome; reconciles on ambiguous responses.
5. **Client prefers GETting known payment/checkout status** after a timeout rather than creating a new payment.
6. Automatic retries run only when proven safe, enforcing budgets, backoff, and `Retry-After`.
7. While outcome is unknown, UI shows "Verifying transaction" instead of "Payment failed, try paying again now".
8. Telemetry attaches a safe logical operation ID, separating attempts from business effects.

### A Timeline Worth Testing

| Time | Event | What Client Should Infer |
|---|---|---|
| T0 | POST payment + key K | One logical operation K exists |
| T1 | Provider charge succeeds | Client does not know yet |
| T2 | API response dropped | **Outcome undetermined** |
| T3 | Client GETs payment status or POSTs same key per contract | No new charge created |
| T4 | API/reconciliation returns payment `p-901` | Display real outcome |
| T5 | User taps checkout again with a different request | New operation requiring its own policy and key |

**Acceptance criteria:** across all fault injections and valid retries, no more than one business payment effect occurs per logical operation within the guaranteed scope; uncertain cases are flagged for reconciliation rather than misreported as confirmed failures.

## 27. Practice Exercises: Classifying Errors and Writing Retry Policies

### Exercise A — Choosing Retry Decisions

Evaluate these 12 scenarios. For each, specify **retry immediately / retry after backoff / fix request / look up outcome / stop**, justifying by method and contract:

1. `GET /products` gets `503 Retry-After: 2`.
2. `GET /orders/123` returns `404`.
3. `GET /jobs/j-9` returns `404` right after `202`, where contract allows 2-second read-replica lag.
4. `POST /payments` times out after sending body, **with no** idempotency key.
5. `POST /payments` times out with a key and verified durable dedupe contract.
6. `POST /orders` returns `422 VALIDATION_FAILED`.
7. `PATCH /counters/1` uses `increment=1` and receives `504`.
8. `PATCH /users/42` sends `If-Match v3`, server returns `412`.
9. `PUT /configs/c1` sets full state, encounters `502`.
10. `DELETE /sessions/s1` returns 204 first, 404 on repeated request.
11. `GET /public/catalog` returns `429 Retry-After: 60` while client deadline has 3 seconds left.
12. `POST /jobs` returns `202 Accepted` with `Location`.

**Hints:** (1) retry after 2 seconds if deadline/budget allows; (2) do not retry by default; (3) bounded polling per contract; (4) look up/reconcile, never blind retry; (5) retry same key/body per contract, or query status; (6) fix request; (7) do not auto-resend; (8) GET fresh state, do not overwrite; (9) retry within budget; (10) handle per idempotent effect and contract; (11) stop/take alternate action without violating server hint; (12) poll GET job.

### Exercise B — Designing a Retry Contract

Design a contract for `POST /shipments/{id}/return-requests`:

- Is `Idempotency-Key` required? What scope and retention?
- What is returned for same key/payload, same key/different payload, and in-progress?
- Success response: `201` or `202`, and what does `Location` point to?
- What should the client do if POST times out **after the server created the return request**?
- Which `429/503/504` responses are retryable, and when should the client poll?
- How do you prevent creating two return requests or duplicating emails/warehouse events?
- Write an OpenAPI description and at least 5 test cases.

### Exercise C — Testing a Spring Client

For `GET /public/catalog`:

1. Stub server returns 503 twice, then 200; client must succeed within allowed retries.
2. Stub returns 400; client does not retry.
3. Stub returns 429 with `Retry-After` exceeding deadline; client does not hang indefinitely.
4. Stub returns 503 continuously; client stops at budget and surfaces an actionable error.
5. Verify metrics for attempt counts and retry reasons without logging raw URLs or credentials.

### Exercise D — Post-Commit Fault Injection

Write an integration test for `POST /payments`: a test double service/provider executes the charge and then intentionally drops the HTTP response. The client resends the same `Idempotency-Key`. **Mandatory assertions:** total logical charges equal one; payment resource/operation IDs are not duplicated; outcome is retrieved/returned per contract; and Tenant B cannot access Tenant A's response by colliding keys.

## 28. Anti-Patterns to Recognize

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Applying `retryOn=all 5xx` to all methods | POST can trigger side effects twice | Policy per method + contract |
| Assuming timeout means unexecuted | Double charges/orders when response is lost | Reconciliation or durable deduplication |
| Generating a new key per retry | Defeats idempotency | Preserve one key per logical operation |
| Using an in-memory map as production idempotency store | Dedupe lost on restart/across replicas | Durable store with unique constraints |
| Non-atomic `if (!exists(key)) then charge` | Two concurrent requests both charge | Reserve atomically; handle in-progress |
| Executing same key with different payload | Corrupted/ambiguous logical operation | Fingerprint and reject mismatches |
| Treating `412` as a transient error | Overwrites another user's update | GET fresh ETag; resolve conflict |
| Retrying `422` validation errors repeatedly | Same failure, wasted load | Fix request |
| Immediately retrying in bursts on 429/503 | Retry cascade prolonging outage | `Retry-After`, backoff, jitter, budget |
| Client + gateway + service all retrying | Multiplies downstream load | Designate ownership and cap total attempts |
| No overall deadline | Users wait excessively long | Deadlines, max attempts, circuit breakers |
| Retrying POST with non-replayable body stream | Second body is empty/corrupted | Replayable bodies and clear contracts |
| Retrying after 202 by creating a new job | Duplicate jobs/processes | Poll GET job resource |
| Letting keys access other users' outcomes | Cross-tenant data leak | Scope tenant/principal and authorize every request |
| Parsing exception messages to decide retries | Changing wording breaks clients | Status + stable error code + contract |
| Using `retryable:true` to skip idempotency | Still duplicates side effects | Method/contract safety remains mandatory |
| Omitting attempt counts when final call returns 200 | Masks upstream flakiness and cost | Track attempt and business-effect metrics |
| Circuit breaker with no recovery | Permanent denial of service | Half-open/probe states and recovery policy |

## 29. Pre-Release Verification Checklist

- [ ] Every operation has classified safe/idempotent semantics and business side effects.
- [ ] No global exception/status retry applies indiscriminately to all POST/PATCH calls.
- [ ] Retry table explicitly maps statuses, network phases, stable error codes, and next actions.
- [ ] GET/HEAD/PUT/DELETE follow HTTP semantics; PUT does not accumulate increments; DELETE causes no duplicate fees.
- [ ] Non-idempotent POST/PATCH calls are retried only with a deduplication contract and verified execution bounds.
- [ ] `Idempotency-Key` is scoped by principal/tenant/operation with explicit fingerprinting and retention.
- [ ] Deduplication is durable, atomic, and resilient to concurrent requests and crashes.
- [ ] Side effects outside DB/providers use deduplication or reconciliation; no empty "exactly-once" claims.
- [ ] `If-Match`/`412` is handled as concurrent-update conflict resolution, never blindly retried.
- [ ] `202` returns a tracking resource and clients poll GET rather than repeating creation commands.
- [ ] `429/503` and `Retry-After` support both delay-seconds and HTTP-date.
- [ ] Backoff includes jitter, max attempts, overall deadline, and retry budget.
- [ ] Retries across client/gateway/service mesh do not amplify load uncontrollably.
- [ ] `401/403/404/409/422/428` have explicit actions; not all 4xx are treated identically.
- [ ] Post-send timeouts are classified as **potentially undetermined outcomes**.
- [ ] Error responses carry real HTTP statuses and stable application codes—never 200 for all errors.
- [ ] OpenAPI documents idempotency keys, statuses, headers, bodies, retry/polling rules, and retention.
- [ ] Tests inject faults **after commit before response**, concurrent duplicates, and key mismatches.
- [ ] Tests assert business effects, not merely final HTTP status or client call counts.
- [ ] Observability safely tracks attempts, retries, exhaustion, latency, idempotency hits, and errors per resource/tenant.
- [ ] Security prevents keys, credentials, sensitive payloads, or cross-tenant responses from leaking via logs or storage.

## 30. Conclusion

**Retries must never be decided solely from an HTTP status code.** A read-only `GET` receiving `503` can normally retry with backoff, whereas `POST /payments` receiving `504` may already have collected funds before losing the response. Clients must classify **error transience**, **HTTP method**, **operation semantics**, **idempotency contract**, **body replayability**, and **deadline/budget** together.

**`PUT` and `DELETE` carry idempotent semantics; `POST` and `PATCH` must be explicitly designed if safe retries are desired.** `Idempotency-Key` begins the contract rather than guaranteeing safety automatically: implementations must perform atomic deduplication, durably persist state, and reconcile side effects. `If-Match` guards against lost updates, yet a `412` on retry can mean the initial call succeeded, requiring state inspection.

A reliable REST API does not attempt to retry every error. It knows **when repeating is safe, when to wait, when to fix the request, and when an unknown outcome demands reconciliation**. That is the foundation of Java/Spring integrations that behave reliably over real networks and distributed systems.
