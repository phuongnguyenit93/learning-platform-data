# Avoiding configurations that cause protection mechanisms to prolong outages

Timeouts, retries, circuit breakers, and bulkheads help a service limit impact when a dependency fails. However, if thresholds and durations are misconfigured, the protection mechanisms themselves can prolong outages: circuit breakers stay open too long, retries generate load spikes, bulkheads block even critical flows, or short timeouts cause valid requests to fail repeatedly. The system then stays in a degraded state even after the dependency has recovered.

This lesson belongs to the **Isolation and Circuit Breaking** chapter in the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing through SLIs/SLOs, soak runs, fault injection, failover, and post-incident recovery; learners build scenarios measuring dependency failures, overload, data consistency, and recovery evidence against RTO/RPO. This topic helps design and test protective configurations so the system contains failures, sustains healthy capacity, and restores itself when conditions permit.

After this lesson, learners can:

- Explain how misconfigured timeouts, retries, circuit breakers, and bulkheads prolong outages.
- Choose tripping thresholds, open durations, half-open probe counts, and isolation limits based on load and SLOs.
- Distinguish dependency failures from failures caused by protective policies or deployment configurations.
- Design fault injection tests for brief faults, prolonged faults, overload, and partial recovery.
- Verify configuration propagation, breaker recovery, and business flows returning to SLO.

## 1. Protection mechanisms can become a source of failure

A service typically calls multiple dependencies such as databases, caches, payment gateways, or internal APIs. When a dependency slows down or becomes unavailable, requests can hold workers, connections, and memory longer than normal. Timeouts bound wait times; retries reattempt transient errors; circuit breakers stop calling failing dependencies; bulkheads limit resources per request group.

These mechanisms must work in concert. If configured asymmetrically, they can amplify failures:

- Overly short timeouts cancel valid requests, causing clients to retry even when the dependency could finish.
- Overly long timeouts hold workers and connections, exhausting caller resources.
- Unbounded retries or missing backoff add extra load onto an already overloaded dependency.
- Overly sensitive circuit-breaker thresholds trip the circuit for all traffic on a few isolated errors.
- Overly long open durations keep the service from probing after the dependency has recovered.
- Too many concurrent probes in half-open send a fresh wave of load right while the dependency is still weak.
- Overly tight bulkhead limits fill queues and reject even critical requests.
- Inconsistent configuration across instances leaves part of the cluster rejecting requests while the rest works.

Testing aims not only to prove a breaker opens on failure. It must prove the system opens at the right time, holds resource bounds, avoids amplifying load, probes recovery controllably, and closes the circuit once sufficient evidence confirms dependency stability.

## 2. Circuit breakers and parameters to understand

A circuit breaker typically has three states:

| State | Behavior | State transition |
| --- | --- | --- |
| CLOSED | Requests are allowed to call the dependency; breaker records outcomes | Transitions to OPEN when failure conditions in the measurement window exceed threshold |
| OPEN | Requests are fast-rejected or routed to fallback | Transitions to HALF_OPEN after open duration or per recovery-check mechanism |
| HALF_OPEN | Permits a limited number of probes to test the dependency | Transitions to CLOSED if probes succeed per policy; returns to OPEN if probes fail |

Libraries may name states or rules differently, so understand equivalent behaviors clearly. Common parameters include:

- **Failure threshold:** error count or error rate required to trip the circuit.
- **Slow-call threshold:** latency threshold for classifying a call as slow.
- **Sliding window:** number of requests or time span used to compute failure rate.
- **Minimum calls:** minimum calls before evaluating thresholds; prevents tripping from too small a sample.
- **Open duration:** how long the breaker stays OPEN before permitting probes.
- **Half-open permitted calls:** maximum concurrent probes permitted.
- **Success threshold:** success criteria required to close the circuit.
- **Fallback behavior:** substitute behavior when the breaker is OPEN, if business rules allow.

### Failure thresholds and measurement windows

Thresholds set too low cause the breaker to react to random noise or a few failed requests. Thresholds set too high let the system keep sending requests to a broken dependency, exhausting resources and lengthening recovery.

Window size also affects sensitivity. Too short a window fluctuates under low load; too long a window slows reaction when failures begin or retains old failures after the dependency becomes healthy again. Minimum calls prevents decisions from unrepresentative small samples.

