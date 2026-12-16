# Bounding Attempt Counts and Total Completion Time

## 1. The Problem: Retries Aid Recovery, Yet Can Prolong Failures

An Order Service receives a payment request and calls a Payment Provider over HTTP. Occasionally the provider returns `503 Service Unavailable`, resets the connection, or times out. When failures are transient, retrying can succeed. Yet retrying forever lets a single request pin threads, connections, transactions, or queues for minutes; when the provider is overloaded, thousands of retrying requests amplify the incident. Most dangerously: the provider may charge the customer while the response is lost. The client sees a timeout and retries, creating a double charge unless the operation is idempotent.

A retry policy must therefore answer two questions simultaneously:

1. **How many times at most will we try?** Does the initial call count toward that maximum?
2. **How long at most may the entire operation last?** Including connection waits, every attempt, backoff, retries, queueing, and downstream hops.

This lesson belongs to the **Errors and Resilience** chapter in module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module teaches how to verify real interactions among APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for CI-stable test suites.

After this lesson, you will be able to:

- Distinguish **max attempts**, **retry count**, **per-attempt timeout**, **total deadline**, and **maximum elapsed time**.
- Build retry policies with finite attempts, exponential backoff, caps, and jitter.
- Classify transient errors, permanent errors, and ambiguous outcomes before deciding to retry.
- Propagate deadlines across services and avoid starting a new attempt when remaining time is zero.
- Calculate an overall time budget from timeouts, backoff, and overhead.
- Protect side effects with idempotency keys, transactions, and durable state when responses are lost.
- Prevent retry amplification, retry storms, and nested retry layers.
- Test attempt counts, completion times, cancellation, retry headers, and committed state using JUnit, Spring TestContext, WireMock, and Testcontainers.

**Guiding principle:** a sound retry policy combines **attempt limits**, **time limits**, **retryable error criteria**, **backoff**, and **side-effect safety**. Missing any one of these turns brief hiccups into prolonged outages.

## 2. End-to-End Example: Order Calling Payment Provider

Synchronous flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant P as Payment Provider
    participant D as PostgreSQL
    C->>O: POST /orders/{id}/payment
    O->>P: POST /charges (attempt 1)
    P--xO: 503 / timeout
    Note over O: Backoff within retry budget
    O->>P: POST /charges (attempt 2)
    P-->>O: 201 charge accepted
    O->>D: Commit payment status + operation result
    O-->>C: 200/201 result
```

Suppose the incoming request has a 2-second deadline, each provider call has a 500 ms max timeout, up to 3 total attempts (including the first), and backoff grows from 100 ms to 200 ms with jitter. These numbers are **illustrative**; tune them to latency SLOs, provider contracts, and the caller's remaining budget.

### 2.1. Three Distinct Provider Outcomes

| Outcome | What Can Be Known | Retry? |
| --- | --- | --- |
| Explicit HTTP 503 received | Provider explicitly reported temporary unavailability | Usually retry if operation/contract permits |
| Connect failure before sending request | Request likely never reached provider | Usually safe to retry |
| Timeout after request was sent | Provider may have committed charge; response lost | Safe to retry only with idempotency/reconciliation |

Never lump all `IOException`s or `5xx` statuses into "never executed." **The client not knowing the outcome** does not mean the provider didn't execute.

### 2.2. Business Contract

- A single logical payment operation preserves the same `paymentOperationId`/idempotency key across all attempts.
- Each attempt carries its own attempt ID for tracing without changing the charge's identity.
- When attempts or deadlines run out, the API returns a contract error and persists enough state to query/reconcile.
- If the provider charged yet the response was lost, retrying with the same key returns the existing result or supports querying the operation.
- Never hold DB transactions or row locks during backoff sleeps or remote provider waits without explicit justification.

## 3. Vocabulary: Attempts, Retries, Timeouts, and Deadlines

| Term | Meaning | Example |
| --- | --- | --- |
| Initial attempt | First invocation | Attempt 1 |
| Retry | Re-invocation after a failed attempt | Attempts 2, 3 |
| Max attempts | Total calls allowed under common policies | 3 attempts = 1 initial + 2 retries |
| Max retries | Re-attempts after the initial call | 2 retries |
| Per-attempt timeout | Max wait for a single attempt | 500 ms |
| Total deadline | Cutoff when the operation must terminate | 2 s from ingress |
| Max elapsed time | Total time ceiling for the retry wrapper | 2 s from when retry starts |
| Backoff | Delay before the next attempt | 100 ms, 200 ms |
| `Retry-After` | Server hint for when to retry | 1 second or HTTP date |
| Retry budget | Allowed quota of attempts/retries | 2 retries/request or token budget |

### 3.1. Max Attempts Usually Includes the Initial Call

With `maxAttempts = 3`, the standard convention in Resilience4j and Spring Retry is **at most 3 executions of the method**, including the first call—meaning at most 2 retries.

```text
maxAttempts = 3
  attempt 1: initial call
  attempt 2: retry #1
  attempt 3: retry #2
  stop
```

Another library may name a setting `maxRetries` to count calls **after** the first. Always verify the exact semantics of your framework and version, and write tests counting actual invocations rather than guessing from config names.

### 3.2. Max Attempts Does Not Enforce a Deadline

Three attempts can finish in 30 ms if the provider fails fast, or stretch to 30 seconds if each attempt has a 10-second timeout and long backoff. Conversely, a 2-second deadline can halt the operation after 1 or 2 attempts even with remaining `maxAttempts`.

### 3.3. Per-Attempt Timeout Differs from Operation Timeout

If the client waits 2 seconds yet each downstream call has a 5-second timeout, the service keeps working after the client gave up. Deadlines must be **propagated and checked** before each attempt, not set solely as an isolated HTTP client timeout.

## 4. Calculating the Completion Time Budget

Total duration of a retry loop can be estimated as:

\[
T_{\text{total}} =
T_{\text{queue}} +
\sum_{i=1}^{N} T_{\text{attempt},i} +
\sum_{i=1}^{N-1} T_{\text{backoff},i} +
T_{\text{overhead}}
\]

Where:

- \(N\) is the number of attempts actually executed, at most `maxAttempts`.
- \(T_{\text{attempt},i}\) covers connect/request/response/processing per client semantics.
- \(T_{\text{backoff},i}\) is the wait before the next attempt.
- \(T_{\text{queue}}\) covers thread-pool, connection-pool, rate-limiter, or bulkhead waits.
- \(T_{\text{overhead}}\) covers serialization, scheduling, cleanup, and orchestration steps.

### 4.1. Total Time Calculation Example

Suppose:

| Component | Bound |
| --- | ---: |
| Attempts | 3 |
| Per-attempt timeout | 400 ms |
| Backoff before attempt 2 | 100 ms |
| Backoff before attempt 3 | 200 ms |
| Queueing + reserve overhead | 150 ms |

Worst-case estimate:

\[
3 \times 400 + 100 + 200 + 150 = 1650\text{ ms}
\]

If the caller deadline is only 1.2 seconds, this configuration cannot guarantee finishing within budget in the worst case. Reduce timeouts/attempts/backoff or switch the workflow to asynchronous execution.

### 4.2. Budget Must Leave Room for Downstream/Follow-up Layers

With a 2-second API deadline, never hand all 2 seconds to the Payment Provider and expect response serialization, DB commit, and cleanup to finish in zero time. Reserve e.g. 200 ms for commit/response/cleanup; with only 1.8 seconds left for downstream, clamp attempt timeouts to the **remaining budget**.

### 4.3. Deadlines Are Upper Bounds, Not Exact Scheduler Promises

Timeouts are best-effort. Threads can wake late; closing sockets takes time; drivers may not abort an already-sent operation; GC/OS pauses can push wall-clock completion past the budget. Tests must verify the contract:

- Never **start** a new attempt past the deadline.
- Never **wait** on an attempt past its per-attempt timeout where supported by the client.
- Propagate cancellation/interrupts when the budget expires.
- Record `DEADLINE_EXCEEDED` and reconcile uncertain side effects.

Never promise that remote operations roll back at the exact nanosecond a timer fires.

## 5. Deriving Retry Policies from Requirements Instead of Guessing Numbers

Before picking `maxAttempts=5`, determine:

1. **SLO:** how long will callers wait for the operation?
2. **Failure profile:** which errors are likely to recover within that window?
3. **Dependency contract:** what retries, rate limits, and `Retry-After` semantics does the provider specify?
4. **Side effects:** is the operation idempotent or protected by an idempotency key?
5. **Load:** will retries worsen a struggling provider?
6. **Fallback:** once the deadline expires, do we return an error, enqueue async work, serve cache, or leave it pending?
7. **Observability:** can we trace the final attempt, failure class, and total elapsed time?

### 5.1. Illustrative Policy Configuration

```yaml
payment:
  retry:
    max-attempts: 3
    per-attempt-timeout: 400ms
    total-deadline: 1800ms
    initial-backoff: 100ms
    max-backoff: 500ms
    multiplier: 2.0
    jitter: full
    retryable-statuses: [429, 502, 503, 504]
```

This is an **illustrative domain configuration**, not built-in Spring Boot properties. Bind it with `@ConfigurationProperties`, validate cross-field invariants (positive durations, `attempts >= 1`, `maxBackoff >= initialBackoff`, consistent total deadline), and test the effective policy. Never mix credentials or endpoints into retry config.

### 5.2. Policies Differ by Dependency

A Payment Provider needs idempotency keys and `Retry-After` handling; PostgreSQL transaction retries need rollback and a fresh transaction; Kafka consumer retries rely on deliveries, offsets, and DLTs. Never blindly apply one `maxAttempts=3` across every dependency without checking semantics.

## 6. Classifying Failures: Transient, Permanent, and Unknown Outcomes

Retries help only if the failure **can plausibly succeed on re-attempt** and the operation can execute safely.

| Category | Examples | Usually Appropriate Action |
| --- | --- | --- |
| Transient availability | HTTP 503/502/504, connection reset, temporary DNS/connect failure | Finite retry with backoff if safe |
| Rate limiting | HTTP 429, provider quota | Respect `Retry-After`, budget, and rate limits |
| Temporary contention | DB deadlock victim, serialization failure | Roll back transaction and retry a fresh transaction |
| Permanent client error | HTTP 400/401/403/404/422 from input/auth | No blind retry; fix request/credentials/permissions |
| Business conflict | Order already PAID, contract version conflict | Re-read/resolve conflict or return domain outcome |
| Configuration error | Invalid URL, missing secret, bad TLS trust | Fail fast/alert; retrying won't fix config |
| Ambiguous outcome | Timeout after sending charge, response lost after commit | Query/reconcile or retry with same idempotency key |
| Resource exhaustion | Pool/thread/connection exhaustion | Usually reject/apply backpressure; broad retries worsen load |

### 6.1. Do Not Retry Every Exception

Anti-pattern:

```java
try {
    return paymentClient.charge(request);
} catch (Exception ex) {
    return retryForever(request);
}
```

This retries validation errors, authentication failures, programming bugs, serialization failures, and cancellations. A retry classifier must inspect **exception type, HTTP status, operation semantics, and remaining deadline**.

### 6.2. HTTP Status Is Not an Absolute Classification

| Status | Typical Heuristic | Notes |
| --- | --- | --- |
| 400 | Permanent request error | Do not retry same payload |
| 401 | Authentication | Token refresh is a separate flow; never loop bad credentials |
| 403 | Authorization/policy | Usually do not retry |
| 404 | Resource absent | May retry in eventual-provisioning flows, never by default |
| 408 | Request timeout | Outcome may be unknown for writes |
| 409 | Conflict | Could be idempotency replay or business conflict; read contract |
| 422 | Validation/business rule | Do not retry same input |
| 429 | Rate limit | Honor `Retry-After` and global budget |
| 500 | Server error | Can be transient or permanent bug; retry safe ops only |
| 501 | Not implemented | Usually permanent |
| 502/503/504 | Gateway/unavailable/timeout | Often retryable if operation is safe and deadline remains |

These are heuristics, not universal laws. Payment providers define custom statuses and body codes; test your classifier against the **provider contract**.

### 6.3. Transport Exceptions Must Distinguish Phases

Connection refused before TCP handshake differs from a socket read timeout after sending a body. HTTP clients may not give enough certainty to know whether the provider committed. When outcomes are ambiguous, idempotency and reconciliation matter far more than guessing from exception classes.

### 6.4. Cancellation Is Not a Transient Failure

If the caller cancels or the thread is interrupted, never automatically retry. Preserve the interrupt flag, propagate cancellation, and stop safely where possible. If a remote side effect was already sent, mark unknown/reconcile per contract; never catch and swallow `InterruptedException`.

## 7. Max Attempts and Max Elapsed Time Must Coexist

A practical retry policy typically enforces at least two bounds:

- `maxAttempts`: caps invocation count, preventing infinite loops.
- `totalDeadline` or `maxElapsedTime`: caps total duration, even when individual attempts run slowly.

### 7.1. Example: Deadline Stopping Execution Before Attempts Exhaust

```text
Total deadline: 1000 ms
Max attempts:   5

