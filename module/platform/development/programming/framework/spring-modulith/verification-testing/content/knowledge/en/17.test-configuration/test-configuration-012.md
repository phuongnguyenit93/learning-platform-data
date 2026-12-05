# Cleaning Up Resources from Test Configuration

In an `@ApplicationModuleTest`, test-only beans can create **dynamic-port HTTP servers, PostgreSQL containers, thread pools, temporary files, or event-state recorders**. Finishing a test does not automatically mean those resources have been closed. If a server stops too early while Spring TestContext still caches the `ApplicationContext`, the next test may use a client pointing at a port that is no longer listening. Conversely, keeping resources alive forever without cleaning up data causes tests to interfere with one another.

This is the **"Cleaning Up Resources from Test Configuration"** lesson in the **Test configuration** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The learning goal is verifying **who owns a resource, when it must stop, and which data must be cleared per test case**, rather than slapping `@AfterEach` or `@DirtiesContext` everywhere mechanically. These techniques keep `@ApplicationModuleTest`, event/database/integration tests, and CI quality gates stable; `ApplicationModules.verify()` remains an independent architectural check.

## 1. Identify Owner and Cleanup Timing Before Writing Tests

Test resources have **two different lifecycle styles**: *infrastructure* outliving individual test methods, and *fixture state* belonging to a single scenario. Mixing the two causes cleanup to break subsequent tests.

| Resource | Who creates and owns it? | When to clean up? | How to do it |
| --- | --- | --- | --- |
| `MockWebServer` declared as `@Bean` in `@TestConfiguration` | Spring `ApplicationContext` | **When the context closes** | `@Bean(destroyMethod = "shutdown")` |
| Test-only `ExecutorService` as a Spring bean | Spring context | When context closes, awaiting/canceling tasks properly | Bean `close()`/`@PreDestroy` |
| `@Container static` in JUnit Testcontainers | JUnit Testcontainers extension | **End of test class** | Extension starts/stops automatically |
| `PostgreSQLContainer` managed by Spring Boot as a bean | Spring Boot test context | When the context closes | `@Bean` + `@ServiceConnection` |
| HTTP requests/responses sitting in a server's queue | Individual test method | Before/after each test method | Consume requests; reset stubs/journals |
| Mockito stubs / mutable fakes | Test method / Spring TestContext | Between test methods | Appropriate Mockito reset, `@BeforeEach` |
| Database rows **actually committed** by a test | Test case/integration suite | After asserting commit/events | Cleanup SQL or dedicated schema/database |
| Data created by `Scenario.stimulate(...)` | Scenario stimulus with its own transaction | After Scenario, even if assertions fail | `andCleanup(...)` |
| Temporary files/directories | JUnit/test code | After test | `@TempDir` or `try/finally` |

Crucial distinction: **the Spring context does not close after each `@Test`**. Spring TestContext caches contexts so tests with matching configurations reuse them. Only when a context is evicted from cache, marked `@DirtiesContext`, or the JVM shuts down does Spring invoke bean destruction callbacks. By contrast, `@AfterEach` runs after **every method**. <https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html>

```mermaid
flowchart TB
    BOOT["Spring creates ApplicationContext"]
    SERVER["@TestConfiguration creates MockWebServer bean"]
    TEST1["Test 1: enqueue / request / assert"]
    CLEAN1["Clean queue + test 1 fixture"]
    TEST2["Test 2: enqueue / request / assert"]
    CLEAN2["Clean queue + test 2 fixture"]
    CLOSE["ApplicationContext closes"]
    STOP["destroyMethod shuts down server"]
    BOOT --> SERVER --> TEST1 --> CLEAN1 --> TEST2 --> CLEAN2 --> CLOSE --> STOP
```

**Practical rule:** whichever mechanism **initializes** a resource is **responsible for closing** it. Never let JUnit `@AfterAll` shut down a server owned by a Spring bean, and never expect `@AfterEach` to delete rows committed by an asynchronous callback it did not wait to finish.

## 2. Cleaning Up a Mock HTTP Server via @TestConfiguration

Suppose the `orders` module has a port calling a shipping system. This is a compact example verifying **test server lifecycle**, without repeating the entire HTTP client contract.

### 2.1. Code under test

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

```java
// src/main/java/com/acme/shop/orders/ShipmentStatus.java
package com.acme.shop.orders;

public interface ShipmentStatus {
    String lookup(String orderId);
}
```

