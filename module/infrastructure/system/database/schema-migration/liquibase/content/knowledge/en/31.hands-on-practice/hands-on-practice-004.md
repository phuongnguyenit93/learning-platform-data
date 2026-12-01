# Adopting an Existing Database and Establishing a Baseline

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When a system has been operating for years before adopting Liquibase, the database may already contain hundreds of tables, views, sequences, indexes, triggers, and business data. Introducing Liquibase does not start by running a changelog that recreates the entire schema against a database that already holds data. First, you must understand the actual state, describe that state with a reproducible baseline, and initialize history so Liquibase can manage subsequent changes.

This lesson in the **Hands-on Practice** chapter guides you through **adopting an existing database and establishing a baseline**. The workflow covers defining ownership boundaries, inventorying the database, backing up and freezing DDL, generating a changelog from the current state, reviewing differences, syncing history with `changelog-sync`, verifying DATABASECHANGELOG, and transitioning to new changesets. It also distinguishes schema baselines from data baselines, and covers preparing new environments, rehearsals, cutover, and handling drift or failures during adoption.

The scope of this lesson is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. What Is a Baseline and Why Is It Needed?

A **baseline** is a milestone describing the state of an existing database at the moment a system begins being managed by Liquibase. The baseline specifies which objects already exist, how they are defined, and the point from which future changes are tracked via changesets.

For example, a production database already has:

- Tables customer, orders, order_item, and invoice.
- Primary keys, foreign keys, unique/check constraints.
- Query indexes.
- Sequences, views, functions, and triggers.
- A set of reference data such as order statuses and currencies.
- Years of accumulated business data.

If you create a changelog of `createTable` changesets and run `update` directly on production, Liquibase will attempt to recreate the existing tables. The usual result is an "object already exists" error or a half-applied chain of changes.

The baseline workflow solves this by **describing the current state in a changelog and recording the baseline changesets as already processed** on the existing database. From that milestone onward, new changesets are applied as incremental changes.

A baseline is not a backup, not a data copy, and does not itself prove the current database is healthy. It is a history-management milestone that must be reconciled against the actual schema and data.

## 2. Objectives and Completion Criteria

A successful adoption must achieve verifiable outcomes:

1. Accurately identify the database, schema, DBMS/version, and owner.
2. Have a verified backup or restore point.
3. Have an inventory of objects within Liquibase's management scope.
4. Have a reviewed baseline changelog stored in version control.
5. Ensure the changelog accurately reflects the current state of the database.
6. Establish DATABASECHANGELOG in the right database/schema.
7. Record baseline changesets without re-executing DDL on the existing database.
8. Ensure no future changesets are accidentally marked as already run.
9. Have a way to provision a new database from the same baseline changelog.
10. Have clear processes for reference data, business data, and out-of-band changes.
11. Have a release record, accountable owner, and drift-handling plan.
12. Ensure subsequent updates contain only newly reviewed changes.

Do not treat "running `changelog-sync` without errors" as the sole completion criterion. You must prove the changelog matches the database, history resides on the right target, and a fresh environment can reproduce an equivalent state.

## 3. Distinguishing Three Categories of Content to Adopt

When adopting a legacy database, divide its contents into three categories:

| Category | Examples | Management Approach |
|---|---|---|
| Schema/objects | Tables, columns, PKs, FKs, indexes, views, sequences, routines | Baseline changelog and schema changesets |
| Reference/configuration data | Currencies, status codes, countries, business categories | Seed changesets or verified data-loading pipelines |
| Business/transaction data | Customers, orders, invoices, payments | Backup/restore, replication, or dedicated data migration workflows |

A `generate-changelog` command typically focuses on schema/objects supported by Liquibase. It does not automatically produce a complete copy of business data. Therefore, never assume a baseline changelog alone can rebuild an entire database from scratch with production data.

When provisioning new environments, clearly specify which data is mandatory reference data, which is seeded, which is loaded from fixtures or backups, and which exists only in production.