Attempt 1: 400 ms, fails
Backoff:   100 ms
Attempt 2: 400 ms, fails
Elapsed:   900 ms
Remaining: 100 ms

Attempt 3 timeout would need 400 ms
=> Do not start attempt 3.
```

A policy must not grant 400 ms to attempt 3 merely because `maxAttempts` has headroom. When remaining budget falls below the minimum viable timeout, stop and report deadline exceeded.

### 7.2. Where Does Max Elapsed Time Start?

Explicitly define the origin:

- When API ingress receives the request.
- When the service starts the logical operation.
- When the retry wrapper begins.
- When a job worker claims the message.

If the deadline is caller-to-provider end-to-end, starting a fresh budget inside each downstream service **resets the clock**, causing total duration to breach SLOs. Propagate an absolute deadline or remaining timeout across services.

### 7.3. Do Not Sum Isolated Timeouts While Ignoring Queues

Connection pool acquisition, thread-pool queues, and rate limiters consume budget before the network call even starts. If HTTP timeout is 500 ms yet the request waited 1 second in a pool queue, the operation is already late. Measure and configure timeouts by layer rather than treating one HTTP client number as the total deadline.

## 8. Exponential Backoff and Maximum Caps

Backoff gives dependencies breathing room to recover and dampens retry bursts. Basic formula:

\[
b_n = \min(b_{\max}, b_0 \times m^{n-1})
\]

Where:

- \(b_0\): initial delay.
- \(m\): multiplier, usually greater than 1.
- \(n\): retry number (first retry uses \(n=1\)).
- \(b_{\max}\): cap preventing unbounded delays.

### 8.1. Example

With \(b_0=100\text{ ms}\), \(m=2\), \(b_{\max}=800\text{ ms}\):

| Retry Before Attempt | Base Delay |
| --- | ---: |
| Retry 1 | 100 ms |
| Retry 2 | 200 ms |
| Retry 3 | 400 ms |
| Retry 4 | 800 ms |
| Retry 5 | 800 ms |
| Retry 6 | 800 ms |

### 8.2. Backoff Must Never Exceed the Deadline

Before sleeping, compute remaining deadline. If `delay >= remaining`, do not sleep only to fail on the deadline; terminate immediately. If very little budget remains—say 10 ms—an attempt has almost zero chance of succeeding; enforce a **minimum attempt budget** to avoid launching doomed calls.

### 8.3. Reset Backoff per Logical Operation

Never share one global backoff counter across all requests. Each logical operation tracks its own retry state; circuit breakers and rate limiters track shared dependency state separately from a single request's attempt counter.

## 9. Jitter: Preventing Thousands of Clients from Retrying in Lockstep

If 10,000 requests fail at 10:00:00 and all wait exactly 1 second, all 10,000 hit the server together at 10:00:01. That is a **thundering herd**.

Jitter injects randomness into the delay:

| Type | Illustrative Formula | Behavior |
| --- | --- | --- |
| No jitter | \(d=b_n\) | Clients synchronize |
| Full jitter | \(d \sim U(0,b_n)\) | Spreads uniformly across `0..cap` |
| Equal jitter | \(d=b_n/2+U(0,b_n/2)\) | Guarantees at least half the delay |
| Decorrelated jitter | Next delay depends on prior delay within bounds | Reduces sync with a different distribution |

### 9.1. Randomness Must Be Controllable in Tests

Never assert an exact random delay like 173 ms when production uses a random source. Inject a `RandomGenerator`/random provider or backoff strategy, then test:

- Delay is non-negative.
- Delay never exceeds the cap.
- Distribution stays within expected range.
- Same seed produces deterministic sequences when supported.
- Deadlines still override backoff when budget runs out.

### 9.2. Do Not Substitute Jitter for a Max Delay Cap

Full jitter \(U(0,b_n)\) can still pick values near \(b_n\); without capping \(b_n\), waits still grow unboundedly. Combine **exponential growth**, **maximum backoff**, and **total deadline**.

### 9.3. Dependency-Level Retry Budgets

Jitter spreads out *when* retries hit, not *how many* total requests arrive. Under sustained outages, you still need max attempts, circuit breakers, rate limits, or service-wide retry budgets.

## 10. `Retry-After` and Server-Provided Guidance

HTTP 429 or 503 responses can include:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
```

Or an HTTP date:

```http
Retry-After: Sat, 12 Dec 2026 10:15:00 GMT
```

Clients should parse both HTTP formats (delta-seconds and HTTP-date), calculate the remaining wait, and **never retry before the server's requested time** if the contract requires honoring the header.

### 10.1. Combining with Local Backoff

First cap local exponential backoff:

\[
d_{\text{local}} = \min(d_{\text{exponential}}, d_{\text{max-policy}})
\]

Then respect the server minimum and add only non-negative jitter:

\[
d_{\text{actual}} = \max(d_{\text{local}}, d_{\text{retry-after}}) + j,\quad j \geq 0
\]

If `d_actual` exceeds the caller's remaining deadline, finish or defer to async execution rather than silently retrying early. When policy mandates honoring server delay, never cap `Retry-After` downward and violate the contract; reject synchronous retry and return a retryable state instead.

### 10.2. HTTP-Date Depends on Wall Clock

Date-based `Retry-After` compares against current time. Client and server clocks can skew; if a `Date` response header is present, compute the offset from server time per policy. Test the parser with a fixed `Clock`, valid/invalid formats, GMT timezone, and past dates. Once converted to a `Duration`, track elapsed time with a monotonic ticker.

### 10.3. Invalid or Huge Headers

Never let `Retry-After: -10`, `999999999999999999999`, or malformed strings cause overflows or negative sleeps. Pick an explicit rule: discard invalid headers in favor of local backoff or fail per provider contract; bound parsing and prevent unbounded delays.

## 11. Using Monotonic Time to Measure Deadlines

`Instant`/wall clock suits business timestamps, audits, and HTTP-date `Retry-After`. For elapsed time and timeouts within one process, use a **monotonic clock** such as `System.nanoTime()` or a `Ticker` abstraction. Wall clocks can jump backward or forward due to NTP, DST, or admin edits; monotonic clocks measure elapsed intervals reliably.

### 11.1. Choosing the Right Time Source

| Task | Appropriate API |
| --- | --- |
| Order expires at timestamp | `Instant` / injected `Clock` |
| Cron 02:00 in timezone | `ZonedDateTime` / scheduler clock semantics |
| Measure how long an operation took | `System.nanoTime()` / `Ticker` |
| Compute elapsed retry budget | Monotonic ticker |
| Parse `Retry-After` HTTP-date | Wall clock / `Clock`, converted to duration |
| Log attempt timestamp | UTC `Instant` |

### 11.2. Avoid Wall-Clock Deadlines

Anti-pattern:

```java
Instant deadline = Instant.now().plusSeconds(2);
while (Instant.now().isBefore(deadline)) {
    // retry
}
```

If the wall clock jumps backward, the loop runs longer; if it jumps forward, it aborts prematurely. Use a monotonic ticker for deadlines. You may carry an `Instant` deadline across the network, then immediately convert it to a **remaining duration** and local monotonic deadline upon receipt.

### 11.3. Propagating Remaining Timeouts

A service receiving a 2-second deadline spends 700 ms at the gateway and auth, leaving ~1.3 seconds. When calling Payment Provider, pass the remaining budget metadata/timeout per your standard internal protocol/headers—never a fresh 2 seconds on each downstream call.

## 12. Timeouts Across Layers: Connect, Response, Pool, and Operation

An HTTP call involves several distinct timeouts:

| Timeout | Bounds | Does Not Necessarily Bound |
| --- | --- | --- |
| Connection timeout | TCP/TLS establishment per client | Reading response body after connect |
| Connection-pool acquisition timeout | Waiting for an available connection | Network round trip |
| Response/read timeout | Waiting for response/body progress | Entire logical retry sequence |
| Request timeout | Single HTTP request deadline per client API | Outer retry loop |
| Per-attempt timeout | One dependency attempt | Other backoffs or attempts |
| Total operation deadline | Entire logical operation | Remote committed side effects when response lost |
| Queue/worker timeout | Task waiting in executor | External provider work after send |

### 12.1. An HTTP Request Timeout Does Not Automatically Stop Everything

Java `HttpRequest.timeout(Duration)` bounds a request in `HttpClient`; `connectTimeout` bounds connection setup. Other clients (Apache HttpClient, OkHttp, WebClient/Reactor Netty) configure their own timeouts. A response timeout never proves the server cancelled the request or rolled back side effects.

### 12.2. Clamp Attempt Timeout to Remaining Budget

If configured per-attempt timeout is 500 ms yet only 180 ms remains, do not grant 500 ms and blow the caller's deadline:

\[
T_{\text{attempt}} =
\min(T_{\text{configured}}, T_{\text{remaining}})
\]

If \(T_{\text{remaining}}\) is below the minimum useful threshold, do not start the attempt.

### 12.3. Do Not Set Every Timeout to the Same Number

Setting connect timeout 500 ms, response timeout 500 ms, and total deadline 500 ms **does not** cap the operation at 500 ms if phases run sequentially or retries repeat. Configure based on client nesting, pools, retry wrappers, and cancellation semantics.

## 13. Expired Deadlines Must Halt New Attempts

A proper retry loop checks the deadline **before the first call**, **before each retry**, and **before sleeping in backoff**.

### 13.1. Pseudocode

```text
started = monotonicNow()

for attempt in 1..maxAttempts:
    remaining = totalBudget - elapsedSince(started)
    if remaining <= 0:
        stop with DEADLINE_EXCEEDED

    attemptTimeout = min(perAttemptTimeout, remaining)
    if attemptTimeout < minimumUsefulAttempt:
        stop with DEADLINE_EXCEEDED

    try operation(attemptTimeout)
        return success
    catch error:
        if not retryable(error):
            throw error
        if attempt == maxAttempts:
            throw attempts exhausted

        delay = backoff(attempt, error)
        remaining = totalBudget - elapsedSince(started)
        if delay >= remaining:
            stop with DEADLINE_EXCEEDED
        sleep(delay)
```

This is an algorithm outline. Production implementations also preserve interrupts, cancellation, `Retry-After`, exception causes, telemetry, deadline propagation, and unknown-outcome handling.

### 13.2. Never Start an Attempt After the Deadline Passed

If a thread pauses 2 seconds in GC or an executor queue, re-check remaining budget upon waking—never compute `remaining` before queueing and reuse the stale value after a long queue wait.

### 13.3. Future Cancellation Differs from Rollback

`Future.cancel(true)` or reactive cancellation interrupts/cancels local execution. It does not guarantee the provider cancelled an already-sent request or rolled back a remote transaction. Distinguish stopping local waits, closing sockets/streams where supported, remote side effects possibly having committed, and querying/reconciling by idempotency key when outcome is unknown.

## 14. A Testable Retry Loop: Inject `Ticker`, `Sleeper`, and `Random`

The following example decouples **time so tests never wait on real clocks**. This is a teaching sample; add domain exceptions, metrics, logging, and protocol-specific cancellation for production.

```java
@FunctionalInterface
interface NanoTicker {
    long read();
}

@FunctionalInterface
interface Sleeper {
    void sleep(Duration duration) throws InterruptedException;
}

@FunctionalInterface
interface Attempt<T> {
    T execute(Duration timeout) throws Exception;
}

@FunctionalInterface
interface RetryClassifier {
    boolean isRetryable(Exception error);
}

record RetryPolicy(
    int maxAttempts,
    Duration totalBudget,
    Duration perAttemptTimeout,
    Duration minimumAttemptBudget,
    Duration initialBackoff,
    Duration maxBackoff
) {}
```

Illustrative loop:

