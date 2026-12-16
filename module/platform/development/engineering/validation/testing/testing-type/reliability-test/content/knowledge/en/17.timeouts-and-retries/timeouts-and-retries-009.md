# Verifying Call Counts, Total Duration, and Final State

Retries can help an operation overcome transient errors, yet every retry also generates extra calls, latency, and dependency load. A single business request can spawn multiple network calls; one call can time out at the client even though the dependency already finished processing; and an operation can fail after burning nearly its entire deadline. Consequently, timeout and retry testing must verify **actual call counts**, **end-to-end total duration**, and **final state** simultaneously.

Checking only that the client eventually receives HTTP 200 is insufficient. Tests must prove retries stay within limits, total duration stays within deadline, non-retryable errors return immediately, cancellation is respected, and write operations create no duplicate business effects. When the dependency recovers, the application must reach a clear terminal state rather than retrying indefinitely or leaving requests in an undetermined state.

## 1. Three Things to Verify in a Retry Flow

Every scenario should answer three distinct questions:

1. **Call count:** How many attempts were started? How many requests reached the dependency? Were any attempts resent by the HTTP client, SDK, proxy, or another layer outside the retry policy under test?
2. **Total duration:** How long did it take from when the caller started the operation until receiving the final result? How is that time distributed across connect, TLS, request, response, backoff, queueing, retries, and finalization?
3. **Final state:** Did the operation succeed, fail due to a non-retryable error, exhaust attempts, exceed its deadline, get cancelled, or end with an unknown outcome?

These three questions are related but do not replace one another. For instance, a policy might make exactly three calls while total duration breaches the deadline due to backoff and connect timeouts. Conversely, total duration may look short while the client sent more requests than intended due to hidden transport retries. An operation may return a timeout error even though the dependency committed; the client's final state is then UNKNOWN rather than confirmed failure.

## 2. Distinguishing Logical Operations, Attempts, and Dependency Requests

Counting retries is error-prone without defining units:

- **Logical operation:** a business operation requested by the caller, such as creating an order or reading payment status.
- **Attempt:** one execution of a call by the retry policy toward completing a logical operation. The initial attempt counts as one attempt.
- **Wire request:** an actual request sent over the network. One attempt can produce multiple wire requests if the transport auto-retries, redirects, or resends after connection errors.
- **Server execution:** how many times the dependency actually starts processing the request.
- **Business effect:** how many times the business mutation commits, such as creating a transaction or deducting funds.

These counts can diverge. The client might log an attempt with zero server requests because DNS/connect failed. The server might receive the request and commit while the client misses the response and sends the next attempt. A proxy or SDK might auto-retry, causing the server to see multiple wire requests within a single outer policy attempt.

When writing tests, specify which count is being verified. For a retry policy, verify attempts created by the policy. To verify actual dependency impact, count requests at the server/stub or gateway. For writes, reconcile committed business effects.

## 3. Clearly Defining maxAttempts and maxRetries

Retry libraries do not share uniform terminology:

- `maxAttempts` usually means total calls, including the initial call.
- `maxRetries` usually means additional calls after the initial call.

Thus, `maxAttempts = 3` can mean one initial call plus up to two retries. `maxRetries = 3` can produce up to four total calls.

Before testing, state the policy unambiguously:

> One logical operation is permitted at most 3 total attempts: the initial attempt and up to 2 retries.

Do not merely write "retry 3 times." Readers may interpret it as three total calls or three retries after the first call.

If retries exist at multiple layers, call counts can multiply. For example, a service retrying up to 3 attempts atop an SDK also retrying up to 3 attempts per call can generate up to 9 wire requests. Inventory all layers with retries: application, HTTP client, database driver, message client, service mesh, gateway, and external callers.

## 4. Counting Attempts and Requests with Correlation IDs

Every logical operation should carry a stable operation ID. Every attempt gets a distinct attempt number:

| Field | Purpose |
| --- | --- |
| operation_id | Correlates all attempts of the same operation |
| attempt_number | Distinguishes call 1, 2, 3... |
| request_id | Identifies a specific wire request |
| idempotency_key | Protects business effects when write requests are resent |
| dependency | Identifies the dependency receiving the call |
| outcome | Attempt result: success, timeout, reset, rejected... |
| retry_decision | Retry, stop, or cancel with reason |

