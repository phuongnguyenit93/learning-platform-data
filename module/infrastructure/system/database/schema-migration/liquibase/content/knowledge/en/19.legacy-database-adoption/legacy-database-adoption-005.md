# Distinguishing Existing Databases from Fresh Databases

When introducing Liquibase into a system, the first question is not merely "which changelog should run?" but **"what state is the target database in?"** A fresh database typically has no business tables and no Liquibase history yet. An existing database may hold numerous tables, data, triggers, views, permissions, and years of manual changes. Running the exact same table-creation changelog against both without distinguishing their states can cause duplicate object errors, missing structures, or data corruption.

This lesson belongs to the **Legacy Database Adoption** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The module focuses on managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson explains how to identify fresh databases versus existing databases, choose the appropriate initialization workflow, and adopt legacy systems into Liquibase history in a controlled manner.

## 1. Two Different Starting States

A **fresh database** is a database or schema prepared for an application to initialize from scratch. Typically it has no business tables, operational data, or changeset history yet. Liquibase can execute the initial migration sequence to create the schema.

An **existing/legacy database** is a database that already contains part or all of the schema required by the application. It may have been created by DBAs, legacy SQL scripts, an ORM framework, prior deployment tools, or multiple disparate workflows. The database may already hold critical data and lack Liquibase history tables.

These two states differ on more than just "whether tables exist." Evaluate at least three layers simultaneously:

1. **Actual schema:** tables, columns, data types, keys, indexes, views, triggers, routines, sequences, partitions, synonyms, permissions, and other objects.
2. **Actual data:** business records, reference/lookup data, default values, backfilled data, current sequence values, and invariants to preserve.
3. **Change history:** whether `DATABASECHANGELOG` exists, which changesets are recorded, and what `FILENAME` paths and checksums are stored.

| Characteristic | Fresh Database | Existing Database |
|---|---|---|
| Business tables | Usually absent. | May be partially or fully present. |
| Data | Empty or only controlled seed data. | May contain live data; cannot be wiped to start over. |
| `DATABASECHANGELOG` | Usually has no history yet. | May be absent, present, or contain partial history. |
| How to start | Run baseline/schema-creation migrations in order. | Inventory, reconcile, and establish baseline/history before running new changes. |
| Prominent risks | Missing objects in changelog, wrong order, environment misconfiguration. | Duplicate objects, schema drift, data loss, mismatched history. |
| Evidence required | Post-migration schema matches design. | Pre/post-adoption schema and data reconciled without unintended overwrites. |

**Note:** a fresh database that already contains administrative tables or a shared schema still requires inspection before running. An old database might have no business tables if they were previously dropped or half-created. Environment names like "dev", "staging", or "production" do not automatically prove the starting state.

## 2. Identifying State Before Running Liquibase

Do not choose a strategy solely based on whether `DATABASECHANGELOG` exists. Gather evidence from the target connection and schema.

### 2.1. Checking Connection and Schema Scope

First verify:

- The JDBC URL points to the intended server, database/catalog, and port.
- The connecting user has the expected privileges and default schema.
- Actual database engine and version.
- Schema names used by the application, including the user's default schema.
- Which schema Liquibase will create or read history tables in.
- Whether multiple environments are accidentally pointing to the same shared database.

A `status` command succeeding against the wrong database is not proof that the target database is ready for deployment. Record the environment name and target database without exposing credentials.

### 2.2. Inspecting Liquibase History Tables

By default, Liquibase uses two tables:

- `DATABASECHANGELOG`: records processed changesets, ID, author, filename, checksum, timestamp, and execution type.
- `DATABASECHANGELOGLOCK`: coordinates locks so multiple Liquibase processes do not concurrently update the same history.

Read-only queries when the tables exist and the user has read access:

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

Check the lock:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

If the project customizes history table names or metadata schemas, use the actual configured names. **Not seeing `DATABASECHANGELOG` is not sufficient proof that this is a fresh database**: an old database may have been managed by another tool or DBAs without ever enabling Liquibase.

Conversely, seeing a history table does not prove the schema is accurate. The table might belong to another application, a different changelog, or record changesets via `MARK_RAN` without having run the SQL.

### 2.3. Inventorying the Actual Schema

Before adopting an old database, build an object inventory and cross-check at least:

