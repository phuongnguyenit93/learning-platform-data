# Integrating Flyway or Liquibase in a Controlled Workflow

When developing Java applications with Hibernate/JPA, entity mappings and the database schema must remain compatible. However, a database holding real data cannot be treated like a temporary demo database: we cannot arbitrarily drop tables, change column types, add constraints, or apply schema changes in random order across environments.

**Flyway** and **Liquibase** are two database migration tools that manage these changes with a trackable history. They do not replace Hibernate for reading/writing entities; they are responsible for taking the schema and certain reference data from an older version to a newer one in controlled steps.

Most important mindset:

> **Migrations are part of the software release process, not an arbitrary side effect of application startup.** Every change must live in version control, undergo review, execute in deterministic order, be verified prior to deployment, have failure handling, and remain compatible with running application versions.

For example, when adding an attribute to an entity:

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "description")
    private String description;
}
~~~

modifying Java code **does not automatically ensure** the `description` column exists in the production database. That column must be created through a migration before the software depends on it.

This lesson belongs to the **Schema and Migration** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples use PostgreSQL, SQL, YAML, Spring Boot, and Jakarta Persistence. Certain syntax and dependencies vary across Flyway, Liquibase, Spring Boot, and DBMS versions; verify against exact version documentation before applying.

## 1. Why Is Hibernate Auto Schema Management Insufficient for Production?

Hibernate can generate or compare schemas from entity metadata. In Spring Boot, a familiar setting is:

~~~properties
spring.jpa.hibernate.ddl-auto=update
~~~

It is helpful in some learning or prototype scenarios, but it is **not a reliable production migration system**.

Limitations:

- Hibernate sees only the current mapping, lacking full intent and schema change history.
- Renaming an attribute may be interpreted as adding a new column rather than renaming and migrating data.
- Dropping tables/columns can lose data or not behave as intended.
- Adding a unique constraint on duplicate data requires cleaning data first.
- Changing column types may require backfills, overflow checks, and `NULL` handling.
- Indexes, triggers, views, procedures, permissions, and DB-specific objects are not fully described by JPA mappings.
- No approval, review, and release workflow per change.
- No explicit version history showing which database environment has applied which step.

| `ddl-auto` Value | General Effect | Recommended Scope |
| --- | --- | --- |
| `none` | Does not auto-modify schema | Production when a migration tool owns the schema |
| `validate` | Checks mapping-schema compatibility within Hibernate's limits | Additional check after migration |
| `update` | Attempts to alter schema per mapping | Controlled dev/prototypes |
| `create` | Recreates schema, risking data loss | Tests/demos with temporary DBs |
| `create-drop` | Creates and drops per application lifecycle | Tests/demos with temporary DBs |

**`validate` does not verify the entire schema.** It does not ensure indexes, triggers, privileges, check constraints, data migrations, and business invariants are all correct.

Responsibility model:

~~~text
Java entity mapping
       |
       v
Hibernate/JPA
  - Map object ↔ row
  - JPQL/HQL/Criteria
  - Dirty checking
  - Transaction participation
  - Schema validation if configured
       |
       v
Relational Database
       ^
       |
Flyway or Liquibase
  - Schema evolution
  - Tracked DDL/DML migrations
  - Applied history/checksum
  - Deployment control
~~~

Never let Hibernate `update` and Flyway/Liquibase modify the production schema together. Designate **one owner of schema changes**.

## 2. What Is a Migration and Where Does It Live?

A migration is an intentional change step:

~~~sql
ALTER TABLE products
ADD COLUMN description VARCHAR(1000);
~~~

It may include:

- DDL: creating/altering tables, columns, indexes, constraints, views.
- DML: fixing legacy data, loading reference data.
- Cleaning data before adding constraints.
- Migrating data from an old schema to a new schema.
- Redefining stored procedures/functions.

Migrations should live **alongside source code in version control**, be reviewed, and be deployed via pipeline.

~~~text
repository/
  src/main/java/.../Product.java
  src/main/resources/
    db/migration/                 # If choosing Flyway
      V1__create_products.sql
      V2__add_description.sql
      V3__backfill_description.sql

    db/changelog/                 # If choosing Liquibase instead
      db.changelog-master.yaml
      changes/
        001-create-products.yaml
        002-add-description.yaml
~~~

These two directories represent **two alternative paths**, not an instruction to run both tools simultaneously on the same schema.

### Ownership Rule

A schema should have **one migration history and primary orchestration mechanism**. Two services may own separate schemas, yet if both Flyway and Liquibase manage shared tables without clear boundaries, schema changes will collide and become hard to control.

## 3. Choosing Flyway or Liquibase?

| Criterion | Flyway | Liquibase |
| --- | --- | --- |
| Unit of change | Versioned/repeatable migration | Changeset within changelog |
| Common formats | SQL scripts; Java migrations available | XML, YAML, JSON, formatted SQL |
| Default history table | `flyway_schema_history` | `DATABASECHANGELOG` |
| Execution coordination lock | Flyway DB/version lock mechanisms | `DATABASECHANGELOGLOCK` |
| Detecting edited files | Checksum/history validation | Changeset checksum |
| Environment selection | Config/locations/placeholders | Contexts/labels/parameters |
| Portability | SQL is dialect-dependent | DSL change types can be translated; raw SQL remains DB-dependent |
| Rollback | Usually roll forward; undo depends on version/edition | Rollback definitions/auto-rollback for certain change types |
| Team style | SQL-centric | Changelog/DSL-centric |

Neither tool automatically gives zero downtime, recovers lost data, or makes every script transactional. Tool selection must evaluate versions, licensing, database, team skills, and operational workflows.

**Flyway fits well** when a team is comfortable with SQL and wants an easy-to-read versioned history. **Liquibase fits well** when a team wants changesets/preconditions/contexts/rollback metadata and declarative change types.

