# Updating by Changeset Count with update-count

## 1. When do you need to update only part of a changelog?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Learners need to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Normally, the `update` command advances the database through **all eligible pending changesets** in the changelog. However, some releases require stopping intentionally after a few changesets to verify data, upgrade the application, or wait for approval of the next step.

Liquibase provides the **`update-count`** command to apply a **limited number of changesets** instead of continuing through the entire eligible changeset set. This is a tool for controlled staged deployment, not a tool that automatically understands business milestones.

For example, a data migration consists of six changesets in order:

```text
001  Create status catalog table
002  Load three standard status codes
003  Add status_code column to customer table
004  Backfill legacy status data
005  Enforce NOT NULL on status_code
006  Create foreign key status_code -> catalog table
```

The team can use `update-count` to apply 001–002 and pause to inspect; next apply 003–004, deploy the application, and verify the backfill; finally apply 005–006. However, this is **only safe when** the changeset order and stopping points have been deliberately designed, filters do not change unexpectedly between runs, and database history is reconciled before continuing.

After this lesson, you will know the CLI syntax, how Liquibase selects changesets, interactions with filters and `DATABASECHANGELOG`, pre/post-verification, risks of mid-run failure, and how to roll back or resume a deployment sequence.

## 2. Distinguishing update, update-count, and preview commands

| Command | Primary purpose | Important caveat |
|---|---|---|
| `update` | Applies all eligible pending changesets | Does not automatically stop at a mid-changelog business milestone |
| `update-count` | Applies a limited number of changesets | The count does not equal file count, SQL statement count, or row count |
| `update-sql` | Generates expected SQL for a full update without applying it | Useful for impact review, yet may cover more than the intended deployment batch |
| `update-count-sql` | Generates expected SQL for a count-limited update, where supported | Must use the exact same count, changelog, DBMS, and filters as the real run |
| `status --verbose` | Inspects unexecuted changesets under the current configuration | Helps identify candidates, yet does not replace SQL review or data checks |
| `history` | Views already-applied changeset history | Supports verifying the result of the deployment batch |
| `rollback-count` | Reverts a number of changesets via the appropriate rollback mechanism | Does not inherently reverse the exact prior "batch" if history changed afterward |

Command names and parameter syntax may vary across Liquibase versions. This lesson uses kebab-case CLI names such as `update-count` and `update-count-sql`. If a project uses an older version with camelCase names like `updateCount`, verify what that version supports; do not mix syntax across two CLI generations without checking.

**Limitation to remember:** `update-count` limits **the number of changesets Liquibase processes for update**; it has no built-in awareness that "the first two changesets finish creating the schema" or "wait for application upgrade." Business logic and stopping points are designed by the operator.

## 3. Basic syntax of update-count

Example command for two changesets:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count --count=2
```

Meaning of each part:

- `--changelog-file` points to the root changelog Liquibase will traverse.
- `update-count` requests updating a limited number of changesets.
- `--count=2` specifies the maximum number of changes for that invocation according to the CLI version's mechanism.

Database connection settings (URL, username, password, schema, driver, search path) must be provided via Liquibase configuration or corresponding flags. The example above **contains no real credentials** and should not be run without confirming the target database.

Preview the SQL of a count-limited update with the corresponding command:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count-sql --count=2
```

The preview command does not apply DDL/DML. Review the generated SQL and compare it against expectations before running `update-count`. If the version in use does not recognize `update-count-sql` or the `--count` option placement, consult the documentation/help of the **exact version pinned in the project** rather than assuming CLI upgrades are harmless.

### 3.1. Count must be a valid quantity

The `count` value must follow CLI rules (a positive integer representing the number of changesets to apply). Do not pass expressions like `2+3`, filenames, tags, or changeset names to `--count`. Avoid relying on `count=0` or negative counts for "do nothing" behavior; if you only want to inspect state, use read/preview commands instead of trying to execute an empty update.

If fewer eligible changesets remain than `count`, Liquibase cannot invent extra changesets just to reach the count. Before running, inspect the actual candidate count and **identities**; do not interpret command completion as proof that exactly `count` changesets were applied.

### 3.2. Why count changesets instead of SQL statements?

