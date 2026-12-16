# Verifying probes and closing the circuit when a dependency recovers

## Objectives

A circuit breaker helps protect a service when a dependency is slow or unavailable. When failures exceed a threshold, the breaker opens the circuit to stop requests from piling onto the dependency; after a waiting period, the mechanism transitions to half-open and allows a limited number of trial calls. If the dependency has recovered stably, the breaker can close again so normal call flow resumes.

Transitioning from open to half-open and then closed is a risky decision. A single successful probe does not necessarily prove the dependency is healthy. The dependency might have just started up, only one replica might be working, connection pools might still hold stale errors, data might not be synchronized yet, or real traffic might still exceed capacity. Closing the circuit too early can send heavy traffic back and crash the dependency again. Closing too late causes the system to keep rejecting requests or using fallbacks even when the dependency is ready.

This lesson belongs to the **Isolation and Circuit Breaking** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It focuses on testing probes, the half-open state, and closing conditions when a dependency recovers. Learners will know how to design probe signals, set success/failure thresholds, control trial traffic, test partial recovery and oscillation, and collect evidence showing the breaker closes only when the dependency truly meets requirements.

## 1. Understanding the circuit breaker lifecycle

A circuit breaker typically has three main states:

- **Closed:** calls are forwarded to the dependency under normal policy. The breaker monitors outcomes and transitions to open when failure conditions reach the threshold.
- **Open:** new calls are blocked, fast-rejected, or routed to fallback by design. The breaker stops generating load on the failing dependency.
- **Half-open:** after the waiting period, the breaker allows a small number of trial calls. The outcomes of these calls determine whether to close or reopen the circuit.

~~~text
                failures exceed threshold
        +--------------------------------+
        |                                v
     CLOSED --------------------------> OPEN
        ^                                |
        |                                | wait duration elapsed
        |                                v
        +---------------------------- HALF-OPEN
             enough probes succeed       |
                                         | probe fails
                                         +-------> OPEN
~~~

The diagram is a common model. State names, error-counting rules, probe counts, and timer reset mechanics can vary across libraries or implementations. When testing, document the exact semantics of the breaker in use rather than assuming all implementations behave identically.

### Why is half-open needed?

If a breaker transitioned directly from open to closed when the timer expired, all traffic could rush back at once while the dependency has only just started recovering. Half-open creates a bounded verification step:

1. Wait to give the dependency time to recover.
2. Allow a limited number of trial requests.
3. Measure outcomes and latency.
4. Restore normal traffic only when evidence is strong enough.
5. Reopen if probes fail or the dependency is not yet stable.

Half-open is a controlled probing mechanism, not a guaranteed healthy state. Probe results must be interpreted alongside dependency health and business goals.

## 2. Distinguishing health probes from half-open probes

The term probe can refer to several kinds of checks. Distinguish their purposes so one signal is not used to draw conclusions beyond its scope.

| Probe type | Purpose | Example | What it does not prove |
|---|---|---|---|
| Liveness | Determine whether the process is alive | Process responds to internal check | Dependency may still be failing |
| Readiness | Determine whether the instance can accept traffic | App initialized and ready to serve | Not all dependencies are necessarily healthy |
| Dependency health check | Check a specific dependency | Lightweight query or API health endpoint | Full business flow may still fail |
| Synthetic transaction | Execute a controlled test journey | Create and read back a test record | Does not automatically represent all load types |
| Half-open probe | Test serviceability after the open state | A limited number of calls permitted by the breaker | One successful probe does not prove long-term stability |

Liveness and readiness typically serve instance orchestration; half-open probes serve breaker decisions. Signal sources can be shared if semantics are clear, but do not assume a health endpoint returning 200 means the dependency is ready for normal load.

### Probes must test the right dependency

If the breaker protects calls to a payment service, probes should verify the capabilities those calls need: connectivity, authentication, the right endpoint, and a structurally valid response. A host ping or TCP connect only proves part of the network path.

