# Increasing Wait Time (Backoff) and Adding Randomness (Jitter)

## Lesson Objectives

After this lesson, you can:

1. Explain why **immediate retries** can push an overloaded HTTP service further into overload.
2. Distinguish **fixed delay**, **linear backoff**, **exponential backoff**, **capped exponential backoff**, and **jitter** variants.
3. Calculate wait times per retry under a policy with `baseDelay`, `maxDelay`, attempt count, and random generator.
4. Understand why **backoff reduces a single client's request rate**, while **jitter spreads out retry times across many clients**.
5. Combine backoff/jitter with delay-seconds or HTTP-date `Retry-After`, especially after `429 Too Many Requests` and `503 Service Unavailable`.
6. Enforce **overall deadlines**, attempt limits, and retry budgets; never sleep or resend once the caller cancels.
7. Identify when **not to retry** despite a good wait algorithm: persistent input errors, misconfigurations, non-deduplicated `POST`, non-replayable bodies, or uncertain processing outcomes.
8. Build a Java `HttpClient` example, practice with `curl`, and unit-test retry schedules using controllable clocks and random generators.

This lesson belongs to the **Retries and Idempotency** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module explains the request–response lifecycle across URLs, methods, status codes, headers, bodies, protocol versions, and connections, enabling semantically accurate analysis of caching, redirects, content negotiation, and transport failures. Here, the focus is on **the spacing between retry attempts**, not merely "whether to retry."

> **Principle:** **Backoff** gives the system time to recover; **jitter** stops many clients from returning at the same instant. Neither **turns a non-idempotent operation safe**, nor **replaces deadlines, attempt limits, or `Retry-After`**.

---

## 1. Problem: Many Clients Hit `503` Simultaneously

Imagine a lesson-reading API serving 10,000 clients:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

During server overload, many requests receive:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"title":"Service Unavailable","status":503}
```

If every client retries immediately, the API receives a massive extra wave of traffic before recovering. Failures continue, clients keep retrying, forming a loop:

```text
Server overloaded
    -> many HTTP 503s
    -> clients retry immediately
    -> server gets extra load
    -> more HTTP 503s
    -> clients retry again
```

This is a form of **retry storm** or **positive feedback** in distributed failures.

### Even "Polite" Clients Can Cause Concentrated Load Spikes

Suppose all clients use a fixed wait schedule:

```text
503 -> wait exactly 1 second -> retry
```

Their retry schedules can remain synchronized because they started from the same outage wave. The server gets one burst at second 1, another at second 2, and so on. Fixed backoff solves **continuous zero-delay retrying**, yet fails to solve **simultaneous timing**.

**That is why jitter is paired with backoff.**

## 2. What Is Backoff? What Is Jitter?

**Backoff** is a policy of **delaying** before performing a retry. Wait intervals may be fixed, linearly increasing, or exponentially increasing.

**Jitter** is a random component added to or used to sample a delay within a range so clients avoid using identical rigid retry schedules.

| Component | Primary goal | Example |
| --- | --- | --- |
| No backoff | Retry immediately | 0 ms between attempts |
| Fixed delay | Throttle a single client's retry pace | Wait 500 ms each time |
| Exponential backoff | Wait longer on consecutive failures | 200 → 400 → 800 → 1600 ms |
| Capped exponential | Prevent delays from growing without bound | Grows up to 5000 ms cap |
| Full jitter | Spread delays across the whole range | Random from 0 to cap |
| Equal jitter | Keep a minimum wait, randomize the rest | From cap/2 to cap |
| Decorrelated jitter | Delay depends on prior delay and randomness | Sampled within adaptive bounds |

Backoff and jitter answer **"how long to wait before an already-permitted retry?"**. They do not fully answer **"is this request allowed to be retried?"**. That second question depends on HTTP method semantics, status, network error type, and API contract.

### An Everyday Analogy

If a shop is overcrowded:

- **No backoff:** anyone turned away walks right back in.
- **Backoff without jitter:** everyone sets alarms for exactly 10:00, 10:05, 10:10 and crowds the door together again.
- **Backoff with jitter:** each person returns at a different time within an allowed window, reducing queues forming all at once.

The analogy clarifies the core idea, though real algorithms also factor in `Retry-After` and each client's time budget.

## 3. Clarify Retry Indexing Before Computing Delays

A common source of bugs is an **off-by-one index error**.

In this lesson we adopt the convention:

```text
Attempt 1: initial send, no prior delay.
Retry 1:   attempt 2, first delay.
Retry 2:   attempt 3, second delay.
Retry 3:   attempt 4, third delay.
```

Let:

- `r = 1`: first retry.
- `r = 2`: second retry.
- `r = 3`: third retry.
- `B`: base delay.
- `C`: policy maximum delay.

For exponential formulas, we use:

```text
cap(r) = min(C, B * 2^(r - 1))
```

Thus the first retry has cap `B`, not `2B`.

If a library uses zero-based indexing, it may write:

```text
cap(k) = min(C, B * 2^k), where k = r - 1
```

Both expressions are equivalent **given consistent indexing**. Never copy formulas without checking how your library numbers attempts and retries.

## 4. Fixed Delay: Simple Yet Easily Synchronized

Example:

```text
delay(r) = 500 ms, for all r
```

Execution timeline when the server errors near-instantly:

```text
t = 0 ms:    attempt 1
t = 500 ms:  attempt 2
t = 1000 ms: attempt 3
t = 1500 ms: attempt 4
```

### Pros

- Easy to compute, test, and explain.
- Fits errors expected to resolve quickly under light load.
- Can work well for internal services with already-bounded concurrency.

### Cons

- Many clients with matching schedules tend to **retry in sync**.
- While the server remains unhealthy, retry frequency **does not drop** with consecutive failures.
- Still requires `maxAttempts` and deadlines; fixed delay alone does not stop infinite retries.

**Fixed delay is not wrong in every scenario**, yet for wide-scale outages on public APIs, consider exponential backoff and jitter.

## 5. Linear Backoff: Growing Wait Intervals Steadily

An illustrative linear policy:

```text
delay(r) = min(C, B * r)
```

With `B=200 ms`, `C=2000 ms`:

| Retry # | Linear delay |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 600 ms |
| 4 | 800 ms |
| 5 | 1000 ms |
| 6 | 1200 ms |

Linear backoff reduces retry frequency gradually, though slower than exponential backoff as consecutive failures mount.

### When to Consider It?

- Systems with low retry volumes and predictable recovery behavior.
- APIs wanting moderate wait growth.
- Tasks permitted many attempts where exponential caps would grow too aggressively.

Whether choosing linear or exponential, if **all clients share the exact numbers and start simultaneously**, synchronization risks persist. Jitter addresses that.

## 6. Exponential Backoff: Delay Cap Grows Exponentially

Formula without jitter:

```text
delay(r) = min(C, B * 2^(r - 1))
```

Choosing `B = 200 ms`, `C = 3200 ms`:

| Retry # `r` | Delay without jitter |
| --- | ---: |
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1600 ms |
| 5 | 3200 ms |
| 6 | 3200 ms |
| 7 | 3200 ms |

### Why Grow Exponentially?

When a server fails repeatedly, waiting longer between tries helps:

- Cut futile retry load while an outage is unresolved.
- Give autoscaling, failover, or restarts time to complete.
- Conserve connections, CPU, threads, and downstream quotas.
- Reduce "probe" traffic during prolonged failures.

**Do not treat exponential backoff as a precise forecast of server recovery time.** It is a load/risk-distribution policy assuming errors may be temporary.

### Why Must There Be a Cap?

Without `C`, delays grow rapidly:

```text
B = 200 ms

