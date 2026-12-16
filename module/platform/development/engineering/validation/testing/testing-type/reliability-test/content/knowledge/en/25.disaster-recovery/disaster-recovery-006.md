# Measuring RTO and RPO Across Complete Business Journeys

## Objectives

A system may report that every instance is running, the database is accepting connections, and the load balancer has endpoints, yet customers still cannot complete a transaction. An order may have been created without deducting inventory; a payment provider may have captured funds while order status was never updated; messages may sit in a queue without being processed by consumers. Therefore, measuring disaster recovery capability must follow complete business journeys, from the moment an operation is accepted until the final outcome is confirmed and related data is consistent.

**Recovery Time Objective (RTO)** is the target duration to restore a service or business capability after a disruption. **Recovery Point Objective (RPO)** is the maximum acceptable data loss, typically expressed as the time window of data at risk prior to the incident. The two objectives are related but not interchangeable: a service can come back quickly while losing confirmed transactions, or data can be fully preserved while recovery takes too long.

This lesson belongs to the **Disaster Recovery** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It covers defining RTO/RPO by business journey, setting measurement timestamps, generating traceable test transactions, testing failover/restore, reconciling data, handling unknown transactions, and confirming real recovery. The goal is to produce evidence showing critical functions return within required deadlines and data is restored within committed bounds.

## 1. RTO and RPO answer two different questions

RTO answers: **After an incident, how long does it take to restore the required function?**

RPO answers: **After recovery, how old can the oldest acceptable data point be, and how much data may be lost?**

| Objective | Quantity | Interpretation | Primary evidence |
|---|---|---|---|
| RTO | Time | Time from defined disruption milestone until business capability recovers per criteria | Timeline, synthetic journeys, SLIs |
| RPO | Data point | Data gap potentially lost between restored state and state immediately before incident | Transaction IDs, commit times, log positions, reconciliation |

For example, a payment journey has a 30-minute RTO and a 5-minute RPO:
- The journey must be able to complete valid transactions again within 30 minutes per the agreed definition.
- Confirmed data may be lost up to a bound equivalent to 5 minutes per storage semantics and business commitments.
- If the API returned success for a payment that disappears after restore, that must count toward RPO verification and business correctness, even if the endpoint is back online.

Do not take process startup time as RTO if users still cannot complete their work. Do not take average replication lag as sole proof that RPO is met.

## 2. Measuring across complete business journeys

A business journey is the chain of steps needed to complete an outcome relied upon by users or other systems. It may traverse multiple services, databases, message brokers, and external providers.

Example ordering journey:

~~~text
User submits order request
            |
            v
Order API authenticates and creates order
            |
            v
Inventory reserves stock
            |
            v
Payment provider confirms payment
            |
            v
Order service updates status
            |
            v
Event emitted and processed by consumer
            |
            v
Notification / downstream projection updated
            |
            v
Final order state reconciled
            |
            v
Journey complete
~~~

If only the Order API returning HTTP 200 is checked, the team does not yet know whether inventory reserved stock or payment succeeded. If payment succeeded while the order was not updated, the system has not fully recovered for this journey.

### Selecting critical journeys

List journeys that directly impact operations:
- Login and authentication.
- Order creation and payment.
- Reading or updating profiles.
- Recording financial transactions.
- Receiving and processing messages.
- Querying committed data.
- Completing background tasks with deadlines.
- Restoring administrative or orchestration privileges.

Each journey needs:
- Trigger and final outcome.
- Mandatory services/dependencies.
- Synchronous and asynchronous steps.
- Definitions of success, failure, and unknown state.
- Corresponding SLO/RTO/RPO.
- Data requiring reconciliation.
- Safe ways to run synthetic tests.

Not every auxiliary step such as sending an email must block declaring the core journey restored. Clearly define which steps are mandatory, which are allowed to process later, and the deadline for deferred processing.

## 3. Defining start and end points of RTO

An RTO measurement is meaningful only when its start milestone and completion criteria are defined in advance.

### Start milestone

One of the following milestones can be chosen:
- Fault starts according to the fault controller.
- First user fails to complete the journey.
- Monitoring detects errors.
- Incident is declared.
- Disaster recovery is triggered.

These milestones are not identical. If contractual RTO counts from when the service actually loses functionality, it cannot be replaced with when operations started responding after delayed detection.

Record all of these simultaneously:
- T_fault: fault actually starts.
- T_impact: first journey impacted.
- T_detect: system detects failure.
- T_declared: incident declared.
- T_recovery_start: recovery actions begin.

