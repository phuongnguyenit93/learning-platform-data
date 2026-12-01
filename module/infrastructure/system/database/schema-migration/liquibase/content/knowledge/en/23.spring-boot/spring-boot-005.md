# Startup Ordering and Behavior When Migrations Fail

## 1. Why Does Startup Ordering Matter?

Within the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. When integrated with Spring Boot, migrations typically run directly during application context initialization. Therefore, **the order in which the DataSource is created, Liquibase executes, and database-dependent beans are initialized determines whether the application starts properly**.

Suppose a new application version requires the `customer_account.status_code` column. If a repository or `EntityManagerFactory` accesses that column before the migration adding it completes, the application may fail immediately on startup. If a migration fails yet the application still accepts traffic, requests may run against a partially updated schema. If multiple replicas start simultaneously and each runs Liquibase, startup times can drag out or instances may end up waiting on locks.

With Spring Boot's default configuration and Liquibase enabled, the integrated `SpringLiquibase` bean runs migrations during context initialization. Spring Boot also establishes dependency relationships so common database components wait for database initialization to complete. Exact implementation details depend on Boot version, Liquibase version, and DataSource configuration.

This lesson explains the lifecycle from when Spring Boot creates the DataSource to when Liquibase updates the database, when JPA/JDBC beans and runners can use the schema, behavior when preconditions/checksums/SQL/connections fail, partial application, locking, multiple DataSources, multiple replicas, and how to turn migrations into a controlled deployment step in CI/CD.

## 2. Typical Startup Flow

In a Spring Boot application with Liquibase on the classpath and appropriate auto-configuration, the high-level flow is as follows:

```text
SpringApplication starts
          |
          v
Read Environment / profile configuration
          |
          v
Create DataSource and connection config
          |
          v
Create SpringLiquibase bean
          |
          v
SpringLiquibase.afterPropertiesSet()
          |
          v
Connect to database, acquire Liquibase lock
          |
          v
Read changelog and DATABASECHANGELOG
          |
          v
Check preconditions / checksums
          |
          v
Execute pending changesets
          |
          v
Record history, release lock
          |
          v
Initialize database-dependent beans
          |
          v
Complete ApplicationContext
          |
          v
ApplicationRunner / CommandLineRunner
          |
          v
Application ready to serve traffic
```

This is a model for understanding ordering, not an exhaustive diagram of internal callbacks across all Spring Boot versions. Key points to remember:

1. Liquibase requires a valid DataSource to connect to the database.
2. Migrations run during initialization of the `SpringLiquibase` bean.
3. Beans recognized by Spring Boot as depending on database initialization wait for that process.
4. Runners are invoked only after the application context initializes successfully.
5. If Liquibase throws an exception during bean initialization, context refresh normally fails and the application does not reach the ready state.

### 2.1. Why Does Liquibase Run Before Repositories/JPA?

Applications commonly have beans such as `JdbcTemplate`, repositories, `EntityManagerFactory`, or services requiring tables/columns to already exist. Spring Boot orders dependencies between database initializers and database-consuming beans rather than letting everything initialize in arbitrary order.

In standard configurations, Liquibase is recognized as a database initializer. Common JPA/JDBC components are configured to wait for initialization to complete. If a project creates custom beans, uses other libraries, or initializes the database in a custom manner, check actual bean dependencies; do not assume every custom bean is automatically recognized by Spring Boot.

### 2.2. Migrations Complete Before Runners Execute

`CommandLineRunner` and `ApplicationRunner` execute after the application context refreshes successfully. Consequently, if a runner queries a table just created by Liquibase, it normally sees the post-migration schema.

However, runners should not be used arbitrarily to run additional DDL after the application begins serving. If a change is a database migration, manage it via changelogs and an explicit migration ownership process.

## 3. SpringLiquibase and Spring Boot Auto-Configuration

`SpringLiquibase` is the component integrating Liquibase with the Spring lifecycle. When the bean is initialized, its initialization method executes the update according to configuration. In Spring Boot, auto-configuration can create this bean when:

- Liquibase is on the classpath.
- An appropriate DataSource exists.
- Liquibase auto-configuration is not excluded.
- `spring.liquibase.enabled` is not disabled.
- The application has not declared a custom bean causing auto-configuration to back off under the version's conditions.

