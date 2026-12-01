# changelog-sync and Recording Changes Without Executing DDL

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verifiable migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Checksums and History** chapter focuses on the **changelog-sync** command: how Liquibase records a set of changesets as processed in database history **without executing their change contents**.

`changelog-sync` typically appears when a team takes over a database that already has a schema, when migrating from manual SQL or another migration tool to Liquibase, or when establishing a baseline for a pre-provisioned environment. It is a very useful history-management operation, yet carries major risk: if the actual database has not reached the state described by the changelog, Liquibase can still mark changesets as executed. Subsequent `update` runs may then skip missing DDL and leave history out of sync with actual database structure.

The goal of this lesson is to understand precisely what `changelog-sync` does, distinguish it from `update` and `MARK_RAN`, build an evidence-backed baseline, inspect `DATABASECHANGELOG`/checksums, scope which changesets get synchronized, and integrate safely into CI/CD.

## 1. What Is changelog-sync?

The **changelog-sync** command instructs Liquibase to record changesets not yet marked as executed in the database as having been processed. The critical point is that Liquibase **does not execute the changes inside those changesets** as **`update`** does.

Suppose a changelog has three changesets:

~~~text
001-create-customer
    changes: CREATE TABLE customer ...
002-add-customer-status
    changes: ALTER TABLE customer ADD status ...
003-create-customer-index
    changes: CREATE INDEX ...
~~~

If the database was created manually and the actual schema already contains all the tables, columns, and indexes described by those three changesets, running `changelog-sync` can record the three changesets in Liquibase history without re-running the CREATE/ALTER statements.

Conceptually:

~~~text
Before changelog-sync:
  Actual schema: customer + status + index already exist
  DATABASECHANGELOG: no corresponding history yet

Run changelog-sync:
  Does not run CREATE TABLE / ALTER TABLE / CREATE INDEX
  Records changesets in DATABASECHANGELOG

After changelog-sync:
  Actual schema: unchanged
  DATABASECHANGELOG: shows changesets marked as processed
~~~

**`changelog-sync` is not a schema verification command.** It does not prove that the database already has the exact columns, data types, constraints, indexes, defaults, privileges, or data the changesets intend to create. The operator must verify actual state before synchronizing history.

`changelog-sync` is also not a backup, snapshot, rollback, or a way to fix database drift. It is strictly a **state-recording operation in Liquibase metadata**.

## 2. Distinguishing update, changelog-sync, and MARK_RAN

These three mechanisms serve different purposes:

| Mechanism | What happens to the changeset | Executes changes? | History |
|---|---|---|---|
| **update** | Runs unrecorded changesets if selected and eligible | Yes | Recorded after successful execution |
| **changelog-sync** | Marks unrecorded changesets in command scope as processed | No | Records changesets in DATABASECHANGELOG |
| **onFail: MARK_RAN** | When a changeset's precondition fails per configuration, skips changes and marks changeset processed | Does not run that changeset's changes | Records `MARK_RAN` status per Liquibase mechanism |

Examples:

- **update**: database lacks the `customer` table; Liquibase executes `CREATE TABLE`.
- **changelog-sync**: the `customer` table already exists and has been verified accurate; Liquibase only records the table-creation changeset.
- **MARK_RAN**: a changeset is evaluated via a precondition; if the condition is not met and `onFail` is set to `MARK_RAN`, Liquibase skips the changeset and records it under that status.

Do not substitute these three mechanisms for each other merely to silence deployment errors. Choosing the wrong one destroys history trustworthiness.

### changelog-sync vs. mark-next-changeset-ran

Some Liquibase versions provide the **mark-next-changeset-ran** command to mark the next changeset in changelog order as executed. It is narrower in scope than `changelog-sync`, useful in controlled situations where only a single changeset needs recording. It does not mean the entire schema has been verified.

Check the exact command and options for your active Liquibase CLI version; do not use a single-changeset marking command as a substitute for a full database baseline plan.

