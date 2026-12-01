# Designing Expand-Contract to Maintain Compatibility

## 1. Why Is Expand-Contract Needed?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a system is serving live users, databases and applications are typically updated at different times. Rolling deployments can cause old and new versions to run concurrently; workers, batch jobs, reports, and integration consumers may outlive the API rollout even longer.

If an old application reads the `customer_name` column while a migration has already dropped it, requests on old instances can fail. If the new application reads `display_name` before the column exists or before data is backfilled, users may encounter errors or empty values. If the new version writes only to the new column while an old worker reads only the old column, data will diverge.

**Expand-contract** splits a breaking change into multiple phases so that the schema and multiple application versions can coexist safely:

- **Expand:** add new structures in a backwards-compatible way while keeping old structures intact.
- **Migrate:** move data and applications incrementally with verification.
- **Switch:** shift read/write paths to the new structure once data is ready.
- **Contract:** remove old structures once no consumers depend on them.

This is a multi-release process, typically involving a bridge release, backfill, observation period, and approvals; not a single large changeset doing everything at once.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why rolling deployments require schemas compatible with multiple application versions.
2. Design expand, migrate, switch, and contract phases.
3. Build a compatibility matrix between applications and schemas.
4. Choose safe approaches for dual-write, backfill, reconciliation, and read-path switching.
5. Use Liquibase changesets to manage each schema and constraint step.
6. Define boundaries for application rollback, database rollback, and forward-fix.
7. Verify concurrency, locks, transactions, performance, and background consumers.
8. Integrate the migration sequence with Spring Boot/CI/CD and stop criteria.

**Principle:** Only remove old structures once you have proven that no app, worker, report, or external system needs them; new data is complete; and the rollback window has been intentionally closed.

## 2. Why Can Direct Changes Cause Downtime?

Suppose PostgreSQL has the table:

```sql
CREATE TABLE app.customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(160) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Application `A0` reads/writes `customer_name`. A new requirement wants to use `display_name`. Renaming directly:

```sql
ALTER TABLE app.customers
RENAME COLUMN customer_name TO display_name;
```

can break `A0` because old queries still reference the renamed column. If the new app is deployed before the migration, new queries also fail because the column does not exist yet.

Common causes:

- Old and new instances run concurrently during rolling deployment.
- In-flight requests cross the migration boundary.
- Workers/consumers are deployed separately from the API.
- The migration commits, but the app rollout fails.
- The app rolls back to an older version after the schema has already changed.
- Scheduled jobs or infrequently run reports still reference the old column name.

### 2.1. Compatibility Matrix

| Schema | State |
|---|---|
| `S0` | Only `customer_name` exists |
| `S1` | Both `customer_name` and `display_name` exist |
| `S2` | Only `display_name` remains |

| Application | Reads | Writes | Compatibility |
|---|---|---|---|
| `A0` old | Old column | Old column | `S0` and usually `S1` |
| `A1` bridge | Old column | Both columns | `S1` |
| `A2` switch-read | New column | Both columns | `S1` |
| `A3` new | New column | New column | `S1` or `S2` depending on code |
| `A4` post-contract | New column | New column | `S2` |

`A0` usually runs fine on `S1` because it ignores the new column. `A1` cannot run on `S0` because the code already references the new column. While `A2` still dual-writes, rolling back to `A1` is possible because the old column remains in sync. Once writes to the old column stop, rolling back to an app that only reads the old column is no longer safe.

### 2.2. Compatibility Principles

- Deploy the expand schema before new code depends on new objects.
- Bridge code must work while old and new versions coexist.
- Do not switch reads to the new column until backfill and synchronization pass verification.
- Do not stop writing to the old column while consumers still need it.
- Do not drop the old column before the rollback window ends and dependencies are inventoried.
- Contract is a separate release with explicit approval and evidence.

## 3. Phases of Expand-Contract

```mermaid
flowchart LR
    A["S0 + Old App"] --> B["EXPAND: add new structure"]
    B --> C["BRIDGE: app compatible with both schemas"]
    C --> D["MIGRATE: backfill and reconcile"]
    D --> E["SWITCH: read new structure"]
    E --> F["OBSERVE: retire old consumers"]
    F --> G["CONTRACT: drop old structure"]
    G --> H["New schema + new app"]
