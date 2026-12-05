# Reusing Containers Safely

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reusing a container across test methods**, **across test classes in one JVM**, and **across build runs** — three policies with distinct lifecycles and risks.
2. Explain why `@Testcontainers` + `@Container` on a static field can fail when Spring **reuses a cached `ApplicationContext`** in a subsequent test class.
3. Create a **Spring-managed PostgreSQL Testcontainer** using `@TestConfiguration`, `@Bean`, and `@ServiceConnection` and use it inside `@ApplicationModuleTest(STANDALONE)`.
4. Write two Java/JUnit classes testing **the same real service and JPA repository**, sharing the same context configuration, verifying the container stays running and data is stored/read properly.
5. Isolate data across tests sharing PostgreSQL via **unique business keys**, scoped cleanup, and appropriate transactions; avoid schema-wide `TRUNCATE` when tests run in parallel.
6. Understand when a **manually started singleton container** + `@DynamicPropertySource` is a valid option, and why you must not mix that singleton pattern with an extension that automatically stops the container.
7. Evaluate Testcontainers' `withReuse(true)`: an **experimental feature** suitable for some local environments, not a default CI strategy.
8. Identify context cache fragmentation, JVM forks, container restarts, stale JDBC URLs, migration/schema state, lost isolation, and credential leaks.
9. Build checklists/quality gates measuring cold/warm startup, actual containers created, and cache hits/misses, while preserving `ApplicationModules.verify()` and required integration tests.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: practicing Spring Modulith boundary verification via `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, events, databases, and integrations, combined with CI quality gates to prevent architectural violations and regressions. The central question of this lesson is: **how do you reuse containers to reduce startup time without leaving datasources pointing at dead containers or leaking test data?**

> **Version scope:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, JUnit Jupiter, Spring Data JPA, Flyway, and Testcontainers Java. The `@ServiceConnection` code illustrates Spring Boot 3.x; with Boot 4/Modulith 2.x, check your BOM and package imports accordingly. Performance timings in this lesson describe **how to measure**, not fixed millisecond thresholds.

## 1. Three Kinds of “Reuse” with Distinct Meanings

Saying “reuse the PostgreSQL container” without specifying **lifecycle** easily leads to tests that only pass when run alone.

| Reuse scope | Who typically owns the lifecycle? | Benefit | Safety conditions |
| --- | --- | --- | --- |
| Multiple **test methods** in one class | JUnit `@Container static` **or** Spring container bean | No restart before every method | Fixture/transaction cleanup between methods |
| Multiple **test classes** sharing a cached context | **Spring-managed `@Bean`** or manually managed singleton | One container can serve many classes | Container must live **at least as long as** the context, with matching connection config |
| Multiple **distinct contexts** in the same JVM | Dedicated singleton container managed outside contexts | Cuts container startups if distinct contexts genuinely share a DB | Careful schema/data isolation, shutdown, and concurrency management |
| Multiple **Gradle/Maven/IDE runs** | Testcontainers **reusable containers** (experimental) | Avoids recreating containers between runs | Local opt-in, state reset; **not a CI default** |

Two invariant rules:

1. **Resource lifetime ≥ consumer lifetime.** If a `DataSource`, `EntityManagerFactory`, or broker client remains alive inside a cached `ApplicationContext`, the container it talks to **must not be stopped before the context closes**.
2. **Infrastructure reuse ≠ business data reuse.** You can keep the same PostgreSQL process running, yet every test must still start with a deterministic data baseline and never depend on an earlier test's output.

```mermaid
flowchart TB
    A["JUnit class A"] --> K["Spring TestContext cache"]
    B["JUnit class B"] --> K
    K -->|"same key; cache HIT"| C["ApplicationContext #1"]
    C --> D["DataSource / Hibernate / Flyway"]
    D --> P["PostgreSQL Testcontainer #1"]
    N["Each test"] --> I["Dedicated fixture + cleanup/rollback"]
    I --> P
