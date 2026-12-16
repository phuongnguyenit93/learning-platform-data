# Orchestrating Baseline, Fault Injection, Observation, and Recovery Milestones

A reliability test is valuable only when the team knows how the system behaved before the fault, when the fault started and ended, which signals changed, and how far the service recovered. If steps are run manually or on separate schedules, timelines drift: faults trigger before the baseline stabilizes, telemetry isn't ready, or the test stops the instant the first request succeeds while backlogs keep climbing. Results then become hard to reproduce and root causes hard to prove.

Orchestrating baseline, fault injection, observation, and recovery milestones means designing a stateful workflow in which each stage starts only after the previous stage's exit criteria are confirmed. The workflow records timestamps, experiment ID, configuration, workload, fault scope, and evidence. It can run automatically in CI or under operator control, but both must share the same contract for entry criteria, exit criteria, timeouts, and safe stop points.

This lesson explains how to build a reproducible experiment timeline: preparing the environment, qualifying the baseline, applying workload, triggering controlled faults, observing impact, removing faults, executing recovery, verifying steady state, and saving reports. Topics include time synchronization, barriers, state machines, gates, fault leases, telemetry, RTO/RPO, timeout handling, and pipeline test scenarios.

## 1. Why Orchestrate by Milestones?

A reliability test involves interdependent activities:

1. The environment must be ready before generating workload.
2. Workload must reach baseline state before injecting faults.
3. Telemetry must capture data before, during, and after the fault.
4. Faults must hit the right target at the right time.
5. Faults must be removed or expire before evaluating recovery.
6. Recovery must be confirmed via SLIs, resources, backlogs, and data.
7. Evidence must be collected before cleaning up the environment.

Skipping ordering leads to false conclusions. For instance, latency rises after fault injection when the baseline was already degraded; or the fault was removed, yet a circuit breaker remains open so recovery has not begun. Milestone orchestration clarifies which states have been achieved and which remain pending.

## 2. Stages of an Experiment

A general workflow can be divided into:

| Stage | Goal | Transition Condition |
|---|---|---|
| Prepare | Create session, verify targets, quotas, and permissions | All resources identified and ready |
| Warm-up | Stabilize caches, pools, and background tasks | Startup complete, no abnormal warm-up transients |
| Baseline | Measure normal behavior under representative load | SLIs and baseline metrics within acceptable bounds |
| Fault setup | Configure fault plan, scope, and expiry | Fault controller confirms target and policy |
| Fault active | Inject fault at planned intensity/duration | Impact and telemetry observed |
| Fault removal | Remove fault or wait for lease expiry | Target confirms fault no longer active |
| Recovery | Allow system to recover per policy | Recovery gates pass |
| Steady-state verify | Sustain workload and confirm stability | Gates hold over defined window |
| Evidence and cleanup | Store results, reconcile, and reclaim resources | Evidence saved and cleanup verified |

Not every test needs every stage. However, whenever a stage is omitted, the rationale and impact on conclusions must be recorded.

## 3. Using a State Machine Instead of Ad-Hoc Command Sequences

Workflows should have explicit states. Each state defines permitted actions, transition conditions, and error handling.

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> BaselineRunning
    BaselineRunning --> BaselineQualified
    BaselineQualified --> FaultArmed
    FaultArmed --> FaultActive
    FaultActive --> FaultRemoved
    FaultRemoved --> Recovering
    Recovering --> SteadyStateVerifying
    SteadyStateVerifying --> Completed
    BaselineRunning --> Aborted
    FaultArmed --> Aborted
    FaultActive --> Aborted
    Recovering --> Aborted
    SteadyStateVerifying --> Aborted
    Completed --> [*]
    Aborted --> [*]
~~~

States such as `Failed`, `TimedOut`, or `NeedsOperator` can be added depending on the platform. Avoid using a single generic boolean flag like `done` to represent multiple distinct meanings.

### 3.1. Persisting Durable State

If the orchestrator restarts mid-experiment, the workflow must know which steps completed. Persist state, timestamps, operation IDs, fault lease IDs, and checkpoints in durable storage. Never rely solely on in-memory runner variables if jobs can be rescheduled or retried.

