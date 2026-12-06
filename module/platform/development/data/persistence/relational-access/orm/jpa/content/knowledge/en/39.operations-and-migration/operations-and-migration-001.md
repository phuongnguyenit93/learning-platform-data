# Managing Persistence Unit Configuration Across Environments

A Java application using **Jakarta Persistence (JPA)** can use the same set of entities across **local development, integration test, staging, and production** environments, but it should not use the exact same connection, transaction, schema generation, logging, and cache configuration across all environments. If managed poorly, the application can accidentally connect to production from a developer's machine, let Hibernate alter a schema containing live data, run tests on H2 and assume PostgreSQL has been tested, or log sensitive passwords and bind parameters.

At the center of this problem is the **persistence unit (PU)**: the configuration unit that defines the managed entity set, JPA provider, transaction model, connection details, and provider-controlling properties. In Java SE, `persistence.xml` usually declares the PU and `Persistence.createEntityManagerFactory(...)` initializes it. In Jakarta EE, the application server can supply the DataSource and JTA transactions. In Spring Boot, the framework typically auto-creates the `EntityManagerFactory` from the `DataSource`, entity scanning, and properties without necessarily requiring a hand-written `persistence.xml`.

For example, a configuration intended for development:

```properties
# Illustration: provider-specific configuration, ONLY for local DB.
jakarta.persistence.jdbc.url=jdbc:postgresql://localhost:5432/orders_dev
hibernate.show_sql=true
hibernate.hbm2ddl.auto=update
```

would be **dangerous if applied verbatim to production**. Production databases require least-privilege permissions, controlled migrations, logging that avoids data leaks, and a transaction/cache/pool strategy suited to real workloads. Even locally, `update` does not replace testing real migrations.

> **Overarching principle:** **One build, many environments; explicit JPA and schema contracts; environment-dependent configuration supplied through trusted mechanisms; secrets kept out of source; every startup must verify it is using the right persistence unit, database, transaction model, and migration state.**

This lesson belongs to the **Operations and Migration** chapter of the **Data Persistence Relational Access ORM JPA** module. We will progress from persistence unit structure to Java SE, Jakarta EE, and Spring Boot configuration; separating dev/test/staging/prod; secrets management, provider options, transactions, schema migrations, multiple persistence units, multi-tenancy, observability, rolling/blue-green deployments, rollbacks, configuration testing, and troubleshooting.

---

## 1. What Is a Persistence Unit and Why Does It Matter?

A **persistence unit** is a set of metadata and configuration that a JPA provider uses to create an `EntityManagerFactory`, which in turn creates/provides `EntityManager` instances and manages the entity lifecycle.

```text
Application code
      |
      v
EntityManagerFactory
      |
      +-- Persistence Unit: ordersPU
      |      |
      |      +-- entity classes / mapping files
      |      +-- JPA provider
      |      +-- transaction type
      |      +-- DataSource / JDBC details
      |      +-- standard JPA properties
      |      +-- provider extensions
      |
      v
EntityManager(s)
      |
      v
JDBC / connection pool
      |
      v
Database
```

### 1.1. What a PU Can Define

| Component | Example | Varies by Environment? |
| --- | --- | --- |
| PU name | `ordersPU` | Usually kept stable |
| Entity classes | `PurchaseOrder`, `Customer` | Should stay in the same artifact |
| Mapping metadata | `@Table`, `@JoinColumn`, `orm.xml` | Kept stable, changed via controlled migrations |
| Provider | Hibernate or EclipseLink | Usually one provider/version per release |
| Transaction type | `RESOURCE_LOCAL` or `JTA` | Follows deployment architecture, not changed arbitrarily |
| JDBC URL / DataSource | `orders_dev`, `orders_prod` | **Must differ by environment** |
| Username/credentials | Local account, runtime role | **Must be separated** |
| Schema management | create/drop, none, validate | Test and production differ |
| SQL logging | DEBUG/TRACE or OFF | Differs by security and troubleshooting |
| Pool sizing | 3 connections or 20 connections | Based on workload and database limits |
| Cache | Disabled/testing or tuned | Based on consistency/performance requirements |
| Timeouts, batching | Values measured per environment | May differ, must have a baseline |

Cleanly separating **low-churn, artifact-owned** data from **environment- and operations-dependent** data is the foundation for safe deployments.

### 1.2. A PU Is Not Synonymous with a Database

One application can have multiple persistence units using different databases. Conversely, two PUs can point to the same database/schema—this requires deliberate intent because they do not automatically share the same persistence context, cache, or transaction coordination.

### 1.3. A PU Is Not Synonymous with a Schema

Naming a PU `ordersPU` does not force the DB schema to be named `orders`. Schema/catalog search paths, table mappings, and default schemas can be controlled separately per DBMS/provider. Never infer the right connection solely from the PU name.

### 1.4. A PU Is Not a Transaction

`EntityManagerFactory` is typically created once for the application and can provide many `EntityManager` instances. Each transactional operation must use an appropriate transaction boundary; never create a new `EntityManagerFactory` per HTTP request.

## 2. Jakarta Persistence Standard Contract vs. Provider Extensions

Configuration must distinguish two groups.

The **Jakarta Persistence standard group** includes APIs/properties such as:

- `META-INF/persistence.xml` and `<persistence-unit>`.
- `transaction-type="RESOURCE_LOCAL"` or `"JTA"`.
- `<jta-data-source>` and `<non-jta-data-source>`.
- `jakarta.persistence.jdbc.url`, `jakarta.persistence.jdbc.user`, `jakarta.persistence.jdbc.password`, `jakarta.persistence.jdbc.driver`.
- `jakarta.persistence.schema-generation.database.action`.
- `jakarta.persistence.schema-generation.scripts.action` and related script/source/target properties.
- `jakarta.persistence.sharedCache.mode` or `<shared-cache-mode>` per the specification's configuration form.
- `jakarta.persistence.validation.mode` and `<validation-mode>`.

The **Hibernate-specific group** may include:

- `hibernate.hbm2ddl.auto` (e.g., `validate`, `update`).
- `hibernate.show_sql` / `hibernate.format_sql`.
- `hibernate.generate_statistics`.
- `hibernate.jdbc.batch_size`.
- `hibernate.default_batch_fetch_size`.
- `hibernate.cache.use_second_level_cache`.
- `hibernate.physical_naming_strategy`.
- Other dialect/connection/pool properties depending on version.

**Spring Boot** adds its own configuration layer such as `spring.datasource.*`, `spring.jpa.*`, and `spring.flyway.*`; Spring forwards some settings down to Hibernate/JPA, while others are consumed by Spring or HikariCP.

### 2.1. Why Classify Properties?

When switching from Hibernate to EclipseLink, `EntityManager` usage may stay intact, yet `hibernate.hbm2ddl.auto=validate` will not be understood by the new provider. When moving from Java SE to an application server/JTA, how connections are acquired and transactions are started changes.

### 2.2. Standard Configuration APIs Do Not Guarantee Identical Runtime Behavior

Even `jakarta.persistence.query.timeout` or shared cache hints vary in support/effectiveness depending on the provider, JDBC driver, and DBMS. **Portability of a property name does not mean every execution environment behaves identically**.

### 2.3. Operational Rule

Every notable property should document:

1. **Owner**: JPA standard, Hibernate, Spring, driver, pool, or DBMS.
2. **Actual default value** on the pinned stack.
3. **Override sources** across environments.
4. **Risk** when misconfigured.
5. **How to verify** it took effect.

## 3. Basic `persistence.xml` Structure

In Java SE, the file usually resides at:

```text
src/main/resources/META-INF/persistence.xml
```

Jakarta Persistence 3.1 example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/persistence
      https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit
        name="ordersPU"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>
            com.example.orders.domain.PurchaseOrder
        </class>
        <class>
            com.example.orders.domain.Customer
        </class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="none"/>
        </properties>
    </persistence-unit>
</persistence>
```

This example selects **Hibernate as the provider** and resource-local transactions. Other Jakarta Persistence versions have different XML versions/schemas; use the XML namespace/version matching the pinned dependency.

### 3.1. Why Not Put JDBC Passwords in XML?

Because `persistence.xml` is typically packaged into a JAR/WAR, pushed to an artifact registry, and deployed across environments. Writing production passwords there embeds secrets inside artifacts and source history.

### 3.2. Why Use a Stable PU Name?

`ordersPU` is a logical name that code/bootstrap can reference across all environments. Changing PU names to `ordersPU-dev` and `ordersPU-prod` is unnecessary when the only difference is connection properties.

### 3.3. Should the Provider Element Be Pinned?

Adding `<provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>` makes startup explicit on a Hibernate stack. It also intentionally couples to Hibernate. If a product truly needs provider switching, design an explicit discovery/config strategy and test matrix rather than assuming removing the provider element grants portability.

### 3.4. `exclude-unlisted-classes`

`<exclude-unlisted-classes>true</exclude-unlisted-classes>` controls entity membership with an explicit `<class>` list, though it requires registering new entities in metadata properly. Entity scanning mechanics can differ across Java SE/Jakarta EE/Spring. Bootstrap tests must prove expected entities are registered.

### 3.5. Do Not Uncontrollably Duplicate the Same PU Across Multiple `persistence.xml` Files

Multiple modules/JARs containing `META-INF/persistence.xml` with duplicate PU names can make bootstrap/packaging unpredictable across environments. Establish clear ownership for each PU and inspect the final artifact.

## 4. How a Persistence Unit Is Bootstrapped

In Java SE:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("ordersPU");
```

The provider reads metadata and builds the factory. Afterward:

```java
try (EntityManager em = emf.createEntityManager()) {
    // Use EntityManager within an appropriate transaction lifecycle.
}
```

The try-with-resources example is valid only when `EntityManager` in the target Jakarta Persistence version implements `AutoCloseable`; if using a version/API without it, use `try/finally { em.close(); }`. In the examples below, we use `try/finally` to avoid depending on this.

### 4.1. Never Instantiate `EntityManagerFactory` per Request

Building an `EntityManagerFactory` incurs metadata parsing, provider startup, and cache/connection infrastructure costs. A Java SE service typically creates the factory once for the application lifecycle and closes it on shutdown.

### 4.2. Never Share an `EntityManager` Across Threads

`EntityManager` is not designed as a concurrent multi-threaded singleton. Create and use it scoped appropriately to a transaction/request.

### 4.3. Close Resources Properly

`EntityManager.close()` and `EntityManagerFactory.close()` are distinct lifecycle operations. In Spring/Jakarta EE, the framework or container manages many resources; never manually close an injected container-managed entity manager.

## 5. Java SE: Overriding JDBC Properties per Environment

`Persistence.createEntityManagerFactory(String, Map)` allows passing configuration properties at bootstrap.

Keep `persistence.xml` for mappings and shared options while retrieving connection settings from an environment/secret provider at runtime:

```java
package com.example.orders.bootstrap;

import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;

public final class PersistenceBootstrap {

    private PersistenceBootstrap() {}

    public static EntityManagerFactory createFactory() {
        String jdbcUrl = requiredEnv("ORDERS_JDBC_URL");
        String username = requiredEnv("ORDERS_DB_USER");
        String password = requiredEnv("ORDERS_DB_PASSWORD");

        Map<String, Object> properties = new HashMap<>();

        properties.put(
            "jakarta.persistence.jdbc.url",
            jdbcUrl
        );
        properties.put(
            "jakarta.persistence.jdbc.user",
            username
        );
        properties.put(
            "jakarta.persistence.jdbc.password",
            password
        );
        properties.put(
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver"
        );
        properties.put(
            "jakarta.persistence.schema-generation.database.action",
            "none"
        );

        return Persistence.createEntityManagerFactory(
            "ordersPU",
            properties
        );
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing required environment variable: " + name
            );
        }
        return value;
    }
}
```

### 5.1. Benefits

- One artifact works across multiple environments.
- URLs and credentials are injected at deployment time.
- Missing required configuration **fails fast**.
- Passwords stay out of logs and Git.
- Settings can be overridden by test harnesses.

### 5.2. Caveats

- An environment variable is a **secret delivery channel**, not a complete secret manager. In high-security environments, consider Vault, cloud secret managers, or workload identity.
- Never log the entire `properties` map because it contains the password.
- Never set defaults like `jdbc:postgresql://prod...` when a variable is missing.
- Never fall back to H2 when the production JDBC URL is missing.
- Name variables clearly to avoid confusing Order DB with Analytics DB.
- Ensure the correct driver/provider is packaged inside the artifact.

### 5.3. Configuration Precedence

The map passed at bootstrap can override property entries in `persistence.xml` per supported contract/mechanism, but **do not assume one universal precedence across all properties in every framework**. Jakarta EE has container overrides, while Spring has externalized configuration and programmatic factory customizers.

Verify the exact precedence of your framework/provider, then inspect **effective values after the factory/connection is created**.

### 5.4. Avoid Passing Passwords in Arbitrary Command-Line Flags

CLI arguments, shell history, or process inspection can leak credentials. Use secure injection suited to your infrastructure.

## 6. Resource-Local Transactions and JTA Are Two Different Models

`transaction-type` profoundly affects how the application begins and commits transactions.

### 6.1. `RESOURCE_LOCAL`

In Java SE resource-local mode:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order = new PurchaseOrder(...);
    em.persist(order);

    em.getTransaction().commit();
} catch (RuntimeException e) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw e;
} finally {
    em.close();
}
```

`getTransaction()` returns an `EntityTransaction` so the application manages boundaries.

### 6.2. JTA

In Jakarta EE or a JTA-integrated runtime:

```xml
<persistence-unit
    name="ordersPU"
    transaction-type="JTA">

    <jta-data-source>
        java:app/jdbc/OrdersDataSource
    </jta-data-source>
</persistence-unit>
```

The application/container typically uses a transaction manager or `@Transactional` to coordinate transactions:

```java
@PersistenceContext(unitName = "ordersPU")
private EntityManager em;

@Transactional
public void createOrder(PurchaseOrder order) {
    em.persist(order);
}
```

This example applies to an appropriate container/Jakarta Transactions environment. Do not call `em.getTransaction().begin()` inside a JTA container-managed flow as in resource-local mode.

### 6.3. `jta-data-source` and `non-jta-data-source`

`<jta-data-source>` points to a JTA-enlisted connection source. `<non-jta-data-source>` describes a non-JTA source per corresponding runtime/configuration.

Choosing the wrong DataSource type can cause transactions not to enlist, wrong auto-commit behavior, or changes failing to roll back as expected.

### 6.4. Can `transaction-type` Differ Across Environments?

It can in targeted architectures, but doing so is an **execution architecture change**, not merely editing a connection string. If local uses `RESOURCE_LOCAL` while production uses JTA, integration tests must mirror production transaction boundaries closely to catch flush/commit/rollback bugs.

### 6.5. Spring `@Transactional` Does Not Imply JTA

Spring `@Transactional` is a Spring Transaction Management abstraction. Depending on the transaction manager, it can drive JPA resource-local transactions or JTA. Never deduce a PU's transaction type solely from that annotation.

## 7. DataSource and Connection Pooling

In production, connections are usually supplied by a **DataSource/connection pool** rather than each `EntityManager` opening a raw physical connection.

```text
Application threads
      |
      v
JPA EntityManager(s)
      |
      v
JDBC DataSource / pool
  idle / active / pending
      |
      v
Database max_connections
```

### 7.1. Settings That Vary by Environment

| Setting | Dev/Test | Production |
| --- | --- | --- |
| Pool max size | Small | Based on load, pod count, and DB limits |
| Connection timeout | Short enough for tests to fail clearly | Based on SLO and retry policy |
| Idle connections | Low | Based on cost/concurrency |
| Connection max lifetime | Can stay default | Aligned with network/proxy DB timeouts |
| Connection validation | Basic | Health check and resilience policy |
| Leak detection | During debugging | Sampling/guardrails if enabled |
| Statement timeout | Test-specific | Per endpoint and workload |
| TLS | May be off on isolated local DB | Enabled per security policy |

### 7.2. Pool Size Must Account for the Entire System

If each pod has a max pool of 20 and 15 pods are deployed, theoretically up to 300 connections can come from that service alone, excluding batch jobs and admin tools.

```text
max_database_connections_needed
  ≈ max_connections_per_instance
    × max_simultaneous_instances
    + other_clients
    + safety_margin
```

This is a capacity estimate, not an exact formula for every workload. Cross-check against DB service limits.

### 7.3. A Larger Pool Is Not Always Faster

An oversized pool can flood the database with concurrent CPU/IO-contending queries and increase latency. Benchmark throughput and p95/p99 under production-like conditions.

### 7.4. Pool Timeout Differs from JDBC Statement Timeout

Waiting to **acquire a connection** and waiting on **SQL execution** are two distinct latencies. Separate metrics are needed to diagnose accurately.

## 8. Configuration Matrix for Dev, Test, Staging, and Production

One way to manage configuration is designing a matrix by **purpose**, rather than copying config files and hand-editing them.

| Dimension | Local dev | Integration test | Staging | Production |
| --- | --- | --- | --- | --- |
| DBMS | Can be local PostgreSQL | PostgreSQL Testcontainers | Same target major DBMS | Officially supported DBMS |
| DB name | `orders_dev` | Ephemeral DB | `orders_stage` | `orders_prod` |
| Credentials | Local least-privilege | Ephemeral | Secret manager | Secret manager/runtime role |
| DDL | Migrations preferred | Migrations from clean DB | Migrations pipeline only | Migrations pipeline only |
| JPA schema action | `none` or isolated setup | `none` with migrations | `none` | **`none`** |
| Hibernate validate | Depends on stack | Worth considering | Consider | Per startup policy |
| SQL log | DEBUG as needed | DEBUG during diagnostics | With sampling/redaction | Bind TRACE off by default |
| Batch/Fetch | Use baseline | Fixed for testing | Equivalent to prod | Per benchmark |
| L2 cache | Can disable for debugging | Disable/bypass or test separately | Close to prod | Per consistency/SLO |
| Pool | Small | Small/isolated | Workload-representative | Per capacity |
| Alerts/metrics | Basic | Tests/logs | Validation | SLOs, dashboards |
| Seed data | Synthetic | Fixtures | De-identified | Real business data |

### 8.1. Not Every Value Must Match Production

For instance, production pool size may be 20 while a mapping test needs only 2 connections; concurrent locking tests require at least two independent connections.

### 8.2. Values That Should Match When Testing Behavior

- Matching DBMS major version and JDBC driver.
- JPA provider and SQL dialect.
- Migration schema.
- ID generation.
- Transaction type/isolation when behavior depends on it.
- Entity scanning/mapping.
- Cache/fetch settings impacting the test scenario.

### 8.3. When Should Staging Mirror Production More Closely?

If staging tests rollouts, locks, RLS, TLS, network/proxy behavior, or performance, major config divergence invalidates staging results. Yet staging still does not automatically represent production-scale workloads.

## 9. Spring Boot: Layered Configuration Sources

In Spring Boot, a typical JPA application uses:

```text
application.yml
application-dev.yml
application-test.yml
application-staging.yml
application-prod.yml
       |
       v
