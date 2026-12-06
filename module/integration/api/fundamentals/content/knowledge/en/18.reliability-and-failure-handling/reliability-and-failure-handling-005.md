# Honoring Retry-After and Server-Side Throttling Directives

## 1. When the Server Says "Slow Down," What Must the Client Understand?

A sales application sends `GET /v1/inventory` to refresh stock quantities. The inventory system is under heavy load and returns:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Request rate exceeded",
  "status": 429,
  "detail": "The client has exceeded its request quota."
}
```

A poorly written client might retry immediately, firing hundreds more requests across multiple workers. Failed requests spike, already-overloaded resources keep getting consumed, and eventually even compliant clients stop being served. This is a **retry storm** — an adverse feedback loop between an incident and recovery behavior.

A well-behaved client does more than recognize status `429`. It must understand the server's **throttling directive**, wait appropriately, pace **related requests**, and stop when time runs out or retrying is unsafe. Even when the server omits the header, the client still needs a retry budget, backoff, and overload protection.

The lesson **"Honoring Retry-After and Server-Side Throttling Directives"** belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module builds foundations for designing APIs as communication contracts between systems — from request–response, data exchange, and HTTP to errors, versioning, and compatibility, balancing security, reliability, and performance. Here, **when clients may retry, what scope is limited, how to recover, and how errors are reported** must be published in the integration contract.

After this lesson, you will be able to:

1. Explain `Retry-After` per HTTP and distinguish `429`, `503`, `3xx`, and related situations.
2. Parse both formats accurately: **delay-seconds** and **HTTP-date**, avoiding clock, unit, and malformed-data bugs.
3. Combine server guidance with **exponential backoff, jitter, retry budgets, and deadlines**.
4. Recognize when **not to retry**, especially POST/PATCH with uncertain side effects.
5. Design multi-worker clients that respect quotas/rates/concurrency at the right scope.
6. Describe how servers return statuses, headers, and errors to help clients back off smoothly.
7. Test recovery behavior without causing retry storms, duplicate transactions, or cross-tenant leaks.

## 2. Distinguishing Transient Errors from Rejections Requiring Request Changes

Not every unsuccessful HTTP response means "send again right away." Each situation leads to a different action.

| Situation | Example | Usually appropriate action |
|---|---|---|
| **Quota/rate exceeded** | `429 Too Many Requests` | Wait per `Retry-After` if present; slow down send rate and overall concurrency. |
| **Service temporarily overloaded/maintenance** | `503 Service Unavailable` | Do not hot-retry; follow server schedule hint or bounded backoff. |
| **Gateway did not get timely upstream response** | `504 Gateway Timeout` | Operation outcome may be uncertain; retry only if safe or with idempotency/lookup. |
| **Connection dropped mid-way** | Timeout, connection reset | No HTTP status to read; retry per method, intent, and budget. |
| **Missing authentication** | `401 Unauthorized` | Handle token/credentials; do not try to solve by waiting for `Retry-After`. |
| **Unauthorized** | `403 Forbidden` | Do not retry repeatedly; resolve permissions or request access. |
| **Invalid body** | `400`, `415`, `422` | Fix request; never resend unchanged request as if it were a load error. |
| **Data conflict** | `409`, `412` | Read state/ETag and resolve conflict; do not auto-retry blindly. |
| **Request accepted for processing** | `202 Accepted` | Track operation per contract; do not blindly resend job-creating POSTs. |

This is a **guiding matrix**, not a replacement for an API's specific policy. Some services emit application error codes for quotas, payment states, or operation locks. Clients must combine **HTTP status + stable error code + header hints + operation safety**, not just group by `4xx`/`5xx`.

## 3. What Is Retry-After According to HTTP?

`Retry-After` is a response header field a server sends to indicate **how long a user agent should wait before making a follow-up request** in the context of that response. RFC 9110, Section 10.2.3 defines two value forms:

```text
Retry-After = HTTP-date / delay-seconds
delay-seconds = 1*DIGIT
```

Examples:

```http
Retry-After: 120
```

Asks to wait **120 seconds**, not 120 milliseconds or a Unix timestamp.

```http
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

Asks to wait until that HTTP-date under consistent interpretation. This is an **absolute timestamp**, not a second count.

### 3.1. What Does the Header Mean per Response?

- With **`503 Service Unavailable`**, `Retry-After` indicates the expected period of service unavailability.
- With **`3xx` redirect responses**, `Retry-After` specifies the **minimum wait time before sending a request to the redirect target**, not necessarily retrying the old request.
- With **`429 Too Many Requests`**, RFC 6585 allows servers to send `Retry-After` indicating when to retry.
- Some APIs use `Retry-After` on **`202`, `413`, or specialized cases** per HTTP semantics/application policy. Clients must interpret it within the specific response's context rather than assuming every occurrence means "resend the identical POST."

**Not every `429`/`503` includes `Retry-After`.** When absent, clients still need backoff, retry caps, and load protection.

### 3.2. Retry-After Is Not a Guarantee of Success

A server saying "wait 30 seconds" does not guarantee that after 30 seconds the request will succeed, quota will have replenished, or data will remain valid. Upon retry, you may hit `429` again, an expired token, policy changes, or an order in a different state.

**Honoring throttling hints** is cooperative behavior to curb load and errors, not a resource reservation contract.

## 4. Parsing delay-seconds Accurately

Per RFC 9110, `delay-seconds` is a **non-negative decimal integer**. Cases:

