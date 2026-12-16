# Interaction between retry, timeout, circuit breaker, and fallback

## Objectives

Retry, timeout, circuit breaker, and fallback often appear together in a single dependency call. Each mechanism solves one part of the problem: timeout bounds wait time; retry reattempts transient failures; circuit breaker stops continuing to call a dependency showing persistent failure signs; fallback provides an alternative option or degraded response. If coordinated poorly, these mechanisms can cancel out each other's benefits. For example, many retries inside a long timeout can hold threads and connections too long; a circuit breaker can be tripped by a burst of attempts from a single logical request; a fallback can call the very same failing dependency; or a caller timeout ends while the server keeps executing side effects.

Proper design treats all four mechanisms as a unified policy for a logical operation. The policy needs a total deadline, per-attempt timeout, error classification, retry budget, breaker scope, fallback triggers, and clear response semantics. Every layer must know the remaining time and dependency state; every path must preserve idempotency, resource bounds, and data invariants.

This lesson belongs to the **Isolation and Circuit Breaking** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers coordinating execution order, allocating timeout budgets, defining retryable vs. breaker-tripping errors, avoiding retries when the breaker is open, designing safe fallbacks, handling unknown outcomes, observing both attempt-level and logical-operation behavior, and testing fault combinations. The goal is proving the service reacts rapidly to failing dependencies, does not amplify load, and still returns contract-compliant outcomes.

## 1. Role of each mechanism

| Mechanism | Question it answers | Primary effect | Limitation |
|---|---|---|---|
| Timeout | How long may a single wait last? | Frees the caller and bounds wait time | Does not guarantee the server stopped processing |
| Retry | Should the just-encountered error be retried? | Recovers from transient errors | Can multiply load or create duplicate side effects |
| Circuit breaker | Should calls to the dependency continue right now? | Stops requests from piling onto failing dependencies | Does not fix the dependency and does not guarantee fallback correctness |
| Fallback | Is there a safe alternative when the primary path fails? | Preserves degraded functionality or returns clear status | Can return stale data or wrong results if semantics are ambiguous |

These mechanisms relate to one another without replacing one another:
- Timeout bounds each wait and the overall deadline.
- Retry decides whether to issue another attempt.
- Circuit breaker decides whether calls to the dependency are currently permitted.
- Fallback decides what the service does when the primary path cannot proceed.

A request can time out while the breaker remains closed; a breaker can open before a request hits its deadline; a fallback can succeed even while the primary dependency stays down. Observe each decision separately.

## 2. Distinguishing attempts from logical operations

A logical operation is the caller's business intent, such as reading an order status or creating a payment. One operation may generate multiple attempts to a dependency. Retries increase attempt counts without creating new logical intent.

Distinguish:
- **Logical operation:** the business task to complete.
- **Attempt:** a single call to the dependency.
- **Retry:** a subsequent attempt for the same logical operation.
- **Fallback execution:** an alternative processing path when the primary path cannot continue.
- **Final outcome:** success, degraded success, rejected, failed, or unknown per contract.

For example, a caller sends a profile read request:
1. First attempt times out.
2. First retry receives 503.
3. Circuit breaker opens due to error threshold.
4. Service reads a cache still within freshness limits.
5. Caller receives a degraded result carrying a data timestamp.

This is one logical operation with two dependency attempts and one fallback execution. Counting only HTTP request successes can make reports miss that the primary dependency is failing and the cache is serving older data.

For operations with side effects, every attempt must use the same operation identity/idempotency key. A timeout or lost response does not prove a prior attempt did not commit.

## 3. Coordination order within a request

A typical policy can follow this flow:

~~~text
Receive logical request
        |
        v
Create/receive total deadline and operation ID
        |
        v
Enough budget left in deadline?
        | no
        +----------------------> Return deadline exceeded
        |
       yes
        v
Check circuit breaker
        | OPEN
        +----------------------> Try safe fallback
        |
      CLOSED / HALF-OPEN permit
        v
