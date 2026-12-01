# Hands-on Investigation of Checksums, Locks, and Failed Changesets

## 1. Objectives and Safety Principles

In the DATABASE_SCHEMA_MIGRATION_LIQUIBASE module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration, operators must be able to resolve three common incident categories: checksum mismatches, held Liquibase locks, and changeset execution failures.

These three issues can appear together, yet their root causes and recovery paths differ:

- **Checksum mismatch:** current changeset contents no longer match the checksum stored when the changeset executed, or checksum calculation changed across Liquibase versions.
- **Liquibase lock:** a runner currently holds changelog update privileges, or a previous runner terminated abnormally leaving the lock state behind.
- **Changeset failure:** the database rejected the SQL, a precondition failed, permissions were missing, a timeout occurred, or part of the operations executed before the error happened.

The goal of this lab is to gather evidence, determine actual database state, choose a defensible recovery plan, and verify state after remediation. Never use a production database to intentionally induce failures. Use a dedicated, disposable database that can be dropped and recreated, with a migration account scoped strictly to that database.

**Safety rules:** never manually delete or edit DATABASECHANGELOG or DATABASECHANGELOGLOCK rows, never run `clear-checksums` reflexively, never release a lock while a runner is still active, and never blindly retry a changeset containing DDL. These actions can cause Liquibase to re-run already-applied changes, mask schema drift, or corrupt data.

After this lesson, you will be able to:

1. Distinguish checksum mismatches from validation errors, SQL errors, and lock errors.
2. Read changeset history and reconcile checksums against released source.
3. Identify which runner holds a lock and when releasing the lock is permitted.
4. Analyze whether a failed changeset rolled back transactionally or left partial DDL behind.
5. Choose among restoring source, adding a new changeset, fixing data, retrying, or forward-fixing based on evidence.
6. Write an incident report and add preventive checks to CI/CD.

## 2. Lab Environment Setup

### 2.1. Create a Dedicated Database

Create a reproducible test database, for example `liquibase_incident_lab`. Use the exact DBMS your team supports. Never use H2 to draw conclusions about transactional DDL, metadata, or locking behavior in PostgreSQL, MySQL, SQL Server, or Oracle if production runs one of those engines.

Prepare:

- An empty database for fresh-install scenarios.
- A database that has already run several changesets so history exists.
- A migration user granted privileges to create/alter objects and write metadata within the lab scope.
- A runtime user without DDL privileges, if you also want to verify privilege separation.
- A fixed master changelog and included files packaged with the artifact.
- A backup copy of the changelog source prior to intentional edits so it can be restored.

Record the DBMS product/version, Java, Liquibase core/CLI, JDBC driver, and extension versions. The CLI and the Liquibase library bundled inside Spring Boot may differ; identify which process actually runs the migration.

### 2.2. Sample Connection Configuration

Example dedicated properties file for the lab:

~~~properties
changeLogFile=classpath:/db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://localhost:5432/liquibase_incident_lab
username=liquibase_migrator
password=${LAB_DB_PASSWORD}
defaultSchemaName=app
liquibaseSchemaName=liquibase_meta
contexts=lab
~~~

This is an illustrative PostgreSQL CLI example only. Exact property names and secret injection depend on the Liquibase version, plugin, or Spring Boot. Never commit real passwords into files. With Spring Boot, connection and schema properties may be injected from external configuration; always verify effective runtime values.

### 2.3. Create the Initial Changelog

Example master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-seed-lab-customer.yaml
      relativeToChangelogFile: true
~~~

File `changes/001-create-customer.yaml`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-customer
      author: lab
      context: lab
      changes:
        - createTable:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(200)
~~~

File `changes/002-seed-lab-customer.yaml`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: seed-lab-customer
      author: lab
      context: lab
      changes:
        - insert:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 1
              - column:
                  name: email
                  value: lab@example.invalid
              - column:
                  name: display_name
                  value: Lab Customer
~~~

These sample changesets are for lab use only. In real systems, reference data requires clear identification rules, conflict handling, and separation between seed data and business data.

