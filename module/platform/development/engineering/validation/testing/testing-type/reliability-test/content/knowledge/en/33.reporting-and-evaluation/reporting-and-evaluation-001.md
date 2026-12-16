# Synthesizing Hypotheses, Environment, Workload, and Injected Faults

A reliability test report needs to help readers understand exactly what was assumed, which system was tested, what load was running, which faults were actually injected, and how the system responded. If a report merely states “ran chaos test, result PASS,” readers cannot tell whether the conclusion applies to the topology, load, and failure mode of concern.

The synthesis must connect four elements: **hypothesis**, **environment**, **workload**, and **actual faults**. From there, the report can explain the SLI/SLO metrics, recovery time, RTO/RPO, data invariants, and evidence limitations. Every conclusion must be traceable to a test run, a time window, a telemetry source, and a predefined criterion.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module. The module focuses on SLI/SLO, long-running tests, fault injection, failover, dependency failures, overload, data consistency, and post-incident recovery. This lesson guides how to synthesize those elements into an auditable, comparable report suitable for engineering decision-making.

## 1. Role of the Synthesis in a Reliability Test Report

A reliability test does more than generate numbers. It tests a hypothesis about system behavior under specific conditions. For example: “When a database replica loses connectivity for 60 seconds, read requests still meet the SLO, writes are routed to a valid replica, and data converges within the defined bound after connectivity is restored.”

To evaluate the hypothesis, the report must answer:

- **Why was the test run?** What are the hypothesis, risk, and expected behavior?
- **Where was it tested?** Which application version, topology, configuration, and dependencies were used?
- **What load was running?** What were the request mix, arrival rate, concurrency, duration, and data state?
- **What fault was injected?** Which fault, which target, what intensity, and at what actual times?
- **What happened?** What were the timeline, SLI/SLO, errors, failover, convergence, and recovery?
- **Where is the evidence?** Which logs, metrics, traces, fault events, data states, and artifacts support the conclusion?
- **How far does the conclusion apply?** What are the limitations, deviations, untested conditions, and confidence level?

The synthesis does not replace the deeper analysis in later sections of the report. It establishes a unified picture so readers understand the measurements and conclusions in the proper context.

## 2. Starting from a Testable Hypothesis

A hypothesis must describe observable behavior under a specific load and fault. Avoid vague hypotheses such as “the system has high reliability” or “failover works well.”

A good hypothesis specifies:

1. **Initial conditions:** system state, topology, workload, and dependencies.
2. **Fault event:** which component fails, fault type, intensity, and duration.
3. **Expected behavior:** how the system maintains service, degrades, fails over, retries, or recovers.
4. **Measurement criteria:** SLI/SLO, latency, error rate, data invariants, convergence time, or RTO/RPO.
5. **Scope:** which journeys, tenants, regions, partitions, or data types fall within the conclusion.

Example:

> At a workload of 1,500 requests/second across three application instances, when a dependency returns 503 errors for 90 seconds, the retry budget and circuit breaker must keep the origin within capacity limits; the success rate of the critical journey must not drop below the approved SLO; after the dependency recovers, the backlog must drain and data must converge within the convergence objective.

This hypothesis is testable because it defines the load, fault, behavior, thresholds, and scope. The numbers in the example are illustrative; an actual report must use targets approved by the service owner.

### 2.1. Distinguishing Hypothesis, Test Objective, and Acceptance Criteria

| Component | Question | Example |
|---|---|---|
| Hypothesis | How is the system predicted to behave? | Circuit breaker prevents a retry storm when a dependency fails |
| Test objective | Which risk do we want to evaluate? | Verify that dependency degradation does not collapse the request path |
| SLI | Which quantity reflects behavior? | Request success rate, p99 latency, origin QPS |
| SLO | What service level must be met? | 99.9% successful requests within the defined window |
| Acceptance criteria | What condition determines test PASS/FAIL? | p99 below threshold and zero duplicate side effects |

Do not use an SLO as a hypothesis statement. An SLO is a measurement target; a hypothesis explains the expected relationship between test conditions and system behavior.