| Group | Inventory Scope |
|---|---|
| Tables and columns | Name, schema, type, length, precision/scale, nullability, default, identity. |
| Constraints | Primary keys, foreign keys, unique, check, constraint order and names. |
| Indexes | Name, columns, order, unique, expressions, predicate/partial indexes if any. |
| Sequences/identity | ID generation mechanism, current value, cache, and column linkage. |
| Views/materialized views | SQL definitions, dependencies, and access privileges. |
| Procedures/functions/triggers | Body, signature, timing, event, owner, and execution privileges. |
| DBMS objects | Extensions, types, partitions, synonyms, schemas, collations, tablespaces. |
| Permissions | Users/roles, grants, owners, default privileges, and object-level grants. |
| Data | Row counts, lookup data, business invariants, boundary values, and backfill status. |

Not all diff tools compare every object type or data property thoroughly. Identify what the tool covers and what requires separate queries or audits.

## 3. Workflow for a Fresh Database

For a fresh database, the goal is **building the schema from a reproducible migration history**. The changelog must define the ordering for creating tables, keys, indexes, routines, and initial data. An example sequence:

~~~text
001-create-schema-and-tables
002-add-primary-and-foreign-keys
003-create-indexes
004-create-views-and-routines
005-insert-reference-data
006-add-application-constraints
~~~

This ordering is illustrative; in real projects, every changeset needs a stable ID and dependencies must be ordered per design.

### 3.1. Initializing from the Changelog

A minimal YAML changelog for a fresh database:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: db-team
      changes:
        - createTable:
            tableName: customer_record
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
                    unique: true
~~~

This is a sample changeset; identity syntax, string types, uniqueness, and generated SQL must be verified on the specific DBMS. Having no data to protect on a fresh database does not excuse skipping checks on types, constraints, ordering, or permissions.

Typical steps:

1. Create the database/schema and migration user per infrastructure procedures.
2. Configure JDBC URL, default schema, changelog root, and required privileges.
3. Run `validate` to verify changelog structure.
4. Run `status --verbose` to inspect pending changesets.
5. Preview planned SQL using `update-sql` per your Liquibase version's syntax.
6. Run `update` on the fresh database.
7. Verify schema and `DATABASECHANGELOG`, then run application smoke tests.

### 3.2. Initial Data

Reference data such as status types, units of measure, or system catalogs can be loaded in dedicated changesets. Distinguish:

- **Application-owned reference data:** may reside in migrations if versioned alongside the application.
- **User or operational data:** should not be embedded in schema-creation migrations as though the database will always be empty.
- **Sensitive/personal data:** never put into committed changelogs.

If initial data must be inserted, use stable IDs/keys, define unique keys, and establish a policy for when the database already contains data. Never use `MARK_RAN` to skip an insert changeset without proving the reference data already exists with exact values.

## 4. Workflow for an Existing Database

An old database must be adopted as a live operating system. The goal is not to recreate tables, but to **establish a verifiable starting point**, then let Liquibase manage subsequent changes.

### 4.1. Never Run Table-Creation Changelogs Directly Against an Old Database

Suppose a changelog has `createTable customer_record`, while that table already exists in production. If Liquibase has no history recording the table-creation changeset, it considers the changeset pending and attempts to execute it. The result is usually a "table already exists" error—or severe impact if cleanup/drop scripts are present.

Before running `update`, determine:

1. Do existing objects match the changelog definitions?
2. Are any columns, indexes, constraints, or routines missing or extra?
3. Does existing data satisfy the assumptions of subsequent changesets?
4. Is there history from another tool or legacy SQL scripts to cross-check?
5. Which changelog accurately describes the schema existing at the time of adoption?

### 4.2. Choosing a Meaningful Baseline

A **baseline** is the milestone recording an accepted schema state as the starting point for Liquibase management. A baseline is not necessarily a single SQL statement; it is the combination of a schema specification, reconciliation evidence, and agreed history.

A good baseline:

- Accurately describes the objects the team intends to manage.
- Separates existing objects from future changes.
- Is tested on the exact target DBMS/version.
- Has stable ID/author/paths and lives in version control.
- Documents out-of-scope objects.
- Does not pretend data or schema was created by Liquibase if that is not how it originated.

### 4.3. Common Adoption Approaches

