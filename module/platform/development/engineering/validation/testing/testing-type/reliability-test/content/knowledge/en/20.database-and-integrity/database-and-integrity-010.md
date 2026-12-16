# Preserving Pre-Incident and Post-Incident Data State Evidence

*Chapter: Database and Integrity*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, a reliability test can conclude that the system preserves data only when the team holds sufficiently reliable evidence of pre-incident state, changes occurring during the incident, and post-recovery state. Screenshots, a single “commit succeeded” log line, or matching record totals are usually insufficient. Data can be lost and replaced by other records, duplicated, reordered, diverge between databases and object storage, or be restored from a point failing RPO.

Data-state evidence must answer specific questions:

- Before the fault, which transactions committed and were acknowledged to callers?
- Were any transactions in-flight or of indeterminate outcome when the incident struck?
- Which timestamps correspond to snapshots, transaction logs, replication positions, and checkpoints?
- After restart, failover, or restore, which data survived, went missing, duplicated, or changed?
- Do business relationships and invariants still hold?
- Did derived data such as caches, search indexes, outbox/inbox, and objects converge with authoritative sources?
- Can another engineer re-verify the conclusions from saved artifacts?

This lesson guides how to design an evidence plan prior to execution, capture consistent state, record transaction and recovery positions, protect artifact integrity, compare pre/post data, and reach evidence-backed conclusions against RPO/RTO. The focus is on building a traceable evidence chain from request to transaction, record, event, and post-recovery state.

## 1. Why Must Pre- and Post-Incident Evidence Be Preserved?

### 1.1. Post-Incident State Does Not Explain What Happened

Suppose a database holds 10,000 orders before failover and still holds 10,000 orders after failover. Comparing counts alone does not prove data is accurate. One order may have vanished while another duplicated, leaving the total unchanged.

Similarly:
- Monetary totals may match while one specific payment is missing.
- Queue depth may be zero while messages were skipped.
- A snapshot may restore cleanly yet lack already acknowledged transactions.
- A replica may catch up yet apply data out of order.
- An API may return success after recovery while reading from a stale cache.
- A record may survive while its business state or referential link is corrupted.

Pre-incident evidence provides the baseline. During-incident evidence shows which operations were accepted, in-flight, or indeterminate. Post-incident evidence enables reconciling these states against recovered data.

### 1.2. Evidence Must Distinguish Three Layers

| Layer | Question | Example Evidence |
|---|---|---|
| Data state | Which data and relationships currently exist? | Snapshots, query exports, checksums, row identities |
| Change history | Which transactions/events occurred? | WAL/redo logs, LSNs, binlogs, transaction IDs, broker offsets |
| Observed behavior | What did the system answer or acknowledge? | Request IDs, responses, ACKs, traces, business receipts |

All three layers must be linked. A transaction log can prove a commit yet cannot prove the client received a response. An HTTP 200 proves the server returned success, yet without a transaction reference it is hard to confirm which record must exist after restore.

### 1.3. Evidence Is Part of Test Design

Do not wait until a test fails to figure out how to extract data. Before injecting faults, define:
- Business entities to inspect.
- Stable IDs for pre/post queries.
- Authoritative data sources.
- Transaction and log positions to record.
- How consistent snapshots are captured.
- Where artifacts are stored and who has read access.
- How artifact integrity is verified.
- How sensitive data is handled.
- Conditions sufficient to conclude pass, fail, or inconclusive.

Without a baseline or transaction inventory, many post-incident outcomes cannot be classified.

## 2. The Evidence Chain Model

### 2.1. Linking from Intent to Durable State

A strong evidence chain links:

**Run ID → Operation ID → Request ID → Transaction ID → Business ID → Event/Message ID → Recovery position → Post-recovery record.**

Example of an order-creation request:
1. Test harness generates an operation ID.
2. Client sends a request with an idempotency key.
3. API records request ID and trace ID.
4. Database commits a transaction with a transaction ID or commit position.
5. Business record has an order ID.
6. Outbox emits an event with an event ID.
7. Broker stores the message at a partition/offset.
8. Consumer writes inbox and downstream effect.
9. After failover, the team re-queries the order, event, offset, and downstream record.

Components do not necessarily share the exact same ID. Maintain a correlation map to link references.

### 2.2. Evidence Graph

Relationships can be modeled as:

~~~mermaid
flowchart TD
    A["Run ID"] --> B["Operation ID"]
    B --> C["Request / Trace ID"]
    C --> D["Transaction ID"]
    D --> E["Business record ID"]
    D --> F["Commit position / LSN"]
    E --> G["Outbox event ID"]
    G --> H["Broker message ID / offset"]
    H --> I["Consumer inbox record"]
    I --> J["Downstream business effect"]
    F --> K["Backup / restore point"]
    K --> L["Post-recovery query result"]
    J --> M["Reconciliation report"]
    L --> M
~~~

The evidence graph spots broken links. If a request ID lacks a transaction ID, check logs or query via business references. If a broker offset cannot link back to a business operation, enrich event metadata.

### 2.3. IDs Must Be Stable and Never Reused

Use unique IDs scoped per run or operation:
- Run ID: one test execution.
- Fault ID: one specific fault injection.
- Operation ID: one business intent.
- Request ID: one request transmission attempt.
- Transaction ID: one database or provider transaction.
- Business ID: order/payment/account ID.
- Event ID: one emitted event.
- Message ID: one message in a broker.
- Snapshot ID: backup artifact.
- Recovery ID: one restore/failover action.