```

### 3.1. Expand

Add new columns, tables, indexes, or structures without breaking the old version. New columns typically start nullable so existing rows remain valid.

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-add-display-name
      author: customer-team
      changes:
        - addColumn:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: display_name
                  type: varchar(160)
```

The changeset only adds the column; it does not rename or drop `customer_name`. Review the exact schema, data type, nullability, include path, DBMS filter, and lock impact.

### 3.2. Bridge Release

Deploy an intermediate application that understands both structures. It can continue reading the old column and writing the same value to both columns within the same transaction. The goal is to gradually replace old instances without losing read/write capability.

### 3.3. Migrate and Verify

Backfill existing data to the new structure. Then verify by keys, invariants, NULL cases, and edge cases. Do not switch the read path merely because the backfill SQL finished; you must have proof that data is complete and has not drifted due to concurrent writes.

### 3.4. Switch and Observe

Deploy a version that reads the new structure. Dual-writing can continue during the rollback window so an older bridge version can still read valid data. Monitor read errors, data drift, workers, and legacy consumers.

### 3.5. Contract

Only after confirming all consumers have migrated, the required rollback window has passed, and approvals are granted should you drop the old column/table or compatibility code. Contract reduces the ability to revert to older app versions and must be treated as a change with its own distinct risk.

## 4. End-to-End Example: Renaming customer_name to display_name

Suppose table `app.customers` has `customer_id`, `customer_name`, and `updated_at`. The requirement is to switch to `display_name`, deploy via rolling deployment, and preserve app rollback capability during the transition.

### 4.1. Expand: Adding the New Column

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-expand-display-name
      author: customer-team
      changes:
        - addColumn:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: display_name
                  type: varchar(160)
```

The new column is nullable; the old column is kept and NOT NULL is not added yet. Test the DDL on the exact DBMS/version, especially for large tables where defaults may trigger rewrites/locks.

### 4.2. Bridge Release: Dual-Write

After expand has run, deploy app `A1` writing to both columns. Illustrative Java example:

```java
@Transactional
public void renameCustomer(long customerId, String value) {
    Customer customer = repository.findById(customerId)
        .orElseThrow();

    customer.setCustomerName(value);
    customer.setDisplayName(value);
}
```

Both updates must happen inside the same database transaction. If one part commits while the other fails, the two columns can diverge. With JPA, verify entity mappings, dirty checking, and transaction boundaries.

During a rolling deployment, old `A0` instances may still run and write only to the old column. Thus, dual-writing by `A1` does not immediately guarantee all rows are synchronized.

**A typically safe sequence:**

1. Expand the new column.
2. Deploy the bridge app reading the old column and writing both.
3. Confirm all old writers have drained: APIs, workers, batches, and scheduled tasks.
4. Backfill missing rows.
5. Reconcile both columns.
6. Deploy the app reading the new column while continuing to write both during the rollback window.

If old writers cannot be drained, use triggers, CDC, or versioning with conflict resolution rules. Do not run a simple backfill and ignore concurrency.

### 4.3. Batched Backfill

Assuming old writers have stopped and the old column is the source of truth:

```sql
UPDATE app.customers
SET display_name = customer_name
WHERE customer_id > :lower_id
  AND customer_id <= :upper_id
  AND display_name IS NULL;
```

Batching by key ranges bounds transactions and helps track progress. Placeholders must be supplied by the batch runner. For large tables, use a dedicated backfill job with checkpointing, retries, throttling, and metrics rather than a giant DML statement inside a startup changeset.

### 4.4. Post-Backfill Data Verification

On PostgreSQL:

```sql
SELECT COUNT(*) AS missing_display_name
FROM app.customers
WHERE display_name IS NULL;