## 3. When Should changelog-sync Be Used?

`changelog-sync` fits best when **the actual database is already in the state corresponding to the changelog, yet Liquibase history has not been initialized or does not fully reflect that state**.

Common situations:

1. **Adopting a legacy database:** schema was created long ago via manual SQL, the application runs stably, and the team wants future changes under Liquibase.
2. **Migrating migration tools:** previously used Flyway or a custom DBA workflow; need to establish a Liquibase baseline after reconciling current state.
3. **Initializing history for a pre-provisioned environment:** staging or production database created from a verified snapshot needs baseline migrations marked as applied.
4. **Synchronizing a controlled range of changesets:** the database already received changes via a process outside Liquibase with proof of equivalence to the changelog.
5. **Baselining multiple environments:** each environment has been standardized to the same schema state, yet Liquibase metadata lacks shared history.

`changelog-sync` is **inappropriate** in the following cases:

- Fresh database lacking the schema required by the changelog.
- Only some tables/columns exist while the rest have not been created.
- It is unclear how far manual changes were applied.
- Database has schema drift, or misdefined indexes or constraints.
- Wanting to skip a failing migration without understanding why.
- Wanting to fix a checksum mismatch or clean up `DATABASECHANGELOG`.
- Wanting to clone or roll back a database.

If a database is completely new, normally use **`update`** so Liquibase creates the schema. If a database already contains data and partial schema, plan a baseline around actual state; never run full `changelog-sync` by default.

## 4. Baseline Principle: Changelog Must Describe Already-Existing State

A reliable baseline must answer: **if all changesets prior to the baseline milestone ran on an empty database, would the resulting schema/data be equivalent to the database being adopted?**

You do not need to rebuild production directly to verify this. You can spin up a disposable database from the baseline changelog on the same DBMS/version, then compare it against the existing database via metadata, snapshot/diff, and data-inspection queries.

For example, the existing database has:

- `customer` table with `id BIGINT PRIMARY KEY`.
- `email VARCHAR(255) NOT NULL` column.
- `status VARCHAR(30) NULL` column.
- `idx_customer_email` index on `email`.
- Foreign key `fk_order_customer` from `purchase_order.customer_id` to `customer.id`.

The baseline changelog must accurately reflect those objects and attributes. If the changelog declares `status NOT NULL` while the real database still allows `NULL`, you must not sync this changeset as completed.

**Matching object names alone is not enough.** Reconcile:

- Schema and table/column names.
- Data types, lengths, precision/scale.
- Nullability and defaults.
- Primary keys, unique constraints, foreign keys, and `ON DELETE`/`ON UPDATE` actions.
- Indexes: columns, column ordering, uniqueness, expressions, predicates, methods, and valid state.
- Views, functions, triggers, sequences, privileges, and dependent objects.
- Existing data and business invariants assumed by migrations.

If only part of the changes has been applied, split the baseline into verifiable groups. Do not mark an unexecuted changeset just because preceding changesets already ran.

## 5. Baseline Changelog Example

Suppose the existing database already has the `customer` table and `email` index matching expectations. The changelog has two changesets:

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
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(255)
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: varchar(30)
      rollback:
        - dropTable:
            tableName: customer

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
      rollback:
        - dropIndex:
            tableName: customer
            indexName: idx_customer_email
~~~

On a fresh database, **`update`** executes both changesets to create the table and index.

On an existing database, once you have verified the table, columns, constraints, and index match the definition above, **`changelog-sync`** can record them without recreating the objects. If the database only has the table and lacks the index, syncing both changesets is wrong: Liquibase will mark the index as handled too, and subsequent updates will skip creating the missing index.

Therefore, if the existing database only matches changeset `001`, sync only the `001` scope in a supported manner and leave changeset `002` pending for **`update`** to execute. You can organize baselines/changelogs around clear milestones, use appropriate filters, or separate the baseline changelog from subsequent changes. Test the filtering approach and actual outcome on your active Liquibase version before applying to production.

