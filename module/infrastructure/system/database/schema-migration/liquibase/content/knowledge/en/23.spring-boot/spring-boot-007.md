# Managing Migrations When an Application Has Multiple DataSources

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When an application has multiple **DataSources**, you must explicitly define which database Liquibase connects to, which root changelog it uses, where history is stored, and in what order migrations execute.

An application may access multiple databases or data domains: orders, billing, reporting, tenants, historical data, or an external system. Declaring multiple `DataSource` beans only resolves the application's connections. It **does not automatically guarantee Liquibase will update all databases accurately**. If Liquibase picks the wrong DataSource, unintentionally shares metadata tables, or runs only one root changelog, one database may get updated while another stays on an old schema.

This lesson focuses on organizing migrations per data target, selecting DataSources for Liquibase, explicitly configuring `SpringLiquibase` when multiple targets exist, separating deployment history, coordinating startup order, and verifying via Spring Boot/CI/CD.

## 1. DataSource and Liquibase Serve Two Different Roles

In Spring Boot, a **DataSource** provides JDBC connections. Repositories, JDBC templates, JPA/Hibernate, or services can use a DataSource to read/write application data.

Liquibase needs a DataSource to:

- Connect to the target database.
- Read history state from `DATABASECHANGELOG`.
- Acquire a lock via `DATABASECHANGELOGLOCK`.
- Determine which changesets have run or remain pending.
- Execute DDL/DML from the changelog.
- Record results and changeset checksums.

If an application has `ordersDataSource` and `billingDataSource`, Liquibase does not automatically infer that it should run the orders changelog on the first DataSource and the billing changelog on the second. That relationship must be configured explicitly.

### 1.1. Concepts to Distinguish

| Concept | Meaning |
|---|---|
| DataSource | Configuration of a JDBC connection source or connection pool to a database |
| Runtime DataSource | The DataSource the application uses to serve requests and business tasks |
| Migration DataSource | The DataSource Liquibase uses to modify schemas and data |
| `SpringLiquibase` | Bean integrating Liquibase with Spring; during initialization, it executes migrations if enabled |
| Root changelog | The top-level changelog file loading changesets and child files for one migration scope |
| `DATABASECHANGELOG` | Table recording history of changesets processed by Liquibase |
| `DATABASECHANGELOGLOCK` | Table coordinating locks for updates sharing the same metadata set |
| Migration target | A database/schema or scope managed by a specific Liquibase process |

A migration DataSource may be the same as the runtime DataSource, or a separate DataSource with higher DDL privileges. Separating the two connections is especially useful when the runtime application only needs `SELECT`/`INSERT`/`UPDATE`/`DELETE` while migrations need to create tables, indexes, constraints, or alter structures.

### 1.2. Example Two-Database Architecture

~~~text
Spring Boot application
    |
    +-- ordersDataSource
    |       |
    |       +-- Orders repositories / JPA
    |       |
    |       +-- ordersLiquibase
    |               |
    |               +-- db/changelog/orders/master.yaml
    |               +-- Orders DATABASECHANGELOG / LOCK
    |
    +-- billingDataSource
            |
            +-- Billing repositories / JDBC
            |
            +-- billingLiquibase
                    |
                    +-- db/changelog/billing/master.yaml
                    +-- Billing DATABASECHANGELOG / LOCK
~~~

Each target has its own root changelog, DataSource, and history. If two DataSources point to two separate physical databases, Liquibase's default metadata naturally lives separately in each database. If they point to the same physical database, design schemas or metadata table names so the two processes do not accidentally share history/locks.

## 2. Choosing a Migration Model Based on Number of Targets

Not every application with multiple DataSources needs multiple Liquibase beans. First determine **how many databases/schemas truly need independent management**.

| Architecture | Typically Appropriate Liquibase Organization |
|---|---|
| One database, many repositories | One DataSource and one Liquibase root changelog |
| One database, many schemas, one shared history | One Liquibase bean if the schemas share a single migration lifecycle |
| One database, many schemas released independently | Multiple `SpringLiquibase` beans with separate metadata |
| Multiple physical databases | One Liquibase bean/runner per database requiring migration |
| One primary database and one external read-only database | Manage migrations only for owned databases; never run DDL on external sources |
| Many tenant databases | Orchestrate migrations across the tenant/database list with concurrency limits and per-target tracking |

### 2.1. One Liquibase Bean per Migration Lifecycle

If `orders` and `billing` are merely two schemas in the same database, deployed together with shared dependencies, you can organize a single root changelog with changesets creating objects in each schema. In that case, one history table and one lock may be appropriate.

Conversely, if two schemas are released independently, have different owners, or follow different deployment schedules, separate their migration lifecycles so each scope has its own history and lock.

Do not create multiple Liquibase beans just because there are multiple repositories. Bean count should reflect the number of **independent migration targets**, not package count or team count.

### 2.2. One DataSource Does Not Mean One Schema