| Approach | When Appropriate | Notes |
|---|---|---|
| Author a changelog describing the current schema, then sync history | You can fully describe existing objects and want Liquibase to manage subsequent changes. | Must verify the baseline matches the schema before marking changesets as executed. |
| Use `generate-changelog` to draft from the database | You need to quickly collect current object definitions. | Output requires review; does not guarantee all objects, grants, data, or DBMS features are captured. |
| Use `diff`/`diff-changelog` against a reference/expected schema | You have a trustworthy reference database or need to measure divergence. | Must pick the right reference and verify comparison object scope. |
| Controlled baseline marker, then manage only new changes | You have an independent process recording current state and do not want to recreate old history. | A marker alone does not prove every object was inventoried; store baseline evidence in governance records. |

No single approach fits every legacy database. Choosing one depends on confidence in the current schema, legacy script history, audit requirements, and how many environments are being adopted.

## 5. Using `generate-changelog` and `diff` in a Controlled Manner

### 5.1. `generate-changelog`

`generate-changelog` reads database metadata and creates a changelog describing objects Liquibase recognizes. General CLI syntax example:

~~~bash
liquibase --url=jdbc:postgresql://localhost:5432/legacy_db --username=migration_user generate-changelog --changelog-file=baseline.yaml
~~~

Exact command names and syntax vary by CLI version; some versions use different spellings or flag structures. This example illustrates an operation on a test legacy database, not a command executed in this assignment.

The generated changelog **is a draft**, not an approved baseline. Review:

- Are views, triggers, routines, sequences, partitions, extensions, or permissions missing?
- Are there native data type names unsupported by other DBMSs?
- Are precision/scale, default expressions, identities, and constraints preserved?
- Were system or metadata tables accidentally included in scope?
- Are objects ordered properly by dependency?
- Does it contain sensitive data or literals that should not be committed?

### 5.2. `diff` and `diff-changelog`

When you have a trustworthy reference database, `diff` reveals discrepancies between reference and target; `diff-changelog` can generate changesets representing some differences. These commands help detect schema drift, but should never be treated as an "auto-fix production machine."

For instance, a generated index addition does not mean that index is safe to create on production: evaluate table size, locks, data, existing indexes, and DBMS behavior. Likewise, a differing column type might stem from DBMS configuration, collation, or choosing the wrong reference schema.

### 5.3. Never Use `diff` to Skip Business Understanding

Two schemas may share identical structure while holding completely different data. A `status` column existing does not mean every row contains valid values. Two structurally identical audit tables do not prove audit history was preserved. Schema diff never replaces verifying data, permissions, trigger behavior, or application rules.

## 6. ChangelogSync: Recording the Baseline Without Running DDL

A Liquibase mechanism commonly used in baseline workflows is **`changelog-sync`** (spelled differently in some older versions). This command **records selected changesets as executed without executing their underlying SQL changes**.

This can be appropriate when:

1. The legacy database already has a schema matching the exact baseline changesets.
2. The team has verified objects, data types, constraints, and required attributes.
3. The baseline changelog contains only changes already present in that database.
4. The team holds review evidence, backups, and approvals prior to syncing history.

General CLI syntax example:

~~~bash
liquibase --changelog-file=db/changelog/baseline.yaml changelog-sync
~~~

Verify exact command names, filter options, and behavior for your locked Liquibase version. Never run this command on a target database simply to make `status` report zero pending changesets.

### 6.1. ChangelogSync Does Not Create Objects

Suppose the baseline changelog contains:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: db-team
      changes:
        - createTable:
            tableName: customer_record
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Running `changelog-sync` on a database that does not yet have `customer_record` writes history **without creating the table**. History then claims the changeset is synced while the live schema lacks the object. Subsequent `update` runs will not automatically re-run that baseline changeset because it is already recorded.

This is why the baseline must be reconciled against the database before syncing. `changelog-sync` is a **history synchronization** operation, not a schema-building operation.

### 6.2. Sync Only the Baseline Scope

A long changelog containing both baseline and new changes:

~~~text
root.yaml
  001 ... 050 : describes schema existing at adoption time
  051 ...     : new changes after Liquibase takes over
~~~

Running `changelog-sync` across a scope that includes `051` onward can mark new migrations as executed even though the database lacks those changes. Therefore, explicitly separate the baseline scope from future changes (e.g., a dedicated baseline changelog, explicit master includes, or verified filters). Do not rely on an unbounded sync command hoping only old changesets get picked.

### 6.3. `changelog-sync` and `MARK_RAN` Are Not Identical