### 2.4. Initial Run and Evidence Capture

Before updating:

~~~bash
liquibase --defaults-file=liquibase-lab.properties validate
liquibase --defaults-file=liquibase-lab.properties status --verbose
liquibase --defaults-file=liquibase-lab.properties update-sql
~~~

Review the SQL preview, confirming the right database/schema and changesets. Only then run:

~~~bash
liquibase --defaults-file=liquibase-lab.properties update
liquibase --defaults-file=liquibase-lab.properties history
~~~

Save the commit hash, Liquibase version, JDBC driver, SQL preview, logs, and history output. Expected state: both lab changesets executed, the `customer` table exists, and it holds one row.

## 3. Understanding the Three States Before Acting

### 3.1. DATABASECHANGELOG Is Execution History

Liquibase records processed changesets in DATABASECHANGELOG. Key columns to inspect include:

| Column | Investigation Meaning |
|---|---|
| ID | Changeset identifier |
| AUTHOR | Changeset author |
| FILENAME | Recognized file path / logical path |
| MD5SUM | Stored checksum |
| DATEEXECUTED | Timestamp recorded by Liquibase |
| ORDEREXECUTED | Execution order |
| EXECTYPE | Outcome type such as `EXECUTED`, `RERAN`, or `MARK_RAN` |
| DEPLOYMENT_ID | Deployment batch ID if recorded by version/config |

Column names and some values vary by version or DBMS. Query the table in the configured metadata schema rather than assuming it resides in the business schema.

A row in DATABASECHANGELOG does not prove the object still matches its intended state. Objects can be altered manually post-migration. Conversely, the absence of a row does not prove the changeset left the database untouched: DDL may have partially executed before the process failed.

### 3.2. DATABASECHANGELOGLOCK Coordinates Runners

Liquibase uses DATABASECHANGELOGLOCK to prevent multiple Liquibase runners from updating the same history set concurrently. The lock row typically contains:

- `ID` of the lock row.
- `LOCKED` indicating lock status.
- `LOCKGRANTED` timestamp when the lock was acquired.
- `LOCKEDBY` identifying the host/process holding the lock.

A lock row still marked locked does not by itself prove the runner died. The process may still be running, waiting on the database, or executing a long-running changeset. Check both orchestrator processes/jobs and database sessions before releasing a lock.

### 3.3. Distinguishing Four Outcomes

| Outcome | Typical Evidence | Investigation Direction |
|---|---|---|
| Checksum mismatch | Validation reports checksum of executed changeset does not match | Released source, history row, Liquibase version |
| Lock timeout | Liquibase cannot acquire lock | Active runners, DB sessions, lock row |
| Changeset execution failed | SQL/precondition/permission/timeout error | Logs, SQL, transaction boundary, actual objects |
| Update succeeded but schema wrong | History recorded yet object/data fails expectations | Schema drift, `MARK_RAN`, SQL, and post-checks |

Never use one blanket reset command for all four scenarios. Each requires a tailored decision grounded in database state.

## 4. Lab A — Investigating Checksum Mismatch

### 4.1. Establish a Deployed State

After running both initial changesets, confirm rows for `create-customer` and `seed-lab-customer` exist in DATABASECHANGELOG. Save the current checksum of `create-customer` and the released source copy.

You can inspect history via:

~~~bash
liquibase --defaults-file=liquibase-lab.properties history
liquibase --defaults-file=liquibase-lab.properties status --verbose
~~~

To query directly, run `SELECT` against DATABASECHANGELOG in the exact metadata schema. Identifier quoting and schema casing depend on the DBMS.

### 4.2. Intentionally Edit an Executed Changeset

In the lab database, modify `001-create-customer.yaml` after it has already executed—for example, change `display_name` length from `VARCHAR(200)` to `VARCHAR(300)`. Do not create a new changeset at this step. Run:

~~~bash
liquibase --defaults-file=liquibase-lab.properties validate
liquibase --defaults-file=liquibase-lab.properties status --verbose
~~~

