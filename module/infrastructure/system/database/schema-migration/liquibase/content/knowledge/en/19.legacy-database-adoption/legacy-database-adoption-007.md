# Verifying the Same Changelog on an Empty Database

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Legacy Database Adoption** chapter, running the exact same changelog on an empty database is a critical test proving the project can build a fresh database from scratch using managed migration history.

A system may run stably on an old database yet fail on a fresh install because the changelog misses an initialization step, orders includes incorrectly, fails to seed reference data, uses preconditions assuming objects already exist, or omits a change that was only applied manually. Verifying on an empty database uncovers these gaps before onboarding new customers, spinning up test environments, recovering systems, or migrating to a new database.

**Lesson objective:** use the exact managed root changelog and artifact to build a clean database, verify every required changeset executes in order, cross-check final schema and data, and confirm a second `update` produces no unintended changes.

## 1. What Is an Empty Database?

In Liquibase testing contexts, an **empty database** is a target database that already exists and accepts connections, yet contains no business schemas, application data tables, or migration history for the application being verified.

The database server itself does not need to be freshly installed. Distinguish:

| Concept | Meaning | Usable as a Fresh-Install Test? |
|---|---|---|
| Fresh database server | Newly installed or provisioned DBMS instance | Yes, once the target database and proper privileges are created |
| Existing database without application schema | Database/catalog exists; application schema area holds no objects | Yes, if verified cleanly empty within scope |
| Fresh application schema | Schema created with no business tables yet | Yes, if application metadata and objects have no prior history |
| Database already holding `DATABASECHANGELOG` | Liquibase has already recorded history for a root/metadata scope | No longer in initial empty state |
| Database with manually created tables | Objects exist outside Liquibase history | Not a pure fresh database; requires separate adoption/drift testing |
| Reused test database | May retain data, sequences, views, or locks from prior runs | Use only after verifying and safely resetting |

Liquibase typically needs an already-created database/catalog and an account authorized to connect. Depending on architecture, the application schema may be provisioned by DBAs or created within a migration. **Never assume Liquibase creates the database server or catalog automatically** just because the changelog contains `createTable`.

### 1.1. Liquibase Metadata Is Not the Business Schema

On its first `update`, Liquibase manages two metadata tables:

- **`DATABASECHANGELOG`:** stores history of recorded changesets.
- **`DATABASECHANGELOGLOCK`:** coordinates locks so multiple processes do not concurrently update the same metadata.

Therefore, after the first `update`, the database is no longer "completely empty": those two management tables may have been created. What must be verified is that **the business schema and data were constructed from the changelog**, while metadata accurately reflects history.

If metadata resides in a separate schema via `liquibaseSchemaName`, that schema must already exist or be prepared by provisioning procedures. The migration account must have privileges to create and operate on metadata tables.

### 1.2. Confirming Empty Scope Before Running

Before invoking Liquibase, verify:

1. Target database/catalog and schema match the test environment.
2. No leftover business tables, views, sequences, triggers, or constraints remain from prior runs.
3. No `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` exists for the same metadata configuration.
4. No other migration process is currently running against the database.
5. The test account is a migration account dedicated to the test database.
6. No production or real personal data exists in the database.
7. The test database can be dropped and recreated via authorized procedures if a migration fails mid-way.

Do not check just one table. A schema might lack the `orders` table yet still retain sequences, functions, or views left over from an earlier attempt.

## 2. Why Verify the Same Changelog on an Empty Database?

A changelog has two related but distinct responsibilities:

- **Upgrading a database with history:** applying only unrecorded changesets.
- **Building a fresh database:** applying all selected changesets per configuration, from initial state to current state.

A project may succeed at the first yet fail at the second if earlier changes were never captured in the changelog or were applied only manually.

Common root causes:

- Foundational tables were created manually early on with no corresponding changeset.
- A reference-data insert changeset relies on a table the changelog never creates.
- A child changelog file is missing from root includes.
- Changeset ordering breaks dependencies across tables, foreign keys, views, and triggers.
- A precondition uses `MARK_RAN` assuming an object exists; on an empty database, creation SQL is skipped.
- A `sqlFile` was never packaged into the artifact.
- A changeset gated by a context/label was not supplied in the fresh-install command.
- DBMS-specific SQL differs from the test engine.
- A sequence or identity was assumed to already exist.
- Initial data was loaded outside Liquibase and omitted from the fresh-build workflow.

