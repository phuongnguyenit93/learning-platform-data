# Coordinating Liquibase with Hibernate and Configuring ddl-auto

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Spring Boot** chapter, applications commonly use Hibernate via Spring Data JPA to map entities to tables, columns, and relationships. At the same time, Liquibase manages schema changes via changelogs and changesets. If both tools independently create or alter the schema, the database can drift out of sync with migration history, becoming hard to govern across environments and difficult to roll back.

The clear division of responsibility is: **Liquibase owns schema changes**, while **Hibernate checks compatibility between entity mappings and the existing schema**. In Spring Boot, configurations commonly use **spring.jpa.hibernate.ddl-auto=validate** so Hibernate verifies the schema at startup without creating or altering tables. If Hibernate validation is not needed, **none** can be used. Modes such as **update**, **create**, or **create-drop** serve different purposes and must be strictly restricted.

This lesson explains the relationship between Liquibase, Hibernate, and JPA; the meaning of each `ddl-auto` value; Spring Boot configuration; handling initialization order; differences between entity mappings and DDL; testing migrations; and deployment and troubleshooting workflows. The module's goal is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history with verification, rollback, and multi-environment coordination. Proper configuration keeps that workflow consistent with the ORM.

## 1. Two Tools with Two Different Responsibilities

**Liquibase** manages database change history. A changelog contains changesets describing steps such as creating tables, adding columns, creating indexes, adding constraints, transforming data, or changing defaults. During deployment, Liquibase checks `DATABASECHANGELOG`, checksums, and run conditions to decide which changesets need to be applied.

**Hibernate** is an ORM. It maps Java entities to relational structures and generates SQL for querying and manipulating data. Hibernate needs to know tables, columns, data types, and relationships to do its job. Hibernate can also validate or generate DDL from mappings depending on configuration.

Without separating responsibilities, both tools can modify the schema:

~~~text
Spring Boot starts
       |
       +--> Liquibase reads changelog
       |        |
       |        +--> creates/alters schema
       |
       +--> Hibernate reads entity mapping
                |
                +--> ddl-auto may validate or alter schema
~~~

With **ddl-auto=update**, Hibernate may alter the schema itself based on entities, while Liquibase records none of those changes in changeset history. As a result, the database ends up with columns or constraints absent from the changelog; development databases diverge from staging/production despite identical commits; Liquibase rollbacks have no idea how to undo Hibernate-created changes; and code reviews miss what DDL will run before the application starts.

| Component | Responsibility |
|---|---|
| **Liquibase changelog** | Create, alter, drop schemas; manage changesets, preconditions, checksums, and history |
| **Hibernate mapping** | Describe how entities map onto the schema |
| **Hibernate ddl-auto=validate** | Partially verify schema/entity compatibility at startup |
| **Application/JPA** | Read and write data according to mappings |
| **CI/CD** | Test changelogs, deploy in order, verify schema and application |

Hibernate validation does not replace comprehensive Liquibase or DBMS checks. It only verifies the mapping aspects supported by Hibernate in the version being used.

## 2. What Is ddl-auto?

In Spring Boot, the property:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

controls Hibernate's schema generation action when the application starts.

| Value | High-Level Behavior | Scenario |
|---|---|---|
| **none** | Does not instruct Hibernate to create, update, or validate the schema | When the schema is verified by another mechanism |
| **validate** | Checks whether the existing schema is compatible with Hibernate mappings | Appropriate when Liquibase manages the schema |
| **update** | Attempts to alter the schema to match mappings | Useful for quick experiments, should not be the production migration mechanism |
| **create** | Creates the schema from mappings at startup; may drop existing schema objects beforehand depending on Hibernate behavior | Disposable test databases |
| **create-drop** | Creates the schema at startup and drops Hibernate-managed schema objects when `SessionFactory`/`EntityManagerFactory` closes | Certain isolated tests or ephemeral environments |

Exact behavior, especially for `create` and `create-drop`, may depend on Hibernate version, schema generation settings, and the database. Never use them on databases containing data that must be preserved.

### 2.1. Why Choose validate When Using Liquibase?

With **validate**, Hibernate does not modify the schema itself to match entities. If an entity expects a column that does not yet exist in the database, the application can fail at startup and report a mapping/schema error. This is a useful signal: either the changelog has not been deployed yet, or the entity and migration are out of version sync.

