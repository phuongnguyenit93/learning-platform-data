# Test Database and Transaction Configuration

Testing module boundaries with Spring Modulith does not stop at "which module is allowed to call which module?" An application module can pass `ApplicationModules.verify()` and still write wrong data, lack transactions, skip migrations, or publish events at the wrong moment. Conversely, a passing database test does not guarantee the code is free of dependencies on internal packages of other modules.

The **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING** combines two kinds of assurance: **architectural** via `ApplicationModules` and dependency rules; and **runtime** via `@ApplicationModuleTest`, repository testing, transactions, events, and integration. This lesson focuses on **test-dedicated database configuration**, understanding commits/rollbacks, choosing Testcontainers, and verifying transaction-bound events in CI quality gates.

Our running example is the `orders` module persisting orders into PostgreSQL via Spring JDBC. The `orders` module depends on the `StockAvailability` interface from the `inventory` module. When testing **`orders`'s own persistence**, we keep `orders`'s database/repository real while optionally mocking `inventory`'s stock port. When testing **`orders–inventory` integration**, we widen the bootstrap scope and use the corresponding database parts of both modules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish logic tests with mocked repositories, single-module database tests, and multi-module integration tests.
2. Choose the `@ApplicationModuleTest` scope (`STANDALONE`, `DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`) fitting your persistence goal.
3. Configure PostgreSQL Testcontainers via `@ServiceConnection` or `@DynamicPropertySource` without hard-coding URLs/ports.
4. Manage schemas with Flyway/Liquibase and seed/clean test data for repeatable runs.
5. Write module tests using **real repositories and transaction managers**, mocking only out-of-scope dependencies.
6. Understand the difference between a **service `@Transactional`** transaction and a **test method `@Transactional`** transaction.
7. Verify rollbacks on errors, keeping in mind defaults for runtime/checked exceptions and self-invocation pitfalls.
8. Test `@TransactionalEventListener(phase = AFTER_COMMIT)` without drawing false conclusions from auto-rolling-back tests.
9. Avoid false-green tests caused by H2 substituting for PostgreSQL, overly broad mocks, or assertions checking only context startup.
10. Include module, database, transaction, and event checks in CI as independent quality gates.

## 2. Three Scopes That Must Be Kept Distinct

| Scope | Question | Appropriate tool |
| --- | --- | --- |
| **Module structure** | Does `orders` use `inventory`'s public API? Are there cycles or `allowedDependencies` violations? | `ApplicationModules.of(...).verify()` |
| **Module test Spring context** | Which application modules' beans are actually bootstrapped? | `@ApplicationModuleTest` and bootstrap mode |
| **Database and runtime transactions** | Does the repository execute valid SQL? Does data commit/roll back as expected? | `DataSource`, JdbcTemplate/JPA, transaction manager, Testcontainers, assertions |

These three scopes cannot be inferred from one another. Mocking a repository can still test service logic, yet **does not test the database**. Using real PostgreSQL can still violate Spring Modulith architecture. Having `@ApplicationModuleTest` open a context only for `orders` does not automatically start every external dependency.

```mermaid
flowchart TB
    V["ArchitectureVerificationTest<br/>ApplicationModules.verify()"]
    M["@ApplicationModuleTest<br/>orders module"]
    B["Spring context<br/>orders service + repository"]
    DB[("Test PostgreSQL<br/>Testcontainers")]
    F["Mock StockAvailability<br/>external to module"]
    V -->|"Verifies code structure"| M
    M --> B
    B --> DB
    B --> F
```

The diagram shows **two complementary test groups**, not that `verify()` invokes JUnit module tests or spins up databases itself.

## 3. Application Model and Code Structure

The example uses a Spring Boot project with root package `com.acme.shop`:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderId.java
│   ├── OrderOperations.java
│   ├── events/
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal/
│       ├── DefaultOrderOperations.java
│       └── JdbcOrderRepository.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/
│       └── JdbcStockAvailability.java
└── notifications/
    └── internal/
        └── OrderPlacedListener.java

src/main/resources/
├── application.yml
└── db/migration/
    └── V1__create_orders_table.sql

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
└── orders/
    ├── OrdersDatabaseModuleTest.java
    ├── OrdersDynamicDatabaseTest.java
    └── OrdersAfterCommitTest.java

src/test/resources/
└── application-integration.yml
```

Application class:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

By default detection conventions, `orders`, `inventory`, and `notifications` are application modules. Package `orders.internal` belongs to the `orders` module; it is **not a separate module**.

```mermaid
flowchart LR
    N["notifications"] -->|"OrderPlaced"| O["orders"]
    O -->|"StockAvailability"| I["inventory"]
    O -->|"JDBC"| DB[("orders table")]
```

The `orders → inventory` path is a Java type dependency between modules. The `orders → orders table` connection is a relationship with data infrastructure. These two paths must be tested with **two different mechanisms**.

## 4. Placing Public APIs on Exact Module Boundaries

### 4.1. Inventory port belonging to inventory

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

An interface in the `inventory` base package is the default public API of the closed application module. The repository or adapter `inventory.internal.JdbcStockAvailability` is an **implementation detail** that `orders` must not import directly.

### 4.2. API of orders

```java
// src/main/java/com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

### 4.3. Event belonging to orders

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;

