# Distinguishing `create`, `create-drop`, `update`, and `validate` by Environment in Hibernate

When starting a Hibernate project, we often encounter this configuration:

```properties
hibernate.hbm2ddl.auto=update
```

Or when using Spring Boot:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: update
```

A single configuration value can decide whether Hibernate **drops old tables**, **creates a new schema**, **attempts to add missing objects**, **only checks compatibility**, or **performs no schema operations** when the application starts. Therefore, this is not a harmless convenience setting: setting the wrong value on a database containing real data can lead to data loss, startup failure, or drift between the entity model and the database.

The four values most critical to distinguish are:

- `create`: **recreates the schema from scratch**, typically starting by dropping the schema objects managed by Hibernate and then creating them anew.
- `create-drop`: recreates the schema like `create` at startup, while also **attempting to drop it when the SessionFactory/EntityManagerFactory closes normally**.
- `update`: compares entity metadata with the database and **attempts to update missing schema elements**; it is not a general-purpose migration system or a safe mechanism for renames or data transformations.
- `validate`: **checks** whether the existing schema satisfies certain mapping requirements; it does not proactively modify the schema.

In real-world systems there is also `none`: Hibernate does not automatically create, update, or validate the schema via this auto-DDL mechanism. For production, the common practice is to manage schema changes with versioned migrations (Flyway/Liquibase or a DBA workflow) and use `validate` or `none` depending on startup policy.

> **Core principle:** `create`/`create-drop` are only suitable when data is disposable; `update` is best suited for controlled local experimentation; `validate` is a layer for detecting mapping divergence, **not a substitute for migrations**; production should have a tested, version-controlled migration workflow with clear rollback/forward-fix plans.

This lesson explains the mechanics, execution order, usage scenarios across dev/test/staging/production, entity change risks, Spring Boot and migration tool integration, startup testing, and common failure scenarios.

## 1. What Is a Schema and Where Does Hibernate Learn About It?

In a relational database, a **schema** comprises many kinds of objects: tables, columns, primary keys, foreign keys, unique constraints, indexes, sequences, views, triggers, check constraints, data types, and access privileges. Not all of these objects are directly mapped or fully managed by Hibernate.

Example of an entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Column(name = "unit_price", nullable = false, precision = 18, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Product() {}
}
```

Hibernate reads the Java annotations and metadata to build a **mapping model**. With a specific Dialect, Hibernate might generate DDL similar to:

```sql
CREATE SEQUENCE product_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE product (
    id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (sku)
);
```

This is only **illustrative DDL**. Sequence names, increments, timestamp types, constraint names, statement ordering, and SQL syntax vary with the Hibernate version, naming strategy, Dialect, and database. Do not treat this example as a default deployment script for all DBMSs.

### 1.1. Mapping Metadata Is Not the Entire Database Design

Hibernate understands objects expressed through mappings, yet an application may also use:

- Partial/functional indexes.
- Materialized views.
- Triggers, stored procedures, and extensions.
- Row-level security.
- Partitioning and tablespaces.
- Advanced check constraints.
- Database-specific JSON/array/vector types.
- Custom grants/roles and policies.
- Audit/history tables outside the mapping.

A single `hbm2ddl.auto` feature cannot replace tools for managing this entire design.

## 2. What Does `hibernate.hbm2ddl.auto` Control?

`hibernate.hbm2ddl.auto` is the familiar property of Hibernate's schema-management tooling. When building the `SessionFactory`, Hibernate can perform the corresponding schema action.

```properties
hibernate.hbm2ddl.auto=validate
```

The specific configuration can come from Hibernate native bootstrap, a persistence unit, Spring Boot, or another framework. **The effective value at runtime** is what matters—not just a single line in one config file.

Conceptual diagram:

```mermaid
flowchart TD
    A["Java entities + mapping"] --> B["Hibernate Metadata"]
    C["Dialect + JDBC DatabaseMetaData"] --> D["Schema management"]
    B --> D
    E["hibernate.hbm2ddl.auto"] --> D
    D --> F{"Mode?"}
    F -->|"create"| G["Drop per mapping + create"]
    F -->|"create-drop"| H["Drop/create, register drop on close"]
    F -->|"update"| I["Attempt to adjust existing schema"]
    F -->|"validate"| J["Compare schema, fail if detected divergence"]
    F -->|"none"| K["Perform no auto schema action"]
```

### 2.1. Do Not Confuse Schema Tooling with Normal DML

This setting primarily affects **DDL** (*Data Definition Language*): `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`, creating sequences/constraints, and similar operations.

Meanwhile, DML (*Data Manipulation Language*) such as `INSERT`, `UPDATE`, and `DELETE` still occurs via `persist`, dirty checking, HQL bulk DML, or JDBC, regardless of whether `ddl-auto` is `validate` or `none`.

For instance, `validate` **does not lock** the application into read-only mode. It merely tells Hibernate not to automatically modify the schema through startup schema management. CRUD transactions can still write data if the database permits.

## 3. Quick Comparison Table of Modes

| Mode | At Startup | On Normal Close | Impact on Old Data | Common Usage |
|---|---|---|---|---|
| `create` | Drops schema objects managed by mapping then recreates them | No additional drop action from this mode | **Risk of wiping data right at startup** | Dev/test with disposable DB |
| `create-drop` | Drops then recreates | Attempts to drop created objects | **Wipes data at startup; schema may also be wiped at shutdown** | Isolated tests, temporary demos |
| `update` | Inspects metadata and attempts partial schema changes | Does not auto-drop on close | Does not intentionally wipe everything, **but must not be treated as a safe migration** | Local prototype/dev with backups |
| `validate` | Checks schema; typically fails startup on detected mismatch | Does not auto-drop | Does not alter schema | Prod-like test environments, staging/prod |
| `none` | Skips auto schema management | Does not auto-drop | Does not change schema | Production with separate migrations |

Both `create` and `create-drop` can destroy existing data **as soon as the application starts**. The most memorable difference between them is that `create-drop` also registers a cleanup step when the factory closes normally.

**Important:** `create-drop` does not guarantee the database will be cleaned up after a crash, killed process, power loss, or network error; shutdown hooks may not execute or may not be permitted by the DB. For reliable test isolation, use a dedicated database/schema created per test run or a container with its own lifecycle.

## 4. `create` Mode: Recreating from Scratch

Configuration:

```properties
hibernate.hbm2ddl.auto=create
```

Conceptual lifecycle:

```mermaid
sequenceDiagram
    participant App as Application
    participant ORM as Hibernate
    participant DB as Database
    App->>ORM: Build SessionFactory
    ORM->>DB: DROP mapped schema objects (if present)
    ORM->>DB: CREATE tables/sequences/constraints
    DB-->>ORM: DDL results
    ORM-->>App: SessionFactory ready
    App->>DB: Normal CRUD
```

### 4.1. The Word `"create"` Is Easily Misunderstood

Many people read `create` and think Hibernate only adds tables if they do not exist yet. In the legacy `hbm2ddl.auto=create` setting, common semantics are **drop-and-create** for schema objects managed by Hibernate, not "create only if missing".

If you want to create a schema without dropping, some Hibernate versions offer a `create-only` mode or an appropriate Jakarta Persistence schema-generation action; verify the **exact version and bootstrap API**. Do not switch from `create` to `create-only` simply by guessing the name, as mode support can differ across release series.