```

**Do not infer container count from test class count.** If every class has a different context or `@DirtiesContext` evicts the context, a Spring-managed container may be recreated; if you use a manual singleton, the container may stay alive even as multiple contexts are created. You must know precisely which kind of reuse you are measuring.

## 2. Anti-Pattern: JUnit Stops the Container Before the Cached Context Ends

A classic mistake that looks fine when running a single class:

```java
// ILLUSTRATES A DANGEROUS CONFIGURATION WHEN SHARING A SPRING CONTEXT.
// Do not use verbatim as a shared configuration across classes.
@Testcontainers
@ApplicationModuleTest
abstract class IncorrectSharedPostgresTests {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
    }
}
```

Within a single test class, `@Container static` is started by the Testcontainers JUnit Jupiter extension **before the test methods** and stopped **after the class finishes**. However, the Spring TestContext cache lives **longer than one class** if a later class shares the same context key.

```mermaid
sequenceDiagram
    participant A as Test class A
    participant E as Testcontainers JUnit extension
    participant C as Spring context cache
    participant DB as PostgreSQL
    participant B as Test class B
    E->>DB: start()
    A->>C: Load context, bind JDBC URL
    C->>DB: JDBC queries OK
    A-->>E: Class A finished
    E->>DB: stop()
    B->>C: Reuse cached ApplicationContext
    C-->>B: Same DataSource / old JDBC URL
    B->>DB: JDBC query
    DB-->>B: Connection refused / no container
```

**Consequence:** class A passes, class B fails; running B by itself passes again. Logs may report only `Connection refused`, `PSQLException`, `HikariPool` timeout, or errors while Spring closes `EntityManagerFactory`, misleading readers into thinking it is an SQL or transaction bug.

Related cases:

- `@Container` on an **instance field** is managed by the JUnit extension **per test method** — even less compatible with a cached datasource reused across methods.
- Putting `@Container static` on a **base class** and `@Testcontainers` on subclasses **does not** turn it into a suite-wide singleton.
- The same happens with Kafka, RabbitMQ, or Redis when a Spring client bean retains the bootstrap URL/credentials of a stopped container.

**Preferred fix for Spring Boot 3.4–3.5:** register the container as a **Spring bean** or import a Spring Boot container declaration so Spring manages startup/shutdown order and ties container lifetime to the cached context.

## 3. Safe Default Design: Container as a Spring-Managed Bean

Spring Boot supports `@ServiceConnection` to generate `JdbcConnectionDetails` from a typed `PostgreSQLContainer`. **There is no need to wire URL/username/password manually** into properties or call `container.start()` inside test methods.

### 3.1. Properly Scoped Dependencies

Gradle Groovy DSL, assuming compatible Spring Boot/Modulith BOMs are configured:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'
    implementation 'org.flywaydb:flyway-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'

    testRuntimeOnly 'org.postgresql:postgresql'
    testRuntimeOnly 'org.flywaydb:flyway-database-postgresql'
}
```

Notice **`org.testcontainers:junit-jupiter` is not declared** here because the primary approach uses a Spring-managed bean rather than the `@Testcontainers`/`@Container` extension. If the project has separate tests using JUnit-managed container lifecycles, declare the extension dependency for **those tests**, not to support `@ServiceConnection` on beans.

`flyway-database-postgresql` is required by many modern Flyway versions where PostgreSQL support lives in a separate module. If your project uses another migration tool, match your actual schema/migration policy.

### 3.2. Shared Test Configuration

```java
// src/test/java/com/acme/shop/orders/PostgresModuleTestConfig.java
package com.acme.shop.orders;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection
        .ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresModuleTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> ordersPostgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName("orders_it")
                .withUsername("it_user")
                .withPassword("it_password");
    }
}
```

**How it works:**

1. Spring Boot recognizes `PostgreSQLContainer<?>` from the `@Bean` method's return type.
2. `@ServiceConnection` creates connection details for the datasource and supported integrations instead of hardcoding `localhost:5432`.
3. Spring **starts the container bean before** beans that depend on the connection.
4. The container stops **after dependent beans are destroyed** when the `ApplicationContext` actually closes.
5. When the Spring TestContext cache **reuses the same context**, both the container bean and datasource remain usable.

**Do not call** `ordersPostgres().start()` in test code. Also never annotate the same container as both `@Bean` and `@Container`; that creates **two competing lifecycle managers**.

In this test example, the username and password are **test-only credentials** inside an isolated container environment; never reuse production credentials or log real connection secrets.

### 3.3. Why Prefer a Typed Container?

With an `@Bean` returning `PostgreSQLContainer<?>`, Spring Boot has enough type information to identify the service connection. With a `GenericContainer<?>` for technologies like Redis, the `@Bean` method may require:

```java
// ILLUSTRATION WHEN USING GenericContainer:
@ServiceConnection(name = "redis")
```

