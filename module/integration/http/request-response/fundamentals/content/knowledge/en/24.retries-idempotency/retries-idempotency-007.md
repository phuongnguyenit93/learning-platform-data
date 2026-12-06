# Retrying After a Timeout with an Uncertain Processing Outcome

## Lesson Objectives

After completing this lesson, you can:

1. Explain why **a timeout is an observation on the client side**, not proof that the server did not execute the request.
2. Identify the **unknown/ambiguous outcome** window when a request may have reached the server while the HTTP response failed to reach the client.
3. Distinguish **connect timeout**, mid-body send timeout, **read/response timeout**, overall deadline, and `504 Gateway Timeout` by where they occur and how certain business effects are.
4. Decide whether to **resend, query status, reconcile, or stop** based on HTTP method, idempotency capability, API contract, and processing evidence.
5. Design `POST` operations with **idempotency keys**, durable business identifiers, result storage, and duplicate verification.
6. Understand the boundaries of `GET`, `PUT`, `DELETE`, `POST`, `PATCH`, `If-Match`, and `If-None-Match` when retrying after a lost response.
7. Build retry policies with **max attempts, backoff, jitter, `Retry-After`, and deadlines**, and test post-commit failures via fault injection.
8. Read request–response flows, Java `HttpClient` examples, and `curl` commands to investigate an operation at risk of executing twice.

This lesson belongs to the **Retries and Idempotency** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module explores the entire HTTP request–response lifecycle across URLs, methods, status codes, headers, bodies, protocol versions, and connections, alongside caching, redirects, content negotiation, and transport failures. In this lesson, the core question is: **"After waiting too long for a response, does the client know what the server actually did?"**

> **Core conclusion:** If the request may have been sent and processed, **a timeout neither confirms success nor confirms failure**. For operations with side effects like order creation or payment, never resend blindly; rely on trustworthy idempotency guarantees or status-lookup/reconciliation mechanisms.

---

## 1. One Request, Two Different Perspectives

Suppose a user clicks the "Place Order" button strictly once. The application sends:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-42","quantity":1}
```

The server creates order `#101`, commits the transaction successfully, and prepares to return:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

However, the response is lost between server and client:

```mermaid
sequenceDiagram
    participant U as User
    participant C as HTTP Client
    participant G as Gateway
    participant S as Orders API
    participant D as Database
    U->>C: Places one order
    C->>G: POST /orders
    G->>S: Forward POST
    S->>D: INSERT order 101
    D-->>S: COMMIT succeeded
    S-->>G: 201 Created, order 101
    G-xC: Response lost
    Note over C: Read timeout
    Note over S: Order 101 already exists
```

Both statements below are true:

- **Client:** "I did not receive an answer within the allotted time."
- **Server:** "I finished processing the request and recorded the order."

The false statement is: **"The client timed out, so the order was not created."**

### The Problem Goes Beyond a Network Glitch

If the client resends the initial `POST` on its own, the server may create order `#102`. At that moment, a benign connection-level transport fault turns into a severe business error: **one purchase intent creates two orders**.

Conversely, if the server genuinely never received the request and the client neither retries nor recovers, the user gets stuck. A reliable system must address **both sides**: avoiding duplicate effects while still obtaining the final outcome.

## 2. Separating Four Distinct Concepts

| Concept | Question it answers | What it does **not** state |
| --- | --- | --- |
| **Timeout** | A phase or entire operation exceeded its wait limit | Does not confirm whether the server committed |
| **HTTP error status** | An HTTP actor reports status for the request | Does not always reflect every side effect that happened |
| **Idempotency** | Does resending the same operation multiply intended effects? | Does not mean the handler ran strictly once |
| **Reconciliation** | Can the final business outcome be verified from a trusted source? | Provides no guarantees without durable IDs/state sources |

A client receiving `201` knows the server claims to have created the resource. Yet if the client receives no response, it needs **additional evidence** to distinguish three states:

```text
A. No business operation has been applied yet.
B. The operation is currently running; final outcome is uncertain.
C. The operation completed, yet the response did not reach the client.
```

**Never collapse A, B, and C into a single `false` or `failed` outcome.**

## 3. Where Do Timeouts Occur Along the HTTP Path?

A request typically traverses several stages:

```text
Client
  |
  +-- DNS lookup / proxy selection
  +-- TCP connection setup, plus TLS if using HTTPS
  +-- Sending request line, headers, body
  +-- Waiting for gateway/origin processing
  +-- Receiving response headers
  +-- Reading response body
  |
Application reads and processes result
```

Depending on the library, the following timeouts may be configured individually or combined:

| Wait type | Client observation | Can you conclude the server did not process? |
| --- | --- | --- |
| **DNS timeout** | Could not resolve address in time | If certain this attempt never sent, not applied via that path; still check prior attempts |
| **Connect timeout** | Could not establish connection in time | Usually no HTTP request sent **on that new connection**, yet check silent retries/prior attempts |
| **TLS handshake timeout** | Security handshake did not finish | Do not assume HTTP request was sent; inspect library, proxy, and silent retries |
| **Write/send timeout** | Could not finish sending request in time | **Uncertain**: part or all of the request may have reached server/gateway |
| **Read/response timeout** | Did not receive response/next bytes in time | **Uncertain**: server may have committed |
| **Overall deadline** | Entire operation exceeded time budget | **Uncertain**: client-side deadline does not roll back the server |
| **Gateway timeout `504`** | Gateway did not get upstream response in time | **Uncertain**: upstream may have finished |
| **Application processing timeout** | Server aborted processing past its own limit | Depends on stop point and transaction; may have rolled back or committed |

**An exception name is not strong enough proof of processing timing.** An HTTP client, proxy, or load balancer can buffer bodies, open separate upstream connections, and retry internally under certain conditions.

### A Successful TCP Connection Still Does Not Mean Commit

- Opening a connection confirms only transport path setup.
- Request bytes written by the OS do not prove the application received them.
- TCP ACK confirms transport delivery, **not database commit**.
- A `100 Continue` response is merely an interim signal to keep sending request content, **not the operation's final outcome**.
- Only a complete HTTP final status matching the schema can be interpreted per the business contract.