### End milestone

Do not end RTO merely because:
- Containers are Running.
- Database opened its port.
- DNS points to the new region.
- Dashboards turned green.
- A single health check returned success.

Choose a journey-level completion criterion, such as:
- A new synthetic transaction completes end to end.
- The outcome is durably persisted and read back from an authoritative source.
- Mandatory downstream steps complete.
- Error ratio and latency stay within required bounds.
- This state holds continuously over a defined settling window.

Then:

\[
T_{\mathrm{RTO,actual}} = T_{\mathrm{journey\ recovered}} - T_{\mathrm{impact\ start}}
\]

The formula is a measurement framework; contracts may specify a different start milestone. Reports must state the exact definition used.

### Distinguishing service recovery from business recovery

Two separate milestones can be recorded:
- **Technical recovery:** infrastructure and component services are operational.
- **Business recovery:** business journeys can complete accurately and data is verified.

The gap between these two milestones is vital information. If technical recovery is reached in 12 minutes while business recovery takes 27 minutes due to queue draining and reconciliation, journey RTO is 27 minutes if that is the target definition.

## 4. Defining RPO with traceable data

RPO is not merely a backup schedule running every 5 minutes or replication lag under 5 minutes. You must prove the actual data point recoverable after an incident.

### Transaction ledger for tests

Generate test transactions containing:
- Unique logical transaction ID.
- Creation timestamp and time the caller received acknowledgement.
- Commit time or durable acknowledgement time.
- Sequence/version or log position if available.
- Journey ID and correlation ID.
- Final outcome at each dependency.
- Status after restore/failover.

Maintain an independent manifest on the workload generator or test control system to know which transactions were sent and which received acknowledgements.

### Calculating actual RPO

Practical interpretation depends on data semantics and objectives. For data with clear time ordering, compare the timestamp of the last recoverable point against the incident timestamp:

\[
RPO_{\mathrm{actual}} =
T_{\mathrm{incident}} - T_{\mathrm{latest\ recoverable\ point}}
\]

For transactional data, supplement with ID-based checks:
- Which transactions were acknowledged to the caller?
- Which transactions exist after recovery?
- Which transactions are missing, duplicated, or have unknown outcomes?
- Were any transactions committed after the recovery point yet considered durable per contract?
- Do any transactions exist in one dependency while missing in another?

If timestamps lack sufficient precision or systems exhibit clock skew, use sequences, commit log positions, transaction IDs, or authoritative watermarks instead of simple timestamp subtraction.

### Do not equate RPO with replication lag

Replication lag indicates the update gap between copies at a point in time. RPO is the amount of data that could be lost under a recovery scenario. A system with low replication lag before an incident can still lose data due to:
- Replicas not being promoted properly.
- Inconsistent backups or snapshots.
- Transactions not durably flushed.
- Control plane selecting the wrong restore point.
- Dependent data residing in another system not yet restored.
- Callers receiving success before committed durability levels were achieved.

Replication lag is a useful signal, but RPO must be verified against recovered data.

## 5. Defining RTO/RPO per dataset and journey

An organization typically has multiple targets. Do not assign a single global RTO/RPO to the entire system if data types and business functions differ in criticality.

| Journey/data | Target RTO | Target RPO | Reason to distinguish |
|---|---|---|---|
| Login | Short | May tolerate recreating some caches/sessions | Restore access |
| Catalog/read model | Per business need | May tolerate stale data | Rebuildable from source |
| Orders | Per business SLA | Low; confirmed transactions must be preserved | Avoid losing orders |
| Ledger/payment | Very strict | May require zero loss of confirmed transactions | Financial impact |
| Analytics batch | May be longer | Per checkpoint or batch window | Can be rerun |
| Audit/event history | Per compliance and business | History must be preserved | Traceability and reconciliation |

Exact values must be defined by business and architecture owners. Table examples illustrate classification, not defaults for every system.

### Dependency matrix

For each journey, list:
- Mandatory services.
- Datastores and replication modes.
- Message brokers and consumers.
- External providers.
- Identity/secrets/config services.
- DNS, routing, and control plane.
- Data recovery order.
- Component RTO/RPO targets.
- End-to-end target.

Journey RTO is typically governed by the slowest dependency or final reconciliation step. Do not simply add component RTOs if recovery steps run in parallel; measure the actual timeline and critical path.

## 6. Preparing data and safe synthetic journeys

