# Reducing Database Preparation Time

## Learning Objectives

After this lesson, you will be able to:

1. Decompose **database preparation time for `@ApplicationModuleTest`** into database/container startup, `DataSource` creation, running migrations, building JPA metadata, seeding fixtures, and cleanup.
2. Choose **the database level matching the contract**: no DB, in-memory H2 with real services/repositories, or PostgreSQL Testcontainers to verify SQL and engine-specific behavior.
3. Write JUnit tests using `@ApplicationModuleTest(STANDALONE)` with a **real JPA repository and Flyway migration**, verifying committed rows and rolled-back rows without confusing `flush` with `commit`.
4. Avoid redundant migration runs and container launches caused by context fragmentation, `@DirtiesContext`, differing profiles, bean overrides, or JVM forks.
5. Use **small, local, deterministic** test data instead of a system-wide seed; choose between `@Sql`, transaction rollback, or committed cleanup based on test semantics.
6. Configure Testcontainers with a **lifecycle compatible with the Spring context cache**, avoiding reuse of a `DataSource` pointing to a stopped container.
7. Measure cold startup, migrations, and per-test cleanup separately in the same environment before claiming performance gains.
8. Establish CI checklists and quality gates without sacrificing `ApplicationModules.verify()`, transactions, events, or real-database integration verification.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: verifying architectural boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, events, databases, and integrations, combined with CI quality gates to prevent invalid dependencies and regressions. **The sole focus of this lesson is optimizing database preparation time**, not tuning production SQL queries or running HTTP load benchmarks.

> **Version scope:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, Spring Data JPA, Flyway, JUnit Jupiter, H2, and Testcontainers. Code uses Spring Boot 3.x imports; projects on Spring Boot 4/Modulith 2.x should align starters and imports with their actual BOM.

## 1. Identify Which Phase of Database Work Is Taking Time

An `@ApplicationModuleTest` with JPA usually prepares much more than a single JDBC connection:

```mermaid
flowchart TD
    J["JUnit needs ApplicationContext"] --> K{"Spring TestContext cache HIT?"}
    K -->|"HIT"| M["Reuse context + DataSource"]
    K -->|"MISS"| B["Bootstrap module and auto-config"]
    B --> D["Start DB or Testcontainer if needed"]
    D --> P["Initialize DataSource/pool"]
    P --> F["Flyway/Liquibase migrations"]
    F --> H["Build EntityManagerFactory/JPA metadata"]
    H --> C["Cache ApplicationContext"]
    C --> M
    M --> S["Prepare per-test fixture"]
    S --> T["Run service/repository assertions"]
    T --> X["Rollback or cleanup fixture"]
```

You can model the relative cost as:

\[
T_{\mathrm{suite}} \approx
T_{\mathrm{container}} +
\sum_{\mathrm{context\ misses}}
  (T_{\mathrm{datasource}}+T_{\mathrm{migration}}+T_{\mathrm{JPA}})
+ \sum_{\mathrm{test\ cases}}
  (T_{\mathrm{fixture}}+T_{\mathrm{case}}+T_{\mathrm{cleanup}})
\]

This is an **investigative model**, not an exact additive timing formula: containers can be shared, migrations only apply work when the schema needs updating, and steps may overlap.

| Component | Cost symptom | What to measure |
| --- | --- | --- |
| Image pull / Docker / container startup | Noticeably slow on cold runs, faster on subsequent runs | Time to start PostgreSQL container, number of containers created |
| `DataSource` / connection pool | Connection timeouts, repeated connection openings | First connection time, pool logs |
| Flyway/Liquibase | Context startup pauses inside `migrate()` | Migration version count, duration, execution count |
| Hibernate/JPA metadata | Each context builds an `EntityManagerFactory` | JPA initialization time and scanned entity count |
| Fixture | `@BeforeEach` or `@Sql` loads thousands of rows per method | Total rows inserted/deleted and fixture time |
| Cleanup | `TRUNCATE`, schema recreation, `@DirtiesContext` per test | Cost per cleanup cycle and cold rebootstrap |

**First principle:** pinpoint what is slow before optimizing. If tests are slow because migrations run 20 times, changing the Hikari pool size will not fix the root cause; if tests are slow because every test inserts 100,000 rows, enlarging the TestContext cache will not help much either.

## 2. A Small JPA Model That Still Verifies Real Persistence