A single changeset can contain multiple changes:

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-customer-and-index
      author: schema-team
      changes:
        - createTable:
            tableName: customer_account
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
        - createIndex:
            tableName: customer_account
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
```

Even though Liquibase generates multiple SQL statements to perform both changes, **this is still a single changeset** with one identifier. `--count=1` does not mean "run only the first SQL statement"; it treats the changeset as the unit of update recorded in history.

Similarly, a `loadData` change may load thousands of CSV rows, yet it lives inside a single changeset. Count is not the number of inserted/updated rows either.

## 4. Which changesets are counted into the update batch?

The candidate set Liquibase processes depends on multiple factors. You can picture it as:

```text
Root changelog
      |
      v
Changeset order via include/includeAll and declarations
      |
      v
Context, label, DBMS filters, and matching conditions
      |
      v
Comparison against DATABASECHANGELOG
      |
      v
Set of changesets Liquibase needs to process on this run
      |
      v
update-count limits the number updated
```

This is a mental model, not an exact specification of internal evaluation order across all versions. The key point is that **count applies to processing changesets under execution-time conditions**, rather than naively slicing the first N lines of a changelog file.

### 4.1. Order and includes matter more than id names

Liquibase traverses the changelog in the order items are loaded. If the root declares:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-catalog.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-seed-catalog.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-add-status-column.yaml
      relativeToChangelogFile: true
```

then the include order dictates the loading sequence of child files. `id` values like `001`, `002` help human readers follow along, not an engine that sorts all changesets numerically. When using `includeAll`, changes in a directory are traversed per Liquibase's sorting mechanism; verify the actual file order rather than relying on folder names or assuming numbering alone suffices.

### 4.2. Identifiers and history determine whether a change has run

Liquibase identifies a changeset by the combination of `id`, `author`, and the changelog file's logical path. This information appears in `DATABASECHANGELOG`, alongside checksum, timestamp, and execution type.

Suppose changesets `001` and `002` ran previously. Calling `update-count --count=2` next time with the same changelog does not mean Liquibase re-runs 001–002. It checks history and normally proceeds to unapplied changesets, subject to special attributes like `runAlways` or `runOnChange`.

**Never alter `id`, `author`, logical path, or the content of an already-deployed changeset just to shift the count result.** Those edits can cause Liquibase to treat an old changeset as new or raise checksum errors.

### 4.3. Contexts, labels, and DBMS can change the selected set

A changeset declaring:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-test-seed
      author: migration-team
      contextFilter: "@test"
      labels: test-data
      dbms: postgresql
      changes:
        - insert:
            tableName: audit_marker
            columns:
              - column:
                  name: marker
                  value: fixture
```

will not have the same selection eligibility between `test` and `prod` context runs. If you set `--count=2` while changing `--context-filter` or `--label-filter` between runs, the two selected changesets can differ completely from the expected list. Do not include test data in a production root changelog and rely on count as a safeguard.

Moreover, omitting context/label filters does not automatically mean Liquibase runs only unlabeled changesets. Ordinary contexts can still be considered when no filter is passed, whereas `@test` requires the context to be specified explicitly. Therefore, enforce an explicit filter policy in the pipeline.

### 4.4. Preconditions, MARK_RAN, and rerun mechanisms

Preconditions can halt execution with `HALT`, skip a changeset to retry with `CONTINUE`, or mark history with `MARK_RAN` depending on placement and attributes. A changeset recorded as `MARK_RAN` can appear in `DATABASECHANGELOG` even though its modifying SQL was never executed.

Attributes like `runAlways` and `runOnChange` can also cause changesets already in history to be processed again. When using `update-count` with these mechanisms, do not assume count always corresponds to N **brand-new** IDs and N distinct structural changes. Inspect candidates and expected SQL with your actual Liquibase version.

## 5. End-to-end example: six changesets and three update batches

Assume the database already has a `customer_account(id, legacy_status)` table with historical data. The new application wants to use a `status_code` column and an `account_status_catalog` lookup table. Before tightening constraints, data must be normalized and application writers must stop producing NULLs or out-of-catalog codes.

Design six changesets:

| ID | Change | Prerequisites and risks |
|---|---|---|
| 001 | Create `account_status_catalog` table | Table does not exist yet and deploy user has DDL privileges |
| 002 | Seed `ACTIVE`, `SUSPENDED`, `PENDING` codes | Catalog table exists; no duplicate codes |
| 003 | Add nullable `status_code` column | `customer_account` table already exists |
| 004 | Backfill from `legacy_status` | Old values are mappable and business rules are approved |
| 005 | Add `NOT NULL` on `status_code` | No NULLs remain; all writers are compatible |
| 006 | Add FK to catalog table | No orphaned codes; column types match |

### 5.1. Example declaring structure and catalog

The YAML snippets below **illustrate changeset contents** within a changelog, not an entire project to build in a lab.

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

  - changeSet:
      id: 002-seed-status-catalog
      author: migration-team
      changes:
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: ACTIVE
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: SUSPENDED
        - insert:
            tableName: account_status_catalog
            columns:
              - column:
                  name: code
                  value: PENDING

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
```

