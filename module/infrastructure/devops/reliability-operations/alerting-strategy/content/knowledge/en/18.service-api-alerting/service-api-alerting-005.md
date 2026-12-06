# Handling Dependency Failures, Timeouts, Retries, and Traffic Amplification

In **DEVOPS_ALERTING_STRATEGY**, a service rarely operates in isolation. An API may call databases, caches, message brokers, authentication services, or external APIs. When a dependency slows down or fails, requests can hang, time out, and be retried multiple times. If multiple layers retry together, traffic to the struggling dependency can surge and turn a localized failure into a widespread outage.

The operational goal is to bound the time and attempts a request consumes resources, retry only when there is a real chance of success, prevent retry storms, and detect user impact early. A safe strategy coordinates **timeouts/deadlines, bounded retries, backoff and jitter, idempotency, retry budgets, circuit breakers, bulkheads, and load shedding**. Alerts should watch both underlying errors and signs of amplification such as retry rates, connection pool saturation, and queue age.

## 1. Understanding a Request's Path Through Dependencies

A user request can traverse multiple components:

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> A[Service A]
    A --> B[Service B]
    B --> D[(Database)]
    B --> C[External API]
```

If Service B is slow, Service A may hold connections and workers while waiting. The gateway and client may also wait or retry. A failing dependency therefore not only errors itself, but ties up resources across every calling layer above it.

Distinguish error types:

| Error Type | Examples | Typically Appropriate Handling |
|---|---|---|
| Transient error | Brief connection reset, throttling, node just failed over | Can retry with limits if the request is safe and deadline remains |
| Persistent error | Dependency completely down, misconfiguration, bad DNS | Continuous retries will not recover; fail fast, breaker, or fallback |
| Input/business error | Validation, permissions, resource not found | Usually do not retry automatically |
| Overload error | HTTP 429, full queue, exhausted connection pool | Shed load, honor `Retry-After` if present, cap concurrency |
| Ambiguous outcome | Client timed out after the server may have committed a transaction | Do not retry blindly; require idempotency or check state first |

An HTTP 5xx does not automatically mean a request is safe to retry. Consider the operation type, API contract, specific error code, and whether the server may already have produced side effects.

## 2. Timeouts and Deadlines Protect Resources

A timeout bounds how long to wait for a single operation. A deadline is the final point in time by which the entire request is still allowed to complete. Once the deadline expires, downstream layers should cancel cancellable work and return an appropriate response instead of continuing to burn resources.

### Sizing Timeouts from the Request Budget

Suppose an API has a 800 ms response target. That budget must be divided across internal processing and dependencies. Example:

| Component | Reference Budget |
|---|---:|
| Gateway and input handling | 80 ms |
| Service A | 120 ms |
| Dependency B | 250 ms |
| Database | 200 ms |
| Overhead buffer and response serialization | 150 ms |
| **Total** | **800 ms** |

This is an allocation example only. Base yours on actual latency, high percentiles, dependency criticality, and API SLOs. Never set each dependency's timeout equal to the full SLO; if each layer uses the entire budget, total request duration will exceed the deadline.

### Timeout Types to Distinguish

- **Connect timeout:** limits time to establish a TCP/TLS connection or acquire from a pool.
- **Request/response timeout:** limits time waiting for the full response of a single call.
- **Read/write timeout:** limits time reading or writing data; long streams need separate policies.
- **Pool acquisition timeout:** limits time waiting to borrow a connection from a pool.
- **Overall deadline:** end-to-end time limit for the request across services.

Timeouts must be short enough to free resources when a dependency stalls, yet not so short that valid high-percentile requests turn into false failures. Track timeouts by dependency and operation to catch misconfigurations.

### Propagating Deadlines Across Layers

When Service A calls Service B, propagate the deadline or remaining time instead of granting B an unrelated fresh timeout. If the request only has 180 ms left, B should not keep working for 500 ms.

A simple rule:

```text
remaining_budget = request_deadline - current_time
dependency_timeout = min(configured_dependency_timeout, remaining_budget)