retry 1:     0.2 seconds
retry 5:     3.2 seconds
retry 10:  102.4 seconds
retry 15: 3276.8 seconds
```

For interactive requests, huge delays make no sense. A cap bounds individual waits; **overall deadline** decides whether to keep waiting at all.

### Avoiding Integer Overflow

In Java or fixed-width integer languages, `B * 2^(r-1)` can overflow when `r` is large. Implementations should:

- Bound `r` via max attempts.
- Multiply with overflow checks or use saturating arithmetic.
- Cap at `C` **before** multiplication exceeds numeric range.

Never let integer overflow yield negative delays and trigger immediate retries.

## 7. Jitter Solves the "Thundering Herd" Phenomenon

Suppose 1,000 clients receive `503` at 12:00:00.

If they use exponential backoff **without jitter**, schedules align closely:

```text
Client A: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
Client B: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
Client C: 12:00:00.200 -> 12:00:00.600 -> 12:00:01.400
...
```

Those numbers idealize fast responses and synchronized starts. Real systems also see network latency variance, yet you should never rely on network noise to prevent synchronization.

Adding jitter gives each client a distinct delay:

```text
First retry, cap 200 ms:
Client A picks  23 ms
Client B picks 176 ms
Client C picks  91 ms

Second retry, cap 400 ms:
Client A picks 301 ms
Client B picks  45 ms
Client C picks 388 ms
```

These are **illustrative** values, not measurements or an actual RNG sequence.

### Visual Flow

```mermaid
flowchart LR
    A[1000 clients hit 503 together] --> B{Policy}
    B --> C[Exponential without jitter]
    B --> D[Exponential with jitter]
    C --> E[Many clients retry near the same instant]
    D --> F[Clients spread retries across an interval]
    E --> G[New load spikes can emerge]
    F --> H[Reduces probability of synchronized spikes]
```

Jitter **does not guarantee** two clients never retry at the same instant; it reduces systematic clustering given sufficient spread and proper random sampling.

## 8. Full Jitter: Sampling Randomly Across the Entire Range

With full jitter:

```text
cap(r)   = min(C, B * 2^(r - 1))
delay(r) ~ Uniform(0, cap(r))
```

`Uniform(a, b)` denotes sampling uniformly across `[a, b]` per the implementation's discrete or continuous convention.

Example:

| Retry # | Cap | Full jitter range |
| --- | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1600 ms | 0–1600 ms |
| 5 | 3200 ms | 0–3200 ms |

### Pros

- Spreads retry attempts widely across the delay cap.
- Simple to implement and simulate.
- Lowers expected wait compared to always waiting the full cap, while still giving a fraction of clients longer pauses.

### Trade-off

Full jitter can pick values **near 0**, or even 0 under integer sampling. For clients or APIs highly sensitive to instant bursts, a policy can enforce a **minimum delay** or consider equal jitter.

If the API returns `Retry-After`, never let a random 0 shorten the server's recommended minimum wait.

### Expected Value

Under continuous uniform distribution from 0 to cap:

```text
E[delay] = cap / 2
```

This is a statistical note on **a single draw**. It does not promise every client waits `cap/2`, nor does it say anything about actual server recovery rates.

## 9. Equal Jitter: Retaining a Minimum Wait Portion

A common variant:

```text
cap(r)   = min(C, B * 2^(r - 1))
delay(r) = cap(r)/2 + Uniform(0, cap(r)/2)
```

Thus delay lies in:

```text
[cap(r)/2, cap(r)]
```

Example:

| Retry # | Cap | Equal jitter range |
| --- | ---: | --- |
| 1 | 200 ms | 100–200 ms |
| 2 | 400 ms | 200–400 ms |
| 3 | 800 ms | 400–800 ms |
| 4 | 1600 ms | 800–1600 ms |

### Why Use Equal Jitter?

- Avoids drawing near-zero delays too frequently.
- Preserves a minimum backoff floor when the backend truly needs breathing room.
- Still disperses requests across the upper half of the range.

### Trade-offs

- Narrower jitter window than full jitter, meaning less spread.
- Higher average latency: in the ideal continuous case, `E[delay]=3*cap/4`.

No single variant is optimal for all loads, recovery speeds, and latency budgets. Choose based on **operational goals, product constraints, and load-test results**.

## 10. Decorrelated Jitter: New Delay Depends on Previous Delay

Another design samples randomly relative to the preceding delay:

```text
prev = B
delayNext = min(C, Uniform(B, 3 * prev))
prev = delayNext
```

This is an **illustrative variant** commonly called *decorrelated jitter*. Define exact min/cap clamping and sampling bounds cleanly in real code.

Example with `B=200 ms`, `C=3000 ms`:

```text
Initial prev = 200 ms