Step 003 intentionally **omits `NOT NULL`** so existing rows and older application instances can continue operating during the transition phase.

### 5.2. Backfill and tightening constraints

Example appending three more changesets at the end of the changelog. The backfill SQL below is for PostgreSQL:

```yaml
  - changeSet:
      id: 004-backfill-status-code
      author: migration-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account
              WHERE legacy_status IS NOT NULL
                AND btrim(legacy_status) <> ''
                AND lower(btrim(legacy_status)) NOT IN
                    ('active', 'enabled',
                     'disabled', 'suspended')
      changes:
        - sql:
            sql: |
              UPDATE customer_account
              SET status_code = CASE
                  WHEN legacy_status IS NULL
                    OR btrim(legacy_status) = ''
                    THEN 'PENDING'
                  WHEN lower(btrim(legacy_status)) IN
                       ('active', 'enabled')
                    THEN 'ACTIVE'
                  WHEN lower(btrim(legacy_status)) IN
                       ('disabled', 'suspended')
                    THEN 'SUSPENDED'
              END
              WHERE status_code IS NULL;

  - changeSet:
      id: 005-require-status-code
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*) FROM customer_account
              WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer_account
            columnName: status_code
            columnDataType: varchar(20)

  - changeSet:
      id: 006-reference-status-catalog
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account c
              WHERE c.status_code IS NOT NULL
                AND NOT EXISTS (
                  SELECT 1
                  FROM account_status_catalog s
                  WHERE s.code = c.status_code
                )
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_customer_status_code
            baseTableName: customer_account
            baseColumnNames: status_code
            referencedTableName: account_status_catalog
            referencedColumnNames: code
```

**Business assumption:** `legacy_status = NULL` or an empty string is allowed to map to `PENDING`. If that rule has not been approved, do not use this migration; classify unknown data instead of assigning a default state arbitrarily.

**Example scope limitation:** changesets 004–006 are written as a continuation of the previous YAML snippet to illustrate a six-changeset changelog. If split across multiple files, wrap each block in a valid `databaseChangeLog` structure and coordinate includes accordingly. Using PostgreSQL-specific SQL in 004 means environments on other DBMSs need an equivalent backfill solution; never skip 004 and proceed to tighten constraints as if the data were ready.

## 6. Deploying in three verified update-count batches

Assume the database has not run any of the six example changesets, all qualify under filters, and no other changesets are interleaved. These are required conditions for the illustrative count commands below to correspond to the expected IDs.

### Batch A — count=2: create and seed catalog data

Preview:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count-sql --count=2
```

Confirm the SQL only creates the catalog table and seeds three codes. Then run on the test database:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count --count=2
```

Verify:

```sql
SELECT code
FROM account_status_catalog
ORDER BY code;
```

Expect exactly `ACTIVE`, `PENDING`, and `SUSPENDED`; verify `DATABASECHANGELOG` for IDs 001 and 002. If the command ran partially and failed, do not automatically re-invoke it without inspecting state.

### Batch B — count=2: add column and backfill

Before this batch, evaluate legacy data mappability. After previewing SQL and confirming 003–004 are the next two pending changesets, run:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count --count=2
```

Batch B creates nullable `status_code` and backfills data. Next, check:

```sql
SELECT COUNT(*) AS unresolved_rows
FROM customer_account
WHERE status_code IS NULL;
```

At the same time, compare the new codes against the legacy mapping rules and count any codes missing from the catalog. Only once results are verified should you roll out the application using the new column or prepare to tighten constraints.

**Intentional stopping point:** before Batch C, all data-writing code must be compatible with `status_code`. If an older application still INSERTs/UPDATEs leaving this column NULL, the earlier backfill does not guarantee Batch C's constraints will succeed.

### Batch C — count=2: NOT NULL and foreign key

Once the application and data satisfy the prerequisites:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count-sql --count=2

liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count --count=2
```

