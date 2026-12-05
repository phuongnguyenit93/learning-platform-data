# Cleaning Up Containers When a Test or Suite Ends

## 1. Right Resource, Right Owner, Right Moment

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, `@ApplicationModuleTest` checks can use PostgreSQL, Kafka, or RabbitMQ Testcontainers to verify module behavior alongside `ApplicationModules.verify()` to protect architectural boundaries. The lesson **"Cleaning Up Containers When a Test or Suite Ends"** focuses on a frequently overlooked part: **who is responsible for stopping and removing containers, when stopping is allowed, and which data must be cleaned up beforehand**.

**Three distinct tasks, none replacing the others:**

1. **Test data cleanup**: deleting rows, probe messages, fixtures, or publication records by test key while the dependency is **still running**.
2. **Closing clients and the Spring context**: stopping listeners, executors, connection pools, or beans using the dependency.
3. **Stopping/removing containers and Docker resources**: releasing processes, mapped ports, and networks/volumes managed by the test.

Reversing this order can trigger `Connection refused` inside `@PreDestroy` callbacks, listeners trying to write to a stopped DB, or later tests picking up stale data from earlier tests. Conversely, merely stopping containers without cleaning up fixtures between methods still causes false passes across methods sharing a container.

> **Core rule:** a test must have **one explicit lifecycle owner**. Never call `stop()` manually when the JUnit extension or Spring Boot manages that container. Never use `Thread.sleep(...)` in place of business completion, and never rely on JUnit `@Transactional` rollback to undo all `Scenario` transactions.

## 2. Decision Table: Who Stops the Container and When?

| How the Container Is Created | Who Manages the Lifecycle? | Typical Stop Time | Should You Call `stop()`? |
| --- | --- | --- | --- |
| `@Container` as an **instance field**, with `@Testcontainers` | JUnit Jupiter extension | After **each test method** | **No**, the extension stops it |
| `@Container` as a **static field**, with `@Testcontainers` | JUnit Jupiter extension | After **the last test method of the class** | **No**, the extension stops it |
| `@Bean` returning container in `@TestConfiguration` | Spring Boot / Spring `ApplicationContext` | When the corresponding context **closes** | **No**, Spring stops it |
| `new GenericContainer(...); start()` inside `try-with-resources` | `try` scope / `AutoCloseable` | When exiting scope, even on exception | **Unnecessary**, `close()` runs automatically |
| `@BeforeAll start()` and `@AfterAll stop()`, **without** `@Container` | The JUnit class itself | After the class's tests | **Yes**, in `@AfterAll` |
| Static **singleton container** started manually across classes | Singleton owner + Testcontainers/Ryuk | Typically per **JVM test run**, not per class | **Never stop in subclasses**; manage suite termination explicitly |
| `withReuse(true)` + experimental opt-in reuse | Developer / manual lifecycle | May continue running after test/JVM | **No**, if the goal is cross-run reuse |

**No `@AfterAll` automatically spans every class in a suite.** Standard `@AfterAll` belongs to *one test class*. To keep a dependency alive across multiple classes, use a container tied to the Spring context, a properly JVM-scoped singleton, or an explicit suite-level framework mechanism.

Testcontainers documentation also notes the JUnit extension is **not supported/tested for parallel execution** under that same lifecycle model. When multiple tests run concurrently against the same Docker runtime, design resource isolation rather than assuming the extension synchronizes every case.

## 3. Lifecycle Diagram and Cleanup Order

```mermaid
sequenceDiagram
    participant J as JUnit / Scenario
    participant S as Spring ApplicationContext
    participant L as Shipping listener
    participant D as PostgreSQL Testcontainer
    participant R as Docker / resource reaper

    J->>D: Start container per lifecycle owner
    D-->>S: JDBC endpoint ready
    S->>L: Bootstrap beans and migrations
    J->>L: Scenario.publish(OrderPaid)
    L->>D: INSERT shipment READY
    D-->>L: COMMIT
    J->>D: Poll until READY is observed
    J->>D: Clean up row by orderId (new transaction)
    Note over J,S: Test ends; context may remain cached
    S->>L: Stop listeners / destroy clients
    S->>D: Stop container when context closes
    R-->>D: Fallback cleanup of remaining resources if applicable
```

This diagram illustrates the **Spring-managed container case**. If the container is managed by JUnit `@Container`, stopping happens on the JUnit class/method lifecycle and can **occur before** the cached Spring context closes—precisely the bug to avoid in Spring integration tests.

