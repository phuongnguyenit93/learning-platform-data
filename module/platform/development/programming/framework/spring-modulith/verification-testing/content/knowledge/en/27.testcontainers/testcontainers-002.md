# Provisioning a Database Container for a Target Module

## 1. Learning Objectives

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, verifying a Spring Modulith application has two dimensions: protecting module boundaries with `ApplicationModules` and dependency rules; and verifying behavior with `@ApplicationModuleTest`, events, databases, integration, and CI quality gates.

The topic **"Provisioning a Database Container for a Target Module"** focuses on one specific task:

> Start a database equivalent to the real application environment, wire it to the Spring context of the **module under test**, apply the appropriate schema/migrations, create isolated data, and verify the committed business outcome.

You do not necessarily have to boot the **entire application** just to use real PostgreSQL. `@ApplicationModuleTest` scopes the beans to the target module; Testcontainers provides the **containerized infrastructure** for those beans.

By the end of this lesson, you should be able to:

1. Identify which module owns the repositories, listeners, and tables under test.
2. Configure a PostgreSQL Testcontainer with Spring Boot `@ServiceConnection`.
3. Bring the container into `@ApplicationModuleTest` using `@TestConfiguration` and `@Import`.
4. Run migrations, verify the datasource is connected to real PostgreSQL, and read/write data.
5. Write a `Scenario` to verify an asynchronous listener has committed DB state.
6. Isolate data across tests, manage transactions, clean up, and troubleshoot CI failures.

**Example scope:** the `shipping` module processes `OrderPaid` and creates a shipment record in PostgreSQL. This lesson uses **Testcontainers Java 2.x**; projects using 1.x must adjust the dependencies and package imports accordingly without mixing APIs from both lines.

## 2. Distinguishing the Target Module from the Database Container

In Spring Modulith, an application module is a **code and Spring bean boundary**, not automatically a separate database or schema.

| Concept | Example | Responsibility |
| --- | --- | --- |
| **Target module** | `com.acme.shipping` | Contains the repositories, services, listeners, and business rules under test. |
| **Input contract provider module** | `com.acme.order` | Exposes the `OrderPaid` event in its public API. |
| **Test bootstrap** | `@ApplicationModuleTest` | Selects which modules/beans are present in the Spring context. |
| **Database container** | PostgreSQL in Testcontainers | Provides the real SQL dialect, transactions, constraints, and connections. |
| **Schema/migrations** | `shipments`, Flyway/Liquibase | Creates the data structures the module will use. |
| **Scenario** | `scenario.publish(new OrderPaid(id))` | Triggers the module and waits for events or final state. |

For example, an application uses **a single shared PostgreSQL database for both order and shipping**. In the shipping module test:

- You do not need to boot all services of `order`;
- You may import only the `OrderPaid` type from `order`'s public API;
- The shipping repository still uses the **test's PostgreSQL container**;
- The actual schemas/tables depend on the migrations the test executes, **not simply on which module was bootstrapped**.

**Common mistake:** `@ApplicationModuleTest` filters beans and entity scans by module, **which does not mean it automatically generates a database containing only that module's tables**. The database is created/configured by the datasource and migrations; you must explicitly decide whether to apply application-wide migrations or a target-module migration subset.

## 3. Selecting the Module Before Provisioning the Database

Consider this logical structure:

```text
com.acme
├── Application.java                  # Spring Boot application
├── order/
│   └── OrderPaid.java                # Public event contract
└── shipping/
    ├── ShipmentRepository.java       # JDBC / JPA
    ├── ShippingHandler.java          # @ApplicationModuleListener
    └── ShippingService.java          # Shipping business logic
```

Place the test class in the `com.acme.shipping` package or a subpackage of it:

```java
package com.acme.shipping;

import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ShippingDatabaseIntegrationTests {
    // Shipping tests go here.
}
```

`@ApplicationModuleTest` defaults to `STANDALONE` bootstrap mode—primarily booting the module containing the test class. It does not automatically boot modules that **consume events** in the downstream direction.

| Mode | Modules Bootstrapped | When to Use |
| --- | --- | --- |
| `STANDALONE` | Current module | Preferred when testing repositories/listeners inside the shipping module. |
| `DIRECT_DEPENDENCIES` | Current module and its direct dependencies | When a direct dependency must run for real. |
| `ALL_DEPENDENCIES` | Entire dependency tree of the target module | When tests require multiple upstream modules, accepting a broader context. |