public record OrderPlaced(
        OrderId orderId, String sku, int quantity
) {
}
```

With consumer `notifications` needing to import the event type, we declare a named interface:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

**`@NamedInterface` only exposes module APIs; it does not alter transactions, schemas, or database access.**

## 5. Migrations: Test Schemas Must Have a Clear Origin

Example using Flyway to create the orders table:

```sql
-- src/main/resources/db/migration/V1__create_orders_table.sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL
);
```

Here, the `orders` table is part of `orders`'s persistence responsibility. The migration file in `src/main/resources` is **the schema used by both target environments and tests**, not an invented test-only schema shape.

### Three schema creation strategies

| Strategy | Advantages | Limitations |
| --- | --- | --- |
| **Real Flyway/Liquibase migrations** | Catches migration bugs; schema closely matches production; fits integration tests | Requires managing versions, dependencies, and migration runtime |
| Hibernate `ddl-auto=create-drop` | Fast when prototyping simple JPA | Does not prove real SQL migrations are right; may diverge from production |
| Separate test `schema.sql`/`@Sql` | Simple for learning samples or very narrow tests | Risk of test schema drifting from deployed schema |

If the goal is **catching schema/migration regressions**, use the same migration tool and scripts as production. On a project already using Liquibase, do not add Flyway just for illustrative tests.

### Configuration for the integration profile

```yaml
# src/test/resources/application-integration.yml
spring:
  flyway:
    enabled: true
  sql:
    init:
      mode: never
```

This Config Data is evaluated when the Spring Test context activates the `integration` profile. `spring.sql.init.mode=never` prevents accidentally running `schema.sql`/`data.sql` in parallel when **Flyway owns the schema**. This configuration is chosen for the example, not mandatory for every project.

**Never hard-code a production `spring.datasource.url` into test resources.** The test PostgreSQL connection will be supplied by Testcontainers in the sections below.

## 6. Real Repository of the orders Module

Production code uses `JdbcTemplate` to insert orders:

```java
// src/main/java/com/acme/shop/orders/internal/JdbcOrderRepository.java
package com.acme.shop.orders.internal;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcOrderRepository {

    private final JdbcTemplate jdbc;

    JdbcOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insert(UUID id, String sku, int quantity, Instant createdAt) {
        jdbc.update(
                "INSERT INTO orders (id, sku, quantity, created_at) " +
                "VALUES (?, ?, ?, ?)",
                id, sku, quantity, Timestamp.from(createdAt)
        );
    }
}
```

The repository resides in `orders.internal` because persistence implementations are not part of the default API that `inventory` or `notifications` should import.

`JdbcTemplate` executes SQL through Spring's `DataSource`. When a suitable transaction manager and active transaction exist, the connection participates in that transaction to commit or roll back alongside related operations.

### Do not fake the repository when the database is the target

```java
// A test like this DOES NOT verify JdbcOrderRepository's SQL.
@MockitoBean
JdbcOrderRepository repository;
```

A mock can return preprogrammed values yet executes no `INSERT`, checks no unique keys, and proves no connectivity to PostgreSQL. You can mock repositories when testing **pure service logic**, but not when the question is "was data actually persisted?"

## 7. Service with Clear Transaction Boundaries

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final JdbcOrderRepository repository;
    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    DefaultOrderOperations(
            JdbcOrderRepository repository,
            StockAvailability stock,
            ApplicationEventPublisher publisher
    ) {
        this.repository = repository;
        this.stock = stock;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public OrderId place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        if (!stock.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        UUID id = UUID.randomUUID();
        repository.insert(id, sku, quantity, Instant.now());
        publisher.publishEvent(new OrderPlaced(
                new OrderId(id), sku, quantity));

        return new OrderId(id);
    }
}
```

This is simplified production code illustrating **transactions during database writes and event publication**. `@Transactional` sits on a public method invoked via a Spring-managed bean/proxy. In normal configuration, the Spring transaction interceptor opens or joins a transaction before running the logic.

**Important:** `publisher.publishEvent(...)` is called **while the method is inside the transaction**; that does not mean all listeners have finished or the event has been safely delivered to external systems. An `AFTER_COMMIT` listener executes only if the transaction actually commits; regular synchronous listeners may run immediately inside the transaction.

### Distinguishing "published" from "committed"

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as Orders service @Transactional
    participant D as PostgreSQL
    participant E as Spring event publisher
    participant L as AFTER_COMMIT listener
    C->>S: place(sku, quantity)
    S->>D: INSERT orders
    S->>E: publish(OrderPlaced)
    S-->>D: Commit transaction
    D-->>S: Commit succeeded
    E-->>L: Post-commit callback
    S-->>C: OrderId
```

The diagram shows the **logical meaning of transactions and after-commit**. Exact callback ordering across proxies, event dispatch, async listeners, and the event publication registry depends on configuration. Do not treat this diagram as a guarantee on completion timing of an asynchronous listener.

## 8. Choosing @ApplicationModuleTest Bootstrap Mode

When the test class sits in `com.acme.shop.orders`:

| Mode | Bootstrap scope | How `StockAvailability` is handled |
| --- | --- | --- |
| `STANDALONE` (default) | Beans belonging to `orders` | Mock/fake `StockAvailability` interface; **keep `orders` repository real** |
| `DIRECT_DEPENDENCIES` | `orders` and direct dependency modules like `inventory` | Can use real `inventory` implementation; needs matching database/schema/fixtures |
| `ALL_DEPENDENCIES` | `orders` plus full dependency tree | Broader scope; may pull in brokers, clients, repositories |

**Choose the mode based on test requirements**, not on counting missing beans. If you only want to test `JdbcOrderRepository`, there is no need to boot all of `inventory`. When you want to prove `orders` integrates with the real inventory database, write a separate test without mocking that integration boundary.

### Does @ApplicationModuleTest create PostgreSQL automatically?

**No.** The annotation selects Spring modules and initializes the Spring Test context. The database must be supplied by test configuration: an embedded database, a CI service, or PostgreSQL Testcontainers. If JDBC/JPA configuration requires a `DataSource` with no valid URL/driver, the context will fail.

In this lesson, we use **PostgreSQL Testcontainers** to avoid dialect and constraint discrepancies between H2 and production PostgreSQL.

## 9. Configuring PostgreSQL with @ServiceConnection

In Spring Boot lines supporting Testcontainers service connections, you can attach `@ServiceConnection` to a `PostgreSQLContainer<?>`:

```java
@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("integration")
class OrdersDatabaseModuleTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject test dependencies and write @Test methods.
}
```

Annotations in the example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
```

