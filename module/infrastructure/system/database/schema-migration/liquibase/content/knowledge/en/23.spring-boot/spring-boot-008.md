# Intentionally Disabling Migrations in Specific Environments

## 1. Why Control When Liquibase Runs?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, teams learn to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When integrating Liquibase with Spring Boot, an important operational decision is **whether the application should automatically run migrations during startup**.

In many projects, Spring Boot auto-configures Liquibase whenever the integration library is on the classpath. This is convenient in development: start the app, and Liquibase reads the changelog and applies missing changesets. However, that same behavior is not always appropriate:

- An integration test needs to initialize the schema from its own fixture and precisely control sample data.
- A demo or sandbox environment uses a pre-provisioned database and must not allow the application to alter the schema.
- Production runs multiple replicas and the team wants a dedicated job to run migrations before rolling out the application.
- A service only reads a database managed by another platform team.
- A test run needs to verify the application works against a pre-prepared schema.

Spring Boot provides the `spring.liquibase.enabled` property to turn Liquibase auto-configuration on or off in the application. When set to `false`, Spring Boot does not automatically create the default auto-configured Liquibase bean; the application does not run migrations via that auto-configured integration during startup.

**Intentionally disabling migrations does not mean the database needs no migrations.** It means responsibility for updating the schema shifts to another step or system, or that the environment is explicitly defined not to execute migrations.

### Learning Objectives

After this lesson, you should be able to:

1. Configure `spring.liquibase.enabled` per environment via application properties/YAML, profiles, and environment variables.
2. Distinguish disabling Liquibase auto-configuration from disabling all mechanisms that can alter the schema.
3. Decide which environments should let Liquibase run at app startup and which should use a separate migration job.
4. Ensure the database is provisioned and compatible when the application starts with Liquibase disabled.
5. Avoid mistakes caused by profiles, property precedence, custom beans, or unintended environment overrides.
6. Design tests, CI/CD, logging, and quality gates to prove migrations run in the right place at the right time.
7. Troubleshoot cases where migrations are accidentally disabled or accidentally executed in a disallowed environment.

**Principle:** Only disable migrations once it is explicitly established who owns creating/updating the schema, when that step runs, and what evidence confirms the database is compatible with the application version.

## 2. How Spring Boot Integrates Liquibase

When the appropriate Liquibase dependency is present in a Spring Boot application and auto-configuration is active, Spring Boot can create a `SpringLiquibase` bean. This bean uses the datasource and configuration properties to read the changelog, check history, and run required changesets during the application startup lifecycle.

A minimal configuration typically looks like:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

In this configuration:

- `enabled: true` requests automatic Liquibase integration to be enabled.
- `change-log` specifies the root changelog.
- Connection, schema, contexts, labels, and other properties can be configured per project.

In Spring Boot, `spring.liquibase.enabled` usually defaults to `true` when Liquibase auto-configuration is present and active, unless configuration or auto-configuration conditions change. Verify behavior on your exact Spring Boot version and dependencies; never rely on implicit defaults for production deployments.

### 2.1. What Happens When enabled Is Set to false?

Example:

```yaml
spring:
  liquibase:
    enabled: false
```

With standard auto-configuration, Spring Boot does not create the auto-configured Liquibase bean. Therefore:

- The changelog is not automatically executed via that auto-configured bean during startup.
- Liquibase does not record new changesets into `DATABASECHANGELOG` during that startup.
- Other application initialization steps continue running.
- The application must connect to a database whose schema is compatible with the application version.

**Note:** This property controls Spring Boot's auto-configuration integration. It does not disable every possible way to run Liquibase. A manually declared `SpringLiquibase` bean, a manual Liquibase API call, a CLI process, another migration job, or an independent pipeline can still run migrations if configured.

### 2.2. Disabling Liquibase Does Not Automatically Disable All Schema Initialization

An application may simultaneously have multiple schema management mechanisms:

- Liquibase.
- Flyway.
- Hibernate/JPA schema generation.
- Spring SQL initialization from `schema.sql` and `data.sql`.
- Scripts executed by containers, DBAs, operators, or migration jobs.

