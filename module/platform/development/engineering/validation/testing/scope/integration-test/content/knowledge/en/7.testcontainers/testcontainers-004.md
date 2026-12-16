# Container Lifecycle per Test, Class, and Full Run

## 1. Why Must Container Lifecycles Be Designed Intentionally?

In integration testing, *Testcontainers* allows JUnit and Spring TestContext to use real dependencies such as PostgreSQL, Kafka, Redis, or an HTTP service running in containers. As a result, tests can catch SQL, transaction, serialization, routing, and configuration bugs that mocks cannot simulate.

However, containers take time to start and maintain state longer than a single method call. Starting a fresh PostgreSQL instance for every single test can slow the suite down considerably. Sharing PostgreSQL across multiple classes can let stale data cause subsequent tests to fail or falsely pass. Stopping a container after the first class while Spring still caches the application context can make the next class try to connect to a stopped container.

**Core question of this lesson:** should containers be created, started, and stopped at the **per-test**, **per-class**, or **per-test-run** level?

This lesson belongs to the **Testcontainers** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, aiming to teach how to use JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify real interactions across APIs, services, databases, messaging, and external dependencies while keeping the test suite stable in CI.

After studying, you will be able to:

1. Describe the exact container lifecycle when using `@Testcontainers` and `@Container` with instance or static fields.
2. Apply the shared-container pattern within a test JVM without confusing it with **reusable containers** across multiple runs.
3. Select lifecycle scopes based on test goals, startup cost, and state isolation requirements.
4. Recognize the bug where Spring TestContext cache retains URLs/ports of a stopped container.
5. Design fixtures, cleanup, transactions, and parallel execution suited to shared containers.
6. Build a strategy that can be explained and measured in CI.

## 2. How Do the Three Lifecycle Scopes Differ?

### 2.1. Per Test Method (*per-test*)

Each `@Test` method gets its own container. Testcontainers starts the container before the test and stops it afterward. This limits state interference between tests, but every test may pay the startup cost.

### 2.2. Per Class (*per-class*)

Test methods within the same class share one container. The container starts before the class's tests and stops after the class finishes. Tests still need cleanup or unique identifiers because database, topic, and cache state can persist across methods.

### 2.3. Per Full Run (*per-run / per-test-JVM*)

Test classes use **one container started once within the same JVM or class loader**. For example, a Java singleton uses `static` to start PostgreSQL and lets all integration test classes share the same JDBC URL.

It is critical to understand the word “run”: if Gradle spawns multiple test JVM forks, runs two distinct test tasks, or CI splits tests across multiple jobs, each JVM/job may get a different container. Java `static` sharing does **not** automatically cross process boundaries.

### 2.4. Comparison Table

| Criterion | Per-test | Per-class | Per-run in JVM |
| --- | --- | --- | --- |
| Start point | Before each test method | Before the class's tests | When the singleton or shared test infrastructure initializes |
| Stop point | After each test method | After all tests in the class | Via JVM/suite-wide teardown or resource reaper, depending on implementation |
| Startup cost | Highest with many tests | Once per class | Potentially lowest when shared across many classes |
| State across methods | Separated by container by default | Shared | Shared across classes |
| Data isolation | Stronger, though does not automatically isolate external services | Must establish explicit fixtures and cleanup | Must design isolation more carefully |
| Spring context cache | Complex when datasource changes every method | Risk of context outliving container | Often coordinates well with context cache if container lives long enough |
| Parallel CI | Resource-intensive, requires managing container count | Methods in the same class can contend for state | Multiple classes can contend for state and connections |
| Best suited for | Scenarios needing a completely fresh environment or destructive schema changes | Test groups sharing infrastructure with isolated fixtures | Large suites where many classes share DB/broker with clear isolation |

**No single choice fits every case.** Choose a lifecycle so real dependencies still test the target risk while state and execution cost remain controllable.

## 3. Visualizing Start and Stop Timing

~~~mermaid
sequenceDiagram
    participant J as JUnit
    participant A as Test A
    participant B as Test B
    participant C as Container

    rect rgb(241, 246, 255)
        Note over J,C: Per-test
        J->>C: Start container A
        J->>A: Run test A
        J->>C: Stop container A
        J->>C: Start container B
        J->>B: Run test B
        J->>C: Stop container B
    end
~~~

~~~mermaid
sequenceDiagram
    participant J as JUnit
    participant A as Test A
    participant B as Test B
    participant C as Container

    rect rgb(242, 250, 242)
        Note over J,C: Per-class
        J->>C: Start once before class
        J->>A: Run test A
        J->>B: Run test B
        J->>C: Stop after class
    end
~~~

