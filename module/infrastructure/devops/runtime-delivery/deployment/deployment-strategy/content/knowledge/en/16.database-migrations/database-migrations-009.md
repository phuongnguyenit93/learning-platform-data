# Handling Failed or Partially Completed Migrations

A database migration can fail before starting, stop midway, or report an error after some changes have already been applied. In such cases, immediately re-running the exact migration command or rolling back the application can complicate things further: some columns are already created, data is only partially backfilled, an index sits in an invalid state, or the migration history table does not match actual state.

This lesson belongs to the **Database Migrations** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. It teaches how to identify failed or incomplete migrations, determine actual database state, choose among resuming, repairing and rerunning, compensating migrations, or restoring, and organize safe workflows on Kubernetes or cloud.

## 1. Why Can a Migration Complete Only Partially?

Migrations often comprise multiple operations: creating structures, adding constraints, transforming data, building indexes, updating metadata, and recording applied versions. An error midway through the sequence does not mean every prior step automatically rolled back.

Common causes:

- **SQL or schema errors:** invalid syntax, incompatible data types, constraint violations, or existing objects.
- **Timeouts or dropped connections:** the client disconnects while the database may still be executing or already committed.
- **Resource exhaustion:** out of disk space, high disk I/O, growing transaction logs/WAL, lock timeouts, or insufficient memory.
- **Lock contention:** the migration waits on locks too long, gets cancelled, or blocks production requests.
- **Non-transactional DDL:** some DDL statements auto-commit or cannot run inside transactions, so earlier steps persist.
- **Interrupted backfill:** a batch-processing job stops after several batches; part of the records were migrated.
- **Pod/Job termination:** node drains, rollouts, OOMKilled, evictions, or Job deadlines killing the process.
- **Concurrent migration runs:** multiple replicas or pipelines attempting to apply one migration simultaneously.
- **Migration history write failure:** database changes committed, yet the tool failed to record migration state, or vice versa.

Remember that **actual database state and migration ledger state can differ**. The ledger records what the tool believes was applied; it does not substitute for inspecting the real schema and data.

## 2. Distinguishing Failure States

Before fixing, determine where the migration stopped. Remediation depends on actual state.

| State | Signs | Primary risk | Initial action |
| --- | --- | --- | --- |
| Not started | No object/data changes; ledger unrecorded | Lower, though must verify no query is still running | Fix root cause, then rerun per process |
| Still running | Session/transaction or DDL still active | May hold locks, load, or keep writing data | Identify process, locks, and impact before intervening |
| Failed inside rolled-back transaction | Database confirms rollback; no changes inside transaction | Side effects outside transaction or earlier steps may remain | Verify entire migration, fix, and rerun |
| DDL partially applied | Some tables/columns/indexes already exist | Rerunning fails on object exists or builds wrong structure | Compare each object against target state |
| Partial backfill | Some records migrated | Rerunning may skip or overwrite newer data | Identify checkpoint, idempotency, and reconcile |
| Data committed, ledger unrecorded | Schema/data changed, migration history un-updated | Tool may try running the migration again | Do not manually mark applied before verifying impact |
| Ledger recorded, later step failed | Tool reports complete while overall workflow unfinished | Secondary steps may be skipped | Verify commit boundary and which steps sit outside migration |
| Unknown state | Client timed out/disconnected; server commit unclear | Blind retries may duplicate or corrupt data | Freeze rollout, read DB and ledger state first |

A non-zero exit code alone does not prove the database remained untouched. Conversely, a migration tool reporting "applied" does not prove backfills, consumers, or post-migration tasks finished if managed separately.

## 3. Stopping Further Damage and Preserving Evidence

When a migration fails, first stop the situation from worsening. Never rush to delete Pods, edit the ledger, or rerun the migration before understanding what the database is doing.

Initial workflow:

1. Pause the pipeline/release running the migration and block subsequent rollouts from starting new migrations.
2. Identify migration ID, release ID, database/cluster, environment, and start time.
3. Confirm no other migration runner is executing concurrently.
4. Inspect sessions, transactions, locks, running queries, and executing Jobs/Pods.
5. Save migration logs, SQL errors, durations, query IDs, Job statuses, and the migration ledger.
6. Record current schema/data state and relevant metrics before cleanup.
7. Assess production request impact: write errors, latency, lock waits, queue backlogs, and capacity.