| Value | Interpretation |
|---|---|
| `Retry-After: 0` | No extra wait demanded by header; client may still apply its own backoff/jitter. |
| `Retry-After: 3` | Wait at least ~3 seconds from receiving the response. |
| `Retry-After: 60` | Wait at least ~1 minute. |
| `Retry-After: 120` | Wait ~2 minutes; not 120 ms. |
| `Retry-After: 1.5` | **Invalid** as `delay-seconds`. Never assume 1.5 seconds per spec. |
| `Retry-After: -5` | **Invalid**: seconds cannot be negative. |
| `Retry-After: abc` | **Invalid**, if also not a valid HTTP-date. |
| Huge integer | Syntactically valid yet impractical for client; check overflow and retry budget. |

Clients must not coerce strings loosely like `parseInt("15junk")`, which would silently accept a malformed string as 15. Validate strictly against `^[0-9]+$` before converting to seconds.

### Common Unit Bug

```text
Server: Retry-After: 30  (seconds)

Wrong:
  setTimeout(retry, 30)     → waits only 30 ms

Correct units:
  setTimeout(retry, 30000)  → waits 30,000 ms
```

This is an illustration; production code still needs cancellation, deadlines, max retry counts, and schedule persistence across app sleep/restart.

## 5. HTTP-date and Cross-System Clock Issues

When `Retry-After` is an HTTP-date:

```http
HTTP/1.1 503 Service Unavailable
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: Fri, 27 Nov 2026 10:02:00 GMT
```

Based on the server's stated time, the service suggests waiting roughly **120 seconds**. The client parses the HTTP-date into a timestamp and compares it against estimated current time.

### 5.1. Clock Skew

Suppose the client machine's clock runs 5 minutes fast relative to the server. If the client directly compares against `Date.now()`, the `Retry-After` timestamp looks **already in the past**, causing immediate retries despite the server asking to wait.

Mitigations:

- Synchronize system clocks via reliable time infrastructure.
- When handling date-form, consider response **`Date`**, response transit latency, and `Age` if caching context applies, per HTTP stack design.
- Never assume clock skew is zero or network latency is negligible.
- Use a **monotonic clock** to count down the wait once delay is computed, so system clock changes do not break timers.
- Set thresholds/handling for large clock drift, but never use "clock skew" as an excuse to retry early.

### 5.2. HTTP-date Already in the Past

If the date truly lies in the past per trustworthy information, the header-derived delay can be 0. The client should still apply **its own backoff and jitter** to avoid synchronized spikes.

### 5.3. Malformed or Huge Header Values

On parse failure, never crash, hang indefinitely, or feed `NaN` as a timeout. Fall back to policy backoff; log a non-sensitive event code to detect servers emitting broken headers. If a far-future timestamp exceeds the retry budget, **do not send early just because local maxDelay is small**; stop/defer the task and report that it must wait until later.

## 6. 429 Too Many Requests: Slowing Down for Quota

RFC 6585 defines `429 Too Many Requests` for when a client sends too many requests in a given time. How a server identifies "client" or counts quota **is not required to be uniform**: it may be by user, token, application, IP address, tenant, endpoint, or a combination.

Example of a per-API-client limit:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:00:00 GMT
Retry-After: 45
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/quota-exceeded",
  "title": "Request quota exceeded",
  "status": 429,
  "detail": "Reduce request rate for this API client.",
  "code": "CLIENT_RATE_LIMIT"
}
```

`code` is an API-defined extension member, not a mandatory RFC 9457 field. **Never expose anti-abuse algorithms or another tenant's exact limits** in error bodies.

### 6.1. Respect the Scope of the Quota

If the server limits **per client ID**, 10 workers sharing that client ID cannot each wait 45 seconds and then fire 10 requests together. Rate coordination must happen across the **entire client**. If quota is per **tenant**, throttling tenant A does not automatically mean blocking all of tenant B.

Any quota scope must be **documented clearly enough** that clients know whether to slow down a single request, an endpoint, a user, an app, or the whole service.

### 6.2. 429 Does Not Mean "Missing Scope"

A `403 Forbidden` typically reflects access permissions and is not cured by waiting. `429` signals usage volume/limits, yet even after waiting, the client must still hold valid credentials and permissions.

### 6.3. Do Not Assume the Server Always Returns 429

Under attack or extreme overload, a server may drop connections or respond differently instead of constructing full `429` responses. Clients also need strategies for **timeouts, connection errors, and `5xx`**, without relying exclusively on headers.

## 7. 503 Service Unavailable: Slowing Down for Server Capacity

`503` indicates the server is temporarily unable to handle requests due to overload or maintenance. With `Retry-After`, the server hints at the expected unavailability window:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:10:00 GMT
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/maintenance",
  "title": "Service temporarily unavailable",
  "status": 503
}
```

Comparison:

| 429 | 503 |
|---|---|
| Signals primarily **request rate limits** for a caller/entity per policy | Signals primarily **temporary server capacity** or maintenance |
| Should lower **request rate/cost** within the quota scope | Should reduce retries so the system has time to recover |
| May affect only one tenant/client | May affect an entire endpoint, cluster, or upstream |
| `Retry-After` may accompany, optional | `Retry-After` may accompany, optional |
| Wait time does not guarantee quota is immediately replenished | Wait time does not guarantee the service is definitely back up |

Do not apply one generic retry count to every `5xx`. On `503` during known maintenance, waiting until the server-stated time can beat rapid retries. On `504`, whether upstream already executed the operation may be **undetermined**.

## 8. Retry-After in 3xx Redirects Means Something Different

RFC 9110 permits `Retry-After` on `3xx` responses. Here, the header states **the minimum wait before sending a request to Location**, not retrying the old address.

