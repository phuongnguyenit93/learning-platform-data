# DynamicPropertySource with Containers

## 1. The Problem: Once the Container Starts, Where Does Spring Connect?

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify Spring Modulith architectural boundaries using `ApplicationModules` and inter-module dependency rules; and practice `@ApplicationModuleTest`, event testing, database testing, integration, and CI quality gates to prevent dependency errors and regressions.

In the **Testcontainers** chapter, the topic **"DynamicPropertySource with Containers"** solves a very concrete problem:

> Testcontainers assigns host, mapped port, JDBC URL, or bootstrap servers **dynamically**. How do we feed those values into the Spring `Environment` **before** Spring constructs `DataSource`, Kafka producers, or other infrastructure-dependent beans?

For example, a PostgreSQL container may listen on host `localhost` with mapped port `53417` in one test run and `62108` in another. If a test hardcodes `jdbc:postgresql://localhost:5432/shipping_test`, it may accidentally hit a locally installed database or fail in CI.

Spring TestContext provides:

- `@DynamicPropertySource`: declares a **`static` method** on the test class to contribute dynamic properties.
- `DynamicPropertyRegistry`: registers `property name → Supplier` pairs.
- `Supplier`: reads the live value from the container, such as `postgres::getJdbcUrl`, when Spring resolves the property.
- `@ApplicationModuleTest`: limits the Spring bean scope to the **target module**, completely independent of whether properties come from Testcontainers.

**Key point:** `@DynamicPropertySource` does not start containers and does not alter application module boundaries. It simply lets **Spring read the right connection settings** from infrastructure managed by another lifecycle.

## 2. Lifecycle of Container, Dynamic Properties, and Spring Context

```mermaid
sequenceDiagram
    participant J as JUnit 5 / Testcontainers
    participant P as PostgreSQLContainer
    participant R as DynamicPropertyRegistry
    participant S as Spring TestContext
    participant D as DataSource / Flyway
    participant T as @ApplicationModuleTest

    J->>P: Start static @Container
    S->>R: Invoke static @DynamicPropertySource
    R-->>S: Register Suppliers for url/user/pass
    S->>R: Resolve spring.datasource.url
    R->>P: getJdbcUrl() when property is read
    P-->>S: JDBC URL with dynamic mapped port
    S->>D: Create DataSource and run migrations
    S->>T: Inject repository and Scenario
    T->>D: Query / verify transaction
    Note over J,S: Container and context have distinct lifecycles
```

The diagram depicts logical relationships, **not a strict internal callback ordering** between JUnit and Spring. What matters is that the container must **already be started before the Supplier needs to call** `getJdbcUrl()`, and dependent beans must consume the registered properties.

### Three Distinct Responsibilities

| Component | Responsibility | What It Does Not Do |
| --- | --- | --- |
| `@Testcontainers` + `@Container` | JUnit extension managing container start/stop | Does not populate JDBC URL into `Environment` without an integration mechanism |
| `@DynamicPropertySource` | Registers dynamic properties for Spring TestContext | Does not start/stop containers, does not create tables |
| `@ApplicationModuleTest` | Bootstraps target module and beans within declared scope | Does not create Docker containers or boot every module in the app |

If a test uses a **Spring-managed container** with `@Bean` instead of the JUnit extension, lifecycle shifts to Spring; in that case you can use `@ServiceConnection` or `DynamicPropertyRegistrar`. These options are compared in Sections 12–13.

## 3. Exact Signature of `@DynamicPropertySource`

Spring Framework requires the annotated method to:

1. Be a **`static`** method.
2. Accept **exactly one parameter** of type `DynamicPropertyRegistry`.
3. Call `registry.add(name, supplier)` to register values.
4. Reside in the test class or be inherited via standard TestContext mechanisms.

Minimal example:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Here `postgres` must be a `static` field referencing an already-managed/started container. This snippet belongs **inside a test class**, not as a standalone method.

### When Is the `Supplier` Invoked?

`DynamicPropertyRegistry.add(String, Supplier<Object>)` takes a supplier whose value is retrieved **when the property is resolved**. Therefore write:

```java
registry.add("spring.datasource.url", postgres::getJdbcUrl);
```

or:

```java
registry.add("spring.datasource.url",
        () -> postgres.getJdbcUrl());
```

Do not write:

```java
// WRONG: add requires a Supplier, not an immediate String.
registry.add("spring.datasource.url", postgres.getJdbcUrl());
```

Also avoid turning the supplier into a place to **execute business logic** or spawn a new container every time the property is read:

```java
// DESIGN BUG: each resolution could start another resource.
registry.add("spring.datasource.url", () -> {
    var db = new PostgreSQLContainer("postgres:17-alpine");
    db.start();
    return db.getJdbcUrl();
});
```

The supplier should only **read the endpoint** of the container the test already owns. `@DynamicPropertySource` itself is not a container factory.

## 4. Preparing Consistent Dependencies

The main examples use **Testcontainers Java 2.x**, Java 17+, and real PostgreSQL to verify the `shipping` module. Spring Boot, Spring Modulith, and Testcontainers versions must be managed consistently by your project's BOM/build tool.