Do not place secrets, passwords, or full connection strings in incident logs. For tracing, store connection/user/database identifiers and sanitized details per organizational policy.

If the migration is still running, determine whether the statement can be cancelled safely. Some DDLs may hold locks or rewrite tables; killing the client process does not always halt database-side execution. Check server status before concluding the migration stopped.

## 4. Inspecting the Migration Ledger and Actual Database

Migration frameworks typically maintain a history table such as `schema_migrations`, `flyway_schema_history`, or similar. Names, columns, and semantics vary by tool. This table generally logs version, migration name, checksum, timestamps, and applied status.

Questions to answer:

- Does the migration ID appear in the ledger?
- Did the tool record start state, success, or checksum?
- Did any other migrations run after the failing one?
- Does the current schema contain objects created by the migration?
- How far did data backfill progress?
- Are any indexes/constraints left in `invalid`/`not valid` state?
- Are any statements or transactions still running?
- Was the ledger manually edited or written by another runner?

Illustrative PostgreSQL query to view simple migration history (table/column names illustrative only):

```sql
SELECT version, description, installed_on, success
FROM flyway_schema_history
ORDER BY installed_rank DESC
LIMIT 20;
```

Do not run this example query if your project does not use Flyway or uses a different ledger schema. Check the history table structure for your specific tool first. Some tools do not store a `success` column this way and use different tables or metadata.

### Comparing Ledger Against Schema

Suppose a migration was meant to add `orders.delivery_address`. Query the database catalog directly to verify the column exists with the expected type, nullability, and default. For indexes, check name, columns, predicate, uniqueness, and validity state. For constraints, verify enforcement, not merely a catalog entry.

Do not rely solely on `CREATE TABLE IF NOT EXISTS` or `ADD COLUMN IF NOT EXISTS` to mask drift. An object may exist with the wrong type, wrong owner, missing index, or bad data. Inspect structure before deciding to continue.

## 5. Identifying Transaction Boundaries and DDL Semantics

Rollback capability depends on the database engine, statement type, and how the migration tool wraps transactions.

| DBMS / Operation | Points to note |
| --- | --- |
| Standard PostgreSQL DDL | Many DDL operations can run inside a transaction and roll back with it |
| PostgreSQL `CREATE INDEX CONCURRENTLY` | Cannot run inside a transaction block; failures can leave an invalid index needing inspection/cleanup |
| MySQL DDL | Many DDL statements cause implicit commits; never assume `ROLLBACK` reverses the whole migration |
| SQL Server DDL | Some operations can be transactional, yet verify statement type, engine/version, and tool execution mode |
| Cloud managed databases | May impose service-specific limits, lock behavior, failover, or maintenance semantics |

Never generalize that "because the database supports transactions, migrations are always atomic." A migration file may contain non-transactional statements, tools may run per-statement vs per-migration transactions, or workflows may commit earlier independent steps before a later step fails.

### PostgreSQL Example: Failed Concurrent Index

`CREATE INDEX CONCURRENTLY` reduces write blocking in several scenarios, yet cannot execute inside a transaction block. If it fails, the index may remain in an invalid state.

Inspect index status via catalog, e.g.:

```sql
SELECT
  indexrelid::regclass AS index_name,
  indisvalid,
  indisready
FROM pg_index
WHERE indexrelid = 'orders_customer_id_idx'::regclass;
```

If invalid, determine the root cause and proper remediation workflow before rerunning. Do not rely solely on whether an index name exists. Depending on the case, you may need to drop the invalid index and recreate concurrently; inspect locks, disk space, and load before executing.

### MySQL Example: DDL and Implicit Commits

In MySQL, many DDL commands implicitly commit the current transaction. If one migration contains three DDLs and the third fails, the first two may already persist. Issuing `ROLLBACK` afterward will not necessarily restore the initial schema.

Therefore, for DDLs that commit individually, split migrations into small steps, verify state after each step, and prepare repair/compensating migrations. Consult documentation for your exact MySQL/MariaDB version and storage engine before relying on specific semantics.

## 6. Classifying Root Cause Before Choosing Remediation

Not every failed migration requires rollback. Classify the root cause and degree of applied changes before choosing action.