### 3.2. Atomic State Transitions

Only one controller should own state transition authority. Use versioned compare-and-set or fenced locks so two workers cannot trigger or remove faults concurrently. Every transition records actor, timestamp, and reason.

## 4. Experiment Identity and Time Synchronization

Every component must share a single experiment ID linking workload, fault controller, application, and telemetry. Generate the ID once and propagate it through the entire workflow.

Execution records must contain:

- Experiment ID and attempt ID.
- Commit, build, image digest, and configuration.
- Environment, region, cluster, and target resources.
- Workload profile, seed, and data version.
- Fault plan ID and fault lease ID.
- Controlling user or service account.
- Timestamps for every transition.
- Results of every gate and evidence links.

### 4.1. Wall Clock vs. Monotonic Clock

Wall clocks are useful for correlating logs across machines, though they can skew or jump. Monotonic clocks suit measuring durations within a single process. When measuring intervals across distributed systems, synchronize clocks and record timestamp sources.

### 4.2. Naming Milestones Explicitly

Never reuse a single `started` timestamp for job start, workload start, and fault start. Separate the markers:

- `T_prepare`
- `T_baseline_start`
- `T_baseline_qualified`
- `T_fault_armed`
- `T_fault_active`
- `T_fault_removed`
- `T_recovery_start`
- `T_service_restored`
- `T_steady`
- `T_cleanup_complete`

Record both event time and ingestion time if telemetry may arrive delayed.

## 5. Verifying the Environment Before Measuring

Before baseline, the workflow must verify:

- Correct environment, namespace, cluster, and dependencies.
- Correct application version, schema, and configuration.
- Sufficient CPU, memory, storage, connection, and network quotas.
- Operational workload generator and telemetry collector.
- No leftover fault rules from prior experiments.
- Seed data and fixtures pass invariants.
- Fault controller is scoped strictly to identified targets.
- Global deadline and stop conditions are set.

If an environment has unplanned deployments, backups, or maintenance, the baseline may be unrepresentative. The workflow must check maintenance windows or log background events to decide whether to proceed or abort.

## 6. Pre-Baseline Warm-Up

Warm-up separates startup overhead from steady-state behavior. Caches may need working-set population; connection pools need established connections; JVM or runtimes need JIT optimization; consumers need partition assignments completed.

Warm-up needs:

- A lighter load or dedicated warm-up profile.
- Maximum duration.
- QPS and concurrency caps.
- Metric-based completion criteria.
- Timeouts and behavior upon failure to converge.

Do not begin the baseline merely because a warm-up timer elapsed. If cache hit ratio is still climbing rapidly or pool wait times remain elevated, the baseline state is not yet stable. Conversely, avoid warming up so long that you mask startup or recovery bugs the test intends to measure.

## 7. Defining a Comparable Baseline

A baseline is the pre-fault reference interval measured under recorded workload and environmental conditions. A useful baseline specifies:

- Arrival rate, concurrency, and operation mix.
- Data mix, payload sizes, and tenant distribution.
- Warm-up duration and baseline window.
- Versions, topology, and resource limits.
- Primary SLIs and guardrail metrics.
- Minimum sample count.
- Which metrics are aggregated by percentile, rate, or gauge.

| Category | Baseline Examples |
|---|---|
| SLI | Success rate, timeout rate, p95/p99 latency |
| Throughput | Offered, accepted, and completed operations/second |
| Queue | Depth, oldest age, ingress, and completion rate |
| Dependency | Latency, error rate, connection/pool wait |
| Resource | CPU, memory, GC, disk, I/O, and network |
| Data | Replication lag, pending transactions, consistency checks |

A baseline is not a single scalar. Store time series or summaries rich enough to compare against matching post-fault windows.

### 7.1. Baseline Must Pass Its Gate

If error rate or latency already breaches targets before the fault, do not inject the fault and blame all degradation on it. Abort the experiment, fix the environment, or explicitly mark the baseline failed and use the run solely for investigation.

### 7.2. Comparing Under Equal Conditions

When comparing baseline with fault/recovery, maintain equivalent workload profiles and operation mixes. If arrival rate shifts, report the difference and normalize where appropriate. Do not compare p99 across two windows with vastly different sample counts without stating limitations.

