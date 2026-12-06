# Backoff, Jitter, Attempt Limits, and Time Budgets

> **Scope:** This lesson belongs to **INTEGRATION_API_REST**, chapter **Idempotency and Retries**. The focus is designing client-side retry policies for REST APIs: **when retries are allowed, how long to wait, how to spread retry timing with jitter, and when to stop based on attempt limits and time budgets**. It connects HTTP method semantics, status codes, `Retry-After`, idempotency, OpenAPI, Java/Spring, security, testing, and operations.

## 1. Opening Scenario: Retries Can Make an Outage Worse

A retail application calls `POST /v1/orders` to place an order. During peak traffic, the order service temporarily returns `503 Service Unavailable` because its connection pool is exhausted. If 5,000 clients immediately resend requests at the exact same instant, the overloaded server must handle **5,000 extra requests**, triggering further timeouts. Those clients retry together again, turning a brief hiccup into a **retry storm**.

Conversely, if clients never retry, a fleeting network glitch forces users to click again, or a valid background task never completes. The problem is not choosing "retry or never retry", but **conditional, bounded, and target-respecting retries**.

In an API with side effects, there is a harder case:

~~~text
Client sends POST to create order
  -> Server records the order successfully
  -> Connection drops before 201 response reaches client
  -> Client does not know whether the order was created
  -> Re-POSTing without idempotency may create two orders
~~~

A sound retry policy must satisfy two goals simultaneously:

1. **Recover from transient failures** without triggering request floods or hanging indefinitely.
2. **Prevent duplicate business effects** when responses are lost, workers redeliver messages, or requests execute multiple times.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish **retryable errors**, errors requiring request fixes, and **unknown outcomes** after timeouts.
- Select retry policies based on HTTP method and **whether repeating the business effect is safe**.
- Compute capped exponential backoff and distinguish **full**, **equal**, and **decorrelated jitter**.
- Define `maxAttempts`, `perAttemptTimeout`, **deadlines/total time budgets**, and stopping conditions.
- Parse and honor `Retry-After` on `429`/`503`, including both delay-seconds and HTTP-date formats.
- Prevent multi-tier retry amplification; combine rate limiting, circuit breakers, and concurrency limits.
- Design HTTP contracts with idempotency keys, OpenAPI, Java/Spring, and deterministic test suites.

## 2. Retries Are Not Driven Solely by HTTP Status

The decision to retry depends on **four factors together**:

1. **Request type:** GET, PUT, PATCH, POST, DELETE; does it produce side effects?
2. **Failure type:** failed to connect, timed out after sending, received `429`/`503`, or rejected for invalid input?
3. **Business contract:** does the operation have an idempotency key, unique constraint, precondition, or reconciliation endpoint?
4. **Remaining budget:** do time, retry count, quota, and server signals still allow another attempt?

You cannot simplify this to "retry `5xx` three times" or "never retry POST". For example, GET can normally retry on transient errors, yet an expensive GET must still respect limits. POST can be retried safely **when the server enforces a guaranteed idempotency contract** or when the effect is inherently designed for safe repetition.

### 2.1. Safe, Idempotent, and Retry-Safe Are Three Distinct Concepts

| Property | Meaning | What It **Does Not** Guarantee |
|---|---|---|
| **Safe** | Under HTTP semantics, the method requests no business state change (`GET`, `HEAD`) | Does not guarantee the backend incurs zero cost or writes no logs/metrics |
| **Idempotent** | Executing an identical request multiple times has the same **intended effect** as once | Does not require identical responses; does not automatically prevent races, timeouts, or uncontracted side effects |
| **Retry-safe in this context** | Can be resent after an uncertain outcome without causing duplicate business effects or uncontrolled conflicts | Does not mean retries will definitely succeed or be cheap |

Under HTTP semantics, `GET`, `HEAD`, `PUT`, and `DELETE` are idempotent; `POST` and `PATCH` **are not idempotent by default**. However:

- A resource-updating `PUT` can overwrite changes just committed by another client. To guard against lost updates, use `If-Match`/ETag and atomic updates.
- A second `DELETE` may receive `404` even when the first succeeded; this does not violate the idempotency of the intended effect.
- A `POST` carrying `Idempotency-Key` can be retried if the backend durably enforces deduplication.
- A `PATCH` performing "set field to X" can be business-idempotent, whereas a `PATCH` performing "add 1" is not; examine the specific patch document and side effects.

**Retry safety is a property of the contract and real system**, never inferred from the HTTP method name alone.

## 3. Classifying Failures Before Retrying

| Situation | Typically Appropriate Action | Why |
|---|---|---|
| Contract-compliant `200`/`201`/`202`/`204` success | **Stop retrying**, handle result | `202` means work accepted, not failed; monitor operation if needed |
| `400 Bad Request`, `422 Unprocessable Content` | Do not auto-retry verbatim | Client must fix payload/input |
| `401 Unauthorized` | Run bounded auth/token refresh, then decide whether to resend | Token refresh is not blind retry; never loop infinitely on bad credentials |
| `403 Forbidden` | Do not retry verbatim | Missing permissions; requires different action or role grant |
| `404 Not Found` | Normally do not retry | Poll/retry with limits only if the API **explicitly documents** eventual consistency or provisioning |
| `409 Conflict` | Do not retry blindly | Usually requires reading state or resolving conflicts; retry only if that specific conflict type is documented as transient |
| `412 Precondition Failed`, `428 Precondition Required` | Do not resend verbatim | Fetch fresh validator or add precondition and resolve conflict |
| `408 Request Timeout` | Can retry if operation is retry-safe | Server timeout does not prove effect did not happen |
| `425 Too Early` | Follow protocol/early-data policy and safe replay requirements | Not a generic signal for all errors |
| `429 Too Many Requests` | Wait per `Retry-After` if present; throttle, cap total retries | Immediate retry increases load |
| `500 Internal Server Error` | Retry with limits only if known transient and retry-safe | 500 may stem from a permanent bug; retrying just adds load |
| `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` | Usually **retry candidates** if request is retry-safe | Require backoff, jitter, time budgets; 502/504 still leave backend outcome uncertain |
| DNS/connect failure | Bounded retry depending on error type | Backend likely did not receive request, though not all TLS/DNS errors are transient |
| Socket reset / response read timeout | Retry only with proof that repeating is safe | Server may have processed before response was lost |
| TLS certificate/hostname error, invalid URI config, incompatible response schema | Usually **do not retry** | Configuration or contract bugs do not heal in a few hundred milliseconds |
| Client actively cancels operation | Stop and propagate cancellation | Retries must never resurrect user-cancelled operations |

These rows serve as a **baseline policy**, not a rigid table for every API. A product contract may define transient `409` or `404` within a specific workflow, provided clear identifiers and stopping rules exist.

### 3.1. Distinguish "Server Never Processed" from "Client Missed Response"

When hitting a timeout after sending a request, the client **generally cannot deduce** whether the server committed. This matters critically for order creation, payments, emails, and background jobs:

~~~mermaid
flowchart TD
    A["Client sends request"] --> B{"Valid response received?"}
    B -- "2xx" --> C["Stop retrying; process result"]
    B -- "4xx without retry contract" --> D["Stop; fix request or permissions"]
    B -- "Retry-candidate 429/5xx" --> E["Check retry-safe + budget"]
    B -- "Lost response / timeout" --> F{"Could side effects have happened?"}
    F -- "Yes or unknown" --> G["Need idempotency/reconciliation before retrying"]
    F -- "Certainly unsent per transport proof" --> E
    G --> E
    E --> H{"Attempts, deadline, quota, and server allow?"}
    H -- "No" --> I["Stop; return error or unknown state"]
    H -- "Yes" --> J["Backoff + jitter + Retry-After when present"]
    J --> A
~~~

Never assume "client timeout" means the request never reached the server. Another HTTP client or proxy may retry automatically; understand both transport and business layers.

## 4. Why Wait: Backoff and the Thundering Herd

**Backoff** increases wait duration before each retry following a failure, giving the target service breathing room to recover and reducing incoming load. **Jitter** adds randomness so clients do not wake up at the exact same moment.

Example with 1,000 clients hitting `503` at 09:00:00:

~~~text
No backoff:
09:00:00  1,000 retries
09:00:00  1,000 retries
09:00:00  1,000 retries ... (explosion)

Fixed 1-second backoff, no jitter:
09:00:01  1,000 retries
09:00:02  1,000 retries
09:00:03  1,000 retries ... (synchronized load spikes)

Backoff with jitter:
09:00:00.2  subset of clients
09:00:00.6  subset of clients
09:00:00.9  subset of clients
...
Retries are spread out over time.
~~~

