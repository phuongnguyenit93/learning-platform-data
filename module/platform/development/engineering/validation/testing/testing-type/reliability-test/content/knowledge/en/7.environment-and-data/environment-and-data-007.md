# Checking Readiness, Capacity, and Observability Before Starting

## Lesson Objectives

A reliability test produces trustworthy results only when the environment is ready, has sufficient capacity to drive load, and captures necessary evidence. If the environment is unstable, the load generator is bottlenecked, test data is in the wrong state, or telemetry is missing, results may reflect test-harness issues rather than system defects.

Before running fault injection, soak tests, overload tests, or failover tests, teams must execute a readiness check with explicit criteria. This step confirms that the environment, dependencies, data, capacity, monitoring mechanisms, and stop procedures all meet defined conditions.

After this lesson, you will be able to:

- Distinguish environment readiness from process liveness and functional availability.
- Build a preflight checklist covering application, dependencies, networking, data, and infrastructure.
- Estimate capacity required for workload, fault windows, and recovery windows.
- Verify that the load generator does not become a measurement bottleneck.
- Confirm metrics, logs, traces, dashboards, alerts, and time synchronization before starting.
- Establish go/no-go gates, stop thresholds, and safe recovery procedures.

## 1. What Does Readiness Mean?

Readiness is the state in which an environment and required components satisfy conditions to execute a specific task. In reliability testing, the question is not just "is the service running?" but "is the service in condition to begin the exact test, drive the intended load, capture outcomes, and recover safely?"

Three common concepts must be distinguished:

- **Liveness:** whether a process is alive and able to keep running. Liveness probes usually detect hung processes needing restart.
- **Readiness:** whether an instance is ready to accept traffic in its current role. Readiness may depend on completed initialization, valid configuration, or essential dependencies being ready.
- **Functional availability:** whether users can complete an end-to-end business function per defined criteria.

A process may pass liveness while failing readiness because data loading is incomplete or a mandatory dependency is unreachable. An instance may report green readiness while business functions still fail due to logic, permissions, or bad data. Therefore, preflight must combine infrastructure checks, health endpoints, and end-to-end test transactions.

### 1.1. Readiness Depends on the Test Objective

Readiness criteria vary by test type:

| Test Type | Key Readiness Conditions |
|---|---|
| Load/overload test | Application stable, capacity and load generator calibrated, representative workload and full telemetry |
| Soak test | Steady background load, clear background job schedule, sufficient duration and log/metric storage capacity |
| Fault injection | Injection point defined, scope bounded, baseline passing, and fault-removal mechanism verified |
| Failover | Standby replicas/zones healthy, routing and write permissions correct, data sufficiently synced, end-to-end probe ready |
| Recovery test | Backups/snapshots and reference data ready, RTO/RPO markers clear, reconciliation tools operational |

Do not use one generic health check to approve every test type. Define readiness gates tailored to each run's objective, scope, and risk.

## 2. Verifying Environment Scope and Control Permissions

Before inspecting resources, confirm the exact environment and permitted scope. Running a test against the wrong cluster, tenant, or endpoint invalidates results and risks affecting out-of-scope workloads.

### 2.1. Verifying the Environment

Record at minimum:

- Environment name, cluster, region/zone, and namespace or project.
- Application version, image digest, configuration, and schema.
- Replica counts, node pools, CPU/memory limits, and autoscaling policies.
- Endpoints and dependencies the scenario will invoke.
- Datasets or snapshots permitted for use.
- Environment owner and emergency stop authority.

Cross-check these details against the approved plan. If actual versions, scope, or configurations differ from the plan, document the deviation and decide whether to proceed or stop before injecting faults.

### 2.2. Checking Isolation and Blast Radius

Verify requests, data, and fault injection affect only the selected scope. Use test tenants, dedicated namespaces, mock accounts, separate topics, or restorable datasets.

Check indirect connections too: gateways, DNS, identity providers, brokers, databases, storage, and shared services. An environment labeled "test" may still share dependencies or quotas with another environment.

