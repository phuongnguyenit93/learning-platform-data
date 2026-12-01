
# Planning the Handover from SQL Scripts or Another Migration Tool to Liquibase

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When a system has spent years using manual SQL scripts, custom pipeline migrations, or a tool like Flyway, switching to Liquibase is not merely renaming file extensions. The team must preserve current database state, avoid re-running old changes, retain historical evidence, and agree on which tool holds authority to modify the schema from the handover point forward.

This lesson in the **Legacy Database Adoption** chapter explains how to plan a handover from SQL scripts or another migration tool. It covers inventorying history and per-environment state, designing a baseline, using `changelog-sync` in a controlled way, organizing new changelogs, converting data migrations, testing, cutover, and recovery plans. These principles apply equally to Spring Boot applications and standalone CI/CD pipelines.

The lesson scope is defined by **`SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE`**. Under **`SERVICE_NAME_DESCRIBE`**, the module teaches managing schema and data changes via changelogs, changesets, preconditions, checksums, and deployment history; as well as practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The objective is a handover where **no old change gets re-run, no new change gets skipped, and every database can explain why its Liquibase history accurately reflects live state**.

## 1. Switching Migration Tools Is an Operational Process Change

A system may currently use one or more of the following:

- SQL files executed manually by DBAs against change tickets.
- Version-numbered SQL scripts stored in a repository.
- Flyway or another migration tool invoked from Maven, Gradle, CLI, or application startup.
- ORMs auto-updating schemas via settings such as Hibernate DDL.
- Some tables managed by a tool while the rest are altered manually.
- Separate ETL/data migration jobs modifying data without recording schema history.

Moving to Liquibase changes the **source of truth for migrations**, how history is recorded, review workflows, deployment account permissions, and release procedures. Simply adding the Liquibase dependency while leaving old scripts or ORM auto-DDL active allows multiple actors to modify the database concurrently.

Treat this as a handover project with a defined start milestone, database scope, owners, and acceptance criteria. Never phase it in by letting two tools execute the same migration stream without strict boundaries.

## 2. Defining Database Scope and Ownership

Before writing changelogs, inventory the databases and schemas managed by the system:

| Information | Questions to Answer |
|---|---|
| Product/DBMS | PostgreSQL, MySQL, MariaDB, Oracle, SQL Server, or another DBMS? |
| Version | Minimum supported version and exact version running in each environment? |
| Database/schema | Database name, default schema, schema holding history tables? |
| Owning application | Which services read/write which tables? |
| Operational owner | Does DBA, platform team, or app team approve DDL? |
| Current tooling | Manual SQL, Flyway, legacy Liquibase, ORM, or a hybrid? |
| Environments | Which local, test, staging, production, tenant, or region instances exist? |
| Criticality | Does data carry special recovery, retention, audit, or SLA requirements? |

Scope must also cover non-table objects: sequences, views, materialized views, procedures, functions, triggers, indexes, constraints, extensions, synonyms, grants, and permissions. A snapshot listing only tables and columns rarely captures everything the application needs.

If multiple services share one database, establish clear **schema ownership** and change boundaries. Never let two teams manage the same table through two independent changelogs without coordination rules.

## 3. Inventorying History from SQL Scripts or Legacy Tools

Collect all traceable evidence:

- Names and contents of released SQL scripts.
- Versions, execution dates, environments, and target databases.
- Executing person or pipeline, pull requests, and associated commits.
- Success/failure outcomes, logs, tickets, and approvals.
- Hotfixes executed outside the standard process.
- Scripts run multiple times or run in only one environment.
- Data migrations, backfills, and manual edits absent from the repository.
- Changes skipped or applied differently by DBAs.

Do not treat the file list in Git as proof that every file ran on every database. A script might have been merged without deploying; another script might have run in production without ever being committed to the repository.

Build a history mapping table:

| Legacy Migration | Actual State | Database/Environment | Evidence | Decision |
|---|---|---|---|---|
| V001 create customer | Applied | Dev/test/staging/prod | Tool history + schema | Include in baseline/history mapping |
| V002 add status | Partially applied | Production | Logs and column inspection | Investigate before syncing |
| V003 backfill status | Varies across environments | Dev/prod | Row counts, data | Verify data migration |
| V004 create index | Staging only | Staging | Schema snapshot | Plan reconciliation |