### 4.2. When to Use?

`create` is suitable when:

- You want a clean dataset on every run.
- The database contains only demo or test data.
- The schema generated from mappings is sufficient for tests.
- Data loss is acceptable.
- You have an isolated environment not shared with other applications.

Not suitable when:

- The database holds production data.
- The database is shared across multiple services or test suites.
- There is migration history to preserve.
- Users are actively entering data.
- There are auxiliary tables, triggers, or database features not fully mapped in Hibernate.
- The application account is not allowed `DROP` privileges.

### 4.3. What Happens to Seed Data?

After Hibernate creates a fresh schema, tests can load seed data via fixtures, scripts, or initialization code. Seed data must run **after the schema exists** and before tests use it.

Example:

```sql
INSERT INTO product (id, sku, display_name, unit_price, created_at)
VALUES (1, 'SKU-001', 'Demo keyboard', 450000.00, CURRENT_TIMESTAMP);
```

Depending on ID generation/sequences, inserting manual IDs can conflict with sequences when tests subsequently call `persist`. Test fixtures must manage sequences and IDs consistently; do not assume SQL seeds work identically across every dialect.

## 5. `create-drop` Mode: Schema Tied to Factory Lifecycle

Configuration:

```properties
hibernate.hbm2ddl.auto=create-drop
```

Unlike `create`, Hibernate not only recreates at startup but also attempts to drop the tooling-managed schema when `SessionFactory`/`EntityManagerFactory` closes normally.

```mermaid
sequenceDiagram
    participant T as Test process
    participant H as Hibernate SessionFactory
    participant D as Database
    T->>H: Bootstrap
    H->>D: Drop/create schema
    T->>D: Insert/test/query
    T->>H: Close()
    H->>D: Drop schema objects
    H-->>T: Closed
```

### 5.1. Example for Isolated Integration Tests

```properties
# Only in test profile with a disposable database:
spring.jpa.hibernate.ddl-auto=create-drop
```

Scenario:

1. The test framework opens the ApplicationContext.
2. Hibernate bootstraps and creates the schema.
3. Tests insert fixtures and run assertions.
4. The ApplicationContext closes.
5. Hibernate attempts to drop the schema.

**Note:** if the test framework **caches the ApplicationContext** across multiple test classes, the `create-drop` lifecycle follows the factory/context lifecycle—it **does not automatically reset the schema before each test method**. Each test needs data isolation via transaction rollback, SQL fixture cleanup, or a separate database per test policy.

### 5.2. Typical Hazards

- A test accidentally points to a dev database → data loss.
- Two tests run in parallel sharing a schema → one test closing its factory drops tables for the other test.
- Multiple application instances share a schema → one instance shutting down drops the schema in use by another instance.
- Process crashes → cleanup does not run, leaving the schema behind.
- DB user lacks `DROP` privilege → shutdown throws errors.
- Database contains unmapped tables → cleanup state may not match the author's expectations.

**Never use `create-drop` in shared environments or production.**

### 5.3. An Empty Schema After Testing Is Not the Only Criterion

If the goal is to test migrations and deployability on a schema with real data, `create-drop` is unsuitable because it only tests a schema recreated from mappings, not migration history or the ability to upgrade existing data.

Use `create-drop` for repository/mapping logic tests in a disposable environment; use dedicated migration-based tests for schema version upgrade workflows.

## 6. `update` Mode: Limited Automatic Schema Adjustment

Configuration:

```properties
hibernate.hbm2ddl.auto=update
```

Hibernate attempts to compare current mappings against database metadata and issue some DDL needed to bring the schema closer into alignment.

For example, a field is added to an entity:

```java
@Column(name = "description", length = 500)
private String description;
```

If the column does not exist yet, Hibernate may generate SQL like:

```sql
ALTER TABLE product ADD COLUMN description VARCHAR(500);
```

This is a **development-loop convenience**, not a migration engine that guarantees every entity change translates into an accurate and safe upgrade.

### 6.1. What Can `update` Do?

Depending on the Hibernate version, Dialect, JDBC metadata, and current schema, it may:

- Create new tables that do not yet exist.
- Add some missing columns.
- Create sequences or some required mapping objects.
- Attempt to add constraints/indexes per metadata and schema tooling strategy.
- In some versions/dialects, attempt to alter column types/lengths.

**There is no guarantee** all of the above happen identically across every database. When deterministic results are required, write tested SQL migrations.

### 6.2. `update` Does Not Understand Rename Intent

Initially:

```java
@Column(name = "full_name")
private String fullName;
```

After refactoring:

```java
@Column(name = "display_name")
private String displayName;
```

Hibernate sees that the new metadata needs a `display_name` column. It cannot know for sure whether the developer wanted to:

- Rename `full_name` to `display_name`.
- Keep `full_name` for compatibility with an older system.
- Create a completely new field.
- Transform data between two formats.
- Split one field into two columns.

With `update`, the database may receive a blank new column while old data stays in `full_name`. Java code reading `display_name` gets `NULL`; old data **does not migrate automatically**.

A proper migration must express the intent:

```sql
-- PostgreSQL syntax example:
ALTER TABLE customer
RENAME COLUMN full_name TO display_name;
```

Other DBMSs may have different syntax. If the rename affects multiple services, an *expand-and-contract* plan is also needed rather than a single-step change.

### 6.3. `update` Is Not a Data Transformation Tool

For example, replacing:

```java
private String status;
```

with:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

There is no guarantee that old string values match the new enum without legacy values or typos.

An actual migration might need:

```sql
UPDATE purchase_order
SET status = 'SHIPPED'
WHERE status = 'SENT';

-- Only tighten constraints or change column types after data is normalized
-- and the app is compatible.
```

Hibernate `update` cannot deduce `SENT -> SHIPPED` as a business rule.

### 6.4. `update` Can Fail Midway

If Hibernate creates table A but fails when adding constraint B, the database may retain part of the earlier DDL, depending on the DBMS and transactional DDL support.

Never assume every auto-DDL run is one big transaction with full rollback. Some DBMSs implicitly commit DDL or have distinct semantics. Thus a **partial schema update** can remain after a failed startup.

### 6.5. "Not Dropping Everything" Does Not Mean "No Data Loss"

`update` does not aim to drop the entire schema like `create`, yet column/constraint changes can:

- Be rejected because old data is invalid.
- Cause startup failure due to incompatible length/type.
- Impact indexes, locks, or performance.
- Leave the application unable to read the old column.
- Cause metadata and data to diverge.
- Create schema drift across developer machines.

Treat `update` as a **controlled experimentation utility**, not a data preservation guarantee.

## 7. `validate` Mode: Inspect Without Modifying

Configuration:

```properties
hibernate.hbm2ddl.auto=validate
```

At bootstrap, Hibernate checks mappings against the existing database schema. If a condition supported by the validator does not match—such as a missing table or column, or an incompatible column type—bootstrap may fail.

For example, an entity requires the column:

```java
@Column(name = "unit_price", precision = 18, scale = 2)
private BigDecimal unitPrice;
```

But the `product` table does not yet have `unit_price`. In `validate` mode, Hibernate may throw `SchemaManagementException` or a related bootstrap error instead of adding the column itself.

