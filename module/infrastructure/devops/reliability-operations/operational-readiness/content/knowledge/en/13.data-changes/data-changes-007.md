# Preparing Backups, Checkpoints, and Stop Criteria

Data changes in production can directly impact live transactions, business state, and service recoverability. A syntactically valid statement can still update the wrong subset of records, overrun the maintenance window, lock critical tables, or leave an irreversible state. Before executing, the team must prepare a recoverable backup copy, establish checkpoints to track how far changes have progressed, and agree on stop criteria. These measures help operators spot divergence early, bound blast radius, and make evidence-based decisions.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, data change management ties directly to ownership, authoritative sources, consistency, backup/restore, capacity, security, and incident response. This lesson covers defining scope and risk pre-change, choosing the right backup type, verifying recoverability, setting reconcilable checkpoints, establishing preconditions and stop criteria, and executing changes in controlled batches. The goal is for service owners and on-call staff to know when it is safe to start, what to inspect mid-run, and when to stop to protect data.

## 1. Why Prepare Before Changing Data?

A data change may involve schema migrations, bulk updates, bad-record repairs, format conversions, backfills, expired-data purges, database migrations, or projection rebuilds. Although these operations differ, each can produce side effects well beyond the immediate statement.

Common risks include:

- Incorrect or missing `WHERE` predicates affecting far more records than planned.
- Copies taken in an inconsistent state across related tables, files, event logs, or databases.
- Backup jobs reporting success while the copy has never been test-restored or lacks needed transaction logs.
- Migrations holding long locks, spiking latency, or blocking critical write paths.
- Batch reruns producing duplicate records or repeated side effects.
- Processes stopping mid-run, leaving part of the data mutated and part unchanged.
- Missing checkpoints, leaving operators unsure which key or sequence a batch reached.
- New data being incompatible with older application versions running during a rolling deployment.
- Absence of clear stop criteria, causing teams to push ahead even as error rates, lock waits, or replication lag exceed thresholds.
- Backups existing without the permissions, keys, or target environment needed to actually restore.

Thorough preparation answers four questions:

1. **Where can we return?** Which backup or recovery point represents the safe pre-change state?
2. **How far have changes gone?** Which checkpoint shows the completed, in-progress, or reconciliation-pending scope?
3. **What forces a stop?** Which error, impact, timing, or safety thresholds compel an immediate halt?
4. **What do we do after stopping?** Do we roll back, restore, resume from checkpoint, or run a forward-fix/compensation?

```mermaid
flowchart TD
    A[Propose data change] --> B[Assess scope and risk]
    B --> C[Select and verify backup copy]
    C --> D[Define checkpoints and baseline]
    D --> E[Finalize stop criteria and recovery path]
    E --> F[Dry-run / rehearsal]
    F --> G{Pre-run gates passed?}
    G -->|No| H[Do not start; close gaps]
    G -->|Yes| I[Execute in batches]
    I --> J[Verify checkpoints and guardrails]
    J --> K{Safe to continue?}
    K -->|Yes| I
    K -->|No| L[Stop, isolate, and assess]
    L --> M[Rollback / restore / forward-fix]
    M --> N[Reconcile and verify state]
    J --> O[Complete and archive evidence]
```

## 2. Defining Change Scope and Risk Level

Never choose backup or checkpoint mechanisms before knowing precisely which data the change touches. Start from business purpose, authoritative sources, and dependent systems.

### 2.1. Describing the Change

A change record should document at minimum:

- Change ID, service, environment, release, and scheduled window.
- Affected datasets, tables, partitions, object prefixes, topics, or data domains.
- Authoritative source and owning decision-maker.
- Current state and target desired state.
- Selection predicate, key range, and estimated record count.
- Execution method: DDL, DML, batch job, migration tool, replay, or ETL.
- Impact on consumers, APIs, events, caches, search indexes, and reports.
- External side effects outside the database, such as notifications, payment calls, or event emissions.
- Verification method, checkpoints, stop criteria, and recovery strategy.

Descriptions like "fix old data" or "run migration" are insufficient for review. Specify which records qualify, which fields change, what bounds apply, and what qualifies as a valid outcome.

### 2.2. Assessing Blast Radius

Blast radius is the scope of users, data, and components impacted if the change is wrong or fails. Assess along these dimensions:

| Dimension | Questions |
|---|---|
| Volume | How many rows/objects/events? What is total size and expected processing rate? |
| Business | Which states or transactions change? Does it touch money, permissions, or legal obligations? |
| Dependencies | Which services, consumers, reports, or integrations read this data? |
| Reversibility | Can prior values be restored directly, or are compensating transactions needed? |
| Concurrency | Can apps or other jobs write to the same data during execution? |
| Recoverability | Are backups, keys, permissions, and a recovery environment ready? |
| Security | Is data sensitive, needing masking or special access controls? |
| Timing | Will it finish inside the change window with time left for verification? |

