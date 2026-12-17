# Schema Changes, Data Changes, and Application Compatibility

A running course management system may serve thousands of students while the engineering team needs to add features, update business rules, and evolve data structures. A seemingly simple change—renaming a column, adding a mandatory field, or changing a data type—can immediately break running application versions when they issue queries.

**Database changes must be coordinated with the application lifecycle.** During deployment, multiple application versions may run simultaneously: new instances are up, old instances have not stopped yet, background workers are still running, and reports may rely on specific schemas. A safe change must keep all supported versions able to understand the data structure throughout the transition.

This lesson belongs to the **Data Lifecycle** chapter of the DATABASE_FUNDAMENTALS module. It uses PostgreSQL as the primary example while noting differences across DBMSs. The focus is distinguishing schema changes from data changes, evaluating compatibility between applications and schemas, and rolling out changes in testable, recoverable steps.

After this lesson, you will be able to:

- Distinguish schema migrations, data migrations, and application logic changes.
- Explain backward compatibility, forward compatibility, and bidirectional compatibility.
- Plan changes when old and new application versions run concurrently.
- Apply the expand-and-contract strategy for zero-downtime rollouts.
- Add columns, rename fields, change data types, and add constraints in multiple phases.
- Backfill data in batches, safely re-runnable, with progress tracking.
- Choose when to build indexes, validate constraints, and drop old structures.
- Understand DDL impact, table locks, transactions, and DBMS differences.
- Design versioned, tested migrations with rollback or roll-forward plans.
- Coordinate application deployments, migrations, workers, reports, and other consumers.

## 1. Three Types of Changes to Distinguish

A single release often involves multiple kinds of changes. Separate them before planning.

### 1.1. Schema Migration

Schema defines structure and data rules, for example:

- Creating, altering, or dropping tables.
- Adding, renaming, or dropping columns.
- Changing data types.
- Creating or dropping indexes.
- Adding primary keys, foreign keys, UNIQUE, or CHECK constraints.
- Creating views, sequences, functions, triggers.
- Changing object ownership or permissions.

These changes typically use DDL such as CREATE, ALTER, and DROP.

### 1.2. Data Migration

Data migration transforms stored rows to match a new model or new business rules:

- Populating values for a new column.
- Standardizing status codes.
- Splitting one field into multiple fields.
- Merging duplicate values.
- Moving data to a new table.
- Creating reference keys for historical data.
- Removing data no longer valid per policy.

These operations typically use DML such as INSERT, UPDATE, and DELETE, or a migration program reading and writing data in batches.

### 1.3. Application Change

The application must know how to read and write against the new schema:

- Renaming attributes in models/ORMs.
- Updating SQL queries.
- Switching to a new column or table.
- Dual-writing to both structures during transition.
- Updating how statuses or defaults are interpreted.
- Stopping usage of legacy fields.

A schema migration can succeed yet the application still fails if source code is not updated. Conversely, a new application deployed before the schema is ready can encounter missing column or permission errors.

### Comparison Table

| Change Type | Example | Question to Answer |
|---|---|---|
| Schema | Add `display_name` column. | Is the new structure compatible with old code? |
| Data | Populate `display_name` from `full_name`. | Has existing data been converted accurately and completely? |
| Application | Switch queries to `display_name`. | Can the new version run against the schema during transition? |

All three changes are closely coupled, yet do not have to deploy at the same instant or within one transaction.

## 2. Compatibility Between Application and Schema

Let S1 denote the old schema and S2 the new schema; let A1 denote the old application and A2 the new application.

A rolling deployment can produce these combinations:

| Application | Schema | Assessment |
|---|---|---|
| A1 | S1 | Pre-change baseline, currently running. |
| A1 | S2 | Must verify backward compatibility: does new schema still support old code? |
| A2 | S1 | Must verify forward compatibility: can new code run before schema expands? |
| A2 | S2 | Target state after rollout finishes. |

Not every change needs to support all four combinations. However, during a rolling deployment, A1 and A2 coexist; therefore, A1/S2 and A2/S2 normally must be guaranteed. If the application deploys before the migration, A2/S1 can also appear.

### Backward Compatibility

The new schema still supports the old application.

Example: adding a new nullable column without deleting or renaming old columns. The old application continues reading/writing old columns; the new schema preserves them.

### Forward Compatibility

The new application can operate with the old schema or an incomplete schema change.

Example: the new application temporarily falls back to reading the old column if the new column has not been backfilled yet.

### Bidirectional Compatibility

During a transition period, both application and schema may need to support old and new representations simultaneously. This is usually a transitional goal of a multi-step migration, not the final end state.

**Never assume schema changes are atomic with application deployments.** In systems with multiple instances, workers, scheduled jobs, or replicas, each component switches versions at different times.