Synthetic transactions test end-to-end journeys without relying on real users. Test data must be clearly tagged, traceable, and cleanable per procedure.

### Rules for synthetic data

- Use dedicated test tenants, accounts, or namespaces.
- Use a unique ID for each transaction.
- Avoid real personal data unless necessary.
- Define expected results and invariants before running.
- Track side effects in external systems.
- Provide a way to query final states.
- Provide controlled cleanup or compensation.
- Prevent test data from being miscounted in real business reports.

### Journey probes

An end-to-end probe can:
1. Create a test request.
2. Track mandatory processing steps.
3. Query the result from an authoritative source.
4. Verify side effects.
5. Measure completion duration.
6. Record RTO markers and evidence references.

Probes must avoid generating real financial transactions or external side effects outside approved scope. For external providers, use sandboxes or test mode whenever possible. If a step can only be tested via synthetic read-only checks, document the evidence limitation.

## 7. Designing phases of a DR test

A test can be divided into phases:

~~~text
Prepare and verify safety conditions
               |
               v
Record baseline and transaction watermark
               |
               v
Run journeys continuously
               |
               v
Trigger disaster/fault scenario
               |
               v
Detect and declare recovery
               |
               v
Failover or restore data
               |
               v
Rerun synthetic journeys
               |
               v
Reconcile transactions and data
               |
               v
Confirm actual RTO/RPO
               |
               v
Failback (if in scope) and cleanup
~~~

Each phase requires a Run ID, timestamps, owner, and status. Do not alter workloads, configuration, or topology without recording it, as that renders results incomparable.

### Selecting scenarios

Scenarios to test include:
- Loss of a zone or region.
- Primary database unavailable.
- Connectivity loss between applications and datastores.
- Volume corruption or loss.
- Accidental deletion of test data in an isolated environment.
- Backup restore from a selected snapshot.
- Broker or consumers losing availability.
- Control plane or DNS/routing outage.
- Loss of an external dependency.
- Combined faults per approved scenario.

Start with narrow-scope, rollback-capable faults. Broader scenarios require stricter stop conditions and kill-switch verification.

## 8. Measuring RTO during failover

Failover transfers traffic or processing authority to standby components. Actual RTO spans multiple steps:
- Fault detection.
- Failover decision.
- Fencing or disabling the old primary.
- Promoting a replica or provisioning replacement capacity.
- Updating routing/service discovery.
- Client reconnection.
- Restoring queue consumers and background workers.
- Running synthetic journeys and verifying data.

### Sample timeline

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Journey begins failing | Synthetic transactions and SLIs |
| T1 | Fault detected | Alerts/events |
| T2 | DR/failover triggered | Operator/controller logs |
| T3 | Old primary fenced | Epoch/token or control events |
| T4 | New replica promoted | Database/cluster state |
| T5 | Routing updated | DNS/proxy/endpoint state |
| T6 | Service receives requests | Request metrics |
| T7 | Journey completes and data verified | Transaction ledger and synthetic results |

Measuring only to T4 or T6 measures component or traffic restoration time, not necessarily business RTO. End-to-end RTO should stop at T7 if journey criteria require all steps to complete.

### Different journeys may recover at different times

Reports should present RTO per journey. A read service may recover before write functions; an order-creation journey may recover before analytics reporting. Using a single “system recovered” milestone masks these differences.

## 9. Measuring RPO after failover or restore

Once the system operates in the new location, verify which data was recovered.

### Reconciliation procedure

1. Retrieve the manifest of sent transactions.
2. Separate transactions acknowledged to callers, unacknowledged, and rejected.
3. Query recovered data from authoritative sources.
4. Compare IDs, sequences, commit times, and final states.
5. Check missing, duplicate, and unresolved transactions.
6. Check cross-dependency consistency.
7. Compute the actual recovery point per RPO definition.
8. Explicitly list transactions outside the recovery point and why.
9. Verify whether compensation or replay created duplicate side effects.

### Unknown-outcome transactions

A timeout at the caller does not prove a transaction failed. The database may have committed while the response was lost. Upon recovery:
- Look up by idempotency key/transaction ID.
- Inspect the ledger or authoritative source.
- Never blindly retry operations with side effects.
- Classify as committed, rejected, pending, compensated, or unresolved.
- Reconcile before allowing replays.

If a transaction's outcome cannot be determined, the report must record it as unresolved rather than assuming loss or success.

## 10. RPO for multi-datastore systems