```java
final class BoundedRetry {
    private final NanoTicker ticker;
    private final Sleeper sleeper;
    private final RetryClassifier classifier;
    private final RetryPolicy policy;

    BoundedRetry(
            NanoTicker ticker,
            Sleeper sleeper,
            RetryClassifier classifier,
            RetryPolicy policy) {
        this.ticker = ticker;
        this.sleeper = sleeper;
        this.classifier = classifier;
        this.policy = policy;
    }

    <T> T execute(Attempt<T> operation) throws Exception {
        long started = ticker.read();
        Exception lastFailure = null;

        for (int attempt = 1;
             attempt <= policy.maxAttempts();
             attempt++) {
            Duration remaining = remainingSince(started);
            if (remaining.isZero() || remaining.isNegative()) {
                throw deadlineExceeded(lastFailure);
            }

            Duration timeout = min(
                policy.perAttemptTimeout(),
                remaining
            );
            if (timeout.compareTo(
                    policy.minimumAttemptBudget()) < 0) {
                throw deadlineExceeded(lastFailure);
            }

            try {
                return operation.execute(timeout);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (Exception failure) {
                lastFailure = failure;
                if (!classifier.isRetryable(failure)
                        || attempt == policy.maxAttempts()) {
                    throw failure;
                }

                Duration delay = backoffForRetry(attempt);
                remaining = remainingSince(started);
                if (delay.compareTo(remaining) >= 0) {
                    throw deadlineExceeded(failure);
                }
                try {
                    sleeper.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private Duration remainingSince(long started) {
        long elapsed = ticker.read() - started;
        return policy.totalBudget().minusNanos(elapsed);
    }

    private Duration backoffForRetry(int retryNumber) {
        long multiplier = 1L << Math.min(retryNumber - 1, 30);
        Duration raw = policy.initialBackoff().multipliedBy(multiplier);
        return min(raw, policy.maxBackoff());
    }

    private static Duration min(Duration a, Duration b) {
        return a.compareTo(b) <= 0 ? a : b;
    }

    private static RuntimeException deadlineExceeded(
            Exception cause) {
        return new RetryDeadlineExceededException(
            "Retry operation deadline exceeded", cause
        );
    }
}
```

This code is an **explanatory sample**, not production-ready copy-paste code:

- Validate `maxAttempts` and durations when building the policy: `totalBudget` positive, `maxAttempts >= 1`, backoff non-negative.
- `backoffForRetry` omits jitter/`Retry-After` and caps the shift solely to avoid overflow; production code should use safe capped arithmetic.
- `remainingSince` subtracts two monotonic ticker readings; for realistic budgets far below half of `long` wraparound, subtraction works cleanly. Never send raw `nanoTime` across networks.
- `operation.execute(timeout)` must **genuinely enforce timeouts** in the HTTP/DB client. Passing a `Duration` does not cancel requests on its own.
- If `sleeper` is interrupted, preserve the interrupt flag and stop. Never retry interruptions.
- Define `RetryDeadlineExceededException` preserving `cause` as assumed by `deadlineExceeded`.
- When `Retry-After` is present, let the strategy supply that delay and check remaining budget.
- When side-effect outcomes are ambiguous, the classifier must not blindly treat every timeout as safe.

### 14.1. Why Inject `Sleeper`?

Production uses `Thread.sleep` or scheduled delays; tests use `RecordingSleeper` to record durations **without waiting**:

```java
final class RecordingSleeper implements Sleeper {
    private final List<Duration> delays = new ArrayList<>();

    @Override
    public void sleep(Duration duration) {
        delays.add(duration);
    }

    List<Duration> delays() {
        return List.copyOf(delays);
    }
}
```

If attempt durations are simulated with `NanoTicker`, fake operations can advance the ticker. Tests then verify total budget/backoff deterministically without slowing CI. Remember this **does not prove** real thread schedulers or HTTP socket timeouts; supplement with integration tests at those boundaries.

### 14.2. Re-Check Deadlines After Backoff Ends

In the sample loop, `remaining` is read again at the top of the next attempt; if the sleeper oversleeps past the deadline, the next attempt will not start. If you replace the sleeper with a scheduled future, check `remaining` **after the future completes** in the same way.

## 15. Exponential Backoff + Jitter in Practice

A full-jitter policy can be computed as:

```java
Duration fullJitter(
        Duration base,
        Duration cap,
        int retryNumber,
        RandomGenerator random) {
    long multiplier = 1L << Math.min(retryNumber - 1, 30);
    Duration ceiling = base.multipliedBy(multiplier);
    ceiling = ceiling.compareTo(cap) > 0 ? cap : ceiling;

    long maxMillis = Math.max(0, ceiling.toMillis());
    long chosenMillis = random.nextLong(maxMillis + 1);
    return Duration.ofMillis(chosenMillis);
}
```

This is a simple millisecond-resolution example; production can use safe nanosecond/`Duration` arithmetic, guard `maxMillis + 1` against overflow on extreme values, and test with an injected random source. Jitter must never produce negative delays or exceed the cap.

### 15.1. Jitter with `Retry-After`

When the provider gives an **earliest time** to retry, do not apply full jitter down to 0 and retry early. Instead use `chosenDelay = max(serverMinimum, localBackoff) + boundedJitter`, then check against remaining deadline. Exact combination depends on contract; positive jitter after the server minimum desynchronizes clients without retrying before the minimum.

### 15.2. Cap Jitter and `Retry-After` Separately

If the server asks to retry after 10 minutes while the synchronous API deadline is 2 seconds, **do not cap down to 500 ms and retry early**. Return a retryable failure or enqueue durable async work with a longer SLA. Capping local backoff and honoring server minimums are two distinct policies.

## 16. Retry Budgets and Preventing Retry Amplification

A single request can be retried across multiple layers:

```text
API Gateway:       3 attempts
Order Service:     3 attempts
Payment Adapter:   3 attempts
HTTP Client:       2 attempts (transparent retry)
```

Worst-case calls hitting the provider can multiply to:

\[
3 \times 3 \times 3 \times 2 = 54
\]

Not all client retries emit a brand-new request (transparent transport retries have specific semantics), yet multiplication illustrates **amplification** when layers retry independently.

### 16.1. Assign One Retry Owner Where Possible

Simpler designs assign retry ownership to a single adapter per dependency boundary; upper layers propagate deadlines and operation IDs without wrapping another retry loop; hidden HTTP-driver retries are accounted for in the budget; messaging redelivery maintains its own policy. Where business requirements mandate multi-layer retries, compute the **worst-case total attempts** and total cross-layer duration.

### 16.2. Traffic-Ratio Retry Budgets

```text
Initial requests: 1000 per minute
Retry budget:     100 extra attempts per minute
When exhausted:   fail fast / queue / circuit open
```

Retry budgets can use token buckets, ratios against healthy requests, or per-dependency quotas so retry load never outstrips recovery capacity. Define clearly how tokens are granted, consumed, and refilled; test concurrency on the budget store if distributed.

### 16.3. Retry Is Not Backpressure

When executor queues fill, adding retries and thread sleeps increases resource pressure. Backpressure limits incoming work; bulkheads limit concurrency; rate limiters limit rate; retries handle transient faults. They complement rather than replace each other.

### 16.4. Retry Storms Create Feedback Loops

```mermaid
flowchart TD
    A["Dependency latency rises"] --> B["Requests time out"]
    B --> C["Clients retry"]
    C --> D["Traffic to dependency spikes"]
    D --> E["Latency/errors worsen"]
    E --> B
```

Break the loop with finite deadlines, jitter, max attempts, retry budgets, circuit breakers, load shedding, and per-dependency observability—never by raising attempt counts during provider overload.

## 17. Circuit Breakers, Bulkheads, and Rate Limiters Are Not Retries

Each resilience mechanism solves a different problem:

| Mechanism | Question | Behavior |
| --- | --- | --- |
| Retry | Will this error clear on re-attempt? | Bounded re-attempts |
| Circuit breaker | Is the dependency failing too often to keep calling? | Open circuit and fail fast |
| Bulkhead | How many concurrent operations are allowed? | Cap concurrency / queueing |
| Rate limiter | How many calls per time window? | Throttle / reject |
| Timeout/deadline | How long will the caller wait? | Stop waiting / stop new attempts |
| Fallback | What should be returned/saved when dependency is unreachable? | Cache, pending, degraded result, or error |

### 17.1. Circuit Breakers Halt Retries When Dependencies Are Down

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe fails
```

Retries handle isolated glitches; circuit breakers **stop sending traffic** during sustained outages. When OPEN, the retry policy must not loop over `CallNotPermittedException` as though the provider returned 503.

### 17.2. Testing Circuit Breakers Separately from Retries

A test can:

1. Have the dependency fail past the threshold so the breaker opens.
2. Invoke the operation again and assert fast failure with **zero extra HTTP requests**.
3. Advance controlled clock/wait duration per breaker support.
4. Let a `HALF_OPEN` probe succeed and assert the breaker returns `CLOSED`.

If a breaker uses an internal un-injectable clock/scheduler, focused tests may wait short intervals; never stretch the full integration suite into minutes. Use official library test APIs/metrics rather than reflection on internal state.

### 17.3. Bulkheads Prevent Retries from Exhausting All Threads/Connections

If every retry sleeps on a request thread, widespread failures exhaust the thread pool. Semaphore or thread-pool bulkheads cap concurrent operations. Test concurrency: saturate permits, confirm the next request rejects/queues per policy, and confirm retries stay inside the concurrency limit.

### 17.4. Fallbacks Must Not Mask Failures

Returning `PaymentStatus.PENDING` as a fallback can be valid if the operation was durably enqueued; returning `PAID` without provider confirmation is wrong. Assert the fallback state and durable work item, not merely that the API didn't throw.

## 18. Spring Retry: `maxAttempts`, Backoff, and AOP Boundaries

With Spring Retry, a service method is retried through a proxy:

```java
@Service
class PaymentGateway {
    private final PaymentClient client;

    PaymentGateway(PaymentClient client) {
        this.client = client;
    }

    @Retryable(
        retryFor = TransientPaymentException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 100,
            multiplier = 2.0,
            maxDelay = 500
        )
    )
    public PaymentResult charge(PaymentCommand command) {
        return client.charge(command);
    }

    @Recover
    public PaymentResult recover(
            TransientPaymentException error,
            PaymentCommand command) {
        throw new PaymentTemporarilyUnavailableException(
            "Payment provider unavailable", error
        );
    }
}
```

This uses a version-compatible Spring Retry annotation API. `maxAttempts=3` includes the initial call per Spring Retry semantics. Enable retry infrastructure (e.g., `@EnableRetry`) and include the dependency; importing the annotation alone does nothing.

### 18.1. Self-Invocation Bypasses the Proxy

```java
public void startPayment(PaymentCommand command) {
    this.charge(command); // May bypass @Retryable proxy advice
}
```

When a bean calls its own method via `this`, Spring proxy-based AOP normally misses self-invocation. Move retryable methods to a separate bean or call through an injected proxy; tests must call **the exact public entry point used in production**.

### 18.2. `@Recover` Does Not Mean Retry Succeeded

`@Recover` is the recovery path once retries are exhausted per config; it may return a fallback, enqueue async work, or throw a domain exception. Document result semantics explicitly. If it returns `PENDING`, a durable DB/job ledger must track continuation—never mask failure as success.

### 18.3. Spring Retry Does Not Provide End-to-End Deadlines

`maxAttempts` and `@Backoff` control attempt count and sleep intervals; per-attempt client timeouts and overall operation deadlines must still be configured separately. Never assume `@Retryable` cancels in-flight HTTP calls or enforces caller deadlines.

## 19. Resilience4j Retry: Observable Configuration

YAML example:

```yaml
resilience4j:
  retry:
    instances:
      paymentProvider:
        maxAttempts: 3
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        enableRandomizedWait: true
        randomizedWaitFactor: 0.5
        retryExceptions:
          - com.example.payment.TransientPaymentException
        ignoreExceptions:
          - com.example.payment.InvalidPaymentCommandException
```

Property names and behavior depend on your Resilience4j Spring Boot starter and version; verify schema/config binding against your dependency. `maxAttempts` includes the initial call. Retry config does not replace HTTP request timeouts or total deadlines; pair it with a deadline-aware wrapper or `TimeLimiter` suited to your invocation style.

### 19.1. Illustrative Builder API

```java
RetryConfig config = RetryConfig.custom()
    .maxAttempts(3)
    .waitDuration(Duration.ofMillis(100))
    .retryOnException(
        error -> error instanceof TransientPaymentException
    )
    .ignoreExceptions(
        InvalidPaymentCommandException.class
    )
    .build();