**Distinguish "test ends" from "Spring context ends":** Spring TestContext can cache an `ApplicationContext` for reuse across test classes. The context may close due to `@DirtiesContext`, cache eviction, or JVM shutdown. Hence, Spring-managed containers **do not necessarily stop after each test class**.

## 4. JUnit-Managed Container: Instance Field, Stopped After Each Method

This example tests a Redis container's lifecycle via the JUnit extension. It does not start a Spring context; JUnit handles everything.

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class PerMethodRedisTests {

    @Container
    final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @Test
    void firstMethodHasRunningRedis() throws Exception {
        assertRedisReady();
    }

    @Test
    void secondMethodGetsManagedRedis() throws Exception {
        assertRedisReady();
    }

    private void assertRedisReady() throws Exception {
        assertThat(redis.isRunning()).isTrue();

        var ping = redis.execInContainer("redis-cli", "ping");
        assertThat(ping.getExitCode()).isZero();
        assertThat(ping.getStdout().trim()).isEqualTo("PONG");
    }
}
```

**What to understand:**

- `redis` is an **instance `@Container` field**, so the extension starts it before and stops it after **each test method**.
- Neither method calls `redis.start()` or `redis.stop()`.
- The test asserts the container is running **during the method** and Redis genuinely responds `PONG`, without sleeping.
- Each method gets its own container lifecycle; the trade-off is higher startup cost.

**Warning:** never add `@AfterEach void stopRedis() { redis.stop(); }`. Even though `stop()` is often idempotent in some implementations, calling stop repeatedly blurs resource ownership and can interfere with teardown diagnostics.

## 5. JUnit-Managed Container: Static Field, Stopped After the Class

With `static @Container`, the extension starts **once before the class's methods** and stops after the last method of the **class**, even when ordinary methods fail as long as JUnit completes teardown.

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class ClassScopedRedisTests {

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @Test
    void redisIsReadyForFirstTest() throws Exception {
        var result = REDIS.execInContainer("redis-cli", "ping");
        assertThat(result.getStdout().trim()).isEqualTo("PONG");
    }

    @Test
    void redisIsReadyForSecondTest() {
        assertThat(REDIS.isRunning()).isTrue();
    }
}
```

**Do not use `@AfterAll` to stop `REDIS`:** when `@Testcontainers` manages it, the extension already owns teardown. To verify whether the container was cleaned up after the class, inspect logs or Docker resources **outside the test class lifecycle**, rather than trying to connect to Redis after the extension stopped it.

### Cost and Shared State

These two methods share the **same Redis process and key space**; not stopping the container between them does not reset data. If method A writes key `shipment:A`, method B can still read it. Namespace keys per test or delete selectively, especially in parallel runs.

## 6. Manual Start: Deterministic Cleanup with `try-with-resources`

Testcontainers containers implement `AutoCloseable`, making `try-with-resources` an explicit option when not using the JUnit extension or Spring-managed beans.

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;

class ExplicitRedisLifecycleTests {

    @Test
    void stopsContainerAtEndOfScope() throws Exception {
        try (GenericContainer<?> redis =
                new GenericContainer<>(
                        DockerImageName.parse("redis:7.4-alpine"))
                        .withExposedPorts(6379)) {

            redis.start();

            var ping = redis.execInContainer("redis-cli", "ping");
            assertThat(ping.getExitCode()).isZero();
            assertThat(ping.getStdout().trim()).isEqualTo("PONG");
        } // AutoCloseable.close() stops the container.
    }
}
```

**Advantages:**

- Resource **start** and **end** appear together.
- If an assertion or inner code throws, Java still calls `close()` upon exiting the block.
- No `@Container` annotation, avoiding dual ownership.
- Ideal for test utilities, single-action tests, or cases without Spring TestContext caching.

**Limitation:** the container stops when the method exits. If a Spring `DataSource`/Kafka client in a **cached `ApplicationContext`** uses it, exiting the scope leaves the context holding a **dead** endpoint. Never choose `try-with-resources` for a dependency you want cached contexts to reuse across test classes.

### `@BeforeAll` / `@AfterAll` When Managing Manually

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;

class ManualClassLifecycleTests {

    static final GenericContainer<?> REDIS =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @BeforeAll
    static void beforeAll() {
        REDIS.start();
    }

    @AfterAll
    static void afterAll() {
        REDIS.stop();
    }

    @Test
    void queryRedisWhileRunning() throws Exception {
        var result = REDIS.execInContainer("redis-cli", "ping");
        assertThat(result.getStdout().trim()).isEqualTo("PONG");
    }
}
```