### Maven (Relevant Dependencies)

```xml
<!-- Database driver / JDBC -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Spring/JUnit + Spring Modulith -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<!-- Testcontainers Java 2.x: PostgreSQL + JUnit 5 extension -->
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

**`@DynamicPropertySource` does not require `spring-boot-testcontainers`**. The `spring-boot-testcontainers` module is needed when using Spring Boot features like `@ServiceConnection`; pure `@DynamicPropertySource` tests with the JUnit extension only need Spring Test and the appropriate Testcontainers dependencies.

If the project uses Flyway/Liquibase, include the matching migration dependencies and configuration so the schema is created before repository tests run.

### Gradle Groovy DSL

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.testcontainers:testcontainers-postgresql'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'
}
```

This is a reference dependency snippet, not a full build file; the project's Gradle plugins/BOM must still supply compatible versions.

### Testcontainers Java 1.x vs. 2.x

| Component | 1.x | 2.x in This Lesson |
| --- | --- | --- |
| PostgreSQL artifact | `org.testcontainers:postgresql` | `org.testcontainers:testcontainers-postgresql` |
| PostgreSQL import | `org.testcontainers.containers.PostgreSQLContainer` | `org.testcontainers.postgresql.PostgreSQLContainer` |
| Common type | `PostgreSQLContainer<?>` | `PostgreSQLContainer` |
| JUnit Jupiter artifact | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |

Do not paste 1.x imports into code using 2.x artifacts and conclude `@DynamicPropertySource` is broken: that is a dependency/import error occurring **before** Spring reads any properties.

## 5. Complete Pattern: `@Testcontainers` + `@DynamicPropertySource`

The `com.acme.shipping` module uses a real PostgreSQL container. Place the test class inside the target module's package.

File `src/test/java/com/acme/shipping/ShippingDatabaseConnectionTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Testcontainers
@ApplicationModuleTest
class ShippingDatabaseConnectionTests {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("shipping_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired DataSource dataSource;

    @Test
    void usesPostgresFromTheContainer() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData().getDatabaseProductName())
                    .isEqualTo("PostgreSQL");
            assertThat(connection.isValid(2)).isTrue();
        }
    }
}
```

**Layer-by-layer explanation:**

- `@Testcontainers` registers Testcontainers' JUnit Jupiter extension.
- `@Container static PostgreSQLContainer` creates an instance managed **within the test class scope**; the JUnit extension starts/stops it along the class lifecycle.
- `@DynamicPropertySource` supplies three properties for Spring Boot datasource auto-configuration.
- `@ApplicationModuleTest` bootstraps only the Spring beans inside the **shipping module** (default `STANDALONE`), even though PostgreSQL serves the whole application in production.
- `DataSource` is built by Spring from the JDBC driver and the dynamic properties.
- `getDatabaseProductName()` confirms the repository did not accidentally connect to H2 or a pre-installed local PostgreSQL instance.

**Not yet proven:** that migrations created tables, domain queries work, event listeners ran, or transactions committed. This test only verifies **initial connectivity**. Subsequent sections add repository and Scenario checks.

### Why Avoid Hardcoding the Port?

`getJdbcUrl()` includes the container's dynamic mapped host/port. Never write:

```properties
# Anti-pattern when the goal is connecting to a Testcontainer:
spring.datasource.url=jdbc:postgresql://localhost:5432/shipping_test
```

Port `5432` on the host may already be occupied by another PostgreSQL instance. Testcontainers maps **container port 5432** to an ephemeral host port. To obtain the exact endpoint, use `postgres::getJdbcUrl`.

## 6. Why Must All Three Properties Be Registered Together?

Spring Boot needs complete connection details for a `DataSource`. For a PostgreSQL container, the baseline properties are:

| Property | Dynamic Value | Role |
| --- | --- | --- |
| `spring.datasource.url` | `postgres::getJdbcUrl` | Host, mapped port, database name. |
| `spring.datasource.username` | `postgres::getUsername` | Account inside the container. |
| `spring.datasource.password` | `postgres::getPassword` | Test password. |

Registering only the URL while letting username/password come from a production profile can cause authentication failures or—worse—unintended credential usage.

You may register additional **genuinely needed** properties such as a custom schema:

```java
registry.add("app.shipping.schema", () -> "shipping_test_schema");
```

However, this is an **application-defined custom property**. Spring Boot will not automatically apply `app.shipping.schema` to `DataSource` unless your project's code/config reads it.

**Security:** `test/test` is purely for ephemeral test containers. Never put production credentials into Git, test logs, or debug tool arguments.

## 7. `@DynamicPropertySource` Takes Precedence Over Property Files

Spring Framework specifies that dynamic properties have **higher precedence** than sources such as:

- `@TestPropertySource`;
- OS environment variables;
- Java system properties;
- `@PropertySource` and most standard declared property sources.

For example:

```properties
# application-test.properties:
spring.datasource.url=jdbc:postgresql://localhost:5432/some_database
```

When `@DynamicPropertySource` adds `spring.datasource.url`, the Spring `Environment` in tests resolves the **dynamic value** by precedence rules instead of the URL in the file above.