**A fresh-install test verifies completeness of migration history.** It complements upgrade-path testing on legacy databases; it does not replace upgrade, rollback, or production-data testing.

## 3. Using One Single Root Changelog for Every Build

A root changelog normally loads child files in dependency order. Illustrative structure:

~~~text
db/changelog/
  db.changelog-master.yaml
  schema/
    001-create-reference-tables.yaml
    002-create-customers.yaml
    003-create-orders.yaml
    004-add-order-constraints.yaml
  data/
    010-seed-reference-data.yaml
  objects/
    020-create-views.yaml
    021-create-functions.yaml
~~~

Root changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/schema/001-create-reference-tables.yaml
  - include:
      file: db/changelog/schema/002-create-customers.yaml
  - include:
      file: db/changelog/schema/003-create-orders.yaml
  - include:
      file: db/changelog/schema/004-add-order-constraints.yaml
  - include:
      file: db/changelog/data/010-seed-reference-data.yaml
  - include:
      file: db/changelog/objects/020-create-views.yaml
  - include:
      file: db/changelog/objects/021-create-functions.yaml
~~~

This illustrates a project with multiple object groups. Paths must match actual resource locations and how Liquibase resolves relative paths. Do not split files solely to have many files; what matters is that the root changelog loads all needed changesets in an explainable order.

### 3.1. Include Order Is Part of the Design

Examples:

- The `customer` table must exist before `orders` adds a foreign key referencing `customer`.
- Status lookup tables must exist before seeding reference data.
- Tables and columns must exist before creating dependent views/indexes/triggers.
- Sequences must exist before a column uses a sequence as its default.
- Functions must exist before triggers invoke them.

Do not rely on ambiguous filesystem ordering with `includeAll`. When order matters, use explicit `include` entries or naming/ordering conventions verified on your Liquibase version.

### 3.2. Keeping Logical Identifiers Stable

Liquibase identifies changesets using `id`, `author`, and the changelog path used as identity, adjustable with `logicalFilePath` when needed. The exact same root changelog should be used consistently across fresh installs and upgrade paths.

Do not rename files, move directories, or alter changeset IDs just to test a fresh install. If file layout must be refactored, treat history identity as a separate change verified on already-deployed databases.

## 4. Separating Application Schema from Metadata Schema

In multi-schema environments, distinguish:

| Parameter / Concept | Scope |
|---|---|
| `defaultSchemaName` | Default schema for application objects created by the changelog when unspecified |
| `liquibaseSchemaName` | Schema holding `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` |
| `liquibaseCatalogName` | Catalog holding metadata tables when supported by DBMS and config |
| `schemaName` in change types | Explicit schema of the object being created or altered |

Example:

~~~properties
defaultSchemaName=app
liquibaseSchemaName=platform_meta
~~~

In this example, business tables are created in schema `app` by default; both history management tables live in `platform_meta`. Schema `platform_meta` may be pre-provisioned by DBAs. The migration account needs appropriate privileges in both scopes.

Do not treat an empty database as an excuse to skip provisioning. If the metadata schema does not exist and Liquibase lacks privileges to create schemas, the first `update` can fail before any business changeset executes.

## 5. Minimal Changelog Example That Builds from Scratch

The example below creates `customer` and `orders` tables, then adds reference data. It illustrates dependency ordering and single-run changeset organization.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fresh-001-create-customer
      author: database-team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_code
                  type: VARCHAR(40)
                  constraints:
                    nullable: false
                    unique: true
              - column:
                  name: display_name
                  type: VARCHAR(160)
                  constraints:
                    nullable: false

  - changeSet:
      id: fresh-002-create-orders
      author: database-team
      changes:
        - createTable:
            tableName: orders
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: NEW
        - addForeignKeyConstraint:
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_orders_customer

  - changeSet:
      id: fresh-003-seed-order-status
      author: database-team
      changes:
        - createTable:
            tableName: order_status
            columns:
              - column:
                  name: code
                  type: VARCHAR(20)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: description
                  type: VARCHAR(120)
                  constraints:
                    nullable: false
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: NEW
              - column:
                  name: description
                  value: Newly created
        - insert:
            tableName: order_status
            columns:
              - column:
                  name: code
                  value: PAID
              - column:
                  name: description
                  value: Payment confirmed
~~~