For example, an entity has field **customer.region** while the database lacks the `region` column. Hibernate `validate` detects the missing column and raises an error. The team checks whether the column-addition changeset is in the artifact, whether the migration ran on the right database, and whether deployment order is right. After Liquibase applies the valid changeset, restarting the application allows validation to succeed.

**validate does not create the `region` column for the application.** It reports an incompatible state so the team fixes the migration or deployment properly.

### 2.2. When to Use none?

**none** is suitable when the team does not want Hibernate validating the schema at startup—for instance, when validation is performed by another tool or when specialized mappings cannot be fully validated by Hibernate. However, omitting `validate` does not mean the schema is guaranteed to be right. Alternative checks should exist in CI/CD or appropriate startup health checks.

Without any verification mechanism, the application might only discover a schema mismatch when an actual query executes.

### 2.3. Why Not Use update as the Primary Migration Mechanism?

**update** infers DDL from entity mappings and attempts to adjust the schema. This is not an explicit, versioned migration history:

- No corresponding business changesets exist in the changelog.
- Cannot review a migration chain with clear IDs, authors, and rollbacks like Liquibase.
- Renames, data backfills, data transformations, and complex constraints cannot be safely inferred from mappings alone.
- Outcomes can vary by Hibernate version and dialect.
- Multiple instances starting simultaneously can produce unpredictable deployment behavior.
- Rollbacks lack a history comparable to `DATABASECHANGELOG`.

Using `update` as a schema modification source alongside Liquibase creates **two schema owners**. If the goal is reviewable, verifiable, rollback-capable migration management, put changes into changesets.

## 3. Basic Spring Boot Configuration

A typical configuration when Liquibase manages the schema and Hibernate only validates:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/appdb
    username: app_user
    password: $DB_PASSWORD
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Meaning:

- **spring.datasource** supplies the database connection for the application and default integrated components.
- **spring.liquibase.enabled=true** enables Liquibase auto-configuration.
- **spring.liquibase.change-log** specifies the master changelog on the classpath.
- **spring.jpa.hibernate.ddl-auto=validate** instructs Hibernate to check mappings against the initialized schema.

The password comes from an environment variable in this example. In production, use a secret manager or the platform's secret management mechanism; never commit credentials into YAML.

Property names and auto-configuration behavior must be verified against the exact versions of Spring Boot, Liquibase, and Hibernate used in the project. If using multiple datasources or custom configuration, clearly specify which datasource Liquibase uses and which JPA uses.

### 3.1. Choosing ddl-auto per Environment

Do not vary `ddl-auto` arbitrarily across environments. For example, if development uses `update` while production uses `validate`, the development schema can evolve from entities without changesets. When code is merged, the changelog fails to reproduce the schema developers ran locally.

A clean configuration:

~~~yaml
# application.yml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Profiles can override connection details or toggle migrations in special test scenarios, while preserving the principle that **Liquibase owns the schema** across integration and deployment environments.

If **none** is needed for an environment, explicitly document the alternative schema verification mechanism. Never use a test profile to mask a broken migration so integration tests stop catching schema mismatches.

## 4. Ordering of Liquibase and Hibernate During Spring Boot Startup

When an application uses both Liquibase and Hibernate, the schema must be ready before Hibernate builds the `EntityManagerFactory` and validates mappings.

~~~text
Spring Boot application startup
          |
          v
Create/configure DataSource
          |
          v
Liquibase initialization
          |
          +--> acquire DATABASECHANGELOGLOCK
          +--> read DATABASECHANGELOG
          +--> apply pending changesets
          +--> release lock
          |
          v
Hibernate builds EntityManagerFactory
          |
          v
ddl-auto=validate checks mapping
          |
          v
Application becomes ready
~~~

Spring Boot orders database initializers and database-dependent beans automatically in standard auto-configuration. However, custom beans, multiple datasources, lazy initialization, or custom configuration can alter that order. Verify actual behavior via startup logs and integration tests.

If Hibernate `validate` runs before migrations, the application may report missing tables/columns even though the changelog can create them. When this happens, check initialization ordering and datasources rather than rushing to switch `ddl-auto` to `update`.

Startup principles:

- Use the same target database/schema for both Liquibase and JPA if that is the intended architecture.
- Ensure Liquibase is enabled and the master changelog is found.
- Do not build `EntityManagerFactory` from a different, unmigrated datasource.
- Do not let a startup bean query the database before initializers finish if custom wiring breaks dependency ordering.
- Inspect Liquibase and Hibernate logs in chronological order.
- With an independent migration job, deploy the schema before rolling out application versions requiring the new schema.

