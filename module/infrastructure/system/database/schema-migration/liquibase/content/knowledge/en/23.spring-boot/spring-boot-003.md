# Using the Application DataSource or a Dedicated Migration Connection

When integrating Liquibase into Spring Boot, a key decision is **whether Liquibase will use the application's own DataSource or a separate database connection dedicated to migrations.** Both approaches are valid, but they establish different permission and operational boundaries. Sharing simplifies configuration; a dedicated connection separates DDL privileges from the runtime account, providing clearer credential control and deployment coordination.

This lesson belongs to the **Spring Boot** chapter of the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module. The module aims to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on how Spring Boot supplies a DataSource to Liquibase, how to configure a dedicated migration connection, how to select beans when multiple DataSources exist, and how to avoid running migrations with the wrong account or against the wrong database.

## 1. Two Connection Models

Spring Boot can auto-configure Liquibase when the appropriate dependency is present, Liquibase is enabled, and a valid DataSource exists. If no separate connection is declared, Liquibase typically uses the application's primary DataSource. If a dedicated migration connection is declared or a bean marked for Liquibase is provided, Liquibase can use that connection instead.

### 1.1. Sharing the Application DataSource

~~~text
Spring Boot
    |
    v
Application DataSource
    |----------------------|
    v                      v
Liquibase               JDBC/JPA application
    |                      |
    v                      v
DATABASECHANGELOG       SELECT / INSERT / UPDATE
DDL migration           business queries
~~~

One DataSource and one set of credentials are used for both migrations and business access. This account must hold all DDL privileges required by the changelog as well as the DML privileges needed by the application.

Advantages:

- Less configuration and fewer beans.
- No need to manage two sets of credentials or two connection pools.
- Well suited for development, test environments, or small applications with simple permission models.
- Reduces the risk of two URLs pointing to different databases when only one connection is configured.

Trade-offs:

- The runtime account may have to hold `CREATE`, `ALTER`, `DROP`, or broad schema administration privileges.
- If application credentials are compromised, the blast radius includes the schema itself.
- Harder to distinguish business operations from migration operations when auditing by database user.
- Harder to enforce the principle of least privilege for the runtime service.

### 1.2. Using a Dedicated DataSource for Liquibase

~~~text
Spring Boot
    |-----------------------------|
    v                             v
Application DataSource       Liquibase DataSource
    |                             |
    v                             v
Runtime DB role              Migration DB role
    |                             |
    v                             v
JDBC/JPA business             DATABASECHANGELOG
SELECT / INSERT / UPDATE      DDL / migration
~~~

Both DataSources can point to **the same database and schema**, while using different users/roles:

- The application DataSource uses a runtime account with permissions needed to query and write business data.
- The Liquibase DataSource uses a migration account with DDL privileges and read/write access to Liquibase metadata tables.

Advantages:

- Separates schema deployment privileges from runtime execution privileges.
- Allows migration credentials to be provisioned only during startup or deployment.
- Database audits easily identify actions performed by the migration role.
- Allows applying different network, secret, pool, and timeout policies.

Trade-offs:

- Requires managing two URLs, two sets of credentials, and two configurations.
- Must ensure both connections point to the exact target database/schema.
- Increases the number of components to inspect during startup and troubleshooting.
- When manually configuring multiple DataSource beans, you must clearly designate which bean belongs to Liquibase and which is primary for JDBC/JPA.

## 2. How Spring Boot Selects the DataSource for Liquibase

In standard Spring Boot configurations, there are three cases:

1. **A `@LiquibaseDataSource` bean exists:** a bean explicitly marked for Liquibase.
2. **Dedicated connection properties `spring.liquibase.url` with required credentials exist:** Boot can create a separate DataSource for Liquibase.
3. **No dedicated configuration/bean exists:** Liquibase typically uses the application's primary DataSource.

Exact conditions and precedence may vary across Spring Boot versions and custom bean configurations. When an application declares multiple DataSources, check the auto-configuration report or startup logs for your exact version, and verify the actual database and user Liquibase connects with.

**Do not configure multiple mechanisms simultaneously without intent.** Choose one way to supply a dedicated DataSource: either use `spring.liquibase.url` so Boot creates the connection, or provide a `@LiquibaseDataSource` bean when specialized Java/pool configuration is needed.

## 3. Simple Configuration: Sharing the DataSource