### 7.1. Why Is `validate` Useful?

- Detects an application running against an unmigrated schema.
- Provides a control check before serving traffic.
- Reduces the risk of new code silently altering the schema.
- Checks partial mapping/entity compatibility after migrations.
- Useful in CI, staging, and environments whose schemas are managed via migrations.

### 7.2. `validate` Does Not Guarantee the Database Is Completely Correct

`validate` typically does not verify everything:

- Does not thoroughly verify whether old data obeys new domain rules.
- Does not replace checking unique/index/foreign key/check constraints with full semantics.
- Does not verify triggers, procedures, grants, row-level security, or extensions.
- Does not guarantee collation/timezone/default values meet requirements.
- Does not prove queries have good execution plans.
- Does not ensure stored data contains valid enum values.
- Does not run migrations and does not fix wrong columns.

Exactly which objects and level of detail are checked depends on the Hibernate version, Dialect, and schema validator implementation.

**`validate` is a mapping-vs-schema smoke check, not a full database acceptance test.**

## 8. `none` Mode: Disable Auto Schema Management

Example:

```properties
hibernate.hbm2ddl.auto=none
```

With this mode, Hibernate does not automatically drop/create/update/validate the schema via this property. However, Hibernate still uses mappings to run normal CRUD, HQL, Criteria, and other operations.

### 8.1. When to Choose `none` Over `validate`?

`none` is suitable when:

- The schema is created/altered by an independent migration pipeline.
- The application is not permitted to run metadata introspection or schema validation at startup.
- The DB user only has DML privileges and the environment is gated by other tests/deployment checks.
- Multiple services share a database, making one service's validator insufficient as an acceptance gate.

Trade-off: the app can start up despite an incompatible schema and only fail on the first query. Therefore, if choosing `none`, you need **migration tests + smoke queries + readiness gates** in the deployment process.

### 8.2. Omitting the Setting Is Not Always Equivalent to `none`

Native Hibernate and Spring Boot may apply different defaults depending on the environment, embedded database, and detected schema managers. **Do not assume omitting the configuration line necessarily means `none`.**

For important environments, set an **explicit** value and verify the effective runtime configuration.

## 9. Example: Application Changing an Entity Across Three Versions

Suppose `Product` V1:

```java
@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;
}
```

V2 adds a field:

```java
@Column(name = "price", precision = 18, scale = 2)
private BigDecimal price;
```

V3 renames a field and tightens a constraint:

```java
@Column(name = "display_name", nullable = false, length = 200)
private String displayName;

@Column(name = "price", nullable = false, precision = 18, scale = 2)
private BigDecimal price;
```

Under the different modes:

| Change | `create`/`create-drop` | `update` | `validate` |
|---|---|---|---|
| Start V1 on empty DB | Creates V1 table | May create V1 table | Fails if table does not exist |
| V1 → V2, add nullable column | Drops then creates V2; **V1 data lost** | May add column | Fails if column missing |
| V2 → V3, rename `name` | Drops then creates V3 | May add `display_name`, keep `name`; does not migrate data | Fails if `display_name` missing |
| V2 → V3, `price` becomes `NOT NULL` | Creates new `NOT NULL` table, data lost | Does not guarantee tightening constraint or backfill | Does not guarantee full nullability check |
| Rollback V3 → V2 | Drops/creates V2 again | No real migration rollback | May fail or pass depending on schema |
| Add specialized index | Only parts supported by schema mapping/tool | Does not guarantee standard change | Does not guarantee detection |

Lesson: **schema tooling modes contain no knowledge of the data transition journey from V1 to V2 to V3.** That is the responsibility of versioned migrations.

## 10. DDL at Startup Is an Operational Action, Not Just a Java Annotation

Changing `@Column(nullable=false)` in source code looks like a small Java refactor. In a real database, changing `NOT NULL` may require:

- Scanning millions of rows for `NULL`.
- Backfilling data.
- Locking the table or rebuilding tables/indexes.
- Considering replication lag.
- Updating older application instances still writing `NULL`.
- Checking lock hold duration.
- Deploying application and schema changes in the right order.

Hibernate `update` cannot automatically determine an optimal operational strategy based on data, system load, and zero-downtime requirements.

### 10.1. A Proper Migration Plan

Instead of tightening `NOT NULL` immediately:

1. Add a nullable column via migration.
2. Deploy code writing the new value alongside old compatibility.
3. Backfill old data in batches.
4. Verify no `NULL`s remain.
5. Tighten `NOT NULL` via migration with a lock plan.
6. Remove compatibility code once all instances are upgraded.

This is an example of **expand-and-contract**. Do not apply the steps mechanically to every DBMS; inspect specific DDL locking and constraints.

## 11. Plain Hibernate Configuration

When bootstrapping Hibernate without Spring Boot, it can be configured via property:

```properties
hibernate.connection.url=jdbc:postgresql://localhost:5432/app_dev
hibernate.connection.username=app_user
hibernate.connection.password=...
hibernate.hbm2ddl.auto=validate
```

Programmatic example:

```java
StandardServiceRegistry registry =
    new StandardServiceRegistryBuilder()
        .applySetting(
            "hibernate.hbm2ddl.auto",
            "validate"
        )
        .build();
```

The snippet only illustrates passing the property; a complete bootstrap also needs a JDBC datasource/connection provider, mapping metadata, service registry lifecycle, and resource handling.

### 11.1. Avoid Multiple Conflicting Configuration Sources

A project may declare properties in:

- `hibernate.cfg.xml`.
- `persistence.xml`.
- JVM/system properties or environment variables.
- Spring Boot `application.yml`.
- Deployment charts/Helm/Kubernetes ConfigMaps.
- Test property overrides.
- Bootstrap code.

When runtime behavior is unexpected, inspect the **effective configuration** per framework/version precedence. A correct source file does not prove the production container is using the right profile.

Never write real database passwords into repositories or logs just to diagnose a mode.

## 12. Spring Boot Configuration: `spring.jpa.hibernate.ddl-auto`

Spring Boot commonly uses:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

The `spring.jpa.hibernate.ddl-auto` configuration value is used by Spring Boot to control Hibernate schema tooling. In Spring Boot, you may also see:

```properties
spring.jpa.properties.hibernate.hbm2ddl.auto=validate
```

**Do not set both configuration paths to opposing values.** Choose one consistent approach, use profiles, and inspect runtime config. Binding/precedence mechanisms must be verified against the actual Spring Boot version.

### 12.1. Local Profile

```yaml
# application-local.yml
spring:
  jpa:
    hibernate:
      ddl-auto: update
```

Use when the local database is recoverable, every developer understands the limits of `update`, and actual schema changes are committed as migrations before merge/release.

If a development team needs consistency, using migrations even locally is often better than `update` to avoid every machine having a different state.

### 12.2. Test Profile Using a Temporary DB

```yaml
# application-test.yml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
```

Safe only when the datasource **definitely** points to a test-dedicated disposable database/schema. With Testcontainers, pin the DBMS version and avoid sharing a schema across tests running in parallel.

### 12.3. Staging/Production