## 3. Breaking vs. Additive Changes

A useful classification is whether a change breaks currently running code's ability to perform existing operations.

| Change | Typical Compatibility Risk | Reason |
|---|---|---|
| Add nullable column | Low | Existing queries usually ignore the new column. |
| Add new table | Low | Existing objects remain intact. |
| Add index | Usually low logically | Can affect I/O, locks, and performance while building. |
| Add unvalidated CHECK/FK | Can be compatible | Existing data is not checked yet; new writes must comply. |
| Add NOT NULL column without default | High | Existing rows and old INSERTs may fail to supply it. |
| Rename column | High | Old SQL referencing the old name fails. |
| Drop column | High | Apps, reports, or jobs still using the column fail. |
| Change data type | Medium to high | May require casting, lose data, rewrite table, or break driver mapping. |
| Narrow length/precision | High | Existing or incoming data may not fit. |
| Add UNIQUE | High if duplicates exist | Migration may fail or block writes. |
| Change status code meaning | High semantically | SQL still runs, yet apps misinterpret data. |

Compatibility is more than "whether SQL runs." Applications must also interpret data semantics, null rules, units, timezones, and business states accurately.

## 4. The Expand-and-Contract Strategy

**Expand-and-contract** rolls out changes in two major phase groups:

- **Expand:** additively extend the schema while keeping old structures intact so running versions continue operating.
- **Contract:** once applications and data have fully moved to the new structure, remove old structures.

Between the two phases, backfilling, verification, and an observation window may be needed to confirm no legacy consumers remain.

Overview diagram:

```mermaid
flowchart TD
    A["Schema S1 + application A1"]
    B["Expand: add new structure, keep old structure"]
    C["Deploy application compatible with both structures"]
    D["Backfill and verify data"]
    E["Switch reads to new structure"]
    F["Stop writing and using old structure"]
    G["Contract: drop old structure in a later release"]
    H["Schema S2 + new application"]
    A --> B --> C --> D --> E --> F --> G --> H
```

Advantages:

- Enables step-by-step rollout.
- Reduces risk of old applications hitting missing columns or tables.
- Provides time to verify converted data.
- Allows rolling back to the old application version while old structures remain.
- Makes it easier to split large DDL and backfill work.

Trade-offs:

- Temporarily requires maintaining two data representations.
- Application code can be slightly more complex during transition.
- Requires tracking backfill progress and legacy consumers.
- Requires clear exit criteria before contracting.

## 5. End-to-End Example: Changing full_name to display_name

Suppose the students table currently is:

```sql
CREATE TABLE app.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);
```

Application A1 reads and writes `full_name`. New requirements call for using `display_name`.

**Do not rename the column directly while A1 is still running.** Running `ALTER TABLE RENAME COLUMN` causes old SQL to reference a non-existent name.

Instead, split into phases.

### Phase 1 — Expand Schema

Add the new column as nullable:

```sql
ALTER TABLE app.students
ADD COLUMN display_name VARCHAR(200);
```

A1 continues reading and writing `full_name`. The new schema has both columns.

### Phase 2 — Deploy Bridge Application

A2 is designed to work with both columns:

- When writing student records, update both `full_name` and `display_name` in the same transaction.
- Initially, keep reading `full_name` or fall back to it if `display_name` is not populated yet.
- Do not remove or stop updating the old column yet.

While A1 and A2 coexist, A1 writes only `full_name`. Therefore, plan how to handle rows updated by A1 during rollout: wait for all A1 instances to drain before backfilling, or use a temporary database synchronization mechanism. Never assume a single backfill pass suffices while writers updating only the old column remain active.

### Phase 3 — Backfill

Once old writers are drained, or temporary sync is deployed and tested, copy existing data:

```sql
UPDATE app.students
SET display_name = full_name
WHERE display_name IS NULL;
```

For large tables, do not run one massive UPDATE if it creates an overly long transaction, heavy WAL, or locks impacting workloads. Backfill in batches and make it resumable after interruption.

### Phase 4 — Switch Reads

Once data is backfilled and verified, A3 can read `display_name`. During transition, keep writing both columns so older versions or un-migrated reports keep working.

### Phase 5 — Contract

Only when no application, report, worker, ETL, or consumer reads/writes `full_name`, drop the old column in a separate migration:

```sql
ALTER TABLE app.students
DROP COLUMN full_name;
```

This is a breaking operation. Never bundle it into the initial release that adds `display_name`.

## 6. Rolling Deployments and Concurrent Application Versions

In a rolling deployment, the platform replaces old instances with new ones sequentially. For a period, both versions serve requests simultaneously.

Example:

```text
Time T1: API-A1, API-A1, API-A1
Time T2: API-A2, API-A1, API-A1
Time T3: API-A2, API-A2, API-A1
Time T4: API-A2, API-A2, API-A2
```