Example `application.yml`:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/customer_db
    username: customer_app
    password: ${CUSTOMER_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

In this configuration:

- Liquibase has no separate URL/user/password.
- Spring Boot uses the primary DataSource configured under `spring.datasource` via auto-configuration.
- The `customer_app` account must have privileges to execute all pending changesets and update the history/lock tables.
- JDBC/JPA also uses the application DataSource.

This example fits local or integration test environments. If used in production, carefully evaluate granting DDL privileges to the runtime account. Never grant database admin privileges just to bypass a permission error during migration.

### 3.1. Distinguishing Property Names

| Property | Meaning |
|---|---|
| `spring.datasource.url` | URL of the application DataSource. |
| `spring.datasource.username` / `password` | Credentials of the application DataSource. |
| `spring.liquibase.change-log` | Root Liquibase changelog to load. |
| `spring.liquibase.enabled` | Enables/disables Liquibase auto-configuration. |
| `spring.liquibase.url` | Dedicated connection URL for Liquibase when configured this way. |
| `spring.liquibase.user` / `password` | Dedicated credentials for Liquibase. |

Property names and binding may differ if the project uses a very old Spring Boot version or custom configuration. Consult the configuration reference metadata for the version in use.

## 4. Configuring a Dedicated Migration Connection via Properties

This is the direct approach when you want two sets of credentials without manually declaring DataSource beans.

Example `application.yml`:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: ${MIGRATION_DB_URL}
    user: ${MIGRATION_DB_USERNAME}
    password: ${MIGRATION_DB_PASSWORD}
    driver-class-name: org.postgresql.Driver
~~~

Where:

- `APP_DB_URL` and application credentials are used for JDBC/JPA.
- `MIGRATION_DB_URL` and migration credentials are used by Liquibase to execute changesets.
- Both URLs usually point to the same managed database; if they point to different databases, that must be an explicit architectural decision and thoroughly verified.
- The driver must be on the classpath and compatible with the target database.

Environment variable values must not be hard-coded in the repository. Each environment should retrieve secrets from a secret manager or the deployment platform's secret management system.

### 4.1. Both URLs Must Share the Intended Target

A dangerous mistake is having the application read/write database A while Liquibase runs migrations on database B. The application may start successfully if database A already has an older schema, while changesets get recorded in B's history.

Verify:

- Host, port, database/catalog, and schema of both URLs.
- Whether a proxy, read replica, or read-only endpoint is present in either URL.
- Whether the default schema of each user matches.
- Which schema stores the Liquibase metadata tables.
- Whether environments/profiles override any URL or credentials.

You can log sanitized database and user names at startup (with secrets stripped), or run an internal health/diagnostic check to confirm connection targets. Never log passwords or full JDBC URLs if they contain sensitive information.

## 5. Providing a `@LiquibaseDataSource` Bean for Finer Control

When you need Java-based DataSource configuration, a dedicated pool, custom secret binding, or application-driven datasource selection, you can provide a bean annotated with `@LiquibaseDataSource`.

Example configuration using `DataSourceProperties` and HikariCP:

~~~java
package com.example.config;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.jdbc.DataSourceProperties;
import org.springframework.boot.autoconfigure.liquibase.LiquibaseDataSource;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class LiquibaseDataSourceConfiguration {

    @Bean
    @ConfigurationProperties("app.datasource.liquibase")
    DataSourceProperties liquibaseDataSourceProperties() {
        return new DataSourceProperties();
    }

    @Bean
    @LiquibaseDataSource
    @ConfigurationProperties("app.datasource.liquibase.configuration")
    HikariDataSource liquibaseDataSource(
            @Qualifier("liquibaseDataSourceProperties")
            DataSourceProperties properties) {
        return properties.initializeDataSourceBuilder()
                .type(HikariDataSource.class)
                .build();
    }
}
~~~

Corresponding `application.yml` example:

~~~yaml
app:
  datasource:
    liquibase:
      url: ${MIGRATION_DB_URL}
      username: ${MIGRATION_DB_USERNAME}
      password: ${MIGRATION_DB_PASSWORD}
      driver-class-name: org.postgresql.Driver
      configuration:
        pool-name: liquibase-pool
        maximum-pool-size: 1
        minimum-idle: 0
        connection-timeout: 10000
~~~

`DataSourceProperties` translates the `url` property into the right connection property when initializing Hikari. The `configuration` block binds to HikariCP. If the project uses a different pool, replace the type and properties accordingly.

Notes:

- HikariCP and the appropriate JDBC driver dependencies must be present.
- The `@LiquibaseDataSource` bean must be initialized by Spring before Liquibase auto-configuration consumes it.
- When multiple DataSources exist, the application DataSource usually needs `@Primary` or explicit configuration so JDBC/JPA picks the right one.
- Never annotate the runtime DataSource with `@LiquibaseDataSource` if the goal is privilege separation.
- Avoid simultaneously declaring a custom bean and setting `spring.liquibase.url` in an ambiguous way; pick one configuration source and verify the actual wired bean.

This example applies to Spring Boot versions providing `@LiquibaseDataSource`; imports/packages and auto-configuration conditions must be verified against your project's Spring Boot version.

## 6. Ensuring the Application DataSource Is Selected Properly When Multiple Beans Exist

When manually configuring multiple DataSources, Spring Boot cannot always infer which bean should serve as the default for every integration. JPA, `JdbcTemplate`, repositories, and Liquibase may have distinct qualifier requirements.

A multi-DataSource setup should make roles explicit:

| Bean | Role | Typical Designation |
|---|---|---|
| Application DataSource | Runtime connection for JDBC/JPA. | `@Primary` if it is the main datasource. |
| Liquibase DataSource | Migration connection. | `@LiquibaseDataSource`. |
| Reporting/readonly DataSource | Read or specialized task connection. | Separate `@Qualifier`, not marked primary unless intended. |

Do not give beans generic names and hope auto-configuration guesses right. Bean names, qualifiers, and transaction manager wiring must be verified in the application context.

### 6.1. Do Not Miswire the Transaction Manager

An application may have multiple DataSources and multiple transaction managers. A transaction manager bound to the runtime DataSource does not automatically manage transactions on a separate migration DataSource.

Liquibase manages migration execution and per-changeset/DBMS transactions independently. A service-layer `@Transactional` annotation does not wrap the entire Liquibase startup migration. Likewise, do not assume a business transaction can roll back DDL already committed by Liquibase.

When configuring custom transaction managers, explicitly specify which DataSource each manages. Avoid accidentally wiring `JdbcTemplate`, JPA `EntityManagerFactory`, or a transaction manager to the migration DataSource.

## 7. Permission Separation for the Two Connections

Splitting DataSources only delivers security value if the underlying database roles also have distinct privileges.

| Privilege | Runtime role | Migration role |
|---|---|---|
| `SELECT` application data | Yes, as needed. | Only if a changeset needs to read data. |
| Business `INSERT`/`UPDATE`/`DELETE` | Yes, as needed. | Only if a migration needs backfill or seeding. |
| `CREATE`/`ALTER`/`DROP` objects | Should not be granted by default. | Yes, within the managed schema scope. |
| Read/write `DATABASECHANGELOG` | Typically not needed. | Required. |
| Read/write `DATABASECHANGELOGLOCK` | Typically not needed. | Required by Liquibase locking. |
| Create roles/users or server admin | No. | Should not be granted unless migrations require it. |

Example privilege design:

~~~text
customer_runtime
  - SELECT / INSERT / UPDATE / DELETE on required business objects
  - No ALTER/DROP schema privileges

customer_migrator
  - DDL privileges within the customer schema
  - Read/write access on Liquibase history and lock tables
  - No server-wide administration privileges unless required
~~~

Exact role names and privileges depend on the DBMS. PostgreSQL, MySQL, Oracle, and SQL Server have different schema, ownership, and grant models. The migration account needs privileges for **every actual change** as well as Liquibase metadata; granting only `CREATE TABLE` may be insufficient if changelogs create sequences, indexes, triggers, functions, or constraints.

### 7.1. Never Default to a Superuser Account

If a migration fails due to missing permissions, identify the exact object and missing privilege. Granting superuser or full DBA privileges to an application just to quickly get past an error widens the blast radius if credentials leak or the application is compromised.

## 8. Business Object Schema vs. Liquibase Metadata Schema

When using a dedicated connection, distinguish:

- **Default schema:** the default schema for objects created by changesets when no explicit schema is specified.
- **Liquibase schema:** the schema holding management tables such as `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`, if configured separately.

Spring Boot provides related properties such as `spring.liquibase.default-schema` and `spring.liquibase.liquibase-schema` in supported versions. Verify the exact properties and behavior for your version.

Illustrative example:

~~~yaml
spring:
  liquibase:
    default-schema: customer
    liquibase-schema: database_admin
~~~

In this setup, changesets may create default objects in the `customer` schema while Liquibase metadata lives in `database_admin`, depending on the DBMS and version. The migration role must hold corresponding privileges in both schemas. Never point `liquibase-schema` to a schema where the migration user cannot create/read/write history.

If both DataSources point to the same database but have different default schemas, SQL statements that omit schema names may hit the wrong objects. Prefer specifying `schemaName`/catalog explicitly in changesets where needed and inspect SQL previews on the actual target connection.

## 9. Spring Boot Startup Lifecycle

When Liquibase auto-configuration is enabled, Spring Boot creates and runs Liquibase during application startup. Migrations typically complete before schema-dependent beans are initialized or the application becomes ready for traffic; exact ordering depends on auto-configuration and bean dependencies.

~~~mermaid
flowchart TD
    A[Spring Boot starts up] --> B[Create application DataSource]
    B --> C{Dedicated Liquibase DataSource?}
    C -->|Yes| D[Create/select migration DataSource]
    C -->|No| E[Use primary application DataSource]
    D --> F[Liquibase reads changelog and history]
    E --> F
    F --> G[Check lock, filters, and changesets]
    G --> H[Execute required migrations]
    H --> I[Complete Liquibase initialization]
    I --> J[Initialize schema-dependent application beans]
    J --> K[Application ready]
~~~

If a migration fails, startup normally fails by default because the schema is not guaranteed to be in the expected state. Do not disable Liquibase just to force the application past an error without a separate schema verification and deployment plan.

### 9.1. Migrations When Multiple Instances Start Simultaneously

If multiple Spring Boot instances start at the same time, each instance may initialize Liquibase. The `DATABASECHANGELOGLOCK` table coordinates changelog updates on the same database. However:

- The lock does not replace release planning or inter-service dependency management.
- The lock does not block business write queries.
- Waiting instances may time out if another migration holds the lock for a long time.
- If a migration fails after auto-committed DDL, subsequent retries may encounter existing objects without recorded history.

For production, many teams run migrations in a separate pipeline step and start application instances only after the schema reaches the required state. If keeping Liquibase enabled at startup, understand and test lock/contention behavior for your exact version.

## 10. Choosing Startup Liquibase vs. Pipeline Execution

Separating the DataSource does not by itself dictate migration timing. You can use a dedicated connection while still running Liquibase at Spring Boot startup, or run it via CLI/pipeline with migration credentials.

| Model | Advantages | What Must Be Managed |
|---|---|---|
| Startup with shared DataSource | Simple, minimal configuration. | Runtime credentials need DDL; multiple instances may initialize Liquibase concurrently. |
| Startup with dedicated DataSource | Separates runtime/migration privileges while keeping migrations tied to app startup. | Migration secrets must be present at app startup; manage pool/locks and startup failures. |
| Pipeline/CLI before app startup | Cleanly separates schema deployment from binary deployment; easy SQL approval. | Must lock version/artifact, URL, filters, and ordering between migration and app. |

A production workflow might look like:

1. Build immutable application and changelog artifacts.
2. Migration pipeline uses dedicated credentials to run `validate`, `status`, SQL preview, and `update`.
3. Verify history/schema after update.
4. Deploy the application with non-DDL runtime credentials.
5. Run smoke tests and monitor.

If the pipeline already executes migrations, you can set `spring.liquibase.enabled=false` for the application runtime **only when** the deployment process guarantees migrations completed beforehand and includes status verification. Do not disable it indiscriminately across all profiles, as fresh databases or test environments may rely on Liquibase startup to build the schema.

## 11. Profile Configuration and Secret Management

Local environments can share a DataSource for simplicity; production should use separated roles. You can place base settings in `application.yml` and override connections via profiles or environment variables.

General configuration example:

~~~yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}

  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    url: ${MIGRATION_DB_URL:${APP_DB_URL}}
    user: ${MIGRATION_DB_USERNAME:${APP_DB_USERNAME}}
    password: ${MIGRATION_DB_PASSWORD:${APP_DB_PASSWORD}}
