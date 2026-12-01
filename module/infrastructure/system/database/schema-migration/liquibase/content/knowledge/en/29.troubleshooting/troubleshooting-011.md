# Failed Rollbacks and Recovery Strategy Selection Workflow

A release encounters an error after Liquibase has already updated the database. The operations team decides to roll back, yet the rollback itself fails: a `DROP` statement is rejected due to missing privileges, an object has changed, a constraint cannot be restored, new data references the table, or connectivity drops while the database is executing SQL. The database may then be left in a state where only a subset of changesets were reversed, while the application, data, and Liquibase history no longer align at the same point.

This situation demands evidence-based decision-making. **A failed rollback does not mean the database automatically reverted to its pre-rollback state.** Some statements may have committed; some prior changesets may have rolled back cleanly; the failing changeset may still sit in history or have left unrecorded side effects. Retrying the rollback, forward-fixing with a new changeset, or restoring from backup/PITR can each be right under specific circumstances, yet the choice must rest on actual database state.

This lesson belongs to the **Troubleshooting** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on investigating failed rollbacks, determining how much was reversed, selecting a recovery strategy, keeping schema and `DATABASECHANGELOG` consistent, and preparing runbooks to minimize downtime.

## 1. What States Can a Failed Rollback Leave Behind?

Liquibase typically rolls back changesets in reverse deployment order. For each changeset, Liquibase executes the declared rollback SQL or rollback change, then updates history accordingly. However, transaction boundaries and DDL behavior depend on the DBMS, statement type, changeset configuration, and Liquibase version.

Consequently, a failure can leave several possible states:

| State | What May Have Happened | Question to Answer |
|---|---|---|
| No rollback changes committed | Error occurred before the first statement or the transaction rolled back completely. | Is the database truly intact at pre-rollback state? |
| Some changesets rolled back cleanly | Most recent changesets reversed; a subsequent changeset failed. | Which changesets were removed from history and what changes remain? |
| One changeset rolled back partway | Some statements in the rollback committed before a later statement failed. | Which objects/data were partially modified? |
| Rollback SQL committed, yet client lost connection | Database may have finished reversing, yet Liquibase missed the final response or failed to update history. | Reconcile actual schema against history rows. |
| Rollback has no SQL to execute | Changeset lacks automatic rollback or custom rollback. | Can a new rollback, forward fix, or data restore be designed? |
| History changed yet schema is wrong | Manual intervention, out-of-sync restore, or unexpected behavior. | Who or what action caused history and schema to diverge? |

Never assume every changeset in a single rollback command runs inside one giant transaction. Nor assume a single failure preserves all prior state. Read history and inspect every object and dataset.

### 1.1. Example of Rolling Back Across Multiple Changesets

Suppose a release applied three changesets:

1. Add a new column to the customer table.
2. Backfill data into that column.
3. Add a check constraint on the data.

Rollback typically runs in reverse order:

1. Drop the constraint.
2. Reverse the backfill data if a rollback is defined.
3. Drop the column.

If step 1 succeeds yet step 2 fails, the database may have dropped the constraint while keeping the column and data. If the command stops there, history may reflect that the first changeset rolled back while the backfill and add-column changesets remain. However, with non-transactional DDL/DML or connection loss right at commit time, state can be even more complex.

### 1.2. Four States That Must Be Reconciled

During investigation, never look at a single history table alone. Compare:

- **Changelog:** the actual rollback definition of each changeset.
- **DATABASECHANGELOG:** which changesets remain recorded, their execution types, and checksums.
- **Schema/data:** currently existing objects, constraints, indexes, and rows.
- **Application/consumers:** which versions are running and which schema contract they depend on.

The goal is establishing ground truth and defining a safe target state.

## 2. Why Can a Rollback Fail?

### 2.1. Insufficient Privileges or Wrong Owner

Rollbacks often require privileges opposite to forward migrations: `DROP` objects, `ALTER` tables, delete data, restore constraints, or update metadata tables. An account may hold `CREATE`/`ALTER` privileges yet lack `DROP` privileges or object ownership.

Examples:

- PostgreSQL reports the user is not the owner of the table/index.
- MySQL denies `DROP` or `ALTER` due to missing privileges.
- SQL Server login can access the database yet lacks permissions on the schema/object.
- Oracle user lacks privileges to `ALTER`/`DROP` objects in another schema.

Check the exact user Liquibase runs as, object ownership, and grants on the target database/schema. Never grant system-wide DBA/superuser rights just to push through a rollback error.