## 4. Controlled Migration Workflow

~~~mermaid
flowchart TD
    A["New business requirement"] --> B["Design schema + compatibility"]
    B --> C["Create migration in source control"]
    C --> D["Code review SQL/changelog"]
    D --> E["Test fresh empty DB"]
    E --> F["Test upgrading old DB with data"]
    F --> G{"Errors or data loss?"}
    G -- "Yes" --> B
    G -- "No" --> H["Backup / recovery / rollout plan"]
    H --> I["Apply to staging and observe"]
    I --> J["Apply to production via single executor"]
    J --> K["Hibernate validate, deploy app"]
    K --> L["Smoke test, metrics, change record"]
~~~

Principles:

1. Maintain **migration source** and reviewers.
2. Enforce explicit **application order**.
3. Use **history/checksums** to detect unauthorized or accidental edits.
4. Test on **old databases with data**, not only fresh DBs.
5. Enforce **migration owner/credentials**.
6. Prepare backup, roll-forward, rollback, or restore plans.
7. Maintain compatibility between old/new applications during rolling deploys.
8. Monitor locks, duration, row counts, and errors.
9. Never alter the production schema manually outside the workflow.

## 5. Flyway: Versioned Migrations

Flyway versioned scripts are typically named:

~~~text
V1__create_products.sql
V2__add_description.sql
V3__backfill_product_description.sql
~~~

Meaning:

- `V`: default prefix for versioned migrations.
- `1`, `2`, `3`: unique, ascending versions.
- `__`: separator between version and description.
- Trailing part: description and `.sql`.

`V1__create_products.sql`:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_products_created_at
ON products(created_at);
~~~

`V2__add_description.sql`:

~~~sql
ALTER TABLE products
ADD COLUMN description VARCHAR(1000);
~~~

`V3__backfill_product_description.sql`:

~~~sql
UPDATE products
SET description = name
WHERE description IS NULL;
~~~

When Flyway runs on a fresh DB, it applies versioned migrations in version order. On an already-migrated DB, previously applied steps do not re-run automatically as new.

### Do Not Edit Applied Migrations

If V2 has already run on staging or production, do not edit V2's contents from:

~~~sql
ALTER TABLE products ADD COLUMN description VARCHAR(1000);
~~~

to:

~~~sql
ALTER TABLE products ADD COLUMN description TEXT;
~~~

thinking Flyway will automatically alter the column type. Applied scripts have recorded checksums/history; editing the file can cause validation to fail.

Instead, add a new migration:

~~~text
V4__alter_description_type.sql
~~~

~~~sql
-- PostgreSQL-specific example
ALTER TABLE products
ALTER COLUMN description TYPE TEXT;
~~~

**Versioned migrations already applied in shared environments are immutable history.** Only edit an older file during unreleased development when the whole team shares a unified test/dev rebuild process.

## 6. Flyway Schema History and Validation

By default, Flyway manages the table:

~~~text
flyway_schema_history
~~~

This table stores migration metadata, version, description, checksum, status, and timestamp per Flyway schema/version.

Logical example:

| version | description | checksum | success |
| --- | --- | --- | --- |
| 1 | create products | ... | true |
| 2 | add description | ... | true |
| 3 | backfill description | ... | true |

A migration run:

1. Scans migrations in configured locations.
2. Reads schema history.
3. Identifies pending migrations.
4. Checks consistency/validation per configuration.
5. Runs pending migrations in order.
6. Records applied/history metadata.

Common commands:

~~~text
flyway info
flyway validate
flyway migrate
flyway repair
~~~

- `info`: view status.
- `validate`: verify applied history against source files.
- `migrate`: run pending steps.
- `repair`: remediate metadata/history after verifying the issue.

These are CLI examples; **do not run these commands against a real database without configuring the right environment and privileges**.

### Why Not Blindly Repair Checksums?

If old V2 created `VARCHAR` while edited V2 says `TEXT`, running `repair` so history accepts the new checksum **does not change the database schema to `TEXT`**.

`repair` does not re-apply DDL or restore data. The right workflow is comparing old vs. new files, verifying actual schema state, and creating a new migration. Use `repair` only with approval and a clear reason.

## 7. Flyway Repeatable Migrations

Flyway supports unversioned migrations, typically named:

~~~text
R__refresh_product_catalog_view.sql
~~~

Repeatable migrations re-run whenever their content checksum changes, usually after pending versioned migrations in a migrate run.

PostgreSQL example:

~~~sql
CREATE OR REPLACE VIEW product_catalog_view AS
SELECT
    id,
    sku,
    name,
    description
FROM products;
~~~

When the view definition changes, the script gets a new checksum and executes again.

Common use cases:

- View definitions.
- Function/procedure definitions.
- Certain reference data that can be recreated idempotently.
- Database objects whose desired state is fully expressed by one script.

**Do not put non-idempotent DML into repeatable migrations**:

~~~sql
INSERT INTO catalog_categories(code, name)
VALUES ('BOOK', 'Book');
~~~

If re-run without conflict handling, it may create duplicates or fail a unique constraint. Repeatables must be designed to re-run safely.

| Type | When It Runs | Suitable For |
| --- | --- | --- |
| Versioned | Once per applied version | Incremental DDL/DML changes |
| Repeatable | When checksum changes | Recreateable view/function/reference definitions |

Do not use repeatables as a shortcut to rewrite versioned migration history.

## 8. Java Migrations in Flyway

Flyway supports writing Java-based migrations in supported versions/configurations. Choose this when:

- Data transformation requires specialized Java logic.
- JDBC/driver-specific operations are needed.
- A process is hard to express in plain SQL.

Trade-offs:

- Depends on runtime/library versions.
- Old Java migrations can break compilation or execution when domain models change.
- Never carelessly use the latest entity class to deserialize an older version's schema.
- Backfilling millions of rows in one transaction can hold locks for a very long time.
- Requires idempotency, checkpoints, retries, and memory control.

For straightforward DDL, versioned SQL is usually easier to read and review.

## 9. Integrating Flyway with Spring Boot

Spring Boot supports Flyway startup migrations when dependencies/configuration match.

Gradle Kotlin DSL example for **Spring Boot versions providing a Flyway starter** and PostgreSQL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.boot:spring-boot-starter-flyway")

    runtimeOnly("org.postgresql:postgresql")
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
}
~~~

**Depending on Spring Boot major version:** Some projects use `org.flywaydb:flyway-core` directly, while newer releases provide a starter. Database-specific Flyway modules also depend on version. Use Spring Boot's compatible BOM/dependency management rather than forcing versions arbitrarily.

Illustrative configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: FROM_SECRET_MANAGER

  flyway:
    enabled: true
    locations: classpath:db/migration
    validate-on-migrate: true

  jpa:
    hibernate:
      ddl-auto: validate
~~~

`FROM_SECRET_MANAGER` is an illustrative placeholder, not a password. Production must inject it via environment/secret store.

Directory:

~~~text
src/main/resources/db/migration/
    V1__create_products.sql
    V2__add_description.sql
    V3__backfill_description.sql
~~~

With matching auto-configuration, Flyway migrations run before Hibernate `EntityManagerFactory` touches the schema. `ddl-auto=validate` then checks mapping compatibility.

### Startup Migration or Deployment Job?

For small applications, startup migrations are convenient. With multiple replicas or heavy DDL, consider a **separate migration job**:

~~~text
CI/CD approval
    ↓
migration job runs once
    ↓
Flyway history updated
    ↓
rollout new application pods
~~~

If the pipeline runs migrations independently, you can disable runtime startup migrations:

~~~properties
spring.flyway.enabled=false
~~~

Do not disable it while forgetting to create the job. If startup migrations remain enabled across many pods, the tool has coordination mechanisms, yet pods may wait on locks, time out, or fail startup.

## 10. Liquibase: Changelogs and Changesets

Liquibase uses a **changelog** containing a sequence of **changesets**.

Example:

~~~text
src/main/resources/db/changelog/
    db.changelog-master.yaml
    changes/
        001-create-products.yaml
        002-add-description.yaml
        003-backfill-description.yaml
~~~

A changeset typically has:

- `id`: changeset identifier.
- `author`: author or team.
- File path: part of full identity.
- `changes`: DDL/DML operations.
- `preConditions`: conditions that must hold before running.
- Context/label: filter changesets by environment/purpose.
- `rollback`: undo instructions where appropriate.

Change identity is generally **file path + author + id**. IDs do not sort sequentially as versions like Flyway; ordering within the changelog is what matters.

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/001-create-products.yaml
  - include:
      file: db/changelog/changes/002-add-description.yaml
~~~

`001-create-products.yaml`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-products"
      author: "catalog-team"
      changes:
        - createTable:
            tableName: products
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: sku
                  type: VARCHAR(60)
                  constraints:
                    nullable: false
                    unique: true
              - column:
                  name: name
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
~~~

`002-add-description.yaml`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-description"
      author: "catalog-team"
      changes:
        - addColumn:
            tableName: products
            columns:
              - column:
                  name: description
                  type: VARCHAR(1000)
~~~

These change types are translated by Liquibase into target database SQL. Inspect generated SQL, especially `autoIncrement`, identity/sequence, indexes, and constraints on a real DB.

## 11. Liquibase History and Locking

By default, Liquibase creates:

~~~text
DATABASECHANGELOG
DATABASECHANGELOGLOCK
~~~

- `DATABASECHANGELOG` records executed changesets and metadata/checksums.
- `DATABASECHANGELOGLOCK` coordinates to prevent uncontrolled concurrent migrations within the same scope.

Example with two pods:

~~~text
Pod A ──► Liquibase update
Pod B ──► Liquibase update on the same database
~~~

Locks coordinate execution, yet one pod's startup may wait or time out. For large products, an independent migration job is usually easier to operate.

**Never delete `DATABASECHANGELOGLOCK` or "release locks" without confirming no migration is currently running.** A valid lock may belong to a long DDL job; breaking the lock carelessly can let two executors mutate concurrently.

## 12. Preconditions in Liquibase

Preconditions check database assumptions before a changeset runs.

Example: the table must exist and the column must not yet exist.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "004-add-external-code"
      author: "catalog-team"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: products
        - not:
            - columnExists:
                tableName: products
                columnName: external_code
      changes:
        - addColumn:
            tableName: products
            columns:
              - column:
                  name: external_code
                  type: VARCHAR(100)
~~~

Meaning: when assumptions fail, **halt** instead of executing blindly.

In Liquibase, `onFail` options can include `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN` depending on supported scope. Do not use `MARK_RAN` to hide an incorrect actual schema: history may mark the changeset applied even though the DDL did not run.

Preconditions can help:

- Confirm a table/column/constraint exists or is absent.
- Check DBMS/version.
- Check a dataset before conversion.
- Block changes violating domain assumptions.

They **do not replace tests, backups, or reviews**, as they cannot predict every runtime, transaction, and concurrency error.

## 13. Contexts and Labels

A system may need seed test data without introducing fake data into production.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "900-seed-demo-products"
      author: "qa-team"
      contextFilter: "@test"
      changes:
        - insert:
            tableName: products
            columns:
              - column:
                  name: sku
                  value: "DEMO-001"
              - column:
                  name: name
                  value: "Demo Product"
~~~

In the test environment:

~~~properties
spring.liquibase.contexts=test
~~~

`contextFilter`/`context` and `@test` syntax depend on the Liquibase version; the concept is requiring the context to be explicitly activated. Follow your project's exact convention.

**Never place a mandatory schema migration in a test-only context** if production needs that schema to run the application.

Labels can group by feature/release, while contexts typically serve environments or scenarios. That is a usage convention; more importantly, review filter configurations so production changes are not skipped.

## 14. Liquibase Checksums, `runOnChange`, and `runAlways`

Liquibase records the checksum of applied changesets. If an old file is edited, the tool may report a checksum validation error.

Related options:

- `runOnChange`: re-runs if the changeset definition changes; suitable for certain view/procedure definitions.
- `runAlways`: runs on every update per configured semantics.
- `validCheckSum`: accepts specified checksums when the reason is verified.
- `clearCheckSums`: adjusts metadata/checksums; does not upgrade the schema.

Never enable `runAlways` on a `CREATE TABLE` changeset or a non-idempotent `INSERT` and expect repeated runs to stay safe.

General rule: **an already-run changeset is history**. If a table needs further changes, create a new changeset. Only use `runOnChange` for objects that can be deterministically and safely re-applied.

## 15. Liquibase Rollback Does Not Guarantee Zero Data Loss

Liquibase allows declaring rollbacks:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "005-add-product-label"
      author: "catalog-team"
      changes:
        - addColumn:
            tableName: products
            columns:
              - column:
                  name: label
                  type: VARCHAR(80)
      rollback:
        - dropColumn:
            tableName: products
            columnName: label
~~~

The defined rollback can drop the `label` column. However, if users have already entered data into that column, **dropping the column loses the new data**.

Distinguish:

1. **Rollback application code:** revert to the previous application version.
2. **Rollback schema:** reverse a DDL change where possible and appropriate.
3. **Data restore:** recover lost data from backups/reference sources.

Some Liquibase change types have auto-generated rollbacks; others require custom SQL/changeset rollback blocks or cannot be fully reversed. Never assume every migration has a safe rollback merely because Liquibase is used.

In production, when errors arise, **rolling forward with a new migration** or using expand–contract is often safer than reversing DDL.

## 16. Integrating Liquibase into Spring Boot

Gradle Kotlin DSL example for Spring Boot versions providing a Liquibase starter:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.boot:spring-boot-starter-liquibase")

    runtimeOnly("org.postgresql:postgresql")
}
~~~

With other Spring Boot versions, `org.liquibase:liquibase-core` may be used directly. Check the BOM and major version documentation.

Configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: FROM_SECRET_MANAGER

  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml

  jpa:
    hibernate:
      ddl-auto: validate
~~~

When using a dedicated migration job with another orchestration mechanism:

~~~properties
spring.liquibase.enabled=false
~~~

Only disable startup migrations when the separate job is guaranteed to run. Do not let both Flyway and Liquibase create/modify the same schema via two independent histories unless a clear ownership architecture exists.

## 17. Startup Order: Spring Boot, Migrations, and Hibernate

Desired sequence:

~~~text
Load configuration / DataSource
               |
               v
Flyway or Liquibase migrate
               |
               v
Hibernate EntityManagerFactory startup
               |
               v
Hibernate schema validate
               |
               v
Repositories and services active
~~~

Spring Boot has dependency ordering for database initialization, yet when manually configuring multiple `DataSource`s, multiple `EntityManagerFactory` instances, or custom startup beans, verify the actual ordering.

Do not let these mechanisms create the production schema simultaneously:

- Hibernate `ddl-auto=create/update`.
- Flyway/Liquibase migrations.
- `schema.sql` or `data.sql` running unexpectedly.
- `import.sql` tied to Hibernate schema creation.

**One actor owns schema changes.** Hibernate `validate` only partially verifies mappings after migrations have been applied.

## 18. Onboarding an Existing Database into Migration Management

A production database has had tables for a long time without a migration tool. You cannot re-run `CREATE TABLE products` as on an empty DB.

Onboarding steps:

1. Inspect the existing schema: tables, columns, indexes, views, triggers, constraints, permissions.
2. Back up and verify the restore procedure.
3. Capture schema state and compare staging vs. production.
4. Choose a baseline version/changesets matching reality.
5. Mark as applied only the steps to which the database **is actually equivalent**.
6. Test the next migration on a copy of the baselined DB.
7. Run Hibernate `validate` and integration tests.
8. Apply to production upon approval.

### Flyway Baseline

Flyway provides `baseline` and `baselineOnMigrate`.

- Baseline operation: records that the existing DB starts management from a specific version.
- Baseline migration: a script type used for baseline workflows in supported versions/tools.
- `baselineOnMigrate`: auto-baselines in configured scenarios; if enabled carelessly, it can mask pointing at the wrong DB/schema.

**Never set `baselineOnMigrate=true` arbitrarily in production.** Verify the exact environment, schema, history, and version.

### Liquibase `changelogSync`

Liquibase has a `changelogSync` workflow to mark changesets as executed without running their SQL during corresponding onboarding scenarios. This **only modifies metadata**; it does not create missing tables/columns.

If the DB does not actually have an equivalent schema, marking everything applied makes history diverge from reality.

## 19. Transactions and DDL Vary by Database

A migration:

~~~sql
ALTER TABLE products ADD COLUMN status VARCHAR(20);

UPDATE products
SET status = 'ACTIVE'
WHERE status IS NULL;
~~~

If the second statement fails, does the database roll back both DDL and DML?

**Depends on the database, operation, and migration tool configuration.**

