# Data Changes

## Decoupling Application Deployment from Schema and Data Changes

An application deployment often comes with database changes: adding columns, creating indexes, changing data types, migrating tables, or updating how data is read and written. If everything is bundled into a single operation, the team may run into situations where the new application is already running while the migration has not finished, or rolling back the application leaves the old version unable to read the new schema. The risk increases when multiple replicas run concurrently, when a rollout takes a long time, or when a portion of requests is still handled by the old version.

Decoupling application deployment from schema and data changes means managing them as steps with separate lifecycles, conditions, and evidence. The schema is prepared in a compatible manner; the new application is deployed once data conditions are ready; data is migrated in phases; and old structures are only removed after no versions or consumers depend on them anymore.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this approach enables rollouts to pause, resume, or revert to a previous application version without putting the database into an incompatible state. It also makes clear that rolling back application code does not automatically revert data that has already been written.

### 1. Why Shouldn't Application Deployment and Database Migration Be Bundled Together?

Applications and databases have different change characteristics:

- Application artifacts can usually be replaced or run side by side by version.
- Databases hold long-lived state shared by multiple instances and multiple services.
- Migrations can lock tables, rewrite large amounts of data, take a long time to build indexes, or change how data is interpreted.
- A schema change may be irreversible once the new application has already written data in the new format.
- Old and new versions may run simultaneously during rolling, blue-green, or canary rollouts.

For example, `orders-api 3.2` wants to change the `shipping_address` column from a free-form string to a JSON structure. If the migration changes the type and drops the old column right before deployment, still-running `3.1` replicas may fail on queries. If the new application is deployed first while the schema does not yet have the required structure, version `3.2` will also fail to start or handle requests.

Separating the steps allows the team to prepare the schema first, deploy code compatible with both old and new states, migrate data in a controlled manner, and only then remove the old structure. As a result, for most of the rollout cycle, both old and new application versions can operate against the same database.

### 2. Distinguishing Schema Migration, Data Migration, and Application Deployment

These three types of changes are often related, but they are not the same:

| Activity | Primary Change | Examples | Risks to Manage |
|---|---|---|---|
| Schema migration | Database structure and constraints | Adding columns, tables, indexes, constraints, or views | Locks, execution duration, compatibility with running versions |
| Data migration | Values and representation of existing data | Backfilling new columns, normalizing addresses, moving data between tables | Integrity, data loss, database load, and re-runnability |
| Application deployment | Application process code and configuration | Deploying a new binary/container image | Startup, API behavior, dependencies, and schema compatibility |

A feature change may require all three activities. However, separate ordering and conditions should be defined for each activity instead of treating them as an indivisible bundle.

Schema migrations can often be run by a separate job or pipeline with scoped database privileges. Data migrations may take hours or days and require checkpoints. Application deployments may occur multiple times while a data migration continues. This separation helps the team observe progress and handle failures at the right layer.

### 3. Compatibility Across Multiple Application Versions

During a rollout, old and new versions often coexist. A rollout-safe schema must be evaluated against all versions that might access the database during that window.

Two key concepts:

- **Backward compatibility:** the new schema or data still allows the old application version to keep operating.
- **Forward compatibility:** the new application version can operate with the old schema or data within designed limits.

For a rolling deployment, both directions are needed during the transition phase: the old version must tolerate the expanded schema; the new version must handle data that has not yet been fully converted. Depending on the type of change, compatibility can be achieved by adding nullable columns, using defaults, fallback reads, or dual-writing temporarily.

Not every change can be both backward- and forward-compatible. Renaming or dropping columns, making incompatible type changes, changing value semantics, or tightening constraints can cause one of the versions to fail. Such changes must be broken into small steps, keeping the old structure during the transition phase.

### 4. The Expand-and-Contract Pattern

**Expand-and-contract** is a way to split a breaking change into expansion steps first and contraction steps later. The idea is to add the new structure while keeping the old structure, transition the application and data to the new structure, and drop the old structure only once all consumers have switched over.

A typical cycle:

1. **Expand:** add new columns, tables, indexes, or APIs without removing the old structure.
2. **Deploy compatible code:** deploy a version that can read/write compatibly with both structures.
3. **Migrate/backfill:** convert existing data into the new structure, with checkpointing and verification.
4. **Switch reads:** gradually switch reads to the new structure after data is ready.
5. **Stop old writes:** stop writing to the old structure after confirming no consumers still need it.
6. **Contract:** drop the old columns, tables, indexes, or legacy code in a separate change.