`changelog-sync` is a command-level operation to synchronize a configured set of changesets. `MARK_RAN` is typically a changeset precondition policy when a condition fails, recording the changeset as run without executing its change. Both write history without executing DDL, yet **their context, rationale, and scope differ**.

Do not put `MARK_RAN` on every table merely because it "already exists" without comparing schemas. An existing object may have the wrong type, missing keys, or incompatible data.

## 7. Baseline Strategy for Live Operating Systems

A safe adoption workflow can be broken into stages:

~~~mermaid
flowchart TD
    A[Select legacy database and inventory window] --> B[Back up and confirm connection/schema]
    B --> C[Inventory schema, data, and legacy scripts]
    C --> D[Generate or author baseline changelog]
    D --> E[Review objects, permissions, types, and dependencies]
    E --> F[Compare baseline against live schema]
    F --> G{Exact match within managed scope?}
    G -->|No| H[Investigate drift, fix baseline or plan remediation]
    H --> F
    G -->|Yes| I[Select baseline scope to sync]
    I --> J[ChangelogSync on approved environment]
    J --> K[Verify DATABASECHANGELOG and schema]
    K --> L[Apply new changesets via update]
    L --> M[Verify application and operations]
~~~

### 7.1. Pre-Baseline Preparation

- Select a representative database and identify owners and approvers.
- Create verifiable backups/restore points.
- Fix the snapshot timestamp and control concurrent schema changes.
- Gather old SQL scripts, change tickets, DBA docs, and deployment history.
- Define the exact schemas/objects within Liquibase's management scope.
- Identify objects created by other systems and who retains ownership.

If DBAs or external tools keep altering the database during inventory, the snapshot may already be stale by the time the baseline is applied. Enforce a change freeze window or run a drift check immediately prior to syncing.

### 7.2. Reviewing the Baseline

Cross-check by object category:

1. Tables and columns: type, length, precision, scale, nullability, defaults.
2. Constraints: PK, FK, unique, check, and creation order.
3. Indexes: columns, order, predicate, uniqueness, and native attributes.
4. Sequences/identity: current values and column bindings.
5. Views, functions, procedures, triggers: definitions and dependencies.
6. Permissions, roles, owners, synonyms, extensions, and DBMS configuration.
7. Reference data and data invariants to preserve.

Sync the baseline only once discrepancies are explained and resolved. If the current schema diverges from the changelog, you have two choices: revise the baseline specification to accurately reflect the accepted state, or author a remediation changeset to bring the schema to the standard. Never mark history as though a change happened when it did not.

### 7.3. Rehearsing on a Copy Before Touching the Live Database

Provision a legacy database copy or staging environment with representative schema and data. Test:

- `validate` on the baseline and master changelog.
- `status --verbose` before syncing.
- `changelog-sync` on the exact selected baseline scope.
- Querying `DATABASECHANGELOG` to verify recorded IDs/authors/filenames.
- Running `status` post-baseline to confirm future changesets remain pending.
- Running `update-sql` for future migrations and reviewing the SQL.
- Running new migrations on the copy, then comparing schema/data afterward.

Only when this rehearsal yields expected results should you schedule execution on the live database.

## 8. When the Old Database Already Has Liquibase History

A database that already contains `DATABASECHANGELOG` does not automatically need re-baselining. First determine whether it uses **the same changelog and identifiers** as the current repository.

### 8.1. Same History and Same Changelog Source

If the database is already managed by the same project's Liquibase setup:

- Preserve existing `id`, `author`, `FILENAME`, or `logicalFilePath`.
- Verify checksums of executed changesets.
- Inspect pending changesets under the appropriate contexts/labels/DBMS filters.
- Check the live schema for drift outside Liquibase.
- Continue appending new changesets to the existing history chain.

Never create a new baseline merely because the development team changed or the pipeline changed. Doing so creates duplicate identifiers or parallel histories.

### 8.2. History Exists but Comes from a Different Changelog

If the history table exists yet `FILENAME`/ID/author do not match the current repository, possible causes include:

- Another Liquibase project sharing the same database.
- An old changelog relocated without preserving logical paths.
- An older deployment branch or another migration tool writing metadata.

Do not delete history and re-run a baseline. Gather the old changelogs, establish ownership, and build an auditable plan to unify identifiers. When multiple applications share a database, separate history schemas or a unified shared migration governance process may be needed.

### 8.3. History Exists but Schema Does Not Match

