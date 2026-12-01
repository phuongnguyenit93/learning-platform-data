# Implementing Structural Changes with Expand-Contract

Changing a database structure in a system actively serving users is a coordinated process across schema, data, and application versions. A seemingly simple operation such as renaming a column, splitting a table, changing a data type, or adding a constraint can break replicas still running old code while a rolling deployment is in progress.

The **expand-contract** strategy splits an incompatible change into multiple small steps, each keeping the database functional for all running application versions. First, expand the schema to support both old and new structures; next, roll out compatible application code, transform data, and gradually shift read/write paths; finally, remove the old structure once no consumers remain.

With Liquibase, each phase is recorded as a new changeset, immutable once deployed and independently verifiable. Phasing reduces risk while multiple application replicas are running concurrently, preserves opportunities for application rollback, and enables data verification before any destructive operation.

This lesson belongs to the **Hands-on Practice** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson practices renaming a column using expand-contract, from designing a compatibility matrix, authoring changesets, dual-writing, batched backfilling, and verifying invariants to contracting and recovery.

## 1. Practice Problem: Renaming a Column Used by Multiple Versions

Suppose the `customer` table has a `full_name` column. Multiple application versions currently read and write this column. A new release wants to use `display_name` because the new name better reflects business semantics.

A direct rename:

~~~sql
ALTER TABLE customer RENAME COLUMN full_name TO display_name;
~~~

can immediately break older replicas because they still query `full_name`. When a rolling deployment replaces only a few replicas at a time, both old and new code access the database concurrently during the rollout window.

We will use the following phases:

1. Expand: add `display_name`, keep `full_name`.
2. Compatibility release: application writes both columns, continues reading `full_name`.
3. Backfill: copy historical data into `display_name`.
4. Switch read: application reads `display_name`, continues dual-writing.
5. Relax old constraint: drop the NOT NULL constraint on `full_name` before the new version stops writing it.
6. New-only release: application reads and writes only `display_name`.
7. Contract: drop `full_name` after no consumers remain and the rollback window has closed.

Not every project requires exactly seven phases. The number of steps depends on application compatibility, data volume, the DBMS, and how long rollback capability must be preserved.

## 2. Understanding Application States During Transition

Let us label the application versions:

- **V1:** reads/writes only `full_name`.
- **V2:** reads `full_name`, writes both `full_name` and `display_name`.
- **V3:** reads `display_name`, writes both columns.
- **V4:** reads/writes only `display_name`.

Compatibility matrix:

| Schema | V1 | V2 | V3 | V4 |
|---|---|---|---|---|
| Only `full_name` | Yes | No | No | No |
| Both present, `display_name` nullable | Yes | Yes | Yes | Yes |
| Both present, `display_name` populated and NOT NULL | No unless compatible default/trigger exists | Yes | Yes | Yes |
| `full_name` made nullable | Possibly | Yes | Yes | Yes |
| `full_name` dropped | No | No | No | Yes |

Entries marked "Possibly" must be verified against how the application accesses columns. V1 may continue working after adding new columns and constraints if the old column remains unchanged. Once `full_name` is dropped, however, V1/V2/V3 versions referencing the old column are no longer compatible.

**Never contract while any application version or worker still depends on the old structure.** Account for scheduled jobs, message consumers, ETL batches, reports, admin scripts, and other services.

## 3. Safety Rules Before Starting

Before authoring changesets, identify:

- Exact database name, schema, and DBMS.
- Table/columns being changed and all consumers.
- Currently running application versions and rollback targets.
- Row count, table size, and write rate.
- Primary key used for batch chunking.
- Indexes supporting backfill queries.
- Related constraints and foreign keys.
- Transactional DDL capabilities of the DBMS.
- Acceptable lock/downtime budgets.
- How to observe and verify data after each phase.

Keep an immutable changelog artifact per release. Do not edit executed changesets to adjust a migration; add new changesets instead. Use Liquibase history and checksums to trace every step.

For large tables, do not place a multi-million-row UPDATE inside a changeset running in one long transaction without assessment. Backfills can run as separate resumable jobs, while Liquibase manages schema changes and milestone markers.

## 4. Phase 1 — Expand Schema

Add the new column as nullable. Do not drop or rename the old column.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 100-expand-customer-display-name
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: display_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: true
~~~