```yaml
# application-prod.yml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

When using a migration tool, ensure migrations run **before Hibernate validation** and before the app is ready to receive traffic. If the validator is incompatible with a specialized schema managed separately, consider `none` paired with clear acceptance tests rather than enabling `update` to "auto-fix".

## 13. Do Not Rely on Spring Boot Defaults by Intuition

Across common Spring Boot lines, the default Hibernate DDL mode can vary depending on whether the datasource is an embedded database (like H2/HSQLDB/Derby), whether Flyway/Liquibase/a schema manager is present, and the Boot version. Common cases behave like:

- Embedded database used for demos/tests without a schema manager: Boot may choose `create-drop`.
- External database: Boot generally does not auto-drop/create the schema unless configured.
- With Flyway/Liquibase: Boot adjusts schema initialization to avoid overlapping responsibilities.

However, **do not treat this as an immutable contract across all Spring Boot versions**. In important applications, set `ddl-auto` explicitly per profile and verify startup logs.

### 13.1. Changing the Datasource Can Change Behavior

A test initially uses embedded H2. Later, CI switches to a PostgreSQL container. If the project relied on defaults rather than explicitly setting `ddl-auto`, the same test may:

- Previously have had its schema auto-created.
- After switching datasources, Hibernate does not create the schema.
- The test fails due to missing tables.

This is an environment configuration issue, not necessarily a wrong mapping.

## 14. Separating Schema Responsibilities: Hibernate and the Migration Tool

An easily operable architecture:

```mermaid
flowchart LR
    A["Versioned migration files"] --> B["Flyway/Liquibase or DBA pipeline"]
    B --> C["Database schema"]
    D["Hibernate entity mapping"] --> E["Schema validate"]
    C --> E
    E --> F{"Matches?"}
    F -->|"Yes"| G["Application ready"]
    F -->|"No"| H["Fail startup / deployment gate"]
```

Roles:

- **Migration tool:** manages *change history*, versions, checksums, ordering, and rollback/forward-fix policies.
- **Hibernate mapping:** defines the object model and data mapping.
- **Hibernate validate:** checks partial mapping-to-schema compatibility.
- **Database constraints:** protect data integrity while the app runs.
- **Deployment pipeline:** decides migration timing, rollback, and traffic cutover.

Do not let Hibernate `update` compete with Flyway/Liquibase to create the same tables/columns.

## 15. First Flyway Migration Example

Suppose PostgreSQL is used. A migration named:

```text
src/main/resources/db/migration/V1__create_product_table.sql
```

Illustrative content:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT uk_product_sku UNIQUE (sku)
);

CREATE SEQUENCE product_seq
    START WITH 1
    INCREMENT BY 50;
```

You must synchronize real names/optimizers/sequence mappings with the Hibernate version and DBMS. Do not assume a sequence increment of 50 fits if the entity mapping uses a different `allocationSize`.

### 15.1. Migration Adding a Column

```text
V2__add_product_description.sql
```

```sql
ALTER TABLE product
ADD COLUMN description VARCHAR(500);
```

A migration is an explicit step whose SQL can be reviewed and whose impact can be assessed. After V2 runs, Hibernate `validate` can help detect whether a new mapping is incompatible with the newly migrated schema.

### 15.2. Migration Modifying Data

```text
V3__backfill_product_description.sql
```

```sql
UPDATE product
SET description = 'No description yet'
WHERE description IS NULL;
```

For very large tables, running a full `UPDATE` in a single transaction can cause locks/bloat and affect traffic; design batched backfills and test against the DBMS. A migration version is only the **unit orchestrating the change**; it does not automatically make every DML statement safe or fast.

## 16. Why You Should Not Combine `update` with Flyway/Liquibase

Suppose entity V2 needs a new `description` column, but migration V2 has not been applied yet.

If the app starts up with `update` before the migration tool runs, Hibernate may create that column itself. Then the migration:

```sql
ALTER TABLE product ADD COLUMN description VARCHAR(500);
```

fails because the column already exists. Or the tool records a version different from the actual schema state, causing change history to no longer reflect the database.

Even if the migration writes `ADD COLUMN IF NOT EXISTS` and ignores the error, schema management remains split in two:

- Who owns creating the column?
- What does the historical migration checksum mean?
- Can the schema be recreated from migrations?
- Who creates constraints/indexes and backfills data?
- How do you prove staging matches prod?

Principle: **one owner for application DDL per environment**. In managed environments, the migration pipeline is the owner; Hibernate only validates or stays out of the way.

## 17. Schema Validation Should Occur After Migrations

A sound boot/deploy order:

```text
Provision database
    ↓
Apply migrations V1..Vn
    ↓
Start application with ddl-auto=validate
    ↓
Hibernate checks mapped schema
    ↓
Health/readiness checks
    ↓
Route traffic
```

In Spring Boot, the integration between Flyway/Liquibase and JPA usually arranges an appropriate initialization order, though it depends on versions/configuration. If migrations run as an external job, manage dependencies explicitly so the application does not start early against an old schema.

### 17.1. When Validate Fails

Do not react by changing `validate` to `update` in production just "to make the app start". Instead:

1. Identify the runtime DB URL/schema/catalog and credentials.
2. Check applied migration versions.
3. Inspect which object Hibernate reports as missing/mismatched.
4. Compare entity mapping and migrations.
5. Check naming strategy/Dialect/versions.
6. Fix the migration or mapping intentionally.
7. Re-run tests on a database with sample data.
8. Restart with `validate`.

Only switch to `none` if there is a valid reason and an alternative acceptance gate—never to mask a mismatch.

## 18. `create`/`create-drop` and `import.sql`

Hibernate has an import script mechanism used alongside schema creation in certain configurations/versions, commonly referenced via an `import.sql` file on the classpath. With a schema created from scratch, the script may be executed after tables are created.

However, note:

- Script triggering conditions depend on the Hibernate version/config.
- Seed scripts can execute unexpectedly if packaged into a production artifact.
- If the schema is dropped/recreated, seed data will be reloaded.
- SQL scripts must match the Dialect and ID generation.
- Behavior differs from Spring Boot `data.sql` or Flyway migrations.
- Tests can fail if seeding uses a schema not yet created.

**Do not put production data or secrets into `import.sql`.** Place fixtures in test resources or managed migrations to avoid accidental seeding at app startup.

### 18.1. Three Easily Confused Seed Mechanisms

| Mechanism | Who Runs It? | Appropriate Purpose |
|---|---|---|
| Hibernate `import.sql` / import tooling | Hibernate schema generation per supported config | Demos or tests when schema is created fresh |
| Spring Boot `schema.sql`/`data.sql` | Spring SQL initialization | Simple profile-based DB bootstrapping |
| Flyway/Liquibase data migration | Migration runner | Versioned, audited reference/transformation data |

Do not enable all three without defining order and responsibilities; doing so can create duplicate tables/columns/rows or fail because the schema is not ready.

## 19. Spring `schema.sql`, `data.sql`, and Initialization Order

Spring Boot supports SQL initialization for a datasource using properties such as:

```properties
spring.sql.init.mode=always
```

In some configurations/versions, there is also:

```properties
spring.jpa.defer-datasource-initialization=true
```

The second property affects SQL initialization ordering relative to JPA initialization. Check the exact documentation for the Spring Boot version in use.

If Hibernate `create` and `schema.sql` both contain `CREATE TABLE product`, a "table already exists" error may occur. If `data.sql` runs before Hibernate creates the tables, a "relation/table not found" error may occur.