Suppose we have an `orders` module, while `catalog` and `notifications` do not need to bootstrap in `orders`'s database tests:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
└── orders/
    ├── OrderPlacement.java
    └── internal/
        ├── PurchaseOrder.java
        ├── PurchaseOrderRepository.java
        └── DefaultOrderPlacement.java

src/main/resources/db/migration/
└── V1__create_purchase_orders.sql

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersDatabaseTests.java
    ├── OrdersRollbackOnlyTests.java
    └── OrdersPostgresCompatibilityTests.java

src/test/resources/
├── application-module-db.properties
└── application-postgres-db.properties
```

In `@ApplicationModuleTest(STANDALONE)`, Spring Modulith restricts component scanning and entity scanning to the `orders` module; **`orders`'s repository and entity remain real**, while implementations in unselected modules do not need to start. **Do not** use `@MockBean` or `@MockitoBean` on the repository under verification.

### Application and Dependencies

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Gradle Groovy DSL; assuming Spring Boot and Spring Modulith BOMs manage compatible versions:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    implementation 'org.flywaydb:flyway-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testRuntimeOnly 'com.h2database:h2'

    // Only needed if running the PostgreSQL Testcontainers variant in section 7:
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
    testRuntimeOnly 'org.flywaydb:flyway-database-postgresql'
}
```

H2 serves **fast database tests**; Testcontainers and the PostgreSQL driver are dependencies for **compatibility/integration groups**. You do not need to put a PostgreSQL container in every test just because production runs PostgreSQL, nor may you treat H2 as proof of PostgreSQL-specific SQL behavior.

### Minimal Schema Migration

```sql
-- src/main/resources/db/migration/V1__create_purchase_orders.sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    state VARCHAR(16) NOT NULL
);
```

This DDL is chosen to run identically on both H2 and PostgreSQL for illustration. When production uses vendor-specific types, indexes, collations, or functions, migrations must be verified against the **production engine**, not H2 alone.

### Entity and Repository

```java
// src/main/java/com/acme/shop/orders/internal/PurchaseOrder.java
package com.acme.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, length = 16)
    private String state;

    protected PurchaseOrder() {
    }

    PurchaseOrder(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
        this.state = "PLACED";
    }

    public Long getId() {
        return id;
    }
}
```

```java
// src/main/java/com/acme/shop/orders/internal/
// PurchaseOrderRepository.java
package com.acme.shop.orders.internal;

import org.springframework.data.jpa.repository.JpaRepository;

interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

The repository stays in `orders.internal`, not exposed as a cross-module API. Tests will use `JdbcTemplate` **solely to observe the DB after the use case finishes**, without coupling controllers or application services to JDBC.

### Transactional Application Service

```java
// src/main/java/com/acme/shop/orders/OrderPlacement.java
package com.acme.shop.orders;

public interface OrderPlacement {
    Long place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/orders/internal/
// DefaultOrderPlacement.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderPlacement;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderPlacement implements OrderPlacement {

    private final PurchaseOrderRepository orders;

