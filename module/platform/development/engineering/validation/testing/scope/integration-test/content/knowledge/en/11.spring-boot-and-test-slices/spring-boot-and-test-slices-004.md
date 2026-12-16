# `@DataJpaTest`, `@JdbcTest`, and the Limits of Data Slices

## 1. Problem statement: testing the right data layer without starting the whole system

A Spring Boot application handling an order operation may go through a controller, validation, application service, transaction manager, JPA repository, PostgreSQL, an outbox publisher, and Kafka. If a test only needs to verify a repository query or a JDBC record mapping, starting the **entire** application can waste time and pull in unrelated dependencies.

Spring Boot provides **test slices** to create a narrowed `ApplicationContext` for a specific target. Among persistence-related slices, two commonly encountered annotations are:

- **`@DataJpaTest`:** focuses on testing Spring Data JPA, entity mapping, JPA repositories, and database interactions.
- **`@JdbcTest`:** focuses on testing JDBC infrastructure such as `DataSource`, `JdbcTemplate`, named-parameter templates, and SQL/JDBC code brought into the slice.

Both annotations are useful, yet you should not infer that a “green test” means **API → service → transaction → database → messaging** works properly. A slice only protects the boundaries actually present in the context and exercised by the scenario.

This lesson belongs to the **Spring Boot and Test Slices** chapter in module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The broader module goal is designing integration tests with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and isolated data to verify real interactions among APIs, services, databases, messaging, and external dependencies reliably in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the scopes of `@DataJpaTest`, `@JdbcTest`, `@DataJdbcTest`, and `@SpringBootTest`.
2. Explain which beans are typically loaded, which are excluded from the slice, and why.
3. Write JPA repository tests against real PostgreSQL, verifying flush, constraints, and queries.
4. Write JDBC tests with `JdbcTemplate` or intentionally imported JDBC repositories.
5. Detect discrepancies when testing against an embedded database instead of production PostgreSQL.
6. Understand the effect of transaction rollback in slices and what rollback **does not prove**.
7. Decide when to expand to a full application integration test.
8. Manage Testcontainers, fixtures, Spring context caching, and CI without turning a slice into a disguised full context.

## 2. What is a test slice?

A **test slice** is a test configuration that activates only the auto-configurations, components, and infrastructure appropriate for one group of responsibilities. The goal is not merely to “mock everything,” but to **keep real components at the exact boundary under test** while omitting unrelated parts.

~~~mermaid
flowchart LR
    API[HTTP Controller] --> S[Application Service]
    S --> R[JPA / JDBC Repository]
    R --> TX[Transaction + DataSource]
    TX --> DB[(PostgreSQL)]
    S --> EV[Outbox / Kafka]
    subgraph SliceData[Data test slice]
        R
        TX
    end
    subgraph Outside[Typically outside the slice]
        API
        S
        EV
    end
~~~

The diagram illustrates a typical boundary: the data slice focuses on repositories and database infrastructure. It makes no commitment to load controllers, application services, producers, or consumers from the rest of the application.

### 2.1. Three test levels often conflated

| Test type | Starting point | Real components | What it protects |
| --- | --- | --- | --- |
| Repository helper unit test | Direct plain-Java logic call | Java methods, mocks if needed | Small mapping/logic, not real SQL |
| Data slice test | Calls JPA repository / JdbcTemplate | Persistence infrastructure + selected database | Mapping, queries, constraints, SQL, some transaction behavior |
| Full integration test | Calls API/service/listener | Multiple Spring layers and needed real dependencies | End-to-end behavior **within the activated system scope** |

A data slice connected to PostgreSQL via Testcontainers **is still an integration test at the persistence boundary**. “Slice” describes context scope, not “mock test” or “no infrastructure needed.”

### 2.2. A method for choosing scope

State your objective in the form:

> I need to prove that **[behavior]** traverses **[real boundary]** and produces **[observable result]**.

Examples:

- “The repository looks up an order by `clientOrderId` and returns only non-cancelled orders” → `@DataJpaTest` + database.
- “The JDBC SQL query paginates properly with a composite key” → `@JdbcTest` + database.
- “The order and outbox event commit in a single service-managed transaction” → typically requires testing the **real application service + transaction boundary**, not just a repository slice.
- “`POST /api/orders` rejects invalid JSON with HTTP 400” → `@WebMvcTest` or an API integration test, not `@DataJpaTest`.
- “The Kafka listener receives an event and updates order status” → context with real listener/broker/DB, not plain `@JdbcTest`.

## 3. `@DataJpaTest`: scope and capabilities

`@DataJpaTest` is Spring Boot's annotation for JPA-oriented tests. In a typical setup, it:

- Discovers and configures the application's relevant JPA entities/repositories.
- Provides JPA infrastructure, Hibernate/JPA `EntityManager`, transaction infrastructure, and required beans.
- Can auto-configure `TestEntityManager` from `spring-boot-test-autoconfigure` when supporting conditions hold.
- By default marks test transactions so each test method **rolls back** on completion (unless transaction configuration is changed).
- Often prefers/replaces the application database with an embedded database if a matching embedded driver is available, according to `@AutoConfigureTestDatabase` policy.
- Does not initialize all controllers/services/HTTP clients/Kafka listeners by default like a full `@SpringBootTest`.