### 2.2. Stating Mandatory Invariants Separately from SLIs

Certain correctness conditions should not be blended into an average success rate. For example, a duplicated payment transaction may be rare yet still represent a severe violation. The report must list invariants separately, such as:

- No loss of acknowledged writes per the durability contract.
- No duplicate side effects for the same idempotency key.
- Balances or ledgers preserve balance rules.
- No cross-tenant or unauthorized data exposure.
- Versions do not regress after failover.
- Acknowledged messages have evidence of durable processing.

A test only PASSes when both SLIs/SLOs and mandatory invariants are satisfied.

## 3. Recording the Test Environment

The environment is part of the result. The same fault and workload can produce different behaviors if replica counts, CPU limits, database versions, or network paths change.

Environment information should include:

| Group | Information to Synthesize | Why It Matters |
|---|---|---|
| Application | Commit, build ID, artifact/image digest, config revision | Identifies the exact code and configuration that ran |
| Runtime | JDK/vendor/build, JVM flags, GC, runtime version | Affects scheduling, memory, pauses, and network behavior |
| Compute | Instance/pod count, CPU/memory request/limit, architecture | Determines capacity and resource contention |
| Topology | Zone/region, replicas, shards, leader, routing | Defines fault domains and failover paths |
| Database | Engine/version, replication mode, pool, durability settings | Affects writes, reads, failover, and convergence |
| Broker | Version, partitions, consumer groups, retention, ACK semantics | Affects delivery, replay, and backlog |
| Cache | Version, shards, TTL, eviction, namespace | Affects hit ratio, cold start, and stale data |
| Network | Proxy, service mesh, DNS, latency/loss policy | Defines traffic paths and fault scope |
| Tooling | Load generator, fault injector, collector, and parser versions | Affects workload, faults, and measurement |
| Data | Fixture version, schema, volume, seed, and initial state | Affects distribution and representativeness |

### 3.1. Distinguishing Intended Configuration from Effective Configuration

Deployment manifests or configuration files in a repository only describe declared configuration. At runtime, a process may receive additional environment variables, secret references, command-line overrides, admission mutations, or values from a config server.

The report should distinguish:

- `declared_config`: configuration requested in the source/config repository.
- `effective_config`: configuration after resolving overrides and defaults.
- `runtime_facts`: information collected directly from the process/platform.
- `unknown_or_unavailable`: values that cannot be observed, along with the reason.

Do not infer actual versions or configuration from mutable image tag names. Prefer digests, build IDs, and runtime queries. If a managed dependency does not expose its exact build, record the exact observable information and note what is unknown.

### 3.2. Capturing Topology at Test Time

Topology can change during a test due to autoscaling, rescheduling, failover, or deployment. The report needs snapshots before and after the test, and must record changes in the timeline:

- Initial and final instance/replica counts.
- Leader/primary before and after failover.
- Nodes/zones/regions receiving traffic.
- Partition assignments and consumer group membership.
- Dependency endpoints and routing revisions.
- Actual resource limits and throttling.

If an autoscaler adds replicas during the test, the result is no longer a measurement of the initial topology. This is not necessarily an error; the scaling event must be recorded explicitly to interpret capacity and recovery.

## 4. Synthesizing the Executed Workload

Workload describes how the system was exercised during observation. A report that only states “load test 1,500 RPS” is insufficient without specifying whether that is offered rate or achieved throughput, what the request mix was, and whether the load was sustained through fault and recovery.

Attributes to record:

- Workload model: open-loop, closed-loop, or another arrival process.
- Offered arrival rate and achieved throughput.
- Concurrency, worker count, and connection count.
- Ramp-up, warm-up, steady-state, fault window, and recovery window.
- Request/operation mix and per-type ratios.
- Payload size, key distribution, tenant distribution, and data volume.
- Think time, timeouts, retries, and client-side deadlines.
- Number of runs, seed, and sampling intervals.
- Generator CPU/memory, scheduling delay, and signs of generator saturation.