### 2.3. Classifying the Change Type

| Change Type | Examples | Key Risks |
|---|---|---|
| Schema change | Adding columns, indexes, constraints, or changing data types. | Locks, compatibility, migration duration, and schema rollback. |
| Bulk update | Normalizing values, fixing statuses, or updating attributes. | Wrong predicates, huge transactions, log spikes, and partial completion. |
| Data backfill | Populating new fields from historical records. | Read/write load, duplicates, missing checkpoints, and concurrent updates. |
| Data deletion | Deleting expired data or data per request. | Difficult recovery, backup impact, and retention/legal hold conflicts. |
| Data migration | Moving from an old database or storage engine to a new one. | Dual-write drift, cutover, sequence gaps, and complex rollbacks. |
| Event replay | Replaying events to rebuild read models. | Duplicate side effects, out-of-order events, and consumer load. |
| Reconciliation/correction | Repairing drift between source and replicas. | Picking the wrong authoritative source or overwriting valid data. |

A single change can combine types. For example, a database migration may include schema expansion, backfill, dual-read, cutover, and cleanup; each stage requires its own checkpoints and stop criteria.

## 3. Choosing the Right Backup Type

"We have backups" is not an adequate specification. You must know which copy exists, how it is created, its consistency level, how far it can recover, and whether it fits the change.

### 3.1. Common Backup Types

| Type | Description | Best Suited For | Caveats |
|---|---|---|---|
| Full backup | Complete copy of data within the target scope. | Needing an independent recovery point or pre-change baseline. | Time, storage, and backup load can be high. |
| Incremental backup | Stores only changes since an earlier backup point per tool semantics. | Reducing periodic backup storage and runtime. | Restores may depend on full/incremental chains and catalogs. |
| Differential backup | Stores changes since the latest full backup. | Balancing backup cost and restore complexity. | Differential size grows until the next full backup. |
| Snapshot | Point-in-time image of volumes, disks, or storage per platform logic. | Creating fast recovery points or cloning for testing. | May be only crash-consistent; understand semantics and dependencies. |
| Database-native backup | Engine tool creating backups via transaction/log mechanisms. | Needing transactional consistency, PITR, or controlled DB restore. | Depends on version, extensions, log chains, and engine tools. |
| Logical export/dump | Exports schema and data in logical format. | Transformations, selective restores, or portability. | Can be slow; may omit certain metadata, permissions, or sequences. |
| Environment clone/copy | Copy used for rehearsal, testing, or analysis. | Testing scripts against production-like data. | Requires masking, access control, cost review, and isolation from production writes. |
| Point-in-time recovery (PITR) | Restores to an exact timestamp using backups plus logs. | Targeting the exact instant before a change or incident. | Requires unbroken log retention, accurate timestamp/LSN/GTID, and precision checks. |

No single backup fits every case. Snapshots are fast yet may lack application consistency; logical dumps are selective yet may drop metadata; full backups are self-contained yet slow. Choose based on data, engine, RPO/RTO, window duration, and tested recovery workflows.

### 3.2. Crash-Consistent vs. Application-Consistent

- **Crash-consistent:** equivalent to storage state after an abrupt power loss. Filesystems or databases may need to replay journals or transaction logs upon startup.
- **Application-consistent:** the application or database coordinates to flush buffers, quiesce writes, or use native backup APIs at a recoverable logical boundary.

A live volume snapshot is not application-consistent by default. If a database spans multiple volumes or separates data and logs, use synchronized snapshots or database-aware tools. In multi-service architectures, consistency may also require a shared business boundary or cross-domain reconciliation.

### 3.3. Copies Must Match Recovery Goals

Before accepting a copy as a safety point, check:

- Are dataset scope, schemas, indexes, sequences, metadata, and permissions complete?
- Can the exact timestamp or transaction position be identified?
- Are required transaction logs/WAL/binlogs available to reach the desired target point?
- Is the copy encrypted, access-protected, and stored independently enough?
- Are keys, credentials, catalogs, and restore tools functional?
- Are storage, compute, and network sufficient to restore within allowed time?
- Did the latest restore test confirm integrity and application functionality?

## 4. Creating and Verifying the Copy Before Change

A backup job reporting success proves only that the job completed per its own checks. It does not prove files/snapshots are complete, decryptable, cataloged properly, or runnable after restore.

### 4.1. Copy Preparation Sequence

