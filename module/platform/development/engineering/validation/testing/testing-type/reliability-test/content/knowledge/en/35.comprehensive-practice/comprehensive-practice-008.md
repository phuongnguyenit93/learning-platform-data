# Restoring Backups and Verifying Business Journeys Alongside RTO and RPO

A backup and restore drill is valuable only when it proves the service continues performing real work accurately after data is restored. Existing backup files, exit-code-zero restore commands, or booting processes are insufficient to conclude the system has recovered. Users must be able to log in, read data, create or update transactions, related services must observe one consistent valid state, and background jobs must resume without losing or duplicating business effects.

This practice builds an end-to-end recovery drill for an order management system. Learners create marker data before and after the recovery point, verify backups, restore into an isolated environment, boot dependencies in order, execute end-to-end business journeys, reconcile transactions, and calculate RTO/RPO from evidence. The same procedure adapts to other systems by substituting their business journeys and corresponding invariants.

## 1. Practice Objectives and Scope

After this exercise, you must be able to prove:

- The chosen recovery point and backup chain are usable.
- Necessary database, object/file, and message states are restored or rebuilt per runbook.
- Applications start with accurate versions, configurations, identities, and dependencies.
- A critical business journey completes end-to-end after restore.
- Data prior to the recovery point remains accurate; data outside the recovery point is classified per RPO.
- Events, queues, workers, and schedulers resume operating per policy.
- Retries or replays create no duplicate transactions or side effects.
- RTO and RPO are computed from agreed milestones rather than inferred from restore job status.
- Reports trace back to logs, metrics, transaction IDs, and reconciliation evidence.

Sample scope covers Order API, orders database, inventory service, payment sandbox, message broker, object storage, and notification worker. Not every system shares this exact architecture; map your real environment's dependencies and specify which components are restored, freshly provisioned, rebuilt, or replayed.

## 2. Distinguishing Recovery Outcomes

| Outcome | What Has Been Proven | What Still Needs Verification |
|---|---|---|
| Backup succeeded | Tooling produced artifacts per reported status | Are artifacts complete, decryptable, and restorable? |
| Restore succeeded | Data written to target per procedure | Are schemas, transactions, objects, permissions, and dependencies valid? |
| Application startup | Processes are running | Are readiness, connectivity, and business flows working? |
| Business validation | Selected journeys yield accurate outcomes | Out-of-scope flows and remaining backlogs |
| Recovery confirmed | Data, business, SLI, and RTO/RPO criteria met within tested scope | Untested limits or assumptions must be stated explicitly |

A restore job can report green while the application fails to connect to the database due to missing secrets. An API can return health 200 while order creation fails due to incomplete migrations. Consumers can replay old events and send duplicate notifications. Thus, backup/restore tool status is only part of the evidence.

## 3. Defining RTO and RPO Before Testing

### 3.1. RTO — Recovery Time Objective

RTO (Recovery Time Objective) is the maximum acceptable duration to restore a service according to defined criteria. Define precisely what "service restored" means.

Candidate milestones include:

- Processes started.
- Readiness reached.
- Read and write APIs operational.
- Primary business journey completes.
- SLIs return to target.
- Critical backlogs drained.

If the goal is restoring the order placement journey, do not stop the clock when database restore finishes or processes boot. Lock the end milestone before testing and apply it consistently across drills.

### 3.2. RPO — Recovery Point Objective

RPO (Recovery Point Objective) is the maximum acceptable data loss, typically expressed as a pre-incident time window. RPO must be verified against real data and confirmed transactions.

Distinguish:

- Transactions committed where clients received confirmation.
- Transactions committed where responses were lost.
- Requests uncommitted or rolled back.
- Messages received without durable effects yet.
- Events emitted but not yet processed by consumers.

Do not treat every timed-out request as lost data; its state may be unknown. Query by transaction ID or operation ID.

### 3.3. Locking Measurement Criteria

Before running, document:

- `T0`: when the incident or recovery request begins.
- RTO end milestone: when the business journey and SLIs satisfy criteria.
- Recovery point: chosen timestamp, log position, sequence, or backup chain.
- How the final pre-incident confirmed transaction is identified.
- How data loss intervals are calculated and how `UNKNOWN` transactions are handled.
- The post-restoration stability observation window.

