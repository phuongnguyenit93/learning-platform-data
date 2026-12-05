# Running Database Tests with Testcontainers

> **Chapter:** Practice Project  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, events, database/integration tests, and CI quality gates.

## 1. Problem Statement: Proving Behavior with Real PostgreSQL, Not Just H2 or Mocks

A Spring Modulith application has three modules: `inventory`, `orders`, and `billing`. `orders` accepts an order request, queries stock via public `StockAvailability`, writes to `placed_orders`, and publishes `OrderPlaced`; `billing` handles the event and writes `billing_receipts`. A unit test with a fake repository can prove invocation logic, yet cannot catch bad SQL, missing constraints, unrolled-back transactions, or listeners failing to write real data.

**Task:** run these tests against **PostgreSQL in Testcontainers**, using the exact SQL migrations the application will deploy. Never connect to a production database or leave a manual PostgreSQL instance running on a fixed port.

| Scenario | Given | When | Then Verified Against Database |
| --- | --- | --- | --- |
| DB-01 — successful order | Sufficient stock for SKU, fresh order ID | `OrderManagement.place(...)` | Exactly one order row and one billing receipt |
| DB-02 — out of stock | Rejected SKU | `place(...)` | No order row and no receipt |
| DB-03 — SQL constraint | `amount_minor = 0` | Direct row insert | PostgreSQL rejects via constraint |
| DB-04 — listener failure | Test listener throws exception after producer writes | `place(...)` | Transaction rolls back, no order/receipt remains |
| DB-05 — event redelivery | Same `eventId` and payload | Re-publish same `OrderPlaced` | Consumer receipt count does not grow to two |
| DB-06 — module scope | `orders` module with `inventory` stub | `@ApplicationModuleTest` invokes service | `placed_orders` table and `PublishedEvents` accurate; never assumes `billing` runs |

**Acceptance deliverables:** tests are discovered in the JUnit report, genuinely run against the Testcontainers-supplied JDBC URL, Flyway applies migrations, assertions observe **committed state**, and CI FAILs when any behavior or module structure is violated.

**Limitation:** This lesson focuses on **database integration verification**. Testcontainers PostgreSQL verifies real SQL/constraints/transactions, yet by itself does not prove broker delivery, exactly-once processing, distributed transactions, or production performance.

## 2. Build Configuration and Required Testcontainers Infrastructure

### 2.1. Choosing a Compatible Version Stack

The example uses Java 21, Spring Boot 3.x with `@ServiceConnection`, Spring Modulith test support, JDBC, PostgreSQL, Flyway, and JUnit Jupiter. Use the chosen version's BOM/parent to manage versions; **never** mix random Spring Boot/Modulith/Flyway/Testcontainers versions from unrelated guides.

Key `pom.xml` dependencies (placed inside `<dependencies>`; parent/BOM already configured):

```xml
<!-- Runtime: real JDBC and migrations. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
<dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-core</artifactId>
</dependency>
<!-- Needed for Flyway generations that split out PostgreSQL database support. -->
<dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-database-postgresql</artifactId>
</dependency>

<!-- Spring Modulith core + test. -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<!-- Integration test with Spring-managed Testcontainers bean. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
</dependency>
```

Spring Modulith requires a BOM compatible with the Spring Boot parent. The snippet above is a **dependency fragment**, not a complete POM. If the app also uses web endpoints, add `spring-boot-starter-web`; it is **not mandatory** to test services/databases directly as in this lesson.

### 2.2. Test Runner Must Have a Container Runtime

- Docker Engine, Docker Desktop, or a runtime configured and supported by Testcontainers.
- Permissions to launch containers and pull `postgres:16-alpine` or an organization-approved PostgreSQL image.
- Adequate CPU/RAM resources and image registry connectivity.
- No local PostgreSQL installation needed, and never create test databases inside a production cluster.

If no container runtime is available, tests must fail explicitly — **never** silently fall back to H2 and still count as a passing PostgreSQL gate.

### 2.3. Naming Test Classes So the Build Actually Runs Them

In this lesson, name classes ending in `Test`, e.g., `ShopDatabasePostgresTest`, `OrderRollbackPostgresTest`, `OrdersModulePostgresTest`. This matches standard Maven Surefire/JUnit Platform discovery conventions. If a team uses the `*IT` suffix, configure Maven Failsafe or a Gradle `integrationTest` task and wire it into the CI quality gate.

### 2.4. Datasource Configuration: Never Hardcode Host or Port

Do not write:

```yaml
# Anti-pattern in Testcontainers integration tests:
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop_test
    username: postgres
    password: secret
```

A container can use a dynamic host/mapped port. Static configuration easily points at a database outside the container by mistake. Instead, `@ServiceConnection` in section 5 supplies connection details to Spring Boot/Flyway.

## 3. Using Real Migrations: PostgreSQL Schema Is a Test Prerequisite

### 3.1. A V1 Migration with Clear Ownership

Create `src/main/resources/db/migration/V1__create_order_and_billing_tables.sql`:

```sql
-- Table owned by the orders module.
CREATE TABLE placed_orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    placed_at TIMESTAMPTZ NOT NULL
);

-- Table owned by the billing module. order_id is an opaque reference.
CREATE TABLE billing_receipts (
    consumer_name VARCHAR(64) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    PRIMARY KEY (consumer_name, event_id)
);
```

Do not add a foreign key to `placed_orders` merely to "make data realistic": cross-module FKs require review of schema ownership, lifecycle, and eventual events. For this synchronous single-database example, `order_id` is kept as an opaque identifier in the public contract.

### 3.2. Why Not Recreate Tables with `@Sql(CREATE TABLE...)`?

If production deploys via Flyway while tests run custom SQL creating different tables, a green test can **mask** migration bugs like missing `NOT NULL`, wrong column names, or missing unique constraints. Run the exact `V1__...sql` against the Testcontainers database; query `flyway_schema_history` or check migration logs to verify migrations actually executed.

