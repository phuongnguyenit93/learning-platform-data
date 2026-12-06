# Delaying Old Schema Removal Until After the Rollback Window

> **Chapter:** Database Migrations  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why old columns, tables, indexes, views, or data formats should not be deleted immediately after new code is deployed.
2. Determine the **rollback window** based on how long reverting to the old application version and related consumers remains viable.
3. Apply the **expand → migrate/backfill → switch → observe → contract** workflow for safe schema changes.
4. Analyze compatibility matrices between old/new applications and old/new schemas.
5. Design migrations that are resumable, checkpointed, load-bounded, and safe against concurrent writes.
6. Set explicit criteria before dropping old schemas, even after 100% of traffic has shifted to new code.
7. Plan rollbacks before and after the contract step, and recognize when forward fixes or data recovery are required.
8. Coordinate migrations with Rolling Update, Blue-Green, Canary, workers, queues, and release pipelines.

## 1. Why Must Old Schema Removal Be Delayed?

A release typically has a period where multiple application versions coexist. In Rolling Update, old and new Pods serve traffic simultaneously during rollout. In Canary, stable and candidate continue running in parallel. In Blue-Green, two environments may coexist for switching or rollback.

The database is usually a shared resource. Thus, schema changes can simultaneously affect:

- Application versions currently serving production.
- Old versions that operations may need to redeploy.
- Workers processing previously emitted messages.
- Long-running batch jobs or scheduled tasks.
- Other consumers outside the same release pipeline.
- Operational scripts, reports, BI, ETLs, or external integrations.
- Read replicas, CDC, logical replication, and backup/restore workflows.

For example, application v1 reads column `full_name`. Application v2 switches to `display_name`. If a migration drops `full_name` right after most Pods run v2, a remaining v1 Pod, an un-upgraded worker, or a rollback can immediately fail when querying the missing column.

Another scenario: v2 writes data to the new column while v1 only reads the old column. If rolling back to v1 without reverse-syncing new data, users may see missing or stale data even though the database is healthy.

**Principle:** releasing new code and removing old schema are two separate changes. Successfully shifting traffic is insufficient proof that the old schema is no longer needed. Contract the schema only when all old readers, writers, consumers, and rollback paths no longer depend on it, data is reconciled, and recovery plans are verified.

## 2. The Rollback Window Concept

### 2.1. What Is a Rollback Window?

A **rollback window** is the duration after a release starts during which the organization still commits to reverting to the previous application version or release combination per a defined runbook.

This window must cover the time needed to:

- Detect failures after expanding traffic.
- Halt promotion and decide to roll back.
- Shift traffic back to stable or redeploy the old artifact.
- Restore compatible configs, feature flags, and workers.
- Drain in-flight requests/jobs and remaining messages.
- Confirm data needed by old code still exists and remains readable.

The rollback window does not necessarily equal the Canary observation window. A Canary may appear stable for 30 minutes while operations still needs rollback capability for 24 hours or several days if bugs only surface in batch jobs, reconciliation, or late business cycles.

### 2.2. Factors Determining Window Length

| Factor | Question to answer | Impact on rollback window |
|---|---|---|
| Time to detect faults | How late can bugs surface? | Late bugs require a longer window |
| Rollout duration | How long to roll out across all instances/rings? | Old versions remain active during rollout |
| Workers and batches | How long does the longest job run? | Old workers may still process data |
| Queue retention | How long can old messages still be replayed? | Old consumers may need old payloads/schemas |
| External clients | How long can old clients call APIs? | Old contracts may remain in use |
| Replication lag | How much delay can replicas/CDC incur? | Cannot conclude new data has fully propagated |
| Backup/restore | How long to recover and verify? | Part of recovery planning; does not automatically enable code rollback |
| Approval/change windows | Who decides and within what hours? | Must preserve rollback capability until final decision |
| Artifact policy | How long are old artifacts allowed for redeployment? | Cannot drop old schema while old releases remain recovery targets |

Do not mechanically add every duration together. Build a realistic timeline, identify sequential dependencies, and add safety margin suited to data criticality.

### 2.3. Distinguishing Rollback Window and Retention