```http
HTTP/1.1 302 Found
Location: https://api-new.example.test/v1/catalog
Retry-After: 10
```

Under contract, the client may wait at least 10 seconds before performing the redirected request. Also check:

- Is `Location` valid and on an allowed origin?
- Does the redirect preserve method/body or switch to GET per status and client library behavior?
- Is there a risk of leaking `Authorization` or cookies to another origin?
- Does the delay exceed the user's deadline?
- Are redirect loops, expired URLs, or target TLS errors bounded?

**Never treat `Retry-After` on a `3xx` as a signal to "repeat the POST against the old origin."** For `307`/`308`, HTTP forbids changing the method on redirect; replaying bodies with side effects requires care. For `303`, the target is normally retrieved with GET. Safety goes beyond just counting wait seconds.

## 9. Other Statuses That May Relate to Waiting

### 9.1. 413 Content Too Large and Temporary Conditions

If a server rejects a request because its payload is too large, the fix is normally **reducing size, switching upload style, or respecting quotas**; retrying the same body after 1 second helps nothing. HTTP semantics allow `Retry-After` when a size rejection **is temporary**.

Example of an endpoint temporarily capping upload size due to overload:

```http
HTTP/1.1 413 Content Too Large
Retry-After: 300
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/temporary-upload-limit",
  "title": "Temporary upload restriction",
  "status": 413
}
```

**Do not treat every `413` as retryable.** If a file is 5 GiB while the contract has a hard 10 MiB limit, waiting 300 seconds will not make the file valid. Error bodies and the API contract must distinguish temporary limits from permanent ones.

### 9.2. 202 Accepted for Asynchronous Processing

An API accepting a report-export request:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Retry-After: 15
Content-Type: application/json

{"operationId":"op_901","status":"PENDING"}
```

Some APIs use `Retry-After` to suggest **how long to wait before the next operation-status poll**. This must be documented as an **API convention**, not a default assumption that the client should resend the report-creating `POST`.

The client should `GET /v1/operations/op_901` when the polling interval elapses, rather than sending 10 more `POST /v1/report-exports` calls that create 10 duplicate jobs.

### 9.3. 408, 425, and Network Errors

`408 Request Timeout`, `425 Too Early`, or dropped connections have their own retry conditions based on protocol and side effects, so `Retry-After` cannot serve as the sole rule. For non-idempotent requests, ensure original state is looked up/reconciled before re-running.

## 10. Client Backoff and Server Guidance: How to Combine Them?

A good retry policy neither blindly obeys only the server nor only the client; it combines both.

- **Server hint:** duration **before which you should not retry** per response.
- **Exponential backoff:** wait interval growing after each failure to prevent hot loops.
- **Jitter:** randomness reducing the risk of clients waking up together.
- **Retry budget:** limits on attempts, total time, and overall cost for one intent.
- **Deadline/cancellation:** stop retrying if the task is no longer needed or expired.
- **Concurrency/admission control:** reduce simultaneous in-flight requests when the service is heavily loaded.

One way to choose wait duration for an eligible retry:

\[
d_{\mathrm{client}}(n)=\operatorname{random}(0,\min(d_{\max},d_0 2^{n-1}))
\]

\[
d_{\mathrm{wait}}=\max(d_{\mathrm{server}},d_{\mathrm{client}})
\]

Where `n` is the failure count starting from 1, `d_0` is the backoff base, `d_max` is the cap **for the client's backoff component**, and `d_server` is the validly parsed server-requested wait time.

**Critical point:** If the server asks to wait 120 seconds while client max backoff is 30 seconds, **never take `min(120,30)=30` and retry after 30 seconds**. The 30-second cap only bounds locally computed delay; for a 120-second server hint, the client must **wait at least 120 seconds or stop retrying in this task**.

### Numerical Example

Suppose:

```text
Base backoff: 500 ms
Client max backoff: 30 s
3rd failure: d_client jittered in [0, 2 s]
Retry-After: 10

→ d_wait >= 10 s
```

If `Retry-After: 90` yet the request deadline only has 8 seconds left, the right choice is to **stop retrying and surface an appropriate status**, not trim the delay to 8 seconds and fire a request defying the server.

## 11. How Jitter Solves the Thundering Herd

Suppose 10,000 clients all receive:

```http
Retry-After: 60
```

If all retry at exactly second 60, the server can suffer a second load spike. **Jitter** disperses send timestamps.

However, distinguish:

- Jitter **must only be added after the server's minimum threshold**, never making a retry happen earlier.
- If a deadline applies, drop tasks no longer valid; never create unbounded queues.
- Request-level jitter alone may be insufficient if 10,000 clients share the same quota and wake-up window. You also need **global pacing/concurrency control**.
- Servers can emit additional quota policy hints so clients slow down **before** hitting hard limits.

Scheduling example:

```text
serverNotBefore = receipt time + 60 s
jitter = random 0..5 s