~~~

This example allows local fallback to application credentials if migration variables are unset; production should **enforce** dedicated migration variables via secret policy or explicit profile configuration to prevent accidentally falling back to an insufficiently privileged runtime account or vice versa.

Never commit `.env` files containing real passwords. Never print resolved configurations in logs. Maintain secret rotation processes and revoke migration credentials when no longer needed.

### 11.1. Avoiding Misconfigurations Across Profiles

Common pitfalls:

- `application-prod.yml` overrides `spring.datasource.url` but forgets to override `spring.liquibase.url`.
- Liquibase uses staging secrets while the application targets the production database.
- The migration user has privileges on schema A while `default-schema` is set to B.
- The test profile disables Liquibase without another schema creation step.
- Production sets `spring.liquibase.enabled=false` when the migration pipeline has not run.

Verify resolved configurations by logging **only non-sensitive details** such as sanitized environment, database name, schema, and username; never log passwords or tokens.

## 12. Testing Dual DataSources in Spring Boot

An integration test has two independent objectives:

1. Verify Liquibase actually uses the migration DataSource.
2. Verify the runtime application still uses the application DataSource with restricted privileges.

### 12.1. Testing DataSource Selection

In the test context:

- Provide two distinct databases/users or two identifiable datasources.
- Ensure the application DataSource is injected into `JdbcTemplate`/JPA.
- Ensure Liquibase receives the `@LiquibaseDataSource` bean or the right `spring.liquibase.url` configuration.
- Verify `DATABASECHANGELOG` is created/written in the expected target database.
- Verify an application query executes through the runtime datasource.

