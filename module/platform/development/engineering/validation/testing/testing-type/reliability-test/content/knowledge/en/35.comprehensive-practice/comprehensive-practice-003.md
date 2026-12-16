# Injecting Network Faults and Verifying Circuit Breaker Opening and Closing

A service commonly calls multiple dependencies over the network: databases, payment gateways, identity services, third-party APIs, or other internal services. When a dependency loses connectivity or responds too slowly, requests can hold workers and connections for prolonged periods. If the system keeps sending every request to a failing dependency, timeouts and retries can degrade both sides. A circuit breaker limits impact by temporarily halting calls to a dependency after detecting a sufficiently severe failure pattern, then allowing only a bounded number of probe requests when it is time to test recovery.

Reliability testing must prove that the circuit breaker reacts properly to network faults, protects resources when a dependency is unresponsive, transitions to a bounded probing state, and closes again when the dependency genuinely recovers. Seeing logs report `OPEN` or `CLOSED` is not enough. State must be corroborated with actual requests, dependency call counts, latency, error rates, fallback behavior, and business outcomes.

## 1. What Problem Does a Circuit Breaker Solve?

Suppose an order service calls a dependency to calculate shipping fees. When the dependency is healthy, each request responds in 80 ms. If the dependency loses network connectivity, requests may wait up to a 5-second timeout. At 500 requests per second, many workers and connections can be held waiting. Clients may also retry, driving call volume higher. Requests unrelated to the initial failure may slow down because the service's resources are occupied.

A circuit breaker monitors the outcomes of dependency calls. When error counts or slow-call rates exceed configured policy, the breaker opens the circuit and blocks new calls for a period of time. The application can fail fast, use a safe fallback, or switch to an alternative business flow. After the wait period, the breaker permits a limited number of probes to check the dependency. If the probes succeed per policy, the breaker closes; if probes continue failing, the breaker reopens.

A circuit breaker does not fix the dependency and does not guarantee every request succeeds. It limits the number of requests continuing into a failing dependency, helping the calling service protect its own workers, connections, and processing capacity.

## 2. The Three Core States

### 2.1. CLOSED — Allowing Normal Calls

In the `CLOSED` state, calls are forwarded to the dependency. The breaker records outcomes over a configured statistical window, such as error count, error rate, or slow-call rate.

Points to verify:

- Valid requests are forwarded to the dependency.
- Success and failure outcomes are recorded accurately.
- Errors that do not reflect dependency health are not miscounted.
- Counters or statistical windows update accurately under concurrent requests.
- The breaker does not open on a single isolated error if policy requires minimum samples or a higher threshold.

### 2.2. OPEN — Blocking New Calls

When failure conditions cross the threshold, the breaker transitions to `OPEN`. New calls are blocked immediately at the breaker layer without opening further connections to the dependency. Depending on design, the application may:

- Return a fast error to the caller.
- Serve cached or most recent data if business rules permit.
- Return an intentionally degraded response.
- Enqueue work into a bounded durable queue.
- Switch to a backup dependency if consistent mechanisms and data exist.

Points to verify:

- Actual calls reaching the dependency drop sharply or to zero during `OPEN`, excluding dedicated probes.
- Blocked calls return quickly without waiting for network timeouts.
- Fallbacks do not fabricate false data or mask a transaction with an unknown outcome.
- `OPEN` does not lose request state required for retries or reconciliation.
- The `OPEN` duration is enforced properly and not abnormally reset by incoming traffic.

### 2.3. HALF-OPEN — Bounded Recovery Probing

After the `OPEN` duration elapses, the breaker transitions to `HALF-OPEN` to test whether the dependency has recovered. Only a limited number of probes are allowed through. If probes meet success criteria, the breaker closes. If probes fail or exceed the slow threshold, the breaker returns to `OPEN`.

Points to verify:

- Concurrent probe count does not exceed the limit.
- Normal traffic does not flood the dependency.
- Probes use an appropriate timeout and can be canceled on deadline expiry.
- A single successful probe does not close the breaker prematurely if policy requires multiple samples.
- Failed probes return the breaker to `OPEN` and set the wait period per policy.
- Upon returning to `CLOSED`, traffic ramps up or is throttled if the system needs to avoid a recovery storm.