### 2.2. Objects or Data Changed After Migration

Rollbacks are written assuming the database remains in the exact post-changeset state. Yet applications, DBAs, or other jobs may have:

- Added new indexes, constraints, or triggers.
- Renamed/dropped objects.
- Written new data into a newly added column.
- Modified rows that the rollback intends to overwrite.
- Created foreign keys or views referencing an object slated to be dropped.

Rollback may fail due to dependencies, or succeed while destroying valid data. Check downstream consumers and data created after the release.

### 2.3. Incorrect Rollback Definitions

Common mistakes:

- Rollback SQL references old table/column names even though the changeset renamed them.
- Rollback deletes unintended rows due to an overly broad `WHERE` clause.
- Rollback insert/delete fails to identify rows by unique keys.
- Custom rollback uses syntax valid only on another DBMS.
- Changeset rollback cannot restore prior values because no before-image was preserved.
- Rollback orders foreign keys, tables, views, and routines incorrectly.

Rollback SQL must be reviewed and tested on a representative database just like forward migration SQL.

### 2.4. Non-Transactional DDL or Implicit Commits

Certain DDL statements auto-commit or cannot run inside a transaction. For example, MySQL implicitly commits many DDL statements; PostgreSQL has exceptions like `CREATE INDEX CONCURRENTLY` that cannot run inside a transaction block. If a rollback executes multiple statements, earlier ones can take effect before a later one fails.

Never infer from the final error that all earlier rollback statements were undone.

### 2.5. Constraints or Data Preventing Reversal

A rollback may attempt to drop a column or table that is currently referenced. Or a rollback may attempt to restore an older value while current data violates unique, check, or foreign key constraints.

Example: after adding `customer_code`, a new service wrote values and another table added a foreign key referencing that column. Dropping the column via rollback fails while the dependency exists; forcing the constraint drop first could corrupt the other service's data.

### 2.6. Timeouts, Connection Drops, or Locks

Rollbacks can fail because:

- The database is overloaded or a statement runs too long.
- Locks are held by other queries/transactions.
- The connection pool fails to supply a connection.
- Connection resets right after server commit.
- Another process still holds the Liquibase lock.
- Another migration runs concurrently on the same database.

Distinguish Liquibase locks from DBMS locks. The two solve different problems and require investigation at two distinct layers.

## 3. Immediate Actions After a Rollback Failure

### 3.1. Stop Automatic Retries

Pause automated rollback/redeploy pipelines for the affected database. Never let other jobs continue running `update` or `rollback` while current state is unclear. If the application is writing corrupt data, consider temporarily throttling affected write paths per incident runbook.

Do not shut down the entire database reflexively. Keep the system observable and preserve logs.

### 3.2. Capture Evidence

Collect:

- Rollback start/end timestamps and exact command executed.
- Liquibase version, DBMS/version, and JDBC driver.
- Changelog artifact/commit and changeset `ID`, `author`, `filename`.
- Selected tag/count/date or rollback scope.
- Generated rollback SQL or executed SQL.
- Exception chain, `SQLState`, and vendor error code.
- Before/after `DATABASECHANGELOG` if snapshots/logs exist.
- `DATABASECHANGELOGLOCK` and DBMS sessions.
- Actual schema/data and currently running application versions.
- Latest backup/PITR point and RPO/RTO targets.

Never paste passwords, tokens, or JDBC URLs containing secrets into tickets or logs.

### 3.3. Pinpoint Where the Rollback Stopped

Read logs in statement and changeset order:

1. Which changesets finished rolling back completely?
2. Which changeset was rolling back when the error occurred?
3. Which exact statement failed first?
4. Could preceding statements have committed?
5. Which changesets did Liquibase update in history?
6. Are database locks/sessions still active?

If logs are insufficient, inspect system catalogs, data, and DBMS audit logs. Never rerun rollback just to see where it fails.

## 4. State Classification Workflow Before Choosing a Strategy

| State Category | Signs | Initial Handling Direction |
|---|---|---|
| **Rollback produced no side effects** | Zero statements succeeded or transaction rolled back cleanly. | Fix root cause, re-preview, and retry under control. |
| **Some changesets rolled back cleanly** | Partial history updated; corresponding objects reversed. | Identify current point and handle remaining changesets from there. |
| **Partial rollback inside one changeset** | Objects/data partially altered; history cannot capture statement-level detail. | Inspect each statement and choose between pre-state and post-state. |
| **Rollback committed yet history not updated** | Schema reflects rollback, yet history still lists changeset as applied. | Reconcile history via controlled process after proving state. |
| **Rollback infeasible for data reasons** | Missing before-image, new data depends on object, or irreversible destructive action. | Prefer forward fix or restore/selective recovery. |
| **Database and history already diverged earlier** | Pre-existing drift or manual changes outside Liquibase. | Trace drift origin and design separate remediation. |