nextAttempt = serverNotBefore + jitter
```

In this example, no client retries before 60 seconds; requests disperse over the following 5 seconds. Never replace with `60 ± 5` if that sends requests early at second 55.

## 12. Retry Budgets, Deadlines, and Task Cancellation

A user clicking "Update stock" may not want the UI stuck for 10 minutes. An overnight batch job can tolerate longer waits. The exact same `Retry-After: 120` must be evaluated within the **task's budget**, not applied unconditionally.

| Constraint | Example | Behavior |
|---|---|---|
| **Total deadline** | 8 seconds for UI request | If needing to wait 120 seconds, stop and return recoverable state |
| **Attempt cap** | Max 4 attempts for an intent | Never create infinite loops |
| **Total wait time** | 90 seconds for batch task | Defer/reschedule execution when needed |
| **Cancellation** | User closes screen or job cancelled | Stop issuing new retries, free resources |
| **State persistence** | Job still `PENDING` | Persist not-before time if running in background across restarts |
| **Priority** | Payment capture over table refresh | Allocate quota across task classes appropriately |

**Deadlines are never an excuse to try early**: if insufficient time remains to wait per the server, do not retry within that request. For background tasks, push work onto a delayed queue and resume once the wait expires.

### Do Not Sleep While Holding Workers/Connections Indefinitely

A service has 500 concurrent requests all hit `Retry-After: 600`. Holding 500 threads/connections for 10 minutes makes the client exhaust its own resources. For long delays, **rescheduling on a queue/scheduler** is generally far better than keeping an HTTP request open.

## 13. Retries Are Only Safe If the Operation Can Be Re-Executed

`Retry-After` **does not automatically turn a non-idempotent operation into an idempotent one**. A payment-creation POST may have been persisted by the server before the gateway returned `503` or the connection lost the response.

### 13.1. GET and HEAD

GET/HEAD have safe semantics per HTTP. Retrying reads carries little risk of business side effects if the endpoint obeys the spec; still respect backoff, rate limits, permissions, and cost.

### 13.2. PUT, DELETE, and Idempotency

PUT/DELETE are idempotent on **intended effect** per HTTP; yet retries can encounter `If-Match`, `If-None-Match`, versions, downstream processing, or network errors. Check conflicts/ETags rather than assuming retries always yield the exact same response.

### 13.3. POST and PATCH with Side Effects

A request:

```http
POST /v1/payments HTTP/1.1
Idempotency-Key: payment-intent-771
Content-Type: application/json

{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}
```

If the server already charged yet the proxy returned `503`, retrying with a **new key** can double-charge. You need:

- Idempotency key bound to the exact intent and payload.
- Durable storage of results/status; preventing two concurrent same-key requests.
- A payment/operation lookup endpoint when the response is unclear.
- Provider transaction references and reconciliation if an external payment API is involved.
- Never blindly retrying non-idempotent requests merely because `Retry-After` is present.

### 13.4. Two Independent Decisions

Before retrying, answer both:

1. **WHEN:** have `Retry-After` elapsed and sufficient retry budget remained?
2. **WHETHER:** can the operation safely retry without creating duplicate effects?

"It is time" does not mean "it is allowed to re-execute."

## 14. Conceptual General Retry Algorithm

```text
perform(operation, intent):
    establish total deadline, maxAttempts, retryable policy
    preserve intentId / idempotencyKey for operations that require it

    for attempt from 1 to maxAttempts:
        if canceled or deadline exceeded:
            stop with recoverable outcome

        result = send_one_http_attempt_with_its_own_timeout()

        if success according to operation contract:
            return result

        if operation side effect may already have happened:
            reconcile status / original intent before any replay

        if result is non-retryable:
            return result

        serverDelay = parse Retry-After if present and valid
        clientDelay = jittered exponential backoff
        wait = max(serverDelay or 0, clientDelay)

        if wait cannot fit remaining deadline/budget:
            stop; do not retry earlier than server hint

        coordinate with per-origin/per-tenant global limiter
        wait cancelably, preferably via scheduler for long delay

    stop; expose final transport/result state without fabricating success
```

This is **architectural pseudocode**, not a production-ready implementation. You must handle non-replayable bodies, token refresh, tracing, quota scoping, HTTP library differences, and shutdown/cancellation.

## 15. TypeScript Example: Controlled Retry-After Parsing

The example below illustrates **header interpretation**, not a full HTTP parser. Before production use, validate HTTP-date strictly per the chosen runtime and handle clock skew using trusted time info.

```typescript
// null: no valid hint present.
// Infinity: syntactically valid seconds but too large to schedule safely.
function parseRetryAfterMs(
  value: string | null,
  receivedAtMs: number
): number | null {
  if (value === null) return null;

  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    if (!Number.isSafeInteger(seconds)) return Infinity;
    if (seconds > Number.MAX_SAFE_INTEGER / 1000) return Infinity;
    return seconds * 1000;
  }

  // Illustrative. Production needs an RFC 9110 compliant HTTP-date parser.
  const dateMs = Date.parse(raw);
  if (!Number.isFinite(dateMs)) return null;
  return Math.max(0, dateMs - receivedAtMs);
}

function chooseNextDelayMs(
  retryAfterMs: number | null,
  attemptNumber: number,
  baseMs = 500,
  maxClientBackoffMs = 30_000
): number {
  const exponential = Math.min(
    maxClientBackoffMs,
    baseMs * 2 ** Math.min(attemptNumber - 1, 20)
  );
  const jitteredBackoff = Math.random() * exponential;
  return Math.max(retryAfterMs ?? 0, jitteredBackoff);
}