1. Confirm authoritative source, data scope, and point-in-time to protect.
2. Check backup policy, latest job status, and retention.
3. Create a full backup, snapshot, or PITR marker per design.
4. Record backup ID, location, timestamp, transaction position, and key reference.
5. Verify checksums, manifests, snapshot states, or tool-native validation.
6. Confirm the backup is protected against accidental deletion or overwrite.
7. Verify restore and decryption permissions using the intended recovery identity.
8. When appropriate, test-restore into an isolated environment or clone to verify contents.
9. Run integrity checks, row counts, constraint checks, and critical data reconciliation.
10. Record limitations: the copy may be crash-consistent, omit external side effects, or lack a full restore test.

### 4.2. Verifying Backup and Log Chains

For incremental backups or PITR, verify an unbroken dependency chain. A full backup plus subsequent logs forms a valid recovery chain only without missing or corrupted segments. Record start/end markers, sequence/LSN/GTID, archive status, and verification tool output.

If a required log segment is missing, you cannot recover to every desired timestamp even when the full backup exists. For high-risk changes, select a verified recovery point rather than trusting "latest backup."

### 4.3. Verifying Restore Capability in Practice

Restore rehearsals should use the actual recovery identity and key path into an isolated environment with adequate capacity. Confirm:

- Catalogs are accessible and the exact backup ID is locatable.
- Data loads/reads cleanly and decrypts using the designated key.
- Restore tools match the target version/format.
- The database starts, replays logs, and reaches ready state.
- Critical invariants hold (unique keys, foreign keys, transaction sums, or rule-based counts).
- Applications or validation queries run properly.
- Restore time meets RTO and data point meets RPO.

If a fresh restore test cannot run before every change, cite the most recent valid restore test, review changes since that test, and document unverified aspects. For irreversible operations or critical data, raise verification rigor.

## 5. Defining Checkpoints Before Execution

A checkpoint is an identifiable, inspectable marker recording data state or processing progress at a point in time. It tells operators how much completed, what remains, and where to resume after stopping.

A checkpoint is not necessarily a backup. It can be a transaction ID, LSN/GTID, event offset, high-water mark, batch ID, migration version, row count, checksum, or snapshot reference. For major changes, link checkpoints to safety copies so teams know what state data can return to.

### 5.1. Checkpoint Types

| Checkpoint Type | Examples | Purpose |
|---|---|---|
| Recovery point | Backup ID, snapshot ID, PITR timestamp. | Identifies recoverable state. |
| Transaction position | LSN, GTID, commit sequence, transaction ID. | Identifies transaction or log-replay boundary. |
| Data watermark | Max ID, event offset, processed timestamp/version. | Tracks backfill or consumer progress. |
| Batch checkpoint | Batch number, key range, row count, status. | Resumes batches from unfinished work. |
| Schema/migration checkpoint | Migration version, checksum, applied timestamp. | Tracks current schema version. |
| Validation checkpoint | Row count, checksum, aggregate, invariant result. | Compares pre/post or source/target data. |
| Business checkpoint | Order total, payment total, reconciliation status. | Confirms business outcomes remain intact. |

### 5.2. What Makes a Checkpoint Useful?

Record at minimum:

- Unique ID and associated change ID.
- Dataset, table/partition/topic, and environment.
- Timezone-aware timestamp or transaction position.
- Processed scope: key range, offset, watermark, or batch ID.
- Script/config revision, schema version, and checksum if needed.
- Counts read, eligible, updated, skipped, errored, and remaining.
- Validation and invariant results.
- Reference to the backup/snapshot acting as safety point.
- Human or service identity recording the checkpoint.
- Status: `prepared`, `running`, `committed`, `verified`, `stopped`, or `rolled_back`.

Persist checkpoints in durable, auditable storage—never solely in terminal logs or worker memory. If a process crashes, someone else must be able to inspect progress and determine whether resuming is safe.

### 5.3. Checkpoints Must Align with Transaction Boundaries

Never record "processed through ID 10000" before the transaction updating records through ID 10000 commits. If checkpoints lead data, resumption skips uncommitted records. If checkpoints lag data without idempotency, resumption reprocesses records and duplicates side effects.

For each batch, enforce:

1. Select a stable batch range.
2. Mutate data within the designed transaction or commit mechanism.
3. Confirm commit succeeded.
4. Persist the checkpoint matching committed scope.
5. Run batch validation.
6. Advance to the next batch only when guardrails pass.

If data lives in a database and checkpoints live in another store, the two writes are not atomic. Design idempotency, a transactional outbox, batch state tracking, or reconciliation to survive crashes between steps.

## 6. Establishing Baselines and Pre-Change Checks

A baseline is the pre-change measurement set compared against post-change results. Baselines are more than row counts; select indicators reflecting invariants and business behavior.

### 6.1. Technical Baseline

