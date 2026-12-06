# `Retry-After` with `429` or `503` Responses

## Lesson Objectives

After completing this lesson, you can:

1. Distinguish **`429 Too Many Requests`** from **`503 Service Unavailable`**, particularly regarding rate-limit causes vs. service availability.
2. Parse the **`Retry-After`** header in both **`delay-seconds`** and **`HTTP-date`** formats, and compute the wait duration before retrying.
3. Explain why **`Retry-After` is a timing hint**, neither a guarantee that the server will succeed afterward nor permission to retry a non-idempotent operation.
4. Coordinate `Retry-After` with **exponential backoff**, **jitter**, attempt limits, overall deadlines, retry budgets, and cancellation.
5. Handle missing headers, invalid syntax, huge values, dates in the past, clock skew, and intermediary effects.
6. Design controlled retries for `GET`, `HEAD`, and contract-governed writes; never blindly resend a payment `POST` when the prior outcome is uncertain.
7. Read raw HTTP messages, write illustrative Java client/server code, use `curl`, and build test suites for rate limiting and overload.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module focuses on the HTTP request–response lifecycle via URLs, methods, status codes, headers, bodies, protocol versions, and connections, alongside caching, redirects, content negotiation, and transport errors. This topic dives into a common header sent when the server wants clients to **slow down request rates or pause until service recovery**.

> **Core mindset:** `429`/`503` explains **why the current attempt could not be served as expected**; `Retry-After` states **how long the server suggests waiting**; and **method + API contract + operation state** decide **whether resending is even allowed**.

---

## 1. Opening Scenario: Many Clients Retrying Together

A client calls:

```http
GET /catalog/items?category=books HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server enforces per-account rate limiting, returning:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Account exceeded request limit."
}
```

If the client immediately fires 50 retries, it violates the server's suggested pace, adds load to the API, and keeps getting rejected.

In another scenario, the system is under maintenance and returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service temporarily unavailable for maintenance."
}
```

In both responses, `Retry-After` conveys a **suggested wait interval**. Yet `429` and `503` **are not two spellings of the same root cause**.

### Two Questions to Separate

- **Why was it rejected/unavailable?** Read the HTTP status and error contract.
- **When might another attempt be considered?** Read `Retry-After` and check the retry policy.

Plus a third question: **"Is resending this request even safe?"** Status and headers alone cannot answer that.

## 2. `429 Too Many Requests`: Rate Limiting or Quota

`429 Too Many Requests` indicates **the user/client has sent too many requests in a given amount of time**, as defined by the server. In HTTP, this response may include `Retry-After` indicating how long to wait before making a new request.

The limit may apply to:

- Requests per second/minute.
- Quota per **API key**, access token, or account.
- Limits per tenant, user, merchant, or IP.
- Rate limiting at an **API gateway**, CDN, reverse proxy, or origin.
- Limits on expensive operations per resource or endpoint.

**HTTP does not mandate that every `429` be scoped "per IP" or "per minute."** The server/API must document scope, thresholds, reset rules, and usage hints.

### Per-Account Limit Example

Hypothetical contract:

```text
Account A: up to 100 GET /catalog requests per 60 seconds
Account B: separate quota
```

When A exceeds its quota, A's `GET` receives `429`, while B still succeeds.

Do not "work around" rate limits by:

- Minting unlimited tokens/identities to bypass quotas.
- Rotating IPs constantly to evade published provider limits.
- Spawning more threads to outrace the limiter.
- Retrying immediately instead of waiting or throttling.

The right approach is **throttling traffic, managing concurrency, respecting limits, and adjusting quota contracts if needed**.

## 3. `503 Service Unavailable`: Service Temporarily Unable to Serve

`503 Service Unavailable` indicates the server is **currently unable to handle the request**, typically due to temporary overload or scheduled maintenance. It implies a condition expected to be temporary, yet **gives no hard guarantee of when recovery will occur**.

Examples:

- Scheduled maintenance.
- Overloaded worker/connection pools.
- Critical dependency temporarily unavailable.
- Gateway shedding traffic to protect origin.
- A service region undergoing infrastructure failover.

With `503`, the server **may send `Retry-After` to estimate how long the service will be unavailable**.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store

Service is under maintenance, please try again later.
```

### Do Not Equate `503` with a Single Client's Fault

`503` reflects service capacity or operational conditions more than one user exceeding a personal quota. Still, this is a distinction of **status semantics**, not a claim that the entire system is down or every client sees the same status.

One node may be overloaded while another is healthy; one API may return `503` while other APIs serve normally.

### `503` Is Not Proof a Write Failed to Commit

If a gateway returns `503` after upstream began processing, or an error occurs building the response post-commit, the client can receive `503` even though a business effect already happened. Thus, **never automatically retry every `POST` merely upon seeing `503`**.

## 4. Quick Comparison: `429` vs. `503`

| Criterion | `429 Too Many Requests` | `503 Service Unavailable` |
| --- | --- | --- |
| Focus | Client/user sent too many requests per limit | Server currently unable to serve, typically overload/maintenance |
| Common causes | Rate limit, quota, throttling | Overload, maintenance, dependency unavailable |
| Scope | API-defined: account, token, IP, endpoint… | May be a node, service, or system region |
| `Retry-After` | **May** be present | **May** be present |
| Header mandatory? | No | No |
| Proves prior request was not processed? | No | No |
| Authorizes `POST` retry on its own? | No | No |
| What should client do? | Throttle, respect scope/quota; wait if retry is safe | Reduce load, backoff, wait for recovery if retry is safe |
| Should server explain reason? | Useful error body/contract recommended | Temporary unavailability details where appropriate |

### Never Pick a Status Solely to "Make Clients Retry"

A server should not return `429` simply because a downstream dependency glitched, nor return `503` simply because **one account** exceeded its quota if that misrepresents the API's actual semantics.

Both sit in 4xx/5xx:

- `429` is **4xx**, signaling a limit tied to client/user request volume.
- `503` is **5xx**, signaling the service cannot fulfill the request right now.

`Retry-After` adds wait-timing semantics; **it does not replace the status code**.

## 5. Exact Semantics of `Retry-After`

`Retry-After` is an HTTP response header stating **how long the client should wait before making a follow-up request**, or **a timestamp after which follow-up requests may be considered**.

Under HTTP semantics (RFC 9110), servers may use it with `503` to indicate expected unavailability duration, or with certain 3xx redirects to specify minimum wait before following the redirect. `429` (defined in RFC 6585) may also carry `Retry-After`.

### What This Header Does **Not** Mean

`Retry-After` does **not**:

1. Guarantee the next attempt will return `200`.
2. Guarantee quotas reset at that exact instant.
3. Guarantee the server did not process the first request.
4. Make `POST` or `PATCH` idempotent.
5. Clear `If-Match`/`If-None-Match` preconditions.
6. Replace `maxAttempts`, overall deadlines, retry budgets, or cancellation.
7. Permit clients to bypass rate limits on other requests.
8. Serve as a queueing mechanism or status-tracking endpoint.

A semantically compliant client may **choose not to retry**, even when the server sends `Retry-After`—for instance, when only 2 seconds of deadline remain while the server asks to wait 30 seconds.

## 6. First Format: `delay-seconds`

`Retry-After` can be a **non-negative** decimal integer representing **seconds** to wait:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

Interpretation:

```text
Retry-After: 5
=> wait 5 seconds
=> equivalent to 5000 milliseconds
```

Examples:

| Header | Interpretation |
| --- | --- |
| `Retry-After: 0` | No extra wait demanded by header; retry still needs other conditions |
| `Retry-After: 1` | Wait 1 second |
| `Retry-After: 15` | Wait 15 seconds |
| `Retry-After: 120` | Wait 120 seconds |
| `Retry-After: 0.5` | **Invalid** under delay-seconds syntax |
| `Retry-After: -2` | **Invalid**: not non-negative |
| `Retry-After: 5ms` | **Invalid**: units must not be appended |
| `Retry-After: soon` | Neither valid delay-seconds nor valid HTTP-date |

### Common Unit Conversion Bug

```text
Wrong: Retry-After: 5 -> Thread.sleep(5)     // 5 milliseconds
Right: Retry-After: 5 -> wait 5000 ms
```

In Java, `Thread.sleep(long)` takes milliseconds. Other timers take `Duration` or other units. Always parse **HTTP syntax** first and convert carefully to the library's unit.

### Huge Numeric Values

If a server or intermediary sends a number with hundreds of digits, the parser must never overflow `long` or millisecond conversions into negative values.

Defensive measures:

- Validate character syntax.
- Parse with overflow checks or saturation.
- If wait exceeds deadline, **stop**; never truncate down to milliseconds and retry early.
- Record metrics/logs for anomalous responses without logging unbounded untrusted header values.

## 7. Second Format: `HTTP-date`

Servers can also specify an **absolute timestamp** as an HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

Standard syntax is IMF-fixdate (canonical HTTP-date):

```text
day-name, DD Mon YYYY HH:MM:SS GMT
```

Structure components:

| Component | Example | Meaning |
| --- | --- | --- |
| Day name | `Tue` | Day of week |
| Day | `01` | Day of month |
| Month | `Jan` | Abbreviated English month name |
| Year | `2030` | Four-digit year |
| Time | `00:00:00` | Hour:minute:second |
| Timezone | `GMT` | GMT timezone |

### Computing the Wait Duration

Suppose (illustratively) the client clock's current time is:

```text
2029-12-31 23:59:55 GMT
```

Header specifies:

```text
2030-01-01 00:00:00 GMT
```

Computed wait is roughly **5 seconds**, assuming accurate clocks and negligible extra latency.

```text
wait = retryAfterInstant - estimatedNow
wait = max(0, wait)
```

Never parse an HTTP-date in local timezone. `Tue, 01 Jan 2030 00:00:00 GMT` **does not mean 00:00 Vietnam time**.

### Dates in the Past

If the header points to a timestamp already passed, header-derived wait can be **0**. Still, apply **local backoff/jitter** if the error is likely transient and retrying is safe.

### Legacy Date Formats

HTTP permits certain historical date formats for compatibility. New servers should emit IMF-fixdate; clients should evaluate whether to support standard legacy variants. This lesson's Java samples parse common RFC 1123 format; **do not claim support for every historical HTTP-date string without implementing them**.

## 8. Clock Skew and Network Latency Affect HTTP-Dates

`Retry-After: 10` in delay-seconds does not directly depend on calendar clocks. Conversely, HTTP-date `Retry-After` requires estimating **what time it is now**.

Sources of discrepancy:

- Fast or slow client clocks.
- Drifted server clocks.
- Network transit latency of the response.
- Gateways/proxies adding or altering metadata.
- Responses generated earlier than client receipt.
- Responses served from caches/intermediaries per policy.

### Distinguishing Two Clock Types

| Need | Appropriate clock | Java example |
| --- | --- | --- |
| Parse HTTP-date and compare to real time | Wall clock | `Instant.now()` |
| Measure elapsed time inside a retry workflow | Monotonic clock | `System.nanoTime()` |
| Propagate deadlines to other hosts | Duration remaining or protocol deadline | Never send `nanoTime()` directly |

`System.nanoTime()` **carries no global calendar epoch**. Never subtract it from an HTTP-date timestamp.

### How Do `Date` and `Age` Relate?

A response may include:

```http
Date: Tue, 01 Jan 2030 00:00:00 GMT
Age: 2
```

- `Date` describes message origination time at the origin per HTTP semantics.
- `Age` (when present via caches) estimates response age.

They offer context on **clocks and response staleness**, yet **neither replaces `Retry-After`** nor guarantees when quotas reset. Production clients can estimate age and clock skew carefully while avoiding brittle assumptions when intermediaries omit or modify headers.

### Stale Response Trap

Do not cache an old `429` response and repeatedly sleep `Retry-After: 10` **from each cache read** as if the server just emitted it, unless caching architecture explicitly guarantees those semantics.

Rate-limit/overload APIs usually apply conservative caching policies like `Cache-Control: no-store` for per-account data. Check explicit cache policies rather than substituting idempotency or `Retry-After` for cache control.

## 9. Is Returning `Retry-After` Mandatory on `429` or `503`?

**No.** Both `429` and `503` **may** carry `Retry-After`, yet neither requires it on every response.

Two semantically valid responses:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

and:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain; charset=utf-8