If a state is unclear, mark it **unknown** and investigate. Never use `changelog-sync` to turn an unknown state into "applied."

## 4. Distinguishing Legacy Tool History from Current Database State

Migration history is evidence of what a tool recorded. Current schema/data state is evidence of what actually resides in the database. The two can diverge.

Examples:

- Flyway recorded V12 as successful, yet a DBA later dropped the index.
- SQL script V15 ran on production without being logged in the history table.
- A column-addition migration failed midway under auto-committed DDL; the table holds partial changes.
- Staging was rebuilt from revised scripts, while production still runs an older version.
- A job was marked successful while a data backfill processed only part of the table.

Therefore, inventorying requires two axes:

1. **History:** what does the legacy tool say ran, when, and with what outcome?
2. **Reality:** what do the schemas, objects, and data in each database actually look like?

Never infer database state solely from a history table, and never infer deployment history solely from a schema snapshot. An existing table does not reveal which script created it or whether its structure matches an old design verbatim.

## 5. Choosing a Handover Strategy

Typically there are three strategies, depending on history trustworthiness and cross-environment divergence.

| Strategy | Description | Best Fit When | Cost / Risk |
|---|---|---|---|
| **Baseline current state** | Create a changelog describing existing foundational schema/data, then sync history so Liquibase skips re-running it | Legacy system has history or needs rapid adoption and live state is verified | Does not recreate the full historical change log inside Liquibase |
| **Convert each historical migration** | Convert old scripts into changesets and mark existing changes as processed | Script history is complete, ordered, and clear per environment | Heavy mapping effort; prone to identity errors or missing manual edits |
| **Rebuild database under a new changelog** | Design a changelog from the target state and migrate/reconcile old DBs | Small systems that can rebuild or tolerate a major standardization effort | High risk for production data and unknown discrepancies |

No single strategy fits every system. **Baselining** is usually practical when a database has operated for a long time and old history stays archived in a separate system. Converting every historical migration helps when granular traceability in one tool is required, but should only be attempted if historical data is trustworthy.

You can combine them: archive old history, baseline the current schema in Liquibase, and author new changesets for all changes from the handover point onward.

## 6. What Is a Baseline?

A **baseline** is the milestone defining the database state where Liquibase assumes responsibility. A good baseline describes the objects and conditions required at adoption time while confirming the database has already reached that state.

Example changelog structure:

~~~text
db/changelog/
  db.changelog-master.yaml
  baseline/
    0001-existing-schema.yaml
  changes/
    0002-add-customer-status.yaml
    0003-create-order-index.yaml
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/0001-existing-schema.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/0002-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/0003-create-order-index.yaml
      relativeToChangelogFile: true
~~~

The baseline may contain changesets describing existing tables, columns, indexes, constraints, and objects. However, if the current database has discrepancies, a baseline does not fix them automatically. The team must reconcile or pause to investigate before recording the baseline.

**A baseline is neither a backup nor a complete business history.** It is a contract defining Liquibase's starting state.

## 7. Generating a Baseline from the Current Schema

Liquibase can assist in generating a changelog from an existing database using commands such as `generate-changelog`, or comparing reference and target databases to produce a diff changelog depending on version and config.

These tools help collect structural definitions, yet auto-generated output must be reviewed:

- Were any object types needed by the application omitted?
- Were system-schema or extension objects included by mistake?
- Is creation order preserved across sequences, tables, constraints, views, and functions?
- Were schemas/catalogs and the default schema identified accurately?
- Does it contain DBMS-specific definitions?
- Does it reproduce grants, permissions, triggers, synonyms, partitions, or dependent objects?
- Does it produce stable identifiers and file paths?

A schema snapshot cannot reconstruct **why** a change was made, how a data migration transformed records, or what side effects old scripts caused. Those details must come from script history, logs, and design docs.

Conceptual command example:

~~~text
liquibase generate-changelog
~~~

Exact syntax, schema options, output path, reference URLs, and extension capabilities depend on the Liquibase version. Never run changelog generation directly against production without confirming the exact database and output target. For handovers, survey using a clone or read-only connection, then review generated files in a pull request.

## 8. Comparing the Baseline Against Each Environment

A single baseline is meaningful only if the adopted databases genuinely match the state it describes.

Capture snapshots/diffs for each environment and build a table:

| Object | Dev | Staging | Production | Action |
|---|---|---|---|---|
| `customer` | Matches | Matches | Matches | Include in baseline |
| `customer.status` | Present | Present | Absent | Reconcile production first |
| `idx_customer_email` | Present | Missing | Present | Author fix changeset for staging or handle separately |
| `v_customer_active` | New definition | Old definition | Missing | Verify app usage and standardize |
| `SELECT` grant | Present | Present | Missing | Review permissions and owners |

Never run baseline sync across all environments merely because one database passed. Each database may need its own reconciliation plan. If an object is missing, marking its creation changeset as run stops Liquibase from creating it; if an object exists with the wrong definition, checking names alone hides drift.

When multiple tenants/databases exist, build per-group or per-database status and approval matrices aligned with how deployments are organized.

## 9. `changelog-sync`: Marking as Processed Without Executing Changes

Liquibase's **`changelog-sync`** command marks unrecorded changesets in history as processed without executing their internal changes. It is commonly used in baseline/adoption workflows when the live schema **already has an equivalent result** to the changesets in the changelog.

CLI command form example:

~~~text
liquibase changelog-sync
~~~

Command name and connection flags depend on CLI/plugin version. A SQL preview command such as `changelog-sync-sql` may also exist depending on version. Always verify commands and syntax against your project's exact Liquibase version.

Key facts to understand:

- `changelog-sync` **does not create tables, columns, indexes, or data**.
- It records changesets as executed in `DATABASECHANGELOG` via history synchronization mechanics.
- Subsequent normal `update` runs will not re-execute changesets already recorded under those identities.
- If the live schema/data lacks a change described by the changelog, syncing causes Liquibase to skip the missing change.
- A synced data-migration changeset likewise never runs its backfill.

Therefore, run `changelog-sync` only with proof that the current database already reflects the **complete outcome** of the changesets being marked. Never use it simply to clear pending items from `status` or bypass migration errors.

## 10. What Should the Baseline Changelog Contain Before Syncing?

A baseline normally describes existing structures at adoption time. Depending on application scope, it may include:

- Owned schemas and tables.
- Columns, data types, defaults, and nullability.
- Primary keys, unique, foreign key, and check constraints.
- Indexes, partitions, sequences, and identities.
- Views, materialized views, functions, procedures, and triggers.
- Supporting objects such as synonyms, custom types, or extensions where supported by Liquibase/DBMS.
- Permissions and grants if within management scope.
- Core reference data if the team chooses to manage it via changelogs.

The baseline does not need to encompass every object in the entire database. You can bound it to application-owned schemas/objects, provided scope and exclusions are documented clearly. Avoid overly broad baselines dragging in system objects or objects owned by DBAs or other apps.

A baseline changeset must describe only **already-existing state**. New changes post-adoption belong in subsequent changesets, never mixed into a synced baseline.

## 11. Two Ways to Handle Legacy History: Archive vs. Convert to Changesets

When migrating from SQL scripts or Flyway, the team must decide whether the entire legacy history should appear inside `DATABASECHANGELOG`.

### Option A — Keep Legacy History Externally, Baseline Current State

- Retain repositories, old history tables, logs, and release records as evidence.
- Author a baseline changelog describing database state at handover.
- Sync the verified baseline.
- From the adoption milestone onward, Liquibase manages all new changes.

Pros: simple, minimizes history-conversion work, and reduces risk of re-running old scripts. Cons: `DATABASECHANGELOG` does not list individual pre-handover historical migrations; the baseline must link back to the old archive.

### Option B — Convert Old Migrations into Changesets

- Map each old script to a stable id, author, filename, and sequence.
- Verify the database already applied those changes.
- Use history-sync mechanics to mark applied changesets.
- Keep old scripts/changelogs immutable post-adoption.

Pros: history can be queried uniformly inside Liquibase structures. Cons: complex mapping, potential missing logs, altered data, or divergent states across environments. Converting does not automatically turn an old tool's checksum into an equivalent Liquibase checksum.

If legacy audit trails are required, **never delete or alter the previous tool's history table**. Retain archives and mapping docs even if Liquibase begins tracking only from the current baseline.

## 12. Migrating from Flyway: Do Not Assume Liquibase Understands `flyway_schema_history`

Flyway and Liquibase maintain distinct history models. Flyway typically uses a schema history table storing migration version, description, type, script, checksum, timestamp, and status per version/config. Liquibase uses `DATABASECHANGELOG` with its own changeset identities and checksums.