Exact auto-configuration details can depend on Spring Boot version and classpath dependencies. Verify the real environment rather than inferring everything from the annotation name.

### 3.1. Minimal structure

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    @Test
    void findsOrderByClientOrderId() {
        // Given: persist fixture.
        // When: repository query.
        // Then: assert result.
    }
}
~~~

In the example, `OrderRepository` is the project's Spring Data JPA repository; the annotation does not create this interface if the application has not declared it.

### 3.2. Differences among `save`, `flush`, and `clear`

JPA uses a *persistence context* and *write-behind* semantics. Calling `repository.save(entity)` **does not always mean** a SQL `INSERT` or `UPDATE` has been sent to the database on that exact line.

Common test operations:

- `save`: puts the entity into managed state or merges per repository semantics.
- `flush`: synchronizes pending changes in the persistence context to the database transaction.
- `clear`: detaches managed entities; subsequent reads cannot simply return an object already sitting in the persistence context.
- `saveAndFlush`: sends changes to the DB sooner, yet **does not commit the transaction**.

If you test a unique constraint without flushing, a test might accidentally pass even though a failing statement has not yet executed at the assertion point.

### 3.3. Hypothetical entity and repository example

Suppose the application has an `orders` table with a unique constraint on `client_order_id`. Below is a condensed class outline to explain tests; each class belongs in its proper file/package.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "client_order_id", nullable = false, unique = true)
    private String clientOrderId;

    @Column(name = "status", nullable = false)
    private String status;

    protected OrderEntity() { }

    public OrderEntity(String clientOrderId, String status) {
        this.clientOrderId = clientOrderId;
        this.status = status;
    }

    public Long getId() { return id; }
    public String getClientOrderId() { return clientOrderId; }
    public String getStatus() { return status; }
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Optional<OrderEntity> findByClientOrderId(String clientOrderId);
}
~~~

The database schema/migrations must match the entity. For a real project, do not rely solely on Hibernate `ddl-auto=create` in tests and conclude production migrations are valid; Flyway/Liquibase may need to run against real PostgreSQL.

## 4. Using real PostgreSQL with `@DataJpaTest`

### 4.1. Why can embedded databases cause misleading results?

With an embedded database like H2, many repository queries run fine, yet production PostgreSQL can differ in:

- Data types: `JSONB`, `UUID`, arrays, enums, timestamps, and timezones.
- SQL dialect, functions, operators, native queries, and pagination behavior.
- Collation, case sensitivity, and ordering/null behavior.
- Constraints, indexes, transaction isolation, locking, and deadlocks.
- Triggers, sequences, generated columns, or migration behavior.

H2 can help get fast feedback, but it **must not be treated as a perfect substitute for PostgreSQL** when the goal is PostgreSQL compatibility.

### 4.2. Preventing automatic test datasource replacement

When you want Testcontainers PostgreSQL to be the sole database for the slice, use:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresTest {
    // ...
}
~~~

`replace = NONE` instructs Spring not to replace the auto-configured `DataSource` with an embedded test datasource. You still must **supply real connection details**; this annotation alone does not start PostgreSQL.

Default database replacement behavior can differ across Spring Boot versions and datasource sources (test-created vs. production config). `Replace.NONE` makes the intent to use PostgreSQL explicit and easier to review.

### 4.3. A Spring Boot-managed Testcontainers configuration

With **Spring Boot 3.1+**, the `spring-boot-testcontainers` dependency, and compatible Testcontainers modules, you can create a test configuration:

~~~java
package com.example.shop.testsupport;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` supplies `ConnectionDetails` so the datasource is configured from the container by supporting mechanisms. The container bean's lifecycle is tied to the test's Spring application context, reducing the risk of JUnit stopping the container too early while the context is cached across other classes.

With other Spring Boot/JUnit versions, you can use a `static @Container` and `@DynamicPropertySource`; in that case, understand the **container lifecycle versus the Spring TestContext cache**.

### 4.4. Complete repository-scoped JPA test example

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testsupport.PostgresTestConfig;
import java.util.UUID;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresTestConfig.class)
class OrderRepositoryIT {

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void findsOrderByUniqueBusinessKey() {
        String key = "order-" + UUID.randomUUID();
        orders.save(new OrderEntity(key, "CREATED"));

        // Force JPA to emit SQL instead of merely reading the object in context.
        entityManager.flush();
        entityManager.clear();

        var found = orders.findByClientOrderId(key);

        assertThat(found).isPresent();
        assertThat(found.orElseThrow().getStatus()).isEqualTo("CREATED");
    }
}
~~~

**Conditions to run this example:**

- The application has `OrderEntity`, `OrderRepository`, and an appropriate schema.
- PostgreSQL container runtime, driver, Testcontainers PostgreSQL, JUnit, and Spring Boot Test are available.
- DataSource points to Testcontainers PostgreSQL via service connection.
- Migrations or an appropriate schema initialization mechanism are enabled.
- Test and entity sit in packages where Spring Boot can resolve the root configuration and scan the right repositories/entities.

**What is proven:** JPA mapping, SQL persistence, and the derived query work against real PostgreSQL within the slice's transaction.

**What remains unproven:** that the order committed after the test method ended; `@DataJpaTest` rolls back by default. Nor does it prove controllers, service orchestration, or the Kafka broker work.

### 4.5. Testing database constraints with flush

~~~java
@Test
void rejectsDuplicateClientOrderId() {
    String key = "duplicate-" + UUID.randomUUID();

    orders.saveAndFlush(new OrderEntity(key, "CREATED"));

    assertThatThrownBy(() ->
        orders.saveAndFlush(new OrderEntity(key, "CREATED"))
    ).isInstanceOf(DataIntegrityViolationException.class);
}
~~~

The example requires AssertJ static imports and importing `org.springframework.dao.DataIntegrityViolationException`. The exact exception type depends on the JPA/Spring exception-translation path and constraint type; a different wrapper may appear if operations bypass the Spring repository abstraction.

**Important:** after a SQL constraint violation on PostgreSQL, the current transaction may enter an aborted state. Do not continue executing queries/assertions inside **that same failed transaction** as if it still worked normally. Separate negative cases into their own tests, let the transaction roll back, or handle transaction boundaries intentionally when observing post-error state.

## 5. `@JdbcTest`: focusing on JDBC infrastructure

`@JdbcTest` is a slice for **JDBC-oriented tests**, focusing on infrastructure such as:

- `DataSource` and connection management.
- `JdbcTemplate`, `NamedParameterJdbcTemplate` when matching auto-configuration/dependencies are present.
- JDBC transaction infrastructure.
- Database initialization/migration components per supporting auto-configurations and dependencies.
- Default test-managed transaction rollback, like many data slice tests.

It **does not automatically component-scan all `@Service`, `@Controller`, or custom application repository beans**.

### 5.1. `@JdbcTest` is not `@DataJdbcTest`

This is a very important distinction:

| Annotation | Focus | When appropriate |
| --- | --- | --- |
| `@JdbcTest` | JDBC infrastructure, `JdbcTemplate`, SQL statements, and explicitly imported JDBC code | Testing SQL/queries with templates or hand-written JDBC DAOs |
| `@DataJdbcTest` | Spring Data JDBC repositories and Spring Data JDBC mapping | Application uses the Spring Data JDBC repository abstraction |
| `@DataJpaTest` | JPA/Hibernate, entities, Spring Data JPA repositories | Application uses JPA |
| `@SpringBootTest` | Broad/full application context per configuration | Multiple application layers must interact for real |

If the application uses `JpaRepository`, usually choose `@DataJpaTest`. If it uses `JdbcTemplate` and custom DAOs, `@JdbcTest` fits. If it uses `CrudRepository` from Spring Data JDBC, consider `@DataJdbcTest` instead of expecting `@JdbcTest` to configure full repository infrastructure.

### 5.2. Example testing SQL directly with `JdbcTemplate`

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testsupport.PostgresTestConfig;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@JdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresTestConfig.class)
class OrderQueryJdbcIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void findsOrderByBusinessKey() {
        String id = "jdbc-" + UUID.randomUUID();

        jdbc.update(
                """
                INSERT INTO orders(client_order_id, status)
                VALUES (?, ?)
                """,
                id, "PENDING");

        String status = jdbc.queryForObject(
                """
                SELECT status FROM orders WHERE client_order_id = ?
                """,
                String.class, id);

        assertThat(status).isEqualTo("PENDING");
    }
}
~~~

This code assumes a minimal schema; real tables may require additional `NOT NULL` columns, foreign keys, or audit fields. `@JdbcTest` does not create the `orders` table just because the SQL names it; schema migrations or an appropriate setup must run.

With `JdbcTemplate`, `update` usually sends the statement to the database immediately; however, inside a test-managed transaction, written rows are still **not necessarily committed** and roll back by default after the method.

### 5.3. Testing a custom JDBC repository

Suppose production has a class reading data via JDBC:

~~~java
package com.example.shop.ordering;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderLookupJdbcRepository {

    private final JdbcTemplate jdbc;

    public OrderLookupJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String findStatus(String clientOrderId) {
        return jdbc.queryForObject(
                "SELECT status FROM orders WHERE client_order_id = ?",
                String.class, clientOrderId);
    }
}
~~~

If `@JdbcTest` does not auto-scan this custom component, **import it intentionally**:

~~~java
@JdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import({PostgresTestConfig.class, OrderLookupJdbcRepository.class})
class OrderLookupJdbcRepositoryIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderLookupJdbcRepository repository;

    @Test
    void returnsStatusFromDatabase() {
        String key = "jdbc-repo-" + UUID.randomUUID();

        jdbc.update(
                "INSERT INTO orders(client_order_id, status) VALUES (?, ?)",
                key, "CREATED");

        assertThat(repository.findStatus(key)).isEqualTo("CREATED");
    }
}
~~~

This example needs imports for `@Test`, `@Autowired`, AssertJ, and the annotations from the previous section. The goal of `@Import` is to add **only the custom DAO under test**, not blindly import all application services into the slice.

### 5.4. When should JDBC be tested against real PostgreSQL?

PostgreSQL is especially needed if the SQL uses:

- `INSERT ... ON CONFLICT` or `RETURNING`.
- `FOR UPDATE SKIP LOCKED`, transaction locking, and queue polling.
- PostgreSQL `JSONB` operators, arrays, native `UUID`.
- Indexes or collations affecting query plans/ordering.
- Constraint/transaction semantics that embedded databases may emulate differently.

Testing `JdbcTemplate` against H2 can be fine for simple SQL, yet it does not prove compatibility of these features with production PostgreSQL.

## 6. Detailed comparison between JPA slice and JDBC slice

| Criterion | `@DataJpaTest` | `@JdbcTest` |
| --- | --- | --- |
| Typical entry point | `JpaRepository` / `EntityManager` | `JdbcTemplate` / JDBC DAO |
| ORM mapping | Includes JPA/Hibernate when dependencies match | Does not provide JPA entity mapping |
| Spring Data JPA repository | Focused configuration/scan | Not the target |
| Spring Data JDBC repository | Not the target | Does not substitute for `@DataJdbcTest` |
| Native SQL | Possible via JPA queries | Direct via JDBC |
| Flush/persistence context | Critical so tests reflect real SQL | No JPA persistence context |
| Default transaction rollback | Yes | Yes |
| Embedded DB by default | Usually auto-configured/replaced if available | Usually auto-configured/replaced if available |
| PostgreSQL Testcontainers | Configurable, use `Replace.NONE` when needed | Configurable, use `Replace.NONE` when needed |
| Controllers, MVC filters | Not loaded like full app by default | Not loaded like full app by default |
| Application services | Not full-scanned by default | Not full-scanned by default |
| Kafka/external HTTP clients | Not by default | Not by default |
| Best suited to guard | Entity mapping, JPA queries, schema/constraints | SQL statements, row mapping, JDBC queries/updates |

What matters is not “which annotation is stronger.” Choose the annotation that reflects the **persistence abstraction actually used by the application**.

## 7. Biggest limitation: a slice does not run full application behavior

### 7.1. A green repository test does not prove service orchestration

Suppose the application does:

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant API as Order Controller
    participant S as Order Service
    participant R as JPA Repository
    participant DB as PostgreSQL
    participant O as Outbox Publisher
    participant K as Kafka

    C->>API: POST /orders
    API->>S: createOrder()
    S->>R: save(order)
    R->>DB: INSERT order
    S->>DB: INSERT outbox (same tx)
    API-->>C: 201 Created
    O->>DB: Read outbox
    O->>K: Publish OrderCreated
~~~

A `@DataJpaTest` checking `save(order)` and `findById` may pass, yet:

- The controller could use the wrong URL or JSON mapping.
- Validation/security could block valid requests.
- The service could forget to write the outbox row.
- `@Transactional` could be placed on the wrong boundary, causing order and outbox to commit non-atomically.
- The publisher could send to the wrong topic/key/serializer.
- An external HTTP client could have wrong headers or error handling.

**Data slices do not catch those bugs if the corresponding components are not genuinely executed.**

### 7.2. Does `@Import(Service.class)` turn a slice into a full test?

No. Importing an application service into `@DataJpaTest` can help test service + JPA logic in a narrow scope, yet:

- Controllers, web server, MVC security, and messaging still do not appear automatically.
- The service may depend on other beans missing from the slice.
- If you end up importing multiple services/clients/mocks to “assemble” the whole app, the design works against the purpose of a slice.

When you want to protect real behavior across multiple layers, `@SpringBootTest` with the minimal relevant real dependencies is clearer.

### 7.3. Do not treat default rollback as proof of atomic commit

A slice test:

~~~java
@DataJpaTest
class OrderRepositoryTest {

    @Test
    void savesOrder() {
        repository.save(order);
        assertThat(repository.findById(order.getId())).isPresent();
    }
}
~~~

typically runs inside a **test-managed transaction** and rolls back. Reads within that same transaction can observe pending changes; this does not prove the API committed or that the order exists across an independent connection.

If the goal is to prove a service transaction saves both the order and outbox and rolls back when the outbox insert fails, test the real transaction boundary against real PostgreSQL. Avoid wrapping the entire test in `@Transactional` if that makes the test join the very transaction whose commit must be proven. Use fixtures, controlled faults, and observe results **after** the appropriate transaction.

### 7.4. Data seen by consumers on another thread

`@DataJpaTest` and `@JdbcTest` roll back test transactions by default, yet they do not wrap Kafka consumers or HTTP servers running on other threads/processes. If you seed data inside an uncommitted test transaction and then publish an event, the consumer may not see the order fixture.

Consider this case:

~~~text
Test transaction:
  INSERT order PENDING (uncommitted)
  ↓
Publish PaymentCaptured
  ↓
Kafka listener in another transaction:
  SELECT order → row not visible
  ↓
Test rolls back
~~~

To test a consumer: the fixture must be committed before the event is sent, the real listener and broker must be present in an appropriate test context, and assertions must wait for the final business state.

## 8. How to verify you are actually using the intended database

### 8.1. When H2 “accidentally” replaces PostgreSQL

A project has an H2 test dependency, a production PostgreSQL datasource, and a class:

~~~java
@DataJpaTest
class OrderRepositoryTest {
    // No datasource specified.
}
~~~

Depending on the Spring Boot version's auto-replacement configuration and classpath, the slice may connect to H2. A passing test then **does not prove** PostgreSQL migrations/constraints/dialects work.

To verify proactively:

1. Declare Testcontainers PostgreSQL or a real PostgreSQL test datasource.
2. Use `@AutoConfigureTestDatabase(replace = NONE)` if needed to preserve the datasource.
3. Inspect the JDBC URL/driver/database product name in logs or via a safe test probe.
4. Ensure migrations/schemas are created the same way the real application creates them.
5. Avoid creating tables with custom test DDL that differs from production without explanation.

### 8.2. A helper assertion to identify the database product

~~~java
@Autowired DataSource dataSource;

@Test
void usesPostgresForDialectSensitiveQueries() throws Exception {
    try (var connection = dataSource.getConnection()) {
        assertThat(connection.getMetaData().getDatabaseProductName())
                .containsIgnoringCase("PostgreSQL");
    }
}
~~~

This is a **diagnostic sanity check**, not a replacement for business assertions on queries/constraints. Use it when tests genuinely rely on PostgreSQL behavior; no need to repeat it in every method.

### 8.3. Migrations and Hibernate DDL are not the same thing

- Hibernate `ddl-auto=create` or `create-drop` builds a schema from entity mappings for tests, which can hide migration bugs.
- Flyway/Liquibase migrations describe the schema changes the application must deploy.
- `ddl-auto=validate` can help detect entity/schema drift once migrations have run, if configured properly.
- Some test slice auto-configurations support migrations depending on dependencies; verify the real project's version and properties.

If the requirement to protect is “migrations deploy cleanly on fresh PostgreSQL,” you need a test running real migrations against a clean database. A JPA slice using auto-generated entity DDL is not enough to prove that requirement.

## 9. Transactions, flush, and “false green” errors

### 9.1. Flush is not commit

~~~text
JPA save()
    ↓
Entity exists in persistence context
    ↓
flush() → SQL sent within the transaction
    ↓
clear() → EntityManager first-level cache cleared
    ↓
query() → hits DB within the same transaction
    ↓
JUnit method ends
    ↓
Test-managed transaction rolls back (default)
~~~

Flush/clear verifies SQL and mappings instead of merely in-memory objects, yet it **does not turn a rollback test into a commit test**.

### 9.2. Lazy loading can mislead tests

When a test runs inside an open transaction and persistence context, code can traverse lazy associations successfully. In a production HTTP API, once the transaction/session closes, accessing lazy associations during serialization can fail or trigger unintended queries depending on configuration.

A JPA slice is suitable for checking mappings/fetch plans, yet it does not verify controller JSON serialization or web-layer transaction scoping. If the risk belongs to API responses, write a test invoking the API with production-equivalent transaction boundaries.

### 9.3. Constraints are checked only when the DB executes SQL

A test calling only `repository.save` without flushing may not trigger a violation at the assertion point. When testing constraints:

- Go through the real repository/`EntityManager`.
- Use `flush` or `saveAndFlush` where appropriate.
- With real PostgreSQL, verify unique/foreign-key/check constraints as required.
- For errors inside a transaction, do not keep querying inside the aborted transaction.
- Ensure cleanup/rollback after negative scenarios.

### 9.4. Service transaction propagation may require a full test

If the production service uses multiple transaction propagations, `REQUIRES_NEW`, external calls, or an outbox, a slice test wrapping everything in a JUnit transaction can alter observed behavior. Consider running `@SpringBootTest`, calling the real service, and observing via an independent connection/transaction afterward.

Do not assume “the test uses real PostgreSQL” means “the test has the same transaction topology as production.”

## 10. Managing Testcontainers, context cache, and fixtures

### 10.1. Contexts and containers have different lifecycles

With JUnit 5:

- An instance `@Container` field is usually managed per test method.
- A `static @Container` field is usually managed per test class.
- Spring TestContext can cache the application context for reuse across multiple classes.

If a container stops after class A while a cached Spring context holding the old datasource is reused by class B, test B can hit `Connection refused`. Never use sleep to work around a stopped container; synchronize lifecycles instead.

**Reference solutions:**

- Use a container bean in `@TestConfiguration` with `@ServiceConnection` to tie it to the Spring context when supported by the framework.
- Or use a long-lived per-JVM singleton if choosing manual `@DynamicPropertySource`.
- If you truly need a separate container per class, ensure the Spring context does not improperly reuse the old datasource, accepting the extra load cost.
- Create only dependencies the test slice needs; `@DataJpaTest` does not need Kafka if only testing a repository.

### 10.2. Test data must be independent

Even when classes reuse the same PostgreSQL container, each test needs its own IDs:

~~~java
String clientOrderId = UUID.randomUUID().toString();
~~~

Assert by ID:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Never use `SELECT COUNT(*) FROM orders` as proof a request just created an order, as rows may belong to other tests.

With default `@DataJpaTest` or `@JdbcTest` rollback, fixtures inside the same test transaction can undo automatically. However, if the test disables transactions, calls `REQUIRES_NEW`, or has background work, clean up by ownership. Never `TRUNCATE` shared tables when tests run in parallel.

### 10.3. `@Sql` and fixtures

`@Sql` can load reference data or fixtures for repository tests, provided you:

- Distinguish immutable shared seeds from scenario-specific data.
- Understand script execution timing, transaction semantics, and cleanup.
- Prevent multiple tests from mutating the same reference row.
- For consumers/servers on other threads, commit fixtures before emitting events/requests if needed.

Create minimal fixtures per test requirement; avoid importing an entire unwieldy database dump.

### 10.4. Spring TestContext cache still helps slices

Two `@DataJpaTest` classes with compatible configurations can reuse the context. However, differing `@ActiveProfiles`, `@TestPropertySource`, bean overrides, `@Import`, or dynamic property methods can produce different cache keys. Avoid adding gratuitous per-class configuration that forces the suite to restart multiple contexts.

`@DirtiesContext` closes/evicts a context from the cache when needed, yet it **does not delete database data** in an independently running container. Do not use it as a default cleanup mechanism.

## 11. Multi-tier testing strategy: what do slices protect vs. full integration?

A reliable test suite for an order application should target multiple layers:

| Risk | Suitable test | Evidence to observe |
| --- | --- | --- |
| `OrderEntity` JPA mapping wrong | `@DataJpaTest` + PostgreSQL | Save, flush, clear, reload, and field mapping |
| Derived query filters status wrongly | `@DataJpaTest` | Fixture data with multiple statuses, query returns right subset |
| JDBC SQL using `ON CONFLICT` wrong | `@JdbcTest` + PostgreSQL | Real upsert, constraints, and row outcome |
| Spring Data JDBC repository mapping wrong | `@DataJdbcTest` + PostgreSQL | Repository save/load behavior |
| Controller validation wrong | `@WebMvcTest` or HTTP API IT | Status/body/error contract |
| Service writes order/outbox non-atomically | `@SpringBootTest` + PostgreSQL | Both commit or both roll back |
| Kafka producer serializes wrong payload | Context with real producer + Kafka | Record read from broker |
| Kafka consumer handles duplicate events | Consumer context + Kafka + PostgreSQL | One effect per `eventId` after two deliveries |
| Shipping HTTP client sends wrong headers | Real HTTP client + stub server | Captured request has right path/headers/body |
| Migrations fail on clean schema | Migration test against clean PostgreSQL | Schema version, correct tables/indexes |

**A single test does not need to do everything.** Use slices for persistence boundaries, and use full integration tests for multi-layer interactions that slices omit.

### 11.1. Example of splitting risks across a flow

Suppose the requirement is:

> When a client creates a valid order, the system creates one order and writes an outbox event in the same transaction; if writing the outbox fails, no order is saved.

Test design:

1. `OrderRepositoryIT` (`@DataJpaTest`): saves/queries orders on real PostgreSQL, verifies unique key.
2. `OutboxJdbcIT` (`@JdbcTest`): verifies outbox SQL or locking queries when using JDBC.
3. `CreateOrderApiIT` (`@SpringBootTest`): calls `POST /api/orders`, checks order and outbox after the operation.
4. `CreateOrderRollbackIT` (`@SpringBootTest`): induces a controlled outbox failure, asserts neither order nor outbox remains after rollback.
5. `OutboxPublisherIT`: triggers the publisher against real Kafka and checks messages on the broker.

Splitting tests this way localizes failures and lowers cost: repository tests do not wait on Kafka, while messaging tests retain the real boundaries they need to guard.

## 12. When should a slice NEVER replace a full integration test?

Do not use `@DataJpaTest` or `@JdbcTest` as the sole evidence when requirements involve:

- **HTTP API contracts:** URLs, JSON, filters, security, and validation.
- **Application transaction orchestration:** multiple repositories inside one service transaction, compensations, and rollbacks across operations.
- **Messaging:** publishers/consumers, topics/keys/serializers, retries, and duplicate delivery.
- **External HTTP clients:** request mapping, headers, timeouts, and real response handling.
- **Security context:** authorization and tenant boundaries of real requests.
- **Asynchronous events:** background jobs/consumers needing committed fixtures and polling for final state.
- **Lifecycle/health/readiness:** the full application can boot and needed dependencies are ready.
- **Full-app Spring bean wiring:** configurations of beans excluded from slices.

You can import one or two classes to test complex persistence code, but do not force a slice into becoming a disguised full context via dozens of `@Import`s and mocks of dependencies you actually need to verify.

## 13. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@DataJpaTest` reports `OrderService` not found | Service is outside the default JPA slice | Test the repository directly or switch to `@SpringBootTest` if the service is needed |
| `@JdbcTest` cannot inject custom DAO | Slice does not scan arbitrary custom beans | Intentionally `@Import(CustomDao.class)` |
| `@JdbcTest` lacks Spring Data JDBC repository | Confused `@JdbcTest` with `@DataJdbcTest` | Use the matching Spring Data JDBC slice |
| JPA test passes yet production PostgreSQL fails | Using H2/embedded DB or different schema | Testcontainers PostgreSQL + `Replace.NONE` |
| No SQL unique violation after `save` | JPA has not flushed yet | `flush`/`saveAndFlush` in negative cases |
| PostgreSQL reports transaction aborted after constraint violation | Test kept querying in the failed transaction | Roll back/switch transactions, isolate scenarios |
| `relation orders does not exist` | Migrations/schema did not run or wrong schema | Check Flyway/Liquibase logs, `search_path`, datasource |
| Test passes even though order did not commit | Same test-managed transaction and persistence context | Observe post-transaction, use proper test scope |
| Repository bean not scanned | Entity/repository package differs from Boot root config | Check `@EntityScan`/repository config if needed, test bootstrap |
| Slice starts unusually slowly | Many imports, differing cache keys, container restarts | Inspect context cache logs and container lifecycle |
| Test class B gets connection refused after A | Spring context cache points to a stopped container | Align container/context lifecycles |
| One test reads another test's order | Shared fixture IDs or overly broad queries | Unique UUID/correlation IDs, query by test ID |
| Rollback disabled without cleanup | Data accumulates across tests | Clean up by ID/schema or dedicated container |