This is **schema drift**. For example, `DATABASECHANGELOG` records the changeset creating column `email` as `EXECUTED`, yet the column was manually dropped. `status` will not list that changeset as pending because history says it ran.

Handle in order:

1. Verify the target database/schema and history table.
2. Inspect actual objects via metadata.
3. Trace manual edits, out-of-band scripts, or auto-committed DDL failures.
4. Assess dependent data and applications.
5. Author a new remediation changeset or restore per approved procedure.

Never delete `DATABASECHANGELOG` rows to force Liquibase to re-run an old `CREATE TABLE`. If data still resides in other objects, recreating can corrupt or duplicate structures.

## 9. Preconditions in Legacy Database Adoption

Preconditions can guard subsequent migrations by checking that objects or data are in the expected state. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 051-add-customer-index
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_record
        - columnExists:
            tableName: customer_record
            columnName: email
      changes:
        - createIndex:
            tableName: customer_record
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
~~~

This example assumes the table and column were already baselined/adopted. If either is missing, `HALT` stops the change for investigation. However, `tableExists`/`columnExists` only check existence; they **do not prove** the column has the right type, collation, nullability, or valid data.

### 9.1. When Can `MARK_RAN` Be Valid?

There may be cases where a DBA pre-created an index in a legacy database matching the upcoming changeset in every detail. After verifying name, columns, order, uniqueness, predicate, and related metadata, the team may consider an appropriate policy to record the changeset without creating a duplicate.

Do not use:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - tableExists:
      tableName: customer_record
~~~

as a blanket shortcut for adopting old tables. A table's existence does not prove its structure is right, and `MARK_RAN` can make history claim the changeset is complete while the actual schema is missing columns, constraints, or indexes.

### 9.2. Preconditions Do Not Replace a Baseline

If hundreds of tables already exist, putting a precondition on every legacy changeset with `MARK_RAN` does not produce a clean baseline history. Nor does it prove unmentioned objects were inventoried. A baseline requires a **governance milestone** and reconciliation evidence; preconditions only guard assumptions for a specific change.

## 10. Legacy Data Must Be Protected Separately

Schema changelogs usually do not contain full operational data. Legacy database adoption must clarify:

- Which business data must be preserved intact.
- Which reference data needs versioning.
- Whether NULLs, duplicates, invalid formats, or out-of-bounds values exist.
- Whether current sequences/identities might generate IDs colliding with imported data.
- Whether triggers or defaults modify data during inventory.
- Whether backfills can run while the application writes data or require a maintenance window.

For example, a legacy database has a `customer_id` column and a sequence. After importing data with a maximum ID of 90000, the sequence still sits at 500. Without syncing the sequence, the next insert will collide on IDs. A schema baseline does not automatically adjust sequence values; inspect and add DBMS-appropriate adjustment changesets/SQL.

### 10.1. Do Not Arbitrarily Mix Schema Baseline with Seed Data

A baseline may record that tables exist, but it must not assume all rows inside those tables are already normalized. Reference data, business data, and transformation data need separate strategies:

| Data Type | Strategy |
|---|---|
| Stable system lookups | May be versioned in separate changesets; verify unique keys and existing values. |
| Customer/transactional data | Preserve, inventory, and back up; never recreate from seeds. |
| Data requiring transformation | Backfill via new, conditional changesets while measuring affected row counts. |
| Sensitive data | Never commit to changelogs; handle via secret/secure import mechanisms. |
| Sequences/identities | Compare current values against max keys and ID generation rules. |

## 11. Deployment Plan for Both Fresh and Legacy Databases Simultaneously

A product may require two paths:

**Path A — Fresh databases:** run all baseline/schema-creation changesets in order, then run new changesets.

**Path B — Legacy databases:** verify the current schema matches the baseline, sync the exact baseline history scope, then run new changesets.

Diagram example:

~~~mermaid
flowchart TD
    A[Canonical changelog: baseline + forward changes] --> B{Database state?}
    B -->|Fresh database| C[Execute baseline changesets]
    B -->|Legacy database| D[Inventory and reconcile schema]
    D --> E{Baseline matches?}
    E -->|No| F[Remediation or drift resolution]
    F --> D
    E -->|Yes| G[Controlled baseline history sync]
    C --> H[Run forward changesets]
    G --> H
    H --> I[Verify schema, data, and DATABASECHANGELOG]
~~~

### 11.1. Two-Path Verification Matrix