In complex applications, explicit initialization dependencies may be needed using Spring Boot's version-appropriate mechanism. Before adding custom annotations or bean dependencies, determine which bean is actually initializing too early.

## 5. Entity Mappings Must Match the Liquibase Schema

Hibernate reads mappings from entities and JPA metadata. Liquibase creates the schema. Both must align on table/schema names, column names, data types, lengths, precision/scale, nullability, primary keys, key generation strategies, relationships, enums, temporal/timezone mappings, and naming strategies.

Example entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "customer")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 200)
    private String fullName;

    @Column(name = "email", length = 320)
    private String email;

    @Column(name = "status", nullable = false, length = 24)
    private String status;

    protected Customer() {
    }
}
~~~

Corresponding changelog declaration:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "platform"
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
                  name: full_name
                  type: VARCHAR(200)
                  constraints:
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
              - column:
                  name: status
                  type: VARCHAR(24)
                  defaultValue: NEW
                  constraints:
                    nullable: false
~~~

This example targets a DBMS and key-generation style compatible with the shown configuration. Inspect the generated DDL on the actual DBMS. **GenerationType.IDENTITY** must match the identity/auto-increment mechanism created by the migration; if using a sequence or table generator, design both schema and mapping accordingly.

### 5.1. Naming Strategy

JPA/Hibernate can apply a **physical naming strategy** to translate Java field names into physical column names. For example, **fullName** might become **full_name** depending on the naming strategy. If the changelog creates `fullName` while Hibernate looks for `full_name`, validation or queries will fail.

There are two clean approaches:

- Declare physical column names via **@Column(name = "full_name")** and table names via **@Table**.
- Standardize the application's naming strategy and name objects in the changelog to match the actual output.

Never change naming strategies across environments without corresponding migrations. The same entity source under profiles with different naming strategies can look for different tables/columns.

### 5.2. Nullability and Business Validation

**@Column(nullable = false)** describes nullability in the mapping and may participate in ORM schema generation/validation depending on Hibernate. However, it does not replace a DDL constraint managed in Liquibase.

**@NotNull** from Bean Validation is an application-layer validation mechanism. It can reject an entity before SQL is sent when validation is triggered. However, it does not protect write paths outside the application such as direct SQL, batch jobs, or other services. To protect data across all writers, the database needs proper constraints created via migrations.

| Mechanism | Scope |
|---|---|
| **@NotNull** | Object/entity validation at the application layer when triggered |
| **@Column(nullable=false)** | ORM mapping metadata and schema generation/validation |
| **Database `NOT NULL`** | Data constraint enforced by the DBMS |
| **Liquibase precondition** | Condition checked before a changeset executes |

## 6. Separating Responsibilities: Migrations in Changelogs, Mappings in Entities

When adding a new attribute, the workflow should be:

1. Design the schema and data changes.
2. Write a Liquibase changeset with appropriate ID, author, and rollback.
3. Verify SQL and preconditions.
4. Test the migration on a representative database.
5. Update the entity mapping to reflect the target schema.
6. Run Hibernate `validate` in integration tests.
7. Deploy the migration and application in compatible order.

Do not rely on editing the entity and letting Hibernate update the database. For example, changing:

~~~java
@Column(name = "email", length = 320)
private String email;
~~~

to:

~~~java
@Column(name = "email", length = 500)
private String email;
~~~

requires a migration altering column length in the changelog. Declaring length 500 in Java mapping is not itself a tracked migration.

Similarly, renaming a Java field does not necessarily rename the database column if **@Column(name=...)** preserves the old name. Distinguish code refactoring from schema changes.

## 7. What Can Hibernate validate Check, and Where Are Its Limits?

**ddl-auto=validate** is a helpful guardrail for catching certain mismatches between entity mappings and the database—for example, missing mapped tables or columns, column types incompatible with Hibernate's expectations, or structural differences recognized by Hibernate's schema validator.

However, `validate` must not be treated as a complete schema diff tool. Check coverage depends on Hibernate version, dialect, and database metadata. It does not replace verifying all indexes, check constraints, default expressions, triggers, procedures, views, partitions, foreign key cascade/deferrable options, business data invariants, or unmapped database objects.

