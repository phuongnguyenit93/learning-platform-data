# Previewing Rollback SQL with the Corresponding Rollback Commands

## 1. Why Preview Rollback SQL Before Execution?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Beyond running migrations and integrating Spring Boot or CI/CD across multiple environments, operators must know **how the database will change if it needs to revert to an earlier checkpoint**. This is the goal of the **Rollback** chapter, especially **previewing rollback SQL**.

Suppose a release just added column `customer_account.status_code`, seeded reference data, and created an index. The new application hits an error, so the team wants to roll back. Before executing, you must answer:

1. Which changesets will be selected for rollback?
2. Which `DROP`, `ALTER`, `DELETE`, or SQL statements does Liquibase plan to generate?
3. Does statement ordering respect dependencies across tables, columns, and constraints?
4. Will any statement destroy data or affect records created after the migration?
5. Is rollback viable on the current DBMS, Liquibase version, and database history?
6. Do we also need an application rollback, writer pause, backup restore, or compensating migration?

Commands such as `rollback-sql`, `rollback-count-sql`, and `rollback-to-date-sql` are used to **generate planned SQL for a rollback operation** before executing the corresponding rollback commands. They assist with review, inspection, and approval; **they do not guarantee the SQL will run cleanly, fully recover data, or remain safe under all runtime conditions**.

This lesson focuses on choosing the right preview command, verifying changeset scope, reading generated SQL, handling cases without suitable rollbacks, and turning preview into a control gate in deployment pipelines.

## 2. Distinguishing Rollback Preview from Actual Rollback

Liquibase has two operation groups:

| Group | Examples | Behavior |
|---|---|---|
| **Preview** | `rollback-sql`, `rollback-count-sql`, `rollback-to-date-sql` | Computes rollback scope from changelog and history, then outputs planned SQL; does not execute rollback SQL against business data |
| **Execute** | `rollback`, `rollback-count`, `rollback-to-date` | Executes rollback per specified criteria and updates history per Liquibase mechanics |

These command names follow modern Liquibase CLI kebab-case style. Older versions/documentation use camelCase names like `rollbackSQL`, `rollbackCountSQL`, or `rollbackToDateSQL`. Always verify exact syntax and features against documentation/help for **the exact Liquibase version pinned by your project**, rather than mixing conventions across versions.

A preview command typically needs **a connection to the target database** because Liquibase must read `DATABASECHANGELOG` and related metadata to determine which changesets were deployed. Previewing does not mean executing rollback SQL, yet it still requires connection configuration, metadata read privileges, and security compliance.

### 2.1. Preview Is Not a Full-System Dry Run

A generated SQL file cannot simulate:

- Live locks, timeouts, contention levels, and impact on active transactions.
- New or modified data written since the preview was generated.
- Impact on applications actively using tables, columns, indexes, views, or constraints about to change.
- Downstream impacts such as CDC, reporting, caches, event streaming, or data exported to external systems.
- Whether the DBMS rolls back DDL inside transactions or performs implicit commits.
- Values lost to DROP, DELETE, or irreversible data transformations.

Therefore, the right workflow is not **preview → blind trust → execute**, but **determine scope → preview → review SQL and data → test → approve → execute under monitoring → post-verify**.

## 3. Three Common Ways to Define Rollback Scope

| Goal | Preview command | Corresponding execution command | Boundary to verify |
|---|---|---|---|
| Return to a tag recorded in history | `rollback-sql --tag=...` | `rollback --tag=...` | Changesets after the tag marker |
| Revert a number of recent changesets | `rollback-count-sql --count=...` | `rollback-count --count=...` | Number of changesets to revert |
| Return to state at a point in time | `rollback-to-date-sql --date=...` | `rollback-to-date --date=...` | Execution timestamp in history |

These are **three distinct selection methods**. They may yield the same set of changesets on a specific database, yet tag, count, and timestamp must never be assumed equivalent. Only after inspecting history and the affected changeset list can you confirm their scopes match.