Never adjust RTO/RPO definitions after seeing results, as that invalidates comparisons.

## 4. Preparing a Safe Drill Environment

### 4.1. Environment Isolation

Restore into an isolated DR or test environment. Verify:

- Target database is not production.
- Buckets, volumes, and queues use isolated namespaces.
- DNS and service discovery point to test endpoints.
- Payments, emails, shipping, and partner APIs hit sandboxes or mocks.
- Test accounts and data produce zero real user side effects.
- Logs and telemetry can be collected without exposing secrets.

Never run destructive operations or overwrite the sole backup source. Preserve original artifacts so drills remain repeatable.

### 4.2. Mapping Dependencies

Document components and startup dependencies:

| Component | Role | Recovery Method | Readiness Condition |
|---|---|---|---|
| DNS/network | Routes to DR | Provision or reconfigure | Resolves intended endpoints |
| Identity/secrets | Issues identities and credentials | Restore or grant DR permissions | Workloads fetch tokens/secrets |
| Database | Transactional data | Restore snapshot and logs | Accepts queries/commits |
| Object storage | Files and receipts | Restore or replicate | Objects readable with matching checksums |
| Broker | Events and queues | Restore metadata/offsets or recreate | Producers/consumers connect |
| Application | APIs and business logic | Deploy compatible version | Readiness and smoke tests pass |
| Workers/schedulers | Background work | Deploy and resume checkpoints | Jobs process safely |
| External integrations | Payment/email/shipping | Sandbox or DR endpoints | Contract tests pass |

Actual ordering must follow the dependency graph. Some systems require identity before secrets; databases need encryption keys; workers must start only after databases and brokers are ready. State explicit conditions rather than enforcing one rigid order across all modules.

### 4.3. Assigning Owners and Stop Conditions

Assign a coordinator, restore operator, data verifier, and SLI observer. Document communication channels and abort mechanisms.

Abort the drill if:

- Traffic or credentials risk touching production.
- Backup chains or encryption keys fail verification.
- Critical telemetry loses observability.
- Load or backlogs affect shared systems.
- Test data produces unintended side effects.
- Uncontrolled data discrepancies emerge.

## 5. Creating Marker Data and Business Journeys Before Backup

### 5.1. Creating Reconcilable Markers

Before creating the backup, generate test records with unique IDs:

- Test customer and shipping address.
- A product with known inventory quantity.
- A completed order prior to the recovery point.
- An order in `PENDING` state to test incomplete state handling.
- An object/file with a known checksum.
- An event with explicit event ID and sequence.

Record business keys, transaction IDs, UTC timestamps, states, and client confirmation outcomes. Avoid relying solely on timestamps without stable IDs; clocks can skew or collide.

### 5.2. Creating Transactions on Both Sides of the Recovery Point

To measure RPO, create transactions before and after the expected recovery point:

1. Create and confirm transaction A before the recovery point.
2. Verify A committed per contract and record its transaction ID.
3. Create transaction B after the recovery point.
4. When testing point-in-time recovery, record whether B sits past the chosen timestamp/sequence.
5. After restore, reconcile A and B against recovery policy.

Transaction A must survive if covered by the recovery point's durability contract. Transaction B may be absent if it falls beyond the recovery point; explicitly record whether that loss sits within RPO or violates commitments.

### 5.3. Saving Business Expectations

Create an expectation table outside the restored system—or a separately managed test artifact—containing:

- Entity IDs.
- Critical fields.
- Expected states.
- Quantities and totals.
- Relationships among order, payment, and reservation.
- Event IDs and object checksums.
- Which operations received client confirmation.

Never use the restored data itself as the sole source of truth for expected correctness; keep an independent expectation baseline.

## 6. Selecting and Verifying Backups

Prior to restore, record:

- Backup ID and creation timestamp.
- Backup type: full, incremental, snapshot, or log backup.
- Artifact list and dependency chain.
- Database engine/version and schema version.
- Encryption key/version and decryption permissions.
- Checksums, manifests, and sizes.
- Origin and failure domain.
- Transaction log position or sequence if available.

