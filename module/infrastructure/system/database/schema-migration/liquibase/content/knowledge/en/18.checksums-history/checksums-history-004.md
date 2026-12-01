# Role and Consequences of clear-checksums

## 1. Context and Objectives

Liquibase uses **checksums** to verify consistency between changeset contents in the changelog and the deployment history stored in the database. When an already-run changeset is edited, the current checksum may differ from the value recorded in **DATABASECHANGELOG**. Liquibase typically raises a validation error to warn that migration history has changed.

The **clear-checksums** command is an administrative operation that clears stored checksums in the target database's history table. On the next update run, Liquibase recomputes checksums from the current changelog and writes the new values. This command is useful in certain maintenance or upgrade situations, but if misused it can **erase the signal that detects historical changesets were modified** without bringing the database schema to the state of the new content.

This lesson belongs to the **Checksums and History** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to understand how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on the **role and consequences of clear-checksums**: understanding exactly what the command affects, when it can be considered, what it does not do, and how to operate safely across dev, test, and production.

After this lesson, you should be able to:

1. Explain how checksums link changesets to DATABASECHANGELOG history.
2. Describe which field `clear-checksums` modifies and how it affects the next update.
3. Distinguish `clear-checksums` from `rollback`, `changelogSync`, `markNextChangeSetRan`, and `validCheckSum`.
4. Identify checksum mismatch cases caused by history edits, wrong changelog paths, version changes, or differing configurations.
5. Establish a pre/post-check procedure when clearing checksums, targeting the right database and avoiding concurrent runs.
6. Understand why `clear-checksums` is not a way to fix schema drift, does not re-run all migrations automatically, and does not restore data.
7. Establish a usage policy for the command in CI/CD and approval-gated release workflows.

## 2. Checksums and the DATABASECHANGELOG Table

### 2.1. Changesets Have Identity and History

A changeset is typically identified by Liquibase via the combination of:

- **id**: identifier assigned by the changelog author.
- **author**: creator or responsible team.
- **Changelog path**: location of the file containing the changeset, which can be normalized via `logicalFilePath` by design.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform-team
      changes:
        - createTable:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(150)
~~~

When the changeset executes, Liquibase records history into **DATABASECHANGELOG**. This table typically holds fields such as ID, AUTHOR, FILENAME, DATEEXECUTED, ORDEREXECUTED, EXECTYPE, MD5SUM, and change description, depending on version/configuration.

**DATABASECHANGELOG is an execution log**, not a complete copy of the schema or historical SQL contents. To accurately recover a previously deployed definition, the team still needs Git, release artifacts, backups, or corresponding storage archives.

### 2.2. What Role Does the Checksum Play?

Liquibase computes a checksum from the changeset content according to the rules of that tool version. The value is stored in the **MD5SUM** column of DATABASECHANGELOG. Although the column name includes "MD5", it should not be understood as a raw hash of the entire changelog file like a general file-checksum utility produces.

Checksums serve to detect when an already-recorded changeset has content differing from what Liquibase currently reads. They do not prove that:

- The database currently has every object described by the changelog.
- No DBA or application altered the schema manually.
- Business data has not been altered.
- SQL executed across all environments produced identical results.
- A changeset has been reviewed or is safe to re-run.

Checksums are one part of history verification; they must be combined with database metadata, schema/data checks, and source-control governance.

### 2.3. Illustrative State

Suppose changeset `001-create-customer` already ran on database `shop_test`:

| Attribute | Illustrative value |
|---|---|
| ID | 001-create-customer |
| AUTHOR | platform-team |
| FILENAME | db/changelog/customer.yaml |
| EXECTYPE | EXECUTED |
| MD5SUM | 9:abc... (illustrative value, not a real checksum) |

If the changeset content is edited after execution, the checksum computed from the current changelog may differ from the stored value. Liquibase may report **checksum validation failed** and halt the update, depending on the changeset type and compatibility rules.

This error is a warning to investigate. It should not be treated as an obstacle to erase so the pipeline can continue.

## 3. What Does clear-checksums Do?