A journey may write data across multiple places:
- Order database.
- Payment provider.
- Inventory service.
- Message broker.
- Search index.
- Audit log.
- Data warehouse.

Datastores may have different replication and backup policies. After DR, an order may exist while its payment record is missing, or payment may have executed while order state was not restored.

### Cross-system consistency checks

For each logical transaction, reconcile:
- Order ID and status.
- Payment transaction ID and status.
- Inventory reservation ID.
- Event ID and broker offset/sequence.
- Audit record.
- Downstream projection or read model.

Verify business invariants such as:
- Paid orders must have a payment reference.
- No two payment effects for the same logical order.
- Reservations do not exceed valid quantities.
- Events confirmed processed must have business effects.
- Compensation steps must have final states.

### Do not take database RPO as journey RPO

A database may achieve RPO 0 while the event broker or external provider is out of sync. End-to-end RPO depends on the semantics of all critical steps. If one dependency cannot recover identically, a replay/reconciliation procedure or clear limitation statement is required.

## 11. Recovering from backups and snapshots

Backup restore differs from failover. Failover typically switches to a maintained replica; restore must recreate data from backups/snapshots and may require log replay.

### Steps to test

- Identify backups matching the scenario and retention.
- Verify backups are readable with valid checksums.
- Restore into the target environment.
- Replay transaction logs or events after the snapshot if architecture supports it.
- Verify schemas, keys, indexes, and encryption keys.
- Restore access permissions, secret references, and configuration.
- Run data integrity checks.
- Run synthetic journeys.
- Measure restore duration and business recovery duration.
- Reconcile actual RPO.

A backup job reporting success does not prove restore succeeds. The critical evidence is that data can be restored and used to complete journeys.

### Consistent backups

If a journey updates multiple datastores, taking snapshots of each datastore at different times can produce incompatible states. Identify:
- Snapshot consistency points.
- Transaction/log sequences.
- Quiesce or checkpoints.
- Restore order.
- Replay/compensation.
- Handling of external side effects.

Do not claim application-consistent backups if you only have independent snapshots without synchronization mechanisms.

## 12. Queues, events, and backlogs in DR recovery

After failover, the service may be ready to accept requests while consumers have not finished draining backlogs. Distinguish:
- Queue restored.
- Consumers running.
- Messages received.
- Business effects committed.
- Journey completed.

### Metrics to monitor

- Queue depth and oldest message age.
- Consumer lag and partition assignment.
- Enqueue rate and verified completion rate.
- Retry and dead-letter counts.
- In-flight messages.
- Event sequences/watermarks.
- Backlog drain time.
- Goodput of logical transactions.

Backlogs may be processed after synchronous journey RTO is met, if the business contract allows asynchronous parts to finish later. In that case, define separate recovery targets for asynchronous workflows. Do not hide a mandatory step by calling the journey complete prematurely.

### Calculating drain time

If initial backlog is \(Q_0\), new work arrival rate is \(\lambda\), and verified completion rate is \(\mu\), when \(\mu>\lambda\):

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

This is an estimate assuming relatively stable rates. Measure in practice using queue age, backlog, and goodput; attempt throughput is insufficient because retries can increase attempt counts without increasing completed logical operations.

## 13. Post-recovery correctness and durability checks

After the service resumes, check not only record counts but also relationships and states.

### Data checks

- Unique transaction IDs.
- No acknowledged writes lost beyond RPO.
- No duplicate side effects.
- Valid foreign keys/references.
- Versions do not regress.
- Ledgers balance.
- Valid state transitions.
- No orphaned records or ignored tombstones.
- ACKed events have durable results per contract.
- Unresolved transactions have owners and resolution plans.

### Durability checks

Select a set of transactions confirmed before the incident and verify they still exist after:
- Database restart.
- Replica promotion.
- Region failover.
- Backup restore.
- Log replay.
- Failback to original topology.

If the durability contract guarantees persistence only after quorum commit or a specific replication level, test at that exact level. Do not treat a success response as durable if API semantics do not promise it.

## 14. Designing end-to-end test cases

Each test case needs a business journey, RTO/RPO targets, transaction manifest, fault, measurement points, and expected results.

### Sample test case

**ID:** DR-JOURNEY-RTO-RPO-01

**Objective:** Measure RTO and RPO of the order placement and payment journey after losing the primary region.

**Preconditions:**
- Order journey described from start to final state.
- DR environment and failover procedure prepared.
- Synthetic accounts and payment sandbox ready.
- Each logical transaction carries a unique ID.
- Independent manifest records sent transactions and confirmed responses.
- Order, payment, inventory, and event states are queryable.
- RTO/RPO targets and stop conditions approved.