- **Rollback window:** how long committing to revert to old code/releases remains valid.
- **Data retention:** how long data must be kept for business, audit, or legal requirements.
- **Cache TTL/queue retention:** how long entries/messages may still be read.
- **Compatibility window:** how long code or consumers must support both old and new schemas.
- **Backup retention:** how long recoverable backups are retained.

These windows relate but are not identical. Old schema may no longer be needed for app rollback while legacy data must still be retained for audits. Conversely, an existing backup does not mean old code can run safely on the current schema.

### 2.4. Defining Start and End Points

Document clearly in the release plan:

- Start mark: when the Expand migration or first release is applied.
- Planned end mark: when conditions to close the rollback window are met.
- Last stable version still permitted for deployment.
- Current schema version and schema version required by stable.
- Owner authorized to close the rollback window.
- Extension conditions if incidents arise or old consumers remain.

Do not close the rollback window merely because dashboards show no errors. Require evidence covering version inventory, message backlogs, batch jobs, data, and recoverability.

## 3. Expand-Contract: A Safe Schema Evolution Pattern

### 3.1. Five Phases

A schema change can be divided into five phases:

1. **Expand:** add new structures so old code keeps functioning.
2. **Migrate/backfill:** migrate historical data to new structures with checkpoints and reconciliation.
3. **Switch:** move readers/writers to new structures after verification.
4. **Observe:** keep old structures throughout the rollback window, monitoring remaining dependencies.
5. **Contract:** drop old structures after proving neither runtime nor rollback requires them.

Diagram:

```mermaid
flowchart TD
    A[Old schema + old app] --> B[EXPAND: add new structures]
    B --> C[Deploy code compatible with both]
    C --> D[Backfill and reconcile]
    D --> E[SWITCH: move reads/writes to new]
    E --> F[OBSERVE: keep old schema during rollback window]
    F --> G{Contract conditions met?}
    G -->|Not yet| H[Keep old schema, continue observing]
    H --> F
    G -->|Passed| I[CONTRACT: drop old schema]
    I --> J[Monitor post-migration]
```

These steps typically span multiple releases or separate migrations. Never merge expand and contract into a single deploy when coexistence or rollback support is required.

### 3.2. Why Is Intermediate Compatible Code Needed?

Intermediate code bridges old and new schemas. It can:

- Read both columns or formats.
- Write to both places during transition when consistency rules exist.
- Read from the new column once backfill finishes.
- Keep the old column updated for stable versions still eligible for rollback.
- Disable the old write path prior to Contract.

Intermediate code must be tested against both pre-expand and post-expand schemas. If the code only runs when both columns exist, it cannot deploy before the Expand migration.

### 3.3. Do Not Delete Schema in an Expand Migration

An Expand migration should primarily add structures without breaking existing contracts:

- Add new nullable columns or columns with suitable defaults.
- Add new tables.
- Add indexes using lock-minimizing methods if supported by the database.
- Add constraints in an unvalidated state if appropriate for the engine.
- Add new views/functions while preserving old interfaces.
- Add metadata/schema versions required by new code.

Avoid renaming or dropping old columns when adding new columns. Direct renames immediately break running old code and complicate code rollbacks.

## 4. Application and Schema Compatibility Matrix

Before rollout, know which application version works on each schema state.

### 4.1. Basic Matrix

| Application | Old schema | Expanded schema | Post-contract schema |
|---|---|---|---|
| App v1 | Works | Must remain compatible | May error if old columns/tables dropped |
| Bridge app v1.5 | Works if code supports | Reads/writes per bridge logic | Depends on whether old paths were removed |
| App v2 | May not know new structures | Works post-migration/backfill | Works on new schema |
| Worker v1 | Works | Must verify messages/schemas and queries | May error if still using old structures |
| Worker v2 | May need expanded schema | Works after testing | Works on new contract |

Fill the matrix from actual code. Never assume app v1 runs on an expanded schema if the migration added constraints, altered defaults, or introduced triggers changing behavior.

### 4.2. Compatibility State Must Be Explicitly Documented

A release record should answer:

- Does App v1 still run after the Expand migration?
- Can the bridge app roll back to App v1?
- Can App v2 run before backfill completes?
- Can old workers read data written by the new app?
- After Contract, which releases remain deployable?
- Is schema rollback required, or only code/config rollback?