Verify artifacts are readable, manifests are valid, and all components are present. For incremental or point-in-time recovery, verify the entire chain from the full backup to the target recovery point.

Never assume a backup is restorable merely because files exist or sizes match prior runs. Run tooling integrity checks and log outcomes.

## 7. Executing Restore per Runbook

### 7.1. Recording the Start Milestone

Record `T0` per drill definition, experiment ID, coordinator, and initial state. If `T0` is when the fault triggers, do not substitute the moment an operator starts reading the runbook.

### 7.2. Restoring Foundational Data

Follow the system runbook:

1. Prepare target and access permissions.
2. Provide encryption keys or decryption access.
3. Restore full backup.
4. Apply incrementals or transaction logs up to the recovery point.
5. Check database recovery state.
6. Restore objects/files and verify checksums.
7. Restore or recreate broker metadata, topics, queues, and consumer state per design.
8. Record completion timestamps for each component.

If data spans multiple systems, coordinate consistency across them—using coordinated snapshots, quiescing, sequence watermarks, or post-restore reconciliation. Never assume database and object storage snapshots automatically align to the exact same instant.

### 7.3. Checking Data Before Opening Traffic

Verify:

- Database opens and schema matches version.
- Migrations match the application.
- Transaction logs replayed up to the chosen point.
- Primary/replica roles are accurate.
- Sequences/identity counters have not regressed unexpectedly.
- All objects exist with matching checksums.
- Broker topics/queues and offsets/checkpoints are valid.
- Secrets, certificates, and service identities work.

Do not open real user traffic during drills. Run smoke tests first with test accounts and data.

## 8. Starting Applications and Verifying Dependencies

### 8.1. Booting Along the Dependency Graph

Reference ordering:

1. Network, DNS, and service discovery.
2. Identity providers, secrets, and encryption access.
3. Databases and storage.
4. Brokers, queues, and event infrastructure.
5. Application APIs.
6. Workers, schedulers, and consumers.
7. Routing/load balancers in the DR environment.

Adjust to real dependencies. If workers boot before databases or schemas are ready, they may consume messages and fail mid-processing.

### 8.2. Readiness and Health

Verify separately:

- Process startup.
- Liveness.
- Readiness.
- Dependency probes.
- Business probes.
- Worker readiness.

Readiness must reflect eligibility to serve intended traffic. A health endpoint returning 200 merely because the process is alive does not prove database writes, payment sandboxes, or queue consumers work.

### 8.3. Verifying Configuration and Identity

Verify database endpoints, buckets, brokers, regions, feature flags, timeouts, retry policies, connection pools, and application versions. Verify secrets and certificates are valid and service accounts hold least-privilege permissions.

Never print real secrets into logs or reports. Record config fingerprints, secret versions, or permission check outcomes to prove accurate configuration.

## 9. Running End-to-End Business Journeys

Sample journey for an order system:

1. Log in as the test customer.
2. Read the customer and product existing before the recovery point.
3. Create a new order with a unique business key.
4. Check inventory reservation.
5. Execute payment authorization on sandbox.
6. Transition order to confirmed state.
7. Emit `OrderConfirmed` event.
8. Consumer updates read model or downstream state.
9. Worker creates a test shipment or records shipment request.
10. Notification worker processes notification record in test mode.
11. Re-read order, payment, reservation, and event for reconciliation.

### 9.1. Verifying Pre-Backup Data

Re-read markers created prior to the recovery point:

- Customers and products retain critical fields.
- Completed orders have accurate statuses and totals.
- Payment records match orders.
- Reservations match quantities.
- Objects/files open with matching checksums.
- Events or read models reflect consistent sequences.

### 9.2. Verifying the New Write Path

Create a fresh post-restore transaction, commit it, and read it back from the authoritative source. Check constraints, transactions, and emitted events. Use unique IDs to enable reconciliation.

### 9.3. Verifying Idempotency

Resend the same operation with the same idempotency key per contract:

- No second order created.
- Inventory not reserved twice.
- No second payment created.
- No duplicate business side effects emitted.
- Returned response or state stays consistent with the original operation.