### 3.1. Which One Should You Choose in Practice?

- **Tag:** usually fits well-managed release markers placed intentionally, such as after a stable deployment.
- **Count:** useful when you know the exact count of trailing changesets to undo and history has not been altered by other steps.
- **Date:** useful when targeting a point in time, though sensitive to timezones, timestamps, and interleaved deployments.

Do not choose a count merely because `update-count --count=2` was run earlier. Other changesets may have applied since, causing `rollback-count --count=2` to target a different set.

## 4. Preparing an Example with Clear History

Suppose a test database has table `customer_account(id, email)`. A root changelog contains three changesets:

- `001`: create catalog table `account_status_catalog`.
- `002`: seed status code `ACTIVE`.
- `003`: add nullable column `status_code` to `customer_account`.

Self-contained YAML example for these three steps:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-status-catalog
      author: migration-team
      changes:
        - createTable:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  type: varchar(20)
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            tableName: account_status_catalog

  - changeSet:
      id: 002-seed-active-status
      author: migration-team
      changes:
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: ACTIVE
      rollback:
        - delete:
            tableName: account_status_catalog
            where: "code = 'ACTIVE'"

  - changeSet:
      id: 003-add-status-code
      author: migration-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: status_code
                  type: varchar(20)
      rollback:
        - dropColumn:
            tableName: customer_account
            columnName: status_code
```

Explicit `rollback` blocks make the generated SQL easy to anticipate. However, **they are safe only under lab database assumptions**:

- `dropColumn` will destroy data in `status_code` if the application has already started writing to it.
- `delete` of code `ACTIVE` may be blocked by foreign keys or corrupt referential data if records use that code.
- `dropTable` is unsuitable if the table is used by the application or has dependent objects.

When building labs, never use real production tables. An example rollback that *can generate SQL* does not prove the rollback *can restore business state*.

### 4.1. History After Applying All Three Changesets

In the lab database, `DATABASECHANGELOG` might contain records such as:

| ID | AUTHOR | FILENAME | EXECTYPE |
|---|---|---|---|
| `001-create-status-catalog` | `migration-team` | Logical path of the changelog | `EXECUTED` |
| `002-seed-active-status` | `migration-team` | Logical path of the changelog | `EXECUTED` |
| `003-add-status-code` | `migration-team` | Logical path of the changelog | `EXECUTED` |

The actual `FILENAME` value depends on the logical path when Liquibase loads the file; do not guess it from examples. Together `id`, `author`, and `FILENAME` form the changeset identity; `MD5SUM` helps detect content changes.

Before any rollback, query live history and identify your project's metadata schema/table name. If the application connects to multiple databases, each database has its own history; never use staging history to decide production rollback scope.

## 5. Previewing by Count with `rollback-count-sql`

Suppose the three example changesets have been applied and we want to undo the last two steps: seeding `ACTIVE` and adding column `status_code`.

### 5.1. Syntax

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count-sql --count=2
```

Where:

- `--changelog-file` selects the root changelog managing history.
- `rollback-count-sql` requests SQL output for a count-based rollback.
- `--count=2` specifies two changesets to evaluate for rollback per current history and configuration.

Provide the database connection and relevant context options, but never embed usernames/passwords in examples or publicly shared logs.

### 5.2. What Might the Planned SQL Look Like?

If the two most recent changesets are indeed `003` and `002`, the logical scope is **reversing 003 first, then 002**:

```sql
-- Illustrative SQL concept, NOT verbatim Liquibase output.
ALTER TABLE customer_account DROP COLUMN status_code;
DELETE FROM account_status_catalog WHERE code = 'ACTIVE';
```

Depending on the DBMS, Liquibase may emit different SQL, adding schemas, quoting, delimiters, history operations, or coordination statements. Never use this illustrative snippet as a substitute for actual SQL preview; inspect the output Liquibase generates against the exact target database and changelog.