### 2.4. State Transition Diagram

    CLOSED
      | errors or slow calls reach threshold
      v
    OPEN
      | wait duration expires
      v
    HALF-OPEN
      | sufficient probes succeed | probe fails
      v                           v
    CLOSED                      OPEN

Some libraries include additional states such as `DISABLED`, `FORCED_OPEN`, or `METRICS_ONLY`. Their meanings and transition rules depend on the library. Tests must document the exact states and behavior of the implementation in use rather than assuming all libraries share identical details.

## 3. Understanding Opening Policy Decisions

Circuit breakers typically evaluate one or more signals:

- Failure count within a window.
- Failure rate over a minimum call count.
- Slow-call count or slow-call rate.
- Timeout duration.
- Exception types or response codes.
- Sliding window or statistical bucket outcomes.

For example, an illustrative policy might open the breaker when there are at least 10 calls in the window and at least 50% fail. If only 2 calls occur and both fail, the minimum sample requirement is not yet met, so the breaker stays closed. This prevents overreacting to a few random errors at low traffic.

Another policy might open when the slow-call rate exceeds 60%, defining a slow call as taking longer than 800 ms. Here, the dependency still returns responses, but slowly enough to risk exhausting workers.

These values are examples only. Actual thresholds must be derived from baseline measurements, request timeouts, dependency capacity, and SLO requirements.

### 3.1. Statistical Windows

Common approaches:

- **Count-based window:** computed over the last N calls.
- **Time-based window:** computed over a recent time interval.
- **Sliding window:** updated across calls or sliding time buckets.
- **Consecutive failures:** opens after N consecutive errors.

Each behaves differently as traffic varies. Count-based windows may take a long time to gather enough samples at low traffic. Time-based windows may contain very few calls when traffic drops. Consecutive failures react quickly to error streaks but may trip too often during intermittent faults.

### 3.2. Classifying Counted Failures

Not every error indicates an unhealthy dependency:

| Outcome | Should Usually Count as Dependency Failure? | Notes |
|---|---|---|
| Connection refused | Yes | Endpoint is not accepting connections |
| Connection reset | Yes | Connection was closed unexpectedly |
| Connect/read timeout | Yes | Dependency or network path did not respond within deadline |
| DNS resolution failure | Usually yes | If DNS is part of the dependency call path |
| HTTP 5xx | Usually yes | Check contract and originating layer |
| HTTP 429 | Policy-dependent | May indicate caller quota or dependency overload |
| HTTP 4xx from invalid request | Usually no | Does not reflect dependency health |
| Caller validation error | No | Request invalid before calling dependency |
| Caller cancellation | Usually no | Client may have left, not a dependency failure |
| Programming bug in caller | No | Should not trip breaker due to internal bug |
| Slow response exceeding threshold | Possibly yes | Requires defining slow-call threshold |

If every exception counts as a failure, a caller bug or bad input data can trip the breaker while the dependency is healthy. Conversely, ignoring timeouts or resets can prevent the breaker from opening when needed.

### 3.3. Minimum Thresholds and Concurrency

When many requests finish nearly simultaneously, multiple threads may observe the failure rate crossing the threshold at once. The implementation must update state safely. Some calls may already have been permitted before `OPEN` takes effect; identify and verify this boundary.

In-flight calls do not have to drop to zero at the exact instant of transitioning to `OPEN`. What must be proven is that once the state applies, new calls are blocked per policy and in-flight calls are handled per defined timeouts and cancellations.

## 4. Distinguishing Network Faults from Application-Layer Errors

A test that merely makes an API return 500 tests error-code handling, but does not necessarily test connection handling, DNS, or network timeouts. Choose faults matching the hypothesis.

| Fault Type | Observed Symptom | What to Verify |
|---|---|---|
| Connection refused | Connection rejected immediately | Breaker counts connection errors and opens at threshold |
| Connection reset | Connection closed unexpectedly | Client handles errors without unbounded retries |
| Packet loss | Requests or responses dropped | Timeouts, retries, and slow calls are recorded |
| Network latency | Responses arrive late | Slow-call thresholds and timeouts trigger |
| Network blackhole | No response at all | Requests terminate at deadline; breaker opens |
| DNS failure | Hostname fails to resolve | DNS errors classified properly; recovery after DNS restores |
| Bandwidth restriction | Slow data transfer | Large and small requests behave appropriately |
| Partial partition | Some instances or zones lose path to dependency | Per-instance or cluster breaker state matches design |
| Dependency process down | Endpoint has no serving process | Breaker opens and dependency outage is detected |