## 4. Defining Ownership Scope Before Touching the Database

A legacy database may be shared across teams. Some tables belong to the application, some were created by DBAs or integration tools, and some belong to reporting systems.

Before baselining, compile a list of:

- In-scope database/catalog and schemas.
- Objects owned by each service/domain.
- Shared objects and change approvers.
- Objects created by extensions, replication, CDC, or the platform.
- Objects managed by vendors/packages.
- Temporary or obsolete objects.
- Objects excluded from Liquibase management in the initial phase.

Do not mechanically put every object on the server into the baseline. If a database holds multiple independent schemas, separate master changelogs or distinct include scopes per owner may be needed.

Agree on who has authority to modify DDL after adoption. If DBAs can still modify schemas manually, establish a workflow to capture and convert those changes into reviewed changesets.

## 5. Gathering Connection Details and Identifying the Target

First, confirm the target using a controlled connection profile:

- Environment and target ID.
- Host/endpoint, port, and database/catalog.
- DBMS and version.
- Current user/session.
- Default schema and schema holding application objects.
- Target schema/catalog intended for DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- Encoding, collation, timezone, and related settings.
- Liquibase version, JDBC driver, and artifact to be used.

Reference query for PostgreSQL:

~~~sql
SELECT current_database(), current_schema(), current_user;
~~~

MySQL:

~~~sql
SELECT DATABASE(), CURRENT_USER(), VERSION();
~~~

SQL Server:

~~~sql
SELECT DB_NAME() AS database_name, SCHEMA_NAME() AS default_schema;
~~~

Syntax and visibility permissions vary by DBMS. Record the target ID and non-sensitive details in the run log; never place passwords or full secret URIs into changelogs or logs.

If a job points to the wrong database or default schema, baselining may write history elsewhere and cause the real database to show all baseline changesets as pending on the next update.

## 6. Inventorying the Current Schema

The inventory should describe both structure and dependencies:

| Object Group | Information to Collect |
|---|---|
| Tables | Schema, name, columns, types, nullability, defaults, partitions |
| Constraints | PK, FK, unique, check, enabled/validated status |
| Indexes | Columns, order, uniqueness, predicates, method, status |
| Sequences/identity | Start, increment, cache, ownership |
| Views/materialized views | Definition, dependencies, refresh strategy |
| Procedures/functions | Source, language, security mode, dependencies |
| Triggers | Event, timing, body, execution order |
| Synonyms/extensions/types | DBMS scope and owner |
| Grants/roles | Runtime, migration, and DBA privileges |
| Database settings | Encoding, collation, timezone, extensions, compatibility |

Not every object is supported or fully represented by `generate-changelog`. Use DBMS catalog queries or DDL exports and manually review critical objects.

The inventory should also note which objects are managed in the baseline, which will be added in a later phase, and why others are excluded.

## 7. Freezing DDL and Creating a Restore Point

While capturing the current state and building the baseline, prevent out-of-band schema modifications.

This can be accomplished via one of the following:

- Scheduling a maintenance window and pausing DDL.
- Enforcing a change freeze across relevant teams.
- Taking a consistent schema snapshot and recording the timestamp.
- Logging any emergency changes if a full freeze is not possible.

Before taking action:

1. Verify the backup or snapshot is restorable.
2. Check backup timestamp and retention.
3. Confirm the restore procedure has been tested or rehearsed.
4. Capture replication/CDC state if present.
5. Record the migration window and on-call owner.
6. Agree on how to handle drift if detected during baselining.

A backup only has operational value when you know how to restore it. Never test `generate-changelog`, `changelog-sync`, or DDL directly on production without an appropriate recovery plan.

## 8. Choosing How to Create the Baseline Changelog

There are two common approaches:

**Approach A — Generate from the Existing Database**

Use Liquibase `generate-changelog` to create a changelog from the schema that Liquibase can read and serialize. This is a fast starting point when the database has many objects.

~~~text
liquibase generate-changelog
~~~