```java
// src/main/java/com/acme/shop/orders/internal/HttpShipmentStatus.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.ShipmentStatus;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class HttpShipmentStatus implements ShipmentStatus {

    private final RestClient client;

    HttpShipmentStatus(
            RestClient.Builder builder,
            @Value("${shipping.gateway.base-url}") String baseUrl
    ) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    @Override
    public String lookup(String orderId) {
        ShipmentResponse response = client.get()
                .uri("/shipments/{orderId}", orderId)
                .retrieve()
                .body(ShipmentResponse.class);

        if (response == null) {
            throw new IllegalStateException("Empty shipping response");
        }
        return response.state();
    }

    public record ShipmentResponse(String state) {
    }
}
```

`HttpShipmentStatus` is a **real bean of the `orders` module**. The external server sits outside the application module and will be replaced by a test-only `MockWebServer`.

### 2.2. Bean with symmetric start and shutdown

```java
// src/test/java/com/acme/shop/orders/ShipmentResourceLifecycleTest.java
package com.acme.shop.orders;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistrar;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@Import(ShipmentResourceLifecycleTest.StubInfrastructure.class)
class ShipmentResourceLifecycleTest {

    @Autowired
    ShipmentStatus shipments;

    @Autowired
    MockWebServer shippingServer;

    @TestConfiguration(proxyBeanMethods = false)
    static class StubInfrastructure {

        @Bean(initMethod = "start", destroyMethod = "shutdown")
        MockWebServer shippingServer() {
            return new MockWebServer();
        }

        @Bean
        DynamicPropertyRegistrar shippingUrl(
                MockWebServer shippingServer) {
            return registry -> registry.add(
                    "shipping.gateway.base-url",
                    () -> shippingServer.url("/").toString());
        }
    }

    @Test
    void usesRealClientAgainstTestServer() throws Exception {
        shippingServer.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"state":"DISPATCHED"}
                        """));

        assertThat(shipments.lookup("ORD-12"))
                .isEqualTo("DISPATCHED");

        RecordedRequest request =
                shippingServer.takeRequest(2, TimeUnit.SECONDS);
        assertThat(request).isNotNull();
        assertThat(request.getPath())
                .isEqualTo("/shipments/ORD-12");
    }
}
```

The example assumes Java 17+, Spring Boot with `RestClient.Builder`/Jackson, Spring Framework **6.2+** (for `DynamicPropertyRegistrar`), Spring Modulith test starter, and OkHttp MockWebServer 4.x on the test classpath.

**What matters here is not JSON**, but ordering and ownership:

1. Spring instantiates `StubInfrastructure` in the test context bootstrapped by `@ApplicationModuleTest`.
2. The `MockWebServer` bean is created; Spring invokes `start()` via `initMethod`.
3. The `DynamicPropertyRegistrar` bean receives the started server and registers a supplier returning the dynamic `base-url`.
4. When `HttpShipmentStatus` is instantiated, `@Value` gets the URL of **the running server**.
5. After the test method, the request has been drained from the queue, while **the server stays running** so the cached context remains reusable.
6. When the context closes, Spring calls `shutdown()` via `destroyMethod`.

**Do not add `@AfterEach void stop() { shippingServer.shutdown(); }`** to this class: it stops the server at the end of the method while `RestClient` and the Spring context may still be reused.

### 2.3. Why declare destroyMethod explicitly?

Spring can infer `close()` or `shutdown()` methods on a singleton `@Bean` and register automatic callbacks, yet explicitly writing `destroyMethod="shutdown"` on an external server shows readers **who will close the socket**. `@TestConfiguration` only scopes beans to the test context; **it does not guarantee arbitrary test objects auto-close if you `new` them outside the container**.

Never set `destroyMethod=""` to skip shutting down a server owned by the Spring context; that easily leaks sockets and threads.

## 3. Verifying Destroy Callbacks and Properly Understanding @DirtiesContext

You cannot test `shutdown()` *after every method* if the server belongs to a cached Spring context. To prove Spring actually invokes cleanup, write a **standalone lifecycle test** that owns closing **the context it created itself**:

```java
// Small test of the bean destruction mechanism; not an @ApplicationModuleTest.
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

import static org.assertj.core.api.Assertions.assertThat;

class BeanCleanupContractTest {

    @Test
    void invokesCloseWhenContextCloses() {
        AtomicInteger closes = new AtomicInteger();

        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext()) {
            context.registerBean(
                    TrackedResource.class,
                    () -> new TrackedResource(closes),
                    definition -> definition.setDestroyMethodName("close")
            );
            context.refresh();
            assertThat(context.getBean(TrackedResource.class))
                    .isNotNull();
            assertThat(closes.get()).isZero();
        }

        assertThat(closes.get()).isEqualTo(1);
    }

    static final class TrackedResource implements AutoCloseable {

        private final AtomicInteger closeCount;

        TrackedResource(AtomicInteger closeCount) {
            this.closeCount = closeCount;
        }

        @Override
        public void close() {
            closeCount.incrementAndGet();
        }
    }
}
```

**Limitation of this check:** it proves `AnnotationConfigApplicationContext.close()` runs the configured bean destruction callback, **not** that JUnit always closes `@ApplicationModuleTest` contexts after every test. When running real module tests, closure still depends on context caching.

### When is @DirtiesContext useful?

```java
// Place only when you truly need to force context closure at the end of a test class.
@ApplicationModuleTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class IsolatedExternalResourceTest {
    // ...
}
```

`@DirtiesContext` marks the context dirty, causing Spring TestContext to **evict it from cache and close it**, forcing a fresh context bootstrap if another class needs a similar configuration. It does not replace `@BeforeEach`/`@AfterEach` for resetting data, and does not automatically clear committed database rows when the DB lives outside the context. <https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html>

Prefer **properly scoped resources** and **self-resetting fixtures**; use `@DirtiesContext` only when a test genuinely mutates configuration or singleton state that cannot be safely restored. Putting it on every module test makes CI very slow and hides state-sharing bugs.

## 4. Testcontainers: Avoid Two Mechanisms Owning the Same Container

In database/broker integration tests, the common cleanup bug is not a missing `stop()` call, but **the Spring context and the container terminating at different times**.

### 4.1. @Container static: lifecycle tied to JUnit test class

```java
@Testcontainers
@ApplicationModuleTest
class OrdersWithJUnitContainerTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This is a **configuration fragment**; it still requires imports from Testcontainers/JUnit/Spring Test, a JDBC driver, schema, and your project's beans/module dependencies. Under Testcontainers Jupiter, `static @Container` is shared across test methods yet **stopped after the test class**. It **does not** automatically bind container lifetime to the `ApplicationContext` cache. <https://java.testcontainers.org/test_framework_integration/junit_5/>

```text
Test A:
  PostgreSQL container A -> jdbc:postgresql://localhost:49160/test
  Context cached -> DataSource uses port 49160
  JUnit stops container A after class

Test B:
  Spring may reuse context A
  DataSource still uses port 49160 -> Connection refused
  Container B (if any) uses port 49187 instead
