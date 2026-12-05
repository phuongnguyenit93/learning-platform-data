# Module Tests with Real or Simulated Databases

A Spring Modulith module can pass unit tests when its repository is mocked, yet fail in a real environment because a SQL statement is unsupported by the database, a migration is missing an index, a transaction rolls back incorrectly, or two concurrent requests decrement the same stock quantity. Conversely, not every business test needs to start PostgreSQL: a test that only checks an order-rejection decision can use a fake or mock to run faster and pinpoint failures more clearly.

**Module tests with real or simulated databases** are about choosing the right level of infrastructure realism for the **guarantee being verified**. In the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, the goal is not merely “a test that connects to a database,” but also practicing how to verify architectural boundaries with `ApplicationModules`, module dependency rules, `@ApplicationModuleTest`, events, databases, and integration, then combining those tests into a CI quality gate to prevent invalid dependencies and regressions.

> Core principle: **Test doubles verify decisions at the boundary; real databases verify persistence behavior, transactions, and invariants that only the database can enforce.** Both kinds of tests complement each other and do not completely replace one another.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mock repositories**, **fake repositories**, **embedded/in-memory databases**, and **databases of the same type as production**.
2. Choose the database type for `@ApplicationModuleTest` based on the risks of queries, migrations, transactions, locking, and concurrency handling.
3. Prepare repeatable schemas and fixtures without leaking one test's data into another.
4. Use Spring Modulith to boot a single module with an appropriate database instead of starting the entire application by default.
5. Write tests that catch concurrent update bugs, rollback issues, uniqueness violations, optimistic locking conflicts, and SQL differences.
6. Coordinate module/database testing with `ApplicationModules.verify()`, event/integration tests, and CI.
7. Recognize the limitations of each test type so you do not overstate conclusions when tests pass.

## 2. First: “Simulated Database” Can Mean Three Different Things

In practice, the phrase “simulated database” is often used for several **non-equivalent** techniques.

| Option | What actually runs? | What it can verify | What it does not prove |
| --- | --- | --- | --- |
| **Mock repository** (Mockito/test double) | No SQL executes; methods return pre-programmed results | Use case orchestration, error handling from collaborator return values | Mapping, queries, constraints, locks, database rollback |
| **In-memory fake repository** | Implementation stores state in RAM using collections/maps | Application rules against a simple fake store; state after commands | Transaction semantics, isolation, SQL dialect, indexes, real deadlocks |
| **Embedded/in-memory database** (e.g., H2) | A **real database engine**, usually running in the test process | Partial JPA mapping, JDBC, basic queries, transactions/constraints under H2 semantics | Full compatibility with PostgreSQL/MySQL/Oracle and their specific locking behavior |
| **Production-engine database** (e.g., PostgreSQL via Testcontainers) | Real PostgreSQL engine in a test container | SQL dialect, migrations, constraints, transactions/isolation closer to production | Production load, multi-node topology, real brokers, operational config, and network at real scale |
| **Integrated staging environment** | Database alongside other services, brokers, and adapters | End-to-end workflows and near-real system configuration | Does not inherently cover all race conditions or error cases |

**H2 is not a mock:** H2 executes SQL and has its own transaction mechanism. However, because H2 **is not PostgreSQL**, a query succeeding on H2 does not prove it will succeed on PostgreSQL. Even H2's PostgreSQL compatibility mode does not turn H2 into real PostgreSQL.

Conversely, **Testcontainers is not a fake database**: it starts a real database inside an ephemeral container. It provides a test environment closer to production, but **does not automatically guarantee** that schema, data, permissions, version, and configuration all match production.

### 2.1. Shorthand Terms Used in This Lesson

From here on:

- **Mock/fake**: test doubles replacing the storage component; no production SQL database is used.
- **Embedded DB**: H2 or a similar engine executing SQL statements during tests.
- **Real DB**: an engine of the same type as production, typically PostgreSQL running via Testcontainers.

When deciding on a test strategy, name the exact type being used rather than just writing “integration test with a simulated database.”

## 3. Choosing a Database Based on the Risk to Catch

Start from **domain and technical characteristics** instead of picking one test library as a universal default.

| Scenario | Mock/fake | H2 | Real DB |
| --- | :---: | :---: | :---: |
| Use case returns an error when request lacks SKU | **Suitable** | Possible, but excess infrastructure | Possible, usually unnecessary |
| Service orchestrating an order save command | **Suitable** for decision flow | Can check simple persistence | Useful to confirm real persistence flow |
| JPA mapping/cascade/lazy fetch | Insufficient | Useful but limited | **Recommended** for critical mappings |
| Native SQL with PostgreSQL syntax | No | May be incompatible | **Mandatory to prove dialect correctness** |
| Production Flyway/Liquibase migrations | No | Can catch basic errors | **Prefer** running on the exact engine |
| Unique/check/foreign-key constraints | No | Can catch partially | **Prefer** for key invariants |
| Optimistic/pessimistic locking | No | Semantic differences | **Strongly preferred** |
| Concurrent reservation preventing oversell | Fakes easily mislead | Locking/isolation differences | **Real DB test required** where appropriate |
| Rollback and transaction boundaries | No | Useful | **Prefer** when depending on engine semantics |
| Event listener depending on commit | Insufficient if mocking publisher only | Can test basic transactions | **Recommended** to test with real DB and event infrastructure |