**Execution:**
1. Run steady synthetic journeys and record baseline.
2. Generate transactions with monotonically increasing IDs and sequences.
3. Record timestamps on send, response receipt, and commit confirmation if available.
4. Trigger the fault making the primary region unable to serve per scenario.
5. Record impact, detection, and failover timestamps.
6. Verify fencing of the old primary.
7. Wait for the DR region to accept traffic.
8. Run new synthetic journeys end to end.
9. Read back results from authoritative sources and record business recovery time.
10. Reconcile the transaction manifest against recovered data.
11. Classify missing, duplicate, unresolved, and compensated transactions.
12. Compute actual RTO/RPO and compare against targets.
13. Perform failback if in scope and repeat consistency checks.

**Pass criteria:**
- Business journeys complete accurately within target RTO.
- Data restored within RPO bounds.
- No acknowledged transactions lost outside policy.
- No duplicate payment/order effects.
- Invariants across order, payment, inventory, and events hold.
- Old primary fenced before accepting writes again.
- Backlogs and unresolved operations have clear statuses.
- Evidence sufficient to reconstruct timeline and outcomes.

## 15. Measuring distinct recovery durations

To avoid a single RTO number hiding bottlenecks, report distinct milestones:

| Metric | Definition |
|---|---|
| Detection time | T_detect - T_impact |
| Decision time | T_DR_decision - T_detect |
| Failover time | T_new_endpoint_ready - T_failover_start |
| Traffic restoration time | T_first_valid_request - T_impact |
| Business recovery time | T_journey_verified - T_impact |
| Data catch-up time | T_replication_caught_up - T_recovery_start |
| Reconciliation time | T_reconciliation_complete - T_recovery_start |
| Backlog drain time | T_backlog_target - T_drain_start |
| Failback time | T_original_topology_verified - T_failback_start |

Milestones may overlap when tasks run in parallel. Record a timeline rather than mechanically summing component durations.

Actual RTO must be compared against the target defined for that exact journey. If a journey has asynchronous steps allowed to complete later, report synchronous recovery duration and full workflow completion duration separately.

## 16. Designing the DR and fault injection matrix

| Scenario | Action | RTO/RPO to verify |
|---|---|---|
| Single instance loss | Stop instance | Routing and journey continuity |
| Single zone loss | Isolate zone | Failover capacity, replica state |
| Primary database loss | Block primary from serving | Replica promotion, acknowledged writes |
| Region outage | Isolate region | End-to-end journeys and data loss |
| Broker outage | Stop broker or consumers | Event durability and backlog |
| Test dataset corruption | Inject controlled corruption | Restore point and integrity |
| Backup restore | Restore snapshot | Restore duration and data point |
| External provider outage | Make provider unavailable | Pending/unknown transactions, replay |
| Control plane outage | Restrict orchestration | Manual/automated recovery path |
| DNS/routing issue | Alter test routes | Propagation and stale clients |
| Failback | Return to primary | Fencing, replication, and consistency |
| Partial recovery | Only one dependency recovers | Journey gating and degraded behavior |

Each scenario must define scope, owner, kill switch, safety bounds, and cleanup. Test only in permitted environments, using synthetic data and defined dependencies.

## 17. Observability and evidence to retain

### Timeline

- Experiment ID and Run ID.
- Scenario/Fault ID.
- T_fault, T_impact, T_detect, T_DR_start.
- Failover/promote/restore timestamps.
- T_first_valid_request.
- T_journey_verified.
- T_reconciliation_complete.
- T_failback_complete if applicable.

### Transaction data

- Logical transaction ID.
- Journey ID.
- Request/response result.
- Commit/durable acknowledgement timestamp.
- Database sequence/log position.
- Event ID and broker offset.
- Dependency transaction references.
- Recovered state.
- Reconciliation classification.

### Telemetry

- SLIs and error budgets.
- Latency and throughput.
- Replica lag, quorum, and leader state.
- Queue depth, oldest age, and goodput.
- Errors/retries/dead-letters.
- Resource saturation.
- Synthetic journey success.
- Data integrity checks.

Every artifact must link to Experiment ID, Run ID, build, config, topology, and scenario. Document sampling, missing telemetry, and clock offsets. If a source lacks data during the outage, mark a limitation rather than assuming zero errors.

## 18. Comprehensive pass/fail criteria