to identify which technology is being connected; Spring Boot cannot always infer the target service from an untyped `GenericContainer` at bean-registration time.

**Prefer typed container beans** and never assume every container auto-detects connection details the same way.

## 4. Minimal Business Code Proving Real PostgreSQL and Transactions

There is no need to redesign the whole system. We use an `orders` module with real JPA; Spring Modulith selects `com.acme.shop.orders` as the target module. `catalog` and `notifications` do not need to bootstrap in this container-reuse example.

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
└── orders/
    ├── OrderApplication.java
    └── internal/
        ├── PurchaseOrder.java
        ├── PurchaseOrderRepository.java
        └── DefaultOrderApplication.java

src/main/resources/db/migration/
└── V1__create_purchase_orders.sql

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    ├── PostgresModuleTestConfig.java
    ├── OrdersPostgresTestBase.java
    ├── OrdersPostgresWriteTests.java
    └── OrdersPostgresIsolationTests.java
```

### 4.1. Spring Boot App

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

### 4.2. Migration Applied to the PostgreSQL Container

```sql
-- src/main/resources/db/migration/V1__create_purchase_orders.sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    business_key VARCHAR(100) NOT NULL UNIQUE,
    state VARCHAR(24) NOT NULL
);
```

Migrations are **the source of truth for the schema**. Using `spring.jpa.hibernate.ddl-auto=validate` in tests lets Hibernate verify mappings against the Flyway-migrated schema rather than running `create-drop` before every test class.

### 4.3. In-Module Entity and Repository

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

    @Column(name = "business_key",
            nullable = false, length = 100, unique = true)
    private String businessKey;

    @Column(nullable = false, length = 24)
    private String state;

    protected PurchaseOrder() {
    }

    PurchaseOrder(String businessKey) {
        this.businessKey = businessKey;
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

### 4.4. Real Application Service

```java
// src/main/java/com/acme/shop/orders/OrderApplication.java
package com.acme.shop.orders;

public interface OrderApplication {
    Long place(String businessKey);
}
```

```java
// src/main/java/com/acme/shop/orders/internal/
// DefaultOrderApplication.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderApplication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final PurchaseOrderRepository repository;

    DefaultOrderApplication(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional
    public Long place(String businessKey) {
        PurchaseOrder saved =
                repository.saveAndFlush(new PurchaseOrder(businessKey));
        return saved.getId();
    }
}
```

`OrderApplication` sits in **`orders`'s public API**; the repository and entity remain inside `orders.internal`. In the tests below, the service, repository, Flyway, and PostgreSQL are all **real**, with no Mockito replacements. Because no test-managed transaction wraps the test method, a normal return from `place(...)` **commits the service transaction** before the test reads the row via JDBC.

**Note:** `saveAndFlush()` executes SQL inside the transaction, but flushing alone **does not prove a commit**; here, proof of commit comes from the completed transaction proxy followed by an independent JDBC query, not from the method name.

## 5. Two JUnit Classes Sharing a Container Without Execution-Order Coupling

Choose a **test base class** to keep `@ApplicationModuleTest`, `@Import`, profiles, and properties **identical**. This is configuration inheritance for tests, not a superclass managing a container via JUnit `@Container`.

### 5.1. Shared Configuration and Per-Test Fixture

```java
// src/test/java/com/acme/shop/orders/OrdersPostgresTestBase.java
package com.acme.shop.orders;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(PostgresModuleTestConfig.class)
@TestPropertySource(properties = {
        "spring.flyway.enabled=true",
        "spring.jpa.hibernate.ddl-auto=validate",
        "spring.sql.init.mode=never"
})
abstract class OrdersPostgresTestBase {

    @Autowired
    protected OrderApplication orders;

    @Autowired
    protected JdbcTemplate jdbc;

    @Autowired
    protected PostgreSQLContainer<?> postgres;

    @Autowired
    protected ApplicationContext context;

    protected String businessKey;

