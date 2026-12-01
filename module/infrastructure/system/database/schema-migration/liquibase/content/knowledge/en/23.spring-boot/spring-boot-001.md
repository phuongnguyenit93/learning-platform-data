# Adding Liquibase to a Spring Boot Application

In the **Spring Boot** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, integrating Liquibase helps applications manage versioned schema and data changes directly within the release lifecycle. When the appropriate dependency and configuration are present, Spring Boot automatically initializes Liquibase, reads the changelog, compares changesets against the history in the database, executes pending changes, and records the results. This allows teams to version-control schemas alongside source code, test migrations, and coordinate across multiple environments.

The learning scope of **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** covers managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The lesson progresses from dependencies, datasources, and application configuration to production operations, testing, and troubleshooting.

Full module objective: Master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history. Practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

**Goal:** After completing this lesson, learners can add Liquibase to a Spring Boot application, configure the changelog and connect to the right database, create the first migration, inspect history, integrate with JPA, write tests against a real database, and choose the right migration execution timing for their deployment workflow.

## 1. How Does Liquibase Participate in the Spring Boot Lifecycle?

When a Spring Boot application starts up, the framework builds the ApplicationContext, configures the datasource, and initializes infrastructure beans. If Liquibase is on the classpath and enabled, Spring Boot auto-configuration creates a Liquibase bean using the configured changelog. Liquibase connects to the database, checks the history and lock tables, determines which changesets need processing, and executes the migration.

Conceptual flow:

~~~text
Spring Boot startup
        |
Read configuration and profiles
        |
Create DataSource / migration connection
        |
Liquibase auto-configuration
        |
Read master changelog
        |
Read DATABASECHANGELOG and DATABASECHANGELOGLOCK
        |
Check changeset, checksum, context/label, precondition
        |
Execute pending changesets
        |
Record deployment history
        |
Initialize application components depending on the database
        |
Application ready to serve
~~~

This diagram illustrates the dependency order at an architectural level. Bean lifecycle details may vary depending on the Spring Boot version and how the application customizes its configuration.

Things to remember:

- Liquibase runs during startup if enabled and auto-configured.
- Connection, changelog, or migration errors can cause startup to fail.
- Spring Boot does not automatically generate changelog contents from JPA entities.
- Liquibase manages changes via changesets and history; it does not automatically synchronize arbitrary manual schema differences.
- Completing a migration does not prove that all application features are compatible with the new schema; separate application testing is required.

## 2. Adding Dependencies to the Project

The application needs the Liquibase library and the JDBC driver corresponding to the database. If using JPA, the project usually already includes Spring Data JPA; if using JDBC directly, the JDBC starter can be used.

Maven example with PostgreSQL and Spring Data JPA:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>org.liquibase</groupId>
        <artifactId>liquibase-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

The dependencies above are examples. For MySQL, SQL Server, Oracle, or another DBMS, replace the JDBC driver with the corresponding driver and verify the supported version. If the project already uses Spring Boot dependency management/BOM, you usually do not need to manually specify versions for libraries managed by the BOM.

Some principles:

- Keep only one Liquibase dependency compatible with the Spring Boot and Java versions in use.
- Avoid declaring multiple versions of `liquibase-core` simultaneously via transitive dependencies.
- Pin or manage driver and Liquibase versions in the build process.
- If using change types or features that require extensions, add the corresponding extension and test with the exact version.
- Do not substitute the production JDBC driver in tests by relying on an H2 compatibility-mode emulation driver.

Once the dependency is on the classpath, Spring Boot can auto-configure Liquibase. You do not need to write a manual bean to invoke Liquibase in the default integration setup.

## 3. Creating the Changelog Structure

A maintainable structure:

~~~text
src/
  main/
    resources/
      db/
        changelog/
          db.changelog-master.yaml
          changes/
            001-create-customer.yaml
            002-add-customer-status.yaml
            003-create-customer-index.yaml
~~~

The master file is the single entry point referenced by the application. Child files are included in order:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/001-create-customer.yaml
  - include:
      file: db/changelog/changes/002-add-customer-status.yaml
  - include:
      file: db/changelog/changes/003-create-customer-index.yaml
