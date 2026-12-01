# Initializing a New Database from the Full Changelog

In the **Testing** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, initializing a new database from the full changelog is the most important proof of system reproducibility. An empty database with no business tables, no Liquibase history, and no reference data must be bringable to the expected schema and data state using only the released changelog artifact.

The scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** is understanding how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Learners practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Therefore, this lesson does not stop at running a single `update` command; it builds an end-to-end process from preparing the database, verifying the changelog, deploying all changesets, checking schema/data, re-running to confirm stability, through application testing and recording results.

Full orientation of the service: Understand how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

A **fresh install** differs from upgrading an existing database. With a fresh install, there is no prior history for Liquibase to compare against, and no pre-existing tables or data may be assumed. This is how we test whether the changelog describes every step required to create a new system.

## 1. What Is a Fresh Install and Why Test It?

A fresh install is the process of taking a new database or schema—without any business structures or application migration history—to a state usable by a specific application version.

A passing fresh install must prove:

- The root changelog is found and all child changelogs are loaded properly.
- All required changesets execute in the right order.
- Tables, columns, keys, constraints, indexes, sequences, views, and in-scope objects are created properly.
- Required reference or initialization data is loaded accurately.
- Preconditions reflect the true assumptions of a new database.
- `DATABASECHANGELOG` records history and checksums accurately.
- `DATABASECHANGELOGLOCK` is not abnormally held after completion.
- The application can connect, validate mappings, and run basic functions.
- Running `update` again does not duplicate objects or data.
- Test evidence exists to repeat the process across other environments.

A fresh install does not prove that upgrade paths from every older version work. Nor does it prove that migration performance is suitable for production data volumes. Those two test groups must be executed separately.

## 2. Distinguishing Database Creation from Application Schema Creation

Liquibase typically connects to an existing database to manage changes inside that database. Creating the physical database, granting server-level privileges, or configuring the instance usually belongs to provisioning by the platform, DBA, Terraform, Kubernetes operator, or infrastructure tooling.

Distinguish the layers:

| Layer | Examples | Typically Managed By |
|---|---|---|
| Database/server | Create database, instance, endpoint, backup policy | Infrastructure/DBA/platform |
| Users and privileges | Create migration user, runtime user, grants | DBA / secret & access management |
| Schema namespace | `app` schema, schema storing Liquibase metadata | DBA or Liquibase per policy |
| Application schema | Tables, columns, keys, indexes, views | Liquibase changelog |
| Initialization data | Reference data, controlled seeds | Liquibase or a dedicated data pipeline |
| Runtime configuration | URL, password, pool, timeouts | Spring Boot externalized configuration |

A new database may already exist without the `app` schema. Or the database and schema may be provisioned without any business tables. Identify the exact starting point so preconditions and changelogs reflect reality.

Do not assume Liquibase has privileges to create databases. Some DBMS engines require connecting to an administrative database to create another database; that process generally requires elevated privileges and should stay separate from business schema migrations.

## 3. Entry Criteria for a Clean Database

Before running migrations, verify that the target database is genuinely a clean database dedicated to the test.

Entry checklist:

- DBMS and version are within the support matrix.
- Target database/catalog is created and reachable.
- The migration account has required privileges to create objects and history tables.
- The runtime account has least-privilege access needed by the application.
- Default schema or target schema is defined.
- No leftover legacy business tables exist.
- No leftover `DATABASECHANGELOG` exists from another app or prior run.
- No `DATABASECHANGELOGLOCK` exists in an abnormal state.
- Encoding, collation, timezone, and DBMS settings match the target environment.
- Changelog artifact, Liquibase version, JDBC driver, and extensions are pinned.
- `context`, `label`, and changelog parameters are clearly defined.

Do not rely merely on a database name containing `test` or `new` to conclude it is clean. Query metadata or provision a disposable database to be certain of the initial state.

If the database already has data or history, that is an upgrade or legacy adoption test, no longer a pure fresh install.

## 4. Identifying the Root Changelog Entry Point

A project should have a single master changelog as the entry point for all schema and data managed by the module. Example structure:

~~~text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      baseline/
        001-create-reference-tables.yaml
        002-create-core-tables.yaml
      changes/
        20261119-add-customer-status.yaml
        20261120-add-payment-index.yaml
      data/
        payment-status-v1.csv
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: baseline/001-create-reference-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: baseline/002-create-core-tables.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261119-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/20261120-add-payment-index.yaml
      relativeToChangelogFile: true
~~~

Paths are illustrative; they must match the actual location of the master changelog and how resources are packaged. With `relativeToChangelogFile: true`, include paths resolve relative to the changelog containing the `include` declaration. Without this attribute, resolution depends on configuration and changelog location.

Items to verify:

1. Master changelog is specified accurately in CLI or Spring Boot.
2. Every included file exists inside the built artifact.
3. No test/demo files are accidentally included in production releases.
4. No changelog is included twice via two different logical paths.
5. Include order reflects actual dependencies.
6. Paths and identifiers of released changesets remain stable.
7. External data directories such as CSV files are packaged properly as well.

A changelog file sitting in the source tree without being included will not run automatically. Fresh install is an effective way to catch changes tested manually but forgotten in the master file.

## 5. Changeset Ordering and Object Dependencies

Liquibase executes changesets in the order the changelog is loaded, including include order. Date-formatted IDs do not automatically sort execution chronologically or numerically.

Example dependency chain:

~~~text
Schema app
   |
   v
Reference tables
   |
   v
customer / payment tables
   |
   v
Foreign keys and unique constraints
   |
   v
Query indexes
   |
   v
Reference data and seed data
   |
   v
Views / routines depending on tables
~~~

This diagram is illustrative; actual ordering depends on objects and the DBMS. For example, reference data may be needed before creating an FK or running a backfill. Views may need to be created after the tables/columns they reference.

Design rules:

- Create the schema/namespace before creating tables inside it.
- Create parent tables before child tables when an FK depends on them.
- Create columns before indexes or constraints that reference those columns.
- Seed reference data before the application or data migrations reference it.
- Perform backfills before tightening `NOT NULL`/`UNIQUE`/`FK` constraints if legacy data must be transformed.
- Create views/routines after the objects they depend on.
- Split large or transaction-sensitive operations into appropriate changesets.

Do not lump all DDL/DML into one giant changeset just to reduce history rows. Small, cohesive changesets make review, troubleshooting, and milestone rollbacks easier.

## 6. Explicit Schema and Object Naming

For multi-schema projects, specify `schemaName` or configure the default schema explicitly. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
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
                    primaryKeyName: pk_customer
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
~~~

If the `app` schema does not yet exist, a changeset or provisioning step must create it according to DBMS privileges and rules. Do not assume every new database already contains the `app` schema.

Name constraints/indexes consistently:
- `pk_customer`
- `fk_payment_customer`
- `uq_customer_email`
- `ck_payment_amount_positive`
- `ix_payment_customer_created`

Clear naming makes locating objects, reading logs, writing rollbacks, and matching metadata easier. Watch DBMS identifier length limits; the same logical name may need a shortened physical name by convention.

Do not rely on DBMS-generated constraint names if future migrations need to drop or reference those constraints. Declare explicit names wherever the change type supports them.

## 7. Creating Structures with Liquibase Change Types

Example changeset creating the `payment` table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-create-payment"
      author: "team-db"
      changes:
        - createTable:
            schemaName: app
            tableName: payment
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_payment
                    nullable: false
              - column:
                  name: customer_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: amount
                  type: DECIMAL(19, 4)
                  constraints:
                    nullable: false
              - column:
                  name: status_code
                  type: VARCHAR(24)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: payment
~~~

This example assumes `app.customer` and the reference table holding `status_code` were created previously. Data types must be tested on each supported DBMS; `DECIMAL(19,4)` or `BIGINT` may map physically differently while still fulfilling the same contract.

Create the FK in a changeset after both tables exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-payment-customer-fk"
      author: "team-db"
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: payment
            baseColumnNames: customer_id
            referencedTableSchemaName: app
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_payment_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: payment
            constraintName: fk_payment_customer