In standard Spring Boot versions, Liquibase auto-configuration is ordered after DataSource configuration so it can use the created DataSource. Exact conditions and dependencies may vary across versions; when upgrading Boot, inspect effective configuration and run startup tests.

### 3.1. Basic Configuration

Example `application.yaml`:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: app
    liquibase-schema: app_metadata
```

Meaning:

- `enabled` turns Liquibase integration on/off in the application.
- `change-log` points to the root changelog loaded from the classpath.
- `default-schema` specifies the default schema for database objects per configuration.
- `liquibase-schema` specifies the schema holding Liquibase metadata tables when configured separately.

Property names and schema support depend on Boot version and DBMS. If no dedicated metadata schema is set, Liquibase may use the connection's default schema. Verify where `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` actually reside.

When Liquibase is present, the default value of `enabled` in auto-configuration is typically `true`. You can intentionally set it to `false` in environments where migrations run in a separate job, but only after the pipeline guarantees the schema is updated before the application starts.

### 3.2. Do Not Confuse change-log with Individual Migration Files

`spring.liquibase.change-log` points to the **root changelog**. The root file can include multiple YAML/XML/JSON or SQL changesets. Example:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-add-status-code.yaml
      relativeToChangelogFile: true
```

If the root changelog path is wrong, child files are not packaged into the artifact, or includes have wrong relative paths, the application can halt during startup before the service becomes ready. Therefore, check resource layout inside the packaged artifact, not just files on a developer's machine.

## 4. Startup Phases and Potential Errors

| Phase | Work Performed | Example Errors |
|---|---|---|
| Bind configuration | Read profiles, URLs, credentials, and Liquibase properties | Missing environment variable, type mismatch on property |
| Create DataSource | Initialize connection pool/driver | Wrong URL, missing driver, database unreachable |
| Create SpringLiquibase | Load changelog configuration | Wrong resource path, mismatched bean/DataSource |
| Read changelog | Parse files and includes | Malformed YAML/XML, missing included file |
| Read metadata | Query history/lock | Missing privileges, wrong metadata schema |
| Validate changesets | Checksums, preconditions, filters | Checksum mismatch, precondition `HALT` |
| Execute SQL | Run DDL/DML | Invalid SQL, constraint failure, lock timeout, missing DDL privilege |
| Complete context | Initialize dependent beans and runners | Bean accesses wrong schema, incompatible mapping |

An error in an earlier phase typically prevents later phases from running. For example, if Liquibase fails during bean creation, runners normally do not execute. This is intentional fail-fast behavior: an application should not report readiness when its required schema has not reached the expected state.

## 5. Behavior When Migrations Fail

When `SpringLiquibase` executes an update and Liquibase throws an exception, Spring treats bean creation as failed. The error is typically wrapped in a bean creation exception or application context refresh failure. Common outcomes:

- The application context fails to initialize.
- `ApplicationRunner` and `CommandLineRunner` do not run.
- The application does not transition to normal ready state.
- The process may exit with a startup error; how supervisors/containers handle restarts depends on the deployment platform.
- Logs must be inspected to locate the actual failing changeset and SQL statement.

Do not try to catch and swallow Liquibase exceptions to let the application continue starting if that schema is required. Masking errors can produce a process that appears "alive" while violating its database contract.

### 5.1. Example Precondition Failure

Suppose a migration requires all customers to have a valid status before adding a constraint:

```yaml
databaseChangeLog:
  - changeSet:
      id: 030-require-account-status
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account
              WHERE status_code IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer_account
            columnName: status_code
            columnDataType: varchar(20)
```

If NULL records remain, the precondition fails and Liquibase halts. In Spring Boot, this exception prevents the Liquibase bean from initializing, causing the application context to fail.

This is the right behavior if the application requires a non-NULL column. Clean up the data or run a backfill workflow and re-run as planned—never change `HALT` to `MARK_RAN` just to make the service start.

### 5.2. Checksum Mismatch Also Blocks Startup

If an already-executed changeset is modified, Liquibase can report a checksum mismatch during startup. Consequently, the application fails to complete startup. The fix is to identify the deployed file/commit/artifact, restore the historical changeset, or add a new changeset. Never edit `MD5SUM` directly in `DATABASECHANGELOG` and never use `clear-checksums` by default to suppress errors.

## 6. A Failed Startup May Have Partially Applied Migrations

A critical point: **a startup failure does not mean the database remained completely untouched**.

