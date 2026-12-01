# Generating a Draft Changelog from a Database with generate-changelog

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, chapter **Legacy Database Adoption**, a common scenario is a long-running system whose database has never had its schema managed by Liquibase. Tables, columns, foreign keys, indexes, and views were created via manual scripts, admin tools, or prior deployments. When bringing Liquibase into the workflow, the team needs to describe the **current schema** without accidentally re-running creation statements for objects that already exist.

Liquibase provides the **`generate-changelog`** command to inspect a database's structure and produce a changelog describing the objects the tool can recognize. This is a useful **reverse-engineering schema** step when adopting a legacy database. The output is a **draft requiring review**, not a complete migration history and not a data backup.

The goal of this module is to master managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When adopting an existing database, `generate-changelog` must be combined with verification, baseline standardization, and Liquibase history synchronization so subsequent updates remain safe.

After this lesson, learners can explain what `generate-changelog` does, prepare connections and snapshot scope, read and refine the generated changelog, distinguish it from `diff-changelog`, bring an existing database under management via baseline/`changelog-sync`, verify multiple environments, and avoid re-running DDL on existing objects.

## 1. Why Generate a Changelog from a Legacy Database?

Suppose an application has been running for years with a database containing:

- Tables **`customer`**, **`sales_order`**, **`payment`**, and related tables.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Indexes supporting queries.
- Views, sequences, triggers, or procedures depending on the DBMS.
- Multiple schemas or owners.
- Changes applied via SQL scripts without a centralized history.

The team wants to adopt Liquibase so future changes are reviewed, deployed reproducibly, and traced via **`DATABASECHANGELOG`**. Before writing new migrations, you need to know exactly what the database currently contains. If you start with an empty changelog and run **`update`**, Liquibase may attempt to recreate existing tables or constraints, causing errors or inconsistent states.

**`generate-changelog`** captures a point-in-time snapshot of part of the database structure and expresses it as a changelog. This gives the team a version-controllable starting point. However, this snapshot cannot recover full historical intent on its own: it shows what structure currently exists, not who created it, why it was created, which incremental changes were applied over time, or how data was transformed along the way.

Distinguish between these goals:

| Goal | Question | Appropriate Tool/Process |
|---|---|---|
| Record current schema | What objects currently exist in the database? | **`generate-changelog`** |
| Compare two databases/schemas | Where does target differ from reference? | **`diff`** or an appropriate comparison tool |
| Generate migrations from differences | What changes are needed to make target match reference? | **`diff-changelog`** |
| Bring an existing database into Liquibase history | How do we mark the existing baseline schema without re-running DDL? | Review baseline, then use **`changelog-sync`** appropriately |
| Manage historical data | How should legacy data be normalized or transformed? | Separate, verified data migration changesets/jobs |

Never mistake **`generate-changelog`** for a command that automatically applies migrations. It reads database metadata and writes a changelog file; the team must still review, test, and decide how to incorporate the output into deployment history.

## 2. How `generate-changelog` Works Conceptually

At a conceptual level, the command performs these steps:

1. Connects to the target database using the configured JDBC URL and credentials.
2. Uses database metadata/snapshots to discover schemas and objects recognizable by Liquibase and the database implementation.
3. Translates the discovered structure into corresponding change types/changesets in the changelog.
4. Writes the output to a file at the specified format and path.
5. Does not automatically apply the generated changesets to the inspected database.

The output can describe objects such as tables, columns, primary keys, foreign keys, unique constraints, indexes, sequences, or views depending on the DBMS, Liquibase version, access permissions, extensions, and object types. Support is uneven: triggers, stored procedures, packages, grants/permissions, synonyms, materialized views, partitioning, database-specific options, or specialized metadata may require separate handling.

**A snapshot is not a change history.** For example, if a database currently has column **`status VARCHAR(30) NOT NULL DEFAULT 'NEW'`**, `generate-changelog` can describe the column with its current attributes, but it cannot automatically tell whether it used to be nullable, previously had another default, or how existing data was migrated.

Nor can the tool infer the business meaning of table or column names. A **`legacy_code`** column might still be read by an external application; seeing it in a snapshot does not prove it can be safely dropped or renamed.

## 3. Preparing Before Running

### 3.1. Choosing a Representative Source Database

Identify which database will serve as the **baseline source**. You might choose production as reflecting the canonical schema, or a verified production copy. Do not pick a dev environment that has been manually altered and assume every other environment matches it.