### Why Can It Still Connect to the Wrong DB Even with the Right Dynamic Property?

Because another mechanism exists: Spring Boot `@ServiceConnection` produces `ConnectionDetails`, and **connection details take precedence over connection-related properties** for auto-configurations that support them.

If you accidentally wire both paths for the same datasource:

```java
@Container
@ServiceConnection
static PostgreSQLContainer postgres = ...;

// And also add:
@DynamicPropertySource
static void db(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", otherPostgres::getJdbcUrl);
}
```

then `DataSource` may use **`postgres`'s connection details** rather than `otherPostgres`'s URL. Reading `Environment.getProperty("spring.datasource.url")` is therefore insufficient to prove which server `DataSource` actually talks to.

**Recommendation:** choose **one** primary wiring strategy per service—either `@ServiceConnection` or `@DynamicPropertySource`. When you must combine them to supply **other custom properties**, avoid duplicating the same endpoint and check actual JDBC metadata.

## 8. Initializing the Schema with Real Migrations

A fresh container normally lacks business tables. With Spring Boot and Flyway/Liquibase properly configured, your application's migrations run against the `DataSource` supplied by dynamic properties.

Illustrative migration example:

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    carrier VARCHAR(32) NOT NULL
);
```

You can use Flyway file `db/migration/V1__create_shipments.sql` **if** version 1 is unused; in a real repository, pick a version fitting your existing migration history.

**Three things to verify:**

1. Spring Boot connects to the right PostgreSQL container **before Flyway runs**.
2. Migrations create tables in the schema the real repository queries (e.g., `public`).
3. Module test scope does not automatically slice Flyway migrations by Java package. If production uses shared migrations, the test may need to run shared migrations.

If your goal is testing PostgreSQL dialect behavior, avoid substituting H2 just to speed up the suite. SQL like `ON CONFLICT`, unique constraints, and transaction isolation behave differently across engines.

## 9. JDBC Repository: State for `Scenario` to Observe

Define the public event from the `order` module:

`src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

Here `OrderPaid` lives in the `order` module's root package, its default public API in Spring Modulith. The shipping module should consume the **public event contract**, never importing `com.acme.order.internal.*` classes.

Shipping repository:

`src/main/java/com/acme/shipping/ShipmentRepository.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShipmentRepository {

    private final JdbcTemplate jdbc;

    ShipmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void upsertReady(UUID orderId) {
        jdbc.update("""
                INSERT INTO shipments(order_id, status, carrier)
                VALUES (?, 'READY', 'STANDARD')
                ON CONFLICT (order_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    carrier = EXCLUDED.carrier
                """, orderId);
    }

    Optional<String> statusOf(UUID orderId) {
        List<String> values = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, rowNum) -> rs.getString(1),
                orderId);

        return values.stream().findFirst();
    }

    int countByOrderId(UUID orderId) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM shipments WHERE order_id = ?",
                Integer.class,
                orderId);
        return count == null ? 0 : count;
    }

    void deleteByOrderId(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

**Relevance to `@DynamicPropertySource`:** `JdbcTemplate` depends on `DataSource`; `DataSource` reads URL/credentials from dynamic properties; the repository never needs to know which host/port the container uses.

`upsertReady(...)` verifies PostgreSQL syntax and provides idempotency at the **single-row-per-`order_id`** level. It does not automatically make other side effects exactly-once.

## 10. Async Listener Inside the Target Module

`src/main/java/com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShipmentRepository shipments;

    ShippingHandler(ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipments.upsertReady(event.orderId());
    }
}
```

`@ApplicationModuleListener` combines Spring event handling **after commit**, running asynchronously in a new transaction (`REQUIRES_NEW`).

A real database container verifies:

- The listener can open a transaction and write via JDBC;
- PostgreSQL executes `ON CONFLICT` properly;
- After commit, the test reads the state from another transaction;
- Committed data must be cleaned up for subsequent tests.

**A successfully started container does not prove the listener is in the Spring context.** `@ApplicationModuleTest` defaults to booting only the module containing the test class. Place the test in `com.acme.shipping` so the shipping listener is bootstrapped, or explicitly widen the mode.

## 11. Complete Module Test Example: Dynamic Properties + Scenario + DB

Using the same container setup as Section 5, while verifying the full flow `OrderPaid → ShippingHandler → PostgreSQL`:

`src/test/java/com/acme/shipping/ShippingDynamicPropertyTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Testcontainers
@ApplicationModuleTest
class ShippingDynamicPropertyTests {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("shipping_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void persistsReadyShipmentAfterEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        // GIVEN: Do not rely on state from other tests.
        assertThat(shipments.statusOf(orderId)).isEmpty();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.deleteByOrderId(orderId)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> shipments.statusOf(orderId),
                        status -> status.filter("READY"::equals)
                                .isPresent())
                .andVerify(status -> {
                    assertThat(status).contains("READY");
                    assertThat(shipments.countByOrderId(orderId))
                            .isEqualTo(1);
                });
    }
}
```

### Exact Breakdown of What This Test Proves

- **Given:** generates a random `orderId`, independent of prior tests.
- **Container:** JUnit starts real PostgreSQL.
- **Dynamic properties:** Spring datasource fetches the JDBC URL and credentials from the running container.
- **Stimulus:** `Scenario.publish(...)` dispatches `OrderPaid` in a new transaction so the transactional listener triggers.
- **Processing:** `ShippingHandler` receives the event after commit and writes to the DB in its own transaction.
- **Wait:** the supplier polls the repository until `status == READY`.
- **Verify:** asserts state and row count for that exact `orderId`.
- **Cleanup:** `andCleanup(...)` deletes the committed row in a separate transaction.

**Do not use `Thread.sleep(...)`.** The 8-second timeout is only an illustrative wait limit, not a mandatory test sleep or production SLA.

**Execution prerequisites:** the project must have a Spring Boot application, the shipping module, the PostgreSQL driver, datasource and transaction manager, migrations/schema, matching dependencies, and a Docker-compatible runtime. This is a reference example; the Worker did not execute Gradle/Maven during the STEP 4 content-authoring phase.

### When You Need to Check an Event Instead of the DB

If the contract is that the module emits `ShipmentPrepared(orderId)`, you can write:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(ShipmentPrepared.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArriveAndVerify(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
```