Liquibase typically manages transactions per changeset when supported by the DBMS and configured appropriately. However:

- Preceding changesets that succeeded may have already committed and been recorded in `DATABASECHANGELOG`.
- The failing changeset may roll back its transaction if the DBMS supports it and all operations stay within that transaction.
- Some DBMS DDL statements perform implicit commits or cannot roll back like ordinary DML.
- A changeset configured with `runInTransaction: false` can leave partial effects if an intermediate SQL statement fails.
- External procedures, scripts, or out-of-band actions may produce side effects that transactions do not undo.

Therefore, after a failure, inspect **both the actual schema and history**, not just the last line of logs.

### 6.1. Example Three-Changeset Sequence

```text
001 create customer_status       -> succeeded, committed
002 add customer.status_code     -> succeeded, committed
003 backfill invalid data        -> failed
004 add NOT NULL                 -> not yet executed
```

After the failed startup, the database may still retain changesets 001 and 002. Liquibase does not automatically revert the entire sequence. On the next startup, it checks history and resumes pending changesets according to configuration.

If changeset 003 had partial effects or implicitly committed DDL, investigate the actual state before retrying. Never delete rows 001/002 just to force the whole migration to re-run.

### 6.2. runInTransaction Is Not a Whole-Changelog Transaction

`runInTransaction` controls transaction behavior per changeset as supported by Liquibase/DBMS; the default is typically `true`. It does not turn the entire changelog into one giant transaction. A multi-changeset change can still be partially applied before a later changeset fails.

For operations that cannot run safely inside a transaction (certain DDL statements or specialized commands), understand DBMS behavior, split changesets carefully, and design recovery procedures. Never set `runInTransaction: false` solely to dodge a transaction error without evaluating partial-apply consequences.

## 7. Dependency Ordering Between Liquibase, JPA, and Application Beans

An application may simultaneously use Liquibase, Hibernate/JPA, Spring Data repositories, `JdbcTemplate` or `JdbcClient`, services querying the database in constructors/`@PostConstruct`, and `ApplicationRunner`.

These components must observe the schema in the right state. Spring Boot provides database initialization dependency mechanisms for many standard bean types. For custom beans or unrecognized libraries, declare dependencies explicitly if they require an initialized schema.

Example custom bean requiring the database:

```java
import org.springframework.boot.sql.init.dependency.DependsOnDatabaseInitialization;
import org.springframework.stereotype.Component;

@Component
@DependsOnDatabaseInitialization
public class CustomerSchemaInspector {

    public CustomerSchemaInspector(CustomerRepository repository) {
        // This bean should only be initialized after database initialization.
        // Avoid running complex queries in constructors whenever possible.
    }
}
```

The annotation and package depend on Spring Boot version. If your version does not provide this annotation, use the version's supported bean dependency mechanism or design the bean not to query the database in its constructor.

### 7.1. Avoid Database Queries in Constructors

Constructors should primarily wire dependencies and perform simple configuration checks. Querying the database in a constructor can obscure initialization ordering, produce hard-to-diagnose errors, and trigger side effects while the context is still being assembled.

If you need to inspect data once the application is ready, use an explicit startup step such as a runner or application event while ensuring database initialization has completed.

### 7.2. Runners Are Not Migration Tools

`ApplicationRunner` runs after the context refreshes. If you need to create tables/columns, write a Liquibase changeset. Runners are better suited for application tasks once the schema is ready, such as status checks, cache warming, or loading non-migration application data per design.

## 8. Coordinating Hibernate DDL with Liquibase

If Liquibase owns the schema, do not let Hibernate concurrently create/modify structures in production without a clear strategy.

Common configuration asking Hibernate to verify mappings against the existing schema:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Typical `ddl-auto` options include `none`, `validate`, `update`, `create`, and `create-drop`; default behavior also depends on database type and Boot config. In production, configure it explicitly rather than relying on defaults.

If both Hibernate `update` and Liquibase alter the schema, ordering and ownership become unpredictable. Race conditions or schema drift can emerge. Let one tool own migrations; let Hibernate validate mappings after Liquibase finishes.

## 9. Multi-Profile Configuration and Connection Secrets

An application can use different profiles:

```yaml
# application.yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

```yaml
# application-test.yaml
spring:
  liquibase:
    enabled: true
    contexts: test