No single threshold fits every service. Choose based on baselines, traffic volume, error distribution, latency, and business fault tolerance. A low-traffic dependency may require different evaluation rules from one handling thousands of requests per second.

### Open duration and half-open

An overly long open duration causes the service to refuse dependency calls long after the incident ends. An overly short open duration can trigger a continuous OPEN–HALF_OPEN–OPEN cycle, flooding probes before the dependency stabilizes.

Half-open must cap concurrent probes. Letting all traffic return at once can create a sudden load spike. Sending a single sparse probe can delay recovery past SLOs. Use small probes, cap concurrency, and ramp traffic gradually on evidence of success.

## 3. Bulkheads and resource limits

Bulkheads partition resources so failures in one dependency or request group do not exhaust the service's full capacity. For instance, a service may dedicate one connection pool to the payment gateway and another to catalog queries. When the gateway hangs, the catalog pool retains capacity to serve requests.

Limits to review:

- Maximum workers or threads per dependency.
- Maximum connections and connection acquisition wait time.
- Queue size and rejection policy when full.
- Concurrent requests per tenant or business type.
- Reserved resources for health checks, coordination, and recovery flows.

An overly broad bulkhead fails to isolate faults: a slow dependency can still consume most resources. An overly narrow bulkhead reduces throughput even when healthy. Unbounded queues turn overload into growing latency and hold memory until the entire service collapses.

Limits should derive from actual throughput, resource hold times, and peak load. Measure in-flight requests, queued requests, pool wait times, and rejection rates. When queues fill, failing early protects the rest of the service better than holding requests that cannot complete before their deadlines.

## 4. Coordinating timeouts, retries, and circuit breakers

These policies must share a single time budget. If a client has a three-second deadline while each layer retries three times with a three-second timeout, a request can keep running far past the business time limit.

Illustrative example of a bounded configuration:

    dependency:
      connect_timeout: 300ms
      request_timeout: 1200ms
      total_deadline: 2500ms
      retry:
        max_attempts: 2
        backoff: exponential
        jitter: true
        retry_budget_percent: 10
      circuit_breaker:
        minimum_calls: 20
        failure_rate_threshold: 50
        window: 30s
        open_duration: 5s
        half_open_max_calls: 2
      bulkhead:
        max_concurrent: 40
        max_queue: 20

This is only an illustrative configuration showing parameter groups, not production defaults. Actual thresholds must be calibrated from service load and SLOs.

Coordination principles:

1. Total deadline must cover permitted step durations without exceeding business deadlines.
2. Each retry must use the remaining deadline rather than resetting the full time budget.
3. Retries apply only to transient errors safe to reattempt; permanent configuration or auth errors require root-cause fixes.
4. Retries require backoff, jitter, attempt limits, and retry budgets to prevent retry storms.
5. Circuit breakers should evaluate dependency failures; do not count caller business errors as dependency failures.
6. Bulkheads must bound concurrency and queues at the right dependency or workload scope.
7. Fallbacks must be bounded with clear semantics; fallbacks must not silently return wrong data or data staler than business rules permit.

### Error-handling order

When a request calls a dependency, determine which layer failed before deciding to retry or update the breaker. For example, validation errors from invalid caller input should not trip the breaker. Connect timeouts or HTTP 5xx from the dependency may count toward the failure policy per contract. If the breaker is OPEN, fast-reject the request without retrying the same dependency inside that call chain.

Stacked retry layers can multiply call counts. If client retries three times, gateway retries twice, and service retries twice, one business intent can produce numerous backend calls. Unify retry ownership, propagate deadlines, and record attempt numbers to measure actual call totals.

## 5. Protective configurations that can prolong outages

Common misconfigurations:

| Misconfiguration | Resulting behavior | Remediation and verification |
| --- | --- | --- |
| Failure threshold too low | A few random errors trip the breaker OPEN | Raise minimum calls or tune threshold to baseline; check false-open rate |
| Failure threshold too high | Keeps sending requests to a broken dependency | Measure failed requests before opening; pick a resource-protecting threshold |
| Sliding window too long | Old failures keep influencing decisions after recovery | Adjust window and verify reaction times when faults start/end |
| Sliding window too short | Breaker oscillates on tiny bursts | Test low load and bursts; avoid deciding from tiny samples |
| Open duration too long | Dependency recovered, yet callers keep getting rejected | Measure time from dependency healthy to first probe and circuit close |
| Open duration too short | Continuous probes overload an unstable dependency | Bound probes and inspect OPEN/HALF_OPEN cycles |
| Half-open concurrency too high | Simultaneous requests flood the dependency | Restrict probes and step up traffic gradually |
| Half-open concurrency too low | Slow recovery even when dependency is healthy | Balance probing pace with dependency capacity |
| Timeout too short | Valid requests cancelled and unnecessarily retried | Compare timeout with latency distribution and deadlines |
| Timeout too long | Workers, connections, and queues stay held long | Align timeouts to dependencies and cap total duration |
| Unbounded retries | Retry storm worsens outages | Enforce retry budget, backoff, jitter, and max attempts |
| Bulkhead too small | Rejects requests even with ample dependency capacity | Measure utilization and queue waits; tune concurrency |
| Unbounded queue | Backlog and memory grow uncontrolled | Set max queue, deadlines, and rejection policies |
| Unbounded fallback | Fallback becomes another overloaded dependency | Measure capacity, freshness, and cap fallback concurrency |
| Inconsistent config | Some instances stay OPEN or run stale thresholds | Track active revisions and convergence time across instances |

### Distinguishing dependency failures from breaker-induced failures

When a breaker is OPEN, clients see fast failures even if the dependency is already healthy. Monitor together:

- Direct dependency health and latency.
- Breaker states per instance and dependency.
- Timestamps when breakers transitioned OPEN, HALF_OPEN, and CLOSED.
- Permitted probe counts and each probe's outcome.
- Active configuration revisions.
- Rate of breaker-rejected requests versus actual dependency error rates.

If the dependency is healthy yet the breaker remains OPEN, check open duration, probes, inconsistent configs, or missing recovery signals. If the dependency is still failing, OPEN is likely correct protective behavior; do not force-close the circuit just to reduce visible error counts.

## 6. Testing recovery and configuration changes

Tests must cover dependency failure, dependency recovery, and configuration rollout phases. Verifying only that the breaker opens is insufficient.

### Testing procedure

1. Capture baseline: request rate, p50/p95/p99 latency, error rate, retry rate, concurrency, queue depth, and breaker state.
2. Record active config revisions on each instance.
3. Inject controlled dependency faults: elevate latency, return transient errors, refuse connections, or sever network paths.
4. Confirm breakers transition to OPEN at defined thresholds and bulkheads maintain resource limits.
5. Confirm retries stay bounded, respect deadlines, and do not exceed retry budgets.
6. Restore the dependency; verify health and latency meet probe preconditions.
7. Observe HALF_OPEN transitions, probe counts, and CLOSED/OPEN decisions.
8. Ramp traffic gradually to confirm the dependency sustains recovery load.
9. Test updating configuration while some instances are OPEN; verify all instances receive the same revision and handle breaker state per policy.
10. Run a soak test long enough to catch breaker oscillation or failures emerging only in subsequent load cycles.
11. Reconcile data and timed-out operations to ensure no lost or duplicated side effects.
12. Save evidence and evaluate against SLI/SLO and RTO/RPO.

### Fault injection matrix

| Scenario | What to verify | Evidence |
| --- | --- | --- |
| Brief error burst below minimum calls | Breaker does not open on too few samples | Call count, failure count, and breaker state |
| Sustained errors past threshold | Breaker opens within expected time | Opening timestamp, error rate, and rejected requests |
| Slow dependency without errors | Slow-call policy works properly | Latency distribution and reason breaker opened |
| Dependency recovers after open duration | Half-open probes sent within limits | Probe count, concurrency, and probe results |
| First probe fails | Breaker returns to OPEN per policy | State transitions and subsequent open duration |
| Stable dependency recovery | Breaker closes and traffic resumes controllably | Convergence time, request success, and latency |
| Retry storm | Retry budget and backoff cap load | Attempt count, retry rate, queue depth |
| Bulkhead full | Other flows retain resources | Pool utilization, queue rejections, and per-workload latency |
| New config reaches only part of cluster | Detect revision drift and prevent premature recovery conclusions | Per-instance revision, alerts, and convergence time |
| Failover while breaker is OPEN | New instances apply right policy and state | Breaker state, revision, endpoint, and request outcomes |
| Fallback overload | Fallback stays bounded and avoids cascading failure | Fallback latency, concurrency, error rate |
| Repeated failure and recovery cycles | Breaker does not oscillate indefinitely | State transition counts, open duration, and SLOs |