Spring externalized configuration
       |
       v
DataSource + ConnectionPool
       |
       v
EntityManagerFactory / transaction manager
       |
       v
Hibernate / JDBC / DBMS
```

Spring Boot normally auto-configures the persistence unit from entity scanning, `DataSource`, the Hibernate provider, and Spring Boot JPA properties; a manual `META-INF/persistence.xml` is not strictly required.

### 9.1. `application.yml`: Safe Defaults

```yaml
spring:
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: none
    properties:
      hibernate:
        format_sql: false

  flyway:
    enabled: true

logging:
  level:
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: WARN
```

This is **Spring Boot/Hibernate configuration**, not standard JPA XML. Property names and behavior may vary across Spring Boot/Hibernate major versions.

### 9.2. Why Default to No Schema Generation?

If an operator forgets to activate a profile or a secret fails to inject, the default state should be **safe**, preventing the ORM from creating/dropping/altering tables on an unintended database.

### 9.3. Why `open-in-view=false`?

`spring.jpa.open-in-view=false` is a Spring option that helps avoid accidental lazy loading in the serialization layer and clarifies service transaction boundaries. It does not solve all fetch-plan issues and is not part of the JPA standard.

### 9.4. Enabled Migrations Do Not Imply Runtime DDL Privileges

Spring Flyway may require a dedicated migration DataSource/credential. Depending on deployment, migrations can run in an independent CI/CD job while application runtime disables Flyway. Pick **one owner responsible for schema deployment**.

## 10. `application-dev.yml`: Convenient Debugging Under Control

```yaml
spring:
  datasource:
    url: "${ORDERS_DB_URL:jdbc:postgresql://localhost:5432/orders_dev}"
    username: "${ORDERS_DB_USER:orders_dev}"
    password: "${ORDERS_DB_PASSWORD:}"

    hikari:
      maximum-pool-size: 4

  jpa:
    properties:
      hibernate:
        format_sql: true

logging:
  level:
    org.hibernate.SQL: DEBUG
```

`${...}` is Spring placeholder syntax evaluated when the file is loaded; `:` specifies the default in Spring's property placeholder syntax.

### 10.1. Defaults Should Only Point to Local DBs

A local default like `localhost/orders_dev` helps developers get started quickly. Production, however, must never have local fallback URLs or local usernames/passwords.

### 10.2. Keep Real Dev Passwords Out of the Repository

Leaving the default password blank avoids hard-coding credentials. When running locally, inject from a developer secret store or uncommitted local environment variables.

### 10.3. SQL Bind Logging

In dev with test data, `org.hibernate.orm.jdbc.bind` can be enabled to debug parameter binding when needed. Never leave TRACE bind logging unconditionally enabled on real customer data.

### 10.4. DDL `update` in Dev?

`hibernate.hbm2ddl.auto=update` can be handy for a disposable local prototype DB, but it increases divergence from staging/prod schemas. For projects with migrations, **using migrations in dev too** catches discrepancies early.

## 11. `application-prod.yml`: Fail-Closed on Critical Configuration

Example:

```yaml
spring:
  datasource:
    url: "${ORDERS_DB_URL}"
    username: "${ORDERS_DB_USER}"
    password: "${ORDERS_DB_PASSWORD}"

    hikari:
      maximum-pool-size: 16
      connection-timeout: 3000

  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: none
    properties:
      hibernate:
        show_sql: false
        format_sql: false
        generate_statistics: false
        jdbc:
          batch_size: 32

  flyway:
    enabled: false

logging:
  level:
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: WARN
```

This is **one sample architectural choice**: migrations run via a standalone job prior to application rollout, so Flyway is disabled in the app runtime. If a project chooses app-startup migrations, configuration and DB privileges must differ; do not copy `flyway.enabled=false` and omit migrations altogether.

### 11.1. Example Values Are Not Universal Optimal Thresholds

`maximum-pool-size=16`, `connection-timeout=3000`, and `batch_size=32` are illustrative only. Tune based on DB capacity, pod counts, workloads, ID strategies, and SLOs.

### 11.2. Fail Fast When Secrets Are Missing

If `ORDERS_DB_PASSWORD` is missing, production should fail during bootstrap/connection attempts rather than silently falling back to another database.

### 11.3. DDL Guardrails

Production should have at minimum:

- `database.action=none` in the corresponding JPA configuration.
- Hibernate `hbm2ddl.auto=create`, `create-drop`, or `update` disabled.
- Application DB role lacking unnecessary `CREATE`/`ALTER`/`DROP` privileges.
- Migrations owned by a controlled deployment job/role.
- Appropriate startup validation/health checks.

Do not trust a single `ddl-auto=none` line if another property override can re-enable DDL at runtime.

### 11.4. Hibernate Statistics in Production

`hibernate.generate_statistics=true` is helpful for debugging but carries overhead/counter scope. Use per observability strategy and measure overhead. Do not treat it as a mandatory default for "monitoring."

## 12. `application-test.yml`: Independent Test Database

A test profile can pair Testcontainers PostgreSQL with migrations.

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
    open-in-view: false

  flyway:
    enabled: true

logging:
  level:
    org.hibernate.SQL: DEBUG
```

`validate` in `ddl-auto` is Hibernate-specific behavior, not a standard `jakarta.persistence.schema-generation.database.action`.

### 12.1. Do Not Let `@DataJpaTest` Default to Replacing the DB with H2

If tests target a PostgreSQL container, control DataSource replacement per Spring Boot version, e.g., using `@AutoConfigureTestDatabase(replace = NONE)` where appropriate.

### 12.2. Obtain JDBC URL/Port from the Container, Never Hard-Code

Use `postgres.getJdbcUrl()` and dynamic properties/`@ServiceConnection` (if supported by your version) instead of hard-coding port 5432.

### 12.3. Test Against the Real Database When Behavior Depends on the DBMS

If production uses PostgreSQL and use cases rely on `jsonb`, partial indexes, sequences, RLS, or locking semantics, H2 compatibility mode is insufficient to prove equivalence.

### 12.4. Test Schema and Migrations from an Empty State

`PostgreSQL container -> Flyway/Liquibase -> JPA bootstrap -> tests` verifies mappings against the real schema.

### 12.5. Testing Schema Upgrades Requires Legacy Data

An empty database will not catch every backfill or constraint failure when production holds historical rows. Maintain a dedicated suite seeding old schema/data before applying new migrations.

## 13. Selecting and Activating the Right Environment

With Spring Boot, profiles activate environment-appropriate configuration:

```text
SPRING_PROFILES_ACTIVE=dev
SPRING_PROFILES_ACTIVE=test
SPRING_PROFILES_ACTIVE=staging
SPRING_PROFILES_ACTIVE=prod
```

### 13.1. Profiles Are Not Authorization

A `prod` process must not implicitly trust "prod" indicators sent by clients. The active profile is a deployment parameter, not a database access-control check.

### 13.2. Do Not Rely Solely on a Profile String

Production guardrails should also include:

- Runtime DB credentials lacking DDL privileges.
- Network policies blocking non-environment DBs.
- Namespace/account-scoped secret boundaries.
- Independent migration pipelines.
- URL/DB identity/schema version checks.
- Monitoring for misconfigured environment targets.

### 13.3. Config Precedence

Spring has many sources: packaged files, profile files, environment variables, command-line properties, config servers, and deployment overrides. **Precedence must be checked for the exact Spring Boot version in use.**

Having `application-prod.yml` does not guarantee it beats a higher-priority environment override. Therefore test **effective configuration**, not just YAML source files.

### 13.4. Never Turn Undefined Placeholders into Dangerous Defaults

Flawed pattern:

```yaml
spring:
  datasource:
    url: "${ORDERS_DB_URL:jdbc:postgresql://prod-db/orders}"
```

If the variable is missing, the app may silently connect to the production DB instead of failing. Never put a production URL in a fallback.

## 14. Secrets: Separating Connection Details from Artifacts

A persistence unit typically requires database identity and secrets.

### 14.1. Where Secrets Should Never Live

- Committed `persistence.xml`.
- `application-prod.yml` in the repository.
- Unit test source code using production credentials.
- Docker image layers.
- Logs/stack traces/raw configuration dumps.
- Git history or out-of-policy paste/debug tools.

### 14.2. Where Secrets Can Be Supplied From

- Cloud Secret Manager/Vault.
- Kubernetes Secrets and secret injection suited to the threat model.
- Runtime workload identity for short-lived credentials.
- Encrypted config repositories with proper access control.
- Environment variables per infrastructure policy.
- Application server-managed JNDI DataSource.

### 14.3. Environment Variables Are Not Absolute Secret Storage

Environment values may be visible to certain diagnostics, process introspection, or deployment tooling depending on the system. Choose mechanisms meeting organizational standards and avoid log/env dumps.

### 14.4. Rotation

When a database password changes, connection pools may hold old connections or credentials. Plan carefully:

1. Create/provision the new credential with an overlap period if supported by the DB.
2. Update the secret provider.
3. Let the app/pool establish new connections.
4. Monitor authentication failures.
5. Revoke the old credential.
6. Verify no pods/jobs still use the old secret.

Do not assume updating a secret file on disk automatically switches existing connections to the new password.

### 14.5. Separating Migration and Runtime Privileges

The runtime account should only hold `SELECT`/`INSERT`/`UPDATE`/`DELETE` or specifically required grants; only the schema migration account holds `CREATE`/`ALTER`/`DROP` per policy. This prevents a misconfigured `hbm2ddl.auto=update` from accidentally altering the schema.

## 15. Schema Management: JPA Generation Differs from Migrations

