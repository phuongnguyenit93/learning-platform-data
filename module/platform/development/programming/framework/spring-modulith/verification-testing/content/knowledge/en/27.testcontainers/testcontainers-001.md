# When to Use Testcontainers for Module Tests

## 1. Learning Objectives and Short Answer

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, learners practice verifying **architectural boundaries** using `ApplicationModules` and module dependency rules, while writing `@ApplicationModuleTest` tests for events, databases, integration, and building quality gates in CI.

The **Testcontainers** chapter answers the question: **When does a Spring Modulith module test need a real PostgreSQL, Kafka, RabbitMQ, or infrastructure service running in a container?**

**Use Testcontainers when correctness depends on the behavior of a real infrastructure system**, for example:

- Transaction commit/rollback, isolation, locking, unique constraints, or PostgreSQL-specific UPSERTs;
- Flyway/Liquibase migrations and JPA/JDBC mapping with the actual database engine;
- Persisted Event Publication Registry, event listeners writing to the DB and being read back from another transaction;
- Kafka/RabbitMQ: topics, routing keys, serialization, acknowledgments, consumer behavior;
- MongoDB, Redis, Elasticsearch, or services whose semantics cannot be adequately simulated by test doubles/H2.

**Do not use Testcontainers merely because a test is annotated with `@ApplicationModuleTest`.** If the goal is to verify module dependencies, pure Java business rules, or a call to a collaborator through an interface, a containerless test can be faster, clearer, and equally valuable.

> **Spring Modulith module tests decide the scope of Spring beans to boot. Testcontainers decides which infrastructure services run for real. The two concepts complement each other; they do not replace one another.**

A good module test can **boot only the `shipping` module while connecting to a real PostgreSQL instance**, while mocking a carrier client. That is not a full-system end-to-end test.

## 2. Decision Matrix: Do You Need a Container?

| Testing Goal | Testcontainers? | Reason |
| --- | --- | --- |
| `ApplicationModules.of(App.class).verify()` | **No** | Verifies code dependency structure; no Docker needed. |
| Pure Java shipping fee calculation | **No** | Pure Java unit tests are sufficient and fast. |
| A service calling a `CarrierClient` port | **Usually no** | Use a mock/fake at the outer boundary if only verifying collaboration. |
| `@EventListener` publishing a synchronous Spring event without DB writes | **Usually no** | Use `@ApplicationModuleTest` and `PublishedEvents` / `Scenario`. |
| JPA entity with PostgreSQL `jsonb`, UUID, custom queries | **Yes** | H2 does not guarantee data type or SQL dialect compatibility. |
| Transaction rollback, isolation, and unique constraints | **Yes** | Must be verified against the real production database engine. |
| `@ApplicationModuleListener` writing to DB in a new transaction | **Recommended** | Must verify commit and state observable from an independent transaction. |
| Flyway/Liquibase migrations working on PostgreSQL | **Yes** | Migrations must run against the exact database engine. |
| Kafka/RabbitMQ routing, serialization, or consumers | **Yes** | Mocking `ApplicationEventPublisher` does not test the broker. |
| Full order→payment→shipping→external carrier | **May need multiple containers + a different integration scope** | A `STANDALONE` module test does not automatically boot all modules or external partners. |

**Decision question:** "If I replace the real service with a fake/H2, could this test pass even though production is broken?" If the answer is **yes**, Testcontainers usually adds significant value.

Conversely, if the goal is solely to ensure `shipping` does not depend on `order.internal`, spinning up PostgreSQL increases execution time without increasing the ability to catch that class of error.

## 3. Testcontainers and `@ApplicationModuleTest` Address Two Different Axes

`@ApplicationModuleTest` is a Spring Boot-style integration test with **bootstrapping scoped by application module**. Basic modes:

| Bootstrap mode | Spring beans booted |
| --- | --- |
| `STANDALONE` (default) | The module containing the test class. |
| `DIRECT_DEPENDENCIES` | The current module and the modules it directly depends on. |
| `ALL_DEPENDENCIES` | The current module and the entire upstream module dependency tree. |