In serious applications using Flyway/Liquibase, avoid letting parallel SQL init create the primary schema unless it is for controlled testing purposes.

## 20. Role of Dialect and Naming Strategy

A Java entity:

```java
@Column(name = "created_at")
private Instant createdAt;
```

Hibernate uses the Dialect to select SQL types and identifier quoting. The naming strategy can transform Java names into database names when mappings do not specify names explicitly.

Example:

```java
private String displayName;
```

One naming strategy might generate the column `display_name`; another might keep `displayName`.

### 20.1. Why Does Validate Fail Even Though "the Column Exists"?

Causes:

- The app connected to the wrong database.
- Different default schema/catalog.
- Different naming strategies between test and prod.
- Typo in `@Column(name = "...")`.
- Identifier is quoted or the database folds case.
- DBMS type differs from Dialect/version expectations.
- Upgraded Hibernate expects a different sequence/identity.
- Database user lacks permissions to read required metadata.

Do not change database DDL by guesswork before confirming the actual schema the application is connecting to.

### 20.2. Hibernate Versions Can Change SQL Mapping

When upgrading Hibernate ORM, default type mappings can change (for example, certain temporal types, enums, UUIDs, or sequence strategies). A schema accepted by `validate` in an older version may be evaluated differently by a newer version.

Therefore, regression testing for a Hibernate upgrade requires **migration + `validate`** on the target DBMS, not just Java unit tests.

## 21. Do Not Treat H2 as Identical to the Production DBMS

A test with H2 and `create-drop` proves Hibernate can create the corresponding schema in H2 under that configuration. It does not guarantee:

- PostgreSQL has the same data types.
- MySQL understands the same check constraints.
- Oracle handles identifier lengths identically.
- SQL Server allows the same `ALTER COLUMN`.
- Index/collation/`NULL` semantics are identical.
- Production migrations will run cleanly.
- DDL transactional behavior is the same.

For critical schema/DDL features, use integration tests on the **DBMS family/version matching production**, such as Testcontainers. Do not assume a container running the `latest` tag suffices to reproduce your environment.

### 21.1. A Useful Test Matrix

| Test | Database | Schema Strategy |
|---|---|---|
| Unit tests not needing DB | No DB | Not applicable |
| Fast repository tests | H2/HSQL or dedicated DB container | `create-drop` if data is disposable |
| Hibernate mapping smoke test | Target DBMS | Migration + `validate` |
| Migration test from V(n-1) to Vn | Target DBMS with fixture data | Apply migration + `validate` |
| Staging deployment test | Independent staging database | Migration pipeline + `validate`/`none` |
| Production | Production database | Approved migration, app `validate`/`none` |

Distinguish between **testing new mappings** and **testing upgrades on a database with existing data**. Those two problems are not equivalent.

## 22. Environment Settings: Decision Matrix

| Environment | Mode to Consider | Reason |
|---|---|---|
| New local prototype, disposable data | `create` or `create-drop` | Quick schema creation, easy reset |
| Local keeping personal data regularly | Migration + `validate`; `update` only when accepting risks | Preserves data and reduces drift |
| Automated tests with ephemeral DB | `create-drop` or migration + cleanup | Clear test isolation |
| CI running schema/migration tests | Migration + `validate` | Ensures scripts and mappings stay aligned |
| Staging/pre-production | Migration + `validate` | Simulates release flow |
| Production | Migration + `validate` or `none` | Prevents app from altering schema itself |
| Shared database across multiple services | Migration managed by schema owner, `validate`/`none` | Prevents app from dropping/altering other services' tables |
| Read-only data warehouse/reporting | Usually `none`, or `validate` if suitable | Do not grant DDL privileges to the application |

These are **architectural recommendations**, not mechanical rules. A team may choose `none` for production because validation requires metadata privileges the runtime role lacks. What matters is having verification checks outside Hibernate.

## 23. Example Spring Boot Profiles

Structure:

```text
src/main/resources/
    application.yml
    application-local.yml
    application-test.yml
    application-staging.yml
    application-prod.yml
```

Base configuration:

```yaml
# application.yml
spring:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
```

Local profile:

```yaml
# application-local.yml
spring:
  jpa:
    hibernate:
      ddl-auto: update
```

Test profile, ephemeral database only:

```yaml
# application-test.yml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
```

Production profile:

```yaml
# application-prod.yml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

Assume the production migration tool runs before app startup. Some systems prefer `none` to avoid depending on startup schema validation; in that case, use another gate such as integration migration verification or smoke queries.

### 23.1. Things to Confirm

- Which profile is actually active?
- Does container/cloud configuration override files?
- Which DB does the datasource URL point to?
- Are there multiple datasources/EntityManagerFactories?
- Do Spring test properties override `ddl-auto`?
- Is the migration tool enabled in the right profile?
- Are there dynamic tenant schemas?

Do not use a profile named `"test"` as proof that the DB is a test DB; **the DB address and DDL privileges determine the actual risk**.

## 24. Guardrails Against Accidentally Running Destructive Modes

Because a single `create` value can have major consequences, establish multiple layers of defense:

1. **Production role lacks `DROP`/`ALTER`/`CREATE` privileges** when not needed.
2. Production config explicitly sets `validate` or `none`.
3. CI/deployment policies reject `create`/`create-drop`/`update` values in production environments.
4. Separate databases and credentials for test/dev/prod.
5. Test databases have dedicated names/namespaces and lifecycles.
6. Secrets are injected per environment, never stored in test resources.
7. Migration runner uses dedicated credentials with DDL; app runtime uses minimal DML privileges.
8. Log the effective mode and masked JDBC database identity, without logging secrets.
9. Maintain backups/snapshots and perform restore drills.
10. Have a review process for Hibernate mapping changes and migrations.

### 24.1. Example Startup Guard

Configuration check idea:

```java
String activeEnvironment = environmentName;
String ddlMode = configuredDdlMode;