The **thundering herd** problem also hits when all clients use exponential backoff **without jitter**: starting together and failing together, they step through the exact same schedule.

### 4.1. Capped Exponential Backoff

Let:

- `baseDelay`: initial wait time, e.g., **200 ms**.
- `maxDelay`: ceiling on any single wait, e.g., **3,000 ms**.
- `k`: failure number triggering this retry, starting at 1.

Pre-jitter capped delay schedule:

\[
C_k = \min(D_{\max}, D_{\text{base}} \times 2^{k-1})
\]

Example:

| Failure Count `k` | `base × 2^(k-1)` | `C_k` with 3,000 ms cap |
|---:|---:|---:|
| 1 | 200 ms | 200 ms |
| 2 | 400 ms | 400 ms |
| 3 | 800 ms | 800 ms |
| 4 | 1,600 ms | 1,600 ms |
| 5 | 3,200 ms | 3,000 ms |
| 6 | 6,400 ms | 3,000 ms |

The `maxDelay` cap stops waits from growing exponentially without bound. In code, **never compute `base × 2^k` naively with unbounded exponents** because integer overflow can occur; multiply iteratively with capping or use overflow-safe arithmetic.

Backoff alone is not enough. If the deadline expires after the third attempt, **do not** sleep anyway just because the formula asked for 800 ms.

## 5. Three Common Jitter Strategies

Given capped delay `C_k` on failure `k`, strategies include:

### 5.1. Full Jitter

\[
W_k \sim U(0, C_k)
\]

Select a random delay uniformly between 0 and `C_k`. With `C_k=800` ms, the delay may be 76 ms, 315 ms, or 734 ms. Theoretical expected value is around `C_k/2` under a uniform distribution.

**Pros:** strong dispersion, easy to implement, typically flattens load peaks best. **Trade-off:** some retries fire very quickly; consider minimum wait floors or server overload policies.

### 5.2. Equal Jitter

\[
W_k = \frac{C_k}{2} + U(0, \frac{C_k}{2})
\]

Keeps at least half the capped delay and randomizes the remaining half. With `C_k=800` ms, waits fall between 400 and 800 ms, averaging ~600 ms.

**Pros:** avoids ultra-short retries compared to full jitter. **Trade-off:** less spread and potentially longer total wait time.

### 5.3. Decorrelated Jitter

A stateful variant:

\[
W_k = \min(D_{\max}, U(D_{\text{base}}, 3W_{k-1}))
\]

With `W_0 = D_base` and `U(a,b)` sampling uniformly between `a` and `b`. Each new wait depends on the previous wait rather than only the attempt index. This is **one common formula**, not the sole standard definition of decorrelated jitter.

**Pros:** good dispersion and low periodic synchronization; **trade-off:** harder to reason directly about total elapsed bounds and requires keeping prior delay state.

### 5.4. Comparison and Selection

| Strategy | Formula or Range | Characteristics | When to Consider |
|---|---|---|---|
| No jitter | `W_k=C_k` | Predictable, yet causes lockstep retries | Rarely suitable with many concurrent clients |
| Full jitter | `U(0,C_k)` | Strong spread, lower average delay than cap | Practical default for many HTTP clients |
| Equal jitter | `C_k/2+U(0,C_k/2)` | Prevents retrying immediately after failure | When a guaranteed minimum pause is desired |
| Decorrelated jitter | Depends on `W_{k-1}`, capped | History-dependent spread | High-retry environments needing strong desynchronization |

Random delays are **no guarantee** of bounded latency or server recovery. Choose based on load tests, SLAs, target limits, and peer client behavior. Across multiple instances, give each instance/request an independent RNG source so they do not emit identical sequences; in unit tests, **inject a controllable random source**.

### 5.5. Illustrating a Jittered Retry Timeline

~~~mermaid
sequenceDiagram
    participant C as REST Client
    participant A as API Gateway
    participant S as Order Service
    C->>A: Attempt 1: POST + Idempotency-Key
    A->>S: Forward request
    S-->>A: 503 temporarily overloaded
    A-->>C: 503 + Retry-After: 2
    Note over C: Local jitter is 130ms, yet server asked for 2s
    Note over C: Retry only if 2s still fits within deadline
    C->>A: Attempt 2: same key, same payload
    A->>S: Forward request
    S-->>A: 201 Created + Location
    A-->>C: 201 Created
    Note over C: Stop; no further retries
~~~

In this example, `Retry-After` is the **minimum wait requested by the server before retrying**. If local jitter computes 130 ms while the server asks for 2 seconds, the client must not retry at 130 ms.

## 6. Defining Attempt Limits Accurately: Attempts vs. Retries

Two commonly confused config keys:

- **`maxAttempts=4`**: at most **4 total sends**, comprising the initial call plus up to 3 retries.
- **`maxRetries=4`**: at most **4 retries after the initial call**, meaning up to 5 total sends.

In this lesson, we count **`maxAttempts` inclusive of the initial attempt** to avoid off-by-one ambiguity. Always document this convention in configs and metrics.

### 6.1. Calculating an Upper Time Bound

Suppose:

- `maxAttempts=5` (1 initial call + up to 4 retries).
- `perAttemptTimeout=2 seconds`.
- `baseDelay=200 ms` and `maxDelay=3 seconds`.
- No `Retry-After`; without jitter, delays are 200, 400, 800, 1,600 ms.

If every call waits the full timeout, maximum total elapsed time is:

\[
5 \times 2s + (0.2+0.4+0.8+1.6)s = 13s
\]

With **full jitter**, total wait is often lower than the upper bound, yet **never rely on averages** to promise requests finish before a deadline. If the business SLA permits only 6 seconds, this policy is **unsuitable**, even though `maxAttempts` is finite.

### 6.2. A Request Has Multiple Timeout Types

| Timeout | Controls | Note |
|---|---|---|
| Connect timeout | Time to establish connection to target | Excludes total server processing |
| Per-attempt/request timeout | Total duration one attempt is allowed by client/library | Check what the library includes (DNS/TLS/body?) |
| Read/response timeout | Wait for response data or between reads, per library | Does not automatically equal end-to-end timeout |
| **Total retry budget / deadline** | Whole journey: initial attempt, retries, backoff, parsing, overhead | **Top-level limit** that must flow through workflows |
| Server processing timeout | Time server allows for execution | Client timeout may trip before the server stops |
| Upstream deadline | Remaining budget passed down by caller | Must never stretch past user's deadline |

Never let every microservice tier start a "fresh 30 seconds". If the user's request has 8 seconds total, downstream receives only the **remaining budget** after earlier processing spent time.

## 7. Total Time Budget: Deadlines Matter More Than Max Attempts

A **time budget** is the total time the client is willing to spend on the entire operation. You can specify `totalBudget=8s` from start, converting it to a **fixed deadline**.

~~~text
start = monotonicNow()
deadline = start + totalBudget

Before each attempt:
  remaining = deadline - monotonicNow()
  if remaining <= 0: stop
  attemptTimeout = min(configuredPerAttemptTimeout, remaining)

After a failed attempt:
  if maxAttempts reached: stop
  if not retry-safe: stop
  delay = pick backoff/jitter and honor Retry-After
  if delay >= remaining: stop—do not sleep pointlessly
  sleep up to delay (cancellable)
  re-check remaining before next send
~~~

Use **monotonic elapsed time** for local budgets so wall-clock adjustments cannot stretch or shrink retry schedules. When parsing `Retry-After` as an HTTP-date, use wall-clock time to compute the wait and account for clock skew.

### 7.1. Example 8-Second Deadline

| Step | Event | Elapsed | Remaining |
|---|---|---:|---:|
| Start | Attempt 1, deadline +8s | 0.0s | 8.0s |
| Timeout error | Attempt 1 used 2s | 2.0s | 6.0s |
| Backoff | Wait 0.3s | 2.3s | 5.7s |
| `503` error | Attempt 2 took 1s | 3.3s | 4.7s |
| Server asks to wait | `Retry-After: 5` | 3.3s | 4.7s |
| Decision | Less than 5s left in budget | 3.3s | 4.7s |
| Finish | Return error / unknown state to caller | 3.3s | 4.7s |

**Never sleep 5 seconds and still fire a request past the deadline.** When a server hint exceeds remaining budget, stop and return an appropriate signal upward. A deadline cannot guarantee millisecond-exact termination in every library due to scheduling, cleanup, and non-cancellable I/O—measure real behavior and leave safety margin.

### 7.2. Avoid Launching Attempts Without Useful Time Remaining