**Two issues to review:** first, dropping the column can lose data; second, DELETE may violate foreign keys. If new dependencies arose after the update, the original rollback set may no longer be safe despite valid SQL syntax.

### 5.3. Comparison with the Execution Command

The corresponding execution command is:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count --count=2
```

Never run this execution command merely to "test things out" on production. Beforehand, review the preview, confirm the changeset set, take backups, check operational conditions, and test rollback on a representative environment.

### 5.4. Count Is Neither SQL Statement Count Nor Business Change Count

A single changeset can create three indexes and add two constraints; `count=1` can still produce many rollback SQL statements. A data changeset can update millions of rows; count still treats it as one change unit.

Furthermore, `runAlways`, `runOnChange`, `MARK_RAN` preconditions, or history adjustments can make the relationship between changeset count, SQL statement count, and modified rows hard to infer from count alone. Inspect `EXECTYPE`, identities, and history ordering rather than trusting a bare number.

## 6. Previewing by Tag with `rollback-sql`

A tag is a marker attached in database history to represent a deployment state, such as before a major application release.

### 6.1. Setting an Intentional Tag Marker

One way to set a marker is the Liquibase `tag` command once the database is in the desired state. Syntax illustration:

```bash
liquibase tag --tag=baseline-before-status-migration
```

Changes applied **after this marker** become candidates for rolling back to the tag. Verify the tag recorded cleanly and check exactly which changeset it follows in `DATABASECHANGELOG`. Changelogs can also use the `tagDatabase` change type where appropriate; verify how the tag appears in history and behaves on rollback for your exact Liquibase version.

Do not mistake a tag name for a Git branch or data snapshot. **A tag only marks a point in history**; it does not back up table contents.

### 6.2. Previewing SQL to Return to a Tag

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-sql --tag=baseline-before-status-migration
```

The intent is to generate SQL reversing changes applied after the specified tag. The corresponding execution command:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback --tag=baseline-before-status-migration
```

In our example, if the tag was placed right after `001`, and `002` and `003` ran afterward, previewing rollback to the tag selects `003` and `002`. If the tag was placed after `002`, the scope is only `003`. Thus **the tag's position in history matters more than the tag's name**.

### 6.3. When Is Tag Better Than Count?

Tags are useful when:

- Multiple changesets may be added across releases, making counts hard to predict.
- You want to pinpoint a release boundary rather than "the last N steps."
- Review and approval workflows are anchored to release boundaries.

However, never reuse duplicate tag names or skip verifying tag values per environment. Two databases can share the same tag name while having different sets of changesets applied before/after the marker. For production rollbacks, check `DATABASECHANGELOG.TAG` on the production database, never relying on dev state.

## 7. Previewing by Timestamp with `rollback-to-date-sql`

Date-based rollback selects changesets by comparing execution history against a datetime boundary.

### 7.1. Syntax

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-to-date-sql --date="2026-11-18 10:30:00"
```