Therefore, `spring.liquibase.enabled=false` only states that auto-configured Liquibase integration does not run. It does **not** guarantee no other mechanism creates or modifies the schema.

Inspect configurations for all related mechanisms before declaring an environment to be in "no automatic schema changes" mode.

## 3. Enabling by Default and Disabling by Profile

A clear approach is setting the default policy in `application.yml` and overriding explicitly in profiles with different needs.

### 3.1. Default Configuration

```yaml
# application.yml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

This configuration allows environments without overrides to use Liquibase auto-configuration. Keeping it enabled by default fits when the application is responsible for updating the schema at startup.

### 3.2. Disabling in the sandbox Profile

```yaml
# application-sandbox.yml
spring:
  liquibase:
    enabled: false
```

Start the application with the `sandbox` profile:

```bash
java -jar orders-service.jar --spring.profiles.active=sandbox
```

Or via environment variable:

```bash
SPRING_PROFILES_ACTIVE=sandbox
```

When this profile is active, `spring.liquibase.enabled=false` can override the default value, depending on property source precedence and how the application loads config. Operators must confirm the expected profile is actually active and check the final resolved property value.

### 3.3. Do Not Create Environment Profiles Mechanically

Not every project needs `application-dev.yml`, `application-test.yml`, `application-staging.yml`, and `application-prod.yml` all following the same policy. Profiles should represent meaningful configuration groups or behaviors.

For example, a team might want:

| Environment | Liquibase Policy | Rationale |
|---|---|---|
| Local developer | Enabled | Application builds its own schema for fast development |
| Unit tests without DB | Per test config | No database migrations needed |
| Integration tests with real DB | Usually enabled | Verifies changelogs execute properly |
| Tests with pre-built schema fixture | Can be disabled | Fixture is the controlled schema source |
| Read-only sandbox | Disabled | Database is pre-provisioned and read-only |
| Staging | Enabled in app or dedicated job | Must rehearse the exact production workflow |
| Production | Follows one chosen mechanism | Avoids multiple processes sharing migration ownership |

This table is a policy example, not a rigid rule. What matters is documenting who owns migrations in every environment.

## 4. Configuring Multiple Profiles in a Single YAML File

Spring Boot supports multi-document YAML files. You can use `spring.config.activate.on-profile` to apply settings to a specific profile:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml

---
spring:
  config:
    activate:
      on-profile: sandbox
  liquibase:
    enabled: false
```

The first document provides shared defaults; the second applies only when the `sandbox` profile is active.

When reviewing multi-document configurations, check:

- Do profile names match deployment configurations?
- Do profile groups or profile includes activate extra unexpected configurations?
- Does another `application-sandbox.yml` file override values?
- Do environment variables or command-line arguments override profile YAML?
- Do multiple documents declare the same property, making the final value hard for readers to determine?

Avoid nesting profile documents arbitrarily or duplicating multiple `enabled` settings without a clear policy.

## 5. Environment Variables and Configuration Precedence

In container/Kubernetes environments or deployment platforms, environment variables are often more convenient than creating a separate config file per instance.

Corresponding environment variable name:

```bash
SPRING_LIQUIBASE_ENABLED=false
```

Example running a JAR:

```bash
SPRING_LIQUIBASE_ENABLED=false java -jar orders-service.jar
```

In Spring Boot, property values come from multiple configuration sources with different precedence levels; command-line arguments, system properties, environment variables, and other property sources can override values in application YAML/properties files. Exact ordering and active sources depend on launch method and Spring Boot version.

### 5.1. Why Does Profile YAML Say false Yet the App Still Runs Liquibase?

Possible causes:

- An environment variable `SPRING_LIQUIBASE_ENABLED=true` is set in the deployment.
- Command-line arguments specify a different value.
- `SPRING_APPLICATION_JSON` supplies another property value.
- The intended profile was not activated.
- An external configuration file mounted outside the JAR overrides it.
- The project declares a custom `SpringLiquibase` bean or invokes Liquibase manually.

Conversely, a config file setting `enabled: true` while a production environment variable sets `false` can unexpectedly disable migrations.

### 5.2. How to Verify the Final Value

You can use Actuator/configuration diagnostics in protected environments to inspect bound properties, or safely log at startup:

- Active profiles.
- Effective value of `spring.liquibase.enabled`.
- Chosen migration mechanism (startup bean vs. independent job).
- Application version and commit/artifact.
- Target database/schema as a credential-free identifier.

Never expose configuration endpoints or sensitive values to the public internet. If using Actuator `env` or `configprops`, enforce strict access control and masking.

## 6. When Should Migrations Be Disabled in the Application?

### 6.1. Database Managed by Another System

A service may simply be a consumer of a database owned by a data or platform team. The service lacks permission to alter schemas and is only authorized to read/write per contract.

In this case, setting `spring.liquibase.enabled=false` can be the right policy. Ensure:

- The database is provisioned before the application starts.
- The schema version falls within the range supported by the application.
- A schema change contract exists between owner and consumer teams.
- A mechanism exists to detect incompatible schemas.
- The runtime user lacks DDL privileges if unnecessary.

### 6.2. Production Uses a Dedicated Migration Job

A common pattern is separating the migration step from application replica startup:

1. Pipeline builds application artifact and changelog from the same revision.
2. Migration job starts once with controlled DDL/DML privileges.
3. Job runs `validate`, inspects plan, and updates the database.
4. Job runs schema/data post-checks and reports results.
5. Only when migrations pass does the pipeline roll out the application version.
6. Application replicas start with `spring.liquibase.enabled=false`.

The goal is clarifying a single process responsible for migrations, reducing concurrent initialization across replicas, and separating application database privileges from schema modification privileges.

**Important:** If the migration job uses Spring Boot and the same auto-configuration, that job must have Liquibase enabled. If the job uses Liquibase CLI, Spring Boot properties do not control the CLI process; the job must configure the CLI separately.

### 6.3. Demo/Sandbox Environments Disallowing Schema Changes

Sandboxes may use shared databases, cloned databases, or pre-provisioned schemas. Letting the application run migrations itself could affect other users or break environment reproducibility. Disabling auto-migration makes sense when a separate schema provisioning/refresh process exists.

### 6.4. Tests Using Schema Fixtures

A test may build schemas using fixtures, scripts, or pre-prepared container images. Disabling Liquibase in the test context prevents extra migrations from altering the fixture state.

However, if the test's goal is verifying migrations, **do not disable Liquibase**. Maintain an integration test suite running changelogs from an empty database and from prior schema versions.

## 7. When Should It Not Be Disabled?

Never disable it just to make the application start faster when no alternative schema update mechanism exists.

Cases requiring caution:

- Local developers need Liquibase to create schemas for the app to run.
- Integration tests are meant to verify migrations.
- Staging rehearses the production-like workflow.
- Production lacks a migration job or replacement DBA process.
- A new release requires columns/indexes/constraints that do not yet exist.
- No compatible schema version check exists.
- Data changes must run before the app reads new data.

If migrations are disabled in one environment without running them elsewhere, the application may start successfully and then fail when querying new tables/columns. Some errors only surface when an endpoint or batch job is invoked, delaying failure past startup.

## 8. Distinguishing Disabling Liquibase from Other Schema Initialization Mechanisms

This is one of the most frequent sources of confusion when operating Spring Boot.

### 8.1. Liquibase

```yaml
spring:
  liquibase:
    enabled: false
```

Disables Liquibase auto-configuration via the Spring Boot property.

### 8.2. Hibernate/JPA Schema Generation

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: none
```

`spring.jpa.hibernate.ddl-auto` controls Hibernate's schema generation behavior, with common values `none`, `validate`, `update`, `create`, and `create-drop`. Exact behavior also depends on environment and settings.

- `none`: does not instruct Hibernate to manage DDL.
- `validate`: checks mappings against the schema within Hibernate's capabilities, without modifying the schema.
- `update`: attempts to alter the schema to match mappings; should not replace controlled migrations.
- `create`/`create-drop`: creates or drops structures per lifecycle, especially dangerous if pointed at real data.

Disabling Liquibase while leaving `ddl-auto=update` still lets Hibernate modify the schema. If Liquibase is the sole schema management source, configure Hibernate not to alter schemas automatically; `validate` can be helpful for checking mappings, provided its scope and timing are evaluated.

### 8.3. Spring SQL Initialization

```yaml
spring:
  sql:
    init:
      mode: never