    DefaultOrderPlacement(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Override
    @Transactional
    public Long place(String sku, int quantity) {
        PurchaseOrder saved = orders.saveAndFlush(
                new PurchaseOrder(sku, quantity));

        // Fault injection ONLY for the rollback demo, not a
        // business rule to keep in real production code.
        if ("ROLLBACK-DEMO".equals(sku)) {
            throw new IllegalStateException("ROLLBACK_DEMO");
        }

        return saved.getId();
    }
}
```

`saveAndFlush()` forces Hibernate to synchronize SQL to the database inside the transaction; **a flush is not a commit**. Only when the service returns normally without an enclosing test-managed transaction does the Spring transaction interceptor commit. When an unchecked exception is thrown after flushing, the transaction **rolls back** and the row is not durably persisted.

**Pedagogical note:** SKU-based fault injection is a simulation to make rollback easy to verify, not a production design. In real projects, trigger rollback via genuine domain/adapter failures and test the corresponding rollback rules.

## 3. Create the Schema Once Per Context, Not Once Per Test

With Spring Boot, Flyway serves as the migration mechanism when the application context prepares the database. How to organize fast tests:

1. **Versioned migrations** describe the application schema.
2. `spring.jpa.hibernate.ddl-auto=validate` verifies entity-to-schema compatibility at Hibernate's validation level instead of silently recreating tables via `create-drop`.
3. Test contexts are **cached when configurations match**; the context's in-memory H2 database stays tied to its `DataSource`.
4. Each test prepares only **the minimal required data**, without re-running full DDL.

Example profile:

```properties
# src/test/resources/application-module-db.properties
spring.datasource.generate-unique-name=true
spring.flyway.enabled=true
spring.jpa.hibernate.ddl-auto=validate
spring.sql.init.mode=never

logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.flywaydb=INFO
```

`spring.datasource.generate-unique-name=true` ensures each embedded datasource receives a unique name per context initialization instead of unintentionally pointing at one fixed H2 database. **Within the same cached context**, tests still share **the same database**, which is why the isolation/cleanup strategies in section 5 are required. This prevents two **different contexts** from colliding on the same H2 name in the sample suite; it does not replace transaction isolation.

### Do Not Blindly Mix Two Schema-Generation Tools

Avoid configurations like:

```properties
# Configuration needing review; not used in the demo profile:
# spring.jpa.hibernate.ddl-auto=create-drop
# spring.flyway.enabled=true
# spring.sql.init.mode=always
```

Combining Flyway, Hibernate schema generation, and `schema.sql` easily causes duplicate work, ordering discrepancies, and test schemas that diverge from production. Spring Boot advises against mixing multiple database initialization mechanisms without a specific reason.

**Do not disable Flyway across all integration tests just for speed.** If the goal is proving production migrations run cleanly, Flyway must be active. If a group of tests only checks algorithms unrelated to the DB, move them to **unit/module tests that do not bootstrap a database**, rather than keeping a database context with migrations arbitrarily turned off.

### Modulith Scopes Modules, but Migration Scripts Have Their Own Scope

`STANDALONE` narrows Spring components and entity scanning to the selected module. It **does not automatically ensure** Flyway runs only `orders`'s SQL migrations: Flyway reads its configured locations, such as `classpath:db/migration`.

If a large application stores every module's migrations in a single location, an `orders` test may still validate/run migrations unrelated to `orders` entities. Options that **require consistent design**:

- Keep full-application migrations and pay the cost in tests verifying the production schema.
- Split migration locations per module/schema **when the database architecture truly supports it**, configuring test/production locations intentionally.
- Use a small schema fixture for lower-level tests not tasked with verifying migrations, **while keeping a dedicated migration integration test suite in CI**.

Do not blindly point `spring.flyway.locations` at `orders` alone if the real repository relies on foreign keys or shared tables in other modules; doing so creates a **test database that misrepresents the real system**.

## 4. JUnit Verification of Commit and Rollback with Minimal Setup Cost

Place `OrdersDatabaseTests` in package `com.acme.shop.orders` so `@ApplicationModuleTest` selects the right module. The test **does not put `@Transactional` at the class level**, because the goal is observing the **service's** transaction rather than an uncommitted test transaction.

```java
// src/test/java/com/acme/shop/orders/OrdersDatabaseTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("module-db")
@Sql(
        statements = "DELETE FROM purchase_orders",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
        config = @SqlConfig(
                transactionMode = SqlConfig.TransactionMode.ISOLATED))
@Sql(
        statements = "DELETE FROM purchase_orders",
        executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
        config = @SqlConfig(
                transactionMode = SqlConfig.TransactionMode.ISOLATED))
class OrdersDatabaseTests {

    @Autowired
    OrderPlacement orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void committedServiceCallCreatesExactlyOneRow() {
        Long id = orders.place("BK-42", 2);

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders WHERE id = ?",
                Integer.class, id);
        String sku = jdbc.queryForObject(
                "SELECT sku FROM purchase_orders WHERE id = ?",
                String.class, id);
        Integer quantity = jdbc.queryForObject(
                "SELECT quantity FROM purchase_orders WHERE id = ?",
                Integer.class, id);

        assertThat(count).isEqualTo(1);
        assertThat(sku).isEqualTo("BK-42");
        assertThat(quantity).isEqualTo(2);
    }

