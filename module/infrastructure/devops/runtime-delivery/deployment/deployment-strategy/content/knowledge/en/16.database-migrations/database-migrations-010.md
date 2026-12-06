# Distinguishing Code Rollback, Down Migration, and Backup Restore

## 1. Why Must These Three Recovery Approaches Be Distinguished?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; they also practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud. When a release includes database changes, reverting the application to an older version does not automatically revert data to its prior state.

Three actions are commonly lumped together as "rollback," yet each has distinct goals and consequences:

1. **Code rollback (application rollback):** redeploying a previous application artifact.
2. **Down migration (reverse migration):** running a database change designed to undo a prior migration.
3. **Backup restore:** recovering the database from a snapshot, backup, or retained point in time.

They do not substitute for one another. An old binary may run fine against a new schema; a down migration may destroy new data; a restore may revert the database before the release and lose valid transactions created afterward.

For example: release V2 adds column `preferred_currency`, and the application starts writing to the new column. Later, a billing bug is found. You can roll back the binary to V1 if V1 still works with the expanded schema. Running a down migration dropping the column may lose written currency data. Restoring a pre-release backup may wipe out valid orders and payments created after the backup. Each option requires its own assessment.

After this lesson, learners will be able to:

1. Explain the differences between application rollback, down migration, and backup restore.
2. Identify conditions allowing an old binary to run on a new schema.
3. Evaluate whether a down migration reverses safely or causes data loss.
4. Choose among rollback, roll forward, and restore based on incident type.
5. Design compatible migrations using expand–migrate–contract.
6. Understand RPO, RTO, and the impact of restoring on post-recovery-point data.
7. Verify backup consistency, completeness, and recoverability.
8. Build controlled recovery runbooks for applications and databases on Kubernetes or cloud.

## 2. Three Concepts, Three Blast Radii

### 2.1. Code Rollback

Code rollback reverts the application to a previously released artifact, typically by redeploying a stored image digest or package. It alters running code, application config, or traffic routing.

Application rollback can be suitable when:

- The new release introduces a logic or performance bug.
- The fault lies in code and the old version remains compatible with the current database.
- The schema only expanded in ways old code ignores.
- Data written by the new version can still be read and processed properly by the old version.
- Dependencies and message contracts remain compatible.

Binary rollback does NOT automatically undo:

- Migrated columns, tables, indexes, constraints, or data.
- Events/messages already emitted to brokers.
- Side effects already executed in external systems.
- Caches or sessions written in new formats.
- Deleted or irreversibly transformed data.

### 2.2. Down Migration

A down migration is a database script or operation aimed at reversing a prior migration. For example:

- Adding a column → down migration drops the column.
- Creating an index → down migration drops the index.
- Adding a table → down migration drops the table.
- Moving data from an old column to a new column → down migration copies data back if complete info remains.

Down migrations are only safe when they can restore required structures and data. Many migrations have no exact inverse. Once multiple fields are merged into one, source data is deleted, or lossy normalization occurs, the original state cannot be reconstructed with a single SQL command.

### 2.3. Backup Restore

Backup restore recovers a database from a backup or a backup plus transaction logs to a chosen point in time. It replaces or recreates database state as of the chosen recovery point.

Restore is appropriate when:

- The database suffers data loss or corruption.
- A broad accidental deletion or bad update occurred.
- A migration corrupted data and cannot be fixed safely via roll forward.
- A database or environment must recover from a severe outage.

Restores typically have a wide blast radius. Restoring over the live database can wipe out valid writes occurring after the backup timestamp. In many systems, it is safer to restore to a new database/instance, verify it, and then switch traffic or connection strings.

### 2.4. Comparison Table

| Criterion | Code rollback | Down migration | Backup restore |
|---|---|---|---|
| Primary change | Running artifact/code | Schema and/or data | Entire DB state as of recovery point |
| Automatically reverts data? | No | Possibly, depending on script and reversibility | Restores old state; post-point data may be lost |
| Speed | Usually fast if artifact is available | Depends on migration, locks, and data size | Depends on data size, infra, and logs to replay |
| Downtime | Can be low with rolling/blue-green | May require locks or processing time | Can be long for restore and cutover |
| Main risk | Old binary incompatible with new schema/data | Data loss, locks, incomplete reversal | Loss of post-point transactions, cross-system drift |
| Use when | Bug is in code and schema stays compatible | Need to reverse a reversible DB change | DB corrupted/lost needing recovery to a trusted point |
| Required evidence | Old artifact, compatibility tests, health | Tested down script and reversible data | Valid backup, restore test, RPO/RTO, and cutover plan |