Do not reuse IDs across runs if doing so mixes data in queries. Prefix IDs by run for easy filtering, while keeping secrets and personal data out of IDs.

## 3. Identifying Authoritative Sources and Evidence Scope

### 3.1. Source of Truth

Before comparing, know which system is authoritative for each data type.

| Data | Typical Authoritative Source | Derived Data |
|---|---|---|
| Orders | Order database | Search index, cache, analytics |
| Payments | Payment ledger or provider record per contract | Dashboards, reporting projections |
| Inventory | Inventory ledger/database | Quantity cache, search |
| Files/objects | Object store and manifest | Database references, CDN cache |
| Message processing | Business transaction and inbox/outbox | Consumer metrics, dashboards |
| User/session | Identity store | Token cache, local session cache |
| Search documents | Source database/event log | Search index |
| Job execution | Durable job store | Scheduler memory state |

Do not assume a single database is always authoritative. For external payments, the provider may be authoritative for charges while the internal ledger is authoritative for internal accounting. Document how the two sides reconcile.

### 3.2. Sampling Scope

You can inspect:
- All records in a small test dataset.
- All operation IDs in a run.
- An isolated partition or tenant.
- An LSN/sequence range.
- Aggregate business invariants.
- Targeted samples at pre/post-fault boundaries.

Sampling suits trend checks or massive datasets, yet cannot prove zero loss of critical transactions without a complete inventory. Document scope, filter predicates, expected counts, and uncovered regions.

### 3.3. Separating Test Data from Real Data

Use dedicated tenants, schemas, databases, or namespaces whenever possible. Build fixtures with unique IDs and synthetic data. If production-like data must be used, mask or tokenize it and retain only fields required for invariants.

Never include passwords, tokens, private keys, personal data, or payment credentials in evidence bundles. Artifacts must enforce access controls and proper retention.

## 4. Capturing Pre-Incident State

### 4.1. Baseline Snapshot

Before injecting a fault, record:
- Database/schema/cluster identity.
- Primary/leader and replication topology.
- Snapshot ID and timestamp.
- Transaction log position or LSN.
- Replication lag and replica positions.
- Row counts by entity/partition.
- Business ID inventory.
- Business aggregates such as balances, totals, or stock counts.
- Unique constraint and referential integrity status.
- Outbox/inbox state.
- Broker topic/partition/offsets and queue depth.
- Object manifests, versions, and checksums.
- Cache generations or watermarks if applicable.
- Build, schema version, and config version.

Baselines must carry explicit timestamps and snapshot consistency definitions. If tables are exported at different moments, relationships between them may fail to reflect a single consistent state.

### 4.2. Consistent Snapshots

There are several ways to capture snapshots:
- Database-native snapshots or backups with consistency guarantees.
- Transactional snapshots/appropriate isolation levels.
- Storage snapshots coordinated with database checkpoints.
- Logical exports inside a single snapshot transaction.
- Brief write quiesce followed by capture.
- Snapshots from a replica confirmed synced to the required position.

Choose a method matching the engine and workload. Do not assume copying data directory files while a database is running yields a consistent backup. For distributed databases, understand snapshot consistency across shards/partitions and coordinators.

### 4.3. Recording Exact Timestamps and Log Positions

A timestamp alone cannot pinpoint database state. Also record:
- Database system identifier or cluster ID.
- LSN, SCN, transaction sequence, or equivalent log sequence.
- Snapshot start/end times.
- Checkpoint position.
- Replica replay position.
- Active transactions if any.
- Isolation level or snapshot token.

Terminology and retrieval commands differ by engine. Use official tools and preserve raw outputs with timestamps.

### 4.4. Baseline Queries

Example summary query by business key:

~~~sql
SELECT
    status,
    COUNT(*) AS record_count,
    SUM(amount) AS total_amount
FROM orders
WHERE test_run_id = :run_id
GROUP BY status
ORDER BY status;
~~~

Retrieving the identifier list:

~~~sql
SELECT order_id, customer_ref, status, amount, version, updated_at
FROM orders
WHERE test_run_id = :run_id
ORDER BY order_id;
~~~

Checking orphan references:

~~~sql
SELECT o.order_id
FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE o.test_run_id = :run_id
  AND c.customer_id IS NULL;
~~~

Queries must match the actual schema and run against a snapshot or read-only view with known consistency. Record query version, parameters, isolation level, timestamp, and returned row count.

## 5. Recording Transaction Inventory Before and During Faults

### 5.1. Transaction Inventory

The transaction inventory lists operations to reconcile. For each operation, capture:

| Field | Purpose |
|---|---|
| Run ID | Links to the test run |
| Operation ID | Identifies business intent |
| Idempotency key | Identifies retries of the same intent |
| Request ID | Links to a specific submission |
| Business ID | Record expected to exist |
| Transaction ID | Links to commit/rollback |
| Started at | Start milestone |
| Acknowledged at | Milestone when client received confirmation |
| Outcome before fault | Committed, rejected, pending, or unknown |
| Expected effect | Expected business outcome |
| Evidence reference | Log/trace/query artifact |