```

The risk rises when multiple test classes inherit the same `@DynamicPropertySource` or share a cache key while having differing container lifecycles. **A supplier returning a new URL does not make an already-created `DataSource` reconfigure itself.**

Three sound options:

1. Use one stable container spanning **all Spring contexts that share it**, with start/stop managed explicitly.
2. Separate contexts and apply `@DirtiesContext(classMode = AFTER_CLASS)` selectively when each class's container stops after the class, trading off bootstrap cost.
3. If supported by Spring Boot, declare the **container as a Spring bean** with `@ServiceConnection` so Spring Boot owns its lifecycle.

### 4.2. @Bean + @ServiceConnection: lifecycle tied to the Spring context

Example for Spring Boot with Testcontainers service connection integration:

```java
// Nested test configuration fragment inside a DB module test.
@TestConfiguration(proxyBeanMethods = false)
static class DatabaseTestInfrastructure {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

Place it inside an `@ApplicationModuleTest` and import the configuration where needed:

```java
@ApplicationModuleTest
@Import(OrdersDatabaseTest.DatabaseTestInfrastructure.class)
class OrdersDatabaseTest {
    // @Autowired JdbcTemplate, assertions on real data, ...
}
```

With `spring-boot-testcontainers` and compatible dependencies, **Spring Boot automatically starts and stops the `Container` bean**. While the test context stays cached, the container stays alive with the context; when the context closes, the container stops. `@ServiceConnection` supplies `JdbcConnectionDetails` to Spring Boot auto-configuration and avoids hard-coding `spring.datasource.url`. <https://docs.spring.io/spring-boot/reference/testing/testcontainers.html>

**Do not attach JUnit's `@Container` to the same Spring-managed bean or manually call `stop()` in `@AfterAll`.** That is two lifecycle managers interfering over one resource. Pick one clear owner.

### 4.3. Stopping a container does not erase all test data

A PostgreSQL container may use a configured external volume/persistent store; a broker may retain unprocessed messages, topic/group metadata, or out-of-process state. Even when a container stops, **data sent to external systems** (an insufficiently isolated mock HTTP server or a shared database) is not automatically rolled back.

Cleanup must therefore handle **both infrastructure lifetimes and fixture state**. When testing transactions/events, verify commit outcomes first and clean up afterward; never rely on "the container will eventually stop" to skip data assertions.

## 5. Cleaning Up the Database: Test Rollback Differs from Post-Commit Cleanup

A `@Transactional` test managed by Spring TestContext typically **rolls back at the end of the test**. That is handy for pure repository tests, yet does not cover every case: services using `REQUIRES_NEW`, `@Commit` tests, async callbacks, or `Scenario`s with separate transactions can leave committed data behind.

| Scenario | Does data auto-roll back with the test transaction? | Cleanup approach |
| --- | --- | --- |
| `@Test @Transactional` running SQL in the same transaction | **Usually yes** | Default rollback, though flush/verify constraints properly |
| Test **without** `@Transactional` calling a `@Transactional` service | **No**; service normally commits upon return | Delete by fixture key, `@Sql`, or separate database/schema |
| `@Commit` test or `TestTransaction.flagForCommit()` | **No** for committed changes | Clean up in an independent transaction after assertions |
| `@TransactionalEventListener(AFTER_COMMIT)` listener writing DB | Cannot assume rollback with the test | Wait for processing to finish; delete listener rows |
| `Scenario.stimulate(...)` | Stimulus runs in a new transaction, **not rolled back by outer transaction** | `Scenario.andCleanup(...)` or explicit teardown |

### Example cleanup with @Sql after the method

Suppose the `orders` table has a `fixture_key` column and `order_notifications` has a foreign key referencing `orders.id`. Each test generates keys prefixed with `TEST012-`, isolated from baseline data. You can use:

```java
// Place on the test class or specific test method needing cleanup.
@Sql(
    scripts = "classpath:/sql/cleanup-orders-test012.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
            transactionMode = SqlConfig.TransactionMode.ISOLATED)
)
@Test
void commitsAnOrderAndChecksAfterCommitDelivery() {
    // Call service, wait for listener, assert committed DB.
}
```

Script content (e.g., at `src/test/resources/sql/cleanup-orders-test012.sql`):

```sql
DELETE FROM order_notifications
 WHERE order_id IN (
     SELECT id FROM orders WHERE fixture_key LIKE 'TEST012-%'
 );

DELETE FROM orders
 WHERE fixture_key LIKE 'TEST012-%';
```

This snippet assumes the tables/columns exist, `DataSource`/`PlatformTransactionManager` are present, and `@SqlConfig`/`Sql` are imported from `org.springframework.test.context.jdbc`. `TransactionMode.ISOLATED` runs the script in a **dedicated committed transaction**, suited for cleaning up committed records; never run it carelessly against shared/production databases.

**Never wipe the entire table with `DELETE FROM orders` if tests run in parallel or the database holds fixtures from other groups.** Use **distinct fixture keys**, separate schemas, or separate containers/databases for isolation.

### Does @AfterEach run inside the test transaction?

For `@Transactional` test methods, Spring TestContext normally runs JUnit `@BeforeEach` and `@AfterEach` **inside the test-managed transaction**. If `@AfterEach` deletes data committed by a **different** transaction, those delete statements can be rolled back when the test transaction ends — leaving the rows intact. For `@Transactional` tests, `@AfterTransaction` (when appropriate) runs **after** the test transaction finishes and can inspect or clean up using an independent transaction. <https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html>

Specifically with JPA/Hibernate, if a test merely calls `save(...)` and lets the test-managed transaction roll back, some constraints and mapping listeners may not fire until `flush()`. Call `entityManager.flush()` to catch SQL/constraint errors during the test itself rather than assuming "no exception before rollback" proves the mapping is valid.

### Cleanup must run even when assertions fail

A test can throw an assertion error after the service has already committed. When using manual cleanup, put it in `try/finally` or configure `@Sql(AFTER_TEST_METHOD)`, rather than placing delete statements **at the end of the method after assertions**; if an earlier assertion fails, the deletes never execute.

## 6. Scenario: Cleaning Up Data Created by Event Transactions

Spring Modulith `Scenario` is designed for event and asynchronous state-change testing. `Scenario.publish(...)`/`stimulate(...)` starts a **new transaction callback** so events reach transactional listeners, **even when an outer test transaction exists**. Data from the stimulus **is not rolled back with the test transaction**, which is why Spring Modulith documentation provides `andCleanup(...)`. <https://docs.spring.io/spring-modulith/reference/testing.html>

Suppose the `orders` module has:

- `OrderOperations.place(String fixtureKey)` inserts an `orders` row and publishes `OrderPlaced(fixtureKey, ...)`.
- A listener updates the `order_notifications` projection after commit.
- A `JdbcTemplate` bean can query both tables to verify state.

```java
// Method fragment inside an @ApplicationModuleTest with orders and jdbc beans.
@Test
void cleansScenarioDataAfterEventProcessing(Scenario scenario) {
    String fixtureKey = "TEST012-ORDER-42";

    scenario.stimulate(() -> orders.place(fixtureKey))
            .andCleanup(() -> {
                jdbc.update(
                    "DELETE FROM order_notifications WHERE fixture_key = ?",
                    fixtureKey);
                jdbc.update(
                    "DELETE FROM orders WHERE fixture_key = ?",
                    fixtureKey);
            })
            .andWaitForStateChange(
                    () -> jdbc.queryForObject(
                            "SELECT COUNT(*) FROM order_notifications " +
                            "WHERE fixture_key = ?",
                            Long.class,
                            fixtureKey),
                    count -> count != null && count > 0
            )
            .andVerify(count -> assertThat(count).isEqualTo(1L));
}
```

This is a **JUnit test fragment**, not standalone code: it needs `Scenario`, `@Test`, AssertJ, `OrderOperations orders`, `JdbcTemplate jdbc`, schema/transaction setup, and the bootstrapped module's listener. Under `STANDALONE`, the listener must belong to **the loaded module itself** or the test must choose a broader scope; having the event class on the classpath alone does not bootstrap external consumers.

**Why `andCleanup(...)` is worth using:** the callback is registered to execute **after the Scenario completes, regardless of success or failure**. It matches data committed by both the stimulus and listeners. Delete **dependent rows first, root rows second**, or use cascades where the schema allows. Do not run cleanup too early while a listener is still writing to the DB; the wait condition must reflect the **final side effect** the test cares about.

### Do not equate "event published" with "consumer finished"

`PublishedEvents` records that the producer called `ApplicationEventPublisher.publishEvent(...)`, yet **does not prove** an asynchronous consumer updated projections or sent emails. If you use `PublishedEvents` and immediately wipe database fixtures, a still-running listener can hit `EntityNotFound` or insert rows **after cleanup**.

When cleaning up event resources:

1. Wait for the **intended business state** using `Scenario` or an await utility with timeouts.
2. Verify the outcome.
3. Clean up test-owned publication/projection rows **by ownership**.
4. Never delete another test's registry rows, and never assume broker messages vanish when a DB rolls back.

## 7. Cleaning State Between Methods: Fakes, Mocks, and Queues Do Not Vanish Automatically

A `@TestConfiguration` typically declares singleton beans. If that bean is a fake holding a request list, email history, or ID sequence, Spring **can reuse it across test methods** sharing the context. Bean `destroyMethod` runs only when the context closes — far too late to isolate data **between two methods**.

### Custom fakes must provide an explicit reset operation

Suppose the `NotificationGateway` port lies outside the module under test; a fake bean records message history:

```java
// Declarations placed inside a test class or appropriate test source file.
interface NotificationGateway {
    void send(String recipient, String message);
}

static final class RecordingNotificationGateway
        implements NotificationGateway {

    private final List<String> sent = new ArrayList<>();

    @Override
    public synchronized void send(String recipient, String message) {
        sent.add(recipient + ":" + message);
    }

    synchronized List<String> snapshot() {
        return List.copyOf(sent);
    }

    synchronized void reset() {
        sent.clear();
    }
}

@TestConfiguration(proxyBeanMethods = false)
static class NotificationFixture {

    @Bean
    RecordingNotificationGateway notificationGateway() {
        return new RecordingNotificationGateway();
    }
}
```

In the test:

```java
@Autowired
RecordingNotificationGateway notifications;

@BeforeEach
void resetNotificationHistory() {
    notifications.reset();
}

@Test
void recordsExactlyOneNotification() {
    // Call the module's real use case with the fake NotificationGateway.
    // Verify notifications.snapshot() has the exact expected message.
}
```

This is an **illustrative fragment**, needing imports for `List`, `ArrayList`, `@Bean`, `@TestConfiguration`, and JUnit; if the module already has a real `NotificationGateway` bean, you must **intentionally override** it with `@TestBean`/`@MockitoBean` or configure candidate selection rather than merely adding a second bean of the same type. In `STANDALONE` when the dependent module's interface is not bootstrapped, the fake can serve as the sole bean.

### Mock resets do not replace fake resets

Spring Framework's `@MockitoBean` includes TestContext lifecycle reset support for Mockito mocks (normally after each test method). That **does not apply** to lists inside `RecordingNotificationGateway`, mock HTTP servers, databases, or temporary files. An `@AfterEach` clearing Mockito interactions does not delete database rows either.

### Specifically for MockWebServer queues

`MockWebServer.enqueue(...)` queues responses in order; `takeRequest(...)` pulls requests from the queue. If method A enqueues two responses yet sends only one request, the extra response can be consumed by method B. An `@AfterEach` blindly calling `takeRequest(...)` to "drain cleanly" can block uselessly or consume a request an assertion needed.

Reliable approach:

- Each method **enqueues the exact number of responses** for expected requests.
- Assert **the exact number of requests**, inspecting method/path/body and leaving zero leftover responses.
- With retries or concurrent requests, use a dispatcher/WireMock request-matching stubs instead of relying on queue order.
- Never run test methods sharing a mutable fake/server queue in parallel without isolation.
- If every method truly needs a separate server, change the fixture to **per-method creation via a JUnit extension/`try-finally`** and ensure clients are also recreated per server rather than keeping a Spring singleton client bound to an old base URL.

**Per-method state reset and context-scoped server shutdown are two different operations.** Getting both right prevents test-order dependence.

## 8. Thread Pools, Temporary Files, and Global JVM Settings

Not every test resource is a database or server. A `@TestConfiguration` may create an `ExecutorService` for async events, or a bean may export files to a temporary directory.

### Stopping executors: shutdown() does not guarantee tasks finished

Calling only `executor.shutdown()` when the context closes can leave already-submitted tasks running, writing to the database **after test cleanup**, or keeping threads alive that delay JVM exit. A test-only wrapper can await termination with a bound:

```java
// Placed in test source set, using Java 17+.
final class ManagedTestExecutor implements AutoCloseable {

    private final ExecutorService executor =
            Executors.newSingleThreadExecutor();

    Future<?> submit(Runnable action) {
        return executor.submit(action);
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Register in the Spring context:

```java
@TestConfiguration(proxyBeanMethods = false)
static class AsyncFixture {