If the schema renames or drops a column right at T2, the two remaining A1 instances will fail.

Before deploying, inventory all consumers:

- API servers.
- Background workers and schedulers.
- Scheduled cron jobs.
- Administrative tools.
- Reports and BI dashboards.
- ETL/ELT and data pipelines.
- CDC or logical replication consumers.
- Mobile/desktop apps that may stay on older versions longer.
- Partner services or external integrations.

A table can be contracted only once **every supported consumer** has migrated or has compatibility handling.

## 7. Safe Deployment Order

A common sequence:

1. Deploy expand migration adding compatible columns/tables/indexes.
2. Verify the new schema is ready on the target database.
3. Deploy application version capable of working with both old and new structures.
4. Drain old instances or enable sync for legacy writers.
5. Run backfill and verify data.
6. Switch application to read the new structure.
7. Monitor errors, metrics, and consumers still using old structures.
8. Stop writing to the old structure.
9. Wait a safe observation window covering scheduled jobs, caches, and consumers.
10. Deploy contract migration to remove old structures.

Some cases require reordering, yet build a compatibility matrix before doing so. Never run breaking migrations before knowing which application versions remain connected.

## 8. Adding New Columns and Default Values

Adding a column is common, yet three cases behave differently:

- Nullable column without default.
- Column with default.
- NOT NULL column.

### 8.1. Adding a Nullable Column

```sql
ALTER TABLE app.courses
ADD COLUMN visibility VARCHAR(20);
```

Old INSERTs omitting the new column continue working because the new value defaults to NULL. However, applications must tolerate NULL when reading older rows.

### 8.2. Adding a Default

```sql
ALTER TABLE app.courses
ADD COLUMN visibility VARCHAR(20) DEFAULT 'public';
```

The default applies when INSERT omits the column; it does not mean all clients are aware of the new field.

Since PostgreSQL 11, adding a column with a non-volatile default typically avoids rewriting the entire table by storing the default in metadata. Volatile defaults or behaviors in older versions/other DBMSs may trigger full table rewrites or heavy costs. Check your exact version and test on production-sized datasets.

### 8.3. Adding a NOT NULL Column

If a table already holds data, you cannot arbitrarily add a NOT NULL column without ensuring every row has a valid value.

A safe workflow is usually:

1. Add the column as nullable.
2. Update the application to write the new value.
3. Backfill existing rows.
4. Verify no NULLs remain.
5. Add and validate constraint.
6. Alter the column to NOT NULL if appropriate.

Verification example:

```sql
SELECT count(*) AS missing_visibility
FROM app.courses
WHERE visibility IS NULL;
```

Switch to NOT NULL only after the count reaches 0 and all active writers supply a value.

## 9. Batched Data Backfills

Backfilling populates or transforms existing data to satisfy a new schema.

For large tables, split into batches:

- Process a bounded number of rows per batch.
- Commit after each batch.
- Save checkpoints or use predicates identifying unprocessed rows.
- Be safely re-runnable without producing wrong results.
- Rate-limit to avoid saturating I/O and CPU.
- Track processed row counts, errors, and per-batch duration.

Example `students` table with primary key `student_id`. Update batches by ID:

```sql
WITH batch AS (
    SELECT student_id
    FROM app.students
    WHERE display_name IS NULL
      AND full_name IS NOT NULL
    ORDER BY student_id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE app.students AS s
SET display_name = s.full_name
FROM batch
WHERE s.student_id = batch.student_id;
```

The application/job loops this statement in separate transactions until no matching rows remain. `SKIP LOCKED` helps when multiple workers run concurrently, though it can skip locked rows; the job must keep running to catch remaining rows.

The condition `display_name IS NULL` makes the example repeatable, yet applies only if NULL unambiguously means "not yet backfilled." If NULL is a valid business value, use a dedicated migration status column or checkpoint.

### Why Avoid Giant Transactions?

A single transaction updating millions of records can:

- Hold row/table locks longer than necessary.
- Generate heavy WAL and increase replication lag.
- Increase vacuum pressure from dead row versions.
- Cause very slow rollbacks on failure.
- Contend with application queries.
- Pin transaction IDs and snapshots open for too long.

Small batches reduce per-transaction scope and allow pausing/resuming. Tune batch size against real workload measurements; no single number fits every system.

## 10. Syncing Writes During Transition

When data exists in both old and new columns, define the source of truth and synchronization rules.

Three common patterns:

### Approach A — Application Dual-Write

The new application writes both columns in the same transaction:

```sql
UPDATE app.students
SET full_name = $1,
    display_name = $1
WHERE student_id = $2;
```

Advantage: logic is explicit in application code. Trade-off: every writer must be updated; legacy writers writing only the old column cause divergence.