JPA defines the standard property:

```properties
jakarta.persistence.schema-generation.database.action=none
```

Standard action values include:

- `none`.
- `create`.
- `drop`.
- `drop-and-create`.

These are schema generation actions, not a full versioned migration tool.

### 15.1. Problems with Letting the ORM Alter Production Schemas

- No plan for backfilling legacy columns.
- Can create/drop objects unexpectedly.
- Lacks migration history.
- Does not solve dual-version compatibility during rolling deploys.
- Hard to review/roll back.
- Can cause locks on large tables.
- Can cause data loss if destructively configured.

### 15.2. Flyway/Liquibase as a Schema Management Approach

A pipeline:

```text
Code + entity mapping
          |
          v
Review versioned migration
          |
          v
CI migrations test on target DBMS
          |
          v
Deploy migration with controlled identity
          |
          v
Verify schema version
          |
          v
Roll application code
```

Flyway/Liquibase are not Jakarta Persistence APIs; they coordinate with JPA around a shared data contract.

### 15.3. One Schema Owner at Any Given Time

If Flyway manages the production schema, do not let Hibernate `create-drop` or `update` alter tables afterward. Avoid multiple services running startup DDL against a shared schema.

### 15.4. Why Does Schema Validation Still Require Tests?

A provider-specific `validate` can catch table/column mismatches at bootstrap. However, it **does not replace testing database constraints, index policies, triggers, or backfill correctness**.

### 15.5. Adding a New Column Requires Multiple Steps

Do not simply add:

```java
@Column(nullable = false)
private String shippingCode;
```

if production already holds millions of orders lacking that value. Design expand/backfill/validate/contract migrations aligned with application compatibility.

## 16. Expand-and-Contract Migrations While Multiple Versions Run

During a rolling deployment, application versions N and N+1 may connect to the same database for minutes or longer.

### 16.1. Column Rename Example

To rename:

```text
purchase_orders.customer_name
  ->
purchase_orders.buyer_name
```

A `RENAME COLUMN` migration run right before deploying the new app can break the old app.

### 16.2. Safer Process

**Expand:**

- Add a compatible `buyer_name` column.
- Ensure the old app continues running.
- Update write paths or dual-write per policy when needed.

**Migrate/backfill:**

- Copy historical data.
- Provide read fallback or transition the read path gradually.
- Observe consistency between new and old data.

**Switch:**

- Deploy the app reading the new column.
- Confirm all instances use the new mapping.

**Contract:**

- Once no old readers/writers remain, drop the old column in a later migration.

### 16.3. Separating Backward and Forward Compatibility

Answer both questions:

- Can the old app run against the newly expanded schema?
- Can the new app run after the migration completes while data backfill is still unfinished?

A syntactically valid migration can still break rolling deployments if either question is ignored.

### 16.4. Application Rollback Does Not Equal Schema Rollback

If the new application has bugs, you normally want a fast code rollback. Yet destructive DDL or committed backfills may not be safely reversible. Therefore design schema migrations to be **backward-compatible for at least one rollback window**.

## 17. Preventing Unintended Automatic Schema Changes

In production, watch these specific risks:

| Setting | What Can Happen | Safety on a DB with Data |
| --- | --- | --- |
| JPA `database.action=none` | Requests no schema generation | Appropriate when migrations manage schema |
| JPA `create` | Generates schema objects | Do not use indiscriminately |
| JPA `drop-and-create` | Drops then recreates schema | **Dangerous** |
| Hibernate `hbm2ddl.auto=validate` | Partially checks mapping/schema | Can be useful with an explicit policy |
| Hibernate `hbm2ddl.auto=update` | Auto-alters schema | Risky if replacing migration pipeline |
| Hibernate `hbm2ddl.auto=create-drop` | Creates and drops by lifecycle | Only for disposable DBs in appropriate setups |

### 17.1. Never Rely on "It's Just Staging"

Staging may contain carefully prepared test datasets or de-identified data. Destructive DDL still requires authorization and verification.

### 17.2. Fail Fast on DB Identity Mismatch

If an app declares `DEPLOY_ENV=prod` yet connects to `orders_dev`, enforce a policy detecting the mismatched target before serving traffic.

### 17.3. DB Privileges as the Final Line of Defense

A runtime DB role without `DROP`/`ALTER` cannot execute dangerous schema mutations even if a configuration bug occurs; however, it can still harm data via DML if granted overly broad access. Authorization and tenant isolation remain essential.

## 18. Source of Truth for Mappings and Table/Column Names

One environment running Hibernate with naming strategy A and another with strategy B can generate SQL referencing different names.

Example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Column(name = "created_at")
    private Instant createdAt;
}
```

Explicit naming reduces reliance on naming strategies, though it does not eliminate all provider/dialect differences.

### 18.1. Provider-Specific Naming Configuration

Properties like `hibernate.physical_naming_strategy` are Hibernate extensions. Overriding them per profile can silently produce divergent mappings between test and production.

### 18.2. Principles

- Keep naming strategies stable within a release.
- Version schemas via migrations.
- Use explicit column/table names for critical schema contracts.
- Verify entity scanning/`orm.xml` packages.
- Run integration tests against real migrated schemas.

### 18.3. Default Schema and `search_path`

Having the right JDBC URL is insufficient if the default schema differs. PostgreSQL uses `search_path`, while other DBMSs have their own catalog/schema concepts. Tests should verify `current_database()` and `current_schema()` when needed.

### 18.4. Never Set Schema Search Paths from Arbitrary Request Input

If multi-tenancy uses schema switching, the tenant must come from a trusted context and pooled connections must reset session state to prevent cross-request leakage.

## 19. SQL Dialect: Auto-Detection or Explicit Specification?

ORM providers need the database dialect/platform to generate SQL for pagination, identity, sequences, locking, functions, and types.

### 19.1. Hibernate Dialect

Modern Hibernate can usually detect the dialect from JDBC metadata in suitable environments. Sometimes teams set `hibernate.dialect` explicitly because a database/proxy/driver omits complete metadata or a custom dialect is used.

### 19.2. Should It Differ Between Dev and Prod?

If production is PostgreSQL while dev uses H2, differing dialects signal that some SQL behavior is not equivalently tested. Acceptable for fast smoke tests, yet critical contract tests must use PostgreSQL.

### 19.3. Forcing the Wrong Dialect Is Dangerous

Forcing a PostgreSQL dialect when actually connected to MySQL/H2 does not turn that engine into PostgreSQL; it can trigger SQL syntax errors or unpredictable behavior.

### 19.4. Verify at Startup

Log DB product/version and provider version (without exposing credentials). When a build accidentally hits the wrong DB, this speeds up investigation.

## 20. Cache Configuration: Performance vs. Consistency Trade-Off

JPA provides shared cache concepts and `EntityManagerFactory.getCache()`. Hibernate also provides L2/query cache extensions.

### 20.1. Why Cache Config May Differ by Environment

- Dev may disable L2 for easier debugging and SQL visibility.
- Integration tests often avoid caching that hides mapping/read behavior.
- Production may enable L2 on low-churn entities with strong invalidation policies.
- Staging should mirror cache behavior if correctness or load distribution depends on caching.

### 20.2. Test Cold and Warm Caches Separately

`EntityManager.clear()` only clears L1; it **does not clear the shared/L2 cache**.

If a test must prove a real SQL `SELECT` occurred, use `CacheRetrieveMode.BYPASS` or disable the shared cache appropriately.

### 20.3. Caching Is Not a "Turn On to Go Fast" Switch

Query/second-level caches carry overhead, memory cost, invalidation complexity, and stale-data risk. With bulk DML, native SQL, or external writers, consistency is a serious concern.

### 20.4. Cache Keys in Multi-Tenancy

If cache keys omit appropriate tenant context, cross-tenant data leaks can occur depending on cache/provider mapping. Test isolation explicitly, not just hit ratios.

## 21. JDBC Batching, Fetch Plans, and Performance Tuning

Hibernate example:

```properties
hibernate.jdbc.batch_size=32
hibernate.order_inserts=true
hibernate.order_updates=true
hibernate.default_batch_fetch_size=24
```

### 21.1. Not All "Batches" Are the Same

- `hibernate.jdbc.batch_size`: JDBC-level DML batching.
- `hibernate.default_batch_fetch_size`: batching entity/association fetches.
- `setMaxResults(50)`: standard JPA query result limit.
- JDBC fetch size: driver hint for row fetching.

### 21.2. Not Universally Beneficial Across Environments

If production uses `IDENTITY`, some Hibernate insert-batching patterns may not behave as expected. Overly large batch sizes can increase memory pressure, lock duration, or SQL parameter counts.

### 21.3. Test Config Should Match What Is Being Verified

When testing business correctness, a simple fixed batch size suffices. When testing throughput/SQL ordering, run production-like configuration and observe actual JDBC executions.

### 21.4. Fixing N+1 via Fetch Plans Does Not Always Require Changing the PU

Many N+1 issues belong in queries/DTOs/EntityGraphs or domain boundaries. `default_batch_fetch_size` is a provider-specific convenience, not a replacement for explicit query design.

## 22. Logging and Data Security

SQL logs are very useful in dev yet can carry sensitive data.

### 22.1. Hibernate SQL Logging

Hibernate 6 + Spring example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

`org.hibernate.orm.jdbc.bind` can log parameter values; logs may capture PII, tokens, secrets, or identifiers.

### 22.2. Production Policy

- Do not enable raw bind logging by default.
- Apply redaction/sampling.
- Enforce log retention and access control.
- Never dump all persistence properties.
- SQL tracing should use fingerprinted/normalized statements where appropriate.
- Never surface DB passwords/connection secrets on error pages.

### 22.3. SQL Logging Has Overhead

When benchmarking, keep logging levels identical across runs. Enabling TRACE can skew latency measurements substantially.

### 22.4. Observability Alternatives

Use metrics for JDBC connection usage, request latency, database wait events, per-operation SQL execution counts, and redacted tracing. Provider-specific Hibernate Statistics are helpful, though global counters do not isolate individual requests.

## 23. Observability: Verifying Effective Configuration

An application deployment should expose diagnostics so operators know it booted against the right DB and PU.

### 23.1. Safe Startup Diagnostics

Log items such as:

```text
service=orders-api
environment=prod
persistenceUnit=ordersPU
provider=Hibernate <version>
jdbcProduct=PostgreSQL
jdbcMajorVersion=16
schemaMigrationVersion=V42
transactionMode=RESOURCE_LOCAL (if confirmed)
poolMaxSize=16
schemaManagement=external-migrations
```

This is a log template, not real system values.

### 23.2. What Must Never Be Logged

- Passwords.
- Access tokens.
- Full JDBC URLs containing usernames/passwords or sensitive query params.
- Private keys/certificate contents.
- Secret manager response bodies.
- Raw bind parameter values containing PII.

### 23.3. Database Identity Check

On PostgreSQL, `SELECT current_database(), current_schema()` confirms where a connection points. Expose only approved non-sensitive fields in logs/health diagnostics.

### 23.4. Health Checks

Distinguish:

- **Liveness**: process is alive.
- **Readiness**: process can serve traffic, database connectivity and schema version are compatible.
- **Migration readiness**: migrations have completed/are accepted by the application.

Do not tie liveness to continuous DB queries that cause infrastructure to restart the application endlessly during transient DB outages.

### 23.5. Metrics

Key groups:

| Group | Example |
| --- | --- |
| Pool | active/idle/pending connections, acquisition latency |
| JPA operations | counts, duration, errors |
| JDBC | execution count, timeouts, latency |
| DB | CPU, IO, locks, slow queries |
| Transactions | commits, rollbacks, retries |
| Cache | hits/misses, invalidation anomalies |
| Schema | migration state/version, startup mismatches |
| API | p50/p95/p99, error rates |

## 24. Managing Multiple Persistence Units

An application may have:

```text
ordersPU -> orders database
analyticsPU -> analytics database
```

Java SE example:

```xml
<persistence-unit
    name="ordersPU"
    transaction-type="RESOURCE_LOCAL">
    <class>com.example.orders.domain.PurchaseOrder</class>
