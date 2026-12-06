# Determining Retryable Errors by Method and Business Semantics

An integrated API cannot assume that every request will receive a response. Connections can drop, gateways return `502 Bad Gateway`, servers temporarily overload, or clients time out while the server is still processing. In those moments, the critical question is not just **"Is the error transient?"**, but also **"If the same request is sent again, could the system cause additional side effects?"**.

With `GET /v1/products`, calling again usually just re-reads data. With `POST /v1/payments`, repeating the same call can charge twice if the backend and payment partner lack deduplication. Even `PUT` and `DELETE`, which HTTP describes as having idempotent semantics, must be implemented properly so retries do not alter business outcomes unexpectedly.

This lesson belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Within the goal of designing APIs as **communication contracts between systems**, retry policy must connect method semantics, HTTP statuses, request-response flows, errors, reliability, and compatibility. Security and performance are directly tied in as well: incorrect retries can cause duplicate transactions, cascading overloads, or sensitive data leaks through logs.

After this lesson, learners will be able to decide when automatic retries are safe, when status must be checked first, distinguish transient from permanent errors, design backoff/jitter and retry budgets, apply idempotency keys or preconditions, and build tests for lost-response scenarios.

## 1. Retry Is a Decision About Side Effects, Not Just Error Codes

A **retry** is resending a request or continuing an operation after a prior attempt failed to achieve the desired outcome. A sound retry must satisfy two distinct conditions:

1. **There is reason to believe retrying can succeed**: such as a transient network glitch, brief overload, or an intermediate state that will change.
2. **There is basis to believe retrying will not cause unwanted side effects**: based on method semantics, business contract, idempotency keys, request preconditions, or reconciliation mechanisms.

| Observed error | Possible cause | Should it retry? |
|---|---|---|
| Cannot establish TCP before sending request | Network or server temporarily unavailable | Possibly, if deadline and retry policy permit |
| Client times out waiting for response | Server may not have run, be running, or **have committed** | Only safe if deduplication semantics/design allow it |
| `503 Service Unavailable` | Temporary overload or maintenance | Can retry with backoff; still consider method and side effects |
| `429 Too Many Requests` | Exceeded rate limit/quota | Usually wait; do not change the key for the same intent |
| `400/422` due to bad data | Request violates contract | Fix request, do not repeat identical payload |
| `403 Forbidden` | Caller lacks permission | Never retry the same request hoping to "get lucky" on permissions |
| `409 Conflict` | May be version conflict or operation in progress | Depends on **business error code and state**, never blind retry |
| `500 Internal Server Error` | Internal error; side effects may have occurred | Not safe by default, especially for write operations |

A well-designed system does not have a rule saying "retry everything on 5xx." You must evaluate **method + business semantics + failure timing + outcome verification capability + retry limits**.

## 2. The First Two Questions: HTTP Method and Idempotency

HTTP defines a **safe method** as one whose requested semantics are essentially read-only, and an **idempotent method** as one where multiple identical requests have the same intended effect on server state as a single request.

| Method | Safe per HTTP? | Idempotent per HTTP? | Typical retry direction |
|---|---|---|---|
| `GET` | Yes | Yes | Can retry transient errors while deadline remains |
| `HEAD` | Yes | Yes | Similar to GET, usually metadata-only reads |
| `OPTIONS` | Yes | Yes | Usually retryable when justified |
| `TRACE` | Yes per HTTP semantics | Yes | Rarely exposed on public APIs; security considerations |
| `PUT` | No | Yes | Can retry same representation/target if implementation preserves semantics |
| `DELETE` | No | Yes | Can retry delete effect; status may change across calls |
| `POST` | No | Not by default | Auto-retry only with business deduplication mechanisms |
| `PATCH` | No | Not by default | Must examine patch semantics; may be designed idempotent or not |

**Safe does not mean the server produces zero technical side effects.** For example, a GET can still be logged or counted in metrics. What matters is that the client is not requesting business state changes like creating transactions or charging funds when using a safe method.

**Idempotent does not mean all responses are identical.** Two `DELETE /v1/items/123` calls may return `204` the first time and `404` the next depending on the contract; the intended effect remains that the resource no longer exists.

**The method cannot save an API that violates its own semantics.** If `GET /v1/payments/charge?amount=...` actually collects money, it is not safe merely because the method is GET. Fix the contract and operation design rather than letting SDKs retry blindly based on method name.

### 2.1. Are PUT and DELETE Always "No Problem"?

Consider `PUT /v1/profiles/me` with the same body twice. If PUT has target-state replacement semantics, the second call must not create another user or increment a balance. However, the server may record audit/metrics per execution per internal rules. If users need to prevent lost concurrent updates, `If-Match` or version checks are still required; idempotency does not resolve changes made by another caller.

With DELETE, if the endpoint both deletes a record and **sends a refund email** on every received request, two identical requests could generate two emails or duplicate refunds: a sign the business implementation fails the idempotency expectation of the requested effect. Use state transitions, business constraints, or deduplication keys for external side effects.