### 4.1. Offered Load vs. Achieved Throughput

Offered load is the amount of work the load generator intends to send. Achieved throughput is the amount of work the system actually processes. When a service slows down or the generator becomes saturated, these two values can diverge.

If a report only looks at achieved throughput, an overloaded system can appear healthy because the generator naturally sends fewer requests when responses slow down. Therefore, record offered rate, achieved rate, queueing/scheduling delay, and dropped requests.

### 4.2. Sustaining Workload Through Fault and Recovery When Required by Objectives

For resilience tests, workload typically needs to continue while the fault is injected and as the system recovers. If load stops immediately when the fault ends, the team cannot tell whether the system can process new requests while draining the backlog.

The report should divide the run into windows:

1. Pre-fault baseline.
2. Fault injection and impact.
3. Steady fault window.
4. Fault removal.
5. Recovery and backlog drain.
6. Post-recovery steady state.

If workload was reduced or stopped for safety reasons, record the timestamp, reason, and actual remaining load. Do not compare a recovery run against the baseline while ignoring changes in offered load.

## 5. Synthesizing Actual Faults Injected, Not Just Planned Faults

A fault plan is what the team intended to cause; a fault event is what actually occurred. The two can differ. For example, an injector may be configured to block traffic for 60 seconds, yet the rule only applied to one traffic direction or only one instance received traffic.

Each fault record should include:

- `fault_id` and fault type.
- Target, scope, and failure domain.
- Injector/tool version and config checksum.
- Trigger condition and planned timestamp.
- Actual start and end timestamps.
- Duration, intensity, rate, or impact level.
- Affected traffic/operation direction.
- Evidence that the fault was actually applied.
- Time the fault was removed and subsequent target state.

| Fault Type | Information to State | How to Verify in Practice |
|---|---|---|
| Dependency error | Dependency, error code, error rate, duration | Logs/metrics at caller and dependency |
| Network delay/loss | Path, direction, latency/loss rate, duration | Probes, packet/flow telemetry, or proxy metrics |
| Process kill/restart | Instance, signal/action, lifecycle times | Process exit events, orchestrator events, and restart logs |
| CPU pressure | CPU target, quota/throttle, and intensity | CPU usage/throttling and scheduler metrics |
| Memory pressure | Limits, allocation/pressure conditions | RSS, heap, OOM events, and GC evidence |
| Database failover | Primary/replica, trigger, and election | Leader epoch, replication position, and connection events |
| Broker disruption | Partition/consumer/leader and duration | Rebalance, offset, lag, and delivery events |
| Cache cold start | Namespace/shard/key scope | Hit/miss, entry age, and origin QPS |

Do not write “caused a network partition” based solely on injector logs. Independent evidence is required showing that the target network path was actually affected. If a fault is unverified, the test may be INCONCLUSIVE even if the system showed no errors.

## 6. Linking Hypothesis, Environment, Workload, and Faults

The four elements must describe the same experiment, not four disconnected lists.

Example:

| Element | Content |
|---|---|
| Hypothesis | An application instance restart does not lose acknowledged writes; remaining instances maintain the SLO and the new instance only receives traffic after readiness |
| Environment | 4 application instances across 2 zones, primary/replica database, 3-node broker; JDK/build and resource limits are pinned |
| Workload | 1,000 requests/second, 70% read / 30% write, open-loop, sustained through drain/restart/recovery |
| Fault | Restart one instance holding in-flight requests; fault ID and lifecycle timestamps recorded |
| Observations | Request success, p99, in-flight count, DB pool, consumer lag, restart-to-ready time |
| Invariants | No lost acknowledged writes, no duplicate side effects, unacknowledged messages safely replayed |
| Acceptance | SLO met, RTO within bound, and reconciliation detects zero loss or duplicates |

If the environment differs from production topology or the workload omits critical journeys, the conclusion must be bounded to the scope actually tested. Do not extrapolate from a single instance restart to a full region outage.

## 7. Building a Unified Timeline

The timeline is the backbone for linking faults, logs, metrics, traces, and data state. Each key event needs a timestamp and its corresponding run ID, fault ID, or operation ID.