    @BeforeEach
    void uniqueFixtureKey() {
        businessKey = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanupOnlyThisTestRow() {
        jdbc.update(
                "DELETE FROM purchase_orders WHERE business_key = ?",
                businessKey);
    }
}
```

**Why clean up by key?**

- Every test receives a distinct `businessKey`, avoiding full-schema cleanup.
- It does not depend on ID sequences (PostgreSQL identity sequences do not automatically rewind on rollback or delete).
- If two tests sharing the database run concurrently, they will not `DELETE` **each other's rows** when keys are generated independently.
- `@AfterEach` runs even after failed assertions under JUnit's normal lifecycle, reducing fixture leaks.

In this minimal example, `businessKey` writes a single row; if a real use case publishes events, outbox records, notifications, or multi-table rows, cleanup must cover **all side effects** or use appropriate transaction/schema isolation. Never treat a single `DELETE` statement as a universal strategy for production-like integration tests.

If a test intentionally breaks connections or the container, JDBC cleanup can fail; that is a **signal that the resource is no longer available** and should be investigated rather than silently swallowed.

### 5.2. Class A: Writing and Reading a Committed Row

```java
// src/test/java/com/acme/shop/orders/OrdersPostgresWriteTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class OrdersPostgresWriteTests extends OrdersPostgresTestBase {

    @Autowired
    DataSource dataSource;

    @Test
    void commitsUsingPostgresNotEmbeddedH2() throws Exception {
        assertThat(postgres.isRunning()).isTrue();

        try (Connection connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData()
                    .getDatabaseProductName())
                    .isEqualTo("PostgreSQL");
        }

        Long id = orders.place(businessKey);

        assertThat(jdbc.queryForObject(
                "SELECT business_key FROM purchase_orders WHERE id = ?",
                String.class, id))
                .isEqualTo(businessKey);
    }
}
```

This test confirms **the container is alive, the datasource talks to real PostgreSQL**, and the `orders` service persisted data. Unlike a test with a `@MockBean` repository, the `JdbcTemplate` query reads data committed inside the real container.

### 5.3. Class B: Independent of Class A's State

```java
// src/test/java/com/acme/shop/orders/
// OrdersPostgresIsolationTests.java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrdersPostgresIsolationTests extends OrdersPostgresTestBase {

    @Test
    void startsWithNoRowForItsOwnBusinessKey() {
        assertThat(postgres.isRunning()).isTrue();

        Integer before = jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE business_key = ?",
                Integer.class, businessKey);

        assertThat(before).isZero();

        Long id = orders.place(businessKey);

        assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM purchase_orders WHERE id = ?",
                Integer.class, id))
                .isEqualTo(1);
    }
}
```

**Both classes are structured to:**

1. Target the same `orders` module with the same `@ApplicationModuleTest`, `@Import`, and properties.
2. Avoid `@DirtiesContext` or divergent mock overrides.
3. Reuse **one `ApplicationContext` and Spring-managed PostgreSQL bean** when executed in the same test JVM without eviction or invalidation.
4. Never depend on **class A/B execution order** or rows inserted by another class.

Do not turn cache reuse into an assertion like “test A must run before test B.” **Context caching is an infrastructure optimization**, not a business precondition of a test. Measure cache hits and misses via logs as shown in section 9.

### 5.4. What Is Spring Modulith Checking?

`@ApplicationModuleTest(STANDALONE)` bootstraps only **the `orders` module** and its required infrastructure, keeping components from `catalog` and `notifications` out of the context. The Spring-managed PostgreSQL container is an **intentionally imported test infrastructure bean**; it is not an application module that Modulith needs to model.

`verifyAutomatically = true` (default in Spring Modulith 1.4) still verifies module boundaries and dependencies when the module test boots. Container reuse is **no excuse** to turn this check off.

## 6. Safe Container Reuse Requires Proper Data and Transaction Isolation

A container can remain alive across an entire test suite while data must be cleaned up **after each test**. When reusing one database, pick the isolation strategy based on **what the test must prove**:

| Goal | Isolation strategy | Risk |
| --- | --- | --- |
| Test repository/service inside a test-managed transaction | `@Transactional` on test + rollback | Does not prove **real service commits** or `AFTER_COMMIT` listeners |
| Test real service commits/rollbacks | No `@Transactional` on test; scoped cleanup after method | Must handle multi-table writes and side effects |
| Test HTTP via `RANDOM_PORT` | Dedicated fixtures + scoped cleanup/schemas | Test-thread transactions do not roll back server-thread transactions |
| Parallel classes/tests | Distinct keys/schemas/tenants; suitable transaction isolation | Shared `DELETE FROM table` or `TRUNCATE` causes race conditions |
| Events/outbox/async listeners | Correlation ID + wait for outcome, clean publication state | Listeners may still run **after** the test if not awaited |

### 6.1. Do Not Use Full-Table `TRUNCATE` to “Clean Up Quickly” Across Tests

Avoid this in suites with parallel tests:

```sql
-- ANTI-PATTERN when tests share a schema:
TRUNCATE TABLE purchase_orders RESTART IDENTITY CASCADE;
```

`TRUNCATE` can wipe other tests' rows, cascade across foreign keys, and reset sequences. On PostgreSQL, the statement also acquires aggressive locks; do not treat it as a safe equivalent to `DELETE WHERE business_key = ?`.

In section 5's example, cleanup deletes only the test's own `businessKey`; that is a sensible trade-off for small tests. With complex data, **per-test-class schemas**, disposable databases, or cleanup by aggregate ID/correlation ID may fit better.

### 6.2. `@Transactional` in JUnit Is Not Always Appropriate

```java
// Illustrates semantics only; not attached to the two classes in section 5.
@Transactional
@Test
void testInsideRollbackOnlyTransaction() {
    // A service with propagation REQUIRED may join the test's transaction.
    // TestContext normally rolls back when the method finishes.
}
```

When a service joins a test-managed transaction, the test can read flushed rows that were **never committed**. If the application publishes `OrderPlaced` and a subscriber uses `@TransactionalEventListener(AFTER_COMMIT)`, the callback may never run because the test transaction rolls back. Therefore:

- Use `@Transactional` on tests **when intentionally verifying intra-transaction logic with post-test rollback**.
- Use independent transactions and explicit cleanup when verifying **commits, `AFTER_COMMIT`, or the event publication registry**.
- For asynchronous side effects, await outcomes with a timeout and correlation key before running cleanup to prevent races.

### 6.3. Keep Schemas and Migrations Meaningful

`flyway-core` and `ddl-auto=validate` in the demo make tests run against **real migrations**, while caching the context avoids repeating schema startup when configurations match. Reusing a container **does not automatically** guarantee the right database schema: if a container already holds migration versions from another run, inspect Flyway's schema history state.

**Do not strip migrations from all tests just to keep containers warm.** You can move DB-free tests into no-DB unit/module tests, but keep at least an integration test suite running real migrations on a production-compatible engine in CI.

## 7. Second Option: Manually Started Singleton Container

Sometimes multiple **distinct `ApplicationContext`s** (for instance, differing profiles or mock setups) must share **one PostgreSQL process** inside the same test JVM. A Spring-managed container defaults to **one bean per context**, so each distinct context would spawn another container. Once measurements show that to be a bottleneck and you have strong isolation in place, you can use a **test-suite-managed singleton container**.

```java
// src/test/java/com/acme/shop/orders/
// SharedPostgresSingletonBase.java
package com.acme.shop.orders;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