function fitsRetryBudget(waitMs: number, remainingMs: number): boolean {
  return Number.isFinite(waitMs) && waitMs < remainingMs;
}
```

Key points to note:

- `receivedAtMs` is the client timestamp used to compute delay from the response. Production may need adjustment via `Date`/skew estimation; once computed, use a monotonic clock to measure real elapsed wait.
- `Number.MAX_SAFE_INTEGER` avoids overflow from huge numbers. If the server requests waiting too long, **drop the current retry or schedule a job** rather than clamping into a short wait.
- `Math.random()` here is for **load dispersion**, never for generating secrets or security tokens.
- `chooseNextDelayMs` preserves the **server minimum** via `Math.max`, never capping server hints with local max backoff.
- If `Retry-After` is invalid, `null` falls back to backoff policy. Log metrics on malformed hints to spot broken contracts.
- A request with `Retry-After` on a non-retryable response **must still not auto-retry** merely because the parser returned a delay.

### Note on Absolute Time

When an HTTP-date lies in the future and wait time exceeds the deadline, the client **must not collapse it to a 0 ms timer**. The send schedule must persist in recoverable state if it is background work.

## 16. Managing Concurrency and Rate Across Multiple Workers

A client SDK running across 20 workers often has 20 independent retry loops. If each loop only obeys its private timer without a shared limit, total load remains excessive.

Coordination may require:

- **Token bucket/leaky bucket** per app/tenant or appropriate quota partition.
- **Concurrency semaphore** capping in-flight requests.
- **Shared cooldown**: when one worker gets `429 Retry-After: 60`, sibling workers sharing that quota partition also slow down or pause.
- **Admission control**: stop accepting background tasks when backlog exceeds capacity.
- **Priority policy**: reserve capacity for critical operations instead of letting polling consume all quota.
- **Retry budget**: retry requests must not starve valid new requests by consuming most capacity.

### Coordinated Quota Example

```text
Server publishes: max 100 requests/minute for client A
Client A has 10 workers, each sending 20 requests/minute

Without coordination:
  Total ~200 requests/minute → hits 429

With shared limiter:
  Workers draw send permits from one 100/minute budget
  Pacing applied, avoiding bursts exceeding policy
```

**Ask the server about limit scope**: per API key, tenant, user, endpoint, region, or a combination? If one client serves multiple tenants, never impose tenant A's cooldown onto tenant B when their quotas are independent; conversely, a global limit may require throttling the whole app.

## 17. Rate-Limit Hints Beyond Retry-After

Many APIs return headers such as:

```http
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 12
X-RateLimit-Reset: 1795773600
```

**These are vendor-specific convention examples, not a universal HTTP header set with uniform semantics.** One API treats `X-RateLimit-Reset` as Unix epoch seconds, another uses relative seconds, milliseconds, or HTTP-date. Never apply service A's parser to service B without reading its contract.

A standardization effort is being discussed via an **IETF HTTPAPI Internet-Draft** for `RateLimit` and `RateLimit-Policy`. At the time of writing (2026-11-27), [draft-ietf-httpapi-ratelimit-headers-12](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/12/) remains a **draft**, and its syntax should not be presented as a finalized RFC supported by all clients. Verify the document version and the specific server's contract during implementation.

### 17.1. Questions to Ask the Server Contract

| Info | Contract question |
|---|---|
| **Limit** | How many cost units per window? |
| **Remaining** | How much remains at response time? Are in-flight requests counted? |
| **Reset/TTL** | Is quota recovery an absolute timestamp or duration? |
| **Scope** | Quota per client, tenant, token, IP, endpoint, combination, or global? |
| **Unit** | One request = one unit, or weighted by cost/bytes/tokens? |
| **Window** | Fixed window, sliding window, token bucket, or another algorithm? |
| **Multiple limits** | Simultaneous limits per minute, day, user, tenant, and whole service? |
| **Precedence** | When `Retry-After` and quota reset differ, how should the client behave? |
| **Visibility** | Are fields returned on `200` too so clients can proactively slow down? |
| **Privacy** | Could quota data of another tenant/user leak? |

### 17.2. "Remaining > 0" Does Not Guarantee the Next Request Will Succeed

Having 10 quota units left when a response was generated does not mean 10 remain a minute later or across 20 concurrent workers. Parallel requests, other policies, and capacity shifts can change the outcome. This data helps **pace requests proactively with margin**, not skip `429` handling.

## 18. When Multiple Directives Conflict: Prioritize Safety

Suppose:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795773600
```

You cannot blindly assume `Reset` is seconds without knowing its semantics. Among correctly interpreted hints applying to the **same request/quota**, a conservative approach is picking the **latest not-before timestamp**, then adding jitter. If insufficient time remains, stop or reschedule.

### Decision Matrix

| Signal | Decision |
|---|---|
| Valid `Retry-After`, retryable operation | Do not retry before that point; combine with backoff/jitter. |
| Valid `Retry-After` but request unsafe to replay | Do not auto-retry; reconcile or flag for manual handling. |
| No `Retry-After` | Use internal backoff and limits; never hot-retry. |
| Malformed header | Discard bad value, emit metric + fallback; never crash. |
| Hint exceeds deadline | Never retry early; return status/reschedule. |
| Low remaining quota on success response | Proactively slow pacing, cap concurrency, or rebalance work. |
| Multiple quotas at different scopes | Respect every relevant constraint; never let a larger limit override a smaller one. |
| Server changes policy across responses | Follow active new policy, while avoiding resetting cooldown early due to a stale response. |

Responses can arrive **late or out of order**. If a fresh worker just recorded a 60-second cooldown while an older worker delivers a stale snapshot with a shorter reset, never accidentally shorten the shared cooldown without valid evidence.

## 19. Circuit Breakers, Bulkheads, and Backpressure Complement Retry-After

`Retry-After` is server guidance **after the client has already sent a request**. When a server loses the ability to respond, the client still needs its own protections.

### 19.1. Circuit Breaker

If consecutive requests hit `503`, timeouts, or connection errors, a circuit breaker can temporarily **open**, stopping further requests until policy allows probing recovery. Half-open states typically allow a bounded number of probe requests.

