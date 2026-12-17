# Designing Deadlines and Retry Budgets for Service Call Chains

## 1. Lab Objectives

A request often traverses multiple components before returning a result: gateway, business service, cache, database, and one or more downstream APIs. Each step can involve queues, pool acquisition, DNS, connection setup, processing, and data transfer. If each step sets an independent timeout without sharing a common budget, total duration can far exceed the deadline acceptable to the client.

Retries complicate matters further. A failed call may be re-sent, yet the new attempt still consumes connections, threads, CPU, and downstream capacity. When multiple layers retry simultaneously, one initial request can spawn many extra requests and amplify load right when the system is degraded.

This lab designs two coordinated bounds:

- **Deadlines** bound the maximum time from receiving a request until completion or cancellation.
- **Retry budgets** bound the number or rate of additional attempts permitted on transient errors.

After this lab, you will be able to budget time across a sequential/parallel call chain, propagate deadlines across service boundaries, set per-stage timeouts, decide which errors are retryable, protect non-idempotent operations, and confirm retries do not exhaust connection pools, threads, or queues.

## 2. How Do Deadlines Differ from Timeouts?

A timeout typically bounds a single operation or single wait. For example: wait at most 100 ms to acquire a connection, 200 ms to connect, or 300 ms for a response.

A deadline is the final point in time when the overall work remains useful. Once the deadline expires, remaining steps must stop or return a timeout result. A single deadline may encompass multiple sub-timeouts and backoff waits between attempts.

For example, a request has a 900 ms deadline. It spends 80 ms processing input, 120 ms waiting on a pool, 250 ms calling service B, and 200 ms calling service C. If B retries after an error, retry and backoff time stay within the 900 ms. You must not start a fresh 900 ms timeout at every hop.

| Concept | Scope | Question Answered |
|---|---|---|
| Connect timeout | One connection establishment | How long before abandoning an unestablished connection? |
| Pool acquisition timeout | One wait for a pooled resource | How long before giving up waiting for a connection/permit? |
| Read/response timeout | One wait for response data | How long without data before stopping? |
| Per-attempt timeout | One downstream call | How long is a single attempt allowed to take? |
| Overall deadline | Entire request or workflow | Until what point is the result still valuable? |
| Retry budget | Additional attempts | How much extra load is the system allowed to generate via retries? |

A socket read timeout may bound only the interval between two reads, depending on the client. If a response trickles in pieces, total duration can still exceed the deadline. Therefore, request/call-level timeouts and cancellation mechanisms are needed in addition to per-I/O-operation timeouts.

## 3. Mapping the Call Chain and Identifying Time Consumers

Before picking timeout numbers, map the actual request path. For example:

    Client
      |
      v
    API Gateway
      |
      v
    Order Service
      |----> Cache
      |
      |----> Inventory Service
      |          |
      |          +----> Inventory Database
      |
      +----> Payment Service

For each hop, record:

- Queue or executor wait before processing begins.
- Semaphore/bulkhead permit acquisition.
- Connection pool acquisition.
- DNS, TCP connect, and TLS handshake if applicable.
- Server-side processing time.
- Response transfer and deserialization.
- Possible retries/backoff.
- Cleanup and serialization before returning the response.

A distributed trace should show separate spans for pool waits, downstream calls, and retry attempts. If there is only one coarse span for the whole client call, it is hard to tell whether time was lost in queueing, connecting, or remote processing.

Do not sum parallel hop durations as if they ran sequentially. For parallel fan-out, wait time is usually governed by the slowest branch plus coordination overhead; however, every branch still consumes resources and must be cancelled when its result is no longer needed.

## 4. Choosing an Overall Deadline from SLOs

Request deadlines should derive from the caller latency contract and endpoint SLO. Do not pick arbitrary timeouts per library and add them together.

Suppose an endpoint has a 1-second latency objective. An illustrative budget breakdown could be:

| Stage | Budget |
|---|---:|
| Gateway, auth, and queue admission | 80 ms |
| Local processing in service A | 70 ms |
| A calling service B, including pool/connect/response | 330 ms |
| B local processing and calling service C | 300 ms |
| Response serialization and network return | 100 ms |
| Reserve for cleanup/scheduling variance | 120 ms |
| **Total** | **1,000 ms** |

This is an initial allocation, not a default configuration. Calibrate using trace percentiles, latency budgets, and dependency SLOs. Do not allocate each dependency its independent p99 and sum all p99s; the chain's combined distribution can differ significantly. End-to-end testing is required to verify the probability of the full request exceeding the deadline.

Reserve time for cleanup, returning connections to pools, recording results, and sending responses. If a remote call consumes the entire deadline, the application may learn the result too late to respond in time.

### 4.1. Deadlines Must Be Shorter Than or Equal to the Caller's Deadline

A service should not keep working longer than the caller is still waiting for the result. If the gateway has 500 ms remaining, the service must not grant a downstream a fresh 2-second timeout.

You can set an internal deadline slightly shorter than the caller's deadline so the service has time to clean up and return structured errors. The reserve margin depends on framework and network characteristics and must be measured in real environments.

### 4.2. Do Not Extend Deadlines on Retries

Retries must never reset the overall deadline. All attempts and backoffs share the same end timestamp. If the request's deadline has expired, do not start a new attempt even if retry count remains.

## 5. Allocating Budgets per Hop

### 5.1. Remaining-Budget Calculation

At the start of a hop:

\[
B_{\text{remaining}} =
D_{\text{request}} - T_{\text{now}}
\]

Where `D_request` is the deadline and `T_now` is current time on the process's monotonic clock.

The timeout for a single attempt should be the lesser of the dependency's timeout cap and the remaining budget minus required reserve:

\[
T_{\text{attempt}} =
\min(T_{\text{cap}}, B_{\text{remaining}} - T_{\text{reserve}})
\]

If the result is zero or negative, do not start the call. Return deadline exceeded or apply the defined fallback.

When deriving a downstream deadline, take the smaller of the inbound deadline and local dependency cap, then subtract the current service's response/cleanup reserve. Retry helpers should receive only this effective deadline that already accounts for the reserve; passing the outermost deadline directly can cause the service to exhaust all time before serializing and returning an error to the caller.

### 5.2. Timeouts for Stages Inside a Hop

An HTTP/database call can spend time across many stages:

| Stage | Recommended Bound |
|---|---|
| Waiting on bulkhead/semaphore | Admission wait timeout |
| Waiting on connection pool | Pool acquisition timeout |
| DNS | Resolver timeout/deadline if supported |
| TCP connect | Connect timeout |
| TLS | Handshake timeout or call deadline |
| Sending request | Write timeout/call deadline |
| Waiting for response | Response/header timeout |
| Reading body | Read timeout and overall call deadline |
| Parse/deserialize | Same request deadline or CPU budget |
| Retry backoff | Must not exceed remaining deadline |

Not every client library exposes every individual timeout. When a stage lacks its own timeout, the overall call deadline and cancellation must cover it. Document clearly which timeouts are per-operation and which are overall.

### 5.3. Never Exclude Queue Wait from Deadlines

If a request waits in an executor or connection pool before starting a call, that wait consumes the deadline. Do not restart the clock when a worker picks up the task.

If queue wait has already consumed the budget, reject early rather than starting work almost certain to miss its deadline.

## 6. Using a Monotonic Clock Within a Process

Wall clocks can jump due to NTP adjustments, manual clock changes, or clock skew. Measuring elapsed time within a process should use a monotonic clock, such as `System.nanoTime()` in Java.

Never compare two `nanoTime` timestamps from two different processes. These values only have relative meaning within the same JVM/process.