CLI command:

~~~bash
liquibase --defaults-file=liquibase.properties clear-checksums
~~~

At a high level, `clear-checksums`:

1. Connects to the database specified by the current Liquibase configuration.
2. Clears the stored checksum values in **MD5SUM** of matching records in DATABASECHANGELOG on that database.
3. Does not delete changeset history rows.
4. Does not re-run SQL statements of already-executed changesets just because their checksums were cleared.
5. Leaves the next update run to recompute checksums from the active changelog and write the new values.

Exact command name, metadata schema resolution, and detailed behavior must be verified against the active Liquibase version. The key is the scope of the operation: **`clear-checksums` affects the historical checksums of the target database, not just a single changeset row chosen by the operator**.

### 3.1. Before and After clear-checksums

Before state:

| ID | EXECTYPE | MD5SUM |
|---|---|---|
| 001-create-customer | EXECUTED | 9:abc... |
| 002-add-customer-email | EXECUTED | 9:def... |
| 003-create-customer-view | EXECUTED | 9:ghi... |

After `clear-checksums`, illustrative:

| ID | EXECTYPE | MD5SUM |
|---|---|---|
| 001-create-customer | EXECUTED | NULL |
| 002-add-customer-email | EXECUTED | NULL |
| 003-create-customer-view | EXECUTED | NULL |

The rows remain. Information about ID, author, file, timestamp, and execution type is not deleted by clearing checksums. A `NULL` value indicates no checksum is currently recorded; on the next update, Liquibase can recompute it from the current changelog.

**Do not confuse "checksum cleared" with "changeset deleted".** The two operations have completely different meanings.

### 3.2. What Does Not Happen?

`clear-checksums` **does not**:

- Delete rows from DATABASECHANGELOG.
- Drop or recreate the DATABASECHANGELOG table.
- Automatically roll back schema/data changes.
- Automatically re-run all changesets marked EXECUTED.
- Edit changelog contents in Git.
- Fix wrong columns, tables, constraints, views, functions, or indexes in the database.
- Synchronize database drift with the changelog.
- Release DATABASECHANGELOGLOCK on its own.
- Verify whether the connected database is dev, test, or production.
- Make a modified changeset safe or business-correct.

Consequently, this command is not a substitute for a new migration, rollback, or recovery procedure.

## 4. What Happens on the Next Update?

Once checksums are cleared, Liquibase reads the changelog and recomputes checksums according to tool rules. Changesets already recorded in history are still recognized as having run; `clear-checksums` does not erase the `EXECUTED` status to turn them into pending changesets.

Simple example:

1. Changeset `001-create-customer` created the `customer` table.
2. The history record remains in DATABASECHANGELOG.
3. `clear-checksums` sets MD5SUM to NULL.
4. The next update computes the checksum from current changelog content and updates the stored checksum value.
5. Normal already-run changesets do not automatically re-run simply because MD5SUM was cleared.

However, changesets with special behavior such as **runOnChange** and **runAlways**, along with differences across Liquibase versions, require separate examination. Do not use `clear-checksums` as a re-run control mechanism; test on a database copy with the exact tool version before using it on systems with special changesets.

### 4.1. Why Recomputation Can Mask a Dangerous Edit

Suppose an old changeset created the `customer` table:

~~~yaml
- changeSet:
    id: 001-create-customer
    author: platform-team
    changes:
      - createTable:
          tableName: customer
          columns:
            - column:
                name: customer_id
                type: BIGINT
                constraints:
                  primaryKey: true
~~~

After it has already run in production, someone edits the historical changeset to add an `internal_flag` column. The production database does not have that column because the old changeset only created `customer_id`.

If an operator runs `clear-checksums` and then `update`, Liquibase may recompute and write the new checksum for the edited content, while the old changeset remains recorded as already executed. **Recomputing the checksum does not mean the CREATE TABLE command re-runs to add `internal_flag`.**

Dangerous result: the new checksum is accepted, yet the actual schema still lacks the column described by the current changelog. History loses the warning signal that the old changeset was modified.