**Never ignore `Retry-After` merely because the circuit breaker entered half-open.** Probes must still honor not-before thresholds, quotas, and operation authorization.

### 19.2. Bulkhead

Isolate resource pools across integrations so one failing upstream does not exhaust threads/connections/queues for the whole app. For example, an image-analysis service returning `503` must not stop the order-placement API from working.

### 19.3. Backpressure

If queues are growing, upstreams/downstreams may need to reduce intake rates. Clients should bound **in-flight tasks, queued tasks, and new emission rates**, not just raise timeouts.

### 19.4. Retry Budget

When many initial requests fail, 3 retries per request can turn 100 requests into 400 attempts. A system-wide retry budget caps the capacity spent on extra attempts to prevent self-amplified incidents.

## 20. Do Not Retry at Every Layer Simultaneously

A request typically traverses:

```text
Mobile App
  → API Gateway
  → Orders Service
  → Inventory Service
  → Database / External Provider
```

Suppose every layer retries 3 times while upstream is slow. Load multiplies rapidly: a single user tap triggers numerous backend calls.

```mermaid
flowchart TD
    A[Client sends one request] --> B[Gateway retries multiple times]
    B --> C[Orders retries independently]
    C --> D[Inventory retries independently]
    D --> E[Database/Provider overloaded]
    E --> F[Timeouts and 503/429]
    F --> G[Multiple layers ramp up retries]
    G --> E
```

**A sound strategy:**

- Choose the **layer owning retry responsibility** per hop and operation.
- Propagate deadlines/cancellation properly to avoid wasted work.
- Cap max attempts per layer and end-to-end.
- Preserve idempotency/correlation context across intent retries.
- Never let the gateway auto-retry side-effecting POSTs without proving safety.
- Manage quotas per client and downstream; prevent overlapping retries from abusing services.
- Log attempt numbers/hops clearly to observe total load.

## 21. When the Gateway Returns 429/503 Instead of the Backend

Sometimes a request is blocked at CDN, WAF, API Gateway, or service mesh before reaching the application. The error body may differ from the backend's schema:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Server: edge-gateway
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/edge-rate-limit",
  "title": "Gateway quota exceeded",
  "status": 429
}
```

**The `Server` header here is illustrative**, not cryptographic proof of origin. Clients must still rely on responses arriving over trusted connections/routes.

Align on:

- Do gateway and backend share the same quota scope definitions?
- When the gateway returns `Retry-After`, should the client throttle all requests through the gateway or only that endpoint?
- Does the gateway preserve/forward upstream `Retry-After`, or replace it with its own policy?
- Is a gateway `503` true maintenance or a backend connection failure?
- Are multiple rate-limit layers producing conflicting reset times?
- Do error responses include `Date`, proper content type, request ID, and no-store policy?

**Never assume the backend saw the request just because the client got a gateway response.** This matters especially for side-effecting POSTs: the gateway may return a timeout after upstream already committed.

## 22. Caching, Proxies, and Stale Timing Info

A cached or improperly reused rate-limit response can make clients wait far too long or retry prematurely. Per RFC 6585, `429` responses **must not be stored by caches**. For `503` and other responses, cacheability depends on HTTP caching rules and directives; APIs should set policies suitable for sensitive quota/state data.

### Key Precautions

- Use `Cache-Control: no-store` when preventing storage of responses containing caller-specific quota details.
- If a quota is per user/tenant, never let a shared cache serve A's quota response to B.
- `Date` and `Age` help determine response age when computing HTTP-dates; never assume every received response was generated "right now."
- When a response carries an already-expired `Retry-After`, the client must not declare the service healthy; keep backoff and budgets active.
- Never log bearer tokens, credentials, PII, or signed URLs in quota-related headers/bodies.
- Caching valid `GET` results does not replace **server-side rate-limit enforcement**.

If multiple proxies behave differently, run contract tests along the actual network path, not just backend unit tests.

## 23. Designing Clear Throttling Responses for Clients

An API can define a per-tenant quota contract as follows.

### 23.1. When Quota Remains

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 8
X-RateLimit-Reset: 1795773600

{"items":[{"id":"ord_771","status":"PENDING"}]}
```

In this **example contract**:

- `X-RateLimit-Limit` is max 100 requests per policy window.
- `X-RateLimit-Remaining` is the estimated remaining count when generating the response.
- `X-RateLimit-Reset` is **specifically defined** as Unix epoch seconds.
- Scope is authenticated tenant + API client on the `orders` collection; any additional global quota must be stated in the contract.

This is an **illustrative API definition**, not a universal rule for all `X-RateLimit-*` headers.

### 23.2. When Rate-Limited

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit reached",
  "status": 429,
  "code": "ORDERS_COLLECTION_RATE_LIMIT",
  "detail": "Reduce the request rate for this tenant and client."
}
```

Clients should defer **all requests sharing that quota partition** if the contract specifies so, not only the failed request.

### 23.3. During Service-Wide Overload

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/temporarily-unavailable",
  "title": "Orders API is temporarily unavailable",
  "status": 503
}
```

A `503` may originate at ingress/gateway before Orders processes the request, or from Orders after receiving it. The contract should help clients distinguish which operations may retry from which require reconciling original state.

## 24. OpenAPI and Endpoint Retry Policies

OpenAPI can describe **headers and responses**, though it does not enforce backoff, quota scopes, idempotency, or deadlines by itself.