### Approach B — Temporary Trigger

A database trigger can synchronize old and new values while multiple application versions coexist.

Advantage: legacy writers need no awareness of the new column. Trade-off: sync logic lives in the database, requiring careful handling of precedence when both columns update, recursion, performance, and execution permissions.

If using triggers, specify which column is authoritative at each stage. Triggers should never guess when both values change without rules.

### Approach C — Drain Legacy Writers, Then Backfill

Wait for all instances writing only the old column to shut down completely, then backfill and switch to dual-write or new-column-only writes.

This is simpler if you control all writers. Account for background workers, cron jobs, and external services; checking only API servers is not enough.

### Never Leave Two Sources of Truth Indefinitely

Dual-write is a temporary bridge. Letting it linger without an end date invites divergence, complicates code, and forces future changes to maintain two structures.

## 11. Verifying Data After Backfill

Do not stop at confirming the job exited cleanly. Verify data against business rules.

Example comparing both columns:

```sql
SELECT count(*) AS mismatched_rows
FROM app.students
WHERE display_name IS DISTINCT FROM full_name;
```

In PostgreSQL, `IS DISTINCT FROM` compares NULLs deterministically. If `display_name` is permitted to differ from `full_name` per business rules, write the appropriate check instead of strict equality.

Additional checks:

- Source vs. target row counts.
- Remaining NULL counts.
- Unmapped key counts.
- Values truncated by length limits.
- Duplicates emerging after normalization.
- Foreign key violations.
- Sums, counts, or checksums by group.
- Sample edge-case records.
- Records modified concurrently while backfill ran.

Store check results and verification timestamps in migration tracking. Never mark completion merely because `UPDATE` returned a row count.

## 12. Adding Constraints Safely on Large Tables

New constraints can force the DBMS to scan millions of rows and hold write-blocking locks for significant durations.

In PostgreSQL, certain `CHECK` or `FOREIGN KEY` constraints can be added as `NOT VALID` and validated separately.

Example:

```sql
ALTER TABLE app.enrollments
ADD CONSTRAINT enrollments_student_fk
FOREIGN KEY (student_id)
REFERENCES app.students(student_id)
NOT VALID;
```

The constraint enforces all new writes immediately, while historical rows are not validated during `ADD`. After cleaning up legacy data:

```sql
ALTER TABLE app.enrollments
VALIDATE CONSTRAINT enrollments_student_fk;
```

This separates installing the constraint from scanning all existing rows. `VALIDATE` still consumes resources and acquires appropriate locks; check your version's docs and benchmark in staging.

### CHECK Constraints

```sql
ALTER TABLE app.courses
ADD CONSTRAINT courses_capacity_nonnegative
CHECK (capacity >= 0)
NOT VALID;

ALTER TABLE app.courses
VALIDATE CONSTRAINT courses_capacity_nonnegative;
```

If existing rows violate the condition, fix those rows before validation can succeed.

### Switching to NOT NULL

After backfilling, checking NULLs, and validating conditions, you can add a `CHECK ... NOT VALID`, validate it, and then set the column attribute if appropriate:

```sql
ALTER TABLE app.students
ADD CONSTRAINT students_display_name_present
CHECK (display_name IS NOT NULL)
NOT VALID;

ALTER TABLE app.students
VALIDATE CONSTRAINT students_display_name_present;

ALTER TABLE app.students
ALTER COLUMN display_name SET NOT NULL;
```

In PostgreSQL versions supporting that optimization, an already-validated CHECK constraint avoids rescanning the table when setting NOT NULL. Even so, `ALTER` still acquires appropriate table locks; verify your exact version and schedule around load.

## 13. Creating Indexes While the Application Remains Active

New indexes accelerate queries on new columns, yet building an index on a large table consumes I/O, CPU, and can take blocking locks.

PostgreSQL supports:

```sql
CREATE INDEX CONCURRENTLY idx_students_display_name
ON app.students (display_name);
```

`CREATE INDEX CONCURRENTLY` lets normal INSERT, UPDATE, and DELETE operations continue through most of the build. However:

- It runs in multiple phases and can wait on old transactions.
- It still consumes I/O, CPU, and disk space.
- It cannot run inside a regular transaction block.
- If it fails, it can leave an `INVALID` index behind; inspect catalogs and clean up before retrying.
- It does not mean zero locking or zero performance impact.

In migration tools that automatically wrap every migration in a transaction, `CREATE INDEX CONCURRENTLY` will fail. Configure a dedicated non-transactional migration per the tool's instructions.

After building the index, check valid status and query plans. Never rely solely on the command returning success.

## 14. Renaming Columns, Tables, and Data Types

Direct renaming is usually a breaking change:

```sql
ALTER TABLE app.students
RENAME COLUMN full_name TO display_name;
```

