# Conducting Failover Drills Under Workload and Reconciling Data

Failover is the process of shifting operations from an active serving component to a standby component when the active one no longer meets operational requirements. A drill validates fault tolerance only if the workload continues throughout failure detection, leadership handoff, and recovery. Halting traffic before triggering failover prevents teams from knowing how many errors real users experience, whether in-flight requests are preserved, or whether the system can accept new work while simultaneously catching up on backlogs.

After failover, an endpoint returning HTTP 200 does not prove data correctness. The newly promoted replica may lack acknowledged writes, events may be replayed, caches/read models may remain stale, or two nodes may simultaneously believe they hold write authority. Therefore, drills must combine **continuous workload**, **transition timing measurements**, **SLI/SLO and RTO/RPO checks**, and **final data reconciliation** against an authoritative source.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on reliability testing via SLIs/SLOs, fault injection, failover, data consistency, and post-incident recovery. It guides how to design a controlled failover drill, gather evidence, and produce verifiable conclusions.

## 1. Objectives of Failover Drills Under Load

A failover drill should simultaneously answer four groups of questions:

1. **Availability:** does the system continue serving critical journeys when a component becomes unavailable?
2. **Recovery:** how long does it take to detect failure, select a replacement, update routing, and restore SLO compliance?
3. **Data correctness:** are ACKed writes preserved per the durability contract; are side effects lost, duplicated, or reordered?
4. **Capacity:** do remaining components handle current workload plus recovery backlogs?

Example hypothesis:

> When the primary database becomes unavailable while an open-loop workload continues at the approved rate, the system promotes an eligible replica to primary, restores the write path within RTO, loses no acknowledged writes beyond RPO, creates no duplicate side effects during client retries, and completes data reconciliation once replication/event pipelines catch up.

Hypotheses must tie to specific topologies and consistency contracts. Surviving one pod loss does not prove zone-loss resilience; failing over one database does not prove the application, broker, and caches all recovered.

## 2. Defining Scope and Failure Domains

Before executing, select the exact component and scope to verify:

- **Process/instance:** a single JVM, container, or application replica.
- **Node/host:** a machine hosting one or more processes.
- **Zone:** an infrastructure failure domain or availability zone.
- **Region:** an entire deployment region, routing, and associated dependencies.
- **Database role:** primary, replica, shard, or cluster endpoint.
- **Broker role:** leader, broker node, partition, or consumer group.
- **Service dependency:** a downstream service or endpoint cluster.

Explicitly record which component fails, which components stay up, where routing shifts, and which dependencies are shared. Never label a process restart as "regional failover." Conclusions must remain strictly bounded to the failure domain actually tested.

### 2.1. Mapping Topology Before Injecting Faults

At minimum, the diagram should depict:

- Instances/replicas and zones/regions.
- Pre-test primary/leader and standby/replica roles.
- Client traffic paths across load balancers, proxies, service discovery, or DNS.
- Connection pools and client-cached endpoints.
- Replication streams, brokers, consumers, and read models.
- Authoritative data stores and idempotency/checkpoint storage.
- Monitoring systems and fault injectors.

The diagram must reflect actual topology at test time. If an autoscaler, orchestrator, or managed service alters nodes/leaders mid-run, record those events on the timeline.

## 3. Defining Consistency and Durability Contracts

Before setting RPO targets or reconciling data, define when a write is considered successful and how the system guarantees its durability.

Explicitly document:

- Where data commits before the API returns success.
- Whether commits confirm at primary, quorum, or durable log.
- Whether replication is synchronous or asynchronous.
- Whether stale reads from replicas are possible, and how read-your-writes is guaranteed.
- Whether events/outbox records publish inside the transaction or via a separate process.
- Which idempotency keys client retries carry.
- Whether consumer ACKs/offsets commit before or after durable side effects.
- Which invariants must hold immediately vs. eventually after failover.

RPO cannot be evaluated without defining acknowledged writes and the authoritative source. Systems using asynchronous replication can carry replication lag; if the primary fails before replicas receive recent commits, those writes may be absent on the new primary. Compare observations against approved contracts rather than labeling any temporarily unseen write as permanent data loss.

## 4. Designing a Workload Sustained Across the Entire Drill

The workload must represent key user journeys and continue across every tested phase. Specify:

- Open-loop vs. closed-loop model.
- Offered arrival rate and achieved throughput.
- Concurrency, connection count, and worker count.
- Read/write mix and operation types.
- Payloads, tenant/key distributions, and data sizes.
- Warm-up, ramp-up, baseline, fault, failover, recovery, and post-recovery durations.
- Timeouts, retries, backoff, jitter, and client deadlines.
- Load generator version, host capacity, scheduling delays, and seed.

Under open-loop, arrival rate does not throttle back when responses slow down, exposing overload and queue buildup. Under closed-loop, throughput depends on response time; as the system slows, the generator sends fewer requests and masks load pressure. If closed-loop is used, state that interpretation limit clearly.

### 4.1. Sustaining Load Through Fault and Recovery

Divide the workload into windows:

1. **Baseline:** steady pre-fault load to establish SLIs and headroom.
2. **Fault onset:** workload continues as the fault is injected.
3. **Failover:** requests keep arriving during detection, election, and routing changes.
4. **Recovery:** workload continues as dependencies reconnect, replicas catch up, and backlogs drain.
5. **Post-recovery:** hold load long enough to catch restart loops, memory leaks, retry storms, or residual lag.

If load must be lowered due to a stop condition, log the exact timestamp and new rate. Do not compare recovery to baseline as though offered rate stayed constant.

## 5. Preparing Data and Operation Identities for Reconciliation

Post-failover reconciliation requires knowing exactly which operations were sent, received, committed, ACKed, and completed. Assign unique IDs per operation rather than relying on aggregate request counts.

A test dataset can record:

| Field | Meaning |
|---|---|
| `test_run_id` | Links all artifacts from this drill |
| `operation_id` | Identifies a unique business intent |
| `idempotency_key` | Recognizes retries of the same intent |
| `request_id` / `trace_id` | Traces individual attempts and spans |
| `commit_id` / transaction ID | Commit evidence at the authoritative source |
| `event_id` | Tracks emitted and processed events |
| `source_version` / sequence | Identifies ordering and applied data point |
| `client_outcome` | Success, timeout, connection reset, or unknown |
| `final_state` | Business state after reconciliation |

A client-side timeout may correspond to a server-side commit whose response was lost. Thus, classifying `unknown` outcomes and reconciling by operation ID before retrying is essential. Retrying without idempotency can create duplicate side effects.

## 6. Pre-Fault Baseline

The baseline supplies comparison anchors and confirms readiness. Before injecting faults:

- Verify topology, leader/primary, and replica health.
- Check replication lag, broker lag, and cache state.
- Run workload until throughput, latency, and resource usage stabilize.
- Record success/error rates, p95/p99, timeouts, retries, and queue depth.
- Record CPU, memory, connection pools, thread pools, and disk/network utilization.
- Establish initial operation ID sets and input checkpoints.
- Verify collectors, clock sources, and fault injectors work.
- Capture a manifest of application, runtime, dependency versions, and effective configurations.

If the baseline already exhibits errors or rising lag, resolve the root cause or record a deviation before proceeding. An unstable baseline undermines attribution of failover impact.

## 7. Injecting Faults and Verifying Actual Impact

The fault plan must specify target, mechanism, duration, intensity, and stop conditions. Examples:

- Kill the primary process or isolate the primary from the network.
- Block client-to-primary paths while keeping replication links or vice versa.
- Take down an availability zone in an authorized drill environment.
- Restart a broker leader or sever consumer connections.
- Cause a dependency to fail or time out.

Never assume a fault occurred solely from injector commands. Gather independent evidence such as process exit events, leader transitions, health state changes, network probes, connection errors, or fault metrics.

| Fault | Minimum Verification |
|---|---|
| Primary process crash | Process/container exit, health state, lifecycle logs |
| Primary network loss | Directional probes, connection errors, routing/flow telemetry |
| Zone outage | Health/routing of instances in that zone and traffic shift |
| Broker leader change | Leader epoch, partition metadata, producer/consumer events |
| Dependency timeout | Caller spans/errors and proxy/dependency metrics |

Record both planned start/end and actual start/end. If the fault impacted only part of the target, bound the report accordingly. An unverified fault renders results `INCONCLUSIVE` for the corresponding hypothesis.

## 8. Measuring Individual Failover Phases

Failover is a sequence of stages. Never collapse everything into "restart time."