Every test must verify that faults were injected as intended. If the dependency did not actually slow down or lose connectivity, results cannot serve as proof that the breaker protected the system.

## 7. Data-driven configuration tuning

Tuning should not rest on guesswork or a single run. Use baselines and scenarios with representative load.

### Choosing timeouts

Measure latency by dependency and request type. Timeouts should be high enough to cover most valid requests under normal conditions, yet short enough for callers to release resources before business deadlines. Examine connect, TLS, read, and pool-wait times separately. Setting timeouts below normal p99 latency can manufacture high self-inflicted error rates.

### Choosing retries

Measure transient error rates and real recovery times. Pick attempt counts so total retry duration fits within deadlines. Use increasing backoff and jitter; set retry budgets as a percentage of traffic or cap total attempts. Do not retry validation, authorization, or persistent errors until root causes are fixed.

### Choosing circuit breakers

Use error and load distributions to select minimum calls, failure thresholds, slow-call thresholds, and sliding windows. Measure how long dependencies take to recover from outages to set open duration. Half-open probes must be small enough not to overload dependencies yet representative enough to validate recovery.

### Choosing bulkheads

Measure resource hold times and dependency throughput. Cap concurrency so a slow dependency cannot consume all workers or connections. Bound queues and track wait times. Separate pools by dependency or workload criticality if architecture permits.

### Testing one parameter group at a time

Adjusting one parameter group per experiment isolates what improved or degraded behavior. Record revisions, before/after values, scope, and convergence time. If changing multiple parameters simultaneously, run a test matrix to identify which combination caused unwanted behavior.

## 8. SLIs/SLOs and recovery criteria

A properly tripped breaker can raise caller error rates briefly via fast rejections while protecting resources and halting cascading failures. Therefore, measure both protection signals and business outcomes.

| SLI | How to measure | Meaning |
| --- | --- | --- |
| Dependency availability | Success rate of probes or check requests | Measures dependency serviceability |
| Breaker open duration | Total duration and count of OPEN states | Detects stuck-open or oscillating breakers |
| False-open rate | Openings when dependency has no corresponding errors | Measures policy oversensitivity |
| Recovery convergence time | From dependency meeting recovery conditions to stable CLOSED breaker | Measures self-healing capability |
| Retry amplification | Dependency calls per logical request | Detects load-amplifying retries |
| Bulkhead saturation | Concurrency, queue depth, reject rate, and wait time | Measures resource isolation |
| Request success and latency | Success rate and p95/p99 per business flow | Measures actual service quality |
| Unknown operation backlog | Operations with indeterminate outcomes after timeouts | Tracks business impact needing reconciliation |

SLOs must state measurement windows, request scopes, denominators, and thresholds. For example, set an objective that critical business flows return to committed success rates and latencies within a deadline after dependency recovery, while preventing breakers from staying open beyond designed recovery times once probes confirm dependency health. Specific thresholds come from baselines and service requirements.

Acceptance criteria should include:

- Breakers open when error conditions genuinely cross thresholds, not on minor out-of-policy bursts.
- When OPEN, requests reject fast without holding resources indefinitely.
- Retries stay bounded with backoff and do not create retry storms.
- Bulkheads protect critical workloads when other dependencies slow down.
- Upon dependency recovery, half-open probes run and breakers close stably.
- Effective configuration stays consistent across all relevant instances.
- Business requests and post-timeout data are verified without out-of-policy duplicate side effects.
- Metrics remain stable across soak tests.

## 9. Failover, rollback, and RTO/RPO evidence

Failover can alter endpoints, latencies, and connection pool states. New instances may boot with default breaker configs or stale caches. Therefore, test protective mechanisms after regional failovers or restarts.