A minimal Java helper:

    import java.time.Duration;

    final class Deadline {
        private final long deadlineNanos;

        private Deadline(long deadlineNanos) {
            this.deadlineNanos = deadlineNanos;
        }

        static Deadline after(Duration budget) {
            if (budget.isZero() || budget.isNegative()) {
                throw new IllegalArgumentException("budget must be positive");
            }
            long nanos;
            try {
                nanos = budget.toNanos();
            } catch (ArithmeticException overflow) {
                throw new IllegalArgumentException("budget is too large", overflow);
            }
            return new Deadline(System.nanoTime() + nanos);
        }

        long remainingNanos() {
            return Math.max(0L, deadlineNanos - System.nanoTime());
        }

        Duration remaining() {
            return Duration.ofNanos(remainingNanos());
        }

        boolean expired() {
            return remainingNanos() == 0L;
        }
    }

This illustrative snippet assumes realistic budget lengths that do not overflow nanosecond representations of `Duration`. In shared libraries, validate overflow and normalize units.

Each service creates a local deadline upon receiving a request. When calling downstream, it propagates the deadline/remaining budget per protocol; the receiving service constructs a new monotonic deadline from the received information.

## 7. Propagating Deadlines Across Service Boundaries

### 7.1. Never Transmit System.nanoTime()

Do not send `System.nanoTime()` values over HTTP/gRPC as a global timestamp. Two processes have different monotonic clock origins, so subtraction in the receiving process is meaningless.

Prefer the RPC framework's native deadline mechanism. For example, gRPC supports deadlines and propagation semantics natively; use official APIs so caller deadlines propagate downstream with elapsed time accounted for accurately.

### 7.2. Custom HTTP Protocols

When using HTTP and internal headers, pick a format with a clear contract:

- An absolute deadline in epoch/UTC, paired with clock synchronization requirements and bounded clock skew; or
- A remaining timeout in explicit units, designed so transport/queue delays do not cause the budget to be re-added at each hop.

With an absolute deadline, the receiving service converts it to a local monotonic deadline after validating timestamp format, clock skew, and maximum allowed horizon. Never trust an external client to demand a multi-minute or multi-hour deadline if the endpoint supports only a few seconds.

With a remaining timeout, subtract elapsed transport/queue time using framework-supported propagation or reliable send/receive timing information. Merely reading a number like 500 ms and starting a fresh 500 ms timer at each hop accidentally extends the deadline.

Never let clients pick unbounded timeouts. The server must clamp to the endpoint's maximum policy.

### 7.3. Preserving Deadlines Across Async Boundaries

When handing a request to an executor, callback, or message handler, carry the deadline context along. Never create a new deadline when the task starts running.

If a message broker supports message expiry/deadlines, configure appropriate TTL or expiration and still check the deadline in the consumer. A message can sit in a queue longer than the caller is still waiting.

## 8. Allocating Deadlines for Sequential and Parallel Calls

### 8.1. Sequential Chains

When A calls B and B calls C, B receives the remaining budget from A. B reserves part for local processing and grants only the remainder to C.

Example:

- Overall request deadline: 900 ms.
- A spent 180 ms before calling B.
- B receives roughly 720 ms remaining.
- B reserves 80 ms for local processing/response.
- B grants at most 640 ms to C.

If B retries C, all attempts and backoffs must fit inside 640 ms. B must not allocate a fresh 640 ms per attempt.

### 8.2. Parallel Fan-Out

If A calls B, C, and D in parallel, all three branches share the request's deadline. Do not grant 700 ms independently to each branch if the request has only 700 ms total left.

When one branch fails and the overall result can no longer succeed, decide explicitly whether remaining branches are still needed. If not, cancel running branches to free connections, workers, and memory early.

For quorum or partial-response semantics, clearly define minimum branches, wait duration, and fallback data. Do not wait indefinitely for a slow branch simply because another branch succeeded.

### 8.3. Cancelling Child Work