abstract class SharedPostgresSingletonBase {

    private static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_shared_it");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void postgresProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add(
                "spring.datasource.username", POSTGRES::getUsername);
        registry.add(
                "spring.datasource.password", POSTGRES::getPassword);
    }
}
```

To use this pattern, test classes must extend **the same base class** declaring `@DynamicPropertySource`, align their context configuration, and **remove** `@Import(PostgresModuleTestConfig.class)` so no second container is created. With Flyway, tests still require their own `ddl-auto=validate` and migration properties.

**Strict rules for the manual singleton pattern:**

- **Never annotate** that singleton with `@Testcontainers` or `@Container`, as the JUnit extension may stop it when a single test class ends.
- Never call `POSTGRES.stop()` in a class's `@AfterAll` while other classes may still use cached Spring contexts.
- Ensure proper shutdown/cleanup when the entire test JVM exits; with Testcontainers' default setup, the resource reaper cleans up containers when the process terminates. Never treat it as a persistent database.
- If tests run across **multiple JVM forks**, each JVM gets its own static singleton. Do not claim “one container for the whole CI build” when multiple worker processes exist.
- Because one PostgreSQL process may serve **multiple contexts**, track whether all contexts share the same schema, migrations, and fixtures; no context can assume it owns the entire database alone.

### When to Choose Which Option?

| Strategy | Use when | Trade-offs |
| --- | --- | --- |
| **Spring-managed `@Bean` + `@ServiceConnection`** | Multiple classes share **the same cached context** | Automatic lifecycle management; preferred default |
| **Manual static singleton + `@DynamicPropertySource`** | Multiple distinct contexts must share one container **in one JVM** | You own lifecycle, shared state, cache keys, and shutdown |
| **JUnit `@Container static`** | Pure JUnit tests or a standalone class needing no cross-class Spring cache | Extension stops container at end of class |
| **Reusable containers across builds** | Local experimentation under developer control | State persists across runs; unsuitable as CI default |

### The “Stale Endpoint” Hazard with `@DynamicPropertySource`

Spring TestContext includes the **`@DynamicPropertySource` method** in the context cache key. If two classes inherit the same method while code mutates the underlying container, port, or URL behind it, an older context may be reused while its `DataSource` remains bound to **the previous JDBC URL**.

Never swap a static container after context creation expecting Spring to rebind beans automatically. If endpoints or lifecycles genuinely differ by subclass, **intentionally separate the contexts**—using `@DirtiesContext` where justified or changing the resource model. A cache hit is **not a goal** if connections point to the wrong resource.

## 8. Reuse Across Runs: `withReuse(true)` Is Local Opt-In Only

Testcontainers includes **Reusable Containers (Experimental)**. It is fundamentally different from the Spring TestContext cache:

- The TestContext cache exists only **inside the test JVM**.
- A reusable container can **keep running after the test JVM exits** and be reattached on the next run if configurations match.
- Container reuse can preserve **database state**, schemas, users, topics, or message backlogs from an earlier run.
- Testcontainers warns that this feature is **unsuitable as a default for CI**.

An example meant **strictly for controlled local environments**:

```properties
# ~/.testcontainers.properties (LOCAL user config, not shared
# project test resources used by CI)
testcontainers.reuse.enable=true
```

```java
// ILLUSTRATES local opt-in ONLY. Do not use @Container / @Testcontainers.
PostgreSQLContainer<?> localPostgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName("orders_local_it")
                .withReuse(true);