In tests, a stub server can count requests by operation ID and record timestamps. If each attempt generates a new request ID, the operation ID must remain unchanged to group the entire chain.

Do not use operation IDs as metric labels if each operation has a unique value, as cardinality explodes rapidly. Place IDs in logs/traces; metrics should only use bounded-cardinality labels such as dependency, endpoint, outcome, and retry reason.

## 5. Identifying Which Errors Are Retryable

Retries are only suitable for likely transient errors when resending is safe. Not every error should be retried.

| Error Type | Typical Behavior to Verify |
| --- | --- |
| Connection reset or connect timeout | Bounded retries permitted |
| HTTP 429 or throttling | Follow Retry-After or defined backoff |
| HTTP 502/503/504 | Retryable if request is safe and deadline remains |
| Temporary DNS failure | Bounded retries; record resolution duration |
| Authentication/authorization failure | Stop; do not continuously retry same credentials |
| Invalid request/schema | Stop immediately; fix request or contract |
| Business rejection | Usually do not retry unless business state changes |
| Deadline/cancellation | Stop attempt and initiate no new retries |
| Uncertain write outcome | Look up by operation ID or idempotency key before resending |

Exact rules depend on the API and contract. For instance, HTTP 409 may be a transient conflict in one API yet a non-retryable business conflict in another. Tests must verify actual classification rather than inferring from status codes alone.

## 6. Calculating Total Duration of a Retry Flow

Total duration is not merely the sum of response wait times. A simple model:

`T_total = T_setup + Σ(T_attempt_i + T_backoff_i) + T_finalize`

Where:

- `T_setup` includes queueing, connection acquisition, DNS, connect, and TLS if those occur before or during attempts.
- `T_attempt_i` is each attempt's duration, including response wait or timeout.
- `T_backoff_i` is the wait before the next attempt.
- `T_finalize` is parsing, validation, persisting results, or transitioning to a terminal error state.

In practice, some durations overlap or fall under an attempt's total timeout. Understand how the client measures instead of mechanically summing potentially overlapping metrics.

For example, a policy allows at most 3 attempts; each attempt times out at 800 ms; backoff between 1 and 2 is 100 ms, and between 2 and 3 is 200 ms; setup/finalize total 150 ms. If all three attempts hit timeout:

`T_total ≈ 150 + 800 + 100 + 800 + 200 + 800 = 2,850 ms`

If the caller's deadline is only 2 seconds, this policy cannot complete all three attempts within the deadline. Reduce attempts, per-attempt timeout, or backoff—or stop retrying when insufficient time remains.

## 7. Overall Deadline vs. Per-Attempt Timeout

**Attempt timeout** limits how long a single call may wait. **Overall deadline** limits the entire logical operation from when the caller starts until the final result must be returned.

A configuration with a 2-second per-attempt timeout and three attempts can exceed 6 seconds once backoff and setup are included. If the caller only allows 3 seconds, an overall deadline is needed to prevent retries from continuing after results lose value.

Before starting a new attempt, compute remaining time:

`remaining = overall_deadline - now`

Start an attempt only if remaining time suffices for a meaningful call per policy. Attempt timeout should be capped by remaining time:

`attempt_timeout = min(configured_attempt_timeout, remaining)`

If remaining time is exhausted or below the minimum threshold, end with deadline exceeded; do not sleep through backoff only to discover time ran out afterward.

Deadlines should propagate across layers. If every service creates a full fresh timeout upon receiving a request, a multi-service chain can far exceed the caller's initial deadline.

## 8. Backoff and Its Impact on Total Duration

Backoff inserts pauses between attempts. Common policies:

- **Fixed delay:** waits the same duration every time.
- **Exponential backoff:** wait increases with attempt count.
- **Exponential backoff with cap:** increases up to a maximum limit.
- **Jitter:** adds variance to prevent clients from retrying at the exact same instant.

A capped exponential backoff form:

`delay_n = min(max_delay, initial_delay × multiplier^(n-1))`