1. **Failure detection:** health checks, timeouts, or quorum determine the primary is invalid.
2. **Decision/election:** coordination layer selects a new leader/primary.
3. **Promotion:** the new replica assumes leadership and determines recoverable log/sequence position.
4. **Fencing:** prevents the old primary from accepting writes or traffic.
5. **Discovery/routing:** clients, proxies, DNS, or service registries switch to the new endpoint.
6. **Reconnect:** connection pools open fresh connections; stale ones are evicted.
7. **Readiness:** write/read paths satisfy serving criteria.
8. **Catch-up:** replication, consumers, and read models drain backlogs.
9. **Reconciliation:** verify data and final invariants.

Tracking these milestones exposes bottlenecks. For example, a new leader may be elected quickly while connection pools keep hitting the old endpoint, or the API becomes ready while consumer lag keeps climbing.

## 9. Split-Brain and Post-Failover Fencing

A severe risk is the old primary continuing to accept writes after a new primary promotes. This can occur when network partitions isolate nodes or clients retain stale connections.

Verify:

- A single authority determines the valid leader/primary.
- Epoch/term/generation increases monotonically across failovers.
- Writes from the old leader are rejected once authority transfers.
- Clients stop routing writes to stale endpoints after routing updates.
- Replicas do not self-promote without quorum or safe preconditions.
- Recovery never yields two data sources accepting concurrent writes.

Fencing may rely on leader epochs, lease generations, or monotonically increasing tokens enforced at storage. Changing DNS or endpoints alone is insufficient if the old primary can still write directly to storage.

## 10. Measuring SLIs/SLOs During Failover

Observe SLIs continuously across baseline, impact, failover, recovery, and post-recovery:

| Category | SLI/Metric | Question |
|---|---|---|
| User journey | Success rate, error/timeout rate | How many operations succeed? |
| Latency | p50/p95/p99, timeout duration | How long do tail users wait? |
| Traffic | Offered rate, achieved throughput, dropped requests | Can the system keep up with incoming load? |
| Database | Connection errors, transaction rate, replication lag | When do write/read paths recover? |
| Broker | Consumer lag, oldest message age, redelivery, DLQ | Is the event backlog draining completely? |
| Resources | CPU, memory, pool saturation, queue depth | Do remaining nodes have adequate capacity? |
| Correctness | Missing/duplicate operations, invariant violations | Is final data accurate? |
| Recovery | Time to ready, time to SLO, time to converge | When did the service actually recover? |

SLOs must be locked pre-test, defining population, denominator, time windows, and included requests. A passing health check never replaces user-journey SLIs. Never use averages to mask p99 spikes or brief but severe outages.

## 11. Defining and Measuring RTO

RTO is the maximum acceptable time to restore a service or journey per agreed definitions. Define clear start and end predicates.

For example:

- Start: when the fault causes critical journeys to fall out of SLO.
- End: when journey success rate and latency return to target continuously over a confirmation window.

Report key sub-durations separately:

- `time_to_detect`: fault onset to failure detection.
- `time_to_promote`: detection to new leader/primary readiness.
- `time_to_route`: promotion to successful client traffic shift.
- `time_to_ready`: fault onset to service readiness.
- `time_to_sli_restore`: fault onset until journeys meet SLO again.
- `time_to_converge`: time for replicas/read models to satisfy consistency predicates.
- `time_to_drain`: time for backlogs to return to target levels.

Service RTO commonly maps to `time_to_sli_restore`, though contracts may define otherwise. The report must state exact measurement rules; never report process boot time as RTO while request paths or data remain unrecovered.

## 12. Defining and Evaluating RPO

RPO is the maximum business-tolerable data loss, typically expressed as a pre-incident time window. To evaluate it, determine:

- Which writes were acknowledged to clients.
- Final commit sequence/LSN or transaction ID at the old source.
- Recovery point/sequence of the new primary.
- Replication mode and lag immediately before the fault.
- ACKed operations missing after failover.
- Unknown-outcome operations and how reconciliation resolved them.

Never inspect a replication lag dashboard alone and declare RPO passed. Reconcile operation IDs and commit evidence. If a request timed out client-side after committing server-side, it cannot be classified as a failed write from client responses alone.

With asynchronous replication, some ACKed writes may not have reached replicas. If contracts promise stronger durability than the topology delivers, document the violation clearly. If contracts permit a bounded loss window, measure actual loss and compare against approved RPO.