Temporarily unavailable
```

### What Should the Client Do When the Header Is Absent?

If the request **is eligible to retry**, the client can use:

1. Per-endpoint default backoff.
2. Jitter to disperse retries.
3. Attempt limits.
4. Overall deadline.
5. Retry budget/circuit breaker.
6. Other rate-limit headers **only if genuinely published and defined by the API**.

Never treat an absent header as **"retry immediately."**

### What Should the Server Do When Recovery Time Is Unknown?

If recovery time cannot be estimated, avoid inventing an arbitrary `Retry-After` that **promises** recovery. Returning `503` with a helpful error body lets clients use bounded backoff.

When a maintenance window is known, the server can supply a matching HTTP-date or delay-seconds, recognizing it remains an **estimate/guidance**, not an absolute uptime pledge.

## 10. Malformed Headers or Conflicting Multiple Values

Response inputs must be parsed defensively.

Anomalous examples:

```http
Retry-After: -1
```

```http
Retry-After: 1.5
```

```http
Retry-After: tomorrow
```

```http
Retry-After: 999999999999999999999999999999999999999
```

Trickier cases:

- Repeated headers with conflicting values.
- Folded/combined strings becoming unparseable.
- HTTP-date whose weekday contradicts the calendar date.
- Strange whitespace, invalid encodings, or oversized values.
- Intermediaries altering/truncating headers.

### Sound Handling Policy

- Accept **a single unambiguous valid value** per supported grammar.
- If unparseable, use a defined fallback backoff—**never assume 0 seconds**.
- If valid yet huge, compare against deadline and stop new attempts rather than retrying early.
- If multiple conflicting/ambiguous values appear, apply defensive defaults, emit telemetry, and never guess wildly.
- Never crash the application over one bad header.
- Avoid logging huge untrusted headers unboundedly.

**Note:** a large `Retry-After` does not mean holding a thread asleep for days. When the deadline expires, end the interactive call; if the product supports durable background workflows, rescheduling belongs at the application layer.

## 11. Processing Order: Status → Repetition Safety → Wait Duration

One clean decision structure:

```mermaid
flowchart TD
    A[Receive HTTP response] --> B{Status met goal?}
    B -- Yes --> C[Done, no retry]
    B -- No --> D{429 or 503?}
    D -- No --> E[Classify status per separate contract]
    D -- Yes --> F{Request safe to resend?}
    F -- No --> G[Do not retry blindly; query or reconcile]
    F -- Yes --> H{Body replayable and state valid?}
    H -- No --> I[Stop or restore request source]
    H -- Yes --> J{Attempts, deadline, budget left and not cancelled?}
    J -- No --> K[Stop with reason code]
    J -- Yes --> L[Parse Retry-After if present]
    L --> M[Compute backoff + jitter]
    M --> N{Enough deadline left after waiting?}
    N -- No --> K
    N -- Yes --> O[Cancellable wait]
    O --> P[Resend same operation per contract]
    P --> A
```

Key point: **never hit `Retry-After` and blindly `sleep` then retry**. Verify the contract and stop conditions **before** factoring the header into retry timing.

### Recommended Verification Sequence

1. Is the HTTP response actually the final outcome for the operation?
2. Does the status fall within retry-eligible errors?
3. Are method and business logic safe to repeat?
4. Can body/headers still replay the original intent faithfully?
5. Does the caller still want the result, with deadline and attempts remaining?
6. Is `Retry-After` valid?
7. How long does local backoff/jitter suggest?
8. What wait interval honors the server without breaching the deadline?
9. After waiting, has any new condition (cancellation, exhausted budget, finished operation) triggered a stop?

## 12. Combining `Retry-After` and Backoff

When server instructions are absent, clients typically draw delays from a policy like **capped exponential backoff + full jitter**:

```text
cap(r) = min(maxDelay, baseDelay * 2^(r - 1))
localWait(r) = Uniform(0, cap(r))
```

Here `r=1` is the **first retry** (second attempt).

When `Retry-After` holds a valid value:

```text
wait = max(localWait, retryAfterWait)
```

Example:

```text
Retry #3:
    exponential cap = 800 ms
    full jitter draws = 275 ms

Server:
    Retry-After: 4
    retryAfterWait = 4000 ms

wait = max(275, 4000) = 4000 ms
```

### Why `max`?

If the client used only the 275 ms jitter, it would **retry sooner** than the server's 4-second hint. If it used only `Retry-After`, it might ignore its own minimum pause/circuit policies and align many clients on one timestamp.

`max` is a prudent combination; applications may add jitter **past `Retry-After`** to avoid synchronization when deadline permits.

### Compromise Between Delay and Deadline

```text
Remaining deadline: 2 seconds
Retry-After asks: 15 seconds
=> Do not sleep 15 seconds in an interactive operation.
=> Do not retry at 1 second to "make the deadline."
=> Stop sending new attempts, return appropriate status.
```

If an application uses durable background retry queues, it can **schedule a later attempt** with durable identity and safety guards, though that is no longer an active interactive HTTP wait.

## 13. Post-`Retry-After` Jitter Helps When Many Clients Unblock Together

Suppose a server sends the same header to thousands of clients:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

If every client wakes at exactly 30 seconds, a **new synchronized spike** can hit.

A policy can apply:

```text
minimumWait = 30 seconds
extraJitter = Uniform(0, 5 seconds)
actualWait = minimumWait + extraJitter
```

All new attempts fire **no earlier than** 30 seconds while spreading out across different timestamps.

### Extra Jitter Is Not Always Necessary

- With short `Retry-After` and low traffic, extra jitter may be negligible.
- An API may require aligned requests per scheduler or batch windows.
- Short-deadline interactive endpoints leave no room for extra jitter.
- If multiple services share a central queue/scheduler, a central limiter can outperform per-client jitter.

**The goal is smoothing peak load**, not inflating response latency needlessly.

## 14. `429` Requires Throttling Down, Not Sleeping Then Firing at Full Speed Again

A common design bug:

```text
Send 100 requests/second
Receive 429
Sleep 5 seconds
Resume 100 requests/second
Receive 429 again
```

`Retry-After` handles **a single rejection**, not **continuous send-rate control**.

### Combining Traffic-Control Mechanisms

| Mechanism | Purpose |
| --- | --- |
| **Client-side rate limiter** | Keeps request pace within published quota |
| **Concurrency limit** | Caps simultaneous in-flight requests |
| **Bounded queue** | Smooths bursts without unbounded accumulation |
| **`Retry-After` handling** | Pauses after server hints |
| **Backoff/jitter** | Reduces synchronized retries when detailed hints are absent |
| **Retry budget** | Prevents failed requests from multiplying traffic |
| **Circuit breaker** | Blocks calls to persistently failing services |
| **Quota-aware scheduler** | Allocates calls across users/jobs within quotas |

### Rate-Limit Scope Must Come from the Contract

A `429` might affect only **one API key**, not the entire application. Conversely, if quota is account-wide, throttling only **one endpoint** will not suffice.

Never guess scope from the status code alone. When multiple workers share a quota, they should share rate-limit state or a central coordinator so each worker doesn't assume "I still have full quota."

## 15. `503` Requires Assessing Service Health, Not Just Rate Limits

For overload or maintenance:

- Reducing client concurrency/throughput can matter more than individual sleeps.
- Retry storms prevent service recovery.
- Jittered backoff reduces synchronization.
- `Retry-After` may reflect a maintenance window or overload estimate.
- Circuit breakers and load shedding protect dependencies.
- Applications need fallbacks or graceful degradation where possible.

### `503` May Not Be Fixed by Retrying

A backend can return `503` continuously due to broken config or an extended dependency outage. Retrying endlessly only wastes resources.

Example:

```text
Attempt 1 -> 503
Backoff 200 ms
Attempt 2 -> 503
Backoff 400 ms
Attempt 3 -> 503
Stop because maxAttempts = 3
```

**Stopping** proves neither backend recovery nor permanent failure. It simply indicates the client reached its configured cap.

## 16. `Retry-After` Does Not Replace Idempotency

HTTP defines certain methods as **idempotent**: multiple identical requests have an intended effect equivalent to one request. Methods like `POST` and `PATCH` carry no default guarantee.

| Method | Safe? | Idempotent per HTTP semantics? | On `429`/`503` |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Usually eligible for bounded retry after waiting |
| `HEAD` | Yes | Yes | Similar to GET |
| `OPTIONS` | Yes | Yes | Can retry when needed and permitted |
| `TRACE` | Semantically yes | Yes | Usually disabled for security |
| `PUT` | No | Yes | Same target/body/precondition; check side effects and concurrency |
| `DELETE` | No | Yes | Can retry per contract; later status may differ |
| `POST` | No | Not by default | Needs application idempotency or proof unapplied |
| `PATCH` | No | Not by default | Depends on patch and contract |

### GET Example

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
```