SELECT COUNT(*) AS mismatched_names
FROM app.customers
WHERE display_name IS DISTINCT FROM customer_name;
```

These two queries only apply while both columns are expected to hold identical values. If NULLs are valid or mapping includes normalization, adjust the invariants accordingly. Perform additional checks by keys, value distributions, lengths, failed batches, and rows excluded from mapping. Matching total row counts alone does not prove data correctness.

### 4.5. Switch Read Path

Once verification passes, deploy `A2` reading `display_name` while still writing both columns. During this phase, remaining `A1` instances still read the old column; the old column must keep receiving updates so rolling back to `A1` remains viable. Do not stop dual-writing while any version still needs to read the old column.

### 4.6. Stop Writing to the Old Column

Once all consumers read the new column and the rollback window to `A1` has closed, you can deploy `A3` writing only `display_name`. From that point forward, the old column becomes stale. Returning to the old app would require back-syncing new changes first; without a reliable mechanism, app rollback is unsafe.

### 4.7. Contract: Dropping the Old Column

After an observation period and approval:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-02-contract-customer-name
      author: customer-team
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: customers
            columnName: customer_name
        - columnExists:
            schemaName: app
            tableName: customers
            columnName: display_name
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.customers
              WHERE display_name IS NULL
      changes:
        - dropColumn:
            schemaName: app
            tableName: customers
            columnName: customer_name
```

Preconditions confirm both columns exist and the new column has no NULLs. They do not prove no old application still accesses `customer_name`; dependencies must be verified via rollout state, telemetry, code, and job inventories. Preconditions can also encounter race conditions if writers are still active.

Rolling back the contract only re-adds an empty `customer_name` column without restoring old data. Returning to the old app requires a recovery data source or verified reverse sync. Contract is the point that breaks simple rollbacks.

## 5. Dual-Write and Pitfalls to Avoid

Dual-write keeps two data models updated during transition, but it does not automatically guarantee consistency.

### 5.1. Two Columns in the Same Database

If both columns are updated within the same transaction, the DBMS can guarantee atomicity for those changes. Verify that the ORM emits both updates and the transaction spans the entire operation.

Do not split into two independent requests without compensation/idempotency mechanisms. If the first operation commits and the second fails, data drifts.

### 5.2. Dual-Write Across Multiple Systems

If the application writes to a database and then publishes a message or calls another service, no simple database transaction guarantees both side effects commit together. Consider transactional outbox, CDC, idempotency keys, retries, and reconciliation.

### 5.3. Conflicts with Old Writers

`A0` updates only the old column; `A1` updates both. If backfill runs concurrently, a newer value could be overwritten by an older one or vice versa.

Options:

- Drain all old writers before backfill.
- Use synchronization triggers during the transition window.
- Use CDC/versioning to update only rows without newer changes.
- Backfill in batches, then repeat remaining gaps after old writers are blocked.

Timestamps are only useful if precision, clock source, transaction semantics, and commit order are well understood. Never use `updated_at` as the sole proof when multiple systems can write concurrently.

### 5.4. Limiting Dual-Write Duration

Maintaining two synchronized columns increases storage, write cost, and complexity. Assign an owner, metrics, deadline, and exit criteria. Do not leave this phase running indefinitely.

## 6. Safe and Resumable Backfill

For large tables, plan for:

- A stable pagination key, typically the primary key.
- Batch size and transaction boundaries.
- Expected row count, progress tracking, and checkpoints.
- Retry behavior when a batch fails.
- Throttling and maintenance windows.
- Locks, WAL/redo logs, replication lag, and index impact.
- Stop conditions when mismatches or latency exceed thresholds.