| Category | Pass | Fail |
|---|---|---|
| RTO | Mandatory journeys verified within deadline | Only components healthy while journeys fail to complete |
| RPO | Data recovery point within bounds | Acknowledged data loss exceeds threshold |
| Durability | Confirmed transactions exist post-recovery per contract | Committed data lost |
| Consistency | Cross-dependency invariants hold | Order/payment/inventory states mismatch |
| Idempotency | Retries/replays create no duplicate side effects | Duplicate transactions |
| Backlog | Mandatory tasks drain within deadline | Stalled queues or overdue tasks without owners |
| Security/access | Permissions and secret references restored properly | Recovery opens unintended permissions |
| Observability | Timeline and transactions traceable | Insufficient evidence to verify |
| Failback | Authority and data transferred safely | Split-brain or stale writes |
| Repeatability | Runbook and data sufficient to repeat | Recovery relied on undocumented steps |

Acceptance criteria must be agreed with business, operations, and data owners before testing. A test passes only when RTO, RPO, and correctness all meet the contract; good RTO does not compensate for exceeding RPO or vice versa.

## 19. Common mistakes

**Using container Running time as RTO.** Users may still be unable to complete journeys. Measure business recovery.

**Using replication lag as RPO.** Lag does not tell which transactions were actually lost after restore. Reconcile transaction IDs and watermarks.

**Checking only one API health endpoint.** Payment, inventory, or event steps may not have recovered. Run end-to-end synthetic journeys.

**Failing to record confirmed transactions before the incident.** Cannot prove whether data was lost. Use an independent transaction manifest.

**Treating timeouts as certain failures.** Operations may have committed. Look up by idempotency key before retrying.

**Reconciling only row counts.** Missing records and duplicate records can cancel each other out. Reconcile IDs, versions, invariants, and side effects.

**Summing every component's RTO.** Steps may run in parallel and journeys have distinct critical paths. Measure the end-to-end timeline.

**Ignoring queues and async workflows.** APIs may work while background work remains incomplete. Set separate targets for async completion.

**Failing to verify the old primary.** Failover can cause split-brain if the old primary still writes. Fence before promoting/rejoining.

**Not testing real restores.** A successful backup job does not prove data is restorable. Perform restores and verify journeys.

**Failing to distinguish provisional from durable data.** Callers may receive responses before committed replication levels. Define acknowledgement semantics.

**Changing targets after execution.** Compromises objective evaluation. Lock RTO/RPO and stop conditions before the run.

## 20. Checklist for measuring RTO/RPO across business journeys

### Before running

- [ ] Critical journeys and final outcomes defined.
- [ ] Mandatory dependencies and async steps classified.
- [ ] Target RTO/RPO approved per journey/dataset.
- [ ] RTO start and end milestones locked.
- [ ] RPO has clear data semantics, watermarks, and transaction identity.
- [ ] Synthetic data, transaction manifest, and authoritative sources ready.
- [ ] Build, config, topology, and backup/replication mode recorded.
- [ ] Fault scenario, stop conditions, owners, and kill switches prepared.

### During the test

- [ ] Journey probes run before, during, and after the incident.
- [ ] Fault, impact, detection, and recovery timestamps recorded.
- [ ] Failover/fencing and routing verified.
- [ ] Technical recovery and business recovery measured separately.
- [ ] Confirmed transactions tracked across datastores.
- [ ] Queues, consumer lag, retries, and backlogs observed.
- [ ] Telemetry includes correlation IDs and verified clock quality.

### After recovery

- [ ] Synthetic journeys complete and results read back from authoritative sources.
- [ ] Transaction manifest reconciled against recovered data.
- [ ] Missing, duplicate, unresolved, and compensated transactions classified.
- [ ] Invariants across order/payment/inventory/events verified.
- [ ] Actual RTO/RPO calculated per pre-run definitions.
- [ ] Backup restore or replica catch-up evidenced.
- [ ] Backlogs and async workflows meet deadlines.
- [ ] Failback creates no stale writers or split-brain.
- [ ] Evidence, limitations, and runbooks archived under Experiment ID/Run ID.

Measuring RTO and RPO across complete business journeys lets teams confirm what users actually need: being able to complete work again on time while preserving confirmed data within allowed bounds. When milestones are defined at the journey level, transactions carry IDs for reconciliation, failover/restore are validated with synthetic workflows, and invariants are verified across dependencies, DR reports reflect real recovery capability rather than merely green infrastructure dashboards.