Condensed OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: List orders within authenticated scope
      parameters:
        - in: query
          name: limit
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        "200":
          description: Page of orders
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
        "429":
          description: Quota exceeded per tenant and API client
          headers:
            Retry-After:
              description: Non-negative delay-seconds or HTTP-date
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
        "503":
          description: Temporarily unavailable
          headers:
            Retry-After:
              description: Suggested time before another attempt
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
```

Production specs must also add:

- Authentication, rate-limit scope, and authorization policy.
- Definitions of retryable statuses and application error types.
- Expected max attempts/deadlines or client guidance.
- Rules against retrying before `Retry-After`, plus missing/invalid header handling.
- Quota metadata matching API semantics and reset windows.
- Idempotency for writes and status lookup after timeouts.
- Commitments around polling, response versioning, and backward compatibility.

`Retry-After` should not appear only in prose examples while missing from OpenAPI and client SDKs if the product expects consumers to obey it.

## 25. Client and Server Testing Matrix

Testing must check not just "did the client retry?" but **timing, total attempts, side effects, global quotas, and behavior under load**.

| Scenario | Expected |
|---|---|
| `429 Retry-After: 30` | No retry before 30 seconds; attempt caps and jitter applied. |
| `503 Retry-After: 120` | No retry before 120 seconds, or stop/reschedule if deadline is short. |
| `Retry-After: 0` | No mandatory server delay, yet backoff/jitter/budget still apply. |
| `Retry-After: 1.5` | Recognized as invalid delay-seconds syntax; safe fallback. |
| Negative/garbage/huge value | No crash, overflow, or negative timer; metrics emitted. |
| Valid HTTP-date | Computes UTC target accurately and waits accordingly. |
| Client clock skewed ±5 minutes | Drift compensation/evaluation policy; no retry storm. |
| Past HTTP-date | No negative wait; still honors backoff and other quotas. |
| `Retry-After` longer than deadline | Never trims server minimum to retry early. |
| `429` without header | Applies exponential backoff + jitter and internal limits. |
| `503` without header | Never hot-retries; applies retryable policy/budget. |
| `200` response reports near-zero remaining quota | Client proactively slows down per quota contract. |
| Client-scoped quota across multiple workers | Shared limiter keeps total requests within bounds. |
| Independent tenant A/B scopes | A's quota never accidentally blocks B. |
| Multiple simultaneous quotas | Client respects every applicable constraint. |
| 10,000 clients get `Retry-After: 60` | Jitter/pacing avoids synchronized spike at second 60. |
| Out-of-order responses | Never shortens shared cooldown from a stale header. |
| `3xx + Retry-After` | Waits before redirected request; never retries old origin mistakenly. |
| Redirect to another host | Never forwards bearer tokens/cookies against policy. |
| `202 + Retry-After` per polling convention | GETs operation status; creates no extra POST jobs. |
| Payment POST times out after charge | Reconciles/idempotency; no double charge despite 503 hint. |
| Inventory GET hits `429` | Retries after hint, creates no duplicate business side effects. |
| `401`, `403`, `422` | Does not auto-retry as a load error. |
| Gateway and backend both retry | End-to-end total attempts bounded. |
| User cancels operation | Cancels timers, sends no requests post-cancel. |
| Vendor-specific quota header values | Parsed per API contract, no unit mix-up. |
| Private `429` response via CDN | Never cached/replayed to another tenant. |
| Server maintenance ends later than expected | Client keeps backing off without tight loops. |
| Retry requests exceed half of traffic | Client-wide retry budget caps extra load. |
| Prolonged network outage test | Circuit breakers/backpressure keep client from exhausting connections/queues. |

### 25.1. Inspecting Server Headers with curl

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders?limit=20'
```

`-i` shows response headers. However, **simple curl alone does not prove the SDK schedules waits properly for `Retry-After`**; use fake clocks/HTTP mocks or observe client request timestamps.

### 25.2. Testing Retries with a Simulated Clock

Instead of literally sleeping 120 seconds in every unit test:

```text
Fake HTTP server:
  request #1 → 429 Retry-After: 30
  request #2 → 200

Fake clock:
  T0: request #1
  T0 + 10 s: assert request #2 not sent yet
  T0 + 29 s: assert request #2 not sent yet
  T0 + >= 30 s: client may send request #2 (after jitter)
```

Test both **no premature send before min delay** and **no infinite retries**. Controlled clocks keep tests fast, deterministic, and able to reproduce races.

## 26. Practice Scenario: Inventory API During Peak Sale

An e-commerce system has:

- 12 Order Service workers calling Inventory API concurrently.
- Inventory enforces 600 requests/minute per **API client** plus per-tenant limits.
- During a flash sale, the gateway returns `429 Retry-After: 60` for one tenant.
- Some `GET` requests hit cache; `POST /v1/reservations` reserves stock.
- Orders SDK currently retries every `5xx`/`429` immediately up to 5 times.
- After timeouts, some workers mint a **new idempotency key** when creating reservations.
- One worker reads `X-RateLimit-Reset` as milliseconds while another reads it as Unix seconds.
- UI deadline is 7 seconds; batch sync can wait up to 20 minutes.
- Both API Gateway and Orders SDK are configured to auto-retry.
- Inventory occasionally returns `503` during maintenance, sometimes omitting `Retry-After`.

### Questions

1. Identify at least six issues risking retry storms or duplicate side effects.
2. With `Retry-After: 60` and a 7-second UI deadline, should the client retry after 7 seconds? Why?
3. Design a shared rate limiter across the 12 workers by client and tenant quota.
4. When a `200` response reports remaining near 0, what should the client do **before** receiving 429?
5. When the server returns `503` without the header, what policy substitutes?
6. Why must `X-RateLimit-Reset` not be assumed to have one universal time format?
7. Propose distinct retry policies for stock GETs vs. reservation POSTs.
8. If a reservation committed yet the response was lost, how should the client recover state?
9. Design to prevent gateway and SDK from multiplying retries uncontrollably.
10. Propose at least eight contract tests using mock responses, fake clocks, and side-effect counters.