Never rely solely on "changeset pending" or "rollback command failed" messages. Establish which side effects actually exist in the database.

## 5. Decision Tree for Selecting a Recovery Strategy

~~~mermaid
flowchart TD
    A[Liquibase rollback fails] --> B[Stop retries, preserve logs, identify scope]
    B --> C[Reconcile history, schema, data, and application]
    C --> D{Database already at target state?}
    D -->|Yes| E[Controlled history reconciliation]
    D -->|No| F{Is rollback still safe and feasible?}
    F -->|Yes| G{Error caused only by fixable condition?}
    G -->|Yes| H[Fix privileges, locks, config, or dependencies]
    H --> I[Preview and retry rollback]
    G -->|No| J[Design verified manual rollback]
    F -->|No| K{Can forward fix preserve data?}
    K -->|Yes| L[Forward fix via new changeset]
    K -->|No| M{Reliable backup/PITR available?}
    M -->|Yes| N[Test restore and plan reconciliation]
    M -->|No| O[Preserve evidence, locate alternate data sources]
    I --> P[Verify postconditions]
    J --> P
    L --> P
    E --> P
    N --> P
    O --> P
    P --> Q[Smoke test, reopen traffic, and monitor]
~~~

This flowchart guides investigation; the incident commander, DBA, and data owner must make the final call based on blast radius, data-loss tolerance, and recovery objectives.

## 6. Option A: Fix the Root Cause and Retry Rollback

This fits when rollback SQL remains valid, the database has not diverged unexpectedly, and failure came from a fixable condition such as privileges, locks, connectivity, or configuration.

### 6.1. Conditions for Retrying

- Identified the exact failing changeset and rollback statement.
- Verified preceding statements rolled back or committed as expected.
- Current database still satisfies rollback preconditions.
- No new data/consumers would cause rollback to destroy valid data.
- Root cause of failure has been fixed.
- SQL preview has been re-reviewed and tested on a representative clone.
- No other Liquibase/DBMS process is mutating the same objects.

### 6.2. Example: Missing DROP Privilege

A rollback needs to drop an index, yet the migration role only holds index creation privileges. How to handle:

1. Identify the index, table, schema, and owner.
2. Confirm the rollback drops only the exact index created by the changeset.
3. Check whether queries or consumers depend on that specific index.
4. DBA grants minimal required privilege on the exact object/role per DBMS.
5. Regenerate rollback SQL and review it.
6. Test on a representative clone.
7. Run rollback in a controlled window.
8. Verify index removal, history, and query plans.

Never grant superuser or `db_owner` just because a single `DROP` was denied.

### 6.3. Example: Lock Timeout

If rollback cannot drop/alter an object due to a DBMS lock:

1. Identify the lock-holding session and its query/transaction.
2. Identify the session owner and impact of terminating it.
3. Wait for legitimate transactions to finish or coordinate pausing workloads per runbook.
4. Check Liquibase locks and migration processes.
5. Once zero competing processes remain, preview and retry.

Never kill a session or release `DATABASECHANGELOGLOCK` solely because waiting took long. A valid transaction may still be executing, and interrupting it can create additional state requiring recovery.

## 7. Option B: Controlled Manual Rollback Completion

Sometimes Liquibase rollback fails because a rollback statement does not fit current state, yet the team still needs to return the database to its pre-release state. Manual steps or a dedicated recovery script may then be needed.

### 7.1. When to Consider This?

- Legacy rollback definition is broken or incomplete.
- Part of the rollback already committed and the Liquibase command cannot continue safely.
- Objects were modified post-release, yet the target state can still be deterministically reached.
- Changes can be reversed without losing valid data.
- DBA and application owner agree on the exact target state.

### 7.2. Build a Changeset-by-Changeset Reconciliation Table

Before running SQL, tabulate:

| Changeset | Pre-Release State | Current State | Target State | Action |
|---|---|---|---|---|
| `add-customer-column` | Column absent | Column still exists | Absent or temporarily retained | Drop if no data needs keeping; otherwise pick another option. |
| `backfill-customer` | Legacy values | Partial new values | Legacy values or cleanly migrated state | Use before-image or authoritative source. |
| `add-customer-check` | Constraint absent | Constraint already dropped | Constraint absent | No further action needed. |