An incident may require multiple coordinated actions, yet order and scope must be clear. For instance, restoring a database and then running an old binary can make sense in certain scenarios, but only if the binary and schema at the restore point are compatible.

## 3. Why Is Code Rollback Often Not Enough?

### 3.1. The Schema Has Moved Forward

Suppose schema V1 has `orders` with column `amount`. Migration V2 adds `currency` and `amount_minor`. App V2 writes both columns. If binary V1 only reads `amount`, you can roll back code to V1 without a down migration, provided:

- Column `amount` still exists and stays accurately updated.
- New constraints do not reject V1 operations.
- Triggers or defaults do not alter semantics.
- V2 did not drop or stop syncing data V1 relies on.
- New indexes/locks/permissions do not break old queries.

If V2 stopped writing `amount` and wrote only `amount_minor`, binary V1 may read stale or null values. Rolling back the binary brings back old code without recreating the data old code needs.

### 3.2. New Data May Not Fit the Old Model

Suppose V2 adds new order statuses. V1 only understands `CREATED`, `PAID`, and `CANCELLED`. If V2 writes status `DISPUTED`, binary V1 may error or misinterpret it.

Similarly, V2 may store new data types with nowhere to live in the old schema. A down migration might have to discard those values, losing business information.

Before rolling back a binary, inspect data created by the candidate, not just schema structure.

### 3.3. Side Effects Outside the Database

A new version may:

- Send emails or SMS.
- Publish events to a broker.
- Issue requests to a payment provider.
- Write files to object storage.
- Trigger external jobs or workflows.

Rolling back a binary does not recall completed side effects. If V2 emitted bad events before rollback, consumers can still process them afterward. Compensation, deduplication, or forward fixes are required depending on business rules.

### 3.4. Old and New Binaries Coexist

In Rolling Update, Blue-Green, or Canary, multiple versions run together. A V1 Pod may read data written by a V2 Pod. Compatibility must therefore cover the mixed-version phase, not just steady state post-deploy.

A practical rule is expanding schema first, deploying compatible code, migrating data gradually, and dropping old structures only after the rollback window ends.

## 4. Expand–Migrate–Contract Reduces the Need for Down Migrations

Expand–migrate–contract is a multi-phase schema evolution strategy letting old and new versions operate concurrently during transition.

### 4.1. Expand: Widen the Schema

Add new structures without breaking old code:

- Add nullable columns or columns with safe defaults.
- Create new tables.
- Add indexes with minimal workload impact.
- Keep old columns and constraints intact during transition.

Do not enforce mandatory constraints before historical data is backfilled. Do not rename or drop columns still used by old code.

### 4.2. Migrate: Transition Code and Data

Deploy code able to read/write both old and new forms. Backfill data in batches with checkpoints, rate limits, and resumability.

Example migrating from `amount` to `amount_minor`:

1. Add nullable `amount_minor`.
2. Deploy code reading `amount_minor` if present, otherwise `amount`.
3. During transition, write both fields concurrently or sync from one canonical source.
4. Backfill old records in batches.
5. Reconcile record counts and value totals.
6. Switch code to read the new field as primary.
7. Monitor to confirm no queries depend on the old field.

Dual-writing can diverge if one column write succeeds and the other fails. Use transactions, outboxes, syncing, or reconciliation; never treat dual-write as safe by default.

### 4.3. Contract: Remove Old Structures

Only once all apps, workers, reports, and jobs have transitioned:

- Stop writing the old field.
- Confirm no consumers read the old field.
- Wait out the rollback window and required retention period.
- Drop old columns/tables in a separate migration.

Contract is usually the hardest step to reverse. Separate it from the main transition release to leave time for verification.

~~~mermaid
flowchart TD
    A["Schema V1: only amount"] --> B["Expand: add amount_minor"]
    B --> C["Deploy V1/V2-compatible code"]
    C --> D["Backfill and reconcile data"]
    D --> E["Switch reads/writes to amount_minor"]
    E --> F["Monitor until rollback window ends"]
    F --> G["Contract: drop old amount"]
~~~

### 4.4. Benefits and Limitations