After this command, queries still referencing `full_name` fail. For rolling deployments, use a new column, dual-write/backfill, switch reads, and drop the old column in a later release.

### Changing Data Types

Suppose changing course codes from integers to strings:

```sql
ALTER TABLE app.courses
ALTER COLUMN course_code TYPE VARCHAR(30)
USING course_code::VARCHAR(30);
```

Evaluate:

- Can all values be converted?
- Will precision or information be lost?
- Does it require a table rewrite?
- Are indexes, foreign keys, views, functions, and ORMs impacted?
- Do drivers map the new type as expected?
- Do comparison/sorting queries change behavior?

For large tables or incompatible conversions, use a new column and phased backfill instead of direct `ALTER TYPE`.

### Narrowing Data Types

Shrinking `VARCHAR(200)` to `VARCHAR(50)`, reducing numeric precision, or changing timestamp types can fail if existing data exceeds new limits. First profile, clean, and define how out-of-range values are handled.

## 15. Changing Enums and Status Codes

A `status` column may hold values like `active`, `completed`, `cancelled`. Adding a new status is not just a type change; all consumers must understand the new meaning.

Risks:

- Old applications may reject the new value.
- Reports may silently skip the new status.
- Filters or switch statements may mishandle it.
- Sync jobs may drop unknown values.
- Database enums have specific rules for adding/altering values.

A more compatible approach is deploying applications able to read unknown values with fallback logic before emitting the new status. Only afterward enable generating that status via feature flags or controlled rollouts.

With PostgreSQL enums, adding values has transaction rules and version-dependent usage constraints. For flexible migrations, a `CHECK` constraint on text or a status lookup table can be easier to evolve in some designs.

Never change the meaning of an existing status code without a data migration and consumer coordination plan.

## 16. Dropping Columns or Tables: Contract Must Come Last

`DROP COLUMN` or `DROP TABLE` is breaking and can cause data loss.

Before dropping, verify:

- No old application version still accesses it.
- No worker, cron, report, or ETL uses the object.
- No view, function, trigger, or stored procedure depends on it.
- No CDC consumer or external system reads that field.
- Any data needing retention has moved to its destination.
- Backups or appropriate recovery plans exist.
- A long enough observation window has passed to catch infrequent consumers.

In PostgreSQL, system catalogs and dependency queries help investigate, yet DB dependency tracking cannot detect dynamic SQL built inside applications or external tools. Combine catalog checks, source code search, query logs, and consumer owner sign-off.

**Never drop a column just because the main query stopped using it.** A monthly report or legacy job may still depend on it.

## 17. Data Migrations May Be Irreversible

A schema migration that only adds a column is usually easier to roll back. A data migration that transforms data can lose information.

For example:

- Merging two fields into one loses the original boundary.
- Rounding monetary amounts loses precision.
- Normalizing strings may strip diacritics or characters.
- Deleting duplicate records may discard valid data.
- Wrong timezone conversions shift instants.
- Re-encrypting data without keeping old keys makes decryption impossible.

Before running a data migration:

1. Identify source and target data.
2. Document conversion rules and before/after examples.
3. Check boundary values, NULLs, duplicates, and encodings.
4. Estimate row counts and duration.
5. Test on a representative copy of data.
6. Store checkpoints and verification results.
7. Define recovery steps if the job stops midway.
8. Ensure required data is backed up per policy.

Rolling back code does not roll back data. Often the safe choice is **roll-forward** with a new corrective migration rather than trying to undo a transformation that applications have already written atop.

## 18. Versioning and Migration History

A system should track which migrations have been applied to a database.

A simple history table might contain:

```sql
CREATE TABLE app.schema_migrations (
    version VARCHAR(100) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    checksum VARCHAR(128)
);
```

A migration runner typically:

- Reads the migration list packaged with the release.
- Compares against already-applied versions.
- Runs migrations absent from history.
- Records the version upon success.
- Blocks or alerts if an already-applied migration's checksum changed.
- Uses locks or coordination so two runners never apply the same migration concurrently.

This is a conceptual model; tools like Flyway, Liquibase, Alembic, Prisma Migrate, or other frameworks have their own table structures and rules.

### Never Edit Migrations Already Applied in Shared Environments

If a migration has already run in staging or production, editing the old file breaks checksum verification or leaves environments in inconsistent states.

Normally, create a new migration to fix or extend. Keep migration history auditable and reproducible.

## 19. Transactional DDL and DBMS Differences

Some DBMSs support many DDL operations inside transactions; others have exceptions or implicit commits.

### PostgreSQL

Many DDL statements can run inside transactions, with notable exceptions such as `CREATE INDEX CONCURRENTLY`, which cannot run in a regular transaction block. Some `ALTER TABLE` forms require strong locks or rewrite tables.