### 3.3. Configuring Migrations and Avoiding Double Initialization

In `src/main/resources/application.yml` of the practice project:

```yaml
spring:
  application:
    name: shop-testcontainers-demo
  flyway:
    enabled: true
  sql:
    init:
      mode: never
```

Flyway activates when its dependencies are present, discovering migrations under `classpath:db/migration` by convention. Disable basic `schema.sql`/`data.sql` initialization to avoid creating tables **twice** if an older project still has bootstrap SQL files.

Never embed production JDBC URLs or credentials into test `application.yml`. In production deployments, datasources come from external secrets/configuration; in integration tests, `@ServiceConnection` supplies them from the container.

### 3.4. Verifying the Real DB Engine and Data Types

PostgreSQL `UUID` and `TIMESTAMPTZ` behave differently from several H2 modes; `ON CONFLICT (consumer_name,event_id) DO NOTHING` in section 4 is PostgreSQL-specific. That is precisely why DB integration tests should run on a PostgreSQL container. Still, a single PostgreSQL container remains **a test instance**, not inherently equivalent to production settings for replication, isolation, or concurrent load.

## 4. Minimal Java Code for the Order → Receipt Flow

Build only the collaborators needed to prove database effects. Do not add HTTP controllers, customer/payment graphs, or brokers for this scenario.

### 4.1. Three-Module Structure

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/FixedStockAvailability.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   ├── OrderManagement.java
│   └── internal/JdbcOrderStore.java
└── billing/
    └── internal/JdbcBillingListener.java

src/test/java/com/example/shop/
├── PostgresTestConfig.java
├── ShopDatabasePostgresTest.java
├── OrderRollbackPostgresTest.java
├── ModuleArchitectureTest.java
└── orders/OrdersModulePostgresTest.java
```

`src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

### 4.2. Public `inventory` API and Sample Adapter

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean hasStock(String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/internal/FixedStockAvailability.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import org.springframework.stereotype.Component;

@Component
public class FixedStockAvailability implements StockAvailability {
    @Override
    public boolean hasStock(String sku, int quantity) {
        return "SKU-001".equals(sku)
                && quantity > 0 && quantity <= 10;
    }
}
```

In this project, `inventory` intentionally uses a simple stock adapter **without** adding a stock table. That keeps database tests focused on the two tables written by `orders` and `billing`. `orders` imports only public `inventory.StockAvailability`.

### 4.3. Command and Public Event of `orders`

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity, long amountMinor
) {
    public PlaceOrderCommand {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0 || amountMinor <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }
}
```

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity,
        long amountMinor,
        Instant occurredAt
) {}
```

`eventId` is distinct from `orderId`: a redelivered event retains its original `eventId`, whereas a new business event receives its own ID. `amountMinor` is an integer in minor currency units by assumption rather than a `double`; the sample code does not yet handle multiple currencies.

### 4.4. JDBC Repository Owned by `orders`

`src/main/java/com/example/shop/orders/internal/JdbcOrderStore.java`:

```java
package com.example.shop.orders.internal;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class JdbcOrderStore {

    private final JdbcTemplate jdbc;

    public JdbcOrderStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void save(UUID orderId, String sku, int quantity,
                     long amountMinor, Instant placedAt) {
        jdbc.update(
            "INSERT INTO placed_orders "
                + "(id, sku, quantity, amount_minor, placed_at) "
                + "VALUES (?, ?, ?, ?, ?)",
            orderId, sku, quantity, amountMinor,
            Timestamp.from(placedAt)
        );
    }
}
```

`JdbcOrderStore` resides in `orders.internal`, yet `OrderManagement` in the same module is allowed to use it. The `billing` module must not import `orders`' repository.

### 4.5. Application Service with Transaction and Event Publication

`src/main/java/com/example/shop/orders/OrderManagement.java`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import com.example.shop.inventory.StockAvailability;
import com.example.shop.orders.internal.JdbcOrderStore;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {

    private final StockAvailability stock;
    private final JdbcOrderStore store;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderManagement(
            StockAvailability stock,
            JdbcOrderStore store,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.store = store;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public OrderPlaced place(PlaceOrderCommand command) {
        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        Instant now = clock.instant();
        store.save(command.orderId(), command.sku(), command.quantity(),
                command.amountMinor(), now);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(), command.orderId(),
                command.sku(), command.quantity(),
                command.amountMinor(), now
        );
        publisher.publishEvent(event);
        return event;
    }
}
```

### 4.6. Synchronous Listener Owned by `billing`

`src/main/java/com/example/shop/billing/internal/JdbcBillingListener.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
public class JdbcBillingListener {

    private final JdbcTemplate jdbc;

    public JdbcBillingListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @EventListener
    public void on(OrderPlaced event) {
        jdbc.update(
            "INSERT INTO billing_receipts "
                + "(consumer_name, event_id, order_id, amount_minor) "
                + "VALUES (?, ?, ?, ?) "
                + "ON CONFLICT (consumer_name, event_id) DO NOTHING",
            "billing", event.eventId(),
            event.orderId(), event.amountMinor()
        );
    }
}
```

With Spring's default synchronous event multicaster, the listener runs on the `publishEvent` call thread. `JdbcTemplate` uses the same DataSource and joins the open transaction when the service is invoked through a Spring proxy. A runtime exception thrown by the listener can cause the transaction to roll back. **Do not switch to an async/after-commit listener and keep these assumptions unchanged.**

`ON CONFLICT DO NOTHING` demonstrates receipt deduplication for **the same consumer/eventId**, yet does not check payload mismatches if an `eventId` is reused with different contents; production consumers need conflict detection policies and must execute business effects inside the same transaction appropriately.

## 5. Bootstrapping PostgreSQL with `@ServiceConnection` in Tests

### 5.1. Test-Only Container Configuration

Create `src/test/java/com/example/shop/PostgresTestConfig.java`:

```java
package com.example.shop;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName("shop_it")
                .withUsername("shop_test")
                .withPassword("test_only_password");
    }

    @Bean
    @Primary
    Clock fixedDbTestClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T09:00:00Z"),
                ZoneOffset.UTC
        );
    }
}
```

This is the **Spring-managed Testcontainers bean** pattern: Spring Boot test support manages container lifecycle; `@ServiceConnection` recognizes `PostgreSQLContainer` and supplies connection details for DataSource/Flyway. Never put JUnit extension's `@Container`/`@Testcontainers` on this bean — that is **a different pattern**.

The test password above is strictly for **disposable containers**, never production credentials. Never copy production database dumps or real secrets into images.

### 5.2. Explicit Import in Each Test Context

```java
@SpringBootTest
@Import(PostgresTestConfig.class)
class ShopDatabasePostgresTest {
    // Tests in section 6.
}
```

This is an **annotation fragment** for the complete class in the next section. `@TestConfiguration` is not component-scanned automatically like production configuration, so `@Import` makes the container configuration explicit in tests.

A Spring-cached `ApplicationContext` may reuse the configured container bean; two distinct contexts may start two separate containers. **Never assume** each JUnit method automatically gets a completely clean database just because Testcontainers is used. You still need distinct scenario IDs and cleanup or transaction isolation.

### 5.3. How to Prove PostgreSQL Is Used Instead of H2

In a test with `@Autowired JdbcTemplate jdbc`:

```java
String dbProduct = jdbc.execute(
        (java.sql.Connection conn) ->
                conn.getMetaData().getDatabaseProductName());

assertEquals("PostgreSQL", dbProduct);
```

This is a **JUnit fragment** requiring `assertEquals` to be imported. Placing an engine assertion inside the full integration test prevents "Testcontainers failed to boot yet the test stayed green by falling back to H2." You can also check Flyway history:

```java
Integer migrations = jdbc.queryForObject(
    "SELECT COUNT(*) FROM flyway_schema_history WHERE success = TRUE",
    Integer.class);
assertTrue(migrations >= 1);
```

The snippet above assumes Flyway keeps history in the default schema; if `spring.flyway.table` or the history schema is customized, query matching your actual configuration.

### 5.4. Alternative Pattern: `@Testcontainers` + `@DynamicPropertySource`

When a project does not yet use Spring Boot `@ServiceConnection` or wants JUnit's extension to manage lifecycle, an **alternative** pattern can be used (never mix both for the same container):

```java
@Testcontainers
@SpringBootTest
class AlternativePostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
    }
}
```

This **alternative illustration** requires Spring Test imports, Testcontainers JUnit Jupiter, and dependency `org.testcontainers:junit-jupiter`. When choosing this pattern, ensure Flyway uses the same DataSource. For the main lesson, we use `@ServiceConnection` from section 5.1 and do not paste this alternative class into the project.

### 5.5. Why Not Share One Static Container Across the Whole Test Suite?

Reusing a container can cut boot time, yet sharing database state makes tests order-dependent. To optimize safely, manage **per-class schemas, unique IDs, transactions/cleanup**, and prevent one test from altering another's migration history. Optimize only after proving tests are independent in CI.

## 6. Full Integration Test: One Transaction Creating Both Order and Billing Receipt

### 6.1. JUnit Observing Committed State

Create `src/test/java/com/example/shop/ShopDatabasePostgresTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.*;

import java.sql.Timestamp;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrderCommand;

@SpringBootTest
@Import(PostgresTestConfig.class)
class ShopDatabasePostgresTest {

    @Autowired
    OrderManagement orders;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    ApplicationEventPublisher publisher;

    private int orderRows(UUID id) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM placed_orders WHERE id = ?",
            Integer.class, id);
    }

    private int receiptRows(UUID orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM billing_receipts WHERE order_id = ?",
            Integer.class, orderId);
    }

    private void removeScenario(UUID id) {
        jdbc.update(
                "DELETE FROM billing_receipts WHERE order_id = ?", id);
        jdbc.update(
                "DELETE FROM placed_orders WHERE id = ?", id);
    }

    @Test
    void storesOrderAndBillingReceiptOnPostgres() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2, 1599L);

        try {
            OrderPlaced published = orders.place(command);

            assertEquals(orderId, published.orderId());
            assertNotEquals(orderId, published.eventId());
            assertEquals(1, orderRows(orderId));
            assertEquals(1, receiptRows(orderId));

            Long storedAmount = jdbc.queryForObject(
                "SELECT amount_minor FROM placed_orders WHERE id = ?",
                Long.class, orderId);
            assertNotNull(storedAmount);
            assertEquals(1599L, storedAmount.longValue());

            Timestamp storedTime = jdbc.queryForObject(
                "SELECT placed_at FROM placed_orders WHERE id = ?",
                Timestamp.class, orderId);
            assertNotNull(storedTime);
            assertEquals(published.occurredAt(),
                    storedTime.toInstant());

            UUID recordedEventId = jdbc.queryForObject(
                "SELECT event_id FROM billing_receipts "
                    + "WHERE order_id = ?",
                UUID.class, orderId);
            assertEquals(published.eventId(), recordedEventId);
        } finally {
            removeScenario(orderId);
        }
    }

    @Test
    void outOfStockLeavesNoOrderOrReceipt() {
        UUID orderId = UUID.randomUUID();

        try {
            IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> orders.place(new PlaceOrderCommand(
                        orderId, "SKU-OUT", 1, 999L)));

            assertEquals("OUT_OF_STOCK", failure.getMessage());
            assertEquals(0, orderRows(orderId));
            assertEquals(0, receiptRows(orderId));
        } finally {
            removeScenario(orderId);
        }
    }

    @Test
    void redeliveryOfSameEventDoesNotDuplicateReceipt() {
        UUID orderId = UUID.randomUUID();

        try {
            OrderPlaced event = orders.place(
                    new PlaceOrderCommand(
                            orderId, "SKU-001", 1, 1000L));

            // Simulates redelivery with the exact same eventId/payload.
            publisher.publishEvent(event);

            assertEquals(1, orderRows(orderId));
            assertEquals(1, receiptRows(orderId));

            UUID storedId = jdbc.queryForObject(
                "SELECT event_id FROM billing_receipts "
                    + "WHERE order_id = ?",
                UUID.class, orderId);
            assertEquals(event.eventId(), storedId);
        } finally {
            removeScenario(orderId);
        }
    }
}
```