**Do not assume** that `ALL_DEPENDENCIES` will boot all downstream modules **consuming events** in the reverse direction. For example, a test located in the `order` module will not automatically boot a listener in `shipping` just because shipping consumes `OrderPaid`.

A real Testcontainers database **does not change** the component scan scope of `@ApplicationModuleTest`. If a listener is not in the context, adding a PostgreSQL container will not make the listener appear.

```mermaid
flowchart TD
    A["Choose module test goal"] --> B["@ApplicationModuleTest (STANDALONE / dependencies)"]
    B --> C{"Does behavior require real infrastructure?"}
    C -->|"No"| D["Unit / module test with appropriate fake/mock"]
    C -->|"Yes"| E["Testcontainers boots DB/broker with exact engine"]
    E --> F["Spring Boot connects via @ServiceConnection or @DynamicPropertySource"]
    F --> G["Migrations/schema + fixtures"]
    G --> H["Trigger module service/event"]
    H --> I["Verify event or committed state"]
    D --> J["CI quality gate"]
    I --> J
    J --> K["Independent ApplicationModules.verify()"]
```

**Good design choice:** keep the **module scope as small as possible** and only spin up the exact **infrastructure dependencies** needed for verification. External carrier HTTP APIs can be replaced with `@MockitoBean`, while PostgreSQL runs for real to catch transaction bugs.

## 4. A Practical Example: Shipping Writing to PostgreSQL After an Event

Suppose the system has:

- An `order` module publishing `OrderPaid(orderId)`;
- A `shipping` module with an `@ApplicationModuleListener` receiving the event and creating a shipment;
- Shipment data persisted in PostgreSQL;
- A test that needs to prove the `READY` state has **committed**, not merely that the event was published.

```mermaid
sequenceDiagram
    participant T as @ApplicationModuleTest / Scenario
    participant O as Source transaction
    participant L as Shipping @ApplicationModuleListener
    participant P as PostgreSQL Testcontainer
    T->>O: publish OrderPaid(orderId)
    O-->>T: source commit
    O->>L: after commit, async dispatch
    L->>P: UPSERT shipment READY (listener transaction)
    Note over L,P: listener transaction commit
    T->>P: query status(orderId) via polling
    P-->>T: READY
    Note over T: assert READY, cleanup by orderId
```

Why not use H2 in this example? PostgreSQL supports `ON CONFLICT` and the `UUID` type, and has corresponding isolation/locking rules. Even H2 running in compatibility mode does not necessarily reproduce all of those semantics.

In this lesson, the reference code uses **Testcontainers Java 2.x** and the new container type `org.testcontainers.postgresql.PostgreSQLContainer`. Projects using Testcontainers **1.x** must use the corresponding legacy artifacts/imports; do not mix APIs from the two lines.

## 5. Dependencies: Choosing a Compatible Version Set

### 5.1. Maven for Spring Boot and Testcontainers 2.x

Assuming the project already manages dependencies via a compatible **Spring Boot BOM/parent** and an appropriate **Spring Modulith BOM**:

```xml
<!-- Runtime dependencies if the module uses JDBC/PostgreSQL -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>

<!-- JUnit/Spring Modulith test -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<!-- Testcontainers integration and PostgreSQL module 2.x -->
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

`spring-boot-starter-test` (JUnit 5, AssertJ, Spring Test) must also be present in the test configuration if the project has not added it yet. If the project's Spring Boot BOM does **not** manage Testcontainers 2.x, declare a consistent 2.x BOM version instead of arbitrarily omitting `<version>`.

**If using the `@Testcontainers`/`@Container` extension**, add the Testcontainers 2.x JUnit 5 module:

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

In the main example of this lesson, the container is a **Spring bean** managed by `@TestConfiguration`, so the JUnit `@Testcontainers` extension is not required.

### 5.2. Distinguishing Testcontainers Java 1.x and 2.x

| Component | Testcontainers 1.x | Testcontainers 2.x |
| --- | --- | --- |
| PostgreSQL artifact | `org.testcontainers:postgresql` | `org.testcontainers:testcontainers-postgresql` |
| JUnit Jupiter artifact | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |
| PostgreSQL import | `org.testcontainers.containers.PostgreSQLContainer` | `org.testcontainers.postgresql.PostgreSQLContainer` |
| Container type | `PostgreSQLContainer<?>` (generic) | `PostgreSQLContainer` (non-generic) |

Some legacy classes may exist for migration support and are marked deprecated; **do not** rely on them when writing new code for 2.x. Choose a compatible Spring Boot and Testcontainers version set managed by the project rather than manually adding mismatched versions to individual dependencies.

### 5.3. Gradle Equivalent (Reference)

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

This Gradle snippet assumes the project's plugins/BOM manage compatible versions. Add `testImplementation 'org.testcontainers:testcontainers-junit-jupiter'` **only if** using the JUnit extension in Section 8.

## 6. Spring-Managed Container: `@TestConfiguration` + `@ServiceConnection`

Spring Boot supports declaring Testcontainers as **beans in the test context**. When a bean uses `@ServiceConnection`, Boot creates `ConnectionDetails` for the corresponding service and automatically configures the datasource.

This is the **preferred approach in this example** because the container lifecycle is tied to the Spring context lifecycle. It prevents a nasty bug: the JUnit extension stops a `static @Container` at the end of a test class while the TestContext cache still retains an `ApplicationContext` pointing to the stopped database.

### 6.1. Test Configuration

File `src/test/java/com/acme/shipping/PostgresTestConfiguration.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresTestConfiguration {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgresContainer() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

Key points:

1. `PostgreSQLContainer` is the Testcontainers Java 2.x type, without the `<?>` generic parameter.
2. `@TestConfiguration` is a configuration **for tests**, not included in production configuration.
3. `@Bean` allows Spring Boot to manage starting/stopping the container before/after beans that need to connect.
4. `@ServiceConnection` creates connection metadata, such as JDBC connection details for `DataSource`.
5. The container's host port is dynamically allocated by Testcontainers; **do not** hardcode `localhost:5432`.
6. The `test/test` credentials are for the test container, not production secrets.

**Note:** Testcontainers requires a Docker-compatible container runtime available locally or in CI. `@ServiceConnection` cannot make PostgreSQL run without a container runtime.

### 6.2. Importing into the Module Test

```java
package com.acme.shipping;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(PostgresTestConfiguration.class)
class ShippingRepositoryModuleTests {

    @Test
    void startsWithRealPostgres() {
        // The application has bootstrapped the shipping module and connected to PostgreSQL.
    }
}
```

`@Import` ensures the container configuration is intentionally loaded, even though `@ApplicationModuleTest` restricts component scanning. **Do not add `@SpringBootTest`** because `@ApplicationModuleTest` already integrates Spring Boot test bootstrapping.

**Do not confuse:**

- `@ApplicationModuleTest`: selects the module(s) to boot;
- `@ServiceConnection`: wires beans requiring the service to the container;
- `@Import`: brings test configuration into the context;
- `@Testcontainers`: JUnit extension, **not needed** if lifecycle is managed by a Spring bean.

## 7. Test Data: Real Migrations Before Running Assertions

Having a PostgreSQL container is not enough; the test must have **the same schema the application uses**. Use the project's Flyway/Liquibase migrations instead of writing ad-hoc SQL in every method.

Example migration `src/main/resources/db/migration/V1__create_shipments.sql` (illustrative name and version):

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status   VARCHAR(32) NOT NULL,
    carrier  VARCHAR(32) NOT NULL
);
```

If the project already has other migration versions, use the next appropriate version; do not create a duplicate `V1`. With Spring Boot and Flyway/Liquibase properly configured, migrations run against the PostgreSQL container during bootstrap.

**Why run real migrations?**

- Catch incompatible SQL syntax;
- Catch missing indexes, constraints, foreign key relationships;
- Catch mismatched mappings between Java `UUID` and PostgreSQL `uuid`;
- Catch schema changes that unit tests with mock repositories miss.

Do not rely on `hibernate.hbm2ddl.auto=create-drop` as a substitute for verifying production migrations if the test goal is real schema compatibility.

## 8. Complete Example: Shipping Module with Real PostgreSQL

### 8.1. Public Event of the Order Module

File `src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