```

```yaml
# application-prod.yaml
spring:
  liquibase:
    enabled: true
    contexts: production
```

Context names must match the contexts attached to changesets. Without appropriate filters, certain changesets may still be evaluated under Liquibase's default behavior; never use contexts as the sole mechanism protecting production data.

Never place credentials in changelogs or source code. URLs and secrets should come from environment variables or a secret manager, such as datasource properties bound from environment:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/app
    username: app_user
    password: external-secret
```

Values above only illustrate configuration structure; production must pull secrets from a secret store or environment variables. Never print secrets in startup logs, configuration errors, or CI/CD artifacts.

### 9.1. Liquibase Parameters

Spring Boot supports various `spring.liquibase.*` properties such as `change-log`, `enabled`, `contexts`, `default-schema`, `liquibase-schema`, and `parameters`; exact names and scope should be checked against your Boot version. Parameters can be used for property substitution inside changelogs. Manage them by profile, but ensure previews and actual migrations use the exact same values.

## 10. Multiple DataSources: Liquibase Must Target the Right Database

An application might have one DataSource for business data and another for metadata or a separate database. If Liquibase connects to the wrong one, it may apply migrations to the wrong database or read unrelated history.

Spring Boot provides the `@LiquibaseDataSource` qualifier for designating a dedicated DataSource for Liquibase. Structural configuration example:

```java
@Bean
@LiquibaseDataSource
DataSource liquibaseDataSource(DataSourceProperties properties) {
    return properties.initializeDataSourceBuilder().build();
}
```

This is a structural example; in real applications, configure dedicated properties for the migration DataSource and verify which bean is `@Primary` and which bean Liquibase selects. Never create two DataSources pointing to the same database with different schemas without a clearly defined purpose.

Before production startup, verify Liquibase's actual JDBC URL, database/catalog/schema, account and DDL/DML privileges, `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` location, root changelog, and the DataSource used by repositories/JPA.

## 11. Multiple Replicas Starting Simultaneously and the Role of Liquibase Locks

In Kubernetes or scale-out environments, multiple replicas can start nearly simultaneously. If every instance has Liquibase enabled, they may all attempt to run migrations at once.

`DATABASECHANGELOGLOCK` helps coordinate: one process acquires the lock to execute migrations while others wait or behave according to Liquibase's locking mechanism. This lowers the risk of two Liquibase processes applying changesets concurrently, but it does not turn having every replica run migrations into an optimal deployment architecture.

Potential issues:

- Multiple replicas waiting on the lock prolong startup times.
- Timeouts or connection errors cause replicas to fail startup.
- A killed job can leave behind a stale lock requiring investigation.
- Old and new application versions run concurrently during rolling deployments, so migrations must be compatible with both.
- Another process outside Liquibase can still modify the schema; Liquibase locks do not coordinate DBAs or scripts using a different mechanism.

### 11.1. A Dedicated Migration Job

In multi-replica systems, one option is running Liquibase in a dedicated job before updating the application:

```text
Deploy pipeline
      |
      v
Migration Job (Liquibase update)
      |
      v
Verify schema / DATABASECHANGELOG
      |
      v
Allow application rollout
      |
      v
Replicas start with migration auto-run disabled
```

With this model, the application config can set `spring.liquibase.enabled: false` in the runtime profile; the migration job uses its own profile or entry point with Liquibase enabled. **Only disable Liquibase in the application after guaranteeing the migration job runs successfully before rollout.**

### 11.2. When Should the Application Run Liquibase Itself?

For small applications, single-instance setups, or development environments, auto-run at startup can be simple and practical. Even then, ensure proper connection and migration privileges, monitor startup duration, adopt a consistent strategy before scaling to multiple instances, check rolling-deploy compatibility, and avoid multiple pipelines/apps owning migrations simultaneously.

## 12. Error Categories and Handling

| Error Category | Symptoms | Investigation Path |
|---|---|---|
| Configuration | Unable to bind URL/profile/parameter | Verify active profile and environment variables |
| Connection | Connection refused, timeout, authentication failed | Check network, secrets, JDBC URL, and privileges |
| Resource | Root/included changelog not found | Inspect classpath and packaged artifact contents |
| Parsing | Invalid YAML/XML/SQL format | Read parser errors and inspect changelog |
| History | Checksum mismatch, changed identity | Compare commits, ID/author/path, and `DATABASECHANGELOG` |
| Precondition | `HALT` due to unmet data/schema check | Run diagnostic queries and fix underlying data |
| SQL/DDL | Syntax error, unsupported change, missing privilege | Inspect generated SQL, DBMS version, and grants |
| Constraint | Duplicate, NULL, orphan, or FK failure | Audit data before adding constraints |
| Lock | Liquibase waiting on lock or lock held | Verify active processes/sessions before releasing |
| Bean startup | Repository/JPA/service fails to initialize | Inspect database initialization dependencies and actual schema |