If business logic writes data, a read-only probe may miss write-permission errors, transaction log issues, quotas, or replica promotion failures. However, write probes can also cause side effects. Use a safe test endpoint or synthetic transaction with a dedicated identifier, idempotency, and a cleanup process.

## 3. Defining criteria for a probe to be considered successful

Probe success is not merely receiving a response. Criteria must reflect what the dependency needs to guarantee for the caller.

A probe can be considered successful when:

- It connects to the expected endpoint or instance.
- Authentication and access permissions meet requirements.
- The response has a valid status and schema.
- The result satisfies minimum business conditions.
- Latency stays within the assigned budget.
- There are no data errors or invariant violations.
- The signal is freshly fetched, not stale cached data.
- The request traverses a path equivalent to the actual call being protected.

### Classifying probe outcomes

| Outcome | Interpretation | Impact on breaker |
|---|---|---|
| Success | Dependency meets all criteria | Can increment half-open success counter |
| Failure | Connection error, timeout, error response, or wrong result | Reopens breaker according to policy |
| Slow success | Valid result, but exceeds latency budget | May count as failure or degraded depending on SLO |
| Unknown | Probe failed to run or observation data is insufficient | Should not automatically count as success |
| Skipped | Probe bypassed due to limits or safety conditions | Does not increment successful probe count |

Rules for slow success must be defined upfront. If the caller needs a response within 300 ms but the probe takes 5 seconds to return a valid result, the dependency has not recovered per caller requirements. Similarly, a 200 response containing error data is not a success.

### Avoiding cache-backed probes

If a health endpoint returns a previously cached status, the breaker may close based on stale data. Specify clearly:
- Does the probe call the actual dependency or only read internal state?
- Does the result include a timestamp or version?
- How long is the cache TTL?
- Can freshness be checked?
- Can the probe be routed by a load balancer to a healthy replica while other replicas remain broken?

For a multi-node dependency, decide whether the goal is checking a representative endpoint, individual nodes, or overall serviceability. Do not close a global breaker just because one replica responds well if callers can still be routed to broken replicas.

## 4. Designing bounded and safe probes

Probes also generate load. If many instances enter half-open and send probes concurrently, the probing itself can overload a recovering dependency.

Limits to define:

- Maximum number of probes per half-open cycle.
- Maximum probe concurrency.
- Probe frequency and spacing.
- Dedicated timeout and deadline.
- Ratio of probes to real traffic.
- Number of instances or breakers permitted to probe simultaneously.
- Handling for hung or inconclusive probes.
- Conditions for cancelling probes when the breaker reopens or an experiment ends.

### Probe budget

Probe budget is the resource limit allocated for recovery checks. It can be set by request count, concurrency, rate, or load ratio. For example, allow at most 2 concurrent probes per breaker and do not issue additional probes while the first two have not returned results.

Specific values must be based on dependency capacity and how safe the check is. Do not apply one fixed configuration to all dependencies.

### Avoiding thundering herd

If many instances share the same open timer, they can transition to half-open together. This creates a synchronized wave of probes that can turn into a traffic burst.

Mitigate the risk by:
- Adding jitter to the wait duration or probe schedule.
- Limiting how many breakers can be half-open simultaneously.
- Staggering probes across instance groups.
- Using a controlled probing coordinator when architecture permits.
- Ramping traffic gradually after the breaker closes instead of shifting full load instantaneously.

If breakers keep local state per instance, verify differences across instances. One instance may be closed while another remains open. Dashboards and test reports must show state scope and avoid reporting "breaker closed" when only a single node closed.

## 5. Defining circuit-closing thresholds

Closing conditions should be based on both probe quantity and quality, not a single successful outcome.

Common approaches:

- **Consecutive successes:** require N consecutive successful probes.
- **Success ratio:** probe success rate in a window must reach a threshold.
- **Minimum sample count:** require sufficient samples before evaluating the ratio.
- **Latency threshold:** probe latency must stay within budget.
- **Stability window:** good conditions must hold for a sufficient period.
- **Functional validation:** check that business results or data are valid.

### Example threshold