### 2.2. PATCH Can Be Idempotent by Design

The following two PATCHes can have different semantics:

```json
{"status": "disabled"}
```

```json
{"incrementLoginCountBy": 1}
```

If the API defines PATCH as "set status to disabled," repeating the operation preserves the target state. If the API defines "increment counter by 1," retrying can increment it to 2. Furthermore, with `application/json-patch+json`, operations like `replace` can be idempotent under certain conditions, whereas `add` at an array index or a sequence with `test`/`remove` is not automatically so. Do not guess solely from the word PATCH.

## 3. The Uncertainty Boundary: Timeout Does Not Prove Rollback

An especially dangerous scenario:

```text
Client                 API server                    Database
  | POST /orders          |                             |
  |---------------------->|                             |
  |                       | INSERT order                |
  |                       |---------------------------->|
  |                       |                COMMIT       |
  |                       |<----------------------------|
  |     X network drops   |                             |
  |  no response received |                             |
  |                       |                             |
  |  Retry request ???    |                             |
```

From the client's view, the outcome is a **timeout**. Yet the server may have successfully created and committed the order. If the client resends the POST as a new intent, the backend may create two orders.

Distinguish the cases:

| Failure timing | What the client knows | Reasonable action |
|---|---|---|
| Failed before sending any request bytes, reliably confirmed | Server never received that request | Can retry per quota and policy |
| Connection dropped mid-body upload | Uncertain how much server received or processed | Treat cautiously as unknown outcome if operation has side effects |
| Client sent request, waited for response, timed out | Server may still be running or already committed | Retry same intent only with idempotency/reconciliation |
| Received `201`/`200` confirming success per contract | Confirmed success | Do not recreate operation just because client wanted a different response |
| Received `202 Accepted` | Accepted, not necessarily finished processing | Track job/status, do not treat as an error requiring another POST |

Even when the client closes the socket or cancels the request, the backend and downstream services **do not necessarily cancel already-started work**. A proxy layer can time out before the backend; `504 Gateway Timeout` likewise does not prove the backend transaction failed.

**Rule:** For operations that can cause non-idempotent side effects, "no response received" must be treated as an **unknown outcome** until there is a basis to determine the result.

## 4. Retry Decision Matrix by HTTP Status

The following table is a **suggested reasoning policy**, not a mandatory rule for every API. Every "possible" cell implicitly requires remaining deadline, remaining retry budget, and contract-safe repeatability.

| HTTP status / symptom | Auto-retry? | Conditions and explanation |
|---|---|---|
| `408 Request Timeout` | Possible | Server reports it did not receive the full request in time; for writes still retain deduplication |
| `409 Conflict` | **Depends on error code** | "Same idempotency key in progress" may retry with same key; business conflicts require other action |
| `412 Precondition Failed` | Do not repeat blindly | `If-Match`/condition no longer holds; re-GET, compare, and decide on a fresh update |
| `425 Too Early` | Possible per protocol | Relates to requests sent too early (like TLS early data); retry over properly protected connection, not a reason to drop idempotency |
| `429 Too Many Requests` | Usually wait before retrying | Read `Retry-After` if present; limit retries; writes still require safety guarantees |
| `500 Internal Server Error` | Depends | May be transient or occur after commit; POST requires status check/deduplication |
| `502 Bad Gateway` | Possible | Gateway received invalid upstream response; backend may have processed, do not assume POST is safe |
| `503 Service Unavailable` | Possible | Overload/maintenance, often benefits from backoff; check `Retry-After` guidance |
| `504 Gateway Timeout` | Possible but **outcome uncertain** | Downstream systems may have committed; protect against duplicate side effects |
| `400 Bad Request` | No, unless fixing request | Payload/format violates contract |
| `401 Unauthorized` | Do not retry verbatim | May run credential-refresh flow then resend if policy and method allow |
| `403 Forbidden` | No | Missing permissions; do not increment attempts |
| `404 Not Found` | Usually no | Exception only when API publishes eventual consistency/status polling with a wait window |
| `410 Gone` | No | Resource is no longer available per server info |
| `415 Unsupported Media Type` | No | Must fix sent media type |
| `422 Unprocessable Content` | Usually no | Values or business rules failed; fix data/intent |
| `501 Not Implemented` | No | Server does not support requested feature/method |

**Never use status alone as the sole input.** Many APIs provide `type`/`code` in Problem Details to distinguish "in progress," "locked," "idempotency key reused with different payload," or "insufficient inventory." That is an essential part of the retry contract.

### 4.1. 409 Has Multiple Meanings

Two responses with the same `409` code require different client actions:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Request is currently being processed",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

Here the new request has the **same key and same fingerprint** as an in-flight intent; the client can wait and retry with **the same key**, or look up job/status if the endpoint supports it.