A balanced strategy typically consists of **many fast pure-business tests**, **some module tests with an embedded DB for simple CRUD**, and **risk-focused real DB tests**. You do not have to run every test with a container, nor should you use mocks to claim data consistency is proven.

### 3.1. Checklist Questions Before Choosing

1. Is the test meant to prove a **service decision** or **what the database executes**?
2. Does it depend on engine-specific data types, native queries, transaction isolation, locks, or indexes?
3. When it fails, do we want to know whether the fault lies in the **module**, the **database**, or **integration**?
4. Can the test remain fast, independent, and repeatable in CI?
5. If the production engine changes, which tests must increase their level of realism?

**Do not optimize for the number of green tests; optimize for the ability to catch a critical bug before deployment.**

## 4. Running Example: Inventory Module Managing Stock Reservations

Suppose an e-commerce application has:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── InsufficientStock.java
│   └── internal/
│       ├── StockReservationService.java
│       └── persistence/
│           ├── StockEntity.java
│           └── StockRepository.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── billing/
    ├── package-info.java
    └── internal/OrderPlacedListener.java
```

`inventory` owns the invariant: **never confirm reserving more stock than is available**. `ordering` may only request reservations through the public API and must not subtract the `available` column itself.

```mermaid
flowchart LR
    O["ordering<br/>PlaceOrderService"] -->|"reserve(...)"| A["inventory::reservations<br/>InventoryReservations"]
    A --> S["inventory.internal<br/>StockReservationService"]
    S --> R["inventory.internal.persistence<br/>StockRepository"]
    R --> DB[("Database<br/>inventory_stock")]
    O -.->|"does not access directly"| R
```

The code dependency direction from `ordering` to `inventory::reservations` is valid when published and declared. The repository, schema, and locking strategy belong to the **Inventory module itself**.

### 4.1. Public Contract

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid SKU and quantity");
        }
    }
}
```

```java
// inventory/reservations/InsufficientStock.java
package com.example.shop.inventory.reservations;

public class InsufficientStock extends RuntimeException {
    public InsufficientStock(String sku) {
        super("Insufficient available stock for SKU: " + sku);
    }
}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    void reserve(ReserveStock command);
}
```

This minimal example only models stock decrement behavior and **does not yet model reservation records**. In a real system, you often need `reservationId`, expiration, release commands, idempotency keys, and a ledger/state for error recovery. Here we keep the contract narrow to focus on **database testing** techniques.

### 4.2. Internal Persistence

Example using a JPA entity in the `inventory.internal.persistence` package:

```java
package com.example.shop.inventory.internal.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "inventory_stock")
public class StockEntity {

    @Id
    private String sku;
    private int available;

    protected StockEntity() {}

    public StockEntity(String sku, int available) {
        this.sku = sku;
        this.available = available;
    }

    public String getSku() { return sku; }
    public int getAvailable() { return available; }
}
```

Repository with a conditional update statement:

```java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockRepository extends JpaRepository<StockEntity, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory_stock
        SET available = available - :qty
        WHERE sku = :sku AND available >= :qty
        """, nativeQuery = true)
    int decrementIfAvailable(
        @Param("sku") String sku,
        @Param("qty") int quantity
    );
}
```

The SQL statement expresses the intent: **a conditional update** that only decrements stock when enough is available. In PostgreSQL, competing updates on the same row must coordinate through locks and evaluate the condition under transaction/isolation semantics; concurrency tests need to verify that assumption in a real environment.