~~~

Include paths are resolved based on configuration and changelog location. For projects with multi-directory structures, `relativeToChangelogFile` can be used so paths are relative to the file containing the include. Paths must remain stable after changesets have been deployed because `FILENAME` can participate in changeset identification in `DATABASECHANGELOG`.

Example table-creation file:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      comment: "Create customer table"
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
              - column:
                  name: created_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: customer
~~~

This example assumes the `app` schema already exists and the `TIMESTAMP` type matches the target DBMS. If you need to create a schema, sequence, or DBMS-specific default, specify it clearly using a separate changeset or DBMS-scoped SQL.

Each changeset should have:
- A stable, unique ID within the project's identification scope.
- An author following team conventions.
- A change describing a single reviewable modification step.
- Preconditions when making assumptions about database state.
- An appropriate rollback if the operation is reversible.
- A comment or brief note helping reviewers understand the intent.

Once a changeset has run in a shared environment, treat its historical content as immutable. Subsequent changes are described in new changesets rather than editing old migrations to reflect the new state.

## 4. Configuring Spring Boot to Enable Liquibase

Spring Boot supports configuration properties under the `spring.liquibase` prefix. Example `application.yaml`:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
~~~

In this example:
- `enabled` turns Liquibase integration on or off.
- `change-log` specifies the root changelog on the classpath.
- `datasource` provides the default connection for Liquibase if a dedicated Liquibase datasource is not configured.
- `DB_URL`, `DB_USERNAME`, and `DB_PASSWORD` are supplied from the deployment environment or secret manager.

When `liquibase-core` is on the classpath and a datasource is configured, Spring Boot generally runs Liquibase automatically during startup. If you want to use Spring Boot's default path, check the default changelog path for your framework version; explicit declaration typically helps readers see the exact entry point.

Never commit passwords, tokens, or JDBC URLs containing credentials to the repository. Never print sensitive environment variables to pipeline logs.

## 5. Separating the Application Datasource and the Liquibase Datasource

By default, Liquibase can use the application's primary datasource. This is simple for small systems, but runtime accounts and migration accounts typically have different privileges:

- The application usually only needs SELECT/INSERT/UPDATE/DELETE on business tables.
- Liquibase needs appropriate DDL/DML privileges to create tables, add columns, constraints, indexes, and record history.
- The migration account typically has elevated privileges, so when and where it is used must be restricted.

Spring Boot allows configuring a separate connection for Liquibase using properties such as `spring.liquibase.url`, `spring.liquibase.user`, `spring.liquibase.password`, and `spring.liquibase.driver-class-name`.

Example:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}

  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
    url: ${MIGRATION_DB_URL}
    user: ${MIGRATION_DB_USERNAME}
    password: ${MIGRATION_DB_PASSWORD}
~~~

Here, the application connects using `APP_DB_USERNAME`, while Liquibase connects using `MIGRATION_DB_USERNAME`. Both URLs may point to the same database using different principals, or they may use separate endpoints according to the operational architecture.

Notes:
- The migration account must be granted privileges on the target database/schema and the Liquibase history tables.
- The runtime account should not receive DDL privileges if unnecessary.
- If the migration datasource points to the wrong database, Liquibase may update one database while the application reads/writes to another.
- Connection configurations for both the primary datasource and Liquibase must be verified in every profile.
- A separate datasource does not automatically create an approval workflow; elevated privileges must still be protected by a secret manager and pipeline.

## 6. Commonly Used Spring Liquibase Properties

Common properties:

| Property | Purpose |
|---|---|
| spring.liquibase.enabled | Enable/disable integration |
| spring.liquibase.change-log | Root changelog |
| spring.liquibase.url | Dedicated JDBC URL for Liquibase |
| spring.liquibase.user | Dedicated user for Liquibase |
| spring.liquibase.password | Dedicated password for Liquibase |
| spring.liquibase.driver-class-name | Dedicated JDBC driver |
| spring.liquibase.default-schema | Default schema for changes without an explicit schema |
| spring.liquibase.liquibase-schema | Schema storing Liquibase management tables |
| spring.liquibase.database-change-log-table | History table name |
| spring.liquibase.database-change-log-lock-table | Lock table name |
| spring.liquibase.contexts | Contexts to apply |
| spring.liquibase.label-filter | Label filter |
| spring.liquibase.parameters | Parameter substitution values in the changelog |