</persistence-unit>

<persistence-unit
    name="analyticsPU"
    transaction-type="RESOURCE_LOCAL">
    <class>com.example.analytics.domain.SalesSnapshot</class>
</persistence-unit>
```

The units also require provider metadata and DataSource/properties at bootstrap; this snippet illustrates naming structure only.

### 24.1. Deliberate Bootstrap

```java
EntityManagerFactory ordersEmf =
    Persistence.createEntityManagerFactory(
        "ordersPU", ordersProperties
    );

EntityManagerFactory analyticsEmf =
    Persistence.createEntityManagerFactory(
        "analyticsPU", analyticsProperties
    );
```

### 24.2. Never Mix Repositories

A `SalesSnapshot` query must not accidentally run against `ordersPU`. Entity membership and repository wiring must be unambiguous.

### 24.3. `@PersistenceContext` `unitName`

In injection-supported environments:

```java
@PersistenceContext(unitName = "ordersPU")
private EntityManager ordersEm;

@PersistenceContext(unitName = "analyticsPU")
private EntityManager analyticsEm;
```

### 24.4. Two PUs Do Not Automatically Share an Atomic Transaction

When writing to both databases in one business operation, separate resource-local transactions do not form a distributed atomic commit. Design JTA/XA or outbox/saga strategies when cross-resource consistency is required.

### 24.5. Separate Names and Credentials

Distinct `ORDERS_DB_URL`, `ANALYTICS_DB_URL`, and secret scopes reduce the risk of accidental cross-database writes.

## 25. Multi-Tenancy Is Configuration and Security Design, Not Just a URL

Storage strategies include:

- Shared schema + `tenant_id` column.
- Schema per tenant.
- Database per tenant.
- Hybrid.

### 25.1. Shared Schema

A shared PU works, but every query/business operation requires tenant scoping, composite FKs/UNIQUE constraints per tenant where appropriate, authorization, and potentially RLS.

### 25.2. Schema per Tenant

May require connection/session-level schema switching. Session state must be reset when connections return to the pool; never accept a schema name directly from an untrusted request.

### 25.3. Database per Tenant

Requires routing from a **trusted tenant context** to the right DataSource/PersistenceUnit/connection. Pool capacity, migrations, and cache isolation are separate concerns.

### 25.4. Hibernate Multi-Tenancy Settings

Hibernate provides extensions for tenant resolution/connection handling; not every approach shares the same PU wiring. Test against the deployed version and verify cross-tenant isolation.

### 25.5. Never Trust Caches Just Because Queries Have Tenant Predicates

Cache keys, lazy loads, native SQL, and query result caches all require provider-aware tenant isolation controls.

## 26. Testing Runtime Configuration Instead of Reading Only Source Files

A configuration may look right in YAML yet get overridden during deployment.

### 26.1. Bootstrap Tests

Verify the factory starts with:

- Expected PU name.
- Expected provider.
- Expected entity mappings.
- Expected JDBC URL/DBMS.
- Expected transaction type.
- DDL disabled in non-disposable environments.
- Expected migration version.

### 26.2. Testing Fail-Fast on Missing Variables

Unit tests for `requiredEnv` (or a config source abstraction) should prove that missing `ORDERS_DB_URL` throws an explicit error and **never falls back** to another DB.

For `System.getenv`, abstracting the config source via an interface/map makes testing easier without mutating process environment variables.

### 26.3. Testing Profile Isolation

- Dev never connects to prod.
- Test never connects to local developer DBs.
- Staging uses valid staging secrets/identities.
- Production never uses H2.
- No profile enables destructive schema actions outside disposable tests.

### 26.4. Testing Migrations

- Empty database → apply all migrations.
- Old database with legacy fixtures → apply new migrations.
- Mapping/entity round-trip after migration.
- Negative tests for FK/UNIQUE/CHECK.
- Schema version accepted by the app.

### 26.5. Never Assert Only Green Startup

A test that merely creates an `EntityManagerFactory` does not prove database constraints exist, JSONB queries work, or locks behave properly. Write assertions covering the contract.

## 27. Testcontainers for PUs in Integration Tests

With PostgreSQL Testcontainers (API illustrated for supported Java Testcontainers versions):

```java
@Testcontainers
class OrderJpaIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6");

    @Test
    void canBootstrapAgainstContainer() {
        Map<String, Object> props = Map.of(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl(),
            "jakarta.persistence.jdbc.user",
            postgres.getUsername(),
            "jakarta.persistence.jdbc.password",
            postgres.getPassword(),
            "jakarta.persistence.schema-generation.database.action",
            "none"
        );

        // Apply real migrations before creating EMF.
        // Then bootstrap and test entity/query behavior.
    }
}
```

This is an illustrative skeleton: imports, dependencies, container lifecycle, and migration setup must match exact versions. Some Testcontainers major versions rename modules/packages; pin and follow project version documentation.

### 27.1. Goals

Use real PostgreSQL instead of H2 to verify:

- SQL dialect.
- Sequences/`IDENTITY`.
- FK/UNIQUE/CHECK constraints.
- JSONB/native SQL if used.
- Transaction/locking behavior.
- Migrations.

### 27.2. Never Hard-Code Ports

Use `postgres.getJdbcUrl()` because host ports can be mapped dynamically.

### 27.3. Spring `@DataJpaTest`

With Spring, use `@DynamicPropertySource` or `@ServiceConnection` if supported by your version. Ensure `@DataJpaTest` does not unintentionally replace the container DataSource with an embedded DB.

### 27.4. Commit Visibility vs. Rollback Tests

`persist -> flush -> clear -> find` within the same transaction tests round-trips better than L1-only checks; however, to prove committed visibility, commit the first transaction and read from an independent EntityManager/transaction.

## 28. Enforcing Configuration via an Explicit Schema

Instead of arbitrarily drifting property files, define a **configuration contract**.

Example:

```text
orders.persistence.unit.name     = ordersPU
orders.database.url              = (required)
orders.database.username         = (required)
orders.database.password         = (secret)
orders.database.dialect          = detected/explicit policy
orders.transaction.mode          = resource-local or JTA
orders.schema.owner              = migrations
orders.schema.expected-version   = V42
orders.jpa.ddl-action            = none
orders.jdbc.batch-size           = environment-tuned
orders.pool.max-size             = capacity-tuned
orders.metrics.enabled           = policy
```

This is a **team-defined conceptual configuration schema**, not standard JPA or Spring property names.

### 28.1. Validate Configuration Early

- URL required.
- Valid username/password or workload identity.
- Pool max non-negative and within capacity guardrails.
- Env/prod forbids destructive DDL.
- PU name in allowlist.
- Supported provider/DBMS version.
- Compatible migration version.
- Tenant routing has no dangerous default tenant.

### 28.2. Use Typed Configuration

In Spring Boot, use `@ConfigurationProperties` with validation to manage application-level settings, mapping them to provider properties in one place. Avoid scattering `@Value("${...}")` inconsistently across the codebase.

### 28.3. Avoid Over-Engineering an Abstraction Layer

If an application has only one PU and one DBMS, clear configuration across a few files plus secret injection suffices. Introduce multi-provider adapter abstractions only when actually required.

## 29. Why Avoid "Environment Is Just a Profile Name" Configuration?

Profiles select defaults, but they do not solve:

- Secrets.
- DB privileges.
- Network isolation.
- Migration versions.
- Runtime DB identity.
- Pool capacity.
- Feature rollouts.
- Read replicas.
- Tenant routing.
- Production failover.

### 29.1. A Typical Deployment Mistake

```text
SPRING_PROFILES_ACTIVE=prod
ORDERS_DB_URL=jdbc:postgresql://staging-db/orders
```

Spring may still boot without additional checks. Logs saying "prod profile" do not guarantee the target database is prod.

### 29.2. Multi-Layer Guardrails

- Validate DB endpoints against an environment allowlist where appropriate.
- Runtime network segmentation.
- Separate cloud accounts/namespaces.
- Dedicated secret scopes.
- Startup metadata checks.
- Least-privilege DB roles.
- Fail readiness on incompatible migration versions.

### 29.3. Keep Production Endpoints Out of Source Code

Endpoints and secrets must come from deployment management, never embedded in `EntityManagerFactory` bootstrap code.

## 30. Connection Failures and Retry Policy

An application can fail bootstrap due to an unready DB, DNS, credentials, schema version, or pool saturation.

### 30.1. Distinguishing Failures

| Symptom | Likely Cause |
| --- | --- |
| Connection refused | Wrong host/port, network issue, DB down |
| Authentication failed | Wrong credential/role or secret rotation |
| Unknown database/schema | Wrong URL/schema or migrations |
| Relation does not exist | Migration unapplied or wrong `search_path` |
| Sequence does not exist | Generator mapping vs. migration mismatch |
| Permission denied | Runtime DB role missing grants |
| Schema validation failed | Incompatible mapping/schema |
| Timeout acquiring connection | Pool saturation/connection leak |
| Query timeout | SQL/lock/network/query policy |
| Transactions not rolling back | Transaction manager/DataSource mismatch |

### 30.2. Retries Must Be Bounded

A service may retry transient DB connections at startup with backoff and limits. Never retry endlessly on **wrong credentials** or **incompatible schema versions** and call it resilience.

### 30.3. Never Auto-Run Destructive Schema Fixes

When a table is missing or schemas mismatch, a production service must never switch itself to `create-drop` or `update` to "fix startup." Inspect the migration pipeline and deployment state.

### 30.4. Separating Readiness from Liveness

A temporarily unreachable database should make the service unready, without necessarily triggering endless process restarts if liveness remains healthy.

## 31. Migrating Providers or the Jakarta Namespace

Upgrading from the `javax.persistence.*` ecosystem to `jakarta.persistence.*` requires reviewing:

- Java imports and annotations.
- `persistence.xml` namespace/version.
- JDBC/JPA property prefixes.
- Entity listeners and converters.
- Validation API.
- Compatible Hibernate/EclipseLink versions.
- Spring Boot/framework versions.
- Bytecode enhancement tooling.
- Database schema migrations.
- SQL generation and dialect behavior.

### 31.1. More Than Renaming Packages

A provider major version can alter default type mappings, sequence behavior, generated SQL, cache handling, or query parsers.

### 31.2. Test on the Real DBMS

Compare identical migrations, data fixtures, and business queries before and after upgrading. Key tests:

- CRUD round-trips.
- Enum/UUID/JSON/timestamp mappings.
- Transactions/locking.
- Cascade/orphan removal.
- Generated IDs.
- Native SQL.
- Schema validation.
- SQL performance regressions.

### 31.3. Keep a Realistic Rollback Strategy

If new code requires a new schema, verify old code still runs against the expanded schema or ensure a safe executable deployment rollback path exists.

### 31.4. Never Mix Two Jakarta Persistence Versions in One Runtime

Dependency conflicts cause `ClassNotFoundException`, `NoSuchMethodError`, or provider bootstrap failures. Pin consistent BOMs/dependencies.

## 32. Staging vs. Production: Comparing Effective Configurations

Staging typically serves as the final gate before production yet can differ significantly.

### 32.1. Elements That Should Match When Needed

- JPA provider major/minor version.
- JDBC driver.
- DBMS engine/version.
- Migration state.
- Transaction manager.
- Entity scanning/naming.
- Cache mode (if features rely on it).
- Batch/fetch tuning (if performance testing relies on it).
- DB roles/RLS behavior.
- Representative pool/network characteristics.

### 32.2. Elements That Must Not Be Copied Verbatim

- Production credentials.
- Personally identifiable information.
- Production database endpoints.
- DBA privileges.
- Tokens/signing keys.
- Full production-sized pools if staging infrastructure cannot sustain them.

### 32.3. Document Reasons for Differences

Example:

```text
staging.pool.max=8
prod.pool.max=16
reason=staging only has 1 DB instance and reduced traffic
```

This is internal operational metadata, not standard JPA settings.

### 32.4. Testing Rollouts

Run canary/blue-green against a compatible schema, verifying readiness and endpoint correctness before shifting traffic. PU configuration must accommodate both application versions during the rollout window.

## 33. Database Migrations and Transaction Boundaries

Migrations can alter schemas while the application is running.

### 33.1. Do Not Run DDL on Every App Startup with Multiple Replicas

If 10 pods boot concurrently and alter the schema themselves, races, locks, or repeated migration attempts can occur. A dedicated migration job or a migration tool with proper locking/once-only policy is cleaner.

### 33.2. JDBC Connections Can Cache Prepared Statements

After schema changes, some drivers/DBMSs/pools require handling prepared statement caches and plan invalidation. Test behavior in staging for incompatible DDL changes.

### 33.3. Never Treat DDL Rollback as Simple

Some DDL/DBMS combinations do not support transactional rollback as expected. An applied migration may not be reversible without data loss.

### 33.4. Versioned Migrations Are Operational History

A release should know which schema version range it supports, not merely that "migrations ran recently."

## 34. DB Privilege Separation and Safe Deployment Diagram

```text
CI/CD pipeline
   |
   +--> migration job
   |      credentials = schema_migrator
   |      permissions = CREATE/ALTER as required
   |
   +--> deploy application
          credentials = orders_app
          permissions = scoped DML
          schema-generation = none
          readiness = schema version compatible