- Row counts by table, partition, or predicate scope.
- Min/max keys, sequences, and timestamps.
- Counts by status or record category.
- Partition or key-range checksums/hashes where appropriate.
- Null counts, duplicate counts, orphan references, and constraint violations.
- Replication lag, CDC/event offsets, and consumer lag.
- Database size, index size, WAL/binlog growth, and free storage.
- Query latency, lock waits, connection usage, and CPU/IO baselines.

### 6.2. Business Baseline

- Transaction totals by status and time window.
- Monetary sums by currency—never mix currencies carelessly.
- Counts of orders, reservations, or payment references.
- Counts of entities currently in transitional states.
- Inter-record relationships per business invariants.
- Reconciliation state against source/partner systems.

Avoid global checksums alone if record ordering or encoding varies. Choose proper canonicalization, partitioning, and algorithms. For sensitive data, never export full records solely for baselines when controlled aggregates or hashes work.

### 6.3. Preconditions and Expected Results

Define required conditions before starting, such as:

- Authoritative source and owner confirmed.
- No competing migrations running on the same dataset.
- Eligible record count falls within estimated range.
- No conflicting long transactions or critical jobs running.
- Backup/restore evidence remains valid.
- Disk headroom and transaction log capacity suffice.
- Replication/consumer lag sits below limits.
- Script checksum/version matches reviewed version.
- Dry-run output and expected row count are approved.

Unmet preconditions mean execution must not begin. Never adjust expected figures to fit actual results without understanding the discrepancy.

## 7. Dry-Runs and Rehearsals

Dry-runs check expected scope and impact without committing business changes. Depending on tooling, dry-runs may parse/validate, count matching rows, or simulate execution plans; understand clearly what a dry-run does and does not prove.

### 7.1. Dry-Run Steps

1. Run a select query using the exact target predicate.
2. Count and group matching records by status/partition.
3. Sample selectively under controls to review expected before/after values.
4. Check constraints, uniqueness, and referential links.
5. Inspect execution plans, locks, scans, and resource demands.
6. Run the script on an equivalent clone or staging dataset where appropriate.
7. Compare actual numbers against the expected range.
8. Archive script version, checksum, output, and reviewer approval.

### 7.2. Limits of Dry-Runs

Dry-runs may fail to reproduce concurrency, newly arriving writes, lock contention, replication lag, or production trigger/CDC behavior. Even a rolled-back test transaction can trigger external side effects such as service calls, emitted messages, or external audit entries. Check triggers, stored procedures, and integrations before using rolled-back transactions as dry-runs.

### 7.3. Rehearsal on a Copy

Cloning/restoring into an isolated environment lets you measure duration, counts, locks, and logic on production-like data. Ensure:

- Sensitive data is masked/tokenized per policy.
- Networks and credentials are isolated to prevent writing back to production.
- Live email, payment, webhook, and real side effects are disabled or sandboxed.
- Engine/tool versions and configs closely match production.
- Differences in size, indexes, traffic, concurrency, and permissions are noted.
- Clones are deleted or retained per approved retention and access policies.

## 8. Stop Criteria

Stop criteria are pre-agreed conditions forcing operators to stop or pause a change. They must be measurable, tied to a data source, backed by an authorized decision-maker, and linked to next actions. Never wait for total system failure to stop.

### 8.1. Pre-Start Stop Conditions

Do not start if any of these fail:

- Authoritative source, owner, or approver is unidentified.
- Suitable backup is missing or restore/decrypt path is unverified.
- Backups lack needed logs, checksums/manifests fail, or restore tests failed.
- Predicate scope, row count, or expected result was not reviewed.
- Script/config checksum differs from the approved version.
- Checkpoints, stop criteria, or recovery procedures are missing.
- Valid permissions, audit logging, or policy-mandated separation of duties are missing.
- Conflicting migrations/jobs or unresolved locks/transactions exist.
- Storage, replication lag, or dependency headroom is insufficient.
- Remaining change window is too short to run, verify, and recover.

### 8.2. In-Run Stop Conditions

Thresholds must derive from service baselines and SLOs. Examples:

| Category | Stop Signal | Immediate Action |
|---|---|---|
| Data scope | Row counts/affected keys exceed approved bounds or predicate returns unexpected sets. | Stop batching, hold checkpoint, do not widen scope. |
| Correctness | Invariants, checksums, or validations drift beyond tolerance. | Stop, isolate results, and reconcile before proceeding. |
| Execution errors | Error rates, deadlocks, retries, or failed rows cross threshold. | Pause/abort at transaction boundary; log errors and batch ID. |
| Performance | Latency, lock waits, CPU/IO, or connection saturation threatens SLOs. | Throttle, pause, or stop; protect user traffic. |
| Resources | Disk, WAL/binlog, temp space, or queues approach hard limits. | Stop before resource exhaustion; remediate capacity safely. |
| Synchronization | Replication/CDC/consumer lag breaches limit or sequence gaps appear. | Pause producer/change and verify logs/offsets. |
| Business | Transaction totals, states, or reconciliations drift beyond tolerance. | Stop and escalate to business owner for review. |
| Security | Unusual access, secret exposure, or unexpected principals detected. | Stop, preserve audits, and trigger security incident process. |
| Timing | Max duration exceeded or insufficient buffer left to verify/rollback. | Do not start new batches; enter safe state. |
| Observability | Loss of metrics/logs/checkpoints blinds actual state. | Pause until observability is restored. |