Retry retry = Retry.of("paymentProvider", config);
```

This builder uses fixed wait duration to illustrate classification and max attempts. For exponential backoff/jitter, configure the corresponding interval function for your version. Avoid combining `retryOnException` and exception lists in conflicting ways per API/version; test the effective policy.

### 19.2. Counting Attempts via Event Listeners

Resilience4j exposes a retry event publisher for success, error, retry, and ignored events. Attach a listener/test probe to observe attempt counts and outcomes. Event listeners serve as **observability evidence**; still assert actual HTTP request counts and DB state to verify the real adapter.

### 19.3. Decorator Order Changes Outcomes

When combining Retry, CircuitBreaker, RateLimiter, Bulkhead, and TimeLimiter, decorator order determines whether:

- Circuit breaker tracks **each attempt** or **one logical operation**.
- Rate limiter acquires a permit per attempt or once per operation.
- Bulkhead permits stay held during backoff sleeps or only during active calls.
- TimeLimiter bounds one attempt or the entire operation.

No single order fits all systems. Define metric/failure semantics and test decorator composition, avoiding retrying `CallNotPermittedException` or holding bulkhead permits across long backoff waits unnecessarily.

## 20. HTTP Client Retries: Status, Request Body, and Idempotency

Retrying GET carries less side-effect risk than POST, yet still demands attention to caching, auth, and consistency. POST charge/reserve/upload needs idempotency or operation lookup. PUT/DELETE are not automatically safe either if the provider implementation is not contractually idempotent.

### 20.1. Retrying by HTTP Method Alone Is Insufficient

| Operation | Typically | What to Check |
| --- | --- | --- |
| GET order status | Retry transient faults | Read consistency, deadline |
| PUT resource with version | May retry | `ETag`/`If-Match`, version conflicts |
| DELETE attachment | Often idempotent | Object versioning/delete markers, authorization |
| POST payment charge | Duplicate risk | Idempotency key, provider result lookup |
| POST create attachment | May duplicate | Upload operation ID, stable object key |
| POST send email | Duplicate risk | Provider idempotency or outbox delivery ledger |

### 20.2. HTTP Client Tests Must Count Real Requests

Using WireMock or an HTTP test server, configure:

```text
Request 1 -> 503
Request 2 -> 503
Request 3 -> 201
```

Assert:

- Exactly 3 requests matching `maxAttempts=3`.
- All three carry the same logical idempotency key.
- Request body remains intact on every attempt.
- Delays between attempts fall within policy bounds (use fake sleepers in unit tests; integration tests can check event timestamps with tolerance).
- Total elapsed time fits the deadline contract.
- Final outcome and DB metadata commit once.

### 20.3. Connection Reset and Response Timeout

Stubbing HTTP 503 tests an **application-level response**, not TCP resets or timeouts. To test transport faults, use Toxiproxy or a test server that accepts requests and then delays or drops sockets. Distinguish requests never reaching the provider from responses lost after provider commit.

### 20.4. `Retry-After` Integration

Have WireMock return 429 with `Retry-After: 1` and verify the next attempt does not fire before the server minimum if required by policy. Test parsing/decision logic rapidly using a fixed clock and fake sleeper, and keep transport integration delays small with tolerance—never assert exact millisecond wall-clock timings in CI.

## 21. Database Retries: Failed Transactions Require Fresh Transactions

PostgreSQL can throw transient errors such as deadlock victim (`40P01`) or serialization failure (`40001`) depending on isolation and workload. Once a transaction is aborted, you cannot keep issuing SQL inside that same transaction.

### 21.1. Retry Outside the Transaction Boundary

Structural pattern:

```java
@Service
class PaymentRecordFacade {
    private final PaymentRecordTransaction transaction;
    private final RetryExecutor retry;

    PaymentRecordFacade(
            PaymentRecordTransaction transaction,
            RetryExecutor retry) {
        this.transaction = transaction;
        this.retry = retry;
    }

    public PaymentRecord record(PaymentResult result) {
        return retry.execute(
            () -> transaction.recordInNewTransaction(result)
        );
    }
}

@Service
class PaymentRecordTransaction {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public PaymentRecord recordInNewTransaction(
            PaymentResult result) {
        // Read/update/insert inside a fresh transaction.
        return savePayment(result);
    }
}
```

This is an illustrative skeleton. Keep the retry facade and transactional bean separate so calls traverse the Spring proxy and each attempt gets a fresh transaction. `REQUIRES_NEW` fits when an independent transaction is wanted, though it may break wider atomicity if callers expect one outer transaction; pick propagation per use case. Never retry every `DataAccessException` blindly.

### 21.2. Classifying `SQLSTATE`

Inspect PostgreSQL `SQLSTATE` codes:

| `SQLSTATE` | Common Meaning | Retry? |
| --- | --- | --- |
| `40001` | Serialization failure | Usually retry whole transaction |
| `40P01` | Deadlock detected | Can retry fresh transaction |
| `55P03` | Lock not available | Per contention/timeout policy |
| `23505` | Unique violation | Usually business conflict/duplicate; no blind retry |
| `23503` | Foreign key violation | Usually data/ordering error |
| `08006` | Connection failure | Transaction outcome may be unknown |
| `57014` | Query canceled | May be statement timeout/cancel; no blind retry |

Drivers/frameworks wrap exceptions; classifiers should walk the cause chain for reliable `SQLSTATE`s. On connection loss during `COMMIT`, the client may not know whether commit succeeded; query by operation ID/idempotency key to reconcile.

### 21.3. Testing Real Deadlocks/Serialization with Testcontainers

Using a PostgreSQL Testcontainer, have two connections/transactions lock rows in opposite orders to trigger a deterministic deadlock. PostgreSQL aborts one victim; verify the facade retries in a **fresh transaction** and final state has zero duplicates. Never rely on random timing hoping a deadlock occurs; use barriers/locks and bounded timeouts.

### 21.4. Never Sleep While Holding Old Transaction Locks

Catching an exception and sleeping inside an open transaction keeps locks and connections held, worsening contention. Roll back and close the failed transaction before backoff and starting the next attempt. Verify pool usage and lock release in fault tests.

### 21.5. Idempotent DB Writes Do Not Replace Transaction Semantics

`INSERT ... ON CONFLICT DO NOTHING` avoids duplicate rows on a unique key, yet does not automatically make other side effects inside the method idempotent. Assert rows, versions, outbox entries, and counters; if a transaction committed but the client lost the ack, retries must return the persisted logical result.

## 22. Messaging Retries: Delivery Attempts and Completion Differ from HTTP

With Kafka/RabbitMQ, messages redeliver after consumer crashes or ack/offset-commit failures. Delivery count need not equal business effect count. Broker/consumer retry policies need:

- Retry count or delivery limit.
- Delay/backoff (retry topics/queues or broker mechanisms).
- Business deadlines/TTLs/message expiry where applicable.
- Dead Letter Topic/Queue after exhaustion.
- Stable message IDs and idempotent handlers.
- Observability over attempts, redeliveries, and terminal state.

### 22.1. Kafka Consumer Retries

A consumer can process a record and commit DB changes yet fail before committing the Kafka offset, causing redelivery after restart. That is standard **at-least-once** behavior. Avoid calling every redelivery an active application retry—it may be broker redelivery. Inbox tables/unique keys deduplicate business effects.

Spring Kafka error handlers configure retries, backoff, and DLT recoverers. Tests should verify:

1. Total handler attempts match policy.
2. Offsets advance only per acknowledgement/recovery semantics.
3. Events move to DLT after bounded retries.
4. Valid events after a poison record continue processing per partition policy.
5. Consumer restarts do not silently reset retry counts (store counts in headers, retry topics, or durable state).

### 22.2. RabbitMQ Redelivery and Retry Queues

RabbitMQ requeues unacked deliveries when channels/connections close. TTL + dead-letter-exchange topologies implement delayed retries; cap redeliveries via headers/metadata. Immediate `basicNack(requeue=true)` can spin in a tight hot loop with zero backoff.

Tests verify delivery counts, message IDs, queue/DLQ state, and business ledgers; delivery tags are channel-scoped, not retry identities.

### 22.3. Message TTL and Deadlines

Message `expiresAt`/TTL can expire messages before retries execute. Distinguish:

- **Processing deadline:** consumers should not begin work past the business deadline.
- **Message TTL:** broker drops messages from queues after timeout.
- **Retry delay:** message waiting in retry topics/queues.
- **Retention:** broker retains logs for replay/inspection.

Never set TTL equal to the retry budget while adding retry delays on top without accounting for total queue residence time. Observe/advance real broker time in tests; fake JVM clocks do not advance broker TTLs.

### 22.4. Total Completion Time in Async Workflows

When an API returns `202 Accepted` after enqueueing, the caller's deadline covers only admission. The workflow may have a 5-minute SLA while retry workers run with separate budgets and states (`PENDING`/`RETRYING`/`COMPLETED`/`FAILED`). Never keep an HTTP request open 5 minutes just for slow background retries.

### 22.5. Retry Counts in Headers Can Be Lost or Mutated

When moving messages across retry topics/DLTs, define which headers carry original message ID, delivery attempt, and original timestamp. If adapters strip headers, keep a durable retry ledger. Test header round-trips and dedupe keys, not only message bodies.

## 23. Deadlines for Asynchronous Jobs and Scheduled Retries

Async operations require **durable deadlines** across process restarts. Never persist raw `System.nanoTime()` or local monotonic values into databases or messages; they are meaningless outside the original process.

### 23.1. Persist Absolute Business Deadlines

Payload example:

```json
{
  "operationId": "pay-op-82",
  "createdAt": "2026-12-12T10:00:00Z",
  "deadlineAt": "2026-12-12T10:02:00Z",
  "attempt": 2,
  "idempotencyKey": "pay-op-82"
}
```

When a worker receives the message, compute remaining duration via wall-clock/clock policy, then switch to a monotonic ticker for the **local execution budget**. If `deadlineAt` already passed, skip remote writes and transition to `EXPIRED`/`FAILED`/`RECONCILIATION` per domain rules.

### 23.2. Never Reset the Full Budget on Every Redelivery

If each delivery starts a fresh 2-minute budget, a message can retry for hours. Preserve the absolute deadline or durable elapsed/attempt state per contract. You can grant a fresh **per-attempt timeout** inside the remaining budget, never a brand-new total deadline.

### 23.3. Scheduled Retries Are Not Infinite Polling

A retry table may track `next_attempt_at`, `attempt_count`, `deadline_at`, `last_error_code`, and `status`. Workers claim due rows in batches under locks. Test:

- Rows are not claimed before `next_attempt_at`.
- Boundary inclusivity/exclusivity matches policy.
- Work is never started past `deadline_at`.
- Exhausted attempts move cleanly to terminal/DLT states.
- Concurrent workers never claim the same operation illegally.
- Retry schedules preserve operation/idempotency keys.

### 23.4. Durable Backoff Differs from Thread Sleeps

For retries spanning minutes or hours, never hold threads in `sleep`. Persist `next_attempt_at` or emit delayed messages for later pickup. Unit-test due-time math with an injected `Clock`, and run scheduler/DB poller integration tests using controlled triggers.

## 24. Timeouts and Retries at HTTP Ingress: Propagating Deadlines Across Services

Consider Gateway → Order → Payment → Fraud:

```mermaid
flowchart LR
    G["Gateway deadline 2.0s"] --> O["Order: remaining 1.8s"]
    O --> P["Payment: remaining 1.2s"]
    P --> F["Fraud: remaining 0.5s"]