Read the root exception and changeset logs, not just the final line "Application run failed". Logs should reveal which database, changelog, changeset, and SQL/condition failed, while avoiding exposing passwords or sensitive details.

## 13. Recovery Workflow After a Startup Migration Failure

When the application fails to start due to Liquibase, proceed in order:

1. **Keep the application from receiving traffic.** If the schema is incomplete, do not bypass errors to open readiness.
2. **Identify the exact database.** Verify the URL, catalog/schema, and profile used by the process.
3. **Locate the failing changeset.** Read the root exception, Liquibase logs, and associated SQL.
4. **Inspect history.** Query `DATABASECHANGELOG` to see which changesets were recorded; verify the right metadata schema/table.
5. **Inspect the actual schema.** Check tables, columns, indexes, constraints, and data; do not rely solely on history.
6. **Assess partial application.** Check whether the failing changeset ran in a transaction, whether the DBMS performs implicit commits, and whether external side effects occurred.
7. **Fix the root cause.** For example, fix data mapping, grant missing privileges, correct resource paths, or add a new changeset.
8. **Evaluate retry/repair.** If the failing changeset was not recorded and left no partial effects, retrying after verification may be safe. If partial DDL/DML occurred, a compensating migration or controlled recovery is needed.
9. **Check locks.** Only run `release-locks` after confirming no valid migration process is running.
10. **Test on a representative database.** Confirm successful startup and verify data/schema afterward.
11. **Restart the application.** Only allow traffic once migrations and dependent beans are ready.

### 13.1. Do Not Delete History Rows to Retry

If changesets 001 and 002 succeeded and 003 failed, do not delete the first two rows to force Liquibase to re-run everything. That can cause duplicate create table/column errors and corrupt metadata. Identify the actual pending changesets and real database state instead.

### 13.2. Do Not Manually Mark Changesets as Ran

If SQL failed, do not insert rows into `DATABASECHANGELOG` or use `MARK_RAN` just to get Spring Boot past startup. Only use marking/sync mechanisms when the corresponding changes were already applied externally and fully verified against actual schema/data, with review and approval.

### 13.3. Never Release Locks by Guessing

If logs show a lock is held, verify the process, session, and lock timestamp first. Use `list-locks`/`release-locks` as supported by your version only once certain the lock is orphaned. Never update the `LOCKED` column directly via SQL without investigating.

## 14. Designing Changesets for Recoverable Startups

A well-designed changeset has clear scope, proper preconditions, and an evaluated recovery path.

### 14.1. Split Changes into Phases

Instead of one large changeset that creates tables, backfills millions of rows, adds FKs, and drops old columns, split it:

```text
001 EXPAND: add nullable column
002 REFERENCE: create/load lookup table
003 BACKFILL: populate data per rules
004 VERIFY: check NULL/orphan/invalid counts
005 CONSTRAIN: add NOT NULL/FK
006 CONTRACT: drop old structure once safe
```

Splitting makes it clear which step succeeded and which failed. It also allows deploying transitional application versions between phases.

### 14.2. Preconditions for Safe Halting

Example validating data before adding an FK:

```yaml
databaseChangeLog:
  - changeSet:
      id: 050-add-customer-status-fk
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account c
              WHERE c.status_code IS NOT NULL
                AND NOT EXISTS (
                    SELECT 1
                    FROM account_status s
                    WHERE s.code = c.status_code
                )
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_customer_account_status
            baseTableName: customer_account
            baseColumnNames: status_code
            referencedTableName: account_status
            referencedColumnNames: code
```

If orphan codes exist, startup fails fast. This protects integrity as long as the team has a clear data-remediation and redeployment process.

### 14.3. Restrict Irreversible Changes During Startup

Destructive changesets like `dropTable` or `dropColumn` must be carefully timed. If the new application starts while an older consumer is still running, contract migrations can break the old consumer. Do not combine expand and contract steps into the same startup when rolling deployments are used.