- PostgreSQL supports transactional DDL for many operations, with exceptions.
- MySQL has DDL with implicit commits or specific atomic DDL mechanics; not every transaction mixing multiple DDL/DML statements rolls back completely.
- Oracle and other engines have their own DDL rules.
- Some online index operations cannot run inside standard transaction blocks.

Flyway/Liquibase coordinate transactions within DB capabilities, but cannot make all DDL transactional.

With Liquibase, `runInTransaction=false` may be needed for certain operations, carrying partial-failure risks. With Flyway, migrations may also need non-transactional execution configured depending on dialect. Never enable it globally for all scripts merely "to make it run".

**Test migration failures on the same DB engine/version as production**, not just H2.

## 20. Creating Indexes on Large Tables Is an Operational Change

SQL statement:

~~~sql
CREATE INDEX idx_orders_created_at
ON orders(created_at);
~~~

can hold locks or generate heavy I/O on tables with large data volumes.

PostgreSQL offers:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders(created_at);
~~~

but that command cannot run inside a standard transaction block. Thus the migration tool must be configured accordingly when using this syntax.

Evaluate:

- Does the DB support online/concurrent operations?
- Does the index build impact writers?
- Is a unique index needed when data currently has duplicates?
- Can it be built during a maintenance window?
- If the index build fails, does the DB leave an invalid object behind?
- Is there sufficient disk/WAL/replication capacity?

**A migration creating an index is also an operational change**, not just adding one line to a SQL file.

## 21. Large Data Backfills Should Not Block Deployment Too Long

Adding a column:

~~~sql
ALTER TABLE orders
ADD COLUMN normalized_customer_name VARCHAR(200);
~~~

followed by:

~~~sql
UPDATE orders
SET normalized_customer_name = UPPER(customer_name);
~~~

on tens of millions of rows can create long transactions, lock contention, massive WAL/redo logs, and replication impact.

A safe plan:

1. Add a nullable column.
2. Deploy code writing the new column for incoming data.
3. Backfill old data in batches with checkpoints.
4. Monitor DB latency, locks, and replication lag.
5. Verify no wrong/`NULL` rows remain.
6. Switch read paths/tighten constraints in an appropriate release.
7. Drop the old structure only once all writers/readers have switched.

For small datasets, a versioned DML migration may suffice. For large datasets, a separate backfill job is easier to pause/resume and avoids prolonged migration startups.

A backfill job should have idempotency, batch sizes, bounded transactions, checkpoints, retries, and race controls with concurrent writers.

## 22. Expand–Migrate–Contract for Rolling Deployments

Renaming column `name` to `display_name`:

~~~mermaid
flowchart LR
    A["App A and old schema"] --> B["Expand: add nullable display_name"]
    B --> C["App B: compatible read/write"]
    C --> D["Backfill data"]
    D --> E["Verify data completeness"]
    E --> F["App C: read new column"]
    F --> G["No old app remains"]
    G --> H["Contract: drop old column"]
~~~

**Expand:**

~~~sql
ALTER TABLE products
ADD COLUMN display_name VARCHAR(200);
~~~

The old application keeps running because `name` is still intact.

**Migrate:**

- New code can dual-write both columns in one transaction.
- Readers have clear fallback for un-backfilled records.
- Backfill old data in batches as needed.

~~~sql
UPDATE products
SET display_name = name
WHERE display_name IS NULL;
~~~

**Contract:**

Only when certain no old apps remain and data is synchronized:

~~~sql
ALTER TABLE products
DROP COLUMN name;
~~~

This step breaks compatibility and can lose data. Separate it from the expand migration, review carefully, and take backups.

Never tighten `NOT NULL` too early if old writers still insert records without filling the new column.

## 23. One Migration Version Does Not Necessarily Map 1:1 to One App Release

Example:

~~~text
App 1.10 requires schema >= V12
App 1.11 requires schema >= V13
App 1.12 is compatible with V13 and V14
~~~

Not every release needs a migration. However, you need an explicit compatibility matrix:

| App Release | Schema V12 | Schema V13 | Schema V14 |
| --- | --- | --- | --- |
| 1.10 | Supported | Possibly if expand-compatible | Probably not |
| 1.11 | No | Supported | Possibly if expand-compatible |
| 1.12 | No | Supported | Supported |

This is an illustrative table. Status must be determined from actual code and tests.

Especially during rolling deploys, multiple application versions may share a database simultaneously. Never write a migration breaking the old version without a migration/release plan for it.

## 24. CI/CD Pipeline for Migrations

Pseudo-pipeline:

~~~yaml
stages:
  - build
  - migration-check
  - integration-test
  - deploy-schema
  - deploy-application
  - smoke-test
~~~

This is not a runnable vendor CI file; it merely illustrates stage order.

**Step 1 — Build/migration check**

- Check format/naming/version/changeset IDs.
- Detect duplicate versions or changeset identities.
- Detect modified already-applied migrations.
- Review dangerous SQL: `DROP`, `TRUNCATE`, `ALTER TYPE`, `NOT NULL`, large indexes.
- Check Flyway/Liquibase dependencies and DB dialect.

**Step 2 — Integration test**

~~~text
Start fresh PostgreSQL container
    ↓
Apply migrations
    ↓
Start Hibernate ddl-auto=validate
    ↓
Run repository/service tests
    ↓
Assert constraints and data
~~~

Also test upgrading from an old snapshot/schema:

~~~text
Restore sanitized old DB state
    ↓
Apply pending migrations
    ↓
Verify data preserved and transformed
    ↓
Run compatibility tests with old/new app versions
~~~

Testing only on a fresh DB can miss duplicates, `NULL`s, FKs, indexes, and production data volume.

**Step 3 — Production deploy**

- Verify target DB/schema.
- Obtain approvals if risky.
- Verified backup/restore plan.
- Single migration executor.
- Log migration ID/version, duration, and status.
- Monitor DB latency, locks, and replication lag.
- Deploy app after schema is compatible.