Corresponding execution command:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-to-date --date="2026-11-18 10:30:00"
```

The timestamp above is only a **hypothetical lesson value**, not valid for any real database. Before using the command, confirm datetime syntax for your Liquibase version, runtime timezone, how `DATEEXECUTED` is stored/displayed, and the exact meaning of your chosen boundary.

### 7.2. Timestamp Risks

The following situations can arise:

- Multiple changesets recorded within the same second or right next to the cutoff.
- Pipeline and database displaying time in different timezones.
- Running the command on environments A and B with the same datetime string but differing histories.
- New changesets applied between preview and execution.
- Needing to roll back one exact release while the timestamp slices across two mutually dependent phases.

Before trusting a datetime cutoff, query `DATEEXECUTED`/`ORDEREXECUTED` and verify exactly which changesets sit before and after it. When aiming to revert to an officially marked release, tags are usually easier to reason about than timestamps.

## 8. Other Preview Commands: Understanding Scope and Support

The three main commands above handle **already-deployed changesets** from history. Some Liquibase versions/editions also provide commands to generate rollback SQL for other scenarios, such as:

- `future-rollback-sql`: previews hypothetical rollback SQL for pending changesets before they are applied. This assesses recoverability of upcoming migrations, **not** actual rollback of already-executed changes.
- Variants targeting **a single specific changeset**, such as single-changeset preview commands in supported versions/editions, which may require identifier, author, filepath, and special flags.

Do not assume such specialized commands are available in every Liquibase Community/Secure release or version. Verify against your live CLI and licensing policy. **This lesson's focus** remains the three command pairs for tag, count, and date, as they represent the three standard rollback boundary mechanisms.

## 9. Where Does Liquibase Get Rollback SQL?

Generated SQL depends on change type and rollback declaration:

1. **Automatic rollback by change type**: some changes like creating a table or adding a column have reverse actions supported by Liquibase.
2. **Explicit rollback in the changelog**: the author supplies reverse changes or rollback SQL.
3. **No safe automatic reversal**: many arbitrary data/SQL operations or destructive changes require explicit rollbacks, compensating migrations, or data restores.

YAML rollback block example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-customer-note
      author: migration-team
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: note
                  type: varchar(500)
      rollback:
        - dropColumn:
            tableName: customer_account
            columnName: note
```

The rollback block may generate `ALTER TABLE ... DROP COLUMN ...`, yet if the application has written `note` data, those values are lost. Reversibility of **structure** does not mean data is preserved.

### 9.1. DML Requires Precisely Scoped Rollback

Example of a changeset inserting a reference code:

```yaml
databaseChangeLog:
  - changeSet:
      id: 011-seed-reference-status
      author: migration-team
      changes:
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: PENDING
      rollback:
        - delete:
            tableName: account_status_catalog
            where: "code = 'PENDING'"
```

DELETE is safe only when this code is not yet referenced by business data and is not relied upon as a required value by the current application. Never write an unconditional `DELETE FROM account_status_catalog`, which could erase data outside the changeset.

### 9.2. Formatted SQL Requires Matching Rollback Directives

For formatted SQL changelogs:

```sql
--liquibase formatted sql
--changeset migration-team:012-create-audit-index
CREATE INDEX idx_audit_created_at ON audit_event (created_at);
--rollback DROP INDEX idx_audit_created_at;
```

The `--rollback` directive defines the reverse statement. `DROP INDEX ...` syntax varies by DBMS; verify on the target engine. A plain SQL file loaded via `sqlFile` does not automatically inherit formatted SQL changeset/rollback directives. You must declare rollback on the enclosing changeset or choose a supported mechanism.

### 9.3. `rollback-sql` Cannot Automatically Recover Lost Data

Risky cases:

| Executed change | Possible rollback SQL | Issue to resolve |
|---|---|---|
| `createTable` | `DROP TABLE` | Deletes all subsequently written data and may break dependencies |
| `addColumn` | `DROP COLUMN` | Loses new data in the column |
| `dropColumn` | Cannot accurately self-recover from DDL | Needs original data from backup/snapshot |
| `UPDATE` collapsing multiple values into one code | May have reverse update SQL | Cannot infer original values if mapping was many-to-one |
| `INSERT` reference data | `DELETE` inserted records | May be blocked by FKs or cause business errors |
| Type change `VARCHAR → NUMERIC` | ALTER back to old type | Loses formatting such as leading zeros or currency formatting |
| Replace view | SQL restoring old definition if provided | DBMS may restrict dropping/altering columns; privileges and dependencies |

A preview can clearly reveal destructive SQL, yet **does not warn about every business consequence**. Reviewers must know what kind of data could be lost and have a matching recovery plan.

## 10. How to Read and Review Rollback SQL Output

Do not just check whether the command produced SQL. Inspect in order:

### 10.1. Right Changeset List and Right Reverse Order

From `DATABASECHANGELOG`, list applied changesets by time/order. Match each changeset slated for rollback against each SQL section. Dependent steps must generally reverse in reverse order—for example, drop FKs first, drop columns next, and drop catalog tables last if safe.