Master changelog includes this file:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/100-expand-customer-display-name.yaml
      relativeToChangelogFile: true
~~~

Filenames are illustrative; follow your project's changelog conventions.

After running the migration:

- `full_name` still exists.
- `display_name` exists and allows NULL.
- V1 replicas can still query the old column.
- No data has been deleted.
- Rolling the application back to V1 remains feasible.

Do not add NOT NULL right when creating the new column if older replicas do not yet write to it. Inserts from V1 will omit `display_name` and fail.

### 4.1. Choosing Data Type and Default

The type of `display_name` must accommodate existing data and business requirements. Do not pick `VARCHAR(100)` if `full_name` can hold 180 characters. Check collation, Unicode support, indexes, and DBMS limits.

Avoid adding heavy defaults on large tables without understanding DBMS/version behavior. Some engines optimize constant defaults, while certain operations rewrite the table or acquire significant locks. Measure on the production DBMS version.

## 5. Phase 2 — Deploy Dual-Write Compatibility Version

V2 continues reading `full_name`, while writes update both columns:

~~~java
public void updateCustomerName(long id, String name) {
    jdbcTemplate.update(
        """
        UPDATE customer
        SET full_name = ?, display_name = ?
        WHERE id = ?
        """,
        name, name, id
    );
}
~~~

This illustrates SQL/JDBC. With JPA, ORM, or a repository layer, ensure both properties are written within the same appropriate transaction.

During the rolling deployment, V1 and V2 may coexist:

- V1 writes only `full_name`.
- V2 writes both `full_name` and `display_name`.
- Both still read `full_name`.

During this window, `display_name` may be incomplete because V1 continues inserting/updating rows without populating the new column. That is temporarily acceptable because the read path has not switched yet.

Once all V1 instances are replaced, verify no old writers remain. Do not check only the main deployment's pod count; inspect workers, consumers, and background jobs.

## 6. Verifying No Old Writers Remain

Before the final backfill, prove that every process writing to `customer` supports dual-write.

Evidence can include:

- All service replicas are running V2 or newer images.
- No old pods remain in terminating state or rollout history capable of serving traffic.
- Workers and batch jobs have been upgraded.
- Queue consumers have moved to compatible versions.
- No external scripts or other services write only `full_name`.
- Logs/version telemetry show zero V1 writers over the observation window.

If even one old writer remains, the backfill may finish only for `display_name` to become missing or stale again afterward. Where controlling every writer is impossible, a temporary sync mechanism such as a reviewed DBMS trigger may be needed, though triggers should not be added just to avoid establishing ownership.

## 7. Phase 3 — Backfill Legacy Data into the New Column

Once all writers dual-write, backfill remaining missing rows:

~~~sql
UPDATE customer
SET display_name = full_name
WHERE display_name IS NULL
  AND full_name IS NOT NULL;
~~~

For small tables, the statement above may work after measuring and testing on an equivalent database. For large tables, split into batches by primary key to bound transaction size and locking.

Example PostgreSQL batch:

~~~sql
WITH batch AS (
    SELECT id
    FROM customer
    WHERE display_name IS NULL
      AND full_name IS NOT NULL
    ORDER BY id
    LIMIT 5000
)
UPDATE customer c
SET display_name = c.full_name
FROM batch b
WHERE c.id = b.id;
~~~

This is a single batch, not a complete loop. The backfill worker must iterate safely until no matching rows remain, track progress, and support resumption. Batch syntax must be adapted per DBMS.

### 7.1. Safety Conditions for Backfilling

- Update only rows lacking `display_name` if that is the agreed rule.
- Do not overwrite newer `display_name` values written by the application.
- Paginate using a stable primary key.
- Choose batch size based on load, locks, and replication lag.
- Maintain a checkpoint or cursor to resume after failures.
- Enforce timeouts and stop controls.
- Monitor rows updated, batch duration, and errors.
- Verify data both during and after execution.

Avoid increasing `OFFSET` on a continually changing table, as it can skip or revisit rows. Keyset pagination over the primary key is much easier to control.

### 7.2. Concurrency Between Backfill and Application Writes

V2 dual-writes both columns in the same transaction. If the backfill only updates when `display_name IS NULL`, a request that already wrote `display_name` will not be overwritten by the backfill.