Before starting, answer:

- Can faults spill over to other environments or tenants?
- Can test data be confused with real data?
- Could misconfiguration send load generator traffic to production endpoints?
- Are rate limits, allowlists, or out-of-scope blocks in place?
- Can workloads be stopped and faults removed independently of the component under test?

If scope isolation cannot be demonstrated, do not flip the readiness gate to pass.

### 2.3. Checking Access Permissions

Ensure the test-execution account holds least-privilege permissions required to run scenarios, read telemetry, and restore test data. Verify permission to apply faults, stop workloads, read logs/traces, and run reconciliation.

Do not place secrets in command lines, reports, or public artifacts. Use a secret manager or environment credential provider; record required reference/version IDs without exposing secret values.

## 3. Checking Application and Dependency State

### 3.1. Checking Initialization and Readiness Probes

Confirm instances finished startup steps: loading configs, connecting to databases, registering with service discovery, starting workers, and warming required schemas/caches. Check status per replica rather than relying solely on an aggregated endpoint.

Readiness probes should reflect designed traffic acceptance. Do not tie optional dependencies into readiness if doing so removes the entire service from routing whenever a non-essential feature degrades. Conversely, dependencies mandatory for the flow under test must be verified with appropriate checks.

### 3.2. Checking Direct and Indirect Dependencies

List dependencies on the critical path and verify:

- Connectivity and authentication work.
- Timeouts, deadlines, retries, and connection pools are properly configured.
- Databases can read/write within test data scope.
- Brokers can publish/consume and acknowledge per contract.
- Replicas or standby zones are in an acceptable sync state.
- External services have sufficient quotas and rate limits for planned workload.

A simple ping or TCP connect proves only part of the path. For critical functions, execute end-to-end test transactions/probes using test data to confirm the entire flow operates.

### 3.3. Checking Steady-State Baseline

Before starting, observe a baseline window to confirm error rates, latency, throughput, CPU, memory, queues, and connection pools are not drifting abnormally. Wait for deployments, autoscaling, warm-ups, or migrations to settle.

If the system already shows unexplained alerts, stale backlogs, or high replication lag, assess their impact before starting. Running a new test on an already degraded environment makes separating pre-existing effects from injected-fault effects difficult.

## 4. Assessing System Capacity

Capacity is the ability to accept and complete work within resource limits and defined SLOs. Do not check only CPU or replica counts; evaluate potential bottlenecks at every tier.

### 4.1. Limits to Inspect

| Resource | Readiness Question | Signs of Exhaustion |
|---|---|---|
| CPU | Is there enough headroom for background load and faults? | CPU throttling, growing run queues, rising latency |
| Memory | Is there enough memory for heap, caches, and buffers? | Long GC pauses, paging, OOM, or restarts |
| Connections | Are pools and connection limits sufficient for planned concurrency? | Connection wait times, connection refused, pool exhaustion |
| Workers/threads | Are there enough workers for processing times and concurrency? | Worker wait queues, task starvation |
| Disk/storage | Do IOPS, throughput, capacity, and latency meet demand? | I/O wait, write latency, nearly full volumes |
| Network | Are bandwidth, packet rate, and connection limits sufficient? | Packet drops, retransmissions, saturation |
| Queue/broker | Are capacity, partitions, and consumer speed sufficient? | Growing backlog, high message age, quota hits |
| Database | Do connections, CPU, IOPS, locks, and replication have headroom? | Slow queries, lock waits, replication lag |
| API quotas/providers | Are request quotas and burst limits sufficient? | 429s, throttling, quota exhaustion |

### 4.2. Estimating Load and Concurrency

Little's Law can estimate average concurrent requests in steady state:

\[
L = \lambda W
\]

Where `L` is the average number of requests inside the system, `λ` is the arrival rate, and `W` is the average time a request spends in the system.