This is an educational example; a real project may split `order_status` into a table-creation changeset and a seed changeset for independent management. Verify `autoIncrement` SQL on the target DBMS, compatible foreign key data types, constraint names, and actual schemas.

### 5.1. Reference Data Must Be Built Alongside Schema

If the application requires status codes `NEW` and `PAID`, the fresh-install test must confirm they exist after `update`. Having the `order_status` table without required rows may still let the app boot yet fail during business operations.

Production reference data must be managed in the shared changelog. Test-only fixture data belongs in a separate test root and must never be included in the production root.

### 5.2. Test Fixtures Are Not Part of a Production Fresh Install

Do not add fake customers, demo accounts, or simulated orders into the shared root changelog if they must not appear in production. When fixtures are needed for integration tests, manage them via a separate test changelog or test setup tool using synthetic data and isolated databases.

## 6. Preparing an Empty Test Database

A fresh test database must be provisioned via infrastructure or DBA workflows. Illustrative configuration summary:

~~~text
DBMS: PostgreSQL
Database: commerce_fresh_test
Application schema: app
Liquibase metadata schema: platform_meta
Migration user: commerce_test_migrator
Runtime user: commerce_test_runtime
Root changelog: db/changelog/db.changelog-master.yaml
~~~

The names above are examples only. Never expose real passwords in command lines, source control, or reports.

Before running, verify:

- The database/catalog exists and accepts connections.
- Schema `app` is pre-created or the migration role has permission to create it per design.
- Schema `platform_meta` is prepared if used separately.
- No leftover business tables, sequences, views, functions, or triggers exist.
- No `DATABASECHANGELOG`/`LOCK` exists from a prior run.
- The migration user has privileges to create and alter required objects.
- The runtime user has the least privileges needed post-migration.
- URL and credentials belong to the test database, not staging or production.
- DBMS and version match the target environment this test represents.

### 6.1. Separating Migration and Runtime Privileges

The migration account normally needs DDL and DML privileges on the application schema, plus privileges on metadata tables. The runtime account usually needs only `SELECT`/`INSERT`/`UPDATE`/`DELETE` per application functionality.

Do not use a full-privilege DBA account across every pipeline unnecessarily. A fresh-install test that passes as DBA yet fails under the production migration role has not met operational requirements.

## 7. First Run: `validate`, `status`, `update-sql`, and `update`

With the CLI configured for the right URL, credentials, changelog, and filters, the standard command sequence is:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Each command serves a distinct purpose:

| Command | Purpose | Expected Outcome on Empty Database |
|---|---|---|
| `validate` | Checks changelog structure and related validation rules | No parse/validation errors |
| `status --verbose` | Lists selected pending changesets | Lists all changesets applicable to current config |
| `update-sql` | Previews planned SQL | DDL/DML in expected order targeting the right schema |
| `update` | Executes migrations | Selected changesets run in order |
| `history` | Displays recorded history | Corresponding records appear after `update` |

Never treat `validate` succeeding as proof the SQL will execute cleanly. Nor treat `update-sql` as an executed migration. A fresh-install test completes only after `update` actually runs on the test database and postconditions are verified.

### 7.1. Empty `status` on a Fresh Database Is a Signal to Investigate

With a root changelog containing multiple applicable changesets under the current config, a genuinely empty database without history should display those changesets as pending.

If `status` lists nothing when migrations are expected, check:

- Did you connect to the wrong database that already has history?
- Does the root changelog actually include the required files?
- Are contexts/labels filtering out all changesets?
- Did `dbms` filters exclude changesets for the current DBMS?
- Is the changelog path or profile pointing to a different root?
- Was a baseline or `changelogSync` accidentally run beforehand?

Never run `update` "just to see" before understanding why `status` is empty.

### 7.2. Reviewing `update-sql` Before Execution

Read the planned SQL and verify:

1. All tables/sequences/views are created completely and in order.
2. Primary keys, unique constraints, foreign keys, and indexes are present.
3. Schemas/catalogs are correct.
4. `INSERT` statements load only valid reference data.
5. No test fixtures or real data are embedded by mistake.
6. No `DROP`/`DELETE` or unplanned destructive operations appear.
7. DBMS-specific SQL targets the right engine.
8. No unresolved placeholders/properties remain.
9. Operations requiring `runInTransaction: false` are isolated and reviewed separately.

If the SQL preview diverges from the plan, stop and inspect the root changelog, filters, and properties.