If the SQL preview omits a required step or includes changes outside the release being reverted, **stop** and investigate. Never tweak `count` arbitrarily until the preview "looks right."

### 10.2. Does DDL Drop or Alter Constraints?

Look for statements like:

```sql
DROP TABLE ...
ALTER TABLE ... DROP COLUMN ...
ALTER TABLE ... DROP CONSTRAINT ...
DROP VIEW ...
DROP INDEX ...
```

These are statements worth reviewing, **not a script safe to execute blindly as a whole**. For each operation, answer: do other objects still depend on it? Must GRANTs be restored? Can old/new app versions tolerate it? Where will data in the column/table go?

### 10.3. Does DML Affect More Rows Than Expected?

Check `DELETE`, `UPDATE`, `TRUNCATE`, and `WHERE` clauses. See whether a data statement:

- Constrains strictly to IDs/markers owned by the changeset.
- Accidentally deletes data created by the application post-migration.
- Violates FKs, triggers, audit policies, or downstream logic.
- Resets values to defaults that no longer reflect business reality.
- Can be safely re-run if execution fails partway.

For critical data, run read-only queries to estimate affected row counts and prepare backups. Never assume data rollback is an exact mathematical inverse.

### 10.4. Quoting, Schemas, and DBMS Syntax

Verify whether table/column names require quoting, default schemas, catalogs, data types, and DBMS-specific syntax. A preview generated on PostgreSQL is not guaranteed to run on SQL Server. Commands must be generated and tested on the exact database type/version of the target environment.

### 10.5. Transactions, Locks, and Downtime Windows

Check for operations that hold heavy locks or rewrite tables. Liquibase may run individual changesets inside transactions when the DBMS supports it, yet never treat a multi-changeset rollback as a single global transaction. If half the rollback commits and the rest fails, the database may be left in an intermediate state needing verified remediation.

## 11. Inspecting History Before Previewing Rollback

A read-only SQL query against the default metadata table:

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM,
       TAG
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED DESC, DATEEXECUTED DESC;
```

Goals:

1. Confirm what state the database is actually in.
2. Identify the real tag or timestamp instead of guessing from a release name.
3. Identify the last N changesets in history when considering count.
4. Inspect `ID`, `AUTHOR`, `FILENAME`, and special execution types.
5. Spot changes outside the intended deployment.

The `DATABASECHANGELOG` table name and schema can be customized. If your project uses a non-default name/schema, query the exact metadata of the target connection. Never infer history from source code alone: a changeset existing in the repository may not have executed on that database.

### 11.1. Why Can't You Just Compare Against the Latest Changelog?

A rollback requires the definitions and reverse SQL of **already-deployed** changesets. If a team deletes old changelog files, edits `id`/`author`, or moves paths without preserving `logicalFilePath`, Liquibase may no longer locate or match the changeset that needs reversing.

Therefore, changelogs must be version-controlled with preserved history traceability. Never edit already-run changesets just to "fix a rollback" without assessing checksums and other environments. Mandatory adjustments must follow a separately reviewed and tested process.

## 12. Preview and Execution Must Use Identical Configuration

Suppose a pipeline wants to roll back two changesets on a staging database. Configuration factors affecting output include:

- Root changelog and all included files.
- Liquibase version, edition, and extensions.
- JDBC URL, database, schema/catalog, and driver.
- Context filters, label filters, and related changeset selection rules.
- Properties, variables, and search path/classpath.
- State of `DATABASECHANGELOG` at execution time.

For example, a preview command with filters:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=staging \
  --label-filter=release-candidate \
  rollback-count-sql --count=2
```

When executing for real, ensure identical environment and scope:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=staging \
  --label-filter=release-candidate \
  rollback-count --count=2