Diagram:

~~~mermaid
flowchart TD
    A["Old schema and old application"] --> B["Expand: add new structure"]
    B --> C["Deploy compatible code"]
    C --> D["Backfill and sync data"]
    D --> E["Read from new structure"]
    E --> F["Stop writing and using old structure"]
    F --> G["Verify no old consumers remain"]
    G --> H["Contract: drop old structure"]
    H --> I["Application and schema only have new model"]
~~~

The steps can span across multiple releases. Expand, backfill, switch, and contract do not need to happen in the same deployment window. Keeping the old structure during the transition period provides the opportunity to halt the rollout or restore the previous application version when issues are detected.

### 5. Example: Safely Renaming a Column

Suppose a database has a `customer_name` column, and the team wants to transition to `display_name`. Renaming directly with a single `ALTER TABLE ... RENAME COLUMN` statement can break the old application version.

A phased rollout approach:

**Phase 1 — Expand:** add the new column while keeping the old column:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name TEXT;
~~~

**Phase 2 — Compatible deployment:** the new application version can read `display_name` if it has a value, and fall back to `customer_name` otherwise. During the transition phase, the new application writes the appropriate value to both columns or uses a controlled synchronization mechanism. Note that old replicas still write only to `customer_name`; dual-write in the new version does not automatically synchronize changes made by the old version.

To handle writes from the old version, triggers/CDC can be used during the transition phase, or the team can wait until all old writers have stopped and then run a final catch-up backfill and reconciliation pass. Do not switch reads to `display_name` while old writers can still update `customer_name` without syncing to the new column.

**Phase 3 — Backfill:** copy old data to the new column in batches:

~~~sql
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
~~~

The statement above only illustrates an initial copy pass for rows that do not yet have a new value. The `display_name IS NULL` condition does not synchronize an update to `customer_name` if that row already has a `display_name`; therefore, it does not replace CDC, triggers, or reconciliation while old writers remain active. For large tables, do not run a full-table update during peak hours without evaluating locks, WAL/transaction logs, replication lag, I/O, and execution time. Batch by key or range, with checkpointing and rate limiting.

**Phase 4 — Switch reads:** after verifying that the new data is complete, the application switches to reading `display_name`. Keep `customer_name` so old versions or unmigrated consumers continue working.

**Phase 5 — Stop old writes:** once no versions or jobs need the old column, stop writing to `customer_name`. Monitor for a sufficiently long period to catch overlooked consumers.

**Phase 6 — Contract:** in a separate migration, drop the old column after the rollback window has ended and data recovery has been evaluated:

~~~sql
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

The contract command is a breaking change and requires careful review. If an application, report, or job still reads the old column, dropping it will cause failures even if the main API is operating smoothly.

### 6. Separating Migrations from Replica Startup

A common design mistake is having every application instance run migrations on startup. In a rolling deployment, multiple replicas can start almost simultaneously and attempt to modify the schema at the same time.

This can cause:

- Multiple processes running the same migration.
- Lock contention or deadlocks.
- Slow replica startup causing startup probes to fail.
- Some replicas running new code while the migration has not finished.
- Difficulty determining which migration committed when a rollout fails.
- Application database privileges being broader than necessary.

A safer pattern is running migrations through a controlled job/pipeline:

1. Identify the migrations required for the release.
2. Check the current schema state and migration history.
3. Acquire a lock or use a mechanism ensuring only one migration runner executes at a time.
4. Run the migration using a separate principal with appropriately scoped privileges.
5. Verify the schema after migration.
6. Only after conditions are met, allow the rollout of applications depending on the new schema.

The application runtime usually only needs read/write permissions for business data. Permissions to create tables, drop columns, or alter schemas should be restricted to the migration identity. If the platform does not have a separate job mechanism, a leader/lock mechanism is required and migrations must be idempotent to prevent concurrent execution by multiple instances.

### 7. Migration History, Versioning, and Idempotency

Migration systems typically record a history of applied changes, including version or identifier, timestamp, status, and sometimes a checksum. This history tells the pipeline which migrations have run and prevents accidental re-application.

A migration should have:

- A unique identifier/version and clear ordering.
- A description of the purpose and scope of the change.
- Preconditions before execution.
- Operations to execute and completion criteria.
- Postconditions to verify after execution.
- Assessment of locks, duration, load, and rollback capability.
- An owner and a link to the release or change record.

**Idempotency** is the ability to re-run an operation without producing erroneous side effects when it has already been applied. Not all DDL statements are inherently idempotent. Existence checks before creating objects, migration history, or an appropriate lock/transaction mechanism can be used.

Do not edit the contents of a migration that has already run in production if the tool relies on checksums or immutable history. When a change is needed, create a new migration so history remains traceable. If a migration fails partway through, determine whether the database rolled back the entire transaction or left partial state; do not assume all database engines and all DDL statements share the same transactional behavior.

### 8. Data Backfill: Migrating Existing Data in Batches

Schema migrations are usually faster than data migrations. Adding a column may take very little time, whereas migrating millions or billions of records requires a dedicated strategy.

A controlled backfill should:

- Split data into bounded batches.
- Use stable keys or key ranges to track progress.
- Save checkpoints so execution can resume after the job stops.
- Be re-runnable without duplicating or corrupting data.
- Rate-limit execution to avoid overloading the primary database.
- Monitor errors, processed record counts, replication lag, and per-batch duration.
- Handle new records created or updated during the backfill.
- Verify results via counts, checksums, invariants, or business comparisons.

For example, a backfill job can process by ID ranges instead of updating the entire table:

~~~sql
UPDATE customers
SET display_name = customer_name
WHERE id > :last_id
  AND id <= :next_id
  AND display_name IS NULL;
~~~

The `:last_id` and `:next_id` parameters are determined by the job from its checkpoint. The batching scheme must suit the key distribution and database capabilities; some systems use timestamps, partitions, or cursors instead of sequential IDs.

If the job stops, it can resume from the checkpoint after verifying the previous batch committed. However, the checkpoint must only be written after the corresponding data transaction commits; writing the checkpoint beforehand risks skipping data if the job crashes.

### 9. Handling Data Changes During Backfill

A major challenge is that data continues to be written while the backfill is running. If the job only copies old data once, new records or records updated after a batch has passed may not be synchronized.

Several strategies exist:

**Controlled dual-write:** the application writes to both old and new structures within the same logic flow. Write order, partial-failure handling, and retry logic must be defined. If the two writes are not in the same transaction or lack compensation, data can diverge.

**Change Data Capture (CDC):** captures changes occurring after the snapshot point and applies them to the new structure. CDC helps synchronize records updated during the backfill, but requires managing offsets, event ordering, duplicates, and lag.

**Write-through or triggers:** the database synchronizes the new value to the other structure upon write operations. Triggers must be carefully designed and observed because hidden database logic can increase investigation complexity.

**Short write freeze:** suitable for small systems or changes requiring strict consistency, but can cause disruption and is unsuitable for continuous services.

No strategy is free. Application-level dual-write increases failure branches; CDC adds operational components; triggers obscure write logic; freezing writes impacts availability. Choose the approach matching scale, consistency requirements, and recovery capability.

### 10. Avoiding Inconsistent Dual-Writes

Code that writes sequentially to two places can experience partial failure:

~~~typescript
await writeOldSchema(record);
await writeNewSchema(record);
~~~

If the first write succeeds and the second fails, the two structures are out of sync. Retrying the whole operation can create duplicates or overwrite newer data.

Risk mitigation measures:

- Use a transaction when both changes reside in the same database and the engine supports appropriate transactions.
- Design idempotent operations using unique keys or versions.
- Record synchronization status so retries or divergence repairs are possible.
- Use a transactional outbox when events need to be emitted in sync with data transactions.
- Run a reconciliation job to detect and fix mismatched records.
- Define the authoritative data source for each phase.
- Do not switch reads to the new source until there is evidence that data is synchronized.

Across two independent databases or systems, distributed transactions may be infeasible or inappropriate. In that case, design an eventual consistency flow with explicit retries, idempotency, dead-letter handling, and reconciliation instead of assuming two writes will always succeed together.

### 11. Deployment Order and Conditions for Each Step

A decoupled process typically follows this order:

| Step | Action | Condition Before Proceeding |
|---|---|---|
| 1 | Verify backup, restore, and migration plan | Data can be restored; risks and locks have been evaluated |
| 2 | Expand schema | Additive changes do not break running versions |
| 3 | Deploy compatible code | New application can read old data and new schema |
| 4 | Enable writes/sync to new structure | Error handling, retries, idempotency, and data source are controlled |
| 5 | Backfill old data | Checkpointing, rate limits, and progress metrics are in place |
| 6 | Verify data | Counts, checksums, invariants, and business checks pass |
| 7 | Switch reads to new structure | Data is complete and sync lag is within threshold |
| 8 | Stop using old structure | No old consumers or writers remain |
| 9 | Contract schema | Rollback window has ended and breaking change is approved |
| 10 | Close migration | History, documentation, metrics, and operational plans are updated |

Depending on the change, some steps may be combined or repeated. For example, the application can be deployed before backfill finishes while still reading with fallback from the old column. However, the contract step must wait until no consumers depend on the old structure.

### 12. Application Rollback Is Not Data Rollback

This is one of the most important principles when deploying data changes.

**Application rollback** reverts the artifact or configuration to the previous version. **Schema/data rollback** reverts the database to a previous structure or data state. These two actions have different impacts and feasibility.

For example, a new version adds the `display_name` column and writes data into it. If the rollout fails, traffic can be routed back to the old version because `customer_name` still exists and remains unchanged. However, if the old column was already dropped or data was only written in the new format, the old version may fail to operate.

With data migrations, reversal may be unsafe:

- Normalized or merged information may not be restorable to its original form.
- A new value may not be representable in the old schema.
- Data created after the migration may be lost if the entire database is restored to an old snapshot.
- Triggers or dual-writes may have created side effects in other systems.
- Consumers that have already processed messages under the new schema may not be able to "undo" their effects.

Therefore, prefer designing migrations to roll forward when appropriate. If data rollback is required, there must be a concrete plan, reversibility checks, backups, and a tested recovery procedure.

### 13. Designing the Rollback Window

The rollback window is the period during which the team expects to be able to revert to the previous application version if issues are found. Within this window, the schema and data must remain compatible with the old version.

To determine the window:

- Post-rollout observation time and critical load cycles.
- Support duration for old client versions.
- Execution schedules of batch jobs or periodic tasks.
- Backfill and data verification duration.
- Time needed to detect rare issues.
- Ability to restore old artifacts and configurations.
- Condition of the data that the old version will have to read.

Do not run the contract migration immediately after traffic reaches 100% on the new version. Wait until the rollback window ends and verify no consumers remain. Keeping the old schema longer can be a more reasonable choice than the cost of an impossible rollback.

### 14. Migrations Can Cause Locks and Performance Impact

A brief DDL command in a test environment can take locks or rewrite large tables in production. The impact depends on the database engine, version, change type, data size, indexes, and workload.

Before running a migration, evaluate:

- Lock type and lock hold duration.
- Whether a full table rewrite or synchronous index build will occur.
- Increase in I/O, CPU, WAL/transaction logs, and replication lag.
- Extra storage needed while keeping both old and new structures.
- Expected execution duration and timeout conditions.
- Impact on open transactions and long-running queries.
- Ability to cancel the operation and the remaining state after cancellation.
- Maintenance window and abort criteria if thresholds are exceeded.

For large tables, it may be necessary to build indexes in online/concurrent mode if supported by the engine, batch backfills, set lock timeouts and statement timeouts, or run migrations per partition. Syntax and safety levels differ across PostgreSQL, MySQL, SQL Server, and managed database services; verify behavior on the exact version.

Never run a heavy migration for the first time in production without measuring on data of realistic size and distribution. Staging environments that are too small may fail to expose locks, duration, and replication lag.

#### Tightening Constraints in Phases

Constraints such as `NOT NULL`, `UNIQUE`, and foreign keys can require data scans, index builds, or table locks. Enabling constraints immediately when legacy data still has missing or duplicate values can also cause new writes to fail. A safe workflow usually adds the structure or constraint in a low-impact mode supported by the engine, cleans/backfills data, checks for violations, and then validates or enforces the constraint. Verify syntax, lock levels, and online capability on the exact database engine and version.

### 15. Privilege Control and Migration Pipelines

Because migrations have the power to alter schemas and data, their permissions must be controlled separately from runtime permissions.

An appropriate privilege model:

- **Application identity:** read/write permissions for required business data, without default permission to create/drop tables.
- **Migration identity:** permissions to run only approved DDL/DML, used exclusively in migration jobs.
- **Read-only verification identity:** permissions to query required metadata or data for verification, without modifying data.
- **Break-glass DBA identity:** emergency privileges, protected, audited, and used only when standard processes are insufficient.

A migration pipeline should:

1. Identify the target database and environment.
2. Verify migration artifacts and checksums.
3. Check migration history state.
4. Generate a plan or impact report if supported by tooling.
5. Execute with locking/serialization to prevent two migrations from running concurrently.
6. Log progress and results without exposing sensitive data.
7. Run postconditions and save evidence.
8. Open the gate for application rollout only after the migration passes conditions.

Do not allow application deployment pipelines to automatically run arbitrary migrations at startup. Contract changes or long-running data migrations should have separate reviews and approval steps.

### 16. Post-Migration Integrity Checks

A migration that finishes technically does not guarantee the data is correct from a business perspective. Multiple types of checks are needed:

- **Row count:** do source and target record counts match?
- **Checksum/hash:** does the content of corresponding datasets match under the defined calculation?
- **Null/duplicate checks:** are required values missing or keys duplicated?
- **Referential integrity:** are foreign keys and inter-table relationships still valid?
- **Business invariants:** do monetary totals, order counts, statuses, or other business invariants hold?
- **Sampling:** inspect a representative set of records and edge cases.
- **Lag/consistency:** have CDC or dual-writes caught up with new data?
- **Application-level tests:** does the new application version read/write and execute business flows properly?

For example, when migrating a shipping fee column, counting backfilled rows does not prove fee calculations are correct. Results must be compared against business rules, currency units, rounding, and free-shipping or exception cases.

When the application is still writing data during verification, two counts taken at different times can legitimately differ. Compare on the same snapshot or use a watermark/sequence to bound the processed dataset; changes after the watermark should be reconciled via CDC or a catch-up pass. If a shared snapshot is not possible, define acceptable tolerance or lag instead of requiring instantaneous counts to be equal.

### 17. End-to-End Example: Adding Delivery Statuses

Suppose `orders-api 4.0` needs more detailed delivery statuses. The current schema only has a string `shipping_status`. The new version needs a `shipment_events` table to store event history.

**Prepare schema:** create the new table and required indexes while keeping the old column. Current versions continue reading/writing `shipping_status`.

**Deploy compatible code:** the new version can read status from the new table if events exist, falling back to the old column otherwise. When new events occur, the application writes using the designed synchronization mechanism. If writing to both places, transactions or reconciliation must handle single-side failures.

**Backfill:** a migration job creates initial events from the current status of each order in batches. The job persists checkpoints, enforces rate limits, and is re-runnable. Changes occurring after the snapshot are synchronized via CDC or dual-write.

**Verify:** compare the count of orders with statuses, the count of initial events, chronological ordering invariants, and read results between old and new sources. Investigate any discrepancy before shifting read traffic.

**Switch reads:** enable a flag or configuration so the new version reads from `shipment_events` for a cohort. Monitor errors, latency, and business outcomes. If issues arise, switch reads back to the old column while the old schema still exists.

**Stop old path:** after all consumers have migrated and the rollback window has closed, stop writing/reading `shipping_status`. Monitor to ensure there is no remaining access to the old column.

**Contract:** drop the old column in a separate migration and update the code. Removal happens after confirming the new data is complete, backup/restore is appropriate, and no old versions remain supported.

This example separates schema changes, data migration, and application rollout into observable steps. If backfill fails, the team can pause the job and resume from the checkpoint while the application still uses the old read path.

### 18. Failure Scenarios and Responses

| Scenario | Risk | Response |
|---|---|---|
| Expand migration fails | Schema may be in a partial state depending on the engine | Check migration history and actual schema; do not re-run blindly |
| Backfill stalls or stops | Part of the data is unmigrated | Verify checkpoint and idempotency, then resume in batches |
| Dual-write data divergence | Two structures are inconsistent | Pause read switchover, reconcile, and repair mismatched records |
| CDC lag increases | New structure has not received all changes | Throttle writes or scale consumer capacity; do not switch reads before catching up |
| New version fails after rollout | May need to revert to old artifact | Shift traffic back to stable if schema remains compatible; keep expand migration |
| Contract migration ran but old consumer found | Old application may error | Restore structure if feasible or roll forward consumer; assess backup and downtime |
| New constraint rejects data | New writes may fail | Analyze violating data, clean/backfill, and enable constraint in phases |
| Database overloaded during migration | Production requests slow down or time out | Pause/reduce batch size, monitor locks/replication lag, and resume in a safe window |