Common milestones:

- `run_started`, `baseline_started`, `baseline_stable`.
- `fault_armed`, `fault_injected`, `fault_verified`.
- `first_impact_observed`, `degradation_peak`.
- `failover_started`, `new_leader_elected`, `traffic_rerouted`.
- `fault_removed`, `dependency_healthy`.
- `service_ready`, `sli_restored`, `queue_drained`.
- `data_reconciled`, `invariants_verified`, `run_completed`.

Condensed timeline example:

```text
10:00:00  baseline stable; offered load = 1,500 RPS
10:05:00  fault injected: dependency-503-01
10:05:08  error rate crosses alert threshold
10:05:15  circuit breaker opens
10:06:30  fault removed
10:06:42  dependency health restored
10:07:10  request success rate returns to SLO
10:08:05  retry queue drained
10:08:20  final data reconciliation passed
```

The milestones above are illustrative examples. An actual report must use timestamps from the run and explicitly state the clock source/time zone. If hosts have skewed clocks, use sequence numbers, offsets, or monotonic durations to establish ordering and note the clock skew.

## 8. Correlating Logs, Metrics, Traces, and Artifacts

Each run should have a unique `test_run_id`. Additional correlation fields may include:

- `scenario_id`: scenario identifier.
- `fault_id`: fault event identifier.
- `operation_id` or `request_id`: business operation identifier.
- `trace_id`: links spans of a single journey.
- `instance_id`: relevant process/pod/node.
- `attempt_id`: specific attempt or retry.

The report needs to show how to locate supporting evidence:

| Conclusion | Logs | Metrics | Traces / Other |
|---|---|---|---|
| Dependency failure | Caller errors and dependency responses | Error rate, latency, connection count | Dependency spans with status/latency |
| Circuit breaker opened | State transition events | Open/half-open counts | Request traces showing fast-fail |
| Failover occurred | Election/connection/routing logs | Leader change, replica lag | Request traces before/after reroute |
| Queue drained | Consumer processing/ACK logs | Lag, oldest age, throughput | Message IDs and offsets |
| Data convergence | Version/sequence/reconciliation logs | Replication lag, projection watermark | Read probes by operation ID |
| RTO achieved | Lifecycle and readiness events | Time to ready, SLI restored | Post-recovery synthetic journeys |

Do not embed full logs into the report body if they are large. Use an artifact index with path/reference, time range, checksum, and content description. The report must contain enough information for readers to retrieve the exact evidence.

## 9. Synthesizing SLI/SLO and User Impact

Do not report only internal resource metrics. A reliability test must explain how users or business journeys were affected.

Common SLIs:

- Availability/success rate by journey.
- Latency p50/p95/p99 or an appropriate histogram.
- Error/timeout rate and retry rate.
- Freshness/staleness and convergence duration.
- Queue age, consumer lag, and time to drain.
- Rate of operations completed accurately, without duplicates or loss.
- Service and dependency recovery time.

Each SLI must specify its unit, population, denominator, window, exclusions, and source. For example, “99.9% success” must clarify which requests are in the denominator, whether client timeouts count as errors, whether health checks are excluded, and how long the measurement window lasts.

### 9.1. Presenting by Time Window

A run-wide average can hide the fault period. Summarize each window separately:

| Window | Content to Report |
|---|---|
| Baseline | Stable pre-fault SLI, throughput, and resource headroom |
| Impact | Peak degradation, failed request count, tail latency, and impact scope |
| Steady fault | How the system sustained degraded mode while the fault persisted |
| Recovery | Time to return to SLO, backlog, retries, and convergence |
| Post-recovery | Whether regressions, leaks, restart loops, or residual backlog occurred |

Record both absolute values and deltas relative to the baseline. If an SLO was not defined prior to the test, the report must not invent thresholds after seeing the results.

## 10. Reporting Failover and Recovery Using Distinct Milestones

Failover is a sequence of events, not a single timestamp. The report should separate:

1. Failure detection.
2. Election/selection of a new leader or target.
3. Client discovery/routing update.
4. Connection pool refresh/reconnect.
5. Readiness and restored write path.
6. Replication catch-up and queue drain.
7. Data reconciliation and invariant verification.

RTO needs clear start and end predicates. For example, start when the fault begins; end when the critical journey sustains the SLO continuously over a confirmation window. Using the moment a new process starts as the end predicate only measures startup duration, not service RTO.

RPO must be evaluated from confirmed data and recoverable state. Record the last sequence/LSN committed before the fault, the recovery point after failover, acknowledged writes that cannot be found, and reconciliation results. Do not infer RPO merely by looking at a replication lag dashboard.

Milestones that should be reported separately:

- `time_to_detect`.
- `time_to_failover`.
- `time_to_ready`.
- `time_to_sli_restore`.
- `time_to_converge`.
- `time_to_drain_backlog`.
- `time_to_reconcile`.

These durations help locate recovery bottlenecks and avoid confusing availability with consistency.

## 11. Evaluating Final Data State and Invariants

A service can return successful responses while corrupting data. The report must state the checked invariants, the authoritative source, and the reconciliation results.

Example invariants:

- Every acknowledged request has a corresponding operation/resource record.
- No duplicate transactions exist for the same idempotency key.
- No events are lost between outbox and consumer per the contract.
- Event replay does not produce a second side effect.
- Versions do not regress after failover.
- Inventory/balances/ledgers obey business rules.
- Caches/read models converge within freshness bounds.
- Tenant and authorization scopes are not mixed.

Reconciliation should use an independent source or an authoritative query. Relying solely on metrics emitted by the code path under test can skew conclusions if that code has a bug.

If an invariant cannot be verified due to missing access or data sources, record `NOT_VERIFIED` rather than treating it as PASS. If the invariant is a mandatory acceptance criterion, missing evidence may render the result INCONCLUSIVE or FAIL depending on policy.

## 12. Synthesizing Test Limitations and Deviations

A trustworthy report must explicitly state conditions that limit how broadly the results generalize:

- Topology smaller than production or tested in only one zone.
- Workload not representative of peak traffic, bursts, or tenant distribution.
- Small dataset, warm cache, or unrealistic key cardinality.
- Dependencies mocked rather than calling real services.
- Fault injector affected only one traffic direction or a subset of instances.
- Load generator became CPU-bound or failed to sustain the offered rate.
- Telemetry sampling missed short spikes.
- Clock skew made the timeline insufficiently accurate.
- Certain invariants or RPO could not be verified.
- Autoscaling or config drift occurred during the run.

Distinguish **limitations** (design constraints of the test), **deviations** (actual conditions diverging from the plan), and **missing evidence** (evidence not captured). These three categories affect conclusions differently.

Do not hide deviations by reporting only the planned configuration. If actual workload fell below plan, the report must record the achieved rate and explain whether the test remains valid for drawing conclusions.

## 13. Recommended Synthesis Report Structure

A synthesis section can use the following structure:

1. **Experiment identity:** test run, scenario, owner, timestamps, and versions.
2. **Hypothesis and scope:** hypothesis, objective, journeys, and failure domain.
3. **Environment:** application, runtime, topology, dependencies, resource limits, and data state.
4. **Workload:** model, offered/achieved rate, concurrency, request mix, duration, and seed.
5. **Faults applied:** fault plan, actual fault events, target, intensity, duration, and verification.
6. **Timeline:** baseline, impact, failover, fault removal, recovery, and reconciliation.
7. **SLI/SLO summary:** baseline, impact, recovery, post-recovery, and error budget.
8. **Data correctness:** invariants, missing/duplicate records, consistency, and convergence.
9. **Recovery objectives:** RTO/RPO and individual recovery milestones.
10. **Evidence index:** logs, metrics, traces, dumps, events, and checksums.
11. **Limitations/deviations:** untested scope, deviations, and missing telemetry.
12. **Conclusion:** PASS/FAIL/INCONCLUSIVE against predefined acceptance criteria.