`@ServiceConnection` lets Spring Boot create appropriate **`ConnectionDetails`** from a recognized container. Auto-configuration can use those details instead of requiring you to pass `spring.datasource.url` manually.

### Prerequisites before use

- The project must use a Spring Boot version supporting `@ServiceConnection` (introduced in Boot 3.1) and the matching `spring-boot-testcontainers` dependency.
- PostgreSQL JDBC driver and Testcontainers modules for PostgreSQL/JUnit Jupiter must be present.
- Spring JDBC or Spring Data/JPA starter matching the real repository must be present.
- Docker/container runtime must be available on developer machines and CI.
- Flyway or Liquibase must be configured appropriately; a fresh database needs its schema before tests query it.

**Do not attach both `@ServiceConnection` and `@DynamicPropertySource` to supply the exact same connection**, unless you know the exact reason and precedence order. When `ConnectionDetails` exists, do not inspect only `Environment.getProperty("spring.datasource.url")` and conclude that is definitely the endpoint in use.

## 10. Complete Test: Real Orders Persistence

The next example uses `@ServiceConnection`; when executed in a project configured with the dependencies/migrations above, Spring Boot creates the matching `DataSource`, `JdbcTemplate`, and transaction manager. `@MockitoBean` creates a mock for the `inventory` port excluded in `STANDALONE`.

```java
// src/test/java/com/acme/shop/orders/OrdersDatabaseModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockAvailability;
import com.acme.shop.orders.events.OrderPlaced;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("integration")
class OrdersDatabaseModuleTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    OrderOperations orders;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    PlatformTransactionManager transactionManager;

    @MockitoBean
    StockAvailability stock;

    @BeforeEach
    void clearOrders() {
        jdbc.update("DELETE FROM orders");
    }

    @Test
    void persistsARealRowAndPublishesAnEvent(
            PublishedEvents events) {
        when(stock.available("SKU-42", 2)).thenReturn(true);

        OrderId id = orders.place("SKU-42", 2);

        Integer quantity = jdbc.queryForObject(
                "SELECT quantity FROM orders WHERE id = ?",
                Integer.class, id.value()
        );

        assertThat(quantity).isEqualTo(2);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
    }

    @Test
    void doesNotPersistWhenStockIsUnavailable(
            PublishedEvents events) {
        when(stock.available("SKU-42", 8)).thenReturn(false);

        assertThatThrownBy(() -> orders.place("SKU-42", 8))
                .isInstanceOf(IllegalStateException.class);

        Long rows = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders",
                Long.class
        );

        assertThat(rows).isZero();
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }

    @Test
    void databaseConstraintFailureRollsBackWholeTransaction() {
        UUID duplicateId = UUID.randomUUID();
        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        assertThatThrownBy(() -> tx.executeWithoutResult(status -> {
            jdbc.update(
                    "INSERT INTO orders (id, sku, quantity, created_at) " +
                    "VALUES (?, ?, ?, ?)",
                    duplicateId, "SKU-42", 1,
                    Timestamp.from(Instant.now())
            );
            jdbc.update(
                    "INSERT INTO orders (id, sku, quantity, created_at) " +
                    "VALUES (?, ?, ?, ?)",
                    duplicateId, "SKU-42", 1,
                    Timestamp.from(Instant.now())
            );
        })).isInstanceOf(DataIntegrityViolationException.class);

        Long rows = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ?",
                Long.class, duplicateId
        );
        assertThat(rows).isZero();
    }
}
```

### What does this test verify?

1. `OrdersDatabaseModuleTest` boots the **`orders` module** and uses a mocked `StockAvailability` to avoid pulling `inventory` implementations into the context.
2. `orders`'s `JdbcOrderRepository` remains a **real bean**, connecting to PostgreSQL via `JdbcTemplate`.
3. Flyway creates the table from the migration; the test does not replace the repository with Mockito.
4. The success method directly asserts **the row in the `orders` table**, not merely the returned `OrderId`.
5. `PublishedEvents` verifies the producer published `OrderPlaced`.
6. The insufficient-stock method verifies **no row is written** and **no event is published**.
7. The constraint method runs **two duplicate-key inserts** inside the same `TransactionTemplate`. PostgreSQL throws on the second insert; the transaction rolls back, so the first insert is also gone.

### Limitations of this test

- The `TransactionTemplate` check confirms **JDBC and the transaction manager can roll back a group of operations**, rather than replacing tests for every rollback branch of the production service.
- Because the test mocks stock, it does not verify `inventory`'s SQL.
- `PublishedEvents` verifies publication; it does not guarantee `notifications`'s consumer handles the event, especially if the listener runs asynchronously or after commit.
- No test here covers contention/concurrency or production isolation levels.
- Each test uses `@BeforeEach DELETE FROM orders`. This pattern works for an isolated test database; when suites run in parallel on a shared database/schema, stronger isolation strategies are required.

## 11. Alternative Using @DynamicPropertySource

If a project does not use `@ServiceConnection` or needs custom properties, you can obtain runtime details from the container via `@DynamicPropertySource`:

```java
// DIFFERENT option example; do not attach @ServiceConnection at the same time.
@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("integration")
class OrdersDynamicDatabaseTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Real beans and JDBC assertions similar to OrdersDatabaseModuleTest.
}
```