Record the inventory before injection to avoid losing track of in-flight requests if processes or databases fail.

### 5.2. Classifying Outcomes

| Outcome | Meaning | Post-Recovery Reconciliation |
|---|---|---|
| Acknowledged success | Caller received confirmation of success | Business effect must exist per contract |
| Confirmed rollback/failure | Transaction did not commit | Corresponding effect must not exist |
| Pending | Started without final outcome yet | Query transaction/log or reconcile |
| Unknown | Client does not know commit/rollback | Do not guess; look up by ID |
| Asynchronous accepted | Enqueued without finishing yet | Check message durability and processing state |

An HTTP 202 or “accepted” does not mean the business transaction completed. Explicitly note whether an acknowledgement means acceptance, commit success, or completion.

### 5.3. Commit/Response Window

A critical scenario is a transaction committing while its response is lost. Preserve:
- Request ID.
- Idempotency key.
- Transaction ID or commit position.
- Business ID.
- Commit timestamp.
- Timeout timestamp.
- Retry request ID.
- Post-retry outcome.

After recovery, reconcile business effect counts and returned responses. Retries must keep the same idempotency key when representing the same intent.

### 5.4. Open Transactions

If a fault strikes while a transaction is active:
- Record transaction/session ID if exposed by the engine.
- Record lock/wait state and transaction age.
- Determine whether the engine rolls back automatically or recovery logs replay it.
- Do not query mutating state without recording isolation/consistency.
- Post-recovery, verify whether the transaction committed or rolled back.
- Verify locks are no longer held by zombie sessions.

## 6. Evidence from Transaction Logs, WAL, and Replication

### 6.1. Transaction Logs

Transaction logs record changes needed for durability and recovery. Depending on the engine, they may be called WAL, redo log, binlog, journal, or transaction log.

Information to record:
- Log sequence range.
- Checkpoints.
- Relevant commit/prepare records.
- Backup chain.
- Recovery target.
- Replay start/end.
- Errors or skipped/corrupt segments.
- Replication acknowledgements/positions.

Do not dump entire logs into reports. Save references and excerpts filtered by transaction ID or sequence range, ensuring artifacts contain no secrets.

### 6.2. LSN/SCN and Recovery Points

Log positions indicate how far data was written or replayed. On failover:
- Record pre-incident primary position if still accessible.
- Record replica replay/receive position.
- Record position chosen at promotion.
- Record gap between primary and replica.
- Record transaction acknowledgement timestamps.
- Record post-recovery log position.

Evaluate RPO from recoverable data against writes acknowledged within the committed scope. A replica position close to the primary does not by itself prove every acknowledged transaction has been replayed.

### 6.3. Replication Acknowledgements

Understand replication semantics:
- Async replication can acknowledge before replicas receive or replay transactions.
- Semi-sync waits for a specific confirmation condition.
- Sync replication waits for durability on one or more replicas per configuration.
- Quorum/consensus databases commit per term/index/quorum semantics.

Record the exact condition under which the system considers a transaction durable. Do not write “replicated” if you only know the replica received the log without replaying it or satisfying quorum policy.

### 6.4. Split-Brain Evidence

During failover, capture:
- Leader/primary identity before and after.
- Epoch/term/generation.
- Quorum state.
- Fencing events.
- Write endpoints and routes.
- Transactions accepted on each site.
- Evidence the old site can no longer accept writes.

If two primaries accepted writes simultaneously, post-incident snapshots may hold divergent state. Row counts alone cannot determine consistency.

## 7. Evidence from Brokers, Inbox, and Outbox

### 7.1. Broker State

For message-driven services, baselines require:
- Cluster/topic/queue identity.
- Partitions and leaders.
- Pre-fault offsets/sequences.
- Consumer groups and members.
- Committed offsets.
- Lag and oldest message age.
- Retry/DLQ counts.
- Retention and replication state.

After restart/failover, capture the same metrics to determine which messages may be redelivered or remain unprocessed.

### 7.2. Inbox/Deduplication

If consumers use an inbox table, record:
- Consumer name.
- Message ID.
- Processed timestamp.
- Business reference.
- Transaction ID if present.
- Unique constraints.
- Inbox snapshot or query output.

Business effects and inbox records should commit in the same transaction if atomic deduplication is required. After restart, if the business row survives while the inbox record is lost, redelivery can cause duplicates. If the inbox record survives while the business row is lost, the consumer may skip a message needing replay.

### 7.3. Outbox

Outbox evidence needs:
- Event ID.
- Aggregate/business ID.
- Sequence/version.
- Creation timestamp.
- Publish attempts.
- Published checkpoint.
- Broker acknowledgement or reference.
- Consumer outcome.

Publishers may resend events after lost acknowledgements. Thus, one outbox event may be published multiple times while consumers still produce a single business effect per semantics.

### 7.4. End-to-End Reconciliation

For each operation, reconcile:
- Business transaction.
- Outbox event.
- Broker message/offset.
- Inbox record.
- Downstream business effect.

Do not check only that queue depth is zero. Queues can be empty because messages were dead-lettered, expired, or skipped. Reconcile the message inventory against business outcomes.

## 8. Checksums, Hashes, and Manifests

### 8.1. Purpose

Checksums or hashes detect artifact tampering or data corruption during capture, transfer, and readback. They do not prove business accuracy by themselves. A corrupted backup with a stable hash is still a wrong backup.