Contrast with:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-already-cancelled",
  "title": "Order already cancelled",
  "status": 409,
  "code": "ORDER_ALREADY_CANCELLED"
}
```

Repeating the same "confirm" request will not make a cancelled order valid. The client must refresh displayed state or start a new business workflow if authorized, **never retry endlessly**.

### 4.2. 412 Is a Signal to Re-Read, Not a Signal to "Try Immediately"

Suppose a client reads profile version `"v7"` and PATCHes with `If-Match: "v7"`. Another system already updated it to `"v8"`, so the server returns `412 Precondition Failed`. If the client strips `If-Match` and retries, it may overwrite someone else's changes.

A sounder flow:

1. Re-read current representation and version.
2. Compare user edits against the new data.
3. Resolve conflicts per business rules.
4. Only send a new update intent with the new precondition when justified.

**Special note:** If the first PATCH actually succeeded but the response was lost and the API uses an idempotency key, the server should recognize/replay the completed result before treating the same intent as a new PATCH hitting the old `If-Match`. Publish this processing order in the contract.

## 5. Retry-After Is Timing Guidance, Not Permission to Repeat an Operation

The `Retry-After` header is often used with `429` or `503` responses to suggest when the client should try again. It takes two forms:

```http
Retry-After: 30
```

```http
Retry-After: Fri, 27 Nov 2026 10:30:00 GMT
```

The first form is **delay-seconds** (non-negative seconds). The second is **HTTP-date**. For HTTP-date, the client must mind clocks, timezones, and `Date` header info when appropriate; invalid values must be handled safely.

Example of a rate-limiting server:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Retry after the specified duration."
}
```

The client must distinguish:

- **Can it be retried?** Decided by method/business rules and state.
- **When to retry?** Using `Retry-After`, backoff, quota, and deadline.
- **What to retry?** Same intent/same idempotency key or a new operation after resolving conflict.

Do not treat `Retry-After: 30` as an instruction to "send `POST /payments` again in 30 seconds with a fresh key." Unless the previous response proved no side effects occurred, retries must preserve the intent identifier and deduplication capability.

## 6. Classifying Errors by Source and Certainty

Not all network errors carry the same semantics:

| Error type | Example | Certainty level | What to do |
|---|---|---|---|
| DNS resolution failed before connect | Cannot find IP | Typically no HTTP request sent to origin | May retry within limits if transient; avoid trying untrusted hosts |
| TLS handshake failed | Could not establish secure channel | Normally no application data sent | Never disable certificate verification; fix config if cert validation fails |
| Cannot open connection | Connection refused | No body sent on that connection | Retry/backoff when reasonable |
| Reset while sending | Connection lost mid-body | Uncertain how much server processed | For writes, require deduplication/reconciliation |
| Read timeout | Sent request, response not received fast enough | May have committed | Unknown outcome; do not blindly retry POST |
| HTTP `502/504` from proxy | Proxy hit upstream error | Uncertain whether backend processed | Check method and idempotency |
| `5xx` response from backend | Code reported error | Partial effects may have occurred | Check commit/replay policy, logs, and business references |
| HTTP `4xx` for validation/auth | Request rejected per contract | Usually requires fixing input or credentials | Do not retry identical request indefinitely |

"Request not yet sent" holds only when the client/library **knows for certain** no HTTP application data reached the execution target. In multi-proxy architectures, one failed call does not always prove no downstream layer saw data. With TLS 0-RTT/early data, watch for replay risks rather than assuming the same certainty as a normal TLS handshake.

**A certificate error is not a transient error for the SDK to skip TLS checks.** Enabling insecure mode just to lower failure rates exposes credentials and data.

## 7. Business Semantics Matter More Than Method Names

Comparison scenarios:

| Endpoint | Method | Semantics | Retry guidance |
|---|---|---|---|
| `GET /v1/products?limit=50` | GET | Read catalog | Generally retryable on transient errors |
| `GET /v1/import-jobs/job_1` | GET | Check job status | Poll with wait interval, stop at terminal state |
| `PUT /v1/preferences/me` | PUT | Set entire preferences to specified representation | Retry same representation if truly idempotent; use version when needed |
| `DELETE /v1/carts/cart_1` | DELETE | Delete cart | Can retry; handle final status and permission conditions |
| `PATCH /v1/accounts/a1` | PATCH | Set `displayName` | Can be idempotent per contract, still needs concurrency control |
| `PATCH /v1/counters/c1` | PATCH | Increment counter | Do not auto-retry without deduplication key |
| `POST /v1/orders` | POST | Create order | Use idempotency key and business reference |
| `POST /v1/payments` | POST | Capture payment | Idempotency at API and downstream; reconcile if outcome unknown |
| `POST /v1/notifications/send` | POST | Send email/SMS | Can duplicate; use message ID/outbox/deduplication |
| `POST /v1/imports` | POST | Start import job | Key for job creation; poll status rather than creating new jobs |
| `POST /v1/batches` | POST | Process multiple items | Clarify atomic vs. partial success and per-item retry |
| `GET /v1/reports/export` | GET | Read or download existing report | Can retry download; if GET generates and bills each time, re-evaluate API design |