### 13.1. When encountering context startup failures

Check in order:

1. Which annotation does the test use: `@DataJpaTest`, `@JdbcTest`, or `@SpringBootTest`?
2. Does the missing bean **belong in that slice**? If not, its absence may be by design.
3. Does the real DataSource point to H2 or PostgreSQL?
4. Were schema migrations/DDL applied to the datasource in use?
5. Are `@Import` or `@MockitoBean` altering the context unintentionally?
6. Did the Testcontainer start and remain alive while the context used it?
7. Is the transaction managed by JUnit/Spring TestContext or by the service?
8. Is the test asserting real SQL, committed state, or merely an object in the persistence context?

Do not raise timeouts before finding the cause: a bean missing due to slice scope will not appear by waiting longer.

## 14. Practice choosing slices per test case

### Case A — Derived query and lazy association

Need to verify `OrderRepository.findByCustomerIdAndStatus(...)` and the mapping of `Order.items`.

**Suggestion:** `@DataJpaTest` + real PostgreSQL when query/fetch strategy depends on the database. Seed two customers and multiple statuses, flush/clear, then query. Verify collections/fetches per JPA contract. If the goal also includes the JSON API returning order items, add a separate API test since the slice does not verify serialization or web transaction boundaries.

### Case B — SQL polling outbox with `SKIP LOCKED`