Jitter can follow a specific policy like full jitter or equal jitter. Tests must document the jitter type, seed, or range-based verification method. Do not assert exact millisecond backoff timestamps when algorithms use random jitter; instead verify delays stay within bounds and total duration stays within deadline.

Too short a backoff can cause retry storms. Too long a backoff can cause operations to miss deadlines even after the dependency recovers. Balance against expected recovery times and SLOs.

## 9. Final States Must Be Explicit

After a sequence of attempts, the logical operation must end in a meaningful state. A common set of states:

| State | Meaning | Example |
| --- | --- | --- |
| SUCCESS | An attempt completed and result validated | Dependency returns valid data on try 2 |
| FAILED_NON_RETRYABLE | Error is not retryable | 400, invalid schema, or permission denied per contract |
| FAILED_RETRY_EXHAUSTED | All attempts used without succeeding | Three consecutive timeouts |
| DEADLINE_EXCEEDED | Overall deadline expired before a valid final result | Insufficient time left for backoff or attempt |
| CANCELLED | Caller or system actively cancelled | Client disconnect or cancellation token |
| UNKNOWN | Cannot determine whether dependency executed the operation | Timeout after sending write command, response lost |
| REJECTED_BY_POLICY | Not started or stopped by retry budget/circuit breaker | Retry budget exhausted or breaker OPEN |

Do not collapse everything into "failed." UNKNOWN requires reconciliation; CANCELLED requires stopping work and freeing resources; DEADLINE_EXCEEDED differs from RETRY_EXHAUSTED because termination causes differ. Final errors should preserve the root cause and attempt metadata.

## 10. State Machine for Retries

The flow can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> IN_FLIGHT: start attempt
    IN_FLIGHT --> SUCCESS: valid response
    IN_FLIGHT --> CLASSIFY: error or timeout
    CLASSIFY --> FAILED_NON_RETRYABLE: permanent error
    CLASSIFY --> WAIT_BACKOFF: retryable and attempts remain
    CLASSIFY --> FAILED_RETRY_EXHAUSTED: no attempts remain
    CLASSIFY --> DEADLINE_EXCEEDED: deadline expired
    WAIT_BACKOFF --> IN_FLIGHT: delay elapsed and budget remains
    READY --> CANCELLED: cancelled
    IN_FLIGHT --> CANCELLED: cancellation observed
    WAIT_BACKOFF --> CANCELLED: cancellation observed
    IN_FLIGHT --> UNKNOWN: write outcome uncertain
    UNKNOWN --> RECONCILING: lookup operation state
    RECONCILING --> SUCCESS: effect confirmed
    RECONCILING --> READY: safe retry confirmed
    RECONCILING --> FAILED_NON_RETRYABLE: cannot safely continue
    SUCCESS --> [*]
    FAILED_NON_RETRYABLE --> [*]
    FAILED_RETRY_EXHAUSTED --> [*]
    DEADLINE_EXCEEDED --> [*]
    CANCELLED --> [*]
