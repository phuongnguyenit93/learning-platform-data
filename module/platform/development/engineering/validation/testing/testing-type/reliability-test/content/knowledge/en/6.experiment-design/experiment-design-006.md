# Defining Pass, Fail, and Inconclusive Criteria

A reliability test is meaningful only when the team knows beforehand which outcomes count as passing, which prove the system fails requirements, and which lack sufficient data to conclude. Running a test and eyeballing dashboards afterward invites subjective interpretation: a run with zero visible errors may be called a success even when telemetry dropped out, or a transient warning may be flagged as a failure despite zero impact on user journeys.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, criteria must tie back to SLIs/SLOs, dependency faults, overload, soak tests, fault injection, failover, data consistency, and recovery per RTO/RPO. This lesson explains how to define the three outcomes—**PASS**, **FAIL**, and **INCONCLUSIVE**—so every conclusion is defensible, re-verifiable, and actionable for improving reliability.

## 1. The Three Outcomes and Their Meanings

A test can conclude with one of three statuses:

- **PASS:** all mandatory conditions were measured completely and fell within acceptable limits. No critical invariants were violated; evidence is reliable enough to support the conclusion.
- **FAIL:** at least one mandatory condition was violated with valid evidence. For example, p99 breached SLO during the defined window, an acknowledged write was lost after failover, or the service failed to recover within RTO.
- **INCONCLUSIVE:** pass or fail cannot be determined because measurement, environment, or run execution was invalid or incomplete. For example, the collector stopped sending metrics, reconciliation lacked a source of truth, or test load failed to reach the required level.

INCONCLUSIVE does not mean the system passed. Nor does it automatically prove the system has a bug. It indicates the team lacks sufficient basis for either technical verdict. Identify the missing evidence and decide whether to re-run or add instrumentation.

| Status | Core Condition | Example |
|---|---|---|
| PASS | Complete data, valid test, all mandatory criteria met | Accurate checkout rate within SLO, p99 within threshold, zero lost acknowledged writes, RTO/RPO met |
| FAIL | Verified violation of a mandatory criterion | Slow dependency pushes p99 past limit; a transaction is duplicated; recovery exceeds RTO |
| INCONCLUSIVE | Missing data or invalid test conditions prevent concluding | Missing traces during failover; actual load below target workload; unable to verify recovery data point |

Do not use "conditional PASS" to mask an unmet mandatory criterion. If an exception is approved by the requirement owner, document the exception, approver, scope, and expiration separately; the technical result of the criterion must still be reported accurately.

## 2. Starting from a Testable Hypothesis

Before running, write the hypothesis using this structure:

**When** a specific condition or fault occurs, **within** a defined scope and duration, the system **must** maintain which behaviors, **may** degrade up to which limits, and **must recover** within which targets.

Example:

> When the inventory service increases latency for 5 minutes under the defined checkout load, checkout must keep accurate transaction completion rates above the SLO threshold, keep p99 within the approved limit, create zero duplicate reservations or payments, and return to normal state within the target recovery time after the dependency stabilizes.

This hypothesis is more specific than "checkout must tolerate slow inventory" because it states conditions, scope, behavior, metrics, and data boundaries. Every element must translate into a criterion with a clear measurement method.

A good hypothesis must include:

1. User journey or function being protected.
2. Target component and fault, along with intensity, duration, and scope.
3. Representative background load and test data.
4. SLIs/SLOs or invariants to maintain.
5. Recovery conditions, plus RTO/RPO if applicable.
6. Evidence sources and outcome determination rules.

## 3. Translating Requirements into Quantitative Criteria

Every criterion needs units, scope, measurement window, threshold, and data source. Avoid words like "fast," "stable," "low errors," or "fully recovered" without explaining how they are measured.

| Criterion Group | Measurable Phrasing | Appropriate Evidence |
|---|---|---|
| Availability/journey | Ratio of valid operations completing accurately in the measurement window | Request metrics, business outcomes, synthetic transactions |
| Latency | End-to-end p95/p99 does not exceed threshold over a defined interval | Histograms, client timing, traces |
| Dependency errors | Error rate, timeout rate, or retry count does not exceed limits | Per-dependency metrics, logs, and per-attempt traces |
| Overload | Queue depth, wait time, throughput, and resource usage stay within bounds | Queue metrics, CPU/memory, connection pools, load generator |
| Consistency | Zero invariant violations; acknowledged writes persist; zero duplicate transactions | Reconciliation, audit logs, transaction IDs, idempotency keys |
| Data freshness | Cache/replica age stays within the limit for that operation type | Data age, versions, replication lag |
| Failover | Traffic shifts and journeys regain criteria within target time | Timelines, health events, routing state, SLIs |
| Recovery | Service returns to SLO within RTO and data stays within RPO | Timestamps, recovery points, data reconciliation |