However, if the application updates the two columns non-atomically or an external non-V2 writer exists, divergence can occur. Establish the authoritative source during this phase and ensure all writers follow the same rule.

## 8. Phase 4 — Verify Data Before Switching the Read Path

Do not switch the application to read `display_name` just because the backfill job reported completion. Verify invariants:

~~~sql
SELECT COUNT(*) AS missing_new_name
FROM customer
WHERE display_name IS NULL
  AND full_name IS NOT NULL;
~~~

Check discrepancies:

~~~sql
SELECT COUNT(*) AS different_names
FROM customer
WHERE display_name IS DISTINCT FROM full_name;
~~~

Support for `IS DISTINCT FROM` varies by DBMS; on other engines, use an equivalent null-safe comparison expression.

If business rules allow `full_name` to be NULL, define the rule for those rows. Either `display_name` stays NULL as well, or it is derived from another field. Never enforce NOT NULL until every edge case is resolved.

Beyond counts, sample and inspect edge cases:

- Names with Unicode diacritics.
- Strings near the maximum length limit.
- Empty strings or whitespace-only strings.
- NULL values.
- Rows updated concurrently during backfill.
- New rows inserted after V2 deployed.

Store verification results alongside the release and target metadata.

## 9. Using Preconditions to Guard Transition Steps

Before applying constraints or contracting, use `sqlCheck` to halt if non-conforming rows remain:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 120-require-customer-display-name
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer
              WHERE display_name IS NULL
                AND full_name IS NOT NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: display_name
            columnDataType: VARCHAR(200)
~~~

This example enforces a rule assuming every non-null `full_name` must have a `display_name`. On large tables, `COUNT(*)` can be expensive; check the execution plan and consider an `EXISTS` check if you only need to detect any violation.

Preconditions guard state at the moment Liquibase evaluates them. If an uncompliant writer exists, data can still change immediately after the check. Coordinate with application rollouts and re-verify after applying the constraint.

Never change `onFail` to `MARK_RAN` just to let the pipeline proceed. If invariants fail, stop and fix the data.

## 10. Phase 5 — Switch the Read Path to the New Column

V3 reads `display_name` while continuing to dual-write both columns:

~~~java
public CustomerView findCustomer(long id) {
    return jdbcTemplate.queryForObject(
        """
        SELECT id, display_name
        FROM customer
        WHERE id = ?
        """,
        (rs, rowNum) -> new CustomerView(
            rs.getLong("id"),
            rs.getString("display_name")
        ),
        id
    );
}
~~~

During the V2/V3 rolling deployment:

- V2 reads `full_name` and writes both.
- V3 reads `display_name` and writes both.
- Both versions operate cleanly on the schema containing both columns.
- Rolling back to V2 remains viable because `full_name` continues to be updated.

Once all readers have switched to `display_name` and data is verified, plan to retire `full_name`. Do not drop the column yet if the rollback window still requires supporting V2.

## 11. Phase 6 — Relax Constraints on the Old Column

If `full_name` is NOT NULL, V4 writing only `display_name` will fail on inserts because `full_name` is omitted. Before deploying the new-only writer, relax the old constraint or provide an appropriate default/compatibility mechanism.

Liquibase example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 130-relax-old-full-name
      author: database-team
      changes:
        - dropNotNullConstraint:
            tableName: customer
            columnName: full_name
            columnDataType: VARCHAR(200)
~~~

This schema change is usually compatible with V2/V3 because those versions still write `full_name`. Check your DBMS and live constraints before executing.

Do not drop the old column in this step. Only remove the mandatory constraint so the next application version can stop writing it.

## 12. Phase 7 — Deploy New-Only Application Version

V4 reads and writes `display_name`. During the rolling deployment, V3 and V4 may coexist:

- V3 reads `display_name` and writes both `full_name` and `display_name`.
- V4 reads/writes `display_name`.
- V3 and V4 both operate on the schema with both columns, where `full_name` is now nullable.

Once V4 finishes rolling out:

- Confirm no V1/V2/V3 replicas or old workers remain.
- Check telemetry to confirm no queries reference `full_name`.
- Check scheduled jobs, reporting, ETL, and scripts.
- Clarify the rollback window: rolling back to V3 works since V3 reads `display_name`; rolling back to V2 (which reads `full_name`) may hit stale data once V4 writes only the new column.