Provide the connection profile, schema/catalog, and output path matching your CLI/version. The output must be reviewed; never assume the generated file is complete or correctly ordered for every DBMS.

**Approach B — Author the Baseline Intentionally**

The team writes changelogs for managed objects directly. This gives full control over naming, ordering, changeset splitting, comments, and reproducibility, though it requires more effort and careful reconciliation against the live database.

Both approaches can be combined: generate for initial inventory/DDL, then refine into a cleanly structured baseline and supplement objects not automatically generated.

## 9. Limitations of generate-changelog

`generate-changelog` is an assistive tool, not a perfect mirror of the database.

Review for these gaps:

- Objects or DBMS attributes not fully supported by Liquibase.
- Complex triggers, procedures, functions, packages, and views.
- Partitioning, extensions, generated columns, and custom types.
- Collations, tablespaces, storage parameters, and grants.
- Objects belonging to other schemas or outside scope.
- Dependency ordering among sequences, tables, views, and routines.
- DBMS-specific SQL dialects.
- Differences between the source DBMS version and freshly provisioned target versions.

A generated changelog may run on the source database yet fail to recreate a new database on a different DBMS/version. Test provisioning an empty database on the same DBMS/version and compare results.

Do not repeatedly run `generate-changelog` against production to overwrite a reviewed baseline. When the schema changes post-baseline, create new changesets or use `diff-changelog` to investigate differences.

## 10. Structuring the Baseline Changelog Clearly

A project might organize its files as:

~~~text
db/changelog/
  db.changelog-master.yaml
  baseline/
    000-baseline-schema.yaml
    tables/
    views/
    routines/
  reference-data/
    100-seed-status.yaml
    110-seed-currency.yaml
  changes/
    200-add-customer-contact.yaml
    210-add-order-index.yaml
~~~

Initially, the master changelog includes only the baseline root:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/000-baseline-schema.yaml
      relativeToChangelogFile: true
~~~

The baseline root can include child files in dependency order. Only after syncing the baseline on the existing database should future changesets be added to master.

Do not add new changesets to master before running `changelog-sync` on an existing database if you plan to use that command to mark the baseline. Sync processes the selected changesets in the active changelog; if master already contains future changes, those could also be marked as executed.

## 11. Stabilizing Changeset Identity from the Baseline Onward

Liquibase normally identifies changesets by the tuple **id + author + logical filename**. The baseline must establish stable conventions for all three components.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: baseline-001-create-customer
      author: database-platform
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

This is an illustrative example, not a schema applicable verbatim to every system. The real baseline must accurately reflect existing definitions, including data types, defaults, constraints, and schemas.

Do not change `id`/`author` or move files after the baseline has been recorded in DATABASECHANGELOG without a plan to preserve the logical filename. Altering identity can cause Liquibase to treat baseline changesets as new and attempt to re-execute their DDL.

## 12. Baselining an Existing Database: changelog-sync

Once the baseline changelog is reviewed and confirmed to match current state, use **changelog-sync** to mark the selected changesets as already processed without executing their contents.

Preview expected SQL:

~~~text
liquibase changelog-sync-sql
~~~

Only after reviewing the right target and changeset list, run:

~~~text
liquibase changelog-sync
~~~

Command names, options, and filter flags can differ across Liquibase/CLI/plugin versions. Check documentation for your project's version before running.

Key point: **changelog-sync does not create tables, columns, indexes, or load baseline data**. It writes history rows to DATABASECHANGELOG so Liquibase will not re-run the selected changesets.

If the baseline changelog does not match the actual database, syncing creates inaccurate history and masks drift. Reconcile before syncing and verify afterward.

## 13. The Biggest Risk: Accidentally Syncing Future Changesets

Suppose the master changelog contains:

1. Baseline creating the `customer` table.
2. Baseline creating the `orders` table.
3. New changeset adding `customer.phone`.
4. New changeset creating index on `orders.created_at`.