    @Bean(destroyMethod = "close")
    ManagedTestExecutor testExecutor() {
        return new ManagedTestExecutor();
    }
}
```

When a test must ensure side effects completed, wait **inside the test method itself**:

```java
Future<?> task = testExecutor.submit(
        () -> resultStore.save("TEST012-ASYNC-01"));

task.get(2, TimeUnit.SECONDS);
assertThat(resultStore.exists("TEST012-ASYNC-01")).isTrue();
```

This is a test fragment assuming `resultStore` and `testExecutor` beans exist, needing `ExecutorService`, `Executors`, `Future`, `TimeUnit`, `InterruptedException`, and JUnit/AssertJ imports. **`close()` on context shutdown cannot substitute for awaiting completion while the test is still asserting/cleaning up.**

### Temporary files/directories: prefer @TempDir

```java
@Test
void writesExportOnlyInsideTestTempDir(@TempDir Path tempDir)
        throws Exception {

    Path report = tempDir.resolve("report.json");
    Files.writeString(report, "{\"status\":\"ok\"}");

    assertThat(Files.readString(report))
            .contains("\"ok\"");
}
```

JUnit Jupiter's `@TempDir` creates and deletes temporary directories automatically via JUnit's lifecycle without manual `Files.walk(...)` cleanup. If you **inject that path into a cached singleton bean**, remember JUnit can delete the directory **after the method** while the bean retains the stale path; recreate paths/beans per matching lifecycle or pass paths per invocation instead of caching them in singletons.

### Do not leave System properties and ThreadLocals behind

A test calling `System.setProperty("shop.feature.enabled", "true")` mutates **the entire JVM**, leaking configuration into other tests. When unavoidable, restore the previous value even on exceptions:

```java
String key = "shop.feature.enabled";
String previous = System.getProperty(key);

try {
    System.setProperty(key, "true");
    // Run pure code needing this value.
} finally {
    if (previous == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, previous);
    }
}
```

Better yet, for Spring contexts use `@TestPropertySource`/profiles/`DynamicPropertySource` instead of mutating global JVM properties. `ThreadLocal`s such as MDC or security contexts must be cleared/restored by their test/framework owner; never mutate JVM-wide default timezones, locales, or static singletons hoping `@DirtiesContext` will undo them.

## 9. Verifying Cleanup in CI, Not Just Calling Teardown

Good cleanup must be **observable and verified**, not merely sprinkling `@AfterEach` for peace of mind. With `SPRING_MODULITH_VERIFICATION_TESTING`, split quality gates into **module architecture** and **runtime isolation**.

| Verification | Assertion/observation | Bug caught |
| --- | --- | --- |
| Bean destruction | Test `AnnotationConfigApplicationContext` and `closeCount = 1` | Missing `destroyMethod`/`close` registration |
| HTTP server | All responses/requests drained; ports never hard-coded | Leftover responses, test-order dependence |
| Context cache | Run **two classes** with equivalent config in one JVM; check endpoint stays alive | Server stopped per class while context remains cached |
| Testcontainers | Full suite reports zero `Connection refused` across classes | Container lifetime mismatched with DataSource/clients |
| Database | Query after cleanup finds zero test `fixture_key` rows | Lingering committed rows / rolled-back `@AfterEach` |
| Event/Scenario | After state change, cleanup removes projections and business rows properly | Async listener writing rows after teardown |
| Thread pool | Tasks awaited; executor `close` invoked; no orphan test threads | Races/hanging JVMs |
| Architecture | `ApplicationModules.verify()` | Internal API imports, dependency cycles, `allowedDependencies` violations |

An architectural test **needs no database/broker**:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

A module test can pass despite sloppy cleanup; an architecture test can pass despite container leaks. Running **both groups** is therefore essential.

### Diagnosing by symptom

| Symptom during suite run | Where to look first |
| --- | --- |
| Test passes alone, fails together with `Connection refused` | Compare `@Container` lifecycle against Spring context cache; did an endpoint stop? |
| Thread/port usage climbs as more tests run | Do beans close via `destroyMethod`? Are external resources manually `new`ed without teardown? |
| Previous test's data shows up in the next test | Does `@Transactional` truly wrap the transaction? Are there commits/`REQUIRES_NEW`/`Scenario`? |
| Consumer test flakes after cleanup | Did the async listener finish before cleanup ran? |
| `@DirtiesContext` fixes failures but suite crawls | Can singleton fakes/request journals be reset instead of rebuilding the whole context? |
| Failures happen only when running tests in parallel | Shared response queues, fixture keys, schemas, consumer groups, or mutable fakes? |

### Suggested CI quality gate

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ArchitectureVerificationTest"]
    ARCH --> A{"verify() passes?"}
    A -->|"No"| STOP["Block merge"]
    A -->|"Yes"| MOD["Module tests + @TestConfiguration"]
    MOD --> B{"Logic/events and fixture resets valid?"}
    B -->|"No"| STOP
    B -->|"Yes"| FULL["DB/HTTP/broker integration suite"]
    FULL --> C{"Commits, cleanup, lifecycles valid?"}
    C -->|"No"| STOP
    C -->|"Yes"| PASS["Quality gate PASS"]
```