This strategy generally enables code rollback without running down migrations. However, it requires maintaining dual schemas, compatible code, and solid telemetry. If new data cannot fit into the old schema, rollback may still require forward fixes or data conversion.

## 5. When Should Code Be Rolled Back?

Code rollback is the first option when the fault lies in the application and the database remains valid and compatible with the previous artifact.

Before executing, confirm:

- The old artifact is available and pinned by an immutable digest.
- The current schema still supports the old binary.
- Data written by the new version will not cause the old binary to misread.
- Migrations created no constraints or triggers breaking old code.
- Consumers/producers and message schemas remain compatible.
- Already-occurred side effects are identified and handled.
- The old version has sufficient capacity and working dependencies.

### 5.1. Application Rollback Workflow

1. Pause rollout progression and stop sending new traffic to the candidate.
2. Identify release ID, image digest, and fault start time.
3. Check current schema version and executed migrations.
4. Confirm the old binary is compatible with current schema/data.
5. Shift traffic back to the stable version or redeploy the old artifact.
6. Drain active requests/connections on the faulty version.
7. Check health, error rates, latency, and business flows.
8. Monitor queues, background workers, events, and side effects.
9. Preserve logs, traces, and incident context before cleaning up candidate.
10. Document decision and root cause.

Kubernetes example pinning an old image digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:PREVIOUS_APPROVED_DIGEST
~~~

This is a minimal example. When rolling back, use tested manifests or release artifacts, never mutable tags like `latest`. With GitOps, revert desired state to the previous release per system process and verify controller convergence.

### 5.2. Code Rollback Does Not Mean the Migration Never Ran

The migration may have succeeded before new Pods even started. When the binary rolls back, the migration ledger still marks the migration applied. Never rerun migrations or hand-edit the ledger to "rewind" without a plan.

Keep migration state auditable: version, checksum, timestamps, execution ID, and result. If a migration needs fixing, create a new migration or forward fix per process; never modify already-applied production migration files.

## 6. When Should a Down Migration Be Run?

Down migrations are only appropriate when database changes are reversible, tested on equivalent data, and drop no information that must be kept.

Relatively easy to reverse:

- Creating an index → dropping the index.
- Adding a new empty table without critical data → dropping the table.
- Adding a nullable column not yet populated → dropping the column.
- Adding a view that can be dropped and recreated.

Hard or impossible to reverse accurately:

- Dropping a column containing data.
- Merging multiple columns into one normalized value.
- Rounding monetary amounts or reducing precision.
- Conditionally deleting records.
- Changing semantics such that original values cannot be inferred.
- Triggering external side effects outside the database.
- Backfilling from a source no longer retained.

### 6.1. Down Migrations Can Lose Data

Suppose a migration adds `discount_reason` and the new app starts recording discount reasons. A down migration drops that column. The schema reverts to V1, yet every discount reason recorded after migration is lost.

Before running a down migration, answer:

- Was new data written to the new field/table?
- Can that data be copied elsewhere before deletion?
- Do consumers or reports already rely on the data?
- Must the data be retained for audit/compliance?
- Can the down migration run inside a transaction?
- Could it trigger table locks or timeouts?
- If the down migration fails partway, how do we recover?

### 6.2. Down Migrations Are Not Always Perfect Inverses

A transformation function can be lossy. For example, converting a timezone-aware timestamp to a timezone-naive timestamp and then trying to restore the original offset: once offset info is discarded, it cannot be accurately rebuilt.

Likewise, packing multiple columns into a JSON object can lose types or constraints; unpacking back may fail to reproduce all original values cleanly.

Do not label a script "reversible" simply because a down file exists. Define the exact data conditions under which reversal holds true.

### 6.3. Down Migration Workflow

1. Stop or pause writers that could create additional new data.
2. Identify migration version, checksum, and dependencies.
3. Assess affected data volume and potential data loss.
4. Take an appropriate backup or snapshot beforehand if risk warrants it.
5. Test the down migration on a near-production data copy.
6. Measure locks, runtime, WAL/logs, and load impact.
7. Confirm the running app is compatible with the post-down schema.
8. Execute within an approved window with active monitoring.
9. Verify schema, row counts, constraints, and business logic afterward.
10. Update the migration ledger and results.

If a down migration is unsafe, choose roll forward or controlled recovery instead of forcing reversal.

## 7. When Is Backup Restore Necessary?