## 6. How to Run changelog-sync

With Liquibase CLI, the basic command is typically:

~~~shell
liquibase changelog-sync
~~~

Proper changelog configuration, JDBC driver, URL, account, and metadata schema are required. An illustrative inspection sequence:

~~~shell
liquibase --version
liquibase validate
liquibase status --verbose
liquibase changelog-sync-sql
~~~

**`changelog-sync-sql`** (if supported in your version/edition) generates the expected SQL to record changesets in metadata; it helps review the scope and metadata statements that will execute. It is not the DDL SQL creating tables/indexes from changeset contents. Check command syntax and options in your specific CLI using `liquibase --help`.

Only after reviewing and verifying database equivalence should you execute:

~~~shell
liquibase changelog-sync
liquibase status --verbose
~~~

`changelog-sync` can apply **contexts**, **labels**, and other filters depending on version. Unselected changesets may remain unrecorded. That may be intentional or a configuration mistake; verify the exact changeset set belonging to the baseline scope.

**Never run `changelog-sync` on production first simply because it does not execute DDL.** It still alters database history and affects every subsequent `update`.

## 7. Scoping Which Changesets Get Synchronized

A large changelog may contain multiple phases:

~~~text
baseline/
  001-create-core-tables
  002-create-core-indexes

release-1/
  010-add-customer-status
  011-backfill-customer-status

release-2/
  020-add-customer-status-not-null
  021-create-report-view
~~~

Suppose the legacy database already has the core tables, but lacks `status`. The goal is to record the `baseline` group so later updates continue from `release-1`.

Never sync the entire changelog, because `010`, `011`, `020`, and `021` would also be recorded as ran despite never executing. Choose an explicit scoping strategy:

- Use pre-designed **contexts/labels** to isolate the baseline group.
- Separate the baseline changelog from subsequent change logs via deliberate `include` structure.
- Use a narrow-scope sync command supported by your active Liquibase version.
- When only a single changeset needs recording, consider marking the next changeset ran or an equivalent mechanism, after verifying exact ordering.

Filters must be applied consistently between preview commands and `changelog-sync`. Never assume a label/context means the same thing if the pipeline passes different values or the changelog has different filter logic.

### Be Careful with includeAll

If the master changelog uses **includeAll**, the scanned directory may contain more files than expected. Adding a baseline file or temporary file can alter the loaded changeset set. Before syncing, determine the complete include order and actual contents of the root changelog. Never leave test files inside a production `includeAll` directory.

## 8. What Does changelog-sync Write to DATABASECHANGELOG?

Liquibase uses **DATABASECHANGELOG** as changeset history. When `changelog-sync` records changesets, the metadata table receives rows matching changeset identifiers and deployment info. Depending on version and command mode, metadata columns are populated per Liquibase rules; inspect actual state rather than guessing from command names.

On PostgreSQL with metadata in the `public` schema, you can inspect:

~~~sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    md5sum,
    tag,
    deployment_id
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Useful fields:

- **ID/AUTHOR/FILENAME**: identifies the recorded changeset. File paths may be influenced by `logicalFilePath`.
- **DATEEXECUTED/ORDEREXECUTED**: timestamp and recording order.
- **EXECTYPE**: execution type recorded by Liquibase. Do not assume `changelog-sync` always writes a value identical to `MARK_RAN` across all versions.
- **MD5SUM**: checksum of the changeset definition per Liquibase rules.
- **TAG**: historical label if present.
- **DEPLOYMENT_ID**: can group operations within a single deployment run, depending on version.

If metadata table name or schema is customized, query the exact configured location. Never manually edit rows in `DATABASECHANGELOG` to simulate `changelog-sync` output.

**DATABASECHANGELOGLOCK** coordinates concurrent Liquibase processes updating metadata/database. Running `changelog-sync` is still a history modification that must not run concurrently with other Liquibase operations on the same database. Never manually release the lock without confirming the lock-holding process has stopped.