| Step | Fresh Database | Legacy Database |
|---|---|---|
| Connection and schema identification | Mandatory. | Mandatory; verify owner/default schema extra carefully. |
| Object inventory | Confirm clean initial state within expected scope. | Full inventory of schema, grants, and dependencies. |
| Baseline | Execute schema-creation changesets. | Compare baseline against existing objects. |
| History sync | History is written after migrations execute. | May require `changelog-sync` for verified existing scope. |
| Forward changesets | Run after baseline. | Run once baseline history is consistent. |
| Data | Seed/reference data per policy. | Preserve legacy data; backfill separately if needed. |
| Final verification | Schema/data match new design. | Schema/data compatible with baseline and new changes. |

**Mandatory requirement:** both paths must converge to the exact same final schema state. If a fresh database creates tables per current definitions while a legacy database syncs history over an incompatible old schema, the environments will remain divergent even though `status` reports zero pending changes on both.

## 12. Rollback and Recovery When Adopting Old Databases

A baseline records an existing state; rolling back a baseline does not mean "drop all legacy tables." If the database holds operational data, running `dropTable` or rolling back a baseline changeset can destroy live data.

Distinguish:

- **Rolling back a newly created changeset:** can reverse a recently added change, provided rollback was designed and tested.
- **Rolling back a baseline changeset:** can equate to dropping objects that existed prior to Liquibase adoption; rarely the desired goal.
- **Restoring a backup:** restores the database to a pre-incident point-in-time or snapshot, covering both data and structure.
- **Forward remediation:** adds a new changeset to correct a broken state without deleting history.

For legacy databases, a tested backup/restore plan is usually required before syncing history or applying the first migration. Never treat auto-generated rollback SQL as a substitute for backups.

### 12.1. When a Baseline Was Recorded Mistakenly

If `changelog-sync` ran and you later discover the baseline did not match the schema, **do not delete history rows** and re-run. First:

1. Halt pipelines and freeze unplanned changes.
2. Capture the changelog, command output, commit, and current history.
3. Inspect the actual schema/data and compare against the baseline.
4. Pinpoint missing/extra objects and application impact.
5. Choose a remediation changeset or an approved restore procedure.
6. Verify the outcome on a copy before touching the live database.

Recorded history is part of operational audit evidence; editing history directly without a plan makes subsequent deployments unpredictable.

## 13. Common Pitfalls When Distinguishing the Two States

| Symptom | Common Cause | Remediation |
|---|---|---|
| Running `update` on legacy reports "table already exists" | Table-creation changelog not baselined or history missing. | Stop, inventory schema, and establish a proper baseline. |
| `status` reports many pending changesets on old DB | Missing history, wrong filename/ID, or connected to wrong DB. | Compare schema and identifiers before `changelog-sync`. |
| `status` shows 0 yet objects are missing | Mis-synced history, `MARK_RAN`, or schema drift. | Inspect live metadata and create remediation. |
| `changelog-sync` succeeded yet app fails | Command only writes history; does not create objects or seed data. | Restore/complete schema and data per plan. |
| Fresh and legacy DBs differ post-deploy | Baseline did not reflect same state or forward changes missing. | Compare final schemas of both paths and fix future changelogs. |
| `generate-changelog` missed triggers/routines | Tool or metadata privileges failed to capture objects. | Inventory separately; add corresponding SQL/changesets. |
| Foreign key or index creation fails | Legacy data has duplicates/orphans or wrong dependency order. | Profile data, clean up with approval, and order migrations. |
| Sequence generates duplicate IDs | Sequence out of sync with imported data. | Check max ID and adjust sequence per DBMS. |
| Baseline included future migrations | `changelog-sync` scope too broad. | Separate baseline from forward changes; verify filters before sync. |
| Schema changed during inventory | DBAs/other apps continued DDL during snapshot. | Enforce a controlled freeze or check drift right before baselining. |

## 14. Verified Hands-On Exercise

**Goal:** bring an existing structured customer database under Liquibase management while ensuring a fresh database builds the exact same final schema.

### Phase A — Identify Both States

1. Create a fresh test database.
2. Prepare a test legacy database with a `customer_record` table, primary key, `email` column, and sample data.
3. Confirm the legacy database has no `DATABASECHANGELOG` yet (or record exact history if present).
4. Inventory objects, data, schemas, sequences, and permissions across both databases.