Execute one attempt with bounded timeout
        |
        +------ success -------> Return primary result
        |
        +------ permanent -----> Return business error
        |
        +------ transient -----> Check retry budget, attempts,
        |                         deadline, and breaker state
        |                              |
        |                              v
        |                         Backoff + jitter
        |                              |
        |                              v
        |                         Next attempt
        |
        +------ unknown -------> Lookup / reconcile
                                       |
                                       v
                               Fallback or pending outcome
~~~

This diagram illustrates one way to organize a policy. Exact callback order depends on the framework, yet ensure the breaker is checked before every dependency call, not just before the initial logical request. If the breaker opens after the first attempt, remaining retries must not keep calling the dependency as if the breaker had not changed state.

### Core rules

- Every attempt must fit inside the total deadline.
- Every dependency call must go through the appropriate breaker.
- Do not retry permanent errors.
- Do not retry unknown outcomes with new side effects.
- Do not use fallback if it violates freshness, security, or data invariants.
- When no safe path remains, return an explicit error or pending status.

## 4. Per-attempt timeout and total deadline

Per-attempt timeout bounds wait time for one dependency call. Total deadline bounds time for the entire logical operation, including queue wait, connection acquisition, attempts, backoff, and fallback.

Example:
- Total deadline: 4 seconds.
- Connection acquisition: max 200 ms.
- Attempt timeout: max 1 second.
- Backoff: 100 ms then 200 ms.
- Fallback: max 300 ms.

Numbers must be tuned to SLOs and tail latency. You cannot simply add configured timeouts while ignoring queue waits, connection pool waits, serialization, or scheduler delays.

### Computing timeout from remaining budget

Before each attempt:

\[
attemptTimeout = \min(configuredAttemptTimeout,\ remainingDeadline - reserve)
\]

Reserve is the time kept for cleanup, fallback, or returning a response. If remaining deadline is insufficient for a useful attempt, stop retrying.

### Deadline propagation

Propagate deadlines or remaining budgets across service boundaries. If each service independently sets a fresh timeout unrelated to the caller's deadline, end-to-end duration can exceed SLOs. Use a monotonic clock in-process to measure durations; use UTC timestamps for logs and correlation.

A client-side timeout only ends the client's wait. It does not automatically cancel work on the server or external provider. For side effects, use cancellation semantics, idempotency, and status lookups.

## 5. Classifying timeouts and attempt outcomes

Not all timeouts carry the same meaning.

| Situation | What can be known | Action |
|---|---|---|
| Connection acquisition timeout before sending request | Dependency likely never received the operation | Conditional retry within budget |
| Connect timeout | Request likely did not reach application, depending on protocol | Classify per client/transport semantics |
| Read timeout after sending request | Server may have already processed it | Unknown outcome if side effects exist |
| Server returns explicit 503 | Dependency rejected or failed per response | Bounded retry if policy allows |
| Server returns validation error | Invalid input | Do not retry |
| Caller deadline expires while waiting | Caller has no time left | Stop new attempts; handle outcome if request was sent |
| Commit response lost | Transaction may have committed | Look up by operation identity |

If the breaker counts all timeouts as dependency failures, it can open while the dependency is slow yet still completing some operations. That can be the right policy if latency violates SLOs, provided thresholds reflect objectives and are tested.

## 6. Retry policy must fit within the deadline

Retries help only if enough time remains for the next attempt to finish and return before the deadline.

A retry policy needs:
- List of retryable errors.
- Maximum attempts or maximum retries.
- Per-attempt timeout.
- Exponential backoff and jitter.
- Retry budget by dependency/service/tenant.
- Total deadline.
- Cancellation behavior.
- Idempotency requirement.
- Unknown-outcome rules.

### Example

Suppose 900 ms remain on the deadline, configured attempt timeout is 700 ms, and next backoff would be 400 ms. You cannot start that retry and hope the caller waits longer. The policy should:
- Skip the new attempt if delay plus minimum attempt budget exceeds the deadline.
- Switch to fallback if fallback can complete safely within the remaining budget.
- If no valid fallback exists, return deadline exceeded or unknown status per contract.

Do not automatically extend deadlines just because retries have not succeeded yet.