Do not merely assert that the application context starts up. If both URLs accidentally point to the same database with the same user, the test will fail to catch a miswired bean.

### 12.2. Testing Privileges

You can use two test roles:

- The runtime role reads/writes business tables, while an attempted `CREATE TABLE` must be rejected.
- The migration role has permission to run a test changeset and update history.

Verify actual privileges on the DBMS rather than relying solely on role names or Spring config. Some privileges are inherited via role groups or default grants.

### 12.3. Testing with Real Databases via Testcontainers

Testcontainers can launch PostgreSQL/MySQL/the target DBMS to verify SQL and permissions realistically. When using containers:

- Create corresponding test databases and roles.
- Run Liquibase on the migration DataSource.
- Initialize the application DataSource with the runtime role.
- Verify schema/history, then execute CRUD operations through the application.
- Add a failing-migration test to verify the application does not treat an incomplete schema as ready.

H2 or mock databases can be useful for simple logic, but they do not replace testing on the production DBMS—especially for native DDL, locks, sequences, triggers, and transactions.

## 13. Common Errors When Using a Dedicated DataSource

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Liquibase reports missing CREATE/ALTER privileges | Migration URL is using runtime credentials or role lacks grants. | Check the actual user and grant permissions on the right schema/objects. |
| App runs queries but migration says table not found | Liquibase and the app point to different databases/schemas. | Compare URLs, catalogs, default schemas, and profiles. |
| `DATABASECHANGELOG` appears in an unexpected schema | Incorrect `liquibase-schema` or default schema. | Check properties and grants for the migration role. |
| Two DataSources exist and JPA picks the wrong one | Missing `@Primary`, `@Qualifier`, or EntityManagerFactory config. | Wire beans and transaction managers explicitly. |
| Liquibase ignores custom bean | Bean missing `@LiquibaseDataSource`, wrong package/import, or another auto-config. | Check bean context and auto-configuration report. |
| Startup waits long or times out on lock | Another instance holds `DATABASECHANGELOGLOCK`, or slow migration. | Inspect processes, lock state, and timeouts; never force-release without investigating. |
| Migration runs against wrong DB | `spring.liquibase.url` overridden by wrong profile. | Check resolved config and database identity. |
| Migration succeeds but runtime cannot read table | Runtime role lacks `USAGE`/`SELECT` or default privileges for new objects. | Grant runtime/default privileges per policy. |
| Runtime can `ALTER TABLE` despite separation | Both DataSources share a user or runtime inherits DDL privileges. | Audit grants and actual credentials. |
| Tests pass but production fails | H2/DBMS differences, overly broad test grants, or profile mismatch. | Test on matching DBMS with production-like role privileges. |