If answers are unclear, do not proceed with Contract.

### 4.3. Separating Code Rollback from Schema Rollback

Code rollback typically redeploys an old image/config. Schema rollback may require reverse data transforms, backup restores, or compensating migrations.

The two are not equivalent:

- Rolling back code does not automatically revert the database to the old schema.
- Rolling back schema does not automatically restore deleted or overwritten values.
- Backups can restore the entire database to a point in time, yet may lose newer transactions without PITR/replay.
- A `DROP COLUMN` migration may be irreversible once column data is gone.

Good design therefore prioritizes compatible schema expansion so code rollback does not require immediate database rollback.

## 5. Example: Changing `full_name` to `display_name`

### 5.1. Initial State

Table `customers` currently has:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Application v1 reads and writes `full_name`. The goal is migrating to `display_name` to standardize semantics and support multiple name fields.

Do not immediately execute:

```sql
ALTER TABLE customers RENAME COLUMN full_name TO display_name;
```

Direct renaming breaks every v1 Pod querying `full_name`. Rolling back code to v1 will also fail because the old column is gone.

### 5.2. Phase 1 — Expand

Add the new column, keep the old column:

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
```

At this phase:

- App v1 continues reading/writing `full_name`.
- Bridge app is prepared to understand both columns.
- The new column is not yet considered fully populated.
- The old column is neither dropped nor renamed.
- Check locks, disk space, and DDL impact on the actual database engine.

If indexes or constraints are needed for the new column, add them separately using methods suited to the engine and workload. Do not enforce mandatory constraints before backfilling existing data.

### 5.3. Phase 2 — Deploy Bridge Code

Bridge code reads the new column if populated, falling back to the old column otherwise. On writes, during transition it can maintain both columns:

```sql
UPDATE customers
SET full_name = :name,
    display_name = :name
WHERE id = :id;
```

This snippet illustrates a single statement inside one transaction on the same database. If data is written across multiple systems or events, design outboxes, retries, idempotency, and reconciliation; two separate writes are not automatically atomic.

Bridge code must deploy to every instance able to write data before starting backfill if new records must not create gaps.

### 5.4. Phase 3 — Backfill Historical Data

Copy data from `full_name` to `display_name` in batches:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
```

This simple statement could update massive data in one transaction. For large tables, split into batches by primary key or range, commit incrementally, and save checkpoints.

Pseudocode example:

```text
last_id = checkpoint.load("customers_display_name")

while true:
    rows = select_batch(
        where = "id > last_id",
        order_by = "id",
        limit = batch_size
    )

    if rows.empty:
        break

    for row in rows:
        if row.display_name is null:
            update_display_name_from_legacy(row.id, row.full_name)

    commit_batch()
    last_id = rows.last.id
    checkpoint.save(last_id)
    throttle_if_database_is_busy()
```

Handle concurrent writes. If a customer's name is updated during backfill, prevent the job from overwriting the newer value with a stale value read earlier. Use conditional updates, row versions, timestamps, or appropriate transactions.

### 5.5. Phase 4 — Reconciliation

After backfill, confirm:

- No records requiring migration still have a null `display_name`.
- Values across both columns match per conversion rules.
- New records written by bridge code populate both places accurately.
- No abnormal spikes in errors, timeouts, or lock contention.
- Read replicas and CDC have caught up.
- Live queries can read the new column.
- External consumers outside the app are updated.

Example query counting missing values:

```sql
SELECT COUNT(*) AS missing_display_name
FROM customers
WHERE display_name IS NULL;
```

Example data comparison, adjusting the expression to real semantics:

```sql
SELECT COUNT(*) AS mismatch_count
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

Do not use simple equality if conversion applies normalization, trimming, Unicode normalization, or other business rules. Compare through the same tested transformation function instead.

### 5.6. Phase 5 — Switch Readers and Writers

Once backfill and reconciliation pass:

1. Switch readers to `display_name`.
2. Keep fallback reads on `full_name` as long as needed for missing data or rollback safety.
3. Continue controlled dual-writes so app v1 can still read on rollback.
4. Monitor queries, errors, null rates, and business flows.
5. Stop writing `full_name` only after no old apps/workers need it and closing the rollback window is approved.

### 5.7. Phase 6 — Contract

Once conditions pass, release a separate migration to drop the old column:

```sql
ALTER TABLE customers
DROP COLUMN full_name;
```

This destroys data in the old column. Before running, obtain approval, confirm a backup/restore strategy, verify zero remaining old readers/writers, and assess lock/replication impact.

After Contract, app v1 is no longer a valid rollback target if it needs `full_name`. Reverting to old behavior may require forward fixes or data/schema restoration via a dedicated procedure.

## 6. Designing Safe Backfills

### 6.1. Backfills Must Be Idempotent

Jobs can stop midway due to deploys, node restarts, timeouts, or database failovers. Upon restart, they must not corrupt data or overwrite newer updates.

An idempotent job:

- Can rerun on the same batch without creating duplicates.
- Updates only records still missing or below the target version.
- Saves checkpoints after successful commits.
- Can resume from the latest checkpoint.
- Can process a batch multiple times with accurate final outcomes.
- Can detect and fix records modified after initial processing.

Never save checkpoints before the batch transaction commits. If saved beforehand and the process crashes before commit, the next run will skip un-updated data.

### 6.2. Preventing Backfills from Overwriting Newer Updates

Example:

1. Backfill reads `full_name = "An"`.
2. User changes name to "An Nguyen".
3. Bridge app writes both `full_name` and `display_name` as "An Nguyen".
4. Stale backfill proceeds and writes `display_name = "An"`.

To prevent lost updates, perform conditional updates:

```sql
UPDATE customers
SET display_name = full_name
WHERE id = :id
  AND display_name IS NULL;