    @Test
    void uncheckedFailureRollsBackEvenAfterFlush() {
        assertThatThrownBy(() ->
                orders.place("ROLLBACK-DEMO", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("ROLLBACK_DEMO");

        Integer remaining = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders",
                Integer.class);

        assertThat(remaining).isZero();
    }
}
```

In this test:

1. The database/schema is created and migrated **when the context starts**, rather than creating tables in `@BeforeEach`.
2. `@Sql` before each test clears leftover data, giving every method a deterministic baseline.
3. The real service uses `@Transactional`; because no test-managed transaction wraps it, a successful call commits before JDBC reads the table.
4. `@Sql` after each test cleans up the fixture, preventing data leaks into other test classes sharing the context.
5. `SqlConfig.TransactionMode.ISOLATED` requires cleanup scripts to run in their own committed transaction; this **differs** from cleanup accidentally joining a test transaction about to roll back.

**An intentional trade-off:** two `DELETE` statements per test are clear and reliable for small tables, though not the fastest pattern for every project. When a method only needs pure transaction rollback, use the approach in section 5. When multiple tables have foreign keys, perform ordered cleanup or use an appropriate fixture builder/transaction strategy.

### Why Not Assert a Fixed ID?

With an identity column, IDs can keep incrementing even after a row rolls back or rows are deleted. Avoid `assertThat(id).isEqualTo(1L)` unless the test is specifically verifying **ID generation policy**. Query using the returned ID instead.

### When Should the Test Above Not Run in Parallel?

Both methods share the same schema and execute `DELETE FROM purchase_orders`; if they run concurrently against the same context, one test can delete another's rows. With this cleanup style, **run them sequentially**, or partition datasets/schemas/databases per test if parallelism is truly required.

## 5. Cheaper Data Cleanup: Test Transaction Rollback or Committed Cleanup?

No single cleanup technique fits every test type. What matters is **what you need to prove**.

| Goal | Usually suitable approach | Risk to remember |
| --- | --- | --- |
| Verify repository queries, mappings, validation in one thread | `@Transactional` test + default rollback | Does not prove real commit or `AFTER_COMMIT` callbacks |
| Verify service transaction commit/rollback | Non-`@Transactional` test; independent fixture cleanup | Must explicitly delete data after the method |
| Verify HTTP via `RANDOM_PORT` | Real DB cleanup / isolated fixtures | Test-thread transaction **does not propagate** to server threads |
| Verify PostgreSQL constraints, locks, sequences, isolation levels | PostgreSQL Testcontainers and separate transactions | Slower than H2; requires proper cleanup and lifecycle |
| Verify `AFTER_COMMIT` events | Use-case transaction commits for real; observe listener/outcome | `@Transactional` test rollback can prevent listeners from firing |

### Fast Option for Tests **That Only Need Rollback at Method End**

```java
// src/test/java/com/acme/shop/orders/OrdersRollbackOnlyTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("module-db")
@Transactional
class OrdersRollbackOnlyTests {

    @Autowired
    OrderPlacement orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void validatesRepositoryWriteWithinTestTransaction() {
        Long id = orders.place("BK-42", 1);

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders WHERE id = ?",
                Integer.class, id);