Additional imports in the project:

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
```

### Why must a Supplier be passed?

`registry.add("spring.datasource.url", postgres::getJdbcUrl)` registers a supplier so Spring **fetches the value when resolving properties**. By contrast, `registry.add("spring.datasource.url", postgres.getJdbcUrl())` does not match the API signature because a `Supplier` is expected, not a `String`.

Benefits:

- No hard-coded host port 5432; Testcontainers can assign dynamic mapped ports.
- Configuration runs on any laptop/CI with a container runtime, regardless of which ports are free.
- Can register mock HTTP server URLs, Redis/Kafka brokers, and other test service ports.

**A supplier does not start the container.** When `DataSource` resolves the JDBC URL, the container must already be ready. Coordinate `@Testcontainers`/`@Container` lifecycles with Spring TestContext.

### @ServiceConnection or @DynamicPropertySource?

| Criterion | `@ServiceConnection` | `@DynamicPropertySource` |
| --- | --- | --- |
| Mechanism | Creates `ConnectionDetails` from supported containers | Registers a `Supplier` into Spring `Environment` |
| Need to know property keys? | Usually no for supported connection types | **Yes** |
| Suitable for PostgreSQL | Yes when versions/dependencies are compatible | Yes |
| Suitable for custom endpoint `shop.payment.base-url` | Only if a matching integration/service connection exists | **Flexible, direct** |
| Common pitfalls | Missing `spring-boot-testcontainers` or unsupported container | Wrong key, resolving URL too early, stale cache |

**Choose one consistent strategy per connection**, and inspect which `DataSource` is actually active if multiple beans or configuration sources exist.

## 12. Can H2 Replace PostgreSQL?

H2 often makes tests boot faster, yet is not identical to PostgreSQL. Especially with features such as:

- PostgreSQL `UUID`, `JSONB`, `TIMESTAMPTZ`, arrays, enums, or functions.
- Locking/`SELECT ... FOR UPDATE` and isolation levels.
- Unique/foreign keys, partial indexes, constraint expressions.
- Collation, case sensitivity, SQL dialects, and time zones.
- DDL migrations using PostgreSQL-specific syntax or behavior.

| Option | When appropriate | Do not use to conclude |
| --- | --- | --- |
| Mockito repository | Testing pure logic/behavior without SQL | That queries, constraints, and transactions are correct |
| In-memory H2 | Small tests, dialect-independent schemas and SQL | That everything matches production PostgreSQL |
| PostgreSQL Testcontainers | Testing repositories, migrations, transactions near production | Full production equivalence for load/replication |
| Shared CI test database | Legacy tests / managed special resources | Zero cross-job interference if sharing schemas |

**If the goal is catching PostgreSQL bugs, prefer real PostgreSQL in mandatory integration tests.** H2 can serve as an additional fast test layer, not the sole proof.

## 13. Service Transactions Differ from Test Method Transactions

This is a very common source of bugs in Spring testing:

```java
// BUSINESS transaction: runs when invoked through a Spring proxy.
@Transactional
public OrderId place(String sku, int quantity) {
    // INSERT, publish event, ...
}
```

compared with:

```java
// TEST transaction: managed by Spring TestContext.
@Test
@Transactional
void shouldPersistOrder() {
    // Call service, assert, then the test transaction usually rolls back.
}
```

Both use the same annotation name, yet have different scopes:

| Comparison point | Service transaction | Test method transaction |
| --- | --- | --- |
| Who manages it? | Spring transaction interceptor on bean/proxy | Spring TestContext `TransactionalTestExecutionListener` |
| When does it start? | When invoking the `@Transactional` method via an appropriate proxy | Before the test method (including matching callbacks like `@BeforeEach`) |
| Default termination? | Commits on success; rolls back when rollback rules apply | **Rolls back after the test** by default |
| Service with propagation `REQUIRED` | May open a new transaction | Usually **joins the active test transaction** |
| `AFTER_COMMIT` event listener | Can run after a real commit | Usually **does not run** if the test rolls back |
| Usage value | Verifies real transactional business behavior | Helps isolate test data, but limits must be understood |

### The "service committed, yet test rolled back" trap

Suppose a test method has `@Transactional` and calls `orders.place(...)`. Under standard `REQUIRED` propagation, the service transaction **joins the transaction already opened by the test**, rather than physically committing when the service returns. When the test finishes, `TransactionalTestExecutionListener` normally rolls everything back.

Therefore:

- Inside the test method, a query on the same transaction can still **read the row just inserted**.
- Yet that does not prove the row **committed** to the database.
- A `@TransactionalEventListener(phase = AFTER_COMMIT)` listener may **not be called** if the test transaction rolls back.

**Do not treat "asserting SELECT sees the row inside the same test transaction" as sole proof that production commits properly.**

## 14. @Rollback, @Commit, and TestTransaction

Spring Test provides mechanisms to control transaction completion:

```java
import org.springframework.test.annotation.Commit;
import org.springframework.test.annotation.Rollback;
import org.springframework.test.context.transaction.TestTransaction;
```

### Rollback by default

```java
@Test
@Transactional
void readsUncommittedDataInsideTest() {
    // Test transaction normally rolls back after the method.
}
```

### Intentional commit when testing after-commit

```java
@Test
@Transactional
@Commit
void commitsAfterTestMethod() {
    // Test transaction will commit when the method completes,
    // unless an error or other factor triggers a rollback.
}
```

`@Commit` is equivalent in intent to `@Rollback(false)`. However, if you simply add `@Commit` and assert **inside the test method itself**, assertions may still run **before the transaction commits**. Therefore, do not assume `@Commit` causes `AFTER_COMMIT` listeners to run before assertions inside the method.

### Ending the transaction immediately inside the test

```java
@Test
@Transactional
void commitsBeforeCheckingAfterCommitEffects() {
    // Call service and prepare test data.

    TestTransaction.flagForCommit();
    TestTransaction.end();

    // Here the test transaction just ended with a commit.
    // Check post-commit side effects here.
    // When a new test transaction is needed:
    // TestTransaction.start();
}
```

**This is an illustrative snippet**; place it in a test class with a transaction manager and concrete business scenario. `TestTransaction` only works when Spring TestContext is managing an active test transaction. `TestTransaction.end()` can perform a real commit, so clean up data and never run against production databases.

### When should you avoid @Transactional on tests?

If the goal is testing **that the service commits successfully and post-commit listeners run**, the simplest option is usually **not placing `@Transactional` on the test method**. Call the real `@Transactional` bean so the service opens and commits its own transaction; after the method returns, inspect committed data or side effects.

Never add `@Rollback(false)` just to "make a test pass" without understanding its impact on shared data across test classes.

## 15. Rollback on Exceptions

Under Spring's standard transaction defaults, an unchecked exception (`RuntimeException`) or `Error` triggers transaction rollback; checked exceptions do not roll back by default unless configured. Depending on version/configuration, applications may set other global rollback rules.

Example:

```java
@Transactional
public void applyChange() {
    repository.insert(...);
    throw new IllegalStateException("Business failure");
}
```

This snippet is **illustrative pseudocode**; `...` is not directly compilable Java. With an unchecked exception like `IllegalStateException`, an interceptor-managed transaction typically rolls back.

For checked exceptions under traditional rules:

```java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // Multiple repository operations, may throw IOException.
}
```

Without `rollbackFor` (or an applicable global rollback policy), a checked exception can result in a commit instead of a rollback.

### Common bug: swallowing exceptions

```java
@Transactional
public void createOrder() {
    try {
        doDatabaseWork();
    } catch (Exception ex) {
        log.warn("Ignoring error", ex);
    }
}
```

This is pseudocode. When an exception is caught and the method returns "successfully," the transaction interceptor may **not know the business operation failed**; the transaction can commit if resources are not yet marked rollback-only. When rollback is desired, propagate errors per contract or mark rollback explicitly.

### Self-invocation bug

```java
@Service
class OrderService {