## 9. What Does a Checksum Mean After changelog-sync?

Liquibase computes checksums from changeset content according to version and change-type rules. Stored checksums in history detect unexpected edits to a recorded changeset.

When `changelog-sync` records a changeset, checksum metadata may be stored for the synchronized definition. This **does not mean Liquibase executed and verified the DDL content**. It merely links history to the changeset definition Liquibase is currently reading.

Example:

- Changelog defines `customer.status` as `VARCHAR(30) NULL`.
- Existing database has `customer.status` as `VARCHAR(30) NOT NULL`.
- `changelog-sync` records the changeset.
- On the next `update`, Liquibase skips the changeset because history says it is handled and the current checksum matches.
- Yet the real state remains `NOT NULL`, differing from the changelog's nullable definition.

Checksums are not a schema diff tool. A valid checksum does not prove the schema is right; matching schemas also do not prove data matches.

If a synchronized changeset is later edited, Liquibase may report a checksum mismatch. The standard fix is keeping the recorded changeset intact and creating a new changeset describing the subsequent change. Never use **`clear-checksums`** or **`validCheckSum`** to cover up a flawed baseline.

## 10. Baseline Workflow for an Existing Database

A practical workflow can follow eight steps:

1. **Freeze change scope:** identify database, schema, application version, release/commit, and state-capture point. Coordinate writers/DBAs so schema does not shift during inventory.
2. **Inventory schema:** extract metadata for tables, columns, types, nullability, defaults, PKs, FKs, unique constraints, indexes, views, sequences, functions, triggers, privileges, and engine-specific objects.
3. **Check data:** run queries confirming no data violates assumptions of the changelog; record row counts and validation rules.
4. **Author the baseline changelog:** accurately describe existing state. Do not include changes missing from the database in the set to be synced.
5. **Build a disposable database:** run the baseline changelog via `update` on an empty database on the same DBMS/version; compare the resulting schema against the legacy database.
6. **Review sync scope:** run `validate`/`status`/`changelog-sync-sql` and verify filters; confirm the exact changesets that will be recorded.
7. **Execute `changelog-sync` under control:** run against the target database with a single Liquibase process, monitoring logs and `DATABASECHANGELOG`.
8. **Postflight and handoff:** re-compare schema/data, inspect history, run application smoke tests, and confirm subsequent changesets remain pending as expected.

If a database holds multiple schemas or shared services, split baselines by ownership. One changelog should not mark another service's objects as managed if that team lacks authority and responsibility to maintain them.

### Baseline Flow Diagram

~~~text
Existing database
   |
   v
Inventory schema + data
   |
   v
Compare against baseline changelog
   |
   +---- Not equivalent ----> Fix baseline or create transition migration
   |
   v
Build clean DB from changelog to compare
   |
   v
Review changeset set and metadata SQL
   |
   v
changelog-sync (history only)
   |
   v
Postflight: schema + data + DATABASECHANGELOG
   |
   v
Allow Liquibase updates from subsequent changesets
~~~

## 11. When the Database Is Only Partially Equivalent

Not every legacy database sits at the same milestone. For example:

| Object | Existing database | Baseline changelog | Decision |
|---|---|---|---|
| `customer` table | Exact columns and PK | Matches | Can record after verification |
| `customer.status` | Does not exist yet | Changelog describes it as present | Do not sync column-creation changeset |
| `idx_customer_email` | Exists but not UNIQUE | Changelog requires UNIQUE | Do not sync unique-index changeset |
| `fk_order_customer` | Exists with different ON DELETE | Changelog requires CASCADE | Do not sync FK changeset |
| `customer.created_at` default | Different expression | Changelog has a different default | Needs adjustment migration or baseline fix first |

In this scenario, separate history into what already exists and what is missing, or write a transition migration bringing the database to a unified baseline state before syncing the corresponding changesets.

**Never use `tableExists`/`columnExists` preconditions to infer an entire changeset was applied.** Checking existence does not verify definitions, constraints, indexes, data, or behavior. To mark a changeset as applied, you must have evidence of state equivalence matching what the changeset intends to create.