A DAO uses `JdbcTemplate` to run:

~~~sql
SELECT id, aggregate_key
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT ?;
~~~

**Suggestion:** `@JdbcTest` + PostgreSQL Testcontainers; import the DAO and set up fixtures with multiple records. If you need to prove concurrent workers do not pick the same record, use separate connections/transactions with explicit synchronization. H2 is not a reliable oracle for PostgreSQL-specific lock semantics.

### Case C — Consumer transitions order to PAID

A Kafka listener receives `PaymentCaptured` and calls a service and repository to update the order. Needs retries and idempotency.

**Suggestion:** a test with real Kafka + PostgreSQL and the full Spring listener/service. Order fixtures must commit before publishing, each test uses a unique `eventId`, and database state is awaited using Awaitility with a deadline. `@DataJpaTest` does not start consumers by default, so it cannot serve as proof that Kafka connectivity works.

### Case D — Checking schema migrations

The project uses Flyway; a migration adds a unique index and an enum type. Do not let H2 mask bugs.

**Suggestion:** fresh PostgreSQL, run Flyway just as in the application, and verify schemas/indexes/constraints. You can use an appropriate slice or test bootstrap to run migrations, but **do not** let Hibernate auto-generate the schema in place of migrations while claiming migrations were tested.

## 15. Practical Exercises