Property names and support must be verified against the specific Spring Boot version. Do not copy all properties into every application unless needed.

### Difference Between default-schema and liquibase-schema

- **default-schema** affects the default schema for changes that do not explicitly specify a schema.
- **liquibase-schema** specifies where management tables like `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` are stored.

Example:

~~~yaml
spring:
  liquibase:
    default-schema: app
    liquibase-schema: migration_meta
~~~

This configuration assumes both schemas already exist and the migration account has the required privileges. If a schema is not specified for a business table, changes may be created in `app`, while Liquibase history tables reside in `migration_meta`. Separating the metadata schema improves permission control and observability, but you must ensure history inspection queries target the right schema.

## 7. Managing Profiles and Environments

Spring Boot supports externalized configuration and profiles to load different configurations per environment. Example:

~~~yaml
# application.yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

~~~yaml
# application-dev.yaml
spring:
  liquibase:
    contexts: dev
~~~

~~~yaml
# application-prod.yaml
spring:
  liquibase:
    contexts: prod
~~~

This is an example when the changelog contains changesets tagged with matching contexts. Do not attach contexts to changesets merely to avoid running a risky change in production; check filters and changeset selection policies for your exact Liquibase version.

Some principles:
- Keep the same master changelog across environments.
- Only change connections, secrets, schema parameters, and filters intentionally.
- Do not modify old changesets per profile.
- Do not allow demo data to be accidentally selected in production.
- Do not rely on the profile name to infer the database URL; inspect the effective configuration values.
- Use the same tested artifact/changelog to promote through staging and production.

If production does not need to run certain demo seeds, it is better to clearly separate test data from business changelogs or enforce filters reviewed and verified in the pipeline.

## 8. Creating the First Changeset and Verifying

After configuring the dependency, datasource, and master changelog, run the application against a recoverable development database. Spring Boot will initialize Liquibase as configured.

Expected results:
1. Connects to the right database.
2. Liquibase creates history/lock tables if they do not exist and permissions allow.
3. Reads the master changelog along with included files.
4. Identifies unexecuted changesets.
5. Executes DDL/DML.
6. Records history in `DATABASECHANGELOG`.
7. Completes initialization of dependent components and application startup continues.

You can verify directly in the database:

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

If the history tables are stored in a separate schema, use the fully qualified schema name or appropriate search path. Do not assume the tables reside in `public`.

Inspect the table structure:

~~~sql
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'customer'
ORDER BY ordinal_position;
~~~

This query uses `information_schema`; metadata details and read permissions may vary by DBMS. For other engines, use the corresponding system catalog.

**Seeing only the log "Liquibase update successful" is not enough.** Always verify the actual changesets, physical objects, and data.

## 9. Do Not Let Both Hibernate and Liquibase Modify the Schema

If the application uses Spring Data JPA/Hibernate, production configuration should typically let Liquibase manage DDL while Hibernate validates the mapping:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Common Hibernate modes:
- `validate`: checks entity mappings against the existing schema.
- `none`: does not automatically manage the schema.
- `update`: attempts to alter the schema to match entities.
- `create`/`create-drop`: creates or creates-then-drops the schema according to lifecycle.

Using Liquibase together with `ddl-auto: update` in production creates two sources of schema changes. Hibernate may modify structures without creating corresponding Liquibase changesets, checksums, or history. This makes environments hard to reproduce and hard to review.

You may use `create-drop` in isolated tests if that is a deliberate choice, but migration tests must verify that Liquibase itself creates the schema from the changelog. Never use Hibernate auto-DDL to "patch over" a changelog missing tables or columns.