The right fix in this case is normally to restore the historical changeset to its released content and create a **new changeset** to add the column.

## 5. When Can clear-checksums Be Considered?

This is a broad-impact maintenance operation. Only consider it when the root cause is identified and there is a reason supported by Liquibase documentation and your version.

Situations that may warrant evaluation:

### 5.1. Checksum Maintenance After a Liquibase Version Change

A Liquibase upgrade may involve changes in checksum handling or checksum versions. The tool often provides built-in compatibility and checksum-upgrade mechanisms; do not assume every version bump requires `clear-checksums`.

Before running it:

- Read the upgrade guide for the exact source and target versions.
- Inspect the actual checksum messages.
- Determine whether the issue is a changeset content edit or a checksum algorithm/format change.
- Test on a database copy with equivalent DATABASECHANGELOG history.
- Run `clear-checksums` only when required by version guidance or an approved operational plan.

### 5.2. Recomputing Checksums After an Intentionally Approved Change

An organization may have a special case requiring re-establishing checksums for existing history. Before using it, determine:

- Which changesets have already been applied.
- Whether current content corresponds to actual schema/data.
- Whether accepting new checksums would suppress warnings about historical edits.
- Which consistent policy will apply across other environments.

If the goal is merely changing database structure, **create a new changeset**. Do not run `clear-checksums` to accept a history edit and hope the database picks up the change.

### 5.3. Runbook Execution After Database Verification

If DBAs/SREs have a checksum-maintenance runbook for a specific database, the command may be part of that procedure. The runbook must state the target database/schema, approver, history backup, absence of concurrent migrations, and post-verification steps.

"The pipeline is red" or "we want to skip the checksum error to deploy" **is not a sufficient reason**.

## 6. When Should It Not Be Used?

| Situation | Why clear-checksums does not solve the real problem | More appropriate action |
|---|---|---|
| Edited an already-run changeset to add a column | Recomputing checksum does not execute ALTER TABLE | Restore old changeset and create a new changeset |
| Database lacks a table even though history says EXECUTED | This is schema drift or manual intervention | Inspect schema, compare environments, write a reconciliation migration |
| Want to re-run all migrations | Clearing checksums does not turn all changesets into pending | Design a rollback/database rebuild or dedicated replay process |
| Want to mark unrun changesets as ran | This is a history status change, not checksums | Evaluate `changelogSync`/`markNextChangeSetRan` via a dedicated procedure |
| Want to fix a partially failed DDL error | Must determine actual DBMS state | Inspect schema/transactions, recover or forward fix |
| Want to bypass a failed precondition | Checksums are unrelated to data conditions | Fix the precondition cause or data |
| Want to release a changelog lock | `clear-checksums` is not `release-locks` | Check running processes and use lock-management commands when eligible |
| Want to synchronize different environments | Each database has its own history and state | Inspect each database, use identical artifacts and a migration plan |
| Want to accept unreviewed SQL changes | The command can erase the signal detecting historical edits | Review Git, create a new changeset, and test |

A rule easy to remember: **`clear-checksums` changes stored checksum state; it does not fix the underlying cause that made checksums differ**.

## 7. Distinguishing clear-checksums from Other Liquibase Operations

History-management commands are easily confused because they all appear when handling databases in special states.

| Operation | Primary effect | Executes migration SQL? | Primary risk |
|---|---|---|---|
| **clear-checksums** | Clears stored checksums for recomputation on next update | Does not re-run normal changesets just because checksums were cleared | Accepting current content without verifying matching schema |
| **rollback** | Reverts database per rollback logic/tag/count/date | May execute declared/generated rollback SQL | Data loss or incomplete rollback |
| **changelogSync** | Marks unrun changesets as applied in history | Does not execute changes of marked changesets | History claims ran while schema was never created |
| **markNextChangeSetRan** | Marks the next pending changeset as ran per command semantics | Does not execute that changeset's changes | Misrepresenting database state |
| **validCheckSum** | Declares an accepted checksum for a specific changeset | Does not re-execute historical changes | Letting current content pass validation without impact review |
| **release-locks** | Releases the changelog lock state | Does not run migrations | Breaks coordination if a real job is still running |
| **update** | Executes eligible pending changesets | Yes | Alters real schema/data |