```

Exact conditions depend on the model. Comparing row versions or timestamps may be needed to ensure the source has not changed since reading.

### 6.3. Batch Size and Throttling

Do not choose batch sizes by row count alone. Monitor:

- Lock duration and lock waits.
- Transaction log/WAL/binlog growth.
- Replication lag.
- Database CPU, IOPS, and buffer/cache pressure.
- Application query latency.
- Deadlocks and retries.
- Temp disk and backup space.
- Impact on CDC/downstream consumers.

Start with small batches, measure, and scale up gradually. When the database shows overload signs, throttle down or pause backfill.

### 6.4. Checkpoints and Resumability

Checkpoints should store:

- Migration/job ID.
- Target schema version.
- Last processed key or partition.
- Succeeded/failed record counts.
- Last commit timestamp.
- Batch size and throttling state.
- Investigable error samples without exposing sensitive data.

Avoid offset pagination on mutating tables if it risks skipping or duplicating rows unpredictably. Keyset pagination over a stable primary key is usually easier to control.

### 6.5. Backfill and Source of Truth

Before backfilling, determine which column/table is the source of truth at each phase. Never backfill from a lagging replica if stale values could overwrite newer commits on the primary.

If source data mutates continuously, combine:

- Initial snapshot.
- Change capture or dual-write.
- Final reconciliation.
- An explicit cutover point to avoid gaps between snapshots and new mutations.

## 7. DDL, Locks, and Database Engine Specifics

### 7.1. Small Migrations Can Still Cause Large Locks

An `ALTER` statement may require metadata locks or table locks depending on database engine, version, and operation type. Lock duration can escalate if:

- Long transactions hold locks.
- Large tables require rewrites.
- Index builds are not online/concurrent.
- Many dependent foreign keys/constraints exist.
- Replicas or CDC lag behind.
- Production workloads continuously query the table.

Never infer that a short statement runs fast or without disruption. Consult engine/version documentation and test on similarly scaled data.

### 7.2. Adding Constraints After Backfill

A common workflow:

1. Add nullable column.
2. Backfill data.
3. Verify no nulls or violating records remain.
4. Add constraints in low-impact mode if supported by the engine.
5. Validate constraints.
6. Switch code to rely on the new constraints.
7. Only then consider dropping old columns.

Syntax and lock behavior differ across PostgreSQL, MySQL, SQL Server, and managed services. For instance, some PostgreSQL versions allow adding CHECK constraints as `NOT VALID` and running `VALIDATE` separately; this does not mean all DDL operations are lock-free.

### 7.3. Online/Concurrent Indexing

Building indexes consumes I/O, CPU, and affects replication. Some engines support online or concurrent index creation with specific caveats. Watch out for:

- Not all migration frameworks allow concurrent commands inside transactions.
- Index builds can leave invalid indexes upon failure.
- Index names and migration state must be checked before retrying.
- Query planners may not immediately pick up the new index as expected.
- Dropping indexes can also require locks or alter query plans.

### 7.4. Migration Tools and Transactions

Some migration tools automatically wrap each migration in a transaction; certain DDLs are forbidden inside transactions or have different semantics. Split migrations by purpose:

- Expand DDL.
- Separate backfill job.
- Constraint/index validation.
- Switch application behavior.
- Contract DDL.

Do not bundle adding a column, backfilling millions of rows, changing code paths, and dropping the old column into one giant migration. Splitting steps improves checkpointing, observability, and rollback clarity.

## 8. Determining When the Rollback Window Truly Ends

### 8.1. Runtime Conditions

- No Pods/instances running old app versions remain.
- No old workers, cronjobs, scheduled tasks, or batch jobs remain.
- No consumer groups reading old schemas remain.
- No internal clients or integrations using old queries/contracts remain.
- No old artifacts remain authorized for deployment under rollback policy.
- Release inventory and deployment controllers confirm the live version set.

### 8.2. Data Conditions

- Backfill completed with checkpoints/reports.
- Nulls/mismatches/duplicates resolved.
- New writers update new structures accurately.
- Zero writes to old columns/tables during the defined observation window.
- Replication/CDC lag within thresholds.
- Backups/PITR verified per requirements.
- New data is readable by the last stable version if still in scope.

### 8.3. Timing and Business Conditions

- Defined late-fault detection window has passed.
- Longest batch/jobs completed at least one relevant cycle.
- Queue retention/replays hold no payloads forcing old consumers.
- Business reconciliation passes.
- Service and database owners approve closing the rollback window.
- Post-contract runbooks and forward recovery plans are ready.

### 8.4. Evidence to Retain

Checking boxes on a checklist is not enough. Retain:

- Dashboards and queries proving zero remaining old reads/writes.
- Release inventory by image digest.
- Worker/consumer inventory.
- Backfill report and reconciliation results.
- Migration ID, timestamps, executor, and approvals.
- Backup/PITR verification.
- DDL plan and test results on an equivalent environment.
- Decision closing the rollback window, owner, and timestamp.

Do not rely on a single metric like `v1 traffic = 0`. An old job may receive zero HTTP traffic while still querying the database on a schedule.

## 9. Schema Change Types Requiring Delayed Contract

| Change | Expand | Compatibility phase | Contract only when |
|---|---|---|---|
| Rename column | Add new column | Dual-read/write or bridge | No old column readers/writers remain |
| Drop column | Mark deprecated, stop using | Keep column during rollback window | No dependent queries/consumers remain |
| Split table | Create new tables and relations | Backfill, dual-write/reconcile | All code uses new tables |
| Merge tables | Add target structure | Copy and reconcile | No old readers remain |
| Change enum | Add compatible values or version | Old/new readers verified | No consumers fail on old/new values |
| Change data type | Add column with new type | Convert, validate, and switch | No code depends on old type |
| Drop index | Verify queries no longer use it | Observe query plans and load | No queries need the index |
| Drop table | Move reads/writes to new target | Keep old table during rollback window | No consumers remain; backups/retention met |
| Remove stored procedure/view | Create new interface | Maintain old interface in parallel | No old callers remain |

Operations deleting unrecoverable data or structures require stricter evidence and approvals than purely additive changes.

## 10. Rollback Before and After Contract

### 10.1. Before Contract

Before old schemas are removed, rollback typically involves:

1. Halting promotion and candidate traffic.
2. Returning traffic to stable.
3. Redeploying the old app image.
4. Restoring feature flags/config revisions.
5. Confirming old app reads the current schema.
6. Inspecting data written while candidate was active.
7. Reconciling and recovering any mismatches.

If Expand migrations only added columns/tables and preserved old schemas, rolling back code usually needs no reverse migrations. This is a major advantage of expand-contract.

### 10.2. After Contract

After dropping the old schema, never assume the old app can be redeployed.

Options:

- **Forward fix:** patch new code to work with the current schema.
- **Compatibility adapter:** create compatible views/columns/tables if semantics can be restored.
- **Restore/point-in-time recovery:** recover data or schema from backups/PITR, accounting for transactions after the backup timestamp.
- **Data rebuild:** reconstruct from source of truth or event logs if complete.
- **Compensation:** correct business state via compensating transactions.
- **Controlled maintenance:** freeze writes, recover, and reconcile per procedure.

Do not treat backup restore as a quick rollback command without knowing which transactions will be lost, how replicas/CDC are affected, and what replay is needed.

### 10.3. Decisions Based on Reversibility

| Scenario | Preferred action |
|---|---|
| Code buggy, old schema intact and compatible | Code rollback |
| New code buggy and wrote new data, old schema intact | Stop writers, reconcile, verify whether rollback reads data |
| Backfill incomplete, old data intact | Pause/resume or roll back bridge code per plan |
| Old column dropped but accurately reconstructible | Forward compatibility migration or controlled rebuild |
| Old data lost and unreconstructible | Incident/data recovery; do not claim simple schema rollback |
| Migration had irreversible side effects | Forward fix or compensation |

## 11. Coordinating with Rolling Update, Blue-Green, and Canary

### 11.1. Rolling Update

In Rolling Update, old and new Pods coexist. Safe sequence is typically:

1. Expand schema so old/new code can run.
2. Deploy compatible bridge version.
3. Backfill and verify.
4. Shift readers/writers incrementally.
5. Retain old schema through the rollback window.
6. Contract in a separate release/migration.

Dropping columns before old Pods drain completely can fail live requests mid-rollout.

### 11.2. Blue-Green

Blue and Green commonly connect to a shared database. Shifting traffic to Green does not mean Blue will not be needed again.

Requirements:

- Expand schema before Green depends on new structures.
- Verify Blue keeps running throughout the rollback window.
- Verify data written by Green is readable by Blue.
- Retain old schema until deciding not to revert to Blue.
- Contract only after Blue is retired from rollback plans and other consumers have moved.

Application-level Blue-Green does not automatically create Blue-Green databases. Shared databases require explicit compatibility.

### 11.3. Canary

Canary can write new data into a shared database even with a tiny traffic slice. If the new schema is incompatible with stable, 1% traffic can still produce records that break 99% stable traffic.

Before Canary:

- Expand schema.
- Ensure stable can read candidate-written data or isolate candidate to separate namespaces/structures.
- Monitor write paths and data correctness per version.
- Have a way to halt new writers immediately upon pause/rollback.
- Do not drop old schemas when Canary hits 100%; wait for the rollback window and contract criteria.

### 11.4. Database Migrations Must Not Be Tied to a Single Traffic Switch

Traffic switches reverse fast; data usually does not. Decouple destructive migrations from traffic switching so code rollback works without running reverse DDL during an incident.

## 12. Pipeline Example: Retaining Old Schema Past the Rollback Window

Pseudocode:

```text
release = load_release_manifest()