For example, at 250 requests/second with an average processing time of 0.4 seconds, average concurrency is roughly 100. When latency rises to 1.2 seconds at constant arrival rate, concurrency can rise to around 300. Pools and workers must be sized for degraded states, not just baseline.

This is a steady-state estimate. If arrival rate exceeds completion rate, backlogs keep growing and the formula no longer captures overload dynamics. Measure actual queue depth and drain rates.

### 4.3. Capacity Headroom

Headroom is remaining capacity after serving current load. An environment barely handling normal workload may run out of capacity when one replica stops or a dependency slows down.

When evaluating headroom, account for:

- Expected load during the fault window.
- Remaining capacity upon losing a node, replica, or zone.
- Overhead from retries, reconnects, replication, and failover.
- Resources needed to drain backlogs after fault removal.
- Load from telemetry agents, log shippers, and load generators.
- Quota or burst limits of external dependencies.

No single headroom percentage fits every system. Thresholds must reflect SLOs, load patterns, scaling times, and selected component-loss scenarios.

### 4.4. Checking Autoscaling

If autoscaling participates in the test, record min/max replicas, trigger metrics, scale-up/scale-down times, cooldowns, and node quotas. Verify the system has sufficient capacity while the autoscaler reacts.

Do not assume autoscaling solves overload instantaneously. If a dependency is slow or infrastructure quotas are exhausted, adding replicas can push even more requests onto a weak dependency. Verify scaling policies alongside circuit breakers, backpressure, and concurrency limits.

## 5. Verifying Load Generators and Measurement Paths

Load generators are part of the experimental apparatus. If a generator lacks CPU, network, sockets, or workers, it may fail to drive target load and misrepresent application capacity.

### 5.1. Checking the Generator

Before the official run:

- Confirm the generator runs in the right environment and network.
- Check CPU, memory, network throughput, sockets, and file descriptor limits.
- Verify worker, thread, connection, and concurrency settings can reach targets.
- Check whether the generator maintains stable request rates when responses slow down.
- Synchronize clocks and confirm timestamps are recorded accurately.
- Verify the generator records requests sent, completed, failed, timed out, and latency.

Run a fault-free calibration check to measure the maximum stable load the generator can sustain. Generator capacity needs headroom above target load; if the generator saturates before the application, results cannot represent application capacity.

### 5.2. Open-Loop vs. Closed-Loop Workloads

With closed-loop workloads, the generator sends the next request only after the previous finishes. When the server slows down, send rates drop automatically, potentially hiding overload and causing coordinated omission.

With open-loop workloads, the generator maintains the scheduled arrival rate regardless of response times. This suits observing systems where arrival rates do not fall with latency, though the generator must schedule and track delayed or missed requests properly.

Choose the workload model matching the real behavior to simulate and document it in the plan. If using tools with coordinated-omission correction, record configurations and how latency histograms are interpreted.

### 5.3. Checking Network Paths

Ensure the path from generator to system is not unintentionally throttled by VPNs, proxies, NATs, firewalls, or shared bandwidth. If measuring user-facing latency, place the generator at a representative network location. If measuring internal capacity, separate network-path effects from application processing time.

Do not overlook connection reuse limits, TLS handshakes, and DNS lookups. These factors can shift latency and load if the generator opens a new connection per request.

## 6. Test Data Readiness

Data is part of environment conditions. Overly small datasets, unrepresentative distributions, or uncontrolled initial states can alter cache hit rates, query plans, lock contention, and test outcomes.

### 6.1. Verifying Datasets

Record:

- Dataset ID or snapshot ID and schema version.
- Record counts, data sizes, and distributions of key values.
- Seed or generation workflow if using synthetic data.
- Initial state of transactions, queues, caches, and replicas.
- Keys or operation IDs used for reconciliation.
- Data ownership and usage constraints.

Datasets must be large enough to exhibit meaningful query and storage behavior. Test data should use synthetic identifiers; do not copy personal data or secrets into test environments without approved protection procedures.

### 6.2. Pre-Run Integrity Checks

Run baseline checks:

- Primary and unique keys contain no unexpected duplicates.
- Referential relationships are valid.
- Record counts and reference totals match the snapshot.
- No leftover messages from previous runs exist if the test requires empty queues.
- No dangling transactions or unexpected locks remain.
- Replicas and read models are in an appropriate sync state.

For recovery tests, save checkpoints or checksums prior to fault injection to compare after recovery.

### 6.3. Caches and Warm/Cold States

Warm and cold caches can produce vastly different latencies. Specify which state the test requires, how it is prepared, and how it is confirmed. Do not clear or warm caches haphazardly between runs, as that alters test conditions.

When testing cache failure tolerance, define fallbacks upon cache loss, authoritative data sources, and data staleness limits. Post-test, verify caches rebuild or invalidate properly.

### 6.4. Reset and Cleanup Plans

Before running, specify which data will be created, updated, or deleted. Have a reset or snapshot-recreation procedure so each run begins from an equivalent state. Cleanup must avoid deleting out-of-scope data and emit verification logs.

Do not reset data immediately when a fault ends before collecting recovery evidence. Reconcile first, save artifacts, and confirm final states; then execute planned cleanup.

## 7. Observability Readiness

A test cannot be evaluated thoroughly if the system fails to record what happened. Observability readiness confirms metrics, logs, traces, dashboards, alerts, and timestamps are ready before faults start.

### 7.1. Metrics

At minimum, capture metrics for:

- Availability over time or per request.
- Request rate, completed throughput, and in-flight requests.
- p50, p95, p99 latency and timeout/error rates.
- CPU, memory, disk, network, and throttling.
- Connection/worker pool utilization and resource wait times.
- Queue depth, message age, consumer lag, and dead-letter counts.
- Retry rates, circuit breaker states, and replication lag.
- Missing/duplicate operation counts and reconciliation results where automatically measurable.

Verify metrics update at expected intervals, carry proper breakdown labels, and have no data gaps. Metrics sampled at long intervals can miss short faults.

### 7.2. Logs

Logs need timestamps, service, instance, severity, run ID, and relevant correlation/operation IDs. For fault injection, record target, intensity, trigger, effective start time, and removal time.

Check log shippers, retention, quotas, and queryability. If logs are sampled or filtered, document the policy so readers understand evidence limits. Never log secrets, tokens, or sensitive payloads.

### 7.3. Distributed Tracing

Traces follow requests across dependencies to spot slow or failing spans. Before starting, verify trace context propagation across HTTP/gRPC, message headers, and asynchronous workers.

Verify sampling rates suffice to observe the scenario, especially for errored or slow requests. Low random sampling can cause short runs to miss critical traces. Consider tail-based sampling or retaining error traces per platform policy.

### 7.4. Dashboards and Alerts

Dashboards should offer overall views and breakdowns by service, endpoint, region, tenant, or key dependency. Open dashboards pre-test to confirm live updates.

Verify alerts by checking rules, thresholds, routing, and recipients in the test environment. If generating a test signal, use a pre-designed safe event; never generate out-of-scope load or faults solely to test alerting.

An alert is useful only when it reaches the right channel within acceptable time. Record the delay from metric threshold breach to alert firing and visibility.

### 7.5. Time Synchronization

Components need synchronized time sources to order events accurately. Check NTP or equivalent sync mechanisms, enforce unified time zones, and record clock skew if present.

Use monotonic clocks to measure durations within a single process; use synchronized wall-clock timestamps to correlate logs across hosts. Clock drift can corrupt RTO calculations or fault/alert ordering.

## 8. Checking Stop and Recovery Procedures Before Starting

A fault test is ready only when the team knows how to stop it and restore the environment. Do not wait until the system degrades to hunt for stop commands or rollback permissions.

### 8.1. Stop Conditions

Pre-define stop thresholds, such as:

- Error rate or latency exceeds safe limits.
- Queue depth, message age, or pool utilization rises to levels risking prolonged outage.
- CPU, memory, disk, or network hits operational limits.
- Fault spills beyond the approved blast radius.
- Signs of data loss, duplicate writes, or split-brain appear.
- Essential telemetry drops, preventing test control.
- Maximum duration or RTO limit is reached.