In CI, run both **isolated test methods** and the **full suite in one JVM** to surface context-cache/lifecycle bugs. A test group can run in varied order or controlled parallelism to catch shared state, though never enable parallelism before fixtures are designed for it.

Wrapper commands are illustrative when the project wires integration suites into the build:

```bash
./mvnw verify
# or
./gradlew check
```

**Do not assume** these commands automatically run all integration tests: Maven Failsafe and Gradle test suites/tasks must be configured appropriately. During this STEP 4 authoring phase, **Gradle, Maven, Python, Docker, or specialized STEP 6 QA rounds are not executed**.

## 10. Practice Exercise, Answers, and Checklist

### Scenario

The `orders` module uses Spring JDBC, publishes `OrderPlaced`, and a test states:

```java
@Testcontainers
@ApplicationModuleTest
class OrdersCleanupProblemTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void createsOrder() {
        orders.place("TEST012-A");
        assertThat(jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE fixture_key = ?",
                Long.class, "TEST012-A")).isEqualTo(1L);
    }
}
```

This is a **hypothetical test fragment** assuming `OrderOperations orders` and `JdbcTemplate jdbc` are injected, with migrations for the `orders` table and corresponding imports.

### Review Questions

1. After JUnit finishes running the **test class** above, are the container and Spring `ApplicationContext` guaranteed to close together?
2. If a second test class reuses the context yet starts a new container on a different port, what causes `Connection refused`?
3. Can `@Container` be replaced by `@Bean @ServiceConnection` tied to context lifecycle? Which dependency is needed?
4. If `orders.place(...)` commits on its own, can you rely on JUnit's default rollback to remove the row?
5. Why can `@AfterEach` cleanup be ineffective when the test method is `@Transactional` yet rows were committed by another transaction?
6. In `Scenario.stimulate(...)`, why is `andCleanup(...)` needed even when the test method is `@Transactional`?
7. When a post-commit listener runs asynchronously, which condition should you await before deleting rows?
8. Should a `MockWebServer` bean created via `@Bean(initMethod="start", destroyMethod="shutdown")` be shut down in `@AfterEach`?
9. If `@TestConfiguration` creates an `ExecutorService`, does `shutdown()` prove all tasks have finished?
10. Why must `ApplicationModules.verify()` run even when every cleanup test passes?