assert schema_expand_is_applied(release.schema_target)
assert old_app_compatible_with_expanded_schema()

deploy_bridge_version(release.bridge_image)
wait_until_all_required_instances_support_both_schemas()

run_backfill_with_checkpoints()
assert backfill_complete()
assert reconciliation_passed()

switch_reads_to_new_schema()
switch_writes_to_new_schema_with_compatibility()
observe_business_metrics()

if rollback_window_open:
    keep_old_schema()
    keep_old_reader_or_rollback_compatibility()

if no_old_readers_and_no_old_writers
   and all_consumers_support_new_schema
   and rollback_window_closed
   and data_checks_passed:
    approve_contract_migration()
    drop_old_schema()
else:
    block_contract()
```

This pseudocode expresses policy. Real pipelines require persistent state, safe retries, approvals for destructive steps, and live inventory checks before running Contract.

### 12.1. Separating Migrations into Independent Artifacts

A release manifest might declare:

```yaml
release:
  id: customer-display-name-r18
  application:
    bridge_image: registry.example.com/customer-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    target_image: registry.example.com/customer-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  database:
    current_schema: customer-v7
    expanded_schema: customer-v8
    contract_schema: customer-v9
  rollback:
    stable_image: registry.example.com/customer-api@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc
    window: 72h
    requires_legacy_column: true
  gates:
    backfill_complete: true
    reconciliation_passed: true
    no_legacy_writes: false
    rollback_window_closed: false