Retry 1: sample from [200, 600]  -> e.g., 410 ms
Retry 2: sample from [200, 1230] -> e.g., 900 ms
Retry 3: sample from [200, 2700] -> e.g., 730 ms
Retry 4: sample from [200, 2190] -> e.g., 1750 ms
```

The new value **need not increase monotonically**. That differs from exponential schedules with a per-retry fixed cap.

### When to Consider It?

- A client retries many times and wants broader dispersion than fixed schedules.
- The system explicitly adopts prior-delay-dependent pacing.
- Sufficient load/latency data exists to evaluate behavior.

### Limitations to Note

- Depending on `prev` complicates testing/configuration.
- Poorly chosen `B` and `C` can cause retries too soon or too late.
- Guard `3*prev` against overflow.
- Use only inside a policy with **max attempts**, deadlines, and repetition safety checks.

**Full jitter, equal jitter, and decorrelated jitter are design choices**, not three HTTP-mandated semantics.

## 11. Comparing the Algorithms on One Example

Suppose `B=200 ms`, `C=1600 ms`, up to 4 retries. The table uses **hypothetical values** for comparison; actual jitter draws vary every run.

| Retry | Fixed 200 ms | Exponential without jitter | Full jitter — example | Equal jitter — example |
| --- | ---: | ---: | ---: | ---: |
| 1 | 200 | 200 | 35 | 150 |
| 2 | 200 | 400 | 287 | 330 |
| 3 | 200 | 800 | 120 | 530 |
| 4 | 200 | 1600 | 1430 | 1120 |

Units are **milliseconds**.

Observations:

- Fixed delay **does not grow**.
- Exponential **raises the wait cap** yet clients may stay synchronized.
- Full jitter can give retry 3 a **shorter** wait than retry 2 even though retry 3's cap is higher: no contradiction.
- Equal jitter never drops below half of each attempt's cap.
- None of the algorithms predicts the exact moment the server recovers.

### Do Not Judge Jitter from One Sample Sequence

To evaluate real load behavior, simulate or test with many clients, seeds, outage timings, and varying network latencies. One neat random sequence proves nothing in general.

## 12. Choose Backoff and Jitter Parameters Based on Requirements

Common parameters:

| Parameter | Meaning | Question when choosing? |
| --- | --- | --- |
| `baseDelay` | Initial retry base delay/cap | How much minimum breathing room does the server need? |
| `maxDelay` | Single-wait cap | Is waiting any longer still useful? |
| `maxAttempts` | Total sends including initial | How many failures before giving up? |
| `overallDeadline` | Total time budget | How long can the user/caller wait? |
| `perAttemptTimeout` | Single attempt cap | How long does a normal request take? |
| `jitterVariant` | Full/equal/decorrelated | Maximize spread or retain a minimum delay? |
| `Retry-After policy` | How server hints combine | Are minimum waits honored? |
| `retryBudget` | Service-level retry cap | Does it prevent system-wide retry storms? |
| `maxConcurrentRetries` | Concurrent retry cap | Can retries exhaust the connection pool? |
| `cancellation` | Caller stop signal | Can timers and new attempts abort promptly? |

### Illustrative Configuration for Read `GET`

```yaml
maxAttempts: 4
overallDeadline: 8s
perAttemptTimeout: 2s
backoff:
  algorithm: capped-exponential-full-jitter
  baseDelay: 200ms
  maxDelay: 2s
retryableStatuses: [408, 429, 502, 503, 504]
respectRetryAfter: true
retryOnUnsafeMethods: false
```

This is a **conceptual configuration example**, not a specific library's schema or standard HTTP numbers.

### Why Not One Configuration for Every Endpoint?

- Catalog read `GET`s need fast feedback; bounded retries help.
- Payment creation `POST`s require deduplication guarantees before retrying.
- Internal batch jobs may carry longer deadlines than interactive requests.
- Large uploads incur high body costs and may be non-replayable.
- `429` from metered APIs must respect per-tenant quotas.
- Job-status endpoints may use a **polling interval** distinct from transport retry backoff.

A sound policy fits **business goals and failure costs**, not simply "bigger delays are better."

## 13. `Retry-After` Differs from Client-Computed Delays

HTTP allows servers to return `Retry-After` indicating how long the client should wait before the next request under that condition. It commonly appears during service overload (`503`) or rate limiting (`429`).

### Delay-Seconds Format

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 5` means **five seconds**, not milliseconds.

### HTTP-Date Format

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

The value is an **instant**; the client calculates remaining time relative to response handling, factoring in clock skew.

### How to Combine with Jitter?

Suppose:

```text
exponential cap = 800 ms
sampled jitter = 350 ms
Retry-After = 5000 ms
```

Never pick `350 ms` and retry ahead of the server's 4- or 5-second request merely because jitter drew small. A conservative policy:

```text
wait = max(jitterDelay, retryAfterDelay)
     = max(350 ms, 5000 ms)
     = 5000 ms
```

To spread clients further after the server's milestone, the client can add a **non-negative random offset after the minimum**, provided deadline remains. Not every API requires this extra offset.

### `Retry-After` Can Also Appear in Redirects

`Retry-After` appears in some 3xx responses to guide delay before following the redirect. **That is not a rule to retry the original request at the same URL.** Redirects follow status-specific rules for `Location`, method, and body.

## 14. Using `Retry-After` Safely: Parsing and Precedence

When parsing this header:

1. **Delay-seconds** is a non-negative integer. `Retry-After: 2` means 2 seconds.
2. Date format parses as **HTTP-date**; a client can support standard RFC 1123 format and evaluate supporting legacy HTTP-date variants allowed by the standard if full compatibility is required.
3. Huge numeric strings can overflow when converted to milliseconds; never let overflow turn waits negative.
4. Dates in the past yield `0` wait from the header, yet local **backoff/jitter** should still apply for transient failures.
5. Malformed headers need an explicit fallback; never crash the client or retry immediately without bounds.
6. If a valid header requests waiting beyond the deadline, **stop new attempts** or hand off workflows; never shorten waits just to "spend retries."
7. `Retry-After` does not decide method eligibility: payment `POST`s still require idempotency.

### Deadline Conflict Example

```text
Total operation deadline: 8 seconds
Elapsed: 6 seconds
Remaining: 2 seconds

Server returns Retry-After: 10
=> Insufficient budget to wait at least 10 seconds.
=> Stop sending further requests for this operation.
```

**Having `maxAttempts` remaining does not justify forcing all attempts.**

## 15. Distinguishing Retries from Rate Limits, Polling, and Queues

Mechanisms may share waiting behaviors while serving **different goals**.

| Mechanism | Behavior | How delay is used |
| --- | --- | --- |
| **HTTP retry** | Resends a request on transient error/controlled unknown outcome | Backoff+jitter when repeating is safe |
| **Rate-limit handling** | Stays within API speed quotas | Honors `429`/`Retry-After`/quota policies |
| **Polling** | Checks status of an accepted job, e.g., after `202 Accepted` | Separate poll interval/backoff; no second job |
| **Queue redelivery** | Worker re-receives an unacked message | Broker retry schedule/backoff and consumer idempotency |
| **Circuit breaker** | Blocks calls during prolonged dependency outages | Do not retry across an open breaker |
| **Redirect** | Follows `Location` to a different target | Redirection rules; not just resending to same endpoint |

### `202 Accepted` Is Not an Error

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
Content-Type: application/json

{"jobId":"99","state":"PENDING"}
```

The client **should not retry `POST /jobs`** just because the job isn't done. It can poll `GET /jobs/99` per contract. Polling also needs cadence limits and deadlines, yet its goal is **progress tracking**, not recovering a failed job submission.

### Never Use Fixed Sleep as a "Catch-All Error Handler"

An SDK doing only:

```text
onAnyError:
    sleep(1 second)
    retry()