Therefore, explicitly document supported rollback targets. If rolling back to V2 must remain possible, keep dual-writing or maintain a sync mechanism until that rollback window closes.

## 13. Phase 8 — Contract: Remove the Old Column

Only after all consumers have stopped using `full_name` and the rollback window has elapsed should you create the column-removal changeset:

A database precondition can verify the old column still exists before dropping it. However, database catalogs only describe schema state; they cannot prove no application, worker, or script is still reading the column. Evidence of zero remaining consumers must be enforced by pipeline/deployment gates before running contract. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 150-contract-drop-full-name
      author: database-team
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: customer
            columnName: full_name
      changes:
        - dropColumn:
            tableName: customer
            columnName: full_name
~~~

The `columnExists` precondition only avoids an error if the column is already missing; it does not replace approvals/gates confirming all consumers have migrated. Never use `MARK_RAN` to mask an invalid contract state.

## 14. Why Not Use renameColumn in One Step?

Liquibase provides the `renameColumn` change type. It fits when the database can be converted inside a maintenance window, no older application versions remain connected, or cutover is tightly controlled.

In a rolling deployment, a direct `renameColumn` can break older app instances the moment DDL finishes. Expand-contract retains both columns during transition so multiple application versions can coexist.

Expand-contract is not always necessary. For internal tables without active consumers, offline environments, or changes with approved downtime, a direct rename changeset can be simpler and more appropriate. Base the decision on compatibility and availability requirements.

## 15. Managing Changesets and Checksums Across Releases

Each phase requires a new changeset:

| Phase | Illustrative Changeset |
|---|---|
| Expand | 100-expand-customer-display-name |
| New constraint | 120-require-customer-display-name |
| Relax old constraint | 130-relax-old-full-name |
| Contract | 150-contract-drop-full-name |

Executed changesets must be treated as immutable. Do not edit ID, author, contents, or path after release to alter how past migrations behave. To fix logic, author a new changeset or a reviewed repair procedure.

DATABASECHANGELOG shows which changesets are recorded on each target. Inspect history before rolling out each release, especially when staging and production may sit at different phases.

A checksum mismatch is a signal to investigate. Never clear history or run `clear-checksums` just to push a pipeline through.

## 16. Rollback by Phase

Application rollback and database rollback are separate operations.

| Phase | Application Rollback | Schema Rollback |
|---|---|---|
| After expand | Back to V1 is usually safe | Can drop new column if no data/consumers depend on it |
| After V2 dual-write | Back to V1 may be safe if `full_name` remains accurate | Do not drop new column while V2 is running |
| After backfill | Back to V2/V1 may work if `full_name` is still accurate | Dropping new column loses new data without reconciliation |
| After V3 read-new/dual-write | Back to V2 works since both columns stay in sync | Keep both columns during rollback window |
| After V4 new-only | Back to V3 works since V3 reads `display_name`; V2 may be unsafe | Do not drop `display_name`; `full_name` may be stale |
| After contract | Cannot roll back to versions accessing `full_name` | Requires forward-fix or restore if truly needed |

Never assume a Liquibase rollback automatically restores dual-column synchronization. If a rollback drops `display_name` after V4 has written new data, information is lost. Keep the expanded schema long enough and clearly define supported application rollback versions.

## 17. Testing Expand-Contract on Fresh and Existing Databases

A test suite should cover:

**Fresh install:** run the full changelog from an empty database, verifying final schema and history.

**Upgrade:** initialize the previous release schema, seed legacy data, then run each new phase.

**Mixed-version compatibility:** run V1/V2 or V2/V3 concurrently against the expanded schema, verifying inserts/updates do not lose data.

**Backfill:** test data with NULLs, Unicode, long strings, concurrent updates, and newly inserted rows.

**Contract gate:** prove the pipeline halts if old consumers have not been confirmed retired.

**Rollback:** roll back the application at each phase and verify required data remains intact.

Use Testcontainers with the exact production DBMS to test DDL, transactions, constraints, and batching. H2 works for fast logic checks, but does not replace real DBMS integration tests.

## 18. Observing and Operating Each Phase

Each release should capture:

- Release ID, image version, and changelog artifact.
- Target database/schema.
- Executed and pending changesets.
- DATABASECHANGELOGLOCK state.
- Migration duration and backfill duration.
- Rows processed, remaining, and failed.
- Invariant results: missing values, mismatch counts.
- Replica counts by version.
- Consumers/workers still touching the old column.
- Rollback window status and contract approval.