## 8. Baseline Window and Stability Criteria

Pick a window long enough for adequate sample counts and relevant cycles. Too short a window captures random spikes; too long mixes distinct system states.

A baseline gate can require:

- SLIs stay within target across multiple consecutive windows.
- Throughput matches target workload.
- Queues show no upward accumulation trend.
- Resource usage retains headroom.
- Dependency latency/errors are stable.
- Telemetry freshness and sample counts meet minimums.

Thresholds must be defined prior to running. Never tune gates after seeing results to force a baseline to pass.

## 9. Preparing a Bounded Fault Plan

A fault plan specifies exactly what fault will be injected:

- Fault type: latency, errors, packet loss, process kill, dependency outage, resource pressure, or data delay.
- Target: service, pod, node, dependency, route, or namespace.
- Scope: fraction of instances, requests, partitions, or traffic.
- Intensity: delay amount, error rate, bandwidth cap, or instance count.
- Duration and expiry.
- Start condition and stop condition.
- Rollback/removal action.
- Owner and approval.

The fault plan must be validated before arming. Verify targets match the session and environment. If targets are ambiguous or could exceed blast radius, halt the workflow.

### 9.1. Fault Leases and Auto-Expiration

Faults should have leases or TTLs so they auto-expire if the controller loses connectivity. Leases do not replace active fault removal, but reduce the risk of forgotten faults. Record fault ID, expiry, and removal status.

### 9.2. Idempotency of Fault Actions

Arm, inspect, and remove actions should accept operation IDs. If an arm command times out, the controller must query state before retrying. If remove is called twice, the operation must be safe or return already-removed.

## 10. Barrier Between Baseline and Fault

A barrier ensures all prerequisites hold before the next phase begins. For example, faults trigger only when:

- Baseline is qualified.
- Workload generator is running at target profile.
- Metrics and logs report fresh data.
- Fault targets are verified.
- Stop controller is ready.
- Authorized user or service account approved.

Barriers have timeouts. If conditions are not met in time, the experiment transitions to `TimedOut` or `Aborted` rather than bypassing the gate.

A good barrier reports specific failure reasons: insufficient samples, target unready, stale telemetry, or baseline threshold breach. This distinguishes product bugs from orchestration errors.

## 11. Activating Faults and Verifying Effective Impact

A successful fault command response does not prove the fault took effect. After arming, the workflow must verify:

- Fault controller reports active.
- Target and scope match.
- Metrics on the target shift as expected for the fault.
- No out-of-scope impact occurred.
- Start timestamp is recorded.
- Fault lease and expiry are tracked.

For example, when injecting 300 ms latency on a dependency, inspect traces or metrics at that exact dependency to confirm latency increased. Seeing only API p99 rise without evidence the fault reached the target is insufficient to conclude the experiment executed properly.

### 11.1. Intentional Fault Propagation

A dependency fault can alter caller services, queues, and resources. Document expected relationships before running. Observe both target metrics and downstream metrics to trace propagation.

### 11.2. Do Not Escalate Intensity Unplanned

If a mild fault yields too weak a signal, do not increase intensity inside the same run without updating the fault plan and approvals. Terminate, analyze, and run a new attempt with an explicit configuration.

## 12. Observing During the Fault Window

During the fault window, hold workload steady and monitor across layers:

| Layer | Signals |
|---|---|
| User | Success/error/timeout rates, latency percentiles |
| Application | Thread/worker saturation, exceptions, retries, circuit breakers |
| Queue | Ingress/completion, depth, oldest age, dead-letter |
| Dependency | Latency, throttling, connections, pool wait, availability |
| Resource | CPU, memory, GC, disk, I/O, network |
| Data | Replication lag, transaction states, versions, invariants |
| Orchestration | Fault active, target scope, lease, rollout/scaling events |

Collect metrics at fine enough resolution to capture short faults. Keep raw data alongside moving averages or aggregations. Tag logs, traces, and reports with the experiment ID so runs do not mix.

### 12.1. Verifying Telemetry Health

A collector outage can make metrics disappear right during a fault. Monitor scrape freshness, dropped samples, log ingestion lag, and trace sampling. If critical data is lost, mark evidence incomplete rather than concluding zero impact.

