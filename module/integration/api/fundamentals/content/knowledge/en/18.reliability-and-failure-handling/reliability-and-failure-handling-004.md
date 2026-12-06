# Designing Bounded Retries with Exponential Backoff and Jitter

A sales application calls the warehouse API to create a stock reservation. The first call receives `503 Service Unavailable` because the warehouse system is failing over across regions. If the client resends immediately, and thousands of other clients do the same, the freshly recovering API can be hit by a **larger wave of traffic than the original load**, staying overloaded. Yet if clients never retry, a transient glitch lasting a few hundred milliseconds ruins many orders that could have succeeded.

**Retry** means resending an operation after an error or missing outcome. **Exponential backoff** progressively increases the wait interval between attempts. **Jitter** adds randomness so clients do not all retry at the exact same moment. All three only help when paired with **attempt caps, total duration limits, resource budgets, and operation safety conditions**.

This lesson belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Per the module's goal, APIs are designed as **communication contracts between systems**: from request–response, HTTP, and data exchange to errors, security, reliability, performance, and compatibility. Therefore, this lesson does not just present a wait formula; it designs a **mutually understood retry policy** that can be implemented, tested, and monitored.

The URLs, durations, ratios, thresholds, codes, and examples below are **illustrative choices**, not mandatory defaults of HTTP or every provider. Real endpoints must publish their retry rules in the API contract aligned with business risk.

## 1. What Problems Does Retry Solve, and What Does It Not Solve?

Integrated systems can encounter **transient** failures:

- A TCP connection drops before full data is transmitted.
- A reverse proxy returns `502 Bad Gateway` while upstream restarts.
- A service returns `503 Service Unavailable` during brief overload.
- A client hits rate limiting and receives `429 Too Many Requests`.
- A request times out due to slow networking or queued overload.
- A replica has not yet seen new data under eventual consistency, if the endpoint **has an explicit retry contract for this case**.

In appropriate situations, retries can turn failure into success **without forcing the user to act again**. However, retries cannot fix:

- Rejected credentials, insufficient permissions, or misconfigured endpoints.
- Request payloads failing validation or business rules.
- An `If-Match` precondition that failed because the resource version changed.
- A deterministic bug, schema error, or prolonged dependent service outage.
- Side effects that already committed while the response was lost: blind resending can **duplicate** the operation.

**The fact that an error can be transient does not mean the request is always safe to retry.** You must examine both the **cause of the error** and **operation semantics**.

### 1.1. Goals of a Retry Policy

A solid retry policy must answer six questions:

1. **When to retry?** Classify HTTP outcomes, network errors, and business errors.
2. **Which operations to retry?** Are the method and endpoint idempotent or protected by idempotency?
3. **How long to wait?** Progressive backoff, jitter, and server-provided `Retry-After`.
4. **When to stop?** `maxAttempts`, whole-operation deadline, quotas, and retry budget.
5. **What to preserve across attempts?** The same logical operation, request payload, and `Idempotency-Key`.
6. **How to measure and tune?** Telemetry, final error rates, recovery rate, total load, and user experience.

Never implement retries with a naive "`catch` error and call again" block because it answers none of these questions.

## 2. Running Scenario: Creating a Reservation When the Warehouse API Is Overloaded

Request to create a stock reservation:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 1c77f118-efdd-466d-9dcf-d90da24ab95b

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 3}]
}
```

Suppose the provider **publishes** that the endpoint supports `Idempotency-Key`, stores results scoped by tenant/client/operation, and prevents duplicate reservations within the specified window. Initially, the API rejects work due to overload:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "detail": "May retry according to published retry policy."
}
```

`Retry-After: 2` is a **hint to wait at least roughly two seconds** before trying again per response semantics, not a guarantee that the next request will succeed. With an overall operation deadline that only has one second left, the client **should stop**, rather than ignoring the wait to "squeeze in one more try."

After an allowed retry:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

If the `201` response is lost, the client still uses the **same idempotency key and equivalent payload** on retry, because server state may already have committed. Never change keys on every network timeout.

### 2.1. One Attempt Does Not Necessarily Equal One Transaction

A request may traverse gateway, service, database, and queue. When the client loses connection, we cannot be sure which layer stopped processing. Therefore:

| What client sees | What may actually happen | Can retry immediately? |
|---|---|---|
| Connection never established | Usually server did not receive the request, though inspect specific stack/proxies | Possibly, if operation and retry policy permit. |
| Timeout reading response | Server may not have processed, be processing, or **have committed** | Only safe to retry with idempotency/side-effect protection or reconciliation. |
| HTTP `503` from gateway | Upstream may not have received or partially processed | Never assume "definitely uncommitted." |
| HTTP `429` | Hit a rate limit at some layer | Honor wait time/quota; do not open extra retry streams. |
| HTTP `201` | Contracted success achieved | **Stop retrying**; never resend just to "be extra sure." |

## 3. Selecting Which Errors May Be Retried

### 3.1. HTTP Status Classification

| Status/situation | Retryable? | Caution rule |
|---|---|---|
| `408 Request Timeout` | Conditional | Server did not receive full request in time; still evaluate idempotency and deadline. |
| `429 Too Many Requests` | Usually conditional | Honor `Retry-After` if present, avoid adding pressure. |
| `500 Internal Server Error` | Only if contract allows and error is likely transient | Not every `500` is transient; side-effect outcome may be unclear. |
| `502 Bad Gateway` | Usually conditional | May be brief upstream failure; request may have been processed. |
| `503 Service Unavailable` | Usually conditional | Honor `Retry-After`, load shedding, and circuit breakers. |
| `504 Gateway Timeout` | Conditional | Upstream may have committed; do not blindly retry `POST`. |
| `400 Bad Request` | Usually **no** | Request syntax needs fixing. |
| `401 Unauthorized` | Do not retry verbatim with stale credentials | May run a **separate**, bounded credential refresh/reissue flow then resend if safe. |
| `403 Forbidden` | Usually **no** | Insufficient permissions; waiting milliseconds will not fix authorization. |
| `404 Not Found` | **No** by default | Consider only when API publishes eventual consistency/dedicated polling. |
| `409 Conflict` | **Depends on error code** | Business conflicts usually need intervention; `IDEMPOTENCY_OPERATION_IN_PROGRESS` may retry per contract. |
| `412 Precondition Failed` | Do not retry verbatim | Must re-read resource/ETag and resolve conflict. |
| `422 Unprocessable Content` | Usually **no** | Fix validation or request semantics. |
| `501 Not Implemented` | **No** | Server lacks feature support; backoff will not fix it. |
| `2xx` success | **No** | Complete or advance to next workflow step per contract. |

This table is a **suggested policy**, not a rule saying "all `5xx` are retryable." Providers may emit stable application error codes for finer classification, but **codes must never override security or idempotency semantics**.

### 3.2. Network and TLS Errors