If you run `changelog-sync` against the entire master changelog, Liquibase may mark all four changesets as processed without executing the two new changes. Subsequent `update` runs will skip them, leaving the schema missing the column/index while history claims they ran.

Safe approach:

- Create a dedicated baseline-only root/master during adoption.
- Include only changesets describing already-existing state.
- Run `changelog-sync-sql` and review the list.
- Run `changelog-sync` against the exact target.
- Verify history.
- Only then expand the main master changelog to include future changesets.
- Run `status`/`updateSQL` to confirm only the new changes appear as pending.

You can use contexts/labels to restrict scope, provided you understand exact filter semantics and pass identical filters to both preview and sync commands. A baseline-only root is usually easier to audit.

## 14. Inspecting DATABASECHANGELOG After Sync

After `changelog-sync`, inspect DATABASECHANGELOG in the exact target history database/schema.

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
ORDER BY ORDEREXECUTED;
~~~

Reconcile:

- Expected count of baseline changesets.
- ID, AUTHOR, and logical FILENAME.
- `EXECTYPE` of synced changesets.
- Changelog revision used.
- Actual target database/schema.
- Confirmation that no future changesets were mistakenly marked.

`changelog-sync` typically records changesets with an `EXECTYPE` like `MARK_RAN` in history; verify the exact value for your Liquibase version. This indicates they were recorded without running their change bodies—not evidence that DDL was newly executed.

Never manually edit history rows to make counts match. If the wrong scope was synced, halt and devise a recovery plan based on actual schema and history state.

## 15. Verifying DATABASECHANGELOGLOCK

Liquibase uses DATABASECHANGELOGLOCK to coordinate processes sharing a lock table. After sync finishes normally, confirm no abnormal lock remains.

Inspection command:

~~~text
liquibase list-locks
~~~

If a lock remains held, inspect the pipeline, process, and database session before acting. Never manually set `LOCKED=false` via SQL or launch another job while the previous owner is still active.

Baseline syncing is also a Liquibase operation that acquires a lock. Do not allow DBAs or other migration tools to alter the schema concurrently while syncing history.

## 16. Verifying the Schema After Baselining

Once history is recorded, prove the database was not unexpectedly altered and that the changelog reflects reality.

Verify by category:

- Tables/columns and data types.
- Nullability, defaults, and generated/identity behavior.
- PK/FK/unique/check constraints.
- Index definitions and valid/usable status.
- Sequences and current values.
- Views/materialized views.
- Functions/procedures/triggers.
- Grants and privileges for runtime/migration users.
- Schema/catalog and object ownership.

Use DBMS catalogs or DDL exports. On PostgreSQL, example constraint query:

~~~sql
SELECT
    conname,
    contype,
    convalidated,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'public.customer'::regclass
ORDER BY conname;
~~~

For other DBMSs, use their corresponding catalog views. Do not apply a single catalog query across different database engines.

## 17. Using diff and diff-changelog to Detect Drift

Liquibase can compare a reference database against a target database:

~~~text
liquibase diff
~~~

This command reports differences within the scope of supported objects and comparison settings.

You can generate a changelog describing changes needed to bring the target closer to the reference:

~~~text
liquibase diff-changelog
~~~

Clearly identify which database is the reference and which is the target. In typical usage, the generated changelog brings the target toward the reference state; reversing the roles generates DDL in the opposite direction.

Post-baseline, a controlled clone/reference database can be used to detect drift. However, `diff` is not exhaustive proof: unsupported objects, data, permissions, or DBMS-specific attributes may not compare as expected.

Review diff output and classify intentional vs. unintended differences. Never apply raw `diff-changelog` output directly to production.

## 18. Handling Objects Not Fully Generated

Some objects require manual SQL or appropriate change types:

- Triggers and stored procedures.
- Functions/packages.
- Materialized views.
- Extensions or custom types.
- Partitioning and storage options.
- Grants/roles or object security.
- DBMS-specific indexes and constraints.
- Jobs/events/schedulers outside standard schema objects.