**Why not annotate the test class with `@Transactional`?** If the JUnit method is wrapped in a transaction rolled back by the framework at test end, queries on **the same connection** can read uncommitted writes and create the illusion that producer/billing committed cleanly. Here the service runs through a Spring-managed proxy; once `orders.place(...)` returns, the service transaction has finished, and the test queries via JDBC outside any test transaction.

### 6.2. Substance Verified by the Three Tests

| Test | What It Asserts | Faults It Can Catch |
| --- | --- | --- |
| Success | DB row + receipt, amount, timestamp, and linked event ID | Bad SQL mapping, missing listener, DB write omitted |
| Out of stock | Zero rows after business rejection | Saving or publishing before checking stock |
| Redelivery | Two publish attempts of same logical event, one receipt | Missing unique/`ON CONFLICT`, duplicate side effects |

Row counts are queried by each scenario's own `orderId`. Assertions are independent of whether the database holds rows from other tests. In parallel test suites, random UUID collisions are exceedingly rare, yet **do not** substitute for proper schema/cleanup scoping.

### 6.3. Precisely Defining the Level of Deduplication Tested

The redelivery test proves **no second `billing_receipts` row is inserted for the same `eventId`** in the demo implementation. It **does not** prove:

- Two events with different IDs for the same order will not create two business charges.
- Same event ID with modified semantic payload is detected.
- Two concurrent consumer instances maintain full external side-effect exactly-once guarantees.
- Events survive a crash between publish and commit.

To extend further, add consumer scope + payload digest/contract conflict checks, transactional receipt–business effect atomicity, and PostgreSQL concurrency tests. Never label it "exactly-once" solely because `receiptRows == 1`.

### 6.4. Verifying Engine and Migrations Inside the Suite Itself

Add a test when setup carries fallback risk:

```java
@Test
void databaseIsPostgresWithAppliedFlywayMigration() {
    String engine = jdbc.execute(
            (java.sql.Connection conn) ->
                    conn.getMetaData().getDatabaseProductName());

    assertEquals("PostgreSQL", engine);
    Integer migrations = jdbc.queryForObject(
            "SELECT COUNT(*) FROM flyway_schema_history "
                + "WHERE success = TRUE",
            Integer.class);
    assertTrue(migrations != null && migrations >= 1);
}
```

This is an additional method inside `ShopDatabasePostgresTest`, using the autowired `jdbc`. If a project customizes Flyway's history schema/table or does not use Flyway, adjust the check accordingly; **never** drop the engine check and keep calling it a PostgreSQL integration suite.

## 7. PostgreSQL Constraints and Rollback: Forcing Faults at the Exact Moment

### 7.1. Testing Database Rules in the Database, Not Only Java Constructors

The `PlaceOrderCommand` constructor rejects `amountMinor <= 0`; calling the constructor with 0 tests only application validation. To know whether the migration created `CHECK (amount_minor > 0)`, send an invalid value **directly to PostgreSQL**.

Add to `ShopDatabasePostgresTest`:

```java
@Test
void postgresRejectsInvalidAmountRegardlessOfJavaValidation() {
    UUID orderId = UUID.randomUUID();

    try {
        assertThrows(
            org.springframework.dao.DataIntegrityViolationException.class,
            () -> jdbc.update(
                "INSERT INTO placed_orders "
                    + "(id, sku, quantity, amount_minor, placed_at) "
                    + "VALUES (?, ?, ?, ?, ?)",
                orderId, "SKU-001", 1, 0L,
                Timestamp.from(
                    java.time.Instant.parse("2026-01-01T09:00:00Z"))
            )
        );

        assertEquals(0, orderRows(orderId));
    } finally {
        removeScenario(orderId);
    }
}
```

Because the test method **does not** have an enclosing `@Transactional`, the failing statement runs in an auto-commit transaction and does not leave a PostgreSQL test transaction in an aborted state. If you add `@Transactional` to the test and catch `DataIntegrityViolationException` inside it, subsequent SQL statements in that same transaction can fail with `current transaction is aborted`; in that case, manage transaction boundaries/rollbacks properly.

**Preventing false positives:** `DataIntegrityViolationException` can originate from many constraints. In critical tests, inspect the driver's SQLState/constraint name and create a **positive control** inserting the exact same fields except `amount_minor`; do not assert an exception alone and conclude the intended CHECK constraint fired. The goal is testing **the expected constraint**, not some accidental error.

### 7.2. Fault Injection After the Order Has Been Inserted

If an error occurs in a `billing` listener after `orders` has inserted its row, does the transaction roll back both tables? Add a **test-only event listener** throwing a runtime exception. Never alter production code just to induce failures.