Use checksums for:
- Backup files and snapshot exports.
- Object manifests.
- Logical exports.
- Evidence bundles.
- Query result artifacts.
- Config/version manifests where needed.

### 8.2. Creating a Manifest

Manifests should include:
- Artifact ID.
- File/object reference.
- Size.
- Hash algorithm.
- Hash value.
- Capture timestamp.
- Source system/database identity.
- Snapshot/log position.
- Query/script version.
- Run ID and fault ID.
- Operator or automation generating the artifact.

Example:

~~~text
artifact_id: baseline-orders-run-42
source: orders-db-test
snapshot_ref: snapshot-2026-12-10T02-00Z
log_position: 0/7A12BC90
captured_at_utc: 2026-12-10T02:00:14Z
file: baseline-orders.csv
bytes: 482901
algorithm: SHA-256
sha256: <computed-hash>
query_version: evidence/orders-baseline-v3
run_id: reliability-run-42
~~~

Hash values must be computed from actual files. Never paste illustrative hashes into reports as real results.

### 8.3. Verifying Hashes on Readback

After storing or transferring artifacts:
1. Read back the exact file/object.
2. Recompute the hash with the same algorithm.
3. Compare against the manifest.
4. Record the result and timestamp.
5. On mismatch, mark the artifact invalid and do not use it as evidence.

Hashes guarantee byte-level integrity. For stronger chain of custody, sign manifests or store artifacts in storage with immutable retention and audit logging.

### 8.4. Hashing Data in Deterministic Order

When hashing logical rows, canonicalize:
- Row ordering by primary/business key.
- Character encoding.
- Null representation.
- Timestamp format and timezone.
- Decimal precision.
- Field order.
- JSON canonicalization.
- Collation and case sensitivity if applicable.

Without canonicalization, identical data can yield different hashes due to export ordering or formatting. When hashing partitions, record the partition key and digest combination method.

## 9. Comparing Pre- and Post-Incident States

### 9.1. Comparing by Identifiers

For datasets with stable IDs, compare key sets:
- Missing keys: existed before, absent after.
- Unexpected keys: appeared after, absent from expected inventory.
- Duplicate keys: one key has multiple records or multiple business effects.
- Changed rows: key remains, yet critical fields changed.
- Orphan references: referential links no longer valid.

Example SQL checking whether pre-fault records were lost after restore:

~~~sql
SELECT before_state.order_id
FROM evidence_before_orders before_state
LEFT JOIN orders after_state
    ON after_state.order_id = before_state.order_id
WHERE after_state.order_id IS NULL;
~~~

Checking records appearing outside the expected inventory:

~~~sql
SELECT after_state.order_id
FROM orders after_state
LEFT JOIN evidence_before_orders before_state
    ON before_state.order_id = after_state.order_id
WHERE before_state.order_id IS NULL;
~~~

The pre-evidence table must come from a snapshot with known consistency, not an arbitrary point-in-time query.

### 9.2. Comparing Content

Do not compare only primary keys. Compare business fields:
- Status.
- Amount/currency.
- Version.
- Owner/tenant.
- Created/updated timestamps.
- Foreign keys.
- Sequence/version.
- Checksum or payload hash.
- Soft-delete markers.

Classify valid changes, replay-induced changes, compensation changes, and unexpected changes. For example, a refunded payment after an incident may carry a different status yet still be accurate if linked to a compensation transaction.

### 9.3. Checking Duplicates

Check by business uniqueness, not row ID alone. A repeated operation may insert two rows with distinct UUIDs yet share the same operation ID.

~~~sql
SELECT operation_id, COUNT(*) AS effect_count
FROM business_effects
WHERE test_run_id = :run_id
GROUP BY operation_id
HAVING COUNT(*) > 1;
~~~

If business rules allow multiple effects per operation, define uniqueness by effect type or specific business rule.

### 9.4. Checking Aggregate Invariants

Examples:
- Total debits equal total credits in the ledger.
- Opening balance + credits - debits equals closing balance.
- Total allocated quantity does not exceed inventory.
- Every order line belongs to exactly one order.
- Every payment capture has a valid payment intent.
- Event sequences have no gaps outside policy.
- Sum across shards matches control totals.

Aggregates expose large discrepancies yet do not replace per-operation-ID reconciliation. Combine record-level and aggregate-level checks.

## 10. Ensuring Consistent Snapshots in Distributed Systems

### 10.1. Multi-Component Snapshots

An application may persist data across databases, brokers, object stores, and search indexes. Capturing each component at slightly different times can prevent them from representing the same logical point.

Example:
- Database snapshot contains a new order.
- Broker offset snapshot was captured before the order's event was published.
- Object store snapshot lacks the file referenced by the order.
- Search index already holds a projection from the event while the database snapshot is older.

As a result, comparisons report missing or extra items even though each individual snapshot is valid.

### 10.2. Creating a Consistent Cut

A consistent cut is a set of component states that does not violate known causal relationships. Techniques vary by system:
- Pause producers/consumers and record checkpoints.
- Use transaction/outbox sequences to mark event boundaries.
- Record database snapshots together with LSNs.
- Record matching broker offsets.
- Capture object manifests/versions.
- Record projection watermarks.
- Use distributed snapshot protocols where architecture supports them.