Never start contract based solely on web replica counts. A legacy nightly batch job can still query the column you plan to drop.

## 19. Hands-on Exercise: Renaming full_name to display_name

Perform this on a lab database or Testcontainers. Do not use production.

### Step 1 — Create the Old Schema

Create `customer` with `id` and `full_name NOT NULL`. Seed representative data including Unicode, long names, and edge cases.

### Step 2 — Run the Expand Changeset

Add nullable `display_name`. Verify `full_name` remains and V1 still performs SELECT/INSERT/UPDATE using the old schema.

### Step 3 — Deploy V2 Dual-Write

Update code to write both columns while still reading `full_name`. Run concurrent V1/V2 tests and observe data differences.

### Step 4 — Stop V1 and Backfill

Confirm no V1 writers remain. Run batched backfill for rows where `display_name` is NULL. Record checkpoints and updated row counts.

### Step 5 — Verify Invariants

Check missing count, mismatch count, valid NULL handling, and Unicode/length cases. Run the precondition before adding NOT NULL to `display_name` if required by business rules.

### Step 6 — Deploy V3 Read-New/Dual-Write

Switch the read path to `display_name` while still writing both columns. Roll out replica by replica and verify V2/V3 coexistence.

### Step 7 — Relax the Old Column

Use a `dropNotNullConstraint` changeset on `full_name` before V4 stops writing it. Test new inserts from V4 in the lab database.

### Step 8 — Deploy V4 New-Only

Switch the application to read/write only `display_name`. Monitor for any remaining queries referencing `full_name`. Test rolling back to V3 and verify behavior.

### Step 9 — Simulate the Contract Gate

Keep a lab worker reading `full_name`. Confirm the contract pipeline is blocked. After stopping the worker and closing the rollback window, allow contract.

### Step 10 — Drop the Old Column

Run the `dropColumn` changeset on the lab database. Verify schema, `display_name` data, and DATABASECHANGELOG. Test both fresh install and upgrade from the earlier release.

### Step 11 — Document Results

Record releases, changesets, app versions, replica counts, backfill counts, invariant outcomes, rollback tests, and proof of zero remaining legacy consumers.

Completion criteria: the learner can explain every phase, prove safe coexistence across versions, ensure backfill does not overwrite newer writes, preserve application rollback within the defined window, and execute contract only after old consumers are gone.

## 20. Pre-Execution Checklist for Expand-Contract

| Question | Required Evidence |
|---|---|
| Identified all consumers of the old structure? | Inventory of services, workers, batches, reports |
| Compatibility matrix exists per version? | V1/V2/V3/V4 tested against schema |
| Does expand preserve the old structure? | Changeset only adds new structures |
| Are new column nullability/defaults safe? | DDL reviewed for target DBMS |
| Is dual-write atomic? | Transactions and integration tests |
| All old writers stopped before final backfill? | Replica/worker telemetry |
| Is backfill batched and resumable? | Checkpoints, batch size, timeouts |
| Does backfill avoid overwriting new values? | Predicates and concurrency tests |
| Are invariants defined to verify data? | Missing/mismatch/null assertions |
| Is precondition cost acceptable? | Execution plans and benchmarks |
| Read path switches only after data passes checks? | Gates and post-checks |
| Old constraint relaxed before new-only writes? | Separate changeset and insert tests |
| Rollback window and supported versions documented? | Release policy |
| Zero old consumers remaining before contract? | Telemetry, code search, owner approval |
| Is contract a new, immutable changeset? | Liquibase history/checksum |
| Rollback/restore/forward-fix tested? | Lab/backup test results |
| Do fresh install and upgrade both pass? | Testcontainers or real DBMS tests |

**Final Principle:** Expand-contract turns a breaking change into a sequence of verifiable steps. Expand the schema first, deploy dual-write code, retire old writers, backfill and verify data, switch the read path, relax old constraints before stopping writes to the old column, and contract only after every consumer and rollback window has ended. Liquibase records each step via new changesets; the pipeline is responsible for checking application versions, data invariants, and consumers before permitting destructive steps. Remove old structures only when clear evidence confirms nothing still depends on them.