```

`spring.sql.init.mode` controls script-based initialization such as `schema.sql`/`data.sql` as supported by Spring Boot. It is not a toggle for Liquibase.

To disable Spring SQL initialization, configure it separately. Never assume `spring.liquibase.enabled=false` stops `schema.sql` from running.

### 8.4. Flyway

```yaml
spring:
  flyway:
    enabled: false
```

Flyway is another migration tool. If the project includes Flyway dependencies/configurations, clearly determine which tool owns migrations. Never let Flyway and Liquibase both modify one schema in the same environment without explicit ownership and ordering design.

### 8.5. Comparison Table

| Mechanism | Controlling Property | Role |
|---|---|---|
| Liquibase auto-configuration | `spring.liquibase.enabled` | Runs changelogs via Spring Boot |
| Hibernate DDL | `spring.jpa.hibernate.ddl-auto` | Validates/creates/alters schema from mappings |
| Spring SQL initialization | `spring.sql.init.mode` | Loads `schema`/`data` SQL scripts |
| Flyway auto-configuration | `spring.flyway.enabled` | Runs Flyway migrations |
| Independent CLI/job | Process-specific configuration | Runs migrations outside app startup |

When a PR changes `spring.liquibase.enabled`, reviewers should also check other properties that could still modify the database.

## 9. Designing Environment-Specific Policies

A clear policy table prevents situations where a profile disables migrations and no one knows what updates the schema instead.

| Environment | Liquibase in App | Schema Source | Mandatory Checks |
|---|---|---|---|
| Personal local | Usually enabled | Changelog with source | Start from empty database |
| Unit tests without DB | Irrelevant or disabled | No database | Independent Java logic tests |
| Integration tests | Usually enabled | Changelog | Run migrations on matching DBMS |
| Fixture-based tests | Can be disabled | Versioned fixture | Verify fixture version/contract |
| Shared sandbox | Can be disabled | Platform/provision job | Verify schema version and permissions |
| Staging | Mirrors production model | App startup or migration job | End-to-end rehearsal |
| Multi-replica production | Often considers dedicated job | Migration pipeline | Single owner, post-checks, approval |
| Read-only consumer | Disabled | External database owner | Schema compatibility and read-only rights |

No single policy fits every architecture. What matters is documenting the **migration owner**, triggers, artifacts, permissions, ordering, and acceptance criteria.

## 10. Production Model: Dedicated Migration Job

When an application has many replicas, letting every replica run migrations can complicate timing, permissions, and observability. Liquibase uses its history lock to coordinate processes targeting the same changelog/database, but locks do not replace release workflows or resolve contention from external systems.

A separated model:

```mermaid
flowchart TD
    A["Build application + changelog artifact"] --> B["Validate and review SQL"]
    B --> C["Migration job: Liquibase enabled"]
    C --> D["Verify schema + data"]
    D --> E{"Migration passed?"}
    E -- "No" --> F["Halt rollout, investigate"]
    E -- "Yes" --> G["Deploy app replicas: Liquibase disabled"]
    G --> H["Smoke test and monitoring"]
```

### 10.1. Two Configurations for Two Processes

Runtime application:

```yaml
# application-production.yml
spring:
  liquibase:
    enabled: false
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
```

Migration job using Spring Boot:

```yaml
# application-migration.yml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

The migration job must run with a controlled migration profile/configuration, using the exact same artifact and changelog revision as the application about to deploy. If the runtime app and job pull changelogs from different commits, schema migrations may not match the new code.

### 10.2. Release Sequence

1. Build an immutable artifact and record commit/version.
2. Run `validate` and inspect the plan against the target database.
3. Verify backups/preconditions and approvals.
4. Run the migration job exactly once per orchestration.
5. Run structural and data post-checks.
6. If successful, roll out the application.
7. If failed, halt rollout and trigger the incident workflow.
8. Record changesets, timestamps, results, and artifacts.

If the migration job fails, never enable Liquibase across all app replicas as an emergency workaround. First determine which changesets committed, how far data changed, and whether retrying is safe.