Expect Liquibase to process 005–006. Verify constraint metadata, deployment history, and run an appropriate test transaction to confirm the DBMS rejects NULL or codes absent from the catalog table.

### 6.1. Why not run count=6 from the start?

Even with the same six changesets, `count=6` can push the database straight from the old schema to the new constraints **without a window to deploy transitional application writers and reconcile data**. For production with concurrent writes, the operational pause matters more than the convenience of a single command.

### 6.2. Why not assume the next batch is always the same two changesets?

Suppose a coworker inserts a `002b-fix-status-catalog` changeset into the changelog between two deployments. Or the pipeline adds a label, targets a different DBMS, or hits a database where some steps ran earlier. `count=2` in Batch B might then pick 002b–003 instead of 003–004.

**Therefore, every batch must verify the pending ID/AUTHOR/FILENAME list** before execution, rather than passing count without checking actual ordering.

## 7. Pre-command checklist: verifying the exact changeset set

A safe `update-count` run should confirm four groups of conditions:

1. **Exact target:** database URL, username, schema/catalog, DBMS, Liquibase version.
2. **Exact source:** root changelog, included files, logical paths, and commit/artifact.
3. **Exact filters:** contexts, labels, DBMS settings, and conditional changes.
4. **Exact milestone:** ID/author/file of the N expected changesets and data state prior to applying.

After setting connection and filters, run:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate

liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  status --verbose
```

`validate` catches structural/changelog issues Liquibase can verify, yet does not prove DDL will run fast or data satisfies business rules. `status --verbose` lists candidates, yet you must also cross-check history and SQL impact if the system uses `runAlways`, `runOnChange`, or preconditions that alter actual execution.

Before updating, generate a preview matching the exact count and configuration you intend to use:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-count-sql --count=2
```

Do not treat `update-sql` (without count) as an accurate preview for `update-count --count=2`, because the displayed change list may be longer.

## 8. Context and label filters in a count-limited batch

Example test deployment selecting only changesets matching a specific context and label:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=test \
  --label-filter=integration \
  update-count-sql --count=2
```

After review, the execution command must preserve both filters:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --context-filter=test \
  --label-filter=integration \
  update-count --count=2
```

If preview selects `test` while update selects `prod`, `count=2` may apply to two completely different candidates. Control this with version-controlled pipeline parameters rather than inconsistent manual input.

### 8.1. A deploy batch is not a context

A label like `release-2026-11` can help group changesets, yet **labels do not replace count** and count does not replace labels. If the business genuinely requires a fixed business milestone, combine clear changelog/label organization with explicit ID verification rather than trusting that "the next two changesets" is always right.

### 8.2. Filters can exclude dependent changesets

If backfill 004 belongs to the `data-fix` context while NOT NULL 005 has no context, a run selecting `prod` may skip 004 and still evaluate 005. As a result, 005's precondition halts execution, or if designed without guards, the DDL can fail.

Filters must be reviewed across the **dependency chain**, not only per individual changeset. Foundational schema changesets and mandatory backfills should normally never be accidentally filtered out by mismatched filters.

## 9. DATABASECHANGELOG history confirms what actually executed

Liquibase records history in the `DATABASECHANGELOG` table of the target database. Key fields typically include `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, and `MD5SUM`.

Read-only query using the default table name:

```sql
SELECT ID,
       AUTHOR,
       FILENAME,
       DATEEXECUTED,
       ORDEREXECUTED,
       EXECTYPE,
       MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED, DATEEXECUTED;