```

Numbers illustrate budget shrinking at each hop. If Payment and Fraud each grant themselves a fresh 2-second budget, end-to-end latency breaks the SLO.

### 24.1. Deadline Propagation Contract

Organizations typically use:

- Internal request context carrying an absolute deadline.
- gRPC deadline metadata.
- Standardized internal HTTP headers for deadline/remaining timeout.
- Validated framework context/observability baggage.

Never blindly trust external client-supplied headers: callers can send huge or negative deadlines. The gateway must apply a **maximum allowed budget**, clamp/validate, and propagate sanitized values.

### 24.2. Subtract Overhead from Remaining Budget

Before calling Payment:

```java
Duration remaining = deadline.remaining();
Duration paymentTimeout = min(
    configuredPaymentTimeout,
    remaining.minus(commitAndResponseReserve)
);
```

This is pseudocode; verify `remaining` is positive before subtracting so timeouts never go negative. Reserve headroom for serialization, DB commit, and response delivery. Never let child calls consume 100% of the parent's remaining budget when the parent still has post-call work.

### 24.3. Deadline Exhaustion at One Layer

If Fraud exhausts the budget, propagate deadline-exceeded back to Payment/Order; upstream layers must not retry the same operation with a new budget. Propagate cancellation wherever possible, and reconcile any already-committed side effects by operation ID.

### 24.4. Multi-Hop Testing

Run three test service instances or HTTP test servers with controlled delays. Send a 1-second deadline; have hop 1 spend 300 ms and hop 2 spend 400 ms; assert the final hop receives only the remaining budget (minus reserve) and the total request completes per contract. With fake clocks across separate JVMs, synchronize timelines or propagate remaining durations rather than comparing raw `nanoTime` across processes.

## 25. Database and Transaction Timeouts

Databases enforce several distinct timeouts:

| Setting | Scope | Retry Implication |
| --- | --- | --- |
| Connection acquisition timeout | Waiting for a pool connection | Not a query timeout |
| `statement_timeout` (PostgreSQL) | Single SQL statement duration | Transaction may enter aborted state |
| `lock_timeout` | Waiting for a lock | May retry fresh transaction if appropriate |
| `idle_in_transaction_session_timeout` | Idle open transaction | Never hold transactions open during backoff |
| Transaction/application deadline | Whole use case | Enforce across all statements and commits |

### 25.1. Query Timeout Does Not Automatically Abort Transactions Cleanly for Reuse

When a statement times out, the PostgreSQL transaction enters a failed state until rollback. Retrying SQL statements inside the same aborted transaction always fails. Roll back and open a fresh transaction.

### 25.2. Commit Timeouts Carry Ambiguous Outcomes

The client sends `COMMIT` and loses the connection before receiving confirmation. The server may have committed or rolled back. Never blindly retry the entire business action with a new ID. Query on a fresh connection using the unique operation key/ledger to determine outcome; if still uncertain, invoke reconciliation.

### 25.3. Testing with PostgreSQL Testcontainers

Set short session `statement_timeout`/`lock_timeout` values in tests, hold a row lock in Transaction A, attempt an update in Transaction B, and assert the exact `SQLSTATE` and rollback. Then verify the retry facade opens a fresh transaction. Always bound waits and release locks/barriers in `finally`.

## 26. Timeouts and Retries for HTTP Streaming and Uploads

Long uploads/downloads cannot rely on a simple response timeout assuming nothing happened on the server. Distinguish:

- Connect timeout before upload begins.
- Write timeout while sending request body (client-dependent).
- Server idle/read timeout.
- Overall transfer deadline.
- Storage provider multipart upload timeout.
- Completion/commit acknowledgement timeout.

### 26.1. Upload Retries Require Resumability and Idempotency

If a 500 MB upload times out at 490 MB, restarting from byte 0 wastes bandwidth and repeating the same request may overwrite or duplicate objects. Use multipart upload session IDs, part numbers/checksums, completion tokens, and orphan cleanup. Test interrupting individual parts, retrying the right part, completing once, and never publishing partial objects.

### 26.2. Never Retry a POST Stream with a Non-Replayable Body

An `InputStream` can be read once. Retrying a wrapper over an already-exhausted stream sends an empty or truncated body. Use replayable sources (bounded files/byte sources), reopen streams per attempt, or adopt resumable protocols. Never buffer huge files into heap solely to support retries.

### 26.3. Testing Upload Timeouts with Storage State

Use an HTTP test server or Toxiproxy to delay/close the response right after the server persists the object. After timeout, query storage/metadata independently; assert the operation key stayed stable and recovery created no duplicate object. Mocking an exception never proves remote commit occurred.

## 27. Timeouts and Retries for Messaging Producers and Consumers

Kafka producer `delivery.timeout.ms`, `request.timeout.ms`, `max.block.ms`, and retry settings control different parts of the send pipeline. `future.get(timeout)` bounds only **caller wait time**; it never retracts appended records or rolls back broker writes.

RabbitMQ publisher confirms and consumer acknowledgements are likewise distinct boundaries. Lost publisher confirms after broker acceptance can cause producer republishes; lost consumer acks after DB commit cause redelivery.

### 27.1. Producer Retries vs. Application Retries

Kafka producers perform internal protocol retries; `enable.idempotence` deduplicates producer retries within protocol guarantees. However, if the application calls `send()` again with a new logical event, that counts as a brand-new publish. Stable event IDs and outbox state remain essential.

### 27.2. Consumer Retry Counts vs. Total Delivery Budget

A consumer may retry inline 3 times before sending to a DLT; a restart mid-flight can trigger fresh broker redeliveries if retry counts live only in memory. Track max deliveries on the **logical message**, storing attempt metadata in headers, retry topics, or DB ledgers across restarts.

### 27.3. Never Sleep Long Inside Consumer Listener Threads

Long backoff sleeps on listener threads starve polling, breach `max.poll.interval.ms`, trigger group rebalances, and crush throughput. Prefer retry topics/delayed queues or controlled pause/resume. Test rebalances and duplicate deliveries under slow workers.

### 27.4. DLT After Exhaustion Is Not Success

Moving a message to a DLT puts the workflow in `FAILED` or `NEEDS_REVIEW`, not `COMPLETED`. Verify attempt counts, DLT record contents, and durable status—then test manual replay preserving a stable operation key.

## 28. Deterministic Retry Testing with JUnit 5

Retry tests should verify **invocation count**, **error classification**, **computed delays**, **deadline cutoffs**, and **final side effects**—without waiting on real backoff sleeps for every case.

### 28.1. Testing `maxAttempts` and Retry Counts

```java
@Test
void retriesTransientFailureUpToThreeTotalAttempts()
        throws Exception {
    AtomicInteger calls = new AtomicInteger();
    RecordingSleeper sleeper = new RecordingSleeper();
    FakeTicker ticker = new FakeTicker();

    Attempt<String> operation = timeout -> {
        int call = calls.incrementAndGet();
        if (call < 3) {
            throw new TransientPaymentException("temporary");
        }
        return "charged";
    };

    String result = retryExecutor(sleeper, ticker)
        .execute(operation);

    assertThat(result).isEqualTo("charged");
    assertThat(calls).hasValue(3);
    assertThat(sleeper.delays())
        .containsExactly(
            Duration.ofMillis(100),
            Duration.ofMillis(200)
        );
}
```

`FakeTicker`, `retryExecutor`, and `TransientPaymentException` are test helpers matching earlier samples. This test verifies 3 **total attempts** (2 retries). Because `RecordingSleeper` does not sleep, advance the fake ticker if testing elapsed time.

### 28.2. Permanent Errors Execute Only Once

```java
@Test
void doesNotRetryInvalidPaymentCommand() {
    AtomicInteger calls = new AtomicInteger();

    assertThatThrownBy(() ->
        retryExecutor().execute(timeout -> {
            calls.incrementAndGet();
            throw new InvalidPaymentCommandException();
        })
    ).isInstanceOf(InvalidPaymentCommandException.class);

    assertThat(calls).hasValue(1);
}
```

This verifies the classifier **ignores** permanent errors. If the classifier wrongly retries every exception, `calls` exceeds 1.

### 28.3. Deadlines Halt Execution Before Attempts Exhaust

A fake operation advances the ticker 450 ms per attempt under a 1-second budget:

```java
@Test
void doesNotStartAttemptWhenRemainingBudgetIsTooSmall() {
    FakeTicker ticker = new FakeTicker();
    AtomicInteger calls = new AtomicInteger();

    assertThatThrownBy(() ->
        retryExecutor(ticker).execute(timeout -> {
            calls.incrementAndGet();
            ticker.advance(Duration.ofMillis(450));
            throw new TransientPaymentException();
        })
    ).isInstanceOf(RetryDeadlineExceededException.class);

    assertThat(calls.get()).isEqualTo(2);
}
```

Getting 2 calls depends on the policy's exact minimum attempt budget and backoff fixture. Always compute your policy's timeline when writing real tests rather than hardcoding 2 blindly.

### 28.4. Testing Jitter by Range, Not Fixed Random Numbers

With full jitter capped at 400 ms:

```java
for (int i = 0; i < 100; i++) {
    Duration delay = strategy.nextDelay(3);
    assertThat(delay).isBetween(
        Duration.ZERO,
        Duration.ofMillis(400)
    );
}
```

When injecting a seeded random source, you can assert deterministic sequences for that implementation. Never gate CI on seed-sensitive statistical distribution tests; verify range invariants and test logic separately.

### 28.5. Testing `Retry-After` Parsing

Use a fixed `Clock` for HTTP-dates:

- Valid delta-seconds `Retry-After: 2` → 2-second duration.
- Future HTTP-date → remaining duration.
- Past date → zero/invalid per contract.
- Negative, overflow, whitespace/malformed strings → bounded fallback.
- Server minimum exceeding remaining deadline → never retry early.

Assert parsed durations and decisions without sleeping 2 seconds.

## 29. Testing Time and Deadlines Without `Thread.sleep`

A clean test harness separates:

| Component | Production | Test |
| --- | --- | --- |
| Ticker | `System.nanoTime()` | Fake monotonic ticker |
| Sleeper | `Thread.sleep`/scheduled delay | Recording/advancing sleeper |
| Random | Policy random source | Seeded random |
| Wall clock | `Clock.systemUTC()` | `Clock.fixed` |
| HTTP client | Real client | WireMock/server/Toxiproxy |
| DB | PostgreSQL | PostgreSQL Testcontainer |

### 29.1. Illustrative `FakeTicker`

```java
final class FakeTicker implements NanoTicker {
    private final AtomicLong nanos = new AtomicLong();

    @Override
    public long read() {
        return nanos.get();
    }

    void advance(Duration duration) {
        nanos.addAndGet(duration.toNanos());
    }
}
```

In deterministic tests, either the fake operation or the fake sleeper can advance the ticker. If the sleeper records durations without advancing the ticker, elapsed budget fails to grow during "sleep"; if both advance it, time double-counts. Assign one clear owner for advancing virtual time.

### 29.2. Awaitility for Real Async State

Bounded Awaitility polling fits real background threads and external processes, though it does not replace fake time for backoff math. Avoid long `pollDelay` intervals tied to cron ticks; prefer completion signals or durable conditions.

### 29.3. Test Timeouts Must Also Be Bounded

JUnit `@Timeout(5)` keeps the suite from hanging, not as a substitute for production operation deadlines. Verify a 1-second deadline instantaneously via fake ticker, then verify real client timeouts in a focused socket/DB test. Never use test-runner timeouts in place of retry configuration.

## 30. WireMock: Checking HTTP Attempts and `Retry-After` Over Sockets

WireMock integration test verifying real requests through the HTTP client and retry interceptor:

```java
@SpringBootTest
@AutoConfigureWireMock(port = 0)
class PaymentRetryHttpIT {

    @Autowired PaymentGateway paymentGateway;