### 8.3. Stop Thresholds Must Be Specific

Never write "stop if latency is high" or "stop on errors." Specify:

- Exact signal and metric/query used to measure it.
- Scope: service, route, database, table, tenant, or batch.
- Numeric threshold and sustained window if applicable.
- Relevant baseline and SLO.
- Alert recipient and stop authority.
- Post-stop action: pause, cancel, rollback, isolate, or escalate.
- Preconditions permitting resume.

Illustrative example: "Pause batching if Checkout API p95 latency exceeds 800 ms continuously for 5 minutes or replication lag exceeds 60 seconds; database on-call verifies transaction state before resuming." This is not a universal default threshold.

### 8.4. Hard Stop vs. Soft Pause

- **Soft pause:** stop dispatching new batches, letting active transactions finish safely or waiting for dependencies to recover.
- **Hard stop:** halt execution immediately through a safe mechanism when continuing risks data corruption, privilege breaches, or severe impact.

Never arbitrarily kill processes without knowing active transaction, checkpoint, or side-effect states. Runbooks must distinguish stopping schedulers, pausing consumers, canceling queries, rolling back transactions, and terminating processes.

## 9. Choosing Recovery Paths: Rollback, Restore, or Forward-Fix

Not every data change can be undone with a `ROLLBACK` statement. Select the recovery strategy before executing.

| Strategy | When Appropriate | Limitations |
|---|---|---|
| Transaction rollback | Changes sit inside an uncommitted transaction and the engine supports rollback for that operation. | Does not undo external side effects or committed data. |
| Application/script rollback | Tested compensating script or down migration exists. | Down migrations may lose newer data or fail to invert semantics. |
| Restore from backup/snapshot | Entire dataset/database must return to a pre-change point. | May overwrite valid transactions after backup; needs capture/replay plan. |
| Point-in-time recovery | Must restore to a specific transaction boundary. | Depends on unbroken backups/logs, keys, and exact timing. |
| Forward-fix | Data already committed or uptime requires preserving new transactions. | Requires new repair scripts, reviews, and invariant checks. |
| Compensation | Business side effects occurred requiring offsetting transactions. | Does not always restore byte-for-byte historical state. |
| Rebuild/replay | Projections/caches can be regenerated from authoritative source or event log. | Needs replay window, idempotency, throughput, and schema compatibility. |

### 9.1. When Restore Risks Losing Newer Data

Suppose a backup ran at 01:00, the data change began at 02:00, and an error was caught at 02:30. Restoring the entire database to 01:00 would wipe out valid transactions between 01:00 and 02:30. Before restoring, determine how to preserve and replay valid transactions, or use PITR to a cleaner cutoff and reapply valid deltas.

### 9.2. Migration Rollback Is Not Always Safe

Migrations altering schemas or transforming values can be irreversible once old data is discarded. For major changes, prefer expand-and-contract:

1. Add new schema structures compatible with old applications.
2. Deploy applications supporting compatible reads/writes.
3. Backfill in checkpointed batches.
4. Verify new data and switch read paths.
5. Monitor during an overlap period.
6. Drop legacy structures only after consumers migrate and approval is granted.

If forced to stop mid-way, keep the expanded schema and keep serving with the compatible app version rather than attempting an unsafe down migration.

## 10. Executing Changes in Checkpointed Batches

For large datasets, small batches bound transactions, lock holds, and blast radius. Choose batch size based on engine, indexes, workload, and rehearsal metrics.

### 10.1. Choosing Batch Boundaries

You can partition by:

- Stable primary key ranges.
- Partitions or tenants.
- Creation/update timestamps.
- Event offsets/sequences.
- Independent business groups.

Avoid offset pagination if concurrent mutations shift rows across pages. Prefer keyset/range scans or snapshot-consistent selection where appropriate.

### 10.2. Per-Batch Workflow

1. Read prior checkpoint and determine next key range.
2. Check preconditions, locks, and eligible record count.
3. Record batch ID and `running` status.
4. Apply changes within the designed transaction or commit scope.
5. Record updated, skipped, and failed counts.
6. Commit successfully before persisting the completed checkpoint.
7. Run batch validation/invariants and update metrics.
8. Evaluate stop criteria; proceed to next batch only if clear.