## 8. Preconditions Must Fit an Empty Database

A common mistake is writing changesets for legacy databases where tables already exist. Example:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - tableExists:
      tableName: customer
~~~

If `customer` does not exist on an empty database, the precondition fails and Liquibase records the changeset as `MARK_RAN` without running table-creation SQL. History shows a record, yet the table is missing.

For fresh installs, design preconditions that match expected state:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fresh-010-create-customer
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - not:
            - tableExists:
                tableName: customer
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
                  name: display_name
                  type: VARCHAR(160)
                  constraints:
                    nullable: false
~~~

This example states: if the table already exists when the changeset expects to create it fresh, halt for investigation; if the database is clean, `not tableExists` passes and `createTable` runs. Account for default schema, `schemaName`, and DBMS metadata query privileges.

### 8.1. `HALT`, `CONTINUE`, and `MARK_RAN` Are Not Interchangeable

| `onFail` | General Behavior | Considerations on Fresh Install |
|---|---|---|
| `HALT` | Stops migration when condition fails | Appropriate when continuing would produce an invalid state |
| `CONTINUE` | Skips changeset in current `update` per Liquibase rules | Use only when skipping is intentional and handled in a later run |
| `MARK_RAN` | Records changeset as processed without running changes | Never use to hide that an object to be created does not exist |
| `WARN` | Warns and continues per rules | Use only when condition failure does not compromise correctness |

Exact behavior and placement must match your Liquibase version. For mandatory schema-creation changes, preconditions should **fail-closed**: halt if assumptions fail rather than marking as run.

### 8.2. Preconditions Do Not Replace Migration Design

If a changeset might encounter both an old database with existing tables and a fresh database without tables, handle both states explicitly:

- Fresh database needs `createTable`.
- Legacy database needs structural verification and adoption/baselining via a dedicated workflow.

Do not use a blanket `MARK_RAN` precondition to collapse both states into one without checking structure. A table existing does not prove it has the right columns, constraints, indexes, data types, or reference data.

## 9. Re-Running the Same Changelog: Verifying Stability

After the first `update`, run again:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Expectations for normal run-once changesets:

- No pending changesets remain under the same root/filters.
- `update-sql` proposes no re-execution of completed changesets.
- `update` neither recreates tables nor inserts duplicate reference data.
- History still reflects the processed changesets.
- Schema and data experience no unintended modifications.

Some changesets configured with `runOnChange` or `runAlways` are designed to re-run under specific rules. Identify them when comparing. Never assert "the second update must emit zero logs," since Liquibase still logs connections, checks, locking, or "nothing to update" messages.

### 9.1. Repeatability Does Not Mean Editing Old Changesets

To update reference data, author a new changeset or use an explicitly designed data-sync mechanism. Never edit a historical seed changeset expecting Liquibase to re-run it automatically on databases that already have history.

For test data that needs resetting, prefer a fresh test database or a dedicated fixture cleanup step. Never enable `runAlways` on non-idempotent `INSERT`s.

## 10. Verifying the Final Schema via DBMS Catalogs

After `update`, cross-check the **physical schema** against the expected model. Use catalog queries or DBMS-appropriate diff/snapshot tools.

PostgreSQL example, checking tables in schema `app`:

~~~sql
SELECT table_schema,
       table_name
FROM information_schema.tables
WHERE table_schema = 'app'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
~~~

Check columns:

~~~sql
SELECT table_name,
       column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'app'
ORDER BY table_name, ordinal_position;
~~~

Check constraints:

~~~sql
SELECT tc.table_name,
       tc.constraint_name,
       tc.constraint_type
FROM information_schema.table_constraints tc
WHERE tc.table_schema = 'app'
ORDER BY tc.table_name, tc.constraint_name;
~~~

Check indexes:

~~~sql
SELECT schemaname,
       tablename,
       indexname,
       indexdef
FROM pg_indexes
WHERE schemaname = 'app'
ORDER BY tablename, indexname;
~~~

These queries target PostgreSQL or compatible metadata. For MySQL, Oracle, SQL Server, and other DBMSs, use the corresponding system catalogs; never copy queries verbatim without verifying schema names, casing, and privileges.

### 10.1. Comparing Expected Objects vs. Actual Objects

Build an expected-object list from migration designs or reviewed artifacts:

| Object | Expected Result | Evidence |
|---|---|---|
| `customer` table | Present in schema `app` | Catalog tables |
| `orders` table | Present in schema `app` | Catalog tables |
| Primary keys | Exact `id` column | Constraint metadata |
| Foreign key `orders.customer_id` | References `customer.id` | Constraint metadata |
| Sequences/identities | Exact ID-generation mechanism | Column metadata/sequence catalog |
| Indexes | Exact names, columns, and predicates | Index catalog |
| Views/functions/triggers | Matching definitions | Object catalogs |
| Reference data | Complete business codes | Data queries |

Do not check only table counts. A table can exist while missing a foreign key, default, index, or critical column.

## 11. Verifying Initial Data and Relationships

A valid schema missing reference data can still crash the application at startup or during business operations.

Example checking reference data:

~~~sql
SELECT code, description
FROM app.order_status
ORDER BY code;
~~~

Checking orphaned foreign keys (if the DBMS does not enforce FKs or for extra verification):

~~~sql
SELECT COUNT(*) AS orphan_order_count
FROM app.orders o
LEFT JOIN app.customer c ON c.id = o.customer_id
WHERE c.id IS NULL;
~~~

Checking mandatory non-NULL data:

~~~sql
SELECT COUNT(*) AS missing_status_count
FROM app.orders
WHERE status IS NULL;
~~~

These queries illustrate postconditions. On a fresh database there may be no orders yet, so a count of 0 may be valid; interpret results relative to the expected dataset rather than assuming every table must have rows.

### 11.1. Separating Reference Data from Fixtures

Reference data needed in production should be included in the shared root changelog—for instance, approved order status codes, currencies, or default business configs.

Fixture data such as demo customers, fake orders, test emails, or test accounts belong strictly to test environments. If loaded via Liquibase, fixtures must live in a separate test root, use synthetic data, and never be included in the production root.

A production-equivalent fresh-install test must never depend on test fixtures to complete the schema.

## 12. Same Changelog, Different DBMSs: Verifying the Matrix Properly

One root changelog may contain portable change types alongside DBMS-specific SQL changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fresh-020-create-index-postgresql
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX idx_orders_open
              ON app.orders (created_at)
              WHERE status = 'OPEN';

  - changeSet:
      id: fresh-021-create-index-mysql
      author: database-team
      dbms: mysql
      changes:
        - createIndex:
            schemaName: app
            tableName: orders
            indexName: idx_orders_created
            columns:
              - column:
                  name: created_at
~~~

This illustrates two different index strategies; the two indexes do not necessarily carry identical semantics. If the application requires the same capability across multiple DBMSs, determine how to achieve equivalent invariants and test each engine.

Verify:

- Actual DBMS and version of the database.
- JDBC driver and Liquibase version.
- Which changesets `dbms` filters select.
- SQL preview on the exact engine.
- Whether DDL behavior is functionally equivalent.
- Transactions/rollbacks and post-run catalog checks.
- Whether changes skipped on another engine have corresponding replacement changesets.

**Testing with H2 does not prove PostgreSQL/MySQL/Oracle/SQL Server will succeed** if the changelog uses engine-dependent SQL or DDL. Use production-equivalent DBMSs in CI or an appropriate test matrix.

## 13. SQL Files, Functions, Triggers, and External Resources

A root changelog may reference `sqlFile`, CSV `loadData`, or other resources. Fresh-install testing must confirm every resource is actually packaged inside the deployment artifact.

`sqlFile` example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: fresh-030-create-report-view
      author: database-team
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/create_order_report_view.sql
            relativeToChangelogFile: true
            encoding: UTF-8
            splitStatements: false
~~~

If the SQL file is missing from packaging, path resolution fails, or `splitStatements`/`endDelimiter` is wrong, an old database may keep working because the object was created manually, while a fresh database will fail.

Checklist for external resources:

- Path resolves properly relative to the root changelog.
- File is packaged inside the JAR/container/artifact.
- Encoding is correct.
- File content matches the released commit.
- SQL fits the target DBMS.
- Delimiter and statement splitting are configured properly.
- Explicit rollback or forward-fix exists.
- No secrets or real data literals appear inside.

## 14. Fresh Install vs. Legacy Database Adoption

This distinction is essential in the **Legacy Database Adoption** chapter.

### 14.1. Empty Database: Must Execute Migrations