```

will retry bad tokens, invalid TLS certificates, and `400 Bad Request`. A good delay algorithm **cannot fix semantically wrong retry decisions**.

## 16. Which Errors Are Retry Candidates Before Applying Backoff?

A policy must **classify the error** before computing delays.

| Signal | Recoverable after waiting? | Notes |
| --- | --- | --- |
| `408 Request Timeout` | Possibly | Consider how far request sent and repetition safety |
| `429 Too Many Requests` | Possibly after slowing down | Prioritize `Retry-After` if present |
| `500 Internal Server Error` | Maybe or maybe not | Retry only with proof of transience, especially for writes |
| `502 Bad Gateway` | Possibly | Upstream may have caused side effects |
| `503 Service Unavailable` | Often yes | Backoff, `Retry-After`, attempt limits |
| `504 Gateway Timeout` | Possibly | Does not prove upstream did not commit |
| Transient connect timeout | Possibly | Check host, proxy, prior attempts |
| Read timeout after `GET` | Often yes | GET is safe/idempotent if endpoint obeys HTTP |
| Read timeout after `POST /payments` | Uncertain outcome | Never retry blindly even with backoff |
| `400`/`415`/`422` | Usually no | Fix data/syntax/media type |
| `401`/`403` | Does not heal by waiting | Handle credentials/permissions per contract |
| `404` | Usually no | Documented eventual-consistency/polling exceptions |
| `409`/`412` | Do not retry verbatim | Reconcile conflict/precondition |
| Invalid TLS certificate | No | Fix trust/hostname; never disable TLS checks |

**`503` indicates temporary service unavailability, not a license to retry every `POST`.** A service may have committed before the gateway produced `502`/`504`.

## 17. Idempotency Determines Whether Backoff Is Allowed on Writes

HTTP defines `GET`, `HEAD`, `PUT`, and `DELETE` as having idempotent semantics, whereas `POST` and `PATCH` carry no default guarantee.

| Method | Safe? | Idempotent per HTTP? | Retry assessment |
| --- | --- | --- | --- |
| `GET`, `HEAD` | Yes | Yes | Usually retryable on transient errors within budget |
| `OPTIONS`, `TRACE` | Semantically yes | Yes | `TRACE` is commonly disabled for security |
| `PUT` | No | Yes | Resend same target state; check preconditions and side effects |
| `DELETE` | No | Yes | Final effect unchanged; retry status may be `404` |
| `POST` | No | Not by default | Needs business deduplication or proof not applied |
| `PATCH` | No | Not by default | Depends on specific patch and contract |

### Fallacy: Backoff Makes `POST` Safe

Suppose:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"amount":100000,"currency":"VND"}
```

The server debited funds, yet the response was lost; the client waits 2 seconds and resends.

**Waiting 2 seconds does not prevent a second payment.** No matter how good the jitter, it cannot deduplicate business effects. A **server-supported idempotency key**, transaction reference, or reconciliation mechanism is mandatory.

### Preserve the Same Key Across All Attempts of One Intent

When the API provides a contract:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-op-42

{"sku":"BOOK-42","quantity":1}
```

After a timeout, if retrying is permitted:

- Keep the **same key**.
- Keep the **same payload or equivalent per fingerprint**.
- Keep the exact scope/account/endpoint.
- Respect the server's key TTL.
- Confirm the body remains replayable.
- Use backoff+jitter without exceeding the deadline.

Generating a new key per retry causes the server to see **separate new operations**.

## 18. Backoff Does Not Replace Body Replayability

A large file `PUT` upload may be method-idempotent while reading its body from a **one-shot stream**.

```text
PUT /files/42
Attempt 1 read 70% of stream before connection dropped.
Client waits 400 ms exponential backoff.
Attempt 2 lacks the full data to send.
```

Here, a perfect delay algorithm still fails to send a valid request.

Before retrying:

1. Can the data source be reopened from byte zero?
2. Are checksums/lengths verified to match the previous attempt?
3. Do protocol signatures/timestamps need regeneration?
4. Does the API document an upload ID, chunk number, or resume protocol?
5. Are `If-Match`, `Idempotency-Key`, and business fields still valid?

**If the request cannot be faithfully replayed**, stop retrying; restore the source or follow the resume/reconciliation protocol per contract.

## 19. Overall Deadline Always Overrides Backoff

Suppose:

```text
maxAttempts = 4
overallDeadline = 8 seconds
perAttemptTimeout = 2 seconds
baseDelay = 200 ms
maxDelay = 2 seconds
```

Illustrative sequence:

```text
t=0.00  Attempt 1 starts
t=2.00  Attempt 1 times out
        full jitter selects 0.18 s delay
t=2.18  Attempt 2 starts
t=3.20  Receives 503, Retry-After: 5
t=8.20  Earliest server-requested retry time
t=8.00  Overall deadline expires
```

**Do not start attempt 3**, even though config permits up to 4 attempts.

### Overall Deadline Differs from Per-Attempt Timeout

- **Per-attempt timeout**: caps a single individual request.
- **Overall deadline**: caps the entire logical operation, including **all attempts + backoff + related work**.
- **Retry budget**: caps retry load at the client/service level.
- **Idempotency TTL**: how long the server retains dedup records, **not** how long clients may retry.

Set **one deadline** at operation start and track elapsed time via a monotonic clock like `System.nanoTime()` in Java. Never reset the deadline on retries.

### Check Before Waiting

```text
remaining = totalDeadline - elapsed
wait = max(retryAfter, jitteredBackoff)

if wait >= remaining:
    STOP

if remaining - wait < minimumUsefulAttemptTime:
    STOP

waitCancellably(wait)
retry with perAttemptTimeout <= remainingAfterWait
```

Having attempts left does not force using them. A `Retry-After` exceeding the deadline must never be "fixed" by **retrying sooner than the server advised**.

## 20. Cancellation: Backoff Waits Must Be Cancellable

Suppose the user closes the page or the caller's deadline expires while the client is sleeping 5 seconds.

A sound policy:

- Cancel the backoff timer as promptly as feasible.
- Do not launch the next HTTP attempt.
- If a request is active, propagate cancellation via the client/framework mechanism.
- Never claim cancellation rolled back the server.
- For side-effecting operations, keep the operation reference to query status.

### Timeline Example

```text
t=0.0  GET attempt 1
t=0.4  Server returns 503
t=0.4  Client picks 2.0-second backoff
t=1.0  Caller cancels
t=1.0  Client stops waiting
t=2.4  GET attempt 2 is never sent
```

`Thread.sleep(2000)` in simple apps can be interrupted; yet in async systems, use schedulers/timers with **cancellation tokens** or cancellable tasks. Avoid blocking threads via sleep inside event loops or across thousands of concurrent HTTP threads.

## 21. Retry Budgets and Circuit Breakers Complement Jitter

Backoff/jitter address **when** retries happen; they do not fully solve **total retry volume** system-wide.

### Retry Budget

Illustrative example:

```text
Within a window:
    1000 initial requests
    At most 100 retry attempts permitted