## 15. Testing Startup Ordering and Migration Failures

Integration tests must use the same DBMS as production when changes depend on engine-specific features. H2 does not always accurately emulate PostgreSQL, MySQL, Oracle, or SQL Server.

A testing strategy:

1. Start the application context against an empty database with Liquibase enabled.
2. Verify expected changesets are applied and required tables/columns exist.
3. Verify JPA mappings and repositories can use the migrated schema.
4. Intentionally seed data that fails a precondition on an isolated test database.
5. Start the context and verify the migration error prevents the context from becoming ready.
6. Inspect whether preceding changesets committed and examine actual schema state.
7. Fix the test data, re-run startup per procedure, and confirm success.
8. Verify runtime configuration when Liquibase is disabled solely for the dedicated-job model.

### 15.1. Example Post-Startup Schema Verification

In an integration test, after context initialization, JDBC can verify columns:

```java
@SpringBootTest
class LiquibaseStartupIntegrationTest {

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void migrationCreatesStatusColumn() {
        Integer count = jdbcTemplate.queryForObject(
            """
            SELECT COUNT(*)
            FROM information_schema.columns
            WHERE table_name = 'customer_account'
              AND column_name = 'status_code'
            """,
            Integer.class
        );

        assertThat(count).isEqualTo(1);
    }
}
```

This example uses Java text blocks and `information_schema` suitable for supporting DBMSs; if the database has multiple schemas with the same table name, add schema/catalog filters. Do not treat this query as a portable check across all engines.

### 15.2. Testing Fail-Fast Behavior

To test startup failure, create an isolated test context with a separate changelog/DB containing a guaranteed failing precondition. Verify the context fails to refresh and runners do not execute. Never intentionally break a shared database for testing.

### 15.3. Testing Locks and Startup Duration

In a lab environment, start two processes against the same database to observe locking and wait behavior. Never run concurrency tests like this on production. Record startup duration, lock logs, and `DATABASECHANGELOGLOCK` state.

## 16. CI/CD: Running Migrations Before Application Rollout

A multi-replica pipeline can adopt a dedicated migration job model:

```text
Build application + changelog artifact
                 |
                 v
Validate changelog / update-sql / tests
                 |
                 v
Backup & migration pre-check
                 |
                 v
Run one Liquibase migration job
                 |
                 v
Verify DATABASECHANGELOG + schema + data
                 |
                 v
Deploy application replicas
                 |
                 v
Readiness / smoke tests
                 |
                 v
Complete release
```

Principles:

- Use the exact reviewed changelog artifact.
- Both the migration job and application must expect the same schema version.
- The job must have timeouts, logs, and dedicated migration privileges.
- Only roll out the application after the job succeeds and post-checks pass.
- If the job fails, halt rollout; inspect database state before retrying.
- For rolling deployments, changesets must be compatible with both the currently running app version and the incoming version.
- Do not let each replica run the same migration sequence when the architecture specifies a centralized job.

In the dedicated-job model, the application can set `spring.liquibase.enabled=false` in the runtime profile. However, check deployment dependencies so application rollout never runs ahead of the migration job.

### 16.1. When to Use Startup Auto-Run?

Auto-run is suitable for small-scale, single-instance deployments or teams accepting startup-driven migrations. A dedicated job is generally better when there are many replicas, long or approval-gated migrations, multi-phase data checks, multiple services sharing a database, separation of DDL privileges from runtime accounts, or strict ordering across deployments.

There is no single right answer for every architecture. What matters is that each database has **one clear migration ownership process**, using a single traceable artifact and history.

## 17. Common Scenarios

| Symptom | Possible Cause | Resolution |
|---|---|---|
| App fails to start after deploy | Liquibase changeset error or precondition `HALT` | Find failing changeset, inspect history/schema, fix root cause |
| Repository reports missing table/column | Bean queried before initialization or migration hit wrong DB | Check DataSource, bean dependencies, and changelog |
| Prolonged startup across replicas | Multiple instances running Liquibase and waiting on lock | Use a centralized migration job or coordinate startup |
| Checksum mismatch after release | Executed changeset edited or inconsistent artifact | Compare commits/artifacts, preserve history, add new migration |
| Metadata table does not exist | Wrong database/schema or missing privileges to create metadata | Verify URL, schema, and Liquibase privileges |
| Migration halts on NULL/duplicate | Legacy data violates new constraint | Backfill, deduplicate, and audit before adding constraints |
| Startup retry keeps failing | Prior changeset committed or failed changeset left partial effects | Inspect real DB and design repair/compensating migration |
| Lock remains after process crash | Process killed or lock orphaned | Inspect processes/sessions then run `release-locks` when safe |
| Hibernate modifies schema itself | `ddl-auto` incompatible with Liquibase | Pick one migration owner, typically leaving Hibernate at `validate` |
| App starts even though migration hasn't run | Liquibase disabled but pipeline skipped prior job | Fix deployment ordering and readiness gates |

