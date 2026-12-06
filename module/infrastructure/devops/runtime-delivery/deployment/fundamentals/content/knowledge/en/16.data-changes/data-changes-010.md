# Handling Failed or Partially Completed Migration Steps

Data changes in a deployment can include schema updates, record transformations, data backfills, index creation, message format changes, or syncing data into a new structure. A migration step may fail before writing any data, fail after writing partially, or report an error even though the database operation completed. Re-running the entire command without checking actual state can create duplicate data, overwrite newer updates, skip records, or break consistency.

Therefore, handling a failed migration must begin by determining exactly which steps ran, which changes committed, and what work remains. Only then should you decide to resume, safely re-run, repair state, apply a compensating migration, or restore from backups. This mechanism must be designed before deployment, especially for large or irreversible data changes.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson focuses on recovering when a migration step fails or partially completes. Learners will distinguish pre-commit and post-commit failures, design checkpoints and idempotency, handle batch migrations, manage migration ledgers, assess rollback viability, and record recovery evidence.

## 1. Why Can Migrations Fail Partially?

A migration often consists of multiple operations that do not always sit inside a single transaction. A DDL command may commit independently; a backfill job may update millions of rows in batches; a pipeline may create an index before updating data; or publishing an event may succeed while updating completion status fails.

Common scenarios:

- Database connection drops after the server committed but before the client received acknowledgment.
- A transaction rolls back, yet an earlier DDL statement or external side effect sat outside the transaction.
- A batch job finishes several segments before hitting a data error or timing out.
- A worker stops between writing records and updating its checkpoint.
- A migration runs concurrently from two pipelines or two operators.
- Disk space, quotas, lock timeouts, or replication lag exceed limits.
- A new constraint is added, yet existing data violates it.
- The application writes data using the old schema while backfill is running.
- The transformation succeeds, yet the migration ledger fails to update.
- The migration ledger records completion while an external action remains unfinished.

The tricky part is that command status and actual data state can diverge. A pipeline timeout does not prove the database remained unchanged. Likewise, a ledger showing `RUNNING` does not tell you how many records were actually updated.

## 2. Classifying Failure States

Before recovering, classify the state into one of four main categories:

| State | Indicators | Approach |
|---|---|---|
| Not started | No changes applied; checkpoint at start | Fix root cause and start |
| Failed before commit | Transaction rolled back or changes uncommitted | Verify no non-transactional side effects, then re-run |
| Partially completed | Some batches or operations committed, remainder unfinished | Measure progress, verify consistency, then resume or repair |
| Indeterminate outcome | Client lost connection or timed out on commit; server status unknown | Read state from authoritative source before retrying |

Never infer state from exit codes alone. Inspect the database, migration ledger, checkpoints, audit logs, row counts, checksums, or relevant business markers.

### 2.1. Pre-Commit Failures

If all operations sat inside an atomic transaction that rolled back, data within the transaction scope usually returns to its prior state. Still, verify:

- Did any operation execute outside the transaction?
- Does the database support rolling back that DDL inside the transaction?
- Did triggers, sequences, message publishing, or external APIs leave independent side effects?
- Did other transactions concurrently write data during the migration?

Only after confirming these conditions can you treat the migration as having made no data changes.

### 2.2. Commit Succeeded Yet Pipeline Reported Failure

A common scenario is the database committing, then the connection dropping before the client receives confirmation. The pipeline marks the job failed, and a subsequent run re-executes the operation.

For example, adding a column succeeded in the database, then the next pipeline step timed out. On retry, the column-add command errors because the column already exists. This does not mean the database is broken; the pipeline must inspect the schema and continue from actual state.

### 2.3. Partial Completion

In batch migrations, early batches commit and a later batch fails. Data is now in a mixed state—some records hold the new field while others still hold only the old field.

Determine:

- Which batches completed?
- Are any batches still running or have unknown commit outcomes?
- Were any records skipped due to data errors?
- Are application writers still updating those records?
- Can current application versions read both states?

### 2.4. Indeterminate State

When a connection drops mid-commit, retrying immediately risks applying side effects twice. That is why critical operations need operation IDs, idempotency keys, or queryable markers to tell whether the prior attempt completed.