    void outer() {
        inner();  // Call within the same object can bypass the proxy.
    }

    @Transactional
    public void inner() {
        // ...
    }
}
```

In standard Spring proxy AOP mode, calling `this.inner()` on the same object **does not go through the proxy**, so transaction advice may not execute as expected. Never use tests with mocked repositories to conclude transactions work. Test with real beans/proxies and a real database, or refactor service boundaries.

## 16. Testing Events When Transactions Commit

In the production example, `DefaultOrderOperations` publishes `OrderPlaced` inside `@Transactional`. To run a callback after commit, Spring supports:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // Only runs in the after-commit phase if the event was published in a transaction.
}
```

Imports:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
```

**Distinction:**

- `PublishedEvents` verifies **the producer published** the event into the Spring context during the test.
- `@TransactionalEventListener(AFTER_COMMIT)` verifies **the after-commit phase callback** when the event is published in a transaction that actually commits.
- If the listener runs asynchronously, use appropriate waiting tools or `Scenario`; do not assume completion immediately when `orders.place(...)` returns.

### Test-only probe to observe after-commit

An easy-to-follow learning pattern is a test bean recording IDs that reached the callback:

```java
// Fragment inside OrdersAfterCommitTest.
@TestConfiguration(proxyBeanMethods = false)
static class ProbeConfiguration {

    @Bean
    AfterCommitProbe afterCommitProbe() {
        return new AfterCommitProbe();
    }
}

static class AfterCommitProbe {

    private final List<UUID> committedIds =
            new CopyOnWriteArrayList<>();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        committedIds.add(event.orderId().value());
    }

    void reset() {
        committedIds.clear();
    }
}
```

This snippet requires `@TestConfiguration`, `@Bean`, `OrderPlaced`, `UUID`, `List`, `CopyOnWriteArrayList`, and the corresponding transaction event imports. `AfterCommitProbe` here is a **test bean**, not a production consumer.

A test with no outer test transaction:

```java
@Autowired
OrderOperations orders;

@Autowired
AfterCommitProbe probe;

@MockitoBean
StockAvailability stock;

@BeforeEach
void resetProbe() {
    probe.reset();
}