If a batch fails, never mark it complete. Determine whether the transaction rolled back, partially committed, or fired side effects before deciding to retry.

### 10.3. Idempotency and Resumption

Batches can re-run after crashes if operations are idempotent or deduplicated. Setting a field deterministically over a stable predicate is more idempotent than relative increments. However, triggers, emitted events, or external API calls can still duplicate side effects.

Checkpoints should store batch ID and commit state; on resume, inspect actual target state against the checkpoint rather than trusting a status file blindly. If unsure whether the last batch committed, reconcile before re-running.

### 10.4. Batched Update Example

Assume an example where expired pending orders approved by the data owner need normalization. This illustrates the workflow, not a production-ready script.

```sql
-- 1. Precheck: count exact scope prior to change
SELECT COUNT(*) AS eligible_rows
FROM orders
WHERE status = 'PENDING'
  AND created_at < :cutoff_time;

-- 2. Select one batch via stable key range
SELECT id
FROM orders
WHERE (:last_committed_id IS NULL OR id > :last_committed_id)
  AND id <= :batch_end_id
  AND status = 'PENDING'
  AND created_at < :cutoff_time
ORDER BY id;

-- 3. Inside batch transaction, check affected row count
BEGIN;

UPDATE orders
SET status = 'EXPIRED',
    version = version + 1
WHERE (:last_committed_id IS NULL OR id > :last_committed_id)
  AND id <= :batch_end_id
  AND status = 'PENDING'
  AND created_at < :cutoff_time;

-- 4. Compare affected row count with expected range before COMMIT.
-- If mismatched: ROLLBACK and investigate.
-- If matched and invariants pass: COMMIT, then write batch checkpoint.
```

Transaction syntax and bind parameters vary by database. On large tables, long transactions generate locks, WAL, and replication lag; test, shrink batches, and enforce stop thresholds. Never use live values or execute against production without change approval and review.

## 11. Controlling Concurrency During Changes

Production data continues changing via applications and background jobs. Without concurrency control, baselines shift between counting and updating, altering scope beyond what was reviewed.

Control options include:

- **Maintenance/quiesce:** briefly pause writes or enter restricted mode.
- **Application/advisory locks:** block conflicting migrations or jobs from overlapping.
- **Optimistic concurrency:** update conditionally by version/`updated_at` and detect conflict counts.
- **Row/table locks:** enforce strict transaction boundaries while assessing lock wait and blocking.
- **Dual-write/CDC:** write concurrently and reconcile during migrations while managing drift.
- **Snapshot isolation/consistent read:** select datasets against a logical snapshot when engine-supported.

Avoid table-wide locks or stopping all traffic unnecessarily. Choose controls suited to the engine and goal, assessing deadlocks, lock timeouts, replication, and SLO impact.

## 12. Monitoring During Execution

During execution, dashboards or change consoles must show both job progress and system health—not just script logs.

Signals to monitor:

- Batch IDs, checkpoints, watermarks, and completion percentages.
- Rows scanned, eligible, updated, skipped, failed, and retried.
- Transaction duration, lock waits, deadlocks, and rollbacks.
- Query latency, CPU, memory, IOPS, disk, WAL/binlog, and free space.
- Replication lag, CDC offsets, consumer lag, and queue age.
- SLIs/SLOs of impacted APIs or user journeys.
- Data invariants, checksums, row counts, and reconciliation results.
- Access/audit events and anomalous principal or policy changes.

Keep metric cardinality bounded; avoid per-record ID labels. Use batch-ID logs and traces/sampling for deep dives. If telemetry or checkpoints drop out, enforce stop criteria since safety state can no longer be verified.

## 13. Change Preparation and Execution Workflow

### Step 1: Propose and Assign Owners

Record business objective, data owner, service owner, operator, reviewer, and decision owner. Confirm authoritative source and approval chain.

### Step 2: Lock Down Scope and Blast Radius

List datasets, predicates, key ranges, expected record counts, consumers, and side effects. Explicitly state what is out of scope.

### Step 3: Select Recovery Strategy

Choose backups/snapshots/PITR or copies; verify restore, keys, permissions, capacity, and RPO/RTO. Decide between rollback, restore, forward-fix, or compensation.

### Step 4: Record Baseline and Checkpoint Design

Capture row counts, checksums, business aggregates, versions, LSN/offsets, or watermarks. Design durable checkpoints, transaction boundaries, and resume semantics.

### Step 5: Define Preconditions and Stop Criteria

Set thresholds for scope, integrity, errors, latency, locks, capacity, replication lag, timing, and security. Designate pause/abort authorities and resume prerequisites.

### Step 6: Dry-Run and Rehearsal

Verify script version/checksum, prechecks, execution plans, clone rehearsals, and validations. Compare expected vs. actual and resolve every discrepancy.