~~~mermaid
sequenceDiagram
    participant J as Test JVM
    participant X as Class X
    participant Y as Class Y
    participant C as Shared container

    rect rgb(255, 250, 240)
        Note over J,C: Per-run in one JVM
        J->>C: Start once
        J->>X: Run tests in class X
        J->>Y: Run tests in class Y
        Note over C: Same DB/broker stays alive
        J->>C: Cleanup at end of managed lifecycle
    end
~~~

The diagrams illustrate logical ordering in a sequential run. If multiple classes/methods are allowed to run in parallel, they may access the same container concurrently; state isolation becomes even more critical then.

## 4. What Testcontainers JUnit 5 Actually Manages

With the **Testcontainers JUnit Jupiter extension**, two commonly used annotations are:

- `@Testcontainers` on the class to enable the extension.
- `@Container` on a field so the extension manages start/stop.

Distinguish **instance** vs. **static** fields:

~~~java
@Testcontainers
class ExampleTest {

    @Container
    PostgreSQLContainer<?> methodDatabase =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> classDependency =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);
}
~~~

- `methodDatabase` is an **instance field**: the extension manages it per test method.
- `classDependency` is a **static field**: the extension manages it per class lifecycle.

In addition, JUnit Jupiter creates a new test class instance for each test method by default. Even when customized with `@TestInstance(PER_CLASS)`, the test object may be reused, yet the Testcontainers extension's container management policy must still be clearly understood; never infer “an instance field automatically starts once for the whole class”.

A field **without** `@Container` can be started manually via `start()`. In that case, the Testcontainers JUnit extension **does not automatically manage** that field's lifecycle; the author is responsible for start timing, cleanup, and avoiding premature stops.

## 5. Approach 1 — Container per Test Method

### 5.1. JUnit 5 + PostgreSQL Example

Suppose we need to prove a unique constraint in real PostgreSQL. We create a new container for each test:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class UniqueConstraintPerMethodTest {

    @Container
    PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void rejectsDuplicatedEmail() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement()) {

            statement.execute("""
                    CREATE TABLE accounts (
                        id INTEGER PRIMARY KEY,
                        email VARCHAR(120) UNIQUE
                    )
                    """);

            statement.executeUpdate("""
                    INSERT INTO accounts(id, email)
                    VALUES (1, 'same@example.test')
                    """);

            assertThatThrownBy(() -> statement.executeUpdate("""
                    INSERT INTO accounts(id, email)
                    VALUES (2, 'same@example.test')
                    """)).isInstanceOf(SQLException.class);
        }
    }
}
~~~

Assume the project already includes JUnit 5, AssertJ, Testcontainers PostgreSQL/JUnit Jupiter, and the PostgreSQL JDBC driver; the runner has Docker or a compatible container runtime.

Here:

1. JUnit instantiates the test class.
2. The extension sees the instance `@Container` field and starts PostgreSQL before the method.
3. The test opens a real JDBC connection, creates a minimal schema, and tests the unique constraint.
4. The method finishes; the extension stops the container.
5. If the class has another test method, under JUnit's default `PER_METHOD` mode, that method gets a fresh container.

Manual table creation here illustrates lifecycle and PostgreSQL interaction. For a real application, use the product's schema/migrations whenever those are what must be verified.

### 5.2. When to Choose Per-Test?

Suitable when:

- The test alters schemas or system configs in hard-to-revert ways.
- An absolutely fresh database/topic/cache is needed for each scenario.
- Test count is small and startup cost fits within budget.
- Tests risk polluting each other's state without a reliable cleanup strategy.

On the other hand, many tests will start many instances. If containers take long to start, the suite will slow down; in parallel CI, it may exceed memory, CPU, or Docker connection limits.

### 5.3. Be Careful Combining Per-Test with Spring Boot Context

In `@SpringBootTest`, Spring TestContext creates and caches application contexts based on configuration. If each method changes the PostgreSQL URL/port while Spring keeps reusing a `DataSource` from an old context, tests may try connecting to a stopped container.

`@DynamicPropertySource` methods are typically static and register properties for the application context rather than automatically creating a brand-new context per test method. Therefore:

- Per-method containers work very conveniently with plain JDBC/client tests that do not need a long-lived context.
- If each method truly needs a different Spring context + database, you must design context lifecycle accordingly. Marking contexts dirty can cause Spring to reload repeatedly, driving up cost.
- In large Spring Boot applications, using **per-class or per-run containers with isolated data** is usually easier to maintain than per-method containers.

Do not apply per-method mechanically just to avoid writing cleanup.

## 6. Approach 2 — Container per Test Class

