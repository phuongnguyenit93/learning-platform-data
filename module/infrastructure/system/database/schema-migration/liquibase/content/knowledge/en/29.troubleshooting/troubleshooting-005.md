
# Unexpected Changeset Reruns

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Normally, once a changeset has been recorded in the database's history, subsequent `update` runs skip that changeset. If an old change unexpectedly appears in the pending list or SQL preview shows DDL/DML executing again, you need to determine why Liquibase no longer recognizes the prior history or why the changeset is configured to rerun.

This lesson in the **Troubleshooting** chapter guides you through diagnosing **unexpected changeset reruns**. The focus is on distinguishing changeset identity from checksums, inspecting `DATABASECHANGELOG` and the history table location, checking for changes in `id`, `author`, `filename`, or `logicalFilePath`, evaluating `runAlways` and `runOnChange`, contexts/labels/preconditions, rollback-then-reapply lifecycles, multiple databases, and partial execution scenarios. It concludes with an isolation, recovery, and prevention workflow for Spring Boot and CI/CD.

The scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Normal Liquibase Behavior

Liquibase reads the changelog, determines which changesets apply to the target database, and compares them against recorded history. In standard configurations, the **DATABASECHANGELOG** table stores processed changesets. When a changeset has a matching identity record, Liquibase does not run it again during a normal update.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: customer-team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

After the changeset executes successfully and history is recorded, subsequent updates treat this changeset as processed, provided Liquibase connects to the right database/history, recognizes the same identity, and has no configuration requesting a rerun.

If `001-create-customer` appears pending after already being deployed, treat it as a signal to investigate. Do not run `update` "to see if it errors": the statement could attempt to recreate the table or execute DML again.

## 2. Distinguishing "Pending", "Checksum Mismatch", and "Rerun"

These phenomena require different handling:

| Phenomenon | What Liquibase Is Signaling | Risk |
|---|---|---|
| **Pending** | No history record matching the changeset identity in current history | Old changeset may execute as a new change |
| **Checksum mismatch** | Recorded changeset found, but current checksum is unacceptable | Validation may halt update; does not mean automatic rerun |
| **Rerun** | Changeset is configured or returned to a state requiring execution | SQL/DML may execute again |
| **History missing/wrong target** | Liquibase is reading a different history table or database | Many changesets may appear pending at once |
| **Partial execution** | SQL already took effect, yet history does not fully reflect it | Retry may repeat part of the change |

A content edit does not automatically cause a normal changeset to rerun. For standard changesets, editing already-deployed content usually triggers a checksum validation error. Attributes like `runOnChange` or `runAlways` alter execution behavior in specific ways.

**The first step is classifying the symptom accurately**, and only then choosing how to handle it.

## 3. Changeset Identity: id, author, and filename

Liquibase identifies a standard changeset by the tuple:

~~~text
id + author + filename
~~~

Where:

- **id:** the `id` value declared in the changeset.
- **author:** the `author` value declared in the changeset.
- **filename:** the logical changelog path recorded by Liquibase.

Changeset example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: customer-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
~~~

If any of these three components changes after the changeset has run, Liquibase may treat the current version as a brand new changeset. The old row remains in `DATABASECHANGELOG`, yet the new identity tuple no longer matches that row.

This is a common reason an old changeset shows up as pending and executes again even though the SQL content is nearly identical.

## 4. Changing id After Deployment

Suppose the database already recorded:

~~~yaml
- changeSet:
    id: 003-create-order
    author: order-team
    changes:
      - createTable:
          tableName: orders
          columns:
            - column:
                name: id
                type: bigint
                constraints:
                  primaryKey: true
                  nullable: false
~~~

A developer renames `id` to `003-create-orders-table` for clarity. Liquibase does not infer that both IDs represent the same change. The new changeset appears pending.

If `update` runs, Liquibase may try to recreate the `orders` table and the DBMS throws "table already exists". For `insert` changesets, the error could be a duplicate key; for `update`/`delete`, the consequence could be mutating data a second time.