`ShipmentPrepared` is an **application-defined** event (not yet emitted by the listener in Section 10). This snippet only runs once the project implements the outgoing event contract. Observing an event **does not automatically prove the database committed**—which is why the DB test above uses a state predicate.

## 12. `@DynamicPropertySource` vs. `@ServiceConnection`

Modern Spring Boot supports `@ServiceConnection` to auto-generate connection details for recognized containers, and allows managing containers as Spring beans. This is an **alternative** to `@DynamicPropertySource`.

| Criterion | `@DynamicPropertySource` | `@ServiceConnection` |
| --- | --- | --- |
| Configuration style | Manually register property names and suppliers | Boot auto-creates `ConnectionDetails` when recognizing the container |
| Flexibility | High: supports custom properties, hosts/ports, multiple targets | Great for Boot-supported services |
| Boilerplate | Needs URL, username, password (or other endpoints) | Usually less |
| Where used | Spring TestContext; fits JUnit-managed/externally-managed containers | Spring Boot test integration |
| Extra dependency | Does not require `spring-boot-testcontainers` for this annotation alone | Requires `spring-boot-testcontainers` |
| Container lifecycle | **Not managed**; depends on JUnit/manual lifecycle | Also does not govern lifecycle if placed only on a field; a Spring-managed bean ties container to context |
| Misconfiguration risk | Wrong property names or credentials | Connection details may override connection-related properties |

### `@ServiceConnection` Option with a Container Bean

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test");
    }
}
```

Import into the module test:

```java
@ApplicationModuleTest
@Import(ShippingPostgresConfig.class)
class ShippingWithServiceConnectionTests {
    // DataSource is configured by Boot from connection details.
}
```

`@Import` is a Spring annotation; the test must import the corresponding Java types. This is an **alternative pattern** to the `@DynamicPropertySource` setup in Sections 5 and 11—do not enable both for the same datasource without a clear reason.

**Why is a Spring-managed bean often better across multiple test classes?** The container lives with the `ApplicationContext`, so when Spring caches the context across test classes, the container stays alive as long as that context needs connections.

## 13. `DynamicPropertyRegistrar`: Dynamic Values Drawn from Spring Beans

Since **Spring Framework 6.2**, alongside static `@DynamicPropertySource`, there is `DynamicPropertyRegistrar`. It is a bean inside the Spring context that can inject Spring-managed container beans to contribute custom properties.

This approach is helpful when:

- The container is declared via `@Bean`;
- Custom application properties need dynamic values;
- A service lacks a built-in service connection;
- You want the container and Spring context lifecycles managed together.

Example **not using `@ServiceConnection` for the datasource**, instead registering manually via a registrar:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.DynamicPropertyRegistrar;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingRegistrarTestConfig {

    @Bean
    PostgreSQLContainer postgresForTests() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }

    @Bean
    DynamicPropertyRegistrar postgresProperties(
            PostgreSQLContainer postgresForTests) {

        return registry -> {
            registry.add(
                    "spring.datasource.url",
                    postgresForTests::getJdbcUrl);
            registry.add(
                    "spring.datasource.username",
                    postgresForTests::getUsername);
            registry.add(
                    "spring.datasource.password",
                    postgresForTests::getPassword);
        };
    }
}
```

In the test:

```java
@ApplicationModuleTest
@Import(ShippingRegistrarTestConfig.class)
class ShippingRegistrarTests {
    // Module test with datasource from a Spring-managed container.
}
```

**Core differences:**

- `@DynamicPropertySource` is a **`static` method on the test class**, typically reading an external/JUnit-managed container.
- `DynamicPropertyRegistrar` is a **bean** discovered and invoked by Spring to register properties, able to collaborate with other context beans.
- Projects on Spring Framework **prior to 6.2** will not have `DynamicPropertyRegistrar`.