### Exercise 1 — Choose the right annotation

A DAO uses `NamedParameterJdbcTemplate` to fetch pending orders. Another repository extends `JpaRepository`. A third test calls `POST /api/orders` and checks the outbox.

**Question:** Which annotation fits each test? Explain the boundaries.

**Hint:** JDBC DAO → `@JdbcTest`, JPA repository → `@DataJpaTest`, API + service + outbox → `@SpringBootTest` with real PostgreSQL. Do not use one slice for all three merely because they all touch the database.

### Exercise 2 — Green JPA test without checking the constraint

Test snippet:

~~~java
repository.save(new OrderEntity("same-id", "CREATED"));
repository.save(new OrderEntity("same-id", "CREATED"));
assertThat(repository.count()).isEqualTo(2);
~~~

**Question:** Why is this unreliable for checking a unique constraint, and how do you fix it?

**Hint:** JPA may defer SQL until flush; ID generation also affects insert timing. Use real PostgreSQL, flush after the first insert, and catch the exception on flush/second save without querying further inside the aborted transaction.

### Exercise 3 — `@JdbcTest` missing repository

A project uses Spring Data JDBC `CrudRepository`. A `@JdbcTest` reports the repository bean is missing.

**Question:** Should you import the bean manually or change the annotation?

**Hint:** If testing Spring Data JDBC repository infrastructure, consider `@DataJdbcTest`. `@JdbcTest` fits `JdbcTemplate` or imported JDBC DAOs; it does not include full Spring Data JDBC setup by itself.