Depending on the version and command, Liquibase detects the checksum mismatch during validate/update or history comparison. Record:

1. Which changeset was flagged.
2. ID, author, and filename/logical path.
3. Checksum stored in DATABASECHANGELOG.
4. Current source vs. released source contents.
5. Liquibase version executing the check.

**Explanation:** Checksums protect the immutability of deployed changesets. When source changes, Liquibase detects that current contents differ from what was previously applied. Changing column length inside an old changeset does not automatically emit an `ALTER COLUMN` migration; it simply breaks history alignment.

### 4.3. Choosing the Right Recovery Path

There are three common paths:

**Option 1 — Restore the released changeset content.** If the edit was accidental, revert the file to its exact deployed contents. Then create a new changeset with a new ID to change the column length if the business requirement still stands.

**Option 2 — Create a new changeset.** This is the proper approach when a real schema change is needed. Keep the old changeset untouched and add a new `changeSet`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: widen-customer-display-name
      author: lab
      context: lab
      changes:
        - modifyDataType:
            schemaName: app
            tableName: customer
            columnName: display_name
            newDataType: VARCHAR(300)
~~~

Include the new changeset in the master changelog, run `validate` and `update-sql`, and test on a database with existing history. Verify the `modifyDataType` change type and generated SQL on the target DBMS.

**Option 3 — Accept a different checksum in controlled cases.** Liquibase provides `validCheckSum` for approved scenarios. It only tells Liquibase that a specific checksum is acceptable; it does not repair the schema or execute skipped changes. It requires documented justification, verified checksums, proof of actual schema state, and clear review.

Never use `validCheckSum` to hide edits to a deployed changeset without knowing the exact physical state of the database.

### 4.4. When Is clear-checksums Appropriate?

`clear-checksums` wipes stored checksums so Liquibase recalculates them on the next update. It does not fix changeset contents and does not bring the schema to the desired state.

Consider it only when:

- The root cause is confirmed to be checksum/version related and recalculation impact is understood.
- Tested on a copy of the database with history.
- Source was compared against the released version.
- Approval and an appropriate deployment window exist.
- A full history verification plan follows the next update.

Never run `clear-checksums` as a blanket fix for checksum mismatches, and never run it directly on production before knowing which changesets were modified. If the cause is an edited historical changeset, prefer restoring source or adding a new changeset.

### 4.5. Lab A Post-Verification

After restoring source or adding a new changeset:

- `validate` succeeds.
- `status --verbose` lists only genuinely pending changesets.
- SQL preview shows the exact expected `ALTER`/modify-type statement.
- `update` executes only the new changeset without re-running old ones.
- DATABASECHANGELOG preserves the old rows and adds the new row after update.
- The actual column has the expected data type and existing data remains readable.

## 5. Lab B — Investigating a Held Lock

### 5.1. Simulate a Runner Holding the Lock

On the lab database, start a migration long enough to observe. You can use a changeset executing a controlled-duration operation in a test environment, or launch two Liquibase jobs nearly simultaneously. Never intentionally kill processes on a shared database.

While runner A is active, launch runner B against the same database and metadata schema. Runner B will wait for the lock or fail with a lock acquisition timeout.

Record:

- Which job/instance is runner A and which is runner B.
- Start timestamp of runner A.
- Runner B logs and wait duration.
- State of the DATABASECHANGELOGLOCK row.
- Active database session SQL statement, if exposed by the DBMS.

### 5.2. Inspecting the Lock and Process Owner

Run a read-only query against the lock table in the metadata schema. General form:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM liquibase_meta.DATABASECHANGELOGLOCK;
~~~

Schema name, casing, and identifier quoting depend on the DBMS. Never run `UPDATE`/`DELETE` directly on the lock table to unlock it manually.

Cross-check `LOCKEDBY` and `LOCKGRANTED` against:

- Running pipelines or hung jobs.
- Java/CLI processes inside containers or VMs.
- Database sessions, active transactions, and current SQL.
- Runner logs, especially the last changeset started.
- Network health, connection pool state, and timeouts.