For example, if an entity does not declare an auxiliary index, Hibernate `validate` may not report that index as missing. Liquibase must still manage indexes and CI must enforce appropriate checks.

**Combine two layers of verification**:

1. Liquibase and database/schema checks ensure migrations create the right objects.
2. Hibernate `validate` ensures entity mappings work with the schema across the aspects Hibernate supports.

## 8. Why Does ddl-auto=update Create Risks When Using Liquibase?

Consider this scenario:

- Branch A adds **customer.region** to the entity.
- The developer enables **ddl-auto=update**.
- Hibernate automatically adds the column to the local database.
- No Liquibase changeset is created.
- The developer commits code and deploys to staging.
- Staging runs only Liquibase, so the `region` column does not exist.
- Hibernate `validate` or application queries fail.

Locally, everything appeared to work; in staging, the schema differs because migration history lacks the change step.

Another scenario: Hibernate `update` creates constraints/indexes using naming or dialect conventions that differ from Liquibase's conventions. Later, a Liquibase changeset tries to create the same object, causing duplicate-object errors or inconsistent states.

If `update` was already run against a database, do not blindly run new changelogs against it without inspection. Compare the actual schema, identify which objects Hibernate created, and create corresponding changesets or synchronize history under a reviewed plan. Never edit `DATABASECHANGELOG` manually to hide discrepancies.

## 9. Configuring a Dedicated Datasource for Liquibase

In some systems, the application account only has DML privileges while the migration account has DDL privileges. Spring Boot can configure separate connection details for Liquibase:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/appdb
    username: app_runtime
    password: $APP_DB_PASSWORD
  liquibase:
    url: jdbc:postgresql://db-host:5432/appdb
    user: liquibase_migrator
    password: $LIQUIBASE_DB_PASSWORD
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Exact properties for the Liquibase datasource may vary across Spring Boot versions; check configuration metadata and documentation for your project's version. With custom Java configuration, you can declare a separate datasource and mark the Liquibase datasource with a mechanism such as **@LiquibaseDataSource** if supported by your version.

Security principles:

- The migration account receives only required DDL privileges within the schema scope.
- The application account receives only required business read/write privileges.
- Never use a full-privilege DBA account for routine application operations.
- Store credentials in a secret manager; never commit them to source control.
- Logs must not print passwords or URLs containing sensitive credentials.

If Liquibase and Hibernate use two different datasources, ensure they point to **the exact same target database/schema** or intended architecture. A dangerous bug is Liquibase updating database A while Hibernate connects to database B; migration logs report success while the application still lacks tables.

## 10. Profiles and Environment Configuration

An example profile-based configuration:

~~~yaml
# application.yml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

~~~yaml
# application-test.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app_test
  liquibase:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
~~~

~~~yaml
# application-prod.yml
spring:
  datasource:
    url: $DB_URL
    username: $DB_USER
    password: $DB_PASSWORD
  liquibase:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
~~~

The goal is keeping migration and validation behavior consistent. Profile differences should primarily cover connections, secrets, contexts/labels, or approved environment parameters.

If Liquibase is disabled in tests or a specific profile, know how the database is created. An embedded database created via Hibernate `create-drop` can pass tests while failing to reflect the real schema managed by Liquibase.

Never let production use **ddl-auto=update** while staging uses `validate`. Such a setup allows production to alter its schema outside release artifacts and destroys traceability.

## 11. Integrating Liquibase with Spring Boot: Changelogs and Migrations

A master changelog can be organized by module:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-create-customer.yaml
      relativeToChangelogFile: false
  - include:
      file: db/changelog/002-create-sales-order.yaml
      relativeToChangelogFile: false
  - include:
      file: db/changelog/003-add-customer-region.yaml
      relativeToChangelogFile: false
~~~

In real projects, classpath layout and relative paths must match the packaged artifact. Changelogs must be version-controlled with explicit dependency ordering.

A changeset adding a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-add-customer-region"
      author: "platform"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            columnExists:
              tableName: customer
              columnName: region
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region
                  type: VARCHAR(40)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: region
~~~

This example illustrates conditional protection; in real systems, evaluate whether an existing column stems from drift or another migration, and do not use **MARK_RAN** without verifying the target state. A `dropColumn` rollback destroys data in the `region` column if the application has already written to it; evaluate this carefully before using in production.