## 25. Separating the Migration User from the Runtime User

The runtime app generally needs appropriate DML privileges; the migration job needs DDL privileges.

~~~text
migration_user:
  CREATE / ALTER / DROP in permitted schema
  runs via CI/CD or controlled job

app_user:
  necessary SELECT / INSERT / UPDATE / DELETE
  no arbitrary DROP privileges
~~~

Depending on the DB, ownership of schemas, sequences, views, and routines needs extra configuration.

Never commit:

~~~yaml
spring:
  datasource:
    password: production-password-plaintext
~~~

Use secret managers/environment injection. Never log passwords, tokens, or JDBC URLs containing credentials.

**Least privilege and separation of duties** reduce the risk of a runtime application bug accidentally altering the production schema.

## 26. Multiple Databases and Multi-Tenant Schemas

An application may use:

- A primary operational database.
- A reporting database.
- Dedicated schemas per bounded context.
- Multiple schemas per tenant.

You must answer:

1. Which `DataSource` does Flyway/Liquibase use?
2. Which schema holds the history table?
3. Which migrations belong to which schema?
4. What dependencies exist across schemas?
5. Can one executor migrate many tenants?
6. Which Hibernate `EntityManagerFactory` requires which schema version?

Spring Boot supports separate migration `DataSource`s via `@FlywayDataSource` or `@LiquibaseDataSource` in supported versions, or dedicated URL/username configs.

Multi-tenant example:

~~~text
tenant_a -> schema V12
tenant_b -> schema V12
tenant_c -> schema V11
~~~

If each tenant has its own schema, migrations must be orchestrated and reported per tenant. Do not assume one shared schema history table reflects all tenants.

## 27. Schema Drift: Database Diverges from Expected History

Schema drift can happen when someone modifies it directly:

~~~sql
ALTER TABLE products
ADD COLUMN emergency_flag BOOLEAN;
~~~

without a migration file.

Consequences:

- Staging works while production differs.
- New migrations collide with an already-existing column/index.
- A fresh DB cannot reproduce the production schema.
- Hibernate `validate` does not detect all extra objects.
- Lacks audit trail of who changed it and why.

You need:

- Controls over manual DDL.
- Audit logs/changelogs and change management.
- Comparing actual schema against expected schema.
- Reverting or capturing emergency changes into verified migration source.
- Never running `repair`/metadata sync blindly.

**History checksums detect script changes, not necessarily every direct DDL executed in the database.**

## 28. Unique Constraints and Legacy Data

Suppose `products.sku` has duplicates:

~~~sql
SELECT sku, COUNT(*)
FROM products
GROUP BY sku
HAVING COUNT(*) > 1;
~~~

Migration:

~~~sql
ALTER TABLE products
ADD CONSTRAINT uq_products_sku UNIQUE (sku);
~~~

may fail.

Correct workflow:

1. Check for duplicates on a snapshot/staging.
2. Define business rules for cleaning/merging.
3. Inspect foreign keys and referencing sources.
4. Write a reviewed cleanup migration/job.
5. Confirm zero duplicates remain.
6. Add the unique constraint.
7. Test application handling of constraint violations.

Never delete records just to make a migration pass without understanding what business meaning those records carry.

## 29. Migration Failing Midway

Example:

~~~sql
ALTER TABLE products ADD COLUMN status VARCHAR(20);

UPDATE products SET status = 'ACTIVE'
WHERE status IS NULL;

ALTER TABLE products
ALTER COLUMN status SET NOT NULL;
~~~

If the last statement fails, the database may roll back completely or leave partial changes depending on transactional DDL.

Resolution workflow:

1. **Halt the new app rollout** if the schema is not yet compatible.
2. Capture the error, migration ID, `SQLState`, and database/version.
3. Determine whether the transaction rolled back or partially committed.
4. Inspect the history table and schema state.
5. Inspect actual data.
6. Decide on restore/forward-fix/approved manual cleanup.
7. Create a new migration where needed; avoid casually editing applied history.
8. Only repair metadata after the database state is reconciled.
9. Re-run validation/integration tests before continuing deployment.

**Never loop `migrate` endlessly without understanding why it failed.**

## 30. Code Rollback Differs from Database Rollback

Migration example:

~~~sql
UPDATE users
SET email = LOWER(email);
~~~

After commit, original uppercase characters are lost unless preserved elsewhere. There is no simple reverse SQL to know which characters used to be uppercase.

Similarly:

~~~sql
DROP COLUMN legacy_status;
~~~

can lose data. A rollback running only `ADD COLUMN legacy_status` does not bring back old data.

Distinguish:

- **Code rollback:** reverting application version.
- **Schema rollback:** reversing schema changes if feasible.
- **Data restore:** recovering from backups/audit/checkpoints.
- **Roll forward:** a new migration fixing the broken state.
- **Expand–contract:** avoiding the need to roll back destructive DDL in a single release.

Do not treat a migration tool's rollback command support as proof that all data can be recovered.

## 31. Hibernate `ddl-auto=validate` After Migration

Configuration:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Useful for catching certain errors:

- Missing tables/columns required by entity mappings.
- Wrong table/column names due to naming strategy.
- Incompatible SQL types.
- Hibernate pointing to the wrong schema/DB.
- Migrations not applied as expected.

Do not fix production errors by turning on `ddl-auto=update` so Hibernate adds columns itself. Identify which migration is missing or which mapping is wrong and fix it at the proper owner.

`validate` does not guarantee:

- Every index/constraint is right.
- Data migrations are complete.
- Triggers/procedures work.
- DB privileges and row-level security.
- Rollback/compatibility with older applications.
- Absence of drift or history mismatches.

It is an **additional guardrail**, not a replacement for full migration validation.