@Test
void notifiesProbeAfterServiceCommits() {
    when(stock.available("SKU-42", 2)).thenReturn(true);

    OrderId id = orders.place("SKU-42", 2);

    assertThat(probe.committedIds).contains(id.value());
}
```

These are fields/methods to add to **an `@ApplicationModuleTest` class containing `ProbeConfiguration`**, not a standalone compilable class. The pattern assumes the test listener executes **synchronously after commit**. If event infrastructure configures async listeners, wait on the right condition instead of asserting immediately.

**Intentionally omit `@Transactional` on the test method**: the service opens and commits its own transaction when invoked via the Spring proxy. If the test method opens a transaction and rolls back, `AFTER_COMMIT` normally will not fire in this scenario.

### When an AFTER_COMMIT listener writes to the database

An important detail of Spring transactions: after an `AFTER_COMMIT` callback, transaction resources may remain briefly bound to the thread, yet **no new commits occur on the already-completed transaction**. If the listener must write new data, it may need a separate transaction, such as placing write logic in another bean with `@Transactional(propagation = REQUIRES_NEW)` invoked through a proxy.

Do not infer from "the listener was called" that an `INSERT` inside the callback definitely committed. **Assert actually persisted data** in an integration test.

## 17. @Sql, Seed Data, and Cleanup

Spring Test's `@Sql` supports running scripts before/after test methods:

```java
@Sql(
    scripts = "/sql/orders-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Test
void queriesSeededOrders() {
    // Query the real repository.
}
```

The `orders-seed.sql` file must exist on the test classpath, typically at `src/test/resources/sql/orders-seed.sql`. Example:

```sql
INSERT INTO orders (id, sku, quantity, created_at)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    'SKU-SEED',
    2,
    '2026-01-01T00:00:00Z'
);
```

**Warning:** `@Sql` follows Spring Test's transaction strategy and `@SqlConfig`. If you run a script inside a test transaction that rolls back, seeded data can also be rolled back. To seed data that **commits independently** of the test transaction, see `@SqlConfig(transactionMode = ISOLATED)`; this changes isolation/cleanup and must be used deliberately.

### Common fixture options

| Seeding approach | Suitable for | What to watch |
| --- | --- | --- |
| `@BeforeEach` + `JdbcTemplate` | Small datasets, keeping setup visible | When tests are wrapped in `@Transactional`, callbacks may share the transaction |
| `@Sql` from file | Larger sample datasets, explicit SQL | Location, execution order, and `@SqlConfig` transaction mode |
| Repository factories/test fixtures | Multi-record domain scenarios | Do not bypass real SQL or business rules during setup |
| Migrations + versioned seed data | Standardized schemas/test datasets | Avoid embedding sensitive data or test-order dependencies |
| Fresh container/separate schema per test group | Strong isolation | Bootstrap cost if overused |

**Never seed using real production data.** Create synthetic, deterministic fixtures with cleanup and zero secrets or personal information.

## 18. Isolated Test Databases and Parallel Execution

One PostgreSQL container can serve multiple test classes. Spring TestContext also caches `ApplicationContext` instances. This improves performance yet introduces pitfalls:

- Test A inserts rows without deleting them; Test B assumes an empty table.
- Two tests both run `DELETE FROM orders` in parallel, deleting each other's rows.
- A `@Container static` container stops when its test class finishes while the `ApplicationContext` remains cached for another test class.
- Containers have different mapped ports yet a cached context reuses a `DataSource` pointing at the old endpoint.
- A test uses `@DirtiesContext` casually, forcing repeated database bootstraps.

### Isolation levels you can choose

1. **Test transaction rollback** when you only need temporary reads/writes and are **not** verifying commits or post-commit listeners.
2. **Controlled cleanup** (`@Sql`, `@BeforeEach`, truncate) for tests requiring real commits and dedicated test databases.
3. **Dedicated schemas/databases** per class or test group when running in parallel.
4. **Suite-stable containers** or lifecycles aligned with caching, avoiding stopped endpoints.
5. **Test fixtures with unique IDs** to reduce collisions, while still keeping cleanup and constraint assertions.

No single strategy fits every project. Balance speed, isolation, and the exact transaction behavior you need to protect.

## 19. @DataJpaTest, @DataJdbcTest, or @ApplicationModuleTest?

Spring Boot provides several test slices, yet they are **not equivalent** to verifying Spring Modulith boundaries:

| Annotation | Typical scope | Best suited for |
| --- | --- | --- |
| `@DataJpaTest` | JPA entities, repositories, and needed JPA infrastructure | Testing mappings, JPQL, JPA repositories |
| `@DataJdbcTest` | Spring Data JDBC and related components | Testing Spring Data JDBC repositories |
| `@JdbcTest` | JDBC-related components and narrow test infrastructure | Testing JDBC DAOs/SQL |
| `@ApplicationModuleTest` | Application module Spring context by mode | Testing use cases + repositories + events within module boundaries |
| `@SpringBootTest` | Broader/full Spring Boot application context | Integration across modules and auto-configs that must run together |

Test slices may **default to transaction rollback** or **replace the DataSource with an embedded database** depending on annotations/dependencies and configuration. When you want real PostgreSQL, check `@AutoConfigureTestDatabase(replace = NONE)`, `@ServiceConnection`, and your Boot version rather than assuming a slice connects to Testcontainers automatically.

### Choices for Spring Modulith projects

- Complex repository queries: `@DataJpaTest`/`@JdbcTest` can serve as focused checks.
- Single-module logic calling a repository and publishing events: use `@ApplicationModuleTest`.
- Multi-module flows with transactions or external integrations: test with a wider module/dependency scope or `@SpringBootTest` as needed.
- Acyclic module architecture: always keep an independent `ApplicationModules.verify()` test.

**Do not treat a Spring Data test slice as proof that Spring Modulith verified module boundaries.**

## 20. Event Publication Registry and Transactions

Spring Modulith includes an **event publication registry** infrastructure that tracks event publications for eligible listeners, supporting needs like detecting incomplete publications and configurable resubmission.

When a project includes a persistence module/starter for event publication, verify:

- Whether registry tables are created by the proper migrations/scripts.
- Whether listeners run in-transaction, after commit, or asynchronously.
- When events are marked completed.
- Whether order-writing transactions and publication records have matching guarantees.
- What happens if a consumer fails after the order already committed.
- Retry/idempotency mechanisms and duplicate event handling.

**Do not assume** `publisher.publishEvent(...)` means a message reached Kafka or an email was sent. `PublishedEvents` verifies producer-side publication; the event registry and consumers need dedicated integration tests.

### Data and event consistency concerns

A design may require: **if the order commits, the event can be safely processed (and reprocessed); if the order rolls back, the consumer never receives a nonexistent "placed order."** Proper tests should cover:

1. Verifying the order record commits when the use case succeeds.
2. Verifying rollback on DB/business failures.
3. Verifying after-commit listeners or the publication registry appropriately.
4. Verifying consumer idempotency/retries upon processing errors.

Mocking repositories or event publishers in such a test skips the exact risk you want to guard against.

## 21. Verifying Architecture Independently of DataSource

An application can use PostgreSQL flawlessly and still violate module boundaries. For instance, `orders` importing `inventory.internal.JdbcStockAvailability` simply because the class is `public` — under Spring Modulith's closed module model, that remains a dependency on an **internal API**.

Declaring dependency constraints on `orders`:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

A JUnit verification test:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void expectedModulesExist() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void architectureIsValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks core structural rules:

1. No cyclic dependencies between application modules.
2. No usage of internal types of another module in the closed module model.
3. No violations of declared `allowedDependencies`.

This test **needs no Docker**, no `DataSource`, and no transaction manager. Keeping it independent lets CI catch architectural bugs early with clear blame attribution.

## 22. Troubleshooting Database and Transaction Errors

| Symptom | Common cause | How to investigate/fix |
| --- | --- | --- |
| `Failed to configure a DataSource` | Missing driver, URL, or connection details | Check JDBC starter/driver, container, and config |
| `Connection refused` | Container not started, old port, stale context cache | Check `@Container` lifecycle, mapped port, cache |
| `relation "orders" does not exist` | Migration did not run or test points to wrong DB/schema | Check Flyway history, datasource, and search path |
| SQL passes on H2 yet fails on PostgreSQL | Different SQL dialect/types/constraints | Run integration tests with PostgreSQL |
| `@ApplicationModuleTest` missing `inventory` bean | `STANDALONE` excludes dependent modules | Mock external APIs or intentionally widen scope |
| Test sees row yet DB is empty afterward | Test method has `@Transactional` and rolls back by default | Distinguish read-your-writes from commit; use non-tx test or `TestTransaction` |
| `AFTER_COMMIT` listener does not run | Test transaction rolled back | Create a real commit; do not rely solely on `@Commit` with early assertions |
| Constraint fails yet first row remains | Two inserts not in same transaction, or transaction inactive | Check `@Transactional`, proxies, transaction manager |
| `@Transactional` has no effect | Self-invocation, non-proxied call, missing tx config | Check service/proxy entry points; do not mock the service |
| Checked exception does not roll back | Default rollback rules exclude that exception | Configure `rollbackFor` or appropriate policy |
| Subsequent test fails due to prior test's data | Incomplete cleanup, shared DB, or parallel tests | Improve seed/cleanup, DB isolation, test context lifecycle |
| `@Sql` leaves no seed after test | Script ran inside rolled-back test transaction | Check `@SqlConfig` and `TransactionMode.ISOLATED` |
| Event published yet no side effects occur | Consumer not loaded, async, after-commit phase, or incomplete retry | Test real listener, commit/await appropriately |
| Mocked repository makes DB test pass | Real SQL/constraints never ran | Keep real repository and database |
| `verify()` fails even though persistence test passes | Production code has invalid module dependencies | Fix APIs/packages/dependencies; do not alter datasource to dodge |

### Investigation sequence

1. Identify which module the test class belongs to and which `@ApplicationModuleTest` mode it uses.
2. Confirm the repository under test is a **real bean**, not mocked.
3. Check the PostgreSQL container, JDBC driver, connection details/properties, and readiness.
4. Check migrations/schema and seed data.
5. Determine whether **the service or the test opened the transaction**, and whether default rollback applies.
6. If `AFTER_COMMIT` is required, determine whether a real physical commit occurs.
7. Check cleanup/context caching/parallel execution if failures only appear in the full suite.
8. Run `ApplicationModules.verify()` to separate architectural errors from runtime errors.

## 23. CI Quality Gate for Databases and Transactions

A pipeline should catch structural bugs early, then verify database-backed behavior:

```mermaid
flowchart TD
    PR["Pull request"] --> COMPILE["Compile + unit tests"]
    COMPILE --> ARCH["ArchitectureVerificationTest<br/>ApplicationModules.verify()"]
    ARCH --> A{"Module boundaries valid?"}
    A -->|"No"| FAIL["Block merge"]
    A -->|"Yes"| FAST["Fast module tests<br/>mock external module deps"]
    FAST --> F{"Logic and PublishedEvents pass?"}
    F -->|"No"| FAIL
    F -->|"Yes"| POSTGRES["PostgreSQL Testcontainers<br/>Flyway migrations + JDBC tests"]
    POSTGRES --> D{"SQL, constraints, transactions pass?"}
    D -->|"No"| FAIL
    D -->|"Yes"| EVENTS["Commit + event consumer/integration tests"]
    EVENTS --> E{"Side effects and retries valid?"}
    E -->|"No"| FAIL
    E -->|"Yes"| MERGE["Quality gate PASS"]