### 5.3. Distinguishing Valid Locks from Orphaned Locks

**Valid lock:** the runner is still alive, holds an active session, or is executing a long migration. Do not release the lock. Wait within the defined operational timeout, monitor progress, and check whether its SQL is blocked by another transaction.

**Potentially orphaned lock:** the job/process terminated abnormally, no matching execution session exists, no runner remains capable of owning the lock, and logs confirm the run stopped. Before concluding it is orphaned, inspect both orchestrator processes and database sessions; an old `LOCKEDBY` timestamp alone is not sufficient proof.

### 5.4. Releasing a Lock by Procedure

Only after confirming no runner is active and assessing changeset/object state, run Liquibase's lock-release command:

~~~bash
liquibase --defaults-file=liquibase-lab.properties release-locks
~~~

Exact command name or invocation may vary by version/CLI. Run it with the exact connection config and metadata schema of the investigated database. Next:

~~~bash
liquibase --defaults-file=liquibase-lab.properties status --verbose
liquibase --defaults-file=liquibase-lab.properties update-sql
~~~

Do not run `update` immediately just because the lock is released. First determine whether the last changeset ran completely or partially by reconciling history against physical objects. If DDL created an object before the changeset recorded history, retrying may fail because the object already exists.

### 5.5. Lab B Post-Verification

- Runner A finished or was confirmed dead.
- No database sessions/transactions remain from the previous migration.
- Lock was released using the supported command.
- `status` shows which changesets remain pending.
- SQL preview aligns with current database state.
- Only one runner is authorized to resume migration.
- DATABASECHANGELOG and physical schema are consistent after update.

## 6. Lab C — Investigating a Failed Changeset

### 6.1. Create a Reproducible Failure

A safe way is to seed duplicate data and attempt to add a unique constraint. First insert two customers sharing the same email in the lab database:

~~~sql
INSERT INTO app.customer (id, email, display_name)
VALUES
  (2, 'duplicate@example.invalid', 'Customer A'),
  (3, 'duplicate@example.invalid', 'Customer B');
~~~

Create the changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-unique-customer-email
      author: lab
      context: lab
      preConditions:
        - onFail: HALT
        - onError: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                SELECT email
                FROM app.customer
                GROUP BY email
                HAVING COUNT(*) > 1
              ) duplicates
      changes:
        - addUniqueConstraint:
            schemaName: app
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
~~~

With this dataset, the precondition fails. Run `validate`, `status`, and `update` on the lab database. Liquibase must stop per `onFail: HALT`; the changeset is not applied and is not recorded as completed. Capture the precondition log and verify no unique constraint exists in the catalog.

This is a data-condition failure, not a checksum mismatch or lock issue. Fix duplicates according to business rules and re-run after verifying the precondition—never switch it to `MARK_RAN` just to turn the pipeline green.

### 6.2. Fix Data and Re-run

Deciding which record to keep must follow business rules. In the lab, you can update one row's email to make values unique:

~~~sql
UPDATE app.customer
SET email = 'customer-b@example.invalid'
WHERE id = 3;
~~~

Re-run the precondition query to confirm it returns 0. Then run:

~~~bash
liquibase --defaults-file=liquibase-lab.properties status --verbose
liquibase --defaults-file=liquibase-lab.properties update-sql
liquibase --defaults-file=liquibase-lab.properties update
~~~

Post-check: the unique constraint exists, current data satisfies the constraint, and the changeset shows a successful execution status in DATABASECHANGELOG.

### 6.3. When DDL Partially Executed

A changeset can contain multiple operations. If the DBMS lacks transactional DDL for certain statements, or a statement triggers an implicit commit, earlier statements may succeed before a later one fails. When that happens:

- The changeset may lack a completion row in DATABASECHANGELOG.
- One or more objects already appear in the schema.
- Retrying may fail with "object already exists".
- Automatic rollback may fail to undo every statement.

For example, in the lab, a changeset creates a table and then attempts an invalid index definition. Exact outcomes depend on the DBMS and DDL type; observe physical state rather than guessing from the exception alone.