Backup restore is a data recovery method when current state is no longer trustworthy. It can recover an entire database or portions depending on technology, yet is rarely the first move when a release merely has a code bug.

### 7.1. Backup Types

| Type | Description | Considerations |
|---|---|---|
| Logical backup | Exports schema and data as dumps/SQL or logical formats | Flexible, yet large restores can be slow |
| Physical backup | Backs up data files or physical DB structures | Better for large restores; engine/version dependent |
| Snapshot | Volume/storage or managed DB snapshot | Must understand consistency and snapshot mechanics |
| Incremental/differential | Stores only changes since a baseline point | Restore requires an unbroken backup chain |
| Point-in-time recovery (PITR) | Restores base backup then replays transaction logs to target time | Requires continuous logs and accurate target timestamp |

Exact names and capabilities depend on database engine and cloud provider. Never assume arbitrary volume snapshots are automatically consistent DB backups; use quiesce/checkpoint mechanisms or database-aware tools when needed.

### 7.2. RPO and RTO

Two metrics define recovery targets:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, usually expressed in time. E.g., a 5-minute RPO means recovery targets losing no more than 5 minutes of data per system definition.
- **RTO (Recovery Time Objective):** maximum target time to restore service operation.

Low RPO typically requires continuous backups/log archiving or suitable replication. Low RTO requires fast restores, automation, spare capacity, and rehearsed procedures. Merely having backups does not mean RPO/RTO are met.

### 7.3. Point-in-Time Recovery

PITR combines a base backup with transaction logs (WAL, binlogs, or equivalent) to rebuild a database to a chosen timestamp. This helps when recovering to the moment right before an accidental deletion or corrupting migration.

Specify precisely:

- Timestamp and timezone.
- When the incident actually began.
- Log replication/archiving lag.
- Which transactions committed before/after the mark.
- Whether other services hold linked state needing coordinated recovery.

Picking too early a time loses more valid transactions. Picking too late retains corrupted data in the recovered database.

### 7.4. Restores Can Lose Data Created After Backup

Suppose a backup completes at 10:00. From 10:00 to 10:30, the system processes 2,000 valid orders. An accidental deletion at 10:31 corrupts data. Restoring to the 10:00 backup wipes out those 2,000 orders unless logs can be replayed or data reconstructed from elsewhere.

PITR reduces loss by recovering to 10:30:59, right before the bad operation, yet you must still verify transactions and side effects after that timestamp.

Never restore production solely because a migration failed without assessing valid transactions created after the backup.

## 8. Safe and Consistent Database Restoration

### 8.1. Restore to a New Environment First

Whenever possible, restore to a separate instance/database:

1. Select backup and target time.
2. Restore to an isolated instance.
3. Verify database engine/version, extensions, roles, and permissions.
4. Run integrity checks and reconcile data.
5. Inspect schema migration ledger.
6. Run smoke tests and business queries.
7. Evaluate transactions occurring after the target time.
8. Plan cutover while keeping the current database for investigation.
9. Shift the application to the new endpoint per plan.
10. Monitor and clean up the old instance only after confirmation.

Restoring to a fresh environment prevents destroying current state and lets you diff data before flipping traffic.

### 8.2. Consistency Between Database and External Systems

A database may record an order while a payment provider already captured funds; restoring the database prior to the transaction leaves local state out of sync with the payment system. Similarly, events already published to a broker persist even if the database rewinds before event emission.

Reconcile:

- Primary database and read replicas.
- Event brokers, queues, and consumer offsets.
- Object storage/file uploads.
- Payment, email, notification, or external services.
- Caches, search indexes, and read models.
- Workflow/job schedulers.
- Audit logs and reconciliation systems.

Never assume a database restore automatically heals an entire distributed system. Event replay, read-model rebuilds, reconciliation, or compensation may be needed.

### 8.3. Test Backups Before You Need Them

A backup is only valuable if it restores cleanly. Periodically:

- Verify backup jobs succeed and files/manifests exist.
- Check checksums or integrity.
- Confirm encryption keys and access permissions remain valid.
- Perform restore tests into an isolated environment.
- Measure restore time against RTO.
- Verify recovered data against expectations.
- Confirm PITR log chains have no gaps.
- Document evidence and owners.

Never rely on an untested backup in a critical recovery plan.

## 9. Recovery Action Selection Matrix

