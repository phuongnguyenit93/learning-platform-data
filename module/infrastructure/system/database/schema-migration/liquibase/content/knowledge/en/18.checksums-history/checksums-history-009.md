# mark-next-changeset-ran and the Risks of Skipping Changes

Liquibase manages migrations based on changelogs and the history of changesets applied to a database. However, some systems already existed before Liquibase was introduced: tables were created manually, schemas were deployed with another tool, or an operations team ran SQL outside the pipeline. When connecting Liquibase to such a database, the team must synchronize **the history Liquibase knows** with **the database state that exists**.

The **mark-next-changeset-ran** command lets you mark the next unrecorded changeset as executed without executing that changeset's changes. It is a narrowly scoped tool, useful in certain baseline scenarios or when a change was already applied manually and verified equivalent. However, if used to skip an unexecuted migration, the database will lack schema or data that subsequent changesets assume. A history row saying "executed" is not proof that the SQL actually ran.

This lesson belongs to the **Checksums and History** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This content focuses on the semantics of `mark-next-changeset-ran`, preconditions for its use, differences from other history-sync mechanisms, and how to assess risk before skipping a change.

## 1. What Does mark-next-changeset-ran Do?

In a normal `update` workflow, Liquibase reads the changelog, compares changesets against the **DATABASECHANGELOG** table, and executes changesets not yet recorded as executed.

The **mark-next-changeset-ran** command alters behavior at one specific point: it marks the next pending changeset within the selected changelog scope as executed **without executing that changeset's change section**. History is updated so Liquibase considers that changeset handled; on subsequent normal updates, the recorded changeset will not run as a new changeset.

Example:

~~~text
Changelog order:
  001-create-customer
  002-add-email
  003-create-email-index

Database state:
  Table customer was created manually equivalent to 001.
  Column email does not exist yet.
  Index on email does not exist yet.

If mark-next-changeset-ran marks 001:
  Liquibase records 001 as ran, without running CREATE TABLE.
  The next update can execute 002 and 003.
~~~

This example is only safe if the existing `customer` table truly matches the outcome changeset `001` was supposed to produce. If the table merely shares the same name while missing columns, having different types, or lacking a primary key or constraints, marking `001` as ran hides divergence and can make `002` fail or produce a broken schema.

**Core point:** `mark-next-changeset-ran` updates Liquibase history. It does not create tables, add columns, load CSVs, create indexes, backfill data, or fix database state.

## 2. Distinguishing update, mark-next-changeset-ran, and changelogSync

All of these commands deal with unrecorded changesets, yet their goals differ.

| Mechanism | What happens to the changeset | Is change SQL executed? | General scope |
|---|---|---|---|
| `update` | Runs unapplied changesets according to selected order and conditions | Yes, for executed changesets | Eligible remaining changesets |
| `mark-next-changeset-ran` | Marks the next pending changeset as ran | Does not run the marked changeset's changes | Single next changeset |
| `changelogSync` | Synchronizes history by marking unrecorded changesets as ran | Does not execute corresponding changes | Can cover many changesets in the selected changelog |
| `changelogSyncToTag` | Synchronizes history up to a specified tag per command scope | Does not execute corresponding changes | Changesets in scope up to the tag |
| `onFail=MARK_RAN` | When a changeset's precondition fails per configuration, records changeset as ran | Does not execute that changeset's changes | Changeset carrying that precondition |

Exact command names, options, and changeset selection can depend on Liquibase version. Check the help/docs of your exact runtime before operating. The table above describes general intent and does not replace checking actual contexts, labels, DBMS filters, and changelogs.

### 2.1. Why Not Use changelogSync Instead of mark-next?

Suppose a database already existed and only changeset `001` was applied manually; changesets `002` and `003` still need to run. If you run `changelogSync` across the whole changelog, you would mark `002` and `003` as ran as well even though those changes do not exist yet. Liquibase would then skip creating the needed column and index.

`mark-next-changeset-ran` has a narrower scope, yet still carries risk if the next changeset is the wrong one or was not actually applied. Narrower does not mean automatically safe.

## 3. Distinguishing mark-next from onFail=MARK_RAN

Both mechanisms share the major consequence that a changeset is recorded as ran without executing its change body, yet their triggers and timing differ.

**`mark-next-changeset-ran`** is an operational command invoked deliberately to mark the next pending changeset.

**`onFail=MARK_RAN`** is a policy attached to a changeset's precondition. When the precondition is evaluated and fails, Liquibase handles it per `onFail`; if set to `MARK_RAN`, the changeset is recorded as ran without executing its changes.

YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-reference-table
      author: database-team
      preConditions:
        - onFail: MARK_RAN
        - tableExists:
            tableName: reference_code
      changes:
        - createTable:
            tableName: reference_code
            columns:
              - column:
                  name: code
                  type: VARCHAR(30)
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

This example requires careful scrutiny of intent: the `tableExists` precondition *passes* when the table exists, so `onFail=MARK_RAN` will not trigger just because the table exists. If the goal is to mark the changeset ran when the table **already exists**, the condition must be written so it fails when the table exists, such as `NOT tableExists`. Still, checking only the table name does not prove the existing structure matches the `changeSet`.

Never use `MARK_RAN` as a generic error-suppression trick. If the database already has a table, thoroughly check columns, types, keys, constraints, indexes, and data before synchronizing history.

## 4. When Can mark-next-changeset-ran Be Considered?

The typical case is **baselining a database that already has a schema equivalent** to the first changeset in the changelog. For example:

- A legacy system built with manual SQL scripts is migrating to Liquibase.
- A new database provisioned from a vetted snapshot already contains objects matching the baseline changeset.
- A specific migration was executed outside Liquibase under a documented procedure, and the team wants to sync history after verifying the result.
- An environment was restored from a backup with known schema/data history and needs reconciliation against the changelog before continuing.

Before using it, you must have proof that **the change was applied completely and with identical semantics**. Evidence can include:

1. Comparing actual schema with expected definition: tables, columns, types, defaults, nullability, keys, and constraints.
2. Comparing indexes: name, columns, column order, uniqueness, predicate, expression, and valid status.
3. Comparing data created or transformed by the changeset: keys, row counts, values, relationships, and business invariants.
4. Confirming target database, schema, user, and changelog path.
5. Confirming the next changeset is indeed the one applied outside Liquibase.
6. Recording verifier, timestamp, evidence, and justification for syncing history.

If equivalence cannot be proven, let Liquibase execute the migration normally or write an appropriate baseline/migration after redesign. Never use a mark command to make a non-compliant database "look compliant".

## 5. Before Marking, Identify the Exact Next Changeset

Because the command includes **next**, getting the ordering wrong is a major risk. Which changeset is next depends on the active changelog and how Liquibase selects changes on that run.

Factors to review:

- Root changelog file and files loaded via `include`/`includeAll`.
- Changeset declaration order inside files.
- ID, author, and changelog path.
- Context and label filters.
- DBMS filters.
- Changesets already present in `DATABASECHANGELOG`.
- Which changesets are filtered out, skipped, or already recorded.
- Active Liquibase runtime and connection configuration.

Do not guess "next" based on the highest numeric ID. IDs are team-chosen identifiers; processing order comes from changelog structure and effective filters, not necessarily numerical order.

Example:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-baseline.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/010-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-order.yaml
      relativeToChangelogFile: true
~~~

If `baseline` is already recorded, the next changeset may belong to `customer`. Yet if a context/label filter excludes that changeset, or the database already has different history, which changeset is "next" can shift. Always check `status` and effective configuration before running the command.

## 6. Baseline Example: Schema Already Created Outside Liquibase

Suppose a legacy database already has the `customer` table:

~~~sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
~~~

Current changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: database-team
      changes:
        - createTable:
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
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false

  - changeSet:
      id: 002-create-customer-email-index
      author: database-team
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
~~~

The legacy database may already have the `customer` table with the right structure yet lack a Liquibase history table or a record for changeset `001`. After comparing actual schema against the expected result of changeset `001`, the team can consider marking the **next changeset** as ran. Afterward, `update` will process changeset `002` to create the index if it does not yet exist and history allows.

If the legacy table lacks `NOT NULL`, has a different `email` type, lacks the primary key, or lives in a different schema, marking `001` is wrong. Changeset `002` might still run, leaving the final state broken. If the index also existed beforehand, verify that index's definition before letting `002` run.

### 6.1. Inspecting Schema Before Baselining

On PostgreSQL, inspect columns and types:

~~~sql
SELECT table_schema, table_name, column_name,
       data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
ORDER BY ordinal_position;
~~~

Inspect constraints:

~~~sql
SELECT tc.constraint_name, tc.constraint_type,
       kcu.column_name
FROM information_schema.table_constraints tc
LEFT JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
 AND tc.table_schema = kcu.table_schema
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'customer'
ORDER BY tc.constraint_name, kcu.ordinal_position;
~~~