### 12.2. Comparing Against Baseline

Measure deltas in latency, error rate, throughput, and resources against the matching-workload baseline. Record both absolute values and percentage changes. Small percentage increases matter when metrics sit near SLO boundaries.

## 13. Ending Faults and Confirming Removal

When the fault window ends, the workflow must remove the fault or confirm lease expiry. Then inspect targets:

- Fault controller no longer reports active.
- Network rules, proxy rules, or process states match expected baseline.
- Dependency health is confirmed independently.
- No lingering retries or fault-injection jobs remain running.
- No residual fault rules sit on secondary targets.

Do not start measuring recovery before confirming the fault stopped. If the fault stays active, recovery time becomes meaningless.

If removal times out, query fault state by ID. Never retry removal blindly forever or ignore unknown states. When removal cannot be verified, transition to `NeedsOperator` or `Aborted` and keep the environment safe.

## 14. Orchestrating the Recovery Phase

Recovery is not a single event. After fault removal, the system may need to:

- Restore dependencies or replicas.
- Close circuit breakers per policy.
- Reconnect pools and consumers.
- Drain backlogs.
- Retry remaining valid operations.
- Reconcile pending/unknown transactions.
- Warm caches and restore capacity.
- Ramp traffic back up gradually.

Workflows should break recovery into gated milestones. Never dump full traffic and batch jobs back immediately the moment a dependency reports healthy.

### 14.1. Layered Recovery Gates

| Gate | Example Criteria |
|---|---|
| Fault removed | Fault no longer active at target |
| Dependency recovered | Health, latency, and error rate meet baseline |
| Service restored | Critical path serves within SLI |
| Backlog draining | Completion exceeds ingress and oldest age drops |
| Data reconciled | Transactions, versions, and invariants verified |
| Capacity restored | Pools, caches, workers, and resources have headroom |
| Steady state | SLIs and guardrail metrics stay stable over window |

A gate passes only with evidence. Do not infer dependency recovery from an API returning 200 if that request bypassed the dependency.

## 15. Defining Post-Fault Steady State

Steady state means the system processes representative workloads without lingering degradation or backlog accumulation. Requirements may include:

- Success rate and latency meet SLOs.
- Error/timeout rates return to acceptable ranges.
- Ingress and completion balance out.
- Queue depth and oldest age do not grow unexpectedly.
- Retry rate returns to baseline.
- Dependency latency and pool waits stabilize.
- CPU, memory, disk, and connections retain headroom.
- Replication lag and transaction states meet requirements.
- Telemetry is complete across the verification window.

Sustain workload over a sufficiently long post-check window. A handful of successful requests does not prove steady state. If metrics exhibit seasonality, the window must span relevant operational phases or compare against matching baselines.

## 16. Measuring RTO, RPO, and Recovery Duration

Define markers clearly before running:

- `T_fault_start`: fault begins impacting target.
- `T_fault_end`: fault confirmed removed.
- `T_service_restored`: target capability meets SLI again.
- `T_data_verified`: data and invariants reconciled.
- `T_backlog_recovered`: backlog returns to target threshold.
- `T_steady`: all recovery gates hold steady over the verification window.

Durations:

\[
T_{\text{service recovery}} =
T_{\text{service restored}} - T_{\text{fault start}}
\]

\[
T_{\text{full recovery}} =
T_{\text{steady}} - T_{\text{fault start}}
\]

RTO must tie to committed capabilities. Service recovery and full recovery can be reported separately. RPO is verified via backup/replication watermarks, transaction IDs, or log sequences—not inferred solely from fault duration.

If unknown transactions or missing data exist, document scope and reconciliation method. Never mark recovery complete on availability alone without verifying data integrity.

## 17. Handling Timeouts, Cancellation, and Runner Failures

Orchestrators can time out while fault controllers or workloads keep running. Every action with side effects needs an operation ID and queryable status.

When a workflow is canceled:

1. Transition session to cancellation-requested state.
2. Block creation of new faults.
3. Remove active faults or let leases expire per policy.
4. Stop workload generators cleanly.
5. Collect evidence up to the stop point.
6. Mark result incomplete/aborted.
7. Clean up resources after confirming faults are safe.