Here **the test class** is the lifecycle owner; there is no `@Testcontainers`/`@Container`. This pattern demonstrates intentional manual start/stop. A fatal error killing the process does not guarantee `@AfterAll` runs—rely on Testcontainers' resource reaper and runner cleanup as fallback.

## 7. Spring-Managed Container: Stopped When `ApplicationContext` Closes

In `@ApplicationModuleTest`, the easiest approach to control is declaring the Testcontainer as a **Spring bean**. Spring Boot orders startup/shutdown so the container starts before dependent beans and stops **after** dependent beans are destroyed.

Example using **Testcontainers Java 2.x**:

`src/test/java/com/acme/shipping/ShippingPostgresTestConfig.java`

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
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

In the test class:

```java
@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
class ShippingPersistenceTests {
    // Spring Boot manages PostgreSQLContainer alongside ApplicationContext.
}
```

The `@ApplicationModuleTest` and `@Import` imports must exist in the real class, as shown in the complete example in Section 11.

### Key Characteristics

- `@ServiceConnection` creates `ConnectionDetails` for the PostgreSQL datasource.
- `@Bean` binds container lifecycle to the **Spring `ApplicationContext`**.
- No `@Testcontainers`, `@Container`, or manual `start()/stop()` calls needed.
- The container is reused when Spring TestContext reuses the same context configuration.
- **Closing the context is the stop trigger**, not finishing each `@Test`.
- `@DirtiesContext` can close the context before the suite finishes; use sparingly.
- A Spring-managed container does not automatically reset rows between tests.

**Crucial for teardown:** when JDBC connection pools, Kafka listeners, or Spring-managed executors have destructors, Spring Boot destroys dependent beans **before stopping the container**. That is a major advantage over JUnit `@Container` when Spring caches a context.

## 8. Classic Bug: JUnit Stops the Container Before the Spring Context Closes

Consider class A:

```java
@Testcontainers
@ApplicationModuleTest
class ShippingTestA {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine");

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

`PostgreSQLContainer` uses the `org.testcontainers.postgresql` package (Testcontainers 2.x); `@DynamicPropertySource` belongs to Spring Test.

Failure sequence:

1. The JUnit extension starts `postgres` for class A.
2. Spring builds `DataSource` in `ApplicationContext` from the dynamic JDBC URL.
3. A finishes, and the JUnit extension **stops** the container.
4. Spring TestContext **keeps caching the context** containing the datasource, entity manager, and listeners.
5. Class B with an equivalent configuration gets the cached context, yet the JDBC URL points to the old mapped port → `Connection refused`.
6. Even client bean destroy callbacks during later context shutdown can fail to connect.

This **does not happen for every pair of test classes**, because Spring cache keys depend on imports, properties, bean overrides, and configuration details. Nonetheless, it is a well-known failure mode warned about by Spring Boot.

### Two Ways to Fix It

**Preferred:** move the container into `@TestConfiguration @Bean @ServiceConnection` so the context owns its lifecycle.

**When JUnit `@Container` is mandatory:** manage cache/context intentionally, e.g., `@DirtiesContext(classMode = AFTER_CLASS)` so no cached context retains a stopped container's URL. Trade-off: recreating contexts/containers takes time and can affect parallel runs.

Never add `@AfterAll void stopContainer()` to class A to fix this—the JUnit extension already stops it; what must be fixed is **the alignment between container lifecycle and context lifecycle**.

## 9. `@DirtiesContext`: Conditional Context Shutdown, Not Default DB Cleanup

`@DirtiesContext` tells Spring a cached `ApplicationContext` is "dirty" and must be **closed/evicted from cache**, so the next test with matching configuration bootstraps a fresh one.

Example of a test with a real reason to need a **fresh context** after the class:

```java
import org.springframework.test.annotation.DirtiesContext;