If multiple environments exist, compare them beforehand to detect drift:

- Which schema is canonical?
- Are there tables/columns existing in only one environment?
- Are constraints/indexes missing or named differently?
- Are there objects created by DBAs outside the process?
- Are there differences caused by DBMS versions or extensions?

If schemas differ across environments, do not arbitrarily generate a separate baseline per environment and call them the same version. Identify the drift, its root cause, and a standardization plan.

### 3.2. Using Read-Only Privileges When Possible

`generate-changelog` primarily needs to read database metadata and catalogs. The connecting account should have the metadata read permissions required across the surveyed schemas. Whenever possible, use a **read-only** account for the snapshot step to reduce the risk of accidental writes on the legacy database.

This account needs sufficient privileges to see every object intended for the baseline. With insufficient privileges, the output may be incomplete even though the command exits cleanly. Verify access permissions per schema/owner and cross-check the output against the database inventory.

### 3.3. Defining Schemas and Scope

Clearly establish the database/catalog and default schema; which application schemas must be managed; which system or tool schemas must be excluded; whether object names, `schemaName`, `catalogName`, and tablespaces must be preserved; and which objects are owned by external systems and excluded from the baseline.

Scope selection directly impacts snapshot content. Missing a schema means the generated changelog cannot be considered a complete description of the database.

### 3.4. Recording Tool and DBMS Versions

Record the Liquibase version, edition/license, JDBC driver, DBMS, and DBMS version. Snapshots from two different tool versions or two different DBMS versions can produce different outputs, especially for vendor-specific metadata.

## 4. Running `generate-changelog` via CLI

General syntax:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/appdb" \
  --username="liquibase_reader" \
  --changelog-file="db/changelog/baseline/db.changelog.yaml" \
  generate-changelog
~~~

This example uses PostgreSQL for illustration. Replace the URL, schema, user, and path with real configuration. Never place passwords directly in CLI commands inside shell history, CI logs, or documentation. Use a project-approved configuration/secret mechanism such as a protected defaults file, environment variables, or a secret manager.

Alternatively, configure parameters in a defaults file and invoke:

~~~bash
liquibase --defaults-file=liquibase.properties \
  --changelog-file=db/changelog/baseline/db.changelog.yaml \
  generate-changelog
~~~

Do not commit defaults files if they contain credentials. You can store a secret-free template and supply real credentials via environment secrets.

**The output changelog path must be explicit and reside inside the project repository.** Before running, ensure the target file does not already hold content that must be kept. If your CLI version offers an overwrite option, use it only after verifying the exact target path and keeping a backup; never let a generation run accidentally overwrite a reviewed or released baseline.

Command names and flags can vary across Liquibase versions. Always verify:

~~~bash
liquibase --version
liquibase --help
~~~

If Liquibase runs inside a container or build tool, check the exact binary/JAR the pipeline will execute, not just the version installed on a developer workstation.

## 5. The Generated Output Is a Draft Requiring Review

An auto-generated changelog often contains many changesets, with IDs, authors, and ordering derived from the snapshot. Never commit it immediately without reading its contents.

Items to review:

1. **Correct scope**: all desired schemas/objects are present, without system objects or objects outside your ownership.
2. **Accurate names and data types**: check column types, lengths, precision, scale, defaults, and nullability.
3. **Accurate constraints**: primary keys, unique constraints, foreign keys, check constraints, and dependency order.
4. **Accurate indexes**: names, columns, column order, uniqueness, and special predicates/options.
5. **Accurate views and SQL**: view queries have complete definitions, schema qualification, and dependencies.
6. **Accurate DBMS-specific objects**: sequences, triggers, procedures, partitions, synonyms, tablespaces, permissions, or extensions.
7. **No duplicate or missing objects**: cross-check against database catalogs and administration tools.
8. **Runnable on an empty database**: the baseline changelog must recreate a structure equivalent to the source in a test environment.

Some outputs may contain hard-to-read changesets or repetitive metadata. You may standardize IDs, authors, comments, split files, or reorder changesets **before the baseline is recorded in history**. Once changesets have been deployed and recorded in `DATABASECHANGELOG`, never arbitrarily alter IDs, authors, content, or paths, as doing so changes identifiers and checksums.