Exact command names, options, and behavior must be checked on your Liquibase version. The operations above **are not interchangeable**.

### 7.1. validCheckSum Is Not clear-checksums

`validCheckSum` is declared inside a changeset to allow a specific checksum to be treated as valid. It is narrower in scope than clearing checksums across an entire database, yet remains an exception requiring explanation and review.

Example showing placement:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 007-existing-view
      author: platform-team
      validCheckSum:
        - 9:checksum-value-approved
      changes:
        - sql:
            sql: SELECT 1;
~~~

The checksum string above is only a placeholder value to illustrate syntax—**do not use it in a real project**. Before adding `validCheckSum`, verify the accepted value, the reason for the difference, and the database state. Do not add wildcards or overly broad exceptions just to silence warnings.

### 7.2. changelogSync Is Not a Checksum Fix

`changelogSync` can be useful when synchronizing history for changes already applied by another process with full evidence. It marks changesets as executed in history without running their SQL.

If the database lacks the table/column yet the changeset is marked ran, the application can fail. Therefore, this is a state-management operation requiring before-and-after comparison against the real schema.

## 8. Analyzing Checksum Mismatches by Root Cause

Not every checksum mismatch has the same root cause.

| Symptom | Possible cause | What to do first |
|---|---|---|
| One old changeset has a different checksum after YAML/SQL edit | Deployed changeset was edited | Compare Git and release build; decide if the change should be a new migration |
| Many changesets differ simultaneously after a tool upgrade | Liquibase version or checksum calculation difference | Read upgrade docs, test on a copy with matching history |
| Only one database reports an error | That environment's changelog or history differs from others | Check FILENAME, ID, AUTHOR, MD5SUM, and actual artifact |
| Changeset has same id but different FILENAME | File moved/renamed, `logicalFilePath` changed | Identify changeset identity and `logicalFilePath` policy |
| Only comments/whitespace changed yet checksum differs | Formatting difference or content included by that version | Inspect the actual change; do not assume all whitespace is ignored |
| Checksum differs after property resolution | Different configuration values or parameter substitution | Check parameters and SQL per environment |
| History says executed but object does not exist | Schema drift, wrong history marking, or incomplete DB restore | Compare schema and DATABASECHANGELOG; plan reconciliation |

Checksums are not the sole evidence for determining migration state. Compare **changelog in Git**, **deployed artifact**, **DATABASECHANGELOG**, and **actual schema/data**.

## 9. Investigation Workflow Before Running clear-checksums

When encountering a checksum error, halt automated deployment and proceed in order.

### Step 1. Confirm the Exact Target Database

Verify JDBC URL, host, port, database name, metadata schema, and account. A `clear-checksums` command run against the wrong database can erase checksum signals in an unrelated environment.

On PostgreSQL, you can run a read-only query:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS schema_name,
    current_user AS login_name;
~~~

This reflects the current session; if Liquibase metadata lives in another schema, explicitly confirm where DATABASECHANGELOG resides.

### Step 2. Record History Before Any Change

Collect relevant rows from DATABASECHANGELOG:

~~~sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    md5sum
FROM databasechangelog
ORDER BY orderexecuted;
~~~

Illustrative query for PostgreSQL using the default table name. Adjust schema/table name to match your real configuration. Protect exported results because deployment history can reveal object names, release timestamps, and internal details.

Save the active changelog and artifact, Git commit, Liquibase version, error output, and relevant schema state so everything can be reconciled.

### Step 3. Compare Changeset Content

For the failing changeset:

- Compare the current file with the most recently deployed commit.
- Check id, author, and `logicalFilePath`.
- Determine whether content changes were intentional or an accidental history edit.
- Inspect expected SQL and existing database objects.
- Identify which environments ran which content version.

If a historical changeset was unintentionally modified, usually restore its old content and create a new changeset for the actual change.

### Step 4. Inspect Schema and Data