If Hibernate `validate` fails after Liquibase runs:
1. Verify the target database/schema.
2. Read `DATABASECHANGELOG`.
3. Check data types, nullability, column names, and sequences.
4. Compare entity mappings against the changelog.
5. Create a new changeset if the schema needs updating.
6. Never edit an already-executed changeset just to make `validate` pass.

## 10. Choosing How to Run Liquibase: Startup vs. Separate Migration Job

There are two primary operational models.

### Model A: Run at Spring Boot Startup

Advantages:
- Fewer deployment components.
- Changelog ships inside the application artifact.
- Easy to set up in development environments.
- The application does not continue starting if a required migration fails.

Disadvantages:
- Startup time depends on the database and migration duration.
- Multiple instances may attempt to initiate Liquibase simultaneously.
- The application or runtime account needs migration privileges if using the primary datasource.
- Difficult to add a separate approval gate for high-risk migrations.
- Long migrations can impact readiness probes and autoscaling.

Suitable for small systems or short migrations with a controlled startup process.

### Model B: Separate Migration Job in CI/CD

The pipeline runs Liquibase via a dedicated job before deploying the new application version. Runtime applications only connect to the database after the schema is in a compatible state.

Advantages:
- Separates migration privileges from runtime privileges.
- Supports SQL review and approval steps.
- Easier to control release ordering.
- Easier to archive logs, artifacts, and migration results.
- Avoids every application replica attempting to start migrations.

Disadvantages:
- Requires managing an additional job, configuration, and credentials.
- Must ensure the migration job uses the exact same artifact/changelog as the application.
- If the job succeeds but application deployment fails, the database may be ahead of the code; migrations must be backward-compatible.

For multi-instance production environments or high-risk changes, a separate migration job is usually easier to govern. You can keep Liquibase on the classpath while disabling auto-run in the runtime application and executing an authorized migration process; ensure no second path inadvertently runs the same changelog.

## 11. Multiple Spring Boot Instances and DATABASECHANGELOGLOCK

In an environment with multiple replicas, for example:

~~~text
Application instance A ──┐
Application instance B ──┼──> Database
Application instance C ──┘
~~~

If every instance has Liquibase startup enabled, multiple processes may try to migrate concurrently. Liquibase uses `DATABASECHANGELOGLOCK` to coordinate Liquibase processes targeting the same database. This mechanism helps prevent two Liquibase runners from executing the same migration set in an uncoordinated manner simultaneously.

However, the lock does not:
- Prevent DBAs or other tools from running DDL outside Liquibase.
- Lock all application queries.
- Guarantee that DDL will not lock tables.
- Guarantee that older application versions are compatible with the new schema.
- Replace migration job planning, readiness checks, or rolling deployment strategies.

When multiple instances start simultaneously:
- Some instances may have to wait for the lock.
- An instance may time out or fail while waiting.
- Long migrations can prolong startup times.
- If a job terminates abnormally, investigate running processes and lock state before releasing the lock.

Never arbitrarily delete or release `DATABASECHANGELOGLOCK` via SQL without verifying that no migration is actively running. If using a separate migration job, application replicas should start after the job completes.

## 12. Integrating with JPA Repositories and Entities

Suppose the changelog creates the `customer` table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-create-customer"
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
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
~~~

The JPA entity can map it as:

~~~java
@Entity
@Table(name = "customer", schema = "app")
public class Customer {
    @Id
    private Long id;

    @Column(name = "email", nullable = false, length = 320)
    private String email;
}
~~~

Points to keep synchronized:
- Schema/table/column names.
- Data types and lengths.
- Nullability.
- Primary key and generation strategy.
- Sequences/identities if auto-generated IDs are used.
- Unique constraints/FKs/indexes that the ORM or application relies on.

JPA annotations are not migrations. Changing `length` from 320 to 500 in an entity does not automatically create a changeset. You must update the changelog with a new changeset, inspect existing data, and run the migration before releasing code that depends on the new column.

If using `@GeneratedValue`, the strategy must be compatible with how Liquibase creates identities/sequences on each DBMS. Test generated keys via JDBC/ORM on the real database engine.