**Liquibase does not automatically import and convert Flyway history tables into `DATABASECHANGELOG`.** You must design a mapping or retain old history as an archive.

A Flyway handover plan might include:

1. Snapshot the Flyway history table in every database.
2. Gather all applied versioned/repeatable migrations, checksums, scripts, and related releases.
3. Verify live schema/data state, especially failed migrations or repair/baseline entries.
4. Choose between baselining current state or converting history into changesets.
5. Prepare Liquibase changelogs and verify id/author/filename.
6. Test `changelog-sync` on a clone to mark pre-existing changes.
7. Disable Flyway auto-migration at the exact cutover point.
8. Enable a single Liquibase owner and verify a new `update`.

Never allow Flyway and Liquibase to both run migrations against one schema after cutover. The two tools do not share a lock coordinator and may remain unaware of each other's changes. If a pipeline runs Flyway while a Spring Boot pod runs Liquibase, `DATABASECHANGELOGLOCK` cannot stop Flyway from altering the database concurrently.

## 13. Migrating from Manual SQL Scripts

When history consists of DBAs running scripts manually, a complete history table rarely exists. The process must rely on change-request logs, SQL files, backups, schema snapshots, and DBA sign-off.

Key steps:

- List scripts executed on each database.
- Cross-check script contents against live schema and data.
- Identify scripts run multiple times, partially executed, or edited before running.
- Document out-of-repo hotfixes.
- Identify changes that cannot be reconstructed from snapshots, especially data migrations.
- Lock a DDL freeze milestone and restrict who may alter the database during handover.

Without proof that an old script ran, never automatically include it in the baseline and mark it synced. You may need a new changeset to reconcile live state, or a dedicated DBA runbook prior to Liquibase takeover.

Some manual scripts contain client directives like `DELIMITER`, `GO`, `SET ECHO`, `PROMPT`, or shell commands. When converting to Liquibase changelogs, distinguish server-understood SQL from client directives; choose `sql`/`sqlFile`, `splitStatements`, `endDelimiter`, or a native executor appropriately.

## 14. Never Port Old Scripts Verbatim Without Review

An SQL file that ran cleanly in a manual client may be incompatible with JDBC or Liquibase's parser. Check:

- SQL dialect and target DBMS.
- Delimiters, batch separators, and client directives.
- DDL transactions and implicit commits.
- Privileges and default schemas.
- File paths, encodings, and line endings.
- Parameters substituted by shell scripts or CI.
- Non-idempotent statements.
- SQL dependent on environment state or data.
- Side effects from triggers, procedures, jobs, or extensions.

Example MySQL CLI script:

~~~sql
DELIMITER $$
CREATE PROCEDURE sp_rebuild_summary()
BEGIN
    UPDATE summary_table SET refreshed_at = CURRENT_TIMESTAMP;
END$$
DELIMITER ;
~~~

`DELIMITER` lines are MySQL client directives, not standard server SQL sent over JDBC. When porting to Liquibase JDBC, typically strip client directives and configure an appropriate `endDelimiter` on the changeset, then test on the exact MySQL version. With native executors, rules differ and must follow the executor tool.

Never bulk copy-paste scripts and merely rename extensions to `.sql` or `.yaml`.

## 15. Legacy Data Migrations Must Be Verified Separately

Schema snapshots do not fully describe transformed data. For example, an old script:

~~~sql
UPDATE customer
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

After execution, inspecting the current schema alone cannot tell you:

- How many rows were updated?
- How many NULL rows existed beforehand?
- Did the script run in every environment?
- Were rows manually edited afterward?
- Did an application keep writing NULLs after the migration?

When migrating data migrations:

1. Collect the script and old execution logs.
2. Define post-migration data invariants.
3. Cross-check row counts, keys, and live values per database.
4. Classify each as completed, unrun, partially run, or unknown.
5. Sync a changeset only if equivalent outcomes are verified.
6. If gaps remain, author a new changeset or batch job to reconcile.
7. Test rollback/forward fixes and data impact before cutover.

Never use `changelog-sync` to mark a data migration as executed merely because the SQL looks simple or the schemas already match.

## 16. Changeset Identities Must Stay Stable from the Handover Milestone

Liquibase generally identifies changesets by **id + author + filename**. Checksums validate content under Liquibase rules; they do not replace the identifier tuple.