| Error | Handling |
|---|---|
| Connect timeout or connection reset before sending complete request | May be transient; apply limits and policy. |
| Read timeout waiting for response | Outcome may be **unclear**; guard against duplicate side effects. |
| Temporary DNS timeout | Bounded retry possible; check DNS config and deadline. |
| DNS `NXDOMAIN` or permanently wrong hostname | Do not keep retrying; usually misconfiguration or nonexistent name. |
| TLS certificate hostname mismatch/expired/untrusted CA | **Never** retry as transient; never disable certificate verification to "fix." |
| Request actively cancelled by user or deadline | **Never** retry; honor cancellation. |

Some libraries bundle diverse failures under `IOException` or `NetworkError`. **An overly generic exception name is insufficient to decide on retries.** Separate pre-connect, mid-send, post-send, and security-configuration errors wherever the platform allows.

### 3.3. Classifying by Application Error Code

For example, a contract may publish:

```json
{
  "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "status": 503,
  "retryable": true
}
```

In this example, `retryable` is an **extension field** defined by the application, not an HTTP or RFC 9457 guarantee. Even when this code is retryable, the client must still check **logical operation, `Idempotency-Key`, deadline, and budget**.

Conversely:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "status": 409,
  "retryable": false
}
```

should not be retried indefinitely hoping stock refills automatically; that is normally a business outcome requiring quantity/warehouse changes or user interaction.

### 3.4. Retry a Special `404` Only Under Contract

An eventual-consistency API may return `404` before a newly created resource becomes visible on a replica. If the provider **explicitly states** that `GET /operations/{id}` may not find the job during propagation and gives a polling window, the client can run bounded polls.

Do not apply this exception to every `404` endpoint because it generates needless traffic and can mask routing or permission bugs. **Job-status polling** is a contracted workflow, not an invitation to retry every "not found" result.

## 4. Operation Safety Preconditions Before Retrying

Retry policy must start from **operation semantics**, not status alone.

| Operation | Risk on resend | Typical appropriate policy |
|---|---|---|
| `GET /v1/products` | Reads data, no intended side effects | Can retry transient failures within limits; still consider cost, cache, and deadline. |
| `HEAD /v1/products/42` | Fetches metadata only | Similar to GET if implementation honors semantics. |
| `PUT /v1/products/42` same representation | HTTP idempotent on intended effect | Can retry when appropriate, checking conditional updates and unintended side effects. |
| `DELETE /v1/reservations/42` | HTTP idempotent on intended effect | Can retry, though response may vary and workflow must verify state. |
| `POST /v1/reservations` | May duplicate record/stock hold | Retry after timeout only if provider implements contracted idempotency/business uniqueness/reconciliation. |
| `POST /v1/payments/capture` | May capture funds multiple times | Needs provider idempotency key, business reference, and outcome reconciliation. |
| `PATCH /v1/inventory` increment quantity | May add twice on repeat | Never blindly retry without side-effect protection. |
| `POST /v1/emails/send` | May send duplicate emails | Needs message/operation ID deduplication or published duplicate possibility. |

**An idempotent HTTP method does not mean every real implementation is completely free of duplicate side effects**: for instance, a service might emit an event or notification every time it receives `PUT`, which is a bug or behavior that must be handled per business contract. Conversely, `POST` can become retry-safe when the provider **actively** ensures the same logical attempt never duplicates side effects.

### 4.1. Retrying with the Same `Idempotency-Key`

For a key-supporting reservation creation endpoint:

```text
Attempt 1: key=K, payload=B, client=sales-web, tenant=A
Attempt 2: key=K, payload=B, client=sales-web, tenant=A
Attempt 3: key=K, payload=B, client=sales-web, tenant=A
```

All three requests must be seen by the provider as **one logical operation** within the published namespace and retention period, not three new orders. Never generate a new key for each retry.

If the client changes `quantity` from 3 to 5, that is **different content**: under a fingerprinted key contract, the server must reject reuse or require a new key for a new operation. Do not use idempotency keys to replace **`If-Match`/ETag** for concurrent update control.

### 4.2. Unclear Outcomes Require Reconciliation

When a `POST` to a payment provider times out after sending, the client cannot tell whether funds were captured. Safe measures include:

- Using the provider idempotency key across retries within published retention.
- Querying status via transaction ID/business reference before issuing a new command.
- Having a `PENDING/UNKNOWN_OUTCOME` workflow with reconciliation, avoiding rushing to report "definitely failed."
- Recording events/audits based on confirmed side effects, not HTTP request counts.

**Exponential backoff cannot fix duplicate charges on its own.** Slower retry rates only make the bug harder to reproduce without removing its root cause.

## 5. Exponential Backoff: Progressively Increasing Wait Times

Instead of resending immediately after each error, increase the wait between attempts:

\[
d_k = \min(d_{\max},\ d_0 \times 2^{k-1})
\]

Where:

- \(k\) is the **retry sequence number**, starting at 1. **The initial send is not counted as a retry**.
- \(d_0\) is the base delay, e.g., 250 milliseconds.
- \(d_{\max}\) is the backoff cap, e.g., 4,000 milliseconds.
- \(d_k\) is the **nominal delay before the \(k\)-th retry**, before applying jitter or `Retry-After`.

### 5.1. Example with `d0 = 250 ms` and `dmax = 4,000 ms`

| Send | Type | Wait before sending |
| --- | --- | --- |
| 1 | Initial attempt | 0 ms |
| 2 | Retry 1 | `min(4000, 250 × 2⁰) = 250 ms` |
| 3 | Retry 2 | `min(4000, 250 × 2¹) = 500 ms` |
| 4 | Retry 3 | `min(4000, 250 × 2²) = 1,000 ms` |
| 5 | Retry 4 | `min(4000, 250 × 2³) = 2,000 ms` |
| 6 | Retry 5 | `min(4000, 250 × 2⁴) = 4,000 ms` |
| 7 | Retry 6 | `min(4000, 250 × 2⁵) = 4,000 ms` |

At retry 5, the delay hits the cap so it **stops growing unboundedly**. However, a delay cap alone **is not enough to bound total time**, because a client could keep retrying forever every 4 seconds. You must have `maxAttempts` and a deadline.

### 5.2. Do Not Confuse Attempt Count with Retry Count

If the application contract says:

```text
maxAttempts = 4
```

that means **1 initial attempt + up to 3 retries**, not 4 retries after the initial request. Standardize naming across code, configs, telemetry, and docs to prevent off-by-one or doubled send counts.

### 5.3. Why Is Exponential Backoff Better Than Immediate Retries?

Backoff gives the server and dependencies time to:

- Drain existing backlogs.
- Recover from load shedding, deploys, failovers, or network hiccups.
- Reduce redundant requests during prolonged outages.
- Prevent clients from tying up sockets/workers in tight failure loops.

Yet **if every client uses the exact same formula from the exact same failure instant**, they can still synchronize retries at 250 ms, 500 ms, 1 s... This is why jitter is needed.

## 6. Jitter: Preventing Many Clients from "Waking Up" Together

Suppose 10,000 clients receive `503` at 10:00:00 and use a fixed 1-second backoff. One second later, **all 10,000 requests can hit simultaneously**. Before recovering, the service is pushed right back into overload.

**Jitter** introduces random variance across clients. It is not "waiting longer to be safe," but **spreading retry timestamps** to flatten synchronized load spikes.

### 6.1. Full Jitter

With nominal delay \(d_k\):

\[
\mathrm{wait}_k \sim \mathrm{Uniform}(0,\ d_k)
\]

For example, retry 3 has \(d_3 = 1,000\) ms: randomly sample a value in **0–1,000 ms**. Across a large client population with independent randomness, retry times distribute more smoothly than everyone waiting exactly 1,000 ms.

**Pros:** simple to understand, spreads synchronization well; usually a sound default.

**Note:** full jitter can yield values near 0. If operational policy requires a minimum delay, or the server sends `Retry-After`, that constraint must be respected.

### 6.2. Equal Jitter

A variant that retains at least half the backoff:

\[
\mathrm{wait}_k = \frac{d_k}{2} + \mathrm{Uniform}\left(0,\frac{d_k}{2}\right)
\]

With \(d_k = 1,000\) ms, delay falls in **500–1,000 ms**. This avoids overly tight retries, though dispersion is lower than full jitter and waits may be longer in specific scenarios.

### 6.3. Decorrelated Jitter

A variant factoring in the previous delay:

```text
previous = baseDelay
next = min(capDelay, randomUniform(baseDelay, previous * 3))
previous = next
```

It generates intervals varying from the prior wait, which can fit certain workloads. However, this is **not a fixed doubling exponential sequence**; you must test distribution, caps, minimums, and multi-client failure waves.

### 6.4. Comparing the Strategies

| Strategy | Illustrative formula | Characteristics | Caveats |
| --- | --- | --- | --- |
| **No jitter** | `wait = d_k` | Predictable, but clients synchronize easily | Should not be default for large client populations. |
| **Full jitter** | `U(0, d_k)` | Strong dispersion, can produce very short waits | Combine with floor/`Retry-After` and quotas as needed. |
| **Equal jitter** | `d_k/2 + U(0, d_k/2)` | Has a floor, fewer overly early retries | Less dispersion than full jitter. |
| **Decorrelated jitter** | `min(cap, U(base, 3 × previous))` | Does not depend solely on retry index | Requires state tracking, testing, and clear explanation. |

**Do not mix up variant names.** "Exponential backoff with jitter" is a family of policies; client SDKs and servers must specify **the variant, base, cap, max attempts, and `Retry-After` handling**. Switching full jitter to equal jitter changes traffic shapes during incidents.

### 6.5. Example Full Jitter Ranges

Assume base 250 ms and cap 4,000 ms:

| Retry | Nominal backoff | Possible full jitter |
| --- | ---: | ---: |
| 1 | 250 ms | From 0 to 250 ms |
| 2 | 500 ms | From 0 to 500 ms |
| 3 | 1,000 ms | From 0 to 1,000 ms |
| 4 | 2,000 ms | From 0 to 2,000 ms |
| 5 | 4,000 ms | From 0 to 4,000 ms |

**The table is not an exact prediction of next-attempt timing.** Intervals show the sampling range; actual values vary per random draw.

## 7. `Retry-After`: When the Server Asks to Wait, Clients Must Cooperate

`Retry-After` is an HTTP header indicating **how long to wait before making a follow-up request** in appropriate responses. It can be:

- **`delay-seconds`:** a non-negative integer number of seconds, e.g., `Retry-After: 3`.
- **`HTTP-date`:** an absolute date/time in HTTP format, e.g., `Retry-After: Fri, 27 Nov 2026 10:00:05 GMT`.

Providers may send `Retry-After` on `503`, `429`, and certain other responses per HTTP semantics. Never assume every `5xx` response includes this header.

### 7.1. How to Combine with Jitter?

Suppose full jitter picks 300 ms while the server asks to wait 2 seconds. The client **must not** resend after 300 ms. A conservative policy:

```text
computedBackoff = fullJitter(backoffForRetryIndex)
serverNotBefore = parseValidRetryAfter(response)  // if present
wait = max(computedBackoff, serverRequiredDelay)
```

To reduce clients retrying simultaneously right when `Retry-After` expires, you can **add small positive jitter after the minimum threshold** or spread attempts in a window **after** that boundary; never apply negative jitter to send earlier than requested. The strategy must be documented and respect the deadline.

**The client's own backoff cap does not authorize violating a larger `Retry-After`.** If the server asks to wait 20 seconds while client max delay is 4 seconds, the client must **wait until the valid threshold if the deadline allows**, or **stop retrying**; never retry at 4 seconds.

### 7.2. Handling HTTP-Date `Retry-After`

With an absolute date, the client computes wait time using an appropriate clock; it can reference the response `Date` when available and trusted, accounting for clock skew. If the header is invalid, never let a parser bug turn it into a negative or infinite wait.

Recommended behavior:

1. Parse only **valid formats** per HTTP-date/delay-seconds.
2. Reject negative numbers, malformed strings, or absurd durations per policy.
3. For timestamps in the past, the header's minimum wait has elapsed; still apply client backoff and budgets.
4. If `Retry-After` cannot be trusted/parsed, fall back to **local backoff policy** and log without sensitive details.
5. If the header requires waiting past the **remaining deadline**, stop with the last error/deadline info rather than bypassing the header.

### 7.3. `Retry-After` Is Not Proof That Retry Is Safe

The server may return `Retry-After`, yet for a `POST` with side effects whose outcome is unclear, the client still needs idempotency/reconciliation. The header only hints at **timing**, not proof the operation rolled back.

### 7.4. Servers Should Emit Consistent Signals

A provider can return:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/rate-limit-exceeded",
  "title": "Request rate limit temporarily exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
```