This check is especially vital when pre-incident requests might have committed without clients receiving responses.

## 10. Verifying Queues, Workers, and Background Jobs

After restore, background processing may require replay or resumption:

- Queue depth and oldest message age.
- Consumer groups, partition assignments, and offsets.
- Outbox/inbox states.
- Job checkpoints and leases.
- Retry counts and dead-letter queues.
- Schedulers and missed-execution policies.

Never reset offsets or replay all events merely to watch consumers run. Select test message sets with clear IDs and record offsets/checkpoints beforehand.

### 10.1. Checking Messages Processed Before ACK

A consumer may have committed data then crashed before ACKing. After restore, the message may redeliver. Verify idempotency or inbox mechanisms prevent duplicate side effects.

### 10.2. Checking In-Flight Jobs at Incident Time

`PENDING` or `IN_PROGRESS` jobs must be classified:

- Not yet started; safe to run.
- Checkpointed; safe to resume.
- Side effect already triggered without recorded completion.
- Unknown outcome; query the authoritative source.
- Expired; skip or compensate per policy.

Do not mark every incomplete job as failed. Determine actual outcomes before retrying.

### 10.3. Controlled Backlog Draining

Measure arrival rate, completion rate, queue depth, and oldest age. Set concurrency caps so newly restored databases or dependencies are not overloaded. Define priorities, retry backoffs, and criteria for routing jobs to manual review.

## 11. Reconciling Data and Business Invariants

After the end-to-end journey, reconcile data across all involved components.

Sample invariants:

- Every confirmed order has the proper payment state per policy.
- One order does not hold multiple active reservations beyond design.
- Inventory counts are non-negative.
- Order totals match line items, discounts, and taxes.
- Transactions confirmed prior to the recovery point survive in data.
- Processed events produce no duplicate side effects.
- Object keys referenced in the database have corresponding objects.
- Versions or sequences never regress.
- Completed jobs have durable results.

### 11.1. Classifying Reconciliation Results

| Result | Meaning | Action |
|---|---|---|
| PRESENT_AND_VALID | Data exists and is valid | Pass |
| MISSING_WITHIN_RPO | Data lies past recovery point within acceptable RPO | Record data loss window |
| MISSING_BEYOND_RPO | Confirmed data missing beyond RPO | Fail |
| DUPLICATE | Multiple records or side effects for one operation | Investigate idempotency/replay |
| UNKNOWN_OUTCOME | Unclear whether operation committed | Query authoritative ledger/provider/logs |
| STALE | Data exists but has not converged within bounds | Wait for catch-up or repair recovery |
| INCONSISTENT | Related services or records disagree | Reconcile/repair per runbook |

Do not delete or alter bad records before preserving evidence. Retain lists of business keys, transaction IDs, and before/after states to explain results.

## 12. Computing RTO from the Actual Timeline

Record UTC milestones:

| Milestone | Meaning |
|---|---|
| T0 | Incident or recovery request begins |
| T1 | Backup selected and accessible |
| T2 | Database restore complete |
| T3 | Essential dependencies ready |
| T4 | Application processes started |
| T5 | Readiness achieved |
| T6 | Business smoke test passes |
| T7 | Primary business journey succeeds |
| T8 | SLIs meet thresholds across confirmation window |
| T9 | In-scope backlogs and reconciliation complete |

If the RTO definition ends when core business flows are served stably, select `T8` as the end milestone. If the contract defines a different endpoint, state it explicitly. Never substitute `T2` or `T4` while the service cannot yet serve users.

Formula:

    Actual RTO = timestamp recovery criteria met - T0

Compare actual RTO against the target. Also record component durations to see where time went: backup selection, restore, dependency bootstrap, startup, validation, or backlogs.

## 13. Computing RPO Using Confirmed Transactions

Suppose a fault begins at 10:10:00 UTC. The final client-confirmed transaction prior to the fault carries timestamp 10:09:50. After restore, the latest verifiable transaction in the recovered data carries timestamp 10:07:30.

Interval from fault to recovery point:

    Actual RPO = 10:10:00 - 10:07:30 = 2 minutes 30 seconds