~~~

A fresh install has no legacy transactional data, yet it still requires ensuring the parent table exists before adding the FK. On databases with existing data, the same changeset requires an additional orphan-data check prior to deployment.

## 8. Choosing Portable Change Types vs. DBMS-Specific SQL

Prefer Liquibase change types when they express identical semantics across target DBMS engines—such as `createTable`, `addColumn`, `addForeignKeyConstraint`, `addUniqueConstraint`, and `createIndex`.

However, a portable changelog does not mean all attributes behave identically. Verify:
- Whether the DBMS supports the change type.
- How data types map.
- Whether constraints and indexes carry identical semantics.
- Whether custom SQL is required for expression/partial/online indexes.
- How DDL transactions and rollbacks differ.

When vendor-specific SQL is required, restrict the changeset by DBMS:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-010-create-index-postgresql"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_payment_created
              ON app.payment(created_at)
      rollback:
        - sql:
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS app.ix_payment_created
~~~

This is strictly a PostgreSQL example. `CREATE INDEX CONCURRENTLY` has specific transaction requirements; it may require `runInTransaction=false` and checking index status if interrupted. Do not carry this SQL verbatim to another DBMS.

Fresh installs must run on each supported DBMS. A change type accepted in YAML does not prove the generated SQL will execute successfully on every engine.

## 9. Preconditions When a New Database Must Match Expected State

On a clean database, preconditions can verify prerequisite schemas or objects. For example, a column-addition changeset runs only when `customer` exists and the column does not yet exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-020-add-customer-phone"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customer
        - not:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: phone
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: phone
~~~

In a fresh install, conditions normally pass if earlier changesets ran properly. If a precondition fails, `HALT` stops execution and exposes ordering or configuration mistakes.

Never use `MARK_RAN` just to turn tests green. `MARK_RAN` records the changeset without running its changes; if the new database is missing an object, this hides the bug and causes history to diverge from actual structure.

Preconditions do not replace database-level `PK`/`FK`/`UNIQUE` constraints. They validate assumptions at migration time, whereas constraints protect data going forward.

## 10. Loading Reference Data and Required Seeds

A fresh install typically needs reference data such as payment statuses, customer types, or currency codes. This data should be managed in dedicated changesets with stable codes.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-seed-payment-status"
      author: "team-db"
      changes:
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: PENDING
              - column:
                  name: display_name
                  value: "Pending"
              - column:
                  name: active
                  valueBoolean: true
        - insert:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  value: SUCCEEDED
              - column:
                  name: display_name
                  value: "Succeeded"
              - column:
                  name: active
                  valueBoolean: true
      rollback:
        - delete:
            schemaName: app
            tableName: payment_status
            where: "code IN ('PENDING', 'SUCCEEDED')"
~~~

A `DELETE` rollback is only safe when these codes are not yet referenced by other data and no runtime changes must be retained. In production, keeping historical codes and deactivating `active` is usually safer than deleting.

For large catalogs, `loadData` or `loadUpdateData` keyed by stable identifiers can be used. CSV files must be packaged with the artifact, with clear encoding and schema. Do not edit already released seed files to silently change historical data; create a new versioned changeset.

Distinguish between:
- Application-managed reference data.
- Demo/test data strictly scoped to its corresponding context.
- Transactional data generated once the application operates.
- Per-environment runtime configuration.

Never place personal data or production data inside seed changelogs.

## 11. Using `context` and `label` Intentionally

A master changelog might include demo data meant only for development:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-030-seed-demo-customer"
      author: "team-db"
      contextFilter: dev
      changes:
        - insert:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: id
                  valueNumeric: 9001
              - column:
                  name: email
                  value: demo@example.invalid
~~~

When running a fresh install, select the right filter for the environment. Filter syntax and behavior when no context is passed can depend on the Liquibase version; check the documentation/CLI of your actual version.