Verify the tables, columns, constraints, indexes, views, functions, or data the changeset was expected to create or alter. If the database has drifted, `clear-checksums` will not fix drift.

For potentially destructive DDL or backfills, evaluate backups, rollback capability, and transaction state before proceeding.

### Step 5. Decide Whether clear-checksums Is Truly Needed

Proceed only when there is a specific, approved reason backed by documentation for your Liquibase version. If the root cause has not been determined, stop to investigate further; do not clear checksums "to see if the error goes away".

## 10. Controlled Execution Procedure for clear-checksums

Once confirmed necessary:

1. **Define scope:** specific database/schema and all checksum records that will be affected.
2. **Choose timing:** avoid concurrent Liquibase jobs; notify database owners.
3. **Back up evidence:** save DATABASECHANGELOG records and the deployed artifact/changelog per policy.
4. **Check permissions:** use an approved migration/admin account without escalating unnecessarily to superuser.
5. **Verify configuration:** JDBC URL, database, history schema, contexts/labels, and CLI version.
6. **Run the command:** against the exact target database.
7. **Inspect results:** confirm checksums were cleared as expected while changeset history rows remain intact.
8. **Run validate:** validate changelog and checksums per tool version.
9. **Run status:** confirm pending changesets match the plan.
10. **Run update only if approved:** inspect expected SQL, verify schema, and monitor logs.
11. **Post-verify:** reconcile DATABASECHANGELOG, new checksums, actual schema, and data.
12. **Record audit trail:** log reason, operator, timestamp, environment, version, and outcome.

Illustrative CLI command:

~~~bash
liquibase --defaults-file=liquibase.properties clear-checksums
~~~

Afterward, you can run:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
~~~

If the release plan requires applying pending changesets and has approval:

~~~bash
liquibase --defaults-file=liquibase.properties update
~~~

**Do not run `update` merely because you just ran `clear-checksums`.** Confirm that `update` is a required step of the current release workflow. Depending on version, `validate` may require a database connection and checksum verification; observe the actual output carefully.

## 11. Impact Across Environments

Each database has its own DATABASECHANGELOG table. If an application has dev, test, staging, and production, running `clear-checksums` on dev **does not automatically clear checksums** in the other databases.

| Environment | Action | Required controls |
|---|---|---|
| Dev | May test on personal/team databases | Ensure shared dev is not targeted by mistake and document the cause |
| Test/QA | Run only under test procedures and selected artifacts | Keep history reproducible to verify migrations |
| Staging | Test production-like procedure | Verify matching DBMS, Liquibase versions, and representative data |
| Production | Approved administrative operation | Evidence backup, no concurrent jobs, target verification, and post-checks |

Do not run `clear-checksums` in every environment just to make MD5SUM values "look identical". Checksums are computed from the content each database receives on its next update; each database's history may differ due to different rollout progress.

When promoting a release, use **the exact same tested changelog artifact** across environments. If one database has different history, resolve its specific root cause rather than clearing checksums across the board to hide differences.

## 12. Interaction with runOnChange and runAlways

These two attributes alter how Liquibase handles already-run changesets:

- **runOnChange: true** permits re-running a changeset when checksum-affecting content changes.
- **runAlways: true** requests executing the changeset on every eligible update.

`clear-checksums` is not a way to trigger these two mechanisms. When checksums are cleared, content comparison and re-run decisions for changesets with special attributes can depend on history state, version, and change type. Therefore, if a changelog contains `runOnChange` or `runAlways`, **test on a database copy with the exact Liquibase version** before operating on critical environments.

Key principles:

- Do not use `clear-checksums` to force views/functions to re-run.
- Do not use `runAlways` for destructive DDL or non-idempotent DML.
- Do not edit a historical `runOnChange` changeset from an old release and then run an old artifact after a new release.
- Do not treat a recomputed checksum as proof that the database definition was replaced.

If the goal is updating a view/function definition, manage the `runOnChange` changeset by design and inspect generated SQL. If the goal is changing schema/data, create a new changeset.