If deadline and budget remain, the client can wait and retry. Compliant GET requests ask for no extra write effects upon repetition.

### Side-Effecting POST Example

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND"}
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
```

**Never conclude "wait 10 seconds then send a new POST safely."** If the request entered processing before the error, payment may already have occurred—especially across proxies/gateways or post-commit failures.

### Conditions Making POST Retries Safer

- API publishes support for `Idempotency-Key` or an operation reference.
- Key binds to one **business intent** and remains identical across attempts.
- Payload/fingerprint and scope remain constant.
- Server implements atomic dedup and retains outcomes for replay/reconciliation.
- Key TTL has not expired, or reconciliation runs upon expiry.
- Error/retry is permitted by the contract.
- Deadline, max attempts, backoff/jitter, and `Retry-After` are respected.

You cannot achieve those guarantees **merely** from a server's `Retry-After` header.

## 17. Uncertain Outcomes After Timeout/`503`

A client can receive `503` after a request traversed a gateway and the server partially or completely processed it.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Order API
    participant D as Database
    C->>G: POST /orders, key K
    G->>S: Forward request
    S->>D: Create order 101
    D-->>S: COMMIT
    Note over G: Upstream response not received in time
    G-->>C: 503 or 504 per gateway behavior
    Note over C: Outcome uncertain
    C->>G: Query status of K or retry same key per contract
    G->>S: Reconcile K
    S-->>C: Order 101 result, no new order created
```

This is an architectural illustration; `503` vs. `504` depends on actual cause and gateway status mapping. **`504 Gateway Timeout` describes upstream timeouts more accurately; never arbitrarily turn every timeout into `503`.**

### Unknown Outcomes Differ from Pre-Processing `429` Rejections

A rate limiter designed to check quotas **before invoking the handler** knows the request was rejected prior to effects. Still, external clients should not blindly treat every `429` as guaranteed zero-effect unless contract and architecture establish it.

For critical transactions, **proof of execution** comes from idempotency records, operation status, transaction references, or authoritative business sources.

## 18. `Retry-After` with `202 Accepted` and Redirects: Avoid Mixing Concepts

This lesson focuses on `429` and `503`, yet the same header name appears in other contexts.

### `202 Accepted` for Async Jobs

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
Content-Type: application/json

{"jobId":"99","status":"PENDING"}
```

`202` means the request was accepted for processing, **not that background work is complete**. When a polling contract exists, clients use `GET /jobs/99` rather than resending `POST /jobs` to "get the result."

Some APIs communicate polling intervals via dedicated metadata or `Retry-After` by contract. Never mistake `202` for `503` and run the same retry loop.

### Redirects

```http
HTTP/1.1 302 Found
Location: /new-location
Retry-After: 5
```

In redirects, `Retry-After` can indicate the **minimum delay before following the redirect**, not "retry `/old-location` after 5 seconds." Follow HTTP rules for method rewriting/body preservation and redirect status codes.

### Cache Validation

`304 Not Modified` signals conditional GET/cache validation, **not an error needing `Retry-After`**. Exclude `304` from general error-retry lists.

## 19. Overall Deadlines Can Prevent Using `Retry-After` to Retry

Suppose policy is:

```text
maxAttempts = 3          # includes initial send
perAttemptTimeout = 2s
overallDeadline = 8s
baseBackoff = 200ms
maxBackoff = 2s
```

Timeline:

```text
t=0.00   GET attempt 1 starts
t=2.00   Attempt 1 times out
t=2.35   350 ms jitter backoff ends
t=2.35   GET attempt 2 starts
t=3.10   Server returns 429 Retry-After: 10
t=8.00   Overall deadline expires
t=13.10  Earliest time to satisfy 10s wait if continuing
```

**Right decision:** do not start a third attempt in this operation because wait time exceeds the deadline.

### Never Reset the Deadline Between Attempts

Wrong:

```text
Attempt 1 gets 8 seconds
Attempt 2 gets another 8 seconds
Attempt 3 gets another 8 seconds
=> This is not an 8-second overall deadline.
```

Right: start an intent with **one deadline timestamp** and account for all request, backoff, jitter, `Retry-After`, and related durations.

### Client Units

| Value | Example | Watch out |
| --- | --- | --- |
| Server delay-seconds | `Retry-After: 10` | 10 seconds |
| Local backoff | 350 ms | Milliseconds |
| Per-attempt timeout | 2 s | Often a `Duration` |
| Remaining deadline | 4.9 s | Must update after every wait |
| Idempotency TTL | 24 h | Not a retry deadline |

Never let a seconds-vs-milliseconds mismatch trigger premature retries or 1,000× longer sleeps.

## 20. When Multiple Layers Retry

An application call may traverse:

```text
Client SDK -> API Gateway -> Service -> Downstream
```

If each layer allows up to 3 attempts uncoordinated, one logical operation can trigger **up to 27 calls** to the deepest layer when all layers exhaust attempts.

### `Retry-After` Can Be Processed at Multiple Layers

- Gateway may hold requests or emit `429`.
- Origin may return `503` to gateway.
- SDK may handle final response.
- Some layers may apply different delays or retry silently before the client sees anything.

Clarify:

1. Who owns the retry decision?
2. Which layer owns rate-limit scope?
3. How are deadlines and retry budgets propagated?
4. Is upstream `Retry-After` forwarded, modified, or consumed properly?
5. Which layer guarantees write idempotency?
6. How are **total upstream attempts** measured, not just client-visible requests?

A client waiting 10 seconds properly can still cause load amplification if the gateway silently retried 5 times while the backend was overloaded.

## 21. Client-Side Rate Limiting and Retry Budgets

`429` typically happens when clients exceed quotas. Waiting per-response is not enough; clients need **rate pacing**.

### Simple Policy Sketch

```text
for each account:
    maximum concurrency = 5
    local rate limiter = 20 requests/second
    retry budget = 10 retries per 100 initial requests
    maxAttempts per logical operation = 3
