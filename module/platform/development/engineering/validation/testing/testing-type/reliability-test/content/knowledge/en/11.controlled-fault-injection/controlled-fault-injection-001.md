# Fault Injection and Its Relationship to Experimental Hypotheses

Fault injection is the practice of actively introducing a controlled fault to observe how a system reacts. However, merely slowing down a dependency, stopping a process, or severing a connection is not enough to form a valid reliability experiment. Before injecting a fault, the team needs to state clearly **what is expected to happen, why the protection mechanism should work, which signals to measure, and what evidence can refute that expectation**.

An experimental hypothesis connects fault injection to the testing objective. It turns a generic question such as "is the system fault-tolerant?" into a verifiable prediction under specific conditions. Within the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, this approach supports testing dependency failures, overload, SLI/SLO adherence, long-running soak tests, failover, data consistency, and recovery within RTO/RPO targets.

## 1. Fault injection as the manipulated variable in an experiment

Fault injection is a technique for introducing a predefined abnormal condition into a system—such as increasing latency, dropping network packets, refusing connections, stopping an instance, or limiting resources. The purpose is to trigger a failure mode in order to test detection, isolation, fallback, failover, and recovery mechanisms.

An experiment needs to distinguish four components:

- **Injected fault (intervention):** the condition the team actively changes, such as adding 800 ms of latency to the inventory service or stopping a worker.
- **Response mechanism:** the timeout, retry budget, circuit breaker, bulkhead, queue, replica, failover, or recovery procedure the system is expected to use.
- **Observed outcome:** error rate, p95/p99, throughput, queue depth, blast radius, data state, detection latency, and recovery time.
- **Decision criteria:** SLI/SLO thresholds, data invariants, RTO/RPO, and evidence conditions agreed upon before running.

A fault is the root cause or triggering condition; a failure is the system violating its service contract. For example, packet loss on a network path is the injected fault. Request timeouts are an observable symptom. If the checkout journey fails to complete correctly within the committed threshold, that is a service-level failure. A successfully injected fault does not mean the system has failed; the experiment may demonstrate that the protection mechanism prevented the fault from propagating into a failure.

## 2. Writing a falsifiable hypothesis

A good hypothesis states the conditions, scope, expected response, and measured outcomes. You can use the following structure:

**When** fault type X is injected into component Y at intensity Z for duration T, under workload W, **then** protection mechanism M must produce behavior O; SLIs must remain within limit A and data must preserve invariant I; after the fault ends, the service must recover within target R.

Example:

> When the inventory service experiences an additional 800 ms of latency for 5 minutes at 200 checkout requests per second, checkout's timeout and retry budget must cap wait time; the rate of correctly completed checkouts must stay above the approved SLO; requests independent of inventory must not exceed their latency threshold; no duplicate reservations or payments may be created; after the fault is removed, p99 and queue depth must return within thresholds inside the recovery target.

This hypothesis can be falsified if checkout exceeds its threshold, retries exhaust workers, independent requests are affected, or data is duplicated. It can also be supported if the fault was genuinely injected, the response mechanism was observed, and all acceptance conditions are met.

Avoid writing vague hypotheses such as "the system must remain stable," "not be heavily impacted," or "recover quickly." Translate them into specific metrics, scopes, measurement windows, and thresholds. Threshold values must be agreed upon by the service owner and stakeholders; never take an illustrative number as a default for every system.

## 3. Identifying independent, dependent, and controlled variables

Classifying variables helps clarify what caused the observed results to change.

| Component | Meaning | Examples |
|---|---|---|
| Independent variable | The condition the team actively varies | Fault type, added latency, packet loss rate, number of stopped nodes, duration |
| Dependent variable | The outcome measured to evaluate the hypothesis | Error rate, p99, throughput, queue depth, data mismatch, RTO |
| Controlled variable | Conditions that must be kept stable for comparison | Workload mix, arrival rate, data, version, configuration, baseline duration |
| Confounding variable | Unexpected factors that can skew the results | Saturated load generator, unexpected batch job, noisy neighbor, lost telemetry |

For example, if you want to know whether dependency latency degrades checkout, keep the workload and client configuration fixed and only vary the dependency's latency between the control run and the treatment run. If you simultaneously increase load, change the retry policy, and upgrade the database version, it becomes difficult to determine which factor produced the outcome.

In initial runs, vary a single primary variable to establish causality. Once individual factors are understood, you can design experiments combining multiple faults to test interactions, such as a slow dependency occurring simultaneously with a lost node.

## 4. From hypothesis to a controlled experiment design

