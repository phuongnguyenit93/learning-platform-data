# Limiting Attempts, Overall Time, and Stop Conditions

## Lesson Objectives

After completing this lesson, you can:

1. Distinguish **initial send**, **retry**, `maxAttempts`, and `maxRetries`; calculate the maximum number of HTTP requests one logical operation can generate.
2. Distinguish **connect timeout**, **per-attempt timeout**, **overall deadline**, and **retry budget**; explain why a retry sequence can last longer than the sum of individual timeouts.
3. Configure **exponential backoff with jitter**, cap delays, and use `Retry-After` without adding load to an overloaded service.
4. Establish **explicit stop conditions** for success, unrecoverable errors, exhausted attempts, expired deadlines, cancellation, non-replayable requests, or write operations with uncertain outcomes.
5. Combine HTTP method, status code, and transport failure to **avoid blindly retrying** side-effecting `POST`/`PATCH` requests.
6. Write a bounded retry policy in Java `HttpClient` and test it against lost responses, `429`, `503`, timeouts, cancellation, and multi-layer gateways.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module focuses on the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections, as well as caching, redirects, content negotiation, and transport errors. Within this scope, retrying is **an error-recovery decision**, not an unlimited right to resend requests.

> **Guiding principle:** Retry only when **the error is likely recoverable**, **repeating the operation is safe**, **the request is replayable**, and **both attempt and time budgets remain**. Once any of these conditions stops holding, **stop sending more attempts**; if the business outcome is unclear, switch to status lookup or reconciliation.

---

## 1. Why Must Retries Be Bounded?

Suppose a client sends:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The gateway returns `503 Service Unavailable`. If the client retries immediately without stopping, it pushes an overloaded service **further into overload**. If thousands of clients do this simultaneously, the system can enter a **retry storm**.

Meanwhile, a user is waiting for the lesson page. After 30 seconds, loading the page may no longer matter even if the server recovers. Unbounded retries waste resources and ruin user experience.

Therefore, every HTTP operation needs at least three kinds of bounds:

| Limit | Question answered | Example |
| --- | --- | --- |
| **Attempt count** | How many total times may we send the request? | At most 3 attempts |
| **Total time** | How long from start until we must reach a final decision? | 8-second deadline |
| **Stop conditions** | When must we stop even if attempts or time remain? | Succeeded, `400`, caller cancelled, unsafe to repeat |

Backoff, jitter, and retry quotas help **distribute** attempts; they **do not replace** these three limits.

### Unbounded Example

```text
Loop forever:
    send GET
    if error:
        resend immediately
```

Consequences include:

- Holding connections, threads, sockets, and CPU indefinitely.
- Generating higher load while upstream is failing.
- Inflating network and cloud costs.
- Letting tasks keep running after the user/request deadline has expired.
- Increasing risk of multiple SDK/proxy layers retrying simultaneously.
- Masking persistent misconfigurations, such as wrong hosts or rejected credentials.

**Having retries** does not automatically mean **higher reliability**. Only by stopping and waiting properly can retries help recover from transient failures.

## 2. Counting Accurately: Attempts and Retries Are Not the Same

An **attempt** is one execution of an HTTP call at the layer in question, including the **initial send**. A **retry** is an additional attempt following an unsuccessful attempt.

```text
Attempt 1: initial send
Attempt 2: first retry
Attempt 3: second retry
```

Without hidden sends at other layers:

```text
maxAttempts = 1 + maxRetries
maxRetries  = maxAttempts - 1
```

This is the standard convention, though **each SDK may name or count differently**. Always verify library settings.

| Setting | Maximum sends at the client layer |
| --- | --- |
| `maxAttempts = 1` | 1 send, no retries |
| `maxAttempts = 2` | 1 initial + 1 retry |
| `maxAttempts = 3` | 1 initial + 2 retries |
| `maxRetries = 0` | 1 initial |
| `maxRetries = 2` | Usually 1 initial + 2 retries |
| `maxRetries = 3` | Usually 1 initial + 3 retries |

### Do Not Confuse Retry Limits with Error Counts

If `maxAttempts=3` and the first attempt succeeds, only **one** request is sent. This setting is a **ceiling**, not a mandate to send three times.

```text
A. Immediate success:
    Attempt 1 -> 200; STOP.

B. Error then recovery:
    Attempt 1 -> 503
    Attempt 2 -> 200; STOP.

C. Persistent error:
    Attempt 1 -> 503
    Attempt 2 -> 503
    Attempt 3 -> 503; STOP because attempts exhausted.
```

**Do not make a fourth attempt** "just to try one last time for luck." Raising the ceiling requires a controlled policy change, not ad-hoc behavior on errors.

## 3. One Logical Operation Can Generate Requests Across Multiple Layers

The HTTP client's limit is not necessarily the limit seen by the origin.

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway
    participant S as Origin
    C->>G: Attempt 1 GET
    G->>S: Upstream attempt 1
    S-->>G: 503
    G->>S: Gateway retry
    S-->>G: 503
    G-->>C: 503
    Note over C: Client waits backoff
    C->>G: Attempt 2 GET
    G->>S: Upstream attempt 1 of second request
    S-->>G: 200
    G-->>C: 200
```

If:

```text
Client: up to 3 HTTP requests to gateway
Gateway: up to 3 origin calls per request
Internal service: up to 3 dependency calls per request

Worst-case when every layer exhausts its attempts:
    3 * 3 * 3 = 27 calls to the final dependency
```

This is **retry amplification**. A max-attempts cap on the client cannot stop gateways or inner SDKs from retrying on their own unless coordinated.

When designing a system, explicitly specify:

- Which layer **owns retries** for each failure type?
- Do proxies/HTTP clients silently retry connections or streams?
- Is the same idempotency key preserved along the path?
- Is the overall deadline propagated down the layers?
- Is there a shared **retry budget** or appropriate cap across the chain?

**Never enable broad retries at client, gateway, and backend simultaneously while relying solely on one layer's `maxAttempts`.**

## 4. Distinguishing Per-Attempt Timeout from Overall Deadline

Timeouts and deadlines are related but not synonymous.

| Time bound | Scope | What happens upon expiry |
| --- | --- | --- |
| **DNS lookup timeout** | Name resolution on one attempt | Resolution is bounded |
| **Connect timeout** | TCP connection setup (and per library rules) | Connect fails to finish on time |
| **TLS handshake timeout** | TLS negotiation, if separable by client | TLS fails to complete on time |
| **Write timeout** | Sending request/body stream | Part or all may already have been sent |
| **Response/read timeout** | Waiting for response or subsequent bytes | Does not prove server did not process |
| **Per-attempt timeout** | Entire single call per library semantics | That individual attempt times out |
| **Overall deadline** | Entire logical operation, including retries, backoff, and related steps | Do not launch new attempts; handle outcome per contract |
| **Idempotency TTL** | How long server retains operation key | Neither a client timeout nor a deadline |
| **Retry budget** | Retry count/ratio or resource usage cap | Throttles/stops retries when load budget runs out |

A request can time out on the client **after the server has committed**. Thus, deadline expiry **does not roll back** server transactions automatically.

### Why Can Three 2-Second Timeouts Last Longer Than 6 Seconds?

Suppose:

```text
maxAttempts = 3
perAttemptTimeout = 2 seconds
backoff after attempt 1 = 0.5 seconds
backoff after attempt 2 = 1 second
```

Worst-case for these example components:

```text
Attempt 1: 2.0 seconds
Wait 1:    0.5 seconds
Attempt 2: 2.0 seconds
Wait 2:    1.0 second
Attempt 3: 2.0 seconds