If a system-wide consistent cut is impossible, document the exact timestamp/position captured per component and how reconciliation handles skew.

### 10.3. Quiesce and Freeze

Pausing writes helps produce consistent baselines, yet can alter failure modes or be impractical in production-like workloads.

If using quiesce:
- Record start/end timestamps.
- Confirm new writes have stopped.
- Wait for in-flight transactions to finish or classify pending ones.
- Record broker offsets and outbox watermarks.
- Capture snapshots.
- Reopen workload and verify zero message loss.

If tests must measure behavior under continuous load, use appropriate snapshots/CDC/transaction boundaries rather than stopping all traffic.

### 10.4. Eventual Consistency

For search indexes, caches, and read replicas, state may converge after a delay. Define:
- Source of truth.
- Expected lag.
- Watermark/sequence.
- Convergence deadline.
- Behavior when deadline is exceeded.
- Rebuild or replay procedure.

Do not conclude data loss just because a projection has not updated yet if the contract permits lag. Conversely, do not accept unbounded “eventual” states; enforce bounded convergence and evidence showing watermarks advance.

## 11. Capturing Evidence During the Incident

### 11.1. Trigger-Based Capture

When a fault is injected or an incident starts, record:
- Fault ID and trigger time.
- Target and failure domain.
- Build/config version.
- Primary/leader identity.
- Transaction inventory snapshot.
- Active transactions/sessions.
- Log positions and replication state.
- Queue offsets/lag.
- In-flight requests/traces.
- Operator actions.
- Error rates, latency, and saturation across time windows.

If capturing adds load or prolongs an outage, prioritize lightweight metadata and artifacts extractable afterward from durable logs.

### 11.2. Do Not Mutate State When Only Observing

A query can hold locks, spike I/O, or alter caches. A failover or checkpoint command mutates state. Separate:
- Read-only observation.
- State-changing recovery actions.
- Evidence capture.
- Cleanup.

Document which actions have side effects. Prefer snapshots or read-only replicas for deep queries.

### 11.3. Recording Uncollectable Evidence

In real incidents, some nodes may be completely lost. Record:
- Which artifacts were unreachable.
- Why they were unreachable.
- Whether data can be recovered from other replicas/logs.
- Impact on conclusions.
- Instrumentation improvements planned.

Missing evidence does not equate to lost data; equally, data preservation cannot be claimed without verification capability.

## 12. Evidence After Restart, Failover, or Restore

### 12.1. Post-Recovery Snapshot

Once the system recovers, capture the same dataset as the baseline:
- Cluster/database identity.
- Primary/leader and epoch.
- Snapshot/restore ID.
- Log position.
- Replication position.
- Row/business ID inventory.
- Aggregate totals.
- Referential integrity.
- Outbox/inbox.
- Broker offsets/lag.
- Object manifests/checksums.
- Cache/search watermarks.
- Running build/config versions.

Reuse identical query versions and parameters wherever possible for valid comparisons.

### 12.2. Distinguishing Service Restored from Fully Recovered

Service restored may be achieved once core business flows operate. Fully recovered requires additionally:
- Data reconciliation completed.
- Replica lag within thresholds.
- Consumer backlog back on target.
- Search/cache projections converged.
- Unknown transactions resolved.
- No stale primaries or workers remaining.
- Backups/monitoring/alerting operational.
- RTO/RPO verified.

Record separate timestamps for both milestones. Do not close recovery solely because a single business probe succeeds.

### 12.3. Checking Acknowledged Transactions

For each acknowledged operation:
1. Look up the operation ID.
2. Locate the transaction/business record.
3. Verify status and version.
4. Verify event/outbox if applicable.
5. Check downstream effects.
6. Confirm the record is not duplicated.
7. Record the result in the reconciliation report.

If the transaction was confirmed at the API while an external provider remains unknown, hold it pending/inconclusive until external reconciliation completes.

### 12.4. Checking Unacknowledged Data

For pending/unknown operations:
- Query transaction logs or commit status.
- Query business keys.
- Check idempotency records.
- Check messages/outboxes.
- Query provider references if applicable.
- Determine safe retry/replay.
- Record final outcomes.

Do not place unknown operations in “lost” or “succeeded” buckets without evidence.

## 13. Measuring RPO from Data Evidence

### 13.1. Defining Milestones

RPO is the maximum permissible data loss per targets. To measure in tests:
- Establish the start of disruption by convention.
- Save the list of writes acknowledged before that point.
- Save commit/log positions.
- Identify the recovery point after restore/failover.
- Compare the acknowledged write inventory against post-recovery state.

Time-based RPO can be expressed as the interval from the timestamp of the last recovered data to the disruption timestamp, yet actual transactions must be inspected. A brief window can still drop a high-value transaction.

### 13.2. Measuring RPO by Transaction

Compile counts and lists of:
- Surviving acknowledged writes.
- Missing acknowledged writes.
- Unacknowledged writes that committed.
- Rolled-back writes.
- Unknown operations.
- Duplicate effects.
- Compensations or replays executed.

Record counts and business references. Any missing acknowledged write outside contract is a failure even if the overall time-based RPO looks compliant.

### 13.3. Reconciliation Example