```

Numbers are purely illustrative. Real APIs use different quotas or dynamic limits.

### Why Are Retry Budgets Needed?

`maxAttempts=3` caps **one** operation. Yet if 10,000 concurrent operations receive `503`, retries can spawn 20,000 new requests.

Retry budgets cap **service-level retry volume**, easing load during broad backend outages. Once exhausted, stop non-essential retries even if individual operations have attempts left.

### Circuit Breakers and Load Shedding

When many `503`s occur, circuit breakers can open to block calls temporarily; never treat `Retry-After` as permission to **bypass an open breaker**.

If jobs are queued, cap queue size and drain rates. Never retain unbounded jobs in memory just to wait out a huge `Retry-After`.

## 22. Good Server Contracts When Returning `429`

A clear `429` response can look like:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Account query limit reached.",
  "retryable": true
}
```

Here:

- `Retry-After: 12` advises waiting 12 seconds.
- `Content-Type: application/problem+json` identifies the error body format.
- `Cache-Control: no-store` protects per-account quota/state data.
- `code` and `retryable` are **application extension fields**, not mandatory HTTP/Problem Details fields.

### What Extra Context Helps?

Where aligned with the contract and non-sensitive:

- Applied scope: tenant/account/resource.
- Quota units or overall cap.
- Guidance on avoiding duplicate requests.
- Rate-limit documentation link.
- Which quota tier/limit was hit if multiple exist.
- Permitted backoff/retry rules.

**Exposing internal thresholds is unnecessary if it risks abuse.** What matters is giving clients enough information to behave well.

### Align `Retry-After` with the Limiter

A token-bucket limiter can estimate when the next token refills. If the server says "wait 1 second" while the real quota stays locked for 60 seconds, clients will keep hitting `429` despite obeying hints. Compute wait times from **the actual enforced limiter state** and consider concurrency.

## 23. Good Server Contracts When Returning `503`

A `503` response may be:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is within a scheduled maintenance window."
}
```

`Retry-After: 60` reflects a **60-second estimate**, not a promise that the server will operate at second 60.

### Avoid Groundless Wait Times

A service knows its scheduled maintenance window. Unexpected dependency outages may lack a recovery ETA. In such cases:

- Omit `Retry-After` if no useful estimate exists.
- Provide appropriate error context without leaking stack traces.
- Let clients apply bounded backoff + jitter.
- Ensure proper load balancing/health checks if only one instance is failing.
- Never use `503` to mask client-caused validation errors.

### Do Not Return Success Bodies with Status `503`

If the status is `503`, the response must semantically reflect **current inability to serve**. Mixing a body claiming a transaction committed with status `503` without an explicit contract causes confusion, especially for auto-retrying clients.

If a business operation completed yet failed while building the response, use durable result storage/reconciliation instead of relying on status inference.

## 24. Java Server: Returning `429`/`503` with `Retry-After`

Example using `com.sun.net.httpserver.HttpServer` from JDK module `jdk.httpserver` to simulate a server returning both statuses. This is an **educational server** for `GET` without real rate limiters or maintenance schedulers.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class RetryAfterDemoServer {
    private static void respond(
            HttpExchange exchange, int status,
            String retryAfter, String body) throws IOException {

        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set(
            "Content-Type", "application/problem+json");
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store");
        exchange.getResponseHeaders().set(
            "Retry-After", retryAfter);

        exchange.sendResponseHeaders(status, bytes.length);
        try (var out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/rate-limited", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "0",
                    "{\"title\":\"Method Not Allowed\",\"status\":405}");
                return;
            }
            respond(exchange, 429, "5",
                "{\"title\":\"Too Many Requests\",\"status\":429}");
        });

        server.createContext("/overloaded", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "0",
                    "{\"title\":\"Method Not Allowed\",\"status\":405}");
                return;
            }
            respond(exchange, 503, "10",
                "{\"title\":\"Service Unavailable\",\"status\":503}");
        });

        server.start();
        System.out.println("Test server on http://127.0.0.1:8080");
    }
}
```

### Limitations of the Illustrative Server

- It **always** returns `429` or `503`; it implements neither quotas nor recovery.
- Do not use in production; lacks TLS, authentication, real rate limiting, logging, graceful shutdown, and monitoring.
- The `405` responses above omit real-design headers (such as `Allow` where required); code is deliberately minimal for two GET endpoints.
- `Retry-After` here reflects neither a token bucket nor a real maintenance schedule.
- Never use this server to benchmark throughput or security.

Running may require adding the `jdk.httpserver` module depending on Java environment setup. When testing with `curl`, hit those exact two declared paths; do not assume order or payment endpoints exist.

## 25. Java Client: Parsing `Retry-After` and Bounded GET Retries

The snippet below targets Java 11+. It auto-retries **`GET` only** on `429`, `503`, or `HttpTimeoutException`. Other `IOException`s propagate to callers for classification rather than retrying unconditionally.

Policy:

- `MAX_ATTEMPTS = 3` (including initial send).
- `TOTAL_DEADLINE = 8 seconds`.
- `PER_ATTEMPT_TIMEOUT = 2 seconds`, capped by remaining time.
- Exponential backoff with **full jitter**.
- Parses `Retry-After` in seconds and RFC 1123 HTTP-date.
- Stops on insufficient wait budget, exhausted attempts, or interruption.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;

public class RetryAfterGetClient {
    private static final int MAX_ATTEMPTS = 3;
    private static final long DEADLINE_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();
    private static final long SAFETY_NS =
        Duration.ofMillis(100).toNanos();

    private static long remainingNs(long started) {
        return DEADLINE_NS - (System.nanoTime() - started);
    }

    // retryNumber=1 -> max jitter 200ms, retryNumber=2 -> 400ms.
    private static long jitterMs(int retryNumber) {
        long cap = 200L;
        for (int i = 1; i < retryNumber; i++) {
            cap = Math.min(2_000L, cap * 2L);
        }
        return ThreadLocalRandom.current().nextLong(cap + 1L);
    }

    // -1 => header absent/unparseable.
    // Long.MAX_VALUE => huge delay; do not retry earlier.
    private static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant target = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();