### Step 7: Approve and Prepare Change Window

Confirm approvals, schedule, communications, on-call coverage, dependency owners, access controls, audits, and coordination channels. Reserve buffer time for verification and recovery.

### Step 8: Execute in Batches

Run a small initial batch, verifying checkpoints and guardrails. Scale gradually only when healthy; stop immediately if stop criteria trigger.

### Step 9: Verify Results and Reconcile

Check row counts, invariants, checksums/aggregates, consumer status, and user journeys. Identify derived copies/projections needing replay or rebuild.

### Step 10: Close Change and Hand Over

Record outcomes, final checkpoints, backup references, errors/exceptions, owners, and recovery status. Update runbooks, inventories, and ORR evidence.

## 14. Evidence to Retain in ORR / Change Records

| Category | Evidence | What Reviewers Verify |
|---|---|---|
| Change scope | Change record, predicates, datasets, owners, blast radius. | Scope is concrete, approved, and traceable. |
| Recovery copy | Backup/snapshot/PITR IDs, timestamps, locations, keys, retention. | A suitable recovery point exists for the change. |
| Restore readiness | Restore tests, checksums, DB consistency, and RPO/RTO. | The copy can genuinely restore. |
| Baseline | Row counts, aggregates, invariants, versions/offsets, timestamps. | A trustworthy pre-change reference exists. |
| Checkpoint design | Batch key ranges, commit boundaries, checkpoint schema, resume steps. | Progress can be recovered after crashes or pauses. |
| Dry-run/rehearsal | Script version/hash, outputs, execution plans, test results. | Affected record sets and impacts were vetted. |
| Stop criteria | Thresholds, metric sources, owners, and post-stop actions. | Stop triggers are measurable and owned. |
| Concurrency control | Lock/quiesce/version strategies and conflict handling. | Concurrent changes stay controlled. |
| Execution record | Batch IDs, timings, row counts, errors, checkpoints, identities. | Every execution step is auditable. |
| Validation/reconciliation | Integrity, checksums, aggregates, consumer lag, business outcomes. | Post-change data is accurate and synchronized. |
| Recovery decision | Rollback/restore/forward-fix/compensation plans and approvals. | The team knows how to handle failure. |
| Handover | Runbooks, owners, exceptions, final state, and reviews. | Incoming on-call has complete context. |

Evidence must capture timestamps, timezones, environments, databases/clusters, datasets, change IDs, script checksums, operators, and reviewers. Never store personal data or secrets in logs/tickets unnecessarily; rely on aggregates, masked samples, and access-controlled links.

### 14.1. Change Safety Record Template

```yaml
data_change:
  change_id: CHG-DATA-007
  service: order-service
  environment: production
  dataset: orders
  owner: commerce-data-owner
  operator: data-migration-role
  scope:
    predicate_id: pending_orders_before_cutoff
    expected_rows_min: 9000
    expected_rows_max: 11000
  recovery:
    backup_id: backup-orders-before-change
    recovery_point: "2026-12-01T01:00:00Z"
    restore_test_reference: "evidence/restore-test-2026-11"
  checkpoint:
    strategy: primary_key_range
    last_committed_id: null
    batch_size_target: 500
  stop_criteria:
    max_failed_rows: 0
    max_replication_lag_seconds: 60
    max_execution_minutes: 90
    stop_owner: database-on-call
  script:
    version: "migration-7.2"
    sha256: "approved-script-checksum"
  approval:
    change_review: approved
    data_owner: approved
  status: prepared
```

This template is illustrative, not a runnable config. Expected row ranges, batch sizes, lag limits, and durations must reflect rehearsals and real SLOs. Never put secrets or record payloads in templates.

## 15. End-to-End Example: Normalizing Order Statuses

Suppose a team needs to move overdue `PENDING` orders to `EXPIRED` under a business rule approved by the data owner. This affects the Order Service database, Order History projection, Fulfillment consumer, and reporting.

### 15.1. Scope and Precheck

The team confirms:

- Order Service is authoritative for `order_status`.
- The predicate covers status `PENDING` and creation times before the approved cutoff.
- Orders with active payment authorizations or fulfillment workflows are excluded per business rules.
- Expected row counts are precomputed and broken down by day/tenant.
- Consumers receiving status-change events deduplicate by event ID.
- No competing migrations/jobs write to the same records.

### 15.2. Backup Copy and Checkpoints

The team creates a database-native backup or PITR marker per policy, logging backup ID, transaction position, and key reference. They review the latest restore test; if schemas or keys changed since that test, additional validation runs. Baselines capture status counts, order aggregates, and partition checksums.

Batches divide by primary key range. Each batch logs ID, expected count, affected count, commit status, last committed ID, and validation outcome. Emitted events carry idempotency keys/outbox entries so consumers never duplicate side effects.