Total: 7.5 seconds
```

If DNS lookup, connection setup, validation, serialization, body reading, or application work sit outside the library's per-attempt timeout definition, actual elapsed time can differ even further.

Therefore:

> **`maxAttempts × perAttemptTimeout` is not the entire operation's deadline.** Wait intervals between attempts must be counted inside the overall budget.

## 5. Setting an Overall Deadline Properly

An **overall deadline** is the final point in time at which the operation must **stop initiating new network actions** or hand the result back to the caller per policy.

Two representations exist:

- **Absolute deadline:** a fixed ending timestamp.
- **Remaining budget:** remaining duration measured from a starting instant.

Within a single process, measure elapsed time with a **monotonic clock** like `System.nanoTime()` in Java, rather than wall clocks that can jump on synchronization.

```text
startedAt = monotonicNow()
totalBudget = 8 seconds

remaining = totalBudget - (monotonicNow() - startedAt)

if remaining <= 0:
    stop retries / pending work per rules
```

### Do Not Reset the Deadline After Each Retry

Wrong approach:

```text
attempt 1 -> create fresh 8-second deadline
attempt 2 -> create fresh 8-second deadline
attempt 3 -> create fresh 8-second deadline
...
```

If the deadline resets on every attempt, the operation can stretch arbitrarily long even though callers were promised an 8-second cap.

Right approach:

```text
Start intent A: single 8-second deadline
Attempt 1: consumes from A's budget
Backoff: subtracted from A's budget
Attempt 2: uses A's remaining time
Attempt 3: starts only if A still has enough budget
```

### Bounding Per-Attempt Timeout by Remaining Time

Policy example:

```text
perAttemptMax = 2 seconds
remainingTime = 1.3 seconds

next attempt timeout = min(2 seconds, 1.3 seconds)
                     = 1.3 seconds
```

In practice, leave a **reasonable safety margin** to finish up, log, and return errors; avoid launching a request when remaining time is so short it almost certainly cannot finish. This minimum threshold varies by system.

### Deadlines Across Multiple Services

An API may call three dependencies. If each dependency takes 8 seconds on its own when the caller only has 2 seconds left, total duration balloons far past expectations. Downstream layers should receive the **remaining deadline** or contract-propagated deadline and scale timeouts down accordingly.

Never pass `System.nanoTime()` directly to another machine: it is a **local** monotonic reference meaningless across processes/hosts. Over the network, propagate remaining duration or an absolute timestamp/deadline accounting for clock skew per protocol design.

## 6. Drawing a Timeline for a Retry Sequence

Suppose:

- `maxAttempts = 3`.
- `overallDeadline = 5 seconds`.
- `perAttemptTimeout = 2 seconds`.
- Backoff uses jitter; actual sample after first error is 350 ms.

```text
t=0.00  Attempt 1 GET starts
t=2.00  Attempt 1 times out
t=2.35  350 ms backoff ends
t=2.35  Attempt 2 starts
t=3.10  Server returns 503
t=3.10  Retry-After asks to wait 3 seconds
t=5.00  Operation's overall deadline
```

Because retrying per server hint requires waiting until `t=6.10` while the deadline is `t=5.00`, the client **does not start a third attempt**.

The return value may be the observed `503`, a deadline-exceeded error, or an SDK status per contract. Key rule: **never breach the deadline merely to spend remaining attempts**.

### Time-Driven Decision Flow

```mermaid
flowchart TD
    A[Start logical operation] --> B[Set overall deadline and maxAttempts]
    B --> C{Time remaining and not cancelled?}
    C -- No --> D[Stop; return outcome/UNKNOWN appropriately]
    C -- Yes --> E[Send attempt with timeout <= remaining]
    E --> F{Succeeded per contract?}
    F -- Yes --> G[Stop succeeded]
    F -- No --> H{Error retryable and safe to repeat?}
    H -- No --> I[Stop or reconcile]
    H -- Yes --> J{Exhausted maxAttempts or retry budget?}
    J -- Yes --> D
    J -- No --> K[Compute Retry-After/backoff+jitter]
    K --> L{Enough time to wait and send next attempt?}
    L -- No --> D
    L -- Yes --> M[Cancellable wait]
    M --> C