## 7. Which attempts does the circuit breaker operate on?

A circuit breaker typically tracks call outcomes to a dependency within a scope. However, frameworks may place the breaker outside or inside the retry decorator, producing different semantics.

### Breaker inside retry

Each attempt passes through the breaker:
- First-attempt failures are recorded.
- Subsequent retries must acquire a fresh permit.
- If the threshold is crossed, the breaker can open and block further retries.
- Fallback executes once no valid attempts remain.

This is usually the easiest way to guarantee every dependency call is protected by the breaker.

### Breaker outside retry

One logical operation containing the entire retry loop counts as a single call through the breaker:
- One operation can issue multiple dependency attempts.
- The breaker receives only a single final summary outcome.
- A request can keep retrying even after consecutive dependency errors.
- The breaker trips slower than with attempt-level accounting.

This can suit some frameworks, though decorator order and metric semantics must be verified carefully. Do not assume annotation or wrapper names automatically indicate whether the breaker counts attempts or logical operations.

### Design decisions

Document clearly:
- Whether the breaker counts individual attempts or logical operation outcomes.
- Whether the retry loop checks the breaker before each attempt.
- Which errors increment the failure count.
- Whether timeouts/slow calls are counted.
- Whether fallback failures affect the primary dependency's breaker.
- Whether a half-open permit covers one attempt or an entire retry sequence.

Avoid letting fallback errors trip the primary dependency's breaker for the wrong reason. Track breakers per dependency or appropriate operation class.

## 8. Circuit breaker states and interaction with retries

A circuit breaker commonly has three states:
- **Closed:** permits calls and records outcomes.
- **Open:** blocks dependency calls for a duration or until a reset condition.
- **Half-open:** permits limited probes to evaluate recovery.

### When the breaker transitions Open mid-retry sequence

Example:
1. Attempt 1 times out and counts as a failure.
2. Attempt 2 returns 503.
3. Failure threshold is reached.
4. Breaker transitions to Open.
5. Retry loop wants to send attempt 3.

Attempt 3 must be blocked by the breaker. Do not continue calling the dependency merely because the retry loop started before the breaker opened.

### Half-open and retries

Half-open probes must be bounded. If a probe is retried multiple times, a single "probe" can produce many requests and overload a recovering dependency. Specify:
- One half-open permit corresponds to one attempt, or
- A logical probe has a tiny retry budget accounted explicitly in capacity.

Prevent all instances from transitioning to half-open and bursting probes together. Jitter, distributed coordination, or per-instance probe concurrency may be needed to reduce herd behavior.

## 9. Choosing circuit breaker thresholds and windows

A breaker can open based on:
- Failure ratio in a rolling window.
- Consecutive failures.
- Slow-call ratio.
- Minimum calls required for evaluation.
- Timeout/error classes.
- Rolling counts by time or request volume.

Consider:
- Natural baseline error rate.
- Low/high traffic volumes.
- Latency SLOs.
- Whether the dependency experiences burst failures.
- Whether a single tenant or route can trip the service-wide breaker.
- Whether the breaker flaps.

Under low traffic, a few failures can spike the failure ratio. Minimum call volume or consecutive-failure thresholds help avoid false opens. Conversely, too high a threshold makes the breaker react too slowly.

Breaker scope should reflect failure domains. Failures on a non-critical endpoint should not necessarily open the breaker for all operations on the same host if they have independent capacity and semantics.

## 10. Fallback is a contract, not a catch-all branch

Fallback must return an outcome with explicit semantics. It may be:
- Cache still within freshness limits.
- A replica with a sufficiently recent watermark.
- Snapshot or static data.
- Degraded functionality.
- A durably persisted pending outcome.
- Clear rejection when no safe alternative exists.

### Fallback must define

- Trigger conditions: timeout, breaker open, 429, specific errors, or near-exhausted deadline.
- Alternative data source.
- Freshness/staleness limit.
- Fields or operations excluded from fallback.
- Response status and degraded indicator.
- Whether side effects occur.
- Dedicated fallback timeout and capacity.
- Conditions for exiting degraded mode.
- How fallback rate and outcomes are measured.