**Never design a GET with unsafe business side effects and expect clients to guess to disable retries.** For create/update tasks, pick HTTP methods and endpoints that accurately reflect the contract.

## 8. POST/Payments: Idempotency Keys and Uncertain States

This is the core example for operations at risk of duplicating effects:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "pay-order-482-attempt-1"

{
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

Suppose the first request times out. The client **must not** generate a new key just to resend immediately. If the API publishes an idempotency mechanism, the client keeps **the same key and same business parameters**:

```text
Attempt 1: POST key=K, order=ord_482, amount=450000 -> timeout
Attempt 2: POST key=K, order=ord_482, amount=450000 -> 409 processing
Attempt 3: POST key=K, order=ord_482, amount=450000 -> replay result
```

The server must ensure:

- Keys are scoped to trusted identity/tenant/operation.
- An **atomic claim** mechanism ensures two concurrent requests with K do not create two effects.
- Same key with a different body (e.g., changed amount) is clearly rejected.
- Completed results are persisted and replayed per contract, with current authorization checked.
- For external payment services, pass a stable reference/key if supported, use outbox/state tracking, and reconcile on provider timeouts.
- TTL, key scope, handling of `409 in-progress`, and retry instructions are documented.

**An idempotency key does not automatically turn an entire service chain into exactly-once.** If the API already called a payment provider to charge funds and crashed before saving the result, you need a provider-side key/reference or reconciliation process to determine whether the transaction occurred. A unique constraint in the internal DB alone is insufficient when side effects live externally.

### 8.1. Distinguishing Request Result from Current State

If `POST /payments` is accepted and returns `202 Accepted` with `jobId`, the client should track:

```http
GET /v1/payment-jobs/job_91 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "job_91",
  "status": "processing"
}
```

The server can transition to `succeeded` or `failed`. Retrying GET to **read status** is completely different from retrying POST to **initiate a new transaction**. A long-running task should not be recreated merely because its status is still processing.

### 8.2. Same Key with Different Payload Must Stop

Suppose the client first sends `amountMinor=450000`, then changes it to `500000` while keeping K. That is not the same intent. The server must return a mismatch error per contract and not re-execute. If the user genuinely wants a new transaction, the client must start a new workflow with a new business identity and new key, rather than mutating a retry into a different operation.

## 9. 409, 404, and Eventual Consistency

A system may create a resource in service A before service B sees it due to replication or async processing. Calling GET right after creation can sometimes return a temporary `404`.

Never assume every `404` is transient. Only retry conditionally if **the API documents that this state can occur within an eventual-consistency window**. For example:

- `POST /v1/imports` returns `202` and `statusUrl`.
- GET `statusUrl` may return a `pending` status before the job is ready.
- If the system specifies it may return `404` for the first few seconds while status is not yet published, documentation must state the wait/retry rules.
- For a nonexistent ID or unauthorized caller, `404` is usually terminal; do not auto-retry.

Similarly, `409` may be a temporary lock wait or idempotency-processing conflict, or "order already closed and cannot be modified." **Application error codes and state machines** are necessary for clients to tell them apart.

## 10. Using If-Match and Preconditions When Retrying Updates

Suppose a user reads a record with ETag `"profile-v7"`:

```http
PATCH /v1/me/profile HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "profile-v7"

{"displayName": "An"}
```

If someone else updated the resource, the precondition can fail and the server returns `412`. To handle:

1. Client GETs the latest representation/ETag.
2. Analyzes the conflict against the original intent.
3. Issues a new update request only when justified.
4. When the action has non-idempotent side effects, combine with an idempotency key if supported by the endpoint.

`If-Match` prevents **lost updates** between **two distinct intents**; an idempotency key prevents **duplicating a single intent** on retry. They solve different hazards and may both be needed simultaneously.

## 11. Backoff, Jitter, and Retry Budgets

Even when retries are safe, continuous retrying can cause a **retry storm**: an already-overloaded system receives even more requests. Both **wait intervals** and **total budgets** must be controlled.

### 11.1. Exponential Backoff

An illustrative policy:

\[
d_n=\min(d_{\max},d_{\mathrm{base}}\times 2^n)
\]

Where:

- `n` is the retry index starting at 0.
- `d_base` is the base delay, e.g., 0.5 seconds.
- `d_max` is the maximum wait cap, e.g., 8 seconds.

With illustrative values:

| Retry number | Backoff cap before jitter |
|---|---:|
| 1 (n=0) | 0.5 seconds |
| 2 (n=1) | 1 second |
| 3 (n=2) | 2 seconds |
| 4 (n=3) | 4 seconds |
| 5 (n=4) | 8 seconds |

Exact wait durations are not an HTTP standard. Choose them based on SLOs, dependency latency, and operation type.

### 11.2. Jitter Prevents Synchronized Load Spikes

If 10,000 clients receive `503` and all retry after exactly 1 second, the system stays overloaded. **Jitter** adds randomness to the wait time. A *full jitter* variant selects uniformly between 0 and the retry's backoff cap.

When the server returns `Retry-After`, the client should honor that minimum wait under the applicable policy and may add jitter afterward to spread traffic; never apply full jitter in a way that causes most clients to retry **before** the server's requested minimum.

### 11.3. Retry Budget and Deadline

Set all of:

- Maximum number of attempts, including the first.
- Total operation time, e.g., 10 seconds for an interactive request; **example only**, not a standard.
- Maximum retries per time window or as a ratio of original traffic.
- Concurrency limits and per-attempt timeouts.
- Time reserved for handling/reconciliation after an unknown outcome.

A retry must not begin if the wait plus expected runtime already exceed the **deadline**. Background tasks may have longer deadlines, but distinguish an HTTP call deadline from a job lifecycle.

### 11.4. Multi-Layer Retries Cause Amplification

Example:

```text
Client retries up to 3 attempts
  └─ API gateway retries up to 3 attempts
       └─ Service A retries DB/service B up to 3 attempts
            → up to 3 × 3 × 3 = 27 attempts at the deep layer
```

This is the theoretical multiplication bound when every layer replays all attempts. Real counts may be lower, yet the issue remains. Designate **which layer owns retries**, propagate deadlines and limits, restrict per-hop retries, and apply circuit breakers/backpressure appropriately.

Stop retrying when the dependent system clearly indicates **it can no longer serve** and additional attempts only worsen the problem. A circuit breaker can temporarily block requests to a severely failing dependency; upon recovery, reopen cautiously with bounded probe policies.

## 12. Decision Model Before Every Retry

A safe decision can follow this flowchart:

```mermaid
flowchart TD
  A["Received error or no response"] --> B{"Deadline / retry budget remaining?"}
  B -->|No| X["Stop, return appropriate state/error"]
  B -->|Yes| C{"Recoverable by retrying?"}
  C -->|No| Y["Stop; fix input/auth or handle business rule"]
  C -->|Yes| D{"Is repeating the operation safe?"}
  D -->|Safe/idempotent and properly implemented| E["Apply Retry-After, backoff, jitter"]
  D -->|Has idempotency key + downstream guarantee| E
  D -->|Unclear if effect occurred| F["Query status/reconcile first"]
  F -->|Already completed| G["Use finalized result; do not recreate"]
  F -->|Verified unprocessed| E
  F -->|Still unclear| H["Stop auto-retry; mark unknown/reconcile"]
  E --> I["Retry same intent within limits"]
```

Whether an error is "recoverable" must consider **HTTP status, business error code, and the dependent system**, not just a lookup table of 5xx statuses.

### 12.1. Concise Rules for SDKs

Requests can be grouped into three categories:

| Group | Condition | Strategy |
|---|---|---|
| **A — Safe to repeat** | GET/HEAD with true safe semantics; PUT/DELETE with true idempotent semantics or equivalent protection | Bounded retry of transient errors |
| **B — Safe to repeat with same intent** | Non-idempotent POST/PATCH with an idempotency contract and cross-downstream deduplication | Retry with same key/fingerprint; if unknown, poll/reconcile |
| **C — Never auto-repeat** | POST/PATCH incrementing counters, transferring funds, sending notifications without deduplication; or uncertain state | Stop, check outcome, or require intervention |

Never let a client **promote an operation from Group C to Group B** simply by adding an `Idempotency-Key` header if the server does not enforce it.

## 13. Controlled Retry SDK Pseudocode

The snippet below illustrates the **decision framework**, not a production HTTP library. `sendOnce`, `classifyBusinessError`, and `confirmOutcome` must be implemented per the specific API.

```javascript
async function executeWithRetry(request, policy) {
  const startedAt = monotonicNowMs();
  let attempt = 0;

  while (attempt < policy.maxAttempts) {
    attempt += 1;

    if (monotonicNowMs() - startedAt >= policy.deadlineMs) {
      return { kind: "deadline_exceeded" };
    }

    let outcome;
    try {
      outcome = await sendOnce(request, {
        timeoutMs: policy.perAttemptTimeoutMs
      });
    } catch (error) {
      outcome = classifyTransportError(error);
    }

    if (outcome.kind === "success") {
      return outcome;
    }

    if (!isPotentiallyTransient(outcome, policy)) {
      return outcome;
    }

    // Method + business semantics, not just status.
    if (!policy.safeToRepeatSameIntent) {
      return await confirmOutcomeOrReturnUnknown(request, outcome);
    }

    if (attempt >= policy.maxAttempts) {
      return outcome;
    }

    const retryAfterMs = parseSupportedRetryAfter(outcome.headers);
    const exponentialCap =
      Math.min(policy.maxDelayMs, policy.baseDelayMs * Math.pow(2, attempt - 1));
    const jitterMs = Math.random() * exponentialCap;

    // If Retry-After specifies a wait boundary, do not retry before it.
    const delayMs = Math.max(retryAfterMs ?? 0, jitterMs);

    if (monotonicNowMs() + delayMs - startedAt >= policy.deadlineMs) {
      return { kind: "deadline_exceeded", lastOutcome: outcome };
    }

    await sleep(delayMs);
  }

  return { kind: "retry_budget_exhausted" };
}
```

The code captures key invariants but is **not production-complete**:

- `safeToRepeatSameIntent` must come from trusted contract configuration, not an arbitrary client flag.
- `request` must have a byte/semantically replayable body and preserve the idempotency key when used.
- `monotonicNowMs` is the runtime's monotonic clock, avoiding system clock jumps.
- `parseSupportedRetryAfter` must support valid delay-seconds/HTTP-dates and bound values.
- Per-attempt timeout must be capped by remaining deadline; the pseudocode only shows total duration limiting at a simplified level.
- `confirmOutcomeOrReturnUnknown` must use API-supported status/reference/reconciliation, never blindly resending unsafe operations.
- Real implementations must add cancellation, parser errors, metrics, tracing, and secure logging.

Never design an SDK that receives `422` and retries with mutated payloads under the same intent; changing business parameters is **a new decision**, controlled by the client/user.

## 14. Mistake: Retrying by Mutating Data or Changing the Key

A common scenario:

```text
POST /payments, key=K1, amount=450000 -> timeout
POST /payments, key=K2, amount=450000 -> timeout
POST /payments, key=K3, amount=450000 -> 201
```

If the server processes all three requests, the client may have just created three transactions. Changing the key on each attempt turns the attempts into **three independent intents** from the idempotency store's perspective.

Proper rules:

- Generate the key **once per business intent**.
- Keep business-meaningful data identical across retries.
- On `409 in-progress`, wait/poll/retry with **the same key**.
- On key/payload mismatch, stop and handle the discrepancy; do not mask it by generating a new key.
- If TTL expires while the outcome is unclear, reconcile by business reference rather than assuming "it's been too long so it didn't run."
- Use unique business references when deduplication is needed beyond key TTL.

Idempotency keys do not replace business invariants such as "each order can only be charged this amount once," unique constraints, or reconciliation with the payment system.

## 15. Batches, Partial Success, and Per-Item Retries

A batch of 50 records may have 45 succeed and 5 fail. If the client retries the entire batch without per-item idempotency in the backend, it might re-apply the 45 succeeded records.

Distinguish:

| Batch policy | Meaning | Retry |
|---|---|---|
| **Atomic** | All items commit or all roll back within guaranteed transaction scope | Can retry whole batch on transient error with proper idempotency |
| **Partial success** | Each item has its own outcome | Retry only failed items, preserving item IDs/keys |
| **Asynchronous job** | Batch accepted and processed over time | Poll job; never create a new job if initial request timed out |
| **Best effort across services** | May yield unclear outcomes or require compensation | Requires reconciliation, per-item states, and stable references |

Example per-item response:

```json
{
  "batchId": "batch_81",
  "items": [
    {"clientItemId": "a", "status": "succeeded", "resourceId": "res_a"},
    {"clientItemId": "b", "status": "retryable_failure"},
    {"clientItemId": "c", "status": "permanent_failure"}
  ]
}
```

This response is only an illustrative business sample; each API must define HTTP statuses, atomicity, and result generation. `retryable_failure` does not mean the client can always retry item b without deduplication or verifying it caused no side effects.

## 16. Designing the Server So Clients Can Retry Correctly

To make retries part of the contract, the backend must supply appropriate data:

1. **Semantically accurate methods/operations**: GET is not used to create transactions; write POST/PATCH have clearly defined effects.
2. **Stable error codes**: distinguish bad data, auth, business conflict, in-progress, overload, and unknown outcome.
3. **Idempotency where needed**: key, scope, fingerprint, TTL, replay/in-progress/mismatch, and reconciliation.
4. **Status endpoint/reference**: allow looking up outcomes after timeouts on long or async operations.
5. **Quotas and Retry-After**: define rate limits, backlogs, and wait durations.
6. **Transaction/outbox**: avoid committing side effects without saving the identifier/response.
7. **Preconditions**: support ETag/If-Match or versions to protect concurrent updates.
8. **Observability**: request ID, business ID, idempotency key hash/metadata as needed, retry count, and final outcome — without logging raw secrets.

### 16.1. Persisting Results After Commit

A severe backend bug:

```text
charge_payment()
return 500 because logging/response serialization failed
```

If the client sees `500` and resends an unprotected POST, it can double-charge. The backend must finalize and durably record effect state, decouple business outcome persistence from HTTP response delivery, and provide lookup/reconciliation.

When calling external services, a local transaction **does not guarantee** the external transaction rolled back; provider idempotency/references, outbox, safe retry workers, and unknown-state investigation procedures are needed.

### 16.2. Original Intent Result Differs from Current State

Suppose an order-creation POST succeeded and stored response `status="pending_payment"`. A webhook later updates the order to `paid`. When the client retries with the same key, the API may **replay the original creation result** and advise calling GET for the latest state. Do not interpret replaying the stored body as the transaction re-executing or the latest state not existing.

## 17. Security and Reliability of Retry Policies

Retries increase traffic and thus form an abuse surface:

- **Rate limit/quota** per trusted identity/tenant; prevent clients from minting unlimited new keys.
- **Concurrency limits** for downstream services and preventing retry storms.
- **Authorization on replay**: keys are not passwords; never return another caller's or tenant's data simply because they presented the key.
- **Never leak secrets to another origin** via redirects or failovers. Retries must never downgrade TLS or skip certificate checks.
- **Replayable bodies**: for streams/uploads, if partially read, recreate the payload accurately within byte limits; never retry with a truncated body.
- **Deadline propagation**: layers must not extend processing time beyond caller capacity.
- **Safe auditing**: log request ID, attempt, error code, and classification; never log Authorization headers, payment tokens, or full bodies.

A client deliberately minting hundreds of different idempotency keys is no longer "retrying the same intent"; those are distinct intents to the store. The server still needs business constraints, quotas, and abuse detection.

## 18. Test Suite for Retry Policies

Testing does not merely check whether the SDK makes a second call; it must verify **actual effects** in the DB and external systems.

| Test case | Setup | Expected |
|---|---|---|
| GET and temporary 503 | First 503, second 200 | Retries with backoff, within budget |
| GET and terminal 404 | Resource truly absent | Does not retry endlessly |
| GET polling job | Job in processing state | Polls per policy until terminal state or deadline |
| PUT and timeout | Same URI/body, server commits before lost response | No duplicate business effect created |
| Repeated DELETE | First succeeds, second 404 | Desired postcondition holds; SDK handles status per contract |
| PATCH setting value | Repeat same change in valid state | No unintended updates |
| PATCH incrementing counter | First commits, client times out | Does not double-increment if lacking idempotency; otherwise stops/reconciles |
| Order POST with key | Two requests same K/P, one response lost | Single order only, replays exact ID |
| Duplicate POST different payload | Same K but P differs from Q | Returns mismatch, creates no new operation |
| Payment provider timeout | Provider committed, API missed response | No second charge; reconciles |
| 409 in-progress | First request still running | Retry/poll with same key, no new key issued |
| 409 business conflict | Order already closed | Does not retry verbatim |
| 412 If-Match | Resource version changed | Re-GETs and resolves conflict, does not drop header |
| 429 Retry-After | delay-seconds header | Does not retry before supported wait time |
| 503 HTTP-date Retry-After | Future timestamp | Parses UTC/clock accurately within deadline |
| 502/504 after commit | Gateway timeout while backend completes | No second side effect created |
| 401/403 | Invalid token or insufficient permissions | Does not bulk-retry verbatim requests |
| 400/422 | Invalid schema or business rule | Does not retry without fixing |
| Circuit breaker | Dependency fails persistently | Stops retries per policy, prevents traffic storm |
| Deadline | Retry wait exceeds total budget | Stops without issuing new attempt |
| Multi-layer | Client, gateway, service all have retries | Does not amplify beyond end-to-end budget |
| Partial batch | Some items succeed, some fail | Does not reprocess already-succeeded items |
| Streaming body | Upload body already consumed | Retries only when payload can be safely replayed |
| Revoked permission | Client retries after losing access | Does not replay unauthorized data |
| TLS error | Wrong hostname/certificate | Does not disable TLS to retry |
| Chaos test | Cut network before/after commit in test env | No duplicates, unknown states tracked |

### 18.1. What Metrics to Observe?

Track by operation, client group, and dependency:

- Retry attempts per original request; retry amplification ratio.
- Error rates for 429/502/503/504, timeouts, and circuit breaker opens.
- Latency percentiles, backoff wait durations, and deadline exceedances.
- Idempotency key hits, key mismatches, in-progress responses, and replays.
- Unknown outcomes needing reconciliation, time to verify outcome.
- Actual side effects: orders, charges, notifications, inventory transactions.
- Duplicate business reference errors, deadlock/serialization conflicts, and outbox/job backlogs.

Metrics show whether **retries are recovering transient failures or worsening an incident**. Never increase attempt counts just because retry success rate looks good if downstream load or total latency already breaches SLOs.

## 19. Common Design Mistakes

**"Always retry POST on 5xx."** `500` or `504` can occur after the server commits. Idempotency and outcome verification are required.

**"GET can always retry forever because it's safe."** GET still requires deadlines, quotas, and backoff to avoid load storms.

**"408/429/503 has Retry-After so POST is definitely safe."** A timing header does not prove the operation never happened.

**"Connection timeout means server rolled back."** Client timeout and server commit are independent events.

**"Each retry must use a new key."** For the same intent, changing keys breaks deduplication.

**"Switching POST to PUT solves everything automatically."** Actual endpoint semantics and external effects must still be idempotent; PUT does not magically make providers transactional.

**"PATCH can always be retried because it's a partial update."** A counter-incrementing PATCH can double the change.

**"On 412, strip If-Match and resend."** That risks overwriting someone else's update.

**"404 is always transient."** Exceptions must be explicitly published by the API; never retry genuinely nonexistent or unauthorized resources.

**"Add retries at every layer to be safe."** Nested retries multiply traffic and amplify overload.

**"Only check the HTTP status."** You need business error codes, job states, key scope, side effects, and authorization checks.

**"Retry succeeded means no duplicate transaction."** Reconcile actual side-effect counts, not just 2xx response counts.

## 20. Practice Scenario: Orders, Inventory, and Email

An ordering system integrates three operations:

- `GET /v1/catalog/items` to load the catalog.
- `POST /v1/orders` to create an order and reserve stock.
- `POST /v1/notifications/send` to send a confirmation email.

Suppose the gateway occasionally returns `504` and the email service can time out after receiving a request.

**Questions:**

1. Catalog GET returns `503`; how should it be handled?
2. Order-creation POST times out after the DB may have committed; should a new key be created?
3. Email POST times out; can the raw request simply be resent?
4. If the server returns `409 ORDER_ALREADY_CONFIRMED`, should it retry?
5. If job-status GET returns `processing` for 30 seconds, should another POST create a new job?

**Suggested answers:**

1. Can retry GET with backoff/jitter, `Retry-After` if present, and deadline; apply caching/quotas where suitable.
2. No. Keep the key for the same intent; look up/replay/reconcile per contract.
3. Only if there is a message ID/idempotency and a way to check whether the notification was sent; otherwise unknown outcome requires inspection.
4. Do not retry verbatim when it is a terminal business conflict; update UI state or follow another workflow.
5. No. Poll status per policy and stop on completion or deadline expiry.

This scenario shows that **the same timeout error yields different decisions depending on business effects**.

## 21. Pre-Release Checklist for Retry Policies

- [ ] Classified endpoints by safe/idempotent/unsafe **and verified actual business semantics**.
- [ ] No side effects caused via GET/HEAD violating HTTP expectations.
- [ ] Have a transient/permanent/unknown error table differentiated by business codes.
- [ ] Client handles post-commit timeouts as unknown outcomes without assuming rollback.
- [ ] Non-idempotent POST/PATCH with side effects retry only with deduplication or reconciliation contracts.
- [ ] Idempotency keys are reused for the same intent with identical payload/fingerprint; mismatches rejected.
- [ ] Server implements atomic claims, replays, and cross-downstream side-effect protection where needed.
- [ ] Clear client behavior for `409 in-progress`, `409 business conflict`, and `412 precondition`.
- [ ] `429`, `503`, and `Retry-After` interpreted properly, never treated as guarantees of safe retry.
- [ ] Exponential backoff, jitter, max attempts, deadline, and retry budget in place.
- [ ] Single retry owner or end-to-end budget prevents traffic amplification.
- [ ] Circuit breakers/backpressure and concurrency limits per dependency.
- [ ] Client never replays incomplete stream bodies or forwards credentials to other origins.
- [ ] Batches and jobs support per-item or per-batch status and idempotency/reconciliation.
- [ ] Status endpoint/reference available for long operations and uncertain outcomes.
- [ ] Authorization and tenant scoping enforced even on replayed results.
- [ ] No tokens, passwords, or sensitive payment data logged during retries.
- [ ] Tests cover lost responses before/after commit, provider timeouts, and concurrent races.
- [ ] Metrics distinguish helpful recovery retries from overload-causing or duplicate-creating retries.
- [ ] Retry behavior published in OpenAPI/SDK docs along with deadlines and error policies.

**Conclusion:** An error should only be retried when it is **potentially recoverable** and **repeating is safe under business semantics**. HTTP methods give the starting point; error codes and status details explain the cause; idempotency keys, preconditions, transactions, and reconciliation prevent duplicate side effects. Retry budgets, backoff, and observability ensure the solution improves reliability rather than creating new incidents.

### Reference Standards

- **RFC 9110 — HTTP Semantics**, safe/idempotent methods, `408`, `409`, `412`, `502`, `503`, `504`, and `Retry-After`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6585 — Additional HTTP Status Codes**, `429 Too Many Requests`: https://www.rfc-editor.org/rfc/rfc6585
- **RFC 8470 — Using Early Data in HTTP**, `425 Too Early` and replay risks: https://www.rfc-editor.org/rfc/rfc8470
- **RFC 9457 — Problem Details for HTTP APIs**, error codes and extensions: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching**, distinguishing response caching from application retry/replay: https://www.rfc-editor.org/rfc/rfc9111
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**, retry amplification risks and resource limits: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