Faults are not interchangeable. Connection refused typically fails fast; blackholes typically wait until timeout. Packet loss can produce erratic outcomes. DNS failures may be masked by DNS caches or open connection pools. Document exactly which fault is injected and which layer is affected.

## 5. Preparing a Safe and Repeatable Fault Injection Environment

### 5.1. Test Topology

A simple topology:

    Load generator
          |
          v
    Service under test
          |
          v
    Circuit breaker
          |
          v
    Fault proxy / network control
          |
          v
    Test dependency

Placing a fault proxy or network control tool between the service and dependency enables injecting delays, resets, packet loss, or connection blocks within the test scope. You can use a test proxy, service mesh fault injection, or a chaos engineering platform configured for test environments.

Never apply broad fault rules across shared networks. Scope must be restricted by namespace, workload, label, endpoint, or test dependency proxy. Before running, clearly define how to disable the fault, auto-expiration time, and who is responsible for restoring the environment.

### 5.2. Pre-Run Conditions

Verify:

- Use a designated test or staging environment.
- The dependency is a test instance or endpoint safe for fault injection.
- Baseline and target SLIs/SLOs exist.
- Timeouts, retry policies, breaker thresholds, and `OPEN` duration are known.
- Observability exists for breaker state, permitted calls, and blocked calls.
- Ability to stop load and remove the fault immediately when stop conditions trigger.
- Test data and request IDs exist for reconciliation.
- Concurrency and test duration limits are in place.

Do not use fault injection to block DNS, routes, or shared network ports without precisely bounding blast radius. A scoping misconfiguration can disrupt services outside the test.

### 5.3. Pre-Fault Baseline

Run normal requests long enough to confirm:

- The breaker is `CLOSED`.
- Success rate and latency are at baseline levels.
- Requests reach the dependency at expected volumes.
- No abnormal timeouts or retries occur.
- Metrics and logs correlate via request ID.
- Health checks and telemetry are operational.

If the baseline already exhibits errors, do not proceed and attribute subsequent changes to fault injection. Record baseline errors and determine whether outcomes can still be isolated.

## 6. Practical Scenario: Injecting Network Faults, Opening the Breaker, and Recovering

This example uses a shipping fee API. The service calls the test dependency through a fault proxy. Illustrative policy:

- Dependency call timeout: 1 second.
- Slow-call threshold: 800 ms.
- Window: last 10 calls.
- Minimum calls: 10.
- Failure threshold: 50%.
- `OPEN` duration: 15 seconds.
- `HALF-OPEN`: maximum 2 concurrent probes.
- Close breaker after 2 consecutive successful probes.

These values are purely to illustrate the procedure; replace them with the actual configuration under test.

### Step 1 — Confirm CLOSED State

Send a steady stream of requests through the service. Record:

- Requests arriving at the service.
- Actual calls reaching the dependency.
- Success rate.
- p50/p95/p99 latency.
- Breaker state.
- In-flight requests and retry counts.

Expected result: breaker is `CLOSED`, valid requests reach the dependency, and no errors exceed thresholds.

### Step 2 — Inject Bounded Network Fault

Enable the fault on the proxy dedicated to the test dependency. Select one specific fault type, such as:

- Reset connections for all new connections.
- Add latency greater than the caller timeout.
- Drop responses to simulate a blackhole.
- Add packet loss at a defined rate.

Use only one fault type in the initial run to establish clear attribution. Record rule activation timestamp, applied scope, and verify requests actually traverse the affected proxy.

### Step 3 — Send Enough Requests to Trigger Threshold

Send sufficient load so the statistical window reaches its minimum sample count. In the example above, at least 10 counted calls are required. Monitor failures and slow calls.

Expected result:

- Failed calls are classified properly.
- Breaker transitions from `CLOSED` to `OPEN` when conditions are met.
- State transition timestamp is recorded.
- New calls to the dependency drop according to `OPEN` behavior.
- Blocked requests return quickly or use the defined fallback.

If the breaker does not open, inspect thresholds, minimum samples, exception mapping, window type, and whether calls actually traverse the faulted path.

### Step 4 — Verify OPEN

During the `OPEN` window, continue sending a bounded stream of requests. Count blocked calls and actual calls reaching the dependency.