@ApplicationModuleTest
@Import(ShippingPostgresTestConfig.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ShippingIsolatedContextTests {
    // Mutated global singleton configuration requiring a fresh context.
}
```

When a PostgreSQL container is a Spring bean, closing the context stops the container bean, and a new context starts a fresh container afterward.

However:

- `@DirtiesContext` **does not run `DELETE FROM shipments`** on an external database.
- If the database lives inside a **reusable container** managed elsewhere, a fresh context does not guarantee a fresh DB.
- If Kafka, RabbitMQ, or Redis persists in another process, messages/offsets/keys remain.
- Putting this annotation on every test method throws away most benefits of Spring context caching.
- When test classes run in parallel sharing a context, closing the context can disrupt other tests; avoid or schedule carefully.

**Recommendation:** only use `@DirtiesContext` when **Spring state/context** is no longer safe to reuse. For committed business data, clean up by business key or provision dedicated databases/schemas.

## 10. Ryuk / Resource Reaper: The Fallback Resource Cleanup Layer

Testcontainers Java typically uses the **Ryuk resource reaper** to help reclaim Docker resources managed by a test session: containers, and depending on setup, that session's networks/volumes.

**Role of Ryuk:**

- Reduces orphan container risk when the JVM exits without calling `stop()` cleanly.
- Reclaims resources tagged to the Testcontainers session via Docker metadata/labels.
- Does not replace the test owner closing resources promptly while tests run.

**Not Ryuk's responsibility:**

- Deleting individual rows inside a PostgreSQL container **being reused** across methods;
- Cleaning Kafka consumer groups/offsets or RabbitMQ queues on an intentionally retained broker;
- Removing bind-mounted host volumes or user-created files outside Testcontainers management;
- Proving an async listener finished its transaction;
- Guaranteeing cleanup across every environment when the Docker runtime or cleanup helper is unavailable.

### When Should You Care About `TESTCONTAINERS_RYUK_DISABLED`?

Testcontainers provides the environment option:

```text
TESTCONTAINERS_RYUK_DISABLED=true
```

Disable Ryuk **only when** the environment already enforces a reliable cleanup policy and running Ryuk is disallowed/unsupported (certain CI/rootless runtimes). It is not a performance tweak to enable indiscriminately.

If Ryuk is disabled:

- Testcontainers may still attempt cleanup on normal JVM shutdown;
- A forcibly killed process or lost runner can leave resources behind;
- You need runner/job-level cleanup scoped strictly to **that session's resources** or disposable runners;
- Understand Docker permissions and CI security policies before configuring it.

**Never disable Ryuk to "fix flaky tests"** before identifying the root cause; doing so accumulates orphans. Never run blanket Docker deletion commands on a shared daemon without knowing which job owns which resources.

## 11. Stopping a Container Does Not Replace Cleaning Up Committed Data

This relates directly to Spring Modulith: `Scenario.publish(...)` triggers the stimulus in a **new transaction**; `@ApplicationModuleListener` runs after commit, asynchronously, in its own transaction. Committed listener data does not roll back automatically with a JUnit method's transaction.

**In a PostgreSQL container shared across test methods**, clean up data **before the container stops**.

### Small Domain Example

Public event from `order`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

Repository in `shipping` (migrations must create `shipments`):

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
```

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

    void saveReady(UUID orderId) {
        jdbc.update("""
                INSERT INTO shipments(order_id, status)
                VALUES (?, 'READY')
                ON CONFLICT (order_id)
                DO UPDATE SET status = EXCLUDED.status
                """, orderId);
    }

    Optional<String> statusOf(UUID orderId) {
        List<String> rows = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, rowNum) -> rs.getString(1),
                orderId);
        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

Listener with transactional semantics:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShipmentRepository repository;

    ShippingHandler(ShipmentRepository repository) {
        this.repository = repository;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        repository.saveReady(event.orderId());
    }
}
```

### `Scenario.andCleanup(...)`: Runs on Both Success and Failure

Spring Modulith's Javadoc specifies that `andCleanup(Runnable)` registers a callback running **after the Scenario finishes, regardless of whether it succeeded or failed**.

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
class ShippingCleanupModuleTests {

    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void persistsAndCleansShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() ->
                        transactions.executeWithoutResult(tx ->
                                shipments.delete(orderId)))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> shipments.statusOf(orderId),
                        state -> state.filter("READY"::equals)
                                .isPresent())
                .andVerify(state ->
                        assertThat(state).contains("READY"));

        // After the terminal operation, the cleanup callback has run.
        assertThat(shipments.statusOf(orderId)).isEmpty();
    }
}
```

**Detailed analysis:**

1. The test generates a unique `orderId`, avoiding fixed IDs across tests.
2. `Scenario.publish(...)` dispatches `OrderPaid` in an appropriate transaction.
3. `andWaitForStateChange(...)` reads from PostgreSQL until the row reaches `READY`.
4. `andCleanup(...)` deletes **that exact row** via `TransactionTemplate`.
5. The assertion after the terminal operation verifies the row was deleted in the **success path**.
6. If the terminal operation throws an assertion/timeout error, `andCleanup` is still invoked by `Scenario`. Because execution throws, the trailing assertion won't execute—so do not treat that line as proof of failure-path cleanup.