### Exercise 4 — Embedded database hides native SQL error

A query uses PostgreSQL `jsonb_path_exists`. In CI, `@DataJpaTest` starts H2 because H2 is on the test classpath.

**Question:** Why is this a scope mismatch, and how should the test be changed?

**Hint:** Use PostgreSQL Testcontainers, configure the datasource and `@AutoConfigureTestDatabase(replace=NONE)`; check connection metadata and test real production SQL.

### Exercise 5 — Slice rollback does not prove commit

A `@DataJpaTest` saves an order, queries it back, sees the row, and claims “proven that the API saves orders successfully.”

**Question:** Which conclusion is valid, and which goes beyond scope?

**Hint:** Valid: JPA repository/persistence behavior inside the test transaction works. Out of scope: HTTP API, service transactions, cross-request commits, or Kafka outbox. Test at the proper boundary and observe after the transaction.

### Exercise 6 — Isolating fixtures when multiple classes share PostgreSQL

Two JPA IT classes share a per-JVM PostgreSQL container. Both insert `clientOrderId = "ORDER-001"` and clean up with `TRUNCATE` in `@AfterEach`.

**Question:** Why can parallel execution be flaky? How do you fix it?

**Hint:** Use unique UUIDs per test, query/delete by ownership; avoid shared truncation, or separate schemas/containers if a test alters global schema state.