```

Do not assume every project uses the same schema for `DATABASECHANGELOG`; Liquibase configuration can specify different metadata schemas and table names. Inspect the exact history table of the database the command just touched.

### 9.1. Distinguishing changelog changesets from history records

- The changelog contains all designed changesets, both old and new.
- History shows which changesets were executed or marked per Liquibase's mechanism.
- A changeset with `runOnChange` or `runAlways` has special rerun behavior; do not infer execution frequency solely by counting distinct IDs.
- `EXECTYPE` can reflect `EXECUTED`, `MARK_RAN`, or `RERAN` depending on operation and version.

Do not just verify that `DATABASECHANGELOG` rows increased by `count`. A changeset handled via a precondition or rerun rule can cause new row counts to differ from the number of modifying SQL statements executed. **Reconcile changeset identities and actual schema/data effects.**

### 9.2. When history differs across environments

Staging may have run 001–004 while production has only run 001–002. Even with the same root changelog and `count=2`, the two environments will process different candidates. Treat each database's pending list as an independent verification source rather than copying staging's assumptions to production.

## 10. Proper response when an update-count batch fails

`update-count` does not wrap multiple changesets into a single global transaction guaranteeing "all succeed or all roll back." Liquibase normally manages transactions per changeset when the DBMS supports it, yet DDL in some engines can auto-commit or fail to roll back as expected. Therefore, an update with `count=3` may have partially succeeded before hitting an error.

Suppose Batch B expects 003–004, yet backfill 004 encounters unmappable legacy data:

1. **Halt the pipeline.** Do not immediately proceed to 005–006.
2. **Read logs** to identify the failing changeset, SQL statement, or precondition.
3. **Inspect `DATABASECHANGELOG`** to check whether 003 was recorded; do not infer from the last log line.
4. **Inspect actual schema and data** to check whether 003 added the column and whether 004 updated partially.
5. **Classify the error**: dirty data, missing privileges, invalid SQL, locks, timeouts, wrong DBMS config, or concurrent modifications.
6. **Choose a forward-fix or recovery path** based on transaction behavior and data impact, with required approvals.
7. **Re-check the pending set and preview** before continuing; counts after an incident may no longer correspond to the original IDs.

If 004's transaction rolled back cleanly, you can fix the source data via controlled changes and re-run the failed changeset. If the DBMS committed partially, reconcile state and design a safe continuation procedure. Never delete `DATABASECHANGELOG` records or run `clearCheckSums` just to make state look clean.

### 10.1. Do not assume re-running the same count is idempotent

Re-running `update-count --count=2` after Batch A succeeded **does not repeat Batch A** under normal conditions; it may advance into Batch B. This is especially dangerous when a CI/CD job retries automatically without checking state.

Therefore, the job must verify **expected IDs and current state** before running; on retry, check whether the batch's target has already been reached before deciding to no-op, run a compensating step, or stop for investigation.

## 11. Rollback-count is not a default Undo button

Liquibase provides `rollback-count` to revert a number of changesets via rollback definitions and history. Conceptual example:

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count-sql --count=2

liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  rollback-count --count=2
```

SQL preview command names and options may vary by version. Before running rollback, check support and the rollback definition of every changeset.

**What must never be inferred:** that if the most recent run used `update-count --count=2`, it is safe to run `rollback-count --count=2` at any later time to return to the prior state. Other changesets may have run after that update, including from another pipeline. Rollback-count operates on current history and configuration; the reverted set may no longer be the exact two changes just deployed.

For data backfills, rollback also carries the risk of information loss or non-reversibility. For example, mapping both `enabled` and `active` to `ACTIVE` is many-to-one; if the old value was overwritten, running a reverse UPDATE cannot recover the original value.

### 11.1. Three-layer rollback verification

1. **Exact changesets to revert:** identify ID/author/file and history order, never rely solely on count.
2. **Valid rollback SQL:** review preview, constraints, dependent tables, and data transformations.
3. **Application still compatible:** rolling back the database can break a newer application version; sometimes you must roll back the application first or use a forward fix.

When rollback is unsafe, choose a reviewed forward-fix migration, backup, or prepared data recovery plan. In CI/CD, tagging deployment milestones can help identify target recovery states, provided tags are managed consistently per database.

## 12. How runOnChange, runAlways, and preconditions affect count semantics

A view-creating changeset might declare:

```yaml
databaseChangeLog:
  - changeSet:
      id: 030-customer-summary-view
      author: db-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_summary
            replaceIfExists: true
            selectQuery: |
              SELECT id, email
              FROM customer_account
```

When the view definition changes in a way that affects its checksum, Liquibase can reprocess a changeset already present in history. If a changelog contains such changesets, the formula "count=2 means running two never-seen IDs" is no longer reliable. Similarly, `runAlways` and `MARK_RAN` alter the relationship between processing behavior and actual SQL statements.

Recommendations:

- Do not overuse `runAlways` for DDL/DML that is unsafe to re-run.
- Do not use `MARK_RAN` to bypass preconditions verifying critical data.
- For `runOnChange`, inspect the SQL and impact of re-execution before including it in a counted batch.
- When you need a batch with a fixed set of changesets, consider splitting releases cleanly or selecting via tags/labels and a verified workflow instead of relying solely on count.