**Never change the `id` of a deployed changeset just to tidy up its name.** Keep the old `id` in history. If structural or logic changes are needed, create a new changeset with a new `id` and a clear purpose.

## 5. Changing author Also Changes Identity

`author` is metadata declared by the development team, not an authenticated identity of the person running the migration.

For example, changing:

~~~yaml
author: developer-a
~~~

to:

~~~yaml
author: platform-team
~~~

even if `id` and SQL stay identical, the identity tuple differs. Liquibase can treat it as a new changeset.

Pick a stable `author` convention from the start, such as a domain team or platform team. After deployment, do not bulk-change `author` to reflect new ownership. Record new ownership in Git, pull requests, release records, or comments on new changesets.

## 6. Renaming or Moving Files Changes the Logical filename

Suppose a changeset originally lived at:

~~~text
db/changelog/changes/003-create-order.yaml
~~~

Later the file moves to:

~~~text
db/changelog/order/003-create-order.yaml
~~~

If Liquibase resolves the new path differently from the old `FILENAME`, identity can change even though `id` and `author` remain untouched.

Situations likely to change `filename`:

- Renaming a file.
- Moving a file to another directory.
- Changing how includes or relative paths are written.
- Switching resources from filesystem to classpath/JAR.
- Differences in path separator normalization or letter casing across environments.
- Using a new master changelog pointing to a copy of the file at another path.

Before refactoring, query the actual `FILENAME` stored in `DATABASECHANGELOG` on deployed databases. If you need to preserve the old logical path, evaluate `logicalFilePath` according to your Liquibase version and format. Never guess `FILENAME` from what the IDE displays.

## 7. logicalFilePath Only Preserves the filename Component

`logicalFilePath` lets you specify the logical path Liquibase uses for changeset identity, useful when moving files while keeping historical identity intact.

Illustrative example:

~~~yaml
databaseChangeLog:
  - logicalFilePath: db/changelog/changes/003-create-order.yaml
  - changeSet:
      id: 003-create-order
      author: order-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Syntax, scope, and inheritance rules for `logicalFilePath` depend on the Liquibase version and changelog format. Verify with your project's running version and test on a database copy containing real history.

`logicalFilePath` does not fix `id` or `author`. If those two components also changed, identity still differs. The logical value must match the recorded `FILENAME` exactly, including environment path normalization rules.

## 8. Inspecting DATABASECHANGELOG Before Editing Files

The **DATABASECHANGELOG** table is the most important evidence of the identities Liquibase recorded in the target database.

Reference query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED,
    ORDEREXECUTED,
    DESCRIPTION
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

The table name, schema, and exact columns may vary by configuration/version. If your project puts the history table in a separate schema or renames it, query the exact configured location.

For a suspected rerun changeset, filter by `ID` and `AUTHOR` while still inspecting `FILENAME`. Searching solely by `ID` can return multiple rows. Compare all three identity components against the current changelog.

Never manually edit `ID`, `AUTHOR`, `FILENAME`, or `MD5SUM` in the history table "to make them match". Manual edits destroy historical evidence and cause future updates to misinterpret state.

## 9. Connecting to the Wrong Database or History Schema

A serious cause is Liquibase connecting to the right server but the wrong database, catalog, or schema holding the history table.

Example:

- Previous release ran against `customer_prod`.
- Current job points to `customer_staging`.
- Both have a schema named `customer`.
- The staging database does not yet have the corresponding `DATABASECHANGELOG`.

Liquibase may create a new history table and treat changesets as pending. This does not mean production forgot its history; the job is simply looking at a different target.

Configurations to verify:

- JDBC URL and database/catalog.
- Default schema.
- `liquibaseSchemaName` and schema of `DATABASECHANGELOG`.
- Custom names for `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- Current user/session.
- Master changelog and resource path.
- Target ID in CI/CD.

Before running `update`, query current database metadata with DBMS-appropriate SQL. Never rely solely on job names or displayed environment variables.

## 10. History Table Renamed, Moved, or Missing

If `DATABASECHANGELOG` is moved to another schema, renamed, or becomes inaccessible, Liquibase cannot find prior history. A new history table may be created at the new location depending on configuration and privileges.

Consequences:

- Many already-deployed changesets appear pending.
- SQL preview may include old DDL/DML.
- The pipeline may think a brand-new database is being initialized.
- Two separate history tables can coexist across two schemas.
- Jobs using different configs may observe different histories.

Before relocating history, plan to migrate the table and configuration together, preserve all data, and verify every runner uses the same location. Never drop old history "to clean up" until every target and artifact is verified.

If history was lost, prioritize restoring from backups or verified audit sources. Never run `changelog-sync` wholesale in production to mask missing history.

## 11. Checksum Mismatch Does Not Mean Rerun

Liquibase stores a checksum (often shown in the `MD5SUM` column) to detect edits to recorded changesets.

When identity matches yet the current checksum is rejected, Liquibase typically throws a validation error and halts the update for that changeset. It does not automatically rerun a standard changeset merely because the checksum differs.

Distinguish carefully:

| Identity | Checksum | Typical Behavior |
|---|---|---|
| Matches | Matches | Processed changeset is skipped |
| Matches | Unacceptable | Checksum validation error |
| Differs | Unrelated to old row | New changeset may be pending and run |
| Matches + `runOnChange` | Changed per checksum rules | Changeset may rerun |
| Matches + `runAlways` | Every applicable update | Changeset reruns per configuration |

Checksums are computed according to Liquibase's rules and version, not as a simple byte-for-byte hash of the entire file. Never compute a raw file MD5 yourself to compare directly against `MD5SUM`.

## 12. runOnChange: Intentionally Rerunning When Content Changes

`runOnChange: true` fits changesets defining replaceable objects, such as views or stored procedures, when the team wants to update definitions and let Liquibase rerun that changeset whenever its checksum changes per tool rules.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-refresh-active-customer-view
      author: reporting-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_active_customer
            replaceIfExists: true
            selectQuery: |
              SELECT id, email
              FROM customer
              WHERE status = 'ACTIVE'
~~~

`replaceIfExists` and view replacement behavior depend on the DBMS/version. Test both initial creation and subsequent definition updates on a real database or equivalent clone.

If a changeset contains `INSERT`, `UPDATE`, or non-idempotent operations, `runOnChange` can cause data corruption when edited. Never enable this attribute merely to "fix checksums" or avoid creating a new changeset for business changes.

## 13. runAlways: Changeset Executes on Every Applicable Update

`runAlways: true` instructs Liquibase to execute the changeset during applicable updates, even when a history record already exists. This is intentional behavior, not an identity bug.

Some use cases require repeatable tasks, such as refreshing a regularly managed object or performing an operation designed to be safe across repeated runs. However, statements must be guaranteed idempotent or strictly guarded.

Illustrative example enforcing a standard value:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-ensure-system-setting
      author: platform-team
      runAlways: true
      changes:
        - sql:
            sql: |
              UPDATE system_setting
              SET value = 'enabled'
              WHERE setting_key = 'new-search'
                AND value <> 'enabled'
~~~

This example is only valid if the table and key already exist, the syntax fits the DBMS, and resetting the value to `enabled` on every update is intentional. Never use `runAlways` for additive DML, unguarded inserts, or side-effect-producing operations.

When a changeset reappears in logs on every update, check `runAlways` before concluding identity/history is broken.

## 14. Distinguishing runAlways and runOnChange

| Attribute | Rerun Condition | Common Use Case | Risk |
|---|---|---|---|
| Unset | Runs only if identity is absent from history | One-time migration | Editing identity makes it look new |
| `runOnChange` | Reruns when checksum changes per rules | Definition-managed views/procedures | Content edits can re-trigger DDL |
| `runAlways` | Runs on every applicable update | Intentional repeatable tasks | Repeated DML/side effects |
| `runAlways` + `runOnChange` | Combined behavior per version semantics | Only with specific justification | Hard to predict without testing |

Do not enable both attributes out of habit. Read the documentation for your exact version and test behavior with a sample changeset on a disposable database.

If a migration only needs to run once, keep the defaults and create a new changeset for future edits. Do not use `runAlways` to compensate for a release workflow missing proper history tracking.

## 15. MARK_RAN: Changeset Recorded Without Executing Changes

Preconditions can be configured with `onFail: MARK_RAN`. When the condition fails per precondition semantics, Liquibase marks the changeset as processed without executing its changes.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 006-baseline-existing-customer-archive
      author: database-team
      preConditions:
        - onFail: MARK_RAN
        - not:
            - tableExists:
                tableName: customer_archive
      changes:
        - createTable:
            tableName: customer_archive
            columns:
              - column:
                  name: id
                  type: bigint
~~~

In this example, if `customer_archive` already exists, `not`/`tableExists` fails and Liquibase marks the changeset as `MARK_RAN` without running `createTable`. Before using this pattern, verify the existing table matches the baseline's exact structure, constraints, indexes, and data; `tableExists` alone only checks existence and does not prove structural equivalence.

`MARK_RAN` can cause a changeset to skip running SQL as operators expected, while still appearing in history. When inspecting `EXECTYPE`, distinguish `MARK_RAN` from `EXECUTED`. Do not use `MARK_RAN` to hide an incomplete migration or clear a pending list without verifying schema/data.

## 16. Contexts and Labels Alter the Evaluated Changeset Set

Liquibase can filter changesets using **context**, **label**, and DBMS attributes. A changeset absent from one run may simply have been excluded by filters, rather than already executed or missing history.

Checks to perform:

- Does the changeset declare `context`/`label`?
- Which context/label filters did the `update` command pass?
- What is the filter syntax for the Liquibase version in use?
- Does a Spring Boot profile or environment property override the filters?
- Do the preview job and update job use the exact same filters?
- Does the changeset have a `dbms` restriction?

A wrong filter can skip a needed changeset in one environment, causing it to appear pending in a later deployment with different filters. Conversely, omitting a filter can execute changesets meant solely for another environment.

Do not treat contexts/labels as authorization controls or a substitute for separating changelogs. Record filters explicitly in release records and use identical settings for `status`, SQL preview, and `update`.

## 17. include/includeAll and Loading the Same Changeset Multiple Times

A master changelog can use `include` or `includeAll` to load child files. Refactoring includes or adding duplicate copies of files can cause a changeset to load under a different logical filename.

Example:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-customer-status.yaml
      relativeToChangelogFile: true
~~~

If a file is copied to a new folder and included via the new path, having the same `id`/`author` with a different filename creates a new identity. With `includeAll`, load order and included files can change when files are added or moved.

Inspect the actual master changelog used in the artifact, not only files in the working tree. Before changing includes, run `validate`/`status` and inspect SQL preview on a cloned database containing legacy history.

## 18. Rollback Then Re-Update: Rerunning Can Be Expected Behavior

When Liquibase successfully rolls back a changeset within a selected scope, the corresponding changeset history is adjusted so it is no longer considered applied in the current state. Running `update` afterward will execute that changeset again because it is now pending.

This is not necessarily a bug. It is the standard rollback/reapply lifecycle.

Check:

- Did a release or operator recently run a rollback?
- Which tag/count/date was rolled back to?
- Which changeset identities were rolled back?
- Did the rollback SQL actually complete cleanly?
- Was data created after the migration deleted?
- Does the subsequent `update` use the same changelog revision?

Do not confuse reapplying after an intentional rollback with a changeset spontaneously rerunning during a normal update. If the goal is to keep schema changes while fixing logic, a forward fix via a new changeset is usually better than rolling back and editing old files.

## 19. clearCheckSums Does Not Make Standard Changesets Rerun

The `clear-checksums` command clears stored checksums in `DATABASECHANGELOG` so Liquibase recalculates them on the next applicable run.

~~~text
liquibase clear-checksums
~~~

Syntax may vary by CLI/plugin/version. This command:

- Does not change `id`.
- Does not change `author`.
- Does not change `filename`.
- Does not restore deleted history rows.
- Does not automatically rerun all recorded changesets.
- Does not modify schema or data.
- Does not resolve identity mismatches.

If identity still matches, recalculating checksums does not cause normal changesets to rerun. However, with `runOnChange` or differing checksum acceptance rules, behavior can differ; test beforehand.

Never use `clearCheckSums` as a "reset Liquibase" button. Run it only with a clear reason, full understanding of its impact on all managed checksums, and proper approval.

## 20. validCheckSum Only Handles Checksum Acceptance

`validCheckSum` allows a changeset to accept a verified legacy/specific checksum depending on version and configuration.

Illustrative example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 007-create-report-view
      author: reporting-team
      validCheckSum:
        - "8:previous-checksum-value"
      changes:
        - createView:
            viewName: v_customer_report
            selectQuery: SELECT id, email FROM customer
~~~

The checksum string above is a placeholder; never copy it literally. Obtain the actual checksum from the Liquibase message or history and verify the justification for accepting it.

`validCheckSum` does not fix identity, does not preserve filenames when moving files, does not turn a new changeset into an old one, and does not prove the schema is valid. Avoid accepting all checksums with wildcards unless strictly governed, as that can mask unintended edits.

## 21. runInTransaction and Partial Changes

Liquibase usually attempts to execute changesets inside a transaction when supported by the DBMS and statement types. However, certain DDL statements perform implicit commits or cannot run inside transactions; `runInTransaction: false` also allows changesets to execute outside a transaction.

When a job fails, the following can happen:

- SQL altered the schema, yet `DATABASECHANGELOG` has not recorded the changeset.
- A subset of statements in the changeset already ran.
- Connection dropped after the DBMS executed statements but before the client received the response.
- A Liquibase lock remained behind due to abrupt process termination.
- Retrying encounters "object already exists" or duplicate key errors.

Never assume a non-zero exit code means the database remained untouched. Before retrying, inspect schema, data, DBMS sessions, and `DATABASECHANGELOG`.

For large or hard-to-rollback changes, split them into small changesets with clear preconditions, test transaction behavior on the target DBMS, and prepare a recovery plan.

## 22. Multiple Databases: Each Target Has Independent History

A changeset executed on database A is not automatically recorded on database B. Every target maintains its own `DATABASECHANGELOG` (per its history configuration).

Reasons a changeset reruns only in certain environments:

- URL points to the wrong database.
- History schemas differ.
- An environment was restored from an older backup.
- `DATABASECHANGELOG` was relocated or recreated.
- Changelog artifact differs in revision.
- File path or `logicalFilePath` differs across environments.
- A prior deployment failed or ran on only a subset of targets.

When a changeset appears pending in production but not in staging, compare identity, `FILENAME`, history location, and artifact revision for each database individually. Never infer production state from staging.

## 23. Spring Boot Startup and Multiple Instances

If Spring Boot enables Liquibase at startup, multiple replicas may initialize Liquibase concurrently. Processes sharing the same `DATABASECHANGELOGLOCK` coordinate via the lock table, yet can still cause startup delays and lock contention logs.

If one process uses a different history schema, or one deployment uses a different changelog path, they may not share the same identity or lock. Verify:

- `spring.liquibase.enabled`.
- `spring.liquibase.change-log`.
- Datasource/URL and default schema.
- History and lock table names/schemas.
- Liquibase version in each artifact.
- Context/label/DBMS filters.
- Which pod/runner actually executes migrations.

In multi-replica production setups, a dedicated migration job typically provides a single clear migration owner. When the pipeline is the owner, disable startup auto-run in the appropriate runtime profile and ensure all replicas run the same release revision.

## 24. Diagnosing with status, history, validate, and SQL Preview

A typical inspection sequence:

~~~text
liquibase status --verbose
liquibase history
liquibase validate
liquibase update-sql
~~~

Commands and options may differ by CLI/plugin version. Use the exact connection profile, master changelog, contexts/labels, and target.

- **status:** shows pending changesets for the current database and filters.
- **history:** shows migration history as supported by your Liquibase version.
- **validate:** checks changelog structure and certain reference/checksum issues.
- **update-sql:** generates expected SQL without executing the migration.

SQL preview is critical evidence: if an old `createTable` appears in `updateSQL`, stop before `update` and locate the identity/history mismatch. If a changeset is not pending yet logs show it running again, check `runAlways`/`runOnChange` and `EXECTYPE` history.

Do not rely solely on summary dashboards. Pull detailed logs for the exact target and exact artifact.

## 25. Reconciling Actual Schema Against the Changelog

If identity/history shows a changeset ran yet the schema looks wrong, the database may have drifted or a prior migration only partially executed.

Check:

- Do the tables/columns exist?
- Are data types, nullability, and defaults right?
- Do indexes have the right columns, order, uniqueness, and predicates?
- Are constraints created and validated?
- Do views/procedures/functions match their definitions?
- Does data satisfy invariants?
- Did a DBA hotfix or external tool modify objects outside Liquibase?

Use DBMS metadata or appropriate diff/reference database comparison tools. Never run `changelog-sync` or `MARK_RAN` simply because an object with the same name exists; verify that definitions and data are genuinely equivalent.

## 26. Workflow When an Old Changeset Appears Pending

**Step 1 — Stop:** do not run `update` and do not edit history.

**Step 2 — Verify target:** database, schema, connection profile, history table, and lock table.

**Step 3 — Compare identity:** `id`, `author`, and `filename`/`logicalFilePath` in current files against `DATABASECHANGELOG`.

**Step 4 — Check artifact:** commit SHA, master changelog, include paths, context/label/dbms, and Liquibase version.

**Step 5 — Classify checksum:** does identity match; if so, is there a checksum mismatch; are `runOnChange`/`runAlways` set?

**Step 6 — Inspect history:** were there recent rollbacks, restores, `changelog-sync`, `MARK_RAN`, or manual history edits?

**Step 7 — Inspect actual state:** have schema/data already changed, or was there DDL autocommit or partial execution?

**Step 8 — Preview:** run `status`/`updateSQL` against the exact target once configuration is verified.

**Step 9 — Choose recovery:** restore identity/history location, create a remedial changeset, apply a forward fix, or restore per runbook.

**Step 10 — Post-check:** confirm the changeset is no longer unexpectedly pending and schema/data satisfy invariants.

## 27. Remediation by Root Cause

| Root Cause | Symptom | Remediation |
|---|---|---|
| Changed `id`/`author` | Identity tuple differs from history | Restore old identity; put new changes in a new changeset |
| Moved file | Different `FILENAME` | Verify `logicalFilePath` and resource path |
| Connected to wrong DB | Wrong target fingerprint | Halt job, fix connection mapping |
| History table relocated | Old rows not found | Restore managed history configuration/location |
| `runAlways` | Changeset runs every update | Confirm intent; make operation idempotent or redesign new changes |
| `runOnChange` | Checksum changed and changeset reran | Review new content, confirm behavior is intended |
| Rollback/reapply | History rows were rolled back | Verify rollback scope and data before updating |
| `MARK_RAN` | `EXECTYPE` shows marked | Verify preconditions and object state |
| Partial execution | Objects/data changed but history missing | Reconcile actual state; do not retry blindly |
| Database restore | History reverted to old snapshot | Compare backup timestamp and post-backup changesets |
| Different context/label | Filters changed selected set | Align filters between preview and update |
| Two tools running | SQL/logs from multiple runners | Establish a single-writer and migration owner |

There is no single "fix rerun" command covering every cause. Fix the true root cause.

## 28. Preventing Unexpected Changeset Reruns

- Keep `id`, `author`, and logical `filename` stable after deployment.
- Do not move historical changelogs without a `logicalFilePath` plan.
- Pin the exact same artifact/revision across dev, test, staging, and production.
- Never edit already-run changesets; create new changesets for new changes.
- Use `runOnChange` only for replaceable, tested objects.
- Use `runAlways` only when execution on every update is genuinely required.
- Design DML to be idempotent, with unique keys and explicit `WHERE` clauses.
- Maintain a single migration owner per database/history.
- Do not let Flyway, Spring Boot startup, and CI/CD modify schemas concurrently outside policy.
- Protect `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` from manual edits.
- Retain history/backups and deployment logs per retention policy.
- Run `status`/`updateSQL` in pipelines prior to production.
- Verify target, history schema, context/label, and DBMS filters.
- Rehearse rollback/reapply and partial failure recovery on database clones.
- Monitor unexpected pending changesets as a release gate.

## 29. Hands-On Lab: Reproducing and Diagnosing Identity Mismatch

Perform this on a disposable database, never in production.

### Step 1 — Create and Deploy a Changeset

~~~yaml
databaseChangeLog:
  - changeSet:
      id: lab-001-create-product
      author: lab-team
      changes:
        - createTable:
            tableName: lab_product
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Run `update`, then query `DATABASECHANGELOG` and save `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM`.

### Step 2 — Change id in a Test Copy

Change `id` to `lab-001-create-products`, keeping `author`, `filename`, and SQL identical. Run `status`. Observe the changeset appears pending because of the new identity. Do not run `update`, as it would try to recreate the table.

### Step 3 — Restore id, Change author

Change `author` to `platform-lab`. Run `status` and compare. The result demonstrates that `author` is also part of identity.

### Step 4 — Restore Identity, Move File

Move the file into a new folder in the test copy. Inspect `FILENAME` and `status`. Test `logicalFilePath` appropriate for your Liquibase version to preserve the legacy path, then verify the changeset is no longer unexpectedly pending.

### Step 5 — Test Checksum Mismatch

Keep identity intact and edit content tracked by the checksum. Run `validate`/`update` on a clone and observe the checksum validation error for a standard changeset. Do not use `clearCheckSums` to hide the result.

### Step 6 — Test runOnChange and runAlways

Create two independent changesets on the disposable database: one view changeset using `runOnChange`, and one idempotent operation changeset using `runAlways`. Run `update` multiple times, recording logs/`EXECTYPE` and how many times SQL executes. Confirm each attribute produces distinct behavior.

### Step 7 — Restore and Document Findings

Revert the changelog file to the verified revision or spin up a fresh disposable database. Document root cause, symptoms, prevention, and evidence. Do not edit `DATABASECHANGELOG` directly.

## 30. Checklist When Investigating Rerun Changesets

- [ ] Halted `update` before identifying the cause.
- [ ] Verified exact target, database/catalog, schema, and connection profile.
- [ ] Confirmed exact `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- [ ] Compared `id`, `author`, and `filename`/`logicalFilePath`.
- [ ] Distinguished pending state from checksum validation error.
- [ ] Checked `runAlways` and `runOnChange`.
- [ ] Checked context, label, and `dbms` filters.
- [ ] Reviewed preconditions, `onFail`, and `EXECTYPE` `MARK_RAN`.
- [ ] Checked for recent rollback/reapply, restore, or `changelog-sync`.
- [ ] Verified artifact revision and master/include paths.
- [ ] Checked whether multiple databases maintain independent histories.
- [ ] Reconciled actual schema/data and checked for partial execution.
- [ ] Inspected relevant logs, pipelines, pods/processes, and DBMS sessions.
- [ ] Did not manually edit `DATABASECHANGELOG` or `DATABASECHANGELOGLOCK`.
- [ ] Did not use `clearCheckSums`/`validCheckSum` to mask identity mismatches.
- [ ] Ran `status`, `validate`, and `updateSQL` with identical target/filters.
- [ ] Chose identity restoration, new changeset, forward fix, or restore per root cause.
- [ ] Tested remediation on a database clone.
- [ ] Confirmed the changeset is no longer unexpectedly pending.
- [ ] Saved incident/release record and preventive measures.

**Remember:** Unexpected changeset reruns usually stem from Liquibase failing to match the exact identity in `DATABASECHANGELOG`, divergent history/target, `runAlways`/`runOnChange` settings, or rolled-back/partially executed migrations. **Identity is `id + author + filename`; checksum validates content.** Stop before running `update`, verify the exact database and history table, compare identity/filters/configuration, and inspect the actual schema and data. Never delete history or retry blindly. Create new changesets for new changes, keep legacy identities stable, and use `status`/SQL preview plus post-checks to protect migration history across environments.