**Limitation when async tasks haven't finished:** if `Scenario` times out while the listener is still running, cleanup can run **before** the listener subsequently writes the row back. With retries/resubmissions, you need a stronger completion condition or DB/test resource isolation. "Cleanup callback ran" does not equal "no late side effects can occur."

**Setup limitation:** if an exception occurs **before `Scenario` registers cleanup**, such as during Given setup, this callback does not protect previously created resources. Use `try/finally` or `@AfterEach` appropriately for Given fixtures created outside the Scenario chain.

### Cleaning Up Multiple Tables with Foreign Keys

If the listener also inserts into `shipment_items` and `shipment_audit`, cleanup must delete in dependency order:

```java
transactions.executeWithoutResult(tx -> {
    shipmentItems.deleteByOrderId(orderId);
    shipmentAudit.deleteByOrderId(orderId);
    shipments.delete(orderId);
});
```

`shipmentItems`/`shipmentAudit` are **hypothetical project repositories**, not built-in Spring Modulith APIs. Never call `deleteAll()` on a shared container when tests can run in parallel.

## 12. Testing Cleanup on Failure: What Scope Is Actually Guaranteed?

Distinguish **three failure paths**:

| Failure Path | JUnit `@Container` / Spring Bean | `Scenario.andCleanup` | What Else Is Needed |
| --- | --- | --- | --- |
| Normal JUnit assertion failure | Framework still runs lifecycle teardown | If Scenario ran/registered, cleanup callback is invoked | Log/handle errors if cleanup itself throws |
| Async listener exception, Scenario timeout | Container **should not** stop if later cleanup/methods need it | Callback runs during Scenario finalization | Data isolation, handling late tasks and retries |
| JVM `kill -9` / sudden runner loss | Java teardown may not run | Cannot expect callbacks to run | Ryuk, runner-level cleanup / disposable runners, orphan checks |

**Never write tests that call `System.exit(...)` or kill the JVM running the test suite** just to prove Ryuk works; that breaks the test harness and can strand resources on the host. To test cleanup durability, use an isolated supervised test process and isolated Docker daemon/runner.

### Why Is `@AfterEach` Not Enough for the Whole Suite?

`@AfterEach` runs after each method in a class. If it contains:

```java
@AfterEach
void destroyPostgres() {
    postgres.stop();
}
```

while `postgres` is a `static @Container` or Spring bean, subsequent test methods or cached contexts hit connection errors. `@AfterEach` should clean up **method-scoped fixtures**, not stop a **class/context-scoped dependency**.

## 13. Singleton Container Across Classes: Do Not Stop It from a Subclass

Testcontainers describes a pattern that starts a container in a static initializer so multiple test classes share it within **a single JVM test run**.

```java
package com.acme.testinfra;

import org.testcontainers.postgresql.PostgreSQLContainer;

public abstract class SharedPostgresBase {

    protected static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:17-alpine");

    static {
        POSTGRES.start();
    }
}
```

A test class can extend `SharedPostgresBase` and register the JDBC URL via `@DynamicPropertySource`, or read `POSTGRES.getJdbcUrl()` directly in non-Spring JDBC tests.

**Avoid:**

```java
@AfterAll
static void stopSharedPostgres() {
    POSTGRES.stop(); // Wrong if other test classes still need it.
}
```

**Reason:** `@AfterAll` ends one class, not the entire suite/JVM. Stopping a singleton in one class while another still uses it causes `Connection refused` and inconsistent state.

In the singleton pattern **without `@Container`/`@Testcontainers`**, Testcontainers' resource reaper handles cleanup at JVM exit where supported. If an organization wants **explicit suite-level shutdown**, one owner truly spanning all test classes must control it—never attach `stop()` arbitrarily to the first class.

**Multi-JVM fork note:** static singletons live **per JVM**, not across OS processes. Each fork spawns its own container; Maven/Gradle fork settings directly impact container counts and CI cost.

## 14. `withReuse(true)`: Intentional Exception That Does Not Stop After Tests

Testcontainers' **Reusable Containers (Experimental)** feature keeps a container alive across multiple test executions with matching configurations.

Example for **local development**, never as a CI default:

```java
import org.testcontainers.postgresql.PostgreSQLContainer;

class LocalReusablePostgres {

    static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("local_reuse")
                    .withReuse(true);

    static {
        POSTGRES.start();
    }
}
```