### Example of a Generated or Standardized Changelog Excerpt

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "baseline-001-create-customer"
      author: "platform"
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
                  name: full_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(30)
                  defaultValue: NEW
                  constraints:
                    nullable: false

  - changeSet:
      id: "baseline-002-create-sales-order"
      author: "platform"
      changes:
        - createTable:
            tableName: sales_order
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false

  - changeSet:
      id: "baseline-003-fk-sales-order-customer"
      author: "platform"
      changes:
        - addForeignKeyConstraint:
            baseTableName: sales_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_sales_order_customer
~~~

This is a **structural illustration**, not verified output from a specific Liquibase version. Actual output may differ in how constraints, IDs, authors, `schemaName`, defaults, and ordering are represented. Do not copy this example over snapshot results without verifying against the database catalog.

## 6. Choosing Output Format and Organizing Files

Liquibase supports multiple changelog formats such as XML, YAML, JSON, and formatted SQL depending on command and version. Use a format supported by the project's runtime and keep it consistent across the repository.

A maintainable layout:

~~~text
db/
└── changelog/
    ├── db.changelog-master.yaml
    ├── baseline/
    │   └── db.changelog-baseline.yaml
    ├── changes/
    │   ├── 2026/
    │   │   ├── 001-add-customer-region.yaml
    │   │   └── 002-create-audit-table.yaml
    └── data/
        └── reference-data.yaml
~~~

The master changelog can include the baseline first, followed by new changes:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/db.changelog-baseline.yaml
      relativeToChangelogFile: true
  - includeAll:
      path: changes
      relativeToChangelogFile: true
~~~

Verify this example against your actual Liquibase version and directory layout. **The changelog path is part of a changeset's identity** in history; keep its location stable or use `logicalFilePath` intentionally before deployment. Renaming or moving files post-baseline can cause Liquibase to treat changesets as distinct from historical records if logical paths are not managed properly.

Do not point `includeAll` at a directory holding both baseline files and experimental exports. If using `includeAll`, ensure every file in the folder is controlled and ordering follows your Liquibase version's rules.

## 7. How `generate-changelog` Differs from `diff` and `diff-changelog`

### 7.1. `generate-changelog`: Capturing Current State

Reads a single database and generates a changelog describing recognized objects. It answers:

> "What does the current schema of this database consist of?"

This is the natural choice when beginning adoption of a legacy database with no existing Liquibase baseline.

### 7.2. `diff`: Comparing Reference and Target

**`diff`** compares two databases/schemas in reference and target roles and reports detected differences. It answers:

> "Where do these two schema states differ?"

Make sure the reference/target direction and connections are set properly. Reversing them flips which objects are reported as "missing" versus "unexpected."

### 7.3. `diff-changelog`: Generating Migrations from Differences

**`diff-changelog`** uses comparison results to generate a changelog representing the changes needed to bring one side closer to the reference according to the command's direction. It answers:

> "Which changesets should be generated to express the differences between these two states?"

Its output is also a draft requiring review. Never run `diff-changelog` against production and automatically run `update` without inspecting the SQL and data impact.

| Criterion | `generate-changelog` | `diff` | `diff-changelog` |
|---|---|---|---|
| Primary input source | One database | Reference and target | Reference and target |
| Output | Changelog describing current schema | Difference report | Changelog describing changes from differences |
| Common use case | Creating a baseline for a legacy DB | Detecting drift | Generating a migration draft |
| Applies DDL automatically? | No | No | No |
| Needs review? | Yes | Yes | Yes, especially before `update` |

For legacy database adoption, `generate-changelog` is typically the first step. Once a baseline is established and you need to verify whether environments have drifted, `diff` or an appropriate schema comparison tool can be helpful.

## 8. Object Scope and Snapshot Limitations

Never assume `generate-changelog` covers every database feature. Output depends on the DBMS and database version; Liquibase core version, edition, and license; the JDBC driver; extensions or additional snapshot generators; the user's metadata read permissions; specified schemas/catalogs; object types; and introspection capabilities of the database implementation.

Objects that commonly require separate verification:

| Object Type | What to Review |
|---|---|
| Table/column | Data types, identities, generated columns, defaults, nullability |
| Primary key/unique | Names, columns, order, constraint ownership |
| Foreign key | Referenced table/columns, `onDelete`/`onUpdate`, deferrability |
| Index | Columns, order, uniqueness, expression/partial indexes |
| View/materialized view | SQL definition, dependencies, refresh behavior |
| Sequence | Start/increment/cache, column ownership |
| Trigger | Timing, events, invoked function, SQL body |
| Procedure/function/package | Body, delimiter, language, dependencies, and permissions |
| Grant/role/permission | Principal, privilege, default privileges |
| Partition/table options | Partition structure, storage, engine-specific metadata |
| Synonym/type/domain | Snapshot support and changelog representation per DBMS |