```

### 34.1. Why Separate Roles?

If the application is misconfigured with `hbm2ddl.auto=update`, a role lacking DDL privileges blocks schema-altering SQL. It also shrinks the blast radius if the runtime is compromised.

### 34.2. Watch Out for Missing Privileges

If the app needs to read sequences, execute procedures, or query views that the role lacks grants for, errors may surface only when those specific use cases run. Integration testing with a **runtime-like role** is very helpful.

### 34.3. RLS and Connection Pooling

When using PostgreSQL RLS via session/transaction variables, tenant context must come from trusted identity and be properly reset/scoped across pooled connections. Tests running as superuser bypass RLS and hide bugs.

### 34.4. Security and Consistency Go Beyond PU Config

Resource authorization, parameterized JPQL, DTO validation, transaction invariants, and DB constraints must still be engineered in the application and schema.

## 35. Read Replicas, Primary, and Topology

An application may use primary for writes and replicas for reads.

```text
Write transaction
      |
      v
Primary database
      |
      +---- asynchronous replication ----> Read replica
```

### 35.1. Does a PU Know How to Route Reads/Writes Automatically?

No standard JPA API mandates automatic read/write routing for every PU. Framework/provider/DataSource routing can achieve this when configured, though transaction and consistency semantics must be clear.

### 35.2. Read-Your-Writes

A write committed on primary may not appear on a replica yet due to replication lag. When business logic requires immediate visibility after writing, apply appropriate routing/consistency policies.

### 35.3. Transactions Across Multiple Databases

An `EntityManager` targeting a read replica does not share snapshots with a write transaction on primary. With multiple PUs, coordination and cache invalidation become even more critical.

### 35.4. Tests Need Matching Topology

A single PostgreSQL container does not test replication lag or failover. When features depend on topology, test in multi-instance environments or dedicated staging.

## 36. Operating Schema Compatibility During Deployment

A release should execute **preflight checks** before receiving traffic.

### 36.1. Basic Preflight Checks

- Correct environment.
- DB endpoint within expected boundary.
- Secrets/credentials injected.
- Compatible provider/JDBC driver.
- Connection opens with proper privileges.
- Migration version applied.
- Required tables/sequences/indexes/constraints present.
- Runtime schema create/drop disabled.
- Correct transaction manager.
- Safe cache/multi-tenant context.

### 36.2. Preflight Does Not Replace Integration Tests

Running `SELECT 1` proves DB reachability, not that `@ManyToOne` mappings or native JSONB queries work.

### 36.3. What If Preflight Fails?

Fail readiness/deployment explicitly, emit redacted diagnostics, and let the pipeline/operator fix the migration/config. Avoid auto-creating schemas outside policy.

### 36.4. Should Every Constraint Be Checked per Request?

No. Migration/schema tests and startup checks are better suited; the request path should focus on business operations and metrics.

## 37. Controlled Configuration Change Process

Not every configuration change is "lighter" than a code change.

### 37.1. Classifying Changes

| Category | Example | Risk |
| --- | --- | --- |
| Connection | DB URL, secrets, TLS | Connecting to wrong DB, downtime, credential leaks |
| Transaction | `RESOURCE_LOCAL` ↔ `JTA`, isolation | Inconsistent commits/rollbacks |
| Schema | DDL action, naming strategy | Data loss/schema drift |
| Performance | Pool, batching, fetch size | DB saturation/latency regression |
| Cache | Enabling L2/query cache | Stale data, memory, tenant leaks |
| Logging | SQL bind TRACE | PII exposure/overhead |
| Provider | Hibernate upgrade | SQL/mapping/semantics shifts |
| Multi-tenancy | Schema routing | Cross-tenant data access |

### 37.2. What a Change Should Include

- Rationale and expected effect.
- Setting owner.
- Baseline metrics.
- Change review.
- Test strategy.
- Deployment window/canary.
- Rollback plan.
- Post-deployment monitoring.
- Drift prevention across environments.

### 37.3. Avoid Changing Too Many Variables at Once

Upgrading Hibernate, resizing pools, enabling L2 cache, and running schema migrations in one release makes regressions hard to isolate. Separate changes by capability and risk.

### 37.4. Configuration Drift

If staging and prod diverge without controlled diffs, bugs appear in only one environment. Use IaC, GitOps, or a configuration system with auditing and policy-checked diffs.

## 38. Catching a Misconfiguration: Real-World Scenario

Suppose after deploy the application reports:

```text
ERROR: relation "purchase_orders" does not exist
```

Possible causes:

1. Migration has not run.
2. Connected to the wrong database.
3. Wrong `current_schema()`.
4. Different naming strategy.
5. Table created in another schema.
6. DB role lacks privileges and the error was translated unclearly.
7. New app code expects a table absent from the current migration version.
8. Tests used Hibernate `create` while production did not.

### 38.1. Investigation Order

**Step 1:** Verify effective profile, datasource, DB product/version, and schema (without logging secrets).

**Step 2:** Check migration history/version.

**Step 3:** Compare entity mappings against the actual schema.

**Step 4:** Inspect DDL actions and unexpected Hibernate-specific overrides.

**Step 5:** Check runtime DB role permissions.

**Step 6:** Run integration tests against a container DB with identical migration versions applied.

**Step 7:** Ship a migration/config fix via controlled deployment.

### 38.2. Never "Fix" by Enabling `hbm2ddl.auto=update` in Prod

Doing so may keep one environment running temporarily while hiding migration pipeline gaps and introducing unreviewed schema edits.

### 38.3. Document the Incident

Afterward, add a corresponding test/guardrail—such as a startup schema version check, CI migration test, or production DDL prevention policy.

## 39. Anti-Pattern Example: Hard-Coded Configuration

```java
public final class BadPersistenceConfig {