## 13. Checksums, Preconditions, and Schema Drift

**Preconditions** check conditions before a changeset executes, such as whether a table exists or violating row count equals 0. **Checksums** verify whether a recorded changeset's content still matches the current changelog. The two mechanisms complement rather than replace each other.

Example changeset requiring the `customer` table to exist with no NULL emails:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 011-add-customer-email-index
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customer
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM app.customer
              WHERE email IS NULL
      changes:
        - createIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_email
            columns:
              - column:
                  name: email
~~~

This example assumes the table has an `email` column and data satisfies the condition. If the schema changed outside Liquibase, preconditions may catch certain discrepancies, though they are not a full schema-comparison tool.

**Schema drift** is when the database state diverges from the expected state defined by source code/deployment standards. For example, a DBA manually adds a column, a table is dropped, an index is altered, or privileges are granted outside the changelog. `clear-checksums` neither detects nor repairs such drift.

Handling drift requires:

1. Capturing the actual schema.
2. Comparing it against the changelog and history.
3. Determining whether manual changes were valid.
4. Deciding on reconciliation via new changesets, restore, or a special procedure.
5. Testing before updating Liquibase history.

Do not use `clear-checksums` as a "schema sync" step.

## 14. Operational and Security Risks

### 14.1. Clearing Checksums on the Wrong Database

Because the command operates on the active connection configuration, a wrong JDBC URL or profile can clear checksums in production while the operator thinks they are working on test. Before running it, verify host, database, metadata schema, user, and environment allowlist.

### 14.2. Multiple Concurrent Jobs

An `update` job and a `clear-checksums` job accessing history simultaneously can conflict or produce hard-to-explain states. Designate a single migration owner, check `DATABASECHANGELOGLOCK` status, and coordinate maintenance windows.

Do not manually release changelog locks just because `clear-checksums` is waiting. Verify the lock-holding job has actually finished before taking any administrative action.

### 14.3. Loss of Audit Evidence

Checksums are part of the trail for detecting changeset edits. Clearing all checksums without preserving the reason and prior values weakens future investigations. Store related records per security policy: ticket, commit, Liquibase version, and approver.

### 14.4. Accounts and Permissions

Use only accounts authorized for history administration. Never place passwords in logged command lines, changelog files, or documentation. Grant least privilege and revoke temporary maintenance permissions once complete per policy.

### 14.5. Do Not Use Manual SQL UPDATE on MD5SUM

Do not replace Liquibase commands with:

~~~sql
-- Illustrative ONLY — do NOT run manually:
UPDATE databasechangelog
SET md5sum = NULL;
~~~

Directly updating the history table bypasses Liquibase logic, locking, validation, and compatibility behavior. If checksums must be cleared, use the tool-supported command after verifying version and scope.

## 15. Post-Execution Verification

After `clear-checksums`, do not rely merely on exit code 0. Verify across multiple layers.

### 15.1. Check the History Table

Before `update`, you can confirm MD5SUM was cleared as expected while history rows remain. After `update`, verify checksums were recomputed for the changesets Liquibase evaluated and updated.

~~~sql
SELECT
    id,
    author,
    filename,
    exectype,
    md5sum,
    dateexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

This query is illustrative; history table name/schema depend on configuration. Do not manually edit results if unexpected rows appear.

### 15.2. Check the Actual Schema

Select objects associated with the changeset that originally reported the checksum mismatch. In PostgreSQL, inspect tables, columns, constraints, indexes, views, or functions via system catalogs/`information_schema`. Compare against changeset content and the deployed release.

### 15.3. Check Pending Status

Run:

~~~bash
liquibase --defaults-file=liquibase.properties status --verbose
~~~

Check which changesets are pending. If an already-run historical changeset appears pending, stop and investigate ID/author/FILENAME, `logicalFilePath`, history, and changelog configuration. Do not run `update` blindly to see what happens.

### 15.4. Check Application Functionality

If the changeset affects tables, views, functions, or permissions, test dependent application flows. A valid checksum does not guarantee the application is compatible with the current schema.