### Phase B — Create and Review the Baseline

1. Generate or write a baseline changelog accurately describing existing tables and objects.
2. Review types, precision/scale, defaults, constraints, indexes, triggers, and dependencies.
3. Compare the baseline against the legacy database using diff/snapshot tools and metadata queries.
4. List any objects or permissions not yet managed in the baseline.
5. Create a backup/restore point for the test legacy database.

### Phase C — Adopt the Legacy Database

1. Run `validate` and `status --verbose` on the legacy database.
2. Verify exactly which baseline changesets already exist in the schema.
3. Run `changelog-sync` strictly over the approved baseline scope.
4. Query `DATABASECHANGELOG` to verify ID/author/`FILENAME`/`EXECTYPE`.
5. Re-run `status` and confirm forward changesets are still listed accurately.

### Phase D — Build the Fresh Database

1. Run all baseline changesets on the fresh database via `update`.
2. Run the same forward changesets as the legacy path.
3. Compare final schemas and verify required reference data.
4. Confirm both databases meet the same schema contract despite differing initial histories.

### Phase E — Simulate Failure and Recovery

On a lab copy, intentionally introduce a discrepancy such as a missing index or mismatched column type. Observe how baseline review catches the issue. Do not run `changelog-sync` to hide the discrepancy. Design a remediation changeset or restore from backup, then repeat verification.

**Acceptance criteria:** fresh and legacy databases are distinguished with evidence; the baseline accurately describes the schema; `changelog-sync` records only pre-existing changes; both paths converge to the same final schema; legacy data is preserved.

## 15. Pre-Adoption Checklist for Legacy Databases

- [ ] Verified exact database, schema, DBMS, version, and accounts.
- [ ] Checked `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` and history from legacy tools.
- [ ] Inventoried tables, columns, constraints, indexes, sequences, views, routines, triggers, permissions, and extensions.
- [ ] Profiled live data, row counts, duplicates, orphans, NULLs, and sequence values.
- [ ] Defined which objects fall within Liquibase's management scope.
- [ ] Reviewed the baseline changelog on the exact target DBMS/version.
- [ ] Verified the baseline matches the live schema prior to `changelog-sync`.
- [ ] Confirmed history sync scope excludes unrun forward changesets.
- [ ] Tested backup/restore and obtained designated approver sign-off.
- [ ] Rehearsed the workflow on a copy with representative schema and data.
- [ ] Prepared a remediation plan for schema drift and partial DDL states.
- [ ] Established a freeze/concurrent-change check during the baseline window.
- [ ] Tested running the full changelog on a fresh database to produce the same final schema.
- [ ] Verified the Spring Boot/JDBC application and runtime privileges post-adoption.

## 16. Self-Check Questions

1. How do fresh databases and existing databases differ across the three layers of schema, data, and history?
2. Why can't you conclude a database is fresh solely because `DATABASECHANGELOG` is absent?
3. What is a baseline, and what evidence is required before syncing?
4. Does `generate-changelog` guarantee capturing all legacy objects, permissions, and data?
5. What does `changelog-sync` do, and what does it not do?
6. Why can syncing an entire changelog accidentally mark future migrations as executed?
7. How does `MARK_RAN` differ from `changelog-sync` in usage context?
8. Is a table already existing sufficient to mark a table-creation changeset as executed? What else must be checked?
9. How do you ensure a fresh database and a legacy database converge to the same final schema?
10. If history records a changeset as run yet the physical column was dropped, why might `status` miss it?
11. Why must sequences/identities be checked when adopting imported data?
12. Does a schema baseline automatically guarantee reference and business data are valid?
13. When a baseline is recorded mistakenly, why shouldn't you delete `DATABASECHANGELOG` rows and re-run?
14. When should you author a remediation changeset versus restoring from a backup?

## Conclusion

Distinguishing fresh databases from existing databases is a foundational step in Liquibase adoption. Fresh databases generally **execute** schema-creation changesets; legacy databases require **inventorying, reconciling, and recording a baseline** before applying subsequent changes. `changelog-sync` only synchronizes history and does not create objects; `generate-changelog` and `diff` assist inventorying yet still require review; preconditions guard assumptions of individual migrations rather than replacing a baseline. When schema, data, and `DATABASECHANGELOG` are verified separately, both paths can converge to the same final state, preserving legacy data and establishing a verified deployment foundation for `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` across multiple environments.