    public static EntityManagerFactory emf() {
        Map<String, Object> props = new HashMap<>();

        props.put(
            "jakarta.persistence.jdbc.url",
            "jdbc:postgresql://prod-db:5432/orders"
        );
        props.put(
            "jakarta.persistence.jdbc.user",
            "admin"
        );
        props.put(
            "jakarta.persistence.jdbc.password",
            "hardcoded-secret"
        );
        props.put(
            "hibernate.hbm2ddl.auto",
            "update"
        );

        return Persistence.createEntityManagerFactory(
            "ordersPU",
            props
        );
    }
}
```

This is an illustrative **anti-pattern**, not a recommended configuration.

### 39.1. Problems

- Source contains production endpoint.
- Hard-coded secret.
- Uses admin account.
- Auto-alters schema.
- No profile separation.
- No DB identity validation.
- No fail-fast on missing config.
- Tests may accidentally connect to production.

### 39.2. How to Fix It

- Obtain JDBC URL and credentials from runtime secret/config sources.
- Use a least-privilege account.
- Forbid runtime schema mutation.
- Run migrations separately.
- Test against real DBMS/schema in containers.
- Add startup checks and redacted effective-config diagnostics.

## 40. Good Separation of Responsibilities Between Code and Deployment

```text
Source repository:
  entity mapping
  repository code
  persistence unit logical name
  default-safe JPA configuration
  versioned migrations
  config validation rules
  tests

Build artifact:
  application classes + provider + JDBC driver
  no production secrets
  no production hard-coded DB URL

Deployment environment:
  environment name
  DB endpoint
  runtime identity / secret references
  pool settings
  feature flags
  observability config

Migration pipeline:
  schema identity
  privileged migrator role
  Flyway/Liquibase migrations
  schema version checkpoint

Running application:
  least-privileged runtime role
  schema generation disabled
  readiness checks
  JPA EntityManagerFactory
  controlled transaction lifecycle
```

### 40.1. Why One Artifact for Many Environments Helps

Reduces the risk of "testing one code artifact and deploying another." Environment differences live visibly in configuration, not hidden source branches.

### 40.2. Are Separate Artifacts Ever Needed?

Yes—for instance, differing builds for platform/native dependencies or compliance policies. Still, distinguish artifact-level requirements from embedding secrets/environment configs in bytecode.

### 40.3. Avoid Changing Entity Mappings Across Environments

Having different `@Column` definitions for staging vs. prod means staging tests fail to verify production behavior. If DBMS differences are unavoidable, maintain explicit compatibility matrices/tests.

## 41. Practice Exercises

### Exercise 1 — Persistence Unit Name

Dev uses `ordersPU-dev`, staging `ordersPU-stage`, prod `ordersPU-prod`, even though entity classes are identical.

**Hint:** Consider one logical PU `ordersPU` with runtime datasource/config differences. Avoid embedding environments in PU names without architectural need.

### Exercise 2 — Secrets in `persistence.xml`

A `persistence.xml` file contains the production password.

**Answer:** Unacceptable. Separate secret injection and never commit credentials.

### Exercise 3 — Missing JDBC URL

Prod lacks `ORDERS_DB_URL` and the app falls back to local H2.

**Answer:** Violates fail-closed behavior. Production must fail fast, never silently switch databases.

### Exercise 4 — JTA and `EntityTransaction`

An app runs a JTA PU yet code calls `em.getTransaction().begin()`.

**Answer:** Wrong transaction model. Use appropriate container/JTA transaction boundaries instead of resource-local `EntityTransaction`.

### Exercise 5 — Spring `@Transactional`

A service uses `@Transactional`. The team concludes the PU must be `transaction-type=JTA`.

**Answer:** Incorrect. Spring supports multiple transaction managers, including local JPA transaction managers.

### Exercise 6 — Migrations

CI runs Flyway migrations while production enables Hibernate `hbm2ddl.auto=update`.

**Answer:** Dual schema ownership causes drift. Disable ORM automatic schema updates in production.

### Exercise 7 — Hibernate `validate`

The team enables `hibernate.hbm2ddl.auto=validate` and claims all FKs and indexes are verified.

**Answer:** Insufficient. Validation checks only part of the schema; migration and constraint tests are still needed.

### Exercise 8 — Pool Capacity

10 pods × 30 max connections, DB max 200 connections.

**Answer:** Capacity risks exceeding DB limits even before counting other clients. Tune pool/instance counts or DB capacity and monitor workloads.

### Exercise 9 — H2 vs. PostgreSQL

Tests run on H2 while production uses PostgreSQL JSONB.

**Answer:** Use a PostgreSQL container for JSONB/dialect testing.

### Exercise 10 — Schema Mismatch

Production app reports missing table even though CI build passed.

**Hint:** Check DB identity, `search_path`/schema, migrations, naming strategy, and runtime privileges.

### Exercise 11 — Logging

Prod enables `org.hibernate.orm.jdbc.bind=TRACE` on customer data.

**Answer:** Risks PII/credential exposure and overhead. Disable by default; use redaction/sampling/debug policies.

### Exercise 12 — L2 Cache

Integration test `flush/clear/find` passes without emitting a `SELECT`.

**Answer:** L2 cache may be serving the read. Disable/bypass it if the goal is verifying a database read.

### Exercise 13 — Rotation

Secret manager rotates the DB password, yet the pool still holds old connections.

**Answer:** Rotation requires a plan to refresh/recreate connections, not just updating a secret file.

### Exercise 14 — Runtime Role

The `orders-api` app holds `DROP TABLE` privileges.

**Answer:** Restrict to least privilege; separate the migrator role.

### Exercise 15 — Rolling Deploy

A new release renames a column directly, causing SQL errors on older pods.

**Answer:** Use expand-and-contract, keeping the schema compatible across the transition/rollback window.

### Exercise 16 — Read Replica

A write on primary followed immediately by a replica read returns stale data.

**Answer:** Likely replication lag; routing and consistency policies must be explicitly defined.

### Exercise 17 — Multi-PU Transaction

A service uses `ordersPU` and `analyticsPU`, each `RESOURCE_LOCAL`, and expects atomic commits.

**Answer:** Distributed atomic transactions are not automatic. Design JTA/XA or outbox/saga per requirements.

### Exercise 18 — Misrouted Tenant

A Tenant-A query runs on a connection carrying Tenant-B's schema context.

**Answer:** Require a trusted tenant resolver and reset/scope pooled connection state; test cross-tenant isolation.

### Exercise 19 — Config Precedence

`application-prod.yml` sets `ddl-auto=none`, yet a runtime env variable overrides it to `update`.

**Answer:** Effective configuration is the real source of truth; enforce guardrails/validation and limit DDL privileges.

### Exercise 20 — Schema Rollback

A migration dropped a column and the team wants to roll back to the old app.

**Answer:** Rollback may fail if the old app needs that column. Design backward-compatible expand/contract beforehand.

### Exercise 21 — Provider Upgrade

Upgrading Hibernate major version yields unexpected sequence IDs.

**Hint:** Compare ID generators, schema sequence allocation, SQL behavior, provider docs, and integration tests on the target DBMS.

### Exercise 22 — Migrations Tested Only from Empty DB

New schema migration passes on a blank DB while production holds legacy rows.

**Answer:** Add migration upgrade tests with historical fixtures and backfills.

### Exercise 23 — Health Check

A service restarts endlessly during a temporary DB outage despite a healthy process.

**Hint:** Separate DB-dependent readiness from process-dependent liveness per deployment policy.

### Exercise 24 — Staging Data

The team clones a production DB full of PII into a local staging container.

**Answer:** Do not do this. Use synthetic/anonymized fixtures with access/retention controls.

### Exercise 25 — Multi-Environment Artifact

The team builds separate source branches just to swap JDBC URLs.

**Answer:** Keep the artifact identical and inject URLs/secrets per deployment; only build separately when platform-specific artifacts are genuinely required.

## 42. Self-Check Questions

**1. What types of configuration does a persistence unit hold?**

Entity/mapping sets, provider, transaction type, connection details, and JPA/provider properties.

**2. Must a persistence unit name include the environment name?**

Not required; a stable logical name is usually easier to operate.

**3. Why avoid putting production passwords in `persistence.xml`?**

Because the file is typically packaged and version-controlled, risking secret leaks.

**4. What Java SE API bootstraps a PU?**

`Persistence.createEntityManagerFactory(...)`.

**5. Can JDBC properties be overridden at bootstrap?**

Yes, via the properties map in Java SE bootstrap; verify overall behavior against runtime/provider precedence.

**6. How does `RESOURCE_LOCAL` differ from `JTA`?**

`RESOURCE_LOCAL` uses application-managed `EntityTransaction`; `JTA` uses transaction manager/container coordination.

**7. Does Spring `@Transactional` always mean JTA?**

No.

**8. How does a JTA DataSource differ from a non-JTA DataSource?**

They differ in enlistment/transaction integration according to the runtime.

**9. Should an `EntityManagerFactory` be created per request?**

Usually no; create it once for the application lifecycle.

**10. Is `EntityManager` thread-safe as a shared singleton?**

No, it should not be shared concurrently as a singleton.

**11. Which configurations must vary by environment?**

At minimum connection endpoints, credentials/identities, secrets, and pool/caching/logging strategies as needed.

**12. Which configurations should stay stable per release?**

Entity mappings, provider version, schema contract, ID strategy, and settings affecting correctness.

**13. How do migrations differ from schema generation?**

Migrations manage versioned schema evolution and rollouts; schema generation does not replace this entire workflow.

**14. Should production use `drop-and-create`?**

No on databases with data to preserve; it is a destructive schema action.

**15. Is Hibernate `ddl-auto=validate` part of standard Jakarta Persistence?**

No.

**16. Is Hibernate `jdbc.batch_size` part of standard JPA?**

No.

**17. Is Spring `datasource.url` part of standard JPA?**

No, it is a Spring property.

**18. Why does effective config matter more than reading YAML alone?**

Because env vars, CLI flags, config servers, or framework precedence can override it.

**19. Why never put a production URL as a default fallback?**

Because a missing variable could silently connect to production.

**20. Why should runtime accounts lack DDL privileges?**

To limit the blast radius of config bugs/compromises and separate migration responsibilities.

**21. Are Flyway/Liquibase part of the JPA API?**

No.

**22. Can staging completely replace production verification?**

No, when data volume, topology, configs, or traffic differ.

**23. Why use Testcontainers?**

To verify JPA against the real DBMS engine in an isolated test environment.

**24. How do L1 and L2 caches affect tests?**

They can mask SQL reads and alter results/latency; control them when verifying DB reads.

**25. What guides pool `max-size` selection?**

Workload, instance count, DB connection limits, and performance measurements.

**26. Why is SQL bind `TRACE` dangerous in production?**

It can log PII/secrets and introduce performance overhead.

**27. Do multiple PUs automatically share atomic transactions?**

No.

**28. What risk comes from changing Hibernate physical naming strategies per profile?**

It can generate different SQL table/column mappings across environments.

**29. Do read replicas always reflect just-committed changes?**

No, if asynchronous replication introduces lag.

**30. Why must migrations be backward-compatible during rolling deploys?**

Because old and new apps run concurrently during the transition window.

**31. Does rolling back the app automatically roll back DDL?**

No.

**32. How can RLS tenant context leak?**

Stale session variables/schema context left on pooled connections if not reset/scoped properly.

**33. How does testing with a runtime-like role help?**

It catches missing grants or RLS bypasses that differ from production behavior.

**34. On a startup schema mismatch, should Hibernate `update` be enabled to fix it?**

No in production migration workflows; investigate root cause and ship a migration/config fix.

**35. What is the core principle of managing PUs across environments?**

Maintain a clear contract, inject per-environment configuration, protect secrets, forbid unintended DDL, test effective runtime behavior, and govern schemas via controlled migrations.

## 43. End-to-End Scenario: Deploying `orders-service` from Local to Production

Suppose the Orders application uses Hibernate/JPA and PostgreSQL across dev, CI, staging, and production.

### 43.1. Local Stage

Developers run local PostgreSQL or a disposable container.

```text
ordersPU
  ->