### MySQL

DDL behavior and implicit commits depend on version, storage engine, and operation type. InnoDB supports many online DDL forms, yet `INSTANT`/`INPLACE`/`COPY` modes and locking still vary by change.

### SQL Server

Many DDL statements participate in transactions, yet schema locks, lock duration, and workload impact must still be evaluated. Online index operations depend on edition, version, and index type.

### Oracle Database

Many DDL statements issue implicit commits before and after execution. Never assume an entire DDL migration can roll back like a PostgreSQL transaction.

### SQLite

SQLite supports transactions for many schema changes, yet `ALTER TABLE` has version-dependent limitations. Some changes require creating a new table, copying data, dropping the old table, and renaming.

| Question | Action Required |
|---|---|
| Is the DDL transactional? | Check command type and DBMS version. |
| Is there an implicit commit? | Determine real rollback boundaries. |
| Does it rewrite the table? | Estimate duration, disk space, and I/O. |
| Which lock is acquired? | Check lock level and wait risk. |
| Is online/concurrent mode available? | Verify limits and preconditions. |
| Does the migration tool wrap in transactions? | Configure exceptions for non-transactional commands. |

Never port SQL migrations verbatim across DBMSs without re-evaluating semantics.

## 20. Locks and Disruption During Schema Changes

DDL may require table or metadata locks. Even a fast `ALTER` can get stuck waiting behind a long-running transaction accessing the table.

In PostgreSQL, many `ALTER TABLE` variants require `ACCESS EXCLUSIVE`; some operations take lighter locks. Metadata-only changes hold locks briefly, yet queuing for the lock can still block subsequent queries behind it.

Practices:

- Set appropriate lock timeouts on migrations.
- Run heavy changes during low-traffic windows when needed.
- Avoid long-running application transactions when migrations start.
- Split large operations.
- Use concurrent index builds where appropriate.
- Monitor lock waits and table activity.
- Have an abort plan if thresholds are exceeded.

PostgreSQL example:

```sql
SET lock_timeout = '3s';
SET statement_timeout = '10min';

ALTER TABLE app.students
ADD COLUMN display_name VARCHAR(200);
```

Timeouts let migrations fail fast if locks cannot be acquired within limits. Retry cleanly after resolving blockers; never raise timeouts indefinitely to force commands through.

## 21. Migration Runners and Deployment Orchestration

Never let every application instance run DDL on startup without strict coordination.

Risks:

- Multiple instances race to run the same migration.
- Startup requests slow down.
- Runtime credentials require overly broad privileges.
- Re-deploying an old instance triggers unexpected migrations.
- Migration failures crash multiple instances at startup.
- Application errors become hard to separate from schema errors.

Common pattern:

1. Deployment pipeline runs a dedicated migration runner.
2. Runner uses a migration role with appropriate privileges.
3. Runner acquires a lock/lease so only one process executes.
4. Migration completes and records its version.
5. Pipeline verifies schema state.
6. Compatible application instances roll out afterward.

In some platforms, migrations run as a dedicated deployment job. Regardless of mechanism, guarantee only one runner applies one version at a time.

## 22. Compatibility Testing Before Release

Do not test only the new version against the new schema. Test every combination possible during rollout.

Test matrix:

| Test | Goal |
|---|---|
| A1 + S1 | Confirm pre-change baseline. |
| A1 + S2 expanded | Ensure additive schema does not break old app. |
| A2 + S2 expanded pre-backfill | Verify fallbacks and handling of un-migrated rows. |
| A2 + backfilled data | Verify app reads and writes new structure. |
| Old worker + S2 | Ensure legacy jobs still run during rollout if supported. |
| A2 + S2 contracted | Confirm zero remaining dependency on old structure. |
| Backup restore + migration | Verify recovery and re-upgrade path. |

Beyond functional tests, check:

- Query plans and indexes.
- Lock durations.
- WAL/replication lag.
- Backfill throughput.
- NULLs, duplicates, and boundary values.
- ORM schema caches and prepared statements.
- Views, triggers, functions, and reports.
- Job resumability after failure.

## 23. Post-Migration Monitoring

After a migration finishes, continue monitoring application and database health.

Useful metrics:

- SQL error rate by error code.
- Missing column/table/type errors.
- Request success rate.
- Query latency by percentile.
- Lock waits and deadlocks.
- Unbackfilled row count.
- Mismatched rows between old and new columns.
- Instances or workers still on old versions.
- Replication lag and WAL growth.
- Table/index sizes.
- Connection rates and pool wait times.
- Migration job retry counts.

Define completion criteria upfront: zero remaining backfill rows, zero new query errors, all workers on the new version, and zero logged accesses to legacy structures over a sufficient observation window.

## 24. Rollback and Roll-Forward