## 12. Contexts, Labels, and Environment Differences

Liquibase can select changesets using **contexts** or **labels**. When running `changelog-sync`, the evaluated changeset set can also be restricted by passed filters. Therefore, baselines must explicitly state which filters apply and what they mean.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-shared-tables
      author: database-team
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

  - changeSet:
      id: 002-load-demo-data
      author: database-team
      context: dev
      changes:
        - loadData:
            tableName: customer_demo
            file: data/customer-demo.csv
            separator: ","
~~~

If production does not select the `dev` context, the demo changeset may fall outside production's update/sync scope. Never use `status` or `changelog-sync` results from `dev` to conclude production shares the same history.

Rules to follow:

- Document each environment's context/label filters in the pipeline.
- Do not attach a single-environment context to critical baseline changesets.
- Inspect pending changesets after sync to ensure only genuinely unapplied changes remain.
- Do not sync data/demo or test-fixture changesets into production just because they sit in the same master changelog.
- Promote the same changelog commit across environments; never maintain environment-specific baseline edits.

## 13. changelog-sync Does Not Modify Schema: So What Happens on Rollback?

Because `changelog-sync` only writes history without running change bodies, distinguish **rolling back changesets that actually executed** from **rolling back changesets merely marked via sync**.

If a table-creating changeset is recorded via `changelog-sync` on a database that already held that table, and later someone rolls back past that changeset, Liquibase can execute the changeset's rollback definition (e.g., `DROP TABLE`) and destroy a table holding live production data. This is especially hazardous: Liquibase never created the table, yet rollback can still run the reversal statement of a marked changeset.

Therefore, **baselining via `changelog-sync` makes rolling back past the baseline a very high-risk operation**. Clearly define baseline boundaries, tags, rollback policies, and retained data.

A safer strategy:

- Define the baseline as Liquibase's **management starting point**.
- Place tags/release milestones after the baseline in a verified manner.
- Roll back only new changesets introduced after the baseline, using reviewed rollbacks.
- Never roll back across baseline changesets that created core objects unless a backup/restore plan and impact verification are in place.
- If a baseline state needs correction, use forward-fix changesets rather than dropping foundational objects just because history allows rolling them back.

Tags only mark boundaries; they do not automatically block rolling back past a baseline. Pipelines or runbooks must enforce operation scope.

## 14. Comparison with Other Mechanisms

| Mechanism | Purpose | Modifies schema/data? | Records history? |
|---|---|---|---|
| **update** | Executes unrun changesets | Yes, per changes | Yes |
| **changelog-sync** | Baselines, records unrun changesets | Does not run changes | Yes |
| **changelog-sync-sql** | Previews expected metadata SQL for sync | Does not execute | No, preview only |
| **mark-next-changeset-ran** | Marks the next single changeset as ran | Does not run that changeset | Yes |
| **onFail: MARK_RAN** | Handles precondition failure on a changeset | Does not run that changeset's changes | Yes |
| **clear-checksums** | Clears stored checksums for recomputation when needed | No | Alters checksum metadata |
| **changelog-sync after flawed baseline** | Masks gaps between changelog and schema | Does not fix missing/wrong schema | Yes, but corrupts history accuracy |

This table demonstrates that **`changelog-sync` is not a schema-repair tool**. It is appropriate only when database state already matches the changes history is about to record.

## 15. Verification After changelog-sync

After syncing, do not stop at seeing the CLI return a success exit code. Verify three layers:

### A. History

- Changesets within baseline scope appear in `DATABASECHANGELOG`.
- `id`, `author`, and `filename`/logical path are accurate.
- Checksums and execution types are recorded per version behavior.
- Changesets outside baseline scope remain pending as expected.
- No unexpected changesets were recorded due to misconfigured filters/`includeAll`.

### B. Schema and Data