Do not treat `context` as a security boundary. If production must never contain demo data, check effective configuration, separate demo changelogs, or enforce explicit gates. Run `update-sql` with the exact same filter prior to execution to verify which changesets are selected.

`label` can target releases or feature groups; `dbms` constrains the engine; `context` typically models environments or purposes. These three mechanisms serve different intents and should not be interchanged arbitrarily.

## 12. Configuring Liquibase CLI for a New Database

Liquibase CLI requires a changelog, JDBC URL, driver, and credentials. Example `liquibase.properties` without passwords:

~~~properties
changeLogFile=db/changelog/db.changelog-master.yaml
url=jdbc:postgresql://localhost:5432/customer_service_test
username=migration_user
driver=org.postgresql.Driver
defaultSchemaName=app
liquibaseSchemaName=migration_meta
~~~

Property names may vary by CLI usage and version; verify via your Liquibase version's help/docs. This configuration assumes `customer_service_test` already exists and schemas `app` and `migration_meta` have been provisioned or created by a separate step.

Passwords should be injected via environment variables or a secret store using supported mechanisms, never committed into properties files. If URLs contain credentials or tokens, never print them in logs.

Before updating, confirm:
- The URL points to the right new database.
- The username is the migration user.
- The driver matches the DBMS.
- Default schema and Liquibase schema are right.
- The changelog path matches the artifact.
- Context/labels/parameters are specified.
- No unexpected prior history exists.

## 13. The `validate`, `status`, `update-sql`, and `update` Cycle

A controlled fresh install should separate checks from execution:

### Step 1: `validate`

~~~bash
liquibase validate
~~~

Checks changelog structure, includes, identifiers, and validation rules supported by your Liquibase version. Passing `validate` does not prove DDL privileges, data validity, or runtime SQL success.

### Step 2: `status`

~~~bash
liquibase status --verbose
~~~

On a new database, all selected changesets are typically pending. If an expected changeset is missing, check master includes, `context`/`label`/`dbms` filters, and database URL.

### Step 3: `update-sql`

~~~bash
liquibase update-sql
~~~

Inspect the generated SQL:
- Are schema/catalog names right?
- Are all tables created in the proper order?
- Are constraints/indexes present?
- Is seed data present?
- Is any DBMS-specific SQL wrongly included?
- Are there unintended `DROP`/`ALTER` statements?
- Are changelog parameters substituted properly?

`update-sql` generates SQL for review; it does not apply changes. Output may differ if database state, filters, or configuration change.

### Step 4: `update`

~~~bash
liquibase update
~~~

Run only against an isolated test database after review. Liquibase executes eligible changesets and records history.

### Step 5: inspect history

~~~bash
liquibase history
liquibase status --verbose
~~~

Normal changesets that just ran should no longer be pending. Read both command output and database metadata; do not rely solely on the exit code.

## 14. Inspecting `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`