## 13. update-count and Spring Boot application deployment steps

Spring Boot commonly integrates Liquibase, for example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

This configuration normally triggers Liquibase to run **update** automatically at application startup, without any built-in count limit like the `update-count` CLI. If a pipeline just ran `update-count --count=2` and then a Spring Boot application with automatic Liquibase starts up, startup can immediately apply **the remaining pending changesets**—breaking the intended stopping point.

With a count-based rollout strategy, decide clearly who owns migrations:

- **Pipeline owns migrations:** run counted CLI commands and verify at each milestone; consider disabling automatic Liquibase inside application instances via `spring.liquibase.enabled: false` if appropriate for the architecture.
- **Application owns migrations:** use a consistent startup policy, normally applying all eligible changesets; stopping by count requires an explicitly designed external coordination mechanism, never assuming Spring Boot has a matching count property.

Liquibase uses `DATABASECHANGELOGLOCK` to coordinate multiple processes, yet the lock **does not guarantee** a subsequent instance startup will respect the pipeline's count milestone. Locks only resolve concurrent migration contention, not release logic.

## 14. CI/CD: packaging a stopping point into a release gate

A pipeline using `update-count` should verify **identities and ordering** rather than count alone.

```text
Build and lint/validate changelog
             |
             v
Confirm target DB / artifact / filters / DBMS
             |
             v
validate + status --verbose
             |
             v
Compare pending IDs against approved manifest/milestone
             |
             v
update-count-sql --count=N
             |
             v
Review SQL / data / locks / rollback plan
             |
             v
update-count --count=N
             |
             v
Reconcile DATABASECHANGELOG + schema/data
             |
             v
Approve opening the next gate
```

In a real pipeline:

1. **Pin artifact and version:** use the exact same changelog and Liquibase version from preview through update. Never edit already-deployed files between batches without review.
2. **Pin target DB:** URL, schema, and credentials must be verified from managed secrets/config; use least privilege.
3. **Pin filters:** contexts, labels, DBMS, and includes must match; never preview on test and apply to prod while skipping history reconciliation.
4. **Verify candidates:** record the list of ID/AUTHOR/FILENAME values, not just "there are two changesets."
5. **Inspect SQL:** check DDL, data changes, preconditions, locking operations, and rollback feasibility.
6. **Run update:** only once candidates and data prerequisites pass.
7. **Post-verify:** verify schema, data, changeset identities, and application logs; record commit/artifact, count, filters, and results.
8. **Prevent blind retries:** if a job reruns, confirm whether the milestone was already reached so it does not automatically execute the next batch.

A release gate can rely on manual approval or automated checks, yet `update-count` itself does not schedule, pause for humans, or monitor application health. Those mechanisms must be provided by the pipeline or deployment workflow.

## 15. Easily misunderstood scenarios

| Symptom | Causes to inspect | Action |
|---|---|---|
| `--count=2` runs the wrong two IDs | Pending set differs due to filters, history, includes, or newly inserted changesets | Read `status` and changeset identities; compare with approved milestone |
| Re-running the same count applies the next batch | First batch was recorded; Liquibase moved to new candidates | Block non-idempotent retries with milestone checks |
| Batch A succeeds but Batch B fails | Precondition, legacy data, DBMS, locks, or backfill SQL error | Read logs, history, and data state; fix root cause with verification |
| `update-count-sql` differs from executed SQL | Preview and update used different DB, filters, artifact, or history state | Pin configuration; generate a fresh preview |
| Count reached yet fewer SQL statements than expected | A changeset has multiple/fewer statements, or `MARK_RAN`/rerun rules applied | Check `EXECTYPE`, expected SQL, and post-verify schema state |
| Batch B runs without backfill | Backfill filtered out by context/dbms or misordered | Review dependency chain and filters; do not proceed to constraints |
| Spring Boot runs the entire changelog right after pipeline ran two changesets | Application automatically calls update on startup | Unify migration ownership and configure startup appropriately |
| Rollback-count removes the wrong set | Other changesets ran afterward or history differed | Identify rollback set by ID/tag; review SQL and dependencies |
| Liquibase reports checksum mismatch | Edited already-executed historical changeset | Restore history and create a new changeset when needed |
| Staging and production count differently | History, DBMS, data, or contexts/labels differ | Plan per target database |
| `update-count` reports completion yet app still fails | Schema changed while app is incompatible or data quality not met | Combine app tests, reconciliation, and release gates |