- Tables/columns/constraints/indexes/views/sequences have definitions equivalent to the changelog.
- Data satisfies business rules and constraints.
- Privileges, defaults, triggers, and functions are active and accurate.
- Live objects were left untouched by the sync operation.

Use DBMS catalog queries, SQL assertions, and appropriate diff/snapshot tools. Review diff output carefully, especially where DBMSs normalize metadata differently.

### C. Application

- Spring Boot/Hibernate starts up and schema mapping validates cleanly.
- Runtime roles hold required privileges.
- Critical read/write flows work against live data.
- History records and logs trace cleanly back to the baseline release.
- Running `update` for the next new changeset produces the desired state without touching baseline objects again.

A database with complete history yet missing an index is still a failed baseline. A database with matching schema where the runtime account lacks sequence privileges also fails.

## 16. Testing Workflow on an Isolated Database

Suppose you need to adopt a `customer` database that already has tables and indexes.

**Step 1 — Create a test database from the baseline changelog.** Run `update` on a disposable database to produce the reference state described by the changelog. Save schema metadata as the comparison benchmark.

**Step 2 — Create an equivalent legacy test database.** Use controlled DDL to build a structure matching the legacy database, or use a sanitized snapshot with sensitive data masked. Ensure there is no existing Liquibase history if testing baselining.

**Step 3 — Compare both databases.** Compare schemas, constraints, indexes, defaults, sequences, views, and privileges; run data-validation queries. Resolve differences before syncing.

**Step 4 — Preview sync scope.**

~~~shell
liquibase validate
liquibase status --verbose
liquibase changelog-sync-sql
~~~

Review the expected metadata SQL, identify which changesets will be recorded, and ensure no new release migrations slip into the baseline.

**Step 5 — Run `changelog-sync` on the legacy test database.**

~~~shell
liquibase changelog-sync
liquibase status --verbose
~~~

Inspect `DATABASECHANGELOG`. No table/index creation DDL from synced changesets should execute.

**Step 6 — Run a subsequent update.** Add a new changeset to the changelog, such as adding a `status` column; run `update` and verify only the new changeset executes. Recorded baseline changesets must not re-run.

**Step 7 — Test rollback in the test environment.** Target rollback to a milestone after the baseline and verify it does not accidentally roll back across synced changesets. Check schema/data before and after. Never test on production data.

**Step 8 — Write a runbook.** Document baseline scope, release commit, tags, filters, verification queries, sync command, and stop conditions. Only after testing the full cycle should you apply it to shared environments.

## 17. Common Errors and Remediation

| Symptom | Cause | Remediation |
|---|---|---|
| `update` after sync fails to create a column | Column-creation changeset was synced despite column missing | Reconcile schema; add a forward-fix migration and fix baseline strategy |
| Index has right name but wrong definition | Sync relied on assumptions/name existence only | Compare columns, uniqueness, predicates, methods, and index validity |
| New changeset gets skipped | Contexts/labels or sync recorded broader scope than intended | Inspect filters and `DATABASECHANGELOG` |
| Checksum mismatch after baseline | Changelog was edited or path/definition changed | Compare commits and history; create a new changeset when needed |
| Rollback drops legacy tables | Table-creation changeset was synced and rolled back across baseline | Stop; assess impact, restore backup, or forward-fix |
| One environment has different history | Sync ran with different filters or changelog | Standardize commits, filters, and inventory each environment |
| `DATABASECHANGELOG` looks unexpected | Different metadata schema, wrong target database, or different version | Verify target, metadata table/schema, and logs |
| Pipeline green but application errors | Sync did not execute DDL; roles or mappings went unchecked | Add postflight schema/data/runtime tests |

Never fix these issues by dropping all of `DATABASECHANGELOG`, editing `MD5SUM` directly, or running `changelog-sync` again without determining actual state. Those actions destroy traceability and mark unexecuted changesets as complete.

## 18. Integrating changelog-sync into CI/CD