```

**There is no requirement to exhaust all attempts.** Any stronger stop condition always ends the loop early.

## 7. Exponential Backoff: Waiting Longer as Failures Repeat

When a server is temporarily unavailable, resending immediately can prolong the outage. **Exponential backoff** raises the delay ceiling with retry count.

Illustrative formula:

```text
cap(k) = min(maxDelay, baseDelay * 2^k)
```

Where:

- `k = 0` for the first retry.
- `baseDelay` is the baseline delay.
- `maxDelay` is the delay ceiling.
- `cap(k)` is the ceiling for that retry.

Example with `baseDelay=200 ms`, `maxDelay=2000 ms`:

| Retry # | `k` | Delay cap |
| --- | ---: | ---: |
| 1 | 0 | 200 ms |
| 2 | 1 | 400 ms |
| 3 | 2 | 800 ms |
| 4 | 3 | 1,600 ms |
| 5 | 4 | 2,000 ms (capped) |

This is **one selectable strategy**, not an HTTP requirement. Base and max delays must fit the API's latency, rate limits, and capacity.

### Preventing Integer Overflow

With large retry counts, `baseDelay * 2^k` can overflow if uncapped. Production code must compute safely (saturating arithmetic or pre-multiplication checks), even if attempt counts are normally small.

Never allow integer overflow to produce a negative delay and trigger immediate retries by accident.

## 8. Jitter: Preventing Many Clients from Retrying Simultaneously

If thousands of clients hit `503` together and all wait exactly 200 ms then 400 ms, they can create **synchronized** request spikes against the server.

**Jitter** adds randomness to spread out retry times.

A common variant is **full jitter**:

```text
cap(k)   = min(maxDelay, baseDelay * 2^k)
delay(k) = random(0, cap(k))
```

For example, with a 800 ms cap, each client waits a distinct interval within `[0, 800 ms]`.

| Wait strategy | Example | Risk |
| --- | --- | --- |
| No wait | 0 ms every time | Hammers failing server |
| Synchronized fixed backoff | 200, 400, 800 ms | Clients still collide together |
| Backoff + full jitter | Random within each cap | Reduces "thundering herd" probability |
| Server-scheduled retry | Follow `Retry-After` | Honors backpressure; may add jitter **after minimum** if contract allows |

### Jitter Does Not Replace Limits

With full jitter yet unlimited `maxAttempts`, a client can still retry forever. Without a deadline, long waits can exceed user tolerances. **Backoff + jitter must pair with attempt/time budgets.**

### Do Not Add Jitter in Ways That Violate Server Hints

When `Retry-After` is present, never pick a random value **smaller** than the server's recommended wait merely because of full jitter. A common policy is:

```text
delayToUse = max(backoffWithJitter, retryAfterDelay)
```

To prevent clients waking at the exact `Retry-After` instant, add dispersion **after** the minimum threshold if overall deadline allows. Exact combination rules depend on client policy and server contract.

## 9. `Retry-After`: How Long Does the Server Tell Us to Wait?

`Retry-After` can appear on responses like `429 Too Many Requests` or `503 Service Unavailable`.

### Delay-Seconds Format

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 15
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 15` specifies a **15-second** wait, not 15 ms or "15 retries."

### HTTP-Date Format

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

This is an HTTP-date timestamp; the client must calculate remaining time against its current clock and account for clock skew between client and server.

### When `Retry-After` Exceeds the Deadline

Example:

```text
Remaining deadline:  3 seconds
Retry-After:        20 seconds
Remaining attempts:  2
```

**Sound decision:** do not send another request within the current deadline. Return a temporary-failure outcome or defer to background/reconciliation per contract.

**Never treat leftover attempts as permission to ignore `Retry-After`.**

### Missing or Malformed Header

If `Retry-After` is absent:

- Use the client's backoff + jitter policy.
- Optionally throttle concurrency or halt retries if rate limiting persists.

If the value is invalid or huge:

- Parse defensively.
- Avoid overflow when converting seconds to milliseconds.
- Apply the documented fallback for malformed values.
- When valid yet exceeding budget/deadline, **stop** rather than silently truncating down to a short wait.

`Retry-After` also appears on some **3xx redirect** responses. That guides redirection timing, not automatic repetition to the same URI; redirect handling follows separate rules.

## 10. Stop Condition 1: Success Goal Achieved

**Once a request succeeds per contract, stop retrying.** That sounds obvious, yet "success" is sometimes coded wrong.

### Do Not Treat Only `200 OK` as Success

| Status | Common interpretation | What client should do |
| --- | --- | --- |
| `200 OK` | Succeeded, may carry representation | Parse body/schema per contract |
| `201 Created` | Resource created | Save `Location`/resource ID |
| `202 Accepted` | Request accepted, **not necessarily finished** | Track job/operation per contract; do not retry POST spawning extra jobs |
| `204 No Content` | Succeeded, no response content | Do not try to parse JSON body |
| `206 Partial Content` | Partial representation per range | Verify range/assembly; do not treat as generic error |
| `304 Not Modified` | Conditional request/cache validation | Apply cache metadata; do not retry like `5xx` |

For an asynchronous API, **`202` may conclude the "submit operation" phase** without meaning background work is done. The client switches to **polling** or awaits a webhook per contract—a separate workflow from retrying `POST`.

**Do not keep sending merely because `200` hasn't arrived.**

## 11. Stop Condition 2: Errors Unfixable by Resending Verbatim

Request/credential/configuration errors require fixing the root cause, not retrying.

| Signal | Usually right decision | Notes |
| --- | --- | --- |
| `400 Bad Request` | Stop; fix request | JSON/syntax/validation |
| `401 Unauthorized` | Stop or bounded credential refresh | Do not retry endlessly with stale token |
| `403 Forbidden` | Stop; check permissions | Identical retries grant no permissions |
| `404 Not Found` | Stop/check URI | Eventual-consistency polling exceptions must be documented |
| `405 Method Not Allowed` | Stop; use right method | Backoff fixes nothing |
| `409 Conflict` | Stop or reconcile state | Do not assume every 409 is transient |
| `412 Precondition Failed` | Stop verbatim retry; re-read validator | Stale `If-Match` will not heal itself |
| `413 Content Too Large` | Change upload/body strategy | Do not resend oversized body unchanged |
| `415 Unsupported Media Type` | Fix serializer, `Content-Type`, or coding | Response `Accept` does not fix wrong input |
| `422 Unprocessable Content` | Fix business content | Verbatim retry usually futile |
| Invalid TLS certificate | Stop; fix trust setup | Never disable TLS checks to retry |
| Wrong static hostname or port | Stop; fix config | Pointless to retry slowly |

### `401` Has a Controlled Exception

If the API supports refreshing access tokens, the client may refresh and resend **once per policy**. That is **fixing authentication state**, not treating `401` as transient. For side-effecting operations, still evaluate whether the prior request executed and check idempotency.

### `409` and `412` May Need a New Request, Not a Retry

A `PUT` with `If-Match: "v7"` receiving `412` typically requires:

1. `GET` current resource.
2. Inspect new ETag and data.
3. Reconcile business conflict.
4. If the user still wants to update, send a **new request** with valid preconditions.

Repeating the stale request forever will not make the old validator match. `412` after a read timeout can also occur because the first attempt succeeded and changed the ETag; **reconcile** instead of inferring outcome from status alone.

## 12. Stop Condition 3: Transient Error, Yet Unsafe to Repeat

Some status codes can recover on their own:

| Error/status | Why potentially temporary? | Auto-retry every method? |
| --- | --- | --- |
| `408 Request Timeout` | Server didn't receive complete request in time | **No**; assess method and outcome |
| `429 Too Many Requests` | Rate limit may clear after waiting | **No**; wait `Retry-After` and check safety |
| `500 Internal Server Error` | May be transient, or a persistent bug | **No** |
| `502 Bad Gateway` | Transient upstream/gateway issue | **No**; upstream may have committed |
| `503 Service Unavailable` | Overload/maintenance | **No**; backoff and check effects |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | **No**; upstream may have committed |