```

The state machine clarifies transitions. Actual implementations may add states such as QUEUED, CIRCUIT_OPEN, or RETRY_BUDGET_REJECTED. What matters is zero infinite loops, zero transitions from terminal states back to IN_FLIGHT, and recorded outcomes for every attempt.

## 11. Verifying Cancellation and Zero Attempts After Cancellation

A caller may cancel an operation before its deadline expires—for example, a user closes a page, an upstream request cancels, or a job no longer needs results.

Tests must verify:

- Cancellation propagates to the retry loop and transport.
- Pending backoff waits abort immediately or within a defined small bound.
- No new attempt starts once cancellation is observed.
- In-flight attempts are cancelled if transport supports it.
- Connections, response bodies, timers, and futures are released.
- Final state is CANCELLED, not overwritten with RETRY_EXHAUSTED.

Races can occur between cancellation and a successful response. Define the rule: if the response was confirmed before cancellation was processed, the operation may be SUCCESS; if cancellation wins before committing the outcome, the operation is CANCELLED. Tests should exercise both orderings to verify.

## 12. Uncertain Writes and Idempotency

Timeouts do not prove the dependency did not execute the operation. A write request can be processed and committed by the server while the response is lost. If the client resends a non-idempotent operation, the business effect can happen twice.

Example:

1. Client sends a create-payment command.
2. Dependency creates the payment and commits.
3. Response is lost on the network.
4. Client times out and retries.
5. Dependency creates a second payment if idempotency protection is missing.

To test safely:

- Use a stable idempotency key for the same logical operation.
- Send the same key across all attempts of that operation.
- Verify the dependency returns the same result or recorded status when receiving duplicates.
- Count business effects at the source of truth, not just HTTP requests.
- For UNKNOWN outcomes, look up the operation before retrying if supported by the API.

A retry policy can make the exact allowed number of calls and still corrupt data if idempotency is unprotected. Final state verification must therefore check business effect counts and data invariants.

## 13. Example Timeline Table of a Logical Operation

Suppose a policy allows at most 3 attempts, 500 ms timeout per attempt, and backoff of 100 ms then 200 ms. Outcome:

| Timestamp | Event | Relative Duration |
| --- | --- | ---: |
| 0 ms | Caller starts operation | 0 |
| 0–500 ms | Attempt 1 times out | 500 |
| 500–600 ms | Backoff 1 | 100 |
| 600–1,100 ms | Attempt 2 receives 503 | 500 |
| 1,100–1,300 ms | Backoff 2 | 200 |
| 1,300–1,420 ms | Attempt 3 succeeds | 120 |
| 1,420 ms | Final result returned | 1,420 |

Summary:

- Logical operations: 1.
- Attempts: 3.
- Wire requests: 3 if no hidden retries exist.
- Observed total duration: 1,420 ms, excluding setup/finalize if outside these marks.
- Final state: SUCCESS.

If the overall deadline is 1,000 ms, attempt 3 must not start after the deadline expired. A test asserting only that 3 attempts occurred would miss the deadline violation.

## 14. Testing Example with WireMock and JUnit

WireMock can return a deterministic response sequence to count requests and verify retry ordering. The snippet below illustrates the idea; client and retry policy configuration depend on the project's library:

```java
stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("second"));

stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs("second")
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("third"));

stubFor(get(urlEqualTo("/dependency/status"))
    .inScenario("retry-then-success")
    .whenScenarioStateIs("third")
    .willReturn(okJson("{\"state\":\"READY\"}")));

var started = System.nanoTime();
var result = client.fetchWithRetry();
var elapsed = Duration.ofNanos(System.nanoTime() - started);

assertEquals("READY", result.state());
verify(3, getRequestedFor(urlEqualTo("/dependency/status")));
assertTrue(elapsed.compareTo(maxAllowedDuration) <= 0);
```

This example should be completed using the project's actual WireMock and client APIs. Duration assertions use a monotonic clock such as `System.nanoTime()` to measure elapsed time rather than a wall clock subject to time adjustments. Avoid millisecond-exact timing assertions on CI; use tolerance bounds and test individual backoffs using fake clocks where possible.

## 15. Using a Fake Clock to Test Timing Deterministically

Real-time tests are prone to flakiness from schedulers, CPU contention, GC, and CI load. If the retry implementation allows injecting a clock and sleeper, a fake clock can advance time without real waiting:

```java
interface TimeSource {
    Instant now();
    void sleep(Duration duration);
}