### Answers and Explanations

1. **No.** `@Container static` is managed by JUnit per class; the Spring context can stay cached.
2. `DataSource` can hold the JDBC URL/port of the **already-stopped** container even if another test's supplier returns a new URL; the bean does not auto-refresh.
3. **Yes**, with Spring Boot/Testcontainers integration and `spring-boot-testcontainers` + appropriate drivers/connectors. Spring Boot manages starting/stopping the `Container` bean; do not also attach JUnit's `@Container` to that same bean.
4. **No.** The test has no test-level `@Transactional`; the service's transaction may have committed and requires real cleanup.
5. `@AfterEach` runs inside the test-managed transaction; cleanup deletes can roll back along with the test transaction, leaving rows committed by a separate transaction intact.
6. `Scenario` runs the stimulus in a new transaction callback to serve transactional listeners; DB changes from the stimulus are not rolled back by the outer transaction.
7. **Wait for the final side effect** (projection/status/database row or matching observable event) with a timeout, not merely for the publisher to call `publishEvent`.
8. **No.** The server belongs to the Spring context and must stay alive for test methods sharing that context; Spring calls `shutdown()` when the context closes.
9. **No.** `shutdown()` stops accepting new tasks while already-submitted tasks may still run; await completion or timeout and handle cancellation.
10. Because cleanup addresses runtime isolation; `verify()` addresses **module dependency graphs, internal APIs, and dependency limits** — two independent responsibilities.