### Method Idempotency

| Method | Idempotent per HTTP semantics? | Points to verify |
| --- | --- | --- |
| `GET`, `HEAD` | Yes, and safe | Can retry transient errors within budget |
| `OPTIONS`, `TRACE` | Yes | `TRACE` is often disabled for security |
| `PUT` | Yes | Retry same target state and preconditions; server must honor semantics |
| `DELETE` | Yes | Status may change `204 → 404` while final effect holds |
| `POST` | Not by default | Needs server-side idempotency or proof unprocessed |
| `PATCH` | Not by default | Depends on specific patch and contract |

**Recoverable error ≠ safe to resend.**

### Read Timeout After `POST`: Must Stop Blind Retries

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders
    S->>D: COMMIT order 101
    D-->>S: OK
    S--xC: 201 response lost
    Note over C: Read timeout, outcome uncertain
    C-->>C: Do not auto-create second POST
    C->>S: Query operation by business reference if API supports
    S-->>C: Order 101 already exists
```

If the server **lacks idempotency keys or a status lookup endpoint**, the client should report **outcome unknown** and reconcile rather than pretending the operation failed.

Similarly, `504` from a gateway does not ensure upstream did not write data.

## 13. Stop Condition 4: Body Cannot Be Replayed Faithfully

Even when `PUT` is method-idempotent, the client must still **reproduce the request**.

Upload example:

```text
PUT /files/42
body read from a one-shot InputStream
connection drops at 70% of body
retry lacks original byte source
```

If retrying sends an empty body, partial body, altered data, or expired signature, it is not a faithful replay of the request.

Check:

- Can a new stream be opened or data buffered within safe limits?
- Are checksums/lengths verified to catch truncated bodies?
- Do `Content-Type`, `Content-Encoding`, and schema still align?
- Do `If-Match`/preconditions and idempotency keys retain valid meaning?
- If signatures must be regenerated per protocol, do they still bind the **same payload**?
- Do large uploads have a **resume** protocol or chunk IDs instead of full restarts?

**When a request is non-replayable, stop automatic retries**; restore the body source or use resume/reconciliation per contract.

## 14. Stop Condition 5: Exhausted Attempts

Suppose:

```text
maxAttempts = 3
attempt 1 -> 503
attempt 2 -> 503
attempt 3 -> 503
```

Even if the `503` might clear seconds later, the client **stops** because three attempts are exhausted. Never add a fourth attempt on a whim.

Stopping here usually returns the **last error**, a classified exception, or an SDK "retry exhausted" result. If this was a `POST` with an uncertain outcome, **never convert it into "transaction definitely failed"**; retain an indeterminate state and reconcile.

### Distinguishing Exhausted from Terminal

| Scenario | Why did it stop? |
| --- | --- |
| `GET` returns `400` on first attempt | **Terminal**: non-retryable error |
| `GET` returns `503` three times | **Exhausted**: attempt cap reached |
| `GET` returns `429`, `Retry-After` exceeds deadline | **Deadline/backpressure** |
| `POST` hits read timeout, no dedup | **Safety stop**: uncertain effect |
| Caller cancels request | **Cancellation stop** |

Keep stop reasons separate in logs/metrics so diagnostic signals are preserved.

## 15. Stop Condition 6: Overall Deadline Expired

Example:

```text
Overall deadline: 5 s
Attempt 1: took 2 s -> timeout
Backoff 1: 0.5 s
Attempt 2: took 2 s -> 503
Remaining: 0.5 s
Minimum valid delay before next retry: 1 s
-> STOP because no time remains.
```

Pre-send calculation:

```text
remaining = deadline - now
requiredWait = max(retryAfter, backoffWithJitter)

if requiredWait >= remaining:
    STOP

if remaining - requiredWait < minimumTimeForUsefulAttempt:
    STOP

perAttemptTimeout = min(maxPerAttemptTimeout, remainingAfterWait)
```

`minimumTimeForUsefulAttempt` is a design choice; there is no standard HTTP value.

### Deadline Expiry Does Not Mean Server Rollback

An HTTP call can end client-side on deadline while the server is still:

- Processing the request.
- Waiting on a database transaction.
- Dispatching a message.
- Receiving a payment provider callback.
- Writing results to storage.

Systems must separate **"client stopped waiting"** from **"operation actually cancelled."** If business logic needs cancellation, provide a dedicated state machine and cancel API where appropriate.

## 16. Stop Condition 7: Caller Cancelled or Goal No Longer Relevant

Examples:

- User closes the search screen.
- Background task shuts down.
- Caller already obtained a result from another source.
- Request depends on an expired session.
- User cancels a report-generation job.

Upon cancellation:

1. **Stop all unstarted retries**.
2. Cancel backoff waits if supported.
3. Attempt to abort the active attempt per client API.
4. Never assert the server rolled back merely because the client cancelled.
5. For side-effecting operations, keep IDs/references to check outcomes if needed.

### Cancellation Should Propagate

A cancelled client whose gateway keeps retrying internally causes the server to process obsolete work. Propagate cancellation/deadlines where possible, while accepting **cancellation cannot guarantee undoing committed effects**.

## 17. Stop Condition 8: Retry Budget Exhausted or Circuit Breaker Open

`maxAttempts` bounds **a single operation**. Yet if one million operations each retry three times, added load remains huge.

### Retry Budget

A service/client-level budget can be used:

```text
Illustrative example:
    Allow at most 10 retry requests
    per 100 initial requests in a measurement window,
    or a dedicated token bucket for retries.