### 10.3. Separating Database Privileges

One benefit of a dedicated migration job is separating accounts:

- Migration user holds required DDL/DML privileges during job execution.
- Runtime user holds only application-required privileges without schema create/drop permissions.
- Post-check user holds read-only access to verify metadata and data.

Never store migration credentials in container images or repositories. Supply secrets at runtime, restrict duration and scope of privileges, and protect logs.

## 11. Testing: When to Disable Liquibase in the Test Context?

### 11.1. Tests Verifying Migrations

For migration integration tests, keep Liquibase enabled on the test database:

- Provision an empty database or DBMS container.
- Start the application context with Liquibase enabled.
- Verify expected changesets are applied.
- Verify schema, constraints, data, and history.
- Run repository/entity compatibility tests.

If Liquibase is always disabled across all tests, teams may not catch broken changelogs until staging or production.

### 11.2. Tests Using Schema Fixtures

You can disable Liquibase when a test intentionally builds schemas via separately managed fixtures:

```java
@SpringBootTest(properties = "spring.liquibase.enabled=false")
class OrdersReadOnlyIntegrationTest {
    // Test uses pre-built schema fixture.
}
```

Fixtures must stay compatible with the application version. Include fixture verification rather than assuming pre-existing databases are valid.

### 11.3. Tests Using Environment Variables or Dynamic Properties

Example with `@DynamicPropertySource`:

```java
@SpringBootTest
class OrdersFixtureTest {

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.liquibase.enabled", () -> "false");
    }
}
```

This passes dynamic properties in tests. Verify no other test configuration overrides it or manually instantiates a Liquibase bean.

### 11.4. Splitting Test Suites by Purpose

A sensible strategy:

| Test Type | Liquibase | Goal |
|---|---|---|
| Unit tests | No database needed | Isolated Java logic |
| Repository integration | Enabled or controlled fixture | Queries/mappings against real schema |
| Migration integration | Enabled | Execute changelog and verify results |
| Application compatibility | Can be disabled if schema provisioned separately | Verify app on defined schema version |
| Migration job test | Enabled in job process | Verify actual deployment mechanism |

If multiple test classes share a database, manage ordering, data resets, and `DATABASECHANGELOG` state. Never let tests run competing migrations or rely on schema left over by a previous test.

## 12. Other Ways to Disable and Why Caution Is Needed

### 12.1. Disabling by Profile

`application-sandbox.yml` is clean when the profile represents a sandbox environment. However, if a deployment omits the profile, the application may start with defaults and migrations enabled.

### 12.2. Disabling by Environment Variable

`SPRING_LIQUIBASE_ENABLED=false` is convenient for containers and orchestrators. Yet an environment variable can accidentally apply to multiple deployments if ConfigMaps/manifests are shared. Declare it explicitly on the workload that needs it disabled.

### 12.3. Disabling by Command-Line Property

```bash
java -jar orders-service.jar --spring.liquibase.enabled=false
```

This is useful for a deliberate one-off run, but can be hard to audit if arguments are not recorded in deployment configs. Record the exact command/manifest and effective values.

### 12.4. Disabling Auto-Configuration via Annotations or Excludes

Projects can exclude auto-configuration or customize beans per profile. This alters application wiring structure and is usually harder to observe than a simple property.

Only do this when there is a clear architectural requirement. If the goal is merely toggling per environment, dedicated properties are usually easier to read, test, and operate.

### 12.5. Declaring a Custom SpringLiquibase Bean

If a project creates its own `SpringLiquibase` bean, review bean creation conditions and profiles. `spring.liquibase.enabled=false` controls auto-configuration; it does not automatically disable custom beans declared by the application.

For instance, a bean annotated with `@Profile("migration")` may appear only when the `migration` profile is active. When changing configuration approaches, test both enabled and disabled profiles to avoid running migrations twice or not at all.

## 13. Common Errors When Disabling Migrations