Expected result:

- New requests stop opening connections to the dependency, excluding designated probes.
- Response time for blocked requests is shorter than the network timeout.
- Workers and connection pools do not grow unboundedly.
- Fallbacks or errors returned match the contract.
- No internal retries continue calling the dependency past the breaker.

A key metric is the ratio of blocked calls to total incoming requests during `OPEN`. If the service returns fast errors yet still generates high call volume to the dependency, the breaker is not protecting the call path properly or another code branch is bypassing it.

### Step 5 — Remove Fault and Wait Out OPEN Duration

Disable the fault rule in the proxy and confirm the dependency can respond normally. Do not force-close the breaker immediately if the goal is testing self-recovery. Wait until the open duration expires.

Expected result: the breaker transitions to `HALF-OPEN` per policy. If the fault was not truly removed, probes will fail and the breaker must reopen.

### Step 6 — Verify HALF-OPEN

Send a moderate burst of requests. Monitor concurrent probes and calls forwarded to the dependency.

Expected result:

- Only up to the configured maximum number of probes pass through.
- Other normal requests are blocked, queued, or handled per `HALF-OPEN` policy.
- Successful probes are recorded.
- Once enough probes succeed, the breaker transitions to `CLOSED`.
- If a probe fails, the breaker returns to `OPEN` per rules.

Do not apply heavy load during `HALF-OPEN`. If multiple requests slip through due to a race condition, a newly recovering dependency can be overloaded again.

### Step 7 — Verify CLOSED After Recovery

After the breaker closes, ramp load up gradually. Verify:

- Requests resume flowing to the dependency.
- Success rate and latency return to the baseline band.
- Retry rate does not spike abnormally.
- Fault proxy errors no longer occur.
- Queues or backlogs drain at a safe pace.
- No requests or transactions are lost, duplicated, or left in an indeterminate state.

Observe long enough to detect the breaker reopening due to a flaky dependency. Closing immediately after two probes does not prove the dependency is stable over time.

## 7. Evidence for Each State Transition

Do not rely solely on a single log event. Collect multiple independent signals:

| Phase | Breaker State | Dependency Calls | SLIs and Behavior to Observe |
|---|---|---|---|
| Baseline | CLOSED | Present, matching request volume | Normal success rate and latency |
| Fault starts | CLOSED, then OPEN | Errors or slowness increase | Error/slow-call rate crosses threshold |
| OPEN | OPEN | No new calls beyond special probes | Fast-fail or fallback; resources protected |
| Waiting for recovery | OPEN | None or minimal probes | No retry storm |
| Probing | HALF-OPEN | Only bounded probes | Probes have timeouts and recorded outcomes |
| Recovery | CLOSED | Traffic resumes in controlled way | SLIs stabilize and dependency responds |

Useful metrics:

- Circuit breaker state by breaker name and instance.
- Transition counts for `CLOSED → OPEN`, `OPEN → HALF-OPEN`, and `HALF-OPEN → CLOSED`.
- Calls permitted, blocked, and used as probes.
- Failure rate and slow-call rate in the window.
- Actual open duration.
- Probe success/failure counts.
- Dependency latency, timeouts, resets, and DNS failures.
- Caller-side request success rate, p95/p99, and throughput.
- Retry rate, in-flight requests, worker utilization, and connection pool usage.
- Fallback counts and business outcomes of fallbacks.

Attach breaker name, dependency name, instance/region, request ID, and fault experiment ID to logs or traces. For metrics, use bounded-cardinality labels; never place request ID or user ID in metric labels.

## 8. Fault Injection Matrix to Test

Once the basic scenario works, expand by fault type:

| Scenario | Fault | Key Expectation |
|---|---|---|
| Connection refused | Connection refused | Errors counted and breaker opens at threshold |
| Connection reset | Reset after connecting | Caller handles errors without infinite retries |
| Packet loss | Packet loss | Timeouts or slow calls recorded accurately |
| High latency | Delay exceeding slow-call threshold | Breaker can open even without dependency 5xx responses |
| Blackhole | No response | Timeouts complete at deadline; OPEN blocks further calls |
| DNS error | Hostname fails to resolve | DNS errors counted per policy; after recovery, resolver updates |
| Intermittent errors | Subset of requests fail | Thresholds and windows prevent rapid flapping |
| Slow dependency recovery | First probe succeeds, later ones slow or fail | HALF-OPEN does not close prematurely |
| Single instance network fault | Only one instance affected | Per-instance or cluster breaker state matches design |
| Load surge while OPEN | Clients keep sending requests | Dependency calls remain blocked; caller does not exhaust resources |