    @Test
    void retries503AndSucceedsWithinPolicy() {
        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs(Scenario.STARTED)
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("second"));

        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs("second")
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("third"));

        stubFor(post(urlEqualTo("/charges"))
            .inScenario("payment-retry")
            .whenScenarioStateIs("third")
            .willReturn(aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"providerChargeId":"ch_test_1",
                     "status":"ACCEPTED"}
                    """)));

        PaymentResult result = paymentGateway.charge(
            testCommandWithIdempotencyKey("pay-op-82")
        );

        assertThat(result.status()).isEqualTo("ACCEPTED");
        verify(3, postRequestedFor(urlEqualTo("/charges"))
            .withHeader(
                "Idempotency-Key",
                equalTo("pay-op-82")
            ));
    }
}
```

This is a WireMock Spring Boot integration skeleton; ensure compatible dependency/starter versions, dynamic base URL wiring, and real app DTOs. WireMock scenarios order sequential responses; if retries are async, await completion per your API. This test verifies HTTP calls to the stub, **not a real provider charge**.

### 30.1. Testing Non-Retry of 400

Stub a 400 validation response, invoke the gateway, assert the exception/domain mapping, and verify exactly one request. If code accidentally retries 400, this test catches request amplification.

### 30.2. Testing 429 `Retry-After`

Stub 429 with `Retry-After`, then 201. Test decision logic with fixed clocks and fake sleepers; in HTTP integration tests, use small millisecond/second delays with tolerance and check request timestamps rather than asserting exact millisecond wall-clock intervals in CI.

### 30.3. Testing Timeout After Provider Side Effect

WireMock can delay responses after receipt, yet to prove **the provider committed the charge before losing the response**, use a stateful test provider/HTTP server persisting a ledger before delaying/closing the socket. After retry, assert one ledger entry per idempotency key and retrieval of the saved result.

## 31. PostgreSQL Testcontainers: Transaction Retries and Unknown Commit Outcomes

Use real PostgreSQL when tests depend on `SQLSTATE`, locking, transaction rollbacks, unique constraints, and commit visibility.

### 31.1. Deadlock/Serialization Integration Test

Setup:

1. Start PostgreSQL Testcontainer and apply migrations.
2. Seed two rows A and B.
3. Transaction 1 locks A, then waits on a barrier.
4. Transaction 2 locks B, then waits on the barrier.
5. Release both so each tries to update the other row, creating a deterministic opposite-order deadlock.
6. PostgreSQL picks a victim; catch the matching `SQLSTATE`.
7. Facade retries in a fresh transaction; assert final invariants and committed effect count.

Use bounded waits so threads never deadlock the test runner; release barriers and roll back connections in `finally`.

### 31.2. Connection Loss at Commit

This is hard to control cleanly: the connection drops after the server receives `COMMIT` but before the client receives the reply. Toxiproxy/network faults and DB logs/ledgers help if gated at the right checkpoint. Tests must **read by operation key on a fresh connection** to check whether commit happened rather than just asserting a client exception.

### 31.3. Fresh Transaction per Attempt

Record a test probe `transactionId` or transaction-bound connection identity if needed to prove each retry runs inside a fresh transaction. Verify via committed PostgreSQL rows and lock release, ensuring transactions never remain open during backoff.

## 32. Kafka Testcontainers: Delivery Retries, Offsets, and Deadlines

A consumer integration test publishes event E with a stable `eventId`/operation key, makes the listener fail transiently at first, observes the retry policy or retry topic/DLT, restarts the consumer where relevant, and asserts inbox/business state and committed group offsets per contract.

### 32.1. Inline Retries vs. Retry Topics

Inline retries block the partition/consumer thread during backoff; retry topics/delayed retries free the consumer for other partitions at the cost of changing ordering semantics. Test your real architecture—never put `Thread.sleep` in a listener and claim retry-topic semantics are verified.

### 32.2. Message Deadlines Across Restarts

Carry UTC `deadlineAt` in the payload; after restart, workers compute remaining time from wall-clock policy rather than an old process's monotonic counter. Advance a fake business clock or seed a past `deadlineAt` fixture, asserting the provider is not called and terminal/reconciliation state updates cleanly.

### 32.3. DLT and Max Deliveries

Make a listener fail continuously, assert bounded attempts, and confirm the record lands in the DLT per policy. Then confirm a healthy subsequent event still processes. If the error handler commits offsets on recovery, inspect committed offsets; with retry topics, inspect original/retry topics and headers. Never claim "max 3 attempts" if broker redeliveries after restarts add unmeasured attempts.

## 33. Toxiproxy and Transport Faults: Timeouts Can Follow Side Effects

```mermaid
sequenceDiagram
    participant O as Order service
    participant X as Toxiproxy
    participant P as Stateful test provider
    O->>X: POST charge with key K
    X->>P: Forward request
    P->>P: Persist one charge for K
    P--xX: Response delayed/lost
    X--xO: Client timeout
    Note over O: Outcome unknown
    O->>X: Retry POST with same key K
    X->>P: Forward same logical operation
    P-->>X: Return existing charge result
    X-->>O: 200/201 result
```

### 33.1. The Proxy Must Sit on the Data Path

Verify the client connects to the proxy endpoint rather than bypassing directly. Check proxy metrics/connection counts and resolved client URLs.

### 33.2. Lost Response Tests Differ from Connect Refused Tests

- Connect refused before request: provider proves no request arrived.
- Request forwarded, provider commits, response lost: ambiguous outcome.
- Provider returns 503 before side effect: transient response per contract.

Never substitute a single 503 stub for all three cases.

### 33.3. Fault Injection Needs a Checkpoint

To prove the provider committed before timeout, have the test provider signal after ledger commit and before sending the response; JUnit triggers the proxy cut/delay on that signal. Never use `Thread.sleep(300)` to guess the request arrived.

### 33.4. Proxy Cleanup

Reset toxics/connection faults in `finally`; client connections may need closing/recreating after recovery. Scope proxies per test or test namespace so shared suites are never cut.

## 34. Testing Total End-to-End Completion Time

Tests must track the breakdown:

```text
API ingress                  t =   0 ms
Authentication / validation t =  80 ms
Queue wait                  t = 120 ms
Payment attempt 1           t = 500 ms
Backoff                     t = 100 ms
Payment attempt 2           t = 350 ms
DB commit + response        t = 120 ms
Total                       t = 1270 ms
```

Illustrative timeline. Under a 1-second SLO, even a successful retry is a **deadline violation**. Never celebrate "retry succeeded" while ignoring how long the caller actually waited.

### 34.1. Measure Elapsed Time with Monotonic Tickers

```java
long started = System.nanoTime();
try {
    return paymentGateway.charge(command);
} finally {
    long elapsedNanos = System.nanoTime() - started;
    metrics.recordOperationDuration(elapsedNanos);
}
```

This measures elapsed time inside one process. Across async boundaries or separate workers, use trace/correlation IDs and UTC timestamps while accounting for clock skew—never subtract raw `nanoTime` across different machines.

### 34.2. Queueing Counts Against the SLO

A request can sit 800 ms in an executor queue before running a 500 ms retry loop. If the deadline starts at ingress, a 500 ms retry budget does not protect a 1.3-second total. Propagate absolute deadlines/remaining budgets to workers and check them before starting.

### 34.3. Async Acceptance SLA vs. Completion SLA

Returning `202` in 50 ms while a background workflow takes 3 minutes may fit an async contract. Measure separately:

- Request acceptance latency.
- Queue age.
- Processing duration.
- Retry/backoff duration.
- End-to-end operation completion latency.
- Age of unfinished / overdue operations.

Never use HTTP response latency to report that a background retry job finished.

## 35. Retry Budgets in Multi-Tier Systems

Suppose API Gateway, Order, Payment, and provider SDK all retry. To prevent amplification:

1. Designate **one owner** for retry policy at each dependency boundary.
2. Account for hidden SDK/driver retries.
3. Propagate one shared deadline or remaining budget.
4. Never reset `maxAttempts` at each hop for the same logical operation.
5. Maintain service/dependency-wide retry budgets to shed load during widespread outages.
6. Pair with circuit breakers and load shedding when dependencies fail to recover.

### 35.1. Cross-Layer Budget Example

```text
Client deadline:                 2000 ms
Gateway/authentication reserve:   200 ms
Order local work reserve:         150 ms
Payment total budget:            1400 ms
Response/cleanup reserve:         250 ms
```

Payment must not consume 2 seconds simply because that is an HTTP client's default timeout. If Order also calls Fraud after Payment, allocate budgets across both. Calibrate numbers from latency SLOs and real measurements.

### 35.2. Token-Bucket Retry Budgets

A service grants e.g. 100 retry tokens/minute for Payment Provider. Each retry spends one token; initial calls do not. When tokens run out, fail fast or defer to a durable queue per business contract.

Token bucket tests must verify:

- Token counts never go negative under concurrent callers.
- Refills track monotonic time.
- Zero tokens block new outbound retry requests.
- Refill/clock advance works accurately.
- State scope matches design (per-instance vs. distributed).

If the token bucket lives in Redis, test with a Redis Testcontainer or real store; an in-memory unit test cannot prove shared quotas across replicas.

### 35.3. Budgets Must Not Reset Behind Hidden Client SDK Retries

If an adapter calls an SDK with internal retries, the outer retry loop misses those requests. Disable/configure internal retries explicitly or factor the worst-case multiplier into budgets. Counting real requests in WireMock catches hidden retries immediately.

## 36. Retry Classification for Payment Provider: Decision Table

| Failure | Re-Attempt? | Conditions |
| --- | --- | --- |
| Temporary DNS failure before connect | Possible | Deadline remains, classified transient |
| TCP connect refused | Possible | Provider never received request, budget remains |
| Invalid TLS certificate | No | Configuration/security error |
| HTTP 400 invalid card payload | No | Fix request |
| HTTP 401 expired token | Separate refresh flow | Bounded refresh, never loop bad credentials |
| HTTP 403 merchant disabled | No | Operator/config intervention |
| HTTP 404 endpoint/resource absent | Usually no | Retry only if provisioning contract defines eventual readiness |
| HTTP 409 duplicate idempotency key | Query/replay result | Per provider semantics |
| HTTP 422 declined/invalid business data | No | Business outcome, not transient |
| HTTP 429 | Possible | Honor `Retry-After` and provider quota |
| HTTP 500 | Possible | Provider contract + idempotency |
| HTTP 502/503/504 | Possible | Deadline remains, stable key |
| Read timeout after POST | Unknown | Query/retry with same idempotency key |
| Caller cancellation | No | Stop local work, reconcile side effects if needed |
| Connection pool exhausted | Usually fail/backpressure | Fix resource leaks/capacity; retries worsen load |

### 36.1. Binding Idempotency Keys to Payload Identity

Providers reject requests when the same idempotency key carries a modified body. Test:

- Same key + same logical payload → same result.
- Same key + changed amount/currency → conflict per contract.
- Retries for one order/payment operation preserve the key.
- Two distinct logical payments never accidentally share a key.
- Keys have retention/expiry policies; retrying after provider expiry requires reconciliation.

### 36.2. Never Generate New Keys Inside the Retry Callback

Anti-pattern:

```java
retry.executeSupplier(() ->
    paymentClient.charge(
        command.withIdempotencyKey(UUID.randomUUID().toString())
    )
);
```

Each attempt turns into a distinct logical charge. Generate the operation key **before** entering the retry loop and keep it fixed across every attempt. Only a brand-new logical payment from a caller warrants a new key.

## 37. Integration Testing with Resilience4j and Spring TestContext

Test contexts should load **application-identical retry configuration**, never swapping in softer test policies while claiming production behavior is verified.

### 37.1. Verify Effective Configuration

- Load an integration profile with explicit retry settings.
- Inject the real `Retry` instance/registry or gateway bean.
- Verify max attempts, exception classifiers, wait/backoff, and event publishers for your version.
- Confirm no hidden auto-retries exist in lower layers outside the policy under test.
- Configure per-attempt HTTP timeouts and total deadlines separately.

### 37.2. Testing Proxy Annotations

When using `@Retryable` or Resilience4j annotations:

1. Obtain the bean from the Spring context.
2. Call its public method through the proxy just like production callers.
3. Never construct the class via `new PaymentGateway(...)` when testing AOP.
4. Never call via `this` inside the same bean expecting proxy interception.
5. Count real requests on an HTTP stub.

### 37.3. Inspecting Retry Events

Subscribe to the event publisher to capture:

```text
attempt 1 -> error: 503
retry event -> wait: 100 ms
attempt 2 -> error: 503
retry event -> wait: 200 ms
attempt 3 -> success
```

Event payload APIs vary by version; never rely on parsing log text strings to count attempts. Use typed events/metrics and cross-check the request journal.

### 37.4. Order of Retry + CircuitBreaker

Write focused tests for decorator ordering:

- `CircuitBreaker` outside `Retry` may record **one failed logical call** after all retries exhaust.
- `Retry` outside `CircuitBreaker` invokes the breaker on each attempt; once OPEN, remaining attempts fail fast.

Exact behavior depends on decorator composition. Test actual ordering instead of inferring from annotation order on methods.

## 38. Ensuring Retries Do Not Hold Resources Too Long

Retries can leak or pin:

- HTTP connection pool slots.
- DB connections / row locks.
- Executor threads.
- Semaphore bulkhead permits.
- Kafka consumer threads / partition ownership.
- File handles / stream buffers.

### 38.1. Backoff Must Happen Outside DB Transactions

Holding a transaction open during a 1-second sleep pins locks and connections. DB retry structure:

```text
attempt 1:
  begin tx -> query/update -> deadlock -> rollback -> close
backoff outside tx
attempt 2:
  begin fresh tx -> query/update -> commit -> close
```

Tests verify connections and locks are released before backoff begins. Keeping the old transaction open blocks other transactions and triggers cascading deadlocks.

### 38.2. Bulkhead Permits During Backoff

If a semaphore permit stays acquired across the entire retry loop, sleeping requests hold permits while idle. If permits should guard individual attempts, acquire/release around each call; other policies intentionally bound total concurrent logical operations. Choose explicitly and test peak active calls.

### 38.3. `Thread.sleep` vs. Virtual Threads

Virtual threads make blocking waits cheaper on thread memory, yet do not make DB connections, row locks, or provider capacity infinite. Retries must still stay bounded and release scarce resources during backoff.

### 38.4. Cancellation and Cleanup

When the deadline expires or the caller cancels:

- Stop scheduling new attempts.
- Interrupt/cancel local waits where possible.
- Close request/body streams and release permits.
- Roll back uncommitted local transactions.
- Record unknown external outcomes and reconcile.

Test cancellation across phases: before connect, mid-body, during backoff, after provider commit before response, and after local DB commit.

## 39. Observability: Measuring Attempts, Elapsed Time, and Stop Reasons

Structured log/metrics for a logical operation might record:

```text
operationId          = pay-op-82
dependency           = payment-provider
attempt              = 2
maxAttempts          = 3
retryReason          = HTTP_503
backoffMs            = 187
attemptTimeoutMs     = 400
remainingBudgetMs    = 910
elapsedMs            = 690
deadlineOutcome      = ACTIVE
idempotencyKeyHash   = 8af2...
finalOutcome         = SUCCESS
```

Values are illustrative. Never log raw idempotency keys if they correlate to sensitive payloads; use hashes or short correlation tokens. Never place high-cardinality `operationId` or user IDs into metric labels; keep per-operation details in logs/traces.

### 39.1. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `retry_attempts_total` | Count calls/retries by dependency and outcome |
| `retry_exhausted_total` | Policy exhausted max attempts |
| `retry_deadline_exceeded_total` | Total budget expired |
| `retry_delay_seconds` | Backoff distribution |
| `dependency_request_duration_seconds` | Per-attempt latency |
| `operation_total_duration_seconds` | End-to-end duration |
| `retry_budget_exhausted_total` | Retry tokens depleted |
| `circuit_breaker_state` | Open/half-open/closed state |
| `in_flight_requests` | Concurrency/bulkhead pressure |

### 39.2. Keep `attempt_count` and `retry_count` Consistent

If `retry_attempts_total` counts the initial call while dashboards read it as retries-only, data is misread. Define explicitly:

```text
attempt_count = 3
retry_count   = 2
```

In distributed traces, a logical operation span holds child spans for each attempt; use consistent 1-based or 0-based attempt indices.

### 39.3. Final Stop Reason Differs from Intermediate Errors

An operation can see 503, 503, then succeed: final outcome is `SUCCESS` with `retry_count=2`. When attempts exhaust, the final error is the last transient failure; when the deadline stops the next attempt, the stop reason is `DEADLINE_EXCEEDED` carrying the last cause. Preserve both **last dependency failure** and **policy stop reason**.

## 40. Diagnosing Failed Retry Tests

```mermaid
flowchart TD
    A["Operation misses budget"] --> B{"Actual request count?"}
    B -->|More than policy| C["Nested retries, proxy/AOP, SDK retries, duplicate triggers"]
    B -->|Fewer than policy| D["Classifier, deadline, cancellation, dispatch skipped"]
    B -->|Exact| E{"Reached success/terminal state?"}
    E -->|No| F["Per-attempt timeout, dependency down, Retry-After"]
    E -->|Yes| G{"Total elapsed exceeded deadline?"}
    G -->|Yes| H["Queue wait, backoff, timeout layering, ineffective cancel"]
    G -->|No| I{"Exactly one side effect?"}
    I -->|No| J["Idempotency key, unknown outcome, DB/outbox/provider"]
    I -->|Yes| K["PASS within test scope"]
```

### A. More Requests Than `maxAttempts`

A call occurred outside the retry wrapper, the SDK has transparent retries, a gateway retried further, or the test counted health-check requests. Filter the request journal by correlation ID and inspect effective config across every layer.

### B. Only One Request Despite Provider 503

Classifier missed the exception/status; retry advice wasn't enabled or caller bypassed Spring proxy; deadline expired before backoff; request was cancelled. Check typed retry events, bean proxies, exception mapping, and remaining budget.

### C. Retry Loop Test Never Advances Deadline

Fake sleeper recorded delays without advancing fake ticker, leaving elapsed at 0—or both operation and sleeper advanced the ticker, doubling elapsed time. Assign a single owner to virtual time.

### D. Operation Finishes Past Deadline

Attempt timeout wasn't clamped to remaining budget, pool queue wait wasn't subtracted from deadline, cancellation didn't propagate, or an outer wrapper reset the deadline per attempt. Trace each phase and verify no attempt started past deadline.

### E. Retrying 400/401/403 Repeatedly

Classifier too broad, infinite auth-refresh loop, or nested wrappers. Add negative tests for permanent failures and assert call counts at the real boundary.

### F. Double Charge Despite Client Timeout

Idempotency key generated inside the callback per attempt, provider doesn't support keys, retention expired, payload mutated between retries, or stub is stateless. Use a stateful provider ledger and stable operation identity.

### G. DB Retry Keeps Connections/Locks Held

Backoff slept inside `@Transactional`, self-invocation broke transaction boundaries, or rollback didn't finish. Separate the retry facade from the transactional bean and verify lock/connection release.

### H. 429 Retries Earlier Than `Retry-After`

Full jitter sampled from zero instead of after the server minimum, HTTP-date parsed with a skewed clock, or local cap shrunk below the minimum. Unit-test parser and decision math with a fixed clock.

### I. Exhausted Attempts Yet Job Retries Minutes Later

Messaging redelivery, scheduled retry table, or outer layer holds its own budget. Define max attempts per **logical operation** and persist attempt counts across restarts.

### J. Circuit Breaker OPEN Yet Requests Continue

Decorator ordering invokes the breaker per retry, breaker scope differs from instance, or another client bypasses the breaker. Test per-instance vs. distributed semantics and check the request journal.

### K. CI Occasionally Exceeds Deadlines

Queueing, connection pools, GC, Docker startup, thread contention, and real-time backoff fluctuate. Separate deterministic policy unit tests from socket integration tests with margins.

### L. Kafka Consumer Exceeds Max Deliveries After Restart

Retry counter kept in memory only, broker redelivery counted separately, error handler altered flow, or retry topics dropped headers. Persist delivery attempt metadata durably and test real restarts.

## 41. Test Scenario Matrix for Attempt and Total-Time Bounds

| Code | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `ATT01` | Max attempts = 3 | Three transient failures | 3 total calls, 2 retries then stop |
| `ATT02` | Attempt 1 succeeds | Execute | Exactly 1 call |
| `ATT03` | Two fails, 3rd succeeds | Execute | Success, exactly 3 calls |
| `ATT04` | Permanent 400 | Execute | 1 call, no retry |
| `ATT05` | 401 invalid credential | Execute | No infinite refresh/retry |
| `ATT06` | 429 with `Retry-After` | Execute | Retry no earlier than minimum |
| `ATT07` | 503 transient | Execute | Retries per policy |
| `ATT08` | 501 permanent | Execute | No retry |
| `ATT09` | Socket connect refused | Execute | Bounded retry if classifier allows |
| `ATT10` | Read timeout after POST | Retry | Stable idempotency/reconciliation |
| `ATT11` | Caller interrupted | Execute | Stop, preserve interrupt |
| `ATT12` | Caller cancelled | During backoff | No next attempt |
| `TIME01` | Total budget 1 s | Attempt takes 450 ms | Remaining updated accurately |
| `TIME02` | Remaining below minimum | Next attempt | Not started |
| `TIME03` | Backoff >= remaining | Retry decision | Deadline exceeded |
| `TIME04` | Sleeper oversleeps | Wakes past deadline | No new attempt |
| `TIME05` | Queue consumes 300 ms | Start operation | Remaining budget reduced |
| `TIME06` | Child called after parent spent time | Propagate deadline | Child gets remaining only |
| `TIME07` | Wall clock jumps backward | Measure elapsed | Monotonic deadline unaffected |
| `TIME08` | HTTP-date `Retry-After` | Fixed wall `Clock` | Duration computed accurately |
| `BACK01` | Exponential base 100 ms | Retry sequence | 100/200/400 then cap |
| `BACK02` | Backoff hits cap | Further retries | Delay never exceeds cap |
| `BACK03` | Full jitter | Generate delays | All delays in `[0, cap]` |
| `BACK04` | Seeded random | Generate sequence | Deterministic test sequence |
| `BACK05` | `Retry-After` > local backoff | Choose delay | Server minimum honored |
| `BACK06` | `Retry-After` > deadline | Choose delay | No early retry; return/enqueue |
| `BACK07` | Invalid/overflow `Retry-After` | Parse | Safe fallback/reject policy |
| `BUD01` | Three retry layers | Run operation | Worst-case multiplication detected |
| `BUD02` | Retry token bucket full | Concurrent requests | Budget consumed atomically |
| `BUD03` | Retry budget empty | New failure | Fail fast/queue per policy |
| `BUD04` | SDK retries enabled | WireMock counts requests | Hidden retries included |
| `BUD05` | Dependency outage | Many callers | Jitter/budget caps amplification |
| `CB01` | Breaker closed | Failures exceed threshold | Opens |
| `CB02` | Breaker open | New operation | Fails fast, zero HTTP requests |
| `CB03` | Half-open | Probe succeeds/fails | Closes/reopens per policy |
| `CB04` | Retry + breaker composed | Run failures | Decorator order verified |
| `HTTP01` | WireMock 503, 503, 201 | POST with key K | 3 requests, same key/body |
| `HTTP02` | WireMock 400 | POST | One request only |
| `HTTP03` | WireMock 429 `Retry-After` | POST | Delay policy honored |
| `HTTP04` | Provider commits, response lost | Retry same key | One provider ledger effect |
| `HTTP05` | Connection refused | Retry | Bounded connect attempts |
| `HTTP06` | Client deadline 1 s | Provider delayed | No attempt past deadline |
| `DB01` | PostgreSQL deadlock | Transaction retry | Fresh transaction, one final effect |
| `DB02` | Serialization failure | Retry | Transaction rerun |
| `DB03` | Unique violation | Classify | No blind retry |
| `DB04` | Connection lost at COMMIT | Reconcile | Operation key resolves outcome |
| `DB05` | Query timeout | Retry | Roll back old transaction first |
| `MSG01` | Kafka consumer transient error | Retry inline | Bounded attempts |
| `MSG02` | Crash after DB commit | Redelivery | Inbox dedupes, one business effect |
| `MSG03` | Retry topic configured | Delay then consume | Header/attempt state retained |
| `MSG04` | Max deliveries exhausted | Poison event | DLT, durable FAILED/REVIEW |
| `MSG05` | Consumer restarts | Event redelivered | Attempt budget not silently reset |
| `AMQP01` | RabbitMQ unacked delivery | Channel closes | Redelivery count/idempotency |
| `AMQP02` | Retry queue TTL | Message delayed | Total deadline/TTL policy |
| `ASYNC01` | Deadline persisted in message | Worker restarts | Remaining time not reset |
| `ASYNC02` | `next_attempt_at` in future | Trigger worker | Not picked up early |
| `ASYNC03` | Operation deadline passed | Scheduled retry | Terminal/reconcile, no remote call |
| `ASYNC04` | Job accepted with 202 | Poll run status | Acceptance != completion |
| `CI01` | Fake sleeper | Retry tests | No long real sleeps |
| `CI02` | Parallel tests | Shared retry config | No shared mutable ticker/random |
| `CI03` | Fault test fails mid-run | Teardown | Proxies/futures/connections cleaned |
| `CI04` | Slow Testcontainers startup | Readiness | Separate from operation budget |
| `CI05` | Spring cached context | Retry beans/config | Effective config not stale |

### 41.1. Choosing Suites by Cost

- **Unit/policy:** classifiers, max attempts, backoff, jitter, `Retry-After` parser, deadline math.
- **Spring TestContext:** proxies/AOP, effective config, event listeners, decorator order.
- **WireMock HTTP IT:** status classification, request counts, stable keys/bodies, response delays.
- **PostgreSQL Testcontainers:** deadlocks, `SQLSTATE`, transaction boundaries, unknown commit reconciliation.
- **Kafka/RabbitMQ Testcontainers:** delivery, offsets/acks, retry topics/queues, DLT, restarts.
- **Toxiproxy/stateful provider:** lost responses after side effects, connection resets, recovery.
- **CI stress smoke:** retry budgets/concurrency, cleanup, zero hidden nested retries.

You don't need to run the entire fault matrix on every pull request if cost is high; run critical paths on PRs and full stress/recovery suites on a suitable cadence. Just never use unit tests as proof of real network retries.

## 42. Ordered Hands-On Exercises

### Exercise A — `maxAttempts` and Classification

**Goal:** verify call counts and retry criteria.

1. Create a retry executor with `maxAttempts=3`.
2. Make attempts 1 and 2 throw a transient exception; attempt 3 succeeds.
3. Assert exactly 3 total calls and 2 retries.
4. Test a permanent validation error and assert only 1 call.
5. Test caller interrupt/cancel and assert no further retries occur.
6. Document whether your framework counts the initial attempt or retries only.

**Acceptance:** never retry all exceptions; `maxAttempts` semantics match contract.

### Exercise B — Backoff, Caps, and Jitter

**Goal:** deterministic timing policy tests.

- Configure initial 100 ms, multiplier 2, cap 800 ms.
- Assert base delays 100/200/400/800/800.
- Add full jitter with a seeded random source and assert range `[0, cap]`.
- Parse `Retry-After` delta seconds and HTTP-dates.
- When `Retry-After` exceeds deadline, assert no retry occurs before server minimum.
- Use fake sleepers/tickers rather than waiting on wall clocks.

**Acceptance:** backoff non-negative, never exceeds cap, jitter never breaks `Retry-After`.

### Exercise C — Total Deadline and Per-Attempt Timeout

**Goal:** never start attempts past budget.

1. Set total budget 1.5 seconds, per-attempt timeout 500 ms.
2. Each fake attempt advances the ticker 400 ms then fails transiently.
3. Backoff is 100 ms then 200 ms.
4. Assert remaining budget after each attempt and backoff.
5. Once remaining drops below minimum useful attempt, assert execution stops before the next call.
6. Simulate sleeper oversleep to verify deadline re-checking.
7. Verify deadlines are not reset when a wrapper invokes a child service.

**Acceptance:** total elapsed logic includes backoff and queueing; zero attempts start past deadline.

### Exercise D — HTTP Provider 503 and `Retry-After`

**Goal:** verify real HTTP requests and retry classifiers.

1. Start WireMock on a dynamic port.
2. Stub `503, 503, 201`; call `PaymentGateway` via the Spring bean.
3. Verify exactly 3 HTTP requests.
4. Verify the same idempotency key and body across every attempt.
5. Stub 400 and verify only one request.
6. Stub 429 with `Retry-After` and verify policy doesn't retry early.
7. Set a small total deadline, stub a response delay exceeding budget, and verify no extra attempt starts.

**Acceptance:** Spring proxy/config takes effect and request counts match policy.

### Exercise E — Timeout After Provider Commit

**Goal:** prove ambiguous outcomes do not duplicate charges.

1. Build a stateful HTTP test provider with a charges table/ledger keyed by idempotency key.
2. Provider receives request K, writes charge, and commits.
3. Test server signals a checkpoint post-commit then delays/closes the response.
4. Client times out and retries with the same K.
5. Provider returns the stored result for K.
6. Assert two HTTP requests yet one charge ledger record.
7. Retry the same key with a different amount payload and assert provider conflict per contract.

**Acceptance:** distinguish request counts from business effects; keys stay unchanged across retries.

### Exercise F — PostgreSQL Deadlock and Transaction Retries

**Goal:** retry entire fresh transactions.

- Start PostgreSQL Testcontainer with real schema.
- Create two transactions locking rows in opposite orders.
- Use barriers for a deterministic deadlock.
- Catch `SQLSTATE` and roll back the victim transaction.
- Facade retries via a fresh transactional bean.
- Assert DB invariants, unique outbox event, and lock release.
- Test connection loss at commit using a controlled checkpoint if feasible.

**Acceptance:** never sleep in backoff inside the old transaction and zero double writes.

### Exercise G — Kafka Consumer Retries, Offsets, and DLT

**Goal:** verify bounded delivery retries and recovery after restart.

1. Start Kafka Testcontainer with isolated topic, retry topic, and DLT.
2. Publish an event with a stable ID.
3. Make the listener fail transiently N times then succeed.
4. Assert attempts/headers, DB inbox, and committed offsets.
5. Publish a permanent poison event; assert it reaches DLT after retry budget exhausts.
6. Restart the consumer in a separate scenario; assert attempt state isn't reset improperly.
7. Send a valid event after the poison event and assert partition progress.

**Acceptance:** never conflate broker redelivery with business effects; enforce durable terminal states.

### Exercise H — Retry Budgets and Circuit Breakers

**Goal:** stop retry storms.

- Build a token bucket for a dependency with a small quota.
- Run concurrent callers and verify atomic token consumption.
- Once budget empties, send zero extra HTTP requests.
- Trigger enough failures to open the breaker.
- Assert OPEN state fails fast.
- Advance breaker wait time/test clock per library API and test `HALF_OPEN` probes.
- Combine Retry + CircuitBreaker and measure real request counts and decorator order.

**Acceptance:** calls stop per budget/breaker without retrying OPEN exceptions.

### Exercise I — Cross-Service Deadline Propagation

**Goal:** avoid resetting budgets at every hop.

1. Stand up Gateway, Order, and Payment test HTTP servers.
2. Send a request with a 1.5-second deadline.
3. Gateway consumes part of the budget in auth/queueing.
4. Order forwards remaining budget to Payment.
5. Payment clamps attempt timeouts to remaining budget.
6. Payment exhausts deadline and returns a domain error; upper layers do not retry with a fresh budget.
7. Record trace timestamps/correlation IDs and assert total completion within tolerance.

**Acceptance:** child timeouts never exceed parent deadlines; cancellation propagates where possible.

### Exercise J — Async Retries with Durable Deadlines

**Goal:** survive process restarts.

- Store `operationId`, `attemptCount`, `nextAttemptAt`, `deadlineAt`, and `lastError`.
- Workers claim only due rows with remaining deadline.
- Trigger retries immediately in tests without waiting on scheduler ticks.
- Restart the worker after one failed attempt.
- Assert the deadline did not reset and the idempotency key stayed intact.
- Once exhausted/expired, verify terminal/DLT/reconciliation state.

**Acceptance:** attempt state survives restarts with zero infinite retries.

### Exercise K — CI Nested Retries and Request Amplification

**Goal:** expose hidden retries.

1. Configure gateway/service/client layers matching deployment.
2. Fail the provider long enough for every retry path to fire.
3. Count real calls in WireMock's request journal.
4. Calculate worst-case multiplication.
5. Disable/bound one layer and verify total requests/elapsed time fit inside budget.
6. Run tests in parallel ensuring fake clocks/randoms/sleepers share no mutable state.

**Acceptance:** effective attempts and total elapsed time are measured at the provider boundary, not just an inner counter.

### Self-Check Questions

1. What does `maxAttempts=3` normally mean in total calls and retries?
2. Why doesn't max attempts substitute for a total deadline?
3. Which components belong in the total duration formula?
4. How must per-attempt timeouts be clamped against remaining budget?
5. Why check deadlines before every attempt and after backoff?
6. How do wall clocks and monotonic tickers differ?
7. When can 503 be retried while 400 cannot?
8. Why can a timeout after POST be an ambiguous outcome?
9. Across what scope must an idempotency key stay stable?
10. What problems do exponential backoff caps and jitter solve?
11. Why must full jitter never retry before the `Retry-After` minimum?
12. How can retry amplification multiply calls across layers?
13. How does a retry budget differ from per-request `maxAttempts`?
14. Should an OPEN circuit breaker exception be retried like a 503?
15. Why can sleeping in backoff inside a DB transaction hold locks?
16. What do `SQLSTATE` `40001` and `40P01` typically require retrying?
17. Why does connection loss during `COMMIT` require reconciliation?
18. How does Kafka redelivery differ from inline retries?
19. How must message deadlines be stored to survive process restarts?
20. Does WireMock 503 prove TCP reset or provider commit before response loss?
21. Why must tests count real HTTP requests when SDKs may retry?
22. Does `Future.cancel(true)` roll back remote side effects?
23. Does an API returning `202 Accepted` mean the background job completed?
24. How do you prove a retry budget is shared across multiple replicas?

## 43. Pre-Merge Checklist for Retry Policies

### 43.1. Attempts and Classification

- [ ] Documented clearly whether `maxAttempts` includes the initial call or config uses `maxRetries`.
- [ ] Tests count actual attempts, retries, and requests at the dependency boundary.
- [ ] Only transient errors per provider/database/broker contract are retried.
- [ ] Permanent validation, authorization, config, and business errors are never blindly retried.
- [ ] Ambiguous outcomes are separated from errors guaranteed to occur before request transmission.
- [ ] Cancellation/interruption is never treated as a retryable transient failure.
- [ ] Hidden SDK/HTTP-driver/gateway/outer-service retries are counted in the effective attempt budget.

### 43.2. Backoff, Jitter, and `Retry-After`

- [ ] Backoff defines initial delay, multiplier, max cap, and overflow-safe arithmetic.
- [ ] Jitter stays within valid bounds and supports controllable random sources in tests.
- [ ] `Retry-After` delta-seconds and HTTP-dates parse accurately.
- [ ] Never retries earlier than server minimum when contract requires honoring `Retry-After`.
- [ ] `Retry-After` exceeding synchronous deadline triggers failure/async queueing rather than capping downward.
- [ ] Backoff never holds DB transactions, row locks, or scarce connections unintentionally.

### 43.3. Timeouts and Deadlines

- [ ] Per-attempt timeouts are configured independently.
- [ ] Total deadline / max elapsed time has an explicit start point.
- [ ] Deadlines account for queueing, backoff, attempts, and overhead within SLO scope.
- [ ] Attempt timeouts clamp to remaining budget.
- [ ] No new attempt starts once deadline expires or remaining falls below minimum useful budget.
- [ ] Monotonic tickers measure in-process elapsed durations.
- [ ] Wall clocks/`Clock` are used strictly for timestamps, business deadlines, and HTTP-dates per semantics.
- [ ] Deadlines/remaining budgets propagate across services without resetting full budgets at each hop.
- [ ] Cancellations/interrupts propagate cleanly without being swallowed.
- [ ] Team recognizes client timeouts/future cancellation do not guarantee remote rollback.

### 43.4. Idempotency and Transactions

- [ ] Operation/idempotency keys are generated before the retry loop and stay constant across attempts.
- [ ] Payload identity cannot silently change while reusing an idempotency key.
- [ ] Providers support idempotency/reconciliation contracts when retrying writes.
- [ ] Timeouts after remote commits are treated as unknown outcomes.
- [ ] Database retries roll back the old transaction and run a fresh transaction.
- [ ] Retries never sleep inside transactions or hold row locks.
- [ ] Lost commit acknowledgements reconcile by operation key.
- [ ] Outbox/inbox and unique constraints protect business effects against redelivery.
- [ ] Provider ledgers/state are inspected when exactly-once business effects are required.

### 43.5. Resilience and Messaging

- [ ] Retries do not loop over `CallNotPermittedException` when the circuit breaker is OPEN.
- [ ] Bulkheads, rate limiters, and retry budgets have explicit semantics and concurrency tests.
- [ ] Decorator order is tested whenever combining Retry/CircuitBreaker/TimeLimiter/Bulkhead.
- [ ] Kafka delivery attempts, offset commits, retry topics, and DLTs are properly separated.
- [ ] RabbitMQ unacked/requeue/TTL/DLX behavior is tested per policy.
- [ ] Retry counts/delivery state needing crash survival are persisted durably.
- [ ] Async workflows carry absolute deadlines/`nextAttemptAt` and never reset budgets after restarts.
- [ ] DLT/terminal failures are never reported as business success.

### 43.6. Testing and CI

- [ ] Unit tests use fake tickers/sleepers/randoms without long real sleeps.
- [ ] Spring TestContext tests invoke beans through production proxy paths.
- [ ] WireMock tests count real HTTP requests, bodies, and idempotency headers.
- [ ] PostgreSQL Testcontainers tests verify `SQLSTATE`, transactions, and locks where needed.
- [ ] Kafka/RabbitMQ Testcontainers tests verify delivery, acks, and DLT when in scope.
- [ ] Toxiproxy/stateful providers test faults on the real data path at exact checkpoints.
- [ ] Total-elapsed tests include CI tolerance rather than asserting exact millisecond wall-clock numbers.
- [ ] Fake clocks/tickers/randoms are never shared mutable state across parallel tests.
- [ ] Retry futures, proxy toxics, connections, locks, and latches clean up in `finally`.
- [ ] Testcontainers startup/readiness timeouts are not conflated with operation deadlines.
- [ ] Diagnostics log `operationId`, attempt, `maxAttempts`, remaining budget, backoff, and final stop reason.
- [ ] Logs contain no tokens, card data, raw idempotency secrets, or PII.
- [ ] Test conclusions cover only boundaries genuinely verified.

## 44. Summary

**Bounding attempt counts and total completion time** are twin limits that must be designed together. `maxAttempts` stops infinite loops; total deadlines/max elapsed times stop slow attempts and long backoffs from breaking SLOs. A complete policy also includes failure classification, per-attempt timeouts, capped exponential backoff, jitter, `Retry-After`, cancellation, and dependency-level retry budgets.

Retries are safe only when you know **whether the operation may already have executed**. HTTP timeouts after POST, connection drops during DB `COMMIT`, lost Kafka acknowledgements, and RabbitMQ redeliveries can all leave ambiguous outcomes. Stable idempotency keys, fresh transactions for DB retries, inbox/outbox tables, provider ledgers, and reconciliation protect business effects—request count is not actual charge/reservation count.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, combine **JUnit 5, Spring TestContext, WireMock, PostgreSQL/Kafka/RabbitMQ Testcontainers, Toxiproxy, fake tickers/sleepers, and stateful test providers**. Use virtual time for deterministic policy tests, real networks/databases/brokers at real boundaries, and always count committed effects and requests. Avoid nested retry amplification, backoffs holding scarce resources, and retries after cancellation.

Every solid retry test must answer: **how many attempts ran at most, which failures retried, how long each attempt waited, what backoff/jitter applied, how much total deadline remained, whether any side effects committed, and how the system stopped or transitioned to durable recovery when the budget ran out.** Backed by evidence from real dependency boundaries, retries become controlled recovery rather than outage-extending loops.