Wait durations and quotas should reflect the **limit scope** (tenant, client, token, or route per contract) and avoid leaking sensitive details about other callers. Not every API must emit extra rate-limit headers; if `RateLimit`-related fields are included, publish the exact version/semantics supported by both sides.

## 8. Four Essential Limits: Attempts, Timeout, Deadline, and Retry Budget

A retry policy must not live forever. Configure simultaneously:

| Limit | Answers the question | Illustrative example |
| --- | --- | --- |
| `maxAttempts` | Maximum total sends? | 4 = one initial attempt and up to three retries. |
| `perAttemptTimeout` | How long may each HTTP attempt take? | 1,500 ms, capped further by remaining time. |
| `operationDeadline` | Maximum time for the entire operation including waits and attempts? | 6,500 ms from start. |
| `retryBudget` | How many extra retry requests may the whole system spend? | Dedicated retry quota per service/client/tenant, tuned by load. |

Illustrative configuration:

```yaml
retryPolicy:
  maxAttempts: 4
  baseDelayMs: 250
  maxBackoffMs: 4000
  jitter: full
  perAttemptTimeoutMs: 1500
  operationDeadlineMs: 6500
  honorRetryAfter: true
  retriableStatuses: [408, 429, 502, 503, 504]
  requireIdempotencyForNonIdempotentOperations: true
```