On an empty database, Liquibase must run changesets to build the schema and reference data. A normal `update` applies selected changesets according to the changelog, contexts, labels, and `dbms` filters.

### 14.2. Legacy Database: May Need Baseline/Adoption

A legacy database may already contain tables and data created before Liquibase took over. After inventorying and proving live structure corresponds to a specific changelog version, the team can apply a properly designed baseline/adoption workflow. A mechanism like **`changelogSync`** can record selected changesets as processed without executing their SQL.

Key conditions:

- Baseline only after verifying schema/data match the changelog state.
- Retain snapshot/catalog evidence, with data and constraints cross-checked.
- Distinguish genuinely executed changesets from baselined ones.
- Record the decision and milestone commit/artifact.
- Test subsequent changesets on the legacy database post-adoption.

### 14.3. Never Use `changelogSync` on an Empty Database

Running `changelogSync` on a database with no business schema yet records changesets as processed **without executing commands to create tables, columns, or indexes**. History will look baselined while the database remains empty.

Therefore:

| Database Type | Primary Strategy |
|---|---|
| Fresh/empty database | Run `update` to execute all selected changesets |
| Legacy database with matching structure | Inventory, compare, and baseline/adopt with verification |
| Partially diverged legacy database | Author repair migrations or transition plan; never baseline blindly |
| Previously used test database | Verify state, reset safely, or provision a fresh database |

Never apply the same operation to every state simply to produce a `DATABASECHANGELOG` table.

## 15. Common Errors When Running the Same Changelog on an Empty Database

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Cannot connect before creating tables | Database/catalog missing, wrong URL, or missing privileges | Check provisioning, URL, driver, TLS, credentials |
| Cannot create `DATABASECHANGELOG` | Missing privileges on metadata schema or schema missing | Check `liquibaseSchemaName`, owner/grants |
| Table-creation changeset skipped | Context/label/`dbms` filter or `MARK_RAN` precondition | Inspect `status`, logs, `EXECTYPE`, and config |
| Foreign key creation fails | Referenced table/column not yet created or incompatible type | Check include order and catalogs |
| Data seed hits unique violation | Data already exists or changesets ran out of order | Verify DB is genuinely empty, unique constraints, and history |
| `sqlFile` not found | Wrong path/encoding/artifact packaging | Check `relativeToChangelogFile` and artifact contents |
| Function/procedure split incorrectly | Wrong `splitStatements`/`endDelimiter` | Check delimiters and DBMS executor |
| SQL runs on test yet fails in production | Different DBMS/version or filtered-out changeset | Check engine matrix and `update-sql` |
| Second run inserts duplicate data | `runAlways` or non-idempotent seed | Inspect `EXECTYPE` and fixture/reference design |
| `status` shows no pending on supposedly fresh DB | Stale metadata, wrong DB, filters, or wrong root | Verify URL, `DATABASECHANGELOG`, and effective root |
| `update` fails yet some tables exist | Auto-committed DDL or non-transactional changeset | Inspect catalogs, transactions, and logs before retrying |
| App boots yet fails business flows | Missing reference data, views/functions, or runtime grants | Smoke tests and postcondition queries |

### 15.1. Do Not Delete Metadata to Make a Database "Empty Again"

If an `update` fails mid-way, do not merely delete `DATABASECHANGELOG` and re-run. Some DDL may already have committed while history never recorded the changeset as finished. Deleting metadata can make Liquibase re-run `CREATE TABLE`/`INDEX` against existing objects or execute duplicate DML.

The safe approach in a disposable test database is **dropping and recreating the entire test database/schema via authorized procedures**, or inspecting actual state and repairing with verified changesets. Never use this reset technique on production.

## 16. Testing Stability via a Second `update`

A solid fresh install does more than succeed once. You must prove the same artifact does not continue altering the database unexpectedly on subsequent runs.

Procedure:

1. Run the first `update` on an empty database.
2. Verify history, schema, and data.
3. Make no edits to changelog, properties, or filters.
4. Run `validate` and `status` again.
5. Inspect the second `update-sql`.
6. Run the second `update`.
7. Verify history, schema, and data exhibit no duplicates or drift.

If `runOnChange` or `runAlways` changesets exist, review their intended behavior explicitly; do not blindly expect zero SQL statements. For standard changesets, a second `update` must not recreate tables, duplicate seeds, or alter structures.

### 16.1. Comparing Before and After the Second Run