### Suggested Answers

- **(1)** Immediate retries, multi-layer retries, missing jitter, uncoordinated distributed limits, minting new keys after timeouts, misreading reset units, and missing retry budgets are the primary issues.
- **(2)** No. When the server requests at least 60 seconds, a 7-second deadline does not permit sending early; UI should return a slow/pending status, optionally scheduling background execution if needed.
- **(3)** Maintain a shared limiter per client and authenticated tenant scope, cap concurrency, and propagate cooldowns across workers sharing that partition.
- **(4)** Slow pacing and avoid bursts, because remaining is a snapshot that does not guarantee all future requests succeed.
- **(5)** Exponential backoff with jitter, max attempts, circuit breaker/retry budget, and operation-specific timeouts.
- **(6)** `X-RateLimit-*` are vendor conventions whose units/timestamps can vary; always follow the contract.
- **(7)** GETs are safer for bounded retries; reservation POSTs need stable idempotency keys, stored results/status, and reconciliation.
- **(8)** Look up the operation/reservation intent or query idempotency, never generate a new key or reserve a second time.
- **(9)** Designate the retry-owning layer and cap total end-to-end attempts; ensure POSTs with unclear outcomes are never blindly retried.
- **(10)** Test 429 with 60s, HTTP-date with clock skew, malformed headers, 7s deadline, multi-worker coordination, multi-tenant quotas, POST timeout after commit, headerless 503, gateway+SDK retries, and client cancellation.

**Extension exercise:** Design a retry coordinator with `notBeforeByQuota`, `retryBudget`, `maxInflight`, and `operationId`. Describe how to update state when two workers receive different `429`s, how to schedule jobs exceeding the UI deadline, and how to recover after restarts without ignoring `Retry-After`.

## 27. Pre-Publish and Deployment Checklist

- [ ] Know which responses can carry `Retry-After` per HTTP and per API contract.
- [ ] Accurately parse **non-negative integer delay-seconds** and **HTTP-date**.
- [ ] Never read seconds as milliseconds; never treat HTTP-date as a Unix timestamp.
- [ ] Handle clock skew, appropriate Date/Age headers, and monotonic wait timers.
- [ ] Safe fallback for missing or invalid headers; never crash or hot-retry.
- [ ] Respect server minimum; never use local max delay to retry early.
- [ ] Have exponential backoff, jitter, and per-operation/per-client retry budgets.
- [ ] Retry only when method, side effects, and idempotency/status allow.
- [ ] POST/PATCH never blindly replayed after timeouts or gateway errors.
- [ ] Tasks have deadlines and cancellation; long jobs reschedule instead of holding threads forever.
- [ ] Global limiters partition by real scope: client, tenant, endpoint, cost, and concurrency.
- [ ] Custom RateLimit headers are interpreted per specific contract, never by guessing units.
- [ ] Client can proactively throttle before 429 upon receiving valid remaining/capacity info.
- [ ] Never treat `Retry-After` as a guarantee that the retry will succeed.
- [ ] Never retry 401/403/422 as load errors or bypass permissions.
- [ ] Handle `3xx` as delayed redirect, never mistakenly retrying POST at old origin.
- [ ] `202` uses polling schedule per API convention without creating duplicate jobs while running.
- [ ] Gateway, SDK, service, and workers do not multiply retries uncontrollably.
- [ ] Circuit breakers, backpressure, bulkheads, and connection pooling aid recovery.
- [ ] Quotas/cooldowns never leak across tenants/credentials, and caches never leak sensitive quota data.
- [ ] 429/503 responses include stable error info, Retry-After when known, clear policy, and observability.
- [ ] Tests cover fake clocks, large client populations, multiple workers, post-commit timeouts, and error responses.

## 28. Key Takeaways

**`Retry-After` is the server instructing the client how long to wait before the next request** in that response's context. Values may be **non-negative integer seconds** or an **HTTP-date**. On `429`, it helps clients avoid exceeding quotas; on `503`, it indicates temporary unavailability; on `3xx`, it instructs **waiting before following the redirect**. Cases like `202` polling may use the header by **API convention** and must be clearly documented.

Honoring `Retry-After` does not mean blindly sleeping and resending: clients must **verify the request is safe to retry**, combining the server minimum with backoff+jitter, deadlines, retry budgets, concurrency limits, and quota scopes. If wait time exceeds the budget, **stop or reschedule — never retry earlier than the server requested**. For side-effecting POSTs, idempotency, result persistence, and reconciliation on timeout are essential because missing a response **does not prove the operation failed**.

Finally, throttling individual requests is not enough to prevent retry storms in distributed systems. SDKs, gateways, services, and workers need a clear contract on **who retries, at which layer, under which quota scope, and how errors are surfaced**. Such design both shields servers from overload and keeps consumers reliable while preserving API semantics.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (`Retry-After`, `503`, `3xx`, method idempotency); [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (`429` and optional `Retry-After`); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching and timing headers); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error bodies); [RFC 9110 — HTTP-date and Date/Age](https://www.rfc-editor.org/rfc/rfc9110) (time formats); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing response headers); [IETF Internet-Draft — RateLimit header fields for HTTP, draft -12, Nov 2026](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/12/) (draft document, **not yet an RFC** at the time of writing).