## 4. Three Failure Points Requiring Different Reasoning

### Case A — Certain the Request Was Not Sent

```text
POST /orders
  -> failed to open connection
  -> library confirms no HTTP request was transmitted
```

If there is **reliable evidence** the request was not applied, resending carries lower duplicate risk. Still, never rely solely on the phrase "connect timeout" if the SDK already ran an earlier attempt, a proxy retried silently, or the request traveled another route.

### Case B — Connection Drops Mid-Request Transmission

```text
POST /uploads
  -> some body bytes already sent
  -> connection reset
```

Possibilities:

- Gateway received only part of the body.
- Gateway buffered the full body and forwarded it.
- Server created a temporary record/file.
- Server executed a business effect before finishing reading the body.
- Client does not know precisely how much the system received.

For large uploads, an **upload ID**, checksums, a resume protocol, or querying received offsets may be necessary instead of simply resending everything.

### Case C — Server Committed, Response Never Reached Client

```text
POST /payments
  -> server calls payment provider
  -> provider records payment
  -> server saves result
  -> response is lost
  -> client observes read timeout
```

This is the classic **unknown outcome** scenario. Resending an unprotected `POST` can trigger a second transaction.

```mermaid
flowchart TD
    A[Client hits timeout] --> B{Evidence prior attempt was not applied?}
    B -- Yes --> C[Consider resending if transient error and request replayable]
    B -- No --> D{Safe to repeat by method and contract?}
    D -- Yes --> E[Consider bounded retry]
    D -- No --> F{Server-side idempotency or operation reference exists?}
    F -- Yes --> G[Preserve same key, query or retry per contract]
    F -- No --> H[Report uncertain outcome, reconcile before creating new operation]
    C --> I[Bound by deadline, backoff, and attempt limit]
    E --> I
    G --> I
```

**This diagram is an evaluation guide**, not an automatic rule for every method or exception. Timeouts themselves can originate across multiple layers.

## 5. Gateway Errors: `502` and `504` Do Not Prove Upstream Failed

A gateway/reverse proxy accepts a request and calls upstream. The client may see:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Gateway Timeout","status":504}
```

What `504` states is that **the gateway did not receive a timely response from upstream** in its gateway role. It **does not assert that upstream did not execute the business effect**.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Payment API
    participant P as Provider
    C->>G: POST /payments, reference TX-1001
    G->>S: Forward POST
    S->>P: Charge with reference TX-1001
    P-->>S: Payment succeeded
    S->>S: Save result
    Note over G: Upstream wait timed out
    G-->>C: 504 Gateway Timeout
    S-->>G: Response arrived too late
```

Similarly, `502 Bad Gateway` indicates the gateway received an invalid response while talking to upstream—**it does not guarantee upstream did not commit**.

### Distinguishing `408`, `504`, `429`, and `503`

| Status | Who/which component typically reports it? | Core meaning | Retry when processing outcome is uncertain |
| --- | --- | --- | --- |
| `408 Request Timeout` | Server waited too long for complete request | Did not receive full request within wait window | May retry, yet inspect method, attempts, and effects |
| `504 Gateway Timeout` | Gateway/proxy | Upstream failed to respond in time | For unprotected POST: query/reconcile |
| `502 Bad Gateway` | Gateway/proxy | Upstream returned invalid response | Do not assume upstream did not write data |
| `429 Too Many Requests` | Rate-limiting service | Client exceeded limit | Wait, honor `Retry-After` if present; do not retry aggressively |
| `503 Service Unavailable` | Server/gateway | Temporarily unavailable due to overload/maintenance | Backoff; `Retry-After` if present; check repetition safety |
| `500 Internal Server Error` | Server | Unexpected error | Do not assume transient; can occur after side effects |

A status code is a **classification signal**, not permission to retry any request. For payments, **`500` or `504` can still appear after funds have been debited**.

## 6. Idempotency Bounds the Effect of Retries

Under HTTP, a method is idempotent when **multiple identical requests have the same intended server effect as a single request**. It does not require identical HTTP responses.

| Method | Safe? | Idempotent per HTTP semantics? | Post-timeout retry evaluation |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Usually eligible for bounded retry on transient errors |
| `HEAD` | Yes | Yes | Similar to GET |
| `OPTIONS` | Yes | Yes | Can retry if needed |
| `TRACE` | Yes by HTTP semantics | Yes | Rarely used; may be disabled for security |
| `PUT` | No | Yes | Retry same target state when endpoint obeys semantics; check preconditions |
| `DELETE` | No | Yes | Can retry same target; later status may differ |
| `POST` | No | **Not by default** | Needs business guarantees or proof not applied |
| `PATCH` | No | **Not by default** | Depends on patch instructions/contract |

### Why Is `GET` Usually Easier to Retry Than `POST`?

`GET /lessons/42` semantically retrieves information safely. If a response is lost, resending typically causes no additional **client-requested write effects**. The server can still log or record metrics, which are not the request's primary intended effect.

Conversely, `POST /orders` can mean **create another order every time**. Identical JSON does not make it idempotent on its own.

### `PUT` and `DELETE` May Return Different Statuses on Retry

```text
PUT /profiles/42, body {"displayName":"Lan"}
Attempt 1: 201 Created; response lost
Attempt 2: 204 No Content
Target state: one profile with displayName="Lan"

DELETE /documents/42
Attempt 1: 204 No Content; response lost
Attempt 2: 404 Not Found
Target state: document no longer exists
```

**Different status codes do not negate idempotency.** Still, `404` after DELETE must not automatically be treated as proof the first deletion succeeded: the URI might be wrong, another actor might have deleted it, or the server might apply a different policy.

## 7. Conditional Requests: `412` After a Timeout Can Be a Trace of Earlier Success

Suppose the client reads a profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan"}
```

Client sends a conditional update:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
If-Match: "profile-v7"
Content-Type: application/json

{"displayName":"Minh"}
```

The server updates successfully, changing the ETag to `"profile-v8"`, yet the `204` response is lost. An unchanged retry carrying `If-Match: "profile-v7"` may receive:

```http
HTTP/1.1 412 Precondition Failed
```

Two key possibilities exist:

1. **The first attempt succeeded**, changing the ETag so the old condition no longer matches.
2. **Another actor** modified the profile in the meantime, changing the ETag.

`412` **confirms neither case on its own**. Rather, the client must **`GET` the representation and ETag again**, compare with desired state, and handle concurrency if needed.

### `If-Match` Is Not an `Idempotency-Key`

- `If-Match`: protects a **resource version precondition** prior to modification.
- `Idempotency-Key`: per application contract, identifies **one logical intent** across multiple attempts.

An `If-Match` condition helps prevent *lost updates*, yet does not replace mechanisms identifying the same payment transaction.

### Conditional Creation with `If-None-Match: *`

```http
PUT /documents/client-doc-1001 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"Report"}
```

If creation succeeded on the first call and the response was lost, retrying the same request may get `412` because the resource now exists. The client must inspect **the exact URI, scope, and target data**, rather than unconditionally inventing a new URI.

## 8. `POST` After Timeout: Why the Same Body Is Not Enough for Safety

Two requests:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

could be:

- **One intent A retried** because the first response was lost.
- **Two independent intents A and B**: the user genuinely wants two identical orders.

The server cannot infer two requests share one intent from the body alone. Hence, an **operation identity** is required.

### An Idempotency Key Represents One Intent

```text
Intent A:
  Attempt 1 -> key K1, payload P
  Retry     -> key K1, payload P

Intent B:
  Attempt 1 -> key K2, payload P (may still share identical body)
```

If the API supports keys:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

After a timeout, the client can resend **the same key** and payload if the contract allows.

**However:** The `Idempotency-Key` header does not work automatically on every server. **Server-side deduplication** with proper scope, fingerprint, TTL, state, and result storage is required.

### Some Contracts May Use Other Business Identifiers

Instead of a dedicated idempotency key header, an API might require:

- A unique client-generated `clientOrderId`.
- A queryable payment `transactionRef`.
- A durable `operationId`.
- A client-chosen resource URI with `PUT`.
- A job ID returned by an asynchronous endpoint.

What matters is not the header or field name, but **the server committing to use that identifier to detect/reconcile the operation**.

## 9. What Must the Server Store for Post-Timeout Retries to Work?

A useful idempotency record may contain:

| Datum | Example | Role |
| --- | --- | --- |
| **Scope** | Tenant A + `POST /orders` | Isolates requests across users/endpoints |
| **Key** | `op-9ac71b` | Identifies one intent |
| **Fingerprint** | Semantic/payload request digest | Detects old key reused with different content |
| **Processing state** | `IN_PROGRESS`, `COMPLETED`, `UNKNOWN` | Distinguishes running, finished, needs reconciliation |
| **Business reference** | `orderId=101` | Looks up actual effect |
| **Stored result** | `201`, `Location`, body, or domain result | Returns outcome after initial response loss |
| **TTL** | E.g., 24 hours after completion | Bounds duplicate detection window |
| **Recovery metadata** | Lease, attempt ID, transaction state | Recovers crashes and handles concurrency |

### Retrying with an Existing Key

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant I as Idempotency Store
    participant D as Database
    C->>S: POST /orders + K + P
    S->>I: Claim K, fingerprint P
    I-->>S: IN_PROGRESS
    S->>D: Create order 101
    D-->>S: COMMIT
    S->>I: COMPLETED, result order 101
    S--xC: Response lost
    C->>S: Retry POST + same K + P
    S->>I: Find K and compare fingerprint
    I-->>S: Match, COMPLETED, result 101
    S-->>C: Return result per contract, do not create order 102
```

### Fingerprinting Is a Crucial Guard

If a client resends key `K` while changing quantity from `1` to `2`, that is **not the same operation**. The server should reject it per error contract—such as `422` or `409` depending on the API—rather than silently returning the old result or creating another order under the same key.

### Scope Prevents Data Leakage

Keys must be evaluated within an appropriate scope: tenant/account, method, endpoint, or operation type. One user must never use a guessed key from another user to fetch their transaction results. **Authentication and authorization must still run on retries**, even when the key is already stored.

## 10. Duplicate Arrives While the Earlier Operation Is Still Running

A client timeout can occur while the server is still processing the first request. Consequently, a retry may **run alongside the first attempt**, rather than arriving after completion.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant I as Idempotency Store
    C->>S: POST K P, attempt 1
    S->>I: Claim K = IN_PROGRESS
    I-->>S: Succeeded
    Note over C: Timed out waiting for response
    C->>S: Retry POST K P
    S->>I: Find K, fingerprint matches
    I-->>S: IN_PROGRESS
    S-->>C: 409/202/wait per contract
    Note over S: Do not execute second time
    S->>I: COMPLETED, result 101
    C->>S: Query status per contract
    S-->>C: result 101
```

An API may:

- Return `409 Conflict` with a dedicated code **`OPERATION_IN_PROGRESS`**.
- Return `202 Accepted` if genuinely backed by an asynchronous workflow.
- Wait within a bounded window and return the first result.
- Expose `GET /operations/{id}` for clients to poll status.

**There is no mandatory single status across all APIs when a key is in progress.** Distinguish `409` for an active operation from `409` for normal business conflicts.

### Atomic Claim Protects Against Race Conditions

Flawed design:

```text
if key does not exist:
    create order
    save key
```

Two concurrent requests can both observe the key missing and create two orders. The system needs **atomic key claiming**, unique constraints/transactions, and a state machine preventing parallel execution.

Avoid storing keys solely in a single instance's memory: a load balancer can route retries to another instance.

## 11. Crash Recovery: Response Loss Is Not the Only Failure

Consider server crash points:

| Crash point | Possible state | Retry risk |
| --- | --- | --- |
| Before claiming key | Operation not yet accepted | Usually resendable per contract |
| After claiming `IN_PROGRESS`, before business logic | Key left hanging | Recovery must safely release/resume |
| After order commit, before saving key result | Order exists, key not yet `COMPLETED` | Might create a second order if recovered poorly |
| After saving `COMPLETED`, before response | Durable result exists | Duplicates can replay or query |
| After calling payment provider, before saving result | Payment outcome uncertain | Must reconcile provider; never charge blindly |