Investigation steps:

1. Record the changeset ID/author/file path and SQL preview.
2. Read logs to identify the last statement started and the statement that failed.
3. Query DATABASECHANGELOG to see whether the changeset was recorded.
4. Query the catalog to see which tables/indexes/constraints already exist.
5. Check whether data was partially inserted/updated.
6. Verify whether the DBMS supports transactional DDL for those statements.
7. Choose controlled cleanup in the lab, or a reviewed forward-fix in environments with live data.

Never drop objects based on guessed names. Before dropping any object, verify its owner, definition, dependencies, and data. In production, if an object holds value or is in use, prefer a reviewed corrective/forward-fix changeset over ad-hoc manual cleanup.

## 7. Identifying Root Causes from Logs

| Log Symptom | Likely Cause | Next Evidence to Check |
|---|---|---|
| Stored checksum and calculated checksum differ | Changeset edited or checksum version changed | Compare released source, Liquibase version, and history row |
| Waiting for changelog lock / could not acquire lock | Another runner holds the lock | Jobs, processes, DB sessions, and lock row |
| Precondition failed | Data or schema fails condition | Precondition query and actual objects/data |
| Permission denied | Principal lacks privileges | Grants, owners, and metadata schema |
| Table/index/constraint already exists | Drift or partially executed DDL | Catalog, history, and prior statement logs |
| Connection lost / timeout | Lost response while SQL may have run | Sessions, transactions, objects, and DATABASECHANGELOG |
| SQL syntax/type error | DBMS/version/driver or SQL generator mismatch | SQL preview and DBMS version |
| Update succeeded but changes missing | Context/label, `MARK_RAN`, or wrong target | Filters, `EXECTYPE`, schema, and database identity |

Read the stack trace down to the root cause rather than stopping at "Migration failed". Record the active changeset, failing SQL statement, SQLState/vendor code, DBMS version, and transaction boundary.

## 8. Recovery Decision Tree

~~~mermaid
flowchart TD
    A[Liquibase update failed] --> B{Is a runner active?}
    B -->|Yes| C[Do not release lock; monitor runner and DB session]
    B -->|No| D{Is lock still held?}
    D -->|Yes| E[Cross-check process, session, logs, and changeset]
    E --> F[Run release-locks only after confirming orphaned lock]
    D -->|No| G{Checksum mismatch?}
    F --> G
    G -->|Yes| H[Compare released source and DATABASECHANGELOG]
    H --> I[Restore source or add a new changeset]
    G -->|No| J{Did changeset fail during execution?}
    J -->|Yes| K[Check SQL, preconditions, privileges, and actual objects]
    K --> L{Did DDL/data partially execute?}
    L -->|Yes| M[Choose lab cleanup or reviewed forward-fix]
    L -->|No| N[Fix root cause and perform controlled retry]
    J -->|No| O[Check target, filters, driver, and configuration]
    I --> P[Validate, status, update-sql, and post-verify]
    M --> P
    N --> P
    O --> P
~~~

The decision tree helps structure investigation order. In real incidents, a single failure can involve both a lock and a partially executed changeset; complete process/lock and object-state checks before deciding to retry.

## 9. Essential Commands and Their Limitations

| Command | Purpose | What It Does Not Prove |
|---|---|---|
| `validate` | Checks changelog structure and verifiable references | Does not prove DDL will succeed on the DBMS |
| `status --verbose` | Lists pending changesets under current config | Does not prove physical schema has no drift |
| `update-sql` | Generates expected SQL for review | Does not prove runtime permissions, locks, or transaction behavior |
| `history` | Shows recorded changeset history | Does not prove objects still match intended state |
| `release-locks` | Releases the lock via Liquibase mechanism | Does not repair partially executed DDL |
| `clear-checksums` | Clears stored checksums for recalculation on next update | Does not fix source or schema |
| `update` | Executes pending changesets | Does not guarantee DDL rollback if the DBMS lacks support |