At startup, Liquibase reads the changelog, compares `DATABASECHANGELOG`, runs pending changesets, and then Hibernate validates mappings. This setup works cleanly when the right artifact and database are targeted.

## 12. Release Ordering for Entities and Schemas

An entity/schema change can cause errors if released out of order, especially during rolling deployments where multiple application versions run concurrently.

~~~text
Release A: Liquibase addColumn region nullable
       |
       v
Release B: deploy app able to read/write region
       |
       v
Backfill legacy data if needed
       |
       v
Verify data and writers
       |
       v
Release C: add NOT NULL or new constraint if required
~~~

Do not deploy a new entity requiring the `region` column before the migration creates that column in the database. With **ddl-auto=validate**, the new application halts startup immediately if the schema is not ready. This is healthy protective behavior when the pipeline deploys migrations beforehand.

For breaking changes such as dropping or renaming columns, use **expand-contract**:

1. Add the new structure while keeping the old structure.
2. Deploy code compatible with both.
3. Migrate data and verify.
4. Switch all writers/readers to the new structure.
5. Remove the old structure in a later release.

Hibernate `validate` only checks mappings of the starting application version; it does not guarantee older running instances are compatible with the new schema. Account for all active application versions throughout rollout.

## 13. Integration Testing: Real Databases and Real Migrations

A test that only initializes entities on H2 may miss PostgreSQL or MySQL DDL errors. When production uses a specific DBMS, key integration tests should run on the same database type or corresponding container.

| Test Type | Verifies |
|---|---|
| **Changelog validate** | Changelog parses cleanly and includes are valid |
| **Fresh database migration** | Liquibase builds the schema from an empty database |
| **Upgrade migration** | New changesets execute against a prior schema version |
| **Hibernate validate** | Entity mappings match the post-migration schema |
| **Repository integration** | Queries, inserts/updates, and relationships work |
| **Constraint behavior** | `NOT NULL`, FK, unique/check constraints enforce expectations |
| **Rollback test** | Rollback SQL and post-rollback state |
| **Application startup test** | Spring context initializes in the right order |

With Testcontainers, a real DBMS can be provisioned for tests:

~~~java
@Testcontainers
@SpringBootTest
class CustomerRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
    }

    @Autowired
    CustomerRepository customerRepository;

    @Test
    void savesCustomerUsingLiquibaseManagedSchema() {
        Customer customer = new Customer();
        // Set required fields and persist through the repository.
    }
}
~~~

This is an illustrative skeleton; add Testcontainers, driver dependencies, and required entity fields. The Spring Boot test context should enable Liquibase per test configuration and use **ddl-auto=validate** to check the schema. With **@DataJpaTest**, check default datasource replacement settings; to keep the Testcontainers database, you may need configuration such as **@AutoConfigureTestDatabase(replace = NONE)** depending on Spring Boot version.

### 13.1. Empty Database Tests and Upgrade Database Tests

Both paths are necessary:

- **Fresh database**: proves the baseline and full changelog construct a new schema.
- **Upgrade database**: proves new changesets work on an existing schema/data, not only a clean slate.

A changelog may build a schema from scratch yet fail on upgrade due to preconditions, NULL data, duplicate indexes, or column renames. Running Hibernate `validate` after migration catches mapping mismatches in both scenarios.

## 14. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Hibernate reports missing table/column | Liquibase didn't run, changelog lacks changeset, or wrong datasource/schema | Check startup logs, `DATABASECHANGELOG`, URL/schema |
| Liquibase succeeds but Hibernate validate fails | Mapping name/type/column mismatch, or different datasources | Compare entities, naming strategy, and DB catalog |
| App starts before migration | Custom initialization/dependency ordering | Check bean initialization and Spring Boot config |
| Works locally, fails on staging | Local uses `ddl-auto=update` or schema drift | Put changes into changelog, rebuild database from artifact |
| Duplicate table/column | Liquibase baseline not synced or Hibernate created objects | Inspect schema and history, plan baseline |
| Data type incompatibility | Type mapping/dialect/precision differs across DBMSs | Inspect DDL and metadata, fix changeset or mapping |
| Entity nullable but DB `NOT NULL` | Mapping and constraint out of sync | Align contract; update entity or migration per business rules |
| `@NotNull` doesn't block direct SQL | Bean Validation only runs in the application layer | Create database constraints via Liquibase |
| H2 test passes, production fails | Dialect and DDL semantics differ | Test against production DBMS or matching container |
| Liquibase lock held | Another migration running or process crashed | Check active processes/logs before releasing lock |
| Very slow startup | Large DDL/DML changeset or table-scanning precondition | Move to separate migration job, profile, and optimize |
| App fails after rollback | Schema rolled back but app version is incompatible | Coordinate app/schema rollback or roll-forward |

