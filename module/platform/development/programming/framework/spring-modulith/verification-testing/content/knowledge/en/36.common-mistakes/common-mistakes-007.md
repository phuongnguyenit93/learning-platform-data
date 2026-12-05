# Not Cleaning Up Executors and Containers

A subtle mistake in Spring Modulith testing is **tests passing while resources created by the test or application remain alive**. An unclosed `ExecutorService` can keep threads running after JUnit finishes; a PostgreSQL Testcontainer without lifecycle management can continue holding Docker resources, ports, and memory. Conversely, closing a Spring-managed executor or container **mistakenly** too early will also break subsequent tests even when the business code is correct.

Within the **Common Mistakes** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, this lesson focuses on determining **who owns a resource, when it should be cleaned up, and how to verify cleanup occurred**. The JUnit 5, `@ApplicationModuleTest`, event listener, `ThreadPoolTaskExecutor`, and Testcontainers examples support the module's broader goals: preserving valid architectural boundaries, verifying events/databases reliably, and preventing regressions in CI.

## 1. Recognizing the Mistake and Its Real Impact

Symptoms typically surface when running the full suite or re-running tests repeatedly, rather than on the very first test:

| Symptom | Suspected cause | Evidence to collect |
| --- | --- | --- |
| JUnit reports all tests pass yet the JVM does not exit | Non-daemon threads from `Executors.newFixedThreadPool(...)` are still active | Thread dump showing test worker names; executor not `isTerminated()` |
| Later CI run runs out of Docker resources | Manually started container lacks `stop()`/lifecycle management | `docker ps`, container start/stop logs, resources still attached to jobs |
| First integration test passes, next class fails with `Connection refused` | Spring context caches a datasource pointing to an already-stopped container | Compare container lifecycle against the `ApplicationContext` of both classes |
| Event flow occasionally times out | Executor was shut down before async listener completed, or tasks piled up | Executor active/queue counts, exceptions, and event correlation ID |
| Fails only when running the suite in parallel | One test closes a shared resource still in use by another test | Resource owner, teardown order, and context/container sharing scope |

**A remaining thread, connection, or container is not automatically a leak.** Idle threads in a Spring-managed pool may stay alive until the application context closes; a shared container may intentionally remain up until the end of the suite. The bug is **when actual lifetime mismatches the intended owner's lifecycle**.

## 2. Identifying the Owner and Termination Timing

Before adding `shutdown()` or `stop()`, classify the resource:

| Resource | Owner | Right cleanup time |
| --- | --- | --- |
| `ExecutorService` created in `@BeforeEach` | A single test execution | `@AfterEach`, even if an assertion fails |
| Shared `ExecutorService` created in `@BeforeAll` | The entire test class | `@AfterAll` after all test tasks complete |
| `ThreadPoolTaskExecutor` declared as `@Bean` | Spring `ApplicationContext` | Spring destroys the bean when the context closes; tests only observe state |
| `@Container` on an instance field | A single test method | Managed per method by the JUnit/Testcontainers extension |
| `static @Container` with `@Testcontainers` | A single test class | Extension starts before and stops after the class |
| Singleton Testcontainer for the whole JVM | Shared integration infrastructure | Lives for the JVM/suite and relies on environment cleanup at exit |

Decision diagram:

```mermaid
flowchart TD
    A["Who creates and owns the resource?"] --> B{"Created directly by the JUnit test?"}
    B -->|Yes| C["Close in @AfterEach or @AfterAll"]
    B -->|No| D{"Managed as a Spring bean?"}
    D -->|Yes| E["Let Spring close it when the context ends"]
    D -->|No| F{"Managed by Testcontainers extension?"}
    F -->|Yes| G["Use @Testcontainers + @Container"]
    F -->|No| H["Define explicit owner, teardown, and timing"]
```

The single most important rule: **a test must never close a resource owned by a broader scope than itself**. Calling `taskExecutor.shutdown()` inside `@AfterEach` on a shared bean breaks tests reusing the context; calling `postgres.stop()` in `@AfterAll` on a suite-wide shared container cuts off every subsequent datasource.

## 3. Mistake: Creating an `ExecutorService` and Forgetting Shutdown

This test can produce a “false green”: the task finishes while two worker threads linger. Avoid this pattern:

```java
@Test
void processesEventButLeaksWorkers() throws Exception {
    ExecutorService workers = Executors.newFixedThreadPool(2);
    Future<String> result = workers.submit(() -> "OK");

    assertThat(result.get(2, TimeUnit.SECONDS)).isEqualTo("OK");
    // Wrong: missing workers.shutdown() and awaiting termination.
}
```