When a registrar depends on a container bean, Spring ensures dependencies initialize before registering values; with Spring Boot container beans, lifecycles are coordinated accordingly. Never recreate a container inside the registrar callback.

**Warning:** a registrar may cause beans it interacts with to initialize early, so avoid circular dependencies (for instance, container config depending on a `DataSource` that itself needs properties from the registrar).

## 14. `ApplicationContext` Scope and the Risk of Premature Container Shutdown

A frequent bug in Spring Boot tests:

1. Test class A has `@Testcontainers` and `static @Container`.
2. Spring TestContext creates an `ApplicationContext` using the JDBC URL from `@DynamicPropertySource`.
3. Class A finishes, and the JUnit extension **stops the container**.
4. Spring still **caches the context** because the test configuration is reusable.
5. Test class B receives the cached context pointing to the JDBC URL/port of the stopped container.

Symptoms: tests pass individually, yet running the whole suite triggers `Connection refused`, health check failures, or bean destruction exceptions.

### Why Does `static` Not Mean Living as Long as the Spring Context?

`static @Container` only means the container is shared by the JUnit extension across **test methods within that class**. It does not guarantee the container survives across every test class sharing a Spring cache key.

`@DynamicPropertySource` also **does not manage start/stop**. It provides a Supplier; once Spring creates the `DataSource`, the connection pool retains the old URL. Even if the Supplier elsewhere starts returning a new URL, that **does not automatically recreate an already-initialized datasource**.

### Solutions

| Approach | Benefit | Trade-off |
| --- | --- | --- |
| **Spring-managed container bean** + `@ServiceConnection` | Lifecycle matches Spring context; minimal code | Requires appropriate Spring Boot integration |
| Spring-managed container bean + `DynamicPropertyRegistrar` | Lifecycle matches context; flexible custom properties | Requires Spring Framework 6.2+, slightly more code |
| Singleton container started manually for the JVM | Not stopped by JUnit extension after one class | Must manage lifecycle and cleanup yourself; shares state |
| `@DirtiesContext(classMode = AFTER_CLASS)` | Prevents caching the class's context after completion | Re-bootstraps context/container; slower |

**Do not use `@DirtiesContext` as a database wipe button.** It affects the Spring context cache; data inside an external reusable container or broker remains. Choose the approach matching your project's performance, isolation, and lifecycle requirements.

## 15. Inheriting `@DynamicPropertySource` from a Base Class

Spring TestContext supports inheriting dynamic property methods from superclasses, interfaces, and certain nested test setups.

Example of a base class using a **single-JVM singleton** container:

```java
package com.acme.testinfra;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.postgresql.PostgreSQLContainer;

public abstract class SharedPostgresTestBase {

    protected static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("shared_tests");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

Subclasses share the container and the property registration method.

**Do not put `@Container` and `@Testcontainers` on this singleton** if the goal is to keep it alive across test classes: the JUnit extension will stop the container when the first class finishes.

### Watch Out for Spring Cache Keys

An **inherited** `@DynamicPropertySource` method does not automatically give each subclass a fresh context. If subclasses use different containers or dynamic configs while Spring considers their cache keys equivalent, **context A risks reusing B's endpoint** or vice versa.

Spring Framework notes cases where `@DirtiesContext` is required on a base class when dynamic properties **vary across subclasses**. That is a conditional workaround; for shared infrastructure across tests, a singleton container with **a single consistent endpoint** is usually safer than mutating supplier outputs for the same context.

### Never Do This

```java
// Anti-pattern: swapping a static reference in each subclass @BeforeAll
// and expecting Spring to reconfigure the DataSource of a cached context.
SharedState.postgres = new PostgreSQLContainer("postgres:17-alpine");
SharedState.postgres.start();
```

An already-created `DataSource` does not change its JDBC URL when a static field is reassigned. If subclasses truly need distinct containers, ensure distinct contexts/lifecycles accordingly.

## 16. Wiring a Kafka Container with `@DynamicPropertySource`

`@DynamicPropertySource` is not limited to JDBC. It is well suited for registering Kafka's **dynamic bootstrap servers**.

Example using Testcontainers Java 2.x:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;

@Testcontainers
class KafkaPropertiesExample {

    @Container
    static KafkaContainer kafka =
            new KafkaContainer("apache/kafka-native:3.8.0");

    @DynamicPropertySource
    static void configureKafka(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }
}
```

This is a **configuration snippet** to include in a real Spring integration test class (such as `@ApplicationModuleTest`); `@Testcontainers` alone without Spring TestContext will not cause `@DynamicPropertySource` to create a Spring application context.

Relevant dependencies:

```xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-kafka</artifactId>
    <scope>test</scope>
</dependency>
```

With Kafka, the dynamic property only lets the client **connect to the broker**. It does not:

- Automatically create topics, serializers/deserializers, or consumer groups;
- Guarantee that Spring application events were externalized to Kafka;
- Prove that a production consumer received and processed the record;
- Turn `Scenario.andWaitForEventOfType(...)` into a broker delivery check.

**Testing broker flows** requires a real producer/consumer or downstream state verification. If only `PublishedEvents` sees a Java event, you cannot conclude Kafka received the message.