## 18. Hands-On Exercise: Simulating Startup Success and Failure

**Context:** A Spring Boot application using PostgreSQL where Liquibase creates the `customer_account` table and adds the `status_code` column. Repositories require this column as soon as the app is active.

### Step 1. Configure Startup

- Add the Liquibase dependency.
- Set `spring.liquibase.change-log` to the root changelog.
- Configure the DataSource via environment variables.
- Set Hibernate to `validate` or `none` per project policy.
- Prepare an empty lab database.

### Step 2. Successful Startup

Run the application and observe logs: DataSource is created; Liquibase loads the changelog and acquires the lock; pending changesets execute; `DATABASECHANGELOG` is updated; context completes, runners execute, and the application becomes ready.

Inspect the `status_code` column in the database and exercise the repository.

### Step 3. Induce a Controlled Failure

On an isolated test database, insert data causing a precondition failure (for example, `status_code IS NULL` before enforcing NOT NULL). Restart with the constraint-tightening changeset.

Expected: Liquibase halts at the precondition, the Liquibase bean fails to initialize, the application context fails to refresh, runners do not execute, and the app does not report ready. Preceding changesets may remain if already committed.

### Step 4. Investigate State

Inspect logs, `DATABASECHANGELOG`, schema, and data. Determine which changesets applied, which are pending, and whether partial effects occurred. Do not delete history to retry.

### Step 5. Fix and Restart

Fix the test data according to the approved mapping and re-run startup. Confirm the migration completes, repositories work, and the application is ready.

### Step 6. Simulate Multiple Replicas

Launch two lab processes against the same database. Observe `DATABASECHANGELOGLOCK`, wait durations, and behavior while one process runs migrations. Then design a dedicated migration job and compare.

**Completion criteria:** Able to explain the order DataSource → Liquibase → dependent beans → runners; demonstrate that migration failures trigger fail-fast startup; check for partial application and redeploy safely.

## 19. Spring Boot + Liquibase Operations Checklist

- [ ] Verified versions of Spring Boot, Liquibase, JDBC driver, and DBMS.
- [ ] `spring.liquibase.change-log` points to the right root changelog inside the artifact.
- [ ] Liquibase DataSource targets the right database/catalog/schema with proper permissions.
- [ ] `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` reside in the right metadata schema.
- [ ] Database-dependent beans initialize after initialization; custom beans declare explicit dependencies.
- [ ] Avoided database queries in constructors wherever possible.
- [ ] Hibernate does not concurrently manage schemas outside the agreed strategy.
- [ ] Preconditions and checksums are checked; migration errors are never swallowed to let the app report ready.
- [ ] Process exists to check for partial application after startup failures.
- [ ] History is never manually deleted/edited to force retries.
- [ ] Locks are only released after confirming no valid migration process remains active.
- [ ] Multi-replica setups have a clear migration ownership strategy.
- [ ] If Liquibase is disabled at app runtime, the migration job completes successfully before rollout.
- [ ] Tested both successful startup and fail-fast behavior on a representative DBMS.
- [ ] Readiness is achieved only after both schema and application beans are ready.
- [ ] Logs provide sufficient diagnostic detail without exposing credentials/secrets.
- [ ] Backups, compensating migrations, or recovery plans exist for irreversible changes.

**Conclusion:** Spring Boot typically executes Liquibase during application context initialization via the `SpringLiquibase` bean. Consequently, migrations finish before database-dependent beans and runners access the schema. If a migration fails, startup normally halts; however, earlier changesets may have already committed, so both history and actual schema state must be verified before retrying. In multi-replica environments, establish a single migration owner, govern locks properly, and only route traffic to the application once the database reaches the required state.