Liquibase stores history in `DATABASECHANGELOG`. Key columns typically include `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `ORDEREXECUTED`, `EXECTYPE`, and `MD5SUM`.

Illustrative query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

If `liquibase-schema` is configured, query the specific schema housing the history table.

Inspect the lock:

~~~sql
SELECT ID, LOCKED, LOCKGRANTED, LOCKEDBY
FROM DATABASECHANGELOGLOCK;
~~~

Structure, columns, and schema depend on version and configuration; adjust queries for your actual DBMS. After an `update` completes normally, no lock should remain held by a stopped process.

Do not delete the history table to "make a fresh database" when testing migrations. Creating a newly isolated database or schema is safer and more reproducible. Never force-release a lock without verifying no migration is currently running.

## 15. Verifying the Actual Schema After `update`

`DATABASECHANGELOG` only records Liquibase history; it is not a complete mirror of the current schema. To verify a fresh install, inspect actual database objects.

PostgreSQL example verifying tables/columns:

~~~sql
SELECT table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'app'
ORDER BY table_name, ordinal_position;
~~~

Verify constraints via catalogs or `information_schema` appropriate for your DBMS. Verify indexes via engine-specific catalogs. Verify sequences/identities, views, routines, triggers, and grants if in scope.

An assertion suite should compare:
- Required table list.
- Column names and types.
- Nullability and defaults.
- `PK`/`FK`/`UNIQUE`/`CHECK` constraints.
- Indexes and column order.
- Sequences/identities.
- Views/routines/triggers.
- Schema owner and grants.
- Reference data.

Do not compare raw metadata blindly while ignoring acceptable DBMS differences. For example, a single logical type may map to different physical types while preserving identical semantics for the application.

## 16. Verifying Data After a Fresh Install

Check reference data counts and values:

~~~sql
SELECT code, display_name, active
FROM app.payment_status
ORDER BY code;
~~~

Check that required data is not missing or misconfigured:

~~~sql
SELECT COUNT(*) AS missing_required_status
FROM app.payment_status
WHERE code IN ('PENDING', 'SUCCEEDED')
  AND active = false;
~~~

The queries above are examples; actual criteria must match business rules. Never check only `COUNT(*) = 2` because two rows with wrong codes would pass if content is not checked.

A fresh install normally contains no business transactions, yet it must contain the minimum reference data required by the app. If catalogs are managed outside Liquibase, tests must seed fixtures or call appropriate administrative APIs and clearly verify the data source.

Also check:
- Unique codes have no duplicates.
- FKs have no orphaned references.
- Default values are accurate.
- Sequences continue generating valid IDs after explicit inserts.
- UTF-8 data renders properly.
- Timestamps match expected timezones.

## 17. Running `update` a Second Time to Verify Stability

After a successful fresh install, run again:

~~~bash
liquibase status --verbose
liquibase update
liquibase history
~~~

Objectives:
- Normal changesets that already executed are not re-run.
- No duplicate tables/columns/constraints are created.
- Seed rows are not duplicated.
- No unexpected changes appear.
- `DATABASECHANGELOG` does not record anomalous re-executions.

Exceptions exist:
- `runAlways` is designed to execute on every applicable update.
- `runOnChange` can re-execute when related content changes.
- Certain specially configured change types or SQL.

Thus, the second-run test must understand the current changelog. Never assume every changeset never re-runs. For standard seeds, use immutable changesets and unique keys to protect data.

If the second run creates extra objects or rows, investigate `ID`/`AUTHOR`/`FILENAME` identity, `runAlways`/`runOnChange`, filters, included files, and whether SQL was executed outside Liquibase.

## 18. Fresh Install Across Multiple DBMS Engines

If the module supports multiple DBMS engines, each engine needs its own fresh database. Never share one target database across jobs.

Example matrix:

| DBMS | Fresh install | Schema assertion | Data assertion | Application test |
|---|---:|---:|---:|---:|
| PostgreSQL | Yes | Yes | Yes | Yes |
| MySQL | Yes | Yes | Yes | Yes |
| SQL Server | Yes | Yes | Yes | Yes |
| Oracle | Yes | Yes | Yes | Yes |

This is a template; include only DBMS engines and versions in your actual support policy.

Differences to test:
- Data type mappings.
- Identifiers and default schemas.
- Identity/sequence behavior.
- `NULL` and `UNIQUE` handling.
- Collation and Unicode.
- Indexes/constraints.
- DDL transactions and locks.
- DBMS-specific SQL.
- JDBC drivers and generated keys.

H2 can be useful for quick checks, but it never replaces integration tests on real engines. Fresh install is an ideal time to catch change types or SQL that only work on a developer's local DBMS.

## 19. Verifying the Changelog Is Reproducible from the Artifact

A common failure occurs when local runs pass because the developer's machine holds CSV, SQL, or resource files missing from the packaged artifact.

Verify:
- The master changelog is inside the classpath/package.
- Included files are copied into the artifact.
- CSV files referenced by `loadData` exist at the declared paths.
- Relative paths resolve properly from both CLI and Spring Boot.
- Declared extensions exist on the runtime classpath.
- File encoding is UTF-8 or the configured encoding.
- No dependencies on absolute paths on a developer machine.
- No reliance on environment variables present only on one machine and omitted in pipelines.

A strong check is executing the migration from the **built artifact** inside a clean environment or container, rather than only from an IDE with the full source tree.

The exact same artifact should be promoted across development, staging, and production. Rebuilding per environment risks producing differing changelogs or resources from the same source branch.

## 20. Fresh Install with Spring Boot

Spring Boot can run Liquibase at application startup:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

During a fresh install:
1. The database is already provisioned.
2. Spring Boot creates the datasource.
3. Liquibase auto-configuration reads the master changelog.
4. Liquibase creates/reads the history table and executes changesets.
5. Hibernate validates mappings once the schema is prepared in integration order.
6. The application finishes startup if other conditions pass.

Inspect startup logs and verify the DB directly. Never enable `ddl-auto: update` alongside Liquibase in production, which would let Hibernate silently create objects without changeset history.

If using a dedicated datasource for Liquibase, configure `spring.liquibase.url`/`user`/`password` and verify that URL points to the same database/schema the application will use—or the exact migration target designed.

## 21. Fresh Install via a CI/CD Migration Job

In production, migrations can be separated from application startup:

~~~text
Provision database
       |
Create schema/users/grants
       |
Build and publish application artifact
       |
Run Liquibase validate/status/update-sql
       |
Review and approve
       |
Run Liquibase update
       |
Verify history/schema/data
       |
Deploy Spring Boot application
       |
Smoke test
~~~

The migration job must:
- Use the same changelog artifact as the application release.
- Use a dedicated migration account.
- Verify the target database.
- Run `validate`/`status`/`update-sql` before `update`.
- Control `context`/`label`/parameters.
- Store logs and SQL review output.
- Prevent concurrent jobs from updating the same database.
- Verify `DATABASECHANGELOG` and actual schema.
- Allow the application to receive traffic only after the schema reaches a compatible state.

If a fresh install is the onboarding step for a new customer, provisioning and migration should be logged separately. That distinguishes database creation errors, permission errors, and changelog errors.

## 22. Testing the Application After Schema Creation

A fresh install only succeeds at the database level once schema and data meet the application's needs. Next, test the application:

- Datasource connectivity.
- Hibernate `validate` or applicable mapping validation.
- Repository CRUD operations.
- Generated IDs/sequences.
- Transaction commits and rollbacks.
- Native and JPQL queries.
- APIs or services reading reference data.
- Views, triggers, or routines the application relies on.
- Health checks and readiness probes.
- Background jobs requiring new tables or indexes.

A database with all tables present can still fail if grants, reference data, or sequences are missing. Application testing uncovers dependencies not fully captured in schema checks alone.

When supporting multiple DBMS engines, run the same test logic on each engine. Shared assertions can pair with DBMS-specific metadata adapters.

## 23. Rollback After a Fresh Install

Fresh install tests typically use disposable databases that can be dropped and recreated, yet changeset rollbacks still merit understanding.

Operation categories:
- `CREATE TABLE`: `DROP TABLE` rollback may erase newly generated data.
- `ADD COLUMN`: `DROP COLUMN` rollback erases recorded values.
- `INSERT` seed: `DELETE` rollback may violate FKs or remove data used by the app.
- `ADD FK/UNIQUE`: dropping the constraint in rollback does not restore invalid data removed earlier.
- Backfill: rollback is accurate only if original data was preserved or the transformation is reversible.

Test rollbacks on a restorable database:
1. Run up to the target changeset.
2. Load representative data if rollback could delete data.
3. Generate rollback SQL if the tool/version supports it.
4. Execute rollback to the chosen target point.
5. Verify objects and data after rollback.
6. Document which operations cannot be fully reversed.
7. Rebuild the database and run `update` from scratch to verify reproducibility.

Do not treat a passing rollback test as proof the initial fresh install was right; the two tests answer different questions.

## 24. Failure Testing and Recoverability

Fresh installs should include intentional negative tests on disposable databases:

- Wrong changelog path: app/CLI must fail with a clear error.
- Missing JDBC driver: connection fails to initialize.
- Missing table-creation privilege: migration halts with permission error.
- Failing precondition: `HALT`/`WARN`/`CONTINUE`/`MARK_RAN` behavior matches policy.
- Invalid SQL changeset: identify which changeset recorded and actual schema state.
- Duplicate key in seed: database constraint protects uniqueness.
- Missing CSV file: migration fails and log identifies the missing resource.
- Change type unsupported by DBMS: pipeline catches it on that engine.
- Interrupted migration: inspect transactions, locks, and partially created objects.

On failure:
1. Halt automatic retries if state is unclear.
2. Read logs to identify the first failing changeset.
3. Inspect `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.
4. Inspect physical schema and data.
5. Determine whether the transaction rolled back.
6. Fix root cause via controlled changes.
7. Re-run `validate`/`status`/`update-sql`.
8. Retry only on a database whose state is fully understood.