localPostgres.start();
```

In some environments you can opt in via `TESTCONTAINERS_REUSE_ENABLE=true`. Never call `stop()` when intending to reuse across runs, and never wrap the container in a `try-with-resources` block that auto-closes it. Do **not** drop those lines into the default `PostgresModuleTestConfig` without redesigning its lifecycle.

**Risks you must address if using local reuse:**

1. **Dirty state:** orders from an earlier session remain; schema/migration history may differ from the current branch.
2. **Data privacy:** never load sensitive personal or production dumps without strict controls; the container outlives a single test run.
3. **Schema drift:** sharing a database name across divergent migration branches A and B causes conflicts, checksum mismatches, or false greens.
4. **Resource cleanup:** the container does not stop when the suite finishes; establish a policy for managing and pruning local containers.
5. **Ports/networking/resources:** never assume mapped ports remain fixed across runs or that all Testcontainers features support experimental reuse.

**Never use `withReuse(true)` as a “fix” for containers stopped prematurely by `@Container`.** Fix **lifecycle ownership** first. In CI, prefer ephemeral containers, deterministic fixtures, and self-cleaning test runs.

## 9. Prove Reuse with Logs and Tests, Not Guesswork

### 9.1. Measure Two Test Classes in the Same Run

Enable logging in test configuration:

```properties
logging.level.org.springframework.test.context.cache=DEBUG
logging.level.org.testcontainers=INFO
logging.level.org.flywaydb=INFO
```

Then run the classes from section 5 in **the same Gradle test task**:

```bash
./gradlew test \
  --tests 'com.acme.shop.orders.OrdersPostgresWriteTests' \
  --tests 'com.acme.shop.orders.OrdersPostgresIsolationTests' \
  --rerun-tasks --no-build-cache