Inspect indexes:

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'customer'
ORDER BY indexname;
~~~

These queries are PostgreSQL examples. Other DBMSs have different catalogs and metadata representations. Comparison must also cover attributes not shown in a simple query, such as expressions, partial predicates, collations, or storage options when relevant.

## 7. Command Invocation and Configuration Control

Once Liquibase connection and changelog are configured, the command typically looks like:

~~~bash
liquibase mark-next-changeset-ran
~~~

Changelog/connection options can be passed according to version and deployment style, such as a dedicated properties file or CLI flags. Never place passwords directly into shell history, pipeline output, or documentation.

Before running the command:

1. Verify target URL and database.
2. Verify the schema containing `DATABASECHANGELOG`.
3. Verify the root changelog and includes.
4. Run `status --verbose` to inspect unrecorded changesets.
5. Read the next changeset and compare it against actual database state.
6. Confirm context, label, and DBMS filters.
7. Save review evidence and get a second reviewer if targeting a critical environment.
8. Only then run `mark-next-changeset-ran`.

Example connection configuration managed outside the command:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://db-host:5432/application
username=liquibase_migrator
# Password is supplied via a secret store or the environment's security mechanism
~~~

This is only a configuration example, not a file you need to create in this lesson. Use your system's secret mechanism and avoid committing real credentials to the repository.

Parameter names, configuration, and behavior can vary across Liquibase versions. Check the help of your exact runtime and confirm the changelog path is resolved accurately by the CLI. Never stop at a successful exit code; verify the right changeset was recorded and schema state did not change unexpectedly.

## 8. DATABASECHANGELOG After Marking

Liquibase stores changeset history in **DATABASECHANGELOG**. Useful columns to check include:

| Column | General meaning |
|---|---|
| ID | Changeset ID |
| AUTHOR | Author declared in changelog |
| FILENAME | Changelog path used for identification |
| MD5SUM | Changeset checksum per Liquibase mechanism |
| DATEEXECUTED | Timestamp when execution/recording occurred |
| ORDEREXECUTED | Recording order in history |
| EXECTYPE | Execution/recording outcome type |

After `mark-next-changeset-ran`, the changeset is recorded as executed without running its change. Depending on version and context, `EXECTYPE` typically shows **`MARK_RAN`**. Do not inspect only `EXECTYPE`; reconcile ID, AUTHOR, FILENAME, checksum, and changelog contents.

Example query on PostgreSQL:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

**History is proof that Liquibase recorded a state, not independent proof that SQL produced the physical result.** Especially for marked changesets, external schema/data proof outside the history table is mandatory.

## 9. Does a Checksum Prove the Change Was Applied?

No. A changeset checksum helps Liquibase detect unexpected edits to changelog content under the version's checksum mechanism. It is not a checksum of the entire database schema or data.

Distinguish clearly:

- **Changeset checksum:** value Liquibase calculates for changeset content per algorithm/version.
- **Actual state:** tables, columns, indexes, constraints, data, and privileges currently existing in the database.
- **DATABASECHANGELOG history:** which changesets were recorded, how, and when.

A changeset marked `MARK_RAN` can have a checksum written to history. That does not mean the change body ever ran. Conversely, a matching checksum also does not prove nobody edited the schema manually after deployment.

Example: a table-creation changeset is marked `MARK_RAN`; `DATABASECHANGELOG` has the row and checksum. Later someone alters `email` from `VARCHAR(255)` to `VARCHAR(100)` directly in the database. The changelog checksum still matches, yet the schema has drifted. A separate schema-inspection mechanism is needed if the project must detect drift.

**Never use `clear-checksums` to "fix" a skipped change.** Refreshing checksums does not execute skipped SQL and does not repair schema. If an old changeset needs adjustment, investigate history and design a supplemental changeset.

## 10. Biggest Risk: Marking a Change That Never Ran

Suppose the next changeset contains:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-customer-email
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email
                  type: VARCHAR(255)
~~~

If the database lacks the `email` column yet an operator runs `mark-next-changeset-ran` to bypass the migration, Liquibase records the changeset as ran while **the `email` column is never added**.

Subsequent changesets may:

- Create an index on `email` and fail because the column does not exist.
- Run SQL updating `email` and fail with "column does not exist".
- Create a view or procedure referencing `email` and fail.
- Let a new application start up and then fail queries because the schema is missing the column.
- Cause CI/CD to report migration success while integration tests fail later.