An event in the root package `com.acme.order` is part of the `order` module's default public API. If the event is placed in a subpackage, expose it via an appropriate named interface so Spring Modulith boundaries are not violated.

### 8.2. JDBC Repository of the Shipping Module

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
                    carrier = EXCLUDED.carrier
                """, orderId);
    }

    Optional<String> findStatus(UUID orderId) {
        List<String> rows = jdbc.query("""
                SELECT status FROM shipments
                WHERE order_id = ?
                """,
                (rs, rowNum) -> rs.getString(1),
                orderId);

        return rows.stream().findFirst();
    }

    int countByOrderId(UUID orderId) {
        Integer result = jdbc.queryForObject(
                "SELECT count(*) FROM shipments WHERE order_id = ?",
                Integer.class, orderId);
        return result == null ? 0 : result;
    }

    void delete(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

`INSERT ... ON CONFLICT` is **PostgreSQL syntax**. This is precisely an example where H2/SQLite may have different behavior, syntax, or constraint semantics. Testcontainers verifies that the query actually executes on PostgreSQL.

`upsertReady` also provides **record-level idempotency**: if the event is reprocessed for the same `orderId`, the database retains a single shipment rather than inserting a duplicate row.

### 8.3. After-Commit Transactional Listener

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
    public void on(OrderPaid event) {
        shipments.upsertReady(event.orderId());
    }
}
```

`@ApplicationModuleListener` represents a transactional listener that runs asynchronously after the source transaction commits and executes inside a new transaction. If the handler writes to the DB, business completion is observed via **committed state**, not merely by calling `publishEvent`.

The real application must have proper event/async configuration. If a module test fails to enable listeners or lacks a transaction manager, Testcontainers **will not automatically fix** that issue.

### 8.4. Module Test: One Stimulus, One Committed DB State

File `src/test/java/com/acme/shipping/ShippingPostgresModuleTest.java`:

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
@Import(PostgresTestConfiguration.class)
class ShippingPostgresModuleTest {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void persistsShipmentAfterOrderPaid(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        // GIVEN: No existing shipment for the test's ID.
        assertThat(shipments.findStatus(orderId)).isEmpty();

        // WHEN: Publish an event in a transaction managed by Scenario.
        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.delete(orderId)))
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

**Execution flow:**

1. Spring Boot starts the PostgreSQL container, creates the `DataSource` via `@ServiceConnection`, and applies migrations.
2. Spring Modulith boots the **shipping module** within the `@ApplicationModuleTest` scope.
3. `Scenario.publish(...)` dispatches `OrderPaid` in a new transaction.
4. Shipping's `@ApplicationModuleListener` executes after commit in its own transaction.
5. `forStateChange(...)` polls PostgreSQL until `READY` is found.
6. `andVerify(...)` asserts the status and the row count for that exact ID.
7. `andCleanup(...)` deletes the record committed by the listener within a proper transaction.

**Key takeaway:** the test does not use `Thread.sleep(...)`, and does not assume that publishing an event means the DB has committed. `Duration.ofSeconds(8)` is only an illustrative deadline and should be tuned based on CI measurements.

**Operational constraints:** the test above requires JUnit/Spring dependencies, the PostgreSQL JDBC driver, schema migrations, transaction infrastructure, and a Docker-compatible runtime. It cannot run as a standalone single Java file.

## 9. When to Use `Scenario` vs. Direct Repository Assertions

Testcontainers provides **infrastructure fidelity**. It does not mandate the `Scenario` DSL in every test.

### Testing the Repository Directly

```java
@Test
void upsertsWithoutDuplicate() {
    UUID orderId = UUID.randomUUID();

    try {
        shipments.upsertReady(orderId);
        shipments.upsertReady(orderId);

        assertThat(shipments.findStatus(orderId))
                .contains("READY");
        assertThat(shipments.countByOrderId(orderId))
                .isEqualTo(1);
    } finally {
        transactions.executeWithoutResult(tx ->
                shipments.delete(orderId));
    }
}
```

Place this method in an `@ApplicationModuleTest` class with a container and repository as in the previous example.

**What it proves:** the SQL UPSERT and unique constraint work on real PostgreSQL.

**What it does not prove:** that the `OrderPaid` event is handled properly by the shipping listener. To verify the after-commit event/transaction flow, use `Scenario.publish` or `stimulate`.

### Testing Module Event + DB

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

**What it proves:** the module flow from incoming event to observable persisted state.

**What it does not prove:** that the carrier gateway received an HTTP request or that an external Kafka consumer completed processing.

Choose the test style based on the **risk you want to detect**, not the number of annotations you can apply.

## 10. `@DynamicPropertySource`: An Option When Not Using `@ServiceConnection`

Spring Boot supports manually registering connection properties. This approach remains useful when a project uses an older Boot version, a service not yet supported by `ServiceConnection`, or requires custom configuration.

**Alternative** example—do not use simultaneously with the `@ServiceConnection` configuration in Section 6:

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
class ShippingDynamicPropertiesTest {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void canUsePostgres() {
        // Repository tests run against the container datasource.
    }
}
```

**Notes:**

- Requires `testcontainers-junit-jupiter` from Testcontainers 2.x;
- `@Testcontainers` + `@Container` manages the lifecycle per **JUnit test class**;
- `@DynamicPropertySource` binds URL, username, and password to the Spring Environment;
- Do not hardcode the host port: obtain `getJdbcUrl()` from the container;
- If multiple test classes share the Spring TestContext cache, there is a risk of a **cached context pointing to a class-level container that has already stopped**. Consider Spring-managed `@Bean @ServiceConnection` for tests needing a lifecycle aligned with the context.

**Do not confuse `@ServiceConnection` and `@DynamicPropertySource`:** these are two ways of supplying connection details, not two mandatory steps to perform together.

## 11. Container Lifecycle, Spring Context, and Data Across Tests

For reliable tests, understand three distinct lifecycles:

| Lifecycle | Examples | Managed by |
| --- | --- | --- |
| **Container process** | PostgreSQL, Kafka, RabbitMQ | Spring Boot when the container is a bean; JUnit extension when using `@Container` |
| **Spring `ApplicationContext`** | Beans, datasource pool, listeners, caches | Spring TestContext cache |
| **Database data** | Rows, schema, event registry publications | Test SQL/migrations/transactions/cleanup |

Reusing a `PostgreSQLContainer` can reduce startup time, but **the data inside it is also retained**. Do not assume "container is still running" means each method starts with a blank DB.

### Dangerous Anti-Patterns

- Every test reusing the same `orderId = 1` or the same fixed UUID;
- Test B depending on data created by Test A;
- Calling `deleteAll()` in `@AfterEach` when tests run in parallel against the same DB;
- Putting `@Transactional` on a test and assuming rollback will undo transactions from `Scenario.publish` and `@ApplicationModuleListener`;
- Cleaning up the DB as soon as an output event is seen before the transactional listener has committed;
- Enabling uncontrolled container reuse in CI.

### Reliable Isolation Strategies

1. **Give each test its own `UUID.randomUUID()` / business key.**
2. **Scope every query, event matcher, and cleanup strictly to that business key.**
3. If DB Given fixtures are needed, **commit the fixture before the listener runs in another transaction**.
4. **Wait for the final committed state**, then clean up.
5. When a test requires an absolutely empty database, provision a dedicated schema/database/container per suite as appropriate.
6. When running in parallel, ensure no test deletes or mutates global fixtures belonging to other tests.

`@DirtiesContext` forces Spring to rebuild the context, but it **does not automatically wipe the database** or external messages. Do not use it as a default data-cleanup solution.

## 12. Transactions: PostgreSQL Containers Expose Bugs H2 May Hide

Consider an `@ApplicationModuleListener` that both writes to the DB and publishes an event:

```java
@ApplicationModuleListener
public void on(OrderPaid paid) {
    shipments.upsertReady(paid.orderId());
    events.publishEvent(
            new ShipmentPrepared(paid.orderId(), "STANDARD"));
}
```

When `ShipmentPrepared` is published **inside the listener transaction**, a `Scenario.andWaitForEventOfType(...)` test may observe the event **before the DB write transaction commits**.

**If the contract is "the DB is already READY"**, use:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> shipments.findStatus(orderId),
                value -> value.filter("READY"::equals).isPresent())
        .andVerify(value -> assertThat(value).contains("READY"));
```

This test verifies against real PostgreSQL. Querying in a separate read transaction observes post-commit state rather than inferring it from when a Java event was dispatched.

### `@Transactional` on a Test Method Is Not Enough to Roll Back

Spring TestContext rolls back **test-managed** transactions after a `@Transactional` method. However, `Scenario.publish(...)` executes the stimulus in a new transaction, and `@ApplicationModuleListener` processes in a separate transaction. Data committed by independent transactions does not automatically roll back with the test-managed transaction.

Therefore, use `andCleanup(...)` or an explicit DB cleanup strategy, and watch out for background listeners recreating rows after cleanup if the wait condition is too weak.

## 13. Using Broker Containers vs. Spring Application Events

`Scenario.publish(new OrderPaid(...))` publishes a **Spring application event inside the `ApplicationContext`**. It does not automatically act as a Kafka producer or RabbitMQ publisher.

If a module contract requires verifying **event serialization and Kafka delivery**, use a Kafka Testcontainer and real producer/consumer tests. If the contract requires verifying **routing/exchanges/queues**, use a real RabbitMQ container.

### Comparison

| Behavior to Prove | Appropriate Test Infrastructure |
| --- | --- |
| `@EventListener` received a Spring event within a module | `@ApplicationModuleTest` alone may suffice, no container needed. |
| Module persists the Spring event publication registry to a real DB | PostgreSQL (or corresponding production DB) Testcontainer. |
| Event externalization to the right Kafka topic, consumer receives payload | Kafka container + Spring Kafka client + consumer assertion. |
| RabbitMQ exchange/routing key/binding works | RabbitMQ container + client/Spring AMQP. |
| Calling carrier REST API according to contract | Mock/fake HTTP server for module tests; integration contract tests at the appropriate boundary. |

**Do not run every broker** in every module test if only a subset of tests need them. Containers are heavier than pure-code tests; place them in dedicated integration profiles/suites.

When writing tests for externalized events, Spring Modulith's `PublishedEvents` only reflects recorded Spring application events. It **does not replace** observing the broker or consumer effects.

## 14. CI: Runtime, Images, Resources, and Security

Testcontainers uses a Docker-compatible runtime. In CI, before running tests, verify:

- The runner has permission to use the container runtime and pull images;
- Java/Testcontainers versions match the Spring Boot/test starters;
- PostgreSQL image tags are pinned (e.g., `postgres:17-alpine`), never `latest`;
- Sufficient RAM/CPU/disk are available for the DB and concurrent tests;
- Registry network/rate limits will not cause frequent image pull failures;
- Container cleanup works to prevent resource leaks;
- If CI runs parallel jobs, each job's IDs/DBs/schemas do not collide.

**Security note:** granting Docker daemon/socket access to untrusted CI jobs carries security risks. Design isolated runners, grant least-privilege permissions, and never mount a production Docker socket into pipelines running unverified code.

### Stratify Tests by Layer

```text
Example quality gate
├── 1. Pure Java unit tests (fast, no Docker)
├── 2. ApplicationModules.verify() (architecture)
├── 3. Containerless @ApplicationModuleTest
├── 4. @ApplicationModuleTest + PostgreSQL Testcontainer
└── 5. Broker / full integration tests when needed
```

Layers 1–3 can run on every change, and layers 4–5 in a CI stage with a container runtime. Making stages mandatory or selective depends on project risk; **never** skip DB/broker tests in a release gate if those behaviors are core to production.

A Maven pipeline can run `./mvnw test` if all tests belong to that lifecycle, or separate integration tests using Surefire/Failsafe configured in the project. With Gradle, you can use `./gradlew test` and a separate integrationTest task. Task names must reflect the actual build configuration—do not assume the project already has an integration task.

### Balancing Speed and Reliability

- **Prefer Spring-managed containers** when the TestContext cache can be reused;
- Avoid starting multiple equivalent PostgreSQL containers for tests that can share one configuration;
- Data **must not be shared** just because the container is shared;
- Pin images and leverage CI image caches where possible;
- Use Testcontainers' readiness mechanisms instead of `Thread.sleep(...)` to wait for the DB;
- After container readiness, still use `Scenario` to **wait for async business behavior** to reach the target event/state;
- Use finite deadlines and log with correlation IDs to investigate timeouts.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Container runtime not running / access denied | Check Docker daemon / runner permissions. |
| Docker pull failure | Bad image tag, rate limit, registry/network | Pin tags, check registry and cache. |
| `NoClassDefFoundError` for `PostgreSQLContainer` | Mixing Testcontainers 1.x/2.x artifacts/imports | Inspect dependency tree, use matching package/version set. |
| `No qualifying bean of type DataSource` | Missing JDBC starter/driver or service connection config | Check dependencies and `@Import(TestConfiguration)`. |
| `Connection refused` even though container seems up | Datasource pointing to hardcoded localhost or stopped container | Use `@ServiceConnection`/dynamic URL, check lifecycle. |
| `relation "shipments" does not exist` | Migrations did not run or wrong schema | Check Flyway/Liquibase and active schema. |
| `syntax error at or near ON CONFLICT` | Test not actually connected to PostgreSQL or invalid SQL | Log datasource metadata, check image/dialect. |
| Duplicate key during suite run | Hardcoded IDs, missing cleanup, non-idempotent retries | Unique UUIDs, cleanup by ID, UPSERT/DB constraints. |
| Event test times out, DB unchanged | Listener not booted, wrong transaction, or async error | Check `@ApplicationModuleTest` scope, commits, listener logs. |
| Event test passes but DB test fails | Event arrived before listener committed | Wait for committed DB state using `andWaitForStateChange`. |
| Test passes alone but fails with other classes | Context cache pointing to a stopped JUnit container | Switch container to a Spring bean or manage lifecycle properly. |
| Tests run very slowly | Repeated container pull/start, heavy migrations, too many services | Reuse valid contexts, split test layers, optimize setup. |

### Short Runbook When a PostgreSQL Module Test Fails

1. **Did the container start?** Check Docker runtime, image, and Testcontainers logs.
2. **Is Spring using the right datasource?** Check `@ServiceConnection` or `@DynamicPropertySource`.
3. **Is the schema right?** Verify migrations and the target table/columns.
4. **Is the listener bean in the context?** `@ApplicationModuleTest` restricts module scope.
5. **Did the transaction commit?** Especially for after-commit `@ApplicationModuleListener`.
6. **Do the query and predicate match the right `orderId` and target state?** Don't wait on the wrong event type.
7. **Are cleanup and test isolation solid?** Check tests running in parallel.
8. **Is the failure in production code or infrastructure?** Read the root cause rather than blindly increasing timeouts.

## 16. Architectural Verification Must Remain Independent of Docker

A sample architectural check:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's Spring Boot application class and must be replaced with the actual class. This test verifies module structure, cyclic dependencies, API packages, and declared rules; it does **not** need PostgreSQL or Kafka.

`@ApplicationModuleTest` may trigger structural verification automatically depending on version/configuration, yet having an explicit architecture test in the quality gate remains valuable to separate structural errors from Docker environment errors.

Do not replace `ApplicationModules.verify()` with Testcontainers. Conversely, architectural verification cannot tell whether `ON CONFLICT` SQL is valid or whether a transactional listener committed; the two test types address different risks.

## 17. Checklist for Adopting Testcontainers in a Module

- [ ] Identified business risks requiring a real DB/broker engine rather than just wanting higher "integration coverage".
- [ ] `@ApplicationModuleTest` placed in the right module package with the proper bootstrap mode.
- [ ] Unrelated external dependencies mocked at the **boundary** so tests only boot needed infrastructure.
- [ ] Compatible Spring Boot / Spring Modulith / Testcontainers version set selected.
- [ ] Testcontainers 2.x uses `testcontainers-postgresql` and `org.testcontainers.postgresql.PostgreSQLContainer`.
- [ ] Docker-compatible runtime available locally and in CI.
- [ ] Container wired properly with `@ServiceConnection` or `@DynamicPropertySource`, without hardcoded host ports.
- [ ] Verified container lifecycle aligns with the Spring TestContext cache.
- [ ] Production schema migrations run inside the test container.
- [ ] Fixtures use unique IDs and are committed before async listeners need to read them.
- [ ] Verified **events** when the contract is an event, and **DB state** when the contract is committed data.
- [ ] `Scenario` uses a finite deadline and matchers/predicates scoped by correlation ID.
- [ ] Committed test data is cleaned up without deleting other tests' data.
- [ ] Tested idempotent outcomes when events may be retried/resubmitted.
- [ ] Quality gate includes `ApplicationModules.verify()` independent of container tests.
- [ ] Container images are pinned and CI has sufficient resources, permissions, and failure monitoring.

## 18. Practice Exercises

1. **Choosing test layers:** A `pricing` module computes prices from pure Java parameters. Should you start a PostgreSQL container to test the formula? Why or why not?
2. **Architecture vs. infrastructure:** Module `shipping` imports `com.acme.order.internal.OrderRepositoryImpl`. Will Testcontainers catch this boundary violation? Which check is needed?
3. **Real SQL:** A repository uses `INSERT ... ON CONFLICT` and PostgreSQL's `uuid` type. Explain why H2 might give a false signal and why a Postgres Testcontainer should be used.
4. **@ServiceConnection:** Explain the roles of `@TestConfiguration`, `@Bean`, `@ServiceConnection`, and `@Import` in a module test.
5. **Version migration:** Migrate a test from Testcontainers 1.x to 2.x. How do the PostgreSQL artifact, JUnit Jupiter artifact, and import change?
6. **Context cache:** A `static @Container` stops after test class A, yet the Spring context may be reused in test class B. What error occurs, and what is a better lifecycle solution?
7. **Events and DB:** A listener processes `OrderPaid`, upserts a shipment, and commits. Write a `Scenario.publish` using `andWaitForStateChange(...)` to wait for `READY` without `Thread.sleep`.
8. **Idempotency:** Republish `OrderPaid` with the same `orderId`. Write a test proving PostgreSQL holds exactly one shipment.
9. **Fixtures:** Why might inserting an order inside an uncommitted `@Transactional` test prevent an `@ApplicationModuleListener` from reading it?
10. **Broker:** A `PublishedEvents` test observes `ShipmentRequested`. What else is needed to prove a Kafka consumer received the message?
11. **Docker in CI:** List at least four runner requirements for running Testcontainers reliably and securely.
12. **Timeouts:** The container is "ready" yet the test still times out waiting for the shipment. Name three Spring Modulith-layer causes unrelated to container startup.
13. **Cleanup:** Two tests run in parallel against the same PostgreSQL container. Why is `deleteAll()` after each test dangerous? What is the alternative?
14. **Quality gate:** Design a pipeline with unit tests, architecture verification, containerless module tests, and PostgreSQL module tests; state the purpose of each layer.

**Hints:** (1) no, unit tests suffice; (2) `ApplicationModules.verify()`; (3) dialect/isolation/mapping; (4) Spring-managed container + connection details; (5) `testcontainers-postgresql`, `testcontainers-junit-jupiter`, new imports; (6) Spring bean container or controlled lifecycle; (7) `READY` state predicate; (8) assert count = 1; (9) another transaction cannot see uncommitted data; (10) broker test; (11) runtime/permissions/images/resources/security; (12) listener scope, commit, matcher; (13) cleanup by ID; (14) each layer catches a distinct class of defects.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap modes, and module scoping.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, event publication, and transactions.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): independent architectural verification with `ApplicationModules.verify()`.
- [Spring Boot — Testcontainers Integration](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): container beans, JUnit extension, `@ServiceConnection`, lifecycle, and caching.
- [Spring Boot — Development-time Services](https://docs.spring.io/spring-boot/reference/features/dev-services.html): `@TestConfiguration` and Spring-managed containers.
- [Testcontainers for Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): PostgreSQL container, module dependency, and JDBC.
- [Testcontainers for Java — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers` and `@Container`.
- [Testcontainers Java 2.0 Release Notes](https://github.com/testcontainers/testcontainers-java/releases/tag/2.0.0): module artifact and package renaming.
- [Spring Framework — Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): dynamic datasource configuration in tests.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring context caching and lifecycle boundaries.