Never delete `DATABASECHANGELOG` to "reset" a failed fresh install. If the test database is disposable, drop and recreate a fresh database per test workflow; if the database must be kept for investigation, preserve history and evidence.

## 25. Common Issues When Initializing a New Database

| Symptom | Common Cause | Resolution |
|---|---|---|
| Master changelog not found | Wrong classpath or file path | Verify `change-log` and packaged artifact |
| Included file not found | Bad relative path or file omitted from package | Check `relativeToChangelogFile` and resources |
| Table already exists | Dirty database or changeset seen as new | Inspect objects and `ID`/`AUTHOR`/`FILENAME` |
| Schema does not exist | Not provisioned or schema not yet created | Create schema in proper order with grants |
| Permission denied | Migration user lacks DDL/DML/history grants | Review grants |
| Checksum validation failed | Previously run changeset edited or wrong version | Compare artifact and history; add a new changeset if needed |
| Foreign key creation failed | Parent table/column missing or invalid data | Check ordering and data |
| Unique constraint failed | Duplicate keys in seed or fixture | Check data prior to constraint |
| Sequence generates duplicate IDs | Sequence out of sync after explicit ID inserts | Adjust sequence per DBMS |
| Reference data missing | Seed not included or filtered out | Check master changelog, `context`, and `label` |
| Update succeeds but app fails | Missing grants, mapping mismatch, or missing data | Run smoke/integration tests |
| Second `update` duplicates seed | `runAlways`, `runOnChange`, or unsafe seed design | Inspect changesets and unique keys |
| Passes on one DBMS, fails on another | Engine-specific SQL/type/transaction behavior | Run integration tests on real DBMS |
| `DATABASECHANGELOGLOCK` stays held | Job crashed or another process still running | Investigate lock owner before releasing |