This is a form of **divergence between history and reality**. The error becomes even harder to catch when later steps do not touch the skipped object immediately.

## 11. Change Types Especially Dangerous to Skip

| Skipped changeset | Possible consequence |
|---|---|
| `createTable` | Table does not exist; dependent steps fail |
| `addColumn` | Application/SQL accessing the new column fails |
| `addNotNullConstraint` | Data still contains NULLs; business invariant unprotected |
| `addForeignKeyConstraint` | Referential integrity is unenforced |
| `createIndex` | Queries degrade; unique indexes fail to enforce uniqueness |
| `loadData` | Reference/seed data is absent despite history saying processed |
| Data `update` | Values remain unconverted; application logic reads stale values |
| `createView`/procedure | Database object or logic does not exist |
| Type change or backfill | Old data fails format expected by the new application |

Do not judge risk solely by changeset size. A one-line change adding `NOT NULL` can be a critical data-integrity guard; skipping it can cause worse failures than skipping an auxiliary index.

## 12. Impact on Dependent Changesets

Changesets are usually ordered with implicit or explicit dependencies:

~~~text
001-create-customer
        |
        v
002-add-email
        |
        v
003-backfill-email
        |
        v
004-add-email-not-null
        |
        v
005-create-email-index
~~~

If `002` is marked ran while the `email` column does not exist, `003`–`005` can fail. If subsequent steps do not touch `email` right away, the pipeline may stay green for a while before failing at runtime.

A precondition in a later changeset may stop some wrong operations, but it is not a mechanism to repair a skipped changeset. For instance, a `columnExists` precondition can halt `003` with a clear message, yet the database still lacks the column and history still marks `002` as ran. The operator still has to repair state via a verified migration.

**Never reorder released changesets just to alter what is "next".** Reordering can break history, dependencies, and checksums. If the changeset needing baselining is not the next one in order, stop and design an appropriate sync approach instead of shuffling the changelog to force the command's target.

## 13. Why mark-next Can Cause Environments to Diverge

Consider three environments:

| Environment | Initial state | Action | Result |
|---|---|---|---|
| Dev | Fresh database | Normal `update` | Changeset SQL is executed |
| Staging | Equivalent schema created manually | `mark-next` after verification | History synchronized, SQL did not run |
| Production | Table exists yet lacks constraint | `mark-next` without verification | History reports ran, constraint still missing |

The same changeset ID can have history rows in all three environments while originating differently. That is not necessarily wrong if the baseline was verified and resulting schema/data are equivalent. However, relying solely on "all three have a row in DATABASECHANGELOG" overlooks critical differences.

Workflows must verify the **final outcome** in every environment: schema, constraints, indexes, data, privileges, and configuration. Never treat changeset history as the sole proxy for database state.

## 14. mark-next and Rollback: Why Caution Is Essential

Once a changeset is recorded as executed, Liquibase treats it as part of applied history. If you later roll back to or past that changeset, Liquibase executes the declared rollback or supported automatic rollback.

This creates two scenarios:

**Scenario A — Equivalent change was applied manually:** rollback can undo that manually created object. For example, the `customer` table was created before Liquibase, and the table-creation changeset was marked ran; rolling back that changeset can run `DROP TABLE customer` if declared that way. This can cause data loss.

**Scenario B — Change was never applied:** rollback may still attempt to execute reversal SQL even though the object does not exist, causing errors or unexpected behavior.

Therefore, before marking ran, understand both forward and rollback directions. When baselining, the rollback of baseline changesets usually requires careful design aligned with data ownership. In some cases a baseline should never be rolled back like a newly created changeset; release procedures must define that boundary explicitly.

Never assume rollback is safe simply because the changeset appears in `DATABASECHANGELOG`.

## 15. Comparison with Baselining and changelogSync

When introducing Liquibase to an existing database, the goal is usually a **baseline**: establishing a management starting point so future changes are tracked.

Implementation options include:

| Approach | When appropriate | Risks / considerations |
|---|---|---|
| Create a baseline changeset representing current schema after inspection | Legacy system needs to begin tracking from current state | Must prove schema/data truly match |
| `mark-next-changeset-ran` for one changeset applied outside Liquibase | Exactly one equivalent next changeset needs recording | Picking the wrong next or lacking proof corrupts history |
| `changelogSync` for a set of equivalently applied changesets | Planned multi-changeset sync with thorough verification | Can accidentally mark unapplied changes as ran |
| Let Liquibase `update` run remaining changesets | Database lacks the corresponding changes | May conflict with manually created objects; needs proper migration/baseline |