| Scenario | Preferred action to evaluate | Conditions |
|---|---|---|
| New code returns errors, schema compatible | Code rollback | Old binary reads/writes current schema and data |
| New queries slow or logic buggy, data uncorrupted | Code rollback or forward fix | Code path isolated; no schema reversal needed |
| Migration added nullable column, zero data yet | Down migration or keep schema and roll back code | No dependencies and lock impact checked |
| Migration already wrote new data to new column | Usually code rollback keeping schema, or forward fix | Old binary still compatible; do not delete new data |
| Migration deleted/corrupted data | Evaluate PITR/restore or selective data recovery | Valid backups/logs and post-mark transaction plan exist |
| Database corrupted or widespread data loss | Restore/PITR | Target time chosen and external systems assessed |
| New schema incompatible with old binary | Roll forward or adapter | Binary cannot safely roll back |
| Down migration risks information loss | Avoid down; forward fix or controlled restore | Plan preserves data |
| External side effects already occurred | Compensation/reconciliation | Binary rollback cannot recall side effects |

This matrix is a guide, not a replacement for incident command. During real incidents, prioritize halting ongoing damage, preserving evidence, and scoping impact before destructive actions.

## 10. Forward Fix: Fixing Forward on Current State

Forward fix deploys new code or a new migration to resolve the issue while retaining current data and schema. It is often safer than down migrations once prior changes created valid data or cannot be inverted.

Examples:

- Migration added a column cleanly, yet code wrote wrong values; patch code and re-backfill.
- New index makes the query planner pick a slow plan; tune index or query.
- Candidate wrote data in the new schema; deploy compatible consumers rather than reverting to an uncomprehending binary.
- Backfill migration halted midway; resume from checkpoint after verifying idempotency.

Forward fixes require:

- A new migration with its own version.
- Checkpoints and resumability.
- Before/after data checks.
- Leaving applied migration history intact.
- Stop criteria if discrepancies appear.
- Testing on an equivalent data copy.

Forward fixes are not always faster than rollbacks, yet often avoid blind data reversals.

## 11. Managing Migrations in Pipelines and Kubernetes

### 11.1. Do Not Run Migrations Concurrently from Every Pod

If every replica runs migrations at startup, multiple Pods can try applying the same migration simultaneously. This can trigger races, lock contention, or duplicate execution.

A common pattern runs migrations as a separate step in the release pipeline or via a Kubernetes Job:

1. Build and test artifacts.
2. Verify migration plan and compatibility.
3. Take backup/snapshot if policy requires.
4. Run one migration Job with required privileges.
5. Verify migration ledger and schema.
6. Deploy the application.
7. Run health checks and monitor.

The Job needs concurrency controls, timeouts, suitable retry policies, and logging. Migrations should be idempotent or backed by a reliable ledger to avoid double application.

### 11.2. Kubernetes Job Example

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-2026-11-30-02
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
          command:
            - /app/migrate
            - up
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: url
~~~

Example illustrating a single-execution migration Job. In production, enforce Secret permissions, RBAC, network policies, logging, auditing, and concurrency controls. Never embed database passwords directly in manifests or command lines.

### 11.3. Migration Ledger

A migration ledger typically stores:

- Migration ID/version.
- Migration content checksum.
- Start and end timestamps.
- Success/failure status.
- Execution ID or release ID.
- Actor or pipeline running it.
- Duration and error details.

Once a migration has run, never edit the old file and rerun under the same version. Treat checksum mismatches as change-control issues, not reasons to delete ledger rows to force the pipeline forward.

### 11.4. Transactional vs Non-Transactional DDL

Some databases allow multiple DDLs inside transactions; certain operations or engines do not fully support this. Some migrations require locks or must run outside transactions, such as online/concurrent index creation per engine syntax.

Before releasing, determine:

- Is the DDL transactional?
- If it fails midway, what state remains?
- Will it lock tables and impact production requests?
- Can it run online or in batches?
- What timeouts and retries are needed?
- How do we verify objects created cleanly?

Never assume transaction rollback reverses every DDL across all database engines.

## 12. Lab: Choosing the Right Post-Migration Recovery

### Objectives

Simulate a schema-changing release for the `orders` service. Learners handle three scenarios: a code bug with compatible schema, a migration with new data, and corrupted data requiring recovery. The goal is choosing the right action and proving no unexpected data loss occurs.

### Preparation