```

Context/label option names and semantics may vary by Liquibase version; never arbitrarily alter flags between the two commands. Moreover, even with identical syntax, **history can shift** if another pipeline runs a migration between preview and rollback. Re-check history and restrict concurrent runs.

### 12.1. Never Treat a Preview from Another Environment as Sufficient Proof

Staging may have run an extra changeset compared to production; production has larger data volumes or a different DBMS configuration. Therefore:

- Previewing on staging is useful for rehearsing the workflow.
- Formal pre-rollback preview for production must run against production's actual history.
- Data-recovery testing should happen on a copy with representative data, never live trial queries followed by a production rollback.

Preview artifacts should record timestamp, commit, environment, Liquibase version, tag/count/date, and affected IDs so reviewers know which state they apply to.

## 13. Differences Between `update-sql` and `rollback-sql`

In migration workflows, these two preview families travel together yet serve different goals:

| Criterion | `update-sql` | `rollback-sql` and variants |
|---|---|---|
| Change direction | Forward from current state toward pending changesets | Backward toward a history checkpoint |
| Logic source | Unapplied changesets and runtime config | Applied changesets plus rollbacks resolved by Liquibase |
| Main question | "If we deploy, what SQL will run?" | "If we revert, what SQL will run?" |
| Risks to review | Schema creation/edits, backfills, constraints | Dropping/altering objects, data loss, restoring compatibility |
| Sufficient for safety? | No, must test | No, must test |

For a release needing strong rollback readiness, ideally **review rollback viability even before running update**. For example, test update on a copy and inspect `rollback-count-sql` for the newly applied changesets; this confirms rollbacks exist and can be tested in a near-real environment.

## 14. Tag, Count, and Date Rollbacks in One Example

Suppose a lab database has this history:

| Order | Change | Hypothetical timestamp |
|---|---|---|
| 001 | Create catalog table | 09:00 |
| Tag `before-status-feature` | Mark stable state | 09:05 |
| 002 | Seed `ACTIVE` code | 09:10 |
| 003 | Add `status_code` column | 09:15 |

No other changesets exist in this range. Then:

- `rollback-sql --tag=before-status-feature` is expected to target changes after the tag: 003 and 002.
- `rollback-count-sql --count=2` is expected to target 003 and 002 as well, **provided** 003 and 002 are the two most recent rollback-eligible changes.
- `rollback-to-date-sql --date="2026-11-18 09:05:00"` can yield the matching scope **provided** the cutoff is interpreted consistently with history, timezone, and timestamp precision.

This equivalence is **only an assumption of the example**. If 004 was applied at 09:17, count=2 would select 004 and 003; tag or date would select 004 as well. If a precondition triggered `MARK_RAN` or history includes re-runs, the operator must inspect real output rather than guessing from change names.

Therefore, never build a rollback pipeline by loosely swapping among tag, count, and date; standardize on one release mechanism and verify changeset identities.

## 15. Spring Boot Integration: Rollback Should Not Depend on Startup

Spring Boot commonly integrates Liquibase like this:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

This setting primarily serves **startup updates**, not controlled approval and execution of tag/count/date rollbacks.

For production rollbacks, it is generally best to:

1. Separate rollback/migration jobs from application replica startup.
2. Use the exact versioned changelog artifact and consistent Liquibase configuration.
3. Require dedicated permissions and approval specifying the target database.
4. Temporarily control writers/application instances depending on the schema being rolled back.
5. Review SQL and test rollback on a representative environment.
6. Execute rollback once an application compatibility plan is in place.
7. Allow applications to start/resume writes only after post-verification passes.

Watch closely for this scenario: the pipeline finishes rolling back the schema, then a new Spring Boot instance boots with Liquibase auto-run enabled and immediately re-executes the now-pending changesets from its packaged changelog. `DATABASECHANGELOGLOCK` coordinates concurrent migrations, yet **does not stop reapplying a changeset after rollback**. Migration ownership and execution timing must be unified.

## 16. CI/CD: Turning SQL Preview into a Release Gate

A rollback workflow can follow this diagram:

```text
Need for rollback detected
          |
          v