## 26. Hands-On Exercise: Provisioning a New Database from the Full Changelog

**Context:** A customer and payment management application uses Liquibase. You need to initialize a fresh test database from the master changelog, including customer tables, payment statuses, payments, foreign keys, indexes, and reference data.

### Part A — Preparation

1. Select the DBMS and version from the support matrix.
2. Provision an empty database.
3. Create the migration user and runtime user with least privilege.
4. Confirm the `app` schema and metadata schema.
5. Verify the master changelog and all includes in the artifact.
6. Pin Liquibase, JDBC driver, and extensions.
7. Determine required `context`/`label`/parameters.

### Part B — Pre-Migration Checks

1. Run `validate`.
2. Run `status --verbose`.
3. Confirm expected changesets are pending.
4. Run `update-sql`.
5. Review creation order for tables, keys, indexes, and seeds.
6. Confirm no unintended demo data is included.
7. Confirm the target database URL and schema.

### Part C — Execution

1. Run `update` on the fresh database.
2. Save output and execution duration.
3. Query `DATABASECHANGELOG`.
4. Inspect `DATABASECHANGELOGLOCK`.
5. Inspect metadata for tables/columns/constraints/indexes.
6. Verify reference data.
7. Verify sequences/identities with a test insert.
8. Start the application with Hibernate `validate`.

### Part D — Re-Run and Application Testing