Do not use a catch-all returning HTTP 200 with default values for every error. That can turn a dependency outage into silent bad data.

### Fallback needs its own timeout

If the cache or replica is also slow, fallback must not hold requests endlessly. Use remaining budget, a dedicated timeout, and resource isolation. If fallback fails, return an explicit status instead of calling back into the primary dependency via an uncontrolled alternate route.

## 11. Cache fallback and staleness limits

Caching can preserve read availability when a primary dependency is unavailable, yet old data may not suit every function.

For example:
- Catalogs and static content may tolerate minutes of staleness.
- Shipment status may tolerate staleness within a published window.
- Account balances, access permissions, and inventory require tighter freshness.
- Payment status should not be guessed from stale cache when transaction outcome is unknown.

Record:
- Cache timestamp and source version.
- Maximum stale age.
- Read-your-writes requirements.
- Invalidation behavior.
- Fallback on cache miss.
- Conditions forbidding stale values.

### Stale-if-error

If policy allows stale-if-error:
- Use only when age is below threshold.
- Tag the response as degraded.
- Do not use for write decisions or authorization unless contractually allowed.
- Measure stale response counts and age distributions.
- Stop falling back once data exceeds limits.

Do not treat stale cache hits as normal successes if users receive old data; SLIs may need to classify degraded successes separately.

## 12. Fallback can cause cascading failures

Fallback is not free. It can overload another dependency:
- Primary database fails, and all requests shift to a read replica.
- Replica lacks capacity, latency spikes, and the replica's breaker opens.
- Service hits cache-miss paths, and a cache stampede floods the origin.
- Queue fallback absorbs all requests, growing backlogs and storage.
- Static fallback bypasses validation and corrupts business state.

### Controlling fallbacks

- Dedicated bulkhead for fallback.
- Concurrency cap.
- Cache request coalescing/single-flight.
- Queue capacity and TTL.
- Admission control.
- Freshness guard.
- Separate, usually tighter retry policy.
- Metrics for fallback traffic and dependency load.
- Stop conditions when fallback is no longer safe.

Do not build long unbounded fallback chains. If primary, secondary, and cache all fail, the system needs clear terminal behavior.

## 13. Coordinating fallback with permanent errors and unknown outcomes

Fallback must not mask all error types.

### Permanent errors

Validation, authorization, or business rule failures must be returned accurately. Do not fall back to a value letting the operation continue if that violates the contract.

### Unknown outcomes

If a payment request times out after sending:
- Do not assume the payment failed.
- Do not fall back by creating a new payment.
- Look up status by idempotency key/reference.
- If already succeeded, return the stored result.
- If proven not executed yet, retry with the same key.
- If still unknown, keep pending/unresolved and reconcile.

### Read vs. write fallbacks differ

Read fallbacks can return stale data per policy. Write fallbacks are harder because they must ensure durability, ordering, and idempotency. Queue writes only when the contract accepts asynchronous processing, durable acceptance, pending states, and reconciliation.

## 14. Avoiding nested retries and fallbacks

A common design flaw is a fallback calling another client that has its own retries, breaker, and fallback. Total requests and duration can blow past every budget.

Example:
- Service A calls B with a 1-second timeout.
- A retries 3 times.
- A's fallback calls cache service C.
- C misses and calls B via a different client.
- That client retries 3 times as well.

One logical request can trigger numerous calls to B even though A's breaker is already open.

### Principles

- Assign a single retry owner per dependency.
- Fallbacks must not silently loop back to the same dependency.
- Propagate deadlines and operation IDs across fallbacks.
- Set a total retry budget, not only per-client budgets.
- Separate breakers for different dependencies.
- Use traces to verify the call graph.
- Cap fallback chain depth.
- If a fallback calls a new dependency, give it its own budget and isolation.

## 15. Example coordinated policy

An illustrative policy for a read operation:

~~~yaml
operation: order-summary-read
deadline_ms: 1800