Suppose a breaker requires at least 5 completed probes, of which 4 or 5 succeed with no timeouts and p95 latency below 400 ms. After meeting the criteria, the system can close the circuit and ramp up traffic in steps.

This is only an illustrative example. A dependency writing financial data may require all probes to succeed and reconcile results; a product-recommendation dependency may accept a lower success rate if fallback still satisfies business needs.

### Do not evaluate ratios on too few samples

If only one probe succeeds, the success ratio is 100%, yet the data is insufficient to conclude stability. A predefined minimum sample count or consecutive success count is required.

Also avoid setting the probe count so high that the dependency has recovered while the breaker stays open unnecessarily long. Thresholds must balance evidence reliability with service recovery time.

## 6. Verifying partial recovery and multiple replicas

A dependency can recover unevenly. One node works while another still fails; one region receives traffic while another is not yet synced; the health endpoint replies fine while the write path still fails.

### Partial recovery scenarios

- Only one replica is ready.
- Read path works, but write path fails.
- New connections succeed, while old connection pools still contain stale connections.
- API health endpoint works, while a critical operation times out.
- Database has a new primary, but replica lag still exceeds limits.
- DNS updated at one resolver, while other clients still cache the old endpoint.
- Dependency handles low load, but lacks capacity for normal traffic.

### Choosing breaker scope

A breaker can be scoped by:
- Dependency endpoint.
- Operation or route.
- Tenant or customer group.
- Region/zone.
- Instance or connection pool.
- Request type or class of service.

If one operation fails while another remains healthy, an overly broad breaker can block the entire dependency unnecessarily. If the breaker is too narrow, many calls can keep pushing load into the same failing dependency. Document the breaker key and state scope explicitly.

### Testing individual nodes or the actual path?

If callers go through a load balancer, probing through the same load balancer might only verify that at least one backend is healthy. That may suffice if the load balancer accurately ejects unhealthy backends. However, if routing can still send real requests to broken backends, test distribution and failover behavior.

Tests should verify:
- Individual backend health states are accurate.
- Load balancer routes only to eligible backends.
- Probes and real requests follow the same policy, or differences are explained.
- The breaker closes at the proper scope without masking remaining local failures.

## 7. Testing a dependency that has recovered but remains slow or overloaded

A dependency may respond again without having enough capacity. If the breaker closes immediately after a few lightweight probes, real traffic can make latency and errors spike again.

### Signals to monitor

- Success/error ratio.
- p95/p99 latency.
- Timeouts and connection resets.
- CPU, memory, threads, and connection pools.
- Queue depth and oldest message age.
- Database lock waits, replication lag, or broker lag.
- Rate limits and throttling from the provider.
- Transaction completion rate versus intake rate.

Probes should carry light, bounded load, yet closing criteria must consider expected traffic capacity. Gradual ramp-up can be used: close the circuit for a small fraction of traffic, monitor SLIs, and increase progressively.

### Phased recovery

A strategy may include:

1. Lightweight probes confirm the dependency responds.
2. Functional probes confirm critical operations.
3. Permit a small amount of real or canary traffic.
4. Monitor latency, error ratio, and saturation.
5. Increase traffic in defined steps.
6. Close fully or reopen if SLIs degrade.

Not every system supports percentage-based traffic opening. If the breaker supports only closed/open, place limits at the load balancer, concurrency limiter, or another admission control layer.

## 8. Testing the circuit breaker when the dependency oscillates

A dependency can fluctuate continuously: probes succeed then time out, latency crosses the threshold then drops, or one replica alternates returning errors. This situation easily creates flapping.

### Oscillation scenarios

- Alternating success/failure.
- Some probes fast, some probes very slow.
- Dependency recovers for a few seconds and then loses connectivity again.
- DNS flipping back and forth between old and new endpoints.
- One replica failing while another replica is healthy.
- Rate limits clearing and then re-triggering as traffic rises.

### Expected behavior