```

### CI configuration should include

- A suitable Docker/container runtime or safely provisioned equivalent test database.
- Pinned PostgreSQL image versions matching production.
- Correct JDBC driver and Flyway/Liquibase migration dependencies.
- Synthetic test data; never use production credentials or endpoints.
- Consistent setup/cleanup; never let tests depend on execution order.
- Explicit timeouts and container lifecycles; avoid arbitrary sleeps.
- Mandatory execution of module tests and integration tests without accidental skips.
- Deterministic waiting conditions for post-commit/async transaction tests.
- `ArchitectureVerificationTest` and module-presence assertions running even when Docker is absent.

Illustrative build commands:

```bash
# Maven Wrapper if Failsafe/integration tests are bound to the lifecycle:
./mvnw verify

# Gradle Wrapper if required test suites are wired to check:
./gradlew check
```

**Do not assume** `mvn verify` or `gradlew check` runs all integration tests in every project. Configure plugins/tasks properly. Authoring this article **does not execute Gradle, Maven, Python, Docker, or specialized STEP 6 QA**.

## 24. Practice Exercise: Predicting Whether Data Commits

Given a ticketing application with application modules `booking`, `seats`, and `notifications`. The `booking` module uses `BookingRepository`, calls `seats`'s `SeatAvailability` API, and publishes `BookingConfirmed`.

`BookingService` has `@Transactional`, and the test has these scenarios:

```java
// Scenario A: test wraps itself in a transaction.
@Test
@Transactional
void bookingA() {
    booking.place("SHOW-1", 2);
    // SELECT sees the booking row.
}

// Scenario B: test does not wrap itself in a transaction.
@Test
void bookingB() {
    booking.place("SHOW-1", 2);
    // Check row from datasource after service returns.
}