Only widen the mode with a clear purpose. A `NoSuchBeanDefinitionException` for an **external-module** collaborator can be handled with a mock at the boundary rather than booting the entire application.

```mermaid
flowchart TD
    A["Identify repository/listener under test"] --> B["Place test in shipping module package"]
    B --> C["@ApplicationModuleTest defaults to STANDALONE"]
    C --> D["Import PostgreSQL Testcontainer configuration"]
    D --> E["Spring Boot creates DataSource via @ServiceConnection"]
    E --> F["Flyway/Liquibase creates schema"]
    F --> G["Shipping repository & listener use real DataSource"]
    G --> H["Scenario triggers OrderPaid"]
    H --> I["Wait for committed READY shipment"]
    I --> J["Assertions + cleanup by orderId"]
```

## 4. Prerequisites

You need:

- Compatible Java, Spring Boot, and Spring Modulith versions within the same project;
- JUnit Jupiter + AssertJ + `spring-modulith-starter-test`;
- PostgreSQL JDBC driver and Spring JDBC/JPA;
- Testcontainers PostgreSQL module;
- `spring-boot-testcontainers` if using `@ServiceConnection`;
- A Docker-compatible runtime accessible to the test process;
- Schema/migrations for the tables used by the target module.

**No manual PostgreSQL installation is required**, no pre-created local database is needed, and no fixed host port `5432` is necessary. The container starts the database and supplies a dynamic connection address.

Testcontainers handles container readiness/startup automatically. However, "container ready" only proves the database service can accept connections; it **does not prove the shipping listener has processed an event**, so `Scenario` or business assertions are still required afterward.

## 5. Consistent Versioned Dependencies

The examples below follow **Testcontainers Java 2.x**. The Spring Boot BOM/parent should manage dependency versions matching your application; if the BOM does not manage the Testcontainers line you need, declare a unified Testcontainers BOM.

### 5.1. Maven

```xml
<!-- Use JDBC and PostgreSQL in the shipping module. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- Spring/JUnit, Spring Modulith, and service connections testing. -->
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
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <scope>test</scope>
</dependency>
```

This snippet shows only the **illustrative required dependencies**, not a complete `pom.xml`: the project must have the appropriate Spring Boot build/parent/plugin and BOM.

If the application manages migrations with Flyway, add the corresponding Flyway dependencies (recent Flyway versions require a dedicated PostgreSQL module); for Liquibase, add the Liquibase dependency matching your stack.

### 5.2. Gradle (Groovy DSL)

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:testcontainers-postgresql'
}
```

`testcontainers-postgresql` **does not transitively add the PostgreSQL JDBC driver**, so `org.postgresql:postgresql` is still required. If using the Testcontainers JUnit extension in another variant, add `org.testcontainers:testcontainers-junit-jupiter`.

### 5.3. Do Not Confuse Testcontainers 1.x and 2.x

| Item | Testcontainers 1.x | Testcontainers 2.x |
| --- | --- | --- |
| PostgreSQL artifact | `org.testcontainers:postgresql` | `org.testcontainers:testcontainers-postgresql` |
| PostgreSQL import | `org.testcontainers.containers.PostgreSQLContainer` | `org.testcontainers.postgresql.PostgreSQLContainer` |
| JUnit Jupiter artifact | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| Container declaration | `PostgreSQLContainer<?>` | `PostgreSQLContainer` |

The examples below deliberately stick to the **2.x branch**, avoiding compilation errors from pulling 2.x dependencies while importing 1.x packages.

If your project uses Spring Boot/Testcontainers 1.x, **stay on that version line** and adapt the examples accordingly. You do not have to upgrade frameworks just to follow this lesson.

## 6. Preferred Provisioning: Spring-Managed PostgreSQL Container

Spring Boot supports managing Testcontainers as **Spring beans** in test configuration. This is the convenient choice when combining `@ApplicationModuleTest` with the **Spring TestContext cache**.

### 6.1. Creating `@TestConfiguration`

Illustrative file `src/test/java/com/acme/shipping/ShippingPostgresTestConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer shippingPostgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("shipping")
                .withPassword("shipping");
    }
}
```

**Explanation of each component:**

- `@TestConfiguration`: configuration strictly for tests, not production beans.
- `@Bean`: makes the container a bean whose lifecycle is bound to the Spring context.
- `@ServiceConnection`: Spring Boot recognizes `PostgreSQLContainer` and generates connection details for JDBC/R2DBC or related integrations.
- `PostgreSQLContainer`: wrapper running real PostgreSQL, allocating dynamic host/port.
- `postgres:17-alpine`: pinned image tag to avoid unexpected changes from `latest`; pick a tag matching production.
- `shipping_test` and username/password: test database **inside the container**, not a production database.

**Do not call `container.start()` manually** inside the `@Bean` method: when the container is a Spring bean, Spring Boot manages starting it before dependent beans and stopping it after those beans are destroyed.

### 6.2. Importing Configuration into the Target Module Test

```java
package com.acme.shipping;