```

Digests and states are illustrative. Manifests must be generated from real artifacts and live state, never hardcoded check results. `no_legacy_writes` and `rollback_window_closed` must be verified via telemetry/inventory and corresponding approvals.

## 13. Monitoring and Alerting During the Rollback Window

Monitor both application and database layers:

| Signal | Why it is needed |
|---|---|
| Queries to old columns/tables | Detects still-dependent readers |
| Writes to old columns/tables | Detects unmigrated writers |
| Null rate on new column | Detects incomplete backfill or dual-write |
| Mismatches between old and new | Confirms correctness |
| Backfill progress/checkpoints | Tracks remaining data |
| Lock waits/deadlocks | Detects migration impacting workload |
| Replication/CDC lag | Confirms data reached consumers/replicas |
| Consumer lag/DLQ | Detects workers failing on schema/messages |
| App version inventory | Detects lingering old instances |
| Migration duration/errors | Tracks DDL/backfill execution |
| Restore/PITR readiness | Confirms recovery readiness |
| Business reconciliation | Confirms final business accuracy |

Some databases lack simple metrics showing which queries read a specific column. Query audits, app instrumentation, query logs, dependency scans, or observation windows after deploying code free of old-column references may be needed.

Never treat "no queries seen for 5 minutes" as sufficient proof if jobs run daily or monthly. Observation must cover relevant usage cycles.

## 14. Runbook for Closing the Rollback Window and Executing Contract

### Before Closing the Rollback Window

1. Confirm the last stable release and image digest.
2. Check all Deployments, StatefulSets, workers, CronJobs, and external consumers.
3. Check queue retention, replay policies, and batch schedules.
4. Confirm old apps/workers no longer read or write old schema.
5. Confirm backfill finished and reconciliation passed.
6. Check replication/CDC lag and replica status.
7. Confirm new data can be read by the last stable version.
8. Verify backups/PITR and test restores as required.
9. Confirm zero open incidents or unexplained metrics.
10. Obtain approvals from service, database, and release owners.

### During Contract Execution

1. Use a separate migration with ID and checksum.
2. Check DDL plan, locks, and timeouts.
3. Run within an appropriate change window if needed.
4. Monitor lock waits, query latency, replication, and errors.
5. Stop if thresholds breach or old consumers appear.
6. Record result, timestamp, actor, and schema version.
7. Verify the new application operates cleanly after old schema removal.

### After Contract

- Update release inventory and schema version.
- Mark old artifacts as no longer valid rollback targets.
- Remove old compatibility code in a separate release if not yet cleaned up.
- Monitor queries/errors and business metrics.
- Archive migration evidence, approvals, and backups.
- Update recovery runbooks for the new schema.

## 15. Common Mistakes

1. **Dropping columns right after deploying new code.** Old Pods/workers or rollbacks may still need the column; delay Contract.
2. **Treating 100% new traffic as the end of the rollback window.** Batches, queues, external clients, and late faults may still depend on it.
3. **Renaming columns directly.** Old code breaks immediately; use add-new/copy/switch/drop-later.
4. **Backfilling in one huge transaction.** Spikes locks, WAL/binlog, and replication lag; batch, checkpoint, and throttle.
5. **Non-idempotent backfills.** Job retries corrupt data or create duplicates; design conditional updates and resume.
6. **Backfill overwriting newer updates.** Freshly updated values get replaced by stale snapshots; use conditional updates/version checks.
7. **Dual-write without a consistency strategy.** One side succeeds, the other fails; use appropriate transactions/outbox/reconciliation.
8. **Checking null counts only.** Non-null values can still be semantically wrong; check mismatches and business invariants.
9. **Ignoring workers/queues.** Old messages can replay post-Contract; account for queue retention and consumer inventory.
10. **Rolling back code while forgetting written data.** Old apps may read the schema yet misinterpret content; verify data compatibility.
11. **Assuming backups equal instant rollback.** Restores can lose newer transactions and need replay; rehearse PITR.
12. **Merging expand and contract into one migration.** Leaves no coexistence period; split migrations.
13. **Failing to evaluate DDL locks.** ALTER/DROP can cause outages; check engine/version and workload.
14. **No owner approval for Contract.** Destructive steps auto-run prematurely; require approval and evidence.
15. **Deleting old code before closing the rollback window.** Schema exists without bridge code to recover; keep compatible artifacts.
16. **Not updating runbooks post-Contract.** On-call deploys old images and triggers incidents; update rollback targets.

## 16. Checklist for Deciding Whether Old Schema Can Be Removed

| Question | Passing condition |
|---|---|
| Are instances running old code still up? | None per live inventory |
| Are old workers/CronJobs still running? | No jobs or consumers using old schema |
| Are messages needing old consumers left? | Queue/replay windows cleared |
| Is backfill complete? | Checkpoints finished, no unresolved failing batches |
| Is data reconciled? | Nulls/mismatches/business invariants pass |
| Are old writers still active? | Zero writes to old structures over a sufficient cycle |
| Are old readers still active? | Queries/audits/instrumentation show no dependency |
| Does the stable rollback target need old schema? | Rollback window officially closed |
| Have replicas/CDC caught up? | Lag within bounds and consumers compatible |
| Are backups/PITR verified? | Restore path and replay confirmed |
| Has DDL been assessed? | Locks, duration, replication, and resource budgets clear |
| Are approvals granted? | Service/database/release owners agree |
| Does a post-contract plan exist? | Forward fix/restore/rebuild defined |

If any critical condition fails or lacks evidence, keep the old schema and continue observing. The short-term cost of keeping an extra column is usually far lower than losing rollback capability or corrupting production data.

## 17. Self-Check Questions

**Question 1.** Why shouldn't an old column be dropped immediately once 100% of traffic switches to new code?

*Suggested answer:* Old workers, batches, clients, or rollback releases may still need that column; late bugs can appear after traffic switching. The rollback window must close and all dependencies must be verified before Contract.

**Question 2.** What are the main steps of expand-contract?

*Suggested answer:* Expand new structures; migrate/backfill; switch readers/writers; observe during the rollback window; contract to drop old structures once conditions pass.

**Question 3.** Why does code rollback not equal database rollback?

*Suggested answer:* Code rollback only changes binaries/config. Data/schema may have changed or been lost; you must ensure schema compatibility remains or have recovery/forward-fix plans.

**Question 4.** The new app reads the new column, yet the old app might still be redeployed. Can writes to the old column stop?

*Suggested answer:* Only after deciding never to roll back to the old app or having a way to accurately reconstruct old data. If rollback targets still need the old column, keep compatible data.

**Question 5.** Why do backfills need checkpoints and idempotency?

*Suggested answer:* Jobs can stop midway and must rerun without skipping rows, duplicating records, or overwriting newer data. Checkpoints must save after commits.

**Question 6.** Can a few minutes without seeing old queries justify dropping a column?

*Suggested answer:* No, if periodic batches/jobs or low-frequency consumers exist. Observation windows must span usage cycles alongside inventory and telemetry.

**Question 7.** After dropping the old column, a severe bug is found in new code. Should the old app be deployed immediately?

*Suggested answer:* No, if the old app requires the dropped column. Use forward fixes, adapters, rebuilds, or planned restore/PITR; evaluate transactions occurring after the backup.

**Question 8.** How can a Canary receiving just 1% traffic still break the entire database system?

*Suggested answer:* Canary can write incompatible schema/data to shared tables or trigger heavy locks/DDL/backfills. Traffic percentage does not isolate shared migration impact.

## Conclusion

Delaying old schema removal is essential for safe deployments whenever applications, workers, and consumers can run skewed versions. Use **expand-contract**, keep compatible code during transition, run checkpointed batched backfills, reconcile data, and monitor all readers/writers still touching old structures.

Execute Contract only after the rollback window officially closes, version inventory shows no old dependencies, queues/batches complete necessary cycles, new data passes verification, and recovery plans are validated. Treat dropping the old schema as a boundary changing rollback capability: once old code can no longer run, recovery must follow forward fixes, adapters, rebuilds, or controlled restores.