        assertThat(count).isEqualTo(1);
        // Spring TestContext rolls back the test transaction
        // when the method completes by default.
    }
}
```

This is a **valid test for business/persistence logic inside the active transaction**, but **does not prove the service committed**. `OrderPlacement.place(...)` normally uses `REQUIRED` propagation and **joins the test-managed transaction**; JDBC in the same transaction sees uncommitted rows. At method end, TestContext rolls back.

Never use this test to claim that `AFTER_COMMIT` listeners, outbox event registries, or HTTP requests on a server thread completed durably.

### Optimize Fixtures Instead of Reinitializing the Database

The typical order of preference should be:

1. **No seed needed:** create required data via a single service or repository call.
2. **1–10 seed rows:** use `@Sql` or a simple fixture builder with explicit primary/unique keys.
3. **Dataset with many relationships:** use a transactional/batch-insert builder or a small SQL script per test class.
4. **Very large datasets for benchmarking:** isolate into a **dedicated performance/scale test**; never load them in every `@ApplicationModuleTest`.

Avoid this pattern:

```java
// ANTI-PATTERN: every method reloads the entire company's data.
@BeforeEach
void seedAllModules() {
    loadAllOrders();
    loadAllCustomers();
    loadAllPayments();
    loadAllInventory();
}
```

The snippet above is **pseudocode**, not part of the sample source. It makes fixture cost scale with method count and drags unrelated modules into an `orders` test.

**Do not skip migrations just because seed SQL files contain DDL.** Keep **schema migrations** (versioned, at context setup) clearly separated from **test data fixtures** (small, easily cleaned up).

## 6. Avoid Repeated Migrations and Container Starts from Context Fragmentation

The Spring TestContext cache stores `ApplicationContext` instances within **the same test worker JVM**, keyed by effective configuration. With JPA, each distinct context may build its own pool, Hibernate metadata, and migration state; if a container is context-scoped, it may also restart.

Common causes:

| Change in test | Possible consequence | Mitigation |
| --- | --- | --- |
| `@ActiveProfiles("module-db")` in A, different profile in B | Different context cache key | Share a profile across genuinely equivalent tests |
| Class-specific `@TestPropertySource` | Each class gets a separate context | Move shared properties into a shared profile/file |
| `@MockitoBean` with different type/field name/qualifier | Different `contextCustomizers` | Standardize mocks at **the right API boundary** |
| `@DirtiesContext` after every test | Context closes/restarts; in-memory DB may lose state | Use transaction rollback or fixture cleanup |
| Running every class in its own JVM fork | Cache is not shared across processes | Balance fork and parallelization policies |
| Different `@Import` Testcontainers configurations | Context and container lifecycles split | Share one test configuration when contracts match |
| `STANDALONE` vs `ALL_DEPENDENCIES` | More modules/repositories/entities, heavier setup | Widen scope only when testing real integration |

### Do Not Use `@DirtiesContext` as a “Reset Database” Button

```java
// AVOID when you only need to delete a few test rows:
@org.springframework.test.annotation.DirtiesContext(
        classMode = org.springframework.test.annotation
                .DirtiesContext.ClassMode.AFTER_CLASS)
```

Context invalidation can force **re-initialization of `DataSource`, JPA, and Flyway**, which is orders of magnitude more expensive than deleting a few rows. `@DirtiesContext` should only be used when **the entire context is genuinely no longer safe to reuse**.

### Watch H2 Database Names

An anti-pattern:

```properties
# Can cause state bleed if multiple contexts share the same DB name in one JVM:
spring.datasource.url=jdbc:h2:mem:orders_shared;DB_CLOSE_DELAY=-1
```

If multiple distinct contexts point to the same named in-memory H2 database, and closing connections leaves the database alive, migrations, schemas, and fixtures can leak state unintentionally. Do not try to “increase reuse” by pinning every test to a fixed H2 URL without unified lifecycle and cleanup.

In the main example, `spring.datasource.generate-unique-name=true` gives each embedded DB context its own name cleanly, while **reuse within the same context** is handled by the TestContext cache.

## 7. PostgreSQL Testcontainers: Pay the Cost When You Need the Real Engine

H2 can verify JPA mappings and most basic data flows quickly, yet **cannot replace** PostgreSQL when you rely on:

- PostgreSQL-specific data types (`jsonb`, arrays, enums), functions, constraints, or indexes.
- Native SQL, transaction isolation, locking, `ON CONFLICT`, or `RETURNING`.
- Flyway migrations containing PostgreSQL-only SQL.
- Event/outbox or concurrent transaction scenarios sensitive to engine semantics.

When needed, write a **dedicated integration test group** whose container lives alongside the `ApplicationContext`, rather than spinning up a new PostgreSQL container for every test method.

### Container as a Spring Test Bean

```java
// src/test/java/com/acme/shop/orders/PostgresTestConfig.java
package com.acme.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection
        .ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName("orders_test");
    }
}
```

Spring Boot 3.5 supports managing containers as Spring beans: the container bean starts before dependent beans and stops after the Spring context closes. `@ServiceConnection` supplies connection details to `DataSource`, avoiding hardcoded ports/passwords or custom `@DynamicPropertySource` boilerplate in this example.

### JUnit Integration Test Using Real PostgreSQL

```java
// src/test/java/com/acme/shop/orders/
// OrdersPostgresCompatibilityTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("postgres-db")
@Import(PostgresTestConfig.class)
@Sql(
        statements = "DELETE FROM purchase_orders",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
        config = @SqlConfig(
                transactionMode = SqlConfig.TransactionMode.ISOLATED))
@Sql(
        statements = "DELETE FROM purchase_orders",
        executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
        config = @SqlConfig(
                transactionMode = SqlConfig.TransactionMode.ISOLATED))