This is a **client policy**, not a standard configuration file for a specific library. It still requires network error classification, business state checks, safe-method verification, and a retry budget.

### 8.1. Operation Deadline Always Includes Wait Time

With `maxAttempts=4`, do not restart a separate deadline from 0 on each attempt. The deadline starts **before the initial attempt**, encompassing:

```text
initial HTTP request
+ wait before retry 1
+ retry 1 HTTP request
+ wait before retry 2
+ retry 2 HTTP request
+ wait before retry 3
+ retry 3 HTTP request
<= operation deadline
```

If only 300 ms remains before the deadline, do not start an HTTP attempt with a 1,500 ms timeout and let it overrun. Attempt timeouts must be **capped by remaining time**. When a user cancels an operation, pending waits and in-flight requests must also cancel per policy.

### 8.2. Example Where Deadline Stops Retries Before maxAttempts

Suppose the client has 900 ms left before deadline, local backoff is 400 ms, and a valid `Retry-After` asks to wait 2 seconds. **No retry schedule can both respect the server and finish before the deadline**. The client stops with an appropriate outcome, even though only 2 of 4 attempts were used.

This is correct behavior; **`maxAttempts` is a ceiling, not a quota you must try to exhaust**.

### 8.3. Retry Budgets Prevent Mass Overload

Suppose every original request can generate up to three retries. When a dependency fails, traffic into it can nearly quadruple if every client tries to use all attempts. **Per-request caps are not enough to prevent system-wide retry storms**.

You can add:

- **Dedicated token bucket for retries** per app/tenant/route, allowing retries only when tokens remain.
- A **retry-to-original-request ratio** cap so total retries stay within operational budget.
- Circuit breakers/adaptive concurrency to shed load when upstream fails persistently.
- Load shedding, queue limits, and priority policies favoring tasks with sufficient deadline remaining.
- Quotas in the client SDK or gateway; avoid letting every layer independently retry the same failure.

The retry budget threshold is an **operational policy** with no single universally safe ratio. Measure it against traffic patterns and business criticality.

## 9. Retry Storms and Multi-Layer Retry Cascades

A request may travel through:

```text
Browser/Mobile -> BFF -> API Gateway -> Orders Service
                          -> Inventory Service -> Database
```

If the browser, BFF, and Orders Service each retry **three attempts at each layer** for a single underlying failure, one logical operation can trigger up to **3 × 3 × 3 = 27** deep-layer calls in the worst case, excluding load balancer and Inventory SDK retries.

### 9.1. Retry Cascade Diagram

```mermaid
flowchart TD
    C["1 logical operation"]
    A["Browser retries 3 attempts"]
    B["BFF retries 3 attempts / attempt"]
    D["Orders Service retries 3 / attempt"]
    S["Up to 27 calls to dependency<br/>if uncoordinated"]
    C --> A --> B --> D --> S
```

The number 27 illustrates the **amplification ceiling across three layers with three attempts each**. It is not a default setting of any HTTP framework. The key point: independent retries across layers **multiply** load, not just add to it.

### 9.2. Pick One Retry Ownership Point

A pragmatic principle:

> **Define who owns retries for the logical operation**, and let other layers propagate timeouts/deadlines/errors accurately instead of independently auto-retrying.

You can apply:

- **BFF/SDK** runs bounded retries for read-only API calls, while gateway does not auto-retry the same call.
- **Orders Service** owns retries when calling Inventory Service because it understands deadlines/idempotency, while the browser merely polls operation status.
- **Queue workers** handle async retries with their own retry budget; ingress HTTP requests do not hold connections open indefinitely.

In practice, transport and workflow retries may coexist, but **boundaries must be separated**, sharing deadlines/budgets and avoiding uncoordinated multi-layer handling of the same error.

### 9.3. Jitter Disperses Timing, Not Maximum Retry Volume

A system with full jitter reduces bursts yet still generates excessive requests if every client has a high `maxAttempts`. Combine **jitter + attempt caps + deadlines + retry budgets + overload control**. Simply adding random sleep does not solve overload.

### 9.4. Circuit Breakers and Retries Play Different Roles

- **Retry** re-attempts an operation likely to succeed after a transient glitch.
- **Circuit breaker** temporarily stops calling a persistently failing dependency, then allows a small probe volume upon signs of recovery.
- **Timeout/deadline** limits how long a request may wait.
- **Bulkhead/concurrency limit** isolates resources so failures do not spread.

They complement rather than replace one another. A misconfigured circuit breaker can block an already-recovered dependency; signals, open/half-open windows, and closing criteria must be clear.

## 10. Bounded Retry Algorithm Pseudocode

Illustrative algorithm for a client **allowed to retry only operations verified as contract-safe**:

```text
function executeWithRetry(operation, policy, cancellation):
    startedAt = monotonicNow()
    deadline = startedAt + policy.operationDeadline
    lastFailure = none

    for attemptNumber from 1 through policy.maxAttempts:
        cancellation.throwIfCancelled()
        remaining = deadline - monotonicNow()
        if remaining <= 0:
            return DEADLINE_EXCEEDED(lastFailure)

        attemptTimeout = min(policy.perAttemptTimeout, remaining)
        result = sendOneAttempt(operation, attemptTimeout, cancellation)

        if result.isSuccess:
            return result

        lastFailure = result
        if not retryableFailure(result, operation.contract):
            return result
        if not safeToRetry(operation, result):
            return UNKNOWN_OUTCOME_OR_FAILURE(result)
        if attemptNumber == policy.maxAttempts:
            return RETRY_EXHAUSTED(result)
        if not retryBudget.allow(operation.caller, operation.route):
            return RETRY_BUDGET_EXHAUSTED(result)

        retryIndex = attemptNumber  // after attempt 1 comes retry 1
        rawBackoff = min(cap, base * 2^(retryIndex - 1))
        wait = randomUniform(0, rawBackoff)  // full jitter
        wait = max(wait, validRetryAfterMinimum(result) or 0)

        remaining = deadline - monotonicNow()
        if wait >= remaining:
            return DEADLINE_EXCEEDED(lastFailure)
        cancellation.waitOrCancel(wait)

    return lastFailure
```

**Design explanation:**

- `monotonicNow()` measures durations without jumping if the system wall clock shifts.
- HTTP-date `Retry-After` still needs conversion from wall-clock into a duration at receipt time.
- `retryableFailure` inspects **HTTP status, specific exceptions, and application codes**, not catching everything blindly.
- `safeToRetry` verifies **endpoint idempotent semantics or idempotency protection**; on unclear outcomes, reconcile or use a key.
- `retryBudget.allow` must enforce real limits at the proper scope; never a stub returning true.
- `cancellation` must abort **both the HTTP attempt and the wait interval**.
- The final return value is a **definite terminal result or unknown state**, never silently converted into "operation definitely failed" when side effects may have committed.

This pseudocode describes policy, not source code for a specific SDK. Actual implementations must handle resource cleanup, connection pool errors, clocks, cancellation signals, TLS, and telemetry.