### Distinguishing Hard Thresholds from Statistical Thresholds

Some conditions are **hard invariants**: they must not be violated even once within the test scope. Examples include zero cross-tenant data leakage, zero duplicate payment transactions, and zero lost acknowledged writes. These conditions must never be obscured by an overall success rate.

Metrics such as latency, throughput, or error rate are typically evaluated over windows and distributions. For these, specify percentiles, minimum sample counts, observation durations, and outlier handling. A single high p99 in a window with very few requests may be unrepresentative; conversely, never discard a valid spike merely because it worsens results.

## 4. Defining PASS

Conclude PASS only when all of the following conditions are met:

- Environment, versions, configuration, topology, data, and workload match the approved plan.
- The fault was injected at the intended target, intensity, and duration; or background conditions were maintained as required by the hypothesis.
- Sample counts and measurement windows meet defined minimums.
- All mandatory SLIs/SLOs stay within limits, including critical slices such as tenants, zones, or endpoints.
- Zero data, security, or business invariants are violated.
- Protection mechanisms and failover operate according to expected behavior.
- Service and data recover within RTO/RPO targets when required by the scenario.
- Evidence is archived completely, timestamped, and traceable to the same run.

PASS applies strictly within the tested conditions. One passing test does not prove the system will always remain safe under every load, configuration, or fault type. Reports must explicitly state the scope covered by the conclusion.

## 5. Defining FAIL

Conclude FAIL when valid evidence demonstrates at least one mandatory criterion was not met. Common cases include:

- Error rate or latency breaches SLO within the defined window and scope.
- A fault in one dependency spills errors into unrelated journeys beyond blast radius limits.
- Unbounded retries amplify load in a cascade or push requests past deadlines.
- Queues grow out of control, fail to drain after dependency recovery, or drop expired work beyond policy.
- Replicas/caches return stale data beyond allowed bounds.
- Acknowledged writes vanish after restart/failover, or duplicate transactions/records appear.
- Failover fails to shift traffic properly, causes split-brain, or fails to preserve write authority.
- Service fails to return to criteria within RTO or recovered data points violate RPO.
- A security, tenant-isolation, or integrity invariant is violated.

A rare bug is still a FAIL if it violates a mandatory condition and has been verified. Never ignore a critical data error just because the overall error ratio is low or a subsequent run fails to reproduce it.

On FAIL, record the violated criterion, observed value, threshold, timestamp, scope, related traces/logs/metrics, and business impact. If multiple errors occur, group them by root cause or propagation chain while preserving individual evidence.

## 6. When to Conclude INCONCLUSIVE

INCONCLUSIVE is appropriate when evidence quality is insufficient to determine whether criteria were met. Typical situations include:

- **Missing telemetry:** metrics were lost, timestamps are unsynchronized, traces cannot correlate, or collectors stopped during a key phase.
- **No source of truth:** data cannot be reconciled post-failover, or pre-incident acknowledged operations cannot be identified.
- **Invalid workload:** load generator failed to reach target arrival rate, suffered CPU/network bottlenecks, or generated too few samples.
- **Fault not triggered properly:** dependency did not actually slow down/disconnect, fault hit the wrong node, or duration was shorter than planned.
- **Environment mismatch:** topology, version, configuration, or dependency differed from required conditions in a way affecting conclusions.
- **Out-of-scope run interruption:** test infrastructure halted due to an unrelated cause before observable evaluation completed.
- **Insufficient observation window:** soak test stopped before batch/backup cycles or lacked time to confirm stable recovery.

Never use INCONCLUSIVE when clear evidence already proves a mandatory violation. For instance, if an acknowledged write was lost and verified against the source of truth, the outcome is FAIL even if latency telemetry was missing. If the same run has both a verified violation and some missing metrics, the overall verdict remains FAIL; note the missing evidence as an additional limitation.

When concluding INCONCLUSIVE, report exactly what remains unknown, why a verdict cannot be reached, which data is missing, and the minimum conditions required to re-run. Never convert it to PASS simply because no errors were observed.

## 7. Distinguishing Product Failures from Test Failures

Not every failed execution proves a product defect. Check test validity before interpreting outcomes:

| Observation | Classification |
|---|---|
| Product breaches SLO under valid workload and telemetry | FAIL |
| Product loses acknowledged writes, verified against source of truth | FAIL |
| Load generator fails to reach target rate due to generator saturation | INCONCLUSIVE; fix test load and re-run |
| Fault injection fails to hit the intended target dependency | INCONCLUSIVE; fix injection target |
| Metrics lost during failover, with no alternate source to verify | INCONCLUSIVE if no other violation was verified |
| Metrics lost, but reconciliation confirms data loss | FAIL; missing telemetry noted as an additional limitation |
| A request fails due to invalid test input outside SLI scope | Exclude from sample if rule was pre-defined; if scope cannot be determined, INCONCLUSIVE |

Clearly separate **test harness failure** (tool or test environment defects) from **system failure** (defects in the system under test). Retain logs from the load generator, fault injector, collectors, and target system to pinpoint the source.

## 8. Designing Sufficiently Strong Evidence

Good evidence must answer: what happened, where it happened, when, who was affected, which measurements confirm it, and which criteria the results were compared against.

A reliability evidence bundle typically includes:

- **Run metadata:** Run ID, application version, configuration, topology, data, workload, and initiating user/process.
- **Timeline:** fault start, detection, mitigation, failover, service restore, and data recovery timestamps.
- **Metrics:** error rate, success rate, p95/p99, throughput, queue depth, resources, dependency latency, and replication lag.
- **Logs/traces:** correlation IDs, request IDs, spans, node/instance, retry attempts, and specific errors.
- **Data evidence:** transaction IDs, idempotency keys, sequences, checksums, source/destination reconciliation, and ACK status.
- **Recovery evidence:** queue drain, replica catch-up, valid write authority, SLIs returning within thresholds, and RTO/RPO verification.

Not every scenario requires every evidence type. Select the bundle according to the hypothesis, but require at least one independent verification source for critical outcomes when data risk exists. For example, do not rely solely on logs written by a consumer itself to prove events were durably persisted.

### Evidence Quality

Check the following properties:

1. **Completeness:** data covers the entire evaluation window, including before, during, and after the fault.
2. **Temporal consistency:** timestamps are synchronized or convertible to construct an accurate timeline.
3. **Correlatability:** Run ID, correlation ID, transaction ID, or partition links disparate data sources.
4. **Representativeness:** workload and sample counts reflect the committed scope.
5. **Traceability:** raw data or reports are stored so others can audit and re-verify.
6. **Independence where needed:** reconciliation does not rely solely on the component capable of introducing errors.

## 9. Defining Windows, Run Counts, and Statistical Confidence

Short-window observations may fail to reflect long-term behavior. Choose windows by failure mode:

- For brief timeouts or connection resets, collect enough requests to measure error rates and retry reactions.
- For periodic faults, run across multiple batch, backup, token-rotation, or autoscaling cycles.
- For soak tests, run long enough to observe cumulative trends like memory leaks, queue growth, and replication lag.
- For failover, observe from before fault injection until both service and data stabilize afterward.

Repetition counts should reflect variance, expected failure frequency, and risk level. A single PASS run does not prove rare-failure probability is zero. Observing zero failures across \(n\) independent trials does not prove failures cannot happen; results merely bound observability within the tested conditions. When applying statistical analysis, document independence assumptions and confidence interval methods.

For latency percentiles, record sample counts and histograms; for error rates, record numerators/denominators; for incidents, state aggregation rules; for downtime, record start/end milestones. Avoid averaging per-node percentiles to estimate system-wide percentiles. Use compatible histograms or properly merged raw observations.

## 10. Stop Conditions and Safe Handling

Before injecting faults, define stop conditions to bound impact:

- Error rate or latency exceeds approved safe stop thresholds.
- Impact spills over to out-of-scope tenants, regions, or journeys.
- Signs of data loss, duplicate transactions, access violations, or split-brain appear.
- Test environment or shared system resources exceed safe limits.
- Observability loses visibility into critical state.
- Fault injector or load generator operates outside intended scope.

When a stop condition triggers, halt fault injection/load per procedure, restore a safe state, and preserve evidence. Never delete test data or reset the environment before saving IDs and states needed for reconciliation. If stopping was caused by the system violating a mandatory criterion with sufficient evidence, the outcome is FAIL; if the test had to stop due to an invalid harness or telemetry without a verified product violation, the outcome may be INCONCLUSIVE.

## 11. Practical Example: Database Failover and Determining Outcomes

Suppose an ordering service has a primary database and a standby replica. The team wants to test that when the primary loses connectivity, the system promotes/switches to the replica within approved RTO, loses no acknowledged writes beyond RPO, and creates no duplicate orders.