Confirm error + recovery checkpoint
          |
          v
Choose tag / count / date
          |
          v
Read live DATABASECHANGELOG
          |
          v
Generate corresponding rollback-sql
          |
          v
Review affected IDs + SQL + data + dependencies
          |
          v
Test rollback on representative database
          |
          v
Approval and application/writer control
          |
          v
Execute corresponding rollback
          |
          v
Reconcile history, schema, data, application
```

### 16.1. Details to Record in the Approval Ticket

| Detail | Example or requirement |
|---|---|
| Target environment | Specific system's production, never vague "main database" |
| Root changelog | Resource path and deployed commit/artifact |
| Versions | Liquibase/driver/DBMS versions and any extensions |
| Checkpoint selection | Tag, count, or timestamp matching version syntax |
| Selected changesets | ID + AUTHOR + FILENAME and rollback order |
| Planned SQL | Preview command output from the exact target database |
| Risk assessment | DROP, DELETE, data loss, indexes, FKs, locks, application impact |
| Recovery plan | Backups, point-in-time recovery, compensating migration, or data handling |
| Test results | Logs, runtime, schema/data/consumer verification |
| Approver | Engineering/operations role per project policy |

SQL previews may reveal table names, reference data, or infrastructure details. Store them only in appropriately access-controlled artifact/log systems. Never print credentials/secrets in files or reports.

### 16.2. Recheck Right Before Rollback

Between review and execution, confirm no new changeset altered the database's scope. If one did, **invalidate the old approval, generate a fresh preview**, and re-verify IDs and SQL. This follows the same principle as guarding against blind retries of `update-count`: the same count no longer guarantees the same changeset set once history shifts.

## 17. Common Errors When Previewing Rollback SQL

| Symptom | Possible cause | Resolution |
|---|---|---|
| `rollback-sql` cannot find tag | Tag not recorded, misspelled, or wrong database/schema history | Check `DATABASECHANGELOG.TAG` on the exact target |
| Count preview selects wrong changesets | New changes applied post-release or history differs from expectation | Verify ID/author/file/order, not just count |
| Date preview differs from expectation | Wrong timezone, timestamp, or cutoff point | Inspect `DATEEXECUTED` and range near the cutoff |
| Rollback SQL fails to generate | Change lacks auto rollback, missing declaration, or misconfiguration | Add rollback/compensating migration plan and test |
| SQL contains unexpected DROP TABLE/DROP COLUMN | Structural rollback may destroy new data | Inspect data and app usage; consider backup or forward fix |
| Preview succeeds yet rollback errors at runtime | Dependencies, FKs, privileges, locks, data, or DBMS mismatch | Test on a copy; verify privileges and live state |
| Changeset not found in changelog | Old file deleted/moved or id/author/path altered | Restore historical changelog; check `logicalFilePath` |
| Staging and production generate different SQL | Differing DBMS, history, config, or data | Preview separately per environment; never reuse across envs |
| Rollback finishes then auto-updates back | Another app/worker still has automatic Liquibase update enabled | Unify migration ownership and release schedule |
| `rollback-count` does not undo last `update-count` | The two change sets no longer align | Determine scope from history; use an appropriate tag/marker |
| Partial rollback applied | Non-transactional DDL or error mid-sequence | Stop, inspect schema/data and history, plan continuation |
| Previewed SQL yet still unsure how much data will be lost | Preview shows SQL syntax, not a data-quality report | Query estimated affected rows, back up, reconcile separately |

Never resolve these issues by deleting `DATABASECHANGELOG` rows, altering checksums, or jumping from preview straight to execution without understanding the scope. Those actions can drive Liquibase history out of sync with actual database state.

## 18. Hands-On Lab: Comparing Three Rollback Preview Modes

**Goal:** on an isolated PostgreSQL test database, use the same three-changeset changelog from section 4 to generate and compare rollback SQL by count, tag, and date. Never practice on a production database.

### Step 1. Create Data and History Checkpoints

1. Prepare table `customer_account(id, email)` in the lab database.
2. Use the changelog with changesets 001–003; define rollbacks for each step.
3. Apply `001` and record a tag right after 001.
4. Apply `002` and `003`, recording `DATEEXECUTED` and `ORDEREXECUTED` for each changeset.
5. Confirm `DATABASECHANGELOG` contains the expected rows and the tag name is queryable.

### Step 2. Generate SQL by Count

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count-sql --count=2
```