Baseline example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: baseline-001-customer-table
      author: database-platform
      comment: >-
        Baseline at handover milestone from legacy SQL scripts system.
        Structure verified on database prior to syncing history.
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
                  type: varchar(320)
                  constraints:
                    nullable: false
~~~

This example describes only one table and should not be treated as a complete baseline. If the database already has the `customer` table, do not run `update` on this changeset as a table-creation migration; use the appropriate baseline/sync workflow after verification.

Once synced and deployed, keep `id`, `author`, logical filename, and content stable. If relocating files, evaluate `logicalFilePath` per your Liquibase version to preserve recorded `FILENAME` values. Never alter old identifiers merely to rename a team or reorganize folders.

## 17. `changelog-sync` Is Not Schema Repair

A common mistake is seeing a database has a few tables while `status` reports pending changesets, and immediately running `changelog-sync` to "sync up."

This is dangerous because a single changeset may bundle multiple changes: tables, indexes, constraints, views, or data. Seeing the table exist does not prove the rest was applied.

Before syncing, build a verification table:

| Changeset | Expected Outcome | Actual Evidence | Safe to Sync? |
|---|---|---|---|
| create customer | Table, columns, PK | Snapshot + metadata | Yes, if complete |
| add customer status | `status` column with right type/default | Snapshot | Only when verified fully |
| create index | Index with exact columns/order/uniqueness | Index metadata | Never judge by name alone |
| backfill status | Zero conditional NULLs remaining | Data query | Only when invariant holds |
| add foreign key | Constraint with right source/target | Constraint metadata | Yes, if structure matches |

If a changeset contains two changes and only one exists in the database, never sync the entire changeset as complete. Reconcile the missing state first, or design a corrective forward changeset with explicit history.

## 18. Managing Environment Differences Before Cutover

A project might have production on script V20, staging still at V19, and development using databases rebuilt from a feature branch. You cannot take one database as representative and sync the exact same set of changesets everywhere.

Build a matrix:

| Environment | Legacy Milestone | Current Schema/Data | Target Liquibase Milestone | Action Required |
|---|---|---|---|---|
| Development | Script V20 | Latest | Baseline + future changes | Rebuild/validate |
| Test | Script V20 | Missing index | Baseline + reconcile index | Fix beforehand or add supplemental changeset |
| Staging | Script V19 | Missing `status` column | V20 milestone | Apply missing changes in controlled manner |
| Production | Script V20 + hotfix | Has out-of-repo object | Baseline matching approved state | Verify hotfix and sync |

Do not bulk-sync history across environments while databases remain divergent. Decide deployment order, freeze windows, and how each discrepancy is resolved before enabling Liquibase in production.

If multiple temporary milestones must coexist, record at which revision each environment cut over. Never let a pipeline assume all databases are baselined just because one test environment succeeded.

## 19. Single-Writer: Only One Tool May Modify the Schema

During cutover, enforce a **single migration authority** per database/schema.

Before cutover:

- Legacy SQL scripts/Flyway/ORM remain the source of changes.
- Liquibase runs only on clones or in controlled trials.
- Never allow two systems to apply live migrations simultaneously.

At cutover:

1. Stop scheduled migration jobs of the legacy tool.
2. Confirm no jobs or applications auto-update the schema.
3. Freeze the final revision and database state.
4. Run baseline/sync according to the approved plan.
5. Inspect `DATABASECHANGELOG` and the live schema.
6. Enable Liquibase for subsequent changes.

After cutover:

- Liquibase is the source of truth for schema/data migrations within the agreed scope.
- Legacy tooling is disabled/read-only or retained purely for reference, never executing migrations.
- Emergency out-of-band changes require a runbook entry and must be reconciled back into changelogs through a reviewed process.
- ORMs should use `validate`/`none` modes appropriately to prevent parallel schema modifications.

**`DATABASECHANGELOGLOCK` coordinates only Liquibase processes sharing that lock table. It cannot stop Flyway or a DBA from running SQL concurrently.**

## 20. Accounts and Privileges After Handover

Accounts used by legacy tools often hold overly broad or shared privileges. When transitioning to Liquibase, design dedicated permissions:

- Metadata read privileges needed for schema/precondition checks.
- Privileges to create/update `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
- DDL/DML privileges scoped to approved changesets.
- Privileges to manage application-scoped schemas/objects.
- Avoid global DBA privileges unless migrations genuinely require them.
- Never store passwords in changelogs or repositories.
- Manage credentials via secret stores or CI environments.
- Separate the migration account from the application runtime account when appropriate.

Some DBMSs require special privileges to create extensions, procedures, schemas, or issue grants. Missing privileges can break migrations midway. Always test with the **exact deployment account** on an equivalent database, not solely as DBA.

## 21. Preconditions and Adoption State Control

Preconditions verify database prerequisites before a changeset executes. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-customer-status
      author: database-platform
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  constraints:
                    nullable: true
~~~

Here the changeset requires `customer` to exist; otherwise it halts instead of silently skipping. During handover, you may also need `sqlCheck` or structural checks before marking a baseline.

Policy guidelines:

- **`HALT`:** halt cutover when state is wrong.
- **`WARN`:** use only for non-mandatory checks where continuing is genuinely safe.
- **`CONTINUE`:** skip the changeset this run for later evaluation, only when designed intentionally.
- **`MARK_RAN`:** mark the changeset processed without executing changes; use only when the outcome already exists and is verified.

`MARK_RAN` is not a fix for missing objects. If a condition checks only `tableExists` while the table has wrong columns or missing constraints, syncing/marking ran hides drift.

## 22. Reference Data and Business Data During Handover

Not all data belongs in insert changesets.

| Data Type | Example | Strategy |
|---|---|---|
| Reference data | Status codes, customer types | Can be managed via changesets with stable keys |
| Configuration | Feature flags, per-environment thresholds | Separate into environment config or dedicated management source |
| Test fixtures | Fake users, fake orders | Apply strictly in test with explicit filters/guards |
| Transactional data | Customers, orders, transactions | Never put production data in changelogs; scope migrations separately |
| Derived data | Summary tables, caches | Consider rebuilds or regeneration jobs |

If legacy tooling already inserted lookup codes, do not copy raw insert scripts straight into the new changelog to run against existing databases. Map historical changes into baseline/history records and sync after verification. For new codes post-cutover, use `insert` changesets with stable keys, unique constraints, and evaluated rollbacks.

Never store PII, secrets, or production dumps in SQL/YAML files. When representative test data is required, anonymize it or generate synthetic fixtures.

## 23. Checking DBMS, Schemas, and Deployment Order

Changelogs may combine portable change types with DBMS-specific SQL. When migrating from legacy tools, identify which dialect past scripts relied on:

- Data types such as `JSONB`, `NVARCHAR`, `NUMBER`, identity/serial.
- Online/concurrent index creation syntax.
- Stored procedures, functions, triggers, and delimiters.
- Sequences, synonyms, partitions, and extensions.
- Default schemas, quoting, and case sensitivity.
- DDL transactions and implicit commits.
- Object creation privileges and ownership.

If the project supports multiple DBMSs, use portable change types where suitable and split changesets by `dbms` where SQL genuinely diverges. Never assume a script that ran on MySQL runs unchanged on MariaDB, PostgreSQL, or H2.

Include/master changelog ordering must honor dependencies: create tables before foreign keys, insert reference data before backfilling foreign keys, and enforce stricter constraints only once data complies.

## 24. Cutover from Legacy Tooling: Phased Plan

Sample plan:

~~~text
Phase 1 — Survey
  Inventory tools/scripts, DBMS, databases, environments, schemas, and data
             |
             v
Phase 2 — Reconcile
  Compare history against live state, classify drift and hotfixes
             |
             v
Phase 3 — Baseline
  Author baseline changelog, review objects and history mapping
             |
             v
Phase 4 — Rehearsal
  Clone DB, test sync, inspect DATABASECHANGELOG and schema/data
             |
             v
Phase 5 — Freeze and Cutover
  Stop old tool, enforce single-writer, controlled baseline/sync
             |
             v
Phase 6 — Verify
  Validate/status/updateSQL, verify objects, data, and application
             |
             v
Phase 7 — Operate
  Only Liquibase manages new changes; monitor and audit
~~~

Never combine surveying, baselining, and cutover into a single production run. Each phase needs an owner, completion evidence, stop criteria, and approvers.

On cutover day, prepare the target database list, freeze schedule, authorized runner, changelog revision, exact commands, and recovery plan. Never run two migration tools concurrently "just to be safe."

## 25. Verifying the Baseline and Cutover

Before running sync/update on the target database, follow a verification checklist:

1. Connected to the right database, DBMS, schema, and account.
2. Master changelog and all included files are packaged in the artifact.
3. Changelog validated with the exact project Liquibase version.
4. Schema snapshot matches the expected baseline.
5. Critical indexes, constraints, views, routines, and grants are verified.
6. Reference data and business invariants pass.
7. Already-executed historical migrations are not accidentally left pending.
8. SQL preview contains no old DDL/DML about to re-run.
9. `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` reside in the expected schema/names.
10. Backups/PITR and tested restore times are ready.
11. Legacy tooling is stopped with zero self-migrating jobs or apps active.
12. Post-sync, `status` reflects truly pending changes while schema/data remain intact.
13. Run a small new changeset in test to prove Liquibase took over cleanly.
14. Application boots and queries cleanly against the managed schema.

`validate` passing does not prove the database is baselined accurately. `changelog-sync` succeeding does not prove schema/data match. Check both **history and reality**.

## 26. Rolling Back a Handover Plan

Cutover can fail due to missing objects, checksum mismatches, insufficient privileges, or cross-environment schema divergence. Prepare beforehand:

- If not yet synced: halt and investigate; retain the old tool only after confirming Liquibase executed no new DDL.
- If synced with no schema changes yet: never treat deleting `DATABASECHANGELOG` as a default rollback; assess impact of recorded history and follow an approved procedure.
- If new changesets already executed: evaluate explicit rollbacks, newly generated data, and forward-fix feasibility.
- If the schema was partially altered: inspect DBMS transactions, auto-committed DDLs, and sessions before retrying.
- If reverting to legacy tooling: confirm it understands the current database state and will not re-run migrations already applied by Liquibase.
- If restoring from backup: determine the recovery point and any valid transactions after that point that could be lost.

**Never delete `DATABASECHANGELOG`/`LOCK` tables to revert to an old state.** Those tables track Liquibase history/coordination; dropping them restores neither schema nor data. Any database restore must pair with a tool-history synchronization plan.

## 27. Hands-On Exercise: Adopting a Database Managed by SQL Scripts

Practice on a disposable database or anonymized clone—never on production.

### Step 1 — Prepare an Existing Database

Simulate a database managed by legacy SQL scripts, containing `customer`, `customer_type`, indexes, and sample reference data. Retain the old scripts and execution evidence.

### Step 2 — Inventory and Capture State

Use DBMS tools or Liquibase to capture a schema snapshot. Record columns, data types, constraints, indexes, views, routines, and required app objects. Inspect reference data using read-only queries.

### Step 3 — Author the Baseline Changelog

Create a baseline changelog from the verified state. You may start with `generate-changelog` and review it. Remove out-of-scope objects, fill in missing pieces, and keep file/changeset identities stable.

### Step 4 — Test Sync on a Clone

Run `validate`, `status`, and preview `changelog-sync` if supported by your version. Confirm every changeset about to be marked already has an equivalent outcome. Run sync on the clone, then inspect `DATABASECHANGELOG` and the schema.

### Step 5 — Add a New Change

Author a new changeset adding an optional column or controlled index. Run `update-sql`, review, and run `update` on the clone. Confirm the new changeset is recorded while the baseline does not re-execute.

### Step 6 — Test a Database with Drift

Create a second clone missing an index or having a differing column type from the baseline. Run `status` and inspect before syncing. Do not sync blindly; create a reconciliation plan or corrective changeset. Compare results against the clean clone.

### Step 7 — Simulate Cutover

Disable the old SQL script job, run Liquibase migrations via the single authoritative workflow, verify the application, and archive the mapping from old script versions to the baseline. Then test updating a new changeset to prove Liquibase holds ownership from the handover milestone.

## 28. Hands-On Exercise: Migrating from Flyway to Liquibase

On a test database with Flyway history:

1. Snapshot the Flyway history table and archive migration files at the exact revision.
2. Verify executed versions, failed migrations, repair/baseline records, and schema state.
3. Choose between keeping Flyway history externally or converting verified migrations into changesets.
4. Create the Liquibase baseline and review `id`/`author`/`filename`.
5. Test `changelog-sync` on a clone; verify no old SQL re-executes.
6. Disable the Flyway migration runner in the cutover configuration.
7. Enable only one Liquibase runner; confirm `DATABASECHANGELOG` and schema state.
8. Create a new changeset proving post-cutover migrations are managed by Liquibase.
9. Test booting Spring Boot with appropriate Liquibase configuration; never let Flyway and Liquibase both auto-run.
10. Archive legacy history mapping docs, baseline tag/revision, owners, and runbooks.

There is no need to drop the Flyway history table after cutover. Retain it as historical audit evidence per retention policies; simply disable Flyway's execution mechanism once the team confirms no runner still uses it.

## 29. Common Pitfalls When Adopting Legacy Databases

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Liquibase tries to recreate existing tables | Historical changelog pending or mismatched identity | Stop `update`; check `FILENAME`/`id`/`author` and baseline strategy |
| `changelog-sync` succeeds yet app crashes | Changesets marked without equivalent object/data | Inspect snapshots and invariants; reconcile with new changes |
| Staging passes, production missing index | Environments diverged prior to cutover | Per-environment status matrix; fix drift before sync |
| Both Flyway and Liquibase execute | Dual runners not disabled / unclear boundary | Enforce single-writer; stop old tool before cutover |
| Checksum mismatch after moving files | Content edited or unstable identity | Compare revisions, preserve identities, add new changeset if needed |
| Old script runs via CLI yet fails via JDBC | Client directives, delimiters, or transactions differ | Adapt syntax, `splitStatements`/`endDelimiter`, and test executor |
| Production data differs from staging | Unaligned backfills or manual SQL | Check data invariants and logs; never sync on schema alone |
| `DATABASECHANGELOG` created in wrong schema | Incorrect `defaultSchema`/catalog or privileges | Verify history table configuration and account |
| Baseline misses procedures/triggers/grants | Snapshot failed to collect all objects | Supplement managed objects and test permissions |
| New migration applied twice | Legacy tool still active or Liquibase identity altered | Stop competing runners; preserve `id`/`author`/`filename` |
| Rollback fails to restore old data | Old script deleted/transformed data without snapshot | Use backup/PITR or forward fix; never fake rollbacks |
| Unclear which scripts already ran | Missing history or manual logs | Mark unknown; investigate per environment before baselining |

When troubleshooting, prioritize identifying the database, revision, legacy history, actual schema, and which actor applied changes. Never wipe history merely to turn a pipeline "green" again.

## 30. Handover Acceptance Checklist

- [ ] Database/schema scope and owners are defined.
- [ ] SQL scripts, legacy tools, jobs, ORM auto-DDL, and manual changes are inventoried.
- [ ] Per-environment/per-database history mapping exists.
- [ ] Tool history is distinguished from live schema/data state.
- [ ] Strategy chosen between baselining or converting individual migrations.
- [ ] Baseline covers all in-scope objects: tables, columns, constraints, indexes, views, routines, sequences, triggers, and grants.
- [ ] Data migrations, backfills, and reference data verified separately.
- [ ] Changelog identities are stable: `id`, `author`, `filename`/`logicalFilePath`.
- [ ] Output from `generate-changelog`/`diff-changelog` reviewed.
- [ ] `changelog-sync` used only when every marked outcome is already present and verified.
- [ ] No changeset with missing operations or data migrations is synced.
- [ ] Every environment has a state matrix and reconciliation plan.
- [ ] Single migration owner enforced post-cutover.
- [ ] Legacy Flyway/script runners/ORM auto-DDL stopped per plan.
- [ ] Liquibase version, driver, master changelog, history schema, and privileges pinned/verified.
- [ ] Rehearsed on a clone with representative history and data.
- [ ] Verified `validate`, `status`, SQL preview, `DATABASECHANGELOG`, and actual schema.
- [ ] Verified backups/PITR and recovery runbook are ready.
- [ ] Tested one new post-baseline change proving Liquibase takeover.
- [ ] Spring Boot app and pipeline use the same revision with no competing migrations.
- [ ] Archived legacy history, cutover decisions, approvers, and post-verification evidence.

**Remember:** Handing over to Liquibase requires synchronizing **tool history, schema/data state, and migration execution authority**. The baseline defines the starting point; `changelog-sync` records existing changes without executing them; new changesets manage every post-cutover change. Transfer authority only once each database is reconciled, old tooling stops writing, Liquibase has one clear deployment owner, and rollback/forward-fix procedures are rehearsed. That is the foundation for verified, cross-environment schema and data change management integrated safely with Spring Boot and CI/CD.