if ("production".equals(activeEnvironment)
        && Set.of("create", "create-drop", "update")
                 .contains(ddlMode)) {
    throw new IllegalStateException(
        "Unsafe Hibernate schema mode in production"
    );
}
```

This is a pseudo-application guard: `environmentName` and `configuredDdlMode` must come from the **effective** configuration source, and the guard must run **before Hibernate SessionFactory initializes DDL**. If the guard runs too late (after JPA beans), the schema may already have been dropped. The strongest guardrails remain **DB permissions + deployment policies**.

## 25. Multiple Instances and Concurrent Startup

Suppose a service has 5 replicas using the same database. During rollout, all 5 instances start close together.

With `create` or `create-drop`:

- Instance A drops/creates.
- Instance B also drops/creates.
- Instance C may be querying while tables are dropped.
- When A shuts down, `create-drop` can wipe the schema for the entire cluster.

With `update`:

- Multiple instances may issue the same DDL.
- Race conditions between metadata checks and `ALTER TABLE`.
- One instance sees a missing table and creates it; another also tries to create it.
- Database locks/migration conflicts can fail startup.

Therefore, in multi-replica systems, **schema migration should be coordinated once** via the migration tool's locking/serialization or deployment pipeline—never left to individual app instances updating the schema at startup.

### 25.1. `validate` Across Multiple Instances

`validate` does not proactively `ALTER` the schema, so it is generally less risky when multiple instances start. However, there is still metadata reading overhead, and if the schema is mid-migration, some instances may fail startup due to a mismatch. Coordinating migration and rollout order remains necessary.

## 26. Zero-Downtime Deployment and Backward Compatibility

In rolling-deploy systems, old and new apps may run simultaneously. Migrations must consider the **compatibility window**.

Example renaming `product.name` to `product.display_name`:

**Unsafe when changing only Java mapping:**

```text
Old app -> reads/writes column name
New app -> reads/writes column display_name
DB -> has only one column
```

During rolling deployment, at least one version may fail.

### 26.1. Expand-and-Contract

An illustrative strategy:

1. Migration adds nullable `display_name`, keeping `name`.
2. New app is compatible with both columns or performs controlled dual-write.
3. Backfill from `name` to `display_name`.
4. Deploy enough instances using the new column.
5. Verify data and read/write paths.
6. Migration tightens new constraints when safe.
7. Migration drops `name` in a later release.

Hibernate `update` cannot manage compatibility between two running versions. `create` is even less appropriate.

### 26.2. Migration Rollback Is Not Just Reversing DDL

If a column containing data has been dropped, `ALTER TABLE ADD COLUMN` does not restore the old data. If data has been transformed, the old version may no longer be able to interpret it.

Many teams choose **forward-fix** rather than trying to auto-rollback every migration. Whichever strategy is chosen, conduct backup/restore rehearsals and test deployment logic.

## 27. Does `validate` Detect Schema Drift?

`validate` can detect **some** differences between entity metadata and the DB schema. However, if the database has an extra column not mapped by any entity, Hibernate typically does not treat it as a fatal error. It also may not check every detailed index or constraint.

Example:

```sql
ALTER TABLE product ADD COLUMN obsolete_flag BOOLEAN;
```

If mappings do not use `obsolete_flag`, the validator may still pass. Thus `validate` does not prove the database was built strictly from the current migration history.

To detect drift more thoroughly, you can:

- Verify migration history/checksums.
- Snapshot the schema using database tooling.
- Compare schema dumps/canonical models.
- Verify critical constraints/indexes with integration tests.
- Restrict DDL privileges and manual changes.
- Monitor drift alerts in database administration.

**The goal of `validate` is ORM compatibility within tooling limits, not certifying that "every DB DDL detail is 100% compliant".**

## 28. Observing What Schema Tooling Is Doing

In dev/test environments, enable appropriate logging to see the DDL Hibernate generates. Distinguish between:

- SQL DDL executed by schema management at boot.
- SQL DML executed by the app during requests/transactions.
- SQL migrations executed separately by Flyway/Liquibase.
- SQL init scripts executed by Spring Boot.

Example:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

With Spring Boot, you can configure loggers for Hibernate schema tooling according to the version in use. Category names vary across release series, so check runtime documentation if detailed logging is needed.

### 28.1. Information to Record During an Incident

- Hibernate ORM version.
- Spring Boot/framework version.
- Effective `ddl-auto` mode.
- Masked datasource URL (credentials hidden).
- Database product/version.
- Dialect class.
- Default schema/catalog.
- Migration tool/version and migration history.
- Exact SQL causing the error.
- How many objects changed before failure.
- Most recent backup/snapshot.
- How many app replicas started simultaneously.

Do not enable logging of all sensitive bind values solely to diagnose schema modes.

## 29. When the Application Encounters `"table already exists"`

Typical causes:

- `create`/`create-drop` ran on a schema containing objects that drop could not handle.
- Spring `schema.sql` and Hibernate both create tables.
- Flyway migration and `update` both create a column.
- Two app instances run schema update simultaneously.
- Earlier manual DDL created a table with the same name but different casing/schema.
- Hibernate mapped a table name colliding with an existing object.
- Insufficient `DROP` privileges caused cleanup to fail, then `CREATE` collided.

Troubleshooting steps:

1. Verify the target database/schema.
2. Verify the DDL owner.
3. Read DDL SQL and migration logs.
4. Check database privileges.
5. Separate duplicate initialization mechanisms.
6. Never drop carelessly on a DB with data.

Do not conclude "Hibernate is broken" just from `"table already exists"`.

## 30. When the Application Encounters `"missing column"` During Validate

Illustrative error:

```text
Schema-validation: missing column [display_name]
in table [customer]
```

Distinguish the scenarios:

- The corresponding migration has not run yet.
- The app connected to the wrong DB/schema.
- Mappings use a different naming strategy than migrations.
- The table resides in a different catalog/schema.
- The actual column has a different name due to quoted identifier/case.
- The new entity version is incompatible with the deployed DB version.
- Validation ran before migrations.

Do not resolve this with `ddl-auto=update` in production. Find the **exact mismatch**, fix the migration or mapping, run tests on a copy/staging database, and then deploy.

### 30.1. Sequence Mismatch

If the DB lacks a sequence required by an entity, Hibernate may fail validation or throw errors on insert depending on version and validator capability. When switching identifier strategy from identity to sequence, a special migration and careful handling of existing ID values are required.

Default sequence names generated by Hibernate can vary by naming strategy or version. To avoid surprises, define `@SequenceGenerator` explicitly when appropriate for the domain:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_id_gen"
)
@SequenceGenerator(
    name = "product_id_gen",
    sequenceName = "product_seq",
    allocationSize = 50
)
private Long id;
```

Migrations must configure the sequence/allocator accordingly. Do not rely on `validate` to verify every sequence allocation and concurrent writer scenario.

## 31. Generating Schema Scripts Without Applying Immediately

Some organizations forbid runtime applications from executing DDL. Hibernate/Jakarta Persistence provide APIs and properties to **generate schema scripts** instead of executing directly on the database in supported versions/bootstraps.

Common standard Jakarta Persistence keys include:

```properties
jakarta.persistence.schema-generation.database.action=none
jakarta.persistence.schema-generation.scripts.action=create
jakarta.persistence.schema-generation.scripts.create-target=build/generated-schema.sql
```

This illustrates configuration direction. Exact values and target/resource specification can differ across providers, build environments, and versions; check the corresponding Jakarta Persistence/Hibernate documentation.

### 31.1. Generated Scripts Are for Review, Not Automatic Migrations

Even if a generated schema script runs on an empty database, it **does not express how to upgrade** a database containing data. To turn a script into a migration, you need to:

- Inspect the diff from the current schema.
- Identify renames/data backfills.
- Review SQL DDL/locking/indexes.
- Define ordering and preconditions.
- Test against representative data.
- Bring it into the versioning system.

Do not use V3's `generated-schema.sql` as a file replacing an entire V2 production schema.

### 31.2. Avoid Confusing Parallel Schema Generation Settings

Hibernate-specific `hibernate.hbm2ddl.auto` and standard `jakarta.persistence.schema-generation.*` may both be supplied. Precedence, actions, and combinability depend on provider/version. If one place requests `none` while another requests `create`, results can be unexpected.

In real projects, choose one clear schema management mechanism and check effective settings rather than scattering conflicting properties across multiple layers.

## 32. Less Common Modes: `create-only`, `drop`, and JPA `drop-and-create`

Beyond the four main modes, some Hibernate series accept other schema management actions, such as:

- `none`.
- `create-only`: create schema without dropping first per that mode's semantics.
- `drop`: only drop schema objects.
- `create` and `create-drop`.
- `update` and `validate`.