A single JDBC connection can access multiple schemas if the account has permissions. Liquibase can create objects in a specific schema via `schemaName`, or use `defaultSchemaName` when change types do not specify one.

Distinguish:

- The database/catalog the connection is attached to.
- The session's default schema.
- The schema containing business objects.
- The schema containing `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.

Do not use schema names to obscure the fact that two physical databases differ. A DataSource still connects to a specific JDBC target.

## 3. Which DataSource Does Spring Boot Pick for Liquibase Automatically?

With default auto-configuration, Spring Boot can configure Liquibase using the application's DataSource. If there is a single primary DataSource bean, Liquibase typically uses the matching bean per auto-configuration rules.

Spring Boot supports a dedicated DataSource for Liquibase via the **@LiquibaseDataSource** qualifier. Alternatively, Liquibase configuration can receive dedicated connection details via `spring.liquibase.*` properties supported by your Spring Boot version.

This fits when an application has multiple DataSources but only **one auto-configured migration target**.

### 3.1. Using @LiquibaseDataSource for a Single Migration Target

Example:

~~~java
@Configuration
public class DataSourceConfiguration {

    @Bean
    @Primary
    @ConfigurationProperties("app.datasource.orders")
    public DataSourceProperties ordersDataSourceProperties() {
        return new DataSourceProperties();
    }

    @Bean
    @ConfigurationProperties("app.datasource.orders-migration")
    public DataSourceProperties ordersMigrationDataSourceProperties() {
        return new DataSourceProperties();
    }

    @Bean
    @Primary
    @ConfigurationProperties("app.datasource.orders.configuration")
    public HikariDataSource ordersDataSource(
            @Qualifier("ordersDataSourceProperties")
            DataSourceProperties properties) {
        return properties.initializeDataSourceBuilder()
                .type(HikariDataSource.class)
                .build();
    }

    @Bean
    @LiquibaseDataSource
    @ConfigurationProperties("app.datasource.orders-migration.configuration")
    public HikariDataSource ordersMigrationDataSource(
            @Qualifier("ordersMigrationDataSourceProperties")
            DataSourceProperties properties) {
        return properties.initializeDataSourceBuilder()
                .type(HikariDataSource.class)
                .build();
    }
}
~~~

This example illustrates bean declarations; in real deployments, configure URL, username, password, and pool settings for the migration DataSource from appropriate sources. Never copy runtime configuration verbatim and accidentally share credentials when the goal is privilege separation.

When `@LiquibaseDataSource` is present, auto-configuration can select that bean for Liquibase instead of the primary DataSource. `@Primary` still matters when Spring needs a default DataSource for unqualified injections.

### 3.2. Using Dedicated Liquibase Connection Properties

When there is only one Liquibase target, dedicated URL and authentication settings can be configured via `spring.liquibase.url`, `spring.liquibase.user`, and related properties supported by your Spring Boot version. This lets migrations run with a different account than runtime.

Never put real passwords in a committed `application.yml`. Use environment variables/secret managers or protected external configuration.

### 3.3. Limits of Auto-Configuration with Multiple Targets

The `spring.liquibase.*` properties describe **one auto-configured Liquibase setup**. They do not automatically create independent root changelogs per DataSource based on bean names.

If the application must run two root changelogs against two different databases, single auto-configuration is insufficient to represent both processes. In that case, the clean approach is declaring separate `SpringLiquibase` beans, each receiving its corresponding DataSource and root changelog.

## 4. Declaring Multiple SpringLiquibase Beans Explicitly

Suppose the application manages two databases:

- Orders DB: stores customers and orders.
- Billing DB: stores invoices and payments.

Java configuration can declare two beans:

~~~java
@Configuration
public class LiquibaseConfiguration {

    @Bean
    public SpringLiquibase ordersLiquibase(
            @Qualifier("ordersMigrationDataSource") DataSource dataSource) {

        SpringLiquibase liquibase = new SpringLiquibase();
        liquibase.setDataSource(dataSource);
        liquibase.setChangeLog(
                "classpath:db/changelog/orders/db.changelog-master.yaml");
        liquibase.setDefaultSchema("orders");
        liquibase.setLiquibaseSchema("orders_meta");
        liquibase.setContexts("prod");
        return liquibase;
    }

    @Bean
    public SpringLiquibase billingLiquibase(
            @Qualifier("billingMigrationDataSource") DataSource dataSource) {

        SpringLiquibase liquibase = new SpringLiquibase();
        liquibase.setDataSource(dataSource);
        liquibase.setChangeLog(
                "classpath:db/changelog/billing/db.changelog-master.yaml");
        liquibase.setDefaultSchema("billing");
        liquibase.setLiquibaseSchema("billing_meta");
        liquibase.setContexts("prod");
        return liquibase;
    }
}
~~~

This snippet shows how to map each bean to a DataSource and root changelog. The `orders_meta` and `billing_meta` schemas must be pre-provisioned or created with authorized privileges; do not assume Liquibase can create metadata schemas if they do not exist and the account lacks privileges.

Setter names and configuration capabilities may vary across `SpringLiquibase`/Liquibase versions used in the project. Check the API of your pinned version. With multi-target configurations, run startup tests to confirm both beans actually run properly.

### 4.1. Why Use @Qualifier?

When multiple DataSources exist, injecting purely by `DataSource` type becomes ambiguous. `@Qualifier("ordersMigrationDataSource")` explicitly states which bean is used for `ordersLiquibase`.

Never rely on bean declaration order or Java variable names for Spring to guess the right database. Give beans stable names and use qualifiers wherever a specific target must be selected.

### 4.2. Understand Auto-Configuration When Declaring SpringLiquibase Manually

Spring Boot auto-configuration generally creates a Liquibase bean only when no matching user-declared bean exists. When declaring multiple `SpringLiquibase` beans manually, check auto-configuration settings to avoid an unintended default bean or Liquibase running a second time.

Do not arbitrarily combine `@LiquibaseDataSource`, an auto-configured root, and two manually declared beans without checking which beans actually exist in the `ApplicationContext`.

## 5. Separating Root Changelogs for Each Database

A resource layout can be organized as:

~~~text
src/main/resources/
  db/changelog/
    orders/
      db.changelog-master.yaml
      schema/
        001-create-customers.yaml
        002-create-orders.yaml
      data/
        010-seed-order-status.yaml
    billing/
      db.changelog-master.yaml
      schema/
        001-create-invoices.yaml
        002-create-payments.yaml
      data/
        010-seed-payment-methods.yaml
~~~

Orders root:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/orders/schema/001-create-customers.yaml
  - include:
      file: db/changelog/orders/schema/002-create-orders.yaml
  - include:
      file: db/changelog/orders/data/010-seed-order-status.yaml
~~~

Billing root:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/billing/schema/001-create-invoices.yaml
  - include:
      file: db/changelog/billing/schema/002-create-payments.yaml
  - include:
      file: db/changelog/billing/data/010-seed-payment-methods.yaml
~~~

These files illustrate resource organization. Ensure include paths resolve properly given the root/resource accessor and actual JAR structure. Child files can include further files; the entire dependency tree must be packaged.

### 5.1. Do Not Swap Root Changelogs

If `ordersLiquibase` points to the billing root, Liquibase may create billing tables in the orders database or fail due to mismatched schemas/permissions. Configuring the right DataSource type is not enough; the root changelog must also match the target scope.

Give beans and root paths clearly recognizable names:

| Bean | DataSource | Root changelog | Default schema |
|---|---|---|---|
| `ordersLiquibase` | `ordersMigrationDataSource` | `db/changelog/orders/db.changelog-master.yaml` | `orders` |
| `billingLiquibase` | `billingMigrationDataSource` | `db/changelog/billing/db.changelog-master.yaml` | `billing` |

Review this mapping in pull requests and verify it in Spring configuration tests.

### 5.2. Avoid Arbitrary Cross-Includes

Shared changelogs can be reused across databases if change types and SQL are compatible, but the `orders` root must never accidentally include a file meant only for `billing`. If using a shared changelog library, clearly distinguish shared parts, DBMS-specific parts, and per-target dependencies.

When two databases have independent lifecycles, each root should explicitly represent the changeset set owned by that database.

## 6. Separating DATABASECHANGELOG and DATABASECHANGELOGLOCK

Each Liquibase execution must read/write history and locks within the right scope. If multiple migration targets point to the same physical database and share one set of metadata tables, they can unintentionally share history and locks.

### 6.1. Case of Two Different Physical Databases

If `ordersDataSource` and `billingDataSource` connect to two separate databases, each database has its own metadata tables. Identical `DATABASECHANGELOG` table names do not conflict because they reside in separate databases.

You must still ensure each root changelog only runs against the database it owns.

### 6.2. Case of Two Schemas in the Same Database

If two DataSources connect to the same database/catalog yet manage two independent schemas, decide how to isolate metadata. You can place metadata in separate schemas:

- `ordersLiquibase` stores its history table in `orders_meta`.
- `billingLiquibase` stores its history table in `billing_meta`.

Or use distinct metadata table names within the same metadata schema if supported by the DBMS and configuration. Also separate the corresponding lock tables so both processes have independent lifecycles.

Never let two independent roots share `DATABASECHANGELOG` simply because default table names match. When shared, changeset identities and deployment ordering can get mixed; one root might see changesets from the other if identifiers collide or metadata scoping is poorly designed.

### 6.3. When Might Sharing Metadata Make Sense?

If a single root changelog manages multiple schemas in the same database, a single shared `DATABASECHANGELOG`/`LOCK` pair is typically the natural choice. Changesets then belong to one history and one coordinated deployment process.

The rule is **one metadata set per defined migration lifecycle**, not one metadata set per repository or one shared metadata table across all databases regardless of ownership.

### 6.4. Permissions on the Metadata Schema

The migration account needs:

- Read/write privileges on `DATABASECHANGELOG`.
- Read/write privileges on `DATABASECHANGELOGLOCK`.
- Privilege to create metadata tables initially if they do not exist.
- Access privileges on the corresponding business schema.
- Privileges to execute DDL/DML per changesets.

If metadata schemas are provisioned by a DBA, document the owner and grants explicitly. Never grant global DBA privileges just to sidestep missing-permission errors.

## 7. Separating the Migration DataSource and Runtime DataSource

Separating the migration connection from the application connection helps limit permissions and control when schema changes occur.

| Attribute | Migration DataSource | Runtime DataSource |
|---|---|---|
| Purpose | DDL/DML migrations and Liquibase metadata | Serving business operations |
| Privileges | Scoped schema modification privileges | Least privilege for application operations |
| Timing | Startup or migration job | Entire application lifecycle |
| Connections | Usually few, serving migration tasks | Pooled according to application load |
| Credentials | Dedicated secret | Dedicated runtime secret |
| Monitoring | Migration logs, locks, DDL duration | Pool usage, query latency, error rate |

### 7.1. A Dedicated Migration Connection per Target

If `orders` and `billing` are two databases, you might have:

- `ordersMigrationDataSource` → orders DB with user `orders_migrator`.
- `billingMigrationDataSource` → billing DB with user `billing_migrator`.
- `ordersDataSource` → orders DB with user `orders_runtime`.
- `billingDataSource` → billing DB with user `billing_runtime`.

Each `SpringLiquibase` bean receives its matching migration DataSource. Repositories inject only runtime DataSources.

### 7.2. Do Not Let JPA/Hibernate Alter Schemas in Parallel

If Liquibase is the source of schema management, Hibernate should be configured in an appropriate verification mode (typically `validate` or disabled schema changes per project policy), rather than executing DDL alongside Liquibase via `update`/`create`.

Two tools modifying the schema simultaneously can cause races, untracked differences missing from changelogs, and poor traceability. Each persistence unit must bind to the right DataSource and schema; Hibernate `validate` on the `orders` database does not prove the `billing` database was migrated.

## 8. Configuring Multiple DataSources in Spring Boot

Example properties configuration for two targets:

~~~yaml
app:
  datasource:
    orders:
      url: jdbc:postgresql://orders-db:5432/orders
      username: orders_runtime
      password: <ORDERS_DB_PASSWORD>
      configuration:
        maximum-pool-size: 12
    orders-migration:
      url: jdbc:postgresql://orders-db:5432/orders
      username: orders_migrator
      password: <ORDERS_MIGRATION_PASSWORD>
      configuration:
        maximum-pool-size: 2
    billing:
      url: jdbc:postgresql://billing-db:5432/billing
      username: billing_runtime
      password: <BILLING_DB_PASSWORD>
      configuration:
        maximum-pool-size: 8
    billing-migration:
      url: jdbc:postgresql://billing-db:5432/billing
      username: billing_migrator
      password: <BILLING_MIGRATION_PASSWORD>
      configuration:
        maximum-pool-size: 2
~~~

This is an illustrative configuration. In real environments, URLs and secrets come from environment config/secret managers; never commit passwords.

You can create two `DataSourceProperties` and two `DataSource` beans with distinct prefixes. One DataSource can be marked `@Primary` as the default for unqualified injections, while Liquibase beans and repositories must explicitly specify their respective qualifiers.

### 8.1. Each Persistence Unit Needs the Right DataSource

If using JPA for both `orders` and `billing`, you may need two `EntityManagerFactory` beans and two `PlatformTransactionManager` beans, each bound to its corresponding entity/repository packages and DataSource.

This belongs to application persistence configuration. Liquibase does not automatically configure repositories, entity managers, or transaction managers. Ensure:

- Orders repositories use `ordersDataSource`/`EntityManagerFactory`.
- Billing repositories use `billingDataSource`/`EntityManagerFactory`.
- Orders Liquibase uses the `orders` migration target.
- Billing Liquibase uses the `billing` migration target.
- Service transactions use the transaction manager matching the database they operate on.

A standard JDBC/JPA transaction manager does not create distributed transactions across two databases. If business logic writes to both `orders` and `billing`, design dedicated consistency mechanisms (outbox/saga/transaction coordinator) rather than expecting two Liquibase beans or two DataSources to make data operations atomic.

## 9. Startup Ordering: Migrations Must Complete Before Consumers

An application can define Liquibase beans yet have services or JPA initialize before the corresponding schemas are ready if initialization dependencies are not explicitly designed.

With `SpringLiquibase`, migrations normally execute during bean initialization. However, when declaring multiple beans manually, verify ordering among:

- The `SpringLiquibase` bean for `orders`.
- The `SpringLiquibase` bean for `billing`.
- The `EntityManagerFactory` or JDBC client for each database.
- Repositories/services running queries during initialization.
- Schedulers, listeners, message consumers, or background jobs.

### 9.1. Declaring Initialization Dependencies

If a bean requires the `orders` schema immediately at initialization, declare the dependency explicitly:

~~~java
@Bean
@DependsOn("ordersLiquibase")
public OrdersStartupVerifier ordersStartupVerifier(
        @Qualifier("ordersDataSource") DataSource dataSource) {
    return new OrdersStartupVerifier(dataSource);
}
~~~

For JPA beans or database initializers, dependency integration may vary by Spring Boot version and how `EntityManagerFactory` is declared. Use Spring Boot's supported database initialization dependency mechanism or `@DependsOn` on appropriate beans. Never assume that merely declaring Liquibase beans in the same configuration class guarantees desired consumer ordering.

### 9.2. Do Not Start Consumers When a Required Migration Fails

If the `orders` migration fails, the application must not continue accepting requests relying on the `orders` schema as if everything were normal. If `billing` succeeds while `orders` fails, the application is in an inconsistent deployment state; halt startup/rollout or apply a well-designed, monitored degraded-mode policy.

Never swallow exceptions from a `SpringLiquibase` bean just to let the application start. If a database is optional under a specific profile, configure `shouldRun`/bean conditions intentionally by profile and verify that target is excluded from the release scope.

## 10. Multiple Physical Databases: Handling Partial Success

When `orders` and `billing` are two independent databases, two Liquibase beans execute two independent migrations. If `orders` succeeds while `billing` fails, no standard JDBC transaction automatically rolls back both databases as one unit.

Example:

~~~text
Release 2.4.0
   |
   +--> Orders migration: SUCCESS
   |
   +--> Billing migration: FAILED
             |
             v
       Release in inconsistent state
~~~

Handling steps:

1. Halt rollout of applications that simultaneously depend on new schemas in both databases.
2. Verify `orders` changesets and schema have been applied.
3. Investigate the `billing` migration; determine whether any DDL/DML partially committed.
4. Decide how to remediate `billing` via controlled retry, forward-fix, or rollback.
5. Check application compatibility with the current state.
6. Record each database's status in the deployment manifest.
7. Continue rollout only once all required targets reach compatible states.

Do not treat two beans in the same `ApplicationContext` as a distributed transaction. `SpringLiquibase` does not coordinate rollbacks across multiple databases.

### 10.1. Track Status per Target

| Target | Liquibase Bean | Release | Result | Next Action |
|---|---|---|---|---|
| Orders DB | `ordersLiquibase` | 2.4.0 | SUCCESS | Post-check and keep schema compatible |
| Billing DB | `billingLiquibase` | 2.4.0 | FAILED | Investigate partial state, remediate |
| Reporting DB | `reportingLiquibase` | 2.4.0 | NOT STARTED | Wait for required targets to be ready |

Do not record only a single generic `migration=success` status at the application level when multiple targets exist.

## 11. Ordering Across Multiple Migration Targets

If databases are completely independent, migrations can run in parallel to reduce deployment time. Only do this when:

- No cross-database data/schema dependencies exist.
- Neither target needs to finish before the other.
- Infrastructure has sufficient connections and resources.
- The pipeline can track results independently.
- A handling plan exists for partial success.

If a release requires ordering, orchestrate it explicitly:

~~~text
1. Orders schema expand
        |
        v
2. Billing schema expand
        |
        v
3. Backfill / reconciliation
        |
        v
4. Deploy compatible application
        |
        v
5. Contract / cleanup in a later release
~~~

This is only an example. Actual ordering must derive from the business contract between services/databases. If no dependency exists, avoid creating artificial ordering.

### 11.1. Do Not Use One Liquibase Lock to Synchronize Multiple Databases

`DATABASECHANGELOGLOCK` only coordinates runners sharing the same metadata set of one database/target. It does not lock `orders` and `billing` as a joint transaction, nor does it guarantee both migrations run under the same release.

Multi-target orchestration belongs to CI/CD, an orchestrator, or a higher-level migration workflow.

## 12. Contexts, Labels, dbms, and Properties per DataSource

Each target can have distinct settings:

| Target | Example Context | DBMS | Root |
|---|---|---|---|
| Orders | `prod` | PostgreSQL | `orders/master.yaml` |
| Billing | `prod` | PostgreSQL | `billing/master.yaml` |
| Reporting | `reporting` | PostgreSQL | `reporting/master.yaml` |
| Legacy Oracle | `legacy` | Oracle | `legacy/master.yaml` |

Filter settings must be attached to the right `SpringLiquibase` bean. Do not pass `billing` contexts to `orders` simply because both initialize under the same profile.

### 12.1. Contexts Are Not Security Boundaries

Contexts/labels control which changesets are selected; they do not replace database URLs, credentials, permissions, and network boundaries. A misconfigured root changelog can still execute SQL on the wrong database if the user has permissions.

For test fixtures or demo data, isolate root changelogs and databases; do not rely solely on contexts to protect production.

### 12.2. Verify Property Substitution per Target

If `orders` and `billing` use different schemas/properties, each Liquibase bean must receive its corresponding values. Do not let both beans read a single default property set and accidentally create objects in the same schema.

Inspect SQL previews or run integration tests with the final configuration. Never pass secrets into changelog properties or logs.

## 13. Multiple DBMSs and Per-Engine Migration Configuration

An application may connect to multiple DBMSs—such as PostgreSQL for `orders` and Oracle for `reporting`. You cannot assume identical SQL runs across all databases.

Common organization patterns:

- Separate root changelogs per DBMS/target when schemas and logic differ substantially.
- `dbms`-scoped changesets to isolate engine-specific changes when a shared root truly fits.
- Abstract change types for portable changes if they generate valid SQL across all supported engines.
- Engine-specific SQL for functions, indexes, partitions, sequences, or specialized DDL.
- Testing on actual DBMS versions, not H2 alone.

Example PostgreSQL-scoped changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: orders-050-create-partial-index
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX idx_orders_open
              ON orders (created_at)
              WHERE status = 'OPEN';
~~~

If the `billing` target uses Oracle, do not assume this PostgreSQL changeset provides equivalent functionality for `billing`. Each engine needs its own appropriate root/changelog and implementation.

## 14. Transactions, Rollbacks, and Per-Target State

Each database has its own transaction semantics, locking, and DDL behavior. Running multiple `SpringLiquibase` beans in one pass does not turn their changesets into a distributed transaction.

Verify:

- Is DDL transactional on that DBMS?
- Do changesets set `runInTransaction=false`?
- Does SQL trigger auto-commit or disallow transactions?
- Do locks/timeouts affect other targets?
- Can rollbacks genuinely restore live data?
- When one target succeeds and another fails, is the application compatible?

### 14.1. Per-Target Rollback

Rolling back `orders` does not automatically roll back `billing`. Each target has its own history, tags, and changeset scope. Before rolling back, identify the exact target database and migration bean/runner to act on.

Never run a blanket rollback command across multiple databases based solely on matching tag names without confirming the tag exists and carries the same meaning on each target.

### 14.2. Forward-Fix May Be More Appropriate

If the `orders` migration already added a column and the application began writing data, rolling back by dropping the column can destroy data. If the `billing` migration failed, forward-fixing `billing` to reach a compatible state may be safer than rolling back `orders`.

Decisions must be driven by actual state and business requirements, not by trying to force all targets back to the same historical point at any cost.

## 15. Startup Verification and Common Issues

| Symptom | Possible Cause | Investigation |
|---|---|---|
| `NoUniqueBeanDefinitionException` for DataSource | Unqualified injection with multiple beans | Use `@Qualifier` and define `@Primary` sensibly |
| Liquibase runs against wrong DB | Wrong auto-configured DataSource picked | Check `@LiquibaseDataSource`, URLs, and bean wiring |
| Only one database gets migrated | Only one auto-configured Liquibase bean exists | Declare dedicated `SpringLiquibase` bean per target |
| Two targets see each other's changesets | Unintentionally sharing metadata tables | Separate `liquibaseSchema` or history/lock table names |
| Metadata table creation fails | Missing schema or DDL privileges | Provision metadata schema and grant migration user |
| Migration runs after consumer needed it | Missing bean dependency ordering | Declare initialization dependencies and test `ApplicationContext` |
| JPA reports missing table at startup | `EntityManagerFactory` uses wrong DataSource or initializes early | Check persistence unit wiring and Liquibase order |
| One DB succeeds, another fails | Partial success across targets | Inspect history/schema of each DB, halt rollout |
| Migration runs twice | Multiple runners or auto-config + custom bean | Inspect `ApplicationContext`, jobs, and startup config |
| Works in dev, fails in prod | Differing context, DBMS, schema, grants, or artifact | Compare final config and SQL preview per target |
| Lock waits indefinitely | Another runner active or stale lock left behind | Verify sessions/jobs before releasing lock |
| Rollback destroys data | Reversing DDL/DML does not restore prior values | Backup/forward-fix and verify data afterward |

### 15.1. Inspecting Bean Wiring in ApplicationContext

When multiple DataSources and Liquibase beans exist, inspect actual bean names and the dependency graph. Never assume auto-configuration wired the right beans simply by reading configuration classes.

Enable controlled logging for Spring/Liquibase initialization in test environments. Avoid verbose debug logging in production if logs might expose SQL literals, URLs, or sensitive data.

### 15.2. Never Rush Manual Lock Releases

If `ordersLiquibase` is waiting on `DATABASECHANGELOGLOCK`, determine which runner holds the lock and which database it is connected to. Never touch `billing`'s lock table when the error is on `orders`, and never clear locks while the original process is still running.

## 16. CLI Verification per DataSource

When using the CLI, each target needs its corresponding URL, changelog, and metadata configuration. You can maintain a dedicated defaults/properties file per target, or pass parameters via the runner/secret source.

Example verification flow for `orders`:

~~~bash
liquibase --defaults-file=liquibase-orders.properties validate
liquibase --defaults-file=liquibase-orders.properties status --verbose
liquibase --defaults-file=liquibase-orders.properties update-sql
liquibase --defaults-file=liquibase-orders.properties update
liquibase --defaults-file=liquibase-orders.properties history
~~~

Similarly, `billing` uses its own configuration and root changelog:

~~~bash
liquibase --defaults-file=liquibase-billing.properties validate
liquibase --defaults-file=liquibase-billing.properties status --verbose
liquibase --defaults-file=liquibase-billing.properties update-sql
liquibase --defaults-file=liquibase-billing.properties update
liquibase --defaults-file=liquibase-billing.properties history
~~~

Filenames are illustrative. Never store passwords in committed defaults files; use environment variables, secret managers, or pipeline secret mechanisms. If one runner uses multiple defaults files, verify each invocation truly targets the intended database.

### 16.1. Inspecting Separate DATABASECHANGELOG Tables

In each metadata database/schema, verify:

- Changeset `id`, `author`, `filename`.
- Checksum.
- `EXECTYPE` such as `EXECUTED`, `RERAN`, or `MARK_RAN`.
- Execution timestamp and deployment ID.
- Pending changesets per the exact root/filters.

Do not just count history rows. Two targets may have different changeset counts; what matters is that the list and state match each target's release.

### 16.2. Inspecting the Actual Schema Post-Migration

Query the DBMS catalog to confirm tables/columns/constraints/indexes exist in the right schema. Verify reference data, foreign keys, views/functions, and runtime permissions. If two DataSources share a physical database with different default schemas, confirm objects were created in the right schema—not merely the right database.

## 17. Hands-On Exercise: Two DataSources, Two Liquibase Targets

**Goal:** Configure Spring Boot with two DataSources and two root changelogs so each Liquibase bean updates its target database with independent metadata. Use test databases, never production.

### Step 1. Define the Two Targets

| Attribute | Orders | Billing |
|---|---|---|
| DataSource bean | `ordersDataSource` | `billingDataSource` |
| Migration bean | `ordersLiquibase` | `billingLiquibase` |
| Database | `orders_test` | `billing_test` |
| Root changelog | `db/changelog/orders/master.yaml` | `db/changelog/billing/master.yaml` |
| Default schema | `orders` | `billing` |
| Metadata schema | `orders_meta` | `billing_meta` |

Names are illustrative. You may use one physical database with separate schemas, provided metadata is isolated as designed.

### Step 2. Declare Two DataSources

Create two DataSource beans with separate configuration prefixes. Mark one `@Primary` if the application requires a default DataSource, while ensuring all Liquibase beans inject explicit qualifiers.

Do not share credentials if the two databases require different permissions.

### Step 3. Declare Two SpringLiquibase Beans

Use the pattern in Section 4 or 10. Confirm:

- `ordersLiquibase` receives `ordersDataSource`.
- `billingLiquibase` receives `billingDataSource`.
- Root changelogs are not swapped.
- Default schemas and metadata schemas match.
- Contexts/labels align with profiles.
- No unexpected third auto-configured Liquibase bean exists.

### Step 4. Prepare Separate Root Changelogs

Orders creates `customers` and `orders` tables. Billing creates `invoices` and `payments` tables. Avoid cross-includes. Package all resources in the classpath/JAR or migration bundle.

### Step 5. Run Fresh Database Tests

For each database:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

Run commands with the corresponding target configuration. Confirm business tables appear only in their intended databases/schemas and metadata is not accidentally shared.

### Step 6. Verify Second Update Pass

Run `validate`/`status`/`update` again for both targets. Regular changesets must not re-run; no duplicate seeds should appear; schemas and data must remain unchanged.

### Step 7. Simulate Partial Failure in the Lab

On disposable test databases, intentionally make a `billing` changeset fail after the `orders` migration has succeeded. Observe:

- What does Orders `DATABASECHANGELOG` record?
- What does Billing `DATABASECHANGELOG` record?
- Did any DDL commit partially?
- Did application startup/rollout halt?
- Which target did the pipeline report as failed?
- Can `billing` be forward-fixed while keeping `orders` compatible?

Never manually delete history or lock tables just to make the test re-run. When a reset is needed, recreate lab databases cleanly.

### Step 8. Verify Application Behavior

Start Spring Boot from the built artifact. Verify each repository/service uses the right DataSource, JPA mappings match the schemas, migrations finish before consumers, and runtime users lack unintended DDL privileges.

Record Liquibase versions, root changelogs, bean mappings, exit codes, histories, and post-conditions for each target.

## 18. CI/CD for Multi-Database Applications

A pipeline should model migration targets as separate steps with independent outcomes:

~~~text
Build artifact + changelog
        |
        v
Validate resource dependencies
        |
        v
Orders target
  validate -> status -> update-sql -> approval -> update -> postcheck
        |
        v
Billing target
  validate -> status -> update-sql -> approval -> update -> postcheck
        |
        v
Cross-target compatibility checks
        |
        v
Rollout application
        |
        v
Smoke tests + release record
~~~

If no dependency exists between two databases, some steps can run in parallel. If dependencies exist, coordinate execution order and halt if a required target fails.

### 18.1. Recording Per-Target Status

The release manifest or deployment report should record:

- Application version and migration artifact version/digest.
- Liquibase version and JDBC driver.
- Redacted database target.
- Root changelog and metadata schema.
- Contexts/labels.
- Pending/executed changesets.
- Exit code of each command.
- Post-check outcomes.
- Partial success status if applicable.
- Approver and recovery plan.

Never log only a single `migration=success` flag at the application level when multiple targets exist.

### 18.2. Controlled Retries

When `billing` fails, do not blindly re-run the entire job assuming `orders` won't change. Liquibase history can skip already-executed `orders` changesets, but still verify artifacts, databases, and physical state before retrying.

In particular, non-transactional DDL or `runInTransaction=false` changesets may leave partial changes. Retry only after determining the database's exact state and confirming statements are safe to re-run.

### 18.3. Per-Target Access Control

The `orders` CI runner does not need DDL privileges on `billing` if it does not deploy `billing`. Use separate secret scopes and service accounts per target, restrict network routes, and enable auditing. This limits blast radius if configurations are miswired or jobs are misused.

## 19. Architectural Decisions to Document

When putting multi-DataSource setups into operation, architecture documentation should answer:

1. Which databases/schemas are owned by the application?
2. Which targets receive Liquibase migrations and which are read-only/externally managed?
3. Which root changelog does each target use?
4. Which DataSources are runtime and which are migration?
5. How many `SpringLiquibase` beans exist and what depends on what?
6. Where are metadata schemas/tables/locks stored?
7. Can targets migrate in parallel or must they be ordered?
8. When one target succeeds and another fails, how does the release handle it?
9. Do migrations run at startup or in dedicated CI/CD jobs?
10. Which application versions are compatible with schemas after each stage?
11. How are rollbacks/forward-fixes and backups/restores verified?
12. Who owns each database and who approves changes?

Do not leave these decisions implicit in bean names or unreviewed configurations. Across multiple development teams, ownership and release procedures must be explicit.

## 20. Multi-DataSource Liquibase Acceptance Checklist

- [ ] Runtime and migration DataSources are separated per target.
- [ ] Identified the actual number of migration lifecycles rather than creating beans per repository.
- [ ] Every `SpringLiquibase` bean receives the right DataSource via `@Qualifier`.
- [ ] Auto-configuration and custom beans do not create duplicate runners.
- [ ] Separate root changelogs match each database/schema with no accidental cross-includes.
- [ ] All includes, `sqlFile`, CSVs, and resources are packaged in the artifact.
- [ ] `defaultSchema` and `liquibaseSchema` are clearly distinguished.
- [ ] `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` are isolated per lifecycle when required.
- [ ] Metadata schemas are provisioned and migration users hold appropriate privileges.
- [ ] Contexts, labels, `dbms`, and properties match each target.
- [ ] Liquibase, JDBC drivers, and extensions have pinned versions.
- [ ] Migrations complete before schema-dependent consumers initialize.
- [ ] JPA/Hibernate does not alter schemas alongside Liquibase.
- [ ] Each target has independent `validate`, `status`, `update-sql`, and post-checks.
- [ ] Fresh install and upgrade paths are tested for each target.
- [ ] Partial success and retry/forward-fix are tested in a lab.
- [ ] Multiple databases are never assumed to roll back as a single transaction.
- [ ] Rollbacks are reviewed per database and data impact.
- [ ] CI/CD records per-target results/exit codes and halts rollout on required-target failure.
- [ ] Runtime credentials follow least privilege; migration credentials are protected.
- [ ] Application smoke tests confirm repositories/services hit the right databases.

## 21. Conclusion

Managing Liquibase in a multi-DataSource application starts with identifying **which database/schema each migration target owns**, then explicitly mapping DataSources, root changelogs, metadata, and settings for each target. For a single target, `@LiquibaseDataSource` or dedicated Liquibase properties may suffice; for multiple independent targets, dedicated `SpringLiquibase` beans provide explicit control over DataSources, changelogs, and history.

Separate migration DataSources from runtime DataSources when privileges and lifecycles differ, isolate `DATABASECHANGELOG`/`LOCK` when independent lifecycles share a physical database, and ensure migrations run before consumers. Most importantly, multiple Liquibase beans do not create a distributed transaction: if one database succeeds while another fails, track partial success, inspect each database's state, and choose a verified retry, rollback, or forward-fix. Combining explicit Spring Boot configuration, immutable artifacts, per-target CI/CD, and schema/data post-checks keeps migrations consistent and auditable across the entire system.