| Root cause | Example | Typically appropriate action |
| --- | --- | --- |
| Clear syntax/logic error, zero changes | Typo in column name, wrong type | Fix migration per process, rerun after confirming clean state |
| Object exists because prior step succeeded | Column created, next step failed | Inspect object; write continuation or verified idempotent fix |
| Lock timeout/deadlock | DDL waited on locks or backfill collided | Identify blocker, adjust timing/batch/timeouts, retry carefully |
| Out of disk space | Index build or table rewrite exhausted disk | Free/expand capacity per procedure, verify incomplete transactions/objects |
| Interrupted backfill | Job completed several batches then hit OOM | Resume from checkpoint or rerun idempotent segment |
| Checksum mismatch | Already-applied migration file was edited | Halt; verify history and author a new repair migration per tool policy |
| Schema drift | Environment contains unexpected objects | Diff schemas, find drift source, plan convergence |
| Data violates constraint | Constraint failed due to legacy rows | Find and clean invalid data before validating constraint |
| Disconnect with unknown commit | Client timed out while server executed | Inspect sessions/ledger/schema before retrying |

If the root cause is schema drift or a migration edited after applying in one environment, never force other environments into an assumed state. Document differences, define the canonical schema, and build a verifiable convergence plan.

## 7. When Can a Migration Be Rerun?

Rerun only once you know exactly what was applied and that continuing is safe. Three common cases exist.

### Case A — Transaction Rolled Back Completely

If the database confirms transaction rollback, no statements remain active, and no out-of-transaction steps altered state, fix the cause and rerun. Still verify the ledger and schema, as migrations can span multiple transactions or external operations.

### Case B — Checkpointed, Idempotent Migration

Batched backfills can resume if each batch saves a durable checkpoint and repeats cause no drift—for example, updating unmigrated rows with `WHERE migrated_at IS NULL`, or upserting mappings by unique key. Verify whether concurrent writes can alter source data during backfill.

### Case C — Partial DDL Applied

Do not blindly rerun the whole file. Compare every object against the target state. If a column is already accurate, skip creating it while recording verification; if its type is wrong or a constraint is missing, issue a repair migration. Prefer creating a new continuation/repair migration per tool standards instead of rewriting published history.

An idempotent migration is not simply adding `IF NOT EXISTS` everywhere. Idempotency must ensure the final state is right without masking mismatched objects or bad data.

## 8. Designing Backfills Resumable After Interruptions

Large backfills should be designed as checkpointed workflows rather than giant unobservable statements.

A batched workflow typically includes:

1. Defined keys or data ranges per batch.
2. Batch sizes bounded by transaction duration and DB load.
3. Checkpoints saving the last completed batch.
4. Update predicates preventing reruns from duplicating effects.
5. Metrics for rows processed, errors, rate, and lag.
6. Pause/resume controls and concurrency limits.
7. Reconciliation queries validating target data.

Illustrative SQL for ID-based backfill updating only rows lacking target values:

```sql
UPDATE orders
SET delivery_address = shipping_address
WHERE id > :last_id
  AND id <= :batch_end_id
  AND delivery_address IS NULL;
```

Real implementations must store `last_id`/`batch_end_id` in durable checkpoints and handle newly created records during backfill. `IS NULL` avoids overwriting already-populated values, though it does not solve every race condition if `shipping_address` mutates concurrently. Define the source of truth and sync policy.

### Checkpoints Do Not Replace Reconciliation

Checkpoints indicate how far a workflow progressed, not that every prior row converted accurately. Failing rows might be skipped, or transactions might commit before checkpoints save. Design batches to replay safely and reconcile via independent queries.

Example reconciliation metrics:

- Total eligible rows vs rows with target values.
- Missing rows or rows with mismatched source/target values.
- Totals, quantities, and business invariants before/after.
- Batch counts succeeded, failed, retrying, and processing durations.
- Data created after backfill start time.

## 9. Choosing Between Resume, Repair, Compensate, or Restore

After inspecting state, pick an option based on how much changed.