Use supported Liquibase change types or `sql`/`sqlFile` with DBMS-specific SQL. For each object, define its owner, dependencies, rollback behavior, and post-check.

Example including a SQL file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: baseline-090-create-customer-trigger
      author: database-platform
      changes:
        - sqlFile:
            path: sql/customer-trigger.sql
            relativeToChangelogFile: true
            splitStatements: false
~~~

Verify `sqlFile` attributes for your DBMS and Liquibase version. Ensure the file is packaged in the artifact. For routines with custom delimiters, review `splitStatements`/`endDelimiter` per tool documentation; do not leave defaults if they split statements incorrectly.

## 19. Reference Data Baseline

Reference data typically includes slow-changing codes with stable semantics such as currencies, countries, order statuses, or business types.

Manage them with `insert`/`loadData` changesets or controlled SQL. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 100-seed-order-status
      author: order-team
      changes:
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: NEW
              - column:
                  name: display_name
                  value: New
~~~

On an existing database where these rows already exist, the baseline must verify keys and contents before marking the changeset as executed. On a fresh database, the same changeset creates the seed data.

Do not place full business datasets into the baseline changelog. For large or sensitive datasets, use dedicated export/import, masking, replication, or backup/restore processes.

## 20. Business Data Baseline and Sequences

If data must move from an old source to a new database, establish a separate data migration plan:

- Identify the source of truth and snapshot point.
- Choose full load, incremental load, or CDC.
- Preserve key mappings and relationships.
- Handle duplicates, orphans, and formatting errors.
- Reconcile row counts and aggregates.
- Record watermarks/checkpoints for resumability.
- Sync changes occurring after the snapshot.
- Resync sequences/identities so new IDs do not collide.
- Confirm cutover and fallback to the legacy source.

Liquibase can coordinate small data fixes or seed/reference data. It does not replace ETL/CDC tools or backup/restore workflows for large data volumes.

For PostgreSQL sequences or DBMS identities, check the next generated value after import. Do not assume sequences automatically advance to `MAX(id)` when rows are loaded outside the ID generator.

## 21. Fresh Databases Must Build from the Baseline

A solid baseline must serve both scenarios:

**Existing database:** schema already exists; run `changelog-sync` to record the baseline without recreating objects.

**Fresh/empty database:** run `update` so Liquibase executes baseline changesets and builds the schema.

Both scenarios must be tested independently. If the baseline can only sync on production but cannot build a fresh database, the changelog is not yet a trustworthy reproducible specification.

Conversely, if the baseline runs on an empty database yet fails to reflect production accurately, syncing may mark a structure as present when it differs or is missing. Compare catalogs before syncing.

A valuable rehearsal is creating an empty database on the same DBMS/version, running `update` from the baseline, and then running `diff` against a baseline-synced copy of the existing database. Every remaining discrepancy must be explained.

## 22. Organizing Changelogs Across Environments

All environments should use the same reviewed changelog revision. Connections, credentials, and selected filters may vary by environment, but baseline contents must not be arbitrarily modified between dev, staging, and production.

Example:

| Environment | Setup Strategy |
|---|---|
| Existing production | Reconcile schema, then `changelog-sync` baseline |
| Existing staging | Reconcile separately; sync same baseline if truly equivalent |
| Fresh dev database | Liquibase `update` to build schema from baseline |
| CI disposable database | Build from baseline, seed fixtures, and run integration tests |
| Disaster recovery | Restore backup/PITR, then verify history and drift |

Do not use production's DATABASECHANGELOG to assume staging is in the same state. Each database has its own history. If staging has drift, resolve it before syncing or document intentional exceptions.

## 23. Separating Privileges After Adoption

Separate responsibilities:

- **Migration account:** privileges to create/alter objects and write history within managed scope.
- **Runtime account:** DML privileges required by the application, typically without DDL privileges.
- **Read-only audit account:** reads metadata, history, and postflight checks.
- **DBA/admin:** elevated privileges for extensions, roles, grants, or recovery.