Every row must be backed by catalog, data, and history evidence. Never infer state mechanically from changeset order.

### 7.3. Use Checkpointed Scripts

A manual recovery script should:

- Target exact objects and rows with explicit predicates.
- Use transactions if supported by the DBMS and statements.
- Record row counts before and after.
- Validate postconditions after every step.
- Include checkpoints so completed steps are trackable.
- Be peer-reviewed and tested on a production-like clone.
- Log the operator, timestamp, and script version.

Example check prior to dropping a PostgreSQL index:

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'customer'
  AND indexname = 'idx_customer_email';
~~~

Only after verifying the exact index and dependencies does the DBA select the corresponding action. This example reads metadata only; it is not an index drop command.

### 7.4. Resynchronize History After Manual Actions

If manual SQL returned the database to a pre-changeset state, history must accurately reflect which changesets remain applied. You may need to continue rolling back via Liquibase if state and commands align, or execute an approved reconciliation workflow.

Never arbitrarily delete rows from `DATABASECHANGELOG` "to make Liquibase run again." Before modifying history, prove that schema and data match the state the updated history will describe, and identify all dependent changesets accurately.

## 8. Option C: Forward Fix via a New Changeset

A forward fix is usually ideal when rolling back would lose data, rollback definitions are outdated, or applications have already used the database under the new schema.

Instead of forcing the database back to the old schema, the team adds a new changeset transitioning current state to a stable state compatible with the application version to be run.

### 8.1. Scenarios Favoring a Forward Fix

- A new column has already received valid business data.
- A new table is already referenced by another service.
- Rollback needs to drop an object that now has active consumers.
- DML rollback cannot restore prior values.
- A partial rollback dropped constraints/indexes, yet rebuilding the old schema is unnecessary.
- Both old and new application binaries must stay operational during a rolling deployment.

### 8.2. Example: Drop-Column Rollback Fails Due to New Data

Suppose a changeset added `preferred_language` and the new application already wrote values to it. `dropColumn` rollback fails on dependencies or is halted by operations because new data must be preserved.

A forward-fix approach:

1. Keep the new column.
2. Roll back the application binary to a version that ignores the new column, or ship a compatible hotfix.
3. Fix the failing dependency without dropping the column.
4. Retain the expanded schema during the transition window.
5. Contract/drop the column only in a future release after confirming data and consumers no longer need it.

This minimizes downtime and preserves data, though you must verify whether the older binary genuinely works with the expanded schema.

### 8.3. New Changesets Must Reflect Current State

A forward fix never means editing old changesets or changing checksums to ignore errors. Instead:

- Create a new stable ID, author, and file path.
- Use strong preconditions to validate starting state.
- Define explicit behavior if objects partially exist.
- Never use `MARK_RAN` without proving full target state.
- Include a rollback definition if feasible and safe.
- Test against both a database with a partial rollback and a database that never rolled back.

Precondition example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 061-preserve-customer-language
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: customer
            tableName: customer_profile
        - columnExists:
            schemaName: customer
            tableName: customer_profile
            columnName: preferred_language
      changes:
        - sql:
            sql: COMMENT ON COLUMN customer.customer_profile.preferred_language IS 'Retained during compatibility recovery';
~~~

This example merely illustrates a PostgreSQL changeset verifying and annotating a surviving column; `COMMENT` modifies no data and is no substitute for a real forward fix. A `tableExists`/`columnExists` precondition alone does not prove data is valid or dependencies are resolved.

## 9. Option D: Restore from Backup or PITR

Restore/PITR is appropriate when data has been lost or corrupted beyond safe reconstruction via rollback or forward fix. It typically carries the widest blast radius.

### 9.1. When Should You Restore?

- DML rollback overwrote/deleted data with no before-image.
- Manual rollback corrupted data across multiple tables.
- Schema/data are severely damaged and ground truth cannot be determined.
- The database must return to a known consistent point in time.
- Selective recovery actions cannot guarantee referential integrity.

If only one index is missing, a full database restore is usually overkill. If a critical dataset was wiped with no source to rebuild it, a restore or selective recovery may be unavoidable.

### 9.2. Full Database Restore

Restoring the entire database to a backup or PITR timestamp aligns schema, data, and `DATABASECHANGELOG` to a single snapshot. However, all valid transactions committed after that point may also be lost.

Before restoring, determine:

- Last verified good timestamp.
- Completeness of backup chains and WAL/binlog/archive logs.
- Target RPO/RTO.
- Post-checkpoint transactions needing replay or reconciliation.
- How applications, queues, caches, search indexes, and external systems will resynchronize.
- Cutover and fallback plan if the test restore fails.

### 9.3. Restore into a New Database First

Whenever possible, restore into an isolated instance/database:

1. Verify the database opens cleanly.
2. Inspect schema, constraints, indexes, and sequences.
3. Read `DATABASECHANGELOG` and confirm which changesets existed at that point.
4. Compare affected data against current live data.
5. Identify post-checkpoint data that must be preserved.
6. Run smoke tests using the target application version.

Only after results are verified should you plan a production cutover.

### 9.4. Selective Recovery

If only a subset of tables/rows was damaged, you can extract data from a separate restore and merge it into the live database. Consider:

- Foreign keys and insert ordering.
- Unique keys and collisions with newer rows.
- Sequence/identity values.
- Triggers, generated columns, and defaults.
- Audit/history and links with external systems.
- Cross-table referential consistency.

Selective recovery reduces loss of newer data yet is harder than a full restore. Never copy a single table in isolation if its rows depend on other tables that also changed.

### 9.5. RPO, RTO, and Reconciliation

- **RPO:** maximum data-loss window the organization accepts.
- **RTO:** target time to restore service availability.
- **Reconciliation:** reconciling/replaying transactions or states occurring after the restore point.

A passing backup job does not prove restores meet RPO/RTO. Rehearse recovery and measure actual timings.

## 10. Option E: Repair History When Database Is Already at the Right State

A special case occurs when rollback SQL committed yet connectivity dropped before Liquibase updated history. The schema may already be cleanly rolled back, while `DATABASECHANGELOG` still lists the changeset as applied.

The reverse can also happen due to manual actions or restores: history says the changeset rolled back while objects still remain in the schema.

### 10.1. Prerequisites Before Reconciliation

Prove:

1. Every rollback statement of the changeset completed.
2. Zero object/data side effects remain to be undone.
3. Constraints, indexes, views, triggers, sequences, and grants match target state.
4. No dependent changesets were missed.
5. The database sits cleanly at the chosen pre-state or post-state.
6. No other Liquibase process is running.
7. The exact history scope to update is pinned down.

### 10.2. Never Edit DATABASECHANGELOG Arbitrarily

Never delete history rows directly just to make Liquibase rerun. Never use `changelogSync` as a reset command; it marks pending changesets matching active filters as ran without executing them. Never use `clearCheckSums` to repair schema state.

When baselining/reconciliation is required, use a procedure suited to your Liquibase version within an approved scope. Preview which changesets are affected, test on a clone, back up metadata, and verify post-operation state.

## 11. Reading History and Locks After a Failed Rollback

### 11.1. DATABASECHANGELOG

Common columns:

- `ID`, `AUTHOR`, `FILENAME`: changeset identity.
- `DATEEXECUTED` and `ORDEREXECUTED`: recorded execution timestamp/sequence.
- `EXECTYPE`: recorded execution status.
- `MD5SUM`: checksum per Liquibase mechanism.
- `DEPLOYMENT_ID`: deployment identifier if supported by version.

Table schema varies by version. Check actual structure before writing queries.

PostgreSQL example:

~~~sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype, md5sum
FROM databasechangelog
ORDER BY orderexecuted DESC;
~~~

Match changesets using full `ID`, `author`, and `filename`. Matching by `ID` alone can confuse identically named changesets across different files.

### 11.2. DATABASECHANGELOGLOCK

A lingering lock can mean a migration is still running, a session is hung, or a process died before releasing. Before releasing the lock:

1. Check pipelines/jobs.
2. Check DBMS sessions and active statements.
3. Identify the process owner and lock timestamp.
4. Confirm no legitimate migration is active.
5. Run the Liquibase lock-release command for your version if truly needed.

Never delete lock rows via SQL without checking sessions. Releasing a lock while an old process still runs lets two processes mutate the database simultaneously.

### 11.3. Status After a Failed Rollback

`status` shows which changesets Liquibase considers pending under current configuration. It does not thoroughly check schema drift or unrecorded side effects. After a failed rollback, treat `status` as one signal and verify against catalogs and actual data.

## 12. Inspecting Rollback SQL Before Re-Running

Liquibase can generate rollback SQL for review prior to execution. Exact commands vary by version; common CLI example:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml rollback-sql --tag=release-before-incident
~~~