## 11. TypeScript Example: Backoff, Jitter, and Deadline Calculation

The TypeScript snippet below illustrates **scheduling helpers**, intentionally decoupled from an HTTP client so readers do not mistake it for a production retry library.

```typescript
type RetrySettings = {
  maxAttempts: number;     // includes initial attempt
  baseDelayMs: number;
  maxBackoffMs: number;
  totalDeadlineMs: number;
};

function fullJitterDelayMs(retryIndex: number, p: RetrySettings): number {
  // retryIndex = 1 for the first retry; never pass 0
  if (!Number.isInteger(retryIndex) || retryIndex < 1) {
    throw new Error("Invalid retry index");
  }
  const exponential = p.baseDelayMs * 2 ** (retryIndex - 1);
  const ceiling = Math.min(p.maxBackoffMs, exponential);
  return Math.random() * ceiling;
}

function equalJitterDelayMs(retryIndex: number, p: RetrySettings): number {
  const ceiling = Math.min(
    p.maxBackoffMs,
    p.baseDelayMs * 2 ** (retryIndex - 1)
  );
  return ceiling / 2 + Math.random() * (ceiling / 2);
}

function allowedToScheduleRetry(
  attemptNumber: number,
  elapsedMs: number,
  waitMs: number,
  p: RetrySettings
): boolean {
  const remainingMs = p.totalDeadlineMs - elapsedMs;
  return (
    attemptNumber < p.maxAttempts &&
    Number.isFinite(waitMs) &&
    waitMs >= 0 &&
    remainingMs > waitMs
  );
}
```

`Math.random()` is used only to **spread retry timing**, never to generate secrets, tokens, or `Idempotency-Key` values. Idempotency key generation requires a platform-appropriate cryptographic random source, such as `crypto.randomUUID()` where supported and per application policy.

### 11.1. Why Checking `remaining > wait` Is Still Not Enough?

Because after waiting, the HTTP attempt still needs time to run. Implementations must compute:

```text
remainingAfterWait = deadline - monotonicNow()
attemptTimeout = min(perAttemptTimeout, remainingAfterWait)
```

If remaining time is too short for a meaningful attempt, policy can stop early. There is no universal minimum threshold; it depends on SLOs, network latency, and side-effect risk.

### 11.2. Safely Parsing `Retry-After`

Example helper **reading relative duration**, not yet handling HTTP-date:

```typescript
function retryAfterSecondsToMs(value: string | null): number | null {
  if (value === null || !/^[0-9]+$/.test(value.trim())) return null;
  const seconds = Number(value.trim());
  if (!Number.isSafeInteger(seconds)) return null;
  return seconds * 1000;
}
```

For full implementation, add a compliant HTTP-date parser, integer/header-size bounds, and clock-skew handling. `null` means **no valid hint from this helper**, not "server allows immediate retry." The client must still apply local backoff.

### 11.3. A TypeScript Retry Loop Should Keep the Request Immutable

```typescript
// Application-layer concept, not a complete fetch implementation.
const operation = {
  method: "POST",
  route: "/v1/reservations",
  idempotencyKey: "1c77f118-efdd-466d-9dcf-d90da24ab95b",
  payload: {
    externalOrderId: "order-1042",
    warehouseId: "WH-HCM",
    items: [{ sku: "SKU-101", quantity: 3 }]
  }
};

// Every attempt uses the same logical operation, key, and payload.
// Only per-HTTP-transmission metadata changes, like trace/request ID.
// Never call another POST with a new key while handling a timeout.
```

In real clients, verify whether a body stream can be **replayed**. A stream body already read once cannot be resent intact; recreate the data source or buffer within safe bounds rather than retrying with an empty body or altered content.

## 12. Example Timeline with Attempts and Overall Deadline

Assume `maxAttempts=4`, `baseDelay=250ms`, full jitter, `deadline=6,500ms`, max 1,500 ms per HTTP attempt. Random values are **illustrative only**:

| Time | Event | Time consumed |
| --- | --- | --- |
| `t=0ms` | Attempt 1 starts | — |
| `t=700ms` | Receives `503` without `Retry-After` | 700 ms |
| `t=700–820ms` | Jitter 1 picks 120 ms (within 0–250 ms) | 120 ms |
| `t=820ms` | Attempt 2 starts | — |
| `t=1,620ms` | Receives `502` | 800 ms |
| `t=1,620–1,920ms` | Jitter 2 picks 300 ms (within 0–500 ms) | 300 ms |
| `t=1,920ms` | Attempt 3 starts | — |
| `t=2,420ms` | Receives `503` | 500 ms |
| `t=2,420–3,020ms` | Jitter 3 picks 600 ms (within 0–1,000 ms) | 600 ms |
| `t=3,020ms` | Attempt 4 starts | — |
| `t=3,470ms` | Receives `201 Created` | 450 ms; **stop** |

Illustrative total time: **3,470 ms**, within the 6,500 ms deadline. This is not a probabilistic promise or guaranteed result: actual runs may see other errors, long `Retry-After` values, exhausted retry budgets, or early timeouts.

### 12.1. Timeline When the Server Asks to Wait Past the Deadline

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Warehouse API
    C->>S: Attempt 1, 5s deadline remaining
    S-->>C: 503 + Retry-After: 10
    Note over C: 10s > 5s remaining
    Note over C: Do not violate Retry-After to retry
    C->>C: Stop with appropriate cause/deadline
```

**Stopping before exhausting all attempts is normal** when server hints, deadlines, or retry budgets disallow another safe attempt.

## 13. Different Policies for Synchronous APIs and Asynchronous Jobs

### 13.1. Synchronous: Latency Budgets Are Usually Short

A browser request displaying total stock may need to respond within a few seconds. One or two short retries on transient errors may fit, yet once the deadline expires, the client should display a "not yet updated" state or product-approved fallback, **never hanging the UI forever**.

Conversely, a reservation-creation endpoint with side effects needs **an idempotency key and clear outcomes**. If synchronous retries run out of time, return an indeterminate state/operation ID per contract for separate tracking rather than recreating requests endlessly.

### 13.2. Asynchronous: Retries Can Span Longer Yet Remain Bounded

An overnight file-import job can use a longer retry schedule, for example:

```yaml
jobRetryPolicy:
  maxAttempts: 7
  baseDelayMs: 1000
  maxBackoffMs: 60000
  jitter: full
  maximumJobAgeMinutes: 30
  deadLetterAfterExhausted: true