```

10% is an example configuration, not a universal standard.

Once the budget runs out, even a request on its first retry must **stop retrying** so the backend keeps capacity for initial requests and recovery.

### Circuit Breaker

When a dependency fails persistently, a circuit breaker can transition:

```text
CLOSED -> OPEN -> HALF_OPEN -> CLOSED
```

- **CLOSED**: permits normal calls.
- **OPEN**: temporarily blocks calls to the failing dependency.
- **HALF_OPEN**: permits a small probe volume.

Never use jitter to route around an **OPEN** breaker.

### Avoiding Multi-Layer Retry Amplification

If client, gateway, and service each retry up to 3 attempts, one logical operation can trigger up to:

```text
3 * 3 * 3 = 27 calls at the deepest dependency
```

when every layer uses all attempts. Assign one layer as retry owner, propagate deadlines, and use shared budgets/coordination.

## 22. Decision Workflow: Compute Delays Only After Retry Is Permitted

A decision flow:

```mermaid
flowchart TD
    A[Receive HTTP status or transport error] --> B{Reached final contract outcome?}
    B -- Yes --> C[Stop succeeded]
    B -- No --> D{Error recoverable?}
    D -- No --> E[Stop, fix request/config]
    D -- Yes --> F{Safe to repeat operation?}
    F -- No --> G[Stop blind retry, query/reconcile]
    F -- Yes --> H{Body replayable faithfully?}
    H -- No --> I[Stop, restore body/resume]
    H -- Yes --> J{Attempts, deadline, budget remaining and not cancelled?}
    J -- No --> K[Stop with explicit reason]
    J -- Yes --> L[Compute cap and jitter]
    L --> M[Read Retry-After if relevant]
    M --> N{Enough time to wait and run next attempt?}
    N -- No --> K
    N -- Yes --> O[Cancellable wait]
    O --> P[Send retry with intact request/operation]
    P --> A
```

**Do not apply this algorithm as HTTP's single official state machine.** Real policies classify errors by API, protocol version, and business requirements.

### Typical Stop Conditions

| Stop reason | Example |
| --- | --- |
| **Success** | `GET` returns `200` |
| **Accepted asynchronously** | `POST /jobs` returns `202`; switch to polling |
| **Terminal error** | `400`/`415`/`422` requiring input fix |
| **Conflict/precondition** | `409`/`412` requiring reconciliation |
| **Unsafe to repeat** | Undeduplicated payment `POST`, read timeout |
| **Non-replayable** | Unrewindable upload stream |
| **Attempts exhausted** | `maxAttempts=3` and three `503`s |
| **Deadline expired** | `Retry-After` exceeds remaining time |
| **Caller cancelled** | User closed screen/task aborted |
| **Retry budget depleted** | Dependency failing across the board |
| **Circuit breaker Open** | Must wait for recovery/probe per policy |

## 23. Full Pseudocode: Exponential Backoff + Full Jitter

```text
executeWithRetry(operation, policy):
    start = monotonicNow()
    attempts = 0

    loop:
        if operation.cancelled:
            return CANCELLED

        remaining = policy.totalDeadline - (monotonicNow() - start)
        if remaining <= 0:
            return DEADLINE_EXHAUSTED

        if attempts >= policy.maxAttempts:
            return ATTEMPTS_EXHAUSTED

        if policy.retryBudget.exhausted:
            return RETRY_BUDGET_EXHAUSTED

        attempts += 1

        responseOrError = sendOneAttempt(
            operation,
            timeout = min(policy.perAttemptTimeout, remaining)
        )

        if responseOrError.meetsSuccessContract:
            return SUCCESS(responseOrError)

        if not responseOrError.mayBeTransient:
            return TERMINAL(responseOrError)

        if not operation.safeToRepeat(responseOrError):
            return UNKNOWN_OUTCOME_OR_RECONCILE(responseOrError)

        if not operation.requestReplayable:
            return NON_REPLAYABLE(responseOrError)

        if attempts >= policy.maxAttempts:
            return ATTEMPTS_EXHAUSTED(responseOrError)

        retryNumber = attempts   # 1 after initial attempt
        cap = saturatingMin(
            policy.maxDelay,
            policy.baseDelay * 2^(retryNumber - 1)
        )
        randomDelay = uniform(0, cap)

        serverDelay = retryAfterIfApplicable(responseOrError)
        wait = max(randomDelay, serverDelayOrZero(serverDelay))

        remaining = policy.totalDeadline - (monotonicNow() - start)
        if wait + policy.minimumUsefulAttemptTime > remaining:
            return DEADLINE_OR_BACKPRESSURE(responseOrError)

        cancellableWait(wait)
        # Repeat with unchanged operation/key/payload.
```

### Implementation Note

After the first attempt, `attempts=1` so `retryNumber=1`; the formula yields a cap of `baseDelay`. Do not confuse `attempts=1` with "second retry."

### Things the Pseudocode Deliberately Does Not Automate

- Detecting proof of non-processing on HTTP/2/3 stream errors.
- Assuming every `IOException` is transient.
- Inventing idempotency keys for unsupported endpoints.
- Performing business reconciliation automatically.
- Ignoring `Retry-After` when deadlines are tight.
- Retrying read-once request bodies.

These belong in the API contract or specialized HTTP client layers.

## 24. Java: A Bounded GET Retry Implementation

The Java 11+ example below uses `HttpClient` and retries **`GET` only**, avoiding creating habits of auto-repeating side-effecting `POST`s. It illustrates:

- `maxAttempts=4`, counting the initial send.
- 8-second overall deadline via monotonic clock.
- Per-attempt timeout bounded by remaining time.
- Exponential backoff with **full jitter** and cap.
- `Retry-After` on `429`/`503`, supporting seconds and RFC 1123 HTTP-date.
- Stopping when insufficient deadline remains, attempts run out, terminal error occurs, or interrupted.
- Avoiding unclassified retries of all `IOException`s.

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

public class BackoffJitterGet {
    private static final int MAX_ATTEMPTS = 4;
    private static final long BASE_DELAY_MS = 200L;
    private static final long MAX_DELAY_MS = 2_000L;
    private static final long TOTAL_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();
    private static final long MIN_USEFUL_NS =
        Duration.ofMillis(100).toNanos();

    static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    // Call with retryNumber = 1 for first retry.
    static long exponentialCapMs(int retryNumber) {
        long cap = BASE_DELAY_MS;
        for (int i = 1; i < retryNumber; i++) {
            if (cap >= MAX_DELAY_MS) return MAX_DELAY_MS;
            cap = cap > MAX_DELAY_MS / 2
                ? MAX_DELAY_MS
                : Math.min(MAX_DELAY_MS, cap * 2);
        }
        return cap;
    }

    static long fullJitterMs(int retryNumber) {
        long cap = exponentialCapMs(retryNumber);
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    // -1: header missing or unparseable.
    // Long.MAX_VALUE: huge delay, do not retry earlier.
    static long retryAfterMs(HttpResponse<?> response) {
        String raw = response.headers()
            .firstValue("Retry-After").orElse("").trim();

        if (raw.isEmpty()) return -1L;

        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L
                );
            } catch (NumberFormatException | ArithmeticException ex) {
                return Long.MAX_VALUE;
            }
        }

        try {
            Instant date = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), date).toMillis());
        } catch (DateTimeParseException ex) {
            return -1L;
        } catch (ArithmeticException ex) {
            return Long.MAX_VALUE;
        }
    }

    static long remainingNs(long started) {
        return TOTAL_NS - (System.nanoTime() - started);
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Caller interrupted");
            }

            long remaining = remainingNs(started);
            if (remaining <= MIN_USEFUL_NS) {
                throw new IOException("Overall deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response = null;
            HttpTimeoutException timeoutFailure = null;

            try {
                response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());
            } catch (HttpTimeoutException ex) {
                // Only retry GET timeout in this example.
                timeoutFailure = ex;
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }

            if (response != null
                    && !retryableStatus(response.statusCode())) {
                // Success or terminal error: do not retry.
                return response;
            }

            if (attempt == MAX_ATTEMPTS) {
                if (response != null) return response;
                throw timeoutFailure;
            }

            // attempt=1 -> retryNumber=1, first cap 200ms.
            long delayMs = fullJitterMs(attempt);

            if (response != null) {
                int status = response.statusCode();
                if (status == 429 || status == 503) {
                    long serverWaitMs = retryAfterMs(response);
                    if (serverWaitMs >= 0) {
                        delayMs = Math.max(delayMs, serverWaitMs);
                    }
                }
            }

            long timeLeftNs = remainingNs(started);
            if (timeLeftNs <= MIN_USEFUL_NS) {
                if (response != null) return response;
                throw new IOException("No time left for retry",
                    timeoutFailure);
            }

            long allowableWaitNs = timeLeftNs - MIN_USEFUL_NS;

            // Compare safely to avoid overflow on huge delays.
            if (delayMs > allowableWaitNs / 1_000_000L) {
                if (response != null) return response;
                throw new IOException("Retry wait exceeds deadline",
                    timeoutFailure);
            }

            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
        }

        throw new IOException("Unexpected retry state");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        URI uri = URI.create(
            "http://localhost:8080/lessons/42"
        );

        HttpResponse<String> result = get(client, uri);
        System.out.println("HTTP status: " + result.statusCode());
        System.out.println("Response: " + result.body());
    }
}
```