- The breaker does not close solely because of one good probe in an unstable sequence.
- Failure thresholds and success thresholds are applied properly.
- Open duration or backoff does not reset incorrectly.
- Probes do not create synchronized bursts.
- Alerts reflect breaker state and user impact.
- Once the dependency stabilizes, the breaker recovers without out-of-design manual intervention.

Hysteresis can be used: different opening and closing thresholds. For example, require failure rate above threshold A to open, but require consecutive successful probes or a higher success ratio threshold B to close. The purpose is to dampen oscillation; thresholds must be grounded in measured behavior.

## 9. Testing timeouts, retries, and ambiguous probe outcomes

A probe can time out after the dependency has partially executed an operation. If the probe has side effects, unsafe retries can create duplicate records or side effects.

### Safety principles

- Prefer test endpoints without side effects.
- If writes are required, use synthetic data with dedicated IDs and idempotency keys.
- Set a total deadline and clear timeout per step.
- Do not retry unboundedly while the breaker is half-open.
- Cancel or discard old probe results when state has already changed.
- Distinguish timeouts, connection failures, application errors, and invalid responses.
- Reconcile outcomes if it is unknown whether the operation committed.

### Late arriving results

A probe launched in half-open may return after the breaker has already reopened or moved to another generation/state. If stale results are applied improperly, the breaker may falsely close.

Verify:
- Each probe carries a correlation ID and state generation/version.
- Results update only the specific half-open cycle that created them.
- Cancelled or stale probes are not counted toward the success threshold.
- Duplicate results do not increment success counters multiple times.
- Timers and callbacks do not mutate state after the experiment has ended.

## 10. Distinguishing health probes from business probes

A lightweight health probe can check process liveness, connectivity, or a dependency endpoint. A business probe verifies an operation closer to caller needs. Each type carries different costs and risks.

| Criterion | Health probe | Business probe |
|---|---|---|
| Cost | Low | Potentially higher |
| Side effects | Usually none | May involve data writes |
| Scope | A component or dependency | A journey or operation |
| Representativeness | Limited | Closer to business logic |
| Frequency | Can be frequent | Should be bounded and safely designed |
| Risk | False healthy if too shallow | Generates load or test data if uncontrolled |

Both layers can be combined: health probes for fast detection, business probes to verify ability to execute critical operations before closing the circuit. Do not turn every half-open cycle into an expensive business transaction if the dependency has just recovered and lacks capacity.

## 11. Designing a probe and closing test matrix

Each test case needs a hypothesis, initial state, fault injection method, probe signal, open/close criteria, and evidence.

| Case | Dependency condition | Expected outcome |
|---|---|---|
| Dependency still down | Probe times out or connection refused | Breaker stays open or reopens |
| Dependency replies to health but operation fails | Health probe succeeds, business operation fails | Does not close if operation is mandatory |
| Stable recovery | Sufficient probes succeed and latency passes | Half-open transitions to closed |
| Partial recovery | Only one replica or read path healthy | Closes only verified scope; failing parts remain protected |
| Slow recovery | Probes succeed but exceed latency budget | Not counted as healthy if criteria violated |
| Oscillation | Interleaved success/failure | No flapping; thresholds applied properly |
| Probe timeout | No result before deadline | Not counted as success; breaker follows failure policy |
| Late probe result | Probe returns after state changed | Stale result ignored |
| Probe storm | Multiple instances enter half-open together | Probe concurrency and rate are bounded |
| Stale connection pool | Endpoint healthy again, but pool holds old connections | Cleanup/reconnect before fully closing |
| Dependency overloaded | Lightweight probe succeeds, load increase causes errors | Controlled ramp-up; reopens if SLIs degrade |
| Missing telemetry | Probes or metrics stop updating | Do not assume healthy; report observability failure |

### Sample scenario

**ID:** CB-RECOVERY-01

**Objective:** verify the breaker closes only when the payment dependency recovers stably enough.

**Preconditions:**
- Breaker is closed and baseline is captured.
- Test dependency can be slowed down or configured to refuse connections.
- Probes have timeouts, correlation IDs, and concurrency limits.
- Breaker alerts and metrics are collected.