import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingDatabaseModuleTests {

    // Tests here will use the PostgreSQL Testcontainer.
}
```

`@Import` guarantees the container configuration is loaded into the test context even though `@ApplicationModuleTest` limits module scanning. **Do not add `@SpringBootTest`** since `@ApplicationModuleTest` is already built on Spring Boot test.

### 6.3. Why Prefer a Spring-Managed Bean?

Spring TestContext caches `ApplicationContext` instances across tests with matching configurations. If you use `@Testcontainers` with a JUnit-managed `static @Container`, the container stops when the test class finishes, while the Spring context remains cached and may be reused by another class.

A datasource holding the URL of an **already-stopped container** will cause subsequent tests to fail with connection errors.

With a Spring-managed container:

- The container is created/started within the Spring context lifecycle;
- Beans needing the DB initialize **after** the container;
- Beans are destroyed **before** the container stops;
- The lifecycle aligns cleanly with context caching when multiple module tests share configuration.

**Note:** reusing a container/context **does not automatically reset data**. Committed records still require isolation and cleanup.

## 7. Did `@ServiceConnection` Actually Connect to PostgreSQL?

`@ServiceConnection` produces `ConnectionDetails`. However, for the module to use real PostgreSQL, you also need:

1. Spring Boot auto-configuration creating the corresponding `DataSource` or `R2dbcConnectionFactory`;
2. The JDBC driver or R2DBC driver on the classpath;
3. No custom datasource configuration accidentally overriding connection details;
4. Migrations/schema applied to the right database;
5. The module's repository injected with the right datasource.

**Do not merely see "PostgreSQLContainer started" in the logs and assume the test is using it.** Verify connection metadata in a technical check test:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingDatabaseConnectionTests {

    @Autowired DataSource dataSource;

    @Test
    void usesRealPostgreSql() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertThat(
                    connection.getMetaData().getDatabaseProductName())
                    .isEqualTo("PostgreSQL");

            assertThat(connection.isValid(2)).isTrue();
        }
    }
}
```

This check confirms the JDBC `DataSource` returns a PostgreSQL connection rather than in-memory H2 or another assumed database. `connection.isValid(2)` checks JDBC connection validity; it is **not** a way to wait for listeners to complete.

### Signs of Connecting to the Wrong Database

- `DatabaseProductName` is `H2` instead of PostgreSQL.
- The container starts, yet queries hit a locally installed DB.
- Migrations run on one `DataSource` while the repository uses another.
- The JDBC URL is hardcoded to `localhost:5432`; Testcontainers exposes a **dynamically mapped port**.
- Queried table names belong to a different schema or wrong `search_path`.

When an application has **multiple datasources**, default `spring.datasource.*` and `@ServiceConnection` may not suffice; identify which bean consumes which connection details, configure explicit qualifiers/beans, and verify each datasource independently.

## 8. Initializing the Schema with Real Module Migrations

A newly started container usually has an **empty database**. Before the shipping repository can run, it needs tables, indexes, constraints, and triggers if applicable.

### 8.1. Using the Application's Flyway or Liquibase

Suppose the shipping module stores shipments:

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status   VARCHAR(32) NOT NULL,
    carrier  VARCHAR(32) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_shipments_status ON shipments(status);