If an object is missing from the generated output, do not assume it does not exist. Cross-check against database catalogs, admin scripts, and DBMS documentation. Custom SQL or extensions may be needed for specialized objects.

### 8.1. A Schema Snapshot Is Not a Data Migration

`generate-changelog` is primarily used to describe schema structure. **Never treat the generated baseline file as a copy of all data rows or data transformation history.** If you need to adopt reference data, seed data, or transform legacy rows, design a dedicated step using `loadData`, `insert`/`update` changesets, or a verified backfill job.

For example, a snapshot may represent a **`country`** table with `id`/`code`/`name` columns, but it cannot determine which currency/country dataset is the business standard. If the team needs Liquibase to manage reference data, use `loadData`, `insert`, or a versioned data-loading workflow. Before deploying, check natural keys, duplicate data, dependency ordering, and idempotent re-run behavior.

Do not dump millions of transactional rows into the baseline changelog just so "Liquibase knows they exist." Doing so bloats artifacts, increases data exposure risk, and complicates multi-environment deployments.

## 9. Bringing an Existing Database Under Management: Baseline and `changelog-sync`

This is the most error-prone step during legacy database adoption.

After `generate-changelog`, the changelog describes objects **that already exist**. If you connect to that same database and run **`update`**, Liquibase sees those baseline changesets are absent from `DATABASECHANGELOG` and may attempt to run `CREATE TABLE`/`ADD CONSTRAINT` again. This usually causes "already exists" errors or unintended modifications.

### Path A — Empty Database: Executing the Baseline

For a brand-new database with no application objects yet, run:

~~~bash
liquibase --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml update
~~~

Liquibase executes the baseline changesets to construct the schema. This is a vital test: can the changelog generated from the legacy DB actually recreate the desired structure on an empty database?

### Path B — Legacy Database with Existing Schema: Syncing History

For a database that already has the exact structure described by the baseline, use **`changelog-sync`** to mark unrecorded changesets as executed **without running their DDL/DML changes**:

~~~bash
liquibase --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml changelog-sync
~~~

Verify the exact syntax and capabilities of your Liquibase version. You can preview the SQL using **`changelog-sync-sql`** if your version provides it:

~~~bash
liquibase --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml changelog-sync-sql
~~~

**`changelog-sync` does not modify the schema to match the changelog.** It only synchronizes history: recording changesets as having run. If the baseline specifies column A as `NOT NULL` while the live database still has it nullable, syncing leads Liquibase to believe the baseline is complete even though the schema is wrong. Therefore, **sync only after proving the live schema matches the baseline**.

### Separating the Baseline from New Changes

A controllable workflow:

1. Generate the baseline changelog from the source database.
2. Review and standardize the baseline.
3. Test `update` of the baseline on an empty database, comparing the resulting schema with the legacy database.
4. On each legacy database verified to match, run `changelog-sync` with the baseline only.
5. Keep the baseline immutable and include it in the master changelog.
6. Put new changes into new changesets after the baseline.
7. Fresh databases running `update` will execute the baseline followed by new changes; synced legacy databases will execute only the new changes.

**Never run `changelog-sync` on a master changelog that also contains undeployed new changesets.** The command may mark those new changes as already run even though their DDL was never applied. If using a master file, bound the scope strictly using a mechanism supported and verified for your version; a cleaner approach is using a standalone baseline file during sync.

## 10. Example of Adopting a Legacy Database

Suppose database **`appdb`** already has schema **`app`** containing tables `customer`, `sales_order`, and `payment`, with no Liquibase `DATABASECHANGELOG`.

### Step 1 — Capture the Schema

Connect using a user with metadata read privileges and run `generate-changelog` into the baseline file:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/appdb" \
  --username="liquibase_reader" \
  --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml \
  generate-changelog
~~~

Do not pass passwords in the command. Use protected secrets/configuration. Verify the generated changelog accurately describes the `app` schema without pulling in non-application schemas.

### Step 2 — Review and Test-Build on Empty

Create an empty test database on the same DBMS/version, then run:

~~~bash
liquibase \
  --url="jdbc:postgresql://test-host:5432/appdb_empty" \
  --username="migration_user" \
  --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml \
  update
~~~

After `update`, compare the new schema catalog against the legacy database. Verify tables, columns, PK/FKs, indexes, sequences, views, and specialized objects. If the baseline fails to recreate a critical object, add supporting migrations/SQL before considering the baseline complete.

### Step 3 — Verify the Legacy Database

On the legacy database, verify whether the actual schema matches the reviewed changelog. Use DBMS catalogs, schema comparison tools, or appropriate snapshot/diff commands. Check data types, defaults, constraints, indexes, and specialized objects—not just table names.

If discrepancies exist, classify them:

- **Unwanted drift**: fix the environment or add a migration to align with the standard.
- **Intentional differences**: explicitly document environment conditions or branch changes by DBMS.
- **Objects missed by snapshot**: supplement with SQL/extensions and verify separately.
- **Data differences**: address via data migration workflows rather than altering the schema baseline to hide the issue.

### Step 4 — Sync Baseline History

Only once the schemas match, run:

~~~bash
liquibase \
  --url="jdbc:postgresql://db-host:5432/appdb" \
  --username="migration_user" \
  --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml \
  changelog-sync
~~~

The command does not recreate tables. It records the baseline changesets in `DATABASECHANGELOG`. Before running on a live environment, review `changelog-sync-sql` if available, check changeset scope, access permissions, and the recovery plan.

### Step 5 — Add New Changes in Separate Changesets

Post-baseline, a new requirement such as adding a **`region`** column is expressed as a new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-add-customer-region"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region
                  type: VARCHAR(40)
~~~

On the legacy database with the synced baseline, only the new changeset executes. On a fresh database, `update` runs the baseline followed by the new changeset. Test both paths to prove equivalent final states.

## 11. Managing Multiple Environments After Creating a Baseline

Suppose you have development, staging, and production, all intended to be governed by one baseline changelog.

Do not generate independent baselines from each environment and label them as the same release without comparing. If development has a debug column or production is missing an index, three baseline files will describe three different schemas and their histories will be hard to reconcile.

One approach:

| Environment | Pre-Check | Baseline Action |
|---|---|---|
| Development | Compare against canonical schema; identify experimental objects | Standardize or remove out-of-scope objects, then sync |
| Staging | Verify equivalence to release schema | Sync baseline after review |
| Production | Thoroughly verify schema, permissions, specialized objects, and backups | Run sync within an approved change window |
| New database | Confirm no application objects exist yet | Run baseline `update` |

If production has an essential difference, do not mask it with a synced baseline changeset without explanation. You may need a dedicated migration branch, preconditions, or DBMS/context/label-scoped changesets; every difference must have a reason and evidence.

Once the baseline is recorded, **never edit the baseline to reflect a new schema**. Subsequent changes must be recorded as new changesets to preserve history and checksums. If you are forced to revise the baseline before any environment has synced, align on the initial baseline version and re-test everything.

## 12. Naming, Identifiers, and Checksums for the Baseline

Liquibase identifies changesets by the combination of ID, author, and changelog path (`logicalFilePath` can be used to manage logical paths). Auto-generated snapshots may create IDs/authors that do not fit organizational conventions. Standardize them **before the baseline is applied**:

- Meaningful IDs or a traceable naming convention.
- Authors reflecting the migration-owning team rather than an individual's local machine account.
- Stable changelog paths within the repository.
- Clear schema/table/constraint/index names, preserving existing names where they form an active contract.
- Specialized objects separated or commented so reviewers understand why they exist.
- A dedicated commit/tag for the baseline showing which state the snapshot came from.

When baseline changesets are synced via `changelog-sync` or applied via `update` into `DATABASECHANGELOG`, Liquibase stores a checksum for each recorded definition. Editing the content, ID, author, or path afterward can change the identifier/checksum and cause already-synced environments to stop matching.

Therefore, treat the baseline as an **immutable milestone once entered into history**. If a missing object is discovered after syncing, add a new changeset for that object or execute a controlled history reconciliation plan; do not arbitrarily edit the old baseline or run `clear-checksums` to paper over errors.

## 13. Does `generate-changelog` Generate Rollbacks?

A changelog generated from an existing schema generally describes how to **create** existing objects. That does not mean an auto-generated rollback is always a safe way to return to the pre-adoption state.