In Jakarta Persistence schema generation, action names can include `none`, `create`, `drop`, and `drop-and-create`. **Do not directly confuse JPA action names with Hibernate `hbm2ddl.auto` values.** The same word `create` in the two configuration mechanisms can have different rules regarding dropping beforehand.

These specialized modes typically serve tooling, tests, or script generation. For environments with important data, prefer coordinated migrations.

## 33. Database Permissions and the Least Privilege Principle

A production design commonly uses **two account types**:

| Role | Recommended Privileges | Purpose |
|---|---|---|
| Migration role | Necessary DDL privileges per migration | Execute approved schema changes |
| Application role | DML and `SELECT` privileges on required objects | Serve normal traffic |
| Read-only/report role | Required `SELECT` | Reporting, analytics, read queries |

Do not grant `DROP TABLE`/`ALTER TABLE` to the application role unnecessarily. That way, even if config is accidentally changed to `create`, the database can reject DDL. This mitigates impact but **does not replace** config controls: startup still fails and DDL may have executed partially if the role still had privileges on certain objects.

### 33.1. Metadata Privileges for `validate`

`validate` needs to read schema metadata. Most systems can let the app read required metadata, though locked-down environments may hit introspection errors. If this conflicts with policy, choose `none` and move schema validation into the pipeline using separate credentials.

Do not grant DDL privileges in production just because a validator failed due to hidden metadata; identify which privilege is missing first.

## 34. Multiple Schemas, Catalogs, and Multi-Tenancy

An application may use:

- One database, one schema.
- Multiple schemas within the same database.
- Multiple databases per tenant.
- Multiple persistence units/datasources.

`default_schema`/`default_catalog` settings or multi-tenancy mechanisms can affect where Hibernate looks for/drops/creates tables.

### 34.1. Why Is This Especially Dangerous with `create-drop`?

If an `EntityManagerFactory` uses a shared schema or a misconfigured default schema, `create-drop` may operate on a schema not meant for that test.

With schema-per-tenant multi-tenancy, migrating each tenant requires a dedicated process: tenant list, migration versions, locks, monitoring, and failed-tenant handling. Hibernate boot-time auto-DDL on a single default schema does not solve the migration lifecycle for every tenant.

### 34.2. Schema Identification Checklist

Before any DDL:

1. Database server and port.
2. Database/catalog.
3. Default schema.
4. Database role/current user.
5. List of tables belonging to the application.
6. Are there shared objects?
7. Which schema holds the migration history table?
8. Do other tenants share the same server/schema?

Especially when environments use similar default naming, checking only the table name is insufficient to identify the target safely.

## 35. Recovering After Accidentally Running `create`

Suppose a production instance accidentally boots with `ddl-auto=create` and drops tables/data managed by Hibernate.

Treat this as a **data incident**, not a routine build failure.

### 35.1. Conceptual Response Steps

1. **Stop instances** running the destructive mode to halt further changes.
2. Restrict new traffic/writes and isolate the blast radius.
3. Inspect the DDL SQL executed and the current schema.
4. Preserve logs, timestamps, and backup metadata for analysis.
5. Identify an appropriate snapshot/point-in-time recovery point.
6. Restore into an isolated environment first to verify completeness.
7. Build a cutover and reconciliation plan for writes occurring after the incident.
8. Verify constraints, row counts, and critical business invariants.
9. Reopen traffic only after sign-off from data owners.
10. Add deployment guardrails/permissions to prevent recurrence.

**Never recommend running `update` on a just-dropped database as a way to recover data.** Auto schema generation only builds structure; it does not restore lost rows. Depending on the DBMS, backup restore/PITR and reconciliation are required.

### 35.2. Why DDL Rollback Is Unreliable

Some DBMSs have transactional DDL within certain bounds; others implicitly commit or have limitations. Hibernate schema tooling is not a transaction coordinator for a migration-style DDL sequence. Do not treat a `"startup exception"` as proof that the database returned to its original state.

## 36. Backups and Migration Tests Before Deployment

A safe migration workflow requires:

- Verified backups or snapshots.
- Periodic restore tests.
- Recovery time aligned with RTO/RPO.
- Reviewed versioned migrations.
- Forward-migration tests on a schema with data.
- Testing against the production database version.
- Checking lock durations and resource usage.
- A contingency plan if a migration fails midway.
- Old/new app compatibility planning.
- Post-deploy monitoring.

### 36.1. Database Copy Tests Matter More Than Empty Schemas

A migration may succeed on an empty database yet fail in production because:

- `NULL` rows violate `NOT NULL`.
- Duplicate values violate `UNIQUE`.
- Orphan FKs exist.
- Old enum values exist.
- Huge tables cause timeouts/locks.
- Index builds consume excessive storage.
- Triggers/extensions have side effects.
- Privileges/owners differ from test environments.

Hibernate `create-drop` cannot catch these issues because it wipes old data history. Therefore migration tests need fixtures containing realistic edge cases.

## 37. Detailed Comparison Across Scenarios

### 37.1. Creating a New `audit_event` Table

- `create`: creates the table after dropping old mapped objects; risk of losing unrelated data.
- `create-drop`: similar, plus cleanup when the factory closes.
- `update`: can add a missing table in dev.
- `validate`: fails if the new mapping requires a table that does not yet exist.
- **Migration:** add a reviewed `V4__create_audit_event.sql` and apply it to the existing DB.

### 37.2. Increasing `sku` Column Length from 64 to 128

- `create`: recreates with the new length but loses old data.
- `update`: no guarantee of altering length properly across every DBMS/version.
- `validate`: detection of length mismatch depends on validator; do not rely solely on it.
- **Migration:** explicit `ALTER COLUMN` matching Dialect and lock policy.

### 37.3. Adding a Unique Constraint on Data Containing Duplicates

- `create`: new table is empty so the constraint usually succeeds, without checking real data.
- `update`: may attempt to add the constraint and get rejected due to duplicates; partial schema update.
- `validate`: insufficient to replace data quality tests for constraints.
- **Migration:** detect duplicates, clean data, create constraint/index via proper workflow.

### 37.4. Renaming Table `user_order` to `purchase_order`

- `create`: drops and creates a new table; old data is not preserved.
- `update`: cannot reliably recognize a rename; may create an extra new table.
- `validate`: detects missing new mapped table.
- **Migration:** explicit rename/data move and compatibility plan.

### 37.5. Dropping a Column No Longer Used

- `update` is generally not treated as a safe auto-drop column mechanism since it cannot know if data is still needed.
- `validate` may not fail merely because the database retains an extra column.
- **Migration:** verify no service reads/writes it, take backups, then drop in an appropriate release.

These examples show that current mappings do not capture the entire historical intent of changes.

## 38. Practice Exercise A — Choosing the Right Mode for Four Environments

An e-commerce application has:

1. A personal machine running file-based H2 with demo-only data.
2. Integration tests using a dedicated PostgreSQL container per test run.
3. Staging containing anonymized production-like data.
4. Production using Flyway and multiple application replicas.

**Requirement:** recommend a mode and explain.

**Hints:**