Service implementation in the owning module:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.internal.persistence.StockRepository;
import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService implements InventoryReservations {

    private final StockRepository stocks;

    StockReservationService(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Override
    @Transactional
    public void reserve(ReserveStock command) {
        int affected = stocks.decrementIfAvailable(
            command.sku(), command.quantity()
        );
        if (affected != 1) {
            throw new InsufficientStock(command.sku());
        }
    }
}
```

This example illustrates a simple stock-control mechanism; **you cannot conclude that a full reservation workflow is correct** solely from a stock-decrement command. If a ledger, expiration time, release flow, or events are required, corresponding transactions and tests must be added. `StockEntity` and `StockRepository` types are used **only inside Inventory**.

### 4.3. Reference Schema

The SQL migration may look like:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_inventory_non_negative CHECK (available >= 0)
);
```

`CHECK (available >= 0)` is the **final data guardrail**, not a replacement for business checks or conditional updates. If production includes a reservation table, migrations must protect unique constraints, foreign keys, or consistency according to the real model. When using Flyway/Liquibase, run **the same migration set as production** in tests rather than silently generating a different schema for H2 and PostgreSQL.

## 5. A Module Test Is Not a Full-Application Test

Spring Modulith's `@ApplicationModuleTest` initializes a Spring test context scoped to the **application module containing the test class**, with dependency scope governed by the bootstrap configuration. Its strength is testing **a module's use cases and persistence** without automatically starting all unrelated modules.

### 5.1. Three Bootstrap Scopes

| `BootstrapMode` | Practical meaning | When to choose |
| --- | --- | --- |
| `STANDALONE` | Starts only the module under test | When testing Inventory independently and replacing external collaborators yourself if needed |
| `DIRECT_DEPENDENCIES` | Starts the module along with its direct dependencies | When testing Ordering with real Inventory through its interface |
| `ALL_DEPENDENCIES` | Includes transitive dependencies within the required scope | Multi-layer coupled tests with an explicit purpose |

`@ApplicationModuleTest` is not a mechanism that **automatically turns a repository into a mock**. If the bean under test requires a collaborator from a non-bootstrapped module, the test must provide a replacement bean/test double or pick an appropriate mode. And Java-level bootstrap scoping **does not automatically split a physical database into a separate database per module**; schema migrations and test data must be managed independently.

### 5.2. Writing Tests Through the Public API

Place the test in package `com.example.shop.inventory`:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Autowired InventoryReservations reservations;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesStockWhenAvailable() {
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            "SKU-MODULE-TEST", 3
        );

        reservations.reserve(new ReserveStock("SKU-MODULE-TEST", 2));

        Integer remaining = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-MODULE-TEST"
        );
        assertThat(remaining).isEqualTo(1);
    }
}
```

This is a **module test with the module's own real persistence**: invoked via `InventoryReservations`, observing persisted state via `JdbcTemplate`. The test assumes the schema was created by migrations, the test SKU does not yet exist, the datasource is configured, and data is cleaned between tests. In a real suite, use consistent fixtures/cleanup instead of relying on random SKUs or execution order.

Using direct SQL **in a test to seed/inspect fixtures** is a test-infrastructure choice; it is **different** from module `ordering` running production SQL to modify `inventory` tables and break ownership.

### 5.3. `@ApplicationModuleTest` vs. `@DataJpaTest`

| Criterion | `@DataJpaTest` | `@ApplicationModuleTest` |
| --- | --- | --- |
| Goal | Test the JPA/repository slice | Test module behavior and beans within module scope |
| Domain/business services | Usually not loaded by default | Loaded if within the appropriate module scope |
| Repository/mapping | Primary focus | Can be exercised as part of a use case |
| Replacing DB with embedded | Depends on auto-configuration/test annotations | Depends on Spring test context datasource config, **does not default to H2** |
| Best suited for | Custom queries, mappings, narrow repository tests | Business commands + transactions + persistence + events within a module |

`@DataJpaTest` is often paired with `@AutoConfigureTestDatabase(replace = NONE)` when you need to preserve a Testcontainers datasource. With `@ApplicationModuleTest`, however, the main question is **how the Spring Boot test context's datasource is configured** and whether the required beans are in module scope. Do not apply annotations mechanically.

## 6. Approach 1: Using an Embedded H2 Database for Module Tests

H2 is useful for basic persistence checks when fast startup is desired, such as testing simple mappings or service logic that does not rely on engine-specific SQL. An illustrative test configuration:

```properties
# application-test.properties (illustrative; place in the test resources of a real project)
spring.datasource.url=jdbc:h2:mem:inventorytest;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=

spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
```

This configuration file only takes effect if the project has H2 and Flyway/JPA dependencies as assumed, the migrations are H2-compatible, and the `test` profile is actually active. When the test uses the profile:

```java
@ActiveProfiles("test")
@ApplicationModuleTest
class InventoryWithH2Tests {
    // Call InventoryReservations, use JdbcTemplate to assert data.
}
```

**This snippet is an annotation skeleton**, not a complete test. If Flyway is not used, choose one clear, consistent schema-creation mechanism. Combining `ddl-auto=create-drop` with existing migrations can hide schema drift from production; do not inadvertently test a Hibernate-generated schema that production never uses.

### 6.1. When H2 Is a Reasonable Choice

- Queries use standard SQL/JPA and do not rely on PostgreSQL-specific features.
- Tests verify that a service calls the repository and reads/writes simple values.
- You want a fast suite to run frequently when changing rules insensitive to isolation/locking.
- There is at least one other test layer using a production-type database for critical queries and invariants.

### 6.2. What Can H2 Hide?

1. **Native SQL**: operators, `RETURNING`, functions, `jsonb`/`array` types, and syntax differences.
2. **Data types**: timestamps/timezones, UUIDs, enums, decimal precision, or collation.
3. **Transactions/isolation**: locking levels, concurrent reads, deadlocks, and conflicts can differ.
4. **Constraints**: some unique, foreign key, check, index, or deferred constraint behaviors differ from production.
5. **Migrations**: scripts written specifically for H2 can pass even when real PostgreSQL migrations fail.

H2 `MODE=PostgreSQL` makes some SQL statements more compatible, but **does not turn H2 into PostgreSQL**. For bugs suspected to involve the production database, reproduce them on the exact engine rather than relaxing SQL just to make tests pass on H2.

## 7. Approach 2: Using Real PostgreSQL with Testcontainers

When production runs PostgreSQL and the module faces risks around concurrent writes, locking, and migrations, using **PostgreSQLContainer** generally provides more trustworthy signals.

### 7.1. Required Components

Depending on Spring Boot, Spring Modulith, JUnit versions, and the build system, a project typically needs:

- Spring Boot starter test and Spring Modulith test starter.
- PostgreSQL JDBC driver and Spring Data JPA/JDBC matching the storage mechanism used.
- Testcontainers JUnit Jupiter and the corresponding PostgreSQL module.
- `spring-boot-testcontainers` integration if using `@ServiceConnection`.
- Flyway or Liquibase if production migrations use them.
- A compatible container runtime on developer machines and in CI.

**Align versions via the project's BOM** rather than mixing independent versions manually. The example below uses `@ServiceConnection`—a Testcontainers integration feature in **Spring Boot 3.1+**—and assumes dependencies are configured properly. For older versions or other setup styles, datasource properties can be supplied via `@DynamicPropertySource`.

### 7.2. A Module Test Running with PostgreSQLContainer

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresModuleTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations reservations;
    @Autowired JdbcTemplate jdbc;

    @BeforeEach
    void seed() {
        jdbc.update("DELETE FROM inventory_stock");
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            "SKU-1", 3
        );
    }

    @Test
    void reservesAndPersistsAvailableQuantity() {
        reservations.reserve(new ReserveStock("SKU-1", 2));

        assertThat(available("SKU-1")).isEqualTo(1);
    }

    @Test
    void rejectsInsufficientStockWithoutChangingDatabase() {
        assertThatThrownBy(
            () -> reservations.reserve(new ReserveStock("SKU-1", 4))
        ).isInstanceOf(InsufficientStock.class);

        assertThat(available("SKU-1")).isEqualTo(3);
    }

    private int available(String sku) {
        Integer result = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, sku
        );
        return result.intValue();
    }
}
```