The length of the synthesis should match the complexity. A simple experiment can be summarized in one table and a few paragraphs; a multi-region failover requires a timeline, topology details, and multiple artifact references.

## 14. Practical Example: Dependency Timeout While Workload Continues

An order processing service calls an Inventory Service to reserve stock. The hypothesis is that a circuit breaker, bounded retries, and idempotency allow the system to maintain its SLO during short Inventory Service timeouts.

**Hypothesis and acceptance:** order creation requests do not create duplicate reservations; journey success rate stays within SLO or returns an explicit pending status; retries stay within budget; backlog finishes draining within the recovery objective.

**Environment:** record application commit, JDK build, JVM flags, 4 application instances, database topology, Inventory Service version, connection pool, circuit breaker config, retry policy, and load generator version.

**Workload:** open-loop at 1,200 requests/second, 60% reads and 40% creates/updates; payload and tenant distributions are fixed; workload continues across baseline, fault, and recovery. Record offered rate, achieved throughput, and generator delay.

**Actual fault:** proxy injects timeouts for 40% of requests to Inventory Service for 75 seconds. Fault events record the target, error rate, start/end timestamps, and evidence from proxy metrics. If only one instance was affected, the report must state that exact scope.

**Observations:** error rate, p99, circuit state, retry attempts, Inventory QPS, connection pool wait, pending order count, and reservation IDs. The timeline identifies when the circuit opened, when the fault ended, when the dependency became healthy, and when the backlog drained.

**Final checks:** reconcile order IDs, idempotency keys, and reservation IDs; zero duplicate reservations; all pending orders reach valid terminal states; SLIs/SLOs and recovery objectives are met.

A PASS conclusion holds only if the fault is verified, workload is sufficient, criteria are met, and data is reconciled. If the proxy failed to inject errors or the load generator could not sustain the arrival rate, the outcome must be classified according to the evidence rather than defaulting to PASS.

## 15. Experiment Synthesis Template in YAML

```yaml
reliability_experiment_report:
  identity:
    test_run_id: reliability-run-0042
    scenario_id: dependency-timeout-under-load
    service: VALIDATION_TESTING_TYPE_RELIABILITY_TEST
    started_at: recorded_timestamp
    completed_at: recorded_timestamp
  hypothesis:
    statement: approved_testable_hypothesis
    scope: critical_order_creation_journey
    acceptance_criteria:
      - user_sli_within_target
      - retry_within_budget
      - no_duplicate_reservation
      - recovery_within_objective
  environment:
    application_revision: recorded_commit_or_digest
    java_runtime: full_vendor_version_build
    jvm_config_reference: artifact_reference
    topology_reference: artifact_reference
    dependency_versions: artifact_reference
    resource_limits: artifact_reference
    data_fixture_revision: recorded_revision
  workload:
    model: open_loop
    offered_rate: recorded_rate
    achieved_throughput: measured_rate
    concurrency: recorded_count
    request_mix: artifact_reference
    duration_by_phase: artifact_reference
    random_seed: recorded_seed
    generator_version: pinned_version
  faults:
    - fault_id: inventory-timeout-01
      type: dependency_timeout
      target: inventory_service_path
      planned_intensity: approved_rate
      actual_intensity: measured_rate
      started_at: recorded_timestamp
      ended_at: recorded_timestamp
      verification_evidence: artifact_reference
  observations:
    timeline: artifact_reference
    sli_summary: artifact_reference
    slo_result: measured_result
    convergence_time: measured_duration
    rto: measured_duration
    rpo: measured_result
    invariant_report: artifact_reference
  evidence:
    logs: artifact_reference
    metrics: artifact_reference
    traces: artifact_reference
    fault_events: artifact_reference
    artifact_index: artifact-index.json
    checksums: checksums.sha256
  limitations:
    - explicit_scope_or_missing_evidence
  conclusion:
    status: PASS_FAIL_OR_INCONCLUSIVE
    rationale: evidence_based_reason
```