Thresholds must reflect the specific environment and SLOs, not copied mechanically from examples. Document who holds stop authority and whether stop controls operate independently of the component under test.

### 8.2. Verifying Rollback and Recovery Paths

Before starting, confirm:

- Faults can be removed or original configs restored.
- Routing or failover controls are accessible when needed.
- Backups/snapshots or recreatable test data exist.
- Load generators can be stopped independently of failing APIs.
- Procedures exist for backlog draining, replay, and dead-letters.
- Post-recovery data reconciliation checks are ready.
- Responsible contacts and escalation channels are ready for intervention.

Dry-run stop commands or recovery procedures if feasible without causing out-of-scope failures. A plan existing only on paper has not proved that required access and tools actually work.

### 8.3. Defining Stable Recovery Criteria

Recovery is not merely processes restarting. Define steady recovery state: consecutive passing end-to-end probes, error rate back within thresholds, stabilized latency, drained backlogs, synced replicas, and passing data reconciliation.

Set RTO/RPO targets before running. Record incident start time, stable functional recovery time, and last valid recovered data point to calculate actual results.

## 9. Readiness Gate: Go/No-Go

A consolidated readiness gate helps the owner decide whether to start the run. Each item should carry status, evidence source, owner, and deviation notes.

| Area | GO Condition | Evidence |
|---|---|---|
| Scope | Correct environment, tenant, endpoints, and blast radius | Environment ID, allowlist, fault plan |
| Versions | Application and configs match plan | Commit/image digest, config snapshot |
| Application | Instance readiness passes and end-to-end smoke transaction succeeds | Probes, smoke transaction |
| Dependencies | Mandatory dependencies and connection paths healthy | Health/functional checks, connection tests |
| Capacity | Headroom covers load, faults, and recovery; generator unsaturated | Capacity snapshot, calibration result |
| Workload | Mix, rate, concurrency, and duration verified | Workload config and actual rate check |
| Data | Dataset/snapshot accurate, integral, and resettable/reconcilable | Dataset ID, checksums, reconciliation baseline |
| Observability | Metrics/logs/traces/dashboards/alerts operational | Telemetry samples, dashboards, alert check |
| Time | Timestamps and trace context correlate cleanly | Clock offset check, sample trace |
| Safety | Stop conditions, rollback, owner, and stop authority ready | Runbook, access check, dry-run evidence |
| Recovery | RTO/RPO, backlog drain, and stability criteria defined | Recovery plan and data-check procedure |

Decide **GO** only when all mandatory items pass and deviations have been evaluated. If essential telemetry is missing, scope is unclear, or safe stop controls are absent, choose **NO-GO**, remediate, and rerun preflight.

## 10. Example: Readiness Before an Order Service Failover Test

Suppose the team wants to stop one Order Service replica to test traffic routing to the remaining replica and verify order data.

### 10.1. Preparation

1. Confirm cluster, namespace, and test tenant.
2. Record image digest, config, replica count, and node/zone placement.
3. Check standby replica readiness and capacity to absorb shifted load.
4. Confirm database and broker health, with replication lag within limits.
5. Load test dataset, create operation IDs, and save reference order counts.
6. Calibrate load generator at target request rate.
7. Verify dashboards for availability, p95/p99, error rate, pools, queues, and replica state.
8. Confirm trace context propagates from Gateway through Order Service to database/broker.
9. Verify permissions to stop workload, remove faults, and roll back routing.
10. Run baseline end-to-end transactions and save reconciliation results.

### 10.2. Start Decision

Proceed only when the standby replica is ready, remaining capacity suffices after losing one replica, telemetry is updating live, and the team can stop the fault. If the generator drives only 60% of target request rate, the run is unqualified to evaluate failover under planned load.

### 10.3. Post-Test Evidence