Fixed version with **teardown even when the test fails**, idiomatic for JUnit 5:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class TestOwnedExecutorTest {
    private ExecutorService workers;

    @BeforeEach
    void setUp() {
        workers = Executors.newFixedThreadPool(2);
    }

    @Test
    void calculatesOnWorker() throws Exception {
        var future = workers.submit(() -> 42);
        assertThat(future.get(2, TimeUnit.SECONDS)).isEqualTo(42);
    }

    @AfterEach
    void tearDown() throws InterruptedException {
        workers.shutdown(); // Do not accept new tasks.
        if (!workers.awaitTermination(3, TimeUnit.SECONDS)) {
            workers.shutdownNow(); // Request interruption of remaining tasks.
            assertThat(workers.awaitTermination(3, TimeUnit.SECONDS)).isTrue();
        }
        assertThat(workers.isTerminated()).isTrue();
    }
}
```

`shutdown()` only initiates orderly shutdown; it does **not** wait for tasks to finish. `awaitTermination()` provides a bounded timeout; `shutdownNow()` attempts to interrupt tasks, though tasks that ignore interrupts are not guaranteed to stop. If `InterruptedException` occurs, honor the test/runner interruption policy rather than swallowing it; production code must ensure cleanup even when interrupted.

If a test only uses an executor inside one short block, `try/finally` is also sensible. For an executor created once per class, move cleanup to `@AfterAll` and ensure no tests are still submitting work.

## 4. Mistake: Listener Spawns Its Own Thread Pool Instead of Using Spring

In Spring Modulith, consumers are typically triggered by events after commit. If a listener creates its own executor without clear ownership, it may outlive the context or run tasks after fixtures/databases have been torn down:

```java
// Not recommended: static pool without lifecycle management.
@Component
class RiskyListener {
    private static final ExecutorService WORKERS =
        Executors.newFixedThreadPool(4);

    @EventListener
    void on(OrderSubmitted event) {
        WORKERS.submit(() -> process(event));
    }