If a runner dies outright, a watchdog or janitor must detect expired leases and reclaim faults/resources. Never rely on `finally` blocks as the sole cleanup mechanism.

### 17.1. No Blind Retries

A timeout does not prove an action did not run. Query operation status, resource state, and audit events before resending arm, remove, failover, or restore commands.

### 17.2. Separating Test Outcomes from Orchestration Outcomes

An experiment might uncover a product bug while the workflow errors during evidence collection. Reports should separate:

- Product outcome: pass/fail per SLIs and invariants.
- Experiment validity: whether baseline/fault/telemetry were valid.
- Orchestration outcome: whether the workflow completed or aborted.
- Evidence completeness: whether sufficient data exists to conclude.

Never collapse all layers into one "pass" if any layer failed.

## 18. Sample Orchestration Scenario

Example testing dependency timeout in an order-processing service:

### 18.1. Prepare

- Create experiment ID and dedicated namespace.
- Verify build, config, dataset, and workload profile.
- Verify fault target is the dependency sandbox.
- Check telemetry collector and stop controller.

### 18.2. Baseline

- Warm up until caches/pools stabilize.
- Run 100 operations/second during the baseline window.
- Confirm success rate, p95/p99, queues, and dependency latency pass gates.
- Save baseline summary and raw time series.

### 18.3. Fault

- Arm a 300 ms latency fault on the dependency sandbox for 90 seconds.
- Verify fault active on the right target.
- Hold workload unchanged.
- Observe timeouts, retries, circuit breakers, queues, and resources.
- Abort early if stop thresholds breach.

### 18.4. Recovery

- Remove fault and verify target returns to normal.
- Track dependency latency and circuit breaker closure.
- Allow queue to drain within quotas.
- Reconcile operation IDs to ensure no duplicate orders.
- Confirm SLIs and resources remain stable through the post-check window.

### 18.5. Conclusion

Record recovery duration, backlog drain time, SLI deltas, retry amplification, data invariant outcomes, and any telemetry gaps. If the fault was unverified or the baseline failed, mark the experiment `invalid` rather than `pass`.

## 19. Organizing Workflows in CI

Pipelines can model stages as dependent jobs:

~~~yaml
jobs:
  prepare:
    steps:
      - create-session
      - validate-target
      - start-observability
  baseline:
    needs: prepare
    steps:
      - warm-up
      - run-baseline
      - evaluate-baseline-gates
  fault:
    needs: baseline
    steps:
      - validate-fault-plan
      - arm-fault
      - verify-fault-active
      - observe-fault-window
  recovery:
    needs: fault
    steps:
      - remove-fault
      - verify-fault-removed
      - run-recovery
      - evaluate-steady-state
  evidence:
    if: always()
    steps:
      - collect-timeline
      - export-metrics-and-logs
      - write-experiment-report
      - cleanup-session
~~~

This is an illustrative workflow diagram, not syntax for any specific CI provider. In real implementations, ensure recovery and cleanup still execute if the fault job fails or is canceled; if the pipeline engine lacks suitable conditional support, use an independent watchdog or controller.

### 19.1. Inter-Job Gates

The baseline job succeeds only if baseline gates pass. The fault job may run only when `BaselineQualified` state and valid approvals exist. The recovery job completes only once fault removal is confirmed.

### 19.2. Overall Time Limits

Set timeouts for each stage and for the full experiment. Overall timeout must allow for recovery and evidence collection. Never set a total job timeout shorter than the committed maximum recovery duration.

## 20. Evidence and Reporting

An experiment report should include:

- Experiment/session ID, attempt, and commit.
- Environment, targets, versions, and configuration.
- Workload profile, seed, warm-up, and baseline window.
- Baseline gate results.
- Fault plan, target, intensity, start/end times, and removal confirmation.
- Event timeline and operation IDs.
- SLIs/metrics before, during, and after the fault.
- Recovery gate results and steady-state window.
- RTO/RPO or recovery durations per definition.
- Data reconciliation and invariant results.
- Stop/abort decisions and reasons.
- Telemetry gaps, measurement limits, and uncertainty.