### 14.1. Investigation Order

When startup fails, gather facts in order:

1. **Database URL/schema**: do the application and Liquibase actually target the same database?
2. **Liquibase logs**: was the changelog found, lock acquired, and which changesets ran?
3. **DATABASECHANGELOG**: were the expected changesets recorded?
4. **Actual schema**: do tables/columns/constraints exist with expected types?
5. **Hibernate mappings**: table/column names, naming strategy, ID generation, types, and nullability.
6. **DDL preview**: does generated SQL match the right dialect?
7. **Runtime versions**: are Spring Boot, Hibernate, Liquibase, JDBC driver, and DBMS compatible?

Never switch `ddl-auto` to `update` just to get the application past a startup failure. Determine whether the migration or the mapping is wrong and fix it at the authoritative source.

## 15. Managing Checksums and History When Entities Change

When an entity changes, never edit already-deployed changesets directly just to make the database match the new entity. Create a new changeset instead.

Example:
- An old changeset created **customer.email VARCHAR(320)**.
- The new entity requires length 500.
- Create a new changeset using `modifyDataType` or appropriate SQL to widen the column.
- Update the entity mapping to length 500 in the same release.
- Test upgrading from the old schema and Hibernate `validate` on the new schema.

Liquibase stores changeset checksums in `DATABASECHANGELOG`. Editing an old changeset after execution causes checksum validation errors. **Hibernate `validate` does not fix or bypass checksums**; the two are separate control mechanisms.

Never use **clear-checksums** to mask an uninvestigated historical edit. If an old changeset had a bug, generally preserve history and add a new corrective changeset. Only use special checksum mechanisms under an intentional, reviewed process with full awareness of cross-environment impact.

## 16. Hibernate Dialects and DBMS Differences

Hibernate uses a dialect to generate database SQL. Liquibase also detects the DBMS and generates SQL per change type or custom SQL. Both tools must match the same database, though they do not necessarily express configurations identically.

Items to verify:

- Are physical data types created by Liquibase compatible with Hibernate mappings?
- Do entity `IDENTITY`/`SEQUENCE` strategies match database structures?
- Are timezone-aware timestamps mapped accurately?
- Are enums stored as `STRING` or `ORDINAL`, and does the changelog create the matching column type?
- Do `JSON`/`UUID`/array types depend on a specific dialect?
- Are naming strategies identical across environments?
- Does a Hibernate upgrade change how types or sequences are validated?

Do not hard-code a specific dialect in configuration when Hibernate can detect it accurately from JDBC metadata, unless there is a clear compatibility reason. If manually declaring a dialect, ensure it matches the exact DBMS and version.

For systems supporting multiple DBMSs, run matrix tests on each engine. Successful validation on PostgreSQL does not prove schema and entities behave equivalently on SQL Server or MySQL.

## 17. When Should Liquibase Be Disabled in Spring Boot?

There are specific scenarios:

- An application only reads a database whose schema is owned by another service.
- Migrations run in an independent pipeline/job before the application starts.
- Tests intentionally use a pre-built fixture schema without running changelogs.
- A module only connects to a secondary datasource without managing its schema.

You can set:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

When disabled, however, ensure the database has been migrated by another process. If the application sets **ddl-auto=validate**, Hibernate still checks the schema at startup; if the schema is not ready, the application will fail to start. If **ddl-auto=none** is set, an alternative verification mechanism is required.

Never disable Liquibase just to skip a failing changeset in a live environment. Fix the precondition, data, or migration according to plan; otherwise, environments lose consistency.

## 18. CI/CD: A Single Source of Schema Changes

A sound deployment pipeline separates migrations and application rollout when needed:

~~~text
Build immutable application artifact
            |
            v
Validate changelog
            |
            v
Provision/identify target database
            |
            v
Liquibase update (migration job)
            |
            v
Verify schema and data invariants
            |
            v
Start/roll out Spring Boot application
            |
            v
Hibernate ddl-auto=validate
            |
            v
Smoke test and readiness check
~~~

Key gates:

- Changelogs are validated and reviewed.
- SQL is previewed for the target DBMS.
- Migrations run on a representative database before production.
- Data is backfilled and verified before new constraints.
- The application artifact bundles the entity mappings matching the schema release.
- Hibernate `validate` succeeds after migrations.
- Logs, commits, Liquibase version, DBMS version, and changeset history are archived.

If Spring Boot runs Liquibase itself at startup, still ensure the artifact carries the right changelog and instances do not run mismatched versions. With multiple instances, Liquibase locks help prevent concurrent updates on the same database, but they do not solve compatibility between older application versions and newer schemas. An expand-contract strategy remains necessary.

## 19. Hands-On Exercise: Liquibase Creates Schema, Hibernate Validates

**Problem:** A Spring Boot application has a `Customer` entity with `id`, `fullName`, `email`, and `status`. The database is managed by Liquibase. Hibernate must verify mappings at startup.

### Step 1 — Create the Changelog

- Write a `createTable` changeset for `customer`.
- Specify primary key, nullability, column lengths, and defaults as required.
- Choose a key generation strategy compatible with the DBMS.
- Write a rollback accounting for data considerations.

### Step 2 — Write the Entity

- Use **@Entity** and **@Table(name = "customer")**.
- Use **@Column(name = "full_name")** for physical column names.
- Align lengths/nullability and ID generation with the schema.
- Do not let Hibernate modify the schema itself.

### Step 3 — Configure Spring Boot

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

### Step 4 — Start Against an Empty Database

- Confirm Liquibase creates the table before Hibernate validates.
- Inspect `DATABASECHANGELOG` for the `createTable` changeset.
- Inspect database catalog and entity mappings.
- Confirm the application starts successfully.

### Step 5 — Introduce a Deliberate Error on a Test Database

- Rename a column in the entity without updating the changelog.
- Restart the application and observe the validation error.
- Restore the mapping or add a proper `renameColumn` changeset.
- Do not enable `ddl-auto=update` to hide the error.

### Step 6 — Test Upgrade Database

- Build the schema from the prior baseline.
- Run a changeset adding a new column.
- Update the entity.
- Run Hibernate `validate` and repository tests.
- Test rollback on a temporary database and check whether data is lost.

### Step 7 — Record Evidence

Save Liquibase `validate`/`update` output, `DATABASECHANGELOG`, schema metadata, Hibernate startup logs, and integration test results. Clearly explain why **validate** fits when Liquibase owns the schema.

## 20. Pre-Deployment Review Checklist

- Is Liquibase the single source managing DDL/schemas?
- Is `ddl-auto` set explicitly, typically `validate` or `none` per policy?
- Are production environments free of `update`, `create`, or `create-drop` outside controlled experiments?
- Are the master changelog, paths, and changeset identities stable?
- Are migrations applied before Hibernate validates new mappings?
- Do Liquibase and JPA target the intended database/schema?
- Do entity table/column names match the physical naming strategy?
- Are data types, precision/scale, timezones, enums, and ID generation compatible?
- Are `@NotNull`, `@Column(nullable=false)`, and database `NOT NULL` understood at their respective layers?
- Is Hibernate `validate` treated as mapping verification rather than a full schema diff?
- Are preconditions and rollbacks reviewed against real data?
- Do integration tests run on the matching DBMS/version?
- Are both empty-database and upgrade-database paths tested?
- With Testcontainers or `@DataJpaTest`, is replacement datasource configuration handled accurately?
- Has Spring Boot startup ordering been verified via logs/tests?
- If using a dedicated datasource for Liquibase, are the account and target database right?
- Are checksum mismatches investigated rather than suppressed with `clear-checksums`?
- Does CI/CD deploy schemas before the application and run post-startup smoke tests?
- Is there a rollback/roll-forward plan compatible with currently running application versions?

**Conclusion:** When combining Spring Boot, Liquibase, and Hibernate, let **Liquibase manage all schema changes** via changelogs and changesets; let Hibernate focus on entity mappings and typically use **ddl-auto=validate** to catch mapping mismatches at startup. **none** can be appropriate if an alternative verification mechanism exists; **update**, **create**, and **create-drop** should never serve as parallel migration sources in environments where data must be preserved. Aligning entity mappings, initialization ordering, datasources, DBMS behavior, and CI/CD testing ensures applications start cleanly against the right schema, preserve traceable change history, and minimize environment drift.