```

Still required:

- Stable operation/job ID, deduplication, and worker idempotency.
- Retry budget per worker/tenant/dependency.
- Cap on **job age**, not just delay ceiling.
- Dead-letter queue or explicit terminal failure state once attempts exhaust.
- Entitlement/authorization and sensitive data checks at execution time per policy.
- Distinguishing **permanent** errors so you do not waste 30 minutes waiting pointlessly.

**Job retries are not HTTP retries:** an HTTP `202 Accepted` only says the server **accepted the job**, while the worker has its own lifecycle and outcome. Never send a new job-creation `POST` with a new key every time polling `GET /operations/{id}` returns `pending`.

### 13.3. Webhook or Event Retries

Webhooks are commonly resent when receivers time out or return errors. Senders need policies with attempts, backoff, jitter, retention limits, and dead-lettering. Receivers must **deduplicate by event ID/producer scope** to avoid duplicating side effects when the same event is delivered repeatedly.

If the sender receives `202` from a webhook receiver, verify whether that response means **message persisted** or merely non-durable enqueueing. Never promise "exactly once" delivery solely because you added jitter.

## 14. Security: Retries Must Not Bypass Policy

### 14.1. `401`, `403`, and Token Refresh

When an access token expires, a client can run a supported **refresh or re-login flow**, then continue safe requests. However:

- Never repeatedly retry using **the same rejected token**.
- Bound token refresh attempts to prevent a "refresh storm" when many workers expire simultaneously.
- Never place credentials in URLs, logs, or error messages.
- Never treat `403` as a network error by rotating identities/scopes until permitted.
- A fresh token does not mean a previous `POST` definitely did not commit.

### 14.2. Retry Scoping per Tenant/Client

A tenant generating many failing requests must not consume the retry budget of all other tenants. Partition retry budgets by **authenticated tenant, client, route, and dependency** with fair resource sharing and concurrency limits.

Never trust a self-reported `tenantId` in the request body as a reliable quota key when the server has an authenticated principal. Never skip authorization checks on a second retry because "the first attempt was authorized"; permissions may have been revoked.

### 14.3. Retries Do Not Override Rate Limits

Receiving `429` for quota and responding with parallel retries or switching IPs/tokens to evade limits is policy abuse. Retries should **reduce load**, not act as rate-limit evasion.

### 14.4. Do Not Use Time-Based Retries as Resource Enumeration

Auto-retrying `403`/`404` can increase probing of unauthorized resources and look like enumeration. Only poll `404` under a **published consistency workflow**, not as a blanket rule across endpoints.

## 15. Observing and Measuring Retry Policy Effectiveness

### 15.1. Metrics Should Separate Original Requests and Retries

| Suggested metric | Meaning | Alert when |
| --- | --- | --- |
| `api_attempts_total` | Total HTTP attempts (original + retries) | Growing faster than logical operations |
| `api_logical_operations_total` | Logical operations requested by users | Compare with attempts to see amplification |
| `api_retries_total` | Retry count by route, status/reason | Retry storm or retrying wrong error types |
| `api_retry_success_total` | How many operations succeeded **after retry** | Measure real value of retries |
| `api_retry_exhausted_total` | Exhausted attempts or retry budget | Policy/availability failing |
| `api_deadline_exceeded_total` | Total deadline expirations | Latency budget mismatch |
| `api_retry_delay_ms` | Actual wait duration distribution | Jitter broken or waits too long |
| `api_attempt_latency_ms` | Per-attempt latency | Upstream slow/timing out |
| `api_operation_latency_ms` | End-to-end latency including waits | User experience degrading |
| `api_retry_after_seen_total` | Frequency of provider `Retry-After` | Check compliance or abuse |
| `api_unknown_outcome_total` | Side-effect requests with unclear outcome | Reconciliation/idempotency needed |

Metric names are illustrative. Never attach `requestId`, raw `Idempotency-Key`, tokens, emails, or URLs containing personal query params to metric labels due to **cardinality** and data-leak risks.

### 15.2. Traces and Logs

One logical operation may span multiple attempts. Use an **operation ID** linking attempts alongside a **distinct request/trace ID** per transmission for investigation:

```json
{
  "operationId": "checkout-order-1042",
  "attemptNumber": 3,
  "isRetry": true,
  "route": "POST /v1/reservations",
  "httpStatus": 503,
  "reasonCode": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "scheduledWaitMs": 450,
  "deadlineRemainingMs": 2300
}
```

The example omits tokens, full order payloads, or sensitive keys. You can log **hashed/redacted keys** when needed for reconciliation per policy. Trace sampling can drop attempts; therefore, aggregate metrics and business audits still need separate design.

### 15.3. SLO: Success After Retry Is Not Free

Retries can raise **success rate** while increasing:

- End-to-end latency, especially p95/p99.
- Traffic hitting a dependency already short on resources.
- Connections, CPU, quotas, and cost.
- Probability of other operations hitting their deadlines.

Do not optimize solely for "post-retry success rate." Track it alongside **latency, error budget, retry amplification, 429/503s, unknown outcome counts, duplicate side effects, and user needs**.

## 16. What Must an API Contract State About Retries?

A provider wanting consumers to retry properly should publish:

| Contract element | Details to clarify |
| --- | --- |
| **Endpoint/method** | Does it have side effects, and which retry mechanism is supported? |
| **Idempotency** | Is `Idempotency-Key` required, its namespace, fingerprint, TTL, and replay behavior? |
| **Retryable failures** | Which HTTP statuses and application codes are retryable? Any exceptions? |
| **`Retry-After`** | When emitted, how waits are interpreted, and quota scope? |
| **Rate limits** | Per client/tenant/route or otherwise, how to handle `429`? |
| **Deadline** | Recommended/capped operation timeout, handling of requests received after client disconnect? |
| **In-progress** | If key is processing, returns `409`, `202`, or a status URL? |
| **Unknown outcome** | How to look up operation/resource via business reference or reconcile? |
| **Retry exhaustion** | How errors are returned, whether transactions stay `pending` or fail? |
| **Observability** | Request ID, operation ID, error codes, trace field semantics? |
| **Compatibility** | If TTL, error codes, or Retry-After policy change, what must SDKs update? |

### 16.1. Condensed OpenAPI 3.1 Example

```yaml
paths:
  /v1/reservations:
    post:
      summary: Create reservation with idempotency
      description: >
        Clients may perform bounded retries with the same Idempotency-Key
        and same request on published transient errors.
        Honor Retry-After and total deadline; do not generate a new key
        when the prior attempt's outcome is unclear.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Opaque identifier for a logical operation.
            Retention, namespace, and fingerprint per API policy.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      responses:
        "201":
          description: Created successfully or replayed committed result
        "400":
          description: Invalid request or key
        "409":
          description: Same logical operation in progress
        "422":
          description: Key reused with non-equivalent request
        "429":
          description: Quota exceeded, may include Retry-After
          headers:
            Retry-After:
              description: Delay-seconds or HTTP-date per HTTP
              schema:
                type: string
        "503":
          description: Temporarily unavailable, may include Retry-After
          headers:
            Retry-After:
              description: Delay-seconds or HTTP-date per HTTP
              schema:
                type: string