## 13. Reconciling Data After Failover

Data reconciliation is mandatory to verify failover did not corrupt state. Select the authoritative source, operation identities, and invariants before running.

### 13.1. Classifying Operations

Classify each operation by evidence:

| Status | Meaning | Handling |
|---|---|---|
| Confirmed committed | Commit evidence exists in authoritative source | Must exist in recovered state per durability contract |
| Confirmed rejected | Rejection evidence prior to commit | Must produce zero side effects |
| Client timeout / unknown | Client unaware of final outcome | Query operation/idempotency key before retrying |
| In-flight at fault | Processing when fault struck | Check rollback/commit and replay semantics |
| Event published, consumer pending | Event durable but processing incomplete | Must replay/drain into exactly one business effect |
| Dead-lettered | Event routed to DLQ | Record explicitly and process per recovery policy |

### 13.2. Final Invariants

Example invariants:

- All ACKed writes per durability contract are preserved.
- Zero operation IDs are lost or applied twice.
- Idempotency keys for one intent produce at most one side effect.
- Ledger debits/credits balance.
- Inventory/reservations never go negative or violate business rules.
- Versions never regress post-failover.
- Zero ACKed events are lost between producer and consumer.
- Read replicas/caches/search projections converge within freshness bounds.
- Tenant/authorization scopes never mix.

Do not compare total row counts alone. One missing record plus one duplicate record yields the same count. Use ID sets, transaction ledgers, sequences, logical checksums, or partitioned aggregates to expose discrepancies.

### 13.3. Resolving Unknown States

When clients time out right during failover, operations may or may not have committed. Never retry with a new operation ID. Look up via idempotency key or operation ID, check the authoritative source, and retry only per contract. Reports must state remaining unknown counts and reconciliation outcomes.

## 14. Reconciling Replication, Events, and Read Models

Failover often impacts multiple data pipelines simultaneously:

- Database replication may need to catch up or resynchronize.
- Broker partitions may change leaders and rebalance consumer groups.
- Consumers may replay un-ACKed messages.
- Caches may hold entries from the old primary.
- Search indexes/read models may lag or receive duplicate events.
- Outboxes/inboxes may accumulate pending records.

For each pipeline, capture sequences/offsets/watermarks before and after failover. A healthy consumer does not prove backlogs finished processing; zero queue depth is insufficient if events were dead-lettered or dropped. Reconcile event IDs and business operation IDs.

Where eventual consistency is permitted, define convergence predicates and deadlines. Do not mark the entire test `PASS` right when the write path recovers if read models or invariants have not converged yet.

## 15. Workload and Backlog During Recovery

After failover, the replacement component often handles multiple concurrent demands:

- Fresh client requests.
- Client or upstream retries.
- In-flight transactions/events interrupted by the fault.
- Replication catch-up.
- Consumer backlogs and redeliveries.
- Cache warming and background reconciliation.

These streams compete for CPU, memory, connections, disk, and network. A new primary may start cleanly yet lack capacity to serve live traffic plus catch-up backlog simultaneously.

Measure:

- Backlog size and oldest item age.
- Arrival rate vs. processing/drain rate.
- Consumer concurrency and database pool wait times.
- Replication lag over time.
- Retry rates and duplicate deliveries.
- CPU/memory/IO headroom on surviving components.
- When backlog starts shrinking and when it reaches target levels.

If drain rate lags behind new arrival rate, backlogs will never clear. Record capacity limits and verify admission control, rate limiting, or worker scaling prevents runaway recovery times.

## 16. End-to-End Drill Procedure

A runbook-ready workflow:

1. **Approve scope:** confirm environment, failure domain, target, and stop conditions.
2. **Lock contracts:** record consistency, durability, SLIs/SLOs, RTO/RPO, and invariants.
3. **Prepare manifest:** app/runtime versions, topology, dependencies, workload, fault plan, and run ID.
4. **Baseline:** run steady workload, verify generator, collect metrics/logs/traces.
5. **Create operation ledger:** record operation IDs, idempotency keys, expected states, and checkpoints.
6. **Arm fault:** verify injector targets, rollback/disable steps, and stop conditions.
7. **Inject fault:** trigger one planned failure mode; gather independent verification.
8. **Sustain workload:** continue requests across detection, failover, and routing shifts.
9. **Observe transition:** record election, fencing, reconnects, readiness, errors, and latency.
10. **Recovery:** keep load running as replication, consumers, caches, and dependencies catch up.
11. **Reconcile:** verify operation ledger, events, transactions, and invariants.
12. **Post-recovery:** sustain load over an extra window to expose residual bugs.
13. **Close fault:** verify injectors are disabled and topology is stable.
14. **Finalize evidence:** archive timeline, metrics, logs, traces, state snapshots, and artifact index.
15. **Conclude:** evaluate against acceptance criteria; classify `PASS`/`FAIL`/`INCONCLUSIVE`.