`src/test/java/com/example/shop/OrderRollbackPostgresTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.orders.OrderManagement;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.PlaceOrderCommand;

@SpringBootTest
@Import({
        PostgresTestConfig.class,
        OrderRollbackPostgresTest.FailureOnlyInTest.class
})
class OrderRollbackPostgresTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class FailureOnlyInTest {

        @Bean
        ThrowingListener throwingOrderPlacedListener() {
            return new ThrowingListener();
        }
    }

    static class ThrowingListener {

        @EventListener
        public void on(OrderPlaced event) {
            throw new IllegalStateException("TEST_LISTENER_FAILURE");
        }
    }

    @Autowired
    OrderManagement orders;

    @Autowired
    JdbcTemplate jdbc;

    private int count(String table, UUID orderId) {
        String sql = switch (table) {
            case "placed_orders" ->
                "SELECT COUNT(*) FROM placed_orders WHERE id = ?";
            case "billing_receipts" ->
                "SELECT COUNT(*) FROM billing_receipts WHERE order_id = ?";
            default -> throw new IllegalArgumentException("Invalid table");
        };
        return jdbc.queryForObject(sql, Integer.class, orderId);
    }

    @Test
    void listenerFailureRollsBackOrderAndAnyReceipt() {
        UUID id = UUID.randomUUID();
        try {
            IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> orders.place(new PlaceOrderCommand(
                        id, "SKU-001", 2, 1599L)));

            assertEquals(
                    "TEST_LISTENER_FAILURE", failure.getMessage());
            assertEquals(0, count("placed_orders", id));
            assertEquals(0, count("billing_receipts", id));
        } finally {
            jdbc.update(
                "DELETE FROM billing_receipts WHERE order_id = ?", id);
            jdbc.update(
                "DELETE FROM placed_orders WHERE id = ?", id);
        }
    }
}
```

**Evidence obtained:** The order row is inserted before `publishEvent`; a synchronous listener throws an exception; `@Transactional` on the Spring-managed `OrderManagement` rolls back, so when the method throws, the test queries PostgreSQL and sees zero order rows. If the `billing` listener wrote a receipt before the failing listener ran, the receipt must also roll back because it shared the same transaction.

**Important limitation:** Listener invocation order is not guaranteed in this example, so the test does not prove `JdbcBillingListener` wrote a receipt **before** the fault. It proves the final state is 0/0 and the fault occurred after order insert. To prove specifically that **a written receipt was rolled back**, you need a test harness controlling ordering (`@Order`, transaction observers, instrumentation) suited to the runtime; never infer more from a 0/0 assertion.

### 7.3. Difference When Replacing the Listener with After-Commit/Async

When switching to `@TransactionalEventListener(phase = AFTER_COMMIT)`, `@ApplicationModuleListener`, or an asynchronous broker:

- The order transaction may already have committed **before** the billing listener runs.
- A post-commit billing failure cannot roll back the original order transaction as in section 7.2.
- Tests must wait for effects by ID/timeout and test retry/idempotency.
- A publication registry/outbox or durable mechanism is needed if event loss must be prevented.

Do not keep the "0 orders / 0 receipts after listener failure" test unchanged while switching to async annotations and then think the new design is broken; when transaction architecture changes, **expected behavior must also be redefined**.

## 8. `@ApplicationModuleTest` Using a PostgreSQL Container and `PublishedEvents`

The full integration test in section 6 boots all three modules; `@ApplicationModuleTest` tests **the `orders` module** with the dependency from `inventory` replaced by a public test stub. Real PostgreSQL is still used because `orders.internal.JdbcOrderStore` is a production bean whose mapping must be verified.

### 8.1. Testing the `orders` Module Independently of the `billing` Listener

`src/test/java/com/example/shop/orders/OrdersModulePostgresTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import com.example.shop.PostgresTestConfig;
import com.example.shop.inventory.StockAvailability;

@ApplicationModuleTest
@Import({
        PostgresTestConfig.class,
        OrdersModulePostgresTest.StockStub.class
})
class OrdersModulePostgresTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class StockStub {

        @Bean
        StockAvailability availableStockForModuleTest() {
            return (sku, quantity) -> true;
        }
    }

    @Autowired
    OrderManagement orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void databaseRowAndPublishedEventAgree(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-TEST", 3, 3000L);

        try {
            OrderPlaced returned = orders.place(command);

            assertThat(returned.orderId()).isEqualTo(orderId);
            assertThat(returned.sku()).isEqualTo("SKU-TEST");
            assertThat(returned.quantity()).isEqualTo(3);

            Long persistedAmount = jdbc.queryForObject(
                "SELECT amount_minor FROM placed_orders WHERE id = ?",
                Long.class, orderId);
            assertThat(persistedAmount).isEqualTo(3000L);

            assertThat(events.ofType(OrderPlaced.class))
                    .anySatisfy(event -> {
                        assertThat(event.orderId()).isEqualTo(orderId);
                        assertThat(event.eventId())
                                .isEqualTo(returned.eventId());
                        assertThat(event.amountMinor()).isEqualTo(3000L);
                    });

            Integer receiptCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM billing_receipts "
                    + "WHERE order_id = ?",
                Integer.class, orderId);
            assertThat(receiptCount).isZero();
        } finally {
            jdbc.update(
                "DELETE FROM billing_receipts WHERE order_id = ?",
                orderId);
            jdbc.update(
                "DELETE FROM placed_orders WHERE id = ?",
                orderId);
        }
    }
}
```

**Why is the `billing` table still in the DB?** Flyway runs the application's migrations on the fresh database, creating both tables; however, `@ApplicationModuleTest` defaults to bootstrapping **`orders` module beans** without booting the `billing` consumer. Hence under default test isolation, the receipt count for this order ID is 0. A database containing schemas for multiple modules **does not mean** listeners from other modules were booted.

### 8.2. What Does This Test Protect?

| Aspect | Proven | Not Proven |
| --- | --- | --- |
| `@ApplicationModuleTest` | `orders` service and repository run inside a module-scoped context | `billing` subscriber / full flow |
| PostgreSQL + Flyway | SQL mapping and `placed_orders` table are real | Distributed database semantics |
| `PublishedEvents` | Event is published with accurate ID/amount | Consumer committed a receipt |
| `StockAvailability` stub | `orders` module calls the public inventory port | Real inventory adapter / stock DB |
| Receipt count 0 | No `billing` listener effect occurred in this test | Production lacks billing or lost the event |

`anySatisfy` checks only **at least one matching event**. If the contract requires exactly one event, add a cardinality assertion matching the `PublishedEvents` API in your current version rather than inferring it from `anySatisfy`.