In this example, confirmed transactions between 10:07:30 and the fault must be listed and reconciled. Missing confirmed transactions represent actual data loss; timed-out or uncommitted requests stay `UNKNOWN` until queried.

Timestamps serve as an intuitive presentation. Where systems maintain transaction logs, sequences, or offsets, use those to establish exact ordering and recovery points. Clock skew between clients and databases can distort timestamp-only math.

### 13.1. RPO Is Not Just the Backup Timestamp

Point-in-time recovery replays logs after a snapshot, so the actual recovery point can be newer than the full backup timestamp. Conversely, missing log chains or replica lag can push the recovery point older than expected.

Record:

- Backup timestamp.
- Final replayed log/sequence/offset.
- Final pre-fault confirmed transaction.
- Final post-restore present transaction.
- List of missing or `UNKNOWN` transactions.
- Data loss interval and target RPO.

## 14. Illustrative Drill Timeline

Timestamps below are hypothetical examples demonstrating reporting format:

| UTC | Event | Evidence |
|---|---|---|
| 09:55:00 | Baseline SLIs steady, low queues | Dashboards and synthetic probes |
| 10:00:00 | T0: recovery drill begins | Experiment record |
| 10:01:00 | Recovery point and backup chain selected | Manifest and restore plan |
| 10:04:00 | Database restore complete | Restore logs |
| 10:06:00 | Object and broker states ready | Checksums, broker metadata |
| 10:08:00 | DR DNS, identity, and secrets verified | DNS/auth probes |
| 10:10:00 | Application processes started | Startup logs |
| 10:11:00 | Readiness achieved | Health probes |
| 10:13:00 | Read/write smoke test succeeds | Request ID and transaction ID |
| 10:16:00 | End-to-end order journey succeeds | Business test report |
| 10:19:00 | SLIs meet thresholds across confirmation window | SLI dashboard |
| 10:27:00 | Critical backlogs drained | Queue/worker metrics |
| 10:32:00 | Reconciliation complete | Reconciliation report |

If RTO ends at 10:19 per the example definition, actual RTO is 19 minutes. Against a 15-minute target, the drill missed RTO even though the restore job itself took only 4 minutes. This reveals that dependency bootstrap and validation consumed significant time.

## 15. Post-Restore SLI/SLO Verification

A single successful request does not prove service stability. Select a confirmation window with sufficient duration and sample size:

- Success rate of core business flows.
- Error rates by endpoint and error type.
- p95/p99 latency.
- Timeout and retry rates.
- Queue depth and oldest message age.
- Consumer lag and processing rate.
- Data freshness and replication lag.
- Workflow completion rate.
- Rate of `UNKNOWN` transactions or those needing reconciliation.

When traffic is low, apply a synthetic workload with dedicated IDs. Record request counts and sample limits. Distinguish restored core APIs from secondary features still in degraded mode.

## 16. Additional Fault Scenarios to Test

After the baseline run, expand the drill with individual faults:

| Fault | Question to Verify |
|---|---|
| Corrupted backup artifact | Do integrity checks catch corruption before restore? |
| Missing transaction log | Does restore halt clearly instead of reporting false success? |
| Inaccessible key or secret | Does dependency bootstrap detect and report properly? |
| Schema version mismatch | Does the app reject or run migrations safely in order? |
| Stale broker offsets | Do consumers avoid replays causing duplicates? |
| Missing objects | Does reconciliation catch broken references? |
| Replica lag | Is recovery point verified from actual restored data? |
| Response lost after commit | Are `UNKNOWN` outcomes queried before retrying? |
| Worker restart | Do jobs resume from checkpoints preserving idempotency? |
| Stale DNS or endpoints | Does the app connect strictly to DR targets? |

Do not combine all faults in the first run. Each run needs its own hypothesis, scope, stop conditions, and expected results to isolate failures.

## 17. Evidence to Preserve