class OrdersPostgresCompatibilityTests {

    @Autowired
    OrderPlacement orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void migratedPostgresSchemaPersistsOrder() {
        Long id = orders.place("BK-42", 2);

        assertThat(jdbc.queryForObject(
                "SELECT sku FROM purchase_orders WHERE id = ?",
                String.class, id))
                .isEqualTo("BK-42");
    }
}
```

Profile:

```properties
# src/test/resources/application-postgres-db.properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
spring.sql.init.mode=never
```

**Practical notes:** `org.flywaydb:flyway-database-postgresql` may be required by newer Flyway releases when targeting PostgreSQL. The machine or CI runner must have Docker or a compatible container runtime. Choose a tested image with security update policies; do not copy the example image version blindly if production uses a different major version.

### Avoid Container Lifecycles Shorter Than the Cached Context

A configuration such as:

```java
// ERROR-PRONE when a cached context outlives multiple classes:
@Testcontainers
class SomeTest {
    @Container
    static PostgreSQLContainer<?> postgres = /* ... */;
}
```

is managed by the Testcontainers JUnit extension on a per-class lifecycle, whereas Spring may **cache the ApplicationContext longer than that class**. The next test class then reuses a context whose `DataSource` points to a stopped container.

When multiple classes share a database integration context, prefer a **Spring-managed container `@Bean` + `@ServiceConnection`** or Spring Boot's `@ImportTestcontainers` configuration. Do not maintain an unmanaged “forever” static container without cleanup, nor rely on reusable containers as a default CI strategy.

### Should You Enable `withReuse(true)`?

Testcontainers offers container reuse for local development depending on environment setup, but **it is not a default CI isolation strategy**. Reusing a container across builds can retain schemas, data, and publication state from earlier runs; strict reset and security policies are required. First maximize **context caching within the same test run** and fixture cleanup, and only consider cross-process reuse with strong evidence and tight controls.

## 8. Controlled Measurement and Optimization Without Arbitrary Millisecond Thresholds

### Measure Four Scenarios

| Scenario | Setup | What to observe |
| --- | --- | --- |
| A: H2 cold | `STANDALONE`, `module-db` profile, fresh context | Flyway + JPA startup, migration count, wall-clock |
| B: H2 warm | Multiple test methods/classes sharing cached context | Context cache hit, no JPA/Flyway rebuild |
| C: PostgreSQL cold | Container bean + `@ServiceConnection` | Container + connection + migration + JPA time |
| D: PostgreSQL warm | Multiple methods/classes sharing container-context | Container stays alive, no per-method rebootstrap |

To observe behavior, configure loggers:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.flywaydb=INFO
logging.level.com.zaxxer.hikari=DEBUG
```

**Log caution:** Hikari DEBUG logs can print connection/pool settings; never expose credentials or sensitive URLs in public CI logs.

Illustrative Gradle commands:

```bash
./gradlew test \
  --tests 'com.acme.shop.orders.OrdersDatabaseTests' \
  --rerun-tasks --no-build-cache
```

```bash
./gradlew test \
  --tests 'com.acme.shop.orders.OrdersPostgresCompatibilityTests' \
  --rerun-tasks --no-build-cache
```

Run several iterations under identical JDK, CPU/RAM, Gradle forks, Docker image cache, and test selection. Record separately:

- Cold `ApplicationContext` startup time (Spring Boot startup log).
- Flyway migration count/time and whether migrations re-ran due to a fresh database.
- Context cache miss/hit counts.
- Execution time of `@Sql` or per-method fixture scripts.
- Total test wall-clock duration, container count created, and variance across runs.

`--rerun-tasks` and `--no-build-cache` prevent Gradle from skipping the task or restoring cached outputs; **they do not disable Spring's TestContext cache** inside the test JVM.

### Do Not Time Context Startup with a Clock Inside `@Test`

```java
// ILLUSTRATION OF WHERE NOT TO MEASURE:
// long start = System.nanoTime();
// orders.place("BK-42", 2);
// long elapsed = System.nanoTime() - start;
```

A timer in the `@Test` body usually measures only the service/repository call after **the Spring context and schema are already prepared**, so it cannot answer “why is database setup slow?”. Measure startup/context, fixtures, and execution separately.