## 13. Preconditions to Protect Migrations During Spring Boot Startup

Preconditions describe conditions the database must satisfy before a changeset executes. For example, adding a `phone` column when the `customer` table exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-add-customer-phone"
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

If the table is missing or the column already exists, the precondition can halt startup according to policy. This is preferable to letting the application continue with an unknown schema state.

However:
- `columnExists` only checks existence; it does not verify data types or constraints.
- `onFail: MARK_RAN` can mark a changeset as ran without executing the change; do not use it to mask schema drift.
- Preconditions are evaluated at runtime and do not replace database constraints.
- If a precondition uses custom SQL, test the query across all target DBMSs.
- Changelog-level and changeset-level preconditions have different behavior scopes; choose the appropriate level.

During startup, `HALT` typically prevents the application from starting. Treat this as a signal requiring investigation rather than trying to automatically bypass errors just to keep the app running.

## 14. Managing Contexts, Labels, and Environment-Specific Data

A changelog may contain seed data or changesets meant to run only within specific scopes. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-seed-demo-customer"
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

Spring Boot can pass contexts via `spring.liquibase.contexts` and label filters via the corresponding supported property. Check the filter syntax and behavior of the Liquibase version in use.

Do not treat `contextFilter: dev` as the sole safeguard preventing demo seeds from reaching production. You should:
- Verify the active profile and loaded configuration.
- Inspect generated SQL or status using the exact filters.
- Separate demo data from production migrations whenever possible.
- Avoid putting dummy data in shared changelogs if scope control is not guaranteed.
- Never put passwords or sensitive data into seed scripts.

Standard reference data such as status codes can be managed via changesets; transactional data and private customer data should not be packaged as regular seed migrations.

## 15. Passing Changelog Parameters via Spring Boot Configuration

When the same changelog is deployed across multiple schemas or needs non-sensitive environment-specific values, parameter substitution can be used.

Example changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-030-create-audit-table"
      author: "team-db"
      changes:
        - createTable:
            schemaName: "${appSchema}"
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Spring Boot configuration:

~~~yaml
spring:
  liquibase:
    parameters:
      appSchema: ${APP_SCHEMA}
~~~

Parameters must be passed consistently during both update and rollback. If rollback uses a different schema, Liquibase may target the wrong object.

Do not use parameter substitution to inject secrets into changelog contents or SQL written to logs. Schema names, environment codes, and certain configuration values can be parameters; credentials must be provided via secure connection mechanisms.

Do not construct arbitrary table/column names from user input. Changelogs are deployment code with DDL privileges; parameters must be controlled and validated.

## 16. Testing Liquibase with Spring Boot Test

An integration test should start a real database or corresponding container, then let Spring Boot run Liquibase. With Testcontainers, PostgreSQL example:

~~~java
@Testcontainers
@SpringBootTest
class LiquibaseMigrationIT {

    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", database::getJdbcUrl);
        registry.add("spring.datasource.username", database::getUsername);
        registry.add("spring.datasource.password", database::getPassword);
    }

    @Test
    void migrationCreatesCustomerTable() {
        // Query metadata or use repository to verify schema.
    }
}
~~~

This is an illustrative template; image versions, Testcontainers, JUnit, and Spring Boot must be pinned according to the project's support matrix.

Tests should verify:
1. ApplicationContext starts successfully.
2. Liquibase reads the correct changelog.
3. `DATABASECHANGELOG` contains the expected changesets.
4. Required tables/columns/constraints/indexes exist.
5. Reference data has the expected codes and values.
6. Hibernate `validate` reports no mapping mismatches.
7. Repositories/JDBC can read and write.
8. Re-running migrations does not duplicate data or recreate objects.
9. Failing preconditions in corresponding fixtures halt according to policy.
10. Rollbacks or forward fixes are tested separately on a recoverable database.

If the project supports multiple DBMSs, run integration tests on each real engine. H2 can be used for some fast unit tests, but it does not replace testing on PostgreSQL, MySQL, SQL Server, or Oracle.

## 17. Testing Upgrades from Older Schemas