For example, the baseline has `createTable` `customer`; its rollback would likely be `dropTable` `customer`. On a legacy database holding real customer data, that rollback would wipe the entire table. Therefore:

- **New database**: rolling back the baseline may be acceptable to clean a test environment if dropping all objects is intended.
- **Legacy database with synced baseline**: never roll back the baseline as an "undo adoption" operation. `changelog-sync` only wrote history, while the schema and data existed beforehand; `dropTable` will destroy live data.
- **New releases post-baseline**: rolling back new changesets requires evaluating impact and dependency order separately; never roll back into the baseline without an explicit destructive plan.
- **Incident recovery**: backup/PITR and roll-forward are often safer than dropping/recreating schemas.

A baseline is a description of initial state, not a recoverable data snapshot. Maintain independent backups and disaster recovery plans.

## 14. Reference Data and Business Data During Adoption

A schema snapshot does not solve the full data story:

- **Business data** such as customers, invoices, and payments must be preserved; never put them at risk of a destructive baseline rollback.
- **Reference data** such as country codes, currencies, or statuses may require versioning, but you must establish the canonical source and update policy.
- **Configuration data** may vary by environment; never put secrets or environment-specific endpoints into changelogs.
- **Historical data** may require normalization or transformation; use dedicated DML jobs/changesets with preconditions, checkpoints, auditing, and recovery plans.

For example, a **`currency`** table exists with ISO codes. `generate-changelog` can describe the table structure and constraints, but it cannot decide which currency dataset is the business standard. If the team wants Liquibase to manage reference data, use `loadData`, `insert`, or a versioned data-loading process. Before deploying, verify natural keys, duplicates, dependency order, and re-run behavior.

Do not dump millions of transactional rows into the baseline changelog just so "Liquibase knows they exist." It bloats artifacts, increases data leak risk, and hampers deployment across environments.

## 15. Preconditions and Protective Checks When Applying the Baseline

Once the baseline is synced, new changesets can use preconditions to verify expected state. For instance, a migration adding a column only runs if the table exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-add-customer-region"
      author: "platform"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region
                  type: VARCHAR(40)
~~~

Preconditions help catch missing dependencies or accidental connections to the wrong database, but they do not replace comprehensive schema verification. If you use **`MARK_RAN`**, Liquibase may record a changeset without executing its change; use it only when the target state genuinely already exists and has been verified. Otherwise, history may claim a change is deployed while the object is still missing.

On a legacy database with drift, do not use preconditions to silently "skip past" discrepancies. Classify the root cause and decide on an explicit corrective or standardizing changeset.

## 16. Verifying the Baseline with `validate`, `status`, `update-sql`, and `diff`

~~~bash
liquibase --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml validate
liquibase --changelog-file=db/changelog/baseline/db.changelog-baseline.yaml status --verbose
~~~

- **`validate`** checks changelog structure and validation rules supported by your version.
- **`status --verbose`** shows which changesets Liquibase considers undeployed on the connected database.
- On an empty database, **`update-sql`** previews the SQL planned to construct the baseline.
- On a legacy database, **`changelog-sync-sql`** (if available) previews the SQL/metadata used to sync history instead of recreating the schema.
- **`diff`** or an appropriate comparison tool verifies schema state between the source database and a database built from the baseline.

Commands must target the right connection and file. Do not use `validate` passing on an empty database as proof that the legacy database matches. Do not treat `status` on a synced database as proof that every object is accurate if the baseline was never reconciled.

Thorough verification has three parts:

1. **Legacy source**: existing catalogs/schemas were captured and reviewed.
2. **Fresh database**: baseline `update` builds an equivalent schema.
3. **Legacy database**: `changelog-sync` marks history only after schemas match, and subsequent new changesets run cleanly.

## 17. Integrating with Spring Boot and CI/CD

Once the baseline is committed to the repository, a Spring Boot application can use the master changelog:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

However, distinguish between **two types of databases**:

- New database: Liquibase runs `update`, executes the baseline to create the schema, and then runs new changesets.
- Legacy database: before letting the application run `update` automatically, the baseline must be synced into `DATABASECHANGELOG` via a controlled process. Otherwise, the application may try to re-run `CREATE TABLE` on existing objects.

Do not let individual application instances handle initial baseline adoption on startup without an orchestration plan. Use a dedicated migration job in CI/CD to verify connectivity, sync the baseline on legacy databases, and only then enable normal `update` flows for future releases.