## 16. Scenario Example: Historical Changeset Edited

Suppose a team released a changeset creating the **app.invoice** table in dev, test, and production. A pull request accidentally edited the old changeset to add the `source_system` column.

### 16.1. What Not to Do

Do not immediately run:

~~~bash
liquibase clear-checksums
liquibase update
~~~

This can cause Liquibase to recompute the checksum for the new content without re-executing the normal already-recorded changeset. Production can still lack the `source_system` column while history stops warning about the checksum mismatch.

### 16.2. The Right Approach

1. Halt the deploying pipeline.
2. Identify which environments have already released the changeset.
3. Restore the old changeset content in Git to the exact version that ran.
4. Create a new changeset, e.g. `012-add-invoice-source-system`, using `addColumn`.
5. Run `validate`, `status`, and `update-sql` on dev/test.
6. Verify the column and data after migration.
7. Promote the same tested artifact to production.
8. Keep both old and new changeset history for traceability.

Example new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 012-add-invoice-source-system
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: invoice
      changes:
        - addColumn:
            schemaName: app
            tableName: invoice
            columns:
              - column:
                  name: source_system
                  type: VARCHAR(50)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: invoice
            columnName: source_system
~~~

The `dropColumn` rollback will delete `source_system` data written after adding the column. Therefore, use it only if that data can be discarded or has a recovery plan. This illustrative example does not assert whether nullable/NOT NULL fits every business requirement.

## 17. Scenario Example: Liquibase Upgrade

An organization upgrades Liquibase and sees different checksum messages on some databases. Do not clear checksums in bulk right away.

Procedure:

1. Record CLI/Library versions before and after the upgrade.
2. Read the release notes and upgrade guide for the exact version.
3. Determine whether the checksum mismatch stems from changeset content or a change in checksum handling.
4. Test the upgrade on a database copy with representative DATABASECHANGELOG history.
5. Run `validate` and observe how the tool handles checksums.
6. If official documentation requires `clear-checksums`, define target databases, timing, and scope.
7. Execute per runbook with no concurrent Liquibase jobs.
8. Run `validate`/`status`/`update` per plan and compare schema against baseline.
9. Record results so remaining environments follow the exact same procedure.

Do not assume every Liquibase upgrade requires `clear-checksums`; many versions handle checksum version transitions automatically. Follow the documentation for your specific release.

## 18. Spring Boot and CI/CD Integration

In Spring Boot, Liquibase can run on application startup when the dependency and configuration are enabled. In CI/CD, Liquibase can be invoked from a separate migration job. Either way, `clear-checksums` remains an **administrative operation on the target database** and should never run automatically as a default step on every deploy.

A safe CI/CD workflow:

1. Identify the commit and changelog artifact.
2. Pin Liquibase, Java, and JDBC driver versions.
3. Verify JDBC URL, database, schema, and user.
4. Check status of other migration jobs and DATABASECHANGELOGLOCK.
5. Run `validate` and analyze any checksum mismatch.
6. Compare the current changelog with Git/release history.
7. If a valid reason exists, obtain approval for `clear-checksums` per runbook.
8. Execute on the exact environment; do not run concurrently with `update`.
9. Validate, check status, review expected SQL, and inspect schema afterward.
10. Run `update` only when pending changesets are confirmed and approved.
11. Record ticket, logs, before/after checksums, and operator.

If Spring Boot self-migrates production, ensure no other replica or CI job runs checksum maintenance simultaneously. For this special operation, a standalone migration job is usually easier to control, though the final choice depends on architecture.

**Never configure a pipeline to automatically call `clear-checksums` whenever it hits a checksum error.** Doing so turns a critical safety alarm into a silently disabled check.

## 19. Short Operator Runbook

When receiving a checksum mismatch alert:

**Stop**
- Do not run `clear-checksums` immediately.
- Do not repeatedly re-run `update`.
- Do not edit DATABASECHANGELOG directly.
- Do not run `release-locks` without verifying real running jobs.