### Transactions and Business Truth

If order records and idempotency records live in the same database, the application can coordinate them via transactions and unique constraints.

```text
BEGIN
  claim/lock K within scope
  verify fingerprint and state
  insert order or fetch existing order
  record business_ref/result = order 101
  mark COMPLETED
COMMIT
```

This is a **sketch**, not directly runnable SQL. If marking `IN_PROGRESS` in an earlier transaction before processing starts, design leases/recovery so operations never hang forever and never rerun after side effects occur.

When external payment providers or message brokers are involved, a database transaction **cannot roll back every third party**. Downstream idempotency, outboxes, consumer dedup, operation references, and reconciliation are needed.

## 12. Three Outcomes When Querying Status After a Timeout

An API may expose:

```http
GET /operations/op-9ac71b HTTP/1.1
Host: api.example.test
Accept: application/json
```

Possible responses under an example contract:

### A. In Progress

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-9ac71b","state":"IN_PROGRESS"}
```

**Action:** do not create a new operation; wait/poll per policy, timeouts, and deadline.

### B. Succeeded

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId":"op-9ac71b",
  "state":"SUCCEEDED",
  "resource":"/orders/101"
}
```

**Action:** store the reference and finish order creation; do not retry `POST`.

### C. Outcome Still Unknown

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-9ac71b","state":"RECONCILING"}
```

**Action:** retain the operation identifier and monitor until a terminal state or escalate to support/reconciliation. Never create a second payment or order.

### Why Is `404` from an Operation Endpoint Not Enough?

If `GET /operations/K` returns `404`, reasons may include:

- The operation was never recorded.
- The record has not yet replicated to the read replica.
- The record expired past TTL.
- The URI/scope was wrong.
- The API hides operations lacking permissions.

**`404` does not automatically prove the original `POST` was never processed.** Only when the contract guarantees complete, consistent lookup within a defined window can clients rely on lookup absence to rule out prior execution.

## 13. Distinguishing Retry from Reconciliation

Two recovery strategies with distinct goals:

| Strategy | What the client does | When appropriate? |
| --- | --- | --- |
| **Retry** | Resends request to execute the operation | When error is recoverable **and** resending is safe |
| **Query/poll status** | Asks what state the prior operation is in | When an operation ID or status endpoint exists |
| **Reconciliation** | Cross-checks order/payment against authoritative source | When response is lost, distributed systems diverge, or key passed TTL |
| **Manual review** | Escalates to human verification with full context | When no sufficiently reliable automated source exists |
| **Compensation** | Runs compensating business action per workflow | When a side effect occurred and valid reversal is needed |

**Never choose compensation just because the client timed out.** Verify transaction state and reversal eligibility first—for instance, never automatically issue a refund before confirming whether the charge succeeded.

### "Retry Until Getting 200" Is the Wrong Goal

The true goal is **one logical operation reaching a terminal state the client can verify**. The server may return `201 Created`, `202 Accepted`, `204 No Content`, or another documented response. Some post-timeout errors demand status lookup rather than resending `POST` whenever `200` is missing.

## 14. Contract Example: An Intent Confirmed by Durable Reference

Suppose a payment API documents:

| Specification | Illustrative example |
| --- | --- |
| Method, URI | `POST /payments` |
| Request body | `transactionRef`, `amount`, `currency` |
| Deduplication key | Mandatory `Idempotency-Key` |
| Scope | Merchant/account + operation + key |
| Input matching | Fingerprint of transactionRef, amount, currency, and payment source |
| Success | `201` or `200` per API payment creation design |
| Processing | `PROCESSING` state with query endpoint |
| Unclear outcome | `UNKNOWN`/`RECONCILING`, forbids auto-creating a new charge |
| Old key, different payload | Contract error, e.g. `422` or `409` |
| Key retention | E.g. 24 hours after completion |
| Status lookup | `GET /payments/by-reference/{transactionRef}` if implemented |
| Downstream | Payment provider also receives matching operation reference/key |
| Retry | Only same key/payload within TTL, backoff/deadline |
| Security | Authentication, authorization, no cross-merchant payment leaks |

This is **strictly an illustrative contract**, not a default HTTP mechanism. A real API may use different header names, error styles, TTLs, and status URIs.

### Benefit of a Transaction Reference

If the client times out, it can query using the **transaction reference** created and persisted **before sending the request**:

```text
Payment intent P:
    transactionRef = TX-1001
    idempotencyKey = K-P
    payload = (amount=1000, currency=VND, ...)
```

Upon app restart, it can restore P's details to reconcile. If keys lived only in RAM and vanished on crash, the client might lose track of the prior operation.

### Never Use a Key as Proof of Ownership

An operation ID or idempotency key does not replace authentication and authorization. Every lookup endpoint must protect data per user/account/merchant, even if the caller knows a valid transaction reference.

## 15. A Post-Timeout Decision Algorithm

Conceptual algorithm:

```text
onAttemptFailure(operation, observation):

    if callerCancelled or overallDeadlineExceeded:
        markOutcomeUnknownIfNeeded()
        stopNewAttempts()
        return

    if errorIsPermanentConfigurationOrValidation(observation):
        return failureRequiresFix

    if operation.methodIsIdempotentAndContractRespected:
        if requestReplayable and failureMayBeTransient:
            return retryWithBudgetAndBackoff()
        return stop

    if operation.isNonIdempotent:
        if reliableProofPreviousAttemptNotApplied:
            if requestReplayable and failureMayBeTransient:
                return retryWithBudgetAndBackoff()

        if serverSupportsIdempotencyForThisEndpoint:
            keepOriginalKeyAndPayload()
            if statusEndpointAvailable:
                result = queryOperationState()
                if result == SUCCEEDED:
                    return successWithoutResubmission
                if result == IN_PROGRESS or result == UNKNOWN:
                    return waitOrReconcileAccordingToPolicy()
                if result == FAILED_FINAL:
                    return handleDocumentedFailure()

            if retryEligibleAndWithinKeyTTLAndBudget:
                return retrySameOperationKeyWithBackoff()

        return outcomeUnknownAndNeedsReconciliation

    return stopAndReport