            return Math.max(0L,
                Duration.between(Instant.now(), target).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    public static HttpResponse<String> execute(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        HttpTimeoutException lastTimeout = null;
        HttpResponse<String> lastResponse = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Cancelled");
            }

            long available = remainingNs(started);
            if (available <= SAFETY_NS) {
                throw new IOException("Overall deadline exceeded",
                    lastTimeout);
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(ATTEMPT_NS, available)))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastTimeout = null;
                lastResponse = response;

                int status = response.statusCode();
                if (status != 429 && status != 503) {
                    return response; // Success or terminal status.
                }
            } catch (HttpTimeoutException ex) {
                lastTimeout = ex;
                lastResponse = null;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (attempt == MAX_ATTEMPTS) {
                break;
            }

            long localWaitMs = jitterMs(attempt);
            long waitMs = localWaitMs;

            if (lastResponse != null) {
                long suggested = retryAfterMs(lastResponse);
                if (suggested >= 0L) {
                    waitMs = Math.max(localWaitMs, suggested);
                }
            }

            long remaining = remainingNs(started);
            if (remaining <= SAFETY_NS) {
                break;
            }

            // Compare by division to prevent overflow converting huge waitMs
            // to nanoseconds.
            long allowableMs =
                (remaining - SAFETY_NS) / 1_000_000L;

            if (waitMs > allowableMs) {
                break; // Honor Retry-After and deadline.
            }

            Thread.sleep(waitMs);
        }

        if (lastResponse != null) {
            return lastResponse; // Final 429/503; caller decides.
        }

        throw new IOException(
            "GET stopped: timeout, deadline or attempts exhausted",
            lastTimeout);
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> result = execute(
            client, URI.create(
                "http://127.0.0.1:8080/rate-limited"));

        System.out.println("HTTP: " + result.statusCode());
        System.out.println("Body: " + result.body());
    }
}
```

### Reading the Example Carefully

1. `attempt=1` is the initial send, then `jitterMs(1)` computes delay for the first retry.
2. If `Retry-After: 5` while jitter draws 0–200 ms, `waitMs` becomes 5000 ms.
3. With 3 seconds left in the deadline, the code **stops instead of sleeping 5 seconds and retrying**.
4. If the server omits `Retry-After`, local backoff/jitter applies.
5. Huge `Retry-After` numbers behave as huge delays without overflowing.
6. When responses are `400`, `401`, `404`, `409`… the code **does not retry** and returns the response to the caller.
7. On `HttpTimeoutException` for GET, it can retry if budget remains; it **never applies that policy to POST**.
8. On caller interrupt, no new attempt starts.

### Limitations to Note

- Handles only `429`, `503`, and GET timeouts; production may classify `408`, `502`, `504`, or other network errors per contract.
- `DateTimeFormatter.RFC_1123_DATE_TIME` does not cover legacy HTTP-date variants; extend the parser if compatibility requires.
- HTTP-date `Retry-After` computes from `Instant.now()` at handling time without adjusting for clock skew or response age.
- `HttpRequest.timeout` obeys Java `HttpClient` semantics, not a hard real-time guarantee across all DNS/TLS/stream phases.
- `Thread.sleep` blocks threads; high-throughput apps need cancellable async timers.
- Lacks **system-wide retry budgets**, circuit breakers, rate limiters, auth, Problem Details parsing, and business schemas.
- If proxies/SDKs retry silently, upstream request counts can exceed attempts counted here.
- Reads response body as String; large/streaming responses need proper consumption and timeout handling.
- This is a learning exercise; **never copy this loop onto payment or order endpoints lacking deduplication**.

## 26. Java: Testing the Parser Without Real Waiting

A unit test can decouple header parsing from `HttpResponse<?>`, passing header strings and a mocked instant:

```java
// Test model, not an existing library:
assert parseRetryAfter("5", fakeNow) == 5_000ms;
assert parseRetryAfter("0", fakeNow) == 0ms;
assert parseRetryAfter("-1", fakeNow) == INVALID;
assert parseRetryAfter("0.5", fakeNow) == INVALID;
assert parseRetryAfter("Tue, 01 Jan 2030 00:00:00 GMT",
                       fakeNowFiveSecondsEarlier) ~= 5_000ms;
```

In real code, use a clean abstraction:

```text
RetryAfterParser
    input: raw header, wall clock
    output:
      - ABSENT
      - VALID(delay)
      - INVALID
      - TOO_LARGE
```

Separating this makes it easy to test:

- Empty headers.
- Huge delay-seconds values.
- Future/past HTTP-dates.
- Skewed client clocks.
- Conflicting duplicate headers.
- Local jitter smaller than server delay.
- Deadlines insufficient for waits.
- Caller cancellation mid-wait.

**Never call `Thread.sleep(10000)` in unit tests** just to verify a 10-second wait; fake clocks, fake schedulers, and fake RNGs keep tests fast, deterministic, and non-flaky.

## 27. Practicing with `curl`

Assume you started Section 24's test server on `127.0.0.1:8080`.

### 27.1. Reading a `429` Response

```bash
curl -i http://127.0.0.1:8080/rate-limited
```

Expected output:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Too Many Requests","status":429}
```

Depending on the HTTP server, responses include other headers like `Date`, `Content-Length`, or different ordering; never assert exact header order.

### 27.2. Reading a `503` Response

```bash
curl -i http://127.0.0.1:8080/overloaded
```

Expected status `503` and `Retry-After: 10`.

### 27.3. Observing curl Retries

```bash
curl -v \
  --retry 2 \
  --connect-timeout 2 \
  --max-time 3 \
  http://127.0.0.1:8080/rate-limited
```

`--retry 2` permits up to **two retries** beyond the initial send for errors curl deems retryable; verify exact `429` and `Retry-After` behavior on your installed curl version.

**Caution:** `--max-time 3` usually caps **one transfer**, not a hard overall deadline across the retry chain. If the server sends `Retry-After: 5`, curl may wait past 3 seconds between attempts depending on semantics and version.

### 27.4. Tuning the Retry Window

```bash
curl -v \
  --retry 2 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 3 \
  http://127.0.0.1:8080/rate-limited
```

Curl's `--retry-max-time` governs the retry-decision window, yet **does not necessarily cancel an active in-flight transfer** once passed. Never assume it acts as an application-wide hard deadline.

### 27.5. Setting a Fixed Delay

```bash
curl -v \
  --retry 2 \
  --retry-delay 1 \
  http://127.0.0.1:8080/overloaded
```

Demonstrates a wait-control option. **Do not assume `--retry-delay 1` adds jitter or always outranks `Retry-After`**; verify your curl version's behavior and inspect timestamps.