Testing from an empty database only proves fresh installs. Production applications typically hold data and schemas from prior releases.

An upgrade test should:
- Build the schema using the previous release's changelog.
- Load representative data and edge cases.
- Run the application or migration job with the new changelog.
- Verify backfills and historical data.
- Verify new FKs, UNIQUE constraints, NOT NULL constraints, and indexes.
- Start the new code and run repository/API tests.
- Test rollback/forward fix on a clone.

Example of adding a required column:
1. Add a nullable column.
2. Deploy application code that can read/write both old and new states.
3. Backfill data in batches.
4. Verify no NULLs remain.
5. Add `NOT NULL` in a separate changeset.
6. Once old code no longer depends on it, drop the old column if needed.

Never add a `NOT NULL` column to a large table without determining defaults/backfills and DBMS locking impact. A migration that runs fast on an empty test database can cause long locks in production.

## 18. Running Liquibase via CI/CD Instead of Startup

For production, migrations can be separated into a dedicated job:

~~~text
Build application + changelog artifact
             |
Validate changelog
             |
Connect to target database
             |
Status + update-sql
             |
Review / approval
             |
Liquibase update job
             |
Verify DATABASECHANGELOG + schema/data
             |
Deploy application instances
             |
Smoke test and observe
~~~

A CLI job might execute:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql

# After review and approval on the target database:
liquibase update
liquibase history
~~~

The pipeline must ensure:
- It runs the exact same commit/changelog artifact as the application about to be deployed.
- The JDBC URL and schema match the target environment.
- The migration account is retrieved from a secret store.
- Only one migration job is responsible for updating the database at a time.
- Generated SQL is reviewed for the target DBMS and filters.
- Logs and outputs are archived without exposing secrets.
- The new application only receives traffic once the schema is in a compatible state.
- If the migration succeeds but app deployment fails, the schema must remain compatible with the currently running application version.

If the runtime application still has Liquibase auto-run enabled while the pipeline also runs Liquibase, a single ownership mechanism must be established. Otherwise, two deployment paths could compete for locks, use different credentials, or execute mismatched artifacts.

## 19. Rolling Deployments and Application Version Compatibility

Liquibase can deploy schemas before or while the application starts, but it does not automatically ensure old and new application versions remain mutually compatible.

Example of renaming a column:
- Old application reads `customer.full_name`.
- Migration renames it to `customer.display_name`.
- New application only reads `customer.display_name`.

If the migration runs before all old instances stop, requests handled by old instances may fail.

Expand–migrate–contract strategy:
1. Add the new column while keeping the old column.
2. Deploy code capable of reading/writing both.
3. Backfill data from the old column to the new column.
4. Switch all readers/writers to the new column.
5. Confirm no running application versions depend on the old column.
6. Drop the old column in a separate changeset in a later release.

Breaking changes should be split across multiple releases when necessary. Never edit old changesets to combine the entire transition into a single instantaneous DDL operation.

## 20. Rollback When Running Liquibase with an Application

Rollback is a deployment decision, not an automatic button that restores everything whenever Spring Boot fails to start.

There are three scenarios:

**Migration fails before completion:** Depending on the DBMS, DDL type, and transaction support, either no changes were applied or partial changes remain. Inspect logs, `DATABASECHANGELOG`, and actual schema state before retrying.

**Migration succeeds but the new application fails:** The database has already moved forward. Rolling back the application to the older version is only safe if the new schema is backward-compatible. If the migration dropped or renamed columns, the old app may fail to run.

**Schema rollback is required:** Must have appropriate rollback changesets, and check generated data and dependencies. Dropping a column can destroy data; rolling back data changes may be irreversible if source values were not preserved.

For irreversible migrations, a forward fix or restore may be a more appropriate option. Do not automatically run rollback on startup failure without determining the database and traffic state.

## 21. Security and Access Control

Liquibase can execute DDL and DML, so access privileges must be governed:

- Database secrets must only be granted to the appropriate application/job.
- The runtime user does not need ALTER/DROP privileges if migrations run separately.
- The migration user should only be granted privileges on the scoped database/schema.
- Never write passwords into changelogs, Git, logs, or error messages.
- Restrict metadata read and object creation privileges per DBMS.
- Audit who/which job executed migrations and which changelog artifact was used.
- Separate test environments from production.
- Never allow end users to pass parameters directly into changelogs.

If using a dedicated datasource for Liquibase, verify permissions for both the migration user and the runtime user. Separating credentials reduces application privileges, but does not reduce the responsibility to protect migration secrets.

## 22. Troubleshooting Common Issues in Spring Boot Integration

| Symptom | Possible Cause | How to Check |
|---|---|---|
| ApplicationContext fails to start | Liquibase migration failed | Read the root cause in logs before bean creation errors |
| Changelog not found | Wrong classpath or change-log path | Check file in resources and effective configuration |
| Connection refused | URL, host, port, or database not ready | Verify datasource settings and DB readiness |
| Permission denied | Runtime/migration user lacks privileges | Verify grants on schema and history tables |
| Checksum validation failed | Executed changeset was modified | Compare ID/AUTHOR/FILENAME, Git revision, and MD5SUM |
| Table already exists | DDL outside Liquibase or identity changed | Inspect actual schema and `DATABASECHANGELOG` |
| Table exists but JPA validate fails | Mapping/type/schema/sequence mismatch | Compare entity and metadata |
| Liquibase ran against wrong DB | Wrong datasource or profile configuration | Verify effective URLs for both datasource and Liquibase |
| Application starts slowly | Long migration, lock, or slow DB | Measure per-changeset duration and inspect locks |
| Multiple instances waiting | `DATABASECHANGELOGLOCK` contention | Inspect migration runner and rollout strategy |
| Demo seed ran in production | Wrong context/label/profile selected | Check effective filters and generated SQL |
| Startup succeeds but API fails | New schema incompatible with app | Check contracts, queries, data, and rollout versions |
| Rollback failed | Data/dependencies or DDL does not support rollback | Compare schema and data before retrying |

When diagnosing, separate the error layers:
1. Dependency/autoconfiguration.
2. Datasource/profile configuration.
3. Changelog parsing and includes.
4. Changeset identity/checksum/preconditions.
5. SQL/DBMS/permissions/transactions.
6. Schema and data.
7. Application mapping and rollout order.

Do not resolve checksum errors by deleting `DATABASECHANGELOG` rows or running `clear-checksums` arbitrarily. Never release a lock without verifying that the migration process has stopped.

## 23. Hands-On Exercise: Integrating Liquibase into a Spring Boot Application

**Context:** A customer management application using Spring Boot, JPA, and PostgreSQL. Requirements: create a `customer` table, add a `status` column, and add an index on `email`.

### Part A — Configuration

1. Add `liquibase-core` and the PostgreSQL JDBC driver.
2. Create a master changelog under `src/main/resources/db/changelog`.
3. Configure `spring.liquibase.change-log`.
4. Supply JDBC URL, username, and password from environment variables.
5. Configure Hibernate `ddl-auto: validate`.
6. Verify Liquibase uses the right datasource and schema.

### Part B — Writing Migrations

1. Create a changeset creating the `customer` table with PK and `email`.
2. Create a changeset adding a nullable `status` column.
3. Create a changeset creating an index on `email`.
4. Declare appropriate ID, author, comment, and rollback.
5. Add preconditions for critical assumptions.
6. Do not modify changesets after deployment.

### Part C — Startup and Verification

1. Start the test database.
2. Run the Spring Boot application.
3. Inspect Liquibase logs.
4. Query `DATABASECHANGELOG`.
5. Query metadata to verify the table, columns, and index.
6. Restart the application; verify regular changesets do not re-execute.
7. Run repository tests and check Hibernate `validate`.

### Part D — Upgrade Testing

1. Provision the database using the previous changelog version.
2. Load representative customer data.
3. Run the application with the new changelog.
4. Verify existing data is preserved.
5. Verify the `status` column and index are created.
6. Run API read/write tests.
7. Test rollback on a cloned database and note affected data.