A job can persist checkpoints such as `last_processed_id` and batch ID. Checkpoints must commit consistently with the processed data slice; otherwise retries can skip or reprocess rows.

### 6.1. Idempotency Is Not Reversibility

A `new_column IS NULL` condition prevents overwriting existing values, but does not automatically detect incorrectly written values. Check mismatches separately. For complex mappings, version the algorithm and handle exceptions according to business rules.

### 6.2. Backfill via Liquibase or Dedicated Job?

| Option | Suitable When | Notes |
|---|---|---|
| Small DML changeset | Few rows, short transaction | Easy history tracking |
| SQL file | Static SQL logic, clear DBMS | Hard to checkpoint if statement is huge |
| Dedicated job | Large table, needs batching/retry/throttling | Must be versioned with tracked ownership |
| Stored procedure/DBMS job | Needs processing close to data | DBMS-specific; review privileges and transactions |

Liquibase manages schema and release history; a dedicated job can manage large data transfer progress. The pipeline must ensure the job runs after expand and before switch.

## 7. Constraints and Indexes After Data Meets Requirements

New columns usually start nullable. Only add NOT NULL once backfill is complete and all writers comply with the rule.

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-require-display-name
      author: customer-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.customers
              WHERE display_name IS NULL
      changes:
        - addNotNullConstraint:
            schemaName: app
            tableName: customers
            columnName: display_name
            columnDataType: varchar(160)
```

Preconditions act as a guard before adding the constraint. Evaluate lock/scan behavior on the DBMS and ensure applications cannot insert NULLs between the check and DDL execution. On large tables, DBMS-specific multi-step constraint validation strategies can be used.

Indexes must support the new queries. On PostgreSQL, `CREATE INDEX CONCURRENTLY` has specific transaction rules; if using this SQL, the changeset must respect DBMS and Liquibase executor restrictions and include handling for partially failed invalid indexes.

## 8. Rollback Boundaries Across Phases

| Phase | App Rollback | Schema Rollback | Risk |
|---|---|---|---|
| Before expand | Revert to old app | Not needed | Low |
| After expand, no writes to new column yet | Can revert to old app | Can drop new column if confirmed unused | Lower |
| Bridge dual-write | Can revert to old app if old column stays valid | Keep both columns | Needs consistency verification |
| After backfill | Can revert to old-read app if columns match | Keep both | Must preserve mapping |
| Switch, still dual-writing | Can revert to bridge app | Keep both | Better rollback window |
| Stopped writing old column | Needs reverse sync before rollback | Keep old column temporarily | Old column is stale |
| After contract | Old app requiring old column will not run | Must recreate and restore data | May require backup/PITR |

### 8.1. Rolling Back Expand Can Delete New Data

Rolling back an add-column changeset usually drops the column. If the new app has already written data there, rollback will delete those new values. Do not automatically roll back expand just because an app rollout fails; you can keep the new column and fix the app or forward-fix if the structure remains compatible.

### 8.2. Contract Removes Simple Rollback Paths

Once the old column is dropped, re-adding an empty column does not restore data. Contract requires an observation window, consumer checks, valid backup/archive, approval, and a runbook.

### 8.3. Forward-Fix

If the new schema has already accepted valid writes, a new changeset fixing issues on the current schema can be safer than a full rollback. Never modify already-deployed changesets; create a new changeset with a clear ID, preconditions, and post-checks.

## 9. Changesets Across Multiple Releases

An expand-contract change typically spans multiple PRs. Each changeset needs a stable ID and immutable content once deployed.

Example organization:

```text
db/changelog/
  db.changelog-master.yaml
  releases/
    2026-11/
      001-expand-display-name.yaml
      002-require-display-name.yaml
      003-contract-customer-name.yaml