Requires developer-environment opt-in, e.g.:

```text
TESTCONTAINERS_REUSE_ENABLE=true
```

or `testcontainers.reuse.enable=true` in `~/.testcontainers.properties`. Never enable it via a classpath properties file affecting the entire team.

**Per Testcontainers documentation:**

- Call `start()` manually.
- **Do not** call `stop()` directly or indirectly via `@Container`/`try-with-resources` when reuse is intended.
- Containers may stay running **after** the test/JVM exits.
- Container configurations must match for subsequent runs to reuse them.
- This feature is **experimental and unsuitable as a default in CI**.

If your real requirement is "ensure every container is cleaned up when the suite finishes," **do not enable `withReuse(true)`**. Reusable containers intentionally contradict stopping/removing at the end of a test run.

## 15. Cleaning Up Brokers and Registries: Stopping the Process Is Still Not Enough

With Kafka, RabbitMQ, or Redis, what must be cleaned **while the broker is still running** differs from PostgreSQL:

| Resource | Per-Test State | Targeted Cleanup |
| --- | --- | --- |
| PostgreSQL | `shipments`, order fixtures, publication rows | `DELETE ... WHERE order_id = ?` inside a transaction |
| Kafka | Test topics, records, consumer-group offsets, probe queues | Dedicated topic/group namespaces or correlation IDs; never delete shared topics |
| RabbitMQ | Queues, bindings, unacked/requeued messages | Dedicated queue namespaces and consumer teardown; never purge another test's queue |
| Redis | Keys, TTLs, locks, cache namespaces | Delete keys by test/suite-specific prefix |
| Spring Modulith registry | Pending/failed publications, retries | Dedicated recovery tests with managed state and lifecycle |

**A classic Kafka pitfall:** Test A uses a shared broker and deletes the `shipping.requests` topic in `@AfterEach`. Test B publishing to that topic fails randomly. If both A and B need the topic, use distinct correlation IDs; if completely isolated topology is needed, namespace topics per suite or use separate broker containers.

**A RabbitMQ pitfall:** closing a container before `@RabbitListener` finishes ack/cleanup causes client bean shutdown errors. When the broker is a Spring bean, Boot orders bean destruction; yet the test must still wait for the **contracted business/ack condition**, not rely solely on container shutdown.

**Publication registry:** event retries can recreate rows **after** cleanup if listeners are still running; stopping the DB container does not prove a workflow finished. Idempotency, recovery, and retry tests should have dedicated state isolation strategies.

## 16. Verifying a Container Actually Stopped Without Harming a Shared Daemon

There are two levels of observation:

### A. Inside the Test, While the Container Is Still in Scope

```java
assertThat(postgres.isRunning()).isTrue();
```

This assertion only makes sense **while the owner still permits the container to run**. Never call `stop()` mid-test to watch it go down while expecting other beans to keep working.

### B. Outside the Test Run, via Docker Resource Inventory

An operator can inspect leftover containers after the full suite/JVM exits:

```bash
docker container ls -a
```

**Safe verification procedure:**

1. Run tests on an **isolated** Docker runtime/CI runner or one whose job resources are clearly tracked.
2. Record test container IDs from logs/metadata during execution.
3. After the suite/JVM exits, verify **those exact IDs** are gone rather than running or exited.
4. Distinguish test containers from Ryuk/helpers/other users' containers.
5. If orphans appear, inspect JVM shutdown, Ryuk, Docker permissions, reuse settings, and killed jobs.

Never run:

```bash
# NEVER run on a shared Docker daemon:
docker system prune -a --volumes
```

That command can wipe images, volumes, and resources **not owned by your test**. Likewise, never run `docker rm -f $(docker ps -aq)` on a shared host to "clean everything up"; verify ownership/labels and scope first.

### You Don't Necessarily Have to Purge Every Pulled Image

Stopping/removing containers frees processes, ports, and container-owned resources. **Docker images** are normally cached on runners so subsequent tests start faster. You do not need to delete all images after every test run if the runner manages disk quotas normally.

Also, if a test bind-mounts a host directory or uses a named volume outside Testcontainers' management, stopping the container **does not delete that host data**. Manage those files/volumes via their own owner.