- Test database with schema V1 and sample data.
- Application artifacts V1 and V2 pinned by digest.
- Migration V2 adding a new column.
- Migration ledger.
- Backup/snapshot restorable to a new instance.
- Synthetic transaction dataset generated post-backup.
- Dashboards or logs monitoring requests, migrations, and database.
- Separate runbooks for code rollback, down migration, and restore.

### Scenario A — Code Bug, Schema Still Compatible

1. Create a pre-release backup.
2. Run Expand migration adding a nullable column.
3. Deploy V2 writing both old and new columns.
4. Generate sample records.
5. Simulate a V2 code bug while data stays valid.
6. Confirm binary V1 reads the current schema and records.
7. Roll back binary to V1, keeping the new schema.
8. Verify requests and data function properly.

Question: Why is running a down migration unnecessary in this scenario?

### Scenario B — Down Migration Risks Data Loss

1. Continue writing data into the new column.
2. Evaluate a down migration that drops the new column.
3. Calculate record counts and data values that would be lost.
4. Test the down migration on a database copy.
5. Compare before/after data and record unrecoverable items.
6. Choose to keep the schema and forward-fix if down migration loses info.
7. Document the decision with evidence.

Question: Does a down migration return the database to its original business state?

### Scenario C — Backup/PITR Restore Required

1. Create a known backup or recovery point.
2. Generate synthetic transactions after the backup timestamp.
3. Simulate an accidental mass deletion or corruption.
4. Pick a target time right before the faulty action.
5. Restore to a new instance.
6. Diff records before and after the target time.
7. Identify valid post-target-time transactions needing replay/reconciliation.
8. Check related consumers, queues, object storage, and side effects.
9. Run smoke tests on the recovered instance.
10. Perform a simulated cutover and measure RTO.

Question: Which transactions occurring after 10:00 could a restore from a 10:00 backup lose? How does PITR reduce data loss?

### Result Recording Table

| Scenario | Chosen action | Current schema | New data | Main risk | Verification evidence |
|---|---|---|---|---|---|
| A: code bug |  |  |  |  |  |
| B: down migration |  |  |  |  |  |
| C: corrupted data |  |  |  |  |  |

### Completion Criteria

- Accurately distinguish the three actions and their blast radii.
- Prove whether the old binary is compatible with new schema/data.
- Assess whether down migrations cause data loss.
- Restore backups into an isolated environment and validate data.
- Identify post-recovery-point transactions needing replay/reconciliation.
- Measure RPO/RTO in the lab and document results.
- Maintain separate runbooks for code rollback, down migration, and restore.

## 13. Pre-Release Checklist for Releases with Migrations

- [ ] Migration has clear version, checksum, owner, and goal.
- [ ] Changes classified as additive or destructive.
- [ ] Old and new binaries compatible during mixed-version phase.
- [ ] Expand–migrate–contract split across appropriate releases.
- [ ] Backfill has batching, checkpoints, throttling, and resumability.
- [ ] Dual-writes have appropriate transactions/reconciliation.
- [ ] Migration locks and runtime tested on equivalent data.
- [ ] Transactional/non-transactional DDL behavior determined.
- [ ] Migration Job has concurrency controls and audit logs.
- [ ] Binary rollback plan separated from down migration.
- [ ] Down migration tested and potential data loss quantified.
- [ ] Backups/PITR meet required RPO/RTO.
- [ ] Backups restore-tested recently.
- [ ] Plan exists for post-target-time transactions if restoring.
- [ ] Queues, events, caches, object storage, and side effects evaluated.
- [ ] Owners, runbooks, and stop criteria defined for each recovery path.
- [ ] Never edit applied migrations or delete ledger entries to force reruns.

## 14. Self-Assessment

Learners complete this lesson when they can examine a post-migration incident and pinpoint exactly what needs recovery: code, schema, or data. Learners must explain why binary rollback can preserve a new schema, why down migrations can lose data, and why backup restores can lose valid transactions created after the recovery point.

**Pitfalls to avoid:** calling every recovery action "rollback"; deploying an old binary without checking new data; running down migrations just to make the schema look like the old version; restoring production without evaluating post-backup transactions; treating successful backup creation as proof of restorability; and editing applied migrations instead of creating new ones.

The end result is a grounded recovery decision detailing blast radius, compatibility conditions, data loss risk, RPO/RTO, and post-action verification. Teams can select code rollback, down migration, forward fix, or backup restore matching the true state of the application and database.