### 8.3. Adding a Containerless Architectural Test

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Do not import `PostgresTestConfig` into the structural test.** It only analyzes module dependencies and needs no JDBC. If a developer makes `billing` import `orders.internal.JdbcOrderStore` or creates a module cycle, `verify()` must FAIL even while PostgreSQL tests might still PASS. Conversely, a passing `verify()` does not guarantee Flyway/SQL is right.

### 8.4. Choosing the Test Tier by Question

```text
Structural:
  ApplicationModules.verify()
  No PostgreSQL container needed.

Module + DB:
  @ApplicationModuleTest(orders)
  PostgreSQL + Flyway + PublishedEvents
  Stub StockAvailability via public API.

Full integration:
  @SpringBootTest
  PostgreSQL + Flyway + 3 modules
  Verify order/receipt after transaction commit.
```

These are three complementary pieces of evidence; never collapse them into **one** giant `@SpringBootTest` and drop structural/module tests.

## 9. Isolating Test Data, Container Lifecycle, and Transaction Boundaries

Testcontainers creates a runtime-accurate database, yet **does not automatically provide JUnit method-level data isolation**. Spring caching `ApplicationContext`, reusing containers, or running tests in parallel can leave rows behind and cause false positives or false negatives if fixtures are unmanaged.

### 9.1. An Isolation Decision Table

| Situation | Recommended Approach | Do Not Assume |
| --- | --- | --- |
| One test inserts one order | Unique UUID; query/clean up by that ID | Database is always empty due to fresh container |
| Test fails before cleanup | `try/finally` + database/schema reset when needed | `@DirtiesContext` automatically wipes every DB row |
| Tests run in parallel | Distinct IDs, avoid full-table deletes, verify transaction scopes | `DELETE FROM placed_orders` without `WHERE` is safe |
| Module and full integration contexts | Container bean imported into proper contexts | Two contexts always share the same lifecycle/container |
| Retry of same event | Preserve `eventId` and semantic payload | Generating a new event UUID still counts as redelivery |
| DB constraint negative case | Run failing statement outside test tx or handle rollback explicitly | You can keep running SQL inside an aborted PostgreSQL tx |
| Assert committed state | Omit `@Transactional` on the test when verifying service commit | Seeing rows on the same test connection proves commit |

### 9.2. `@Transactional` on the Service vs. on the Test Are Two Different Things

```text
Without @Transactional on the JUnit method:

  Test -> Spring proxy OrderManagement.place(...)
         BEGIN
         INSERT placed_orders
         PUBLISH synchronous OrderPlaced
         INSERT billing_receipts
         COMMIT
  Test -> SELECT rows (separate transaction)
         Assert committed state

With @Transactional on the JUnit method:

  Test BEGIN
    -> place(...) joins the test transaction
    -> SELECT sees uncommitted rows of the same transaction
  Test ROLLBACK
```

Do not use the second pattern to conclude the service committed both tables. It works for tests needing rollback isolation, yet **cannot** prove commit timing or post-commit listener semantics.

### 9.3. Why Not Use `@DirtiesContext` to "Fix" Stale Data?

`@DirtiesContext` evicts the Spring context from cache; with container beans, it can stop the container and spin up a new context/database next time. It carries startup overhead and is **not** a general cleanup strategy for Testcontainers. If tests leave rows behind without cleaning up by ID, fix data isolation first.

### 9.4. Difference Between Test-Only Seeds and Migrations

Migrations establish the **right schema**. Fixtures establish the **right scenario state**. Never put 10,000 orders inside `V1__...sql` just so one test has data; doing so forces every context to load heavy datasets and couples tests to initial state.

For small database tests:

1. Flyway creates schema and constraints.
2. The test method generates per-case `orderId` and `eventId`.
3. Call the production service or insert targeted seeds at the appropriate layer.
4. Query by ID to assert.
5. Clean up only the scenario's rows.

When migration compatibility with historical data is needed, spin up a **separate database at the older version**, seed V1 rows, and then run the new migration. Never use a DB already auto-migrated to V2 before `@BeforeEach` to fake a "V1 → V2" upgrade.

### 9.5. Optimizing Testcontainers Only After Tests Are Correct

A new container image may require an initial pull, followed by PostgreSQL/Flyway startup before tests run. Valid optimizations:

- Keep test classes sharing the same context configuration when possible to leverage Spring context caching.
- Use Testcontainers reusable mode **only** with proper isolation/cleanup policies; do not assume it is a safe CI default.
- Avoid spinning up multiple containers for scenarios that do not need multiple DBs.
- Split unit/structural tests (containerless) from DB integration tests (container-backed) so failures classify cleanly.

**Never swap PostgreSQL back to H2 just to shorten CI time** when the exercise's goal is verifying PostgreSQL-specific SQL, constraints, and transactions.

## 10. Running with Maven/Gradle and Setting Up the CI Quality Gate

### 10.1. Local Commands for One Build Tool

Maven Wrapper:

```bash
# Structural test: does not start a database container.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run database integration tests named *Test.
./mvnw -B -Dtest=ShopDatabasePostgresTest,OrderRollbackPostgresTest,OrdersModulePostgresTest test

# Run the full quality gate wired into the lifecycle.
./mvnw -B verify
```

If the project uses Gradle with `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ShopDatabasePostgresTest'
./gradlew test --tests 'com.example.shop.OrderRollbackPostgresTest'
./gradlew test --tests 'com.example.shop.orders.OrdersModulePostgresTest'
./gradlew check
```

You do not need to run both Maven and Gradle. For a custom Gradle `integrationTest` task, wire it into `check` or CI required jobs; for Maven classes named `*IT`, configure Failsafe/plugin lifecycle properly. Never rename test classes so JUnit stops discovering them and call the resulting green build a pass.

### 10.2. Illustrative CI Workflow

Example GitHub Actions running on a Docker-capable runner:

```yaml
name: modulith-postgres-test

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Run architecture, module and PostgreSQL tests
        run: ./mvnw -B verify
```