No single baseline command is universally safe for all systems. For large databases, you may need schema snapshots, metadata comparisons, data reconciliation, and testing on a copy before deciding.

If multiple changesets were run manually, build a per-changeset matrix with matching evidence. Never run full `changelogSync` just because the database "looks like" the current version.

## 16. Safe Workflow Before Calling mark-next-changeset-ran

Use the following workflow as an operational gate:

### Step 1 — Freeze the Exact Inputs

- Select a reviewed artifact/changelog version.
- Confirm exact database URL and schema.
- Confirm contexts, labels, DBMS filters, and included files.
- Confirm no other pipeline/instance is modifying history concurrently.

### Step 2 — Identify the Next Changeset

- Run `status --verbose` with the exact same configuration.
- Read the exact ID, author, path, and content of the next changeset.
- Reconcile include order and active filters.
- If the next changeset is not the step applied manually, **stop**.

### Step 3 — Reconcile Actual Database State

- Compare tables/columns/types/defaults/nullability.
- Compare PKs, FKs, unique/check constraints, and indexes.
- Compare loaded/backfilled/transformed data.
- Check schema names, collations, extensions, or DBMS-specific attributes where relevant.
- Record any remaining discrepancies; do not mark until resolved.

### Step 4 — Review and Approve

- Save query/structure evidence before synchronizing.
- Confirm owner and justification for why SQL is not running through Liquibase.
- Review rollback impact and dependent changesets.
- Use controlled migration credentials, not broad application runtime accounts.

### Step 5 — Mark Exactly One Changeset

- Run `mark-next-changeset-ran` against the right database and changelog.
- Read output and verify the recorded ID/author/filename.
- Do not proceed automatically if the command selected the wrong changeset or errored.

### Step 6 — Post-Mark State Verification

- Inspect `DATABASECHANGELOG`.
- Confirm schema/data remain unchanged from before synchronization.
- Run `update` in an appropriate test environment to verify the subsequent changeset executes cleanly.
- Confirm no objects or data were omitted.

### Step 7 — Preserve Audit Trail

Record artifact, command, environment, timestamp, changeset, checksum, schema/data evidence, and approver. These details are vital when investigating cross-environment history differences.

## 17. Example Verification Queries After mark-next

After marking, confirm the changeset is in history:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
WHERE id = '001-create-customer'
  AND author = 'database-team';
~~~

Match results against actual ID, author, and filename in the changelog. Do not filter only by ID if the repository uses multiple authors or paths.

Then inspect table structure, e.g. on PostgreSQL:

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
ORDER BY ordinal_position;
~~~

Inspect indexes:

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'customer';
~~~

If the changeset was marked ran to represent table creation, queries must show table, columns, keys, and attributes equivalent to expected results. For data changesets, query values and relationships; schema metadata alone is insufficient.

**No single SELECT statement verifies every change.** Each changeset type needs assertions tailored to its target: DDL, DML, indexes, views, procedures, permissions, or reference data.

## 18. Handling a Mistakenly Marked Changeset

If you discover a changeset was marked `MARK_RAN` yet the actual change does not exist, treat it as a **history/database divergence incident**, not just a command mistake.

Sequence:

1. Pause pipelines/instances that could continue applying dependent migrations.
2. Identify the exact changeset, ID, author, filename, checksum, and timestamp when it was marked.
3. Compare current schema/data state against the change that should exist.
4. Check whether subsequent changesets have already run and whether they depend on the skipped change.
5. Design a new repair/forward-fix changeset to bring the database to the desired state.
6. Test on a copy with matching history and representative data.
7. Deploy the repair per release process; afterward verify schema/data and history.

Do not delete `DATABASECHANGELOG` rows or edit `EXECTYPE` to make a changeset appear "unrun" without a verified reconciliation plan. Deleting history does not execute SQL and can cause Liquibase to re-run operations on existing objects or already-modified data.

If a change must be applied again, a new changeset is usually easier to trace than editing old history. If lost data must be recovered, backup/restore may be required rather than just adding DDL.

## 19. Common Errors and Remediation