When the caller cancels or the deadline expires:

- Cancel pending futures/tasks.
- Send cancellation to HTTP/RPC clients if supported.
- Cancel queries or statements via driver APIs.
- Stop retries/backoffs.
- Do not populate caches with late results that are already stale.
- Close response bodies and return connections to pools.
- Release semaphores/permits in `finally` or actual completion callbacks.

Interrupting does not guarantee every I/O driver stops immediately. Configure client/driver timeouts and verify resources are freed after cancellation.

## 9. Designing Retry Budgets

### 9.1. Per-Request Attempt Limits

A retry budget can start with a maximum attempt count; explicitly document whether it counts total attempts including the initial one or only additional retries.

Example policy: at most 3 total attempts, meaning 1 initial attempt and at most 2 retries. Do not call this configuration "3 retries" because interpretations differ.

Attempt limits are a simple first guard, yet insufficient under heavy traffic. If one million requests each retry twice, the downstream can receive two million extra calls.

### 9.2. Service-Wide / Dependency-Wide Budgets

Add a retry budget scoped to the service or dependency. A token bucket works well:

- Each dependency has its own bucket with defined max capacity and refill rate.
- Each retry attempt consumes one token; initial attempts do not consume retry tokens.
- When the bucket is empty, return an error/fallback instead of issuing extra attempts.
- Refill over time or credit a small amount on successful requests; cap bucket capacity so unbounded bursts cannot accumulate.

A metric to track is:

\[
RetryRatio = \frac{RetryAttempts}{InitialAttempts}
\]

Define window, dependency scope, and initial-attempt counting consistently. A low fleet-wide retry ratio can still hide one dependency or one pod retrying excessively, so drill down per dependency/instance.

An illustrative policy is capping retries at no more than 5% of initial requests in a window, or capping at most 30 retries/second to a dependency with a bucket capacity of 10 tokens. Actual numbers must be derived from capacity and failure modes. Ratio limits and token buckets can be combined: ratios scale protection with baseline traffic, while buckets cap instantaneous bursts.

Monitor retry ratio and retry QPS per dependency. As downstream errors climb, the retry budget should deplete and shed load rather than amplifying attempts.

### 9.3. Only One Layer Owns Retries

If the client, service A, service B, and an SDK all retry, request counts can multiply across layers. With 3 layers each allowing 3 total attempts, a single request can generate up to 27 downstream attempts in the worst case.

Designate one layer as the retry owner for each operation. Other layers propagate deadlines/cancellation and return structured errors. If an SDK enforces built-in retries, count SDK attempts against the overall retry budget.

## 10. Choosing Which Errors Are Retryable

Retries make sense only when an error is likely transient and the operation can be safely re-executed.

| Result / Error | Typical Appropriate Behavior |
|---|---|
| Connection reset or transient network error | May retry if operation is safe and deadline remains |
| HTTP 502/503/504 | May retry within bounds; respect dependency policy |
| HTTP 429 | Retry only per `Retry-After`/quota while deadline remains |
| Connect timeout | May retry within retry budget |
| Read timeout after sending request | Outcome may be unknown; retry only if idempotent/deduplicated |
| Validation/business rejection | Do not retry |
| 400/401/403 | Usually do not retry; fix request/credentials |
| Caller cancellation/deadline exceeded | Do not retry |
| Circuit breaker open | Do not retry immediately; fail fast or fallback |
| Pool acquisition timeout due to local overload | Usually reject/backpressure, do not retry against same pool |
| Unclassified 500 | Do not retry all errors by default; require an error contract |

A timeout after sending a write command does not prove the server never executed it. The server may have committed while the response was lost. Retrying that operation can create duplicates.

## 11. Idempotency and Protecting Write Operations

### 11.1. Idempotent Operations

An idempotent operation can be executed repeatedly while producing a business outcome equivalent to a single execution, per the API contract.