## 17. Runbook: Container Still Alive, Stopped Too Early, or Leaking State

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| Test B hits `Connection refused` after class A | `static @Container` stopped while Spring context stayed cached | Switch to Spring-managed container or manage context |
| Container still running after suite | `withReuse(true)`, singleton, Ryuk disabled, or JVM killed | Identify owner/reuse policy, check logs and resource reaper |
| Bean `@PreDestroy` fails to connect | Container stopped before client bean | Spring-managed lifecycle; do not stop prematurely |
| `No such container` during teardown | Two owners calling stop/remove on the same resource | Pick one lifecycle owner |
| Test passes alone, fails in suite | Leftover DB rows, caches/offsets, or registry state | Correlation IDs, fixture cleanup, schema/group isolation |
| JUnit test fails yet container briefly remains | Teardown/helpers still finishing or CI job still alive | Check after the entire suite/JVM exits |
| CI job times out, orphan containers remain | Runner killed, Ryuk disabled/lacking permissions | Disposable runners or safe job-scoped cleanup |
| Next test method loses DB | `@AfterEach` stopping a `static @Container` | Remove manual stop; clean up rows only |
| Every class spawns a new PostgreSQL | Different Spring cache keys, context evictions | Audit configs/imports; reduce unnecessary context fragmentation |
| Row reappears right after cleanup | Late retry/async listener | Wait for final milestone, enforce idempotency and isolation |
| `@DirtiesContext` slows down the suite | Unnecessary context/container recreation | Clean up by ID instead of rebuilding contexts |
| Docker disk fills up despite stopped containers | Images/volumes/logs outside container cleanup scope | Runner disk policy, ownership-scoped GC |

### Procedure for Triaging a Teardown Error

1. **Owner:** is the container managed by JUnit, Spring, manual lifecycle, or reusable containers?
2. **Scope:** method, class, context, JVM, or cross-run?
3. **Failure point:** inside assertion, `@AfterEach`, `@AfterAll`, context destruction, or JVM shutdown?
4. **Resource type:** container process, network/volume, DB row, Kafka offset, or singleton?
5. **Still in use?** Do Spring beans, async listeners, or other test classes still need it?
6. **Right cleanup level:** fixture deletion, context close, container stop, or CI runner disposal?
7. **Failure path:** normal exception or abrupt process termination?
8. **Verification:** query by business key before stop; inspect container ID after suite ends.

Never raise timeouts or add `Thread.sleep(...)` before answering these questions.

## 18. CI Quality Gate: Enforce Resource Cleanup Without Breaking Valid Caching

A Spring Modulith pipeline should pair **Docker-free** architecture tests with Testcontainers behavioral tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's actual Spring Boot application class.

### Recommended CI Policy

- Run container tests on **disposable runners** when possible, or runners with GC **scoped strictly to resources created by that job**.
- Do not enable experimental `withReuse(true)` by default in CI.
- Keep Ryuk enabled where the runtime supports it; if forced to disable it, substitute a **verified cleanup policy**.
- For Spring module tests using context caching, prefer containers declared as `@Bean @ServiceConnection`.
- Never place `stop()` inside `@AfterEach` for dependencies scoped to a class/context/suite.
- Have each test clean up its committed fixtures by ID; never wipe global data when tests run in parallel.
- Run migrations from a fresh database for the test group verifying clean bootstrapping.
- Never scatter `@DirtiesContext` everywhere to force fast per-method container shutdowns.
- When a suite aborts mid-run, preserve startup/teardown diagnostics and inspect orphan resources by job ID—never run `docker system prune` on a shared daemon.
- Use `ApplicationModules.verify()` to guard module boundaries; container lifecycle tests will not catch illegal `order.internal.*` imports.

### Acceptance Checklist

- [ ] Lifecycle owner identified for **every** container.
- [ ] Instance and static `@Container` used at the appropriate scope.
- [ ] No manual `stop()` calls when the JUnit extension manages the container.
- [ ] No manual `stop()` calls when the container is a Spring bean.
- [ ] `@AfterEach` never stops a shared dependency.
- [ ] Manual lifecycles use `try-with-resources` or scope-matched `@AfterAll`.
- [ ] With Spring context caching, JUnit containers never die before live beans finish.
- [ ] `@DirtiesContext` used only when the context genuinely needs rebuilding.
- [ ] DB/broker/registry cleanup runs by business ID while containers remain up.
- [ ] `Scenario.andCleanup(...)` registered for committed side effects.
- [ ] Accounted for timeouts/async retries still leaving late side effects.
- [ ] Ryuk/resource reaper behavior and Docker runner policies understood.
- [ ] Cross-run reuse disabled in CI requiring reproducible state.
- [ ] Verified exact container IDs are cleaned up after test runs.
- [ ] Never deleting Docker resources owned by other jobs/users.
- [ ] Both architecture verification and behavioral tests exist in the quality gate.

