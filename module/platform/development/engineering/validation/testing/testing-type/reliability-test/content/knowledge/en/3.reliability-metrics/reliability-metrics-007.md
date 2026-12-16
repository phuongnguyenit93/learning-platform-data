# RTO, RPO, and Observed Results in Testing

*Chapter: Reliability Metrics*

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, reliability testing must prove that a service can continue or recover operation when processes, hosts, dependencies, networks, or data fail. Two objectives commonly used to assess disaster recovery capability are **RTO (Recovery Time Objective)** and **RPO (Recovery Point Objective)**. They describe two distinct limits: how long a service can be down or degraded before recovery is required, and how much data the business accepts losing.

Objectives written into a plan are merely design commitments. To know whether the system can meet them, teams must measure actual outcomes in testing, identify exact start and end milestones, verify post-recovery data, and compare observed results against approved targets. A dashboard showing healthy processes or a backup created successfully is not enough to prove RTO/RPO compliance.

## 1. RTO and RPO Measure Two Different Limits

### 1.1. RTO — Target Time to Recover

**RTO** is the maximum duration an organization sets to restore a service after a disruption, according to defined recovery criteria.

RTO answers the question: *How long can the service be stopped or failing requirements before impact exceeds what the business accepts?*

RTO must be tied to a specific service or business flow. For instance, an ordering system may need order creation restored within 30 minutes, while analytical reporting can tolerate a longer recovery window. Do not assign a single RTO to every feature when criticality differs.

### 1.2. RPO — Target Data Recovery Point

**RPO** is the maximum data time window the business accepts losing when an incident happens. RPO defines the maximum lookback from the disruption point to the nearest consistent recoverable data point.

RPO answers the question: *When the system is recovered, how far back might data have to roll, and what confirmed updates might no longer be present?*

For example, a 5-minute RPO means the organization accepts a recovery point rolling back at most 5 minutes relative to the incident time under the measurement convention. That does not mean every transaction in those 5 minutes is guaranteed lost. Actual outcomes may lose less, lose no confirmed data, or breach the objective if replication/backup falls short.

### 1.3. Comparing RTO and RPO

| Criterion | RTO | RPO |
|---|---|---|
| Focus | Service recovery time | Data recovery point |
| Common units | Seconds, minutes, hours | Seconds, minutes, hours; plus transaction/record counts if needed |
| Question | When does the business flow work again? | How far back might data roll? |
| Evidence | Timeline, business probes, latency, error rate, load capacity | Commit logs, transaction IDs, sequences/LSNs, snapshots, WAL, reconciliation |
| Influencing mechanisms | Failover, restart, redeploy, restore, region switch | Replication, backup, log shipping, snapshots, point-in-time recovery |
| Risk when breached | Prolonged outage, failure to meet business needs | Data loss or rework required, business state discrepancies |

A system can meet RTO yet fail RPO. For instance, a database starts up from an old backup very quickly, but data since that backup is lost beyond the allowable limit. Conversely, data may be preserved completely while a slow restore process causes the service to exceed RTO.

### 1.4. RTO/RPO in Relation to Maximum Tolerable Disruption

Organizations typically determine the Maximum Tolerable Period of Disruption (or Maximum Tolerable Downtime) through business impact analysis. RTO must fit inside that limit and should leave buffer room for verification, communication, backlog draining, and real-world variance.

RTO should also be broken down into manageable segments:

- Incident detection time.
- Confirmation and recovery decision time.
- Infrastructure switchover or restoration time.
- Application and dependency startup time.
- Service and data correctness verification time.
- Time to return traffic and achieve required serving capacity.

Counting only the time to run a restore command ignores much of the time during which users still cannot complete business tasks.

## 2. Defining Recovery Criteria Before Measuring

An RTO result is meaningful only when the team clearly knows what conditions count as “recovered.” Running processes, healthy containers, a database accepting connections, or a health endpoint returning 200 are useful signals, yet each confirms only one piece.

Recovery criteria should include:

1. **Availability:** critical business flows can receive and process valid requests.
2. **Latency:** latency under representative load is within defined thresholds.
3. **Correctness:** create, read, update, and reconciliation operations yield accurate results.
4. **Consistency:** replicas, caches, indexes, or derived data stores reach committed consistency levels.
5. **Capacity:** the system handles required traffic volume, not just a single probe.
6. **Backlog:** queues and backlogs trend downward or return within acceptable thresholds.
7. **Stability:** the system does not immediately relapse into errors, restart loops, or continued resource exhaustion.

Two recovery milestones can be specified if the business needs them:

- **Service restored:** critical user flows work again and meet minimum criteria.
- **Fully recovered:** data, replicas, queues, background jobs, and processing capacity have returned to normal operating state.

The formal RTO must state which milestone is used. If the target applies to accepting new transactions, `service restored` may mark the end of RTO; backlog drain duration should then be tracked as a separate recovery metric. If the business requires all backlog data and tasks to finish before reopening, RTO criteria must include those conditions.

## 3. Measuring Observed RTO in Testing

### 3.1. Locking Start and End Milestones

Define the start milestone before running the test to avoid altering calculations after seeing results.

Milestones that can be recorded separately:

- **Fault injected:** when the team begins inducing the fault condition.
- **Service impact begins:** when the business flow starts breaching chosen criteria.
- **Incident detected:** when monitoring or on-call detects the issue.
- **Recovery action begins:** when failover, restore, or mitigation starts.
- **Service restored:** when business probes confirm the service meets serving criteria.
- **Fully recovered:** when additional data, backlog, and stability criteria finish.

For recovery drills, observed RTO is commonly calculated from the agreed incident/disruption start milestone to `service restored`. If policy starts the clock at detection or incident declaration, state that convention explicitly. Record both `fault injected` and `service impact begins` so missed detection time can be evaluated.

General formula:

\[
RTO_{\text{observed}} =
T_{\text{service restored}} - T_{\text{recovery start point}}
\]

Where `recovery start point` must be the milestone specified in the plan. Never arbitrarily pick a later start milestone just to shrink the result.

### 3.2. Breaking Down Recovery Time

A useful timeline shows where time was spent:

\[
T_{\text{RTO}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{execute}} +
T_{\text{validate}}
\]

This is an operational breakdown. If the RTO clock begins at `service impact begins`, detection and decision time must be included. If convention starts at incident declaration, report those two parts separately so they are not hidden.

| Phase | What to Record | Analysis Question |
|---|---|---|
| Detection | Alert timestamp, first failed probe | How quickly did monitoring detect? |
| Confirmation & decision | Scope identification time, runbook selection | Was time lost due to missing info or permissions? |
| Execution | Failover/restore/redeploy start and completion | Did tools and procedures behave as expected? |
| Validation | Business probes, data checks, traffic reopening | Did any condition slow down safety confirmation? |
| Stabilization | Latency, error rate, queues, and resources | Did the service recover sustainably or only temporarily? |

### 3.3. Observed RTO Calculation Example

Suppose a database failover drill produces this timeline:

| Milestone | Example Time |
|---|---|
| Fault injected | 10:00:00 |
| Payment flow starts failing | 10:00:20 |
| Monitoring detects | 10:01:10 |
| On-call acknowledges incident | 10:02:00 |
| Switchover to standby replica starts | 10:04:00 |
| New database accepts writes | 10:12:00 |
| Transaction probe passes and data verified | 10:16:00 |
| Queue backlog returns to normal threshold | 10:25:00 |

If policy calculates RTO from `service impact begins` until the payment flow meets serving criteria, observed RTO is:

\[
10{:}16{:}00 - 10{:}00{:}20 = 15 \text{ minutes } 40 \text{ seconds}
\]

If the RTO target is 20 minutes, the test meets the `service restored` objective. However, queues only returned to normal at 10:25, making `fully recovered` time from `service impact begins` 24 minutes 40 seconds. If RTO criteria included backlog processing, the result would miss the 20-minute target. The plan must specify upfront how these two milestones are distinguished.

### 3.4. Measuring with Business Probes

Probes should simulate meaningful actions, such as:

- Creating a test order and verifying the order persists.
- Sending a test payment and querying its final status.
- Reading back newly written data through the actual user read path.
- Sending a uniquely identified message and verifying the consumer processes it once per business rules.
- Performing an update and reconciling state across related systems.

Probes must use test data and accounts, support cleanup or record tagging, and avoid user side effects. A probe that only hits a health endpoint does not prove the full business flow has recovered.

### 3.5. Clocks and Measurement Accuracy

To measure durations, use a monotonic clock within the measuring process because it does not jump when system clocks sync. To join events across hosts, use UTC timestamps synchronized via a managed time source. Document clock skew if present.

Do not subtract two timestamps directly across machines with significant clock skew and treat the result as exact. When timestamps across components are unreliable, document uncertainty and rely on timelines from an orchestrator or probe with a trustworthy clock.

## 4. Measuring Observed RPO and Verifying Data

### 4.1. Identifying the Latest Usable Consistent Recovery Point

RPO is not simply the gap between the latest backup timestamp and the incident time. Systems may use continuous replication, transaction logs, write-ahead logs (WAL), snapshots, or point-in-time recovery. The recovery point must be **consistent and usable**, not just the newest timestamp visible in one component.

For a single data store, the recovery point can be identified via:

- Commit timestamp of the latest surviving transaction.
- Latest recoverable transaction ID, sequence number, or log sequence number (LSN).
- Snapshot point plus safely replayable log segment.
- Verified replica synchronization mark.
- Reconciliation results between source data and restored copy.

Across multiple data stores, identify a cross-system consistent point. A database might recover to 10:00:00 while a message broker only holds data up to 09:58:00. When two systems must stay synchronized for the same transaction, picking only the database’s latest timestamp creates an inconsistent state.

### 4.2. Observed RPO Formula

Under time-based measurement:

\[
RPO_{\text{observed}} =
T_{\text{disruption}} - T_{\text{latest consistent recoverable point}}
\]

Disruption time and data point time must use the same time convention. For transactional data, check whether commits acknowledged before the incident still survive. Time-based RPO is one way to express data rollback; lost transaction count, affected monetary value, and business scope should be reported alongside it.

### 4.3. Observed RPO Calculation Example

Suppose an incident occurs at 14:30:00. After recovery, the team verifies the latest usable consistent data point is 14:27:40.

\[
RPO_{\text{observed}} =
14{:}30{:}00 - 14{:}27{:}40
= 2 \text{ minutes } 20 \text{ seconds}
\]

If the RPO target is 5 minutes, the observed rollback window is within target. The team must still reconcile transactions confirmed between 14:27:40 and 14:30:00 to determine which actually disappeared, which were unacknowledged, and which can be replayed.

Do not infer that “losing 2 minutes 20 seconds of data” means every record in that interval vanished. RPO expresses the recovery point in time; reconciliation results reveal actual impact per record or transaction.

### 4.4. Distinguishing Confirmed Data from In-Flight Data

When a client sends a request, several states exist:

1. Request reached the service.
2. Service sent the write to the dependency.
3. Dependency wrote data but has not yet acknowledged the service.
4. Service received commit acknowledgment.
5. Service returned success to the client.
6. Data replicated to the recovery domain.

If connectivity drops mid-flow, the client may not know whether the operation committed. When assessing data loss, classify into:

- **Acknowledged write:** the system confirmed success per contract; losing it after recovery is a serious issue counted in results.
- **Unacknowledged/in-flight write:** an operation in progress when failure struck; determine if it can be replayed or status-checked.
- **Rejected write:** an operation explicitly rejected; should not count as lost data.
- **Duplicate effect:** retries causing multiple side effects; a data integrity error even though not a time-based RPO rollback.
- **Derived data lag:** derived stores or replicas have not caught up; evaluate against committed consistency levels.

Use request IDs, transaction IDs, idempotency keys, message IDs, and commit sequences to trace requests to post-recovery records.

### 4.5. Data Reconciliation After Restore or Failover

Reconciliation procedures may include:

- Counting and comparing records by business key.
- Checking whether confirmed transactions still exist.
- Checking for duplicate or missing records.
- Checking relational state across tables and systems.
- Checking checksums or hashes for suitable datasets.
- Checking sequences, offsets, LSNs, or checkpoints.
- Verifying business invariants such as totals, inventory, balances, or order statuses.
- Checking processed messages and messages remaining in queues to prevent omissions or double processing.

Reconciliation results must classify discrepancies by cause: data loss, unsynchronized updates, duplicate processing, pending transactions, or test-data skew. Without a source of truth or list of transactions confirmed before the incident, the team may lack sufficient evidence to conclude RPO.

## 5. RTO/RPO Depend on Recovery Strategy

Different mechanisms produce different recovery times and points. No single mechanism suits every service.

| Strategy | How It Works | Typical Impact on RTO/RPO | Evidence to Check |
|---|---|---|---|
| Process restart | Restart failed process | RTO can be short; RPO depends on durable state and in-flight work | Startup, readiness, in-flight requests/messages |
| Host/workload restart | Reschedule workload to another node | RTO depends on scheduler and capacity; local data may be affected | Node events, placement, volumes, business probes |
| Active-passive failover | Shift traffic/writes to standby replica | RTO depends on detection and switchover; RPO depends on replication | Leader/follower state, replication lag, write validation |
| Active-active | Multiple regions serve concurrently | Can reduce disruption, requires conflict handling and consistency | Routing, quorum, conflict resolution, data reconciliation |
| Backup restore | Restore from snapshot or backup | RTO can be long; RPO depends on backup age and log replay | Backup timestamp, restore duration, point-in-time, invariants |
| Point-in-time recovery | Restore snapshot and replay logs to target point | RPO can be tighter than backup interval; RTO depends on size and replay speed | Snapshot, WAL/binlog, replay point, transaction validation |
| Rebuild/replay | Reconstruct data from event log or source of truth | RTO depends on rebuild speed; RPO depends on log completeness | Event coverage, ordering, idempotency, reconciliation |

### 5.1. Synchronous vs. Asynchronous Replication

**Synchronous replication** generally acknowledges writes only after configured sync conditions are met. This reduces confirmed data loss risk when a node fails, while increasing write latency and potentially blocking writes when replicas or networks are unavailable.

**Asynchronous replication** lets the primary acknowledge before standby replicas receive all data. This reduces write latency and allows continuing when replicas lag, while creating replication lag and risking loss of commits not yet shipped to the recovery point.

Labels like synchronous or asynchronous alone do not prove RPO is zero or non-zero. Inspect acknowledgment policies, required replica counts, quorum, storage durability, and failover behavior. Verify actual outcomes using transaction IDs or log sequences after switchover.

### 5.2. Backups and Point-in-Time Recovery

Periodic backups naturally create a gap between current time and recovery point. Transaction logs or WALs can allow replay closer to failure time, provided logs are stored completely, uncorrupted, and accessible after the incident.

A restore test should record:

- Backup start and completion timestamps.
- Consistent data point represented by the backup.
- Logs needing replay and the last usable log.
- Time for environment prep, restore, replay, and validation.
- Test transaction set and reconciliation results.
- Timestamp when the business flow actually resumes serving.

Do not measure RTO solely as the time until a tool prints “restore complete.” Verification, endpoint updates, permissions, traffic reopening, and business checks can add substantial time.

### 5.3. Failover Does Not Mean Full Recovery

After failover, the system may serve traffic while still having:

- Unsynchronized old replicas.
- Unprocessed queue backlogs.
- Caches holding stale data.
- Missed or duplicate background tasks.
- Client connection pools pointing to the old endpoint.
- Transactions stuck in unknown states.
- Standby capacity below required load levels.

Therefore, record both `service restored` and `fully recovered` timestamps along with their respective criteria.

## 6. Designing Tests to Measure RTO/RPO

### 6.1. Turning Objectives into Verifiable Criteria

Before testing, tabulate targets for each flow:

| Field | Illustrative Example | What to Confirm |
|---|---|---|
| Service/flow | Create and confirm orders | API and business scope |
| Target RTO | At most 20 minutes | Start milestone and service restored criteria |
| Target RPO | At most 5 minutes | How disruption and consistent point are defined |
| Test load | 80 requests/second | Operation mix and concurrency |
| Test data | Transactions with unique IDs | Reconciliation source and invariants |
| Recovery mechanism | Database failover | Replica setup and switchover permissions |
| Pass condition | RTO and RPO within targets, accurate transactions | Probes, timeline, and reconciliation |

Numbers are illustrative only. RTO/RPO must stem from business impact analysis, contractual obligations, and validated technical capability.

### 6.2. Preparation Before Fault Injection

- Choose an isolated test environment and clearly identify failure domains.
- Record build, config, topology, replica count, and data placement.
- Generate a test transaction set with unique identifiers.
- Define which operations count as confirmed.
- Verify baseline health of service, dependencies, replication, and telemetry.
- Confirm backups, snapshots, or logs are usable for recovery.
- Prepare runbooks, operator permissions, and injection stop mechanisms.
- Assign operators, observers, and result sign-off owners.
- Document exact conventions for when RTO/RPO clocks start and end.

If the baseline is already failing, input data cannot be reconciled, or observability is missing, fix those prerequisites before starting. Results from a test lacking trustworthy evidence must not be used to certify targets.

### 6.3. Test Execution Steps

1. **Record baseline:** confirm business flows work; record initial transaction inventory and data points.
2. **Start representative load:** generate requests or messages at target levels; log request IDs and commit sequences.
3. **Inject fault:** stop process/host, make dependency unavailable, induce network partition, or trigger planned restore scenario.
4. **Log incident milestones:** record fault time, service impact time, detection time, and blast radius.
5. **Execute recovery:** run failover, restart, or restore per runbook; log each action and timestamp.
6. **Probe service:** execute test transactions and confirm `service restored` against agreed criteria.
7. **Reconcile data:** compare pre-failure confirmed transactions against post-recovery data; determine latest consistent recoverable point.
8. **Monitor stability:** check latency, error rate, replicas, queues, and resources over a defined window.
9. **Compute RTO/RPO:** apply agreed milestones; document formulas and data sources.
10. **Archive evidence:** attach timeline, logs, traces, metrics, probe outputs, and reconciliation report.

### 6.4. Common Test Scenarios

| Scenario | RTO Focus | RPO Focus | Key Evidence |
|---|---|---|---|
| Process crash mid-processing | Restart and resume serving requests | Verify whether in-flight transactions/messages survive or replay | Restart timeline, idempotency, transaction state |
| Host/node failure | Workload rescheduled to another node | Verify volume or replica data completeness | Node events, failover, sequences, and probes |
| Database primary failure | Promote replica to writer | Verify latest committed writes survive | Replication lag, LSN, acknowledged transactions |
| Network partition | Restore connectivity and valid roles | Check writes on both sides and conflicts | Quorum, leader state, reconciliation |
| Backup restore | Restore and reopen business flows | Identify recovered snapshot/log point | Backup timestamp, restore logs, reconciliation |
| Data corruption | Restore clean data copy | Identify how far data must roll back | Checksums, point-in-time, invariants |
| Region failover | Shift traffic to healthy region | Verify cross-region replication and data | Routing timeline, replica state, transaction inventory |

You do not need to run every scenario at once. Prioritize high-impact and likely failures first, then expand into combined failures once individual failure domains are understood.

## 7. Interpreting Results: Pass, Fail, or Inconclusive

A test must evaluate RTO, RPO, and data correctness separately. Do not combine them into one “pass” verdict if any part was not verified.

| Result | RTO | RPO | Interpretation |
|---|---|---|---|
| Both passed | Observed RTO within target | Observed RPO within target | Recovery evidence matches tested scenario |
| RTO only passed | Within target | Exceeded target | Service returned fast, but data rolled back further than allowed |
| RPO only passed | Exceeded target | Within target | Data was preserved, but recovery took too long |
| Both failed | Exceeded target | Exceeded target | Review recovery strategy, capacity, and procedures |
| Inconclusive | Not reliably measurable | Data point unverified | Missing timeline, probes, transaction inventory, or telemetry |