```

These are **design parameters**, not mandatory levels. The idea is:

- Initial requests and retries can draw from separate quotas.
- During widespread dependency outages, prevent every initial request from multiplying into 3–5 requests.
- Once budget is depleted, **stop retrying**, even if `maxAttempts` and time remain.

### Circuit Breaker

A circuit breaker typically has states:

```text
CLOSED -> OPEN -> HALF_OPEN -> CLOSED
```

- **CLOSED:** allows normal calls through.
- **OPEN:** temporarily blocks new calls when the dependency fails heavily.
- **HALF_OPEN:** lets a small number of probe calls through to check recovery.

When **Open**, retries must not bypass the breaker. During **Half-open**, only policy-permitted probe calls should pass.

### Rate Limiting and Concurrency Limiting

Alongside retry budgets, limit concurrent requests—especially on slow endpoints. Prevent retries from exhausting the connection pool and starving healthy new requests.

## 18. Precedence Order of Stop Conditions

When multiple conditions occur simultaneously, the policy needs clear precedence. A practical sequence:

1. **Received contract-defined final success:** return result, send no more.
2. **Caller cancelled or deadline expired:** stop new attempts, preserve outcome state if needed.
3. **Terminal/validation/config error:** do not resend request verbatim.
4. **Insufficient evidence of repetition safety:** stop retries, prefer lookup/reconciliation.
5. **Non-replayable request:** stop, avoid truncated/altered payloads.
6. **Exhausted `maxAttempts` or retry budget:** stop.
7. **`Retry-After` or backoff present yet insufficient wait time:** stop.
8. **If all checks pass:** perform cancellable wait and retry.

Exact ordering may vary by SDK, yet every design must avoid:

- Retrying unsafe writes merely because status is `503`.
- Exceeding deadlines to wait out `Retry-After`.
- Launching a new attempt after caller cancellation.
- Retrying when input clearly needs fixing.
- Resetting attempt counts after `504` and creating infinite loops.

## 19. Which Statuses Demand Stopping vs. Retry Candidacy?

No automatic status list fits every system.

| Status or event | Consider retrying? | When to stop? |
| --- | --- | --- |
| `200` / `201` / `204` | Usually **no** | Stop once contract is satisfied |
| `202 Accepted` | Do not retry submit just because job isn't done | Switch to polling/status |
| `206 Partial Content` | Not a general retry error | Handle range per contract |
| `304 Not Modified` | No | Use cache revalidation |
| `301`/`302`/`303`/`307`/`308` | Redirection, not normal error retry | Follow redirect rules and limits |
| `400`/`405`/`415`/`422` | Usually no | Fix request first |
| `401` | May refresh token once per contract | Stop if auth cannot be restored |
| `403`/`404` | Usually no | Permissions/URI; documented polling exceptions |
| `409`/`412` | Do not retry verbatim | Reconcile conflict or changed state |
| `408` | Conditional | Stop if non-idempotent/non-replayable/budget exhausted |
| `429` | Conditional after waiting | Stop if quota/backpressure or deadline forbids |
| `500` | Only with basis of transience | Stop if side effects unclear or persistent |
| `502`/`503`/`504` | Conditional | Stop if unsafe to repeat or budget depleted |
| `421 Misdirected Request` | May resend on **another appropriate connection** | Do not loop endlessly on same wrong connection |
| `425 Too Early` | May resend **without early data** | Do not treat as generic overload |
| DNS nonexistent hostname | Usually no | Fix hostname/config |
| Brief connect timeout | Possibly | Stop on attempt/time limit or persistent fault |
| Read timeout after `POST` | Depends on idempotency | Stop blind retries if outcome uncertain |

`421` and `425` involve protocol-specific mechanisms and do not belong in a generic `429`/`503` retry helper.

### Why Not Retry Every `500`?

`500` can be transient, yet can also be:

- An application bug that will not vanish in milliseconds.
- A persistent configuration error.
- An error occurring **after the server wrote data** while building the response.

Hence `500` requires per-endpoint policy and operational observability, not blind inclusion in every retry policy.

## 20. Sample Policies by Endpoint Group

| Endpoint group | Errors considered | Safety conditions | Special stop conditions |
| --- | --- | --- | --- |
| `GET /lessons/42` | Timeout, `408`, `429`, `502`, `503`, `504` | GET obeys safe/idempotent semantics | Deadline expired, rate limit, cancellation |
| `HEAD /lessons/42` | Similar to GET | HEAD is idempotent | Only needs metadata; stop once satisfied |
| `PUT /profiles/42` | Transient network/gateway | Same target state, server obeys PUT | `412` needs reconciliation; never drop preconditions |
| `DELETE /documents/42` | Transient timeout/gateway | Idempotent DELETE contract | Subsequent `404` interpreted per goal |
| `POST /orders` with idempotency key | Only contract-allowed errors | Same key/payload/scope, active TTL, server dedup | Key mismatch, in-progress operation, deadline |
| `POST /payments` without dedup | Do not auto-retry on unclear response | Needs solid proof unapplied | Reconcile; never create second charge |
| `POST /jobs` returned `202` | Do not retry submit | Work accepted | Poll job per contract |
| `PATCH /counter` increment `+1` | Do not auto-retry blindly | Needs business idempotency or proof unapplied | Stop if outcome unknown |
| Read-once upload stream | Depends on error | Can rebuild body or resume protocol | Stop if unable to replay faithfully |

Even though `PUT` and `DELETE` are idempotent per HTTP semantics, **state changes by other actors** can cause retries to overwrite newer data. Use concurrency control like `ETag` and `If-Match` when protecting concurrent edits.

## 21. Pseudocode: Testable Stop Policy

```text
function executeWithRetry(operation, policy):
    start = monotonicNow()
    attempts = 0
    lastObservation = null

    while true:
        remaining = policy.totalBudget - (monotonicNow() - start)

        if operation.cancelled:
            return STOP_CANCELLED(lastObservation)
        if remaining <= 0:
            return STOP_DEADLINE(lastObservation)
        if attempts >= policy.maxAttempts:
            return STOP_ATTEMPTS(lastObservation)
        if policy.retryBudgetExhausted:
            return STOP_RETRY_BUDGET(lastObservation)

        attempts += 1
        attemptTimeout = min(policy.perAttemptMaxTimeout, remaining)
        observation = sendOneAttempt(operation, attemptTimeout)
        lastObservation = observation

        if observation.meetsSuccessContract:
            return SUCCESS(observation)

        if observation.isTerminal:
            return STOP_TERMINAL(observation)

        if not observation.mayBeTransient:
            return STOP_NOT_RETRYABLE(observation)

        if not operation.safeToRepeat(observation):
            return UNKNOWN_OUTCOME_OR_RECONCILE(observation)

        if not operation.requestReplayable:
            return STOP_NON_REPLAYABLE(observation)

        if attempts >= policy.maxAttempts:
            return STOP_ATTEMPTS(observation)

        wait = max(
            policy.backoffWithJitter(attempts),
            parseRetryAfterIfRelevant(observation)
        )
        remaining = policy.totalBudget - (monotonicNow() - start)

        if wait + policy.minimumUsefulAttemptTime > remaining:
            return STOP_DEADLINE_OR_BACKPRESSURE(observation)

        cancellableSleep(wait)