Do not run all faults at once. Each run should have its own hypothesis, scope, duration, success criteria, and stop conditions. After understanding individual faults, run combined scenarios to verify interactions among retries, load shedding, and circuit breakers.

## 9. Circuit Breakers, Retries, and Fallbacks Must Coordinate Properly

### 9.1. Retries Must Not Bypass the Breaker

If retries sit outside the breaker, each retry may be seen by the breaker as a new call. If retries sit inside the breaker, the breaker may see only the final outcome after multiple attempts. Both orderings carry trade-offs; understanding middleware order and bounding total calls is critical.

A structure to verify:

    Caller
      -> Deadline / timeout
      -> Bounded retry policy
      -> Circuit breaker
      -> Bulkhead / concurrency limit
      -> Network client
      -> Dependency

Actual ordering depends on the library. Tests must confirm a single request does not generate retries beyond budget and that the breaker blocks subsequent calls when `OPEN`.

### 9.2. Fallbacks Must Be Business-Correct

A fallback may use a cache, default value, temporary message, or queue. Not every fallback is safe:

- Cached shipping rates may be acceptable briefly if clearly timestamped and governed by policy.
- Defaulting payment status to success is unsafe.
- Writing to a queue may be appropriate if the queue is durable, bounded, and supports idempotency.
- Returning stale data must indicate staleness if business logic depends on freshness.

Tests must validate fallback results against business invariants, not merely verify a success status code.

### 9.3. Avoiding Retry Storms When the Breaker Closes

When the breaker transitions to `CLOSED`, many clients may retry together. Verify:

- Client retries use backoff and jitter.
- A retry budget or concurrency limit exists.
- `HALF-OPEN` permits only bounded probes.
- Admission control or rate limiting protects the dependency upon reopening.
- Queues drain in a controlled manner.

## 10. Common Testing Mistakes

- **Simulating only HTTP 500:** fails to test timeouts, resets, DNS, or network blackholes.
- **Not verifying the fault hit the right path:** rule is enabled, but requests use another connection or endpoint.
- **Skipping baseline recording:** normal pre-test state is unknown.
- **Insufficient samples for threshold:** concluding the breaker failed to open before reaching minimum calls.
- **Counting every exception as a failure:** caller or validation bugs trip the breaker erroneously.
- **Timeouts too long:** workers are held long enough to exhaust resources before the breaker opens.
- **Traffic reaching the dependency while OPEN:** some code path bypasses the breaker or probes are unbounded.
- **Allowing too many requests in HALF-OPEN:** newly recovering dependency gets overwhelmed.
- **Closing after a single unrepresentative probe:** dependency is still flaky.
- **Not checking per-instance state:** some nodes are `OPEN` while others stay `CLOSED` and sustain heavy load.
- **Removing the fault without verification:** test ends with the environment still blocked.
- **Looking only at state-transition logs:** fails to prove actual call counts and SLIs align.

## 11. Stop Conditions and Test Recovery

Before enabling a fault, define stop conditions:

- Caller-side error rate exceeds safe limit.
- Test environment resources exceed thresholds.
- Fault unintentionally affects an out-of-scope dependency or namespace.
- Health checks or fault-control tools become unreachable.
- Signs of corrupted test data or unintended side effects appear.
- Test duration exceeds the approved limit.

Shutdown procedure:

1. Stop the load generator or reduce load to a safe level.
2. Remove fault rules and confirm the proxy/network path returns to normal.
3. Check DNS, connection pools, and new connections.
4. Wait for the breaker to pass through `HALF-OPEN` and `CLOSED` naturally, or use a documented reset operation for the test environment.
5. Verify normal requests succeed.
6. Check queues, retries, fallbacks, and test data.
7. Record any modified configurations and restore the environment to its initial state.

Do not merely turn off the fault injection tool and assume the network has recovered. Send verification requests from the service under test to the dependency and confirm the outcomes.

## 12. Result Analysis Example

Suppose baseline is 1,000 requests/second, dependency p99 latency is 120 ms, and success rate is 99.95%. When a network blackhole is enabled:

- Timeouts rise rapidly.
- Once the window reaches minimum samples, the breaker transitions to `OPEN`.
- New calls to the dependency drop near zero.
- Callers receive fast-fail or fallback responses quickly.
- Worker utilization stops climbing.

After 15 seconds, the breaker transitions to `HALF-OPEN`. Two probes are permitted; the first succeeds, the second times out. The breaker returns to `OPEN`. After the fault is removed, the next `HALF-OPEN` cycle produces two successful probes and the breaker closes.

Evaluation:

1. **Fault detection:** breaker opened properly after reaching minimum samples and error threshold.
2. **Isolation:** dependency call counts during `OPEN` dropped per policy.
3. **Caller protection:** fast-fail latency was shorter than network timeout and resources did not grow unboundedly.
4. **Probing:** `HALF-OPEN` probe count stayed within limit.
5. **Recovery:** failed probe returned breaker to `OPEN`; sufficient successful probes transitioned breaker to `CLOSED`.
6. **Stability:** after `CLOSED`, success rate and latency returned to the baseline band without a retry storm.

If the breaker moved to `CLOSED` right after the first probe, it may violate a policy requiring two successful probes. If the breaker remains `OPEN` even after dependency recovery, check open duration, probe timeout, exception mapping, DNS cache, and transition conditions. Do not conclude a library bug before verifying the fault was removed and probes actually reached the dependency properly.

## 13. Report Checklist

| Category | Verification Question |
|---|---|
| Scope | Are environment, service, dependency, instances, and fault proxy properly scoped? |
| Baseline | Were breaker CLOSED, SLIs, and latency normal before the fault? |
| Configuration | Are failure threshold, minimum calls, window, slow-call threshold, open duration, and probe limit recorded? |
| Fault | Is there evidence of network fault type, start/end timestamps, and affected scope? |
| Detection | Were errors classified properly and did the breaker open at threshold? |
| OPEN | Were new calls blocked, fast-fail/fallback accurate, and dependency spared overload? |
| HALF-OPEN | Were probes bounded; did failed/successful probes trigger correct transitions? |
| CLOSED | Did traffic return smoothly; did SLIs and latency stabilize? |
| Retries | Were retry budget, backoff, jitter, and idempotency accurate? |
| Data correctness | Did fallbacks, queues, and ambiguous requests preserve invariants? |
| Observability | Can state transitions, requests, probes, dependency calls, and fault experiments be correlated? |
| Cleanup | Was the fault removed, environment recovered, and no test rules left behind? |

## 14. Conclusion Template

**Objective:** [dependency and circuit breaker behavior to verify].

**Environment and configuration:** [service, dependency, instances, thresholds, window, timeouts, open duration, and probe limit].

**Baseline:** [request rate, success rate, p95/p99, dependency latency, and breaker state].

**Fault injection:** [fault type, scope, start/end timestamps, and impact evidence].

**State transitions:** [timestamps of CLOSED → OPEN → HALF-OPEN → CLOSED or back to OPEN; trigger conditions at each step].

**Resource protection:** [blocked call count, residual dependency calls, fast-fail behavior, retries, workers, and connections].

**Recovery:** [probes, dependency outcomes, post-close SLIs, backlog, and stabilization duration].

**Limitations:** [untested fault types, differences from node/region failures, or missing telemetry gaps].

**Conclusion:** [criteria passed/failed and next actions].

The conclusion must explicitly state whether the breaker opened at threshold, blocked calls while `OPEN`, bounded probes while `HALF-OPEN`, and closed only when the dependency met criteria. Observing state transitions alone without corroborating traffic and business outcomes provides incomplete evidence.

## 15. Takeaways

A circuit breaker has three primary states: `CLOSED` allows calls, `OPEN` blocks new calls, and `HALF-OPEN` probes recovery with bounded volume. Network testing must inject the right fault type, verify the fault impacts the call path, monitor failures and slow calls, and correlate every state transition with actual call volumes.

A complete test must prove that the breaker opens at threshold, reduces calls to the dependency, protects resources, avoids retry storms, probes with bounded traffic, and closes when the dependency recovers. Finally, verify that SLIs, data, fallbacks, and the test environment all return to a safe state. Only with evidence across both the state machine and actual behavior can we conclude a circuit breaker properly protects the service during network failures.