This example has a clear scope: one Spring module, real beans, and a PostgreSQL engine in a container. It still assumes migrations create the `inventory_stock` table, a container runtime is ready, and no other test writes to the same table concurrently. In a real suite, **do not use a blanket `DELETE FROM`** when tests share a database and run in parallel; use separate databases/schemas, sequential locking, or fixtures with proper isolation.

`postgres:16-alpine` is **an example of pinning a major version**, not a directive to pick that exact version for current production. Reliable tests should choose the same database family and ideally the same major/minor version per product policy, along with any required extensions and migrations.

### 7.3. Without `@ServiceConnection`

You can use `@DynamicPropertySource` to supply datasource properties from the container:

```java
@Testcontainers
@ApplicationModuleTest
class InventoryWithDynamicPropertiesTests {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Import types from `org.springframework.test.context.DynamicPropertyRegistry`, `org.springframework.test.context.DynamicPropertySource`, Testcontainers, and `ApplicationModuleTest` as in the previous example. This is a **connection skeleton**, not a behavioral test yet because it has no `@Test` methods or assertions; pick one wiring strategy to avoid conflicting datasource configurations.

### 7.4. A Container Does Not Automatically Create the Right Test Schema

The container starts the **database engine**. It **does not decide** whether the application uses Flyway, Liquibase, or Hibernate to create tables. Tests should execute migrations from the same source as production:

```text
Testcontainers PostgreSQL
  -> Spring Boot DataSource
  -> Flyway/Liquibase migrations
  -> module repository / service
  -> @ApplicationModuleTest
  -> assert DB state and contract
```

If whole-application migrations run automatically, bootstrapping **only the Inventory module** does not mean migrations only run DDL for Inventory. Design migrations and startup configuration so the required schema is always present while avoiding seeding fixtures or launching adapters of unrelated modules.

## 8. Managing Fixtures and Test Data Isolation

A database test is only trustworthy if every run starts with a **deterministic initial state**. Running tests against yesterday's database or depending on method execution order is a common source of flakiness.

### 8.1. Strategies for Seeding and Cleaning Data

| Strategy | Benefits | Risks / caveats |
| --- | --- | --- |
| Seed via `JdbcTemplate` or repository in `@BeforeEach` | Clear data per test | Must clean up and maintain consistency during parallel execution |
| `@Sql` before/after tests | Transparent, easily reviewable SQL fixtures | Must control execution phase and transaction mode |
| Per-test transaction rollback | Fast when appropriate | Can hide errors that only occur at commit; does not roll back changes from other threads/transactions |
| Fresh schema/database per suite | Strong isolation | Slower, higher resource usage |
| Shared container per suite + isolated data | Faster startup | Must partition data to avoid leaks and contention across tests |
| Controlled truncate/delete reset | Simple for sequential runs | Can delete another test's data; FKs and cleanup order get complex |

**Do not put `@Transactional` on a test class by default when you want to verify real commits.** In Spring Test, a wrapping test transaction rolls back after the test and can make results look fine even when post-commit behavior or transactional listeners would fail in production. In particular, background threads do not automatically join the test thread's transaction.

### 8.2. Defining Data with Concrete Values

In a reservation test, fixtures should clearly state:

```text
SKU = "SKU-1"
available before command = 3
reserve quantity = 2
available after command = 1
```

Tests should verify both the **business outcome** and the **durable database state** when that is part of the guarantee. Asserting `verify(repository).save(...)` only proves a mock invocation, not that a row was updated, constraints were enforced, or the transaction committed.

### 8.3. Do Not Confuse Module Isolation with Database Isolation

`STANDALONE` in `@ApplicationModuleTest` restricts which beans/modules are bootstrapped. It **does not** create a separate schema for Inventory, nor does it forbid code inside a module from running SQL against another module's tables. That remains the responsibility of data design, SQL review, DB permissions, and integration tests.

Choose a dedicated datasource/fixture strategy per suite when needed. A module test against real PostgreSQL can still be unreliable if all tests share one database without proper cleanup.

## 9. Transaction Testing: Verifying Both Commit and Rollback

Transactions are a major source of divergence between mocks, H2, and real databases. For the Inventory module, distinguish three questions:

1. **Command succeeds:** is the new state persisted properly and committed?
2. **Command is rejected:** is the initial state preserved untouched?
3. **Failure mid-way across multiple steps:** are all changes rolled back or compensated as promised?

### 9.1. Do Not Assert Only Within the Same Persistence Context

With JPA, an entity managed in the persistence context may reflect new values **before SQL is flushed or the transaction commits**. If a test only reads the managed object again, it risks failing to verify persisted data.

Techniques depending on the situation:

- `EntityManager.flush()` to push SQL to the DB and catch constraint violations triggered on flush.
- `EntityManager.clear()` or querying via a separate context/transaction to avoid reading stale first-level cache entities.
- Inspecting data after **the service's transaction has actually completed**.
- For post-commit events, avoid habitually wrapping the entire test in a rolling-back transaction.

`flush()` **is not `commit()`**. Failures that only surface at commit time or in post-commit listeners need dedicated tests and cannot be fully replaced by `flush()`.

### 9.2. Multi-Step Rollback Example

Suppose Inventory also has a `stock_reservation` table to record hold tickets:

```text
Transaction Inventory.reserve()
  1. Decrement SKU available quantity
  2. Record new reservation
  3. Commit