### Reading the Program

1. `MAX_ATTEMPTS` bounds **initial send and retries**, not merely failure counts.
2. `started` is initialized once, never reset per attempt.
3. `HttpRequest.timeout` is capped at `remaining`.
4. After `429`/`503`, the code picks `max(jitterDelay, Retry-After)` when the header is valid.
5. If waiting leaves insufficient time for a useful attempt, the code **stops retrying**.
6. `IOException` other than `HttpTimeoutException` propagates without auto-retry because it may reflect TLS/config errors.
7. `InterruptedException` is handled so callers can cancel.

### Limitations to Understand Before Production Use

- **This is an educational example**, not an SDK battle-tested across all servers and Java versions.
- Only retries GET; other methods require analyzing idempotency, replayability, and contracts.
- The `Retry-After` parser handles **delay-seconds** and RFC 1123 dates; full HTTP-date compatibility may require legacy formats if needed.
- `Instant.now()` uses wall clock for HTTP-dates; `System.nanoTime()` uses monotonic clock for deadlines—two clocks for two roles.
- `Thread.sleep` is **blocking**; high-concurrency async apps should use cancellable schedulers/timers.
- `HttpRequest.timeout` and synchronous calls follow library semantics; never treat them as hard real-time guarantees across DNS/proxies/large bodies.
- If a server returns `503` with a severe error schema marked non-retryable by the API, endpoint policy overrides a simple status classifier.
- Omits service-wide retry budgets, circuit breakers, telemetry, silent proxy retries, schema-validated response parsing, and token refresh.
- On deadline expiry, the example may return the last error status or throw depending on where it stops; real apps should record explicit **stop reasons** and surface errors consistently.

**Code goal:** illustrate combining **safe retry + capped exponential backoff + full jitter + server backpressure + deadline**, not copy-pasting verbatim into payment systems.

## 25. Java: Separating Randomness and Clock for Testability

Randomness makes assertions like "delay must equal 137 ms" flaky when using a real RNG.

A better design separates **delay calculation** from **sleeping** and the **HTTP client**.

```java
import java.util.random.RandomGenerator;

// Java 17+ for RandomGenerator.
// For Java 11, use a custom interface or Random.
public class JitterCalculator {
    static long fullJitter(long capMs, RandomGenerator rng) {
        if (capMs < 0 || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid cap");
        }
        return rng.nextLong(capMs + 1);
    }

    static long equalJitter(long capMs, RandomGenerator rng) {
        if (capMs < 0 || capMs == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid cap");
        }
        long lower = capMs / 2;
        return lower + rng.nextLong(capMs - lower + 1);
    }

    public static void main(String[] args) {
        RandomGenerator rng = new java.util.Random(42L);
        System.out.println(fullJitter(200, rng));
        System.out.println(equalJitter(400, rng));
    }
}
```

### Benefits of Dependency Injection

- Tests can inject seeded or stubbed RNGs returning boundary values.
- Easily assert `delay >= 0` and `delay <= cap`.
- Tests do not waste seconds sleeping in real time.
- Distributions can be sampled across many iterations **independently of network logic**.
- Fake monotonic clocks can simulate deadlines cleanly in tests.

**Never hardcode one identical fixed seed across all production clients just for "reproducibility"**; if all clients draw the same random sequence, jitter loses its anti-synchronization effect. Fixed seeds belong in tests, not fleet-wide defaults.

## 26. `curl`: Practicing Bounded Retry Delays

The examples below target a **hypothetical test API** at `http://localhost:8080`. They do not guarantee the endpoint exists or emits the exact statuses shown.

### 26.1. Permitting GET Retries

```bash
curl -i \
  --retry 3 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry 3` allows up to **three retries beyond the initial send** for errors curl considers retryable, depending on version and flags. Curl handles inter-retry delays; check your installed version's docs for exact behavior.

### 26.2. Setting a Fixed Delay

```bash
curl -i \
  --retry 3 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry-delay 1` sets an illustrative **1-second** fixed delay instead of default exponential waiting. It does **not** enable full jitter.

### 26.3. Bounding the Retry Window

```bash
curl -i \
  --retry 3 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry-max-time` limits how long retries may continue per curl semantics; it **does not necessarily abort an active transfer mid-flight** when the mark passes. `--max-time` caps a single transfer, **not a hard deadline across all retries combined**.

### 26.4. Observing Server `Retry-After`

Stand up a test endpoint returning:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

Observe with `curl -v` and server request timestamps:

- Does your curl version honor `Retry-After` as expected?
- Does another flag alter delay/backoff?
- Is a second request sent before 3 seconds elapse?
- How does the tool stop when attempt/time limits expire?

For custom jitter policies, use a configurable client/SDK rather than assuming curl defaults match your application's algorithm.

### 26.5. Do Not Use Broad Retries on Non-Idempotent Operations

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