Never fix problems by bumping `count` until "enough" ran or by deleting `DATABASECHANGELOG` rows directly. Every state change must be accounted for by changesets and actual data.

## 16. Practice exercise: deploying three batches on a test database

**Scenario:** a dedicated lab PostgreSQL database has table `customer_account(id, legacy_status)`. The changelog consists of the six changesets from section 5. Learners must deploy in three `count=2` batches without using a production database.

### Step 1. Prepare and verify initial state

- Seed test data with `active`, `enabled`, `disabled`, `suspended`, and NULL.
- Inspect unmappable data; if you add a `closed` value, the backfill precondition must halt instead of guessing a code.
- Check initial `DATABASECHANGELOG` and `status --verbose` to know the exact pending changeset count.
- Confirm the root changelog and filters do not skip any prerequisite steps.

### Step 2. Run Batch A

Preview `count=2`, confirm exactly 001–002; then update. Inspect the catalog table and history. Record ID, AUTHOR, FILENAME, and EXECTYPE.

### Step 3. Run Batch B

Preview 003–004. If the precondition halts because of `closed`, resolve the exception in the test source data rather than editing an already-executed changeset. Update, check NULL count, verify mappings, and observe transactions/locks with larger row counts.

### Step 4. Set an application transition milestone

Simulate a legacy writer capable of INSERTing new rows without `status_code`. Explain why legacy write paths must be retired or dual-write added before enforcing constraints. Backfill again if needed and verify all data meets conditions.

### Step 5. Run Batch C

Preview 005–006, inspect constraint SQL and rollback feasibility. After updating, test inserting `status_code = NULL` and an out-of-catalog code inside a lab transaction to confirm constraints work.

### Step 6. Test retry behavior

Run `status --verbose` again. Answer: if you re-run `update-count --count=2` right now while the changelog also has new changesets 007–008, what could Liquibase do? Why must a CI/CD job verify changeset identities before retrying?

### Step 7. Analyze rollback

Inspect `rollback-count-sql --count=2` and compare with history. Explain why you should not run an actual rollback without analyzing whether the last two changesets have dependencies or unrecoverable data.

**Completion criteria:** each batch has an expected ID list and post-verification evidence; no bypassed preconditions, no unintended data duplication, and no assumption that count creates a single transaction spanning multiple changesets.

## 17. Checklist before using update-count in production

- [ ] Confirmed using `update-count` because a real deployment stopping point is needed, not just to split numbers arbitrarily.
- [ ] Have an explicit ID/AUTHOR/FILENAME list for each batch, not only a `count` number.
- [ ] Root changelog, include order, and filter policy verified.
- [ ] DBMS, URL, schema, and migration account point to the exact environment.
- [ ] `validate` and `status --verbose` run with actual deployment settings.
- [ ] `update-count-sql --count=N` preview reviewed for the pinned Liquibase version.
- [ ] Each batch has explicit prerequisites and post-update schema/data checks.
- [ ] No dependent steps split improperly or filtered out between batches.
- [ ] Accounted for `runAlways`, `runOnChange`, and `MARK_RAN`/`CONTINUE` preconditions if present.
- [ ] Checked `DATABASECHANGELOG` history before and after; distinguished count from SQL statement count.
- [ ] Auto-retry jobs cannot accidentally advance into subsequent changesets.
- [ ] With Spring Boot, agreed clearly on whether the application or pipeline owns Liquibase execution.
- [ ] Prepared handling for partial batch success; did not assume batch-wide atomicity.
- [ ] Rollback-count reviewed separately; not treated as the default inverse of update-count.
- [ ] Executed changelogs kept immutable; no edits to checksums or paths to manipulate pending sets.
- [ ] Every release milestone can be independently verified and approved before proceeding.

**Conclusion:** `update-count` allows Liquibase to update a database by a limited number of changesets, which is highly useful when pausing to inspect data, deploy transitional application code, or approve a migration stage. The tool's value lies in **controlled stopping points**, not in the count number itself. Always verify candidate identities and order, preview SQL, reconcile `DATABASECHANGELOG`, and verify business state after each batch; skipping those steps can cause the exact same `--count=2` command to produce different results across runs or environments.