```

Verify four pieces of evidence:

1. Both classes **PASS**, even if execution order is reversed.
2. Within the same test JVM and context key, the cache records **one cold load** followed by context reuse (assuming no eviction or dirtying).
3. Testcontainers logs confirm the PostgreSQL container was **created/started once for that context**.
4. Test data does not cross-contaminate: each test uses its own key, and cleanup leaves other tests' rows untouched.

**Do not rely on** `System.identityHashCode(context)` as sole proof: hash codes are not guaranteed unique and say nothing about container lifecycles. Also never assume “one cache hit = one test class”; Spring can query the cache multiple times within one test class's lifecycle.

### 9.2. Deliberately Demonstrate the Lifecycle Bug and Its Fix

On an experimental branch never pushed to main CI:

1. Create a base class with `@Testcontainers` + `@Container static` + `@DynamicPropertySource` as in section 2, plus two classes sharing config/context.
2. Observe class A passing while class B hits connection errors because JUnit stopped the container; if your runner/framework version does not reuse the key, record the actual reason rather than forcing assumptions.
3. Switch to `@Bean` + `@ServiceConnection` as in section 3 and remove `@Testcontainers`/`@Container`.
4. Re-run both classes in the same worker; inspect cache logs, container startup, and JDBC queries.

This is a **lifecycle experiment**, not a pure performance benchmark. The goal is proving **reuse does not compromise test independence**.

### 9.3. Symptoms That Make Reuse Look Broken

| Symptom | Possible cause | Diagnosis / fix |
| --- | --- | --- |
| PostgreSQL restarts for every class | Distinct context keys, `@DirtiesContext`, JVM forks | Check cache misses/evictions; compare profiles/properties/overrides |
| Same context, yet class B gets `Connection refused` | JUnit extension stopped the container | Use a Spring-managed container or properly scoped manual singleton |
| `@ServiceConnection` fails to wire JDBC | Missing `spring-boot-testcontainers` or untyped `GenericContainer` without name | Use typed `PostgreSQLContainer<?>` and check connection details |
| Flyway runs repeatedly | New context/container or separate database | Standardize contexts when semantics match; do not disable migrations arbitrarily |
| H2 auto-configured instead of PostgreSQL | Broken connection details, driver, or datasource setup | Assert `DatabaseMetaData.getDatabaseProductName()` |
| Another test deletes the row under inspection | `TRUNCATE` or full-table cleanup during parallel runs | Use unique keys/schemas or run sequentially |
| Sequence does not start at 1 | Identity advances across inserts and rollbacks | Never hardcode IDs; read actual generated ID |
| Async event listener hasn't finished | Cleanup runs too early | Await outcome with timeout using correlation ID |
| Two classes have `@MockitoBean` with different qualifiers | Distinct context customizers create another context/container | Standardize mock config when contracts match |
| Container keeps running after local run finishes | Experimental reuse enabled | Clean up manually and inspect user-level opt-in |
| CI slows down when raising `maxParallelForks` | Multiple independent JVMs/containers contend for CPU/RAM | Measure throughput, container count, and memory instead of tuning one metric blindly |

### 9.4. Why Not Write a JUnit Assertion `startupMs < 500`?

Container cold-start duration depends on Docker image cache, CPU/RAM, storage, network, JIT, migration count, and CI runner load. An absolute millisecond threshold causes flaky builds. Instead:

- Use JUnit to **assert functionality, data isolation, and container readiness**.
- Record **context cache misses**, **container startup count**, **cold/warm wall-clock times**, **Flyway migration duration**, and **RAM** in performance reports.
- Compare multiple runs against an established baseline and variance; alert on sustained regressions rather than failing CI on a single noisy spike.

Gradle's `--rerun-tasks` and `--no-build-cache` only prevent reusing build task outputs; they **do not disable Spring's TestContext cache** inside the test JVM.

## 10. Operational Checklist and CI Quality Gates

### Pre-Adoption Reuse Checklist

- [ ] Have you identified whether the container must be shared across **methods, classes, contexts, or runs**?
- [ ] Have you assigned a single lifecycle owner: **Spring bean**, **manual singleton**, or JUnit extension?
- [ ] Does the container always stay alive **at least as long as** the cached `ApplicationContext` and its dependent beans?
- [ ] Are `@Container`/`@Testcontainers` absent from any Spring-managed or manual-singleton container?
- [ ] Do classes intended to reuse a context share **the same module, mode, imports, profiles, test properties, and bean overrides**?
- [ ] Do tests check `DatabaseMetaData` to confirm the datasource uses the **expected engine** instead of silently falling back to H2?
- [ ] Do Flyway migrations run on a compatible test database, with `create-drop` kept off unless explicitly intended?
- [ ] Do fixtures use unique keys/schemas, scoped cleanup, and zero reliance on test-class ordering?
- [ ] Are policies defined for parallel execution, transaction rollbacks, and asynchronous listeners?
- [ ] Is experimental `withReuse(true)` kept out of CI, and is sensitive production data kept out of reusable DBs?
- [ ] Do logs/metrics capture **cache hits/misses, container startups, migrations, wall-clock duration, and memory**?
- [ ] Are the `ApplicationModules.verify()` architecture gate and necessary database/event/integration tests still executed in CI?

### Architecture Quality Gate

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Never treat a test using a real container as proof that **module dependencies are valid**. `ApplicationModules.verify()` addresses **static architecture**, whereas JPA/PostgreSQL integration tests address **wiring, transactions, migrations, and runtime behavior**; the two complement each other.

### Controlled Hands-On Exercise

1. Create `ShopApplication`, the `orders` module, entity/repository/service, and the Flyway migration from section 4.
2. Create `PostgresModuleTestConfig` with `@Bean` + `@ServiceConnection` as in section 3, **without `@Testcontainers`**.
3. Create `OrdersPostgresTestBase` and the two JUnit classes from section 5, running both in the same JVM test worker.
4. Confirm database metadata reports **PostgreSQL**, the real service commits rows, and each test cleans up only its own fixture.
5. Enable Spring cache logging; confirm both classes **can reuse the same context/container** regardless of execution order.
6. Switch one test class to a different profile on an experimental branch: observe whether a cache miss and second Spring-managed container appear. Revert if no configuration difference is needed.
7. Build a variant using `@Container static` + `@DynamicPropertySource`; observe the failure mode when JUnit stops the container while Spring reuses the context. Delete the broken variant once understood.
8. Review the manual singleton option in section 7; adopt it only when distinct contexts genuinely need one shared container and isolation/schema/lifecycle are fully handled.
9. Evaluate `withReuse(true)` for local dev, documenting DB reset strategies and why **it is not enabled by default in CI**.
10. Run `ApplicationModules.verify()` alongside required DB/event integration tests. Report **both reliability and runtime**, not just “reduced startup.”

### Self-Check Questions

1. Does `@Container static` mean the container lives until the test JVM exits? Why or why not?
2. Why can class A pass while class B hits connection errors even when both share the same `@SpringBootTest`/`@ApplicationModuleTest` configuration?
3. What does `@ServiceConnection` do when placed on a `@Bean` method returning `PostgreSQLContainer<?>`?
4. Who stops the container bean when the Spring TestContext cache closes an `ApplicationContext`?
5. Can two test classes sharing a DB stay independent, and how must their data be managed?
6. Why shouldn't you run `TRUNCATE TABLE` on a shared schema when tests execute in parallel?
7. How can `@Transactional` on a test mislead conclusions about service commits or `AFTER_COMMIT` events?
8. When is a manual static singleton + `@DynamicPropertySource` needed instead of a Spring-managed `@Bean`?
9. Why must you never combine a singleton container with `@Testcontainers`/`@Container`?
10. How does `withReuse(true)` differ from the Spring TestContext cache, and why isn't it a CI default?
11. If Gradle uses two test JVMs, do two classes share the same static container?
12. What evidence is required to claim safe reuse **without losing module verification**?

## Summary

**Safe container reuse** means aligning **the lifecycle of PostgreSQL/Kafka/Redis containers with the Spring beans that consume them**, while maintaining **test data isolation**. In Spring Boot 3.4–3.5, the preferred default is **`@TestConfiguration` + Spring-managed `@Bean` + `@ServiceConnection`**: the container starts before dependent beans and stops after the cached `ApplicationContext` closes. Avoid using `@Testcontainers` + static `@Container` as a singleton shared across classes using Spring's context cache, because JUnit can stop the resource after a class finishes while the context stays alive. When distinct contexts genuinely require a single container, a manually started singleton with `@DynamicPropertySource` can work, provided state, lifecycle, and cleanup are explicitly managed. `withReuse(true)` is an **experimental local opt-in**, not a default CI optimization. Finally, verify **real PostgreSQL metadata, independent fixtures, cache/container logs, and migrations**, and keep `ApplicationModules.verify()` alongside required transaction/event tests so faster startup never compromises Spring Modulith reliability.

### References

- [Spring Boot 3.5 — Testcontainers, service connections, and managed container lifecycle](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html)
- [Spring Framework 6.2 — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework 6.2 — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Testcontainers Java — JUnit 5 Container Lifecycle](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers — Singleton Containers](https://java.testcontainers.org/test_framework_integration/manual_lifecycle_control/#singleton-containers)
- [Testcontainers Java — Reusable Containers (Experimental)](https://java.testcontainers.org/features/reuse/)