| Symptom | Possible Cause | How to Check |
|---|---|---|
| App starts but endpoints fail on missing column | Liquibase disabled, migration never ran | Check schema version, changesets, and logs |
| Migration still runs despite property `false` | Custom bean, API call, or another job | Find source creating `SpringLiquibase` or CLI/job process |
| Works locally, staging misses schema | Different profiles/env vars | Inspect active profiles and effective properties |
| Hibernate creates/modifies schema itself | `ddl-auto` still set to `update`/`create` | Review JPA schema generation settings |
| `schema.sql` still executes | SQL initialization still active | Check `spring.sql.init.mode` |
| Migration tests do not run | Test profile disables Liquibase | Inspect test properties and context |
| Prod app skips migration and job skips too | No replacement owner configured | Check pipeline dependencies and rollout gates |
| Migration job runs wrong changelog | Job artifact differs in revision from app | Compare commits, image digests, and changelog paths |
| Two processes run migrations concurrently | App startup and job both enabled | Establish a single migration owner |
| Startup passes but app is incompatible | No schema/contract post-checks | Run schema compatibility and smoke tests |
| Config says `false` yet DDL still happens | Flyway, Hibernate, scripts, or custom code | Audit all schema initializers |
| Sandbox accidentally runs migrations | Profile inactive or property overridden | Check property sources and deployment manifest |

### 13.1. Never Treat Successful Startup as Proof of a Valid Schema

When Liquibase is disabled, Spring Boot can start without ever checking the changelog or applying changesets. If startup code does not touch the missing table/column, errors may only surface on the first request or a batch job hours later.

Implement explicit compatibility verification before serving traffic, such as a health/readiness check reading schema version or verifying critical objects. Never allow check endpoints to execute DDL accidentally.

## 14. Observing and Proving Migrations Were Intentionally Disabled

When Liquibase is disabled, operators need to know whether that state reflects policy or a configuration mistake.

A safe startup log might record:

```text
Application: orders-service
Profile: production
Liquibase auto-run: disabled
Schema owner: deployment-migration-job
Expected schema release: orders-db-2026.11
Application release: orders-service-4.8.0
```

This is an illustrative log template. Never log URLs containing credentials, passwords, tokens, or personal data.

### 14.1. Details to Observe

- Active profiles and relevant configuration sources.
- Final resolved value of `spring.liquibase.enabled`.
- Migration owner and job/run identifier.
- Expected artifact/changelog revision.
- Target database/schema in a safe identifier format.
- Required schema version or changeset set.
- Post-check outcomes before opening traffic.

### 14.2. Health Checks and Readiness

If the application does not run Liquibase itself, readiness can depend on a schema version verification step—for instance, a platform-managed version table or checks for mandatory objects.

Distinguish:

- **Liveness:** is the process still running?
- **Readiness:** is the application ready to accept traffic?
- **Schema compatibility:** does the database satisfy the contract required by this app version?

Never place heavy queries or full-table scans inside a continuously polled health endpoint. Schema checks should be lightweight, read-only, and fail cleanly.

## 15. Relationship to DATABASECHANGELOG and Migration State

When Liquibase auto-run is disabled, the application does not update changeset history via that auto-configured bean. However, `DATABASECHANGELOG` still exists from prior runs and can be updated by a migration job or another process.

Reference query:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Do not inspect only this table and conclude the database is compatible. It records changesets per Liquibase history; it does not prove a DBA has not edited the schema manually, that data is accurate, or that all changesets selected for the new release ran.

### 15.1. Reconciling Schema Version with Application Release

If an application requires a minimum schema version, the pipeline or readiness check must compare the required version against database state. You can use an organization-managed version table or deterministic rules derived from changeset history.

Do not hard-code a single changeset ID in multiple places without a synchronized update process. It is better to define an explicit compatibility contract between app releases and schema releases.

### 15.2. Newly Provisioned Databases

If Liquibase is disabled in a newly created environment, the database may be completely empty. In that case, the application may fail to start or error on its first query. Provisioning workflows must run migrations beforehand, or the environment must be created from a pre-built, verified image/snapshot.

## 16. Safety During Multi-Replica Rollouts

If every replica has Liquibase enabled, Liquibase's locking coordinates updates against the same database. However, teams must still govern release ordering and compatibility.

When moving to a dedicated migration job:

1. Enable migrations in the job.
2. Disable migrations in the application deployment.
3. Ensure the job completes before the new app accepts traffic.
4. Roll out the app only when post-checks pass.
5. Maintain a single owner for changesets.
6. Prevent old jobs or uncontrolled retries from running against a different artifact.

### 16.1. When the Migration Job Fails

Do not enable migrations across all replicas to "retry". Instead:

- Halt the rollout.
- Read Liquibase and DBMS logs.
- Check which changesets were recorded in `DATABASECHANGELOG`.
- Inspect whether schema/data changed partially.
- Determine whether transactions/DDL can roll back.
- Retry only after verifying database state and idempotency.
- If needed, use compensating changesets or recovery runbooks.

A job exiting non-zero does not prove no SQL committed. The DBMS and operation type determine transactionality.

## 17. CI/CD: Turning the Toggle Policy into an Explicit Contract

Pipelines must distinguish the **migration job** from the **application deploy job**.

### 17.1. Proposed Pipeline

```mermaid
flowchart TD
    A["Build app + changelog artifact"] --> B["Validate and test migration"]
    B --> C["Review update-sql and approval"]
    C --> D["Migration job: Liquibase enabled"]
    D --> E["Verify schema + data"]
    E --> F{"Passed?"}
    F -- "No" --> G["Halt rollout and investigate"]
    F -- "Yes" --> H["Deploy app replicas: Liquibase disabled"]
    H --> I["Readiness + smoke test"]
    I --> J["Record release"]
```

This model is one option when an organization wants separate approvals for migrations. If a project chooses app startup as the migration owner, the pipeline must guarantee only that single mechanism runs and enforce matching post-checks.

### 17.2. Quality Gates Before Disabling in the App

Before setting `SPRING_LIQUIBASE_ENABLED=false` on an application workload, the pipeline should verify:

- The migration job for the exact release completed successfully.
- Changelog/artifact and target database match.
- Required changesets show appropriate history states.
- Schema and data post-checks passed.
- The new application is compatible with the deployed schema.
- Readiness checks can verify traffic-serving conditions.

If any mandatory condition is missing, the pipeline must not continue rolling out the app merely because the process starts up.

### 17.3. Quality Gates When an Environment Must Stay Permanently Disabled

For consumer/read-only services, pipelines can verify the property is `false` and the runtime user lacks DDL privileges. Also verify the schema contract from the database owner and run a real connectivity test.

Disabling migrations without checking privileges is only an application-layer policy; if the runtime user still holds DDL privileges, code or other tools can still alter the schema.

## 18. Configuration Change Review Checklist

When a PR adds or modifies `spring.liquibase.enabled`, reviewers can use this checklist.

### Purpose and Ownership

- [ ] PR explains why the environment needs migrations disabled.
- [ ] Replacement process/team responsible for schema updates is named.
- [ ] Timing and conditions for running migrations are defined.
- [ ] No two migration mechanisms share ownership of one schema.

### Configuration

- [ ] Default values are understood and intentional.
- [ ] Intended profiles are properly activated.
- [ ] Environment variable/command-line overrides checked.
- [ ] No unexpected external configuration files outside the JAR override values.
- [ ] Custom `SpringLiquibase` beans or API calls accounted for.
- [ ] Hibernate, Flyway, and SQL initialization do not alter the schema unexpectedly.

### Database and Compatibility

- [ ] Database is provisioned/migrated before the app needs it.
- [ ] Schema version is compatible with the application release.
- [ ] Runtime user holds appropriate least privilege.
- [ ] Readiness/smoke tests verify required objects.
- [ ] Newly created databases have a bootstrap workflow.

### Pipeline and Operations

- [ ] Migration job uses the exact same artifact/changelog revision as the app.
- [ ] Job completes before rollout if the app disables auto-migration.
- [ ] Schema/data post-checks act as a quality gate.
- [ ] Logs clearly state migrations were intentionally disabled.
- [ ] Alerts trigger if the job fails to run or schema version mismatches.
- [ ] Runbook covers job failure, partial application, and retries.

## 19. Hands-On Exercise: Separating the Migration Job from a Spring Boot Application

**Context:** The `orders-service` runs 4 replicas in production. Previously, each instance ran Liquibase at startup. The team wants to move to a single migration job to enable approvals and post-checks before deploying the application.