Values such as `recorded_*`, `measured_*`, and `artifact_reference` are placeholders to be replaced with actual run data. Do not populate fake numbers into the report. If a field is unavailable, state `unknown`, `not_measured`, or `not_applicable` along with the reason.

## 16. PASS, FAIL, and INCONCLUSIVE for the Synthesis

**PASS** when:

- Hypothesis and acceptance criteria are defined before the run.
- Environment, topology, dependencies, and runtime are described sufficiently to establish scope.
- Workload records offered/achieved rate, request mix, duration, and generator health.
- Actual faults are verified, not merely listed from a fault plan.
- Timeline links faults, impact, failover, recovery, and data verification.
- SLIs/SLOs, RTO/RPO, and invariants are reported under clear definitions.
- Evidence index points to retrievable artifacts tied to the exact run.
- Limitations/deviations are disclosed; the conclusion matches the evidence.

**FAIL** when the test violates predefined acceptance criteria—for example, an SLO is missed, recovery exceeds its objective, data is lost or duplicated, or fault handling breaks an invariant. Missing mandatory report fields is also a process failure if those fields are required to substantiate the conclusion.

**INCONCLUSIVE** when the fault is unverified, workload fell short, telemetry is missing, uncontrolled environment drift occurred, or no authoritative source exists for reconciliation, with no other mandatory violation verified.

Do not declare PASS just because the report has all headings or artifacts have filenames. Verify that the contents accurately reflect the run, timestamps, configuration, and actual outcomes.

## 17. Common Pitfalls

- **Recording only the scenario name.** Failing to state the hypothesis or behavior under verification.
- **Reporting planned topology instead of actual topology.** Ignoring autoscaling, failover, or rescheduling.
- **Reporting a single RPS figure.** Failing to distinguish offered rate from achieved throughput.
- **Treating the fault plan as the executed fault.** The injector may not have affected the intended target.
- **Combining baseline, impact, and recovery into one percentile.** Spikes and recovery times get masked.
- **Failing to link artifacts via run/fault/operation IDs.** Readers cannot trace conclusions back to evidence.
- **Reporting SLIs while ignoring invariants.** Duplicate or lost transactions can be hidden by success rates.
- **Equating process readiness with service restoration.** Dependencies, backlogs, and data convergence may still be incomplete.
- **Omitting limitations/deviations.** Conclusions get overgeneralized beyond the tested scope.
- **Filling in estimated numbers.** Destroys auditability of the report.
- **Omitting clock sources or clock skew.** Timelines may appear out of order.
- **Declaring PASS despite missing critical evidence.** The outcome must be INCONCLUSIVE if criteria cannot be verified.

## 18. Pre-Release Report Checklist

- [ ] Hypothesis, scope, and acceptance criteria were defined before the test.
- [ ] Environment reflects actual versions and topology.
- [ ] Workload includes offered rate, achieved throughput, request mix, and duration.
- [ ] Load generator was not saturated or did not exhibit unexplained deviations.
- [ ] Fault plan and actual fault events are clearly distinguished.
- [ ] Fault target, intensity, duration, and verification evidence are complete.
- [ ] Timeline uses shared run IDs/fault IDs and a clear clock source.
- [ ] SLIs/SLOs are broken down by baseline, impact, recovery, and post-recovery.
- [ ] RTO/RPO use explicit start/end predicates and authoritative data sources.
- [ ] Final invariants are reconciled against authoritative sources.
- [ ] Artifact index includes required logs, metrics, traces, fault events, and checksums.
- [ ] Limitations, deviations, and missing evidence are disclosed.
- [ ] PASS/FAIL/INCONCLUSIVE conclusion matches acceptance criteria.

Synthesizing the hypothesis, environment, workload, and injected faults bridges test objectives with observed evidence. When these four elements are linked by a single timeline and `test_run_id`, readers can understand SLI/SLO outcomes, evaluate failover and recovery, verify invariants, and determine the boundaries of the conclusion. A good report does not make metrics look prettier; it enables others to trace the exact conditions tested and judge independently whether the evidence is sufficient to trust the conclusion.