Commands and options may vary across Liquibase versions. Always supply the exact defaults file, JDBC driver, changelog, context, labels, parameters, and target schema under investigation. Never run state-mutating commands against production just to test.

### 9.1. Querying Metadata Must Match the DBMS

SQL queries against DATABASECHANGELOG and DATABASECHANGELOGLOCK may differ in identifier quoting, schema/catalog naming, and data types across DBMSs. Start with read-only `SELECT` queries against the right metadata schema. If tables use custom prefixes or names, check the active Liquibase configuration for exact names.

Never issue direct `UPDATE`/`DELETE` statements on these two tables to forge checksums, execution types, or locks. If metadata recovery is unavoidable after an extraordinary incident, follow a runbook approved by both DBAs and migration owners.

## 10. Post-Recovery Verification

After any recovery action, do not rely solely on exit code 0. Verify every layer:

### 10.1. History

- Executed changesets have accurate rows in DATABASECHANGELOG.
- IDs, authors, and filenames/logical paths are not duplicated.
- Checksums align with released source or approved exceptions.
- `EXECTYPE` reflects the expected outcome.
- No unexpected locks remain.

### 10.2. Schema and Data

- Tables, columns, data types, defaults, indexes, and constraints exist accurately.
- Objects were not duplicated or placed in the wrong schema.
- Backfilled/seeded data matches expected counts and business rules.
- No rule-violating duplicates, NULLs, or orphan rows remain.
- Migration/runtime privileges remain intact after changes.

### 10.3. Application and Pipeline

- `validate`, `status --verbose`, and `update-sql` return expected outputs.
- Application starts up and queries new objects cleanly.
- Smoke tests and health checks pass.
- Logs tie together the release, commit, runner, and database target.
- CI includes a regression test reproducing the incident or preventing recurrence.

## 11. Preventing Incidents in Changelogs and Pipelines

### 11.1. Keep Deployed Changesets Immutable

Once a changeset has run in any shared environment, never edit its contents to alter the schema. Create a new changeset with an appropriate ID/author. If relocating files is unavoidable, preserve logical path identity intentionally and test against a database with existing history.

For views/procedures whose full definitions can be replaced, consider `runOnChange` when appropriate for semantics and Liquibase version. Never apply `runOnChange` indiscriminately to general DDL or data migrations; every content change re-executes the changeset with potentially unintended side effects.

### 11.2. Use Preconditions to Guard Conditions Before Applying Changes

Preconditions should verify real prerequisites for a changeset—such as table/column existence, DBMS match, or absence of duplicates. Choose `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN` according to business intent. Specifically, `MARK_RAN` records a changeset without running its change; use it only when object state is verified and post-checks confirm equivalent outcomes.

### 11.3. Verify SQL and Data Before Production

Pipelines should:

1. Use immutable artifacts with pinned Liquibase, extension, and driver versions.
2. Run `validate` and `status` with the exact contexts, labels, and parameters.
3. Generate `update-sql` for the target DBMS.
4. Test against both an empty database and a database with representative history and data.
5. Flag changesets with non-transactional DDL, long locks, or destructive operations.
6. Run migrations under the designated principal with production-like privileges.
7. Permit only one migration job to update a given target per deployment.
8. Archive logs, SQL previews, and post-verification evidence.

### 11.4. Establish Alerting and Runbooks

Monitor lock hold duration, changeset execution time, pending changeset count, checksum errors, precondition failures, SQL exceptions, and migration timeouts. Runbooks must clearly state who verifies runners, who inspects database sessions, who is authorized to release locks, and who approves forward-fixes.

## 12. Comprehensive Exercises

Run these on a fresh lab database or restore the initial snapshot between exercises. Record evidence at every step:

### Exercise 1 — Checksum

1. Run the initial changelog successfully.
2. Save the checksum of the `create-customer` changeset.
3. Modify one attribute of the already-executed changeset.
4. Run `validate`/`status` and record the error.
5. Restore source or add a new changeset to represent the change.
6. Run `update-sql`, `update`, and reconcile history.

**Pass criteria:** can explain checksum mismatch; old changeset does not re-run; schema change is represented via a new changeset when needed.