If a timeout occurs after server commit, resending `POST` can create another order. **Never enable `--retry-all-errors` or manually retry without deduplication** on real transactions. If the API supports `Idempotency-Key`, preserve the same key and payload for **one intent**, and bound attempts/deadlines normally.

## 27. Testing Algorithms with Fake Clocks and Fake Randomness

Testing backoff/jitter should not rely solely on "run a server and wait," because such tests are:

- Slow.
- Flaky due to schedulers/networking.
- Hard to force boundary random values.
- Hard to verify deadline enforcement or `Retry-After` compliance.

Separate responsibilities:

```text
RetryPolicy
  ├── RetryClassifier: is this error retryable?
  ├── SafetyChecker: is repeating safe?
  ├── BackoffCalculator: cap by retry count
  ├── JitterSource: controlled randomness
  ├── RetryAfterParser: seconds and HTTP-date
  ├── DeadlineClock: remaining time
  ├── WaitScheduler: cancellable timer
  └── Transport: stubbed responses/exceptions
```

### Unit Test Scenarios

```text
Given:
  base = 200 ms
  max = 1600 ms
  retryNumber = 3
Then:
  cap = 800 ms

For full jitter:
  0 <= delay <= 800 ms

For equal jitter:
  400 <= delay <= 800 ms

With Retry-After = 5000 ms:
  actual wait >= 5000 ms

With remaining deadline = 3000 ms:
  STOP before sending another request
```

### Do Not Assert Statistical Distributions Too Rigidly

Drawing 10,000 uniform values in `[0, 800]` averages near 400 ms, yet a single run has random variance. Never assert the mean **equals exactly** 400 ms.

Test properties like bounds, seed reproducibility, and boundary behavior; for distribution checks, use appropriate tolerances or multi-seed simulations.

### Testing HTTP-Date `Retry-After`

Have a fake clock return a controlled instant while the server header supplies an HTTP-date **5 seconds later**. Expect the parser to compute roughly 5 seconds against the same time source, independent of CI wall clocks.

## 28. 30-Scenario Test Matrix

| Case | Scenario | Outcome to verify |
| --- | --- | --- |
| T1 | First retry, base 200 ms | Exponential cap = 200 ms |
| T2 | Second retry, base 200 ms | Cap = 400 ms |
| T3 | Fifth retry, max cap 1600 ms | Cap does not exceed 1600 ms |
| T4 | Full jitter with cap 800 ms | Delay lies in `[0, 800]` |
| T5 | Equal jitter with cap 800 ms | Delay lies in `[400, 800]` |
| T6 | Decorrelated jitter with `prev` | Delay matches configured range and cap |
| T7 | Full jitter draws 0 ms | Non-negative; honors policy minimum delay |
| T8 | Huge retry number | No integer overflow computing cap |
| T9 | Many clients receive `503` together | Jitter reduces synchronized retry waves |
| T10 | Server recovers on attempt 2 | Stops, never sends attempt 3 |
| T11 | `maxAttempts=3` and 3 failures | Never sends a fourth time |
| T12 | `maxRetries=2` | Correctly allows 2 retries + initial send |
| T13 | `429` with `Retry-After: 5` | Does not retry before 5 seconds if policy allows |
| T14 | `503` with future HTTP-date | Computes wait delay accurately |
| T15 | Missing `Retry-After` | Uses backoff+jitter fallback |
| T16 | Malformed `Retry-After` | Does not crash; controlled fallback |
| T17 | Huge `Retry-After` | No overflow and never retries early |
| T18 | `Retry-After` exceeds deadline | Stops new attempts |
| T19 | Deadline expires while sleeping | Cancels timer, never sends next request |
| T20 | Caller cancels during backoff | Aborts wait and next attempt |
| T21 | GET gets `503` then `200` | Bounded retry returns success |
| T22 | GET gets `400` | Never retries despite backoff |
| T23 | GET hits invalid TLS cert | Stops, fixes configuration |
| T24 | `POST /payments` read timeout without dedup | Never retries blindly; reconciles |
| T25 | POST with key/server dedup | Keeps same key/payload across retries |
| T26 | Non-replayable body stream | Never resends truncated data |
| T27 | `202 Accepted` from job submit | Polls job; never retries POST |
| T28 | SDK + gateway both retry | Does not multiply attempts past budget |
| T29 | Service-wide retry budget depleted | Stops even if per-request attempts remain |
| T30 | Circuit breaker Open | Does not bypass breaker to retry |

### Additional Integration Tests

Beyond delay unit tests, test:

- Spinning up 100–1,000 simulated HTTP clients hitting `503` together and measuring retry timestamp distribution.
- Varying server latency to see if retry schedules stay clustered.
- Sending per-tenant `Retry-After` values to verify clients don't mix hints.
- Having a proxy return `504` while upstream committed, confirming unsafe `POST`s do not retry.
- Checking that timers/sleeps do not exhaust connection pools.
- Using a fake clock so deadline expires right as backoff finishes.
- Recording attempt counts at client, gateway, and origin to detect amplification.

**Never run fault injection on real payment/order systems.** Use mock APIs and test data only.

## 29. Observing Backoff and Jitter Effectiveness

Useful metrics:

| Metric | Explanation |
| --- | --- |
| **First-attempt success rate** | How many requests succeed without retries |
| **Final success rate** | How many logical operations complete after retries |
| **Retries per operation** | Degree of attempt amplification |
| **Selected backoff delay** | Delay chosen by the algorithm |
| **Actual wait duration** | Real elapsed wait between attempts, affected by schedulers |
| **Observed `Retry-After`** | How server hints are applied |
| **Retry reason/status** | Which errors trigger most retries |
| **Stop reason** | `SUCCESS`, `TERMINAL`, `DEADLINE`, `ATTEMPTS_EXHAUSTED`, `CANCELLED`, `UNSAFE_RETRY` |
| **Overall latency** | Includes requests and backoff |
| **Remaining retry budget** | Prevents retry storms during dependency outages |
| **Origin request rate** | Measures true final load, not just client layer |
| **HTTP 429/503 trend** | Tracks whether backpressure eases |
| **Outcome-unknown rate** | Especially vital for write operations |

### Do Not Look Only at "Retry Succeeded"

If 90% of initial requests hit `503` yet succeed after three retries, final success looks high while:

- User latency climbs.
- Origin handles massive extra traffic.
- Initial `503` rate remains terrible.
- Retries mask an incident needing root-cause repair.

Monitor **first-attempt success**, **final success**, and **overall latency** together.

### Safe Logging Data

Log method, normalized route, attempt, trace ID, error type, delay, and stop reason. To correlate business operations, log protected operation references/idempotency keys. Avoid logging raw tokens, cookies, payment details, or sensitive request payloads.