| Option | When appropriate | Preconditions |
| --- | --- | --- |
| **Retry** | No partial changes or operation proven idempotent | Confirm no other runner active and root error fixed |
| **Resume** | Checkpointed backfill safe to continue | Verify checkpoint, committed batches, and concurrent writes |
| **Repair migration** | Partial schema applied, needs alignment to target state | Diff actual schema and write verifiable repair steps |
| **Compensating migration** | Reverse change needed and enough data exists to invert | Have mappings/raw values, check compatibility, and get approval |
| **Roll-forward** | Schema/data moved forward and old code is incompatible | Release fixes compatible with current state |
| **Restore/PITR** | Widespread data corruption with a valid recovery point | Evaluate RPO/RTO, backups, post-point valid transactions, and reconciliation plan |

Do not choose restore merely because a migration failed. Restoring to an earlier point can lose valid transactions occurring afterward. Do not choose reverse migrations if transforms lost information or new writes landed in the new schema. Often, fixing forward and rolling forward is safer than forcing everything back to the old state.

## 10. Decision Table by Failure Type

| Scenario | What to check | Common decision |
| --- | --- | --- |
| `ALTER TABLE ADD COLUMN` succeeded, backfill failed | Correct column type/default? Which batch did backfill reach? | Keep column, fix/resume backfill; do not drop column just to rerun |
| `CREATE INDEX CONCURRENTLY` failed | Does an invalid index exist? | Clean up invalid index per process, then recreate |
| Constraint creation failed | Are there violating rows? Was constraint created `NOT VALID`? | Clean data, then validate or recreate per engine |
| Backfill wrote partially and Pod OOMed | Which batches committed? Does checkpoint exist? | Lower batch/concurrency, resume idempotently, and reconcile |
| Client timed out while migration ran | Is DB still executing? Did transaction commit? | Inspect sessions/ledger/schema before retrying |
| Ledger recorded success, side step failed | Was side step inside the migration? | Rerun side workflow separately; never blindly rerun finished migration |
| Destructive migration failed partway | Are snapshots/raw values/mappings intact? Any subsequent transactions? | Stop related writes, assess restore/PITR or roll-forward |
| Two runners executed concurrently | Lock/lease and history conflicts? | Stop extra runner, verify state, add single-runner controls |

## 11. Migration Locks and Preventing Concurrent Runs

Migrations generally require a single runner per database/schema. If every app replica auto-runs migrations at startup, a multi-Pod rollout can cause multiple processes to check and apply the same migration concurrently.

Controls:

- Run migrations in a dedicated pipeline stage or Kubernetes Job before scaling the app.
- Use migration locks/advisory locks or tool-native leases enforcing a single active runner.
- Log owner, migration ID, start time, and heartbeats for long workflows.
- Set timeouts and lock-release procedures for crashed runners; never clear locks solely because waiting took long.
- Confirm whether a lock is stale or the process is still running before intervening.
- Never allow two separate release pipelines to migrate one schema concurrently.

Locks prevent concurrent runs but do not automatically make failures safe. Combine locking with observable, recoverable migration design.

## 12. Running Migrations via Kubernetes Jobs

In Kubernetes, decouple migrations from individual app replica lifecycles when ordering and privilege control matter. A Job runs the migration once, and the pipeline verifies the outcome before updating Deployments.