```

### Non-Skippable Conditions

- `requestReplayable`: body stream/file can be reconstructed with **exact data**.
- `failureMayBeTransient`: distinguish transient timeouts from bad TLS certificates, nonexistent hosts, or invalid inputs.
- `withinKeyTTL`: server still retains the operation marker; after TTL, deduplication may vanish.
- `overallDeadline`: per-attempt timeouts do not replace total workflow deadlines.
- `retryBudget`: prevent load amplification.
- `serverSupportsIdempotencyForThisEndpoint`: do not assume from a header being accepted in requests.
- `reliableProofPreviousAttemptNotApplied`: must genuinely be proof; a generic `read timeout` **does not qualify**.

**Success, terminal failure, and indeterminate state rules must be published** in the SDK/API contract; never collapse everything into an uninformative `TimeoutError` exception.

## 16. Backoff, Jitter, `Retry-After`, and Deadlines

A retry can be business-safe yet still overload the system if sent too fast.

### Exponential Backoff with Jitter

Example:

```text
baseDelay = 200 ms
maxDelay  = 2,000 ms

Retry 1: random(0, 200 ms)
Retry 2: random(0, 400 ms)
Retry 3: random(0, 800 ms)
...
```

Full jitter formula:

```text
cap(k)   = min(maxDelay, baseDelay * 2^k)
delay(k) = random(0, cap(k))
```

With `k=0` for the first retry. This is **one implementation strategy**, not an HTTP requirement.

### `Retry-After`

Server may return:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

A numeric value means **5 seconds**. The header can also be an HTTP-date:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

For `429` or `503`, clients should respect the wait hint when appropriate; it **does not replace** idempotency safety checks. If insufficient time remains to wait, **stop new attempts** and retain state for lookup/reconciliation rather than silently retrying early.

### Four Distinct Limits

| Limit | Role |
| --- | --- |
| **Connect timeout** | Bounds connection establishment time |
| **Per-attempt timeout** | Bounds each individual HTTP call |
| **Overall deadline** | Bounds total requests, polling, backoff, and retries for an interactive operation |
| **Max attempts/retry budget** | Bounds send count and induced load |

`maxAttempts = 3` means **up to three total sends**, including the initial attempt and two retries. With `maxRetries = 3`, some libraries mean three **additional** sends—up to four total sends. Always check your client/SDK semantics.

### Timeout Does Not "Cancel the Server Transaction"

When a client deadline expires, closing the connection or cancelling a future **does not prove** the server stopped processing. The server may still run background tasks, commit, or call external services. If business logic requires cancellation, define an explicit **cancel operation** with clear state transitions and preconditions.

## 17. HTTP/2 and HTTP/3: "Unprocessed" Signals Must Be Truly Reliable

HTTP/2 and HTTP/3 use different framing/streams than HTTP/1.1, yet **do not change HTTP method idempotency**.

In certain scenarios, the protocol provides clearer signals than a generic timeout:

- HTTP/2 `GOAWAY` carries a **last-stream-ID** indicating the boundary of streams that may have been processed. Stream IDs higher than that limit may be considered unprocessed on that connection and considered for retry over a new suitable connection.
- HTTP/2 `REFUSED_STREAM` indicates the stream was rejected **before processing was applied**.
- HTTP/3 defines request rejection signals such as `H3_REQUEST_REJECTED` to indicate the request was not processed.

However:

- **Not every stream reset proves unprocessed.**
- A `read timeout` after sending a stream can still happen post-commit.
- Some HTTP libraries surface high-level exceptions and **do not expose exact protocol signals to the application**.
- If gateways/proxies issue separate upstream requests, inspect the **entire path and all attempts**, not just the client-to-gateway connection.

Do not allow unconditional `POST` retries merely because "HTTP/2" or "HTTP/3" is used. Rely on **specific, reliable signals** only when library and contract permit.

## 18. Java `HttpClient`: Do Not Turn a POST Timeout into Unconditional Retries

The example below uses Java 11+ with a **hypothetical** API exposing `POST /orders` with `Idempotency-Key` and `GET /operations/{operationId}`. Its goal is to illustrate **preserving operation identity**, recognizing uncertain responses, and **querying status** before deciding to resend.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class UnknownOutcomeDemo {
    private static final String BASE = "http://localhost:8080";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Generate once for ONE intent.
        // Production must persist operationId, key, and payload durably.
        String operationId = UUID.randomUUID().toString();
        String key = UUID.randomUUID().toString();
        String payload =
            "{\"clientOrderRef\":\"" + operationId + "\","
          + "\"sku\":\"BOOK-42\",\"quantity\":1}";

        HttpRequest create = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/orders"))
            .timeout(Duration.ofSeconds(3))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", key)
            .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
            .build();

        boolean outcomeUncertain = false;
        try {
            HttpResponse<String> response = client.send(
                create, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            System.out.println("POST status: " + status);
            System.out.println("POST body: " + response.body());

            if (status == 502 || status == 503 || status == 504
                    || status == 500) {
                // For POST, do not assume backend rolled back.
                outcomeUncertain = true;
            } else if (status == 202) {
                // Work may be running; consult API contract.
                outcomeUncertain = true;
            } else if (status >= 200 && status < 300) {
                System.out.println("API reported success.");
                return;
            } else {
                System.out.println(
                    "Read error contract before fixing or retrying.");
                return;
            }
        } catch (IOException transportFailure) {
            // Example does not retry POST inside catch.
            // Exception does not tell whether server committed.
            System.out.println("No certain result received: "
                + transportFailure.getClass().getSimpleName());
            outcomeUncertain = true;
        }

        if (outcomeUncertain) {
            HttpRequest statusRequest = HttpRequest.newBuilder()
                .uri(URI.create(BASE + "/operations/" + operationId))
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> statusResponse = client.send(
                    statusRequest, HttpResponse.BodyHandlers.ofString());
                System.out.println("Operation lookup status: "
                    + statusResponse.statusCode());
                System.out.println("Operation lookup body: "
                    + statusResponse.body());

                // Production: parse SUCCEEDED, PROCESSING,
                // FAILED_FINAL, RECONCILING per exact schema...
                // NEVER treat lookup 404 as proof POST didn't commit,
                // unless API explicitly guarantees consistent lookup.
            } catch (IOException lookupFailure) {
                System.out.println(
                    "Unable to reconcile yet: " + lookupFailure.getMessage());
            }

            System.out.println(
                "Keep operationId and key; avoid blind new POST.");
        }
    }
}
```