```

If step 2 violates a unique constraint or throws an error, the desired invariant might be **no stock is deducted without a valid reservation record**. The test needs to inject/trigger a failure at step 2, invoke the real API via the Spring bean, and then query both tables in a separate transaction.

Do not test an internal method directly on `new StockReservationService(...)` if you expect `@Transactional` to work: Spring's transaction proxy must be applied via a managed bean and an external call. Nor should you rely on self-invocation expecting a transaction annotation on a method called via `this`.

### 9.3. Multi-Module Updates Do Not Guarantee Atomicity Automatically

If `ordering` calls `inventory.reserve(...)` and then `ordering.save(...)`, they **can** share a transaction when using the same datasource/transaction manager and invoked within a valid transaction. However, across two datasources, a message broker, or HTTP, `@Transactional` does not automatically span independent resources.

The design must specify: when an order is considered accepted; how stock is released if holding succeeds but saving the order fails; and how idempotency behaves when clients retry after timeouts. Per-module database tests must be paired with **workflow integration tests** to verify end-to-end behavior.

## 10. Concurrency Testing: Where Fakes Often Hide Bugs

Anti-pattern example:

```java
// Unsafe if two transactions read 1 at the same time and both write 0.
Stock stock = repository.findBySku(sku);
if (stock.getAvailable() >= 1) {
    stock.setAvailable(stock.getAvailable() - 1);
    repository.save(stock);
}
```

Two threads can both read `1` available, each conclude there is enough stock, and **both requests report success**, even though the database ends up with `0`. A `HashMap`-based fake or sequential test usually fails to reproduce this issue.

### 10.1. Invariant Scenario

Inputs:

- Available stock for `SKU-1` equals `1`.
- Two independent requests concurrently reserve `1` unit each.
- Each request calls the service **through the Spring proxy** and runs in its own transaction.

Expectations:

- **Exactly one request** succeeds if no waitlist/backorder flow exists.
- The other request receives the published out-of-stock error or equivalent rejection.
- Final available stock equals `0`, never negative.
- If a reservation table exists, exactly one active reservation is recorded.

### 10.2. Contention Test Skeleton with PostgreSQL

The following example uses the same container/fixture setup as `InventoryPostgresModuleTests` in Section 7. Two tasks wait for a shared start signal:

```java
@Test
void twoConcurrentReservationsCannotOversell() throws Exception {
    jdbc.update("UPDATE inventory_stock SET available = 1 WHERE sku = ?", "SKU-1");

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    try {
        Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start signal not received");
            }
            try {
                reservations.reserve(new ReserveStock("SKU-1", 1));
                return true;
            } catch (InsufficientStock expected) {
                return false;
            }
        };

        Future<Boolean> first = pool.submit(attempt);
        Future<Boolean> second = pool.submit(attempt);

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        long successes = Stream.of(first.get(10, TimeUnit.SECONDS),
                                  second.get(10, TimeUnit.SECONDS))
            .filter(Boolean::booleanValue).count();

        assertThat(successes).isEqualTo(1);
        assertThat(available("SKU-1")).isZero();
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

Imports omitted in this test skeleton: `java.util.concurrent.*`, `java.util.stream.Stream`, and the types/fixtures from Section 7. The example assumes the test **does not run inside a wrapping transaction on the test thread**, the service creates its own transactions, and the connection pool has enough connections for both calls. If the test suite runs in parallel, isolate data per test or run sequentially to avoid interference.

**A concurrent start latch does not guarantee that every interleaving is explored.** A contention test passing multiple times is more valuable than sequential tests, yet still not a formal proof that every execution schedule is sound. To raise confidence, combine atomic SQL updates/constraints, controlled repeated runs, and review of production isolation levels. Avoid adding `Thread.sleep(...)` to “induce a race”; sleeping does not synchronize threads reliably.