There are two approaches when a migration or release fails.

### Rollback

Revert to the prior application or schema version. Rollback fits when:

- Changes are reversible.
- Old structures still exist.
- Data has not been lossily transformed.
- The old version remains compatible with the current schema.

In expand-and-contract, you can roll back the application to A1 while the new schema still retains the old column.

### Roll-Forward

Create a new migration or release to fix the current state. Suitable when:

- Data has already been transformed.
- DDL migrations cannot roll back completely.
- A destructive operation already ran.
- The system already accepted new data the old schema cannot represent.

### Pre-Deployment Decisions

Before every migration, answer:

- Can the DDL be rolled back?
- Can the data transformation be reversed?
- Does the old application run against the expanded schema?
- If the migration stops midway, what state remains?
- Can it be safely re-run?
- When is roll-forward required?
- Which backup is usable and how long does recovery take?

Never put a DROP command or lossy conversion into a migration without a rehearsed recovery plan.

## 25. Example Release Plan for Renaming a Column

Suppose replacing `full_name` with `display_name`.

| Release / Step | Schema | Application | Data |
|---|---|---|---|
| Baseline | Only `full_name` | A1 reads/writes `full_name` | Legacy data |
| Expand | Add nullable `display_name` | A1 still running | New column is NULL |
| Bridge | Keep both columns | A2 writes both, reads old or falls back | New writers keep in sync |
| Drain | No schema change | Stop all A1 and old writers | No writers touching only old column |
| Backfill | Keep both columns | A2 keeps dual-writing | Copy `full_name` to `display_name` in batches |
| Verify | Keep both columns | A2 can read `display_name` under control | Reconcile row counts and values |
| Switch | Keep both columns | A3 reads `display_name`; may keep dual-writing | New column is read source |
| Stop old writes | Keep both columns | Stop writing `full_name` once all consumers switched | Monitor for drift |
| Contract | Drop `full_name` | New version uses only `display_name` | Only new structure remains |

This plan separates deployment timing, data migration, and legacy removal. Each stage can be verified independently.

## 26. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Renaming column while old app runs | Old queries fail immediately. | Add new column, transition gradually, drop old later. |
| Adding NOT NULL immediately on populated table | Migration fails or triggers heavy scan/lock. | Add nullable, backfill, validate, then set NOT NULL. |
| Updating API only, forgetting workers | Background jobs still hit legacy column. | Inventory all consumers before contracting. |
| Backfilling while old writers remain active | New edits get missed or drift. | Drain old writers or use tested sync mechanisms. |
| Backfilling in one giant transaction | Heavy WAL, long locks, slow rollback. | Batch, checkpoint, and rate-limit. |
| Skipping verification after backfill | Job exits clean yet data is wrong. | Reconcile counts, NULLs, duplicates, and business rules. |
| Building regular index on large table at peak hours | Blocks writes and spikes load. | Consider concurrent/online index builds. |
| Assuming CONCURRENTLY has zero impact | Still consumes resources, can wait, and leaves invalid index on error. | Monitor, verify index status, and handle errors. |
| Dropping column right after API switch | Legacy reports/ETL break. | Wait for all consumers and an observation window. |
| Editing already-applied migration files | Environment histories diverge. | Create a new migration. |
| Expecting app rollback to undo data changes | Data transformations may be lossy/irreversible. | Prepare roll-forward and backups. |
| Running DDL from every app instance | Competing runners and startup crashes. | Use a dedicated migration job and coordination lock. |
| Ignoring DBMS differences | Unexpected implicit commits, rewrites, or locks. | Read docs and test on exact DBMS version. |
| Changing status semantics without updating consumers | Syntactically valid data with wrong business behavior. | Deploy compatible readers before emitting new values. |

## 27. Migration Planning Process

Before altering schemas or data, follow these steps:

1. **Describe business goal:** what data and application behavior must change?
2. **List affected objects:** tables, columns, indexes, constraints, views, functions, and consumers.
3. **Classify change:** additive vs. breaking; DDL vs. DML; potential data loss?
4. **Build compatibility matrix:** which app versions must run against which schemas?
5. **Choose strategy:** expand-and-contract, direct migration in maintenance window, or other online options.
6. **Define source of truth:** during dual-write, which column/table is authoritative?
7. **Design backfill:** batches, checkpoints, idempotency, retries, and rate limits.
8. **Evaluate locks and rewrites:** duration, I/O, WAL, replicas, and disk space.
9. **Sequence deployment:** migrations, apps, workers, backfill, read switch, and contract.
10. **Define checks:** data, query plans, errors, performance, and legacy consumers.
11. **Prepare rollback/roll-forward:** know conditions and limits upfront.
12. **Monitor post-release:** contract only when exit criteria pass.