```

This SQL can live in the application's Flyway migrations, e.g., `db/migration/V1__create_shipments.sql` if no corresponding version exists yet.

When Spring Boot detects Flyway/Liquibase and proper configuration, it applies migrations to the **container-backed DataSource** before tests run queries.

**Do not create a second `V1` migration** if the project already has `V1`; use the project's actual next version or migration directory. This lesson only shows an illustrative structure.

### 8.2. Application-Wide or Per-Module Migrations?

It depends on production design:

| Production Organization | Recommended Module Test Approach |
| --- | --- |
| Entire app uses a single shared Flyway migration sequence | Run the **shared** migrations on the test container, even when bootstrapping only `shipping`. |
| Each module has its own explicitly configured migration path | Point `spring.flyway.locations` / Liquibase changelog to that module if it reflects real setup. |
| Tables have FKs to other modules | Ensure migrations create referenced tables and real constraints; do not strip them just to pass tests. |
| Each module has an independent datasource/schema | Configure the datasource/schema for the target module; verify routing. |

**Warning:** module tests **do not automatically slice Flyway migrations by Java package**. If Spring Boot still runs application-wide migrations, that may match production when sharing a database.

Only override migration locations for tests when you genuinely have a per-module migration strategy; never "skip" constraints that the test needs to verify.

### 8.3. Verifying the Initialized Schema

With real PostgreSQL, you can query the system catalog to verify the table:

```java
@Test
void migrationCreatedShipmentTable() {
    Boolean present = jdbc.queryForObject(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'shipments'
            )
            """,
            Boolean.class);

    assertThat(present).isTrue();
}
```

Add this method to a test class that injects `JdbcTemplate jdbc` and uses AssertJ. For schemas other than `public`, adjust the predicate accordingly.

**Goal of this check:** confirm the database container didn't merely "start," but actually contains the **real schema the shipping repository requires**.

## 9. Example JDBC Repository Using PostgreSQL

File `src/main/java/com/acme/shipping/ShipmentRepository.java`:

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
                  carrier = EXCLUDED.carrier,
                  updated_at = NOW()
                """, orderId);
    }

    Optional<String> findStatus(UUID orderId) {
        List<String> results = jdbc.query("""
                SELECT status FROM shipments WHERE order_id = ?
                """,
                (rs, rowNum) -> rs.getString("status"),
                orderId);

        return results.stream().findFirst();
    }

    int countByOrderId(UUID orderId) {
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM shipments WHERE order_id = ?",
                Integer.class, orderId);
        return count == null ? 0 : count;
    }

    void deleteByOrderId(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

This repository **belongs to the shipping module**, not the order module. It uses the `JdbcTemplate` configured by Spring Boot against the PostgreSQL container.

`INSERT ... ON CONFLICT` is PostgreSQL syntax, ideal for verification against the real database engine. `countByOrderId` enables verifying DB-level idempotency: reprocessing the same `orderId` still produces only one shipment.

**Why use a PostgreSQL container instead of a mock repository?**

- Mocks do not verify `ON CONFLICT` syntax.
- Mocks do not verify real unique constraints or JDBC `UUID` binding.
- Mocks do not verify transactions/commits/rollbacks or SQL dialect behavior.
- An incompletely compatible DB might pass tests yet fail against production PostgreSQL.

## 10. Test the Repository Before Testing the Full Flow

Do not jump straight into a complex `Scenario` if you haven't verified that the datasource, migrations, and repository work.

A small repository test:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingRepositoryTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void upsertUsesRealPostgreSqlConstraint() {
        UUID orderId = UUID.randomUUID();

        try {
            transactions.executeWithoutResult(tx -> {
                shipments.upsertReady(orderId);
                shipments.upsertReady(orderId);
            });

            assertThat(shipments.findStatus(orderId))
                    .contains("READY");
            assertThat(shipments.countByOrderId(orderId))
                    .isEqualTo(1);
        } finally {
            transactions.executeWithoutResult(tx ->
                    shipments.deleteByOrderId(orderId));
        }
    }
}
```

**What this test proves:**

- Migrations create the `shipments` table properly;
- The JDBC driver connects to the PostgreSQL container;
- `INSERT ... ON CONFLICT` executes and has an idempotent effect;
- Data created by the test is readable after commit;
- Cleanup does not touch other `orderId` records.

**What it does not prove:** that `OrderPaid` is listened to by `ShippingHandler`, nor that after-commit transactions or the event publication registry work. Those requirements belong to module tests using `Scenario`.

## 11. Integrating `@ApplicationModuleListener` with the Provisioned DB

### 11.1. Incoming Event Published by the Order Module

File `src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