if remaining_budget <= 0:
    fail_fast_or_cancel()
else:
    call_dependency(timeout=dependency_timeout)
```

Network transit time can skew deadlines; use framework-supported deadline/cancellation mechanisms rather than relying on unsynchronized wall clocks across hosts. When a request is cancelled, verify that client and server libraries actually stop work rather than merely stopping waiting for the result.

## 3. Retry Only Transient Errors and Safe Operations

Every retry creates another execution of the request. Enable retries only when retryable conditions are defined and attempt counts are capped.

Retries may be appropriate when:

- The connection resets before the request is sent or before server processing begins.
- The dependency returns a transient error whose contract explicitly permits retries.
- The API returns HTTP 429 or 503 with retry guidance and sufficient deadline remains.
- A known transient failure is likely to clear quickly.

Do not retry automatically when:

- Validation or business errors cannot succeed without changing input data.
- `401`/`403` due to missing permissions or bad credentials.
- `404` when the resource does not exist per API contract.
- The request deadline has expired or the caller cancelled.
- The previous outcome is unknown and the operation has side effects without idempotency.
- The dependency is under sustained overload and retries will add load.

HTTP code lists are guidelines only; applications must follow the API's contract. Some APIs use different codes for transient errors, or return 500 even after an operation has committed.

### Idempotency Before Retrying Writes

An idempotent operation can be executed multiple times while yielding the same final business result as a single execution. GET is normally designed without side effects; POST to create a payment or order is typically not automatically idempotent.

For writes, use an idempotency key or unique request ID generated by the caller:

1. Caller sends the request with the same idempotency key on every retry.
2. Server stores the key, processing state, and outcome linked to the operation.
3. If the same key arrives again, the server returns the stored result or in-progress status instead of creating a duplicate transaction.
4. Keys need scoping, retention periods, and rules for handling differing payloads.

Never generate a new key on each retry; doing so turns one logical operation into multiple distinct operations. When a timeout occurs after the server may have committed, query status by key before deciding to resend.

## 4. Using Exponential Backoff and Jitter

Immediate retries can cause many clients to hammer a dependency right while it is overloaded. Exponential backoff increases wait intervals between attempts; jitter adds randomness so clients do not synchronize retries at the exact same instant.

A common full-jitter formula:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Where:

- `base` is the initial wait duration.
- `n` is the retry attempt index, starting from 0.
- `cap` is the maximum wait limit.
- `random(0, x)` picks a random duration between 0 and x.

For example, with `base=100 ms` and `cap=2 s`, maximum delays step through 100 ms, 200 ms, 400 ms, 800 ms, and 1,600 ms. Jitter spreads client retries over time instead of aligning them on fixed intervals.

If the server returns `Retry-After`, clients should honor it per contract while still enforcing overall deadlines and retry budgets. Never retry sooner than the server requests. Handle both integer-seconds and HTTP-date formats if the API supports them.

## 5. Bounding Retry Attempts and Retry Budgets

Capping attempts per request is the first line of defense. However, at very high traffic, even a single retry per request can add substantial load. A retry budget limits total allowed retries over a window or as a percentage of original requests.

Example policy:

- At most 2 retries after the initial attempt per request.
- Total service retries must not exceed 5% of original requests in a 1-minute window.
- When the retry budget is exhausted, return a controlled error or fallback rather than continuing to retry.
- Enforce separate concurrency limits for retries so they do not starve all workers/connections.

These numbers are examples only. Choose them based on dependency capacity, SLOs, transient error rates, and recovery characteristics. Count retries separately from original requests so additional load stays visible.

Retries should live at a single layer that has sufficient context on deadlines and idempotency. If client, gateway, Service A, and Service B all retry independently, total call counts can explode exponentially.

## 6. Understanding Traffic Amplification from Retries

Suppose a request traverses three layers: API Gateway, Service A, and Service B. Each layer allows up to 3 attempts (initial call plus two retries). In the worst case, calls at the bottom layer can multiply:

\[
3 \times 3 \times 3 = 27\text{ attempts}
\]

One initial request can generate up to 27 calls at the deepest dependency if every layer retries and each attempt triggers the next layer. If each layer allows 4 attempts, the count can reach \(4^3 = 64\). Actual numbers depend on where failures happen and retry logic, but the example shows how nested retries escalate load rapidly.

Signs of amplification:

- Request rate to a dependency rises even though user traffic did not rise proportionally.
- Retry count or retry ratio climbs rapidly.
- Connection pools, worker threads, or queues fill up with waiting requests.
- Latency climbs, causing more timeouts, which trigger even more retries.
- The slower the dependency becomes, the longer callers hold resources, overloading upstream systems too.

This is a positive feedback loop: errors slow requests; slow requests time out; timeouts trigger retries; retries increase load; higher load makes the dependency even slower.

```mermaid
flowchart TD
    A[Dependency slow or failing] --> B[Requests wait long and time out]
    B --> C[Client retries]
    C --> D[Traffic to dependency surges]
    D --> E[Capacity and connection pools exhausted]
    E --> A