ORDERS_DB_URL=jdbc:postgresql://localhost:5432/orders_dev
  ->
Developer database
```

Entities and migrations match the repository. Developers may enable SQL DEBUG on synthetic data with a small pool, never embedding production secrets.

### 43.2. CI Stage

Pipeline:

```text
Compile
   |
   v
Start PostgreSQL Testcontainers
   |
   v
Run Flyway/Liquibase migrations
   |
   v
Create ordersPU
   |
   v
JPA mapping + FK/UNIQUE/transaction tests
   |
   v
Migration upgrade fixtures tests
   |
   v
Build immutable artifact
```

CI connects to the container DB via its dynamically mapped URL, independent of any developer workstation database.

### 43.3. Staging Stage

Deploy the immutable artifact with staging DB URL/credentials. Verify:

- Migration version.
- Provider/driver version.
- Transaction mode.
- Pool behavior.
- RLS/tenant isolation if used.
- Critical endpoints.
- Rollout/rollback compatibility.
- Error handling and metrics.

### 43.4. Production Stage

A migration job with a privileged role runs reviewed migrations prior to rollout. The application uses a low-privilege role, DDL off, startup validation verifying schema/version, and then serves traffic.

### 43.5. Suppose Production Fails Due to a Missing Sequence

Startup/first persist reports:

```text
relation "product_id_seq" does not exist
```

The team must verify:

1. Are we connected to the right production database/schema?
2. Does `@SequenceGenerator(sequenceName="...")` match the migration?
3. Did the migration run?
4. Does the runtime role have permission on the sequence?
5. Did the schema `search_path` change?
6. Did a config override or provider upgrade interfere?

**Do not** switch `ddl-auto=update` to let the ORM auto-create the sequence while bypassing migration history.

### 43.6. After Fixing

Add an integration test covering migrations + ID generation plus relevant preflight checks. Future releases will then prove the contract on the target DBMS rather than merely "working locally."

## 44. Final Practical Rules

1. **Use a stable logical persistence unit name** when environments differ only in connection/runtime config.
2. **Distinguish JPA standard properties, provider extensions, and framework properties.**
3. **Keep secrets and DB endpoints out of source and build artifacts.**
4. **Fail fast when required production config is missing**; never fall back dangerously.
5. **Choose `RESOURCE_LOCAL` or `JTA` intentionally** without mixing transaction APIs arbitrarily.
6. **Manage `EntityManagerFactory`/`EntityManager` lifecycles** properly for the runtime.
7. **Maintain a single schema owner in production**, favoring versioned migrations.
8. **Disable runtime schema generation/destructive updates in production** and use roles without unnecessary DDL grants.
9. **Run migrations and JPA tests on the real DBMS** when behavioral equivalence matters.
10. **Control caches, dialects, naming strategies, and ID generation** to prevent drift.
11. **Size pools across all instances and DB capacity**, not a single JVM.
12. **Avoid unguarded raw SQL bind logging** on sensitive data.
13. **Verify effective configuration and DB identity at startup** with redacted diagnostics.
14. **Design expand-and-contract schema migrations** when old/new app versions overlap.
15. **Code rollback does not replace a schema rollback plan.**
16. **Separate migration roles and runtime roles**, secrets, and networks per environment.
17. **Test multi-PU and multi-tenant routing** instead of assuming transaction/cache isolation.
18. **Separate readiness from liveness** and categorize connection/schema errors clearly.
19. **Watch for regressions after provider/version upgrades or config tuning.**
20. **Every critical config change needs review, testing, rollout, and rollback plans.**

## 45. Conclusion

Managing persistence unit configuration across environments is not merely swapping `jdbc.url` from localhost to a production hostname. It is the discipline of maintaining **one consistent persistence contract** while deliberately adapting connections, identities, transaction models, schema ownership, caching, performance tuning, and observability per environment.

A reliably operable design generally exhibits these traits:

- Source and artifacts contain no production secrets.
- PU names, entity mappings, and schema contracts are consistent.
- JDBC endpoints, users, and secrets are injected by deployment.
- `RESOURCE_LOCAL`/`JTA` transactions match the runtime without mixed semantics.
- Production runtime never auto-creates/alters/drops schemas; the migration pipeline owns history and privileges.
- Tests use the target DBMS when verifying dialects, types, FK/UNIQUE constraints, sequences, transactions, and native SQL.
- Staging/production differences are justified; effective config is verified rather than trusting YAML files alone.
- Rolling deploys enforce compatibility windows and safe application rollback paths.
- Connection pools, caches, SQL logs, and provider settings have baselines, guardrails, and monitoring.
- Multi-PU/multi-tenant flows are tested to avoid misrouted connections or leaked data.

The ultimate objective is enabling **the same JPA application to be deployed and migrated under strict control**: every environment receives the right database and privileges, adheres to the same schema contract, fails clearly on misconfiguration, and never endangers live data because of an accidental property change.