### Do Not Optimize by Turning Off Migrations and Calling Tests Sufficient

If tests only need a repository working on a simple schema, you may have a lightweight H2 group with suitable fixtures. However, you must keep **at least one integration test group** applying **real migrations** to a production-compatible database to verify compatibility. Avoid taking shortcuts that allow broken migrations to surface only after deployment.

## 9. Troubleshooting Checklist When Database Setup Is Slow

| Symptom | Root cause to check | Targeted fix |
| --- | --- | --- |
| Every test method opens a new DB/schema | Context dirtied, per-method datasource, per-method container | Cache context, use rollback or fixture cleanup |
| Flyway runs repeatedly in the suite | Multiple contexts, distinct H2 DBs, container recreation | Standardize test configs; avoid arbitrary invalidations |
| H2 tests pass while PostgreSQL migrations fail | SQL dialect/type/index differences | Run PostgreSQL migration integration tests |
| `@BeforeEach` imports massive datasets | System-wide fixtures | Minimal data, row-level seeds |
| Cleanup is too slow | Truncating/recreating many tables, FK cascades | Transaction rollback where valid, ordered deletes when needed |
| CI creates a container per class | JUnit `@Container` lifecycle, differing context keys | Spring-managed container and shared context config when safe |
| Cached context points to a stopped container | JUnit extension stopped container before context closed | Align container lifecycle with context |
| H2 DB is “dirty” from another class | Same DB name, missing cleanup, parallel execution | Unique DB per context and fixture isolation |
| `@Transactional` test “proves commit” | Uncommitted test-managed transaction | Separate commit tests without `@Transactional` |
| `AFTER_COMMIT` test never fires | Test transaction rolls back or service lacks txn | Test proper transaction boundaries with dedicated listeners |
| Hibernate recreates tables despite Flyway | `ddl-auto=create-drop` alongside migrations | Use `validate` in migration integration tests |
| `ALL_DEPENDENCIES` loads many external repositories | Overly wide bootstrap | `STANDALONE` + mock external module APIs if goal allows |
| Increasing cache size triggers CI OOM | Too many contexts/pools/containers retained in RAM | Measure heap and eviction before raising limits |

### Pre-Merge Pull Request Checklist

- [ ] Can you pinpoint **which part is slow**: container, pool, migration, JPA, or fixtures/cleanup?
- [ ] Does `@ApplicationModuleTest` use the right `BootstrapMode`, without pulling in unneeded external modules?
- [ ] Are repositories and transactions in the module under test **real beans**, not mocked for green builds?
- [ ] Are schema migrations verified in an appropriate test group rather than silently disabled?
- [ ] Are H2-only tests kept from being treated as proof of PostgreSQL-specific SQL or dialects?
- [ ] Do commit, rollback, and event tests choose cleanup and `@Transactional` according to **their true semantics**?
- [ ] Are there no unnecessary `@DirtiesContext` annotations or per-method container restarts?
- [ ] Do tests sharing a context/database perform deterministic cleanup and **avoid deleting each other's data during parallel runs**?
- [ ] Is container lifecycle compatible with context caching?
- [ ] Do you have cold/warm measurements **before and after** configuration changes in the same environment?
- [ ] Are the `ApplicationModules.verify()` architecture gate and database compatibility gate still active in CI?

## 10. Hands-On Exercise and CI Quality Gates

### Hands-On Exercise: Reduce Setup While Preserving Real Evidence

**Context:** A CI pipeline runs many `@ApplicationModuleTest` suites for the `orders` module. The team suspects database preparation is too slow, while some tests only check service logic and others need real transactions and PostgreSQL.