## 16. Checklist before accepting a data slice test

- [ ] Chose the annotation matching the real persistence abstraction: JPA, JDBC template, or Spring Data JDBC.
- [ ] Know which beans are loaded and which are excluded from the test slice.
- [ ] Test objective lies strictly within the activated persistence boundary.
- [ ] If relying on PostgreSQL-specific behavior, the test uses real PostgreSQL.
- [ ] Do not accidentally let an embedded database replace the datasource under test.
- [ ] Test migrations/schemas match the production deployment mechanism.
- [ ] `@DataJpaTest` checks flush/clear when verifying SQL and mappings.
- [ ] Negative constraint cases do not continue using an aborted transaction.
- [ ] `@JdbcTest` imports only the custom DAO under test, not the whole application.
- [ ] Distinguished `@JdbcTest` from `@DataJdbcTest`.
- [ ] Do not infer a real commit merely from an assertion inside a test-managed transaction.
- [ ] Fixtures have unique IDs; do not use suite-wide table counts as primary evidence.
- [ ] Cleanup, rollback, background work, and concurrency have clear lifecycles.
- [ ] Testcontainers live long enough relative to the Spring context using the datasource.
- [ ] Do not abuse `@DirtiesContext` in place of fixture cleanup.
- [ ] When requirements involve API/service/messaging, complementary tests exist outside the data slice.
- [ ] CI reports completely, catching unexecuted tests and startup/database failures.
- [ ] Do not optimize speed by mocking out the very boundary that needs protection.

## 17. Summary

**`@DataJpaTest` and `@JdbcTest` deeply verify the data boundary with a narrowed Spring context**: one focuses on JPA/Hibernate/repository mapping, the other on JDBC templates and SQL/JDBC code. If the application uses Spring Data JDBC repositories, distinguish `@DataJdbcTest` as well.

When tests need PostgreSQL characteristics, use Testcontainers with explicit datasource configuration, and verify migrations, flushes, and constraints at the right moment. Also recognize that slice transaction rollback and reloading an entity **do not prove** the service committed, the controller honors the API contract, or the Kafka consumer works.

A solid integration test strategy combines **data slices for persistence**, **specialized test slices for other boundaries**, and **full integration tests for multi-layer business flows**. Each test should claim only what its real components and observation points actually prove; that is how you cut CI cost while preserving test-suite trustworthiness.