Do not inject multiple independent faults simultaneously if attributing a single failure mode. When testing compound failures, state the hypothesis and fault sequence in a dedicated plan.

## 17. Stop Conditions and Drill Safety

Failover tests can cause data loss or cross-tenant impact if scope is not isolated. Establish clear limits and recovery steps beforehand.

Stop conditions may include:

- Signs of split-brain or two concurrent writers.
- Loss of ACKed writes beyond safety thresholds.
- Financial/order/inventory invariant violations.
- Error rate, p99, or dependency saturation crossing abort thresholds.
- Replication lag or queue age exceeding approved limits.
- Fault spilling beyond intended target or environment.
- Load generator/collectors losing reliable measurement capability.
- Inability to identify a valid primary or rollback path.

When stopping, halt the fault per runbook, preserve evidence, restore a single valid writer, and run reconciliation. Never purge queues, reset offsets, force promotions, or wipe replicas solely to turn dashboards green before understanding data impacts.

## 18. Timeline Reporting and Artifacts

Each drill should use a unique `test_run_id` alongside distinct `fault_id`, `operation_id`, `trace_id`, and `instance_id` identifiers.

Minimum timeline milestones:

- `baseline_stable`.
- `fault_injected` and `fault_verified`.
- `failure_detected`.
- `failover_started`.
- `new_primary_elected` / `leader_epoch_changed`.
- `old_primary_fenced`.
- `traffic_routed_to_new_primary`.
- `write_path_restored`.
- `sli_restored`.
- `replication_caught_up`.
- `backlog_drained`.
- `data_reconciled`.
- `invariants_verified`.

An artifact bundle might look like:

```text
failover-run-0042/
  manifest.json
  topology-before.json
  topology-after.json
  workload-profile.yaml
  operation-ledger.jsonl
  fault-events.jsonl
  timeline.json
  metrics/
    sli-by-phase.json
    replication-lag.json
    queue-drain.json
  logs/
    application.log
    database-events.log
    broker-events.log
  traces/
    sampled-traces.json
  reconciliation/
    missing-operations.json
    duplicate-side-effects.json
    invariant-results.json
  final-status.json
  checksums.sha256
```

Real artifacts must follow data and retention policies. Logs/traces may carry sensitive fields; keep only required attributes, redact secrets, and restrict access.

## 19. PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Fault is verified in the intended failure domain.
- Workload hits offered rate and continues across failover/recovery per plan.
- System selects one valid writer/leader; old primary is fenced.
- SLIs/SLOs and RTO meet defined targets.
- RPO and durability contracts are satisfied.
- ACKed operations are preserved; unknowns are reconciled.
- Zero duplicate side effects or final invariant violations occur.
- Replication, event pipelines, and read models converge within limits.
- Artifacts sufficiently trace timeline and conclusions.

**FAIL** when evidence shows acceptance violations: outage exceeds RTO, data loss exceeds RPO, split-brain occurs, duplicate side effects happen, ACKed writes disappear, stale versions reappear, or backlogs fail to drain within target.

**INCONCLUSIVE** when the fault is unverified, load generator falls short of target load, telemetry drops, authoritative sources are unavailable for reconciliation, or actual topology drifts outside scope enough to invalidate conclusions—provided no other mandatory violation was verified.

Never declare `PASS` merely because the new endpoint succeeds or a leader was elected. Verify the full user journey, durability, consistency, and data invariants.

## 20. Practical Example: Database Failover for an Order Service

An order service runs on three application instances, using a primary/replica database and a broker emitting `OrderCreated`. The goal is testing database failover while order creation and lookup requests continue running.

**Preparation:** every order creation request carries an `operation_id` and stable idempotency key. Record source commit sequence, transaction ID, event ID, and client response status. Lock journey SLOs, RTO/RPO, and invariants: zero lost ACKed orders, zero duplicate order IDs, events apply side effects at most once.