### A Multi-Container Example

If a module needs both PostgreSQL and Kafka, both can be registered from the same method:

```java
@DynamicPropertySource
static void infrastructure(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
}
```

Here `postgres` and `kafka` are **two static container fields with clear lifecycles**. You do not need a separate `@DynamicPropertySource` method per container unless the test requires separate configurations.

## 17. Custom Properties and Multiple Datasources

Suppose an application uses:

- `primaryDataSource` for `order`;
- A separate `shippingDataSource` for `shipping`;
- A custom property `app.shipping.datasource.url` read by the project's `@ConfigurationProperties`.

You can register:

```java
@DynamicPropertySource
static void shippingDbProperties(DynamicPropertyRegistry registry) {
    registry.add("app.shipping.datasource.url",
            shippingPostgres::getJdbcUrl);
    registry.add("app.shipping.datasource.username",
            shippingPostgres::getUsername);
    registry.add("app.shipping.datasource.password",
            shippingPostgres::getPassword);
}
```

`shippingPostgres` is the `shipping` module's container. **Prerequisite:** the real application must declare custom datasource configuration reading `app.shipping.datasource.*`; Spring Boot will not automatically create a `shippingDataSource` bean solely because these keys exist.

With multiple datasources, misconfiguration risk rises significantly:

- The shipping repository might be injected with `order`'s datasource.
- Flyway/Liquibase might run on the primary datasource instead of shipping's.
- A default `@ServiceConnection` might bind to an unintended bean in complex setups.
- `@ApplicationModuleListener`'s transaction manager might differ from the repository's transaction manager.

Verify **in practice**:

1. Which datasource does the `JdbcTemplate`/repository bean use?
2. What are its product metadata, JDBC URL, and database/schema?
3. Which datasource did migrations run against?
4. Which transaction manager wraps the listener?

Checking `Environment.getProperty("app.shipping.datasource.url")` alone is **not enough** to prove the bean uses that property.

## 18. Transactions, Rollback, and Observable State

When a module test publishes an event:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.statusOf(orderId),
                state -> state.filter("READY"::equals).isPresent())
        .andVerify(state ->
                assertThat(state).contains("READY"));
```

There are at least two transactions:

1. `Scenario.publish(...)` emits the stimulus in a new transaction so transactional listeners trigger.
2. `@ApplicationModuleListener` runs **after commit**, asynchronously, in a separate transaction.

**`@DynamicPropertySource` does not alter transaction semantics.** It only supplies JDBC URL/credentials. The Testcontainers-managed database still executes commits and rollbacks like real PostgreSQL.

### Never Assume JUnit `@Transactional` Rolls Back All Side Effects

`@Transactional` on a test rolls back the **test-managed transaction**, but does not undo Scenario's independent transaction or already-committed listener transactions.

Therefore, with shared/cached container databases:

- Give each test a unique ID;
- Commit Given data if a listener in another transaction needs to read it;
- Wait for committed DB state rather than an event emitted while a transaction is still open;
- Clean up committed data via `TransactionTemplate` or controlled database resets;
- Never wipe whole tables when parallel tests run.

### Given Before the Event

```java
// Correct when running outside any outer test-managed transaction.
transactions.executeWithoutResult(tx ->
        orders.insertPaidOrder(orderId));

scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.statusOf(orderId),
                state -> state.filter("READY"::equals).isPresent())
        .andVerify(state -> assertThat(state).contains("READY"));
```

`orders` is an illustrative repository present only if defined by the project. `TransactionTemplate` with default `REQUIRED` propagation joins an enclosing outer transaction if one exists; never conclude "Given is committed" when the test has an enclosing transaction. When needed, separate setup from any outer transaction or configure `REQUIRES_NEW` explicitly.

## 19. State Cleanup and Parallel Testing

Connecting to the right container is only a **necessary condition**. When a database container is reused across methods, state can leak:

| State Type | Example | Mitigation |
| --- | --- | --- |
| Rows | `shipments` retains rows from an earlier test | Unique `UUID`s, cleanup `WHERE order_id = ?` |
| Sequences / identity | IDs increment across tests | Never assert IDs start at 1 |
| Event registry | Pending/retry publications | Dedicated registry tests, avoid wiping shared table |
| Async listeners | Test A still running when B starts | Wait for true completion conditions, inspect logs |
| Singleton caches | Map/cache holding prior test data | Keyed resets or separate contexts |
| Kafka topics/offsets | Prior test's consumer group committed offsets | Dedicated groups/correlation IDs, intentional cleanup |

**Anti-pattern:**

```java
@AfterEach
void cleanEverything() {
    jdbc.update("DELETE FROM shipments"); // Can delete Test B's data.
}
```

**ID-scoped replacement:**

```java
transactions.executeWithoutResult(tx ->
        shipments.deleteByOrderId(orderId));