`GET` is usually designed to be safe to retry, though real side effects must still be checked. `POST` creating an order or payment is not automatically idempotent.

### 11.2. Idempotency Keys

For retryable writes, the caller sends a stable idempotency key for the same logical operation. The server stores the key along with state/result within an appropriate scope and returns the prior result upon receiving duplicates.

Requirements:

- Key remains unchanged across attempts of the same operation.
- Backed by a unique constraint or atomic reservation.
- Bound to appropriate tenant/user/operation scope.
- Results retained long enough to cover the retry horizon.
- Reject or distinguish requests reusing a key with a different payload.
- Never generate a new key on every retry.

Idempotency keys do not replace transaction design. When database and downstream side effects span separate systems, use outboxes, deduplication, or appropriate workflow/state machines.

### 11.3. Retrying When the Outcome Is Unknown

If a timeout occurs after sending a request, state may be unknown. Before resending a write, use an idempotency key or query operation status. Never assume a timeout means the operation failed.

## 12. Backoff and Jitter

### 12.1. Exponential Backoff

Backoff progressively lengthens the wait between attempts:

\[
C_n = \min(C_{\max}, C_0 \times 2^{n-1})
\]

Where `C_0` is base delay, `C_max` is the ceiling, and `n` is the retry index.

Do not use a fixed delay across all clients. If thousands of instances retry exactly 100 ms after an error, they can create a synchronized burst.

### 12.2. Full Jitter

Full jitter picks a random delay between 0 and the cap:

\[
D_n \sim U(0, C_n)
\]

For example, base 50 ms, max 400 ms: first retry picks randomly from 0–50 ms, second retry 0–100 ms, third retry 0–200 ms, and subsequent retries up to 0–400 ms.

Jitter spreads retries out but does not replace retry budgets or deadlines. If 30 ms remain on the deadline, do not sleep 100 ms for backoff and then retry.

### 12.3. Retry-After

When a dependency returns `Retry-After`, honor that value if the operation is retryable and enough deadline remains. Clamp to policy maximums; if the wait exceeds the deadline, return an error instead of waiting.

Do not interpret `Retry-After` as a command to retry regardless of caller state or retry budget.

## 13. Calculating an Example Call Chain

Suppose a request has an overall deadline of 900 ms. From representative workload traces, the team selects this budget:

| Item | Budget |
|---|---:|
| Gateway/auth/admission | 60 ms |
| Service A local work | 70 ms |
| A calling B | 330 ms |
| B local work | 50 ms |
| B calling C | 240 ms |
| Response/serialization | 70 ms |
| Cleanup and variance reserve | 80 ms |
| **Total** | **900 ms** |

Within A's 330 ms budget to call B, policy permits at most 2 total attempts. Each attempt is capped at 120 ms with full-jitter backoff up to 30 ms. Worst-case total by caps is:

\[
T_B = 120 + 30 + 120 = 270\text{ ms}
\]

The 120 ms per-attempt cap must include admission wait, pool acquisition, connect/TLS, request/response, and decoding inside the client call. Two attempts up to 120 ms plus 30 ms backoff consume 270 ms; the remaining 60 ms is reserve for scheduling/cleanup within the 330 ms budget. If the first attempt exceeds 120 ms, the client failed to enforce its per-attempt timeout; do not keep retrying as if the attempt stayed within budget.

Within B's 240 ms budget to call C, if C gets one retry, attempts, backoff, and pool waits must all fit inside 240 ms. If B received the request with 240 ms remaining yet local work actually took 80 ms, C's budget is only 160 ms, not 240 ms.

Numbers in the table are illustrative caps. When testing, measure latency distributions and verify deadline propagation at each hop; never treat summing configured timeouts as proof that requests always finish in exactly 900 ms.

## 14. Java Example: Retries with Deadlines and Bounded Backoff