1. Run `status` again.
2. Run `update` a second time.
3. Confirm no objects or seeds are duplicated.
4. Run repository/API integration tests.
5. Verify transactions and generated IDs.
6. Inspect logs and health checks.
7. Run rollback tests on a restorable database.

### Part E — Repeat on Another Clean Environment

1. Create a second fresh database or another engine in the support matrix.
2. Use the exact same artifact/changelog.
3. Follow the exact same procedure.
4. Compare logical schema and data outcomes.
5. Document acceptable physical differences.
6. Confirm the pipeline fails if any DBMS fails.

### Self-Check Questions

- Why must the database truly be clean? **To prove the entire changelog can build the schema from scratch without relying on manual changes.**
- Is running `update` alone enough to prove success? **No.** You must inspect history, schema, data, and the application.
- Why run `update` a second time? **To catch changesets or seeds not designed properly for history tracking and repeated execution.**
- Should Liquibase always create the database itself? **Usually database/server provisioning is separated from business schema migrations; it depends on privileges and platform policy.**
- If a changeset is filtered out, did it run? **Not necessarily.** Check `status` and history using the actual runtime filters.
- Can H2 replace fresh install testing on production DBMS engines? **No.**
- If `update` fails, should you delete `DATABASECHANGELOG` and retry? **No.** Determine physical state and history first.
- Why test from the packaged artifact? **To catch include/CSV/SQL resources missing from the package even when local source runs succeed.**

## 27. Fresh Install Acceptance Checklist

**Database and Configuration**
- [ ] Target database/catalog provisioned and verified.
- [ ] DBMS/version, JDBC driver, and Liquibase version match the support matrix.
- [ ] Migration user has appropriately scoped grants; runtime user has least privilege.
- [ ] Application schema and metadata schema defined.
- [ ] Database contains no unexpected prior history or objects.
- [ ] URL, profile, `context`, `label`, and parameters verified.

**Changelog**
- [ ] Master changelog chosen as single entry point.
- [ ] All includes/resources/CSV/SQL packaged inside the artifact.
- [ ] Changeset order satisfies dependencies.
- [ ] `ID`/`AUTHOR`/`FILENAME` stable.
- [ ] Change types supported on target DBMS engines.
- [ ] Preconditions reflect expected state.
- [ ] Reference data and demo data separated into proper scopes.
- [ ] Rollback declared or irreversible limits documented.

**Execution and Verification**
- [ ] `validate` PASS.
- [ ] `status` displays the expected pending changesets.
- [ ] `update-sql` reviewed against the right DBMS/configuration.
- [ ] `update` completed.
- [ ] `DATABASECHANGELOG` contains all changesets and matching checksums.
- [ ] `DATABASECHANGELOGLOCK` not abnormally held.
- [ ] Schema assertions pass: tables, columns, keys, indexes, sequences, views.
- [ ] Data assertions pass: seeds, reference codes, relationships, and defaults.
- [ ] Second `update` creates no unexpected changes.
- [ ] Hibernate `validate` and application startup succeed.
- [ ] Repository/API/transaction smoke tests pass.
- [ ] Rollback or forward-fix evaluated.
- [ ] Logs and evidence artifacts stored securely.

**CI/CD and Multi-Environment**
- [ ] Fresh install tests run across every supported DBMS/version.
- [ ] Exact same artifact/changelog promoted across environments.
- [ ] H2 never used as sole proof.
- [ ] Migration job has clear ownership and privileges.
- [ ] SQL review, approvals, and secret controls in place.
- [ ] Pipeline fails clearly if any engine fails.
- [ ] Remediation plan exists when migration succeeds but app deploy fails.

**Conclusion:** Initializing a new database from the full changelog proves the system can reproducibly construct schema and data from a clean starting point. Liquibase provides changelogs, changesets, preconditions, checksums, and `DATABASECHANGELOG` to govern that process; however, only by verifying generated SQL, physical objects, data, repeated updates, and the application itself can the outcome be confirmed. When fresh installs execute against the right DBMS/versions, from complete artifacts, and inside controlled pipelines, teams gain a trustworthy foundation for deploying new databases and continuing upgrades across environments.