Suppose 15 ms remain while a connection and useful request typically need at least 100 ms. Even though `remaining > 0`, sending another request merely adds wasted load. Define a **minimum useful attempt budget** (e.g., 100–200 ms depending on environment) to stop early when another attempt would almost certainly time out. Measure this threshold rather than picking it arbitrarily for all services.

### 7.3. Cancellation Signals and Cleanup Rules

When the user taps Cancel, the parent request expires, or the thread is interrupted, stop scheduling new retries immediately. If the library supports cancelling an in-flight attempt, propagate cancellation; however, **client-side cancellation never guarantees the server rolled back its work**. For order/payment commands, idempotency and status lookup endpoints remain mandatory.

## 8. `Retry-After`: Respecting Server Signals

Servers send `Retry-After`, particularly under rate limiting or temporary unavailability:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
Content-Type: application/problem+json

{"type":"about:blank","title":"Rate limit exceeded","status":429}
~~~

Or:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 18 Nov 2026 09:00:20 GMT
Content-Type: application/problem+json

{"type":"about:blank","title":"Service temporarily unavailable","status":503}
~~~

### 8.1. Two Value Formats

- **Delay-seconds:** non-negative integer, e.g., `Retry-After: 4` means wait about 4 seconds before retrying.
- **HTTP-date:** timestamp in HTTP date format, e.g., `Wed, 18 Nov 2026 09:00:20 GMT`; client computes remaining time until that instant against wall clock.

Parsers must handle both formats safely, guarding against integer overflow, negative values, malformed strings, or absurdly distant dates. If a date is in the past, the implied server wait is 0, yet the client still enforces local backoff/jitter and budgets.

### 8.2. Combining Local Backoff with Server Hints

For an eligible retryable error, an illustrative rule:

\[
W_{\text{effective}} = \max(W_{\text{local-jitter}}, W_{\text{Retry-After}})
\]

If the header is absent or malformed, use local jitter and record a metric. If the server requests 10 seconds while `totalBudget` has only 3 seconds left, **stop retrying**; never clamp 10 seconds down to 3 seconds and resend early.

`maxDelay` typically caps **client-generated backoff**. Never apply `maxDelay` to truncate `Retry-After` so a server request to "wait at least 30 seconds" turns into retrying after 3 seconds. If the server hint exceeds the caller's budget, terminate and let higher layers schedule a fresh attempt later.

### 8.3. `Retry-After` Does Not Make Every Response Retryable

Never retry a `403` simply because a stray `Retry-After` header appeared. Check **status, error semantics, and retry-safety first**, then compute wait duration. This header can also appear on certain redirects; do not conflate retry policies with redirect following.

With `202 Accepted` on background-job APIs, servers sometimes return `Retry-After` as a **polling hint**; that is an API-specific convention requiring documentation, not a signal to resend the accepted `POST`. Clients must **GET the operation monitor**, never re-POST merely because business execution is ongoing.

## 9. Idempotency Is a Prerequisite for Retrying Side Effects

### 9.1. Creating an Order with Idempotency-Key

Client sends:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 2fc34b36-7517-4d7c-b3e6-5f6123d27c87
Content-Type: application/json

{
  "customerId": "cus_82",
  "items": [{"sku":"BOOK-123","quantity":2}]
}
~~~

Server creates the order and emits a response, which gets lost:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/ord_916
Content-Type: application/json

{"id":"ord_916","status":"PENDING_PAYMENT"}
~~~

The client retries with the **same key and same request content**. The server must recognize the already-processed logical request and return the same or contract-equivalent outcome, **without creating `ord_917` just because the request arrived twice**.

### 9.2. Minimum Idempotency Contract

| Aspect | Decision to Publish |
|---|---|
| Key scope | Bound to principal/tenant and operation kind; prevent other users from guessing keys to read outcomes |
| Request fingerprint | Same key with different payload must fail per contract, e.g., `409 Conflict` |
| In-progress state | When duplicate arrives while first runs, return same operation/response or temporary conflict per contract |
| Atomicity | Key reservation and business effect commit avoid races on concurrent retries |
| Retention | How long keys persist; retries after expiration may create new effects |
| Response replay | Whether original status/body/`Location` or current representation is returned; document for SDKs |
| Post-processing failure | Operation resource for reconciliation when outcomes are asynchronous |

`Idempotency-Key` must remain **unchanged** across all attempts of **one logical operation**. If the client generates a fresh UUID on every retry, the server treats each attempt as a separate operation and deduplication breaks. **Never reuse the same key for a new business operation.**

### 9.3. Transport Retries Do Not Solve Exactly-Once Business Effects

Even if HTTP creates only one operation, a worker can receive a message twice due to broker redelivery or time out calling an external provider. You still need:

- Unique constraints/transactions or deduplication for the logical operation.
- Idempotency in workers and when calling external systems where supported.
- An outbox or durable ingestion mechanism to avoid returning `202` and losing the job.
- Reconciliation when actual payment/order state is unclear.

**Never claim exactly-once solely because a client uses jitter, an idempotency key, or an ACKed queue.** Prove uniqueness of the business effect at the final write boundary.

### 9.4. `If-Match` Does Not Replace an Idempotency Key

`If-Match`/ETag protects updates against concurrent representation changes: if stale, the server returns `412 Precondition Failed`. `Idempotency-Key` identifies the **same business request being resent**. An endpoint may need both:

~~~http
PATCH /v1/order-drafts/ord_916 HTTP/1.1
If-Match: "draft-916-v7"
Idempotency-Key: 0d2528e3-f278-4fad-8361-a3185912ade2
Content-Type: application/merge-patch+json

{"deliveryNote":"Leave at front door"}
~~~

When a response is lost after commit, retrying with the stale ETag returns `412` unless the server has a replay/dedupe contract. If you want retries to receive the outcome of that same command, design idempotency replay compatibility with preconditions so clients do not mistakenly assume the first call failed. Clients must never strip `If-Match` to force a write.

## 10. Multi-Layer Retries: Why "3 Attempts at Every Layer" Is Dangerous

A request flows through:

~~~text
Mobile client
  -> API Gateway
    -> Order API
      -> Inventory API
        -> Database
~~~

If **three consecutive tiers** each allow up to **3 attempts**, one request can generate up to:

\[
3 \times 3 \times 3 = 27
\]

calls to the deepest layer in the worst case, **before counting** other tiers, job queues, or external side effects. Four tiers multiplying by three reach up to 81 calls. This is **request amplification** caused by nested retries.

### 10.1. Designate Retry Ownership

A clean design decides:

- Which layer **is permitted to retry** this operation? For instance, mobile retries GET on transport errors, while Order API handles retrying a read-only call to Inventory.
- Which layers **must not retry** to avoid multiplying traffic? For instance, gateways must not auto-retry side-effecting POSTs without an idempotency contract.
- Are **upstream deadlines propagated** down each call? Downstream consumes only remaining budget instead of resetting timers.
- Are **idempotency scopes separated** between the top-level business command and sub-steps?
- Do logs/traces correlate all attempts of one logical operation?

Never leave default retries turned on across SDKs, gateways, service meshes, HTTP clients, and application code without measuring end-to-end attempt totals.

### 10.2. Queue and Worker Retries Form Another Tier

A background task accepted via `202 Accepted` can involve:

1. Client retrying `POST` when the initial response drops.
2. Publisher retrying message writes to the broker.
3. Broker redelivering the same message after visibility timeout.
4. Worker retrying calls to a payment gateway or external service.

Each layer needs appropriate **job identity and idempotency**. Worker retry backoffs are usually much longer than interactive HTTP requests. For multi-minute tasks, never keep HTTP clients holding connections open and retrying POST for minutes; use an **operation monitor** with dedicated polling/backoff or contracted webhooks.

### 10.3. Why "Retry Closest to the Failure" Often Helps

When calling Inventory hits a brief 100 ms transient `503`, retrying locally within the **allocated budget** avoids repeating the entire mobile workflow. Yet if Order API itself is completely overloaded, lower-tier retries can worsen the outage. Place retries where you have:

- Enough context to classify errors and verify retry safety.
- Controls preventing duplicate side effects.
- Visibility and caps over total budget and concurrency.
- Ways to **fail fast / load shed** when the target cannot recover quickly.

There is no absolute "retry at only one layer" rule; multi-layer retries can exist **with coordinated budgets and amplification caps**, provided their impact is proven.

## 11. Pairing Retries with System Protections

### 11.1. Rate Limiting and Token Buckets

On receiving `429`, clients must respect `Retry-After` and slow down. A count-based **retry budget** is also valuable: for example, retries may constitute only a small percentage of original requests in a window, or draw from a dedicated token bucket. When empty, stop retrying even if `maxAttempts` has not been reached.