    private void process(OrderSubmitted event) {
        // Business processing...
    }
}
```

`@EventListener` above also loses the after-commit contract if used in the wrong place. For typical module listeners, use `@ApplicationModuleListener`, `@EnableAsync`, and **an executor bean** managed by Spring:

```java
// In the event-handling module, e.g., demo.store.inventory.
@Configuration
@EnableAsync
class InventoryAsyncConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(50);
        executor.setThreadNamePrefix("inventory-events-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

Key imports: `org.springframework.context.annotation.Configuration`, `Bean`, `org.springframework.scheduling.annotation.EnableAsync`, and `org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor`. A bean named `taskExecutor` can be selected by default by `@Async`; if the application defines multiple executors or an `AsyncConfigurer`, **verify which executor the listener actually uses**. Do not inspect an unrelated pool and conclude the listener has no pending tasks.

When the context closes, Spring invokes the executor bean's shutdown logic. `setWaitForTasksToCompleteOnShutdown(true)` allows queued tasks to finish during shutdown; `setAwaitTerminationSeconds(10)` caps the wait time. Choose an appropriate timeout and ensure listeners handle interrupts/exceptions properly; a wait timeout **does not** mean tasks definitely stopped.

## 5. Verifying the Executor Is Idle Before Ending a Test

Do not count total JVM threads and require zero: pool threads may sit **idle** while still legitimately owned by the Spring context. With `ThreadPoolTaskExecutor`, check the active task count and queue length once no business flows remain pending:

```java
// Part of @ApplicationModuleTest in the inventory package.
@Autowired
@Qualifier("taskExecutor")
ThreadPoolTaskExecutor executor;

void assertExecutorEventuallyIdle() {
    await().atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(20))
        .untilAsserted(() -> {
            assertThat(executor.getActiveCount()).isZero();
            assertThat(executor.getThreadPoolExecutor().getQueue())
                .isEmpty();
        });
}
```

This helper needs imports for `@Autowired`, `@Qualifier`, `Duration`, `ThreadPoolTaskExecutor`, `Awaitility.await`, and AssertJ. Call it **after** confirming the event flow completed; calling it too early might see a zero queue simply because the event has not been dispatched yet. Observing `active=0`/empty queue proves the pool is idle **at that moment**, not that all future tasks are safe.

If a test creates its own executor, it can assert `isTerminated()` **after teardown**. For Spring beans, leave the bean alive across tests sharing the context and let Spring destroy it. If threads appear stuck, capture a thread dump and inspect thread names (`inventory-events-...`), stack traces, and event IDs instead of merely raising timeouts.

## 6. Mistake: Starting a Testcontainer Manually Without Cleanup

A pattern lacking lifecycle management:

```java
class LeakyDatabaseIT {
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @BeforeAll
    static void start() {
        database.start();
    }

    // Missing teardown or clear long-lived ownership mechanism.
}
```

If a container serves **a single test class**, delegate start/stop to the Testcontainers JUnit Jupiter extension. Example with Spring Boot's `@ServiceConnection` support:

```java
package demo.store.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class InventoryDatabaseIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void databaseIsAvailableToThisClass() {
        assertThat(database.isRunning()).isTrue();
    }
}
```

`@Testcontainers` registers the extension, and `static @Container` starts the container once for the class and stops it after the class completes. `@ServiceConnection` requires Spring Boot service connection support and `spring-boot-testcontainers` alongside Testcontainers PostgreSQL/JUnit Jupiter dependencies. You still must configure database migrations/schema for application tests; merely having a running container does **not** prove transactions/events work.

Do not add `@AfterEach database.stop()`: other tests in the same class will lose the database. Nor should `@AfterAll` assert `isRunning() == false`, because the extension manages teardown at its own phase in the JUnit lifecycle.

## 7. Critical Trap: Mismatched Lifetimes Between Context Cache and Containers

Spring Test commonly **caches `ApplicationContext` instances across test classes** with equivalent configurations. If class A uses `static @Container` and the Testcontainers extension stops that container when A finishes, while class B reuses the same Spring context/datasource, B may attempt to connect to the port of an already-stopped container. This failure is easily mistaken for an `@ApplicationModuleTest` or database regression.

Two policies to choose from depending on actual needs:

| Policy | Approach | Required invariant |
| --- | --- | --- |
| Per-class container | `@Testcontainers` + `static @Container`; context only used within the class lifetime | Never let subsequent classes reuse a datasource pointing to the stopped container |
| Shared container for suite/JVM | Single singleton initialization, single `start()`, shared datasource config | Never annotate the singleton with `@Container` so the extension does not stop it per class; clean up at JVM/job end |

Simple singleton example for a **unified integration-test suite**, using `@DynamicPropertySource` (instead of `@ServiceConnection` in this configuration):

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

abstract class SharedPostgresTest {
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
```

Test classes extending `SharedPostgresTest` share the same container. **Do not** place `@Testcontainers`/`@Container` on `POSTGRES`, or the extension will stop it after one class; a singleton container intentionally lives until JVM exit and relies on Testcontainers/Docker cleanup when the process terminates. This design benefits context caching yet requires isolating data via unique IDs and controlled cleanup, especially under parallel execution.

Use `@DirtiesContext` only when discarding a context is truly necessary to avoid reusing a datasource across mismatched lifetimes; overusing it slows suites and masks lifecycle design flaws. Standardize on one container policy for a test group rather than mixing both styles within the same suite.

## 8. Hands-On Exercise: Event Flow Completes and Resources Remain Healthy

Suppose the `demo.store` application has two modules: `orders` emits `OrderSubmitted`, and `inventory` handles it by writing to a `reservations` table. Each `public` type goes in its own Java file; the abbreviated code below illustrates the business flow:

```java
// demo/store/orders/OrderSubmitted.java
package demo.store.orders;

import java.util.UUID;

public record OrderSubmitted(UUID orderId) {}
```

```java
// demo/store/orders/OrderService.java
package demo.store.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderService(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void submit(UUID id) {
        jdbc.update("insert into orders (id) values (?)", id);
        events.publishEvent(new OrderSubmitted(id));
    }
}
```

```java
// demo/store/inventory/ReservationListener.java
package demo.store.inventory;

import demo.store.orders.OrderSubmitted;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class ReservationListener {
    private final JdbcTemplate jdbc;

    public ReservationListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    public void on(OrderSubmitted event) {
        jdbc.update(
            "insert into reservations (order_id) values (?)",
            event.orderId()
        );
    }
}
```

The test schema is created via migrations or `schema.sql` before tests run:

```sql
create table orders (id uuid primary key);
create table reservations (order_id uuid primary key);
```

The JUnit class in `demo.store.inventory` can combine the class-scoped container from Section 6 with flow and executor checks. This example assumes `InventoryAsyncConfiguration` from Section 4 is loaded by Spring and `taskExecutor` is the listener's executor:

```java
@Test
void commitsReservationAndLeavesExecutorIdle() {
    UUID id = UUID.randomUUID();
    orderService.submit(id); // @Autowired OrderService

    await().atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(20))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject(
                "select count(*) from reservations where order_id = ?",
                Integer.class, id
            );
            assertThat(count).isEqualTo(1);
        });

    assertExecutorEventuallyIdle(); // Checked in Section 5.
}
```

Inject `OrderService` and `JdbcTemplate` via `@Autowired` into `InventoryDatabaseIT`, along with `executor` as in Section 5; import `UUID`, `Duration`, AssertJ, and Awaitility. The test **must not** carry `@Transactional` on the method/class because an uncommitted test transaction prevents the after-commit listener from running. Neither `stop()` on the container nor `shutdown()` on the executor is called inside this method: those are the responsibilities of the extension and Spring context respectively.

This flow verifies **committed state** with an independent query, then checks that the executor is idle. To prove the event itself was published, add a producer test using `PublishedEvents` in the `orders` module; to enforce architectural constraints, keep `ApplicationModules.verify()` in Section 10. Do not equate checking executor idleness with verifying business outcome accuracy.

## 9. Diagnosing Hard-to-Reproduce Failures in CI

When tests fail only in the pipeline, gather enough evidence to distinguish **true leaks**, **premature lifecycle closure**, and **legitimate background load**:

| Phenomenon | Verification step |
| --- | --- |
| JVM fails to exit after JUnit passes | Take a thread dump; locate threads from `Executors.new...`, check `isShutdown()`/`isTerminated()` on test-owned executors |
| Event task still running during test teardown | Attach correlation IDs to logs, await committed business state/completion, then await active/queue draining |
| Container still running after the suite ends | Check who owns `start()`/`stop()`, whether an extension or singleton is used, and Docker/Testcontainers cleanup status |
| `Connection refused` only in the second test class | Inspect Spring context cache and whether `static @Container` was stopped by the extension after the first class |
| Pool retains idle threads after tests | Confirm the bean still belongs to a cached Spring context; do not call it a leak while the context is cached |
| Parallel tests fail intermittently | Check whether any test shuts down/stops a resource another class is still using |

Run **two classes back-to-back and then reverse their order**, and repeat the suite within the same JVM if the harness supports it. For test-created executors, log queued task counts at shutdown; for containers, log names/IDs, start–stop timestamps, and owning test classes. Increase timeouts only after identifying the bottleneck, since waiting longer never fixes forgotten cleanup.

Avoid “fixing” cleanup by blindly killing Docker processes or calling `shutdownNow()` on every pool found: that can break other jobs and obscure the resource's true owner.

## 10. Fix Checklist and Quality Gates

Before considering the issue resolved, verify in order:

- [ ] Every created `ExecutorService` has a clear owner and teardown; `shutdown()` is paired with bounded `awaitTermination()` and handling for stuck tasks.
- [ ] Never call `shutdown()` on a Spring-managed `ThreadPoolTaskExecutor` inside `@AfterEach`; verify the observed executor is actually the one handling events.
- [ ] `@ApplicationModuleListener` runs under matching async/transaction configuration; tests await **committed results** before checking remaining tasks.
- [ ] Per-class containers use `@Testcontainers` + `@Container` without per-method `stop()`; singleton containers are not stopped mid-suite by the JUnit extension.
- [ ] Datasource/Spring context cache lifetimes align with container lifetimes; multi-class runs never point to stopped containers.
- [ ] Event tests use independent IDs and clean up data at the right time, independent of execution order or parallelism.
- [ ] In CI, capture timeouts, thread dumps on hangs, event IDs, and container start/stop logs so lifecycle bugs are traceable.

Maintain a separate architecture quality gate so cleanup work never hides module violations:

```java
package demo.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void followsModuleRules() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`StoreApplication` is the `@SpringBootApplication` class in root package `demo.store`. This boundary test can run under JUnit without starting a database or containers. In CI, run it alongside event-publication tests and `@ApplicationModuleTest` post-commit checks; add a multi-class integration job to catch **context cache – container lifecycle** mismatches whenever suites share resources.

**Completion criteria:** every executor/container has a sensible owner and cleanup point, test-owned workers prove `isTerminated()`, listeners finish before checking idleness, containers stop only when their owning scope finishes, and the entire suite passes repeat runs regardless of execution order. That way, Spring Modulith tests both protect business behavior and prevent leftover resources from breaking subsequent runs.