Beyond RTO/RPO, classify data integrity:

- No confirmed transactions lost.
- Transactions lost, but within accepted RPO scope.
- Transactions lost exceeding target.
- Duplicate or out-of-order transactions.
- Transactions stuck in pending or unknown states.
- Unable to reconcile due to missing data sources or evidence.

If RTO passes while duplicate transactions occur, the test may still fail business requirements. RTO/RPO are crucial targets, yet they do not supersede correctness, security, and data integrity criteria.

## 8. Example Actual Result Report

Suppose approved objectives for the order service are:

- Target RTO: 20 minutes from `service impact begins` until order creation meets criteria.
- Target RPO: 5 minutes from disruption to the nearest consistent recoverable data point.
- Test data: 12,000 uniquely identified transactions, of which 11,950 were confirmed before the incident.
- Scenario: database primary becomes unavailable; system fails over to standby replica.

Observed results:

| Metric | Target | Actual | Result |
|---|---:|---:|---|
| Detection time | Per operational procedure | 1 minute 10 seconds | Recorded |
| Service restored time | RTO ≤ 20 minutes | 15 minutes 40 seconds | Pass |
| Fully recovered time | Per backlog criteria | 24 minutes 40 seconds | Track separately |
| Recovery data point | RPO ≤ 5 minutes | 2 minutes 20 seconds rollback | Pass |
| Confirmed transactions lost | Per RPO and business policy | 0 | Pass |
| Duplicate transactions | 0 | 2 | Data integrity fail |
| Pending transactions needing reconciliation | Has handling process | 8 | Needs handling and verification |

An accurate conclusion must state: `service restored` RTO and point-in-time RPO met targets in this scenario; however, two duplicate transactions caused the test to miss full business criteria. Eight pending transactions require status lookup and reconciliation before closing the test. Backlog drain time also exceeded `service restored` time and must be reported separately.

This example shows passing RTO/RPO numbers cannot replace transaction verification. Results must capture duration, data point, lost/duplicate transaction counts, and recovery state.

## 9. RTO/RPO Recording Template

The template below can standardize test records. Replace bracketed placeholders with actual data:

~~~yaml
test:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  business_flow: "<critical-business-flow>"
  build: "<commit-or-version>"
  environment: "<environment-and-region>"
  scenario: "<failure-scenario>"

objectives:
  rto_target_seconds: 1200
  rto_start_definition: "service impact begins"
  rto_recovery_definition: "critical business probe passes"
  rpo_target_seconds: 300
  rpo_disruption_definition: "declared data-affecting disruption"

timeline:
  fault_injected_at: "<UTC timestamp>"
  service_impact_began_at: "<UTC timestamp>"
  incident_detected_at: "<UTC timestamp>"
  recovery_action_started_at: "<UTC timestamp>"
  service_restored_at: "<UTC timestamp>"
  fully_recovered_at: "<UTC timestamp>"

rto:
  observed_seconds: "<calculated duration>"
  detection_seconds: "<duration>"
  decision_seconds: "<duration>"
  execution_seconds: "<duration>"
  validation_seconds: "<duration>"
  target_met: true

rpo:
  disruption_at: "<UTC timestamp>"
  latest_consistent_recoverable_point: "<UTC timestamp>"
  observed_seconds: "<calculated duration>"
  target_met: true
  replication_position: "<LSN, sequence, offset or snapshot ID>"

data_validation:
  acknowledged_transactions_before_failure: "<count>"
  acknowledged_transactions_recovered: "<count>"
  missing_transactions: "<count>"
  duplicate_transactions: "<count>"
  pending_transactions: "<count>"
  invariant_check: "<pass/fail and evidence>"
  reconciliation_result: "<summary>"

recovery_evidence:
  business_probe: "<probe and result>"
  metrics: ["<dashboard or metric references>"]
  logs_traces: ["<log or trace references>"]
  backup_or_snapshot: "<identifier and timestamp>"
  operator_actions: ["<action and timestamp>"]