Post-failover verification procedure:

1. Record when the dependency or zone failed and when failover began.
2. Confirm the new endpoint is healthy and capable of serving load.
3. Verify config revisions, timeouts, retries, breakers, and bulkheads on new instances.
4. Confirm connection pools do not retain stale sockets and breakers are not unexpectedly OPEN.
5. Test read requests and side-effecting requests with operation IDs/idempotency keys.
6. Monitor probes, traffic ramp-up, retry rates, and queue depth.
7. Measure time until business flows return to SLO and all ambiguous operations resolve.

Measure RTO until critical business flows operate within acceptable bounds, not merely until breakers close or endpoints turn healthy. Verify RPO by confirming committed data remains intact after failover or restore. If resets or timeouts occur after commit, inspect transaction and operation records to establish outcomes.

Evidence records should contain:

- Timeline covering detection, breaker opening, failover, dependency recovery, half-open, breaker closing, and return to SLO.
- Config revisions and active values per instance.
- Metrics for dependency errors, breaker states, probes, retries, bulkheads, queues, and latencies.
- Trace IDs, request IDs, operation IDs, and transaction IDs of representative requests.
- Reconciliation outcomes for timed-out or reset operations.
- Soak test results and breaker state transitions.
- RTO, RPO, and remaining exceptions.

Do not treat one successful probe as sufficient to close the circuit if the dependency remains unstable. Conversely, do not hold breakers OPEN too long once multiple independent probes confirm recovery and policy allows ramping traffic.

## 10. Common mistakes when operating protection mechanisms

- **Opening on a single failure:** causes false opens under low load. Use minimum calls and fitting windows.
- **Holding OPEN for an overly long duration:** extends outages after dependency recovery. Measure recovery convergence time.
- **Allowing too many half-open probes:** creates a new burst on the dependency. Cap concurrency and step up traffic.
- **Counting caller errors as dependency failures:** validation or business errors mis-trip breakers. Classify errors by source.
- **Multi-layer retries without a shared budget:** backend calls grow exponentially. Assign retry ownership and propagate deadlines.
- **Bulkheads without queue bounds:** queued requests accumulate until memory exhausts. Set max queues and rejection policies.
- **Fallbacks sharing resources with failing dependencies:** fallback also overloads. Isolate and size capacity separately.
- **Inconsistent configuration across instances:** some nodes reject requests despite cluster recovery. Check active revisions.
- **Force-closing breakers to restore traffic:** dependency may still be failing and trigger cascading collapses. Rely on probes and metrics.
- **Not reconciling operations during OPEN:** clients may time out after servers commit. Look up status before retrying.

## 11. Applied exercise

A ticketing service calls a payment gateway. When the gateway slows down, the breaker opens after several errors. After the gateway recovers, the breaker stays OPEN for a long time. Operations discovers the open duration was configured very large, half-open allows only one probe per long cycle, clients retry multiple times, and service queues are full.

Design a test plan and answer:

1. Which metrics should be collected to distinguish whether the gateway is still failing versus the breaker holding OPEN too long?
2. How should open duration and half-open probes be re-tuned for fast recovery without creating bursts?
3. Across which layers must retry budgets, backoff, jitter, and deadlines be verified to prevent request amplification?
4. How should bulkheads bound workers, connections, and queues so other ticketing flows continue working?
5. Once the gateway recovers, how do you verify timed-out requests do not create duplicate payments?
6. What criteria prove the breaker, dependency, and business flows returned to SLO? What evidence validates RTO/RPO?

A solid plan checks both breaker states and actual dependency health, tests multiple load levels, monitors half-open, caps retries, and reconciles transactions. Recovery cannot be concluded from a single probe or a single health check.

## Conclusion

Protection mechanisms are valuable only when their configuration responds accurately to faults and permits controlled recovery. Timeouts must match deadlines; retries need bounds and backoff; circuit breakers need fitting thresholds, windows, open durations, and half-open probes; bulkheads must isolate resources without choking healthy workloads. Testing must inject dependency faults, overload, and failovers, then verify active configs, circuit closing, data states, and SLIs/SLOs. RTO/RPO evidence must reflect business-flow recovery times and the integrity of accepted operations.