A useful comparison requires a control condition and a fault (treatment) condition, or a sufficiently stable measured baseline. Both conditions need to be identical in all factors other than the experimental variable.

```mermaid
flowchart TD
    A[Select journey and risk] --> B[Write falsifiable hypothesis]
    B --> C[Lock independent, measured, and controlled variables]
    C --> D[Measure baseline / control]
    D --> E[Inject fault according to plan]
    E --> F[Verify fault was activated]
    F --> G[Measure response and impact]
    G --> H[Remove fault and measure recovery]
    H --> I[Reconcile data and evaluate criteria]
    I --> J[PASS / FAIL / INCONCLUSIVE]
```

Two separate runs can be used:

- **Control run:** same workload, environment, and duration without fault injection. This run provides the baseline and helps detect natural variance.
- **Fault run:** keep all other conditions identical to the control run, adding only the defined fault. Compare differences in SLIs, resources, and data.

In some tests, baseline and fault are executed sequentially in the same session to keep the workload continuous. In that case, mark phase transition timestamps, confirm load remains constant, and examine underlying trends. If the system varies by hour or due to batch jobs, repeat control/treatment in comparable windows or use multiple runs to reduce time-of-day effects.

Not every experiment requires a separate control run. However, the team must know where the baseline comes from, which conditions are held constant, and how to distinguish fault impact from background noise.

## 5. Choosing a fault that matches the mechanism under test

The fault must represent the failure mode in the hypothesis. Select the fault type by component and risk:

| Fault type | Controlled injection method | Testable hypothesis |
|---|---|---|
| Dependency latency | Add delay to a service's responses | Timeout/deadline prevents requests from holding workers too long; independent journeys remain within SLO |
| Connection failure | Reset or refuse connections at the test dependency | Client handles connection errors, bounds retries, and creates no duplicate operations |
| Packet loss/jitter | Simulate packet drops or latency variance on a test network path | Application tolerates network degradation within defined bounds |
| Dependency unavailable | Block access or make the target service unavailable | Circuit breaker/fallback limits blast radius |
| Process/node failure | Stop a selected instance or node | Health checks, routing, and failover shift traffic properly |
| Resource pressure | Constrain CPU, memory, I/O, or connections | Backpressure/load shedding protects shared resources |
| Replica lag | Introduce replication delay in the test data environment | Read path respects freshness and read-after-write policies |
| Consumer interruption | Pause a consumer or disconnect from the broker | Messages are safely reprocessed without losing or duplicating business effects |
| Clock skew | Induce clock drift in an isolated environment | System handles timestamps, tokens, or leases within designed bounds |

Fault injection needs a clear point of impact. "Slow down the network" is not enough; specify the network path, traffic direction, latency, jitter, packet loss, timing, and scope. "Stop the database" requires specifying the node, primary/replica role, stop method, and recovery conditions.

## 6. Verifying that the fault was injected properly

One of the most common experimental design mistakes is concluding that a system is fault-tolerant when the fault injector did not actually affect the intended target. Therefore, a **manipulation check** is required—evidence confirming the independent variable changed as planned.

Examples of evidence:

- The fault injector records `fault_id`, target, start/end time, intensity, and execution outcome.
- Metrics on the dependency or network side show latency/packet loss actually changed.
- Traces show spans to the dependency lengthened or ended with the expected error.
- The target node/instance exhibits a stop event or health state transition.
- Resource metrics show CPU/memory/connection limits were applied.

If the injector reports success but telemetry shows no fault impact, the result cannot be treated as a PASS for the hypothesis. If it cannot be determined whether the fault occurred, the run may be INCONCLUSIVE. If the fault occurred and violated a mandatory criterion, the result is FAIL.

Do not rely solely on fault injector logs to prove impact. Whenever possible, verify from the target system side or via an independent signal.

## 7. Measuring system response against the hypothesis

Each hypothesis needs a corresponding set of measurements. Do not collect vast amounts of metrics without knowing which questions they answer.

| Question in the hypothesis | Metrics or evidence |
|---|---|
| Can users complete the operation? | Correct transaction success rate, error rate, synthetic journey |
| How slow does the experience get? | End-to-end p95/p99, timeouts, scheduled-to-completion latency |
| Does the fault spread to other services? | Error rate by service/tenant/region, dependency traces, pools, and queues |
| Do protection mechanisms activate? | Retry count, deadlines, breaker state, load shedding, fallback events |
| Does the system have sufficient capacity? | Offered load, achieved throughput, CPU, memory, connections, queue depth |
| Does data remain accurate? | Transaction IDs, idempotency keys, sequences, reconciliation, and invariants |
| How long does recovery take? | Failure start, detection, mitigation, service restore, queue drain, and data recovery |
| Is RPO met? | Comparison of acknowledged writes against the consistent data point after recovery |