```

- **Expand:** add new structures only; do not drop old columns.
- **Constraint:** run only after backfill and post-verification.
- **Contract:** separate release, verify non-SQL consumers, and describe rollback honestly.
- **Context/label:** can be used for grouping, but do not replace approvals or production safeguards. Verify actual filters using `status` and `update-sql`.

Prevent `includeAll` from accidentally picking up draft files or non-changelog SQL files. Never edit old changesets to change behavior; use a new changeset for the next step.

### 9.1. Deployment History and Checksums

Each expand, constraint, and contract phase requires a changeset with a stable identifier. Liquibase records processed changesets in `DATABASECHANGELOG`, typically including ID, author, changelog path, execution timestamp, execution type, and checksum. When reviewing the next release, compare this history against the deployed artifact/changelog revision to know which phase has executed on each database.

Checksums detect when changeset content differs from what Liquibase recorded. Never edit an already-deployed changeset to alter expand/contract behavior; create a new changeset for the next step. Never delete history rows or refresh checksums to mask differences between environments. Changeset history also does not prove data was backfilled accurately: key-based and invariant post-checks are still required.

## 10. Observability and Phase-Gate Criteria

| Phase Transition | Criteria |
|---|---|
| Expand → Bridge | New structure exists; old app continues operating |
| Bridge → Backfill | Old writers drained or synchronization verified |
| Backfill → Switch | Zero missing rows; key-based mismatches within threshold |
| Switch → Stop old write | Consumers reading new path; errors and metrics stable |
| Stop old write → Contract | Zero remaining old writers/readers; rollback window closed |
| Contract → Complete | Schema, app, workers, and downstream healthy |

### 10.1. Useful Metrics

- Count of rows where `display_name IS NULL`.
- Count of rows where `display_name` differs from `customer_name` during required sync.
- Dual-write failure or transaction rollback counts.
- Requests still reading the old column (if telemetry/query auditing allows).
- Count of old-version workers/jobs still running.
- Backfill progress, throughput, retries, and errors.
- Lock waits, transaction duration, replication lag, latency, and error rates.

Metrics need an owner, alert thresholds, and an observation window. Do not monitor API replicas alone; workers, reports, and external consumers may still depend on the old schema.

A mismatch query returning 0 at 10:00 does not prove columns stay synced if an old writer still runs at 10:01. Confirm concurrency control, monitor continuously, and re-verify after old versions have drained.

## 11. Spring Boot and CI/CD Integration

For multi-phase migrations, determine which process owns each step. A common pattern uses a dedicated migration job:

1. Build app artifact and changelog from the same revision.
2. Validate and review SQL.
3. Execute expand changeset via migration job.
4. Roll out bridge app.
5. Run checkpointed backfill job.
6. Run schema/data verification checks.
7. Roll out app reading the new structure.
8. Observe across a sufficient business cycle.
9. Approve and run contract changeset.

This pattern separates DDL/DML privileges from runtime users and controls migration timing. If the application runs Liquibase directly, ensure equivalent startup ordering and compatibility guarantees.

### 11.1. Same Artifact, Same Revision

The migration job and application release must share the same commit or versioned artifact bundle. If the job runs a newer changelog while the app rolls out an older image, the schema may be incompatible. Conversely, a new app might require a changeset that has not executed yet.

Record commit/changelog revision, image digest, Liquibase/JDBC version, target database/schema, migration job ID, executed changesets, verification results, and approvals.

### 11.2. Quality Gate

```mermaid
flowchart TD
    A["Build app + changelog"] --> B["Validate / test migration"]
    B --> C["Review SQL + approval"]
    C --> D["Expand job"]
    D --> E["Deploy bridge app"]
    E --> F["Backfill batches"]
    F --> G["Data assertions"]
    G --> H{"Pass?"}
    H -- "No" --> I["Halt switch, investigate"]
    H -- "Yes" --> J["Deploy new-read app, dual-write"]
    J --> K["Observe and verify consumers"]
    K --> L["Approve contract"]
    L --> M["Drop old structure"]