| Category | Artifacts |
|---|---|
| Plan | Scope, dependency map, runbook version, RTO/RPO, stop conditions |
| Backup | Backup ID, manifest, checksums, encryption key version, chain |
| Restore | Restore commands/logs, target, timestamps, log positions, outcomes |
| Application | Version, config fingerprint, startup/readiness, dependency probes |
| Business test | Test ID, business keys, request IDs, expected/actual results |
| Data | Transaction IDs, markers, object checksums, invariants, reconciliation |
| Async | Event IDs, offsets, checkpoints, queue depth, retries, DLQs |
| Observability | SLIs/SLOs, latency, error rates, backlogs, timeline |
| RTO/RPO | T0, recovery milestones, final transactions, calculations |
| Review | Conclusions, limitations, owners, action items |

Store UTC timestamps, environment names, versions, and experiment IDs. Protect sensitive data; exclude unnecessary secrets, tokens, or personal data from artifacts.

## 18. Execution Checklist

| Phase | Verification Question |
|---|---|
| Pre-test | Are scope, owners, isolated environment, and stop conditions clear? |
| RTO/RPO | Are start/end milestones and recovery point definitions locked? |
| Markers | Do pre/post-recovery-point transactions have independent IDs? |
| Backup | Are manifests, checksums, keys, and backup chains valid? |
| Restore | Did database, object, and broker states restore per runbook? |
| Dependencies | Are DNS, network, identity, secrets, and certificates accurate? |
| Application | Do versions, schemas, configs, liveness, and readiness pass? |
| Business | Do read/write journeys and end-to-end flows succeed? |
| Async | Are queues, consumers, schedulers, and job checkpoints accurate? |
| Idempotency | Do retries/replays avoid duplicate side effects? |
| Data | Do confirmed transactions, invariants, and object references match? |
| SLIs | Are success rate, latency, error rate, and freshness stable? |
| RTO | Does actual service milestone fall within target? |
| RPO | Does loss of confirmed transactions fall within limits? |
| Evidence | Does every conclusion have supporting logs, metrics, traces, or reconciliation records? |

## 19. Drill Report Template

**Objective and scope:** [service, dependencies, region, business flows].

**Environment:** [DR/test target, versions, configs, identity, external sandboxes].

**Target RTO/RPO:** [definitions of end milestone and recovery point].

**Backup:** [backup ID, timestamp, chain, checksums, keys, integrity results].

**Restore:** [components, step timings, log positions, errors].

**Application readiness:** [startup, liveness, readiness, dependency probes].

**Business journey:** [steps, business keys, request IDs, expected/actual].

**Async processing:** [queues, events, jobs, checkpoints, retries, backlogs].

**Data reconciliation:** [present, missing, duplicate, UNKNOWN transactions, invariants].

**Actual RTO:** [T0, service milestone, duration, target].

**Actual RPO:** [fault time, recovery point, final transaction, data loss window].

**SLIs/SLOs:** [success rate, latency, error rate, stable window].

**Limitations:** [sandboxes/mocks, untested dependencies, missing data or telemetry].

**Conclusion:** [pass/fail, evidenced root causes, action items, owners, due dates].

## 20. Conclusion Criteria

Declare the drill passed only when:

1. Artifacts and backup chains are verified.
2. Restore completes up to the selected recovery point.
3. Dependencies and applications boot with accurate configuration.
4. Core business journeys execute end-to-end.
5. Confirmed data and invariants lie within acceptable limits.
6. Queues, workers, and schedulers resume safely.
7. SLIs meet criteria across a stable window.
8. RTO and RPO are calculated from evidence and meet targets.

If a primary business flow was not tested, do not report "full recovery." Report partial recovery and explicitly state missing capabilities. If transactions have indeterminate states, keep them `UNKNOWN` with a lookup plan; never treat them as successes or failures by assumption.

## 21. Takeaways

A meaningful restore drill spans from backup artifacts to real business journeys. Create markers and transaction IDs beforehand, verify the recovery point, restore into an isolated environment, boot dependencies in proper order, validate applications, and run end-to-end read/write flows. Then reconcile databases, objects, events, queues, and side effects.

RTO runs until the service reaches defined serving criteria—not when the restore command exits. RPO is proven by confirmed transactions and surviving post-recovery data, accounting for log positions or sequences rather than backup timestamps alone. Combining timelines, SLIs/SLOs, and reconciliation separates technical restoration from business recovery. Only with independent evidence across data, user journeys, and time targets can an organization confirm its system recovered properly.