### 19.1. Before State

- Liquibase dependency resides in the application.
- `spring.liquibase.enabled` is not explicitly configured.
- On every rollout, replicas start closely together.
- Pipeline lacks an independent schema verification step.
- Runtime account holds higher privileges than the application needs.

### 19.2. Target Design

**Shared configuration:**

```yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

**Migration job:**

```yaml
spring:
  liquibase:
    enabled: true
```

**Production application:**

```yaml
spring:
  liquibase:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
```

### 19.3. Deployment Sequence

1. Build a single artifact containing the app and changelog.
2. Run `validate`, test migrations, and review SQL.
3. Run the migration job using the migration-privileged user.
4. Verify changeset results and schema/data post-checks.
5. If passed, roll out 4 app replicas with Liquibase disabled and restricted runtime user.
6. Run readiness/smoke tests.
7. Record release, changelog revision, and migration job run ID.

### 19.4. Scenarios to Handle

- **Job does not start:** halt app rollout.
- **Job fails mid-changeset:** inspect transactions, committed SQL, and history before retrying.
- **Job succeeds but post-check fails:** halt rollout, execute recovery plan.
- **App starts yet readiness fails:** inspect schema contract and app version.
- **An older deployment still has Liquibase enabled:** audit workload configs to avoid two owners running concurrently.
- **Job and app use different artifact revisions:** do not proceed; produce a consistent release.

### 19.5. Pass Criteria

The exercise passes when:

- Exactly one migration owner exists in the release.
- The job uses the exact right artifact/changelog.
- The production app does not run Liquibase itself.
- Schema is updated before the app.
- Post-checks are a mandatory gate for rollout.
- Migration and runtime privileges are cleanly separated.
- Failure/retry recovery runbooks are actionable.

## 20. Self-Check Questions

1. Which component in Spring Boot does `spring.liquibase.enabled=false` control?
2. Why does disabling auto-configuration not prevent a CLI process or custom bean from running Liquibase?
3. If the `sandbox` profile sets `false` while an environment variable sets `true`, what should you check?
4. Does disabling Liquibase stop Hibernate `ddl-auto=update` from modifying the schema?
5. Does `spring.sql.init.mode=never` replace `spring.liquibase.enabled=false`?
6. When should integration tests keep Liquibase enabled instead of using schema fixtures?
7. In the dedicated migration job model, why must the job and app use the exact same artifact/changelog revision?
8. If a job fails after some DDL committed, why shouldn't you retry blindly?
9. When the app disables migrations, what conditions should readiness verify?
10. Why might multi-replica production choose a dedicated migration job?
11. How can a read-only service disable Liquibase while still checking schema compatibility?
12. Why restrict the runtime account's DDL privileges once migrations move to a separate job?

## 21. Key Principles to Remember

- `spring.liquibase.enabled` controls Liquibase auto-configuration in Spring Boot.
- Disabling auto-run is only safe when a migration owner or managed schema source is explicitly established.
- Use profiles, environment variables, or command-line properties intentionally; always verify effective values.
- Never assume disabling Liquibase disables Hibernate DDL, Flyway, `schema.sql`, or custom initializers.
- Integration tests must run migrations in at least one test suite to catch changelog errors.
- For multi-replica production, consider a dedicated migration job and disable auto-run on application replicas.
- The migration job and app must use the exact same artifact, changelog revision, and target database.
- Never roll out the app if the migration job or post-checks have not passed.
- Readiness must verify schema compatibility when the app does not run migrations itself.
- Separate migration DDL privileges from runtime privileges whenever architecture permits.
- Never retry a failed job before determining exact changeset, transaction, and database state.
- Clearly log under which policy migrations are disabled and who owns schema updates.

**Conclusion:** Intentionally disabling migrations in certain environments is a decision about ownership and deployment ordering. `spring.liquibase.enabled=false` is useful when a database is pre-provisioned or a dedicated migration job owns updates. Without a replacement step, however, the application can run against an outdated schema and fail only when accessing data. Combine environment-specific configs, property precedence checks, governance over other schema tools, CI/CD quality gates, and compatibility post-checks to ensure Liquibase runs in the right place at the right time.