```

The pipeline should block contract if mismatches remain, old consumers persist, approvals are missing, or backup/recovery readiness is unverified. Never auto-drop columns simply because all API replicas are running the new version.

### 11.3. Multiple Environments

Passing the same changelog through dev/test/staging/production does not mean data and locking behave identically. Test on the matching DBMS/version, representative data scale/distribution, appropriate batch sizes, accurate contexts/labels, and dedicated production post-checks.

## 12. Compatibility Testing

| Test | Question |
|---|---|
| Old app + expanded schema | Does old app run when new column appears? |
| Bridge app + expanded schema | Does dual-write run in same transaction with accurate mapping? |
| Legacy data backfill | Are NULLs, duplicates, and outliers handled? |
| Concurrent writers + backfill | Are updates overwritten or missed? |
| New-read app + both columns | Does new read path return accurate results? |
| App rollback within window | Does old column still hold latest data? |
| Contract + new app | Are zero queries still needing old column? |
| Restore/recovery | Can recovery meet RPO/RTO? |

If production runs PostgreSQL, testing on H2 does not prove PostgreSQL DDL, locks, or SQL will behave the same way. Use the matching DBMS/version, especially with custom SQL or concurrent indexes.

Test data should include NULLs, maximum string lengths, rare statuses, FK relationships, concurrent updates, large historical datasets, and multiple tenants/partitions if applicable. Testing against an empty database only proves fresh install, not the upgrade path.

## 13. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Direct rename/drop | Old app errors during rolling deployment | Expand, bridge, switch, contract |
| Adding NOT NULL immediately | Existing data fails constraint | Nullable, backfill, verify, constraint |
| Backfilling while old writers run | Overwrites or misses new writes | Drain writers or versioned sync |
| Switching reads too early | Empty/wrong data served | Switch only after data gate |
| Stopping dual-write too early | Old app reads stale data | Keep through rollback window |
| Dropping column in same app release | Loses simple app rollback | Contract in a separate release |
| Rollback only recreates column | Old values unrecovered | Archive/backup/PITR |
| Giant single-transaction backfill | Long locks, huge logs | Batch/checkpoint/throttling |
| Comparing row counts only | Misses corrupted IDs | Reconcile by key/value |
| Using `runAlways` for retries | Repeated side effects | Idempotent job with checkpoints |
| Editing already-run changesets | Checksum/history mismatch | New changeset |
| Monitoring only APIs | Misses workers/reports | Inventory all consumers |
| Contracting after one mismatch=0 | Old writers may write again | Observe across full cycle |

## 14. Design Checklist

### Before Expand

- [ ] Goal and data mapping are clear.
- [ ] Inventory of apps, workers, batches, reports, and consumers exists.
- [ ] App/schema compatibility matrix is documented.
- [ ] DDL, locks, storage, and DBMS/version impacts are assessed.
- [ ] Expand changelog only adds structures.
- [ ] Old app tested against expanded schema.

### Before Backfill

- [ ] Bridge app deployed in proper sequence.
- [ ] Old writers drained or verified synchronization mechanism active.
- [ ] Batch key, checkpointing, retry, and throttling defined.
- [ ] Baseline, expected row counts, and mismatch queries prepared.
- [ ] Recovery source exists if transformation loses information.
- [ ] Monitoring and stop thresholds configured.

### Before Switch

- [ ] Zero rows missing new data within required scope.
- [ ] Key-based reconciliation and invariants pass.
- [ ] Dual-write operates stably.
- [ ] New app reads accurately on real DBMS.
- [ ] Rollback to bridge app viable within defined window.

### Before Contract

- [ ] Apps/workers/reports have stopped reading and writing old structures.
- [ ] Sufficient cycles of infrequent jobs have passed.
- [ ] Old rollback window intentionally closed.
- [ ] Backup/recovery verified and approved.
- [ ] Contract preconditions and post-checks reviewed.
- [ ] Runbook exists if contract fails or hidden dependencies surface.

### After Contract

- [ ] Schema contains only the new structures per design.
- [ ] Applications, workers, and downstream systems healthy.
- [ ] Zero query errors referencing old columns.
- [ ] Metrics/latency stable.
- [ ] Changelog/history reconciled.
- [ ] Archives retained/purged per approved retention policy.

## 15. Practice Exercise: Replacing an Email Column

**Context:** Table `app.customers` has `email_address`. The system wants to migrate to `contact_email` normalized to lowercase. The API runs six replicas, alongside an email worker and a nightly report.

This is not merely a column rename. Lowercasing can lose original casing and create duplicates under a unique constraint. Email semantics, auditing, and retention must be decided before migrating.

Phase design:

1. **Expand:** add nullable `contact_email`, keep `email_address`.
2. **Bridge:** new app reads old column and writes both; confirm worker/report compatibility.
3. **Backfill:** once old writers drain or safe sync is active, copy and normalize per approved rules.
4. **Verify:** check NULLs, format, uniqueness, and conflicts.
5. **Switch:** app and worker read `contact_email`, dual-writing during rollback window.
6. **Observe:** wait for nightly report and related jobs to run successfully.
7. **Stop old write:** once rollback window expires and zero old consumers remain.
8. **Contract:** drop `email_address` via separate changeset after approval.

Review questions:

- Are two emails differing only in case considered the same address?
- Will normalization create duplicates?
- Must original source values be retained for audit?
- Which column do workers and reports read?
- Has the nightly report completed within the observation window?
- Can an app rollback read the old column after data normalization?
- Does a unique constraint or index need rebuilding/updating?

Only contract once mapping is approved, backfill and reconciliation pass, consumers have switched, the rollback window is closed, and the recovery plan is ready.

## 16. Self-Check Questions

1. Why should a column not be renamed in the same deployment as the new app?
2. How does expand differ from contract in compatibility impact?
3. Why does a bridge release typically dual-write?
4. What bugs can occur if old writers remain active during backfill?
5. When is it safe to switch the read path?
6. Why keep dual-writing during the rollback window?
7. How can rolling back an add-column changeset lose new data?
8. Why does contract require a separate release?
9. When should backfill use a dedicated job?
10. Why do matching total row counts not prove two columns are synchronized?
11. Which consumers can be overlooked beyond API replicas?
12. Why must testing use the matching DBMS/version?
13. When is a forward-fix better than a rollback?
14. How long must you observe before dropping old structures?

## 17. Key Takeaways

- Expand-contract splits breaking changes into phases so old and new apps run concurrently.
- Add new structures first; retain old structures until all consumers have migrated.
- Build an app/schema compatibility matrix and define the rollback window.
- Bridge releases can dual-write; control atomicity, concurrency, and sync failures.
- Drain old writers or use triggers/CDC/versioning before backfill to prevent race conditions.
- Large backfills require batching, checkpointing, retries, throttling, and key-based verification.
- Switch read paths only when new data is complete and invariants pass.
- Maintain dual-write while app rollback to the bridge version may be needed.
- Contract breaks simple rollback paths; it requires approvals and a recovery plan.
- Liquibase manages schema changesets; dedicated jobs can manage large data migrations.
- Never edit already-deployed changesets; use new changesets for subsequent steps.
- Test on matching DBMS/versions with realistic legacy data and concurrent app versions.
- Monitor APIs, workers, batches, reports, CDC, and external consumers.
- Never treat a single zero-mismatch check as sufficient proof to drop old structures.

**Conclusion:** Expand-contract enables incremental, phase-verified schema evolution while maintaining compatibility during rolling deployments. Liquibase manages changeset history for expand and contract steps; bridge applications, controlled backfills, data assertions, monitoring, and CI/CD determine whether the transition succeeds safely. Only drop old structures after proving all consumers use the new structures, explicitly closing the rollback window, and securing an approved recovery plan.