### 10.3. When Using Optimistic Locking

If an entity has `@Version` and updates via optimistic locking, one of the two competing transactions may fail with a version-conflict exception. The contract must decide whether that error is translated into a business rejection, a retry, or another outcome. Tests should not rigidly expect `InsufficientStock` **every time** if the implementation adopts different retry/version semantics.

What must be protected is the **invariant and published contract**, while accurately understanding which exceptions and transactions occur in the chosen implementation.

## 11. Events, Commits, and Database Module Tests

A module may publish domain events after changing the database, such as `StockReserved` or `OrderPlaced`. Events introduce questions beyond whether an `UPDATE` succeeded:

1. At which stage of the transaction is the event published?
2. Does the listener process before or after commit?
3. When the transaction rolls back, can a consumer receive an invalid “success”?
4. If the consumer fails, can the publication be retried/replayed?
5. When receiving duplicate messages, does the consumer cause duplicate side effects?

Spring Modulith provides mechanisms to help test events and module listeners, though exact semantics depend on annotations, publication registry configuration, and the project's version. Do not assume that merely using `@ApplicationModuleListener` yields **exactly-once** behavior from a business perspective.

### 11.1. Essential Event Tests

| Scenario | Expected outcome | Appropriate test level |
| --- | --- | --- |
| Stock/reservation write succeeds | Event carries valid hold ID and payload data | Module test with event assertions |
| Transaction rolls back | Success event must not be committed/delivered improperly to consumers | DB + transaction + event test |
| Listener fails once | Recorded/retried according to policy | Integration test with required event infrastructure |
| Same event received twice | Does not create two payment/order requests | Consumer module test with DB |
| Payload/schema changes | Consumer still deserializes and interprets properly or has migration | Contract/integration test |

When testing **post-commit events**, let the transaction genuinely finish before asserting, rather than inspecting published events inside a test transaction that ultimately rolls back. If the listener is asynchronous, use conditional waiting with an appropriate timeout rather than fixed sleeps.

### 11.2. No Need to Boot Billing for Every Inventory Test

An `InventoryReservations.reserve(...)` test can verify events emitted by Inventory within module scope. A test that genuinely needs to verify Payment/Billing receives and processes them will start or substitute the appropriate consumer at the **integration level**. Mixing every listener into every module test slows down execution and makes failures harder to attribute to a single responsibility.

## 12. Architectural Verification Alongside Database Tests

A real database does not automatically prevent `ordering` from importing an internal repository of `inventory`. That is an **architectural** flaw requiring a separate test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectPublishedBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

And in `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

`verify()` checks typical structural rules such as no dependency cycles, no references to internal packages of closed modules, and not exceeding `allowedDependencies`. However, it **does not verify the correctness of SQL, migrations, constraints, isolation, transactions, or reservation counts written under concurrency**.

Conversely, a database test can prove `inventory` does not oversell, yet fail to catch `ordering` calling `inventory.internal.StockRepository` directly if architectural rules are missing. Both layers of defense are **complementary**.

### 12.1. Verification Responsibility Matrix

| Question | `verify()` | `@ApplicationModuleTest` + DB | Event/integration |
| --- | :---: | :---: | :---: |
| Does a caller import an internal package? | **Yes** | Not the primary goal | Not the primary goal |
| Are there cycles between application modules? | **Yes** | Not guaranteed | Not guaranteed |
| Does the SQL run on PostgreSQL? | No | **Yes**, if the test uses PostgreSQL | Possible |
| Does the transaction truly roll back? | No | **Yes**, when commit/rollback is tested properly | Possible |
| No overselling under concurrency? | No | **Yes**, if test covers concurrency on real DB | Possible |
| Are duplicate events handled safely? | No | Testable in consumer module | **Recommended** |
| Does Booking–Inventory–Billing workflow succeed? | No | Only partially | **Yes**, via appropriate integration tests |
| Are SQL strings writing to another module's tables forbidden? | Not guaranteed | Not automatic | Needs SQL review/DB permissions/additional tests |

## 13. Choosing Module Test Modes When Depending on Another Database Module

Suppose `ordering` calls `InventoryReservations` to reserve stock. There are three distinct test objectives:

### Objective A — Test Ordering Logic Without Testing Inventory's Database

Choose `@ApplicationModuleTest` in `ordering` with `STANDALONE` scope and supply a test double for `InventoryReservations`. When testing **out-of-stock errors**, stub the collaborator to throw `InsufficientStock`; when testing successful ordering, stub the outcome described by the contract.

This test answers: **Does Ordering react properly to Inventory's contract outcomes?** It **does not answer** whether Inventory actually decrements stock.

### Objective B — Test Ordering–Inventory Coordination with a Real DB

Choose:

```java
@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingWithInventoryTests {
    // Real wiring of InventoryReservations and Testcontainers datasource.
}
```

When dependencies are published and configured properly, this test uses the real Inventory module to verify the ordering workflow against an appropriate database. Both Ordering and Inventory require fixtures, transactions, and cleanup between cases. If `ordering` also depends on catalog, direct dependencies scope may load the catalog module as well; supply the required infrastructure for it or split tests by purpose.

### Objective C — Test the Full Workflow with Listeners

Only expand bootstrap scope when needed, or write an integration test that starts the relevant modules and event infrastructure. If the goal includes billing/events, assert side effects and replay/retry handling—not just that the `reserve` API returned cleanly.

**Do not select `ALL_DEPENDENCIES` for every test** just to avoid missing beans. It enlarges scope, makes root-cause diagnosis harder, and can hide unintended dependency designs.

## 14. Integrating Database Module Tests into CI

A practical quality gate should be layered by cost and confidence:

```text
Pull request
  |
  +-- Compile + unit tests
  |     -> Pure logic, fast mock/fake tests
  |
  +-- ModularityTests
  |     -> ApplicationModules.verify()
  |     -> Block internal imports/cycles/invalid allowedDependencies
  |
  +-- @ApplicationModuleTest with embedded DB (where applicable)
  |     -> Simple queries and persistence behavior
  |
  +-- @ApplicationModuleTest with PostgreSQL Testcontainers
  |     -> Migrations, SQL, transactions, constraints, concurrency
  |
  +-- Event / contract / integration tests
  |     -> Commit, retry, listeners, cross-module side effects
  |
  +-- Required gates pass -> eligible to merge