**Investigate**
- Is this the right database/schema/user?
- Which changeset id/author/filename reported the error?
- How does current content differ from the released version?
- Does the actual schema reflect the new content?
- Did the Liquibase version change?
- What checksums and states do other environments have?

**Decide**
- Old changeset accidentally edited: restore old version, create a new changeset.
- Database drift: plan schema/data reconciliation.
- Tool upgrade: follow official upgrade guide.
- Approved checksum maintenance: run `clear-checksums` on the right database per runbook.

**Post-verify**
- Check MD5SUM and DATABASECHANGELOG.
- Run `validate`/`status`.
- Inspect actual schema and data.
- Save evidence and close the incident only once state is clear.

## 20. Self-Check Questions

**Question 1:** Does `clear-checksums` delete changeset records from DATABASECHANGELOG?

**Answer:** No. It clears stored checksums across the target database; changeset history metadata remains.

**Question 2:** After `clear-checksums`, will Liquibase re-run all previously executed CREATE TABLE statements?

**Answer:** No. The command does not erase executed status and is not intended to replay all changesets. Changesets with special behavior must be tested separately per version.

**Question 3:** A historical changeset was edited to add a column. Will `clear-checksums` automatically add that column to production?

**Answer:** You should not expect that. Normal changesets remain recorded as executed; recomputing checksums does not re-execute old SQL. Restore history and create a new changeset.

**Question 4:** Can you run `clear-checksums` on dev to fix checksums in production?

**Answer:** No. Each database has its own history; the command affects only the database the current configuration connects to.

**Question 5:** Does `clear-checksums` release DATABASECHANGELOGLOCK?

**Answer:** No. Changelog locking is a separate mechanism; inspect running processes and use the `release-locks` procedure when eligible.

**Question 6:** When should `clear-checksums` be considered?

**Answer:** When there is a verified checksum-maintenance cause, version documentation supports it, and an explicit approval workflow is followed—not to bypass an uninvestigated error.

## 21. Pre- and Post-clear-checksums Checklist

### Before running

- [ ] Confirmed exact database, host, metadata schema, and user.
- [ ] Recorded Liquibase, Java, JDBC driver versions, and changelog artifact.
- [ ] Identified which changeset reported a mismatch and the most likely cause.
- [ ] Compared changelog contents against deployed Git/release history.
- [ ] Verified actual schema/data rather than relying only on checksums.
- [ ] Saved DATABASECHANGELOG evidence and related details per policy.
- [ ] Confirmed no concurrent Liquibase jobs are running.
- [ ] Have a documented reason, approval, and runbook for `clear-checksums`.
- [ ] Understood the operation affects target database checksums broadly.

### After running

- [ ] Confirmed history records still exist.
- [ ] Confirmed checksums were recomputed on the planned update run.
- [ ] Ran `validate` and `status` against the exact database.
- [ ] Confirmed no old changesets unexpectedly became pending.
- [ ] Checked affected schema, data, indexes, views/functions, and permissions.
- [ ] Ran `update` only if pending changes were reviewed/approved.
- [ ] Confirmed no leftover migration jobs/sessions remain open.
- [ ] Recorded before/after checksums, logs, ticket, and operator.
- [ ] Re-checked other environments according to their own histories.

## 22. Conclusion

**clear-checksums** is Liquibase's checksum administration command. It clears stored checksum values in **DATABASECHANGELOG** on the target database so Liquibase recomputes them on the next update. The command does not delete changeset history, does not re-run normal migrations, does not roll back data, does not fix schema drift, and does not release changelog locks.

The most important consequence is that **the ability to detect edits to historical changesets can be weakened** if new checksums are accepted while the real schema does not correspond. Therefore, before running it, investigate the cause of the mismatch, compare Git and database state, verify the exact environment, preserve evidence, and obtain approval. When schema or data needs to change, keep old changesets immutable and create new changesets; use `clear-checksums` only for clearly defined checksum maintenance cases.

This discipline supports the goals of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module: managing changelogs, changesets, preconditions, checksums, and verifiable deployment history; coordinating dev/test/production; and operating Liquibase in Spring Boot or CI/CD with a clear audit trail.