### Intentional Limitations of the Example

- **The test API must actually support** both `Idempotency-Key` and the status endpoint. HTTP does not provide these automatically.
- The code creates `operationId`/key in RAM. Production must persist them durably before sending so operations survive app restarts.
- Does not auto-retry `POST` immediately upon catching `IOException` or receiving `504`.
- Only **prints the status response**; does not parse JSON, run polling loops, or implement full deadline/retry budgets.
- `IOException` can include permanent configuration errors; never assume transience.
- `202` may represent an accepted workflow; follow-up rules belong to the contract.
- A `404` from lookup does not automatically mean `POST` never executed.
- `BodyPublishers.ofString` uses fixed data; single-use streams/files require dedicated replay mechanisms.
- Once a `POST` is confirmed succeeded, the client must not resend that operation.
- For `InterruptedException`, the example lets it propagate so callers handle cancellation; production code must respect interruption policy properly.

**The biggest takeaway is not those few HTTP client lines, but preserving initial intent and separating "no response received" from "no business effect occurred."**

## 19. If You Must Retry `POST`, What Exactly Must Stay Unchanged?

Suppose the API supports deduplication and permits retries:

| Component | Requirement when resending |
| --- | --- |
| Method | Remains `POST` for the same operation |
| Target endpoint | Published URI/operation |
| Idempotency key | **Keep identical** for the same operation |
| Business reference | **Keep identical** |
| Request body | Reproduced equivalently per API fingerprint |
| Currency/amount/recipient | Never alter across attempts |
| Content-Type/schema version | Matches contract without altering meaning |
| Authentication | May refresh validly, **without shifting scope outside intent** |
| Attempt/trace ID | May vary for observability, never as business key |
| Timeout/deadline | Bound by remaining budget, never reset endlessly |
| Retry-After | Respect when present and applicable |
| Payload stream | Can reopen/recreate exact data |

### Common Mistake

```text
attempt 1:
    key = UUID_A
    POST /payments amount=1000

read timeout

attempt 2:
    key = UUID_B  <-- Wrong: turned retry into a brand-new operation!
    POST /payments amount=1000
```

Also never change amount, recipient, or mint a new `transactionRef` because the app thinks "the last attempt failed." **While the previous outcome is unknown, changing identifiers destroys the ability to reconcile the same intent.**

## 20. `curl`: Practicing with a Hypothetical API

The commands below target an API **you deploy on localhost**. They do not claim an endpoint exists or supports idempotency by default. Use test data only.

### 20.1. Send POST with Fixed Operation ID and Key

```bash
curl -i \
  --connect-timeout 2 \
  --max-time 3 \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: test-operation-1001' \
  --data '{"clientOrderRef":"test-operation-1001","sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

`--max-time 3` caps **one transfer** per curl; it does not mean the server rolls back after 3 seconds.

### 20.2. Check Operation Status

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/operations/test-operation-1001
```

Read body/status per the API contract. If `SUCCEEDED` returns reference `/orders/101`, save the reference and **do not create a second order**.

### 20.3. Retry Same Key Only When Permitted by Contract

If the API supports retrying with the same key/payload, re-run the `POST` command from Section 20.1. Verify **one logical order** exists, rather than checking status alone.

**Do not enable `curl --retry-all-errors` on side-effecting POSTs** when the server lacks idempotency guarantees. Depending on curl version, the tool may retry errors where replaying a transaction is undesirable.