Do not let the runtime application keep using an old DBA account simply because schema changes were previously manual.

Post-baseline, enforce that all DDL changes flow through changesets or a documented emergency-change workflow with post-verification. If a DBA applies a hotfix, convert it into a changelog/recovery record before the next update to prevent drift.

## 24. Testing the Baseline on a Clone

Before syncing production, create a clone with representative schema and data.

Steps:

1. Run `generate-changelog` or apply your authored baseline changelog.
2. Review objects and dependencies.
3. Provision an empty database via baseline `update`.
4. Clone the existing database and run `changelog-sync` on the clone.
5. Inspect DATABASECHANGELOG and DATABASECHANGELOGLOCK.
6. Diff schemas between the freshly built database and the synced clone.
7. Verify reference data and sequences.
8. Run application smoke tests.
9. Apply one new post-baseline changeset.
10. Rehearse failure and recovery.

Rehearsal must use the same DBMS major version, extensions, collations, and critical settings as the target environment. A clone missing data or running a different DBMS version can miss locking, constraint, and performance issues.

## 25. Production Adoption Cutover Plan

A cutover can be structured into phases:

| Phase | Tasks | Gate Criteria |
|---|---|---|
| Prepare | Freeze DDL, backup, inventory, baseline review | Evidence and approvals obtained |
| Rehearsal | Test on clone and empty database | Diff and smoke tests pass |
| Pre-sync | Verify target, history location, `changelog-sync-sql` | Changeset list is strictly baseline-only |
| Sync | Execute `changelog-sync` | Job completes and history is recorded |
| Verify | Inspect DATABASECHANGELOG, locks, schema/data | No unexplained mismatches |
| Handover | Restrict manual DDL per policy, announce owner | All new changes follow workflow |
| First change | Deploy a small, verified new changeset | Update and postflight pass |

Do not deploy the first post-baseline change in the same adoption run if the baseline itself is not yet verified. Keep the baseline release and the first migration release as two distinct audit milestones.

## 26. Adding the First Changeset After Baseline

Once the baseline is synced and verified, add a new changeset with its own identity.

Example adding a `phone` column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 200-add-customer-phone
      author: customer-team
      comment: Add optional contact phone number.
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: varchar(32)
                  constraints:
                    nullable: true
~~~

Before updating:

1. Confirm baseline changesets are no longer pending.
2. Run `validate` and `status`.
3. Verify target/schema.
4. Generate and review `updateSQL`.
5. Confirm only the new changeset appears pending.
6. Run `update` on clone/staging.
7. Post-verify the column and application compatibility.
8. Promote the exact same revision to production per release policy.

Do not edit the baseline changeset to add the `phone` column. New changes require new changesets to preserve immutable history.

## 27. Common Errors When Establishing a Baseline

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `update` reports table already exists | Ran baseline create changesets instead of syncing existing DB | Halt, inspect schema/history; rehearse `changelog-sync` |
| Many changesets show pending | Wrong history database/schema or different logical filename | Verify target, `FILENAME`, and history location |
| Sync marked future changesets too | Master contained future changes during `changelog-sync` | Use a baseline-only root and review `changelog-sync-sql` |
| Fresh database missing triggers/views | `generate-changelog` did not represent all objects | Add SQL/change types and test fresh rebuild |
| Production sync succeeded but schema drifted | Baseline did not match actual state | Compare catalogs and fix baseline before proceeding |
| Staging and production histories differ | One environment had a hotfix/restore or different artifact | Reconcile each target individually; do not manually copy history |
| Sequence generates duplicate IDs | Data import did not resync sequences | Inspect and adjust per DBMS |
| Duplicate reference data | Seed changeset not idempotent or data already existed | Verify business keys and seed strategy |
| Diff reports many unclear differences | DBMS/version/filter mismatch or unsupported objects | Standardize environments and review by object group |
| Lock remains after aborted job | Abnormal process/session termination | Check owner, DBMS sessions, and `list-locks` before acting |