```

**Points to note:**

- `sendOneAttempt` must not retry endlessly on its own; if the HTTP library retries internally, understand and coordinate that behavior.
- `safeToRepeat` depends on method **and endpoint contract**, not just exceptions.
- `parseRetryAfterIfRelevant` must support delay-seconds and HTTP-date.
- Waiting must be **cancellable** or at least responsive to cancellation if required.
- When outcome is unclear after `POST`, the final state may be **UNKNOWN**, not "definitely failed."

## 22. Java `HttpClient`: GET with Three Attempts and Overall Deadline

The snippet below illustrates Java 11+ for a **`GET`**; `GET` is chosen because it has safe/idempotent semantics. It bounds:

- Up to **3 attempts** including initial send.
- **8-second** target total duration.
- Per-attempt timeout capped by remaining time.
- Retrying a potentially transient status set.
- Backoff + full jitter.
- `Retry-After` in seconds or HTTP-date.
- Stopping when wait time or attempts run out.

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
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

public class BoundedGetRetry {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();

    private static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    private static long remainingNs(long startNs) {
        // Measure elapsed via same-process monotonic clock.
        return TOTAL_NS - (System.nanoTime() - startNs);
    }

    private static long fullJitterMs(int retryNumber) {
        // retryNumber=1 -> cap 200 ms; retryNumber=2 -> 400 ms
        long cap = Math.min(2_000L, 200L << (retryNumber - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    private static long retryAfterMs(HttpResponse<?> response) {
        Optional<String> value = response.headers()
            .firstValue("Retry-After");

        if (value.isEmpty()) return -1L;

        String raw = value.get().trim();
        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return -1L; // Unrepresentable value.
            }
        }

        try {
            Instant when = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), when).toMillis());
        } catch (DateTimeParseException | ArithmeticException ex) {
            return -1L; // Invalid data.
        }
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        HttpResponse<String> lastResponse = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = remainingNs(started);
            if (remaining <= Duration.ofMillis(100).toNanos()) {
                if (lastResponse != null) return lastResponse;
                throw new IOException("Overall deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            boolean timedOut = false;
            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastResponse = response;
                if (!retryableStatus(response.statusCode())) {
                    return response; // Success or terminal error.
                }
            } catch (HttpTimeoutException ex) {
                timedOut = true; // GET may consider retrying.
            }

            if (attempt == MAX_ATTEMPTS) break;

            long delay = fullJitterMs(attempt);
            if (!timedOut && lastResponse != null) {
                int code = lastResponse.statusCode();
                if (code == 429 || code == 503) {
                    long suggested = retryAfterMs(lastResponse);
                    if (suggested >= 0L) {
                        delay = Math.max(delay, suggested);
                    }
                }
            }

            long timeLeftNs = remainingNs(started);
            long safetyNs = Duration.ofMillis(100).toNanos();

            // Avoid overflowing nanoseconds on huge delays.
            if (delay > (timeLeftNs - safetyNs) / 1_000_000L) {
                if (lastResponse != null) return lastResponse;
                throw new IOException("No time for next attempt");
            }

            Thread.sleep(delay);
        }

        if (lastResponse != null) return lastResponse;
        throw new IOException("GET attempts exhausted by timeout");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> response = get(
            client, URI.create("http://localhost:8080/lessons/42"));

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

### Important Limitations of the Example

1. **For GET only.** Never replace `GET()` with `POST()` and enable the identical loop on a transaction-creating endpoint.
2. Only catches `HttpTimeoutException`. Other `IOException`s propagate to avoid blindly retrying certificate, DNS/config, or unclassified errors; production can explicitly classify other transient network errors.
3. **Synchronous model**; `Thread.sleep` blocks the thread. High-load systems should use async schedulers, cancellation tokens, and propagated deadlines.
4. `HttpRequest.timeout` follows Java `HttpClient` semantics; still test behavior with DNS/TLS, large body downloads, and proxies. Never claim it as an absolute hard wall-clock guarantee.
5. Elapsed measurement uses `System.nanoTime()` in one process; never pass that value directly to another host.
6. HTTP-date `Retry-After` relies on wall clock, which can skew. The code parses one value; production needs defensive rules against conflicting/malformed headers and huge delays.
7. When too little time remains, the example **returns the last error response** instead of launching a new attempt. If all attempts timed out, it throws `IOException`; real apps should use a result/exception type carrying explicit stop reasons.
8. If an earlier attempt returned `503` and the next timed out, `lastResponse` retains the stale status in this snippet. Production should track exact **lastObservation** (response or exception) so the latest cause is never lost.
9. Lacks **system-wide retry budgets, circuit breakers, explicit cancellation, HTTP tracing**, or schema validation of response bodies.
10. For cancelled requests or post-timeout writes, completely different logic is needed: **stop new attempts and reconcile** when outcomes are uncertain.

**The key lesson in this example is checking bounds before and after every attempt**, not any specific timeout or status list.

## 23. Easy-to-Make Java Mistakes: Resetting Deadlines and Infinite Retries

### Wrong: Creating a New Budget Every Iteration

```java
while (true) {
    long started = System.nanoTime(); // Wrong: resets on every iteration
    try {
        return callServer();
    } catch (Exception ex) {
        Thread.sleep(100);
    }
}
```

This catches every exception, sets no attempt cap, and enforces no total time limit. It can replay input errors, permission errors, or already-committed `POST` operations.

### Wrong: Repeating `POST` with a New Key

```java
for (int attempt = 0; attempt < 3; attempt++) {
    String idempotencyKey = java.util.UUID.randomUUID().toString();
    // Wrong if these are three attempts of the same payment!
    sendPayment(idempotencyKey);
}
```

With an idempotency-supporting API, **one intent must share the same key**, payload, and scope within contract limits. Minting a new key per retry causes the server to see **three independent operations**.

### Wrong: No Overall Time Limit

```text
attemptTimeout = 5s
retries = 10
retryDelay = exponential
overallDeadline = none
```

Even with a 5-second per-attempt timeout, the overall operation can stretch much longer once all attempts and waits are summed.

### Wrong: Treating an Error Response as Zero Effect

```text
POST /payments
-> 504 Gateway Timeout
-> Immediately retry a fresh POST without key

Wrong because upstream may have already collected payment.
```

**Right action:** look up transaction reference or use a server-supported idempotency key for safe retries; if unverifiable, report **UNKNOWN** and reconcile.

## 24. Practicing with `curl`

Examples use a **test API you deploy yourself** at `http://localhost:8080`. Commands do not guarantee the endpoint exists or returns the exact example behaviors.

### 24.1. Limiting Retry Count for GET

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

Meaning:

- `--retry 2` allows at most **two retries** beyond the initial send, depending on errors recognized by that curl version.
- `--retry-delay 1` sets an illustrative 1-second wait between attempts instead of curl's automatic backoff.
- `--connect-timeout 2` bounds connection setup.
- `--max-time 5` bounds **each transfer** per curl semantics; it is not an overall deadline for the entire retry sequence.