The event resides in the `order` module's public API. If your project places contracts in a subpackage, declare the corresponding named interface and verify module dependency rules.

### 11.2. Listener Belonging to the Shipping Module

File `src/main/java/com/acme/shipping/ShippingHandler.java`:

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
    public void on(OrderPaid paid) {
        shipments.upsertReady(paid.orderId());
    }
}
```

`@ApplicationModuleListener` is the cross-module event integration mechanism via an asynchronous, transactional listener that runs after commit. The handler runs in **its own transaction**, so tests must not query the DB immediately after calling `publishEvent`.

**Test location matters:** if the test sits in `com.acme.shipping`, the shipping module is bootstrapped, so the listener is in the Spring context. If the test sits in `order` under `STANDALONE` mode, the shipping listener will not exist in the context; starting a PostgreSQL container **will not make the listener appear**.

## 12. Complete Module Test: Waiting for Committed DB State with `Scenario`

File `src/test/java/com/acme/shipping/ShippingPostgresScenarioTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingPostgresScenarioTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void storesReadyShipmentAfterReceivingOrderPaid(
            Scenario scenario) {

        UUID orderId = UUID.randomUUID();

        // GIVEN: no pre-existing data for the test key.
        assertThat(shipments.findStatus(orderId)).isEmpty();

        // WHEN: publish the event in a Scenario-managed transaction.
        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.deleteByOrderId(orderId)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> shipments.findStatus(orderId),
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

### Given–When–Wait–Then Breakdown

1. **Given:** `UUID.randomUUID()` generates a dedicated key for the test, avoiding collisions with other tests' data.
2. **When:** `Scenario.publish(new OrderPaid(orderId))` publishes the input event in a new transaction to trigger transactional listeners.
3. **Wait:** `andWaitAtMost(Duration.ofSeconds(8))` sets a wait limit; `forStateChange(...)` repeatedly queries PostgreSQL until `status == READY`.
4. **Then:** `andVerify(...)` asserts the status and row count for that `orderId`.
5. **Cleanup:** `andCleanup(...)` deletes the record committed by the listener inside a separate transaction.

**Why not just `andWaitForEventOfType(...)`?** Because this test's contract is that **the database persisted the READY state**. A Java event may be published while the listener transaction is still open; observing the event does not automatically prove PostgreSQL committed that data.

**Why not `Thread.sleep(...)`?** `Scenario` finishes early as soon as `READY` is observed, yet still fails on timeout if the condition is not met within the limit. The 8-second window is purely an **illustrative deadline**, not a fixed delay or production SLA.

### Caveat When `@Transactional` Is Already on the Test

Do not put `@Transactional` on the entire test and expect all records to roll back automatically: the stimulus and `@ApplicationModuleListener` can commit in independent transactions. If Given state must be read by an async listener, the fixture must **be committed before** publishing the event. `TransactionTemplate` with default `REQUIRED` propagation joins an outer transaction; when a test uses an outer transaction, structure setup properly or use explicit `REQUIRES_NEW` propagation.

## 13. Seeding Given Data for the Target Module

An initialized container and schema are not yet Given data. If the shipping listener must check `orders`/`inventory` before creating a shipment, ensure that data is **prepared and committed** before the stimulus.

Example approach seeding module repositories by test key:

```java
UUID orderId = UUID.randomUUID();

transactions.executeWithoutResult(tx -> {
    orders.insertPaidOrder(orderId);
    inventory.insertAvailableStock(orderId, "SKU-42", 2);
});

scenario.publish(new OrderPaid(orderId))
        .andCleanup(() -> transactions.executeWithoutResult(tx -> {
            shipments.deleteByOrderId(orderId);
            inventory.deleteByOrderId(orderId);
            orders.deleteById(orderId);
        }))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

This is a **variant** for projects with `orders` and `inventory` repositories; they do not exist in the minimal module example in Sections 9–12. Real classes/beans must be defined in the application.

When using `@ApplicationModuleTest(STANDALONE)`, do not depend on another module's repositories if doing so breaks boundaries. You can seed via test SQL fixtures or an explicitly designed **test data infrastructure/interface**, while keeping the shipping module aware only of required public APIs. Avoid turning tests into a way to bypass `ApplicationModules.verify()`.

**Important:** Given data in an uncommitted transaction will not be visible to a listener running in another transaction/thread under standard isolation levels. Seed via committed transactions or fixture tools with clear lifecycles.

## 14. Alternative: JUnit `@Testcontainers` + `@DynamicPropertySource`

Not every project uses `@ServiceConnection`. You can use the JUnit Testcontainers extension to manage the container, then register JDBC properties with Spring.

**This is an alternative** to the container setup in Sections 6–7—do not use simultaneously with a Spring-managed `@Bean`:

```java
package com.acme.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Testcontainers
@ApplicationModuleTest
class ShippingDynamicDataSourceTests {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseSettings(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void runsAgainstContainerDatabase() {
        // JDBC/JPA queries and assertions go here.
    }
}
```

This approach requires the `testcontainers-junit-jupiter` artifact matching Testcontainers 2.x.

**Key differences:**

- The JUnit extension starts/stops `static @Container` per **test class**;
- Spring TestContext may cache an `ApplicationContext` for a matching configuration beyond the test class lifecycle;
- When a cached context is reused after the JUnit container has stopped, datasource beans may still point to the old port;
- `@ServiceConnection` and `@DynamicPropertySource` are **two ways to provide connection settings**, not two mandatory steps to combine.

### Which Option to Choose?

| Need | Choice |
| --- | --- |
| Modern Spring Boot, Spring context tests frequently using a datasource | `@TestConfiguration @Bean @ServiceConnection`. |
| Project lacks service connection or needs custom properties registered | `@DynamicPropertySource`. |
| Pure JUnit test without a Spring context | `@Testcontainers @Container`. |
| Multiple Spring test classes sharing the context cache | Prefer a **Spring-managed bean** container so lifecycle stays synced with the context. |
| Multiple datasources / custom clients | Configure connection details/props for the **exact target bean** and verify in practice. |

`@Testcontainers`/`@Container` is not required when already using a Spring-managed `@Bean` container.

## 15. Why Should You Never Hardcode Port 5432?

Testcontainers publishes a JDBC URL based on a **dynamic host and mapped port**, which may differ on every run. Therefore:

```properties
# Anti-pattern: do not use this configuration to "connect to Testcontainer"
spring.datasource.url=jdbc:postgresql://localhost:5432/shipping_test
```

This can accidentally point to a locally installed PostgreSQL instance or another container, causing false-positive test passes.

**Correct approach:**

- Use `@ServiceConnection` so Spring Boot generates JDBC connection details;
- Or `@DynamicPropertySource` reading `postgres.getJdbcUrl()`, `getUsername()`, and `getPassword()`;
- Do not manually construct `localhost` or a fixed port without special networking requirements.

You also do not need to call `postgres.getMappedPort(5432)` when `getJdbcUrl()` already provides the full URL.

## 16. Context Cache, Container Reuse, and Data Between Tests

Distinguish these layers:

| Layer | Can Be Reused? | What Must Be Cleaned Up |
| --- | --- | --- |
| Spring `ApplicationContext` | Yes, via TestContext cache | Mutable singletons/test configs if stateful. |
| PostgreSQL container | Yes, when managed as a Spring bean in a cached context | DB data persists even after test methods finish. |
| `shipments` table | Yes, committed | Rows by `orderId`, related tables. |
| Async listeners | May still be running if test waited on a weak signal | Wait for the true completion condition before cleanup. |
| Event publication registry | Yes, when persistence is enabled | Publication records scoped to test/recovery. |

### Safe Strategies

- Generate a unique `orderId` per test.
- Do not depend on test execution order.
- Always scope queries and cleanup with `WHERE order_id = ?`.
- Never run unconditional `DELETE FROM shipments` in parallel tests.
- When an entirely clean DB is required, allocate a dedicated schema/database/container per suite instead of wiping another suite's data.
- Do not equate `@DirtiesContext` with resetting the database: that annotation manages the Spring context cache, not committed DB rows.
- Do not enable uncontrolled container reuse in CI; if reuse is enabled, enforce strict cleanup and data isolation.

### Event Registry and Retries

If the Spring Modulith Event Publication Registry is configured with persistence, event processing can be tracked and recovered. Retries/resubmissions may invoke the handler again. The `upsertReady` repository in the example reduces duplicate-row risk, though **end-to-end workflow idempotency** still depends on other side effects such as sending messages or calling external carriers.

Do not bulk-delete the publication registry table on a shared test DB while other tasks are running. For dedicated recovery tests, design isolated databases/fixtures and observe the publication lifecycle directly.

## 17. Common Container Initialization Errors

| Symptom | Cause to Check | Remediation |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Docker daemon/runtime unavailable or missing permissions | Configure Docker/runner and valid access permissions. |
| Container fails to start | Non-existent image tag, registry/network error, insufficient resources | Pin valid image, inspect logs, network, and RAM/disk. |
| `NoClassDefFoundError: PostgreSQLContainer` | Mismatched 1.x/2.x artifacts or imports | Align Testcontainers BOM and package imports. |
| `No qualifying bean of type DataSource` | Missing JDBC starter, driver, or auto-configuration | Check dependencies and DB config. |
| Container starts yet datasource still uses H2 | `@ServiceConnection` not applied | Ensure `@Import`, `spring-boot-testcontainers`, verify JDBC metadata. |
| `Connection refused` on the second test | Cached context but previous class's JUnit container stopped | Use a Spring-managed container or intentionally manage lifecycle. |
| `relation "shipments" does not exist` | Migrations did not run, wrong schema or datasource | Check Flyway/Liquibase logs, `search_path`, and table name. |
| `INSERT ON CONFLICT` syntax error | Invalid SQL or actually hitting another database | Confirm productName `PostgreSQL`, schema, and SQL. |
| `Scenario` test times out even though DB started | Listener not bootstrapped / did not commit / wrong matcher | Check module scope, transactions, and listener logs. |
| Test sees event but cannot read row | Event published before commit, transaction rolled back, or stale read snapshot | Wait for committed DB state instead of event alone. |
| CI runs too slowly | Repeated image pulls, too many containers, heavy migrations | Cache images, reuse valid Spring contexts, split test suites. |
| Two tests interfere with each other | Shared IDs or whole-table cleanup | Use unique IDs and key-scoped cleanup. |

### Short Runbook

1. **Container:** Is Docker running and did the image pull/start succeed?
2. **Connection:** Is `DataSource` truly pointing to the containerized PostgreSQL?
3. **Schema:** Did Flyway/Liquibase create the right tables/constraints?
4. **Module:** Are the target module's repositories and listeners scanned/instantiated?
5. **Transaction:** Did the source event commit, and did the listener encounter an error on an async thread?
6. **Observation:** Is the test waiting for the right `orderId` and final state?
7. **Cleanup:** Is leftover data from prior runs or parallel tests interfering?
8. **CI:** Are runtime, image cache, resource limits, and context lifecycle stable?

If the DB container starts successfully but the test fails, **do not blindly increase the timeout**. Narrow down connection, schema, module, and transaction steps first.

## 18. Quality Gate: Verifying Real DB While Preserving Architectural Boundaries

Architecture check snippet:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's actual Spring Boot application class. `ApplicationModules.verify()` detects invalid dependencies, internal package access, and violated module rules; it does **not** require Docker or PostgreSQL.

Conversely, `ShippingPostgresScenarioTests` checks real repositories/listeners/transactions without verifying all inter-module dependency rules.

A practical quality gate:

```mermaid
flowchart LR
    A["Commit / Pull request"] --> B["Fast unit tests"]
    B --> C["ApplicationModules.verify"]
    C --> D["@ApplicationModuleTest (containerless)"]
    D --> E["@ApplicationModuleTest + PostgreSQL Testcontainers"]
    E --> F["Broker / external integration tests if needed"]
    F --> G["Allow merge / release"]
```

**Note:** which layers run at each pipeline stage depends on CI budget and risk level. If production logic relies on PostgreSQL dialect/transactions, container tests should be an **appropriate regression gate**, not merely run ad hoc.

### Pre-Completion Checklist

- [ ] Test resides in the target module's package.
- [ ] Know which `@ApplicationModuleTest` mode is active and whether the needed listeners/repositories are included.
- [ ] Testcontainers, JDBC driver, and Spring Boot dependencies share a compatible version set.
- [ ] Container declared in `@TestConfiguration` and imported.
- [ ] `@ServiceConnection` creates a datasource pointing to the right container; metadata verified.
- [ ] No hardcoded host/port or production username/password.
- [ ] Real migrations applied; tables, indexes, and constraints match.
- [ ] Repository queries execute against the real PostgreSQL dialect.
- [ ] `Scenario` triggers the event/service once and waits for committed state.
- [ ] Required Given data committed before async listeners execute.
- [ ] Transactional cleanup by ID present without deleting other tests' global state.
- [ ] Event emission not confused with DB commit.
- [ ] Context caching / container lifecycle accounted for.
- [ ] CI runner has container runtime, images, and required resources.
- [ ] `ApplicationModules.verify()` exists independently of DB infrastructure.

## 19. Practice Exercises

Based on the shipping module and PostgreSQL container in this lesson:

1. **Selecting the module:** A test is placed in `com.acme.order` to test `ShippingHandler` in `com.acme.shipping`. Why might default `@ApplicationModuleTest` fail to boot the handler? Move the test appropriately.
2. **Dependencies:** Write the Maven dependency list needed for Spring Modulith testing, JDBC, the PostgreSQL driver, Spring Boot service connection, and Testcontainers PostgreSQL 2.x.
3. **Container config:** Create a `@TestConfiguration` with `@Bean @ServiceConnection PostgreSQLContainer` using a pinned image. Why don't you call `start()` manually?
4. **Import:** Add `@Import(ShippingPostgresTestConfig.class)` to `@ApplicationModuleTest`. Explain its effect when component scanning is scoped to a module.
5. **Real connection:** Write a test using `DataSource.getConnection().getMetaData().getDatabaseProductName()` to verify it is PostgreSQL.
6. **Migrations:** Add a migration creating the `shipments` table with `UUID PRIMARY KEY` and `status`. How do you verify migrations ran against the right datasource?
7. **Repository:** Implement `INSERT ... ON CONFLICT` in the shipping repository and assert two upserts with the same ID still leave only one row.
8. **Event listener:** Write an `@ApplicationModuleListener` receiving `OrderPaid` and calling repository upsert. Why must the test wait for commit?
9. **Scenario:** Write `scenario.publish(new OrderPaid(id))` and `forStateChange(...)` waiting for `READY` without `Thread.sleep`.
10. **Committed Given:** A test creates an `orders` record in an uncommitted transaction and publishes an event. Explain why a listener in another transaction might not see the record.
11. **Lifecycle:** A JUnit `static @Container` stops after class A, while the Spring context remains cached. What error can test class B encounter and how do you fix it?
12. **Custom datasource:** An application has two `DataSource` beans. Why might `spring.datasource.url` alone be insufficient to connect specifically to shipping's database?
13. **Isolation:** Two tests sharing a PostgreSQL container run in parallel. Replace `deleteAll()` with cleanup by `orderId` and explain the benefits.
14. **CI:** Design a job requiring a Docker-compatible runtime, proper image pull permissions, migrations, and `@ApplicationModuleTest`. List three common CI failures unrelated to business code.
15. **Architecture:** The shipping module directly imports `com.acme.order.internal.OrderRepositoryImpl`. A PostgreSQL Scenario test might pass; what check must be added to catch this violation?

**Hints:** (1) place test in shipping module; (2) BOM-compatible dependencies; (3) Boot-managed container lifecycle; (4) loads test config; (5) metadata product name; (6) migrations on the right datasource/schema; (7) `count = 1`; (8) listener runs after commit in another transaction; (9) `READY` state predicate; (10) isolation prevents reading uncommitted data; (11) Spring-managed container bean; (12) explicit bean/qualifier; (13) isolated data; (14) Docker/image/resources; (15) `ApplicationModules.verify()`.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, module bootstrap modes, mocking dependencies, `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, events, commits, and publication registry.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): Spring-managed containers, `@ServiceConnection`, lifecycle, JUnit extension.
- [Spring Boot — Development-time Services](https://docs.spring.io/spring-boot/reference/features/dev-services.html): `@TestConfiguration` for Testcontainers.
- [Testcontainers Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): artifact, image, `PostgreSQLContainer` type, and startup mechanism.
- [Testcontainers Java — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers`, `@Container`.
- [Spring Framework — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): `@DynamicPropertySource`.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring `ApplicationContext` caching across tests.
- [Spring Framework — Transaction Management in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test-managed transactions and rollback.