**Execution:**
1. Inject faults so the dependency exceeds the failure threshold.
2. Verify the breaker transitions to open and callers fail fast or use fallback.
3. Keep the dependency failing across at least one open cycle.
4. Restore the endpoint while keeping the business operation in a failing state.
5. Verify probes do not close the breaker merely because the health endpoint succeeds.
6. Restore the operation and permit half-open probes.
7. Return a sequence of successful outcomes meeting the threshold.
8. Verify the breaker transitions to closed and traffic increases according to policy.
9. Inject a latency/error spike during ramp-up to verify whether the breaker reopens properly.
10. Clear faults, reconcile test transactions, and verify the final state.

**Pass criteria:**
- Breaker does not close while the dependency fails to serve the protected operation.
- Probes are bounded and do not generate load exceeding budget.
- Stale or timed-out outcomes are not counted as success.
- Half-open/closed/open transitions match thresholds.
- Caller SLIs and latency meet criteria during ramp-up.
- No duplicate side effects or unresolved transactions remain.
- Evidence is sufficient to reconstruct the timeline.

## 12. Metrics to monitor during recovery

Monitor the breaker, probes, dependency, and caller together.

### Breaker metrics

- Count of breakers by closed/open/half-open state.
- Number of state transitions.
- Time spent in each state.
- Failure count and success count.
- Number of short-circuited requests.
- Number of fallback requests.
- Probes permitted, succeeded, failed, timed out, or skipped.
- Time from open to half-open and from half-open to closed.
- Reopen count shortly after closing.

### Probe metrics

- Probe latency p50/p95/p99.
- Probe success ratio.
- Probe timeouts and error reasons.
- Number of in-flight probes.
- Probe rate per instance and dependency.
- Stale or cancelled outcomes.
- Rate of health probe successes where business validation fails.

### Dependency and caller metrics

- Dependency success/error ratio and latency.
- Connection pool active/idle/pending.
- Retry rate and circuit breaker fallback rate.
- Caller request success ratio, p95/p99, and timeouts.
- Queue age/backlog if the dependency serves background processing.
- Data consistency and transaction reconciliation.
- CPU, memory, threads, saturation, and rate limits.

Do not use the breaker-closed metric as the sole proof that the service is healthy. The breaker can be closed while the dependency remains slow or callers still fail for other reasons. Correlate with caller-level SLIs.

## 13. Measuring recovery time and connecting to SLI/SLO, RTO/RPO

The moment the dependency answers the first probe is not necessarily when the service has recovered. Separate the milestones:

- T0: dependency starts failing.
- T1: breaker transitions to open.
- T2: dependency begins showing signs of recovery.
- T3: first probe succeeds.
- T4: half-open success criteria are satisfied.
- T5: breaker transitions to closed.
- T6: normal traffic is restored.
- T7: caller SLI returns to target.
- T8: backlog and data reconciliation finish.

Can be measured:
- Failure detection time: T1 - T0.
- Time to first successful probe: T3 - T2.
- Breaker close time: T5 - T0.
- Caller recovery time: T7 - T0.
- Backlog completion time: T8 - T0.

Milestones must be defined consistently. Do not report recovery time using T3 if business objectives require callers to complete requests successfully.

### Relation to SLI/SLO

SLIs can include success ratio, latency, task completion, and journey success. Breaker closure is only a control event; the ultimate goal is callers meeting SLOs.

If the breaker closes yet p99 latency exceeds threshold or error ratio rises again, recovery has not passed. Reopening, throttling traffic, or continuing fallback may be necessary.

### Relation to RTO/RPO

RTO measures the time to restore a defined function; RPO measures the maximum acceptable data loss. A circuit breaker helps limit fault propagation and support RTO, but does not by itself guarantee data recovery.

For dependencies that write data, reconcile confirmed transactions during open and half-open intervals. Successful probes do not prove earlier transactions were processed or not duplicated. RPO must be verified using data and commit milestones, not solely breaker state.