Suppose a test submits 100 operations:
- 80 operations receive success.
- 10 operations time out yet their transactions committed.
- 5 operations roll back cleanly.
- 5 operations were pending when the fault struck.

Post-restore:
- 90 business records exist in the database.
- 5 rolled-back operations have no records.
- 5 pending operations are confirmed rolled back.
- 2 records have duplicate downstream effects.

You cannot simply conclude “90/100 survived.” Reconcile IDs:
- All 80 acknowledged successes must exist.
- All 10 timed-out commits must exist or be handled per contract.
- The 5 rollbacks must have zero effects.
- The 5 pending operations must be accounted for.
- The 2 duplicate downstream effects are an invariant violation.

## 14. Measuring RTO with Evidence-Backed Timelines

RTO is the target duration to restore service per defined criteria. Evidence should include:
- Disruption start.
- Detection.
- Recovery decision.
- Infrastructure ready.
- Data service ready.
- Application readiness.
- Traffic admission.
- First successful business probe.
- Stable service.
- Fully recovered.

RTO typically ends at service restored per contract without necessarily waiting for all post-checks. However, record fully recovered separately to expose remaining work.

Illustrative timeline:

| Milestone | Timestamp | Evidence |
|---|---|---|
| Fault starts | T0 | Fault injector/audit |
| Incident detected | T1 | Alert/event |
| Restore starts | T2 | Runbook event |
| Database ready | T3 | Role, queries, and recovery position |
| Application ready | T4 | Readiness transition |
| Business probe succeeds | T5 | Transaction ID |
| Stable service | T6 | SLI window |
| Fully recovered | T7 | Reconciliation/backlog report |

Timestamps must come from actual artifacts using consistent timezone/clock conventions. Never copy illustrative timings into real test results.

## 15. Classifying Data Discrepancies

When comparing before/after states, classify explicitly:

| Discrepancy Type | Symptom | Investigation Direction |
|---|---|---|
| Missing record | Key present before, absent after | RPO, log replay, backup boundary |
| Duplicate record/effect | One operation creates multiple effects | Retries, inbox, idempotency, replays |
| Changed value | Key remains, fields differ | Concurrent writes, stale overwrites, schema transforms |
| Orphan reference | Foreign key/object reference missing | Restore order, partial backup |
| Sequence gap | Missing event/transaction sequences | Offsets, log gaps, retention |
| Stale projection | Search/cache/replica not converged | Consumer lag, watermarks, rebuilds |
| Divergent replica | Two sites hold differing states | Split-brain, fencing, conflict resolution |
| Unknown outcome | Cannot determine commit/rollback | Transaction lookup, provider reconciliation |
| Corrupt artifact | Hash/checksum mismatch | Storage, transfer, backup integrity |
| Unauthorized mutation | Data changed outside expected workload | Access/audit logs, operator actions |

Do not collapse all discrepancies into a single “data mismatch” figure. Classification identifies whether the bug lies in design, recovery procedures, or the evidence pipeline.

## 16. Protecting Chain of Custody and Evidence Quality

### 16.1. Evidence Bundles

A bundle can contain:
- Manifest.
- Baseline snapshot reference.
- Post-recovery snapshot reference.
- Query and script versions.
- Transaction inventory.
- Log/trace/metric references.
- LSNs/offsets/checkpoints.
- Hashes/checksums.
- Timeline.
- Reconciliation report.
- Runbook action log.
- Limitations and unresolved items.

Every artifact must link to the run ID and capture timestamp.

### 16.2. Immutable Storage and Access Control

For high-audit requirements:
- Store artifacts in storage with versioning/retention locks.
- Restrict write/delete permissions.
- Log access audits.
- Sign manifests if supported by workflows.
- Grant read access under least privilege.
- Enforce retention per policy.
- Never use uncontrolled shared folders for sensitive data.

Do not modify original artifacts after capture. If redaction is needed, create a separate sanitized copy and link the original's hash/reference per policy.

### 16.3. Reproducible Queries

Save:
- SQL/script version or commit.
- Parameters and filters.
- Database/schema version.
- Isolation level.
- Timestamp and timezone.
- Executing user/role.
- Row count and output hash.
- Tool/client version if relevant.

Do not save screenshots of query results alone. Screenshots help illustrate but cannot be verified automatically and do not replace structured data.

### 16.4. Bounding Conclusions by Evidence

Every claim must cite supporting artifacts. For example:
- “Zero acknowledged writes lost within run scope” requires the transaction inventory, commit/ack evidence, and post-recovery lookups.
- “Zero duplicate effects” requires business keys/operation IDs and downstream reconciliation.
- “RPO achieved” requires the recovery point and acknowledged write list.
- “Service restored within RTO” requires the timeline and business probes/SLIs.

If any layer lacks evidence, state the limitation explicitly rather than extrapolating.

## 17. Designing Evidence-Preserving Tests

### 17.1. Pre-Run

1. Select failure modes and data scope.
2. Generate unique run ID, operation IDs, and fault ID.
3. Identify sources of truth.
4. Capture consistent baseline.
5. Save log positions, replica positions, and broker offsets.
6. Create transaction inventory.
7. Compute hashes and generate manifests.
8. Verify artifacts are readable.
9. Verify read-only queries and access permissions.
10. Set stop conditions and cleanup procedures.

### 17.2. During Fault Injection