| Symptom | Possible cause | Remediation |
|---|---|---|
| Changeset recorded ran yet column is missing | `mark-next` used even though SQL was never applied | Write a repair changeset; verify actual state |
| Unexpected changeset got marked | Misunderstood ordering or context/label filters | Stop; reconcile root changelog and `status` |
| Next `update` fails with object missing | Prerequisite changeset was skipped | Inspect dependencies and create a forward-fix |
| Object already exists during `update` | History and DB state out of sync | Compare schema and `DATABASECHANGELOG` before retrying |
| Checksum mismatch | Deployed changeset content was edited | Preserve history, inspect diff, create a supplemental changeset |
| Staging and production differ | One environment used `mark-next`, the other real `update` | Compare schema/data, not only history |
| Rollback drops manually created object | Marked changeset has destructive rollback | Check rollback before marking and before running rollback |
| `changelogSync` skipped too many changes | Used full sync when only one step had been applied | Build a baseline matrix and choose a narrow scope |
| Command ran on wrong database | Wrong URL/profile/secret config | Verify connection and database identity before every command |
| Pipeline succeeded yet app fails | Checked only history, not schema/data | Add assertions and integration tests after migrations |

A helpful investigation order is: **exact database → exact changelog and filters → next changeset → `DATABASECHANGELOG` → actual schema/data → dependencies and application version**.

## 20. Lab Exercise: Marking a Manually Applied Changeset

Perform on an isolated lab database that can be dropped and recreated. Never use production for exercises.

### Scenario A — Equivalent Baseline

1. Create a lab database and create the `customer` table via SQL outside Liquibase with all columns, types, and constraints matching changeset `001`.
2. Create a changelog containing changeset `001` creating `customer` and changeset `002` creating an index on `email`.
3. Connect Liquibase to the lab database and run `status --verbose` to confirm the next changeset.
4. Compare actual table structure against changeset `001`'s definition.
5. Run `mark-next-changeset-ran` per your Liquibase version.
6. Query `DATABASECHANGELOG` and verify ID/author/path and `EXECTYPE`.
7. Run `update`; confirm changeset `002` executes and the index appears.
8. Compare the final outcome against a fresh database created via `update` from scratch.

### Scenario B — Skipping an Unapplied Change

1. Create another lab database without the `customer` table.
2. Point the `001`/`002` changelog at it and identify the next changeset.
3. Try marking changeset `001` as ran in this disposable environment.
4. Verify `DATABASECHANGELOG` records it while the `customer` table does not exist.
5. Run the next changeset and observe the dependency failure.
6. Document the divergence between history state and database state.
7. Rebuild the lab database and design a repair changeset instead of arbitrarily deleting history.

### Scenario C — Comparing changelogSync

On a separate lab database with multiple unapplied changesets, test `changelogSync` and compare history row counts against schema state. Explain why it is a broad-scope sync operation and unsuitable for skipping a single step when remaining steps have not been applied.

### Completion Criteria

Learners must be able to explain whether the mark command executes SQL, accurately identify the next changeset, prove schema/data equivalence before baselining, read `DATABASECHANGELOG`, and describe how to recover when history was marked by mistake.

## 21. Checklist Before Using mark-next-changeset-ran

| Question | Required evidence |
|---|---|
| Is there a valid reason not to run the changeset via Liquibase? | Baseline record or confirmation the change was applied manually |
| Exact database/schema and exact artifact? | Verified JDBC URL, schema, changelog version |
| Is the next changeset identified accurately? | `status`, include order, context/label/DBMS filters |
| Does current schema match the changeset's output? | Comparison of tables, columns, types, defaults, constraints |
| Is loaded/transformed data equivalent? | Assertions on keys, row counts, values, relationships |
| Are indexes/views/procedures defined accurately? | Catalog checks and DBMS-specific attributes |
| Can dependent changesets run? | Dependency graph and test on a copy |
| Reviewed rollback of the marked changeset? | Rollback SQL and impact on existing objects |
| Any checksum or identity risks? | Stable ID/author/path, immutable artifact |
| Verified/approved by reviewers? | Review evidence and audit trail |
| Post-mark database checks planned/run? | `DATABASECHANGELOG` plus schema/data assertions |
| Recovery plan if marked by mistake? | Clear forward-fix/restore and runbook |

**Final principle:** use `mark-next-changeset-ran` only when the next changeset has already been applied completely through another path and the actual database has been proven equivalent to the expected outcome. This command synchronizes history; it does not apply changes. If an unapplied DDL or DML is skipped, `DATABASECHANGELOG` may report "ran" while schema/data remain missing; failures will cascade to dependent changesets, the application, and other environments. Verify the exact changeset, reconcile real state, inspect rollback, and preserve evidence before marking.