Before execution, agree on:

- Journey: valid order creation.
- Load: request rate and concurrent transaction count.
- Fault: sever primary connectivity in the test environment.
- SLIs: accurate order creation rate and end-to-end p99.
- Invariants: each idempotency key creates exactly one order; all acknowledged writes persist post-recovery per RPO requirements.
- Recovery: service restore timestamp, queue drain, and replica stabilization.
- Evidence: request IDs, transaction IDs, database logs, failover events, metrics, traces, and reconciliation.

Three possible outcomes:

**Case A — PASS:** fault confirmed on the intended primary; telemetry complete; p99 and order creation rate within thresholds; all acknowledged writes reconciled; zero duplicate orders; service restored within RTO and data point within RPO.

**Case B — FAIL:** one acknowledged transaction vanished after failover, even though p99 and error rate passed. Durability is a mandatory invariant, so the overall result is FAIL.

**Case C — INCONCLUSIVE:** load generator disconnected before reaching target load or no source of truth existed to verify acknowledged writes; no other violation was verified. Performance and durability cannot be concluded; fix harness/reconciliation and re-run.

This example illustrates that overall status must reflect the strictest verified criterion. Good metrics elsewhere cannot compensate for a violated invariant; missing evidence also cannot be treated as passing.

## 12. Criteria and Outcome Template for a Reliability Experiment

The template below helps document pre-run conditions and classify post-evidence outcomes. Replace placeholders with targets approved by the service owner.

```yaml
reliability_experiment:
  name: database-primary-failover
  hypothesis: acknowledged_orders_survive_failover
  scope:
    journey: create-order
    environment: approved-test-environment
    workload: approved_rate_and_duration
  injected_fault:
    target: primary-database
    condition: controlled_connection_loss
  acceptance_criteria:
    - metric: order_success_rate
      operator: ">="
      threshold: approved_slo
    - metric: end_to_end_p99
      operator: "<="
      threshold: approved_latency_limit
    - metric: acknowledged_order_loss_count
      operator: "=="
      threshold: 0
    - metric: service_restore_time
      operator: "<="
      threshold: approved_rto
    - metric: recovery_point_loss
      operator: "<="
      threshold: approved_rpo
  evidence_required:
    - workload_run_log
    - service_metrics_and_traces
    - failover_timeline
    - acknowledged_order_ledger
    - post_recovery_reconciliation
  inconclusive_if:
    - load_generator_did_not_reach_target
    - required_telemetry_missing
    - recovery_source_of_truth_unavailable
  stop_if:
    - out_of_scope_tenant_impacted
    - confirmed_data_integrity_violation
    - test_environment_safety_limit_exceeded
  result: pending
  result_reason: pending
```

After execution, reports should record:

| Field | Content |
|---|---|
| Result | PASS, FAIL, or INCONCLUSIVE |
| Criteria | Each criterion, threshold, and observed value |
| Evidence | Links or IDs to metrics, logs, traces, and reconciliation reports |
| Validity | Whether workload, fault, environment, and windows were valid |
| Impact | Affected journeys, tenants, zones, data, and duration |
| Recovery | Service restore, data recovery, RTO, and RPO |
| Follow-up | Root cause, remediation actions, or prerequisites to re-run |

## 13. Common Mistakes When Concluding Results

- **Seeing no errors and concluding PASS.** The fault may never have activated, samples may be too few, or detectors may have lost data.
- **One criterion fails yet overall verdict is PASS.** Mandatory criteria and invariants cannot be offset by other metrics.
- **Missing telemetry treated as PASS.** Missing essential evidence must be recorded as INCONCLUSIVE unless another violation was already verified.
- **Every incomplete run marked FAIL.** Distinguish system failure from test harness failure; invalid runs may be INCONCLUSIVE.
- **Re-running until results look good.** Preserve all runs, re-run reasons, and sample selection rules; never discard valid FAIL runs.
- **Not defining windows and sample counts.** Results cannot be compared or reproduced.
- **Closing an incident once the endpoint replies again.** Verify SLIs, queues, replicas, data, and invariants have recovered.
- **Using unapproved exceptions.** Every exception needs an explicit owner, scope, rationale, and expiration.

A reliable test conclusion connects the hypothesis to test conditions, quantitative criteria, and observed evidence. PASS confirms all requirements within scope were demonstrated; FAIL pinpoints violated mandatory criteria; INCONCLUSIVE clarifies what remains unknown and what must be fixed. This discipline drives consistent decisions, avoids overly optimistic assessments, and focuses attention on genuine reliability gaps.