Two distinct budgets exist:

- **Time budget:** how much time remains for one logical operation.
- **Retry capacity budget:** how many retry requests the system as a whole may still emit.

If the user still has 8 seconds left while the retry bucket is empty, **do not** burn those 8 seconds spamming requests; stop or wait per global policy without exceeding the deadline.

### 11.2. Circuit Breakers

A circuit breaker can **halt calls** to a heavily failing dependency for a cooldown window, then allow limited probe requests to test recovery. Combined with backoff, it stops every client from hammering an incapacitated service.

**Distinction:** a circuit breaker does not provide idempotency. It protects resources and shapes traffic—it never verifies whether a payment was recorded. When a circuit opens, return a transient error or contract-defined fallback; never fabricate fake success.

### 11.3. Bulkheads and Concurrency Limits

Even when each request retries at most three times, tens of thousands of concurrent requests create massive load. Capping pending tasks, connections, active dependency calls, and queue sizes prevents resource exhaustion. Never funnel all retries into an unbounded in-memory queue.

### 11.4. When to Stop Early

Even before `maxAttempts` is reached, a client should stop when:

- The deadline or minimum useful attempt budget runs out.
- The user or parent caller cancels.
- `Retry-After` exceeds the remaining deadline.
- The error is non-retryable or the request lacks retry-safety guarantees.
- A circuit breaker is open, retry quota is exhausted, or the dependency is load shedding.
- The business goal is confirmed complete via a response or reconciliation lookup.

Never treat "we only tried twice so far" as an obligation to burn a third attempt.

### 11.5. Hedged Requests Are Not Retries

Some systems dispatch a **second request before the first fails** to cut tail latency. That is **hedging**, which increases backend load during slowdowns. Never enable it broadly on side-effecting POSTs; even on GETs, constrain concurrency, quotas, cancellation, and verify net benefit. Evaluate hedging separately rather than enabling it just because your retry library supports it.

## 12. An Example Publishable Retry Policy

Suppose an SDK calls `POST /v1/report-jobs` to start a report export. The server supports `Idempotency-Key` and returns `202 Accepted` with a `Location` monitor URI.

| Component | Illustrative Rule |
|---|---|
| **Retry-safe** | Retry same logical POST only with server-supported `Idempotency-Key`; body replays identically |
| **Retryable HTTP errors** | `408`, `429`, `502`, `503`, `504`; `500` only if contract explicitly flags transient forms |
| **Transport** | Retry only recognized timeout/connect/reset cases; never retry TLS/certificate config errors |
| **maxAttempts** | 4, **including the initial attempt** |
| **baseDelay** | 250 ms |
| **maxDelay** | 2 seconds for local backoff |
| **Jitter** | Full jitter |
| **perAttemptTimeout** | 1.5 seconds, further bounded by remaining budget |
| **totalBudget** | 6 seconds from operation start |
| **minimum useful attempt** | 100 ms in this example |
| **Retry-After** | Treated as minimum wait floor on 429/503; never exceed deadline |
| **Success response** | Any contract-valid 2xx, especially `202`: **stop retrying POST**, begin monitoring operation |
| **Cancellation** | Stop scheduling retries and propagate cancellation if supported |
| **Tracing** | One logical request ID, attempt count, root error, and elapsed time |

**This is an illustrative policy**, not a blanket recommendation to hardcode 250 ms/6 s in every environment. Tune parameters using SLOs, observed latencies, dependency quotas, transient error rates, cost, and client scale. Load-test to confirm retries aid recovery rather than amplifying outages.

### 12.1. Decision Flowchart for One Attempt

~~~mermaid
flowchart TD
    Start["Start logical operation"] --> Budget{"Time budget and retry capacity left?"}
    Budget -- "No" --> Stop["Stop and return unknown state / observed error"]
    Budget -- "Yes" --> Send["Send attempt with timeout <= remaining"]
    Send --> Outcome{"Outcome?"}
    Outcome -- "2xx" --> Success["HTTP success; stop retrying"]
    Outcome -- "Permanent error / non-retryable 4xx" --> Fail["Stop; report contract error"]
    Outcome -- "Timeout or transient failure" --> Safe{"Request retry-safe?"}
    Safe -- "No" --> Reconcile["Reconcile; no blind retry"]
    Safe -- "Yes" --> Attempts{"maxAttempts reached?"}
    Attempts -- "Yes" --> Stop
    Attempts -- "No" --> Wait["Delay = max(jitter, Retry-After)"]
    Wait --> Fits{"Delay + next attempt fit within deadline?"}
    Fits -- "No" --> Stop
    Fits -- "Yes" --> Budget
~~~

Because HTTP `500` can indicate a deterministic code defect, classifiers must follow the contract instead of assuming all 500s are transient. For network failures, classify recoverable states vs. futile errors; never catch arbitrary exceptions and blindly retry.

## 13. Java 17+: Retry Loop with Deadline, Jitter, and Retry-After

The following illustration uses Java `HttpClient` for a POST request **already protected server-side by Idempotency-Key**. It keeps body/key immutable across attempts, avoids auto-following redirects to other hosts, and enforces a **time budget across both attempts and backoff**.

### 13.1. Separate Policy and Helpers

~~~java
import java.time.Duration;