```

To break the loop, reduce retries, limit concurrency, fail fast, use circuit breakers, and protect caller resources.

## 7. Circuit Breakers Prevent Calling Failing Dependencies

A circuit breaker monitors dependency call outcomes and temporarily stops sending requests when errors exceed a threshold. The goal is to avoid further overloading the dependency and to free caller resources.

Three common states:

| State | Behavior |
|---|---|
| Closed | Requests flow normally; breaker tracks failures and successes |
| Open | Requests fail fast or switch to fallback; dependency is not called during the open window |
| Half-open | Allows a limited number of probes to check if the dependency recovered; sufficient successes close it, failures reopen it |

Breaker opening thresholds should rely on error ratio, minimum sample count, and time window. Never trip on a single error during very low traffic. Nor should the open duration be overly long if the dependency can recover quickly and probes are safe.

When the breaker is open, the API must have clear behavior: fail fast with an appropriate code, serve cache/fallback if data is safely usable, or enqueue work into a bounded queue. Never fake success when the business operation did not complete.

A circuit breaker does not replace timeouts. A request can still hang before the breaker accumulates enough samples to open; timeouts protect individual calls, while breakers protect the system from continuing to call a degraded dependency.

## 8. Bulkheads, Concurrency Limits, and Load Shedding

Bulkheads isolate resources across dependencies or workloads. If one dependency slows down, it must not consume all of the service's workers, connections, or queues.

Common mechanisms:

- Separate connection pools or per-dependency connection caps.
- Semaphores/concurrency limits on concurrent calls to a dependency.
- Separate worker pools for background tasks and interactive requests.
- Bounded queues with length and message-age limits; reject or drop per policy when exceeded.
- Per-client/tenant rate limits so one caller cannot monopolize shared capacity.
- Load shedding: early rejection of low-priority requests when approaching resource exhaustion.

Load shedding needs transparent policies: appropriate error codes, retry guidance if safe, and never silently dropping critical transactions. With queues, distinguish rejecting before accepting a message from failing after acceptance; ack/redelivery mechanisms can create retries at the broker layer.

## 9. Combining Timeouts, Retries, and Deadlines in One Policy

Example policy for an API calling a dependency:

```yaml
dependency_call:
  name: payment-gateway
  overall_request_deadline: 800ms
  connect_timeout: 100ms
  per_attempt_timeout: 250ms
  max_attempts: 2
  retryable_conditions:
    - connection_reset_before_processing
    - http_503
    - http_429_with_retry_after
  backoff:
    strategy: exponential_full_jitter
    base: 100ms
    cap: 300ms
  retry_budget_percent: 5
  concurrency_limit: 40
  circuit_breaker:
    minimum_samples: 20
    failure_ratio: 0.5
    open_duration: 10s