final class RetryPolicy {
    private final TimeSource time;
    // attempt limit, deadline and backoff configuration
}
```

With a fake clock, tests can verify:

- Backoff is requested the exact number of times and for the expected intervals.
- If the deadline expires before the next attempt, no new call is made.
- Cancellation during sleep terminates immediately.
- Jitter stays within valid bounds when the random source is also injected.
- Total logical duration matches the retry schedule.

Fake clocks do not fully replace real-time integration tests. Real-time tests remain necessary to verify transport timeouts, sockets, and schedulers behave as expected in the real runtime.

## 16. Avoiding Timing Measurement Mistakes

Measuring total duration via wall clock can fail if system time shifts due to NTP or manual adjustments. For durations within the same process, use a monotonic clock.

Distinguish between:

- **Wall-clock timestamp:** calendar time, useful for correlating logs across synchronized machines.
- **Monotonic duration:** elapsed time within one process, suited for timeouts and elapsed measurements.

Do not subtract timestamps from two unsynchronized hosts and treat the difference as an exact duration. For cross-machine timelines, record clock sources, timezones, estimated clock offsets, and use trace/span contexts for correlation.

Test timing must account for:

- DNS resolution and caching.
- TCP connect timeouts.
- TLS handshake timeouts.
- Request/response timeouts.
- Queueing and connection pool waits.
- Backoff and jitter.
- Serialization/deserialization.
- Retry policy overhead and finalization.
- Caller deadlines and cross-service request transit times.

If timeouts apply only to the response body while excluding pool wait or connect, total duration can far exceed the configured timeout. Measure from the caller boundary and inspect each phase.

## 17. Retry Budgets and Protecting Dependencies

Even if each operation has finite attempts, aggregate retries from many callers can overload a dependency. Retry budgets cap the ratio or volume of retries within a window.

For instance, a policy may allow at most one retry per N original requests or cap total retry rate per dependency. When the budget is exhausted, new operations can be denied retries and finish in a policy-defined state.

Tests must verify:

- Retry budgets are computed for the correct dependency and window.
- Initial attempts are not miscounted as retries when the policy distinguishes them.
- When budget is exhausted, zero new retry requests are sent.
- Budget exhaustion metrics increment.
- Budgets replenish per window or configured rules.
- One failing dependency does not degrade another dependency's retry budget outside design.

Retry budget differs from maxAttempts. MaxAttempts bounds one operation's retries; retry budget bounds aggregate retry load across many operations.

## 18. Coordinating Circuit Breakers and Retries

Retries and circuit breakers can operate together. Retries handle transient glitches within an operation; circuit breakers prevent continuing to call a broadly failing dependency.

Policy ordering affects call counts. If the retry loop sits inside the breaker, the breaker may record one logical operation after multiple attempts. If the breaker sits inside the retry loop, each attempt passes through the breaker and can be rejected individually. Understand the actual ordering.

Tests must verify:

- An OPEN breaker blocks new attempts per policy.
- Requests blocked by the breaker are not miscounted as sent wire requests.
- The retry loop terminates in an appropriate state such as REJECTED_BY_POLICY.
- When the breaker is HALF-OPEN, probe counts are bounded.
- Retries do not generate excessive parallel probes beyond limits.
- After dependency recovery, traffic ramps back up in a controlled manner.

The retry loop should not keep sleeping/backing off once the breaker is open and policy forbids retrying. Early termination should appear in final state and traces.

## 19. Verification Scenario Matrix

| Scenario | Dependency Result | Expected Call Count | Final State |
| --- | --- | ---: | --- |
| First-attempt success | Valid 200/OK | 1 | SUCCESS |
| Transient failure then success | 503, 503, 200 | 3 | SUCCESS |
| Non-retryable error | 400 or contract error | 1 | FAILED_NON_RETRYABLE |
| Always times out | Timeout on every attempt | Exactly maxAttempts | FAILED_RETRY_EXHAUSTED or DEADLINE_EXCEEDED |
| Deadline expires in backoff | Before next attempt | Attempts already started | DEADLINE_EXCEEDED |
| Caller cancels in backoff | Cancellation signal | Zero attempts after cancel | CANCELLED |
| Caller cancels in attempt | Request waiting | Zero retries after cancel | CANCELLED or per race rule |
| Uncertain write outcome | Server commits, response lost | Per policy and idempotency | UNKNOWN then reconcile |
| Retry budget exhausted | Widespread dependency failure | Zero extra retries | REJECTED_BY_POLICY |
| Circuit breaker OPEN | Request blocked before network | 0 new wire requests | REJECTED_BY_POLICY |
| SDK has hidden retries | Transport error | Wire requests exceed policy attempts | Test must detect actual count |
| Backoff with jitter | Repeated transient errors | Does not exceed attempt limit | Per outcome and deadline |

For each scenario, record logical operations, attempts, wire requests, per-attempt durations, backoffs, total elapsed time, final error, final state, and business effect count for writes.

## 20. Required Test Assertions

A thorough test checks multiple assertion layers:

**Call counts**

- Total attempts match policy.
- Zero attempts beyond maxAttempts.
- Zero new attempts after deadline or cancellation.
- Wire request count matches expectation after accounting for other retry layers.

**Timing**

- Each attempt stays within its allowed timeout, with appropriate tolerance.
- Backoffs fall within configured ranges.
- Total elapsed time does not exceed overall deadline.
- No unmeasured sleeps or queue waits outside budget.

**State**

- Logical operation ends in the right terminal state.
- Final error preserves root cause and attempt metadata.
- UNKNOWN undergoes reconciliation rather than being marked certain failure.
- No transitions from terminal states to new retries.

**Data correctness**

- Business effects occur exactly the expected number of times.
- Idempotency keys remain stable across attempts.
- No lost or duplicated transactions/messages.
- Final state in the source of truth aligns with client outcomes.

Asserting exception type alone is insufficient. A timeout exception can mask a policy making too many calls or a dependency already committing the operation.

## 21. Observability for Investigating Retries

Metrics and traces should let operators answer the same three questions:

- How many logical operations, attempts, and wire requests?
- Was time spent in attempts, backoff, or setup?
- Why did the operation end in that state?

Suggested metrics:

- dependency_operations_total by outcome.
- dependency_attempts_total by dependency and attempt outcome.
- dependency_retries_total by retry reason.
- dependency_retry_exhausted_total.
- dependency_deadline_exceeded_total.
- dependency_cancelled_total.
- dependency_retry_budget_rejected_total.
- Histogram dependency_operation_duration_seconds.
- Histogram dependency_attempt_duration_seconds.
- Histogram dependency_backoff_duration_seconds.
- Appropriate gauges or counters for retry budgets and circuit states.

Metric names should follow existing conventions. Avoid high-cardinality labels like operation ID, request ID, or user ID. Keep those IDs in logs and traces.

Traces should contain one span per logical operation and child spans per attempt, annotated with attempt number, retry reason, timeout, backoff, and terminal outcome. Do not log secrets, tokens, or sensitive payloads. Synchronize timestamps and propagate trace contexts across services to distinguish caller retries from dependency client retries.

## 22. Common Mistakes

- Confusing maxRetries with maxAttempts.
- Counting only logical operations without counting wire requests.
- Overlooking hidden retries in SDKs, proxies, or service meshes.
- Checking per-attempt timeouts without checking overall deadlines.
- Double-counting connect, pool wait, or backoff times.
- Retrying unrecoverable errors like bad credentials or invalid schemas.
- Starting new attempts after the caller cancelled.
- Failing to distinguish RETRY_EXHAUSTED from DEADLINE_EXCEEDED.
- Treating a write timeout as proof the server did not commit.
- Generating a new idempotency key per attempt.
- Making exact timing assertions that cause flaky CI tests.
- Using wall clocks to measure elapsed durations.
- Failing to verify final states or business effects.
- Omitting retry reasons and terminal outcomes in telemetry.

## 23. Timeout and Retry Acceptance Checklist

- [ ] Logical operations, attempts, wire requests, and business effects distinguished.
- [ ] Meanings of maxAttempts/maxRetries explicitly documented.
- [ ] All layers with hidden retries inventoried.
- [ ] Retryable and non-retryable errors classified per contract.
- [ ] Per-attempt timeouts and overall deadlines defined.
- [ ] Backoff, caps, and jitter documented and tested.
- [ ] Zero new attempts started after deadline expiration.
- [ ] Cancellation stops backoff and prevents further retries.
- [ ] Terminal states distinguish success, non-retryable, exhausted, deadline, cancelled, unknown, and policy rejection.
- [ ] Duration measured from caller boundary using a monotonic clock.
- [ ] Write requests use idempotency or reconciliation for uncertain outcomes.
- [ ] Business effect counts reconciled against logical operations.
- [ ] Retry budgets and circuit breakers coordinate accurately.
- [ ] Metrics/logs/traces record call counts, durations, and termination reasons.
- [ ] Tests cover success, transient failure, permanent failure, timeout, cancellation, deadline, and hidden retries.

A retry policy is only trustworthy when call counts stay within published limits, total duration stays within caller deadlines, and logical operations end in explainable states. Measure end-to-end, count attempts and actual wire requests separately, preserve idempotency for writes, and reconcile final outcomes. That way, retries boost resilience without generating unbounded load, stretching requests excessively, or corrupting data.