This workflow belongs to the **practice project**; copy it only when the repository has Maven Wrapper, build dependencies, and a Docker-compatible runner. In enterprise CI, pin actions per security policy, configure caching/registries, and set the `verify` job as a **required check**. CI does not need to launch a separate PostgreSQL service on a fixed port when Testcontainers manages the container.

### 10.3. Minimum Evidence Required in the JUnit Report

| Test Class | Evidence |
| --- | --- |
| `ModuleArchitectureTest` | `verify()` executed and PASSed |
| `ShopDatabasePostgresTest` | Happy path, out-of-stock, redelivery, constraint, and PostgreSQL engine tests ran |
| `OrderRollbackPostgresTest` | Fault injection rollback test executed |
| `OrdersModulePostgresTest` | `@ApplicationModuleTest`/`PublishedEvents` and DB row checks executed |
| Build/report | Not skipped/`NO-SOURCE`; failures return non-zero exit code |

Check `target/surefire-reports` (Maven) or `build/test-results/<task>` and `build/reports/tests/<task>` (Gradle). Verify **test names + executed test counts**, not just `BUILD SUCCESS`. When Docker is unavailable, database tests must FAIL loudly rather than using `@DisabledIfEnvironmentVariable` to turn an unprepared environment into a green gate.

### 10.4. Common Symptoms When Running Testcontainers

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Container runtime stopped or inaccessible | Start/grant Docker permissions; check Testcontainers runtime settings |
| Image pull fails | Blocked network/registry/tag | Use approved registry/image, check network; never fall back to H2 |
| `Connection refused` to localhost:5432 | Test uses hardcoded JDBC URL instead of service details | Remove URL override; use `@ServiceConnection` |
| `No qualifying bean of type DataSource` | Missing JDBC/driver or service connection | Check dependencies/test config/imports |
| `Flyway unsupported database` | Missing Flyway PostgreSQL support/version | Add DB module and compatible BOM |
| `relation "placed_orders" does not exist` | Migration not applied or wrong schema | Check `db/migration`, Flyway logs/history, active schema |
| `relation already exists` | Both `schema.sql` and Flyway creating tables | Keep only one primary schema mechanism |
| `current transaction is aborted` after failed insert | Caught SQL exception inside unrolled-back PostgreSQL tx | End/roll back transaction before next SQL statement |
| Happy path has order, no receipt | Listener not booted or turned async | Check `@SpringBootTest` full context and listener semantics |
| Module test has unexpected billing receipt | Widened test bootstrap or leftover state | Check module scope, schema cache, IDs, and cleanup |
| CI green yet PostgreSQL tests absent | Surefire/Failsafe/Gradle task missed the tests | Check naming and required jobs |

### 10.5. When Tests Fail, Read in Order

1. **Is a container runtime running?** Check Testcontainers/Docker errors first.
2. **Connected to real PostgreSQL?** Assert JDBC metadata and inspect test connection details.
3. **Did the schema come from migrations?** Check `flyway_schema_history` and DDL constraints.
4. **Did the service run through a Spring proxy?** Check transaction boundaries; never instantiate with `new` for DB tests.
5. **Is the listener synchronous or async?** Confirm commit/observation timing matches the contract.
6. **Is test data isolated?** Unique UUIDs, no whole-table wipes, no leftover receipts.
7. **Does the JUnit report list the tests?** Without executed tests, a green build proves nothing about the DB.

### 10.6. Negative Probes to Verify the Gate Is Genuinely Sensitive

On a test branch only, revert before merging:

| Intentional Change | Expected Failing Test |
| --- | --- |
| Remove `CHECK (amount_minor > 0)` in migration **on a clean DB** | Database constraint negative test |
| Remove `publisher.publishEvent(event)` | Full integration receipt test; module `PublishedEvents` test |
| Remove `@Transactional` on `OrderManagement.place` | Fault injection rollback test |
| Remove `ON CONFLICT DO NOTHING` | Duplicate redelivery test |
| Have `billing` import `orders.internal.JdbcOrderStore` | `ModuleArchitectureTest` |

**Be careful with migrations:** never edit migrations already deployed to production; negative probes belong strictly in practice environments/temporary branches against clean container DBs. For released apps, evolve schemas via subsequent migrations and test V1→V2 upgrades rather than rewriting history.

## 11. Exercises, Acceptance Checklist, and Self-Check Questions

### 11.1. Exercise A — Converting an H2 Test to PostgreSQL Testcontainers

**Context:** An existing project has `@SpringBootTest` with H2 and a row-insert test that never checks the database engine.

Steps:

1. Declare Testcontainers PostgreSQL, `spring-boot-testcontainers`, JDBC driver, and Flyway dependencies.
2. Create `PostgresTestConfig` with `@Bean @ServiceConnection PostgreSQLContainer<?>`.
3. Import the test configuration into the exact `@SpringBootTest` class.
4. Remove static JDBC URLs or H2-only overrides from test configuration.
5. Write assertion `DatabaseMetaData.getDatabaseProductName() == "PostgreSQL"`.
6. Confirm Flyway ran `V1__create_order_and_billing_tables.sql`.

**Evidence to submit:** JUnit report showing the database engine test PASSing and migration logs from the container database, not an external host PostgreSQL.

### 11.2. Exercise B — Verifying Exact Data After Transaction Commit

Steps:

1. Create a `PlaceOrderCommand` with a new `orderId` and in-stock `SKU-001`.
2. Call Spring-managed `OrderManagement.place(...)`.
3. Assert PostgreSQL has exactly one `placed_orders` row for `orderId`.
4. Assert the `billing` consumer receipt has the exact `eventId` returned by the service.
5. Assert `amount_minor` and `placed_at` hold the exact expected values.
6. Repeat with `SKU-OUT`, asserting the exception and zero rows in both tables for that order ID.

**Evidence to submit:** Test methods with SQL assertions/transaction boundaries; per-scenario ID cleanup without deleting other tests' data.