### Pre-Production Checklist

- [ ] Listed all APIs, workers, jobs, reports, and consumers.
- [ ] Classified changes as compatible or breaking.
- [ ] Built application/schema version matrix.
- [ ] Created expand migration preserving old structures.
- [ ] Defined write synchronization during transition.
- [ ] Backfill is batched, resumable, and checkpointed.
- [ ] Checked NULLs, duplicates, FKs, CHECKs, and edge cases.
- [ ] Evaluated index builds, DDL locks, rewrites, WAL, and replica lag.
- [ ] Migration runner is coordinated to run once.
- [ ] Tested old and new apps against respective schemas.
- [ ] Defined measurable criteria proving all consumers switched.
- [ ] Contract separated into its own release.
- [ ] Backups and rollback/roll-forward plans reviewed.
- [ ] Logs, metrics, and post-deploy monitoring owners assigned.

## 28. Self-Check Exercises

### Exercise 1 — Distinguishing Schema and Data Migrations

Adding a `display_name` column is what type of migration? Copying `full_name` into `display_name` is what type?

**Hint:** Adding a column is a schema migration; copying values between columns is a data migration.

### Exercise 2 — Backward Compatibility

Why is adding a nullable column generally less risky than immediately renaming a column?

**Hint:** Old applications do not need to reference the new column; old column names remain intact so legacy queries keep working.

### Exercise 3 — Rolling Deployment

Three instances of A1 are running and replaced one by one with A2. Why shouldn't you drop a column used by A1 as soon as the first A2 instance starts?

**Hint:** Both versions coexist during rollout. Remaining A1 instances will error when accessing the dropped column.

### Exercise 4 — Expand-and-Contract

State the four main stages when replacing an old column with a new one without downtime.

**Hint:** Expand schema, deploy compatible app, backfill/switch reads, and contract (drop old structure) once all consumers have migrated.

### Exercise 5 — Idempotent Backfill

Why does updating only rows where `display_name IS NULL` help make a backfill job re-runnable?

**Hint:** Processed rows are normally skipped on rerun. However, this holds only if NULL strictly means unprocessed; if NULL is a valid value, use a separate status flag.

### Exercise 6 — Legacy Writers

Backfill finished, yet an old worker still writes `full_name`. What is the risk?

**Hint:** `display_name` misses new updates, causing the two columns to diverge. Drain old workers or run temporary sync mechanisms.

### Exercise 7 — NOT NULL

Why typically add a nullable column, backfill, and only then set NOT NULL?

**Hint:** Old applications may not supply the new value, and existing rows lack values. Phasing preserves compatibility and allows validation before enforcing the constraint.

### Exercise 8 — Concurrent Indexes

Can `CREATE INDEX CONCURRENTLY` in PostgreSQL run inside a regular transaction block?

**Hint:** No. It requires a non-transactional migration per migration tool configuration; still monitor resources and index state in case of failure.

### Exercise 9 — NOT VALID Constraints

What is the purpose of adding `FOREIGN KEY ... NOT VALID` followed by `VALIDATE CONSTRAINT`?

**Hint:** Separates enforcing the constraint on new writes from scanning/validating historical data, reducing disruption compared to adding and validating everything in one step.

### Exercise 10 — Rollback

A data migration normalized strings and stripped original details. Can rolling back the application reliably restore the original data?

**Hint:** No. Data transformations can lose information irreversibly. Backups or roll-forward plans are needed.

### Exercise 11 — Consumers Beyond the API

The API switched to the new column, yet a monthly report still reads the old column. Can the old column be dropped?

**Hint:** Not yet. Migrate or retire the report and confirm no supported consumer depends on the old column.

### Exercise 12 — Transactional DDL

Why can't you assume DDL migrations roll back identically across PostgreSQL, MySQL, and Oracle?

**Hint:** DBMSs differ in transactional DDL rules and implicit commits; individual commands also have exceptions.

### Exercise 13 — Feature Flags

When adding a new status to a `status` column, why deploy reader support before enabling writing the new status?

**Hint:** Older versions or reports unaware of the new value may crash or misinterpret it. Readers must be compatible before new data appears.

### Exercise 14 — Contract

List the minimum conditions before dropping an old column.

**Hint:** Every API, worker, report, ETL, and consumer has switched; zero legacy accesses over an observation window; data is verified and a recovery plan exists.

---

**Key takeaway:** Schema changes, data changes, and application changes are three parts of one lifecycle yet must deploy in sequence. When old and new versions can run concurrently, favor additive changes, keep old structures during transition, backfill in batches, and verify data before switching reads. Only contract—renaming or dropping old structures—once every API, worker, report, and consumer has migrated. Migrations require versioning, testing on the target DBMS, lock and resource control, and pre-defined rollback or roll-forward plans.