```

### 14.1. Requirements for Running Containers in CI

- The CI runner must have a container runtime/daemon or a Testcontainers setup supported in that environment.
- Database images must be pulled according to the organization's network, registry, and version policies.
- Startup timeouts, container/connection counts, and resource limits should be bounded.
- Tests must not rely on a database running on a developer workstation or production secrets.
- Data must be isolated between parallel jobs/tests.
- When a container fails to start, the job must report an explicit infrastructure failure; never silently fall back to H2 while claiming the same verification quality.

### 14.2. Test Execution Policy

With Maven, projects can use `./mvnw -B test` for standard JUnit tests and an integration-test stage if Surefire/Failsafe are configured accordingly; Gradle uses the test tasks defined in the build. Verify that **tests are actually discovered**, not silently skipped by tags or profiles, and that CI returns a failure status when tests fail.

Do not assume every `@ApplicationModuleTest` is a “slow integration test”; cost mainly comes from how often contexts, containers, migrations, and fixtures run. Use controlled context reuse/caching without letting speed optimizations compromise isolation.

### 14.3. Recommended Quality Gate Matrix

| Gate | Minimum criteria | Risk if skipped |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.verify()` passes | Invalid dependencies and cycles emerge |
| **Business unit** | Rejection/acceptance commands follow tested rules | Refactoring alters domain decisions |
| **Persistence mapping/SQL** | Module tests use an appropriate DB, migrations run | SQL or mappings fail in production |
| **Transaction** | Tests cover commit, rollback, and mid-step errors | Partial/corrupted data after failures |
| **Concurrency** | Critical invariants tested on a production-type engine | Overselling/double booking |
| **Events** | Payload, timing, retry/idempotency verified | Duplicate events or events fired for invalid states |
| **Integration** | Modules collaborate properly via APIs/events | Consumers misinterpret contracts |

## 15. Common Pitfalls and How to Diagnose Them

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| Mock tests pass, production loses data | Mocks do not execute transactions/SQL | Move invariant checks to module tests with a real DB |
| H2 passes, PostgreSQL fails with SQL error | Dialect/function/data-type mismatch | Run migrations and queries on PostgreSQLContainer |
| Test passes with rollback, events never reach listener | Test transaction never committed | Write a test with real commit, observe publication/consumer |
| Test passes alone, fails in suite | Dirty fixtures, shared DB, parallel writes | Isolate data and enforce deterministic cleanup |
| Concurrency test fails intermittently | Real race condition or poor test synchronization | Inspect logs, transactions, latches, pool size, isolation |
| `@ApplicationModuleTest` missing Inventory bean | Module scope excludes dependency or lacks test double | Choose `DIRECT_DEPENDENCIES` or intentionally stub collaborator |
| `@ApplicationModuleTest` takes too long | Repeated container/migration/context startups | Reuse contexts carefully, narrow scope, optimize fixtures |
| Migration fails when module test runs standalone | App-wide migration assumes other beans/modules | Separate schema responsibilities or configure migrations properly |
| `verify()` passes yet modules edit each other's tables | Dependency hidden inside SQL strings | Review SQL/DB permissions, add integration/architecture rules |
| `assertThat(repository.save(...))` passes yet DB is wrong | Testing a mock or missing flush/commit | Re-read DB after transaction, assert rows/constraints |

### 15.1. Debugging Sequence for a Failing Database Test

1. Check the **actual engine** connected: H2, PostgreSQL container, or another DB?
2. Check the **schema/migration version**: do tables/columns/indexes/constraints exist as in production?
3. Check **fixtures and cleanup**: are leftover rows remaining from a previous test?
4. Check **transaction boundaries**: is the service called via a managed bean or instantiated directly with `new`? Is the test wrapped in a rolling-back transaction?
5. Check **queries and isolation**: is the SQL compatible and locking as intended?
6. Check **module scope**: were dependent beans and modules bootstrapped properly?
7. Check **concurrency test setup**: do calls use two separate connections/transactions and a sensible starting barrier?
8. Only after identifying the root cause should you modify code, migrations, or test configuration.