assessment:
  rto_result: "pass | fail | inconclusive"
  rpo_result: "pass | fail | inconclusive"
  data_integrity_result: "pass | fail | inconclusive"
  limitations: ["<known evidence gaps>"]
  corrective_actions: ["<owner, action, due date>"]
~~~

Adapt this template to how your system tracks transaction IDs, LSNs, offsets, or snapshots. Never pre-fill passing values without evidence. If a milestone could not be measured, mark it inconclusive and explain why.

## 10. Common Mistakes When Measuring RTO/RPO

- **Starting the RTO clock when running the restore command:** ignores detection, decision, validation, and traffic reopening time. Record the full timeline per agreed convention.
- **Equating health checks with recovery:** processes may look healthy while transactions still fail or data is wrong. Use business probes and data checks.
- **Using the latest backup timestamp as RPO without restoring:** the backup might be inconsistent or required logs missing. Actually restore and verify the real data point.
- **Equating RPO with lost transaction counts:** RPO is a time lookback window; report lost, duplicate, and pending transaction counts separately.
- **Ignoring commits in unknown states:** a client timeout does not prove the write failed to commit. Look up transaction IDs before retrying.
- **Checking only the primary or a single replica:** linked systems may sit at different sync points. Determine a cross-system consistent recovery point.
- **Ignoring backlogs:** the service accepts new requests while old tasks remain unprocessed. Record `service restored` and `fully recovered` separately.
- **Using timestamps from hosts with skewed clocks:** produces erroneous time subtraction. Synchronize time sources and document uncertainty.
- **Changing criteria after running:** invalidates comparability. Approve start, end, and pass definitions before testing.
- **Reporting only a single good run:** one outcome does not represent all failure modes. Record test conditions and repeat critical scenarios.

## 11. Pre-Sign-Off Checklist for RTO/RPO

- [ ] RTO and RPO have owners, service scope, and traceability to business requirements.
- [ ] RTO start and end milestones were defined before testing.
- [ ] Service restored criteria rely on business probes, latency, and correctness.
- [ ] Disruption milestone and method for finding a consistent recovery point are documented.
- [ ] A list of pre-incident confirmed transactions exists for reconciliation.
- [ ] Backups, snapshots, logs, or replicas were verified for recoverability.
- [ ] Timestamps and time sources across systems are sufficiently reliable.
- [ ] Timeline includes inject, impact, detect, action, restore, and fully recovered timestamps.
- [ ] Results include lost, duplicate, pending, and discrepant transaction counts.
- [ ] RTO, RPO, and data integrity are evaluated separately.
- [ ] Evidence limitations and corrective actions have assigned owners.

## 12. Turning Test Results into Reliability Improvements

After each test, do more than record “pass” or “fail.” Pinpoint which time or data gaps created distance from targets:

- If detection was slow, improve probes, alerts, runbooks, and coordination permissions.
- If decisions were slow, standardize criteria for choosing failover, restore, or degraded mode.
- If execution was slow, automate repetitive steps and size recovery infrastructure capacity.
- If validation was slow, prepare business probes, transaction inventories, and reconciliation tooling.
- If RPO exceeded target, review replication acknowledgment, backup frequency, log shipping, and recovery points.
- If duplicates or pending states appeared, improve idempotency, transaction status lookup, and replay procedures.
- If backlogs lingered, evaluate standby capacity, backpressure, and post-recovery consumer throughput.

Every action needs an owner, due date, and re-verification plan. After making changes, re-run the same scenario under the same conditions—or document differences explicitly—for fair comparison. A test result proves the system met criteria only under the tested conditions; validate multiple failure modes, load profiles, and failure domains for broader evidence.

RTO tells you how long a service takes to return to agreed serving criteria; RPO tells you how far back a data recovery point may roll relative to an incident. When both are measured with trustworthy timelines, business probes, and transaction reconciliation, teams know precisely how far the system recovered, which data was affected, and what improvements are needed to honor reliability commitments.