primary_dependency:
  name: order-query
  attempt_timeout_ms: 500
  retry:
    max_attempts: 2
    retryable:
      - connection_reset
      - http_503
      - timeout_before_response
    backoff:
      type: exponential
      base_ms: 80
      cap_ms: 180
      jitter: full
    retry_budget_ratio: 0.05
  circuit_breaker:
    scope: order-query-read
    minimum_calls: 20
    failure_ratio: 0.5
    slow_call_threshold_ms: 450
    open_duration_ms: 3000
    half_open_max_calls: 2

fallback:
  type: cache
  timeout_ms: 150
  max_stale_ms: 60000
  response_state: degraded
  enabled_for:
    - timeout
    - breaker_open
    - http_503
  disabled_for:
    - authorization_error
    - validation_error
    - unknown_write_outcome
~~~

Values are illustrative only. Real configurations must match SLOs, dependency capacity, traffic profiles, and framework semantics. If the framework places retry outside the breaker, verify that every attempt still checks the breaker as designed.

## 16. Pseudocode example

~~~text
function execute(operation, deadline, operationId):
    remaining = deadline.remaining()

    if remaining <= 0:
        return DEADLINE_EXCEEDED

    while attempts < maxAttempts:
        if deadline.remaining() < minimumAttemptBudget:
            break

        permit = breaker.acquirePermit()

        if permit.denied:
            return executeSafeFallbackOrUnavailable(
                operation,
                deadline.remaining()
            )

        attemptTimeout = min(
            configuredAttemptTimeout,
            deadline.remaining() - fallbackReserve
        )

        result = callPrimary(
            operation,
            operationId,
            attemptTimeout
        )

        breaker.record(permit, result)

        if result.success:
            return PRIMARY_SUCCESS(result)

        if result.permanent:
            return mapPermanentError(result)

        if result.outcomeUnknown:
            return lookupOrReconcile(operationId, deadline)

        if not result.retryable:
            break

        if attempts == maxAttempts:
            break

        delay = backoffWithJitter(attempts)

        if delay + minimumAttemptBudget > deadline.remaining():
            break

        if retryBudget.exhausted:
            break

        sleepWithCancellation(delay)
        attempts = attempts + 1

    return executeSafeFallbackOrUnavailable(
        operation,
        deadline.remaining()
    )
~~~

This pseudocode illustrates core decisions. Production implementations must handle state-transition races, permit lifecycles, cancellations, late responses, telemetry, and timeout/unknown-outcome semantics.

## 17. Observing interactions of the four mechanisms

Monitor both logical operations and dependency attempts.

### Metrics

- Logical request count and completion rate.
- Attempt count per dependency.
- Retry/initial ratio.
- Attempt timeouts and end-to-end deadline exceeded counts.
- Circuit breaker states/transitions.
- Breaker rejected/short-circuited calls.
- Half-open probe successes/failures.
- Fallback activation rate by reason.
- Fallback success/failure and stale age.
- Retry budget exhaustion.
- Dependency latency/error rate.
- Bulkhead saturation and queue wait.
- Unknown outcomes and reconciliation age.
- Verified goodput and business invariant violations.

Do not use high-cardinality operation IDs or user IDs as metric labels. Use logs/traces to trace individual operations.

### Trace spans

A trace should capture:
- Logical operation span.
- Each dependency attempt.
- Timeouts and remaining deadlines.
- Breaker permits/states.
- Retry delays and attempt numbers.
- Fallback span and source.
- Final outcome: primary, degraded, rejected, failed, or unknown.

If fallback runs while traces show only a successful request, the team cannot see that the primary dependency is failing.

### Logs

Log policy version, dependency, error class, attempt number, breaker state, fallback reason, stale age, redacted operation ID, and final outcome. Do not log sensitive payloads or secrets.

## 18. Fault injection matrix for retry, timeout, breaker, and fallback interactions