## 14. Verified Hands-On Exercise

**Context:** A Spring Boot application using PostgreSQL. Runtime may only read/write customer data; Liquibase must create tables and indexes.

### Phase A — Sharing the DataSource

1. Configure `spring.datasource` with a test user holding both DML and DDL privileges in a test schema.
2. Enable `spring.liquibase.enabled` and specify the changelog.
3. Start the application and verify business tables and `DATABASECHANGELOG` are created.
4. Execute a CRUD query via JDBC/JPA.
5. Note the privileges of the single user performing both operations.

### Phase B — Separating the Migration Connection

1. Create a runtime role with only required DML privileges.
2. Create a migration role with DDL privileges in the schema and history/lock table privileges.
3. Configure `spring.datasource` with runtime credentials.
4. Configure `spring.liquibase.url`, `user`, `password` with migration credentials.
5. Start the application and verify changesets are recorded in the target database.
6. Attempt to create a table using the runtime role; the DDL operation must be denied.
7. Test CRUD through the application; runtime continues working within its granted permissions.

### Phase C — Testing Misconfigurations

On a test database:

1. Intentionally point `spring.liquibase.url` to a different database and observe where history is recorded.
2. Set an inappropriate default schema and inspect created objects/history.
3. Revoke a required DDL privilege from the migration role and observe the startup error.
4. Restore the right configuration and re-run against a database whose state has been inspected.