SLIs must be defined upfront: denominator, valid requests, measurement window, percentiles, timeout calculation, and grouping scope. For instance, HTTP 200 is not enough to prove checkout succeeded if orders and payments do not match.

## 8. Defining PASS, FAIL, and INCONCLUSIVE criteria

Results must reflect both valid fault injection and the system's response.

- **PASS:** the fault is confirmed to have taken effect properly; the test is valid; all mandatory SLIs/SLOs and invariants pass; protection mechanisms behave as hypothesized; the service and data recover within targets.
- **FAIL:** the fault was validly injected and there is evidence a mandatory criterion was violated—for example, p99 exceeded the threshold, blast radius was too large, acknowledged writes were lost, transactions were duplicated, or RTO/RPO was missed.
- **INCONCLUSIVE:** the fault did not activate properly, the load generator failed to reach target load, required telemetry was missing, or the environment drifted to the point where no conclusion can be drawn; no other mandatory violation was verified.

Never mark "no errors observed" as PASS without proving the fault occurred and detectors were working. If a data invariant is violated with independent evidence, the result is FAIL even if some other metrics were not collected.

## 9. Scope limits and safety safeguards

Fault injection can affect services and data. Before running, clearly define the environment, tenant, node, dependency, duration, magnitude, and stop conditions.

Principles to apply:

- Prefer an isolated test environment with representative topology and data.
- Use test data that can be reconciled and restored; never perform destructive operations on real data to test a hypothesis without an explicitly approved dedicated procedure.
- Limit blast radius by selected instance, partition, tenant, or zone.
- Have a kill switch and identify the person/process authorized to stop the fault.
- Monitor out-of-scope impact, shared systems, and the observability pipeline itself.
- Abort fault injection when safety thresholds are exceeded, data loss is risked, or out-of-scope users are affected.
- After the test, remove the fault, restore configurations, and reconcile data before closing.

If testing in production, there must be an appropriate scope and operational approval, a fast stop mechanism, traffic limits, and incident communication channels. Do not expand a fault just to produce a clearer result once a stop condition has been hit.

## 10. Avoiding confounding variables and false causal conclusions

Observed changes are not necessarily caused by the injected fault. Common confounding variables include:

- The load generator is CPU- or network-bound, delivering less load than targeted.
- Batch jobs, backups, or autoscaling run concurrently.
- Application versions or configurations differ between control and fault runs.
- Cache warm/cold state, test data, or tenant distribution differs.
- Client or user retries generate unexpected additional load.
- Collectors drop metrics or trace sampling rates change between runs.
- The fault injector simultaneously affects multiple components even though the hypothesis targets a single dependency.

To reduce noise, keep workload, version, configuration, data, and measurement windows constant; record background events; monitor load generator health; use identical sampling rules; and repeat experiments when needed. If a variable cannot be controlled, document it explicitly and qualify the conclusion.

When comparing multiple fault levels, step up intensity gradually. For example, test 100 ms, 300 ms, and then 800 ms latency in separate runs to locate the point where SLIs begin violating thresholds. Do not change latency, packet loss, and CPU quota simultaneously without a hypothesis regarding their interaction.

## 11. Timing design: baseline, injection, hold, and recovery

A scenario needs to distinguish these phases:

1. **Baseline:** workload runs without fault to confirm background state and initial SLIs.
2. **Injection:** fault is activated; verified via manipulation check.
3. **Hold:** fault is sustained long enough for protection mechanisms and cumulative effects to manifest.
4. **Recovery:** fault is removed or component restored; continue workload if the hypothesis tests recovery under load.
5. **Verification:** wait for SLIs to stabilize, queues to drain, replicas to catch up, and data to be reconciled.

Duration must fit the failure mode. Too short a fault may fail to trip a circuit breaker; too long a fault may exceed safety bounds. For periodic errors or resource leaks, allow enough time to observe trends. Record synchronized timestamps for each milestone and link them with `test_run_id`, `scenario_id`, and `fault_id`.

Do not confuse the moment the injector turns off with the moment the system recovers. `fault_ended` only confirms the injected condition stopped. `recovery_verified` should only be recorded once SLIs/SLOs, queues, data, and stability conditions meet criteria.

## 12. Practical example: testing timeouts and retries when inventory is slow