## 14. Testing alerts and operations during breaker recovery

Operators need to know whether a breaker is open, half-open, or closed, which dependency is affected, and which callers are degraded.

Alerts should distinguish:
- Prolonged open breaker.
- Repeated half-open failures.
- Breaker recently closed while caller SLIs remain degraded.
- Probe timeouts or no-data.
- Probe rate exceeding limits.
- Different states across instances.
- Dependency healthy while connection pools or queues have not recovered.

Notifications should include service/dependency, scope, breaker state, duration in current state, recent probe successes/failures, caller SLI, and runbook.

Do not page Critical merely because a breaker opens briefly if fallback satisfies SLOs. Severity should reflect actual impact and degradation duration.

### Verification runbook

When receiving a recovery alert:
1. Identify the breaker instance and dependency scope.
2. Inspect state transitions and probe history.
3. Check the health endpoint together with the business operation.
4. Check dependency latency, error ratio, and saturation.
5. Check connection pools, retries, and queues.
6. Verify caller SLIs and fallback behavior.
7. If needed, keep traffic limited or reopen per policy.
8. Reconcile data before closing the incident.

## 15. Common mistakes

**Closing the circuit after a single successful probe.** One sample is insufficient to represent stable recovery. Use minimum samples, success thresholds, and latency budgets.

**Using liveness as dependency health.** A live process does not prove the dependency works. Probe the exact capability requiring protection.

**Probes checking only TCP.** Network connectivity does not prove authentication, queries, or business operations succeed.

**Probes generating excessive load.** Many instances entering half-open together can trigger a probe storm. Limit concurrency, rate, and use jitter.

**Failing to test partial recovery.** One healthy replica can mask failures on other replicas. Clarify breaker scope and routing.

**Ignoring latency.** A valid response that is too slow can still violate caller deadlines. Evaluate latency alongside success.

**Applying stale probe results.** Late-returning probes can falsely close the circuit. Attach correlation IDs and state generations.

**Closing the circuit and opening full traffic immediately.** The dependency may still lack capacity. Use gradual ramp-up or admission control if supported by architecture.

**Failing to inspect pools and queues after recovery.** Healthy endpoints with stale connections or large backlogs can still cause caller errors. Verify dependent layers.

**Treating closed breaker as SLO met.** Breaker state does not replace caller SLIs. Measure business outcomes.

**Omitting data reconciliation.** Short-circuited or timed-out requests may have unknown outcomes. Check idempotency and transaction state.

## 16. Probe and circuit-closing verification checklist

- [ ] Identified the dependency, operation, and breaker scope.
- [ ] Distinguished liveness, readiness, dependency health, synthetic transaction, and half-open probe.
- [ ] Probes test the exact capability requiring protection.
- [ ] Response schema, status, freshness, and latency are verified.
- [ ] Outcomes for success, failure, slow, unknown, and skipped are defined.
- [ ] Timeouts, deadlines, concurrency limits, and probe budget are configured.
- [ ] Measures exist to prevent probe storms and half-open synchronization.
- [ ] Closing criteria include minimum samples and a success threshold.
- [ ] Partial recovery and multiple replicas are tested.
- [ ] Slow, overloaded, oscillating, and timed-out dependencies are tested.
- [ ] Stale or late probes do not mutate state erroneously.
- [ ] Post-closing traffic ramps up under a safe policy.
- [ ] Breaker can reopen if SLIs degrade.
- [ ] Caller SLIs, dependency metrics, queues, and data are reconciled.
- [ ] RTO/RPO are measured by function and data, not solely by breaker state.
- [ ] Alerts, routing, runbooks, and timelines have sufficient evidence.
- [ ] Fault cleanup and transaction reconciliation complete after the experiment.

Verifying probes and circuit closing when a dependency recovers ensures the system restores traffic only with sufficient evidence of serviceability. When probes test the right capability, are bounded, check both latency and correctness, and cover half-open, partial recovery, and ramp-up, the circuit breaker can protect callers during recovery without closing prematurely or staying open too long.