| Check | After 1st `update` | After 2nd `update` |
|---|---|---|
| `DATABASECHANGELOG` | Expected changesets recorded | No unexpected history additions |
| Tables/columns | Match design | No duplicates or unintended edits |
| Reference data | Exact row counts/codes | No duplicates |
| Sequences/identities | Allocate valid IDs | Not unexpectedly reset |
| Views/functions/indexes | Matching definitions | Unchanged unless intentional `runOnChange` |
| Lock table | Released after normal completion | Same |
| Application | Smoke tests pass | Smoke tests continue passing |

## 17. Testing the Same Changelog in Spring Boot

Spring Boot can run Liquibase automatically on application startup. Configuration example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/commerce_fresh_test
    username: commerce_test_runtime
    password: ${TEST_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    user: commerce_test_migrator
    password: ${TEST_LIQUIBASE_PASSWORD}
~~~

Host, database, users, and environment variables are illustrative. Inspect the final merged configuration after Spring resolves `application.yml`, profiles, environment variables, and secret sources.

Points to confirm:

- Spring Boot loads the exact same root changelog as the CLI pipeline.
- Changelog resources and `sqlFile` scripts are packaged inside the artifact.
- The Liquibase version inside the application is compatible with the CLI used in CI.
- Datasource and Liquibase migration connections target the exact same logical database.
- The migration account has DDL rights; the runtime user holds application-required grants.
- Contexts/labels and properties match test configurations.
- Multiple instances do not run conflicting artifacts concurrently against the same database during rollouts.

### 17.1. Dedicated Migration Job vs. Application Startup Execution

Two common patterns exist:

| Pattern | Characteristics | What to Verify |
|---|---|---|
| Spring Boot runs Liquibase automatically | Checks and runs migrations on every startup | Locking, profiles, multi-instance behavior, privileges, startup logs |
| CI/CD runs a dedicated migration job | Pipeline executes `update` prior to app rollout | Identical artifact/config as app; runtime does not run unexpected migrations |

Fresh-install tests should verify **the exact root changelog and effective parameters** of your actual deployment model. If the CLI passes yet Spring Boot cannot locate resources, the test has not proven the application artifact can build the database.

## 18. CI/CD: Automatically Provisioning and Verifying an Empty Database

A pipeline can spin up an ephemeral test database per commit or pull request:

~~~text
Commit / Pull request
        |
        v
Create fresh test database
        |
        v
Provision schema + migration role
        |
        v
Load exact artifact + root changelog
        |
        v
validate
        |
        v
status --verbose
        |
        v
update-sql + review/check
        |
        v
update
        |
        v
Verify history + schema + reference data
        |
        v
Run second update
        |
        v
Application smoke test
        |
        v
Destroy test database per lifecycle
~~~

### 18.1. Automated Assertions to Include

- **Fresh database assertion:** confirms the database/schema is genuinely fresh with no stale metadata or application objects.
- **Artifact assertion:** root changelog and included/`sqlFile` files belong to the exact commit/artifact.
- **Pending assertion:** initially selected changesets match the expected list.
- **SQL preview check:** no unplanned `DROP`/`DELETE` or unexpected SQL.
- **Update assertion:** process returns success exit code.
- **History assertion:** expected changesets have appropriate states; no unintended `MARK_RAN`.
- **Schema assertion:** all required tables, columns, constraints, indexes, sequences, views, and functions exist.
- **Data assertion:** reference data is complete, no orphaned foreign keys, no fixtures leaking into production paths.
- **Repeat assertion:** second `update` introduces no unintended changes.
- **Application assertion:** application boots and passes smoke tests against the fresh database.
- **Cleanup assertion:** test database and temporary artifacts are torn down per lifecycle.

### 18.2. Never Use Production Credentials for Fresh Tests

The test pipeline needs only test database connectivity and test-scoped privileges. Never grant production credentials to a test runner merely to reuse a script step. Use separate secret scopes, network allowlists, and dedicated service accounts.

Never print credentials in command lines or logs. If SQL previews contain sensitive literals, restrict artifact read access and use synthetic data.

### 18.3. Multi-DBMS / Multi-Version Test Matrix

If the module supports multiple DBMSs, maintain a matrix:

| Test Axis | Examples |
|---|---|
| DBMS | PostgreSQL, MySQL, Oracle, SQL Server |
| Version | Production version and supported versions |
| Liquibase | CLI version and application dependency version |
| Java/JDBC | Actual JDK and JDBC driver |
| Configuration | Schema, contexts, labels, properties |
| Execution mode | CLI job and Spring Boot startup |
| Initial state | Empty database and baselined legacy database |

You do not need to run every combination if the organization defines a minimal supported matrix. However, never claim support for a DBMS based solely on H2 tests or a different engine version.

## 19. Comparing Fresh Install and Legacy Database Upgrade Paths

To prove one changelog supports both legacy adoption and fresh builds, run two separate tests:

### Fresh Install

- New database has no business schema or history.
- Liquibase runs `update` to execute selected changesets.
- Schema/data postconditions pass.
- Second `update` produces no unintended changes.

### Legacy Adoption / Upgrade

- Database already has schema/data from the legacy system.
- Inventory and compare live structure against changelog state.
- If baselining via `changelogSync`, run only after proving the database matches the marked changesets.
- Post-baseline, new changesets must execute properly.
- Postconditions and legacy data must remain preserved per requirements.

**Never run `changelogSync` on an empty database.** That command records changesets as executed without running SQL, making history appear complete while no schema was ever built.

A mature project proves both paths converge to a compatible state: building fresh from scratch and upgrading from a legacy version.

## 20. Rollback and Recovery in Fresh-Install Testing

In disposable test databases, when a migration fails you can recreate a clean database per pipeline lifecycle. That is usually a far more reproducible fresh-install check than manually patching a half-migrated test database.

Still, test rollbacks whenever the application requires returning to a prior version:

1. Identify the tag or changeset scope to roll back.
2. Review rollback SQL.
3. Verify operations are reversible without losing data that must be retained.
4. Test on an equivalent database.
5. Inspect schema, data, and history post-rollback.
6. Test re-deploying if part of supported workflows.

Do not assume every DDL/DML change supports automatic rollback. Custom SQL, auto-committed DDL, non-transactional steps, and data backfills may require explicit rollback SQL or forward fixes.

Never run `dropAll` on shared or production databases. If used to reset lab/CI environments, ensure the URL points strictly to an ephemeral per-job database and credentials cannot touch other databases.

## 21. Fresh-Install Acceptance Checklist

- [ ] Target database/catalog freshly created and properly connected.
- [ ] Zero leftover business schemas, Liquibase metadata, or objects from prior runs.
- [ ] Metadata schema and application schema provisioned accurately.
- [ ] Exact artifact, root changelog, and include/`sqlFile` resources used.
- [ ] Changeset identities and `logicalFilePath` kept consistent.
- [ ] Contexts, labels, `dbms`, and properties match target environment.
- [ ] `validate` passes with zero errors.
- [ ] `status --verbose` lists expected pending changesets.
- [ ] `update-sql` shows right order, right schema, and no unplanned destructive statements.
- [ ] `update` exits cleanly with success code.
- [ ] `DATABASECHANGELOG` records appropriate changesets; every `MARK_RAN` is justified.
- [ ] `DATABASECHANGELOGLOCK` released after normal completion.
- [ ] Catalogs confirm all required tables, columns, constraints, indexes, sequences, views, functions, and triggers exist.
- [ ] Mandatory reference data is complete and accurate.
- [ ] No test fixtures or sensitive data exist in production-equivalent databases.
- [ ] Runtime account accesses required objects with least privilege.
- [ ] Application boots and passes smoke tests.
- [ ] Second `update` introduces no unexpected changes.
- [ ] Tested on DBMS/version representative of deployment environments.
- [ ] Evidence of rollback/forward-fix or safe reset workflow exists.
- [ ] CI/CD archives artifact, commit, Liquibase version, exit codes, and verification results.

## 22. Conclusion

**Verifying the same changelog on an empty database** proves a system can be built fresh from managed migration history without relying on manual steps or invisible legacy database state. You must prepare the right database, metadata schema, privileges, root changelog, and execution filters; then validate, inspect pending changesets, review `update-sql`, run `update`, and verify live schema and data.

Fresh-install testing must go hand in hand with upgrade-path testing for legacy databases. On an empty database, run `update` to execute changesets; on a legacy database, baseline/adopt only after proving the current state matches the recorded history. Combining second-run stability checks, Spring Boot/CI/CD using the exact same artifact, and explicit postconditions ensures migrations remain reproducible, auditable, and consistent across environments.