1. Create `orders` from section 2, the Flyway schema `V1__create_purchase_orders.sql`, and the H2 `module-db` profile.
2. Run `OrdersDatabaseTests`: confirm the row from a successful call is committed and the row from `ROLLBACK-DEMO` does not exist even though `saveAndFlush()` executed.
3. Run `OrdersRollbackOnlyTests` with `@Transactional` on the test; explain why the test sees the row yet **does not prove the service committed**.
4. Capture cache and Flyway logs; run both classes in the same worker to observe context reuse and migration frequency. Do not assume `hitCount` equals class count.
5. Try adding `@DirtiesContext` to one class on an **experimental branch**; measure whether extra cold loads/migrations occur. Remove the annotation afterward.
6. Replace `@Sql` cleanup with a minimal `@BeforeEach`/rollback fixture where semantically equivalent; compare **per-test setup cost** while preserving data isolation.
7. Create `PostgresTestConfig` and `OrdersPostgresCompatibilityTests`; run real migrations on PostgreSQL and confirm the `DataSource`/container stays alive throughout the test.
8. Experiment with a per-class `@Container` while reusing a cached context in another class; document the risk of connections pointing at a stopped container. Never keep this broken setup on the main branch.
9. Keep only tests that truly require PostgreSQL in that integration group. Tests verifying pure business logic that needs no DB can run as no-DB unit/module tests by appropriate design.
10. Run `ApplicationModules.of(ShopApplication.class).verify()` alongside required DB/migration/event suites in CI. Report **both timings and proper evidence**, not merely “the suite got faster.”

### Architecture Gate in JUnit

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Run required tests via Gradle:

```bash
./gradlew test
```

If the project separates PostgreSQL/Testcontainers, database migrations, or event-driven integration tests into separate tasks, run **all required tasks** in CI; running only the fast H2 suite is insufficient to protect production database compatibility.

### Acceptance Criteria

| Axis | Required evidence |
| --- | --- |
| Functionality | Real `orders` service and real JPA repository work correctly |
| Transactions | Commit/rollback tests inspect DB after the service proxy completes |
| Database schema | Flyway migrations apply cleanly and Hibernate validation passes |
| Isolation | Test data cleanup/rollback fits semantics, with no cross-test leaks |
| Performance | Cold/warm startup and migration/setup times measured on identical configuration |
| Production compatibility | PostgreSQL tests cover logic/dialects needing the real engine |
| Architecture | `ApplicationModules.verify()` reports zero violations |

### Self-Check Questions

1. Which stages make up database preparation time, and which repeat per context versus per method?
2. Why doesn't `@ApplicationModuleTest(STANDALONE)` automatically make Flyway skip other modules' migrations?
3. How does `ddl-auto=validate` differ in purpose from `create-drop` when verifying migrations?
4. Why isn't `saveAndFlush()` enough to prove a row committed?
5. In an `@Transactional` test, does `JdbcTemplate` seeing an uncommitted row contradict rollback at the end of the method?
6. Why does `@Sql(transactionMode=ISOLATED)` keep post-test cleanup independent of the test-managed transaction?
7. When should you pick H2, and when do you need PostgreSQL Testcontainers?
8. Why can JUnit's `@Container` lifecycle mismatch a cached Spring context's lifecycle?
9. Does a context cache hit guarantee data isolation between tests?
10. How can eliminating an unrelated container/database test make more sense than shrinking connection pool sizes?
11. If setup becomes faster because migration and transaction tests were dropped from CI, can that still be called a test quality optimization?

## Summary

**Reducing database preparation time** in Spring Modulith does not mean stripping JPA, Flyway, or Testcontainers from every test. **Measure exactly where time is spent**, run `@ApplicationModuleTest(STANDALONE)` with real repositories and services when verifying persistence, **leverage cached contexts** to avoid rebuilding datasources, migrations, and JPA unnecessarily, and keep fixtures **small with explicit cleanup**. Use test-transaction rollback for checks inside a transaction; use tests **without `@Transactional`** when proving service commits, rollbacks, and `AFTER_COMMIT` behavior. H2 fits fast test feedback, whereas PostgreSQL Testcontainers are essential for migrations, SQL, and engine-specific behavior—with container lifecycles aligned to context caching. Finally, keep the `ApplicationModules.verify()` architecture gate and necessary database/event integration tests in CI so speed gains **never come at the expense of system reliability**.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — `@ApplicationModuleTest` API](https://docs.spring.io/spring-modulith/docs/1.4.0/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework 6.2 — Executing SQL Scripts in Tests](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/executing-sql.html)
- [Spring Framework 6.2 — Transaction Management in Tests](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html)
- [Spring Framework 6.2 — Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Boot 3.5 — Database Initialization](https://docs.spring.io/spring-boot/3.5/how-to/data-initialization.html)
- [Spring Boot 3.5 — Testcontainers / `@ServiceConnection` / Container Lifecycle](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [Testcontainers Java — Container Lifecycle](https://java.testcontainers.org/test_framework_integration/junit_5/)