Save queries, dashboard references, or raw data sufficient to recalculate results. Screenshots are supplemental only; they cannot replace verifiable timestamps, labels, and queries.

### 20.1. Protecting Evidence

Never store secrets, tokens, or sensitive payloads in artifacts. Scope report read access to the project and retention policy. Upload evidence before cleanup if ephemeral environments will be deleted.

## 21. Orchestration Test Scenarios

| Scenario | Situation | What to Verify |
|---|---|---|
| Unstable baseline | SLIs fluctuate before fault | Fault is not armed when baseline gate fails |
| Delayed telemetry | Collector ingests late | Gates rely on freshness and event time |
| Fault arm timeout | Controller received command, client timed out | Query operation before retrying |
| Wrong fault target | Target ID outside session | Workflow fails closed |
| Fault lease expired | Controller loses connectivity | Fault auto-expires and is verified |
| Fault remove timeout | Unclear whether fault was removed | Do not start recovery timing while status is unknown |
| Runner canceled | CI job stopped mid-fault | Watchdog removes fault and records aborted |
| Prolonged recovery | Backlog not drained yet | Do not mark steady state prematurely |
| Data reconciliation fail | Unknown transactions exist | Recovery cannot be marked completed |
| Missing metrics | An SLI lacks data | Evidence incomplete, do not infer pass |
| Duplicate orchestrator | Two workers drive concurrently | State transitions and fencing prevent duplicate actions |
| Retry storm on recovery | Clients retry in lockstep | Backoff/jitter and recovery gates protect dependencies |

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Triggering fault right after load starts | Insufficient baseline samples | Baseline gates and barriers |
| Using only timers to end warm-up | System may still be stabilizing | Metric-based gates |
| Skipping fault-active verification | Unknown if fault had effect | Check controller and target telemetry |
| Timing recovery before fault removal | Skewed recovery duration | Confirm fault removal |
| Ending on first successful request | Misses backlog and data integrity | Define layered recovery gates |
| Retrying timed-out actions without querying state | Duplicate side effects or faults | Operation IDs and reconciliation |
| No leases | Faults can be abandoned active | TTL/leases and watchdogs |
| Saving only dashboard screenshots | Conclusions cannot be reproduced | Save raw data, queries, and timelines |
| Merging product fail with orchestration fail | Unclear which layer failed | Separate outcomes and validity |
| Allowing gate edits after viewing results | Loss of objectivity | Version thresholds pre-run |
| Cleaning up before exporting evidence | Loses investigation data | Evidence stage before cleanup |
| Dropping background load during recovery | Misses real serving capacity | Maintain representative profile |

## 23. Pre-Conclusion Checklist

- [ ] Experiment ID, attempt, and targets are uniquely identified.
- [ ] State machine and transition ownership are defined.
- [ ] Environment, versions, quotas, and data are validated.
- [ ] Warm-up uses metric gates rather than timers alone.
- [ ] Baseline window, workload, and sample counts are recorded.
- [ ] Baseline gate passes before arming faults.
- [ ] Fault plan specifies scope, intensity, duration, lease, and stop conditions.
- [ ] Fault targets and active state are verified.
- [ ] Telemetry is complete before, during, and after the fault.
- [ ] Fault removal is confirmed before measuring recovery.
- [ ] Recovery gates cover SLIs, backlogs, dependencies, resources, and data.
- [ ] Steady state holds across the post-check window.
- [ ] RTO/RPO are calculated from explicit markers and watermarks.
- [ ] Timeouts, cancellation, and runner failures follow safe procedures.
- [ ] Evidence is saved before cleanup and queryable by experiment ID.
- [ ] Product outcome, experiment validity, and orchestration outcome are reported separately.

Orchestrating baseline, fault, observability, and recovery milestones turns a sequence of test actions into an explainable, reproducible experiment. Baselines must pass before injecting faults; faults must be verified at exact targets; fault removal must be confirmed before timing recovery; and steady state must be proven via SLIs, backlogs, resources, and data integrity. When every stage has gates, timeouts, operation IDs, and dedicated evidence, CI can run reliability tests repeatably, catch orchestration bugs, and provide trustworthy recovery metrics.