The snippet below is Java pseudo-code showing the order of checks. `call` must configure the HTTP/RPC client to enforce the passed timeout, including pool acquisition and response deadlines. `isRetryable` must follow an error contract; do not retry every `Exception`.

    import java.time.Duration;
    import java.util.concurrent.ThreadLocalRandom;
    import java.util.concurrent.TimeUnit;

    interface TimedCall<T> {
        T execute(Duration timeout) throws Exception;
    }

    static long cappedBackoffNanos(
            Duration baseBackoff,
            Duration maxBackoff,
            int retryNumber) {
        long cap = maxBackoff.toNanos();
        long delay = baseBackoff.toNanos();
        if (cap <= 0L || delay <= 0L || delay > cap || retryNumber < 1) {
            throw new IllegalArgumentException("invalid backoff policy");
        }
        for (int i = 1; i < retryNumber && delay < cap; i++) {
            if (delay > cap / 2L) {
                return cap;
            }
            delay *= 2L;
        }
        return Math.min(delay, cap);
    }

    static <T> T invokeWithBudget(
            Deadline deadline,
            TimedCall<T> call,
            int maxAttempts,
            Duration attemptCap,
            Duration baseBackoff,
            Duration maxBackoff) throws Exception {

        if (maxAttempts < 1 || attemptCap.isZero() || attemptCap.isNegative()) {
            throw new IllegalArgumentException("invalid attempt policy");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long remaining = deadline.remainingNanos();
            if (remaining <= 0L) {
                throw new java.util.concurrent.TimeoutException(
                    "request deadline exceeded"
                );
            }

            long attemptNanos = Math.min(
                remaining,
                attemptCap.toNanos()
            );
            if (attemptNanos <= 0L) {
                throw new java.util.concurrent.TimeoutException(
                    "no budget for another attempt"
                );
            }

            try {
                long attemptStarted = System.nanoTime();
                T result = call.execute(Duration.ofNanos(attemptNanos));
                long elapsed = System.nanoTime() - attemptStarted;
                if (deadline.expired() || elapsed > attemptNanos) {
                    throw new java.util.concurrent.TimeoutException(
                        "attempt completed after its budget"
                    );
                }
                return result;
            } catch (Exception error) {
                if (error instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                    throw error;
                }
                if (error instanceof java.util.concurrent.CancellationException) {
                    throw error;
                }
                if (!isRetryable(error) || attempt == maxAttempts) {
                    throw error;
                }

                long cap = cappedBackoffNanos(
                    baseBackoff, maxBackoff, attempt
                );

                long delay = ThreadLocalRandom.current()
                    .nextLong(cap);

                long reserveForNextAttempt = TimeUnit.MILLISECONDS.toNanos(20);
                long left = deadline.remainingNanos();

                if (left <= delay || left - delay <= reserveForNextAttempt) {
                    throw error;
                }

                try {
                    TimeUnit.NANOSECONDS.sleep(delay);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw interrupted;
                }
            }
        }

        throw new IllegalStateException("unreachable");
    }

This is an illustrative skeleton, not a complete production retry utility. Validate `maxAttempts` and input durations, handle overflow when converting `Duration` to nanoseconds, bind cancellation to HTTP/RPC calls, apply a service-wide retry token bucket, and ensure operations are idempotent. `cappedBackoffNanos` checks before doubling so it never overflows `maxBackoff`. `TimedCall` must enforce overall request/call timeouts; setting only a socket read timeout is insufficient.

If the thread is interrupted during sleep, the example restores the interrupt flag and throws to the caller; retries stop there. Never catch `InterruptedException` and keep looping as if no cancellation occurred.

## 15. Combining Retries with Bulkheads, Circuit Breakers, and Backpressure

Retry budgets bound extra attempts, yet do not bound every resource. Combine with:

- **Bulkhead**: bounds concurrent calls per dependency.
- **Circuit breaker**: pauses calls when a dependency shows abnormal error/latency rates.
- **Rate limiter**: bounds request rate to dependencies.
- **Bounded queue**: bounds waiting work; rejects when full or deadline is insufficient.
- **Load shedding**: drops optional/low-priority work when the service lacks headroom.
- **Connection pool cap**: bounds connection count and acquisition wait time.

When a circuit breaker is open or a bulkhead denies a permit within allowed wait, do not retry the same operation immediately. Continuous retries while a breaker is open only inflate local queues and CPU.

With virtual threads, thread creation costs less than with platform threads, yet connections, file descriptors, CPU, and downstream capacity remain finite. Never let virtual threads retry unboundedly or wait for connections unboundedly.

## 16. Observing Deadlines and Retries in Production

Track these metrics separately:

| Metric | Meaning |
|---|---|
| `request_deadline_exceeded_total` | Requests exceeding deadline |
| `request_remaining_budget_seconds` | Remaining budget at boundaries |
| `downstream_attempts_total` | Attempts per dependency |
| `downstream_retries_total` | Additional attempts |
| `retry_budget_tokens` | Remaining retry tokens |
| `retry_budget_exhausted_total` | Skipped retries due to exhausted budget |
| `downstream_timeout_total` | Timeouts by dependency and phase |
| `pool_acquire_timeout_total` | Connection pool wait timeouts |
| `bulkhead_rejected_total` | Rejections due to permit exhaustion |
| `circuit_breaker_open_total` | Circuit breaker open count |
| `cancelled_calls_total` | Calls cancelled by caller/deadline |
| `late_response_total` | Responses arriving after caller deadline expired |
| `duplicate_suppressed_total` | Duplicate requests handled by idempotency |

Metrics require bounded-cardinality labels such as service, dependency, operation class, and error class. Do not put request IDs, idempotency keys, or user IDs into labels; use traces/logs to trace individual requests.

In traces, each attempt should record attempt number, allocated timeout, remaining deadline, backoff duration, retry reason, and cancellation status. Do not log secrets or sensitive payloads.

Alerts should watch rising retry ratios, rapidly depleting retry budgets, climbing deadline-exceeded rates, climbing pool acquisition timeouts, or downstream latency violating SLOs. A high retry count while requests still succeed can mask a degrading dependency.

## 17. Lab Workflow and Testing

### 17.1. Core Lab

1. Pick an endpoint making at least two downstream calls.
2. Measure baseline latency and determine the overall SLO/deadline.
3. Draw the call graph and mark queueing, pooling, connect, processing, and response.
4. Partition budgets for local work, each hop, and cleanup reserve.
5. Propagate deadlines across all async/RPC boundaries.
6. Set pool acquisition, connect, and response timeouts within the deadline.
7. Enable retries only for transient errors and safe operations.
8. Configure max attempts, full jitter, and a token-bucket budget.
9. Run tests when downstream is slow, resets connections, returns 429/503, and when the caller cancels.
10. Verify that when the deadline expires, child calls stop, connections/permits are returned, and retries stop.

### 17.2. Specific Test Scenarios

| Scenario | Injection | Outcome to Verify |
|---|---|---|
| Slow downstream | Bounded response delay | Time out per remaining budget |
| Full connection pool | Shrink pool or hold connections in lab | Pool wait counts against deadline; rejects when budget runs out |
| Transient network error | Reset connections in test env | Bounded retries with jitter and idempotency |
| HTTP 429 | Return `Retry-After` | Retry only if deadline and budget remain |
| Caller cancel | Cancel request mid-call | Child calls and retries stop; resources released |
| One slow fan-out branch | Delay one dependency | Unneeded branches cancelled per policy |
| Retry storm | Many requests hit transient errors simultaneously | Token bucket caps retry QPS |
| Non-idempotent write | Drop response after server commit | Idempotency key prevents duplicate side effects |

### 17.3. Pass/Fail Criteria

Pass when:

- Total processing duration never exceeds the deadline beyond defined measurement tolerance.
- No hop resets the deadline.
- Pool/queue waits count toward the budget.
- Retries occur only for permitted errors and safe operations.
- Service-wide retry budgets cap retry QPS.
- Caller cancellation stops attempts and frees resources.
- No duplicate side effects occur in write tests.
- Under downstream degradation, the system sheds load rather than amplifying requests.

Fail if a request keeps running past its deadline, retries drive load beyond budget, multiple layers retry independently, connections stay held after cancellation, or writes execute repeatedly.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Independent timeouts per hop without shared deadline | Total latency exceeds SLO | Propagate deadlines end-to-end |
| Resetting timeout when a task starts running | Queue wait falls outside budget | Create deadline upon receiving request |
| Retries resetting the full timeout | Request lasts many multiples of deadline | Share one deadline across all attempts |
| Setting only socket read timeout | Total response can drag on | Add overall call deadline/cancellation |
| Sending `nanoTime` over network | No shared clock origin | Use native deadlines or contracted timestamps/budgets |
| Retrying every exception | Retries permanent errors and caller cancels | Classify retryable errors |
| Retrying `POST` without idempotency | Duplicate writes/payments/orders | Idempotency keys and deduplication |
| Multiple layers retrying together | Exponential attempt amplification | Designate one retry owner |
| Fixed backoff without jitter | Synchronized retry bursts | Exponential backoff with jitter |
| No service-wide retry cap | Retry QPS spikes during outages | Token bucket/retry ratio budgets |
| Retrying when local pool is full | Increases queue and connection pressure | Reject/backpressure; do not retry pool waits |
| Failing to cancel remaining branches | Holds threads/connections after result is useless | Propagate cancellation |
| Using average latency to set timeouts | Tail requests time out en masse | Base on percentiles, SLOs, and end-to-end tests |
| Blindly trusting `Retry-After` | Waits past deadline or retries outside budget | Clamp to deadline and policy |

## 19. Pre-Release Design Checklist

- [ ] Overall deadline derived from endpoint SLO.
- [ ] Deadline created at ingress and preserved across async boundaries.
- [ ] Monotonic timestamps never transmitted directly over the network.
- [ ] Deadlines clamped by server policy.
- [ ] Queue, bulkhead, and pool acquisition count within deadline.
- [ ] Connect, TLS, response/read, and overall call timeouts configured appropriately.
- [ ] Each hop receives only remaining budget.
- [ ] Cleanup and response reserve included.
- [ ] Fan-out shares a deadline and supports cancellation.
- [ ] Retries apply only to classified transient errors.
- [ ] Write operations have idempotency/deduplication.
- [ ] Max attempts clearly defined as total attempts vs. retries.
- [ ] Backoff, jitter, and `Retry-After` handling configured.
- [ ] Service/dependency-wide retry budget exists.
- [ ] Only one layer owns retries per operation.
- [ ] Circuit breakers, bulkheads, rate limits, and bounded queues coordinate with retries.
- [ ] Metrics cover deadlines, attempts, retry budgets, and cancellations.
- [ ] Tested slow downstreams, full pools, caller cancels, and retry storms.
- [ ] Verified no calls/connections/tasks persist past deadlines.

## 20. Conclusion

Deadlines and retry budgets must be designed together. Deadlines bound how long a logical request remains valid; retry budgets bound extra load caused by failed attempts. Lacking either, a service can keep executing expired work or self-amplify load when a downstream degrades.

A solid design creates the deadline at ingress, propagates it across every hop, counts queue/pool waits and backoffs against the same budget, retries only transient errors on safe operations, caps retries service-wide, and cancels unneeded work.

When testing, measure actual end-to-end chain durations, verify each attempt uses remaining budget, monitor retry QPS, and prove resources are freed on deadlines/cancellation. The desired result is requests finishing on time, retries staying within capacity, and downstream degradation never escalating into a retry storm.