| Scenario | Fault | Expected behavior |
|---|---|---|
| Transient error | A few 503s then recovery | Retries within budget, request succeeds |
| Hanging dependency | No response returned | Attempt times out, breaker accumulates errors, fallback or fail-fast |
| Slow-call degradation | Responses slower than threshold | Breaker reacts per slow-call policy |
| Breaker open | Dependency keeps failing | No further primary attempts sent |
| Breaker half-open | Dependency just recovering | Bounded probes, no burst |
| Retry budget exhausted | Many operations failing together | Retries blocked, fallback per contract |
| Near-expired deadline | Backoff exceeds remaining time | No futile attempts started |
| Slow fallback | Cache/replica also delayed | Fallback times out and clear terminal response |
| Stale fallback | Cache exceeds freshness limit | Stale data outside contract is not used |
| Fallback stampede | Concurrent cache misses | Request coalescing/concurrency cap protects origin |
| Unknown write outcome | Response lost after commit | Status lookup, no blind side-effect retries |
| Permanent error | 400/403/business reject | No retries or fallback bypassing validation |
| Dependency flapping | Continuous up/down | Breaker stable, no synchronized retries |
| Multi-layer retry | Multiple clients retrying | Total attempts remain within budget |
| Caller cancellation | Caller cancels during backoff | No new attempts created |
| Recovery burst | Dependency just recovered | Half-open and ramp-up avoid overload |

## 19. Sample test case: prolonged dependency failure then recovery

**ID:** ICB-RETRY-FALLBACK-01

**Objective:** prove retry, timeout, breaker, and fallback coordinate to respect deadlines and prevent retry storms.

**Preconditions:**
- Primary dependency and fallback cache/snapshot exist.
- Total deadline and per-attempt timeout configured.
- Retry policy has max attempts, backoff, jitter, and budget.
- Breaker has closed/open/half-open thresholds.
- Fallback has freshness limit and dedicated timeout.
- Operation-level and attempt-level metrics/traces enabled.
- Kill switch and stop conditions ready.

**Execution:**
1. Run baseline while primary is healthy.
2. Inject high latency then transition to controlled timeouts/503s.
3. Send concurrent workload per defined profile.
4. Verify attempt timeouts do not exceed deadline.
5. Verify retries use backoff/jitter and stop when budget/attempt limit exhausts.
6. Monitor breaker transitioning to Open per threshold.
7. Verify new requests stop calling primary while breaker is Open.
8. Verify fallback uses only data within freshness limits and returns degraded status.
9. Slow down fallback or trigger cache misses to check timeouts/isolation.
10. Restore primary.
11. Monitor half-open probes under bounded concurrency.
12. Gradually ramp up traffic once probes succeed.
13. Measure retry bursts, dependency saturation, goodput, and latency.
14. Reconcile operation IDs, duplicate effects, and unknown outcomes.

**Pass criteria:**
- All attempts remain within deadline and retry budget.
- Breaker blocks primary calls when Open.
- Half-open probes are bounded.
- Fallback does not violate freshness or correctness contracts.
- Permanent/unknown outcomes are not blindly retried.
- Dependency is not re-overloaded upon recovery.
- Logical operations have traceable final outcomes.
- SLIs, goodput, and invariants meet acceptance criteria.

## 20. Pass/fail criteria

| Group | Pass condition | Fail condition |
|---|---|---|
| Timeout | Per-attempt and total deadlines enforced | Requests hold resources past deadline |
| Retry | Retries only eligible errors with attempt/budget caps | Retries permanent errors or indefinitely |
| Breaker | Every primary attempt checks breaker | Retries keep calling while breaker is Open |
| Breaker accounting | Clear failure/slow-call semantics | Single logical operation skews metrics or breaker scope |
| Half-open | Bounded probe concurrency | Multiple instances create recovery bursts |
| Fallback | Honors freshness, security, and business semantics | Returns false success or wrong data |
| Unknown outcome | Lookup/reconciliation before side-effect retry | Timeout treated as rollback |
| Resource isolation | Fallback and primary have fitting budgets | Fallback exhausts other resources |
| Recovery | Traffic ramps gradually and dependency stabilizes | Dependency crashes again from burst |
| Observability | Attempts and logical outcomes distinguishable | Only one final response with unclear cause |