Some versions use different commands/options or support rollback scopes by count/date. Check `liquibase --help` and version-specific docs before running in production.

When reviewing SQL:

- Confirm the exact URL/database/schema.
- Confirm which changesets will roll back and their reverse order.
- Look for `DROP TABLE`, `DROP COLUMN`, `DELETE`, `TRUNCATE`, and destructive overwrites.
- Check whether `WHERE` clauses scope rows accurately.
- Check dependencies among constraints, indexes, views, and tables.
- Check whether DDL runs in transactions or auto-commits.
- Check whether custom rollback uses valid DBMS syntax.
- Determine whether newer data would be deleted.

SQL preview only shows generated statements. It does not prove statements are safe against current database state or free from lock contention.

## 13. Recovery by Scenario

### Scenario A — Rollback Fails Due to Missing DROP Privilege

**Symptom:** rollback stops on `DROP INDEX` or `DROP TABLE` with a permission error.

**Investigation:** verify Liquibase user, object owner, schema, and specific privileges; check whether preceding rollback changesets succeeded.

**Strategy:** if rollback SQL remains valid with no new dependencies, grant minimal privileges to the migration role, re-preview, and retry. If owned by another role or new consumers exist, coordinate with DBA/owner to choose the right action.

### Scenario B — Drop-Column Rollback Rejected by Foreign Key

**Symptom:** database reports the column/table is referenced by a constraint or other object.

**Investigation:** list dependent foreign keys, views, triggers, routines, and services; determine who created the dependency and when.

**Strategy:** if the dependency is invalid and removable, plan ordered removal and retry. If it represents valid data/consumers, keep the expanded schema and forward-fix.

### Scenario C — DML Rollback Cannot Restore Old Data

**Symptom:** update rollback lacks a before-image or reversal predicates no longer hold.

**Investigation:** check audit logs, CDC, event logs, backups, replicas, or authoritative business sources.

**Strategy:** apply forward correction from an authoritative source or selective recovery. Never guess old values from current state.

### Scenario D — Rollback Committed Yet Client Timed Out

**Symptom:** pipeline reports failure yet the object vanished; history still records the changeset as applied.

**Investigation:** DBMS logs, schema catalogs, history, and sessions; confirm commit occurred.

**Strategy:** if the full rollback truly completed, history reconciliation may be needed. Prove both object and data state, then reconcile history per approved workflow.

### Scenario E — Some Changesets Rolled Back, Next One Failed

**Symptom:** part of the release reversed; the rest did not.

**Investigation:** inspect history, logs, and schema per changeset. Establish which intermediate state the release sits in.

**Strategy:** do not rerun a broad rollback command without inspecting remaining scope. Either resume rolling back from current state if SQL remains valid, or pivot to a forward fix to stabilize the system.

### Scenario F — Restore Needed Despite Newer Transactions

**Symptom:** rollback cannot recover deleted data; best backup predates the release.

**Investigation:** identify post-checkpoint transactions, external systems, and replay feasibility.

**Strategy:** restore to a separate instance, extract data, or plan a reconciled cutover. Never overwrite production before knowing which transactions will be lost.

## 14. Designing Rollbacks for Recoverability

### 14.1. Write Rollbacks Directly in Changesets

For change types lacking suitable automatic rollback, declare explicit rollback blocks. However, rollbacks must genuinely restore data and state—not merely run reverse-looking SQL.

Example inserting reference data with a deterministic key:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 070-add-default-language
      author: db-team
      changes:
        - insert:
            tableName: supported_language
            columns:
              - column:
                  name: code
                  value: vi
              - column:
                  name: display_name
                  value: Vietnamese
      rollback:
        - delete:
            tableName: supported_language
            where: code = 'vi'
~~~

This example is safe only if the `code='vi'` row was created solely by this changeset, did not pre-exist, and is not referenced or modified in ways worth keeping. Once used, a rollback delete can break references or erase valid edits.

### 14.2. Preserve Before-Images for Hard-to-Reverse DML

If a changeset updates business data, consider capturing old values keyed by release ID and row key prior to mutating. A before-image table needs:

- Unique key combining release and row identity.
- Timestamp and data source.
- Sufficient prior column values to restore.
- Retention rules and access controls.
- Row-count verification matching the updated set.

Rollback logic should compare current versions/values before writing back so valid post-migration updates are not overwritten.

### 14.3. Split Changesets Along Recovery Boundaries

Separate changes with independent failure modes:

1. Expand schema.
2. Create indexes/constraints separately when non-transactional DDL is needed.
3. Backfill in batches with checkpoints.
4. Validate data.
5. Switch consumers.
6. Contract later.

Smaller changesets make isolating failures and rolling back easier. Yet avoid over-fragmenting dependent steps to the point coordination breaks down; each changeset still needs a clear purpose and postcondition.

### 14.4. Test Rollbacks as Part of Every Release

In staging or a database clone:

- Run `update` from the baseline schema.
- Verify application and data post-update.
- Generate rollback SQL.
- Execute rollback on the clone.
- Verify schema/data return to expected state.
- Also test mid-rollback failure scenarios if the migration contains non-transactional DDL.

Rollback testing must run on a DBMS/version equivalent to production. H2 never replaces DDL and lock testing on PostgreSQL, MySQL, Oracle, or SQL Server.

## 15. Prevention via Expand–Migrate–Contract

Many rollback incidents happen because applications start using new schemas before teams know whether the release is stable. Expand–migrate–contract reduces the need for destructive rollbacks.

Example renaming `old_email` to `normalized_email`:

1. **Expand:** add `normalized_email`, keep `old_email`.
2. **Compatible deploy:** application reads/writes supporting both columns.
3. **Migrate:** backfill `normalized_email` and verify data.
4. **Switch:** cut over all consumers to the new column.
5. **Observe:** monitor queries and jobs still touching the old column.
6. **Contract:** drop `old_email` in a later release once zero dependencies remain.

If the new release fails at stage 2, you can roll back the binary while keeping the expanded schema. Once you contract and drop the old column, rolling back the older binary may become impossible without data recovery.

~~~mermaid
flowchart LR
    A[Old schema] --> B[Expand new schema]
    B --> C[Compatible deploy]
    C --> D[Backfill and verify]
    D --> E[Switch consumers]
    E --> F[Observe old dependencies]
    F --> G[Contract in later release]
~~~

## 16. Managing Applications During Recovery

Databases do not operate in isolation. When a rollback fails, determine which application binaries can run safely against the current schema state.

### 16.1. Compatibility Matrix

| Application Version | Old Schema | Expanded Schema | Contracted Schema |
|---|---|---|---|
| Old app | Usually compatible. | Compatible only if unaffected by new objects. | May fail if old objects were dropped/altered. |
| New app | May fail if new columns are required. | Usually target during transition window. | Compatible once fully switched over. |
| Hotfix app | Must explicitly define supported contract. | Usually built to handle intermediate states. | Must be tested prior to cutover. |

Never roll back binaries before verifying the schema contract that binary expects. To keep the service online, ship a compatibility release or temporarily throttle write endpoints touching the broken schema area.

### 16.2. Controlling Data During Recovery

If rollback or restore could drop newer data:

- Pause writes to the affected area if appropriate.
- Track in-flight transactions or unprocessed messages.
- Preserve events/audit logs/CDC for replay.
- Avoid prolonged dual-writes without reconciliation mechanisms.
- Clearly define when traffic reopens and data checks pass.

## 17. Sample Runbook for a Failed Rollback

The runbook below serves as a template to tailor to your organization and DBMS:

### Phase A — Stabilize

1. Open an incident and assign an incident commander.
2. Pause automated migration/rollback pipelines.
3. Restrict write paths that could worsen data corruption.
4. Preserve logs and deployment metadata.

### Phase B — Diagnose