### 24.2. Limiting Total Duration of the Retry Sequence

Many curl builds support `--retry-max-time` to limit the window allotted for retries per curl semantics:

```bash
curl -i \
  --retry 3 \
  --retry-delay 1 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 4 \
  http://localhost:8080/lessons/42
```

**Distinction needed:** curl uses `--retry-max-time` to decide whether another retry may start; it **does not necessarily force-abort an active transfer** when the clock passes that mark. If a **hard overall deadline** is required for the whole workflow, enforce it externally or in code with tight deadline control, and test against your installed curl version.

### 24.3. Handling `429` with `Retry-After`

Create a test endpoint returning:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

Observe whether the client waits properly; if the deadline is only 5 seconds, application policy should **stop** rather than forcing an early retry before the server's recommended time.

### 24.4. Do Not Enable Retry-All-Errors on Order-Creating POST

```bash
curl -i \
  --max-time 3 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

If the server created the order and the response was lost, re-running the command can create a second order. Never enable broad retry flags like `--retry-all-errors` on side-effecting operations when the API lacks deduplication.

If the API **genuinely** supports `Idempotency-Key`, generate the key **once** and send the same key/payload for permitted retries; once budget or key TTL runs out, reconcile via reference.

### 24.5. Observing Attempt Counts

In a test environment, use `curl -v` and server logs to check:

- How many HTTP requests hit the server?
- After which status codes did curl retry?
- Was `Retry-After` honored?
- Did it stop once retry/time budget ran out?
- Did a gateway retry on its own, multiplying upstream attempts?

**Never equate terminal status prints with business execution counts**; requests can traverse multiple layers and unreturned attempts.

## 25. 30-Scenario Test Matrix

| Case | Condition | Outcome to verify |
| --- | --- | --- |
| T1 | `maxAttempts=1`, server `503` | Sent strictly once; no retries |
| T2 | `maxAttempts=3`, continuous `503` | Sent at most three times |
| T3 | `maxAttempts=3`, first call `200` | Sent once and stops |
| T4 | `503` then `200` | Stops immediately upon success |
| T5 | `400` on first call | No retry even with budget left |
| T6 | `415` due to wrong media type | No verbatim second attempt |
| T7 | `401` due to expired token | Bounded refresh, no infinite loop |
| T8 | `412` due to stale `If-Match` | Reconcile state, no verbatim retry |
| T9 | `429` with `Retry-After: 10` | No retry before instructed time |
| T10 | `Retry-After` exceeds deadline | Stop or hand off workflow, never ignore hint |
| T11 | `Retry-After` in HTTP-date format | Parses date correctly, accounts for clock skew |
| T12 | Malformed `Retry-After` | Clear fallback; no overflow/crash |
| T13 | Backoff 200/400/800 ms | Cap scales properly and stays within max delay |
| T14 | Multiple clients hit `503` together | Jitter spreads out retry timing |
| T15 | Per-attempt 2s, deadline 5s | Next attempt capped to remaining time |
| T16 | Client stops at deadline | Deadline never resets between attempts |
| T17 | Caller cancels during sleep | Next attempt not sent; sleep is cancellable |
| T18 | Caller cancels while request is in flight | Client stops waiting, does not assume rollback |
| T19 | Service retry budget exhausted | Stops even with `maxAttempts` left |
| T20 | Circuit breaker Open | Does not bypass breaker to retry |
| T21 | Client, gateway, service all retry | Does not trigger uncontrolled retry amplification |
| T22 | `GET` read timeout | Bounded retry on transient connection/error |
| T23 | `GET` invalid TLS cert error | Stop, fix configuration |
| T24 | `POST /orders` timeout without key | No blind retry, outcome UNKNOWN |
| T25 | `POST /orders` with active-TTL key | Same key/payload, retry/query per contract |
| T26 | `POST` with expired-TTL key | Reconcile before resending |
| T27 | `PATCH /counter` increment `+1` | No auto-retry after lost response |
| T28 | Non-replayable request body stream | Stop or rebuild source before retry |
| T29 | `202 Accepted` from job submission | Poll job; do not retry POST spawning second job |
| T30 | `304 Not Modified` from cache validation | Apply cache metadata, do not treat as retry error |

### Integration Tests Worth Adding

- Connection error before sending vs. after full body sent.
- `504` from gateway while origin already committed.
- Retries hitting two server regions with different replication lag.
- Complete HTTP response received, yet application schema parsing fails.
- Request rate during prolonged dependency failure.
- Deadline propagated across multiple services.
- Cancellation firing right as backoff timer expires.
- Retry firing after user navigated off screen.
- Prior business outcome uncertain when retry policy stops on budget.

A good test verifies **both HTTP attempt counts and business effect counts**.

## 26. Observing and Reporting Stop Reasons

A client or gateway needs telemetry answering **why it retried** and **why it stopped**.

| Datum | Meaning |
| --- | --- |
| Operation ID/trace ID | Links attempts of one operation |
| HTTP method and route | Determines repetition safety |
| Attempt number, maxAttempts | Tracks attempt ceiling |
| Error category/status | Separates transport vs. HTTP response |
| Request phase | Connect, send, read, gateway, or processing |
| Per-attempt duration | Reveals individual timeouts |
| Total elapsed and remaining deadline | Verifies overall deadline |
| Selected backoff | Measures actual delay |
| `Retry-After` | Checks server guidance |
| Stop reason | `SUCCESS`, `TERMINAL`, `ATTEMPTS_EXHAUSTED`, `DEADLINE`, `CANCELLED`, `UNSAFE_RETRY`, `NON_REPLAYABLE`, `BUDGET_EXHAUSTED` |
| Protected idempotency key/reference | Verifies retries share the same operation |
| Result state | Succeeded, terminal failure, unknown, reconciling |
| Total upstream calls | Detects retry amplification |

### Distinguish "Retry Succeeded" from "Service Healthy"

If 90% of initial requests hit `503` and most succeed after two retries, final success rate looks good while latency, resource usage, and user experience suffer. Measure:

- **First-attempt success rate**.
- **Final success rate**.
- **Retries per operation**.
- **Latency including backoff**.
- **Retry amplification factor**.
- **Deadline/cancellation rate**.
- **Outcome-unknown rate** for side-effecting operations.

Never log tokens, cookies, payment data, sensitive bodies, or keys containing user info. Trace IDs support observability; they **do not replace idempotency keys**.

## 27. Common Misconceptions

| Misconception | Truth |
| --- | --- |
| "`maxRetries=3` means three total sends." | Usually three **additional** sends; check SDK semantics |
| "As long as attempts remain, keep retrying." | Deadline may have expired, caller cancelled, or operation unsafe |
| "2s per-attempt timeout and 3 attempts means max 6s total." | Excludes backoff and related phases |
| "`maxAttempts=3` forces sending exactly three times." | Success/terminal errors stop early |
| "Immediate retry recovers faster." | Can amplify overload |
| "Increasing backoff alone suffices." | Needs jitter, deadlines, budgets, cancellation |
| "Jitter lets you retry before `Retry-After`." | Never violate server-recommended minimum wait |
| "`Retry-After` is always seconds." | Can be HTTP-date |
| "If `Retry-After` exceeds deadline, just sleep longer." | Stop new attempts or switch workflows |
| "Retry budget is just maxAttempts." | Budgets can cap **service-wide** retries |
| "An Open circuit breaker can still be retried for luck." | Respect breaker policy |
| "`200` is the only success status." | `201`, `202`, `204`, etc. have distinct semantics |
| "`202` means retry POST until work finishes." | Poll job/status per contract |
| "`304` is a retryable error." | Cache revalidation, not an error |
| "`400`/`415` can heal after a few retries." | Request must be changed |
| "`503` licenses retrying every method." | Repetition must still be safe |
| "`504` means upstream didn't process." | Upstream may have committed |
| "Read timeout makes the server roll back." | Client missing response says nothing about transaction state |
| "`PUT` is idempotent so `If-Match` is unnecessary." | Idempotency does not prevent concurrent overwrites |
| "Any body stream can be resent." | One-shot streams can be non-replayable |
| "Multi-layer retries make systems stronger." | Can multiply requests dramatically |
| "Resetting deadline per retry is still an overall deadline." | No, that is a per-attempt deadline |
| "Stopping retries means transaction definitely failed." | For unclear operations, preserve UNKNOWN/reconcile state |
| "Client cancel means server stopped and rolled back." | No such guarantee |

## 28. Self-Check Questions

**Q1.** Distinguish `maxAttempts=3` from `maxRetries=3`. How many total sends does each usually allow?

**Q2.** Three attempts, each up to 2 seconds, with 0.5s then 1s backoff. What can total illustrative elapsed time reach?

**Q3.** Why should elapsed time be measured via `System.nanoTime()` when computing deadlines inside a process?

**Q4.** A `GET` returns `503` twice and `200` on the third call. Should the client send a fourth attempt if `maxAttempts=5`?

**Q5.** `GET` receives `429` with `Retry-After: 30` while only 5 seconds of deadline remain. What is the right handling?

**Q6.** How do backoff without jitter and backoff with jitter differ when thousands of clients fail together?

**Q7.** Why is a service-wide retry budget helpful even when each request has `maxAttempts=3`?

**Q8.** A `POST /payments` hits a read timeout without an idempotency key. If three attempts remain, may the client resend immediately?

**Q9.** Server returns `202 Accepted` with `Location` to job status. Should you retry `POST` because final output isn't ready?

**Q10.** A `PUT` with `If-Match` receives `412`. Why is stopping verbatim retries usually right instead of resending?

**Q11.** If the caller cancels after the request reaches the server, can you assume the server rolled back?

**Q12.** Does a connect timeout always prove the entire logical operation never sent a request?

**Q13.** Why should retries not be enabled simultaneously on SDK, gateway, and service without coordination?

**Q14.** When can an idempotent request still fail to retry due to technical body constraints?

**Q15.** How do curl's `--max-time` and `--retry-max-time` differ conceptually? Why is neither guaranteed to act as a hard wall-clock workflow deadline?

**Q16.** List six stop reasons that belong in retry policy logs.

### Suggested Answers

1. `maxAttempts=3` includes the initial send plus up to two retries; `maxRetries=3` usually adds three retries, up to four total sends.
2. Around 7.5 seconds for the listed components, excluding any extra overhead.
3. Monotonic elapsed time is immune to OS wall-clock adjustments; use only within the same process.
4. No. Stop upon success; attempt counts are a ceiling, not a target to exhaust.
5. Never retry ahead of the wait duration; stop per deadline and surface error/handoff appropriately.
6. Jitter spreads retry timestamps, reducing synchronized spikes at 200/400/800 ms marks.
7. It prevents swarms of failing requests from multiplying load during dependency outages, beyond per-operation caps.
8. No. Timeout does not say payment didn't commit; outcome is uncertain and needs reconciliation or server-supported idempotency.
9. No. Monitor the job via `Location`/status per contract.
10. The precondition no longer matches; re-read state and reconcile rather than spamming the stale request.
11. No. Client-side cancellation does not roll back the server automatically.
12. No. An earlier attempt or silent SDK/proxy retry may have occurred; inspect the entire logical operation.
13. Layers multiply downstream calls, causing retry storms; shared budgets, deadlines, and ownership are required.
14. When the body comes from a read-once stream or data/signatures cannot be identically reconstructed.
15. `--max-time` bounds one transfer per curl semantics; `--retry-max-time` bounds the retry decision window. Verify your curl version and enforce externally if a hard deadline is needed.
16. Examples: `SUCCESS`, `TERMINAL`, `ATTEMPTS_EXHAUSTED`, `DEADLINE`, `CANCELLED`, `UNSAFE_RETRY`, `BUDGET_EXHAUSTED`.

## Remember

- **Attempts include the initial send; retries are additional sends.** Read exact `maxAttempts` and `maxRetries` meanings in your SDK.
- **Per-attempt timeout differs from overall deadline.** Total duration spans attempts, backoff, and related steps; initialize one deadline per logical operation.
- **Backoff + jitter mitigate retry storms**, yet max attempts, retry budgets, deadlines, and cancellation remain mandatory.
- **`Retry-After` supplies a wait hint** as seconds or HTTP-date; when wait exceeds deadline, stop instead of ignoring the hint.
- **Stop early on success**, on terminal errors requiring request fixes, when repeating is unsafe, or when the body is non-replayable.
- **`503`/`504`/timeouts do not automatically authorize retrying `POST`.** Post-commit timeouts yield unknown outcomes requiring server-supported keys or reconciliation.
- **Circuit breakers and rate/concurrency limits** protect systems when many requests fail concurrently; coordinate retries across layers.
- **Stopping retries does not mean the business operation failed.** For writes with uncertain outcomes, preserve operation references and switch to lookup/reconciliation.

Whenever designing retries, answer all four questions: **"May this operation be repeated? How many sends remain? How much real time remains? Which condition forces an immediate stop?"**. A sound policy knows not only **when to retry**, but also **when to stop safely**.