public record RetryPolicy(
    int maxAttempts,
    Duration totalBudget,
    Duration perAttemptTimeout,
    Duration baseDelay,
    Duration maxDelay,
    Duration minUsefulAttempt
) {
    public RetryPolicy {
        if (maxAttempts < 1 || maxAttempts > 10
                || totalBudget.isNegative() || totalBudget.isZero()
                || perAttemptTimeout.isNegative()
                || perAttemptTimeout.isZero()
                || baseDelay.isNegative() || baseDelay.isZero()
                || maxDelay.compareTo(baseDelay) < 0
                || minUsefulAttempt.isNegative()
                || minUsefulAttempt.isZero()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }
}
~~~

Cap `maxAttempts` below 10, `maxDelay` in seconds, and validate other bounds via configuration validators. Never allow arbitrary huge durations that overflow `toNanos` or `toMillis`.

### 13.2. Overflow-Safe Exponential Jitter

~~~java
import java.time.Duration;
import java.util.random.RandomGenerator;

public final class Backoff {
    private Backoff() {}

    public static Duration fullJitter(
            Duration base, Duration max,
            int failedAttempt, RandomGenerator random) {
        long maxMillis = max.toMillis();
        long capMillis = Math.min(base.toMillis(), maxMillis);
        if (capMillis <= 0 || maxMillis <= 0) {
            throw new IllegalArgumentException("Delay must be >= 1ms");
        }

        // failedAttempt=1 => base; attempt=2 => 2*base, etc.
        for (int n = 1; n < failedAttempt; n++) {
            capMillis = capMillis > maxMillis / 2
                ? maxMillis
                : Math.min(maxMillis, capMillis * 2);
        }
        // Policies use small practical delays, so cap+1 will not overflow.
        return Duration.ofMillis(random.nextLong(capMillis + 1));
    }
}
~~~

With `maxDelay` from milliseconds to a few seconds, doubling iteratively avoids `2^k` exponent overflow. Checking `capMillis > maxMillis/2` safely guards doubling; configuration validation must still bound `maxMillis` so `capMillis + 1` stays safe. You can add a minimum floor if 0 ms delays from full jitter are undesired, provided it stays consistent with `Retry-After` and deadlines.

### 13.3. Parsing Both Retry-After Formats

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public final class RetryAfter {
    private RetryAfter() {}

    public static Duration parseOrZero(String header, Instant now) {
        if (header == null) return Duration.ZERO;
        String value = header.trim();

        if (value.matches("[0-9]{1,10}")) {
            try {
                long seconds = Long.parseLong(value);
                // Very large values still exceed any interactive budget.
                return Duration.ofSeconds(Math.min(
                    seconds, 366L * 24 * 3600));
            } catch (NumberFormatException e) {
                return Duration.ZERO;
            }
        }

        try {
            Instant target = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            Duration wait = Duration.between(now, target);
            return wait.isNegative() ? Duration.ZERO : wait;
        } catch (DateTimeParseException e) {
            return Duration.ZERO;
        }
    }
}
~~~

`parseOrZero` returns zero on malformed headers so the policy falls back to local jitter; real systems should **safely log/emit metrics** for invalid headers. Injecting `Instant now` allows deterministic testing with a `Clock`. `HTTP-date` depends on wall clocks; if clock-skew compensation is needed, inspect the server `Date` header carefully to prevent negative waits or premature retries.

### 13.4. HTTP Client with Total Budget

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public final class ReportJobClient {
    private final HttpClient http;
    private final RetryPolicy policy;

    public ReportJobClient(HttpClient http, RetryPolicy policy) {
        this.http = http;
        this.policy = policy;
    }

    public HttpResponse<String> startReport(
            URI endpoint,
            String accessToken,
            String idempotencyKey,
            String stableJsonBody)
            throws IOException, InterruptedException {

        // System.nanoTime measures elapsed time; do not use it
        // to compute wall-clock timestamps for Retry-After HTTP-dates.
        long started = System.nanoTime();
        long budgetNanos = policy.totalBudget().toNanos();
        HttpResponse<String> lastResponse = null;
        IOException lastTransportFailure = null;

        for (int attempt = 1;
                attempt <= policy.maxAttempts(); attempt++) {
            long elapsed = Math.max(0, System.nanoTime() - started);
            long remainingNanos = budgetNanos - elapsed;
            if (remainingNanos
                    < policy.minUsefulAttempt().toNanos()) {
                break;
            }

            Duration currentTimeout = Duration.ofNanos(Math.min(
                remainingNanos,
                policy.perAttemptTimeout().toNanos()));

            // This body publisher can be regenerated cleanly per attempt.
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(currentTimeout)
                .header("Authorization", "Bearer " + accessToken)
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", idempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(
                    stableJsonBody, StandardCharsets.UTF_8))
                .build();

            HttpResponse<String> response = null;
            try {
                response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
                lastResponse = response;
                lastTransportFailure = null;

                // Return 2xx and any non-retryable status directly to caller.
                if (!retryableStatus(response.statusCode())) {
                    return response;
                }
            } catch (IOException ex) {
                // Post-send timeout has an unknown outcome,
                // so retry only because this POST has an idempotency contract.
                if (!retryableTransport(ex)) throw ex;
                lastTransportFailure = ex;
                lastResponse = null;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (attempt == policy.maxAttempts()) break;

            Duration local = Backoff.fullJitter(
                policy.baseDelay(), policy.maxDelay(),
                attempt, ThreadLocalRandom.current());
            Duration serverHint = response == null
                ? Duration.ZERO
                : RetryAfter.parseOrZero(
                    response.headers()
                        .firstValue("Retry-After").orElse(null),
                    Instant.now());

            Duration delay = local.compareTo(serverHint) >= 0
                ? local : serverHint;
            elapsed = Math.max(0, System.nanoTime() - started);
            remainingNanos = budgetNanos - elapsed;
            Duration remaining = remainingNanos <= 0
                ? Duration.ZERO
                : Duration.ofNanos(remainingNanos);

            // Do not sleep if insufficient useful time would remain
            // to issue the next attempt.
            if (delay.compareTo(
                    remaining.minus(policy.minUsefulAttempt())) >= 0) {
                break;
            }

            try {
                Thread.sleep(delay.toMillis());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
        }

        // Preserve the last HTTP response if received so callers see
        // original 429/503 and headers instead of masking with 500.
        if (lastResponse != null) return lastResponse;
        throw new IOException(
            "Retry attempts or time budget exhausted",
            lastTransportFailure);
    }

    private static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    private static boolean retryableTransport(IOException ex) {
        return ex instanceof HttpTimeoutException
            || ex instanceof ConnectException
            || ex instanceof SocketException;
    }
}
~~~

**Explicit limitations of this sample:** this is a **policy illustration** for a small, replayable POST whose server enforces idempotency. Do not drop it straight into production without testing. Production improvements needed:

- **`HttpClient` construction:** configure `followRedirects(HttpClient.Redirect.NEVER)` or a safe redirect policy, an explicit `connectTimeout`, and proxy settings; because `HttpClient` is injected, callers must configure it properly.
- **Body publisher:** must be replayable. `ofString` recreates the body safely; single-use streams or large multipart uploads require separate mechanisms.
- **Budget bounds:** `Duration.toNanos()` overflows for huge durations; validate sane upper bounds when constructing `RetryPolicy`.
- **Real timeouts:** `HttpRequest.timeout` bounds execution as supported by Java's HTTP client, yet still check DNS, connection pools, thread scheduling, body parsing, and cleanup; measure true end-to-end latency.
- **Do not retry all `IOException`s:** this sample allows specific timeout/connect/reset types; TLS certificate failures, invalid URIs, response parsing errors, or non-replayable requests must stop. Production classifiers need testing against your actual library and network stack.
- **HTTP 500:** excluded by default because it may indicate permanent errors; if an API defines transient 500s, opt in intentionally and monitor outcomes.
- **Budgets/cancellation:** synchronous `Thread.sleep` keeps the algorithm clear; reactive/async applications should use non-blocking schedulers and propagate cancellation/deadlines.
- **Idempotency:** callers must generate **one key per logical operation**, preserve it across retries, and never mutate the body. The server must genuinely enforce deduplication.
- **Authorization and secrets:** never log bearer tokens, sensitive payloads, or full idempotency keys; never forward tokens across redirects to untrusted hosts.

### 13.5. Example Initialization

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

RetryPolicy retryPolicy = new RetryPolicy(
    4,
    Duration.ofSeconds(6),
    Duration.ofMillis(1500),
    Duration.ofMillis(250),
    Duration.ofSeconds(2),
    Duration.ofMillis(100)
);

HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

ReportJobClient client = new ReportJobClient(http, retryPolicy);
// Caller generates one key per logical operation and preserves it
// across all attempts of client.startReport(...).
~~~

Under high load, never create a new `HttpClient` and connection pool per request; reuse the configured client. Callers must inspect the response: on `202`, read `Location` and track the operation; on a final `429/503`, propagate backoff guidance; on transport uncertainty, reconcile via the idempotency key or operation resource.

## 14. Integrating into a Spring Application

Spring offers several HTTP clients, and resilience libraries are frequently integrated into Java apps—yet **choosing a library does not replace policy design**. Rules must apply at the logical operation boundary where the application knows whether a request is retry-safe.

### 14.1. Application Boundary and Client Adapter

~~~mermaid
flowchart LR
    Web["Controller / use case"] --> Cmd["Logical command\nID + Idempotency-Key"]
    Cmd --> Retry["HTTP client adapter\nretry classifier + budget"]
    Retry --> Dep["Downstream REST API"]
    Dep --> Retry
    Retry --> Result["Result / error / uncertain outcome"]
    Result --> Web
    Metrics["Tracing + metrics"] -.-> Retry
~~~

Controllers should not hand-write `while (retry)` loops on every endpoint. An adapter can accept a `RetryContext` holding deadline, principal/tenant, and logical operation ID and execute attempts under policy. The business service decides when **not** to retry (e.g., already confirmed state) and how to reconcile post-timeout outcomes.

Hypothetical application YAML configuration:

~~~yaml
integration:
  report-service:
    retry:
      max-attempts: 4
      total-budget: 6s
      per-attempt-timeout: 1500ms
      base-delay: 250ms
      max-delay: 2s
      jitter: full
      retryable-statuses: [408, 429, 502, 503, 504]
~~~

This is **illustrative YAML**, not built-in Spring Boot auto-configured properties. Real usage requires `@ConfigurationProperties`, validation, and wiring into the HTTP client/retry component. Keep configuration centralized; prevent gateways from silently multiplying attempts via separate hidden policies.

### 14.2. Using Spring Retry or Resilience4j

Libraries like **Spring Retry** or **Resilience4j** assist with retries, backoff, circuit breakers, and metrics, provided you verify:

- Does the library's `maxAttempts` or `maxRetryAttempts` **include the initial attempt**? Libraries and versions differ.
- Does it support **genuine jitter** or only fixed exponential intervals?
- Is `Retry-After` parsed and honored, or do you need a custom interval function?
- Are HTTP errors surfaced as responses or exceptions? Does the classifier recognize `429/503`?
- Are **per-attempt timeouts** and **total deadlines** enforced separately?
- Does the library retry sit **outside or inside `@Transactional`**? Never repeat a transaction containing unguarded external side effects.
- Are retries already enabled in the HTTP transport, Spring Cloud Gateway, or service mesh?
- Do async/reactive retries use non-blocking schedulers and honor cancellation?

For example, `@Retryable` retries whenever a method throws an exception, yet if the method sends a non-idempotent `POST`, the annotation **cannot make that side effect safe**. Never annotate an entire service assuming all runtime errors are transient. Use explicit exception/predicate policies and shared caller deadlines.

### 14.3. Placing Transactions and Retries at the Right Boundary

If an internal DB transaction fails on an optimistic lock conflict, retrying the transaction can make sense when the logic re-reads state and causes no external effects; that is a **different decision** from retrying an HTTP POST already dispatched to an external service.

Dangerous example:

~~~text
@Transactional placeOrder():
    insert order into DB
    call external chargePayment()
    SQL error rolls back transaction
    retry entire placeOrder()

If chargePayment() already succeeded, the retry can double-charge.
~~~

Mitigations include transactional outboxes, sagas, payment-provider idempotency keys, state reconciliation, and clean transaction boundaries. **Backoff cannot cure broken transaction/side-effect boundaries.**

## 15. API Servers Should Support Polite Client Retries

Responsibility does not fall solely on clients. Servers reduce retry storms by:

- Returning `429 Too Many Requests` when quotas are exceeded instead of queuing infinitely.
- Returning `503 Service Unavailable` with `Retry-After` when a realistic recovery interval exists.
- Publishing idempotency contracts for critical side-effecting POSTs.
- Exposing operation monitor resources for background tasks so clients do not retry POSTs to poll progress.
- Returning stable error codes so classifiers know which failures are non-recoverable.
- Enforcing server/gateway quotas, concurrency caps, and backpressure.
- Returning semantic `201`/`202`/`200` codes rather than `200 {"success":false}` for errors requiring HTTP-level branching.

### 15.1. Spring MVC Example for 429

~~~java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class RateLimitAdvice {
    @ExceptionHandler(QuotaExceededException.class)
    public ResponseEntity<ProblemDetail> rateLimited(
            QuotaExceededException exception) {
        // Quota layer determines valid wait seconds.
        Duration wait = exception.retryAfter();
        long seconds = wait.isNegative() || wait.isZero()
            ? 1L
            : Math.max(1L,
                wait.getSeconds() + (wait.getNano() > 0 ? 1L : 0L));

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.TOO_MANY_REQUESTS);
        problem.setTitle("Too many requests");
        problem.setDetail(
            "Reduce request rate and retry after the indicated wait time.");
        problem.setProperty("code", "RATE_LIMITED");

        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .header(HttpHeaders.RETRY_AFTER, Long.toString(seconds))
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}

// Illustrative business exception emitted by the quota layer.
class QuotaExceededException extends RuntimeException {
    private final Duration retryAfter;

    QuotaExceededException(Duration retryAfter) {
        this.retryAfter = retryAfter;
    }

    Duration retryAfter() {
        return retryAfter;
    }
}
~~~

This snippet illustrates HTTP structure. In production, the quota layer must compute `retryAfter` from actual bucket/quota availability, guard against extreme values, and apply per-tenant/user/IP/operation policies. Notice **rounding up** fractional seconds so clients are not invited to retry early. Production policies must handle overflow, cap maximum wait seconds, and define behavior when quota recovery time cannot be predicted.

### 15.2. `202 Accepted` Means Poll, Never Continue Retrying Job Creation

Example:

~~~http
POST /v1/report-jobs HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: report-2026-11-cus82
Content-Type: application/json

{"type":"monthly-orders","month":"2026-10"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_419
Content-Type: application/json
Retry-After: 3

{
  "id": "op_419",
  "status": "QUEUED",
  "links": {"self": "/v1/operations/op_419"}
}
~~~

A compliant client will:

1. **Stop retrying POST** because the server accepted the job.
2. Save the operation URI per contract.
3. Call `GET /v1/operations/op_419` using a **separate polling policy**, respecting backoff/`Retry-After` if specified.
4. Stop polling upon `SUCCEEDED`, `FAILED`, or `CANCELLED`; never auto-create another job simply because it failed.

`Retry-After` on `202` here is a **contract-specific polling hint**, not a request to re-POST after 3 seconds. Sharing a single naive retry loop across all non-`200` responses is a common client bug.

### 15.3. Errors Requiring Reconciliation Rather Than Immediate Retry

If `POST /payments` hits a read timeout, the payment may already have executed. When an operation status endpoint by idempotency key or payment operation ID exists, reconcile per policy before creating another request. Financial transactions must adhere to business regulations and provider dedupe contracts; never apply sample retry code carelessly.

## 16. OpenAPI Documentation: Describing Limits and Retry-After

OpenAPI should document statuses and headers so generated or handwritten clients have full context:

~~~yaml
openapi: 3.1.0
info:
  title: Report Job API
  version: 1.0.0
paths:
  /v1/report-jobs:
    post:
      summary: Accept a report export request
      description: |
        When accepted, returns 202 with Location pointing to the
        operation monitor. Clients must not re-POST to check progress.
        Same Idempotency-Key and payload within the retention window
        reference the same logical operation per contract.
        429/503 may include Retry-After; retry only while deadline,
        same key/body, and attempt limits remain.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
          description: Deduplication key scoped by caller and operation
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [type, month]
              additionalProperties: false
              properties:
                type: {type: string, enum: [monthly-orders]}
                month:
                  type: string
                  pattern: '^[0-9]{4}-[0-9]{2}$'
      responses:
        '202':
          description: Job accepted, not yet complete
          headers:
            Location:
              required: true
              description: Operation monitor, not the output file
              schema: {type: string, format: uri}
            Retry-After:
              description: |
                Suggested wait before GETting the operation,
                per this API's polling convention.
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        '400':
          description: Invalid request
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '409':
          description: Idempotency key reused with different payload
        '422':
          description: Syntactically valid but unprocessable
        '429':
          description: Rate limited; see Retry-After if present
          headers:
            Retry-After:
              description: Delay-seconds or HTTP-date
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '503':
          description: Service temporarily unable to accept work
          headers:
            Retry-After:
              description: Delay-seconds or HTTP-date if provided
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Operation:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED]
        links:
          type: object
          additionalProperties: {type: string}
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

OpenAPI **has no single standard field that automatically forces every SDK to implement `maxAttempts`, jitter, and deadlines as designed**. Retry rules typically live in `description`, SDK profiles, integration guides, or organization-specific extensions. If using a vendor extension like `x-retry-policy`, clarify that it is **not** standard HTTP/OpenAPI semantics and tooling acts on it only when explicitly configured.

Document specifically: which methods are retryable, which errors are transient, `Idempotency-Key` retention, recommended retry bounds, `Retry-After` meaning, and post-timeout reconciliation. Declaring `429` in OpenAPI does not create a rate limiter or retry client on its own.

## 17. Observability: Measure Logical Operation Success, Not Just Attempts

Measuring only "count of 200 responses after retries" can falsely imply retries improved health while total requests tripled and p99 latency worsened.

### 17.1. Recommended Metrics

| Metric | Meaning | Warning Signal |
|---|---|---|
| `logical_operations_total` | User requests/logical tasks, **excluding** retry attempts | Baseline business traffic |
| `http_attempts_total` | Total HTTP sends to dependency | Rising faster than logical operations |
| `retry_attempts_total` | Resends after initial attempt | Retry storm or transient outage |
| `retry_attempts_per_operation` | Distribution of retries per operation | `maxAttempts` frequently hit |
| `retry_success_after_failure` | Rate of operations recovering after transient failure | Weigh benefit vs. cost |
| `retry_exhausted_total` | Stops due to attempt limit | Prolonged outage or misconfigured cap |
| `retry_budget_exhausted_total` | Stops due to deadline expiration | Tail latency, undersized budget |
| `retry_suppressed_total{reason}` | Stopped by non-retryable, quota, breaker, cancellation... | Shift in error distribution |
| `retry_after_wait_seconds` | Waits requested by server | Dependency throttling or overloaded |
| `logical_operation_latency` | **End-to-end** duration including attempts and waits | High p95/p99 despite fast single attempts |
| `downstream_429_503_rate` | Throttling/unavailability rate | Capacity or load-shedding plan needed |
| `idempotency_replay_total` | How often server received duplicate logical requests | Network or client retry volume |

Track **retry amplification**:

\[
A = \frac{\text{total attempts}}{\text{logical operations}}
\]

With 1,000 logical operations and 2,700 attempts, `A=2.7`. That alone does not prove a bug—it could reflect a brief dependency blip. Evaluate it alongside latency, error rates, system load, and successful recoveries.

### 17.2. Tracing and Logging

A trace may look like:

~~~text
logical_operation_id = op_419
idempotency_key_fingerprint = hash_or_redacted_id
attempt = 1    status = 503    elapsed = 120ms
retry_delay = 2s    source = Retry-After
attempt = 2    status = 202    elapsed = 210ms
logical_duration = 2.33s
outcome = ACCEPTED
~~~

Log only redacted values or irreversible fingerprints for idempotency keys and sensitive IDs; never log bearer tokens, payment cards, or raw request bodies. Across multiple tiers, carry a logical ID distinguishing attempts of one operation from brand-new operations.

**Never attach raw URLs, user IDs, or idempotency keys as high-cardinality metric labels.** Group by endpoint template, status class, dependency, and retry reason; use access-controlled traces/logs for individual debugging.

## 18. Testing a Retry Policy Without Real Wall-Clock Delays

Tests calling `Thread.sleep(1000)` repeatedly are slow and flaky on busy CI runners. Design your retry engine with injectable dependencies:

~~~text
RetryEngine
  - Clock/Ticker: measures elapsed time and deadlines
  - Sleeper/Scheduler: records wait durations without real sleeping
  - RandomSource: returns deterministic pseudo-random numbers in tests
  - HttpTransport: returns scripted statuses or throws scripted errors
  - RetryPolicy: maxAttempts, delays, timeouts, budget, classifier
~~~

While Java's `ReportJobClient` in section 13 illustrates the algorithm cleanly, it calls `System.nanoTime()`, `ThreadLocalRandom`, and `Thread.sleep` directly; for **deterministic unit tests**, extract those dependencies as above. Integration tests can use an HTTP mock server and real DB/operation store to verify idempotency semantics.

### 18.1. Classifier Test Matrix

| Case | Expectation |
|---|---|
| First attempt returns `201 Created` | Return immediately, 1 attempt, no sleep |
| First attempt returns `202 Accepted` | Stop retrying POST; monitor asynchronously |
| `400`, `401`, `403`, `422` | Do not retry request verbatim |
| `409` without transient contract | Do not retry blindly |
| `412`/`428` | Never strip precondition to retry |
| `408`/`429`/`502`/`503`/`504` | Retry when policy and budget permit |
| `500` not flagged transient | Do not retry in this sample |
| Read timeout after keyed POST | Retry same key/body per contract |
| Read timeout after unkeyed/unguarded POST | No auto-retry; reconcile |
| SSL certificate/hostname error | Do not retry |
| Cancellation before second attempt | Neither sleep nor send again |
| `429` with `Retry-After` exceeding budget | Do not retry |
| `429` with invalid `Retry-After` | Fall back to jitter; emit header-error metric |
| Empty retry bucket or open breaker | Send no new attempt |

### 18.2. Backoff/Jitter Test Matrix

| Input | Verification |
|---|---|
| Base 200 ms, cap 3,000 ms, failureIndex 1..6 | `C_k` equals 200, 400, 800, 1600, 3000, 3000 ms |
| Full jitter, random returns 0 | Delay is 0, without violating `Retry-After` |
| Full jitter, random returns max allowed | Delay does not exceed `C_k` |
| Equal jitter with cap 800 ms | Delay lies in 400–800 ms |
| Decorrelated jitter | Delay depends on previous delay, never exceeds max |
| Base near max or high attempt index | No integer overflow or negative numbers |
| Invalid base/max/attempts config | Rejected at construction |
| Clients with distinct random seeds | Schedules disperse; verify distribution via statistical load test |

**Testing randomness:** unit tests should not expect a real random number. Inject fake randomness to assert bounds and formulas; run separate statistical tests to check distribution spread.

### 18.3. Time-Budget Test Matrix

| Scenario | Expectation |
|---|---|
| `maxAttempts=1` | Zero retries regardless of transient error |
| `maxAttempts=4` with fast failures | At most 4 total sends |
| Per-attempt timeout 1.5s, remaining 0.4s | Attempt timeout clamped to 0.4s if above minUseful |
| Remaining 30 ms, minUseful 100 ms | No new attempt launched |
| Computed backoff 0.8s, remaining 0.5s | Does not sleep and send after deadline |
| Retry-After 5s, remaining 2s | Stops early; never shortens server hint to 2s |
| Time budget 6s under continuous 503s | Total elapsed bounded, allowing measured overhead |
| Wall clock jumps backward | Deadline stays anchored on monotonic elapsed time |
| Interrupt/cancel while sleeping | Stops retrying; preserves/propagates cancellation |
| Caller passes nearly exhausted deadline | Downstream does not grant itself a fresh full budget |

With fake clocks, advance time for **both attempt execution and sleeps**; advancing time only during sleeps misses attempts that exhaust the budget.

### 18.4. Testing Retry-After

~~~text
Header: Retry-After: 3
Now:    any
Expect: serverWait = 3s

Header: Retry-After: Wed, 18 Nov 2026 09:00:20 GMT
Now:    2026-11-18T09:00:15Z
Expect: serverWait ~ 5s

Header: Retry-After: Wed, 18 Nov 2026 09:00:10 GMT
Now:    2026-11-18T09:00:15Z
Expect: serverWait = 0s, then apply local backoff

Header: Retry-After: negative-or-garbage
Expect: fallback jitter + record invalid-header metric
~~~

When the API or proxy includes a `Date` header, test server/client clock skew. Never let a distant future date sleep a thread for days; interactive requests must terminate at their deadline.

### 18.5. End-to-End Test for Idempotency and Retries

1. Server receives `POST /orders` with key K and saves order; network mock **drops the 201 response**.
2. Client retries exact K and payload within budget.
3. Server returns the same order/`Location` or contract-equivalent response.
4. Assert exactly **one order** in the database and one logical business effect.
5. Send K with a changed payload: receive conflict error per policy, no new order.
6. Fire two concurrent requests with K: verify unique constraint/transaction prevents races.
7. Redeliver message to worker: no duplicate business effect.
8. Test retention: after key expiration, confirm client understands duplicate risk.

Never stop at asserting the client sent three times. A retry loop can send the "right number of attempts" and still create three orders if server idempotency is broken.

## 19. Practice Exercise: Recovering Report-Creation Failures

### 19.1. Prompt

A Java/Spring app calls an external REST API to generate reports. Contract:

- `POST /v1/report-jobs` accepts JSON, requires `Idempotency-Key`.
- Success returns `202 Accepted` with `Location: /v1/operations/{id}`.
- Server occasionally returns `429` or `503` with `Retry-After`.
- Connections occasionally reset after the server accepted the job.
- Mobile app waits at most **7 seconds** for job submission; actual report generation takes minutes and is tracked separately.
- Thousands of clients share the API during peak hours.

**Deliverables:**

1. Choose a retry policy: `maxAttempts`, `baseDelay`, `maxDelay`, jitter, `perAttemptTimeout`, `totalBudget=7s`, and minimum useful attempt; explain trade-offs.
2. Classify `202`, `400`, `409`, `429`, `500`, `502`, `503`, `504`, and resets/timeouts into retry or no-retry.
3. Write retry-loop pseudocode enforcing deadlines and keeping one **unchanged key** across attempts.
4. Given `503 Retry-After: 5` with 4 seconds left in budget: what must the client do, and why not shorten delay to 4 seconds?
5. Design stopping POST retries on `202` and switching to GET operation monitoring with a **separate polling budget**.
6. Explain how to prevent a retry storm when 3,000 clients receive `503` together.
7. Write a configurable `RetryPolicy` and unit tests with fake clock/sleeper/random.
8. Propose a server-side idempotency store and concurrent same-key/payload handling.
9. Write a concise OpenAPI excerpt covering `202`, `429`, `503`, `Retry-After`, and the idempotency header.
10. Draw sequence diagrams for a report creation succeeding after retry and one stopping on budget exhaustion.
11. Propose metrics proving whether retries reduce user-visible failures or add harmful load.

### 19.2. A Reference Policy Proposal

| Parameter | Illustrative Value | Rationale |
|---|---:|---|
| `maxAttempts` | 4 | 1 initial attempt + up to 3 retries |
| `totalBudget` | 7 seconds | Driven by user experience constraint |
| `perAttemptTimeout` | 2 seconds | Caps each attempt, clamped by remaining budget |
| `baseDelay` | 200 ms | Avoids immediate lockstep retries |
| `maxDelay` | 1.6 seconds | Caps wait growth within budget |
| Jitter | Full | Disperses 3,000 clients |
| `minUsefulAttempt` | 100 ms | Prevents futile attempts near deadline |
| Retry statuses | 408, 429, 502, 503, 504 | Only when retry-safe |
| Idempotency | Fresh key per job, fixed across attempts | Prevents duplicate jobs on lost responses |

These numbers must be **measured**: if normal API latency is 2.5 seconds, a 2-second timeout causes false timeouts and amplifies load. If quotas are strict or servers regularly send 10-second `Retry-After`, fail fast into a queued/lookup state rather than forcing retries inside 7 seconds.

### 19.3. Timing Calculations

**Scenario A:** `totalBudget=4s`, `maxAttempts=5`. Attempt 1 uses 0.9s, jitter waits 0.2s, Attempt 2 uses 0.9s. Attempt 2 returns `429 Retry-After: 3`. Total elapsed so far:

\[
0.9 + 0.2 + 0.9 = 2.0\;s
\]

Remaining time is **2.0s**, yet the server requests waiting **3.0s**. **Answer:** do not perform a third retry within this logical operation; return the error/limit to the caller without sending earlier than requested.

**Scenario B:** `maxAttempts=5`, `perAttemptTimeout=2s`, unjittered exponential delay with base 200ms and cap 3s. If all five attempts time out, maximum scheduled time is:

\[
5 \times 2s + (0.2+0.4+0.8+1.6)s=13s
\]

If the business budget is 6s, **`maxAttempts=5` alone is not enough** to bound duration; you need an overall deadline, shrinking attempt timeouts, and early termination before sleeping past budget.

**Scenario C:** 3,000 clients use a fixed 1s backoff and retry together. They still produce a spike of ~**3,000 requests** at +1s. Full jitter spreads traffic over an interval, backed by quotas and circuit breakers. **Never assume** adding jitter alone guarantees the backend stays healthy; measure request rate, concurrency, and SLOs.

### 19.4. Grading Expectations

A solid solution goes beyond quoting `2^n`. It must:

- Prove **no further POSTs are sent after receiving `202`**.
- Specify immutable idempotency key and payload across retries.
- Enforce both `maxAttempts` and overall deadline including sleeps.
- Honor `Retry-After` instead of using only local delays.
- Block retries on inappropriate 4xx and TLS/config errors.
- Address cancellation, concurrency, and multi-client load.
- Include server-side deduplication tests proving zero duplicate effects.

## 20. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement Design |
|---|---|---|
| Retrying immediately on `503` | Deepens overload | Exponential backoff + jitter + quotas |
| Exponential backoff with no jitter | Clients wake up in lockstep | Full/equal/decorrelated jitter |
| Writing `while(true)` retry loops | No stopping bound; hangs forever | `maxAttempts` and total deadline |
| Confusing `maxRetries` with `maxAttempts` | Off-by-one request counts | Explicitly define attempts inclusive of first send |
| `maxAttempts` with no per-attempt timeout | One hung call blocks indefinitely | Per-attempt timeout |
| Per-attempt timeout with no total budget | Total latency exceeds SLOs many times over | Overall deadline covering backoff too |
| Sleeping full `Retry-After` past deadline | Hangs user request pointlessly | Stop when hint exceeds remaining budget |
| Clamping 30s `Retry-After` to 2s `maxDelay` | Retries earlier than server asked | Honor hint or stop |
| Retrying all `500/4xx` and all `IOException`s | Retries permanent/config bugs, wastes load | Targeted classifier |
| Minting a new key on each POST retry | Duplicates orders/charges | Keep key and payload fixed per logical operation |
| Retrying POST after receiving `202` | Spawns duplicate jobs or wastes calls | Poll GET operation monitor |
| Gateway, SDK, and service all retrying silently | Request amplification | Coordinate retry ownership and deadlines |
| Retrying whole transaction containing external side effects | Double-executes external payments | Outbox, sagas, and idempotency |
| Using `If-Match` as an idempotency key | Confuses repeated sends with stale state | Use the right tool for each problem |
| Calling `Thread.sleep` inside reactive event loops | Blocks threads and tanks throughput | Non-blocking schedulers/cancellation |
| Tests using real sleeps without measuring attempt durations | Slow, flaky tests missing budget overruns | Fake clock/sleeper; assert total elapsed |
| Putting tokens/full idempotency keys in metric labels | Secret leaks and cardinality explosion | Redaction and low-cardinality metrics |
| Measuring only per-attempt success rate | Hides retry storms and high latency | Measure logical operations + amplification |

## 21. Self-Check Questions

**1. Does `maxAttempts=4` mean 4 or 5 sends?** Under this lesson's convention, **4 sends total**: initial attempt plus up to three retries. Never assume the same for every library without reading its documentation.

**2. Why is jitter needed when already using exponential backoff?** Because clients failing together compute the same backoff schedule; jitter disperses retry moments and flattens synchronized spikes.

**3. Is full jitter always best?** No. It disperses strongly yet can pick delays near 0. Choose based on SLOs, server hints, load, and benchmarks; equal and decorrelated jitter offer different trade-offs.

**4. When `Retry-After=8s` and 3s remain in deadline, should the client sleep 3s and retry?** No. Budget cannot accommodate both the requested wait and a subsequent request; stop the logical retry instead of sending early.

**5. Does a timed-out POST mean the server never processed it?** No. The server may have committed and lost only the response. Use idempotency or reconciliation—never blind retry.

**6. Should `202 Accepted` be in the retry status list?** Not for **job-initiating POSTs** that were already accepted; switch to monitoring the operation resource. If an API uses `Retry-After` on 202 as a polling hint, that belongs to the separate polling contract.

**7. Can `409 Conflict` be retried?** Not by default. Inspect the error code and business state; retry only when the contract defines a specific conflict as transient and how to handle it.

**8. PUT is idempotent, so is `If-Match` still needed?** When protecting against overwriting concurrent updates by other clients, **yes**. Idempotency alone does not stop a stale PUT from clobbering someone else's newer value.

**9. Why is a per-attempt timeout insufficient?** Because multiple attempts plus sleep intervals can push the logical operation far past allowed limits. Enforce an overall deadline and clamp each attempt to remaining time.

**10. If three tiers each allow three attempts, how many calls can reach the bottom tier?** In the worst case, **27**, if every attempt at an upper tier triggers all three attempts below. Actual counts depend on error patterns and stopping rules.

**11. How do you properly measure "retry success"?** Measure at the logical operation level—total latency, attempt counts, cost, and business effects—not just the final request's status code.

**12. If the user cancels, should the client keep retrying in the background?** Never automatically. Propagate cancellation to the retry scheduler and stop new sends; if the server may already have accepted work, reconcile or cancel at the business layer per contract.

## 22. Pre-Production Retry Policy Checklist

### Retry Safety

- [ ] Identified which endpoints/methods and **business effects** are genuinely retry-safe.
- [ ] Side-effecting POST/PATCH calls are protected by idempotency or equivalent before retrying.
- [ ] Keys and request bodies remain identical across attempts of one logical operation.
- [ ] Post-send timeouts route to outcome reconciliation rather than assuming unexecuted.
- [ ] `202` stops job-creation retries and transitions to monitoring.

### Timing and Attempt Bounds

- [ ] `maxAttempts` clearly specifies **whether the initial call is included**.
- [ ] Configured `perAttemptTimeout`, `totalBudget`/deadline, and minimum useful attempt.
- [ ] Budget tracks attempts, backoff, and overhead using monotonic elapsed time.
- [ ] Neither sleeps nor sends occur when delay exceeds remaining budget.
- [ ] Supports cancellation from parent requests or users; no infinite loops.
- [ ] Uses capped backoff, jitter, and overflow-safe arithmetic.

### HTTP, Server Hints, and Load

- [ ] Explicit classifier for status codes and transport errors; no indiscriminate 4xx/5xx retries.
- [ ] Parses both delay-seconds and HTTP-date for `Retry-After`.
- [ ] Never truncates `Retry-After` to retry earlier than server requested.
- [ ] Caps retry capacity/rate/quota; uses circuit breakers/bulkheads where needed.
- [ ] Audited retries enabled across SDK, proxy, mesh, gateway, and workers.
- [ ] Mitigates request amplification; never resets deadlines at downstream tiers.

### Contract, Testing, and Operations

- [ ] OpenAPI documents statuses, headers, idempotency, `Retry-After`, and operation tracking.
- [ ] Unit tests inject fake clock/sleeper/random and assert attempt counts and total duration.
- [ ] Integration tests cover post-commit lost responses, concurrent duplicate keys, and worker redelivery.
- [ ] Load tests simulate many clients hitting 429/503 to observe thundering herd and total traffic.
- [ ] Metrics separate logical operations, attempts, retries, budget exhaustion, and amplification.
- [ ] Logs/traces carry safe correlation IDs without exposing credentials or raw sensitive keys.

## 23. Key Takeaways

A reliable retry policy is far more than **"retry three times"**. It must answer **whether retrying is allowed**, **how long to wait**, **whether another attempt fits inside the budget**, and **whether side effects could duplicate**.

Start from HTTP semantics and **idempotency** contracts, classify transient failures strictly, apply **capped exponential backoff with jitter** to prevent synchronized load spikes, honor `Retry-After`, combine **`maxAttempts` with an overall deadline**, and measure effectiveness across **logical operations**. In Java/Spring, libraries are only execution plumbing; true safety comes from sound retry boundaries, server-side business guarantees, and tests simulating timeouts, concurrency, and overload.