```

This example only illustrates the **retry portion of the contract**: it omits full request/response JSON schemas, security schemes, complete Problem Details, operation status, and SLA docs. `Retry-After` can be an HTTP-date, so do not type it as a simple integer if the API supports both forms.

### 16.2. Error Contracts Using Problem Details

When retry budgets exhaust at the client SDK layer, distinguish **client-local errors** from real HTTP responses:

```json
{
  "category": "CLIENT_RETRY_EXHAUSTED",
  "attempts": 4,
  "lastHttpStatus": 503,
  "outcome": "unknown"
}
```

This is an **illustrative internal SDK error object**, not server-emitted Problem Details or a new HTTP status. The SDK must never fabricate an `HTTP 503` if no server response arrived.

On the server, Problem Details (RFC 9457) can use `application/problem+json` with `type`, `title`, `status`, and `detail`; `code` is an **application extension**. Clients should branch on **stable status/type/code**, never parsing localized prose in `detail` to decide retries.

### 16.3. Overload Errors Must Never Be Masked as `200 OK`

Returning `200` with `{"success": false, "retry": true}` when an operation failed to run misleads HTTP clients, gateways, and dashboards. Use proper statuses, machine-readable error codes, and `Retry-After` headers as needed; never mix failed business outcomes with HTTP success arbitrarily.

## 17. Retry Policy Testing Matrix

Evaluate policies with **fake servers, deterministic clocks/randomness in tests, and verifiable counters**, rather than waiting for production outages.

| ID | Scenario | Expected verification |
| --- | --- | --- |
| RET-01 | First attempt returns `200` | No retry, total attempts = 1. |
| RET-02 | `GET` receives transient `503` then `200` | Retries per policy and returns success. |
| RET-03 | `GET` continuously receives `503` | Stops at `maxAttempts` or deadline, no infinite loop. |
| RET-04 | `maxAttempts=4` | Total requests do not exceed 4, including initial attempt. |
| RET-05 | Backoff 250 ms, cap 4000 ms | Nominal sequence 250, 500, 1000, 2000, 4000, 4000... |
| RET-06 | Full jitter at retry 3 | Wait within `[0,1000ms]` per policy, not fixed at 1000. |
| RET-07 | Equal jitter at retry 3 | Wait within `[500,1000ms]`. |
| RET-08 | 10,000 simulated clients fail together | Retry distribution spreads rather than clustering on one deterministic tick. |
| RET-09 | Server returns `Retry-After: 2`, jitter 300 ms | Retry does not start before 2 seconds from the appropriate response timestamp. |
| RET-10 | Valid HTTP-date `Retry-After` | Parses accurately, accounts for clock skew, never retries early. |
| RET-11 | Malformed `Retry-After` | Falls back to local backoff, logs parse error safely, never crashes. |
| RET-12 | `Retry-After` exceeds remaining deadline | Stops; never breaks server rule to "use up attempts." |
| RET-13 | `Retry-After` exceeds local cap | Never clamps down to local cap and retries early. |
| RET-14 | `429` rate limit | Applies backoff/quota, creates no out-of-policy parallel retries. |
| RET-15 | `400` due to invalid JSON | Does not retry; client must fix payload. |
| RET-16 | `401` due to expired token | Does not endlessly retry same token; separate bounded token refresh flow. |
| RET-17 | `403` missing permissions | Does not retry verbatim. |
| RET-18 | Regular `404` | Does not retry; eventual consistency exception only when published. |
| RET-19 | `409 INSUFFICIENT_STOCK` | Does not auto-retry because it is a business error. |
| RET-20 | `409 IDEMPOTENCY_OPERATION_IN_PROGRESS` | May retry same key per contract, bounded by deadline. |
| RET-21 | `412` stale `If-Match` | Does not resend verbatim; must resolve conflict. |
| RET-22 | TLS cert hostname mismatch | Does not retry/disable TLS verification. |
| RET-23 | Permanently nonexistent DNS hostname | Does not retry endlessly. |
| RET-24 | Read timeout on `POST` without idempotency | No blind retry; returns unknown outcome or reconciles. |
| RET-25 | `POST` with `Idempotency-Key` loses response after commit | Retries same key/payload, single side effect only. |
| RET-26 | `POST` retry where client rotates key | Test catches bug; never duplicates reservation. |
| RET-27 | `POST` retry mutating payload while keeping key | Provider rejects mismatch; never executes as new operation. |
| RET-28 | Client cancels request during wait | Aborts wait and sends no further attempt. |
| RET-29 | Deadline expires mid-HTTP-attempt | Cancels/closes attempt per mechanism; sends no additional requests. |
| RET-30 | Per-attempt timeout exceeds remaining time | Effective timeout capped by deadline. |
| RET-31 | Retry budget exhausts before `maxAttempts` | Stops per quota. |
| RET-32 | Circuit breaker open | Sends no retries to dependency until policy permits. |
| RET-33 | Three layers configured to retry | Single retry owner or coordinated budget; no unbounded amplification. |
| RET-34 | Worker retries while service-side job pending | Never creates new job; polls operation status/waits per contract. |
| RET-35 | Webhook delivered twice after timeout | Receiver deduplicates by event ID/producer scope. |
| RET-36 | Request carries authorization token | Token never logged during retries or parse errors. |
| RET-37 | Caller tenant A uses separate retry budget | Does not starve tenant B's fair share per policy. |
| RET-38 | Client exhausts attempts after `504`, side effect unclear | Does not claim "definitely uncommitted"; records unknown outcome. |
| RET-39 | Retry policy changes base/cap in new SDK | Tests latency, load, and behavioral compatibility. |
| RET-40 | Retries succeed yet p99 latency rises | Dashboard tracks operation latency, not just HTTP success rate. |
| RET-41 | Backend fails continuously on low-priority request | Load shedding/circuit breaker or retry budget blocks amplification. |
| RET-42 | Past-dated `Retry-After` | Never yields negative delay; still honors local policy. |
| RET-43 | Request body is a single-read stream | SDK never retries with lost or altered body. |
| RET-44 | `201` response already received | Never retries "just to be sure." |

### 17.1. Given–When–Then Acceptance Criteria

```text
AC-RETRY-01: Attempt and deadline limits
Given policy maxAttempts=4 and operationDeadline=6500ms
And   endpoint returns transient errors for every attempt
When  client executes one logical operation
Then  total HTTP attempts do not exceed 4
And   total duration does not exceed deadline per duration clock
And   no new request is emitted after cancellation

AC-RETRY-02: Jitter and Retry-After
Given local full jitter picks 300ms
And   API returns 503 with Retry-After: 2
When  client schedules retry
Then  new attempt does not start before a 2-second wait
And   if remaining deadline is less than 2 seconds, it stops

AC-RETRY-03: POST timeout does not duplicate results
Given reservation API publishes idempotency key K
And   first attempt creates res_8472 then response is lost
When  client retries with same key K and equivalent payload
Then  API returns result for the same res_8472 per contract
And   count of new reservations from this logical operation equals 1

AC-RETRY-04: 403 is not a network glitch
Given client holds a valid token but lacks permission on resource
When  API returns 403
Then  client does not auto-retry verbatim with exponential backoff
And   sends no extra requests trying to bypass authorization