### 15.3. Stop Criteria

- Abort before starting if expected row count falls outside the approved range.
- Stop if orders with invalid payment/fulfillment states match the predicate.
- Pause if Checkout API p95 breaches guardrails or DB lock waits spike abnormally.
- Stop if replication/consumer lag breaches agreed thresholds.
- Stop if affected row count diverges from expected without explanation.
- Refuse to resume if checkpoints mismatch actual committed state.

### 15.4. Post-Batch Verification

Reconcile transitioned orders, remaining eligible orders, emitted events, consumer states, and invariants. Inspect masked sample records per the sampling plan. If projections lag within freshness objectives, monitor convergence; if breached, halt expansion and resolve consumer lag.

### 15.5. If Forced to Stop Mid-Run

Preserve batch ID and last committed checkpoint. Never rerun an indeterminate batch blindly. Confirm whether the transaction committed or rolled back, inspect outbox/events and consumer states, then decide on resume, compensation, or forward-fix. Full database restore is chosen only after assessing valid transactions post-backup and their replay plan.

## 16. Common Pitfalls

**Checking only backup job success.** Verify backup IDs, log chains, keys, restore paths, and integrity.

**Assuming live snapshots are application-consistent.** Snapshots can be crash-consistent only; check database/application quiesce or native backup mechanisms.

**Picking the latest backup without checking log chains.** PITR can miss segments or fail to reach exact points. Record transaction positions and chain validity.

**Omitting pre-change baselines.** Without them, you lack reliable numbers to detect drift. Record counts, aggregates, and invariants.

**Writing checkpoints before commit.** Resume skips uncommitted data. Bind checkpoints strictly to commit boundaries.

**Non-idempotent batches.** Crash retries create duplicates or repeated side effects. Build idempotency and reconciliation.

**Vague stop criteria.** "Stop if the system gets slow" omits metrics, thresholds, and decision-makers. Define concrete criteria prior to the change window.

**Zero recovery buffer.** Exhausting the entire change window running the migration leaves no time to verify or restore. Reserve recovery buffer explicitly.

**Full restores discarding newer transactions.** Can wipe valid writes occurring after the recovery point. Use PITR, capture/replay, or forward-fix.

**Patching projections instead of authoritative sources.** Overwrites data or skews lineage. Fix authoritative sources/pipelines and rebuild cleanly.

**Forgetting external side effects.** Rolling back transactions does not recall sent emails, payments, or webhooks. Use outboxes, idempotency, or compensation.

**Skipping post-change consumer and replica checks.** Source data may be accurate while read models/event pipelines lag or diverge. Include consumer lag and reconciliation in validation.

## 17. Pre-ORR Practical Checklist

- [ ] Change record specifies dataset, predicate, before/after states, owners, and blast radius.
- [ ] Authoritative source, write authority, and affected consumers are confirmed.
- [ ] Change type, side effects, and concurrency risks are classified.
- [ ] Appropriate backup copy is created with logged ID, timestamp, scope, keys, and retention.
- [ ] Backup/PITR chains are verified; restore/decrypt paths and permissions work.
- [ ] Where needed, restore rehearsals checked integrity, consistency, and apps.
- [ ] Technical and business baselines are reproducible for post-change comparison.
- [ ] Checkpoints record IDs, transaction boundaries, watermarks/batch ranges, and commit statuses.
- [ ] Resume semantics, idempotency, and unknown-batch handling are clear.
- [ ] Dry-runs/rehearsals validated predicates, row counts, execution plans, and compatibility.
- [ ] Preconditions are defined and all pre-run gates pass.
- [ ] Stop criteria include metrics, thresholds, scopes, owners, and post-stop actions.
- [ ] Soft pause, hard stop, transaction rollback, and process termination are distinguished.
- [ ] Recovery strategy specifies rollback, restore, PITR, forward-fix, or compensation.
- [ ] Time buffers exist in the change window for validation and recovery.
- [ ] Batch size, locking/concurrency, and resources were tested appropriately.
- [ ] Dashboards monitor checkpoints, errors, locks, latency, lag, capacity, and business invariants.
- [ ] Runbooks explain stopping, determining commit states, resuming, and escalating.
- [ ] Evidence lists sources, timestamps, environments, script checksums, owners, and reviewers.
- [ ] Post-change results are reconciled against baselines and critical consumers.

A data change should start only when the team holds a suitable backup, knows how to verify and restore it, enforces commit-bound checkpoints, and defines measurable stop criteria. During execution, validate every batch before scaling up; whenever safety signals degrade or data state becomes ambiguous, stop per runbook. This discipline keeps changes traceable, bounds blast radius, and equips responders to make evidence-backed recovery decisions.