### 27.6. Never Test Against Live Payment Endpoints

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"amount":100000,"currency":"VND"}' \
  http://localhost:8080/payments
```

This shows only request syntax. Never enable `--retry-all-errors` on a side-effecting `POST` lacking API idempotency; timeouts/`503`s can happen after server processing.

Use **mock APIs and test data only** when injecting `429`/`503` faults.

## 28. Integration Scenario Example: Quota Limits and Recovery

A client needs 4 `GET /reports/summary` calls within a short span; the server enforces per-account quotas.

### Request 1

```http
GET /reports/summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
```

Response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Client has `maxAttempts=3` and 10-second overall deadline.

### Decision After Response 1

- GET is safe/idempotent per HTTP if server obeys semantics.
- Request body poses no replay issues.
- Retry budget remains.
- Server asks to wait 3 seconds.
- Local backoff picks 180 ms.
- Chooses `wait=max(3000,180)=3000ms`.
- Sufficient deadline remains, so sleeps 3 seconds.

### Request 2

After 3 seconds, the server still returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 8
```

The client has spent extra processing time and has roughly 6 seconds left.

### Decision

Do not fire request 3 after 1 second just to "use all attempts." `Retry-After: 8` exceeds remaining deadline. The client **stops** and returns a temporary error to the caller, optionally attaching internal retry metadata—never promising a background retry unless a real scheduler exists.

### Lesson from the Scenario

`429` and `503` differ in meaning, yet both can stop retries via deadlines. **Never force exhausting `maxAttempts`** once another stop condition triggers.

## 29. When `POST` Has Server-Side Deduplication

An order-creation API may publish idempotency support.

Initial send:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-1001

{"sku":"BOOK-42","quantity":1}
```

Server returns:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

If the **endpoint contract explicitly guarantees** the request was rate-limited prior to execution or deduplicates identical key/payloads, the client can consider retrying after at least 5 seconds within budget.

### Keep the Same Intent

```text
Attempt 1:
    key = order-op-1001
    payload = {"sku":"BOOK-42","quantity":1}

Attempt 2, if permitted:
    key = order-op-1001      # Keep identical
    payload = unchanged      # Keep same intent