A request ending with a degraded fallback can pass if allowed by contract, data stays within freshness limits, and the journey preserves invariants. A request returning HTTP 200 with bad data or bypassed authorization fails.

## 21. Common mistakes

**Placing retry outside breaker without per-attempt checks.** The breaker may fail to block subsequent retries. Verify decorator ordering and permit lifecycles.

**Overly long timeouts.** Threads and connections stay held while the dependency hangs. Allocate deadlines per journey.

**Retrying all timeouts.** Timeouts after sending side effects may be unknown outcomes. Look up status before retrying.

**Missing jitter.** Multiple clients retry at the exact same time. Use jitter and retry budgets.

**Breaker opening too slowly.** Retry attempts keep piling onto the dependency. Verify attempt-level accounting and thresholds.

**Breaker opening too sensitively.** A few brief errors block functionality. Choose suitable minimum calls, rolling windows, and scopes.

**Fallback calling primary again.** System keeps loading the failing dependency via another route. Isolate dependencies and bound fallback chains.

**Fallback without timeouts.** Backup paths can hang too. Use remaining deadline and dedicated timeouts.

**Using stale cache for all data.** Can corrupt permissions, balances, or inventory. Set freshness contracts per field/journey.

**Half-open permitting too many probes.** Recovering dependency gets overloaded again. Limit concurrency and ramp up.

**Failing to distinguish degraded success from normal success.** SLIs can mask dependency outages. Tag outcomes and fallback reasons.

**Counting only logical requests.** Hides attempt amplification. Measure attempt rates and logical goodput separately.

**Not checking cancellation.** Retry loops continue after the caller gave up. Propagate cancellations and deadlines.

## 22. Retry, timeout, circuit breaker, and fallback coordination checklist

### Policy and timing

- [ ] Total deadline propagated across services.
- [ ] Per-attempt timeout fits within remaining budget.
- [ ] Connection/queue waits accounted for in deadlines.
- [ ] Retryable, permanent, and unknown outcomes distinguished.
- [ ] Maximum attempts, backoff, jitter, and retry budget defined.
- [ ] No new retry started without sufficient useful time left.
- [ ] Cancellation halts backoffs and new attempts.

### Circuit breaker

- [ ] Breaker scoped appropriately by dependency/operation.
- [ ] Clarified whether breaker counts attempts or logical operations.
- [ ] Retry sequence checks breaker before each primary attempt.
- [ ] Failure and slow-call thresholds verified.
- [ ] Open state blocks primary calls.
- [ ] Half-open probes have bounded concurrency and budget.
- [ ] Fallback failures do not corrupt primary breaker accounting.

### Fallback and correctness

- [ ] Fallback has dedicated contract, timeout, and resource budget.
- [ ] Cache/replicas have freshness limits and source versions.
- [ ] Security and business invariants are not bypassed.
- [ ] Fallback chains are bounded and never loop back to failing dependencies.
- [ ] Unknown write outcomes are looked up/reconciled.
- [ ] Side effects carry stable idempotency keys.
- [ ] Degraded responses are distinguished from normal successes.

### Testing and evidence

- [ ] Transient, permanent, timeout, and slow-call errors tested.
- [ ] Breaker Open/Half-open and dependency flapping tested.
- [ ] Retry budget exhaustion and near-expired deadlines tested.
- [ ] Slow, stale, miss, and stampede fallback cases tested.
- [ ] Multi-layer retries and cancellations tested.
- [ ] Recovery bursts and traffic ramp-up tested.
- [ ] Attempt-level and logical-level metrics stored.
- [ ] Traces show breaker, retry, and fallback paths.
- [ ] SLIs, goodput, invariants, and limitations reported.

Retry, timeout, circuit breaker, and fallback form a reliable recovery mechanism only when they share deadlines, retry budgets, and logical operation semantics. Timeouts bound duration, retries handle transient failures, breakers protect degraded dependencies from sustained calls, and fallbacks preserve safely servable functionality. When every attempt is controlled, fallbacks have their own freshness and capacity limits, ambiguous outcomes are reconciled, and recovery ramps up within bounds, the system shrinks blast radius without hiding failures or corrupting data.