### 20.4. Using a New Key Is a New Operation

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-operation-1002' \
  --data '{"clientOrderRef":"test-operation-1002","sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

This is an **independent intent** if the user truly wants a new order. Never use `1002` to "work around a timeout" on `1001` before verifying `1001`'s outcome.

### 20.5. With GET, Transport Retries Are Usually Easier

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry 2` allows up to two **retries** beyond the initial send for errors curl deems eligible; this illustrates **idempotent GET**, not order-creating `POST`.

## 21. Post-Timeout Payment Reconciliation Workflow

For payments, a practical workflow breaks down into these steps:

1. **Before sending:** generate a unique `transactionRef`, idempotency key, and payload; persist them on client/backend with appropriate durability.
2. **Initial send:** track attempt ID and trace ID; do not treat them as business references.
3. **If clearly succeeded:** record payment ID and verified status.
4. **If timeout/`504`:** mark **UNKNOWN/RECONCILING**; never automatically create a new payment.
5. **Query provider/API:** use documented `transactionRef` or operation ID.
6. **If SUCCEEDED:** finish; do not charge again.
7. **If PROCESSING:** wait/poll per policy; do not launch parallel operations.
8. **If FAILED_FINAL with zero side effects:** handle terminal failure; create a new intent only per contract and business decision.
9. **If NOT_FOUND:** conclude unprocessed only if the lookup source guarantees consistency and completeness; otherwise keep UNKNOWN.
10. **If unreconcilable:** escalate to support/investigation retaining the reference; never falsely record the payment as failed.
11. **Once final state is known:** synchronize order, inventory, and notifications via duplicate-protected events/transaction IDs.

### Why Is a Reliable State Source Needed?

A lagging read replica might not yet reflect a transaction committed on another node. A payment provider might settle asynchronously. Hence, **"record not found yet" does not always mean "never took effect."**

Reconciliation must rely on a state source with a clear contract on **staleness, consistency, and access control**.

## 22. Testing Unknown Outcomes with Fault Injection

To test this problem properly, simply returning `503` before processing is **not enough**. You must inject failures **after commit and before the response reaches the client**.

### Points to Test

| Test point | Intentional fault in test environment | Observation target |
| --- | --- | --- |
| A. Before receiving request | Block connection | Check whether client retries safely when unapplied |
| B. After headers, mid-body | Sever stream | Verify server/proxy causes no wrong partial effect |
| C. After claiming `IN_PROGRESS` | Kill worker | Recovery exists; does not hang forever |
| D. After committing business transaction | Drop response | Retry with same key creates no duplicate |
| E. After calling payment provider before saving result | Interrupt server | Reconciliation never double-charges |
| F. While operation is running | Send concurrent duplicate | Only one owner processes |
| G. Near key TTL expiry | Send late retry | Upholds retention promise |
| H. Through gateway/reverse proxy | Force `504` while upstream proceeds | Does not assume unprocessed |
| I. Client cancelled | Abort waiting for response | Server may still finish; client can still query |
| J. Queue layer | Redeliver event after side effect | Consumer does not duplicate email/payment/stock |

**All fault injection must run on test systems using dummy data.** Never drop payment responses or trigger duplicate transactions in production.

### Key Assertions

```text
for one logical operation K:
    orderCount(K) <= 1
    paymentEffects(K) <= documentedMaximum
    duplicateAttemptCannotCreateNewOrder(K)
    lookupCanFindFinalStatusOrReconciliationState(K)
    keyAndFingerprintAreStableAcrossRetries(K)
    concurrentRequestsHaveSingleProcessingOwner(K)
    timeoutDoesNotForceBusinessStatusToFAILED(K)
```

This is test pseudocode. An HTTP handler may execute multiple times technically, so **counting handler calls does not replace counting business effects**.

## 23. 24-Case Post-Timeout Retry Evaluation Matrix

| Case | Request/scenario | Observation | Decision to verify |
| --- | --- | --- | --- |
| T1 | `GET /lessons/42` | Read timeout | Bounded retry if transient error |
| T2 | `GET` | Invalid TLS certificate | Do not retry forever; fix config |
| T3 | `POST /orders` without key | Read timeout | UNKNOWN, do not retry blindly |
| T4 | `POST /orders` with valid active key | Read timeout | Preserve key; query or retry per contract |
| T5 | `POST /payments` | `504` | Reconcile provider; do not create new transaction |
| T6 | `POST /orders` | `502` after upstream commit | Do not treat `502` as rollback |
| T7 | `POST` | Confirmed first attempt never sent | May resend when conditions hold and body replayable |
| T8 | `PUT /profiles/42` | `204` response lost | May retry; target state remains correct |
| T9 | `PUT` with `If-Match` | Retry gets `412` | GET/reconcile; do not assume first attempt failed |
| T10 | `DELETE /documents/42` | Retry gets `404` | Check target and final state per contract |
| T11 | `PATCH` increment `+1` | Read timeout | Do not retry blindly |
| T12 | `PATCH` setting absolute value | Read timeout | Retry only when contract is truly idempotent |
| T13 | `POST` with key | Duplicate arrives while `IN_PROGRESS` | Do not execute business logic in parallel |
| T14 | `POST` with key | Retry after `COMPLETED` | Replay or return same business reference |
| T15 | `POST` with key | Payload differs from used key | Return mismatch error; create no new effect |
| T16 | `POST` with key | Key passed TTL | Reconcile before sending further |
| T17 | `POST` with key | Two tenants use same key | Isolate scopes; prevent data leaks |
| T18 | `POST` with key | Idempotency store unavailable | Never bypass if dedup is a safety requirement |
| T19 | `GET /operations/K` | `404` on lagging replica | Do not assume operation wasn't processed |
| T20 | `POST /jobs` | `202 Accepted` | Poll job per contract; do not create extra job |
| T21 | `POST` | `429` with `Retry-After: 30` | Do not retry early; stop if deadline is shorter |
| T22 | `GET` | `503` recovers to `200` | Retry with backoff and limits |
| T23 | Payment provider | Timeout after charge | Use provider reference/downstream idempotency |
| T24 | API + gateway + SDK | Each layer retries | Share budget; prevent traffic multiplication |

### Additional Scenarios for Real Systems

Beyond the matrix above, test:

- Client restarts and must restore persisted key/reference before sending.
- Request is cancelled yet server still finishes.
- Request body is a non-replayable stream.
- CDN/gateway has different deadline settings than origin.
- Two operations share identical bodies yet have **different keys** as two valid intents.
- Late or duplicated callbacks/webhooks.
- Server loses key-store result while business record exists.
- Authorization changes before client queries an old result.

## 24. Observability: Proving What Happened

When investigating a timeout, correlate data from **client → gateway → origin → database/side effects**.

| Datum | Diagnostic value |
| --- | --- |
| Operation/business reference | Links a business intent |
| Idempotency key (or safely masked fingerprint) | Identifies attempts of the same intent |
| Attempt ID | Distinguishes first vs. second send |
| Trace/span ID | Follows path through gateway, service, and worker |
| Method, normalized URI | Reveals endpoint and repetition semantics |
| Timeout type | Connect, write, read, gateway, overall deadline |
| Receipt and commit timestamps | Separates pre-effect vs. post-effect failures |
| Per-layer HTTP statuses | Distinguishes gateway vs. origin `504` |
| Idempotency state | `IN_PROGRESS`, `COMPLETED`, `UNKNOWN` |
| Business resource ID | Actual order/payment created |
| Downstream transaction ID | Counts payment/email/queue effects |
| Retry count and delay | Analyzes amplification and `Retry-After` |
| Lookup outcome and source consistency | Evaluates trustworthiness of `NOT_FOUND` |

**Trace IDs and idempotency keys are not the same.** Traces serve observability; keys serve contract-based server deduplication. Retries can receive fresh attempt/trace spans while retaining the same operation ID/key.

Avoid logging tokens, cookies, card numbers, sensitive bodies, or keys containing personal data. Reconciliation data must follow access-control and retention policies.

## 25. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Timeout means the server didn't process it." | Server may have committed and lost the response |
| "`504` guarantees upstream did not finish." | Only shows gateway timed out waiting for response |
| "Client cancel rolls back the server." | No automatic rollback guarantee |
| "TCP ACK proves database finished writing." | ACK is transport-layer only |
| "`100 Continue` means POST succeeded." | Only an interim response, not final outcome |
| "Same-body POST can be retried." | Two identical bodies can still be two distinct intents |
| "Adding `Idempotency-Key` is enough." | Server must actually support and implement dedup |
| "A new key per retry is safer." | Can create a new operation and duplicate effects |
| "`404` on operation query proves never processed." | May be lag/TTL/scope/permissions |
| "`412` on retry means the first attempt failed." | First attempt may have changed the ETag |
| "Repeated DELETE returning `404` breaks idempotency." | Differing status does not change final effect |
| "Idempotent means identical responses every time." | Idempotency concerns intended effect |
| "`202` means retry POST until `201`." | Usually requires tracking job status per contract |
| "On `429`, retry as soon as possible." | Honor rate limit/`Retry-After` |
| "Idempotency keys protect forever." | Retention/TTL bounds validity |
| "Per-attempt timeout is the overall deadline." | Must include backoff and multiple attempts |
| "Any body can be resent." | Streams/files may be non-replayable |
| "HTTP/2 reset always means unprocessed." | Only specific protocol signals guarantee that |
| "One order row means payment ran once." | Provider/queue side effects can duplicate |
| "Just getting HTTP 200 means done." | Must verify final business state |

## 26. Self-Check Questions

**Q1.** Why can a read timeout after `POST /orders` not be interpreted as "order definitely not created"?

**Q2.** A client hits a connect timeout. Can it resend a `POST`? What must be verified?

**Q3.** How do `504 Gateway Timeout` and `408 Request Timeout` differ in role and meaning?

**Q4.** A payment provider debited funds, yet the response to the gateway was lost. Why is retrying with a new transaction ID dangerous?

**Q5.** A `PUT` with `If-Match: "v7"` times out, and the retry gets `412`. What are two possible causes?

**Q6.** `DELETE` returns `204` then `404`. Does this automatically prove the first deletion succeeded or violate idempotency?

**Q7.** A `POST` uses server-supported key `K`. After a timeout, should the client create key `K2` for the resend?

**Q8.** An operation-status endpoint returns `404`. Why should you not immediately conclude the transaction was never processed?

**Q9.** When the server returns `IN_PROGRESS` for the same key after a timeout, what should the client do?

**Q10.** `Retry-After: 30` while only 5 seconds of deadline remain. What is the right handling?

**Q11.** Distinguish idempotency key, business reference, and trace ID.

**Q12.** Why can a DB transaction not roll back a payment already executed by an external provider?

**Q13.** Name three fault-injection points useful for testing unknown outcomes.

**Q14.** Why can a request body stream make an idempotent retry difficult to execute accurately?

**Q15.** A client sees `500` after POST, yet the database created the order. What must be stored so a resend does not create a second order?

**Q16.** A transaction timed out and the lookup system is also unavailable. Should you report "failed" or "uncertain"? Why?

### Suggested Answers

1. The server may have committed while the response was lost; timeout only indicates the client did not receive a timely response.
2. Possibly, if there is proof the request was not applied, the error is recoverable, the request is replayable, and budget remains; consider silent retries/prior attempts.
3. `408` relates to the server not receiving the complete request in time; `504` relates to a gateway timing out waiting on upstream and does not assert upstream didn't commit.
4. A new ID lets the provider/server treat it as a new transaction, causing a double debit.
5. Either the first attempt succeeded and changed the ETag, or another actor modified the resource. Re-read with GET/reconcile.
6. Neither automatically. Final state can remain unchanged, yet you cannot infer the cause from the second status alone.
7. No. Keep the same `K` and payload for the same intent; mint a new key only for a genuinely new operation.
8. Could be replica lag, TTL expiry, scope, URI, or permissions; only a consistently guaranteed state source justifies concluding unprocessed.
9. Do not run in parallel; wait/poll/query per contract and deadline.
10. Never retry ahead of the hint just to beat the deadline; stop, retain state, and escalate to reconciliation/coordination if needed.
11. Key identifies the operation for dedup; business reference queries business outcome; trace ID tracks execution flow.
12. The app's database transaction does not span external provider side effects; downstream keys/references and reconciliation are needed.
13. Examples: before send, after key claim before commit, after commit before response, after provider charge before saving result.
14. Read-once streams cannot reopen; retries risk missing/altered bodies. A re-readable source or resume contract is required.
15. Scope + key + fingerprint + state + committed business reference/result, alongside atomic dedup and crash recovery.
16. "Uncertain": there is proof of neither success nor failure; recording "failed" could cause users to submit duplicate transactions.

## Remember

- **A timeout is a client observation, not a verdict on server transactions.** The request may not have arrived, may be running, or may have committed with a lost response.
- **Connect timeouts, write timeouts, read timeouts, and `504` carry different certainty levels.** Never infer outcomes from exception names alone.
- **Method idempotency aids retries**, yet `POST`/`PATCH` have no default guarantee; an API can add idempotency via operation keys and explicit contracts.
- **Keep the same key, business reference, and payload for the same intent.** Never create a new transaction to "work around" an unreconciled timeout.
- **Status lookup can be safer than retrying**, given a trustworthy state source; a lookup `404` does not automatically prove an old request never ran.
- **`412`, `404`, or different statuses on retry do not automatically reveal the prior attempt's outcome.** Inspect resource state and final effects.
- **Bound retries**: backoff, jitter, `Retry-After`, deadlines, max attempts, replayable bodies, and cancellation.
- **Test post-commit failures** and verify deduplication at every boundary, especially payments, queues, emails, and inventory.

When an HTTP request times out, the question is not merely **"should I resend immediately?"**, but **"what proof do we have of whether the operation ran, if we resend who guarantees it won't happen a second time, and how can we verify the final outcome?"**. That is the foundation for recovering from transport errors while preserving business intent.