### Part E — Moving to CI/CD

1. Separate the migration job if production requires an approval gate.
2. Run `validate`, `status`, and `update-sql`.
3. Review SQL against the target DBMS.
4. Run `update` using the migration account.
5. Verify history and schema.
6. Deploy the application using the exact tested artifact.
7. Run smoke tests and monitor logs/metrics.

### Self-Check Questions

- Is adding `liquibase-core` to the classpath alone enough for Spring Boot auto-configuration? **In the default configuration, a valid datasource and changelog are also needed; auto-configuration activates when conditions are met.**
- What happens if `spring.liquibase.enabled=false`? **Startup Liquibase integration is disabled; another migration process is required if the application needs a new schema.**
- Should Hibernate `ddl-auto:update` be used alongside Liquibase in production? **No**, because it creates two sources of schema management and makes history inconsistent.
- Why might a separate datasource be needed for Liquibase? **To separate migration DDL privileges from runtime privileges when required by the architecture.**
- Does `DATABASECHANGELOGLOCK` replace a dedicated migration job? **No.** It coordinates Liquibase runners, not the entire release process.
- Why is upgrade testing with legacy data needed? **Because migrations can fail due to NULLs, duplicate data, FKs, or type conversions even when fresh installs succeed.**
- Does rolling back the application automatically roll back the database? **No.** Both actions must be designed and executed separately.
- When renaming a column, why is expand–migrate–contract needed? **So old and new application versions have an overlap period of compatibility during rolling deployments.**

## 24. Checklist for Deploying Liquibase in Spring Boot

**Dependencies and Configuration**
- [ ] Added `liquibase-core` and appropriate JDBC driver.
- [ ] Liquibase, Spring Boot, Java, and driver versions are explicitly managed.
- [ ] Master changelog exists on the classpath.
- [ ] `spring.liquibase.change-log` points to the right entry point.
- [ ] Datasource and profiles point to the right database/schema.
- [ ] Secrets are provided from a secure source.
- [ ] `default-schema` and `liquibase-schema` are properly distinguished.
- [ ] Contexts, labels, and parameters are intentionally configured.

**Changelog and History**
- [ ] Changesets have stable ID/AUTHOR/FILENAME.
- [ ] Preconditions exist where assumptions need checking.
- [ ] Rollbacks exist or irreversibility limits are documented.
- [ ] Executed changesets are not modified.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` reside in the right location.
- [ ] Verified `status`, `update-sql`, and `history`.

**Application and Testing**
- [ ] Hibernate does not auto-update production schemas.
- [ ] Entity mappings match the changelog.
- [ ] Fresh install tests exist on supported DBMSs.
- [ ] Upgrade tests exist with representative data.
- [ ] Tests exist for preconditions, checksums, and migration failures.
- [ ] Repository/API tests run after migration.
- [ ] Rollback or forward fix tested on a clone.
- [ ] Startup duration, locks, and readiness checked.

**Production Operations**
- [ ] Decided between startup migration and dedicated job.
- [ ] Only one process is authorized to execute migrations on the database at a time.
- [ ] Runtime user and migration user have appropriate privileges.
- [ ] SQL review and approval in place for high-risk changes.
- [ ] Same artifact/changelog promoted across environments.
- [ ] Rolling deployment compatibility plan in place.
- [ ] Backup/restore or forward fix plan ready when rollback is unfeasible.
- [ ] Checked `DATABASECHANGELOG`, schema, data, and smoke tests post-deployment.

**Conclusion:** Integrating Liquibase into Spring Boot makes migrations a controlled part of the application lifecycle. Dependencies trigger auto-configuration, the datasource targets the destination database, the master changelog describes the changes, and `DATABASECHANGELOG` stores history so Liquibase knows which changesets to process. For safe operations, keep released changesets immutable, separate migration privileges when needed, let Hibernate validate mappings, test on real databases, and make a clear choice between startup migrations and dedicated CI/CD jobs. By combining preconditions, checksums, rollbacks, upgrade tests, and version compatibility strategies, teams can deploy schemas and data consistently across environments.