`changelog-sync` is risky because it records history without changing schema. Therefore, do not place it in a standard deployment pipeline as a default step. Use a **dedicated baseline job** with proper permissions and approvals:

~~~text
Inventory existing database
        |
        v
Compare schema/data with baseline changelog
        |
        v
Validate + preview changelog-sync-sql
        |
        v
Review set of changesets to be marked
        |
        v
Baseline approval
        |
        v
Run changelog-sync
        |
        v
Verify DATABASECHANGELOG
        |
        v
Verify schema + data + application
        |
        v
Record baseline release/tag
        |
        v
Allow subsequent updates
~~~

Recommended guardrails:

- Run only against approved databases and schemas.
- Pin changelog commit and Liquibase version.
- Use reviewed context/label filters.
- Ensure no other Liquibase pipeline runs concurrently.
- Archive SQL preview, output, logs, approver, and post-verification results.
- If any schema/data check fails, halt and fix the baseline or migration.
- Separate the baseline job from routine update jobs to prevent accidentally syncing a fresh database.

With Spring Boot, if CI/CD owns baselining/syncing, the runtime application must not automatically run changelogs against the same database while the job executes. Once the baseline completes and history is verified, hand migration ownership over to the chosen operational model and configure `spring.liquibase.enabled` accordingly.

## 19. Case-Study Exercises

A company has a production database running for three years. The `customer`, `order`, and `payment` tables exist; DBAs previously added indexes via direct SQL. The team wants to bring it under Liquibase management.

**Case A:** the database has `customer` and `order` with the right structure, but lacks a new index described in the changelog. Do not sync the index-creation changeset; the baseline covers only existing state. Afterward, `update` runs the index-creation changeset.

**Case B:** the database has an index with the same name but different columns. Do not sync the index-creation changeset; decide whether to replace the index via a separate migration or adjust the baseline based on an approved design.

**Case C:** the current changelog contains both year-one migrations and undeployed changes for a new release. Do not run full `changelog-sync`; split the baseline/changeset groups and specify exact filters.

**Case D:** after `changelog-sync`, the application still fails because the runtime role lacks privileges. This is not a schema-history error; add privilege checks and grant least-privilege permissions through proper process.

Self-check question: **If `changelog-sync` finishes with success, can you conclude the database matches the schema described by the changelog?** No. This command records history; that conclusion can only be reached after independently verifying schema, data, privileges, and application behavior.

## 20. Checklist Before Using changelog-sync

- [ ] Confirmed exact database, schema, DBMS/version, role, and root changelog.
- [ ] Pinned changelog commit and Liquibase version.
- [ ] Inventoried existing schema/data, including indexes, constraints, sequences, and dependent objects.
- [ ] Proved the baseline changelog is equivalent to the state of the database being synced.
- [ ] Identified which changesets belong to the baseline and which remain for `update`.
- [ ] Verified contexts, labels, `include`/`includeAll`, and changeset ordering.
- [ ] Ran `validate`, `status`, and `changelog-sync-sql` if supported; reviewed metadata SQL.
- [ ] Assessed whether rolling back past the baseline could drop live objects/data.
- [ ] Obtained approval and coordinated so no other Liquibase process runs concurrently.
- [ ] Executed `changelog-sync` strictly within the approved scope.
- [ ] Re-read `DATABASECHANGELOG` and verified actual checksums/`EXECTYPE`.
- [ ] Reconciled schema, data, privileges, and application behavior after sync.
- [ ] Confirmed subsequent changesets remain pending and `update` executes them properly.
- [ ] Saved logs, SQL preview, commit, release ID, and baseline evidence.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, treat **`changelog-sync`** as a history-initialization tool for an already-verified database, not a tool for creating or repairing schema. Mark only changesets whose desired outcome already exists equivalently in the database; leave missing changes pending for `update` to execute. Combining schema/data inventory, immutable changelogs, checksums, `DATABASECHANGELOG`, previews, postcondition checks, and approval-gated CI/CD jobs lets you adopt existing databases while preserving trustworthy migration history.