## 30. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Retrying immediately always recovers fastest." | Can push backend further into overload |
| "Exponential backoff eliminates synchronization completely." | Schedules without jitter can still collide |
| "Jitter means adding any random number." | Requires a defined algorithm and valid bounds |
| "Full jitter forces delays to increase every time." | The cap increases; sampled random waits can drop |
| "Equal jitter equals full jitter." | Equal keeps at least half the cap |
| "Decorrelated jitter grows purely exponentially." | Delay depends on prior wait and randomness |
| "Jitter allows waiting less than `Retry-After`." | Never violate the server's minimum wait hint |
| "`Retry-After: 10` means 10 ms." | It means 10 seconds |
| "`Retry-After` is only numeric." | Can be HTTP-date |
| "Any method can retry if `Retry-After` appears." | Repetition safety still applies |
| "`503` always permits retrying any POST." | POST may have already committed business effects |
| "Same JSON suffices to dedup POST." | Requires operation identity/server contract |
| "Minting a new key per retry is good." | Can turn one intent into multiple transactions |
| "Jitter makes stream bodies replayable." | Body replayability is an independent requirement |
| "Only `maxDelay` is needed, not `maxAttempts`." | Capped delays can still loop forever |
| "Per-attempt timeout is the workflow deadline." | Total includes all attempts and backoff |
| "Remaining attempts must all be spent." | Success, terminal errors, cancellation, or deadlines stop early |
| "`429` should retry aggressively near deadline." | Honor backpressure; stop if time is short |
| "`202` means POST failed." | Request accepted for processing; usually poll job |
| "`304` is a retryable error." | Cache validation |
| "One fixed random seed across clients still spreads well." | Clients draw identical "random" schedules |
| "Jitter guarantees no two clients collide." | Only lowers collision odds; never absolute |
| "Retrying at every layer boosts reliability." | Can trigger retry amplification |
| "Stopping retries means transaction failed." | Timeout after writes leaves outcome unknown |

## 31. Self-Check Questions and Scenarios

**Q1.** Why can immediate retries after `503` prolong an outage when thousands of clients fail together?

**Q2.** Distinguish the roles of exponential backoff and jitter. Why are both needed?

**Q3.** Given `B=200 ms` and `C=1600 ms`, compute the caps for the first four retries.

**Q4.** Can full jitter with cap 800 ms pick a 100 ms delay after the prior retry picked 300 ms? Why?

**Q5.** Can equal jitter with cap 800 ms pick 150 ms?

**Q6.** How does decorrelated jitter differ from unjittered exponential backoff in determining the next delay?

**Q7.** The first retry has `B=100 ms` yet code yields 200 ms. What `r`/`k` indexing bug might be present?

**Q8.** Server returns `429` and `Retry-After: 5`; full jitter picks 200 ms. How long should you wait under a policy never retrying ahead of `Retry-After`?

**Q9.** Which clock type should compute remaining time for HTTP-date `Retry-After`, and which clock type should track deadlines in Java?

**Q10.** When `Retry-After` is 20 seconds yet only 3 seconds of deadline remain, what should the client do?

**Q11.** Why must automatic full-jitter retries not be enabled for `POST /payments` without deduplication?

**Q12.** `GET` receives `400 Bad Request`. Will backoff make the request valid?

**Q13.** Why does `maxAttempts=3` not force the client to send three requests?

**Q14.** What risks arise if SDK, gateway, and service each retry three times?

**Q15.** Request body comes from an un-reopenable `InputStream`. Why can `PUT` still fail to retry despite semantic idempotency?

**Q16.** A `POST /jobs` returned `202 Accepted`. Why should backoff retries not run on `POST` just to wait for completion?

**Q17.** What do fake RNGs and fake clocks help test better than real sleeps and real randomness?

**Q18.** Name at least five situations requiring **stopping retries** even when status/errors might recover.

**Q19.** Why should production clients not all initialize with the same fixed random seed?

**Q20.** Which metrics distinguish "retries masking backend errors" from "backend genuinely recovering"?

### Suggested Answers

1. Immediate retries add load to an unrecovered backend, causing more `503`s and a positive feedback loop.
2. Backoff widens pauses as failures persist; jitter desynchronizes schedules across clients, preventing clustered spikes.
3. Retries 1–4 have caps **200, 400, 800, 1600 ms** respectively.
4. Yes. While the cap rises, full jitter can sample any value across the new range.
5. No. Equal jitter with cap 800 ms stays within `[400, 800]`.
6. Decorrelated jitter uses the prior delay to bound the new random range; unjittered exponential depends solely on retry index, base, and cap.
7. Off-by-one indexing: used `2^r` with `r=1` instead of `2^(r-1)`.
8. At least **5 seconds**; longer if policy/deadline allow.
9. HTTP-date relies on **wall clock**; in-process deadline tracking should rely on **monotonic clock** like `System.nanoTime()`.
10. Never retry before 20 seconds just to beat the deadline; stop or hand off to another workflow.
11. Jitter does not stop a payment from executing twice after a timeout/lost response.
12. No. Request syntax/validation must be fixed.
13. Because the first attempt can succeed, errors can be terminal, or deadlines/cancellation can occur early.
14. Can multiply up to 27 calls on the deepest dependency, worsening overload and side effects.
15. Unable to faithfully recreate the body; a retry cannot guarantee the identical request.
16. `202` means accepted for processing; poll/check status per contract.
17. Boundary values, deadline/cancellation timing, distributions, and deterministic schedules much faster.
18. Examples: success, terminal errors, unsafe repetition, non-replayable body, deadline expiry, exhausted attempts, caller cancellation, depleted retry budget, Open circuit breaker.
19. Clients can draw identical "random" sequences, defeating desynchronization.
20. First-attempt success rate, retry rate/attempts per operation, HTTP 429/503 trends, origin load, and total latency.

## Remember

- **Backoff** is the pause before retrying; **exponential backoff** scales the cap with retry count, and **capped exponential** stops unbounded growth.
- **Jitter** spreads retry timing across many clients. Full jitter samples `[0, cap]`; equal jitter keeps a minimum floor; decorrelated jitter takes the prior delay as input.
- **Unjittered exponential backoff can still create synchronized spikes.** Jitter reduces clustering risk rather than guaranteeing zero collisions.
- **`Retry-After` is a server hint**, as delay-seconds or HTTP-date. Never use randomness to retry sooner than the server recommended.
- **Overall deadlines, max attempts, retry budgets, and cancellation always outrank wanting one more try.** Once budgets expire, stop sending new requests.
- **Compute delays only after confirming the error is recoverable and repeating is safe.** Backoff neither makes payment `POST`s idempotent nor makes read-once bodies replayable.
- **`202` typically leads to polling, `304` is cache validation, and `429`/`503` signal load regulation**; never reuse one retry loop for every status.
- **Measure first-attempt success, final success, total latency, retry counts, and origin load** to see whether retries help or hide outages.

Before each retry, answer in exact order: **"Is resending this request allowed? Did the server ask us to wait? How long do backoff/jitter pick? Do deadline and budget remain?"**. Only when every check passes does a retry have a real chance to help recovery without triggering a fresh overload wave.