Suppose checkout calls inventory to reserve stock. The team suspects checkout's timeout is too long and retries lack an overall budget, causing workers to be held too long when inventory degrades. The hypothesis to test is: when inventory is slow, checkout caps total wait time, bounds retries, and protects journeys independent of inventory.

**Experiment design:**

1. Use a test environment with representative checkout, inventory, and database instances; create isolated order/reservation test data.
2. Run a steady checkout workload to measure baseline: correct completion rate, p95/p99, worker pool, connection pool, and queues.
3. Inject controlled latency into inventory with a distinct `fault_id`; keep workload mix and arrival rate identical to baseline.
4. Verify actual latency in traces and dependency metrics; do not rely solely on injector status.
5. Observe timeouts, retry attempts, deadlines, circuit breakers, worker utilization, and impact on independent requests.
6. Remove the fault while continuing the workload; measure time for SLIs to return within threshold, queues to drain, and new requests to be processed.
7. Reconcile reservations, orders, and payments by idempotency key; verify no duplicate records or transactions were created.

**Possible outcomes:**

- PASS if the fault is verified, retries stay within budget, journeys and data meet criteria, and the system recovers on target.
- FAIL if retries exhaust workers, p99 breaches SLO, independent requests are affected, or data is duplicated/lost.
- INCONCLUSIVE if the injector fails to inject latency as planned, the load generator misses the arrival rate, or telemetry is insufficient to determine impact.

This experiment verifies a specific relationship between fault latency, retry policy, and checkout behavior. It does not by itself prove every kind of inventory failure or every failover topology is safe.

## 13. Hypothesis and fault injection description template

The template below helps store the hypothesis, experimental variables, criteria, and evidence in a single structure. Placeholders must be replaced with thresholds approved by the service owner.

```yaml
reliability_experiment:
  experiment_id: checkout-inventory-latency-01
  hypothesis:
    when: inventory_dependency_latency_increases
    under_workload: approved_checkout_workload
    expected_behavior:
      - retry_stays_within_budget
      - checkout_deadline_is_respected
      - unrelated_journeys_remain_within_slo
      - no_duplicate_reservation_or_payment
  variables:
    independent:
      fault_type: injected_latency
      target: inventory-service
      magnitude: approved_latency
      duration: approved_duration
    dependent:
      - checkout_success_rate
      - checkout_p99
      - retry_attempt_count
      - worker_pool_utilization
      - queue_depth
      - reservation_payment_consistency
    controlled:
      - workload_arrival_rate
      - workload_mix
      - application_version
      - configuration_revision
      - test_data_profile
  phases:
    - baseline
    - injection
    - hold
    - recovery
    - verification
  acceptance:
    service_level: approved_slo
    data_invariants: required
    rto: approved_target
    rpo: approved_target
  safety:
    max_blast_radius: approved_scope
    stop_conditions:
      - out_of_scope_impact
      - data_integrity_violation
      - safety_threshold_exceeded
  evidence:
    - injector_event_log
    - dependency_metric_and_trace
    - service_metrics
    - structured_logs
    - post_recovery_reconciliation
```

## 14. Common mistakes

- **Injecting faults without a hypothesis.** The team may create an outage without knowing which behavior needs to be proven.
- **Hypotheses without thresholds.** "Must remain stable" cannot translate into consistent PASS/FAIL verdicts.
- **Failing to verify the fault actually occurred.** Seeing no errors may be due to the injector targeting the wrong component or not activating.
- **Changing multiple variables at once.** Makes it impossible to pinpoint which factor caused the outcome to change.
- **Measuring only HTTP status codes.** Misses end-to-end latency, business outcomes, and data consistency.
- **Lacking a valid control/baseline.** Makes it difficult to separate fault impact from natural variance.
- **Not monitoring the load generator and telemetry.** Tooling failures can be mistaken for system behavior, or conclusions drawn from missing data.
- **Stopping workload during recovery without reason.** Fails to test recovery capacity while new traffic continues arriving.
- **Not setting stop conditions.** The fault can spread beyond the test scope.
- **Overgeneralizing from a single run.** Conclusions are valid only under the tested conditions, topology, load, and fault.

Fault injection becomes a valuable reliability experiment when faults are chosen to test a clear hypothesis, variables are controlled, impact is independently verified, and results are evaluated against quantitative criteria. This approach helps teams learn which protection mechanisms truly work, where fault-tolerance limits lie, whether data is preserved, and whether the system recovers according to SLI/SLO and RTO/RPO targets.