Never resolve these by deleting DATABASECHANGELOG, bulk-marking `MARK_RAN`, or re-running `changelog-sync` without verification.

## 28. Hands-on Runbook: Adopting an Existing Database

Perform this on a disposable database or clone before production.

### Step 1 — Survey

Record DBMS/version, target, schema, owner, object counts, constraints, indexes, routines, grants, and reference data. Identify out-of-scope objects.

### Step 2 — Backup and Freeze

Create a verified restore point. Freeze DDL or log any changes occurring during the baseline window.

### Step 3 — Create Baseline Changelog

Run `generate-changelog` against a target clone or author the baseline intentionally. Review DDL and add objects not fully generated. Keep identities and logical paths stable.

### Step 4 — Create a Baseline-Only Root

Temporarily include only changesets describing existing state. Do not include future release changesets yet.

### Step 5 — Rehearse on Two Databases

- Cloned database with existing schema: run `changelog-sync-sql`, review, then `changelog-sync`.
- Empty database: run `update` to build schema from the same baseline.

Compare schemas, objects, and reference data across both branches.

### Step 6 — Inspect History and Diff

Query DATABASECHANGELOG to confirm changeset identities and `EXECTYPE`. Run `list-locks` to ensure no abnormal locks remain. Use `diff` to classify remaining discrepancies.

### Step 7 — Adopt Production

During an approved maintenance/change window, verify target and backup, run `changelog-sync-sql` followed by `changelog-sync`. Post-verify history/schema/data and save the release record.

### Step 8 — Transition to New Changes

Add new changesets to the main master changelog, then run `validate`/`status`/`updateSQL`. Confirm baseline changesets do not show as pending and only new changes are proposed.

## 29. Baseline Acceptance Checklist

- [ ] Target, DBMS/version, database/catalog, and schema identified.
- [ ] Owners and scope of Liquibase-managed objects defined.
- [ ] Backup/restore or snapshot restorability verified.
- [ ] DDL frozen or concurrent-change logging established.
- [ ] Tables, columns, constraints, indexes, sequences, and routines inventoried.
- [ ] Objects not fully supported by `generate-changelog` identified.
- [ ] Baseline changelog reviewed and committed to version control.
- [ ] Stable conventions set for `id`, `author`, and `filename`/`logicalFilePath`.
- [ ] Baseline-only master excludes future changesets.
- [ ] `changelog-sync-sql` reviewed against the right target.
- [ ] `changelog-sync` executed only after schema equivalence was proven.
- [ ] DATABASECHANGELOG accurately records baseline changesets and `EXECTYPE`.
- [ ] DATABASECHANGELOGLOCK holds no abnormal locks.
- [ ] No future changesets accidentally marked.
- [ ] Schema catalog matches baseline, including constraints and indexes.
- [ ] Triggers/views/procedures/extensions/grants verified individually.
- [ ] Reference data has a clear seed and verification strategy.
- [ ] Business data has a separate backup/import/CDC plan.
- [ ] Sequences/identities verified after data loading.
- [ ] Empty database builds cleanly from the baseline changelog.
- [ ] Cloned existing database syncs without re-running baseline DDL.
- [ ] Differences between the two branches are explained.
- [ ] First post-baseline changeset is isolated and post-verified.
- [ ] Migration/runtime/DBA privileges properly separated.
- [ ] Runbooks exist for drift, partial failure, and restore.
- [ ] Release record captures revision, target, operator, timestamp, and evidence.

**Takeaway:** Adopting an existing database with Liquibase is a process of **reconciling current state, describing a baseline, and syncing history**. On a database that already has a schema, `changelog-sync` only records selected baseline changesets as processed; it does not create objects or load data. Therefore, sync only after the changelog matches current state, use a baseline-only root to avoid marking future changes, and verify DATABASECHANGELOG alongside schema and data afterward. The same baseline must build a new database via `update` and adopt an existing database via `sync`. Only after both paths are rehearsed and reconciled can Liquibase safely manage subsequent changes across environments.