1. Identify target database/schema and connecting user.
2. Read changesets, rollback definitions, and SQL previews.
3. Read `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
4. Inspect DBMS sessions and locks.
5. Inspect objects, constraints, indexes, and data.
6. Identify which changesets rolled back cleanly and which remain diverged.

### Phase C — Decide

1. Can rollback be safely retried after fixing the cause?
2. Can rollback be completed manually while preserving data?
3. Can a forward fix preserve new schema/data?
4. Is restore/PITR or selective recovery required?
5. How will post-checkpoint transactions be replayed/reconciled?

### Phase D — Execute

1. Test on a representative clone.
2. Review SQL and blast radius.
3. Prepare a backup/restore point if the operation carries risk.
4. Execute one step at a time with checkpoints.
5. Block any other pipelines from running concurrently.

### Phase E — Verify and Close

1. Verify schema/data against postconditions.
2. Reconcile history and locks.
3. Test application binaries and consumers.
4. Run smoke tests, reconcile transactions, and monitor error rates.
5. Save decisions, SQL, outcomes, and incident lessons.

## 18. Verified Hands-On Lab

**Context:** a customer-management application deploys changesets adding `preferred_language`, backfilling data, and adding a constraint. After the new app writes data, rollback fails trying to drop the column due to a new dependency.

### Phase A — Prepare State

1. Create a lab database with `customer_profile` and synthetic data.
2. Write observable changesets for adding the column, backfilling, and adding the constraint.
3. Run `update` and record history, schema, and row counts.
4. Create a simulated dependency from another object/service.
5. Generate rollback SQL and review `DROP`/`DELETE` statements.

### Phase B — Induce Rollback Failure

1. Run rollback in the lab to trigger a dependency or privilege error.
2. Save logs and identify the failing changeset/statement.
3. Check which changesets rolled back and how history changed.
4. Inspect remaining columns, data, constraints, and dependencies.
5. Check Liquibase locks and DBMS sessions.

### Phase C — Compare Recovery Options

1. Fix the failing condition and test retrying rollback on one clone.
2. On another clone, design a forward fix retaining the column while keeping old-app compatibility.
3. Take a backup and practice restoring into a fresh database.
4. Compare remaining data, history, duration, and blast radius.
5. Pick the strategy matching data-preservation and RPO/RTO requirements.

### Phase D — Reconciliation

1. Verify schema/data reached the target state.
2. Read history and confirm which changesets remain recorded.
3. If reconciliation is needed, define an exact scope and test on a clone.
4. Check `status`, `validate`, and SQL preview.
5. Run smoke tests with the target application version.

**Pass criteria:** able to distinguish rollback failures caused by privileges, dependencies, transactions, or data; identify which changesets reversed; choose among retry, manual recovery, forward fix, or restore; keep history consistent with the database; and prove the application works post-recovery.

## 19. Recovery Strategy Selection Checklist

- [ ] Halted retries/pipelines and identified active processes/sessions.
- [ ] Saved logs, rollback SQL, changesets, versions, and command scope.
- [ ] Read `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- [ ] Inspected actual schema/data rather than inferring solely from history.
- [ ] Identified which changesets rolled back cleanly and which failed.
- [ ] Verified DBMS DDL transaction/implicit-commit behavior.
- [ ] Checked privileges, ownership, dependencies, constraints, and consumers.
- [ ] Quantified new data at risk of loss if rollback continues.
- [ ] Decided among retry, manual rollback, forward fix, or restore/PITR.
- [ ] Tested the strategy on an equivalent clone/staging database.
- [ ] Defined RPO/RTO and transactions requiring replay/reconciliation if restoring.
- [ ] Checked the application/schema compatibility matrix.
- [ ] Did not edit/delete history or release locks via ad-hoc SQL.
- [ ] Reconciled history only after proving database state.
- [ ] Ran `validate`, `status`, SQL preview, and post-checks on schema/data.
- [ ] Ran smoke tests, reopened traffic under control, and monitored post-recovery.
- [ ] Recorded decisions, operator, timestamp, and outcomes.

## 20. Self-Check Questions

1. Why does a failed rollback command not prove the database remained intact?
2. What intermediate states can a multi-changeset rollback leave behind?
3. Why does implicit DDL commit break rollback atomicity?
4. How must Liquibase locks and DBMS locks be distinguished?
5. When is it appropriate to fix privileges and retry rollback?
6. Why can a new object dependency cause a `dropColumn` rollback to fail?
7. When should manual recovery be used and what checkpoints are needed?
8. How does a forward fix help when new data has already been used by applications?
9. When is restore/PITR better than rollback or forward fix?
10. How do full restore and selective recovery differ in consistency and data-loss scope?
11. Why must you test-restore into a separate database before cutting over?
12. What must history reconciliation prove beforehand?
13. Why must `DATABASECHANGELOG` never be deleted to force Liquibase to rerun?
14. How does expand–migrate–contract reduce the risk of destructive rollbacks?
15. Beyond schema and history, what else must be verified after recovery?

## Conclusion

When a rollback fails, **never assume the database reverted or remained untouched**. Stop retries, preserve logs, identify completed changesets and statements, and reconcile `DATABASECHANGELOG`, locks, schema, data, and application versions. If the failure stems from a fixable condition and rollback remains safe, preview and retry; if rollback is no longer appropriate, choose manual recovery or forward fix via a new changeset; if data is lost/corrupted beyond reconstruction, evaluate restore/PITR alongside a replay/reconciliation plan. Synchronize history only after proving the database matches that state. Designing rollbacks, backups, compatibility, and recovery rehearsals upfront helps **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** minimize downtime and protect data when deployments fail.