Without markers, reconcile data state using business conditions. Never fabricate a completion marker just to advance the pipeline without verifying data.

## 3. Initial Incident Response Workflow

When a migration fails, the first priority is halting further propagation of changes and preserving evidence.

### Step 1: Stop Actors That Can Keep Writing

- Pause the pipeline or scheduler running the migration.
- Prevent other workers from picking up the same migration job.
- Preserve release IDs, migration IDs, and logs.
- If the application still writes data, evaluate whether to temporarily limit affected writers or features.

Avoid reflexively shutting down the entire database or application. Choose the smallest isolation scope to avoid disrupting unrelated functionality.

### Step 2: Identify the Migration and Versions

Record:

- Release ID and deployment ID.
- Migration ID, version, or script checksum.
- Target database/cluster/schema.
- Start and end timestamps.
- Executing worker, pipeline, or actor.
- Application versions actively reading/writing data.
- Dependent migrations applied earlier.

### Step 3: Gather Actual State

Read the migration ledger, schema metadata, checkpoints, batch markers, row counts, and audit events. For large datasets, run bounded, indexed queries to avoid adding load during an incident.

### Step 4: Assess Impact

Identify business flows that may read or write mixed-state data. Check error rates, bad data, duplicate transactions, queue backlogs, and replication lag. Disable feature flags or keep traffic on compatible versions if needed.

### Step 5: Choose the Recovery Path

- **Resume** from checkpoint if operations can proceed safely.
- **Retry** in full if proven idempotent with no unintended partial commits.
- **Repair** errored records or inconsistent states.
- **Compensating migration** if business side effects must be offset.
- **Restore** from backup or point-in-time recovery when data is broadly corrupted and that path is evaluated.

### Step 6: Verify Before Reopening

Check schemas, row counts, checksums, business invariants, replication, and application version compatibility. Reopen pipelines or features only once verification evidence passes.

~~~mermaid
flowchart TD
    A["Migration failed or timed out"] --> B["Pause related pipeline and workers"]
    B --> C["Identify migration ID and target"]
    C --> D["Read ledger, schema, checkpoints, and data"]
    D --> E{"State clear?"}
    E -->|No| F["Hold safe state and investigate further"]
    E -->|Yes| G{"Data partially committed?"}
    G -->|No| H["Fix root cause and controlled retry"]
    G -->|Yes| I{"Checkpointed and idempotent?"}
    I -->|Yes| J["Resume from checkpoint"]
    I -->|No| K["Repair or compensating migration"]
    H --> L["Reconcile and verify"]
    J --> L
    K --> L
    L --> M{"Invariants and compatibility pass?"}
    M -->|Yes| N["Update ledger and continue release"]
    M -->|No| F
~~~

## 4. Migration Ledgers and Execution Status

A migration ledger records which migrations ran, which versions, which checksums, and execution outcomes. It is an essential reference, though never the sole proof of data state.

A ledger may store:

| Field | Meaning |
|---|---|
| `migration_id` | Unique identifier of the migration step |
| `checksum` | Hash of the approved migration contents |
| `status` | `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, or `NEEDS_REPAIR` |
| `started_at` / `finished_at` | Start and end timestamps |
| `actor` | Pipeline, worker, or operator |
| `target` | Target database, schema, or partition |
| `checkpoint` | Last verified position or batch |
| `attempt` | Execution attempt number |
| `error_code` | Standardized error code |
| `release_id` | Release containing the migration |

Exact status names vary by tool. What matters is distinguishing unrun, running, completed, failed, and intervention-needed states.

### 4.1. Never Tamper with Ledgers to Hide Errors

Do not flip `FAILED` to `COMPLETED` merely to let the pipeline advance. If the migration truly completed while the ledger lagged behind, verify the schema and data first, then use a documented reconciliation procedure to update the ledger.

Similarly, never delete a ledger row and re-run the script without understanding what already committed. Deleting ledger entries does not undo data; it only erases history of the prior run.

### 4.2. Checksums and Immutable Migrations

A migration already executed in a live environment should be treated as an immutable artifact. If a fix is needed, create a new versioned migration or repair script. Never silently edit old scripts, as environments end up with diverging checksums.

Checksums detect scripts altered after review. When a checksum mismatch occurs, halt and verify artifact provenance before proceeding.

### 4.3. Reconciling Ledger with Actual State

A ledger claiming completion while the schema lacks the change suggests silent failure, rollback, or out-of-band modification. Conversely, a changed schema with an un-updated ledger suggests a commit succeeded just before the pipeline disconnected.

Reconciliation must verify both sides:

- Ledger and checksums.
- Schema metadata and constraints.
- Migrated data.
- Batch checkpoints and record counts.
- Audit logs or transaction history if available.

## 5. Designing Migrations for Safe Re-Runs

Idempotency is the property where executing an operation multiple times with the same input produces the same outcome as executing it once. Idempotent migrations make retries safer, though you must understand the exact scope of that guarantee.

### 5.1. Idempotent DDL

Some databases support syntax like `IF NOT EXISTS` or `IF EXISTS` for certain DDL statements. Example:

~~~sql
ALTER TABLE customer
ADD COLUMN IF NOT EXISTS normalized_email TEXT;
~~~

This is illustrative only; syntax and semantics vary by DBMS. `IF NOT EXISTS` does not guarantee an existing column has the desired type, nullability, or default. Verify the schema after executing.

A safe script should:

- Inspect state before altering.
- Verify state after altering.
- Halt if an object already exists with the wrong definition.
- Record migration ID and checksum.
- Never swallow unexpected errors by treating all failures as success.

### 5.2. Idempotent Data Updates

Example updating a new field from an old field:

~~~sql
UPDATE customer
SET normalized_email = LOWER(TRIM(email))
WHERE normalized_email IS NULL
  AND email IS NOT NULL;
~~~

Updating only rows lacking a new value reduces the risk of re-transforming converted data. However, if source `email` changed after the initial run, `normalized_email` may drift out of sync. Define sync and concurrency rules between the application and migration.

Do not rely on `NULL` checks as a universal idempotency mechanism for every migration. Ensure conditions match business state and never skip rows needing repair.

### 5.3. Idempotency Keys for External Operations

If a migration provisions resources or calls external APIs, pass a stable operation ID so target systems recognize retries of the same operation. For example, creating a subscription can use migration ID plus record ID as an idempotency key.

If the target API lacks idempotency support, store pre/post state and verify results before retrying. Never re-send transaction-creating requests simply because the client missed a response.

### 5.4. Idempotency Does Not Replace State Verification

A statement can be syntactically idempotent yet behave wrongly under concurrent data changes. For instance, updating only when the new field is `NULL` may skip a record updated by the application between two runs. Thus, still enforce:

- Pre-write condition checks.
- Transactions, locks, or optimistic concurrency where appropriate.
- Checkpointing only after verifying commits.
- Post-completion data reconciliation.

## 6. Checkpointing and Resuming Batch Migrations

For large datasets, processing everything in one transaction holds locks too long, bloats transaction logs, or exceeds time limits. Batch migrations split work into small, independently committable and observable chunks.

### 6.1. Choosing Checkpoints

A checkpoint can be:

- Last processed ID.
- Key range.
- Partition or shard.
- Timestamp/sequence watermark.
- Batch number and checksum.
- A set of completed IDs recorded in a progress table.

Checkpoints need stable ordering independent of shifting offsets. With incrementing IDs, decide how records inserted mid-migration are handled.

### 6.2. Committing Data and Checkpoints Together

When data and checkpoints live in the same database, updating both inside one transaction is safe:

~~~sql
BEGIN;

UPDATE customer
SET normalized_email = LOWER(TRIM(email))
WHERE id > :last_id
  AND id <= :batch_end
  AND normalized_email IS NULL;

UPDATE migration_progress
SET last_completed_id = :batch_end,
    updated_at = CURRENT_TIMESTAMP
WHERE migration_id = :migration_id;

COMMIT;
~~~

This is SQL pseudocode; parameter syntax and transaction types depend on the database. On commit, both data and checkpoint save together. On rollback, neither updates.

If checkpoints reside in another system, data can commit while checkpointing fails, or vice versa. In that case, design operation IDs, outbox/ledgers, or reconciliation to avoid skipped or duplicated writes.

### 6.3. Avoid Relying Solely on Offsets

Offset-based pagination can skip or duplicate rows when datasets change between batches. Keyset pagination on a stable key generally suits large migrations better:

~~~sql
SELECT id, email
FROM customer
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

After processing a batch, save the last verified ID as the checkpoint. Account for new rows with IDs below watermarks, non-sequential IDs, or partition changes; snapshots or fixed high-water marks may be needed.

### 6.4. Resuming After Failure

When a batch fails:

1. Read the last committed checkpoint.
2. Check whether the next batch partially committed.
3. Read data state within that batch's range.
4. If data and checkpoint match, resume from the next batch.
5. If partial writes exist, repair or re-run the batch idempotently.
6. Log the attempt and recovery outcome.

Never manually advance checkpoints past a failed batch just to unstick a job. If records fail conversion, move them to a quarantine/error table, define resolution rules, and explicitly track skipped counts.

### 6.5. Rate Limiting

Batch migrations must bound:

- Batch size.
- Concurrent workers.
- Lock durations.
- Transaction log/WAL growth.
- CPU, I/O, and replication lag.
- Write throughput and load on serving applications.

Throttle down or pause when database latency, replica lag, or error rates cross thresholds. Increasing concurrency does not always speed up migrations; it can trigger lock contention and degrade production capacity.

## 7. Handling Failed DDL and Schema Changes

DDL (Data Definition Language) covers creating/altering/dropping tables, columns, indexes, constraints, and schema objects. Transactional behavior of DDL differs across databases and statement types. Some commands run slowly, lock tables, or require extra space.

### 7.1. Verify Objects Before Retrying

If index creation times out, do not assume the index does not exist. Query catalog metadata:

- Does the index already exist?
- Do its name, columns, order, predicates, and uniqueness match?
- Is it in a valid/ready state?
- Is a build still actively running?
- Are locks or transactions still holding resources?

An index with the right name yet wrong definition is not complete. Repair using database-specific procedures.

### 7.2. Online/Concurrent Index Builds

Some databases support building indexes with reduced write-locking, yet leave an invalid index behind upon failure. Recovery depends on the DBMS; check documentation and catalog state before dropping/rebuilding.

Never re-run concurrent index builds repeatedly in parallel. Use migration locks and inspect index state before retrying.

### 7.3. Constraints and Violating Data

Adding `NOT NULL`, `UNIQUE`, or `FOREIGN KEY` can fail because existing data violates the constraint. Workflow:

1. Identify the exact violating records.
2. Classify bad, duplicate, or orphaned rows.
3. Choose business-approved repair rules.
4. Run bounded, audited repairs.
5. Re-verify all rows against the rule.
6. Apply the constraint once data complies.

Never delete violating rows just to make a migration pass without assessing business impact and retention rules.

### 7.4. Expand-Contract Lowers Risk

Split breaking schema changes across multiple releases:

- Expand: add new columns or structures while keeping old structures.
- Migrate: backfill and shift application reads/writes to the new structure.
- Verify: confirm no readers/writers depend on the old structure.
- Contract: drop old columns or constraints in a separate change.

If the migrate step fails partially, keep the schema in expand state so applications stay operational. Avoid rushing to contract or roll back schemas once data conversion has started.

## 8. Repair, Retry, Compensation, and Restore

Different recovery mechanisms solve different problems. Pick based on data state and operation reversibility.

### 8.1. Retry

Retry repeats the exact operation. Only appropriate when:

- The root cause of failure is resolved.
- Operations are idempotent or proven uncommitted.
- No unhandled partial side effects exist.
- Input preconditions remain valid.

Retries need attempt caps, backoff, and error classification. Never endlessly retry permanent data errors or constraint violations.

### 8.2. Resume

Resume continues from a verified checkpoint. Fits batch migrations with clear progress and independently committed batches. Inspect the final batch's data before advancing checkpoints.

### 8.3. Repair

Repair fixes inconsistent states without reversing the entire migration. Examples:

- Backfilling missing values for skipped rows.
- Fixing records converted wrongly per approved rules.
- Rebuilding an invalid index.
- Re-syncing checkpoints based on verified data.
- Resolving quarantined error records.

Repair scripts require versioning, scoped ranges, dry-runs/reports, appropriate backups or snapshots, and pre/post record count verification.

### 8.4. Compensating Migrations

Compensation introduces a new action to offset the business impact of an earlier action. It is not necessarily a byte-for-byte restoration of old state.

For example, if a migration wrongly updates a batch of order statuses, compensation moves them to business-defined statuses after reconciliation. For financial transactions or emitted external events, issue reversing entries or compensating events per domain rules rather than deleting history.

Compensation requires idempotency keys, record scoping, auditing, and reconciliation.

### 8.5. Restoring from Backups or Point-in-Time Recovery

Restore fits widespread data corruption where repair is unsafe. However, restoring a production database can discard valid transactions occurring after the backup/PITR timestamp or cause drift against other systems.

Before restoring:

- Verify RPO/RTO and target recovery point.
- Confirm the backup is restorable and covers the right scope.
- Assess transactions occurring after the recovery timestamp.
- Plan reconciliation with queues, payment providers, object storage, and downstream systems.
- Plan traffic shifting and protection of new writes during recovery.
- Assign an accountable owner and decide per incident procedures.

Never treat restore as a casual undo button for every failed migration.

## 9. Choosing Recovery Paths by Change Type

| Scenario | Typical Appropriate Approach | Mandatory Verification |
|---|---|---|
| Full transaction rollback | Fix root cause and retry | Confirm no out-of-transaction side effects |
| DDL committed, ledger not updated | Reconcile ledger or migration state | Inspect actual objects and definitions |
| Batch partially committed with checkpoint | Resume | Check final batch and checkpoint |
| Batch has errored records | Quarantine/repair then resume | Reconcile counts and business rules |
| Commit outcome unknown | Read actual state and operation markers | Do not blindly retry |
| Bad data transform in narrow scope | Repair or compensating migration | Backup/snapshot, dry-run, and audit |
| Widespread data corruption | Evaluate restore/PITR | RPO/RTO and external system reconciliation |
| New schema incompatible with old app | Keep expand state, roll forward, or recover per plan | Reader/writer compatibility |
| External events already emitted | Compensation or downstream handling | Idempotency, event identity, and reconciliation |

## 10. Concurrency Control and Migration Locks

Two migrations altering one table or two workers processing one batch can cause race conditions, duplicate writes, or corrupted checkpoints.

### 10.1. Migration Locks

Locks should guard the migration ID or relevant schema/database scope. Lock records can store owner, lease, heartbeat, and start time. If a worker dies, confirm no old transaction or process remains active before releasing a stale lock.

Never delete a lock merely because execution took longer than expected. Inspect database sessions, transactions, queries, and worker state first.

### 10.2. Leases and Fencing Tokens

With distributed workers, leases can expire while an old worker remains alive due to GC pauses or network drops. Fencing tokens increment with each ownership grant; target datastores accept operations only from the latest token. This blocks stale workers from writing after lock ownership transfers, provided the datastore validates tokens.

### 10.3. Optimistic Concurrency

If rows carry a `version` or `updated_at`, migrations can update only when the observed version matches. If the condition fails, skip and requeue instead of overwriting newer application updates.

Conceptual example:

~~~sql
UPDATE customer
SET normalized_email = :new_value,
    version = version + 1
WHERE id = :id
  AND version = :observed_version;
~~~

If affected rows equal zero, the record changed since read time. The worker must re-read and evaluate rather than treating zero updated rows as default success.

## 11. Data Changing While Migration Runs

A batch backfill may scan data while the application continues writing. Without coordination, new rows may go unmigrated or new fields may be overwritten with legacy values.

Common strategies:

- Application-level dual-writes during transition.
- Change Data Capture (CDC) or event streams capturing post-snapshot changes.
- Snapshots/high-water marks bounding initial data scope.
- Key-range backfills followed by catch-up passes before switching reads.
- Brief writer pauses when business rules permit.

A backfill workflow may:

1. Add the new column and deploy code dual-writing old/new fields.
2. Record a high-water mark for initial data.
3. Backfill in batches up to the high-water mark.
4. Process post-snapshot updates via CDC or catch-up queries.
5. Reconcile counts and values.
6. Switch readers to the new field.
7. Observe for a period.
8. Contract the old field in a later release.

If a migration fails during backfill, it can resume from checkpoints while dual-writes keep incoming data synced. Still, control update ordering and concurrent modifications.

## 12. Example: Backfill Failing After Multiple Batches

Suppose the `customer` table has 8 million records. A release adds `normalized_email` and backfills in batches of 50,000 rows. After 62 batches, the worker hits invalid email formats and drops its database connection.

State to verify:

- Up to which ID did the 62 batches checkpoint commits?
- Did batch 63 partially commit?
- Were new records created by the application past the high-water mark dual-written?
- Were any records routed to quarantine?
- Did database replica lag and transaction logs return to normal?

Recovery workflow:

1. Pause the worker and keep the migration ID intact.
2. Read the migration ledger and last committed checkpoint.
3. Inspect batch 63 data without assuming it never ran.
4. Classify invalid emails and log IDs into a quarantine table with error reasons.
5. Fix transformation logic for valid records; never invent synthetic values unless approved by business rules.
6. Re-run the failed batch using idempotency guards and version checks.
7. Resume from the checkpoint once the final batch reconciles.
8. Run catch-up for records modified during backfill.
9. Compare eligible, converted, and quarantined counts.
10. Switch readers to the new field only when coverage meets business criteria.

Here, there is no need to roll back adding the column if it causes no incompatibility. Staying in expand state lets the team fix backfill without forcing the application back to the old structure.

## 13. Post-Recovery Verification and Reconciliation

A migration is complete only when data satisfies defined invariants. An exit code of `0` or a ledger status of `COMPLETED` is insufficient.

### 13.1. Structural Checks

- Columns, indexes, constraints, and types match definitions.
- Indexes are valid and usable by the query planner.
- No unexpected migrations or transactions remain active.
- Schema version matches the release.

### 13.2. Count and Distribution Checks

- Total records in scope.
- Converted record count.
- Unconverted record count.
- Quarantined record count.
- Errored or duplicate record count.
- Breakdown by partition, time window, or business status.

### 13.3. Value and Invariant Checks

Examples:

- New field is non-`NULL` for mandatory records.
- Pre/post balance totals reconcile.
- Foreign keys have zero orphan records.
- Normalized values match transformation rules.
- Generated event counts match business event counts.
- No invalid transaction states exist.

For large datasets, compute checksums by partition or key range. Standardize data canonicalization and exclude legitimately changing columns like `updated_at`; checksums fail meaninglessly if both sides serialize differently.

### 13.4. Replication and Application Checks

- Replication lag returns within thresholds.
- Query latency, lock waits, and connection pools stabilize.
- Running application versions read/write the current schema cleanly.
- Queue consumers and CDC drain relevant backlogs.
- Critical business flows pass smoke tests.
- Dashboards and alerts reflect the right release/migration ID.

## 14. Recording Repairs and Audit Trails

Every recovery action must be traceable:

- Original migration ID and checksum.
- Distinct repair/compensation ID and checksum.
- Release, database, and data scope.
- Pre/post checkpoints.
- Counts read, updated, skipped, and quarantined.
- Root cause, reason, and recovery decision.
- Executing operator or worker.
- Timestamp, duration, and attempt count.
- Backup/snapshot references if applicable.
- Reconciliation outcomes and continuation approvals.

Never log sensitive data or secrets. In quarantine tables, store only minimal debugging identifiers, restrict access, and enforce retention limits.

Example decision record:

~~~json
{
  "migration_id": "customer-email-normalize-v3",
  "repair_id": "repair-customer-email-2026-12-02-01",
  "release_id": "customer-api-5.7.0",
  "target": "production/customer",
  "status": "NEEDS_REPAIR",
  "checkpoint_before": 3100000,
  "checkpoint_after": 3150000,
  "processed": 50000,
  "quarantined": 17,
  "decision": "repair_then_resume",
  "actor": "migration-worker",
  "verified": false
}
~~~

This is an illustrative example. The record should only move to completed after repair, resumption, and reconciliation are verified.

## 15. Common Mistakes During Migration Recovery

| Mistake | Consequence | Improvement |
|---|---|---|
| Retrying immediately after timeout | Already-committed operations run twice | Inspect actual state and operation markers |
| Deleting migration ledger to re-run | Loses history while data remains altered | Reconcile ledger against schema and data |
| Editing an already-run migration | Environments diverge on checksums and outcomes | Create a new versioned repair migration |
| Manually marking `COMPLETED` | Pipeline advances despite incomplete data | Update only after reconciliation |
| Skipping checkpoint of final batch | Risks duplicating or missing data | Commit data and checkpoints consistently |
| Using offsets on mutating datasets | Skips or double-processes records | Use keyset pagination, snapshots, or high-water marks |
| Running multiple workers without locks | Race conditions and overwrites | Enforce migration locks, leases, and fencing |
| Silently dropping errored records | Incomplete data migration | Quarantine, assign owner, and define resolution |
| Rolling back incompatible DDL | Data loss or application read failures | Use expand-contract and assess dependencies |
| Restoring without external reconciliation | Database drifts from payments, queues, or object stores | Plan post-PITR reconciliation |
| Skipping post-repair data checks | Bugs persist as release continues | Verify invariants, row counts, checksums, and smoke tests |

## 16. Failed Migration Recovery Checklist

### Containment and State Assessment

- [ ] Paused pipelines/workers capable of continuing writes.
- [ ] Recorded migration ID, checksum, release ID, and target.
- [ ] Identified which transactions/batches committed.
- [ ] Inspected migration ledger, schema, and checkpoints.
- [ ] Checked for commit-succeeded-but-client-timed-out cases.
- [ ] Identified which application writers remain active.

### Selecting Recovery Strategy

- [ ] Evaluated whether retries are safe/idempotent.
- [ ] Resumption starts only from verified checkpoints.
- [ ] Failed batches have quarantine or repair rules.
- [ ] External side effects have operation IDs or reconciliation.
- [ ] Compensation/restore evaluated for data impact.
- [ ] Migration locks and concurrency controls verified.

### Execution and Verification

- [ ] Repair scripts carry distinct versions and checksums.
- [ ] Dry-run/reports or scope estimates run before writing.
- [ ] Backups/snapshots match risk level.
- [ ] Batch size, concurrency, and database load are controlled.
- [ ] Row counts, checksums, and business invariants pass.
- [ ] Schema, indexes, constraints, and replication state are valid.
- [ ] Applications and dependencies are compatible with converted data.
- [ ] Ledger updates only after verification evidence.
- [ ] Audit records and approvals are saved.

## 17. Measuring Migration Process Reliability

Track:

- **Migration success rate:** share of migrations completing without manual intervention.
- **Partial completion rate:** share stopping after partial commits.
- **Resume success rate:** share resuming from checkpoints and completing accurately.
- **Retry duplication rate:** retries causing duplicate operations or rows.
- **Repair volume:** records and migrations requiring repair.
- **Quarantine rate:** share of records unable to convert automatically.
- **Migration recovery time:** duration from failure detection until data is verified.
- **Reconciliation variance:** discrepancy between expected and actual figures post-migration.
- **Replication lag peak:** highest replication lag observed during migration.
- **Ledger drift count:** instances where the ledger disagrees with actual schema or data.

Never game migration success rates by ignoring errored rows or marking completion prematurely. Recovery quality is measured by correctness, traceability, and time to restore stable state.

## 18. Conclusion

When a migration fails or completes partially, inspect actual database and data state before retrying, resuming, or rolling back. Migration ledgers, checksums, checkpoints, transaction boundaries, and operation IDs identify what committed. For batch jobs, commit data and checkpoints consistently, control concurrency, and isolate errored rows.

Retries suit idempotent operations with clear state; resumes suit reliable checkpoints; repairs or compensation fix inconsistent data; restores should be chosen only after assessing RPO/RTO and external system impact. Reopen rollouts only once schemas, data, applications, and dependencies reconcile. Designing recoverability upfront lets migrations continue safely after failures without hiding mutated data.