1. Record fault trigger and timestamp.
2. Record in-flight requests/messages.
3. Record transaction and replication states.
4. Record primary/leader and fencing events.
5. Save operator actions.
6. Record errors and SLIs across time windows.
7. Capture additional artifacts if safe.
8. Never alter data merely to simplify queries.

### 17.3. Post-Recovery

1. Record restore/failover ID and recovery point.
2. Capture post-recovery snapshot.
3. Record log positions, replica states, and offsets.
4. Re-run baseline queries against post-recovery state.
5. Compare missing/extra/changed/duplicate records.
6. Check invariants and relationships.
7. Reconcile events, inbox/outbox, and objects.
8. Compute RPO/RTO from evidenced milestones.
9. Verify hashes/manifests.
10. Save reports and unresolved items.

### 17.4. Cleanup

After evidence is saved and verified:
- Delete fixtures per policy.
- Retain audit-required artifacts.
- Clean up test queues/topics if authorized.
- Restore configs and traffic policies.
- Verify no faults remain active.
- Record cleanup timestamp.
- Never delete baseline or post-recovery artifacts before completing review.

## 18. Test Scenario Matrix

| ID | Incident | Pre-Evidence | During-Fault Evidence | Post-Evidence | Assertion |
|---|---|---|---|---|---|
| EVD-01 | Process crash | Transaction inventory, row IDs | In-flight requests, exit event | Business lookups, log position | Commit/rollback determined |
| EVD-02 | DB failover | Primary/replica LSNs, acknowledged writes | Leader change, fencing | New primary, missing/extra IDs | RPO and single-writer hold |
| EVD-03 | Response lost after commit | Request/key/transaction mapping | Timeout/drop event | Same business ID after retry | Zero duplicates |
| EVD-04 | Consumer crash before ACK | Message ID/offset, inbox baseline | Commit and crash timeline | Inbox/business state, redelivery | Exactly one business effect |
| EVD-05 | Backup restore | Snapshot manifest, checksum, LSN | Restore action/log | Restored data, integrity queries | Recovery point accurate |
| EVD-06 | Network partition | Replication positions and quorum | Partition start/end | Leader/term, divergent states | Zero split-brain |
| EVD-07 | Object store outage | Object manifest/versions | Failed reads/writes | Object checksums/references | Zero dangling references |
| EVD-08 | Long transaction | Active transaction inventory | Lock/timeout/crash | Commit/rollback states | Zero orphan locks/effects |
| EVD-09 | Cache/search stale | Source versions/watermarks | Restart/rebuild | Projection watermarks | Converges within deadline |
| EVD-10 | Replay after restore | Event sequences/inbox | Replay range | Processed IDs/business effects | Zero skipped or doubled events |
| EVD-11 | Corrupt backup artifact | Original hashes/manifests | Transfer/restore errors | Recomputed hashes and restore results | Artifact integrity verified |
| EVD-12 | Concurrent writes | Version/transaction inventory | Failover/restart | Version conflicts/reconciliation | Zero lost valid updates |

Run each failure mode individually first. When combining multiple faults, define interaction hypotheses and additional evidence.

## 19. Evidence Plan and Reconciliation Template

The YAML template below helps define artifacts before running. Use safe references; never put secrets or personal data in files.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"
  config_version: "<config-reference>"
  fault_id: "<unique-fault-id>"

scope:
  source_of_truth: "<database-or-system>"
  entities: ["<entity-name>"]
  partitions_or_tenants: ["<test-scope>"]
  expected_operations: "<count-or-inventory-reference>"
  business_invariants: ["<invariant>"]

baseline:
  captured_at_utc: "<timestamp>"
  database_id: "<cluster-or-database-reference>"
  snapshot_id: "<snapshot-reference>"
  log_position: "<LSN-SCN-or-sequence>"
  primary_or_leader: "<node-reference>"
  replica_positions: ["<replica-reference-and-position>"]
  broker_offsets: ["<topic-partition-offset>"]
  transaction_inventory: "<artifact-reference>"
  row_inventory: "<artifact-reference>"
  object_manifest: "<artifact-reference>"
  query_version: "<query-or-script-reference>"

fault:
  type: "<crash-failover-partition-restore>"
  trigger_at_utc: "<timestamp>"
  target: "<component-reference>"
  duration: "<bounded-duration>"
  operator_actions: "<audit-reference>"

recovery:
  recovery_point: "<position-or-snapshot>"
  restored_at_utc: "<timestamp>"
  new_primary_or_leader: "<node-reference>"
  replay_range: "<start-end-position>"
  service_restored_at_utc: "<timestamp>"
  fully_recovered_at_utc: "<timestamp>"

post_state:
  captured_at_utc: "<timestamp>"
  database_id: "<cluster-or-database-reference>"
  log_position: "<position>"
  row_inventory: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  broker_offsets: ["<topic-partition-offset>"]
  object_manifest: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

integrity:
  artifacts:
    - id: "<artifact-id>"
      reference: "<immutable-storage-reference>"
      bytes: "<size>"
      algorithm: "SHA-256"
      digest: "<computed-digest>"
      verified_after_readback: true

assessment:
  acknowledged_writes_missing: "<count>"
  duplicate_effects: "<count>"
  changed_records: "<count>"
  unknown_outcomes: "<count>"
  rpo_observed: "<duration-or-inconclusive>"
  rto_observed: "<duration-or-inconclusive>"
  result: "pass | fail | inconclusive"
  limitations: ["<evidence-gap>"]