## 32. Reviewing Entity Mappings and Migrations in the Same Pull Request

Change:

~~~java
@Column(name = "display_name", nullable = false)
private String displayName;
~~~

must accompany a plan:

~~~sql
ALTER TABLE products
ADD COLUMN display_name VARCHAR(200);
~~~

followed by backfill and tightening constraints in the proper phase.

PR review should cover:

- Entity mapping diff.
- New SQL/changelog.
- Constraint/index/data implications.
- Upgrade tests on old data.
- Old/new app compatibility.
- Rollout and failure plan.
- Lock/performance observation per workload.

Do not review SQL syntax alone. Review migrations as production system state transitions.

## 33. Migration Code Review Checklist

| Question | Why It Matters |
| --- | --- |
| Is the ID/version unique? | Prevents conflicts |
| Was an already-run migration edited? | Prevents checksum mismatches |
| Is SQL accurate for production DB? | Dialects differ |
| Right schema/`DataSource`? | Prevents migrating wrong target |
| Any data loss? | `DROP`/`TRUNCATE`/type changes |
| Does `NOT NULL`/`UNIQUE` have data cleanup? | Prevents failures |
| Do indexes/builds cause heavy locks? | Prevents outages |
| Can the old app still run? | Rolling deployments |
| Does backfill need batching? | Prevents long transactions |
| Are DDL privileges right? | Least privilege |
| Can partial failure be recovered? | DDL transaction limits |
| Are backups and approvals in place? | Restore capability |
| Tested fresh and upgrade? | Coverage |
| Are there metrics/stop conditions? | Production safety |

## 34. One Change Written in Both Flyway and Liquibase

Goal: add `description` to the `products` table.

**Flyway `V2__add_product_description.sql`:**

~~~sql
ALTER TABLE products
ADD COLUMN description VARCHAR(1000);
~~~

**Liquibase YAML changeset:**

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "002-add-product-description"
      author: "catalog-team"
      changes:
        - addColumn:
            tableName: products
            columns:
              - column:
                  name: description
                  type: VARCHAR(1000)
~~~

The desired outcome is equivalent, yet:

- Flyway tracks version/script/checksum.
- Liquibase tracks changelog path/author/id/checksum.
- Both must execute on the right schema with the right privileges.
- Both can detect metadata edits after application.
- Neither automatically guarantees data or backward compatibility.
- Neither replaces Hibernate entity mappings.

**Choose one tool as schema owner**; do not run two equivalent independent changes against the same table.

## 35. Real Release Scenario: Adding `display_code`

Requirement: add `display_code` to `Product` with millions of rows while maintaining rolling deploys.

**Release A — Expand:**

~~~sql
ALTER TABLE products
ADD COLUMN display_code VARCHAR(80);
~~~

Old applications still run because the old column is intact.

**Release B — Write compatibility:**

- New application writes `display_code` when creating/updating `Product`.
- Read path falls back for un-backfilled rows.
- Writers/batch jobs are updated.
- Test old/new apps sharing one schema during transition.

**Backfill:**

~~~sql
UPDATE products
SET display_code = sku
WHERE display_code IS NULL
  AND id BETWEEN :startId AND :endId;
~~~

`:startId`/`:endId` placeholders are parameters bound by the job, not raw SQL executed verbatim. The job runs in batches with checkpoints.

**Release C — Switch reads:**

- Check remaining `NULL` count.
- Confirm no old writers remain.
- Switch code to read the new column.
- Monitor errors/replication lag.

**Release D — Contract:**

~~~sql
ALTER TABLE products
ALTER COLUMN display_code SET NOT NULL;
~~~

If an old column needs dropping, do so in a later migration once no app depends on that column.

This workflow shows that a migration tool executes only one part of a release plan. Success also requires code compatibility, backfill, and operations.

## 36. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Hibernate missing table/column | Migration didn't run or hit wrong DB | Check history, `DataSource`, locations |
| Flyway checksum mismatch | Versioned script edited | Restore file or create new version; don't blindly repair |
| Liquibase checksum error | Old changeset edited | Verify path/author/id/checksum |
| Flyway reports non-empty schema missing history | Existing DB not baselined | Verified baseline onboarding |
| Flyway pending skipped | Wrong version/order/location | Check `info`/`validate`/config |
| Liquibase changeset not running | Context/label/precondition/lock/path | Check filters and `DATABASECHANGELOG` |
| Repeatable migration fails second time | Non-idempotent SQL | Fix repeatable design |
| Liquibase lock stuck | Migration running/slow or stale | Verify job before unlocking |
| Partial DDL applied | Non-transactional DDL | Investigate state and approved cleanup |
| Hibernate `update` alters schema | `ddl-auto update` not disabled | Use `none`/`validate` and migration owner |
| Old app breaks after DDL | Compatibility-breaking drop/rename | Expand–contract |
| Index build causes latency | Large DDL/lock | Online strategy, scheduling |
| Adding `NOT NULL` fails | `NULL` data or old writers | Backfill and switch writers |
| Unique constraint fails | Duplicates | Verified data cleanup |
| Staging passes, prod fails | Drift/real data/volume | Test snapshot upgrades |
| Schema rollback loses data | Irreversible `DROP`/data transform | Backup/roll-forward/recovery |
| Multiple pods race to migrate | Concurrent startup migrations | Single migration job |
| H2 passes yet Postgres fails | Dialect/DDL differences | Testcontainers with matching engine |
| Runtime user lacks DDL privileges | Production privilege separation | Dedicated migration credentials |
| Migrated wrong DB | Wrong URL/schema | Guardrails/approval/metadata verification |

## 37. Scenario Exercises

**1. Why not use Hibernate `ddl-auto=update` in production instead of a migration tool?**