### 11.3. Exercise C — Intentional Constraints and Rollbacks

Steps:

1. Directly insert `amount_minor=0` and prove PostgreSQL rejects it due to the CHECK constraint.
2. Add a test-only listener throwing an exception upon receiving the event.
3. Confirm the order row was inserted **before publish**, yet after the exception zero committed order/receipt rows remain.
4. On a test branch, remove `@Transactional` from the service to see the rollback test turn red.
5. Restore the annotation and re-run the suite.

**Evidence to submit:** Negative tests FAIL for the expected reason under mutation; suite PASSes again on valid code. Never put failure injectors in production source.

### 11.4. Exercise D — How Does a Module Test Differ from a Full Integration Test?

Steps:

1. Place `OrdersModulePostgresTest` in package `com.example.shop.orders`.
2. Use `@ApplicationModuleTest`, import the PostgreSQL test config, and stub `StockAvailability` via the public interface.
3. Check the `placed_orders` DB row and matching event in `PublishedEvents`.
4. Confirm `billing_receipts` has no effect for that order ID **when booted in default standalone mode**.
5. Compare against `ShopDatabasePostgresTest`, which boots all three modules and writes a real receipt.
6. Run `ApplicationModules.verify()` separately without starting a container.

**Evidence to submit:** Comparison table of the three test tiers with reports; explanation of why a structural PASS does not prove SQL/event runtime behavior.

### 11.5. Exercise E — CI and Redelivery

Steps:

1. Re-publish **the same** `OrderPlaced` (keeping `eventId`) and verify receipt count remains one.
2. Temporarily remove `ON CONFLICT DO NOTHING` and re-run the test to confirm the duplicate-key error turns the gate red.
3. Restore the code and confirm engine/migration/integration tests are all discovered by JUnit.
4. Wire Maven `verify` or Gradle `check` (including integration tasks) into a CI required check.
5. Document limitations: simple deduplication does not check payload conflicts or handle durable event delivery yet.

**Evidence to submit:** CI test report, negative probe outcomes, and clear notes on which guarantees are and are not verified.

### 11.6. Acceptance Checklist

**Infrastructure and schema**

- [ ] Tests run against a Testcontainers-managed PostgreSQL image, not a fixed host/port.
- [ ] `@ServiceConnection` takes effect and `DatabaseMetaData` confirms PostgreSQL.
- [ ] No H2 fallback is mistaken for a PostgreSQL test.
- [ ] Flyway uses the application's migrations rather than duplicating schemas via test-only SQL.
- [ ] PostgreSQL driver and Flyway database support versions are compatible.
- [ ] No production credentials, production DB dumps, or external data appear in fixtures.

**Behavior and transactions**

- [ ] Successful orders persist with exact `orderId`, SKU, quantity, amount, and timestamp.
- [ ] Billing receipts carry the exact `eventId` and `orderId` published by the public event.
- [ ] Out-of-stock requests create neither orders nor receipts.
- [ ] PostgreSQL constraints reject invalid data inserted directly by tests.
- [ ] Listener failure after order insert rolls back the current transaction per the synchronous contract.
- [ ] Tests have no outer `@Transactional` around the service when asserting committed state.
- [ ] Redelivery preserves event ID/payload and creates no second receipt.
- [ ] Exactly-once or after-commit claims are never made without corresponding tests.

**Modules and CI**

- [ ] `@ApplicationModuleTest` uses a public inventory stub and never imports `inventory.internal`.
- [ ] `PublishedEvents` verifies real events emitted by the service in the module test.
- [ ] Full `@SpringBootTest` verifies effects across all three modules against PostgreSQL.
- [ ] `ApplicationModules.verify()` runs independently without needing a container.
- [ ] IDs/test data/cleanup are isolated; tests do not depend on execution order.
- [ ] Surefire/Gradle reports show test methods executed, never `skipped` or `NO-SOURCE`.
- [ ] Unavailable Docker/Testcontainers causes the required DB gate to FAIL loudly.
- [ ] CI never uses `skipTests`, `ignoreFailures`, `|| true`, or `continue-on-error` to bypass failures.
- [ ] Negative probes are removed from the production branch before merge.

### 11.7. Self-Check Questions

1. Why is a passing H2 test insufficient to prove `ON CONFLICT DO NOTHING` and PostgreSQL constraints work?
2. What problem does `@ServiceConnection` solve when Testcontainers maps database ports dynamically?
3. What is the difference between a Spring-managed `@Bean PostgreSQLContainer` and JUnit's `@Container`?
4. Why are cleanup/unique UUIDs still needed when a PostgreSQL container starts automatically?
5. What class of bugs does querying `flyway_schema_history` catch?
6. Why should committed-state DB tests not be wrapped in `@Transactional` out of habit?
7. When a synchronous listener throws an exception after order insert, what transaction outcome is expected?
8. Why must the rollback test in section 7 change when switching the listener to after-commit/async?
9. What does `@ApplicationModuleTest` with real PostgreSQL prove that a unit fake repository cannot?
10. Does `PublishedEvents` prove that a receipt committed in `billing`?
11. Why are duplicate `eventId` and duplicate `orderId` two distinct scenarios?
12. When CI reports `BUILD SUCCESS` while `ShopDatabasePostgresTest` is missing from the report, what is the quality gate missing?
13. Removing `@Transactional` from the service on a temporary branch tests the sensitivity of which test?
14. If Docker is not running, why is automatically falling back to H2 the wrong outcome for this lesson's goal?

**Remember:** Testcontainers database tests only have value when genuinely using **a PostgreSQL container + real migrations + real services/repositories/listeners + assertions reading committed state**. In Spring Modulith, combine `@SpringBootTest` for the three-module flow, `@ApplicationModuleTest`/`PublishedEvents` for module contracts, and `ApplicationModules.verify()` for static architecture, then enforce all of them with CI required checks. Never confuse an H2/fake test, a published event, or an uncommitted test transaction with verified database integration evidence.