~~~

Boolean, count, and duration values in the template are structural placeholders. Fill in actual results only after running and verifying artifacts.

## 20. Common Pitfalls

- **Capturing state only post-incident:** lacks a baseline to identify lost or altered records. Capture before the fault.
- **Comparing row counts alone:** one missing and one duplicate record cancel out in totals. Compare by business key and operation ID.
- **Using timestamps instead of log positions:** timestamps do not pinpoint transaction boundaries. Record LSN/SCN/offset/checkpoints.
- **Capturing components at unrelated times:** databases, brokers, and object stores may not align to one logical point. Take consistent cuts or document skew.
- **Treating HTTP 200 as proof of commit:** responses and durability can have different boundaries. Link requests to transactions and business records.
- **Treating timeouts as rollbacks:** transactions may have committed. Look up outcomes by ID.
- **Saving screenshots only:** hard to re-verify and automate reconciliation. Save structured query outputs, manifests, and references.
- **Omitting query/version/parameters:** others cannot reproduce comparisons. Version-control evidence queries.
- **Skipping hashing or readback verification:** artifacts can be altered or corrupted during storage. Verify hashes after saving.
- **Hashing without semantic checks:** corrupted artifacts can still produce stable hashes. Combine byte integrity with business invariants.
- **Ignoring inbox/outbox:** databases may match while messages or downstream effects are lost/duplicated. Reconcile end-to-end.
- **Not verifying replicas/fencing:** post-failover states might stem from dual primaries. Record leader/epoch and fencing evidence.
- **Lumping pending into lost:** indeterminate operations get misclassified. Keep unknowns separate until lookup finishes.
- **Not documenting evidence limits:** leads to overstating conclusions relative to data. Explicitly state scope and missing artifacts.
- **Not protecting sensitive data:** evidence bundles can become leak vectors. Mask, enforce access control, and store references securely.
- **Stopping at the first successful probe:** backlogs or reconciliation may still fail. Record service restored and fully recovered separately.

## 21. Pre- and Post-Incident Data State Evidence Checklist

- [ ] Run ID, fault ID, and operation IDs are uniquely generated.
- [ ] Source of truth for each entity is identified.
- [ ] Baseline snapshot carries consistency guarantees and timestamps.
- [ ] Database identity, primary/leader, and log positions are recorded.
- [ ] Replica positions, lag, and quorum/epoch are saved.
- [ ] Transaction inventory separates acknowledged, rolled back, pending, and unknown.
- [ ] Requests, transactions, business IDs, and events/messages are linked.
- [ ] Broker offsets, inbox/outbox, and DLQ states are recorded.
- [ ] Object manifests, versions, and checksums are captured.
- [ ] Query/script versions, parameters, and isolation levels are saved.
- [ ] Artifact manifests contain sizes, hashes, and capture metadata.
- [ ] Artifacts are read back and hashes verified.
- [ ] Post-recovery snapshots are captured over identical scope.
- [ ] Missing, extra, changed, duplicate, and orphan records are classified.
- [ ] Business invariants and aggregate control totals are verified.
- [ ] Eventual consistency defines watermarks and convergence deadlines.
- [ ] RPO is reconciled against the acknowledged write inventory.
- [ ] RTO has a timeline from disruption to service restored.
- [ ] Fully recovered includes reconciliation/backlog evidence.
- [ ] Evidence contains no secrets or unnecessary sensitive data.
- [ ] Access permissions, retention, and chain of custody are defined.
- [ ] Unknown outcomes and evidence gaps are explicitly documented.

## 22. Conclusion Criteria

A test passes when:
1. Pre-fault baseline is captured with clear source, timestamp, and consistency boundary.
2. Operations trace from request to transaction and business effect.
3. Fault triggers and timelines are confirmed with evidence.
4. Recovery points and log/replication positions are recorded.
5. Post-recovery state is captured over the same comparable scope.
6. Acknowledged writes are not lost beyond the durability/RPO contract.
7. Zero duplicate business effects or broken data relationships exist.
8. Pending/unknown outcomes are queried or transparently classified.
9. Artifacts carry manifests, hashes, and readback verification.
10. RTO/RPO are calculated from real timestamps and data without guesswork.
11. Service restored and fully recovered are recorded separately.
12. Evidence suffices for another engineer to re-run queries and audit conclusions.

Verdicts:
- **PASS:** baseline and post-state are reliable; critical invariants hold; zero lost acknowledged writes or duplicate effects beyond contract; RTO/RPO targets met.
- **FAIL:** lost, duplicate, or broken-relationship data occurs, or recovery exceeds targets; artifacts confirm violations.
- **INCONCLUSIVE:** missing baseline, inconsistent snapshots, indeterminate transaction outcomes, artifact hash mismatches, or insufficient telemetry to determine state.

Good evidence is more than a collection of saved files. It is a verifiable chain linking pre-incident state, during-fault mutations, recovery points, and post-recovery data. When teams prepare baselines, transaction inventories, log positions, manifests, and reconciliation queries upfront, reliability test results concretely prove which data survived, which data was impacted, and whether the system recovered within RPO/RTO bounds.