- Local demo: `create` or `create-drop` if data loss is acceptable; `update` only when wanting to preserve some experimental data while understanding limits.
- Ephemeral test: `create-drop` for mapping/repository tests; migration + `validate` for migration tests.
- Staging: migration + `validate`, no auto-update.
- Production: migration + `validate` or `none` with an alternative gate, app role without DDL privileges.

**Follow-up question:** If staging has anonymized production data, should `create-drop` be used for a "quick reset"? Only when intentionally wiping staging data per policy—not when testing schema upgrades on existing data.

## 39. Practice Exercise B — Analyzing a Column Rename Bug

Entity V1:

```java
@Column(name = "full_name")
private String fullName;
```

Entity V2:

```java
@Column(name = "display_name")
private String displayName;
```

The database has 1 million customers with stored `full_name` values.

**Questions:**

1. Does `update` guarantee moving data from the old column to the new column?
2. Why can Hibernate not automatically conclude this is a rename?
3. Does `create` solve this from a data standpoint?
4. Write an appropriate migration/expand-and-contract sequence.
5. How do you support rolling deployment with app V1 and V2 running concurrently?
6. What role does `validate` play after migration?

**Hint:** Never use `update` to rename. Separate schema expand, backfill, compatible code, and contract after old instances stop using the old column. `validate` helps catch mapping/schema mismatches, not backfill automatically.

## 40. Practice Exercise C — Two Conflicting Schema Creation Sources

The application has:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: update
  flyway:
    enabled: true
```

Migration V5 adds a `description` column, and the entity just added this field as well.

**Questions:**

1. Who should own the schema?
2. If Hibernate creates the column first, what might Flyway encounter?
3. What is the alternative config for staging/production?
4. How do you test on a fresh DB and on a DB upgrading from V4 → V5?
5. Where should schema migration history/checksums live?

**Hint:** Flyway manages migrations; Hibernate stays at `validate` or `none`. Test migrations on the target DBMS, then check mappings. Never let `update` and migrations both attempt to modify the schema.

## 41. Practice Exercise D — Testing `create-drop` and ApplicationContext Caching

A suite has 20 test classes sharing a Spring ApplicationContext and H2. A developer assumes `create-drop` clears the database after every test method.

**Questions:**

1. What lifecycle governs schema creation/dropping?
2. If the context is cached, can data from test A affect test B?
3. What additional isolation mechanisms are needed?
4. What are the risks of running tests in parallel on the same schema?
5. If the process is killed, is cleanup guaranteed?

**Hint:** `create-drop` is tied to the factory/context lifecycle, not individual test methods. Use transaction rollback, fixture cleanup, separate schemas/databases, or context isolation by design. Cleanup is not guaranteed after crashes.

## 42. Practice Exercise E — Production Guardrail

A service has 6 replicas sharing a PostgreSQL database. Production configuration is accidentally overridden to `ddl-auto=create`.

**Requirements:**

1. Identify the consequences if the application role has `DROP` privileges.
2. Propose at least three independent defense layers.
3. Indicate when a startup guard must execute.
4. Explain why `validate` cannot repair the schema itself.
5. Design an incident response workflow if DDL has already run.

**Hint:** DML-only DB role, CI/CD policies rejecting destructive modes, separated secrets/datasources and explicit profiles, monitoring mode before JPA bootstrap, backups/PITR and incident response. Never try to restore using `update`.

## 43. Practice Exercise F — Schema Passes Validate Yet Logic Still Fails

An app changed enum `PENDING` to `NEW`. The database still holds 20,000 rows with `status='PENDING'`, the column type is `VARCHAR`, and the new enum mapping still exists.

**Questions:**

1. Does `validate` necessarily catch the 20,000 legacy enum values?
2. When might errors appear?
3. What must the migration do?
4. Should `update` be enabled to "change the enum"?
5. What data tests help detect this early?

**Hint:** The validator focuses on schema mapping and does not prove every value in the table is valid for the new Java enum. Data migrations/backfills, constraints/tests, and real queries on representative datasets are required.

## 44. Practice Exercise G — Reviewing Schema Before Upgrading Hibernate

Suppose a project is upgrading its Hibernate ORM major version while production uses Flyway and `ddl-auto=validate`.

**Requirements:**

1. Record old/new Hibernate versions and resolved dependencies.
2. Identify the actual Dialect/DBMS/driver.
3. Run migration + `validate` on a production-like test database.
4. Compare type/sequence/identifier/naming semantics.
5. Check schema DDL/metadata mismatches.
6. Evaluate important native queries, enums, and temporal/UUID mappings.
7. Run realistic read/write smoke tests.
8. Prepare a release rollback/forward-fix plan.

**Hint:** Upgrading an ORM may require migrations even when Java entities look unchanged; `validate` is only one gate and does not replace behavioral tests.

## 45. Mode Decision Checklist Before Merging/Deploying

- [ ] I know the **effective `ddl-auto` value at runtime**, not just in source config.
- [ ] I know the database URL/schema/catalog and role used by the application.
- [ ] I know whether this DB contains disposable data or data to keep.
- [ ] I distinguish `create` from "create only if missing".
- [ ] I understand `create-drop` cleans up per factory lifecycle, not per test method.
- [ ] I do not use `create`/`create-drop` on shared or production databases.
- [ ] I do not use `update` as a substitute for migrations in production.
- [ ] I have versioned migrations for renames, backfills, constraints, and data transformations.
- [ ] I do not let Hibernate schema auto-update compete with Flyway/Liquibase.
- [ ] I have verified Spring Boot profiles/defaults/init scripts per version.
- [ ] I have pinned/tested on the DBMS/Dialect matching production.
- [ ] I have verified the order: migration → validation → readiness.
- [ ] I understand `validate` checks only partial schema consistency.
- [ ] I have tests upgrading the schema from an older version with fixture data.
- [ ] I have least-privilege DB permissions and deployment guardrails.
- [ ] I have evaluated multi-replica startup and zero-downtime compatibility.
- [ ] I have backup/restore procedures for risky migrations.
- [ ] I do not treat startup failure as proof of full DDL rollback.
- [ ] I have defined who is responsible for handling drift or migration failures.

This checklist serves to govern deployment decisions; it does not replace actual migration testing and backup procedures.

## 46. Conclusion: Choose the Mode by Data Lifecycle

When learning Hibernate, `create`, `create-drop`, `update`, and `validate` may look like four equivalent options for "syncing entities with the database". In reality, they address **completely different goals**:

- **`create`** serves to reinitialize schemas in environments with disposable data.
- **`create-drop`** serves temporary schemas tied to the `SessionFactory` lifecycle, especially for isolated tests.
- **`update`** is a limited metadata adjustment mechanism, useful in local prototyping but neither safe nor complete enough for real database upgrades.
- **`validate`** performs partial mapping/schema compatibility checking without emitting corrective DDL.
- **`none`** delegates schema management authority to an external pipeline, trading away Hibernate's startup validation gate.

As you move from local to staging and production, the priority is no longer "letting Hibernate create tables quickly", but **preserving data, controlling change history, supporting rolling deployments, and recovering from failures**. Therefore, versioned migrations, DDL privilege separation, testing against existing data, and backup/restore mechanisms are mandatory parts of a reliable schema strategy.

**Short rule to remember:** *If data is disposable, you can recreate the schema; if data must be kept, migrate intentionally; to check without modifying, use `validate`; and never treat `update` as a magic data transformation tool.*