### 6.1. Static Container Example

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class SharedInOneClassPostgresTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void canExecuteFirstQuery() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 1")) {
            assertThat(result.next()).isTrue();
            assertThat(result.getInt(1)).isEqualTo(1);
        }
    }

    @Test
    void canExecuteSecondQueryOnSameContainer() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 2")) {
            assertThat(result.next()).isTrue();
            assertThat(result.getInt(1)).isEqualTo(2);
        }
    }
}
~~~

Lifecycle:

- Before running methods in `SharedInOneClassPostgresTest`, the extension starts `postgres`.
- Both tests use the same database server and same default database.
- After the class finishes, the extension stops `postgres`.

**Note:** separate JDBC connections do not make default data independent. If the first method inserts a row, the second method can see that row without proper rollback/cleanup/isolation.

### 6.2. Spring Boot + Testcontainers Example for One Class

A common configuration for verifying API → service → database:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class PlaceOrderWithClassScopedDatabaseTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndPersistsIt() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {
                              "clientOrderId": "%s",
                              "sku": "BOOK-001",
                              "quantity": 1
                            }
                            """.formatted(clientOrderId)))
                .andExpect(status().isCreated());

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class,
                clientOrderId);

        assertThat(count).isEqualTo(1);
    }
}
~~~

This is an illustrative application example: `POST /api/orders`, the `orders` table, and corresponding migrations must exist; Spring Boot must have required dependencies configured. `MockMvc` covers Spring MVC without a real HTTP socket. If the target risk requires HTTP networking checks, switch to a random-port web environment and a real HTTP client.

### 6.3. Advantages of Per-Class

- One infrastructure startup for multiple related test methods.
- Easy to design fixtures used within a functional group.
- Can combine a stable Spring test context and datasource within **class scope**.
- Failures are localized to a clearly bounded class, such as `OrderPersistenceIntegrationTest` or `PaymentConsumerIntegrationTest`.

The downside is shared state. If one method cleans up by truncating the whole table while another method in the same class runs in parallel, tests can fail unpredictably. Choose isolation/parallel settings accordingly.

## 7. Major Pitfall: Spring Context Cache Outlives a Class-Scoped Container

Spring TestContext can keep an application context in cache to reuse across multiple test classes when their configurations are compatible. That usually speeds up tests, but it can conflict with class-scoped container lifecycles.

Consider the scenario:

1. Class A uses a static `@Container` PostgreSQL instance, with URL supplied by `@DynamicPropertySource`.
2. Spring initializes a `DataSource` inside the context for Class A.
3. The JUnit extension stops PostgreSQL when Class A finishes.
4. Class B has a sufficiently compatible configuration that Spring reuses the cached context holding the old `DataSource`.
5. Class B queries the DB and encounters connection refused or an invalid port.

~~~mermaid
sequenceDiagram
    participant A as Test class A
    participant TC as JUnit Testcontainers extension
    participant SC as Spring context cache
    participant DB as PostgreSQL container
    participant B as Test class B

    TC->>DB: Start for A
    A->>SC: Create/cache ApplicationContext
    SC->>DB: DataSource points to DB
    A-->>TC: All tests completed
    TC->>DB: Stop after class A
    B->>SC: Reuse compatible context
    B->>DB: Query using cached DataSource
    DB--xB: Connection refused: DB stopped
~~~

This is a **risk depending on context cache settings and specific test lifecycles**, not something every suite using static `@Container` hits. Still, when encountering “Class B passes alone, fails when running the full suite,” this is a prime cause to inspect.

### 7.1. How to Handle It

- **Best fit when sharing contexts across multiple classes:** use a container that lives long enough, such as a per-JVM singleton, or a container managed by Spring with the same lifecycle as the context.
- **If per-class containers are genuinely needed:** ensure matching contexts are recreated or evicted when the container stops; `@DirtiesContext` can be used deliberately, accepting context reload cost.
- **Do not blindly put a static `@Container` in a base class for multiple subclasses:** the Testcontainers extension may start/stop per class while the Spring cache follows a different lifecycle.
- **Do not hardcode URLs/ports:** use `getJdbcUrl()` or mapped ports supplied by Testcontainers.

The core rule is that **a dependency's lifecycle must span the lifecycle of the clients/contexts using that dependency**.

## 8. Approach 3 — One Container Shared Across the Entire Test JVM Run

### 8.1. Start-Once Singleton Pattern

When multiple test classes need the same PostgreSQL instance and want Spring context caching to work reliably, you can create a shared JVM-level helper.

~~~java
package com.example.shop.testinfra;

import org.testcontainers.containers.PostgreSQLContainer;

public final class SuitePostgres {

    public static final PostgreSQLContainer<?> INSTANCE =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        INSTANCE.start();
    }

    private SuitePostgres() {
    }
}
~~~

Differences from the per-class example:

- Do not put `@Container` on this singleton.
- Do not use `@Testcontainers` to let the extension stop the singleton after one class.
- The `static` initializer runs when the class is initialized in the class loader; test classes referencing the same field in the JVM use the same container.
- The container is not stopped by the JUnit extension after each class. Proper suite/process-level teardown policy is required; by default Testcontainers usually has a resource reaper mechanism to clean up resources when the JVM exits if enabled and functioning.

**Do not** call `INSTANCE.stop()` in `@AfterAll` of one class if other classes still need the container. Otherwise the singleton reference remains while the container is stopped.

### 8.2. Sharing Connection Properties with Spring

~~~java
package com.example.shop.testinfra;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

public abstract class PostgresSuiteBase {

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        var container = SuitePostgres.INSTANCE;

        registry.add("spring.datasource.url", container::getJdbcUrl);
        registry.add("spring.datasource.username", container::getUsername);
        registry.add("spring.datasource.password", container::getPassword);
    }
}
~~~

Test classes extend the base:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PlaceOrderIntegrationTest extends PostgresSuiteBase {

    @Test
    void persistsOrderAndOutbox() {
        // Dedicated fixture, call API/service and assert data by test ID.
    }
}

@SpringBootTest
class FindOrderIntegrationTest extends PostgresSuiteBase {

    @Test
    void readsPersistedOrder() {
        // Dedicated fixture; do not rely on data from the class above.
    }
}
~~~

Note several points:

- A static `@DynamicPropertySource` in the base class can be applied by Spring TestContext to subclasses.
- When `SuitePostgres.INSTANCE` is accessed, the JVM guarantees class initialization before use; the container starts in the static initializer.
- Classes still require Spring configuration, datasource/JPA/JDBC dependencies, and the appropriate application beans.
- Two classes can still create **two different application contexts** if their annotations/configs differ. The container remains shared within one JVM.
- When the same Spring context is cached and reused, the per-JVM container stays alive, avoiding URLs pointing to an instance stopped after a prior class.
- Cases differing in active profiles, schemas, or properties may require separate contexts; a singleton container does not mean every test must share beans/configs.

This pattern suits suites where multiple classes verify API → service → PostgreSQL or repository → real database.

### 8.3. “One Run” Does Not Mean One Container Everywhere

In Gradle, picture this:

~~~text
Gradle build
├── test task → Test JVM #1
│   └── SuitePostgres.INSTANCE (container A)
├── integrationTest task → Test JVM #2
│   └── SuitePostgres.INSTANCE (container B)
└── integrationTest fork #2 → Test JVM #3
    └── SuitePostgres.INSTANCE (container C)
~~~

The following cases do not automatically share the same singleton:

- Running `./gradlew test` and `./gradlew integrationTest` as two separate processes.
- Setting `maxParallelForks > 1`, causing Gradle to use multiple worker JVMs.
- Setting `forkEvery`, causing Gradle to spawn a new JVM after a certain number of classes.
- Two CI jobs on two different runners/machines.
- Creating multiple independent class loaders where each loads its own singleton.

Trying to force container sharing across multiple processes requires a different resource/endpoint/cleanup coordination mechanism and increases state and network-access risks. Static singletons do not solve that problem.

## 9. Per-Run Singleton Differs from Testcontainers Reusable Containers

Two concepts that are easily confused:

### 9.1. Per-JVM Singleton

- One container is started once inside the test JVM.
- Shared across multiple classes within that JVM.
- When the JVM exits, resources are usually cleaned up by the Testcontainers resource reaper if enabled and working.
- Subsequent JVM runs have **no guarantee** of reusing the old container.

### 9.2. Reusable Containers Across Multiple Runs

Testcontainers has a container reuse option intended for local development loops. Configuration can look like:

~~~java
PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
                .withReuse(true);
postgres.start();
~~~

Reuse requires opting into reuse in the Testcontainers environment configuration. It is a special mechanism with operational limits/caveats; it should not be treated as a default replacement for repeatable test lifecycles in CI.

**Practical choice for CI:** favor containers managed per test run, with controlled data/image versions and reliable cleanup. Reusing containers across runs can retain old data, break clean-slate expectations, or hide migration bugs.

Do not mix a per-JVM singleton with `withReuse(true)` and assume “JUnit will clean up the container when tests finish.” Reuse alters cleanup expectations and must be actively managed per usage policy.

## 10. Spring Boot ServiceConnection and Spring-Managed Lifecycle

With Spring Boot versions supporting Testcontainers service connections (e.g., Spring Boot 3.1+), containers can be declared as beans in test configuration:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

In the test class:

~~~java
@SpringBootTest
@Import(PostgresTestConfig.class)
class OrderPersistenceIntegrationTest {
    // Test relies on Spring-managed connection details.
}
~~~

With this approach, Spring Boot test integration can manage the container bean alongside the application context lifecycle and supply connection details to compatible auto-configurations.

**Distinction to keep in mind:** a container lifecycle tied to a **Spring context** differs from a JUnit class lifecycle. If the context is cached for reuse, the context's container can remain alive for compatible test classes. When the context closes or is marked dirty, its resources are released according to the corresponding mechanism.

This is a worthwhile option when your project uses a Spring Boot version supporting `@ServiceConnection`. Without that feature, `@DynamicPropertySource` + per-JVM singleton is also a valid approach.

Do not have both the JUnit extension and Spring compete to manage start/stop on the same container instance unless you understand their exact interaction.

## 11. Isolating Data When Containers Are Shared

Restarting a container is not the only data isolation mechanism, and sharing a container does not mean tests must depend on each other. Separate **process lifecycle** from **business state lifecycle**.

### 11.1. Use Dedicated Fixtures and Unique Keys

For example, when multiple classes access the `orders` table:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
~~~

After calling the API, query by the unique ID:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Avoid:

~~~sql
SELECT COUNT(*) FROM orders;
~~~

Global counts can read another test's data, causing failures or false passes under parallel execution.

### 11.2. Cleanup by Ownership Scope

| State type | Typical suitable isolation | What to avoid |
| --- | --- | --- |
| PostgreSQL business rows | Unique IDs, cleanup by ID, separate schema when needed | `TRUNCATE` on a shared table while other tests run |
| PostgreSQL schema/migrations | Dedicated container or schema namespace with clear lifecycle | One test altering a schema currently used by another test |
| Kafka events | Unique keys/eventId/correlation | Asserting an arbitrary message on a shared topic |
| Kafka consumer groups | Dedicated group if tests control offsets/assignment | Sharing a group so tests steal/advance each other's offsets |
| Redis cache | Unique prefix + TTL + cleanup by prefix | `FLUSHALL` on a shared Redis instance |
| WireMock | Dedicated stub/port or controlled sequential resets | `resetAll` in one test wiping mappings of another test |
| Object storage | Dedicated bucket/prefix; cleanup by test ID | Deleting an entire shared bucket |

You can use a per-class container while each test uses unique keys and targeted cleanup. With per-run containers, you must also protect **parallel execution across classes**.

### 11.3. Contention Under Parallel Execution

When multiple test classes share the same PostgreSQL singleton:

- Do not use the same fixture ID where data can overwrite.
- Do not assume test class A runs before B.
- Do not truncate whole tables after each test if tests run concurrently.
- If a test actively modifies the database schema, give it a dedicated container or serialize that group.
- If a test checks concurrency/locking, use separate transactions and connections, synchronized deterministically rather than with arbitrary sleeps.
- With Kafka, distinguish a ready broker from a subscribed/partition-assigned consumer.

JUnit Jupiter plus the Testcontainers extension should not be assumed to automatically guarantee thread-safety for every container when parallel execution is enabled. Even if a container lives long enough, **state and test setup can still contend**.

## 12. Transaction Rollback Does Not Always Replace Cleanup

A common pattern is putting `@Transactional` on integration tests and letting Spring test transactions roll back at method end. This works in specific situations but should not be applied as a universal rule.

### 12.1. When Test Rollback Is Useful

For repository tests running inside a transaction managed by Spring TestContext, operations within that same transaction can be rolled back after the test. This keeps the database clean without manual deletes.

### 12.2. When Test Rollback Is Insufficient

- If the test calls a real HTTP server running on another thread, the test transaction does not automatically wrap the server's transaction.
- If a Kafka consumer writes to the DB on a background thread, the test transaction cannot roll back the consumer's work.
- If the test uses `MockMvc` on the same thread, service calls may join the test transaction so assertions read **uncommitted** data.
- If the goal is to verify that an outbox row and an order commit together, test rollback can distort the meaning of the evidence.
- If connections/transactions are accidentally shared in a concurrency test, test rollback does not prove real isolation.

Identify **which transaction contains the behavior under test**, then observe state through an appropriate path. When using shared containers, clean up by ID at test end or use separate schemas/databases.

### 12.3. Example of Intentional Fixture and Cleanup

A consumer test can prepare an order in `PENDING` state and publish an event:

~~~text
Given:
  Order ID = X, status PENDING, already committed in DB
  Event ID = E never processed before
When:
  Publish PaymentCaptured(eventId=E, orderId=X) to real Kafka
Then:
  Wait for order X to reach PAID within timeout
  Verify only one payment effect corresponding to E
Finally:
  Clean up only the rows/records owned by this test
~~~

Whether using per-class or per-run Kafka/PostgreSQL, the test must **own its fixtures** and verify business state rather than arbitrary row counts in the database.

## 13. Lifecycle Strategy for Multiple Dependencies

Suppose a feature needs:

- PostgreSQL to verify transactions and outbox.
- Kafka to verify publish/consume.
- Redis to verify caching.
- WireMock to simulate an HTTP shipping provider.

Do not force every test to start all dependencies.

~~~mermaid
flowchart TD
    O[Integration suite] --> P[API → PostgreSQL tests]
    O --> K[Kafka → Consumer → DB tests]
    O --> R[Redis cache tests]
    O --> H[Shipping HTTP client tests]
    P --> DB[(Shared Postgres)]
    K --> DB
    K --> BK[(Kafka)]
    R --> RC[(Redis)]
    H --> WM[WireMock]
~~~

Lifecycles can vary by dependency:

| Test group | Suggested scope | Reason |
| --- | --- | --- |
| A test making isolated schema changes | Per-test or per-class | Guarantees an isolated environment |
| Multiple repository tests in one class | Per-class | Reduces startups, cleanup per method |
| Multiple classes testing API + persistence | Per-run PostgreSQL | Aligns with Spring context cache, lowers cost |
| Multiple consumer/event classes sharing a broker | Per-run Kafka with group/topic isolation | Reduces broker startups while keeping events distinct |
| HTTP stubs with heavily varying mappings per scenario | Per-test/per-class server | Easy isolation of mappings and request journals |
| Independent Redis cache tests | Per-class/per-run Redis with unique prefixes | Keeps keys distinct, avoids `FLUSHALL` |

These choices are **starting points**, not rigid rules. For example, per-run Kafka can be risky if tests share the same consumer group and offsets. When isolation is not yet established, per-class or sequential execution may be safer.

### 13.1. Ensure Dependencies Are Ready

“Container started” does not necessarily mean schemas/topics/stub mappings are ready. With Testcontainers you can use wait strategies such as port wait, HTTP health, or container-specific startup logic. Afterward, ensure migrations, Kafka topics, and fixtures required by the test goal are prepared.

Do not use `Thread.sleep(5000)` to guess when a container will be ready. For asynchronous processing, use bounded-timeout polling to wait for business conditions.

## 14. Execution Cost: Startup, Context, and Cleanup

Total suite runtime can be estimated using the model:

\[
T_{\text{suite}} \approx T_{\text{startup}} + T_{\text{context}} + T_{\text{scenarios}} + T_{\text{cleanup}}
\]

With per-test containers across \(N\) tests, startup cost can repeat nearly \(N\) times. With per-class, startup repeats roughly once per class having containers. With per-run, startup can happen just once **per JVM** for each dependency set.

This is only an intuitive model: real costs also depend on Docker caches, CI resources, JVM fork counts, networking, migrations, context caching, and parallelism. Measure rather than assume.

### 14.1. An Illustrative Estimate

Suppose one PostgreSQL container takes an average of 4 seconds to become ready on CI, and small test assertions take 12 seconds total, excluding context and cleanup:

| Scale | PostgreSQL startups | Theoretical startup |
| --- | ---: | ---: |
| 60 per-test tests | 60 | 240 seconds |
| 10 per-class classes | 10 | 40 seconds |
| One per-run JVM | 1 | 4 seconds |

Numbers are **hypothetical for illustration**, not a Testcontainers benchmark. Lifecycle optimization can yield major gains, yet if per-run causes flakiness due to shared state, time savings do not compensate for lost reliability.

### 14.2. What to Measure?

- Actual startup count of each container type in CI.
- Container startup and readiness times.
- Number of times Spring application contexts are recreated.
- Fixture setup and cleanup duration.
- Total suite runtime and P95 in CI.
- Flaky failure rate, retries, and shared-state bugs.

A good result is **faster execution while scenarios stay independent, properly observed, and failures remain explainable**.

## 15. Gradle, JVM Forks, and CI

### 15.1. JVM Forks Affect the Definition of Per-Run

In a Gradle Java test task, a configuration like:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 1
}
~~~

keeps the test task running with at most one worker JVM at a time, though other settings or separate tasks can still spawn additional JVMs. It is not a guarantee of Java static sharing across two separate build invocations.

If you increase it:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 4
}
~~~

Gradle may distribute tests across multiple worker JVMs; static singletons are instantiated once per JVM. Consequences:

- Multiple PostgreSQL containers may be started.
- Each JVM maintains its own Spring context cache.
- Resource usage can multiply several-fold.
- If workers touch a shared external system outside containers, isolation must be designed.

Do not change `maxParallelForks` just to “run faster” without monitoring runner resources and suite stability.

### 15.2. Two Test Tasks Usually Do Not Share Singletons

In a project with:

~~~bash
./gradlew test
./gradlew integrationTest
~~~

Each task may run in its own test worker JVM; a static field in the `test` task is not the same object as the static field in `integrationTest`. Therefore, reporting “per-run container starts only once” should specify **which run, which task, and which fork**.

### 15.3. Resource Cleanup in CI

- Use Testcontainers resource management suited to the CI environment.
- Do not arbitrarily enable cross-run reuse on shared CI runners.
- Preserve container logs on test failure to distinguish startup failures from business bugs.
- Set reasonable timeouts for Docker readiness, Spring contexts, and async assertions.
- If CI prohibits the resource reaper or restricts the Docker API, configure appropriate cleanup; never assume containers always vanish immediately after each class.
- Never hardcode mapped ports; use Testcontainers APIs to obtain actual addresses.

## 16. Common Errors by Lifecycle Type

| Symptom | Common scope | Possible cause | How to inspect/fix |
| --- | --- | --- | --- |
| Individual test passes, full suite fails with connection refused | Per-class + Spring cache | Context holds DataSource to stopped container | Check context reuse, switch to per-run or align lifecycles |
| Suite is slow even though each test is short | Per-test | Repeated Docker/container/context startups | Measure startup, group per-class, consider per-run |
| Test B passes thanks to Test A's data | Per-class/per-run | Shared fixture/state | Unique IDs, scoped cleanup, assert by ID |
| Parallel tests lose tables | Per-run | One test runs migration/drop/truncate affecting others | Separate schemas/containers or serialize tests |
| Kafka consumer test is flaky | Per-class/per-run broker | Consumer not yet assigned, shared offsets/groups | Readiness, group isolation, poll business state |
| Port conflict across multiple JVMs | Any scope | Hardcoded host port | Use Testcontainers-assigned mapped ports |
| Container starts more times than expected | Per-run with multiple forks | Static singleton is per-JVM | Check `maxParallelForks`, tasks, class loaders |
| Docker images/state persist across builds | Reuse | Reusable container or uncleaned runner | Inspect reuse config, teardown/cleanup |
| End-of-test cleanup breaks another test | Per-run/per-class | Global truncate/reset while running in parallel | Clean up by test ID or isolate environments |
| Test reads uncommitted data and concludes persistence works | Any | Test-managed transaction on same thread | Observe after commit via an independent path |

### 16.1. Diagnosing Context Cache Mismatches

When suspecting a stale datasource:

1. Record the JDBC URL/mapped port when the container starts.
2. Check where the extension stops the container per test/class.
3. Check whether Spring TestContext cache reuses the context.
4. Verify which address the `DataSource` points to at failure time.
5. Align container and context lifecycles instead of increasing sleeps.

Do not try to fix a “container stopped” error with sleep. The problem is **lifecycle**, not wait duration.

## 17. Workflow for Choosing a Lifecycle for a New Test Group

Follow these steps:

1. **Write the objective:** e.g., “Order and outbox must be saved in the same transaction.”
2. **Select real dependencies:** PostgreSQL suffices to test atomic persistence; Kafka is not needed yet.
3. **List test classes/methods:** how many tests share the same PostgreSQL instance?
4. **Determine state mutation level:** inserting order data or altering schemas/roles/configs?
5. **Evaluate Spring context:** do multiple classes share a context? Could a static container stop early?
6. **Choose scope:** per-test for completely fresh environments, per-class for small groups, per-run if many classes share and have isolation.
7. **Design fixtures/cleanup:** unique IDs, clear transaction boundaries, order-independent.
8. **Determine parallelism:** which classes/methods/tasks/JVMs may run concurrently?
9. **Add readiness:** real connections, migrations/topics/stubs prepared before scenarios.
10. **Measure in CI:** startup, context loads, runtime, and flakiness; adjust based on evidence.

### 17.1. Decision Examples for an Ordering System

| Scenario | Initial scope | Reason |
| --- | --- | --- |
| Migration tests with complex schema changes | Per-class or per-test DB | Prevents cross-impact with other migrations/tests |
| 12 API → service → PostgreSQL tests across 3 classes | Per-run PostgreSQL | Reduces startups, fits context cache, ID-scoped fixtures |
| 4 independent Kafka consumer tests | Per-class Kafka + DB or per-run with clear isolation | Balances startup and offset/state |
| 1 Redis TTL test with clock/time behavior | Per-class Redis | Few tests, dedicated keys |
| Multiple HTTP client tests with distinct WireMock mappings | Per-test/per-class stub | Easy to reset mappings within scope |
| Multi-service E2E with destructive data | Dedicated environment | Higher isolation level, do not mix into shared JVM singleton |

Start at the simplest level that meets the objective; increase sharing scope only when consumer/context state and lifecycles are well understood.

## 18. Practical Exercises

### Exercise 1 — Identify Scope

Consider two declarations:

~~~java
@Testcontainers
class A {
    @Container
    PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}

@Testcontainers
class B {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

**Question:** How do classes A and B differ in the number of times the container starts if each class has 8 test methods?

**Hint:** Under JUnit Jupiter's default `PER_METHOD`, A uses an instance container managed per method by the extension, so it can start 8 times. B uses a static field, starting once before all methods and stopping after the class. Independent classes do not automatically share the same container instance.

### Exercise 2 — Mis-Reused Spring Context

Class X uses a static `@Container` and `@DynamicPropertySource`; the Spring context is cached. After X, Testcontainers stops the DB. Class Y reuses the cached context whose DataSource points to the old DB.

**Question:** Why can Y get connection refused, and what two design options solve it?

**Hint:** The container is shorter-lived than the context. Use a per-JVM singleton living long enough for context reuse, or manage the container as a Spring bean within the same context lifecycle. If keeping per-class, ensure the old context is evicted at the right time.

### Exercise 3 — Optimize Speed While Keeping Correctness

A suite has 20 classes, each with 5 tests verifying persistence with PostgreSQL; each DB startup takes a few seconds. The team proposes a per-JVM singleton, yet tests currently clean up with `TRUNCATE orders` in `@AfterEach`.

**Question:** Before switching to per-run, what must be fixed?

**Hint:** Switch to ID-scoped fixtures and ownership-based cleanup, or separate schemas/databases; avoid global truncation when classes run in parallel. Verify transaction commits and async handling. Then re-measure runtime/flakiness in CI.

### Exercise 4 — Singleton Yet CI Still Starts Multiple Containers

The team uses `SuitePostgres.INSTANCE`, yet running with `maxParallelForks = 4` reveals four PostgreSQL containers.

**Question:** Is this necessarily a Testcontainers bug?

**Hint:** No. Java static fields belong to one JVM/class loader; multiple test worker JVMs create multiple singletons. Check forks/tasks before changing code, then consider parallelism limits, CI resources, or alternative strategies.

### Exercise 5 — Distinguish State and Lifecycle

Two consumer test classes share a per-run Kafka broker. The first tests `PaymentCaptured`, the second tests `PaymentCancelled`. Both use the same topic and consumer group named `integration-test`.

**Question:** Why can tests still be flaky even though the broker never restarts?

**Hint:** Messages and consumer offsets/group assignments are shared state. Use unique event/correlation IDs and separate consumer groups or topics when needed, control fixtures, and verify consumer readiness. A long-lived container only addresses process lifecycle.

## 19. Checklist Before Finalizing a Container Lifecycle

- [ ] Know who manages the container: JUnit extension, Spring context, or manual start code.
- [ ] Know the scope: test method, class, JVM/class loader, or cross-run reusable container.
- [ ] Do not confuse a static `@Container` field with an extension-unmanaged singleton.
- [ ] Containers outlive every client/DataSource/application context using them.
- [ ] With Spring context caching, do not reuse connection settings pointing to stopped containers.
- [ ] Tests start only dependencies genuinely relevant to the boundary under test.
- [ ] Fixtures have unique IDs and do not depend on results from other tests.
- [ ] Cleanup does not delete state belonging to parallel tests.
- [ ] Test transaction rollbacks are not misused to claim data was committed.
- [ ] Kafka groups/topics/offsets, Redis keys, and WireMock mappings are isolated when shared.
- [ ] Startup and readiness have bounded timeouts; host/port values are retrieved dynamically.
- [ ] JVM forks, test tasks, and CI jobs are accounted for in container start counts.
- [ ] Distinguished per-run singletons from experimental reusable containers.
- [ ] Startup times, context reloads, runtime, and flakiness are measured in CI.
- [ ] On test failure, logs are sufficient to distinguish Docker, Spring context, readiness, and business errors.

## 20. Conclusion

**Container lifecycle is a trade-off between startup time, data isolation, and compatibility with the clients/contexts using the container.**

- **Per-test:** strong process/state isolation, but high startup cost; suited for scenarios needing fresh infrastructure.
- **Per-class:** starts once for a test group; requires state cleanup between methods and attention to context caching.
- **Per-run in JVM:** reduces startups for large suites and often pairs well with Spring context caching, but demands clear strategies for fixtures, transactions, namespaces, and parallelism.

With JUnit, Spring TestContext, and Testcontainers, select scopes based on **the integration boundary you need to protect**, not out of habit with annotations. When containers live long enough, data is isolated, and readiness is explicit, integration test suites achieve both reasonable speed and strong CI reliability.