When unsure about data state, prioritize halting the next transition step and preserving the old structure. Do not run compensating migrations or restore the database based on guesswork, as doing so can lose valid transactions that have already occurred.

### 19. Backups, Restores, and Recovery Plans

Backups are part of a migration plan, but they do not replace compatible design. Before a high-risk change, confirm:

- The most recent backup completed and is accessible.
- Recovery Point Objective (RPO) and Recovery Time Objective (RTO) are met.
- The restore procedure has been tested in an equivalent environment.
- Backups cover all necessary components: data, transaction logs, metadata, and related configurations.
- Sufficient capacity and permissions exist to restore.
- A method exists to verify data after restore.
- It is clear which transactions occurring after the backup timestamp would be lost by a full database restore.

For systems requiring continuous availability, point-in-time recovery, replicas, or consistent snapshots may be needed. However, restoring from a backup may require shifting traffic, pausing writes, or accepting some data loss per RPO. Plans must be rehearsed, not merely documented.

### 20. Common Misconceptions

**Assuming a successful migration guarantees a safe rollout.** A migration may succeed while the old version is incompatible or backfilled data is wrong. Schema, data, and application behavior must all be checked.

**Renaming or dropping columns in the same release as new code.** Old replicas or background jobs may still access the column. Use expand-and-contract and separate contract into its own step.

**Running migrations from every instance on startup.** Multiple replicas can contend for locks and execute duplicates. Use a serialized migration job/pipeline.

**Treating artifact rollback as database rollback.** Written data or changed schemas may be irreversible. Design for compatibility and clearly define roll-forward options.

**Backfilling an entire table in one large transaction.** This can cause locks, huge logs, replication lag, and workload degradation. Batch, checkpoint, and rate-limit.

**Dual-writing and assuming both places always match.** One side can fail or retries can create duplicates. Use appropriate transactions, idempotency, reconciliation, or CDC.

**Switching reads before backfill/CDC completes.** The application can return missing or stale data. Gate on lag, counts, checksums, and invariants.

**Dropping the old schema as soon as traffic hits 100%.** Old clients, workers, reports, or the rollback window may still depend on it. Contract only after verifying no consumers remain.

### 21. Pre-Change Checklist for Schema and Data Changes

Before releasing changes affecting the database, the team should confirm:

- [ ] Schema migration, data migration, and application deployment are clearly categorized.
- [ ] Application versions, jobs, and consumers that may run concurrently are identified.
- [ ] Changes are split via expand-and-contract if compatibility must be preserved.
- [ ] Migrations have versions, owners, preconditions, postconditions, and execution history.
- [ ] Only one migration runner can apply changes at a time.
- [ ] Application identity and migration identity have separate privileges.
- [ ] Locks, execution duration, storage, I/O, replication lag, and load impact have been evaluated.
- [ ] Backfills use batching, checkpointing, retries, and idempotency.
- [ ] Data created during backfill is synchronized with a clear strategy.
- [ ] Dual-write/CDC handles errors, duplicates, and reconciliation.
- [ ] Checks for counts, checksums, constraints, and business invariants exist.
- [ ] Old and new versions can operate together during the rollout window.
- [ ] Rollback window is defined; old schema is not removed while revert capability is needed.
- [ ] Backups, restores, and point-in-time recovery are verified as required.
- [ ] Contract migration has separate review and gating after no old consumers remain.
- [ ] Metrics, logs, responsible owners, and abort plans exist if the migration causes impact.

### Conclusion

Schema and data changes must be managed as a separate track within the deployment lifecycle. The expand-and-contract pattern enables expanding structures first, deploying compatible code, backfilling and verifying data, gradually switching read/write paths, and only then removing old structures. Migrations should run via controlled jobs with versioning, locks, dedicated privileges, checkpoints, and postconditions. Rolling back an application does not automatically revert data; therefore, maintain compatibility across the rollback window, verify backup/restore procedures, and prepare roll-forward plans when changes cannot be safely reversed. By decoupling these steps, teams can deploy applications continuously while protecting data integrity and recoverability.