AC-RETRY-05: No multi-layer retry storm
Given Browser, BFF, and Orders Service can all call downstream
When  dependency temporarily returns 503
Then  policy designates retry owner and shared retry budget
And   downstream calls do not grow by uncontrolled multiplication
```

Contract tests must assert **request count, attempt timestamps, deadlines, payload/key, database/event outcomes, and telemetry**, not just a final `200` assertion. Use fake clocks and controllable PRNGs in unit tests for exact boundaries; pair with load tests using real randomness to evaluate burst dispersion.

## 18. Practice Scenarios and Solutions

### Scenario A — "Retry every 100 ms until it works"

A mobile app gets `503` and retries continuously every 100 ms without limit.

**Solution:** Add error classification, `maxAttempts`, exponential backoff + jitter, deadline, and retry budget. If the server sends `Retry-After`, honor it; when budget expires, return an appropriate error state to the UI.

### Scenario B — "Every client waits exactly 2 seconds"

10,000 clients disconnect together and use a 2-second delay for retry one.

**Solution:** They still risk sending in a synchronized wave. Use jitter to spread timing alongside load shedding/rate quotas. If the server mandates `Retry-After: 2`, place jitter **only after the minimum threshold**, never sending before two seconds.

### Scenario C — "Max attempts = 4 means retry 4 times"

An SDK sends the initial request plus four retries even though config says `maxAttempts: 4`.

**Solution:** Define `maxAttempts` to include the **initial attempt**. Test that total HTTP calls never exceed four; name the field `maxRetries` if you actually mean resend count.

### Scenario D — "On 429, open 20 connections"

A client is rate-limited and tries splitting one request into 20 parallel retries to boost success odds.

**Solution:** Violates load shedding goals. Honor `Retry-After`, token buckets, rate-limit scope, and retry budgets; never use concurrency to bypass limits.

### Scenario E — "Read timeout during payment POST"

Payment API fails to respond after 1.5 seconds; the client does not know if funds were captured.

**Solution:** Never blindly retry. Retry only if the provider supports idempotency with the same key or can reconcile by transaction reference; unclear outcomes need a dedicated workflow.

### Scenario F — "Retry 503 regardless of remaining deadline"

The API returns `Retry-After: 10` while the UI only has 3 seconds left before deadline.

**Solution:** Stop; neither wait past the deadline nor retry before the server's requested time. The UI reports temporary unavailability or switches workflows per contract.

### Scenario G — "Has ETag, lacks idempotency"

Two `POST /payments/capture` commands share `If-Match`; after timeout, the client wants to retry.

**Solution:** ETag/`If-Match` does not prevent creating two charges. Use an operation idempotency key and reconciliation; conditional update checks solve a separate concurrency problem.

### Scenario H — "Backend auto-retries 403 too"

Middleware retries every status outside `2xx`; a token is denied permissions yet the client tries five more times.

**Solution:** Classify `401`/`403`/`404`/`412` and validation failures as non-retryable verbatim; protect credentials and authorization. A "retry all errors" setting is an anti-pattern.

### Scenario I — "Gateway and SDK both retry"

The SDK sends three attempts; the gateway also sends three attempts for each SDK call.

**Solution:** This can produce up to nine upstream calls for one logical operation. Designate a retry owner or share a global retry budget/deadline, preventing lower layers from retrying when an upper layer already owns it.

### Scenario J — "Export job retries infinitely"

A report-export worker hits a network error and requeues the message forever.

**Solution:** Set attempt limits and job age caps, backoff/jitter, queue/retry budgets, job ID deduplication, dead-lettering or terminal failure status, and controlled operator retries.

### Scenario K — "Returning `200` because server will retry later"

An API has not processed a command yet returns `200 OK` and `{"retryLater": true}`.

**Solution:** If accepted for async processing, consider `202 Accepted` with an operation status URL; if temporarily unable, return `503`/appropriate status with `Retry-After`. Never distort HTTP success semantics.

### Scenario L — "Timeout succeeded yet duplicate event emitted"

Client retries `POST` with the same key, reservation is not duplicated, yet the backend emits two `reservation.created` events.

**Solution:** Ingress idempotency must tie into the business transaction/outbox; downstream consumers must deduplicate by event identity. **You cannot call a system retry-safe if downstream side effects still duplicate.**

## 19. Pre-Release Checklist for Retry Policies

1. **Goal:** which transient errors are targeted for recovery, and is retry recovery probability measured?
2. **Method/operation:** does the endpoint have safe/idempotent semantics or idempotency protection for side effects?
3. **Error classification:** which statuses, network exceptions, and application codes are retryable? Are `400`/`403`/`412` excluded?
4. **Unknown outcomes:** could post-send timeouts have committed; is there a business reference/operation status for reconciliation?
5. **Backoff:** are base delay, exponential multiplier, and cap clearly defined?
6. **Jitter:** is full/equal/decorrelated chosen explicitly, with distribution tests and floors where needed?
7. **`Retry-After`:** parses both delay-seconds and HTTP-date, waits no earlier than valid hints, respects clocks/deadlines?
8. **Max attempts:** does the count include the initial request, with clear ceilings and tests?
9. **Deadline:** does the overall limit include waits and attempts; are per-attempt timeouts capped by remaining time?
10. **Cancellation:** aborts timers, connections, and next sends when the caller cancels or operation expires?
11. **Retry budget:** are amplification limits and fairness per tenant/client/dependency designed?
12. **Ownership:** which layer owns retries; do gateway/SDK/service/queue avoid uncontrolled attempt multiplication?
13. **Overload control:** do circuit breakers, concurrency limits, and load shedding coordinate with retries?
14. **Idempotency key:** stays unchanged across retries, keeps equivalent payloads, has published namespace and TTL?
15. **Security:** never retries to bypass `403`/`429`; tokens/PII/keys never leaked into logs or raw responses?
16. **Async workflows:** `202` and job statuses, worker retries, and event/webhook deduplication have distinct boundaries?
17. **Error contract:** are HTTP statuses, Problem Details, stable error codes, and local SDK errors distinguished?
18. **Observability:** are operation vs. attempt metrics, recovery rates, retry storms, p95/p99 latency, and unknown outcomes measured?
19. **Compatibility:** are changes to base, cap, retryable statuses, timeouts, or `Retry-After` tested against older consumers?
20. **Testing:** covers fake clocks/PRNGs, fault injection, lost response after commit, overload, deadlines, and nested retries?

## Key Takeaways

**Exponential backoff grows wait intervals; jitter disperses retry timing; attempt caps, deadlines, and retry budgets keep systems from overloading themselves during incidents.** Yet those are only the **scheduling mechanics**. A sound retry policy also separates transient from permanent errors, honors `Retry-After`, and knows when an operation is **unsafe to resend**.

For APIs with side effects, preserve **the same logical operation and `Idempotency-Key`**, treat timeouts as potentially unclear outcomes, and reconcile when needed. In multi-layer systems, designate a **retry owner** and control retry storms. When expressed as clear error contracts, deadlines, algorithms, budgets, and contract tests, retries boost reliability **without duplicating transactions, hanging indefinitely, or compounding load on a recovering service**.