Never perform wrong-URL or privilege-revocation tests in production.

### Phase D — Decoupling Migrations from Startup

1. Run Liquibase CLI in a test pipeline step using migration credentials.
2. Inspect `validate`, `status --verbose`, SQL preview, and `update`.
3. Verify `DATABASECHANGELOG` and schema.
4. Start the application with runtime credentials and `spring.liquibase.enabled=false` only in the profile for this workflow.
5. Run smoke tests to confirm the application uses the updated schema.

**Pass criteria:** Able to explain which DataSource Liquibase selects; configure two separate sets of credentials; ensure runtime lacks DDL privileges; ensure migration role has sufficient yet scoped privileges; verify target database/schema; and test both startup migrations and pipeline migrations.

## 15. Design Checklist for Liquibase Connections in Spring Boot

- [ ] Decided between sharing a DataSource or using a dedicated migration DataSource.
- [ ] If dedicated, explicitly chose `spring.liquibase.url` or a `@LiquibaseDataSource` bean.
- [ ] Application DataSource is properly wired for JDBC/JPA; `@Primary` added when needed.
- [ ] Both connections point to the intended database/catalog/schema.
- [ ] Migration role holds required DDL and history/lock privileges.
- [ ] Runtime role does not hold broad DDL privileges unnecessarily.
- [ ] Default schema and Liquibase metadata schema are configured accurately.
- [ ] Credentials come from a secret manager/environment variables, never committed.
- [ ] Migration DataSource pool, timeout, and lifecycle settings are appropriate.
- [ ] Decided whether migrations run at startup or via pipeline.
- [ ] If multiple instances start up, lock and timeout behaviors are understood.
- [ ] Tests use representative DBMS and roles, not H2 alone.
- [ ] Tested wrong URL, wrong schema, missing privileges, and migration failure scenarios.
- [ ] Verified history, schema, and CRUD operations with the runtime role post-migration.

## 16. Self-Check Questions

1. When no dedicated Liquibase DataSource is declared, which DataSource does Spring Boot typically use?
2. What role does `@LiquibaseDataSource` designate?
3. How do `spring.datasource.url` and `spring.liquibase.url` differ?
4. Why does separating migration credentials from runtime help enforce least privilege?
5. What risks arise if two DataSources point to different databases?
6. When multiple DataSources exist, why does the application DataSource usually require `@Primary`?
7. Does the Liquibase DataSource share transactions with a service's `@Transactional`?
8. What privileges does the migration role need besides creating tables?
9. How do `default-schema` and `liquibase-schema` differ?
10. Why does `DATABASECHANGELOGLOCK` not replace a release coordination plan?
11. When should migrations run in a pipeline instead of on each instance's startup?
12. How do you test that JDBC/JPA uses the runtime DataSource while Liquibase uses the migration DataSource?
13. Why might H2 tests miss DDL or permission issues on a production DBMS?
14. When a migration fails due to missing permissions, why shouldn't you grant superuser to the application as a quick fix?

## Conclusion

Spring Boot allows Liquibase to use either **the application's primary DataSource** or **a dedicated migration connection**. Sharing is simple but often forces the runtime role to hold DDL privileges; separating keeps privilege boundaries, auditing, and credential governance clearer at the cost of managing two connections and verifying they point to the same intended target. Choose `spring.liquibase.url` or a `@LiquibaseDataSource` bean based on your needs, explicitly configure `@Primary`/qualifiers when multiple DataSources exist, and test actual permissions on the target DBMS. When connections, metadata schemas, migration timing, and runtime privileges are well defined, `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` operates safely alongside Spring Boot and CI/CD.