A pipeline might include:

1. Packaging the baseline and master changelog in an artifact tied to a specific commit.
2. Running `validate` and confirming the output files were reviewed.
3. On a fresh database, testing baseline `update` and comparing the schema.
4. On a legacy database copy, verifying the schema and testing `changelog-sync`.
5. Inspecting `DATABASECHANGELOG` post-sync: baseline changesets are recorded, with no DDL recreating objects.
6. Running new changesets on the copy to verify the post-baseline upgrade path.
7. Deploying environment by environment, archiving logs, Liquibase version, and schema evidence.
8. Once the baseline is stable, adding only new changesets for future modifications.

The pipeline must clearly separate **`generate`**, **`review`**, **`sync`**, and **`update`**. Never automatically generate a fresh changelog from production on every deploy and run it immediately; doing so makes artifacts mutate with environment state and breaks reproducibility.

## 18. Common Errors When Adopting a Legacy Database

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Changelog missing tables/columns | User lacks metadata read privileges, wrong schema, or object unsupported by snapshot | Check permissions, schema/catalog, DBMS, and object support |
| Changelog includes system objects | Snapshot scope too broad | Restrict schemas/objects; review and remove out-of-scope items |
| `update` on legacy database reports "already exists" | Baseline not synced; Liquibase treats changesets as pending | Verify schema, then run scoped `changelog-sync` |
| `changelog-sync` finished yet objects are missing | Synced despite schema mismatch or `MARK_RAN` precondition | Compare catalogs, add corrective changesets; never blindly edit history |
| Newly built database differs from legacy | Snapshot missed objects, vendor-specific DDL, or dependency ordering | Test on the same DBMS; supplement with SQL/extensions |
| Staging works, production differs | Schema drift, different versions/drivers/permissions | Compare environments individually and standardize the baseline |
| Changelog generates too many hard-to-review changesets | Large snapshot, auto-generated object names/IDs | Split files by group and standardize before syncing |
| New changesets appear after renaming files | Filename path is part of identity | Keep paths stable or use `logicalFilePath` intentionally |
| Baseline rollback risks wiping data | Rollback of `createTable` is typically `dropTable` | Never roll back baseline on legacy; use backups/restore or another plan |
| Reference data is missing | Schema snapshot does not represent data migrations | Manage data separately via changesets/jobs |
| Incomplete views/procedures | DBMS/extension/snapshot missed full definition | Check catalogs and add tested SQL |
| Checksum mismatch after editing baseline | Changeset already synced/deployed was modified | Preserve history, create a new changeset, and investigate checksums |

## 19. Review Checklist Before Accepting a Baseline

Before committing the generated changelog to the repository and syncing history:

- Selected the right representative source database and identified the canonical schema?
- Recorded Liquibase version, edition, JDBC driver, and DBMS/version?
- Connection user has full metadata read permissions across all schemas to manage?
- Snapshot scope excludes system schemas and out-of-scope objects?
- Reviewed tables, columns, types, defaults, nullability, PK, FK, unique, check, and indexes?
- Verified views, sequences, triggers, procedures, and DBMS-specific objects?
- Identified objects unsupported or incompletely generated by snapshots?
- Separated the schema baseline from business data and reference data?
- Changelog has stable IDs/authors/filenames prior to recording history?
- An empty database builds the schema from the baseline and matches the source?
- The legacy database is proven to match the baseline before `changelog-sync`?
- `changelog-sync` runs only on the baseline without accidentally marking new changesets as deployed?
- Checked `DATABASECHANGELOG` post-sync and confirmed no DDL re-executed?
- Separate plan exists for drift across dev/staging/production?
- Baseline is kept immutable once entered into history?
- Understood that baseline rollback can destroy data and is not a routine undo operation?
- Pipeline clearly separates generate, review, sync, `update`, and post-deployment verification?

**Conclusion:** **`generate-changelog`** is a useful starting point for adopting a legacy database by creating a draft changelog from the current schema. Its output must be reviewed and verified on both fresh and existing databases. On a legacy database, once the schema is proven to match the baseline, **`changelog-sync`** records baseline changesets without re-running DDL; subsequent changes are then managed via new changesets. Keeping the baseline stable, managing data separately, checking environment drift, and understanding rollback risks let you bring Liquibase into an existing system without disrupting live data or operational history.