```

If a test needs a genuinely blank schema to verify migrations, allocate a dedicated database/schema/container matching that scope, or serialize execution. `@DirtiesContext` does not wipe an external container reused outside the context.

## 20. Common Configuration Errors

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `@DynamicPropertySource` never invoked | Test not running via Spring TestContext or wrong method signature | Use `@ApplicationModuleTest`/Spring test, `static` method, single `DynamicPropertyRegistry` arg |
| Compile error on `registry.add` | Passing `String` instead of `Supplier` | Pass `postgres::getJdbcUrl` instead of calling the getter eagerly |
| `Mapped port can only be obtained after the container is started` | Supplier resolved before container started | Fix JUnit/Spring-managed lifecycle |
| `Connection refused` despite container existing | Wrong URL/port or container already stopped | Check `getJdbcUrl()` and Spring context caching |
| Spring uses H2 / wrong DB | Auto-config didn't read dynamic property, or custom datasource bean | Inspect actual `DataSource` and JDBC metadata |
| `Authentication failed` | Only overrode URL, credentials came from another config | Register URL, username, and password together |
| Property has right value yet wrong DB used | `@ServiceConnection` creates `ConnectionDetails` with higher precedence | Pick one wiring mechanism and inspect actual bean |
| `NoClassDefFoundError: PostgreSQLContainer` | Mixed Testcontainers 1.x/2.x imports/artifacts | Align dependencies and packages |
| `relation "shipments" does not exist` | Migrations didn't run, wrong schema, or wrong datasource | Check migration logs/schema and live connection |
| Listener test doesn't trigger | Module not bootstrapped, or source transaction didn't commit | Place test in receiving module, use `Scenario`, check logs |
| Test A passes, B hits `Connection refused` | JUnit stopped container while Spring context stayed cached | Prefer Spring-managed container / registrar |
| Test B sees A's data | Reused DB container, missing cleanup or ID filter | Use unique IDs and ID-scoped cleanup |
| Kafka producer fails to connect | Wrong property key or bootstrap servers | Register `spring.kafka.bootstrap-servers` from container |
| CI cannot find Docker | Missing runtime/permissions | Fix runner setup, not JDBC properties |
| Timeout only in CI | Startup, DB pool, listener/executor, or wrong matcher | Check root cause before raising deadlines |

### 8-Step Runbook

1. **Container:** Did the image start, and is a Docker runtime available?
2. **Property registration:** Is the method `static` with the exact signature and discovered by Spring TestContext?
3. **Supplier:** Does it read from the exact started container instance?
4. **Environment:** What are the actual `spring.datasource.url` / `spring.kafka.bootstrap-servers` values (do not log passwords)?
5. **Actual bean:** Which endpoint does `DataSource` or the Kafka client use, and does `ConnectionDetails` take precedence?
6. **Schema/module:** Are migrations and `@ApplicationModuleTest` beans present in the right scope?
7. **Transaction/Scenario:** Did the input event commit, did the listener throw on an async thread, and does the predicate match the right ID/status?
8. **Isolation/CI:** Are context caching, stopped containers, stale data, or parallel tests interfering?

## 21. CI Quality Gate: Verifying Dynamic Endpoints and Module Boundaries

`@DynamicPropertySource` enables tests to use real infrastructure, yet **does not replace architectural verification**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Replace `Application.class` with your project's Spring Boot application class.

`ApplicationModules.verify()` checks cyclic dependencies, internal package access, and declared module dependency rules. It does not care whether PostgreSQL or Kafka URLs are configured.

A solid quality gate should include:

- **Fast unit tests:** business rules without Docker.
- **Architecture verify:** `ApplicationModules.verify()` independent of containers.
- **Containerless `@ApplicationModuleTest`:** services/domain events when mocks/fakes suffice.
- **`@ApplicationModuleTest` + PostgreSQL Testcontainer:** SQL dialects, migrations, transactions, persistent state.
- **Broker integration tests:** Kafka/RabbitMQ endpoints, serialization, routing, and consumer effects where contracted.
- **Retry/idempotency tests:** durable data, duplicate events, and recovery if the app uses the registry.

### Ensuring Reliable Execution in CI

- Docker-compatible runtime and necessary permissions available.
- Image tags pinned; never use `latest` to avoid drift.
- Use mapped URLs/ports from containers; never hardcode `localhost:5432`.
- Migrations run on a test database matching the production engine.
- Spring TestContext and JUnit container lifecycles do not conflict.
- Limit logging of credentials and never share production databases.
- Use finite timeouts and diagnostic logs to isolate container/handler failures.
- Tests are isolated by ID and order-independent.
- Do not enable experimental container reuse across CI jobs when reproducible environments are required.
- When replacing `@ServiceConnection` with dynamic properties, verify both the properties **and** the actual datasource bean.

### Pre-Completion Checklist for Your Test

- [ ] Clearly identified who manages container lifecycle: JUnit, Spring bean, or manual singleton.
- [ ] `@DynamicPropertySource` is `static` and takes a single `DynamicPropertyRegistry` parameter.
- [ ] `registry.add(...)` receives a supplier rather than calling getters eagerly.
- [ ] Uses real container URLs/ports, never hardcoded host ports.
- [ ] Registers full credentials and property names matching Spring Boot auto-config.
- [ ] Does not unintentionally mix `@ServiceConnection` for the same endpoint.
- [ ] Verified actual `DataSource`/client connects to the right container.
- [ ] Migrations/schema match production DB.
- [ ] `@ApplicationModuleTest` bootstraps the right listener/repository module.
- [ ] `Scenario` waits for post-commit state when the contract is durable data.
- [ ] Committed side effects are cleaned up and test data is isolated.
- [ ] Accounted for Spring TestContext cache when using JUnit `static @Container`.
- [ ] Know `DynamicPropertyRegistrar` is an option since Spring Framework 6.2 for custom properties or container beans.
- [ ] CI runs architecture tests and infrastructure tests in appropriate layers.

## 22. Practice Exercises

1. **API purpose:** Explain what `@DynamicPropertySource` does and why it does not automatically start a PostgreSQL container.
2. **Signature:** Write the exact `static void configure(DynamicPropertyRegistry registry)` method to pass a JDBC URL into the Spring Environment.
3. **Supplier:** Contrast `postgres::getJdbcUrl` with `postgres.getJdbcUrl()`; why does only one compile with `registry.add`?
4. **Credentials:** If you register only the URL without username/password, what errors or risks can arise?
5. **Real database:** Write a test using `DataSource.getConnection().getMetaData().getDatabaseProductName()` to confirm PostgreSQL.
6. **Migrations:** Place a migration creating the `shipments` table in the project-managed location. Why does a successfully started container not prove the schema is ready?
7. **Module scope:** A test in `order` wants to test a `shipping` listener. Why does a PostgreSQL container not automatically bootstrap the `shipping` listener?
8. **Scenario:** Write `Scenario.publish(new OrderPaid(id))` and wait for `statusOf(id) == READY` without `Thread.sleep`.
9. **Rollback:** Why does `@Transactional` on a test not automatically roll back data committed by `@ApplicationModuleListener`?
10. **Connection precedence:** If `@ServiceConnection` and `@DynamicPropertySource` point to two different PostgreSQL containers, why is checking `Environment` alone insufficient?
11. **JUnit lifecycle:** Class A finishes and JUnit stops `static @Container`, yet the context stays cached. What problem can Class B face?
12. **Spring-managed alternative:** Create `@TestConfiguration @Bean @ServiceConnection PostgreSQLContainer` to avoid lifecycle mismatches with context caching.
13. **DynamicPropertyRegistrar:** Write a `DynamicPropertyRegistrar` bean that injects a container bean and registers the JDBC URL. What is the minimum Spring Framework version required for this API?
14. **Inheritance:** When multiple subclasses inherit a `@DynamicPropertySource` yet use different endpoints, what is the context cache risk?
15. **Kafka:** Register `spring.kafka.bootstrap-servers` from a `KafkaContainer` and state what additional assertions are needed to prove the broker received a message.
16. **Multiple datasources:** Register `app.shipping.datasource.url`. Why doesn't Spring Boot automatically build a custom `shippingDataSource` bean from this key?
17. **CI:** Build a runbook distinguishing Docker runtime failure, premature supplier resolution, bad migrations, and unbootstrapped listeners.
18. **Parallel execution:** Two tests sharing a PostgreSQL container run `DELETE FROM shipments` after each test. Design a safer cleanup.
19. **Architecture:** Module `shipping` imports `com.acme.order.internal.OrderRepositoryImpl`, yet Scenario still passes. Which check catches this boundary violation?
20. **Choosing tools:** When should you use `@DynamicPropertySource` instead of `@ServiceConnection` or `DynamicPropertyRegistrar`?

**Answer guidance:** (1) registers properties; (2) static + registry; (3) lazy supplier; (4) auth errors/wrong credentials; (5) metadata `PostgreSQL`; (6) migrations; (7) module scope; (8) state predicate; (9) separate transaction; (10) `ConnectionDetails` precedence; (11) stale endpoint; (12) Spring-managed lifecycle; (13) Framework 6.2+; (14) cache key and differing properties; (15) consumer/broker probe; (16) needs `@ConfigurationProperties`/bean config; (17) layer separation; (18) ID-scoped cleanup; (19) `ApplicationModules.verify()`; (20) custom properties or no service connection.

## References

- [Spring Framework — Context Configuration with Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html): `DynamicPropertyRegistry`, `@DynamicPropertySource`, precedence, inheritance, and `DynamicPropertyRegistrar`.
- [Spring Framework — DynamicPropertySource Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/DynamicPropertySource.html): `static` requirement, single `DynamicPropertyRegistry` parameter, and caching notes.
- [Spring Framework — DynamicPropertyRegistry Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/DynamicPropertyRegistry.html): `add(String, Supplier<Object>)`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@DynamicPropertySource`, `@ServiceConnection`, Spring-managed containers, and lifecycle with TestContext cache.
- [Spring Boot — Development-time Services](https://docs.spring.io/spring-boot/reference/features/dev-services.html): container beans and `DynamicPropertyRegistrar`.
- [Testcontainers Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container, JDBC URL, and matching dependencies.
- [Testcontainers Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, static/instance `@Container`, and lifecycle.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context cache keys and `@DirtiesContext`.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, new transactions, and cleanup.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and transaction/event publication.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` protecting module boundaries.