```

Never generate `order-op-1002` simply because attempt 1 returned `429` or `503`. With a new key, the server may treat it as a separate operation.

### Do Not Overlook Fingerprint, Scope, and TTL

The API must specify:

- How long keys are retained.
- Whether payload fingerprinting applies.
- What error handles key/payload mismatches.
- How concurrent duplicates are handled while the first is in progress.
- Where clients query outcomes if committed yet the response failed.
- Whether keys scope per user/tenant/merchant.

`Retry-After` **governs only retry timing**; those mechanisms above protect business effects.

## 30. 36-Scenario Test Matrix

| Case | Input/scenario | What to verify |
| --- | --- | --- |
| T1 | `429 Retry-After: 5` | Parses to 5000 ms |
| T2 | `503 Retry-After: 2` | Parses to 2000 ms |
| T3 | `429 Retry-After: 0` | No extra minimum wait from header; policy still applies |
| T4 | `429 Retry-After: 0.5` | Do not parse as 0.5 seconds; treat as invalid syntax |
| T5 | `503 Retry-After: -5` | Never use negative delay |
| T6 | `503 Retry-After: soon` | Falls back to local policy |
| T7 | `429` without `Retry-After` | Backoff+jitter within budget |
| T8 | `503` without `Retry-After` | Do not default to immediate retry |
| T9 | HTTP-date 5 seconds in future | Computes delay accurately from date |
| T10 | HTTP-date in the past | Header delay 0; local backoff still applies |
| T11 | Client clock skewed by 2 minutes | Clear clock-skew/`Date` handling policy |
| T12 | Header with huge delay | No overflow or premature retry from overflow |
| T13 | Multiple conflicting headers | Never guess randomly; defensive policy |
| T14 | `429` from per-account quota | Does not affect another tenant's quota |
| T15 | `429` from gateway | Client applies documented scope/contract |
| T16 | `503` from maintenance | Waits per `Retry-After` if safe to retry |
| T17 | `503` from persistent dependency failure | Stops at max attempts/deadline |
| T18 | Full jitter 200 ms, `Retry-After: 5` | Never retries before 5 seconds |
| T19 | Many clients get `Retry-After: 30` | Extra post-milestone jitter disperses traffic |
| T20 | `Retry-After` exceeds deadline | Stops new attempts |
| T21 | `maxAttempts=1` | No retry despite header |
| T22 | Service retry budget exhausted | Stops; prevents retry storm |
| T23 | Circuit breaker Open | Never bypasses breaker |
| T24 | Caller cancels while sleeping | Cancels timer, skips next attempt |
| T25 | GET gets `503` then `200` | Stops immediately on success |
| T26 | GET gets `400` with weird `Retry-After` | Never retries terminal error because of header |
| T27 | GET gets `401` due to bad credential | Handles auth per contract, no infinite loop |
| T28 | PUT with stale `If-Match`, retry gets `412` | Re-read/reconcile; never retry verbatim |
| T29 | Payment POST without idempotency, `503` | Never retries blindly |
| T30 | POST with key and dedup contract | Preserves same key/payload/scope |
| T31 | POST key past TTL | Reconciles; never assumes eternal dedup |
| T32 | Non-replayable body stream | Stops or uses resume protocol |
| T33 | Gateway and SDK both retry | Audits amplification at origin |
| T34 | `202 Accepted` response | Polls job; never retries submit |
| T35 | `304 Not Modified` | Cache validation; not a retry error |
| T36 | `Retry-After` in redirect | Follows redirect rules, never blindly retries old origin |

### Fault-Injection Testing

In test environments:

1. Return `429` from rate limiter before handler.
2. Return `503` from overload after a dependency call ran.
3. Drop responses after committing a keyed `POST`.
4. Feed identical `Retry-After` to concurrent requests.
5. Intentionally inject future/past skewed HTTP-dates.
6. Send huge or malformed `Retry-After` numbers.
7. Trigger deadline/cancellation right as timers finish.
8. Recover the server at a different time than the estimated wait.
9. Record request counts at client, gateway, and origin.
10. Count **business effects**, not just HTTP attempts, when testing write retries.

**Never test on live payments or intentionally inject duplicates in production.**

## 31. Knowledge Self-Check

**Q1.** How do `429` and `503` differ primarily in meaning?

**Q2.** Does `Retry-After: 7` mean 7 seconds or 7 milliseconds?

**Q3.** Is `Retry-After: 0.5` valid delay-seconds syntax?

**Q4.** What does `Retry-After: Tue, 01 Jan 2030 00:00:00 GMT` represent?

**Q5.** Must a server send `Retry-After` with every `429` or `503`?

**Q6.** Without this header, should a GET receiving `503` retry immediately or use backoff?

**Q7.** Full jitter draws 250 ms while the header says `Retry-After: 5`. What is the minimum wait under a conservative policy?

**Q8.** If only 2 seconds of deadline remain while `Retry-After` is 30 seconds, should an interactive request sleep 30 seconds?

**Q9.** Why does `Retry-After` not automatically make retrying `POST /payments` safe?

**Q10.** Why must you not mint a new key for each retry of the same order intent?

**Q11.** How should a past HTTP-date header be handled?

**Q12.** When many clients are all told to wait exactly 30 seconds, how can jitter help while still respecting the server?

**Q13.** Is `429` always rate-limited by IP?

**Q14.** Does `503` guarantee the server did not process the prior request?

**Q15.** Why should clients enforce both per-attempt timeouts and overall deadlines?

**Q16.** Why does a valid `Retry-After` still not force a client to spend all remaining retries?

**Q17.** What issues with HTTP-dates can `Date` and `Age` help investigate?

**Q18.** On `202 Accepted`, should the client resend the raw `POST` to wait for completion?

**Q19.** Three layers each retrying up to 3 attempts can produce at most how many requests to the deepest dependency in a multiplicative worst case?

**Q20.** Name at least six stop conditions even when the server returns `429` or `503`.

### Suggested Answers

1. `429` relates to client/user sending too many requests under a limit; `503` relates to service unavailability from temporary overload/maintenance.
2. **7 seconds**, i.e. 7000 ms.
3. No; delay-seconds must be a non-negative decimal integer.
4. An **absolute timestamp** as an HTTP-date, not relative seconds.
5. No. The header is optional on both status codes.
6. Use backoff+jitter if GET is safe, error is recoverable, and attempts/deadline/budget remain.
7. At least **5 seconds**; longer if policy/deadline permit.
8. No. Stop new attempts or hand off to a separately scheduled workflow.
9. The header only states wait timing; a prior payment may have committed, requiring server-side idempotency or reconciliation.
10. A new key lets the server treat the retry as an independent operation and create duplicates.
11. Header-derived delay can be 0; still consider local backoff/jitter.
12. Add a random offset **after** 30 seconds, never earlier than the server's advised milestone.
13. No. Scope depends on the API/gateway rate-limit policy.
14. No. Gateway/response errors post-commit can leave clients uncertain of outcomes.
15. The full workflow spans waits, multiple attempts, and extra work; per-attempt timeouts do not bound the total.
16. Already succeeded, terminal error, caller cancelled, non-replayable body, deadline expired, or budget depleted.
17. Estimating response age, clock skew, or stale cached responses affecting wait computation; they do not replace the header.
18. Not merely because output isn't ready; track job status per contract.
19. Up to **27 calls** in the worst case assuming all three layers exhaust 3 attempts.
20. Examples: already succeeded, terminal error, unsafe to repeat, non-replayable body, exhausted attempts, deadline expired, caller cancelled, retry budget depleted, circuit breaker open, operation moved to polling workflow.

## Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "`429` means the server crashed." | `429` primarily signals client/user request-volume limits |
| "`503` means the user sent too many requests." | `503` primarily states the service cannot currently fulfill requests |
| "Both statuses must include `Retry-After`." | The header is optional |
| "`Retry-After: 3` means 3 ms." | Means 3 seconds |
| "You can use `Retry-After: 0.5`." | Delay-seconds rejects decimals |
| "HTTP-date uses the client machine's timezone." | Follows GMT/HTTP-date semantics |
| "A past HTTP-date forces immediate retry." | Simply sets minimum header wait to 0; local backoff still applies |
| "`Retry-After` guarantees the retry succeeds." | Merely a timing hint/estimate |
| "`Retry-After` permits retrying payment POSTs." | Repetition safety comes from method/contract |
| "On `503`, upstream definitely didn't commit." | Side effects may have happened while responses were lost |
| "Truncate huge values down to 1 second to go faster." | Never retry earlier than instructed; stop per deadline |
| "No header means retry right away." | Use bounded backoff+jitter when retries are allowed |
| "Just sleep then resume the exact same rate after `429`." | Rate limiters/concurrency/quota awareness are required |
| "Jitter should subtract from `Retry-After`." | Add spread only without violating minimum wait |
| "`202` is a kind of `503`." | `202` means accepted for async processing |
| "`304` is a retryable error." | Cache revalidation |
| "If the header is present, spend all attempts." | Success/terminal/deadline/cancellation stop early |
| "HTTP/2 or HTTP/3 alters `Retry-After` meaning." | Framing/protocol differs; header semantics remain |
| "Checking only the final status proves retry safety." | Measure business effects, especially for POST/PATCH |
| "Retrying at every layer recovers faster." | Can multiply backend traffic |
| "`Cache-Control` and `Retry-After` are the same." | Caching governs response reuse; Retry-After schedules follow-up requests |
| "Idempotency-Key works on every API." | Server must document and implement it |
| "One sleep timer equals an overall deadline." | Deadlines must span attempts and waits |
| "Client cancel means server rollback." | Client cancellation does not guarantee server-side rollback |

## Remember

- **`429 Too Many Requests`** relates to client/user **rate limits/quotas/throttling**; **`503 Service Unavailable`** relates to temporary **service unavailability**, usually overload or maintenance.
- **`Retry-After` is optional** on both responses and takes two forms: **non-negative delay-seconds** or **HTTP-date**.
- **`Retry-After: 5` means wait roughly 5 seconds**, not 5 ms; date headers parse as absolute timestamps.
- **Absence of the header does not mean retry immediately**; malformed headers need defensive fallbacks; huge delays stop per deadline instead of shortening waits.
- **Assess retry safety before calculating wait time.** GET is usually safe to repeat; write POST/PATCH operations require contract idempotency or reconciliation for uncertain outcomes.
- **Combine backoff+jitter with `Retry-After` without retrying sooner than advised**, then enforce overall deadlines, max attempts, retry budgets, and cancellation.
- **`429` requires throttling traffic at the right scope**, not merely sleeping and resuming the same burst rate. **`503` requires curbing retry storms** while the service recovers.
- **Across multiple layers, retries can amplify request counts**. Designate a retry owner and track true load hitting origin/downstream.
- **`Retry-After` promises neither success nor zero prior commit.** Critical business operations must verify final state via reliable operation/business references.

Upon receiving `429` or `503`, trace the sequence **status → cause → safe to repeat? → valid `Retry-After`? → backoff/jitter → deadline/budget → retry or stop/reconcile**. That protects users, HTTP semantics, and system health together.