## 19. Practice Exercises

1. **Ownership:** Classify five containers by owner: instance `@Container`, static `@Container`, Spring `@Bean`, `try-with-resources`, and `withReuse(true)`.
2. **Per-method vs. per-class:** With `@Testcontainers`, how do static and instance containers differ in stop timing?
3. **Double stop:** A class uses `@Container` and `@AfterAll { postgres.stop(); }`. Why shouldn't two owners share lifecycle control?
4. **Wrong scope:** A container is shared across two test classes, yet class A calls stop in `@AfterAll`. What error can class B hit?
5. **JDBC cache:** A Spring context stays cached after a JUnit static container stops. Explain why `DataSource` does not refresh its URL automatically.
6. **Spring bean:** Write `@TestConfiguration @Bean @ServiceConnection PostgreSQLContainer` and state when Boot stops the container.
7. **try-with-resources:** Create a Redis `GenericContainer`, call `start()`, check `PING`, and ensure safe shutdown if an assertion throws.
8. **DirtiesContext:** Does this annotation delete rows in an external reusable PostgreSQL container? When is it appropriate?
9. **Commits:** Why doesn't JUnit `@Transactional` rollback delete data committed by `@ApplicationModuleListener`?
10. **Scenario cleanup:** Use `andCleanup(...)` to delete `shipments` by `orderId` and verify deletion after the terminal operation.
11. **Timeouts:** If `Scenario` times out while the listener is still running, how can cleanup race? Describe how to isolate.
12. **Broker:** Why must you not delete the suite's shared Kafka topic in `@AfterEach`?
13. **Ryuk:** What kinds of resources does Ryuk handle? Why doesn't it clean fixtures inside a still-running DB?
14. **Killed process:** When a CI runner is forcibly killed, is Java `@AfterAll` guaranteed to run? What fallback is needed?
15. **Reuse:** Why do `withReuse(true)` and "delete containers after every suite" contradict each other?
16. **Docker ownership:** Explain how to verify container IDs after a suite ends without deleting other users' containers.
17. **Parallelism:** Two tests share PostgreSQL and one method runs unconditional `DELETE FROM shipments`. Design properly scoped cleanup.
18. **Quality gate:** A suite cleans up Docker cleanly, yet `shipping` imports `com.acme.order.internal.*`. Which check must run?
19. **Context lifecycle:** Name three reasons a Spring context closes before JVM shutdown and the effect on Spring-managed containers.
20. **Failure testing:** Build a table contrasting normal teardown failures, late async retries, and JVM crashes; what can be guaranteed in each case?

**Solution hints:** (1) JUnit/Spring/manual/reuse; (2) method vs. class; (3) single owner; (4) stale endpoint; (5) pool holds old config; (6) stops on context close; (7) `AutoCloseable`; (8) no, context only; (9) separate transaction; (10) cleanup in new transaction; (11) listener recreates row; (12) shared topic; (13) Docker resources; (14) no, Ryuk/runner cleanup; (15) cross-run reuse retains containers; (16) match IDs and labels; (17) ID-scoped cleanup; (18) `ApplicationModules.verify()`; (19) `@DirtiesContext`, LRU eviction, JVM shutdown; (20) separate Java cleanup from fallback cleanup.

## References

- [Testcontainers Java — JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/): instance/static `@Container` lifecycles and parallel test caveats.
- [Testcontainers Java — Manual container lifecycle](https://java.testcontainers.org/test_framework_integration/manual_lifecycle_control/): `start()`, `stop()`, `AutoCloseable`, and the singleton container pattern.
- [Testcontainers Java — Reusable Containers (Experimental)](https://java.testcontainers.org/features/reuse/): `withReuse(true)`, local opt-in, warning against CI use.
- [Testcontainers Java — Custom configuration / Ryuk](https://java.testcontainers.org/features/configuration/): resource reaper and `TESTCONTAINERS_RYUK_DISABLED`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): Spring container beans, `@ServiceConnection`, lifecycle, and bugs when context caches outlive JUnit containers.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): cache keys, evictions, shutdown hooks.
- [Spring Framework — @DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html): closing contexts and evicting from cache.
- [Spring Framework — Parallel Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/parallel-test-execution.html): limitations when tests share contexts or external resources.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, new transactions, `andCleanup(...)`.
- [Spring Modulith — Scenario.When Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.When.html): `andCleanup(Runnable)` contract on success or failure.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and quality gates.