// Scenario C: test uses TestTransaction.
@Test
@Transactional
void bookingC() {
    booking.place("SHOW-1", 2);
    TestTransaction.flagForCommit();
    TestTransaction.end();
    // Check AFTER_COMMIT side effects.
}
```

These are **three illustrative snippets**, assuming a `booking` bean, test data, and appropriate configuration exist; not a complete test class.

### Questions

1. In scenario A, does `SELECT` seeing the row prove the order committed?
2. In scenario B, if `booking.place(...)` is called via a `@Transactional` Spring proxy and returns normally, how does the service transaction normally end?
3. Can scenario A prevent `@TransactionalEventListener(AFTER_COMMIT)` from executing? Why?
4. Does placing `@Commit` on a test method guarantee the listener runs **before** assertions inside the same method?
5. In scenario C, what does `TestTransaction.end()` do?
6. If the repository is replaced by a Mockito mock, does the test check SQL or unique constraints?
7. If a Flyway migration has a `CREATE TABLE booking` statement with a bad column type, is running H2 guaranteed to catch the PostgreSQL error?
8. When testing `booking` in `STANDALONE`, is the real `SeatAvailability` bean from `seats` automatically loaded?
9. To test real interaction between `booking` and `seats`, how should the scope change?
10. Does a `PublishedEvents` test observing `BookingConfirmed` prove `notifications` sent an email after a successful commit?
11. If two tests share a DB and one runs `DELETE FROM booking` in `@BeforeEach`, is it safe under parallel execution?
12. Does `@DynamicPropertySource` supplying a PostgreSQL URL automatically open transactions or create schemas?
13. Which errors does `ApplicationModules.verify()` catch that JDBC tests do not prove?
14. Propose a CI quality gate protecting migrations, transactions, events, and module boundaries.

### Suggested Answers

1. **Not yet.** Inside a test transaction, reading uncommitted data is normal; by default, the test rolls back at the end.
2. **Normally commits** when the `@Transactional` service method completes without throwing and did not join an outer transaction.
3. **Yes.** When the test transaction rolls back, no commit occurs to trigger the `AFTER_COMMIT` phase.
4. **No.** `@Commit` affects how the test transaction ends **after the method**, so in-method assertions may execute before the callback.
5. It terminates the active test-managed transaction; paired with `flagForCommit()`, it commits instead of rolling back.
6. **No.** Mocks do not execute real SQL or constraints.
7. **Not guaranteed.** H2 differs from PostgreSQL in dialects, data types, and migration behavior.
8. **No.** `STANDALONE` bootstraps only `booking`; fake/mock the port or widen the scope.
9. Use `DIRECT_DEPENDENCIES` to load the `seats` module with an appropriate test backend, then assert real integration.
10. **No.** Producer publication differs from consumer processing; write consumer/after-commit tests at the appropriate level.
11. **Not safe by default.** Two tests can wipe each other's rows; use DB/schema isolation or concurrency coordination.
12. **No.** It only supplies dynamic properties; the transaction manager and migrations are configured separately.
13. Cycles, internal API access, and `allowedDependencies` violations across application modules.
14. `verify()` + narrow module tests + PostgreSQL migration/repository tests + transaction commit/rollback tests + consumer/after-commit event integration tests; all required before merge.

### Advanced Practice

Write three independent test classes:

- **A — BookingModuleTest:** `STANDALONE`, mock `SeatAvailability` while keeping the real booking repository, using PostgreSQL Testcontainers to test ticket persistence.
- **B — BookingSeatIntegrationTest:** `DIRECT_DEPENDENCIES`, using real `seats` implementations and database, testing seat counts and cross-module transactions.
- **C — BookingAfterCommitTest:** without test-level `@Transactional`; invoke the real transactional service and verify post-commit listeners/side effects.

Then add `ApplicationModules.verify()`. Explain **why tests with different scopes cannot substitute for one another**, even when using the same test database.

## 25. Pre-Merge Checklist

- [ ] Goal clearly identified: logic, repository, transaction, integration, or architecture.
- [ ] `@ApplicationModuleTest` resides in the right package/module and uses an appropriate bootstrap mode.
- [ ] Repository/database under verification is a **real bean**, not mocked.
- [ ] Test database uses drivers/dialects close enough to production; production PostgreSQL has PostgreSQL integration tests.
- [ ] Testcontainers lifecycles are configured properly; mapped ports are never hard-coded.
- [ ] `@ServiceConnection` **or** `@DynamicPropertySource` is chosen intentionally per connection.
- [ ] Flyway/Liquibase migrations actually run and are not masked by other test schemas.
- [ ] Data seeding/cleanup isolates tests; parallel runs cannot delete each other's data.
- [ ] Tests assert database state, not just returned IDs or context startup.
- [ ] Constraint and multi-operation transaction rollback tests exist.
- [ ] Service `@Transactional` is distinguished from test-method `@Transactional`.
- [ ] Seeing rows inside a test transaction is not equated with committed rows.
- [ ] Tests needing `AFTER_COMMIT` perform real commits rather than relying solely on `PublishedEvents`.
- [ ] If a listener writes to the DB after commit, appropriate transaction boundaries and persisted side effects are verified.
- [ ] Exception rollback policies, self-invocation, and propagation are verified where risky.
- [ ] Event consumer/retry tests verify side effects at the appropriate tier.
- [ ] `ApplicationModules.verify()` and module-set assertions run in CI independently of the database.
- [ ] CI has proper test infrastructure and never uses production credentials/endpoints.

**Key takeaway:** Test database configuration is about building **persistence infrastructure suited to your test objective**, not merely supplying a `DataSource` so the context starts. `@ApplicationModuleTest` selects application module scope; Testcontainers and migrations let real repositories run; transaction/service tests distinguish commits from rollbacks; `PublishedEvents` verifies publication, while post-commit consumers require separate tests. **`ApplicationModules.verify()` protects architecture; database/transaction tests protect runtime behavior.** Both belong in CI quality gates.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Transactional Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — @Sql and Script Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Boot — Testing with Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — SQL Database Initialization and Migrations](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html)
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Testcontainers for Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/)