### Exercise 2 — Lock

1. Start runner A on the lab database.
2. While A is still active, start runner B.
3. Capture lock-wait logs and lock row state.
4. Inspect A's process/session.
5. Allow A to finish normally and verify B proceeds per configuration.
6. In a separate test, simulate an abnormally terminated lab job and practice verifying an orphaned lock before running `release-locks`.

**Pass criteria:** never release a lock held by an active runner; run `release-locks` only after proving the runner exited; never edit the lock row directly.

### Exercise 3 — Data-Induced Changeset Failure

1. Insert two rows with duplicate emails.
2. Run a changeset adding a unique constraint guarded by a `HALT` precondition.
3. Confirm migration halts and the constraint was not created.
4. Fix the data per lab rules.
5. Confirm the precondition passes and re-run.
6. Verify the constraint, data, and DATABASECHANGELOG.

**Pass criteria:** distinguishes precondition failure from SQL execution failure and never uses `MARK_RAN` to mask violating data.

### Exercise 4 — Partially Executed DDL

1. On a dedicated lab database, design a changeset with two DDL operations where the second intentionally fails.
2. Run the migration and save full logs.
3. Inspect history, catalog, and objects after the failure.
4. Document whether the DBMS rolled back DDL in that case.
5. Plan lab-only cleanup or a reviewed forward-fix.
6. Provision a fresh lab database and re-run the workflow after fixing.

**Pass criteria:** never assumes an absent history row means the database remained untouched; recovery plan is grounded in actual objects and transaction semantics.

## 13. Incident Investigation Report Template

Use the following template for any migration failure:

| Field | Content |
|---|---|
| Incident ID | Incident identifier |
| Environment/target | Environment, DBMS, database/catalog, schema |
| Release | Commit, artifact digest, build/job ID |
| Toolchain | Java, Spring Boot, Liquibase, extensions, JDBC driver |
| Changelog | Master file, changeset ID/author/path |
| Error category | Checksum / lock / precondition / SQL / permission / timeout |
| Evidence | Logs, SQL preview, history, lock row, catalog, and data checks |
| Actual state | Changeset recorded or not; objects/data altered or not |
| Root cause | Proven cause |
| Recovery | Restore source / new changeset / release lock / data fix / forward-fix |
| Verification | History, schema, data, privileges, application health |
| Prevention | CI test, alert, runbook, or review rule |
| Approval | Accountable owner and approver |

Do not include unnecessary credentials or personal data in incident reports. When attaching SQL or logs, mask secrets and restrict access.

## 14. Post-Incident Closure Checklist

- [ ] Accurately identified target database, metadata schema, and migration runner.
- [ ] Captured commit/artifact, Liquibase version, driver, and logs.
- [ ] Classified failure as checksum, lock, precondition, SQL, permission, or timeout.
- [ ] Reconciled changeset ID/author/filename against DATABASECHANGELOG rows.
- [ ] Checked lock owner/process/session before releasing any lock.
- [ ] Inspected actual objects and data, including potentially partial DDL.
- [ ] Did not arbitrarily edit/delete history or lock rows via SQL.
- [ ] Did not use `clear-checksums` or `MARK_RAN` without evidence and approval.
- [ ] Deployed changesets kept intact; new changes placed in new changesets.
- [ ] Ran `validate`, `status`, and `update-sql` with exact target configuration.
- [ ] Verified schema, data, constraints, privileges, and application post-recovery.
- [ ] Documented root cause, decision, evidence, and preventive actions.

**Conclusion:** investigating checksums, locks, and failed changesets starts by checking Liquibase history, active runners, and actual schema/data state. Checksum mismatches require reconciling against released source; locks may only be released after confirming no active runner owns them; failed changesets must be examined for transaction boundaries and partial DDL before retrying. By reproducing issues in a lab database, capturing evidence, verifying post-recovery state, and adding regression checks to CI/CD, DATABASE_SCHEMA_MIGRATION_LIQUIBASE enables controlled incident handling while preserving migration history.