```

This is an illustrative configuration, not universal defaults. Ensure total time across attempts, backoff, and internal work never exceeds the overall deadline. For instance, two attempts up to 250 ms each plus 100 ms backoff can already take 600 ms, before counting gateway time, internal processing, and other dependencies; verify the end-to-end budget.

An execution flow:

1. Check whether the caller still has remaining deadline.
2. Check circuit breaker and concurrency limit.
3. Call the dependency with a timeout not exceeding remaining time.
4. If successful, return the result.
5. On error, check if the error is retryable and the operation is idempotent.
6. Check max attempts and retry budget.
7. Wait for backoff/jitter without exceeding deadline; honor `Retry-After` if present.
8. Retry or return a controlled error/fallback.
9. Emit metrics and traces for attempts, retry reason, breaker state, and wait time.

Never retry a request if remaining time is too short for a meaningful attempt. Avoid holding a worker thread during backoff waits if non-blocking rescheduling is possible.

## 10. Handling Retries in Messaging Systems and Background Jobs

For queues or job workers, retries can come from the application, broker redelivery, or visibility timeouts. If all three layers retry, a single message may execute repeatedly.

Safe design requires:

- Idempotent consumers or deduplication keys.
- Bounded retry policies with backoff; never requeue immediately in a tight hot loop.
- Separating transient errors from unrecoverable data/validation errors.
- Dead-letter queues (DLQ) for messages exceeding max attempts, backed by investigation and controlled replay workflows.
- Visibility/ack timeouts tuned to processing duration; do not let the broker redeliver while a consumer is still legitimately processing.
- Replay rate limits so recovering dependencies are not overwhelmed.

A dead-letter queue is not a trash bin to ignore errors. Maintain metrics on message count, oldest message age, failure reason, and responsible owner.

## 11. Observing and Alerting on Dependency Failures

To detect dependency failures and retry amplification, monitor both request quality and resource consumption:

| Signal | Suggested Metric | Operational Question |
|---|---|---|
| Dependency error rate | `dependency_requests_total{outcome}` | Which dependency is failing and with what error type? |
| Timeouts | `dependency_request_timeouts_total` | How many requests timed out? |
| Retries | `dependency_retry_attempts_total{reason}` | Which errors are driving retries? |
| Retry ratio | retries / original requests | What percentage of traffic is extra generated load? |
| Latency | histogram by dependency/operation | Are p95/p99 exceeding timeout budgets? |
| Circuit breaker | state, open count, rejected calls | Is the breaker tripping repeatedly or failing to recover? |
| Pool/concurrency | active connections, pending acquisitions, in-flight calls | Is the caller exhausting resources? |
| Queue | depth, oldest message age, redelivery, DLQ | Is work piling up or looping? |
| User impact | SLI success rate, latency, burn rate | Are users actually affected? |

Label by `service`, `dependency`, `operation`, `environment`, and `region`. Avoid putting request IDs or user IDs into metric labels because cardinality grows rapidly; use access-controlled traces/logs to inspect individual requests.

### Alerts Should Focus on Impact and Trends

Example alert conditions:

- API SLI breaches threshold or SLO burn rate is high across short/long windows.
- Dependency timeout rate rises alongside user latency.
- Retry ratio exceeds baseline or retry budget is exhausted.
- Circuit breaker stays open or rejected request count rises.
- Connection pool pending acquisitions grow along with worker saturation.
- Queue oldest-message age exceeds SLA or DLQ grows rapidly.
- Dependency lacks telemetry or scrape failures prevent health evaluation.

Do not page solely because a retry counter rose if users are still served well and retries remain within budget. Conversely, if retries are masking a failing dependency while user latency and SLOs degrade, page the service/dependency owner according to defined routing.

## 12. Example: Retry Storm Degrading Checkout

Suppose Checkout calls Payment Gateway. The gateway begins returning 503s and latency spikes:

| Time | Event | Expected Response |
|---|---|---|
| 10:00 | Gateway p99 rises from 120 ms to 900 ms | Timeout and dependency latency alerts begin warning |
| 10:02 | Clients retry immediately; retry ratio hits 35% | Cap retries, enforce backoff/jitter and retry budget |
| 10:04 | Checkout connection pool nearly exhausted; API latency breaches SLO | Bulkhead/load shedding; page Checkout and Payments teams |
| 10:05 | Circuit breaker opens as failure ratio crosses threshold | Fail fast or safe fallback; shed calls to Gateway |
| 10:08 | Gateway recovers; breaker enters half-open | Allow limited probes and monitor results |
| 10:10 | Probes succeed steadily; breaker closes | Ramp traffic gradually; do not replay entire backlog at once |
| 10:15 | SLI and retry ratio return to normal | Verify recovery and observe before resolving incident |

In this incident, merely increasing timeouts makes requests hold workers longer. Merely increasing retries overloads the Gateway further. Time, attempt counts, and concurrency must all be bounded simultaneously while protecting user flows with appropriate fail-fast/fallback behavior.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Overly long or missing timeouts | Workers/connections held; requests pile up | Set connect, pool, and request timeouts within deadline |
| Every layer retries multiple times | Exponential request amplification | Pick one primary retry layer; cap attempts and budget |
| Retries without backoff/jitter | Clients retry in lockstep, creating a retry storm | Exponential backoff with jitter and cap |
| Retrying non-idempotent writes | Duplicate transactions or side effects | Idempotency keys and status checks before retry |
| Retrying validation/auth errors | Adds load with zero chance of success | Classify retryable errors per contract |
| Retrying after deadline expires | Wastes resources for a useless result | Propagate deadlines and fail fast |
| No concurrency limit | Retries consume all connections/workers | Bulkheads, semaphores, and load shedding |
| Breaker without half-open/limited probes | Recovering dependency gets slammed immediately | Small probes, gradual ramp-up, and monitoring |
| Replaying DLQ too fast | Just-recovered dependency overloads again | Rate-limit replay and watch backlog |
| Monitoring dependency errors without user SLIs | Cannot tell if failures impact users | Link dependency telemetry to SLOs and business signals |

## 14. Implementation and Operations Checklist

Before enabling retries for a dependency, verify:

- [ ] Timeouts exist for connect, pool acquisition, and request/response.
- [ ] An overall deadline exists and is propagated across layers.
- [ ] Retryable errors are defined according to the dependency contract.
- [ ] Write operations use idempotency keys or duplicate-prevention mechanisms.
- [ ] Max attempts, exponential backoff, jitter, and caps are configured.
- [ ] Retry budgets and concurrency limits are in place.
- [ ] No unintended multi-layer nested retries exist.
- [ ] Circuit breakers, bulkheads, or load shedding fit component criticality.
- [ ] Queues have size limits, dead-letter handling, and replay rate controls where applicable.
- [ ] Metrics exist for timeouts, retry reasons, retry ratio, breakers, pools, queues, and user SLIs.
- [ ] Alerts target user impact and retry amplification, not just infrastructure metrics.
- [ ] Runbooks explain how to reduce retries, inspect/open breakers, shift traffic, and recover gradually.
- [ ] Tested slow dependencies, 429/503 errors, connection resets, ambiguous write outcomes, and recovery after breaker open.

## 15. Failure-Mode Drills

Test in safe environments or under approved chaos engineering procedures:

1. Increase dependency latency to confirm timeouts and deadlines trigger properly.
2. Inject controlled 503/429 responses to verify retry policies, `Retry-After`, and backoff.
3. Drop connections after the server may have committed to test idempotency.
4. Increase traffic and errors together to verify retry budgets, concurrency limits, and bulkheads.
5. Trip the circuit breaker open, then restore the dependency to test half-open and probing.
6. Build up a backlog and recover to verify replay does not cause traffic spikes.
7. Verify alerts route to the right service owner with runbooks and user-impact data.

Establish stop criteria, blast-radius limits, and an observer. Never intentionally overload production dependencies outside approved plans.

A good timeout and retry strategy does not try to make every single request succeed at all costs. It protects user deadlines, caps extra load, and preserves capacity for remaining layers to serve traffic. When dependency errors, timeouts, retry ratios, breaker states, and SLOs are measured together, on-call engineers can separate the original dependency fault from amplification caused by recovery mechanisms themselves.