### Pre-Merge Checklist

- [ ] Clearly identified who creates and closes each resource: Spring, JUnit, Testcontainers, or the test method.
- [ ] Test-only beans have proper `destroyMethod`/`close()`; not closed in `@AfterEach` while the context stays cached.
- [ ] JUnit `@Container` and Spring Boot `Container` beans never double-manage the same instance.
- [ ] HTTP stub response/request queues and Mockito/fake state are cleared properly between test methods.
- [ ] Committed database tests clean up by fixture key or use database/schema isolation.
- [ ] Test transaction rollbacks are distinguished from service transactions, `REQUIRES_NEW`, and `Scenario` transactions.
- [ ] Async event consumers are awaited until side effects complete before running cleanup.
- [ ] Temporary files, thread pools, System properties, and ThreadLocals do not leak across tests.
- [ ] `@DirtiesContext` is used only when the context is genuinely mutated and cannot be safely reset.
- [ ] Post-cleanup verification exists; running the full suite in one JVM has no order dependence.
- [ ] `ApplicationModules.of(...).verify()` remains a separate gate in CI.

**Key takeaway:** proper cleanup in `@TestConfiguration` is **lifecycle-based ownership management**, not adding one giant `tearDown()`. **Infrastructure beans live and die with the Spring context; per-test state resets per method; committed DB/event data requires independent cleanup**. Keeping those three boundaries crisp makes `@ApplicationModuleTest`, integration tests, and CI far more trustworthy.

### References

- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Framework — @DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html)
- [Spring Framework — @Bean lifecycle and destruction callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Framework — Transactional Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — @Sql script execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html)
- [Spring Modulith — Testing Application Modules / Scenario](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Boot — Testcontainers and @ServiceConnection](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Testcontainers for Java — JUnit Jupiter lifecycle](https://java.testcontainers.org/test_framework_integration/junit_5/)