Illustrative Job example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: checkout-db-migrate-2026-11
  namespace: checkout
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/checkout-migrator:2026.11
          command: ["./migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-db
                  key: url
```

This only illustrates Job structure; image, command, secrets, service account, network policy, resource requests/limits, and database locks must match your environment. `backoffLimit: 0` avoids blind Kubernetes retries after failures; it does not replace deliberate retry/resume inside the migration tool. `activeDeadlineSeconds` bounds Job runtime, yet Job termination does not prove the database stopped the statement or rolled back all changes.

### When a Job Fails

Inspect Job, Pod, events, logs, and database state before creating a new Job:

```bash
kubectl describe job checkout-db-migrate-2026-11 -n checkout
kubectl get pods -n checkout -l job-name=checkout-db-migrate-2026-11
kubectl logs job/checkout-db-migrate-2026-11 -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
```

These commands inspect the process, yet Kubernetes state is insufficient proof of database commit state. Check the migration ledger and actual schema/data before retrying.

Never delete old Jobs/Pods before saving logs and needed state. Never launch a new Job merely because the old Job shows `Failed`; first determine exactly where it stopped.

## 13. Controlling App Rollouts When Migrations Are Incomplete

Migrations and app deployments need explicit ordering. If new code requires nonexistent columns or enums, deploying the app first triggers errors. If a migration breaks old structures before all old Pods drain, Rolling Update creates a window where old versions fail.

A safe sequence is typically:

1. Test migration on staging and representative data.
2. Run compatible Expand step without deleting old structures.
3. Verify migration success and expected schema state.
4. Deploy apps capable of reading/writing both old and new structures.
5. Backfill and reconcile data.
6. Shift traffic/feature flags per plan.
7. Wait out the rollback window and confirm no old consumers remain.
8. Run Contract migration in a separate release.

If the migration fails at step 2 or 5, hold the application on a schema-compatible version, pause dependent steps, and remediate the migration. Never push a rollout forward simply because the new image built cleanly.

### Relationship with Deployment Strategies

- **Recreate:** prevents two app versions running simultaneously, yet does not make migrations transactional or automatically protect data.
- **Rolling Update:** requires schemas compatible with both old and new Pods while they coexist.
- **Blue-Green:** both Blue and Green may share a database; migrations must remain compatible with both for cutover/rollback.
- **Canary:** candidate can write data to shared schemas; ensure stable can read that data if routing rolls back.

## 14. Observability for Migrations

Migrations need dedicated telemetry, not a single "success/failure" log line. Metrics revealing progress and impact:

| Category | Metrics/logs | Purpose |
| --- | --- | --- |
| Execution | Migration ID, runner ID, start/end, duration, exit reason | Know which migration ran and where it stopped |
| Database load | CPU, memory, disk, IOPS, WAL/transaction log growth | Detect resource impact |
| Locking | Lock waits, blocked sessions, deadlocks, long transactions | Detect migration blocking production |
| Backfill | Rows scanned/updated, batch duration, checkpoint, retry count | Track progress and resumability |
| Schema | Objects created/modified, index validity, constraint validation | Confirm actual schema |
| Data correctness | Missing rows, mismatches, totals, invariants | Confirm accurate data migration |
| Application impact | Error rate, latency, connection pool, queue lag | Detect service impact |
| Migration ledger | Version, checksum, success state, timestamp | Reconcile tool state against database |

Attach migration ID and release ID to logs/traces. Avoid unbounded-cardinality metric labels like raw row IDs or raw tenant IDs. For large datasets, report progress by batch/range and log error details safely.

## 15. Checklist for Handling Failed Migrations

When a migration fails or stops midway, follow this sequence to avoid acting on assumptions:

**A. Contain**

- Pause pipelines and rollouts depending on the migration.
- Prevent new runners from starting on the same database/schema.
- If side effects or bad writes occurred, throttle or halt related write paths per runbook.

**B. Inspect**

- Identify database engine/version, migration tool/version, and migration ID.
- Inspect active runners/sessions/transactions/locks.
- Read ledger and diff against actual schema/data.
- Check for invalid objects, unvalidated constraints, and committed batches.
- Save logs, events, and metrics before cleanup.

**C. Classify**

- Did the transaction roll back completely or did DDL commit partially?
- Is the backfill checkpointed and idempotent?
- Is raw original data preserved?
- Are current and old application versions compatible with the schema?
- Did external consumers or side effects process any data?

**D. Recover**

- Select retry, resume, repair migration, compensation, roll-forward, or restore.
- Author and review remediation steps before applying to production.
- Test on an equivalent staging/copy if feasible.
- Touch the ledger only via official migration tool repair procedures.

**E. Verify**

- Verify target schema, constraints, indexes, and data.
- Run reconciliation queries and business invariant checks.
- Check app health, error rates, latency, locks, and queues.
- Confirm the migration ledger matches actual state.
- Document decisions, residual risks, and accountable owners.

## 16. Actions to Avoid Before Verification

| Rash action | Risk | Safer approach |
| --- | --- | --- |
| Rerunning migration right after timeout | Prior statement may have committed or still be running | Inspect sessions, ledger, schema, and data |
| Deleting migration history row to force rerun | Tool may execute DDL/backfill a second time | Use repair/resume per tool docs after state diff |
| Adding `IF NOT EXISTS` to all DDL | Masks mis-typed or misconfigured objects | Compare objects to target schema before skipping |
| Running down migrations by default | May lose new data or fail to invert transforms | Check raw data, mappings, and compatibility |
| Dropping partial indexes/tables blindly | May delete active production objects | Verify owner, dependencies, and catalog state |
| Deleting Pod/Job to "stop migration" | Database may keep executing or already committed | Check server status and transactions |
| Running new app despite unverified migration | Code accesses nonexistent schema | Keep compatible version and pause rollout |
| Restoring database immediately | Loses valid transactions after backup mark | Restore to isolated env, reconcile, approve recovery point |

Never edit migration history directly in production unless tool documentation explicitly defines a repair procedure and database state is verified. A "clean" ledger that disagrees with actual data makes subsequent deployments far more dangerous.

## 17. Lab: Handling an Interrupted Backfill Migration

**Context:** `orders-service:v1` reads column `shipping_address`. The new release adds `delivery_address` and a Job to backfill historical data. The Job runs partially before its Pod is OOMKilled. Several batches committed, the new column exists, yet the migration ledger has not recorded the backfill as complete. Production remains live and continues creating/updating orders.

### Part A — Gather State

1. Pause the pipeline and confirm no second migration Job is running.
2. Save logs, Job/Pod events, exit reason, migration ID, and last timestamp.
3. Inspect database sessions/transactions and confirm the old runner stopped.
4. Read the migration ledger and see which steps recorded success.
5. Inspect `delivery_address` column, data type, nullability, and related indexes/constraints.
6. Count backfilled rows, missing rows, and source/target mismatches.

### Part B — Analyze Root Cause and Resumability

1. Determine whether OOM resulted from oversized batches, memory leaks, or low resource limits.
2. Identify the last committed checkpoint and whether batches can rerun safely.
3. Check whether production requests can update `shipping_address` during backfill.
4. Identify the canonical source of truth and how post-checkpoint mutations sync.
5. Choose resume or a repair migration; do not drop the created column merely to reset the tool.

### Part C — Controlled Resume

1. Lower batch size and concurrency; set appropriate resource requests/limits.
2. Use predicates/checkpoints to process only missing or un-migrated rows.
3. Resume over a small ID range and verify output.
4. Monitor batch duration, locks, disk, memory, and application latency.
5. Scale batch size per real capacity; halt if production metrics breach thresholds.

### Part D — Reconcile and Complete

1. Verify every eligible row has a valid `delivery_address`.
2. Compare source/target values using agreed normalization rules.
3. Check data created/updated during backfill.
4. Mark the migration complete per tool procedures only once conditions pass.
5. Run application smoke tests, monitor metrics, and record final state.
6. Do not drop `shipping_address` until all consumers migrate and the rollback window closes.

### Result Recording Sheet

| Item | Evidence to retain |
| --- | --- |
| Migration identity | Migration ID, tool/version, runner ID, and release |
| Failure point | Job/Pod exit reason, last batch, logs, and timestamp |
| Database state | Ledger, transactions, locks, and actual schema |
| Backfill state | Total rows, processed, missing, mismatches, and checkpoint |
| Recovery choice | Retry, resume, or repair; rationale and safety criteria |
| Resource tuning | Batch size, concurrency, CPU/RAM, timeouts, and lock waits |
| Verification | Data reconciliation, schema, application health, and SLOs |
| Final state | Ledger, migration status, and remaining risks |

## 18. Lab Completion Criteria

Learners complete the lab when they can:

1. Distinguish migrations not started, running, fully rolled back, partially applied DDL, and interrupted backfill.
2. Explain why a migration ledger can diverge from actual database state.
3. Inspect transactions, DDL semantics, locks, schemas, indexes, constraints, and data before retrying.
4. Distinguish retry, resume, repair migration, compensating migration, roll-forward, and restore.
5. Design checkpointed, idempotent batched backfills with reconciliation queries.
6. Prevent multiple migration runners from executing concurrently.
7. Handle failed Kubernetes Jobs without assuming deleting Pods undoes database changes.
8. Coordinate application rollouts with migration state and schema compatibility.
9. Complete the migration, verify data, and document residual risks with evidence.

Failed migrations must be handled based on real database state. Before retrying or rolling back, know which statements committed, which data moved, which runners remain active, and which app versions can read the current schema. With clear checkpoints, repair migrations, and reconciliation, teams can proceed safely instead of turning a transient error into a larger data incident.