## 16. Hands-On Exercise: Seat Hold Testing with H2 and PostgreSQL

A ticketing system has a `seatallocation` module with API `SeatHolds.hold(showId, seatId, requestId)` and a seat-hold table. Business rule: **a seat for a given show must never have two active holds simultaneously**. Other teams may only call the API and must not access `SeatHoldRepository`.

### 16.1. Tasks

1. List tests that **can use mocks**, tests that **can use H2**, and tests that **should prioritize real PostgreSQL**.
2. Write an `@ApplicationModuleTest` with an appropriate test database proving successful seat holds and rejection of already-held seats.
3. Create fixtures for one show and one seat, specifying how data is cleaned up.
4. Write a concurrency test with two requests holding the same seat; assert success count and active hold count.
5. Write a rollback test when persisting the hold fails mid-transaction.
6. If the module emits `SeatHeld`, add an event test verifying payload correctness and that it only takes effect under the proper transactional state.
7. Add an `ApplicationModules.verify()` test blocking `booking` from importing `seatallocation.internal.SeatHoldRepository`.
8. Propose suitable CI stages and state the consequences if a runner lacks a container runtime.

### 16.2. Reference Solution Outline

**Mock/fake** works for testing how `booking` reacts when `SeatHolds` reports a seat is busy; it does not prove the seat is actually locked. **H2** can check mappings, basic reads/writes, and simple constraints if the schema is compatible. **PostgreSQL Testcontainers** should be used to test no double-booking under concurrency, transactions, unique/index strategies, and production migrations.

A minimal test case set:

| Case | Input | Expected outcome |
| --- | --- | --- |
| `holdAvailableSeat` | An unheld seat | Valid receipt, one hold record persisted |
| `rejectAlreadyHeldSeat` | An existing active hold | Subsequent command rejected per contract |
| `sameRequestIdIsIdempotent` | Resend same request ID | Returns prior result or contract-compliant outcome without creating a new hold |
| `concurrentHoldCannotDoubleBook` | Two requests with different IDs starting together | At most one active hold |
| `rollbackOnPersistFailure` | Failure while saving hold | Seat is not left marked held without a valid record |
| `holdExpiryAllowsNewRequest` | Old hold expired under a controllable clock | Can be held again per policy without violating constraints |
| `eventFollowsCommittedHold` | Creating/rolling back a hold | Consumers only observe states matching committed semantics |

**Note:** If the design places a unique constraint on `(show_id, seat_id)` across all rows, an expired hold might still block inserting a new hold. Tests must reflect the **actual storage strategy**, such as state transitions, deleting/revoking rows, or a partial unique index for active holds. A good test suite also reveals when a schema fails to accommodate expiration rules.

### 16.3. Parallel Architecture Review

Booking module:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "seatallocation::holds"
)
package com.example.tickets.booking;
```

SeatAllocation publishes the `holds` package via `@NamedInterface("holds")`. Architecture test:

```java
@Test
void moduleBoundariesAreRespected() {
    ApplicationModules.of(TicketsApplication.class).verify();
}
```

That test blocks dependencies on internal classes, but **does not** prove a seat cannot be held twice. Conversely, a passing PostgreSQL seat-hold test **does not** prove Booking used the proper module API. You need both.

## 17. Database Selection Checklist for Module Tests

- [ ] Identify whether the test protects **business logic**, **persistence**, **transactions**, or **integration**.
- [ ] Distinguish mock/fake repositories from the H2 engine and from production-type databases.
- [ ] Never use mock tests to claim SQL, constraints, isolation, or locking have been verified.
- [ ] Critical queries/native SQL and migrations have tests running on the exact production engine.
- [ ] `@ApplicationModuleTest` is placed in the right module package with a bootstrap mode matching the goal.
- [ ] Module APIs are invoked through public interfaces; another module's repositories and entities are never accessed.
- [ ] Schemas are created via migrations or a single chosen consistent mechanism; never silently use a test-only schema differing from production.
- [ ] Fixtures are deterministic, with proper cleanup/isolation when suites run in parallel.
- [ ] Commit/rollback tests are not masked by a wrapping test transaction hiding post-commit behavior.
- [ ] JPA tests distinguish entities in the persistence context from durably persisted data.
- [ ] Invariants exposed to race conditions are tested across separate transactions on an appropriate engine.
- [ ] Event/integration tests guard events, retries, idempotency, and cross-module side effects.
- [ ] `ApplicationModules.verify()` runs in CI to catch cycles and boundary-crossing dependencies.
- [ ] CI has the required container runtime and does not silently downgrade verification quality from PostgreSQL to H2.
- [ ] Flaky failures are analyzed across schema, data, transactions, and concurrency rather than disabling tests.

**Takeaway:** `@ApplicationModuleTest` lets you test **a single capability/module**; mocks, H2, and Testcontainers determine the **level of storage realism** in that test. Use test doubles for decisions and simple orchestration; use real databases for guarantees that depend on SQL, transactions, constraints, and concurrency. By combining database tests with `ApplicationModules.verify()`, event tests, and integration tests in CI, you protect both **architectural boundaries** and **data correctness** as the system evolves.