Record fault timestamp, detection, routing shift, sustained end-to-end transaction success, and backlog clearance. Reconcile operation IDs to detect missing/duplicate orders; verify committed data and downstream messages. Compute RTO/RPO per plan definitions.

## 11. Preflight Checklist Template for Run Storage

```yaml
readiness:
  environment:
    correct_target: true
    blast_radius_limited: true
    application_revision_verified: true
    config_snapshot_saved: true
  application:
    instances_ready: true
    end_to_end_smoke_passed: true
    baseline_stable: true
  dependencies:
    required_dependencies_checked: true
    database_read_write_verified: true
    broker_publish_consume_verified: true
    replica_lag_within_limit: true
  capacity:
    target_load: 200rps
    load_generator_calibrated: true
    resource_headroom_verified: true
    queue_and_pool_limits_recorded: true
  data:
    dataset_id: DATASET-REL-TEST-01
    integrity_check_passed: true
    baseline_reconciliation_saved: true
    cleanup_plan_ready: true
  observability:
    metrics_visible: true
    logs_queryable: true
    traces_correlated: true
    dashboards_current: true
    alerts_verified: true
    clock_sync_checked: true
  safety:
    stop_conditions_defined: true
    fault_rollback_verified: true
    load_generator_stop_available: true
    owner_and_escalation_known: true
  recovery:
    rto_target_defined: true
    rpo_target_defined: true
    backlog_reconciliation_ready: true
  decision: GO
```

Values such as `true`, dataset ID, and load in the example illustrate structure only. In actual runs, mark `true` only with verification evidence; if unchecked or inapplicable, record `NOT_CHECKED` or `NOT_APPLICABLE` with rationale. Never pre-set `decision: GO` before completing the gate.

## 12. Common Mistakes

- **Checking only liveness:** process is alive while functions and dependencies are not ready.
- **Only pinging endpoints:** does not prove end-to-end transactions can complete.
- **Failing to verify the exact environment:** load generator may hit the wrong endpoint or tenant.
- **Ignoring shared dependencies:** test environments can still affect another environment's quotas or resources.
- **Checking only CPU:** misses connection pools, workers, disk I/O, queues, quotas, and network saturation.
- **Failing to calibrate load generators:** generator bottlenecks and under-delivers load.
- **Using closed-loop workloads blindly:** send rate drops when the server slows, masking overload symptoms.
- **Using overly small or inconsistent datasets:** caches and query plans do not reflect operations.
- **Not saving data baselines:** makes detecting missing/duplicate records after failover difficult.
- **Failing to verify telemetry before faults:** discovering broken metrics or traces only after an incident begins.
- **Unsynchronized clocks:** breaks event ordering and RTO calculations.
- **Unverified stop mechanisms:** faults can continue even when tests lose control.
- **Marking recovered as soon as processes restart:** overlooks backlogs, consistency, and end-to-end transactions.

## 13. Completion Checklist

- [ ] Target environment, scope, tenant, and blast radius confirmed.
- [ ] Versions, configs, and instance readiness verified.
- [ ] End-to-end functional probes executed on critical paths.
- [ ] Mandatory dependencies, databases, brokers, and replicas verified.
- [ ] CPU, memory, connections, workers, storage, network, queues, and quotas evaluated.
- [ ] Headroom verified for background load, faults, and recovery.
- [ ] Load generator calibrated and workload model confirmed suitable.
- [ ] Datasets, snapshots, integrity, and reset/cleanup plans verified.
- [ ] Metrics, logs, traces, dashboards, alerts, and time sync checked.
- [ ] Stop conditions, stop authority, rollback, and owners defined.
- [ ] Recovery criteria, backlog drain, RTO, and RPO defined.
- [ ] Readiness gate recorded and execution started only after mandatory items pass.

Readiness ensures a test starts with verified environment, load, data, and observability. When teams verify both system and load generator capacity, confirm data and telemetry, and prepare stop and recovery procedures upfront, reliability test outcomes become explainable and dependable.