**Baseline:** run an open-loop workload at the approved request mix. Record offered/achieved rates, p99, DB connection pools, replication lag, broker lag, and error rate. Verify the replica is eligible for promotion per policy.

**Fault:** isolate the primary under the approved failure mode. Verify primary health fails and election starts. Workload keeps running; client timeouts are flagged unknown pending reconciliation.

**Failover:** record detection, promotion, leader epoch, old-primary fencing, endpoint discovery, and connection pool reconnects. Measure time to write-path restoration and time to SLO. Never open write traffic to the new node before the authority confirms primary ownership.

**Recovery:** keep workload running while replication and broker consumers catch up. Watch backlog, oldest event age, retries, and new primary capacity.

**Reconciliation:** compare the operation ledger against the new database; look up every unknown request by idempotency key; verify order/event IDs, duplicate side effects, order statuses, and read models. Measure convergence time and identify any ACKed writes missing from the recovery point.

**Conclusion:** `PASS` only if SLO/RTO/RPO and invariants hold. If the API resumes fast yet one ACKed order vanished or an event applied twice, the test `FAIL`s on correctness criteria.

## 21. Drill Plan Template

```yaml
failover_under_load_experiment:
  experiment_id: order-db-failover-01
  scope:
    failure_domain: database_primary
    target: approved_test_primary
    protected_journey: order_create_and_read
  contract:
    consistency_model: approved_model
    durability_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_data_loss_window
    invariants:
      - no_acknowledged_order_loss
      - no_duplicate_order_side_effect
      - single_valid_writer
      - read_model_converges
  topology:
    application_instances: approved_count
    database_replicas: approved_topology
    broker_topology: approved_topology
  workload:
    model: open_loop
    offered_rate: approved_rate
    request_mix: approved_mix
    continue_during_failover: true
    continue_during_recovery: true
  fault:
    type: primary_isolation
    fault_id: db-primary-fault-01
    duration: approved_window
    verification: independent_health_and_network_evidence
  measurements:
    - success_and_error_rate_by_phase
    - p95_p99_latency
    - offered_and_achieved_throughput
    - time_to_detect_and_promote
    - time_to_write_path_restore
    - time_to_sli_restore
    - replication_lag_and_queue_drain
    - acknowledged_operation_reconciliation
    - duplicate_and_missing_side_effects
  acceptance:
    rto_within_target: true
    rpo_within_target: true
    all_invariants_pass: true
    recovery_within_slo: true
  stop_conditions:
    - split_brain_detected
    - acknowledged_write_loss
    - out_of_scope_impact
    - dependency_safety_threshold_exceeded
```

Replace `approved_*` values with approved contract and capacity parameters. This template is not a default production configuration.

## 22. Common Pitfalls

- **Stopping workload before failover.** Fails to measure real impact under load.
- **Measuring only leader election time.** Ignores routing, reconnects, readiness, and SLI restoration.
- **Equating process ready with service restored.** Write paths, consumers, and data convergence may still lag.
- **Omitting offered load tracking.** Generators may throttle down as systems slow, hiding overload.
- **Missing operation IDs/idempotency keys.** Cannot distinguish data loss from request timeouts or duplicate retries.
- **Comparing row counts alone.** Misses simultaneous missing and duplicate records.
- **Ignoring the old primary.** Enables split-brain or stale writes.
- **Watching replication lag alone.** Fails to reconcile ACKed operations and actual recovery points.
- **Stopping the test as soon as APIs turn green.** Backlogs, caches, read models, and invariants may still be unrecovered.
- **Dropping workload during recovery.** Fails to verify capacity to drain backlogs alongside fresh traffic.
- **Omitting actual topology/fault records.** Overstates conclusions beyond tested scope.
- **Lacking stop conditions.** Drills can spill out of bounds and corrupt unintended data.

Conducting failover drills under workload and reconciling data must prove both service continuity and post-transition correctness. Continuous load exposes recovery impact and capacity bottlenecks; phased timelines separate detection, promotion, routing, readiness, and convergence; operation ledgers and invariants validate ACKed writes, retries, and side effects. Only when SLIs/SLOs, RTO/RPO, and data reconciliation all satisfy contracts does the team hold reliable evidence that failover restores the system safely.