Because it lacks migration history, data transformation, approvals, zero-downtime planning, and proper recovery. Use Flyway/Liquibase to own the schema; Hibernate `validate` as an extra check.

**2. Flyway V2 has already run. Should we edit V2 to change `VARCHAR` to `TEXT`?**

No. Create a subsequent V3/V4 migration. Editing an applied file causes history/checksum mismatches.

**3. When should Flyway repeatables be used?**

View/function/procedure definitions that can safely re-run when contents change. Avoid non-idempotent DML.

**4. Does `flyway repair` automatically alter the schema to match an edited file?**

No. Repairing metadata/history does not execute DDL or restore data.

**5. How does Liquibase identify a changeset?**

Changelog file path, author, and id. IDs do not need to be sequential version numbers.

**6. What is `DATABASECHANGELOGLOCK` for?**

Coordinates migration execution to prevent uncontrolled concurrent schema changes.

**7. What are the risks of adding `NOT NULL` immediately on a new column in a multi-million-row table?**

Existing rows have `NULL` and un-updated old writers still insert `NULL`. Expand nullable, backfill, switch writers, then tighten.

**8. Does a YAML rollback using `dropColumn` recover data entered after `addColumn`?**

No. `dropColumn` deletes data in that column; rollback syntax does not guarantee data recovery.

**9. Should multiple pods automatically run migrations at startup?**

Coordination mechanisms exist, yet a separate deployment job is usually easier to monitor, privilege-scope, and retry.

**10. Why is testing on an empty DB insufficient?**

Production has `NULL`s, duplicates, real data, FKs, indexes, and volume. You must test upgrading from old schemas/data.

**11. Does Hibernate `validate` catch all schema drift?**

No. It checks mapping compatibility within supported bounds, without catching all external changes.

**12. Should demo seed data share production migrations?**

No if it is strictly for testing. Use test-only locations or Liquibase contexts explicitly enabled only in tests.

**13. Does DDL always roll back with a transaction?**

No. Depends on database, operation, and tool configuration.

**14. What should be done when renaming a column during a rolling deploy?**

Expand–migrate–contract; keep old/new compatibility until all readers/writers finish switching.

**15. What if DDL was manually modified in production?**

Drift has occurred. Reconcile DB state with source/history rather than merely repairing checksums.

**16. Should one DB user be shared for runtime and migrations?**

Where possible, separate privileges by least privilege to reduce the risk of runtime bugs accidentally modifying the schema.

## 38. Operational Checklist

Before creating a migration:

- Identify DB engine/version and schema owner.
- Choose Flyway **or** Liquibase to own the schema.
- Evaluate entity mappings and old/new app compatibility.
- Design expand/backfill/contract for breaking changes.
- Create migration source with clear name/ID.

Before merging:

- Review DDL, data impact, and lock/index risks.
- Do not edit already-applied migrations.
- Test fresh schema and upgrading old schema.
- Run Hibernate `validate` after migrations.
- Verify backup/recovery plan.

Before production:

- Confirm target DB/schema/tenant.
- Check migration history/changelog.
- Approvals and properly scoped migration credentials.
- Verified backup/restore.
- Single migration executor.
- Monitoring/timeouts/stop conditions.

After production:

- Verify applied versions/changesets.
- Verify Hibernate startup and smoke tests.
- Monitor errors, locks, replication lag, and query latency.
- Record release/migration state.
- Contract only once old dependencies are gone.

## 39. Summary

**Integrating Flyway or Liquibase with Hibernate is not just running a few `ALTER TABLE` statements.** The goal is turning database changes into an auditable history, managed in source control, reviewed/tested/deployed in explicit order, without losing data or breaking running applications.

Core principles:

1. **Hibernate manages entities; the migration tool manages schema evolution.** Production should use `ddl-auto=none` or `validate` per workflow.
2. **One schema has one migration owner.** Do not let multiple initialization mechanisms overlap.
3. **Applied migrations are history.** Use new versions/changesets instead of editing already-executed files.
4. **Checksums/history detect divergence but do not fix the schema themselves.** Repair and metadata sync do not replace DDL.
5. **Test both fresh DBs and upgrading old DBs with data.** These are two different test cases.
6. **DDL and rollbacks depend on the database.** Never assume every `ALTER` rolls back completely.
7. **Zero-downtime requires expand–migrate–contract.** Do not drop columns old apps still use.
8. **Large data backfills need batching/checkpoints and monitoring.** Do not block deployments too long.
9. **Production migrations need clear executors, credentials, and privileges.** Startup migration is only one option.
10. **Hibernate `validate` does not replace schema review, drift detection, or data tests.**
11. **Code rollback, schema rollback, and data restore are three separate things.**
12. **Migration sources, database state, and application releases must stay consistent.**

A sound workflow asks not only **"Does the script run?"** but also **"Which database does it run on, with what data, in what order, can the old app still run, how do we recover on failure, and who is accountable?"**.

## References

- [Spring Boot — Database initialization, Flyway and Liquibase](https://docs.spring.io/spring-boot/how-to/data-initialization.html)
- [Redgate Flyway — Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations)
- [Redgate Flyway — Versioned migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Redgate Flyway — Repeatable migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/repeatable-migrations)
- [Redgate Flyway — Schema history table](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/flyway-schema-history-table)
- [Redgate Flyway — Validate](https://documentation.red-gate.com/flyway/reference/commands/validate)
- [Redgate Flyway — Repair](https://documentation.red-gate.com/fd/repair-277578892.html)
- [Liquibase — What is a Changeset?](https://docs.liquibase.com/community/user-guide-5-0/what-is-a-changeset)
- [Liquibase — Preconditions](https://docs.liquibase.com/community/user-guide-5-0-2/what-are-preconditions)