Record the two identifiers slated for reversal, statement ordering, and `DROP COLUMN`/`DELETE` statements.

### Step 3. Generate SQL by Tag

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-sql --tag=before-status-feature
```

Replace the tag name in the command with the **actual tag attached in step 1**. Compare the changeset list and SQL against the count result. If they differ, explain the difference from tag position or history.

### Step 4. Generate SQL by Date

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-to-date-sql --date="2026-11-18 09:05:00"
```

This is an illustrative timestamp: replace it with an actual timestamp from lab history and mind your timezone. Compare scope with the prior two commands rather than assuming they always match.

### Step 5. Assess Safety

Insert new test data into `status_code` and a record that may reference code `ACTIVE`. Check whether the previewed SQL would wipe data or be blocked by foreign keys. Explain why a `DROP COLUMN` statement can be validly generated by Liquibase yet still be unfit to execute.

### Step 6. Test Rollback Only When Qualified

After determining how to handle data and dependencies, test rollback on a **backed-up lab copy**. Inspect schema, data, history, privileges, and test application behavior. Never use standalone preview output as sole justification for a production rollback.

### Step 7. Test a Changed-History Scenario

Apply a changeset 004 to the lab database after generating the count=2 preview; re-run the preview. Explain why count now targets 004 and 003 instead of 003 and 002, and why pipelines must re-obtain approval whenever history changes.

**Completion criteria:** accurately state scope for each tag/count/date mechanism, spot hazardous SQL, identify data-rollback limits, and know when to stop and design a compensating migration or restore from backup.

## 19. Checklist Before Approving a Rollback

- [ ] Identified the reason for rollback and target application/database state.
- [ ] Chose the right mechanism (tag, count, or date) instead of an arbitrary number.
- [ ] Read `DATABASECHANGELOG` on the actual target database.
- [ ] Verified tag or timestamp, ID/AUTHOR/FILENAME, and changeset ordering.
- [ ] Locked exact root changelog, artifact, Liquibase/DBMS versions, and filters.
- [ ] Ran the corresponding `rollback-*-sql` command and securely saved output for review.
- [ ] Verified the selected changeset list before inspecting individual SQL statements.
- [ ] Audited DROP, DELETE, ALTER, index, FK, and dependent view operations.
- [ ] Estimated affected data and confirmed recoverability.
- [ ] Evaluated new data created post-migration, not only initial data.
- [ ] Tested rollback on a representative database and checked transactions/locks.
- [ ] Prepared backups, compensating migrations, or a forward-fix plan if rollback is non-reversible.
- [ ] Coordinated application rollback and controlled writers, jobs, and Spring Boot replicas.
- [ ] Re-checked history immediately before execution to avoid drift between preview and rollback.
- [ ] Defined post-verification for schema, data, privileges, performance, and `DATABASECHANGELOG`.
- [ ] Proceed with the actual rollback command only once scope, SQL, and recovery plan are approved.

**Conclusion:** previewing rollback SQL is a mandatory safety-mindset step before reversing migrations on important databases. `rollback-sql` uses a tag marker, `rollback-count-sql` uses changeset count, and `rollback-to-date-sql` uses a timestamp; each choice must be cross-checked against actual deployment history. SQL previews expose planned statements yet do not prove correctness for data, dependencies, or applications. Combine preview, review, representative-environment testing, deployment control, and post-verification to make rollbacks genuinely dependable.
