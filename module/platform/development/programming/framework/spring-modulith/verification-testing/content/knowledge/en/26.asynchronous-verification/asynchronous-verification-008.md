# Ensuring Executors Are Cleaned Up After Tests

> **Chapter:** Async verification  
> **Curriculum:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Goal:** Control executor lifecycles when testing Spring Modulith applications: know when tasks finish, when pools are allowed to close, how to await bounded termination, and how to keep event, transaction, database, module-boundary, and CI verifications trustworthy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **task completed**, **executor idle**, **executor shut down**, **executor terminated**, and **Spring ApplicationContext closed**.
2. Determine executor ownership: created by a single test, created by a test suite/context, or managed by the Spring application.
3. Write cleanup for `ExecutorService` using `shutdown()`, `awaitTermination(...)`, `shutdownNow()`, and bounded interruption handling.
4. Distinguish `Future.cancel(true)`, `CompletableFuture.cancel(...)`, and the actual fact that an underlying worker stopped.
5. Place lifecycle logic in `@AfterEach`/`@AfterAll` or `try/finally` matching scope; never shut down a pool shared by other tests.
6. Await committed business side effects when `@ApplicationModuleListener` processes Spring Modulith events asynchronously, rather than using executor state as a business oracle.
7. Design tests checking **rejection, queue drain, exceptions, timeouts, late callbacks**, and recovery when workers refuse to stop.
8. Configure and observe Spring's `ThreadPoolTaskExecutor` in an isolated test context when verifying shutdown semantics themselves.
9. Avoid conflicts with Spring TestContext caching, `@DirtiesContext`, JUnit parallelism, Testcontainers databases, and the event publication registry.
10. Place `ApplicationModules.verify()` architecture checks, `@ApplicationModuleTest`, and integration/cleanup tests into CI quality gates.

**Key message:** **Never let a test end with a test-created executor still running**, yet **never shut down an application-wide executor after every test method**. Proper cleanup means *right owner, right order, bounded deadline, verified termination, and no disruption to committed business work*.

## 2. What Is an Executor Leak and Why Does It Make Tests Flaky?

An `ExecutorService` holds thread pools, queues, and tasks. If a test creates a pool and fails to close it:

~~~java
@Test
void leaks_threads() {
    ExecutorService executor = Executors.newFixedThreadPool(2);
    executor.submit(() -> doSomeWork());

    // Wrong: method returns without shutting down the executor.
}
~~~

Possible consequences:

- Non-daemon workers prevent the test JVM fork from exiting.
- Tasks from an earlier test keep writing into the next test's database.
- Threads and queues accumulate across test classes.
- Context/DB containers close while workers still use resources.
- `@AfterEach` deletes fixtures before slow tasks finish.
- Background thread exceptions go unobserved directly by JUnit.
- CI jobs time out, even though the real bug is a **lifecycle leak**, not a business timeout.

### Do Not Assume a Leak Merely Because Threads Are Alive

Spring-managed executors may **intentionally live alongside the `ApplicationContext`**. When a test method finishes while the context stays cached, a thread pool still running is not automatically a leak. Ask instead: **is the pool in the lifecycle state its owner expects?**

| Symptom | Possibly a bug? | Possibly normal? |
| --- | --- | --- |
| Test-owned executor still active after `@AfterEach` | Yes, uncleaned resource | No, unless cleanup contract intentionally transfers ownership |
| Spring executor idle after one test method | Not necessarily | `ApplicationContext` remains alive for caching |
| Pool called `shutdown()` but not yet `isTerminated()` | Tasks still running | Graceful shutdown finishing |
| Business READY while active executor > 0 | Another branch/retry exists | Pool handling other valid work |
| `isTerminated() == true` yet side effect wrong | Insufficient business test | Executor lifecycle fine, business logic flawed |

**Never use a JVM-wide thread count** as your sole assertion. JUnit, Spring, database drivers, and Testcontainers legitimately spawn background threads as well.

## 3. State Model of ExecutorService

Java distinguishes **stopping new task acceptance** from **all tasks finishing**.

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> SHUTDOWN: shutdown()
    RUNNING --> STOP_REQUESTED: shutdownNow()
    SHUTDOWN --> STOP_REQUESTED: shutdownNow() on timeout
    SHUTDOWN --> TERMINATED: All tasks processed
    STOP_REQUESTED --> TERMINATED: Workers actually exited
    TERMINATED --> [*]
~~~

- `shutdown()`: stops accepting new tasks, while giving already-submitted tasks a chance to complete.
- `shutdownNow()`: attempts to interrupt running tasks and returns unstarted tasks. **Does not guarantee** workers stopped.
- `isShutdown()`: shutdown was requested, **not** finished.
- `isTerminated()`: all tasks finished after shutdown.
- `awaitTermination(timeout, unit)`: waits for true pool termination within the deadline, returning a boolean.
- `Future.isDone()`: future completed/canceled/failed exceptionally, **not always proof the final side effect committed**.

### Graceful Shutdown Pattern with Fallback

~~~text
1. executor.shutdown()
2. awaitTermination(grace period)
3. If not terminated:
       executor.shutdownNow()
       awaitTermination(force period)
4. If still not terminated:
       FAIL cleanup, preserve diagnostics, do not pretend cleanup succeeded
~~~

**Only use this path when the test owns the pool.** Never run it in `@AfterEach` against a global Spring executor shared across modules.

## 4. Ownership and Lifecycle Scope

| Executor / worker | Owner | Typical cleanup timing |
| --- | --- | --- |
| `Executors.newSingleThreadExecutor()` inside method | Test method | `try/finally` inside that same method |
| Executor created in `@BeforeEach` | Test instance/method | `@AfterEach` |
| Executor created in `@BeforeAll` shared by class | Test class | `@AfterAll`, after all tests and tasks |
| Suite-wide static/shared executor | Suite/launcher | After entire suite, never per method |
| Spring `ThreadPoolTaskExecutor` bean | `ApplicationContext` | Context lifecycle/shutdown hook |
| Executor inside Testcontainers/driver | Library infrastructure | Per resource owner; never shut down library threads manually |
| Background tasks from `@ApplicationModuleListener` | Application/event infrastructure | Await business completion or shut down per app lifecycle |
| Async tasks inside test-only fake bean | Designed test fixture | Per fixture scope and controlled termination |

### Ownership Verification Rule

Before calling `shutdownNow()`, answer:

1. Which code created the pool?
2. Can any other test or bean submit to this pool?
3. If the pool stops now, could an in-flight transaction commit be disrupted?
4. Is there a quiescence or business-outcome check before shutdown?
5. Who is responsible if the pool fails to terminate?

If you are not certain the test owns the pool, **do not shut it down**.

## 5. Unit Test: Basic Cleanup Pattern with try/finally

When a test simply needs to run a Java task outside Spring, you can write:

~~~java
@Test
void computes_in_background() throws Exception {
    ExecutorService executor =
            Executors.newSingleThreadExecutor();

    try {
        Future<Integer> result =
                executor.submit(() -> 20 + 22);

        assertThat(result.get(2, TimeUnit.SECONDS))
                .isEqualTo(42);
    } finally {
        executor.shutdown();

        if (!executor.awaitTermination(
                2, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            assertThat(executor.awaitTermination(
                    2, TimeUnit.SECONDS))
                    .as("Test-owned executor must terminate")
                    .isTrue();
        }
    }
}
~~~

In real code, add JUnit, AssertJ, `ExecutorService`, `Executors`, `Future`, and `TimeUnit` imports. If the thread is interrupted during cleanup, request early shutdown, preserve the interrupt status, and ensure failures surface; see the helper in section 6.

**Why does `result.get(...)` not replace cleanup?** A single task's future succeeding does not shut down the executor itself. The pool retains threads waiting for future tasks until its owner shuts it down.

### Do Not Spin Up a Pool Just to Test Synchronous Logic

If the computation is `20 + 22` with no concurrency requirement, a direct unit test is faster and cleaner. The example above illustrates lifecycle only. Test real async pools only when scheduling or cancellation is the behavior under test.

## 6. Bounded Executor Shutdown Helper with Interruption Handling

A reusable helper prevents forgetting shutdown across multiple tests:

~~~java
package com.example.shop.testing;

import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorCleanup {

    private ExecutorCleanup() {}

    public static void stopOwned(
            ExecutorService executor,
            Duration gracefulWait,
            Duration forcedWait) throws InterruptedException {

        Objects.requireNonNull(executor);
        Objects.requireNonNull(gracefulWait);
        Objects.requireNonNull(forcedWait);

        if (gracefulWait.isNegative() || forcedWait.isNegative()) {
            throw new IllegalArgumentException(
                    "Shutdown budgets must be non-negative");
        }

        executor.shutdown();

        try {
            if (!executor.awaitTermination(
                    gracefulWait.toNanos(), TimeUnit.NANOSECONDS)) {

                executor.shutdownNow();

                if (!executor.awaitTermination(
                        forcedWait.toNanos(), TimeUnit.NANOSECONDS)) {
                    throw new AssertionError(
                            "Owned executor did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}
~~~

### Rationale Behind Each Decision

- `shutdown()` comes first so submitted tasks can finish naturally.
- Only if the grace period expires does it call `shutdownNow()`.
- After forcing, it checks `awaitTermination` again — never treating `shutdownNow()` returning as termination proof.
- When the cleanup thread is interrupted, it requests force shutdown and **restores the interrupt flag** before rethrowing.
- The helper never closes `ApplicationContext`, deletes databases, or touches Spring-owned pools.
- It throws `AssertionError` when termination cannot be verified; never swallow errors just to keep CI green.

**Limit:** The helper waits for tasks inside the executor to finish. If a task enqueued work to another system, executor termination does not prove remote/business work finished.

### Budget Distinction

`gracefulWait` and `forcedWait` are resource-cleanup budgets, **distinct from** Awaitility budgets for business outcomes. Choose them from test telemetry and failure policies rather than copying one number across every environment.

## 7. @BeforeEach and @AfterEach: Executor Scope

When a JUnit class creates an executor before each test method:

~~~java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class PerTestExecutorLifecycleTest {

    private ExecutorService executor;

    @BeforeEach
    void setUp() {
        executor = Executors.newFixedThreadPool(2);
    }

    @Test
    void produces_result() throws Exception {
        Future<String> future =
                executor.submit(() -> "READY");

        assertThat(future.get(2, TimeUnit.SECONDS))
                .isEqualTo("READY");
    }

    @AfterEach
    void tearDown() throws InterruptedException {
        if (executor != null) {
            ExecutorCleanup.stopOwned(
                    executor,
                    Duration.ofSeconds(2),
                    Duration.ofSeconds(2));
        }
    }
}
~~~

If the test body throws an assertion error or times out, `@AfterEach` still runs under JUnit's lifecycle. **If the JVM/process is forcefully killed**, Java cleanup has no guarantee of running; CI needs job-level timeouts and isolated environments.

### When to Use @AfterAll?

If a pool is created in `@BeforeAll` and shared across test methods, closing it in `@AfterEach` will cause the next method to hit `RejectedExecutionException`. Instead:

~~~java
// Skeleton: follows class-level lifecycle and access pattern.
@BeforeAll
static void startSuitePool() {
    suitePool = Executors.newFixedThreadPool(4);
}

@AfterAll
static void stopSuitePool() throws InterruptedException {
    ExecutorCleanup.stopOwned(
            suitePool,
            Duration.ofSeconds(5),
            Duration.ofSeconds(2));
}
~~~

This snippet is illustrative; declare `static ExecutorService suitePool`. Verify whether test methods run in parallel and whether tasks remain outstanding when `@AfterAll` runs.

### Partial Setup Failures

`@BeforeEach` can throw after creating a pool. Include null guards as above and avoid creating multiple resources where only the last one gets cleaned up. For complex fixtures, a dedicated test resource owner/lifecycle extension may help, without turning it into a global executor controller.

## 8. Future Completion and Clean Executors Are Two Different Things

A test can await a `Future` without shutting down the pool:

~~~java
Future<Integer> result = executor.submit(() -> 42);
assertThat(result.get(2, TimeUnit.SECONDS))
        .isEqualTo(42);

// Without shutdown, the executor still accepts new tasks.
~~~

Another test can shut down the pool while a `Future` is still running:

~~~java
Future<?> job = executor.submit(() -> writeToDatabase());

executor.shutdown();
// Graceful: submitted job may still be running.
~~~

| Check | Proves | Does not prove |
| --- | --- | --- |
| `Future.get` returns result | Task represented by Future finished normally | Pool terminated |
| `Future.isDone` | Future reached completed/canceled state | Business side effect committed |
| `executor.isShutdown` | Pool rejects new tasks per shutdown | Workers stopped |
| `executor.isTerminated` | Pool finished all tasks after shutdown | External side effects finished |
| `executor.awaitTermination` true | Pool actually terminated within deadline | Remote/broker async jobs finished |
| Public API reads `READY` | Business side effect visible per contract | Every pool in JVM is idle |

**Good tests may need two separate assertions:** first the business outcome succeeded, then the owned executor did not leak. For Spring-managed listeners, never use global executor `isTerminated` as a per-method pass condition.

## 9. Cancellation, Interruption, and Non-Interruptible Points

`Future.cancel(true)` from `ExecutorService.submit` can request interruption; that does not guarantee the task stopped:

~~~java
Future<?> task = executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneSmallUnitOfWork();
    }
});

task.cancel(true); // Requests cancellation only.
~~~

A cooperative worker needs to:

- Check the interrupt flag or block in `InterruptedException`-aware operations.
- Never swallow `InterruptedException` and keep working.
- Conclude or roll back an in-progress transaction per policy.
- Release resources inside `finally`.
- Avoid subsequent external API calls after observing cancellation.
- Have an overall deadline so CI is never held indefinitely.

### Anti-Pattern

~~~java
while (true) {
    try {
        Thread.sleep(100);
    } catch (InterruptedException ignored) {
        // Wrong: worker does not stop and swallows the signal.
    }
}
~~~

`shutdownNow()` may fail to terminate the pool if tasks ignore interrupts. Report a leak error rather than using `Thread.stop()` or killing the whole JVM during normal test cleanup.

### CompletableFuture Differs from FutureTask

`CompletableFuture.cancel(true)` primarily transitions completion state; `mayInterruptIfRunning` is not used to interrupt the underlying action under `CompletableFuture` semantics. Do not assert `isCancelled() == true` and assume the thread stopped. If real cancellation is needed, design a cancellation token / cooperative worker and a separate termination signal.

## 10. Graceful Drain, Queued Tasks, and Rejection

When `shutdown()` is called, previously accepted tasks may still run to completion. Afterward, new `submit` calls are normally rejected with `RejectedExecutionException`.

~~~java
ExecutorService executor =
        Executors.newSingleThreadExecutor();

try {
    Future<Integer> accepted =
            executor.submit(() -> 7);

    executor.shutdown();

    assertThat(accepted.get(2, TimeUnit.SECONDS))
            .isEqualTo(7);

    assertThatThrownBy(() -> executor.submit(() -> 8))
            .isInstanceOf(RejectedExecutionException.class);

    assertThat(executor.awaitTermination(
            2, TimeUnit.SECONDS))
            .isTrue();
} finally {
    executor.shutdownNow();
}
~~~

Add static AssertJ imports and imports for `Executors`, `ExecutorService`, `Future`, `TimeUnit`, and `RejectedExecutionException`. This example uses a test-owned executor; `finally` still attempts a stop if an earlier assert/await fails.

### Never Use Queue State as the Sole Oracle

A task that just left the queue may still be **running**, so `queue.size() == 0` does not mean the pool is idle. `getActiveCount() == 0` at one instant likewise does not prove all tasks were received, committed, or that no late tasks remain.

For test-owned pools, `awaitTermination` is a stronger lifecycle oracle. For event-based Spring work, use a dedicated **business completion state / registry / quiescence policy**.

## 11. Named Threads and Observability When CI Reports Leaks

Thread names help diagnose which fixture owns a leaked task:

~~~java
AtomicInteger counter = new AtomicInteger();

ThreadFactory factory = runnable -> {
    Thread thread = new Thread(runnable);
    thread.setName("test-order-worker-" +
            counter.incrementAndGet());
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(2, factory);
~~~

Requires importing `java.util.concurrent.ThreadFactory` and `java.util.concurrent.atomic.AtomicInteger`.

**Never force `setDaemon(true)` merely so the JVM can exit.** Daemon threads can mask leaks and get abruptly killed on JVM shutdown while work is half-done. Verifying clean termination is the goal.

### Metrics to Record When Shutdown Fails

| Signal | Purpose |
| --- | --- |
| `executor.isShutdown()` | Whether stop was requested |
| `executor.isTerminated()` | Whether stop actually completed |
| Worker thread names / stack traces | Locate blocked tasks |
| Active count / queue size with `ThreadPoolExecutor` | Hints at congestion, not a complete oracle |
| Future completion / exception | Reveal whether a specific task errored |
| Correlation ID | Trace events for the exact test |
| Consumer DB / registry state | Distinguish executor leak from business failure |
| Deadlines used | Identify which layer timed out |

Never assert “zero extra JVM threads”, because JUnit/Spring/drivers legitimately maintain background threads unrelated to your fixture.
## 12. Spring-Managed Executors Do Not Belong in Per-Method @AfterEach

In Spring Boot, `@Async` and asynchronous components can use an executor managed by the `ApplicationContext`. Its lifecycle differs from a pool created via `Executors.newFixedThreadPool(...)` in a unit test:

- The executor bean lives with the context until closed/refreshed per policy.
- Spring TestContext **typically caches contexts** across compatible test classes.
- A test method ending **does not** mean the executor bean should shut down.
- Other tests may be sharing the same context and executor.
- `@DirtiesContext` or suite shutdown can cause the container to close the executor and dependent beans.

### Two Tests Sharing a Context Style With Different Goals

| Test | What must be verified | Shut down executor after method? |
| --- | --- | --- |
| Unit test creating its own `ExecutorService` | Owned worker and pool cleaned up | Yes, in `@AfterEach`/`finally` |
| `@ApplicationModuleTest` checking producer publication | Event matches type/payload | Never shut down context-wide Spring executor |
| Consumer event integration | Post-commit side effect accurate | Never shut down Spring executor; await public business state |
| Spring executor shutdown contract test | Bean closes cleanly when context closes | Use a **separate, test-owned** context |
| Testcontainers integration | Context, DB, registry aligned | Never stop shared pool/DB before workers |

### Typical Mistake

~~~java
// Anti-pattern: executor is a shared ApplicationContext bean.
@Autowired
ThreadPoolTaskExecutor taskExecutor;

@AfterEach
void tearDown() {
    taskExecutor.shutdown(); // Can break other tests.
}
~~~

Even if the code runs under `@SpringBootTest` while the pool is idle, this leaves other methods unable to schedule `@Async` jobs. That is improper ownership cleanup.

**Alternative:** Await the business state under test; let Spring manage bean shutdown when the context closes. Write a dedicated shutdown test only if lifecycle itself is the feature under test.

## 13. Configuring ThreadPoolTaskExecutor: Bounds and Shutdown Policy

An executor bean can be configured explicitly:

~~~java
package com.example.shop.config;

import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncExecutorConfiguration {

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("shop-async-");
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
~~~

This is an **illustrative configuration**, not a universal default. If an application already defines `AsyncConfigurer` or other `TaskExecutor` beans, **bean naming and `@Async` resolution must be verified** against the real configuration; defining a bean named `taskExecutor` alone does not guarantee every async path routes to it.

### Meaning of Each Setting

| Setting | Effect | Does not solve |
| --- | --- | --- |
| `corePoolSize` / `maxPoolSize` | Concurrency capacity | Database pool and remote latency |
| `queueCapacity` | Tasks queued before rejection/expansion | Handler exceptions |
| `threadNamePrefix` | Thread pool diagnostics | Business correlation ID |
| Rejection handler | Policy when executor overloads | Event durability guarantee |
| `setWaitForTasksToCompleteOnShutdown(true)` | Gives queued/running tasks a chance to finish on shutdown per config | All tasks finishing in time |
| `setAwaitTerminationSeconds(10)` | Bounds termination wait during shutdown | Uncooperative cancellation or infinitely hung DB |

Check the semantics of your Spring Framework version, especially interactions with context close and other shutdown flags; do not assume identical lifecycle behavior across all Spring versions.

### Caution Regarding Event Publication

Sometimes an event handler is rejected because the executor is full. When a producer publishes inside a transaction, failure handling depends on scheduling time, transaction phase, registry adapter, and exception policy. **Never assume a publication is durably saved or retried** just because you configured a `ThreadPoolTaskExecutor` with a queue.

Test rejection and failure paths alongside the registry if reliability is part of the contract.

## 14. Dedicated Test for Spring Executor Shutdown Semantics

To verify whether a Spring `ThreadPoolTaskExecutor` releases resources when its context closes, own **an isolated context** instead of closing the context shared by other integration tests.

Example using `AnnotationConfigApplicationContext`:

~~~java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class IsolatedSpringExecutorShutdownTest {

    @Test
    void shuts_down_pool_on_context_close() throws Exception {
        var context = new AnnotationConfigApplicationContext(
                ExecutorConfig.class);

        ThreadPoolTaskExecutor executor = context.getBean(
                "isolatedExecutor", ThreadPoolTaskExecutor.class);

        try {
            var future = executor.submit(() -> "DONE");

            assertThat(future.get(2, TimeUnit.SECONDS))
                    .isEqualTo("DONE");
        } finally {
            context.close();
        }

        assertThat(executor.getThreadPoolExecutor().isTerminated())
                .as("Isolated Spring executor should terminate")
                .isTrue();
    }

    @Configuration(proxyBeanMethods = false)
    static class ExecutorConfig {

        @Bean(name = "isolatedExecutor")
        ThreadPoolTaskExecutor isolatedExecutor() {
            var executor = new ThreadPoolTaskExecutor();
            executor.setCorePoolSize(1);
            executor.setMaxPoolSize(1);
            executor.setQueueCapacity(2);
            executor.setThreadNamePrefix("isolated-");
            executor.setWaitForTasksToCompleteOnShutdown(true);
            executor.setAwaitTerminationSeconds(3);
            return executor;
        }
    }
}
~~~

**Scope:** This test only verifies the Spring lifecycle of **the executor bean created in an isolated context**. It does not prove Spring Modulith event consumers committed or that production executors route identically.

### Refinement to Test Shutdown While a Task Is Running

- Use a `started` latch to confirm the job is actively running.
- On another test-owned thread, call `context.close()`.
- Wait briefly with a bound, confirming close has not finished yet if policy requires waiting for tasks.
- Release the latch in `finally`.
- Verify context close and pool termination.
- Never block a global listener on a shared context.

Note that introducing concurrency complicates the test; use **two latches and a deadline**, never `Thread.sleep` to guess when the task started. If the goal is just verifying normal close, the example above suffices.

## 15. Context Caching: Executors Are Not Closed per Test Method

Spring TestContext caches contexts keyed by configuration, profiles, overrides, and customizers. When multiple classes share a context, a single executor bean persists across test methods.

~~~mermaid
flowchart LR
    T1["JUnit Test A"] --> C["Cached ApplicationContext"]
    T2["JUnit Test B"] --> C
    C --> EX["Shared Spring executor"]
    EX --> L["Async listener"]
    L --> DB["Shared test database"]
~~~

Consequences:

- Test A's `@AfterEach` must not shut down `EX` if Test B may still use it.
- Test A must not wipe Test B's data just because “A finished”.
- `@DirtiesContext` disables context reuse and can trigger shutdown while workers are still running.
- TestContext cache hits/misses and class-scoped Testcontainers lifecycles can fall out of sync.
- Closing the context to “fix” a flaky test may merely make a race rarer without solving it.

### Structuring Test Scopes

| Test | Recommended scope | Cleanup |
| --- | --- | --- |
| Unit task algorithm | No Spring | Owned executor after method |
| Module publication | `@ApplicationModuleTest` | Do not shut down shared Spring executor |
| Async consumer integration | Full context or module context with dependencies | Await business state, isolate data |
| Executor lifecycle | Isolated `ApplicationContext` | Close context + assert pool termination |
| Broker/registry recovery | Context and persistent storage per scenario | Recovery/quiescence before disposal |

**Do not scatter `@DirtiesContext` everywhere** due to high cold-startup cost and potential errors from mid-flight worker interruptions.

## 16. Spring Modulith: From Event Publisher to Consumer Executor

Example application with `orders` and `fulfillment`:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java
│   ├── OrderPlaced.java
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java
    ├── PreparationState.java
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under default detection, `orders` and `fulfillment` are application modules. `OrderPlaced` lives in `orders`'s API package; consumers do not need to import internal repositories or entities.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant O as orders
    participant E as Spring event infrastructure
    participant X as Async executor
    participant F as fulfillment listener
    participant DB as DB

    T->>O: place(customerId)
    O->>DB: INSERT order in T1
    O->>E: publish OrderPlaced
    O->>DB: COMMIT T1
    O-->>T: orderId
    E->>X: Schedule listener
    X->>F: Call on(OrderPlaced)
    F->>DB: INSERT task in T2
    F->>DB: COMMIT T2
    T->>DB: Query task by orderId
    DB-->>T: READY
    Note over T,X: Test awaits READY; does not shut down X after method
~~~

### Milestones to Distinguish

| Milestone | Observable via | Meaning |
| --- | --- | --- |
| Event published | `PublishedEvents` | Producer emitted event |
| Worker scheduled | Executor/test instrumentation | Task accepted into executor |
| Listener started | Logs/latch/test port | Callback started, **not yet** committed |
| Consumer committed | Public read API sees task | Side effect persisted and readable |
| Executor terminated | `awaitTermination` after shutdown | Pool lifecycle ended |
| Business terminal outcome | Workflow status/receipt | Business stages per contract finished |

If a test guards **task creation**, it must await consumer commit without shutting down the application executor. If a test guards **Spring executor lifecycle**, it must spin up an isolated context to close.

## 17. Producer Module: Public API and Transaction T1

**`src/main/java/com/example/shop/ShopApplication.java`**

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

`@EnableAsync` enables async call paths, without automatically providing durable event storage, retries, or idempotent event handlers.

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

### JPA Entity and Repository

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(String customerId) {
        this.customerId = customerId;
    }

    public UUID getId() {
        return id;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

### Service Publishing Event Inside Transaction

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "customerId must not be blank");
        }

        var order = orders.save(new OrderEntity(customerId));
        UUID id = order.getId();

        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent(...)` is called **inside T1**. When invoked via a Spring transaction proxy with no outer transaction, T1 commit occurs before the call finishes successfully, yet the async listener may still be running. Never shut down the executor just to “ensure published events finished”.

## 18. Consumer: Public State as the Post-Commit Oracle

**`src/main/java/com/example/shop/fulfillment/PreparationState.java`**

~~~java
package com.example.shop.fulfillment;

public enum PreparationState {
    NOT_OBSERVED,
    READY
}
~~~

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    PreparationState statusFor(UUID orderId);
}
~~~

### JPA Persistence

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTask.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "fulfillment_tasks")
public class FulfillmentTask {

    @Id
    private UUID orderId;

    protected FulfillmentTask() {}

    public FulfillmentTask(UUID orderId) {
        this.orderId = orderId;
    }
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/persistence/FulfillmentTaskRepository.java`**

~~~java
package com.example.shop.fulfillment.internal.persistence;

import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTask, UUID> {}
~~~

### @ApplicationModuleListener

**`src/main/java/com/example/shop/fulfillment/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTask;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Component
class OrderPlacedListener {

    private final FulfillmentTaskRepository tasks;

    OrderPlacedListener(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (!tasks.existsById(event.orderId())) {
            tasks.save(new FulfillmentTask(event.orderId()));
        }
    }
}
~~~

`@ApplicationModuleListener` is typically an after-commit, asynchronous listener with a new transaction. This is happy-path code; `existsById` + `save` is insufficient to avoid races under concurrent duplicate events. Reliability tests must verify database conflict/idempotency handling per contract.

### Query Service

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public PreparationState statusFor(UUID orderId) {
        return tasks.existsById(orderId)
                ? PreparationState.READY
                : PreparationState.NOT_OBSERVED;
    }
}
~~~

Tests call only the public `FulfillmentQueries`; never import `FulfillmentTaskRepository` from another module. Each poll through a fresh read transaction can observe the listener's commit when isolation/caching are properly designed.

## 19. @ApplicationModuleTest: Producer Publication Is Not Executor Lifecycle

Place the test in package `com.example.shop.orders`:

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-pub;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_event_for_created_order(PublishedEvents events) {
        UUID id = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void invalid_customer_has_no_event(PublishedEvents events) {
        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

**Evidence:** Producer emits the expected event type/payload for valid cases; emits nothing when input is rejected in this example.

**No evidence yet:** That the consumer listener was loaded, task committed, executor drained, registry persisted, or the event was emitted only once. `anySatisfy` only checks **at least one** matching event.

### Module Test Bootstrap Note

`@ApplicationModuleTest` scopes context bootstrap to the module; consumers are not automatically present in producer-only tests. The static dependency direction from `fulfillment` to `orders.OrderPlaced` does not normally make `fulfillment` a direct dependency **of orders**. Do not wait for consumers in module tests lacking them; use cross-module integration tests.

### Never Shut Down the Executor in Producer Tests

When the test completes, the Spring context may stay cached. If it created an executor, that belongs to the context, **not** the individual test method. Never add `@AfterEach taskExecutor.shutdown()` simply because the producer test already observed the event.

## 20. Consumer Integration: Wait for READY, Never Shut Down the Pool

**`src/test/java/com/example/shop/OrderFulfillmentIntegrationTest.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

import com.example.shop.orders.OrderCommands;
import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:fulfillment-it;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderFulfillmentIntegrationTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void awaits_consumer_side_effect_after_commit() {
        UUID id = orders.place(
                "CUS-" + UUID.randomUUID());

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(id))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

### What Does This Prove?

- The Spring context loads both publisher and listener.
- Producer T1 commits through the service because there is no outer transaction.
- The listener gets a chance to run on the appropriate executor.
- Consumer T2 writes the task; a read outside T2 observes `READY`.
- The test does not return before the mandatory outcome is observed.

### What Does This Not Prove?

- That Spring's pool shut down or has zero other tasks.
- That registry publications completed across all duplicates/retries.
- That events are processed exactly once.
- That an external shipping API completed.
- That production p99 latency meets a threshold.

**Therefore, do not end the test with `taskExecutor.shutdown()`**; that breaks shared lifecycles without adding evidence about committed tasks.

## 21. @Transactional on Tests Can Prevent Listeners from Running

Wrong when verifying `AFTER_COMMIT`:

~~~java
@Transactional
@Test
void waits_inside_outer_test_transaction() {
    UUID id = orders.place("CUS-TX");

    await()
            .atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                    assertThat(fulfillment.statusFor(id))
                            .isEqualTo(PreparationState.READY));
}
~~~

Spring Test can open a transaction and roll it back at test end; `orders.place(...)` with default propagation joins that transaction. No T1 commit → `AFTER_COMMIT` listener never runs → Awaitility times out.

**Do not raise timeouts or shut down the executor to fix this.** Fix the transaction boundary: let the producer service commit for real, or use `TransactionTemplate` / Spring Test transaction control when intentionally testing rollback.

### Rollback Testing Is a Separate Claim

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void source_rollback_does_not_commit_order() {
    UUID id = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isNotNull();

    // Needs a public source query/test fixture to confirm rollback.
    // Do not assert NOT_OBSERVED once and conclude
    // the listener will never run.
}
~~~

This snippet illustrates transaction rollback, not a complete negative test. A single immediate absence assertion can pass before a misconfigured listener runs late.

## 22. Spring Executor Cleanup Must Not Collide with Fixture Cleanup

Once the consumer creates a task, `@AfterEach` may need to clean up test data. Yet **cleaning up data** and **closing the executor** are two separate concerns.

~~~text
Business integration:
   1. place orderId
   2. await READY
   3. verify completion assertions
   4. clean up fixture within safe scope
   5. DO NOT shut down Spring executor

Isolated executor lifecycle:
   1. create isolated context/executor
   2. submit controlled jobs
   3. close context
   4. assert executor termination
   5. skip DB/business events unless needed
~~~

### Mistake in @AfterEach

~~~java
@Autowired
ThreadPoolTaskExecutor sharedExecutor;

@AfterEach
void cleanup() {
    sharedExecutor.shutdown();
    repository.deleteAll();
}
~~~

Two problems: shutting down under the wrong owner, and table-wide deletion racing with other listeners/tests.

### Safer Approach

- Give each test its own `UUID`.
- Await required side effects before returning.
- Never delete data while listeners may still retry or replay.
- Never delete pending publications while testing recovery.
- For test-owned executors, clean up in `finally`/`@AfterEach` and assert termination.
- If worker quiescence cannot be guaranteed, use isolated DBs/schemas or disposable contexts to avoid corrupting other tests.

## 23. When shutdownNow Returns Unexecuted Tasks

A single-thread executor is running task A and has queued task B. When `shutdownNow()` is called, the implementation attempts to interrupt A and returns unstarted `Runnable`s. B may **never have run and its future may not be marked done**.

### Deterministic Example with Latches

~~~java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

class QueuedTaskShutdownTest {

    @Test
    void forced_shutdown_discards_queued_work() throws Exception {
        var pool = Executors.newSingleThreadExecutor();
        var started = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var queuedRan = new AtomicBoolean(false);

        Future<?> active = null;
        Future<?> queued = null;

        try {
            active = pool.submit(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            assertThat(started.await(2, TimeUnit.SECONDS))
                    .isTrue();

            queued = pool.submit(() ->
                    queuedRan.set(true));

            var notStarted = pool.shutdownNow();

            assertThat(notStarted).hasSize(1);
            queued.cancel(false);

            assertThat(pool.awaitTermination(
                    2, TimeUnit.SECONDS))
                    .isTrue();

            assertThat(queuedRan.get()).isFalse();
            assertThat(queued.isCancelled()).isTrue();
        } finally {
            release.countDown();

            if (active != null) {
                active.cancel(true);
            }
            if (queued != null) {
                queued.cancel(false);
            }

            pool.shutdownNow();

            assertThat(pool.awaitTermination(
                    2, TimeUnit.SECONDS))
                    .isTrue();
        }
    }
}
~~~

### Milestones to Distinguish

- `shutdownNow()` can return queued tasks, without proving the active task finished.
- A queued task's `Future` removed from the queue may need **explicit cancellation** so `get()` does not block forever.
- Queue length 0 after shutdown does not prove listeners/brokers elsewhere finished.
- Use `started.await(...)` to ensure A occupies the worker before submitting B; never use `Thread.sleep` to guess.
- This snippet uses a **test-owned executor**; never force-shut down Spring Modulith's executor and drop business events.

If a test uses a different scheduling implementation or multiple workers, the returned queued list may differ; test the exact contract of the executor in use without assuming unguaranteed ordering.

## 24. Future Exceptions Differ from Lifecycle Termination

A pool can terminate cleanly even when a task failed:

~~~java
ExecutorService pool =
        Executors.newSingleThreadExecutor();

try {
    Future<?> failed = pool.submit(() -> {
        throw new IllegalStateException("Simulated failure");
    });

    assertThatThrownBy(() ->
            failed.get(2, TimeUnit.SECONDS))
            .isInstanceOf(ExecutionException.class)
            .hasCauseInstanceOf(IllegalStateException.class);
} finally {
    ExecutorCleanup.stopOwned(
            pool,
            Duration.ofSeconds(1),
            Duration.ofSeconds(2));
}
~~~

Requires importing `ExecutionException` and AssertJ static `assertThatThrownBy`. `submit(...)` captures exceptions inside the `Future`; if the test never calls `get` or has no other failure observation, the exception does not automatically fail the test.

| Assertion | Proves | Does not prove |
| --- | --- | --- |
| `future.get` returns right value | Task represented by Future finished normally | Executor terminated |
| `future.get` throws `ExecutionException` | Task failed and error was observed | Cleanup ran |
| `pool.awaitTermination` true | No tasks remain running in shut-down pool | Business side effects valid |
| Public consumer query `READY` | Consumer side effect committed/visible | Global pool shut down |
| Publication registry completed | Handler recorded complete per registry | External provider finished job |

A complete test may need **two separate gates**: functional outcome and test-owned pool lifecycle.

### When Using execute Instead of submit

Exceptions from `Runnable` submitted via `execute(...)` may be routed to an uncaught exception handler or `TaskExecutor` mechanism. With `@Async void`, Spring uses its configured async exception handler. Never assume every exception bounces back to the producer thread; rely on public outcome/error states, test-owned futures, or proper instrumentation.

## 25. Failure Protocol and Preserving the Original Error

A test times out due to a slow consumer, and teardown also fails because an owned executor fails to terminate:

~~~text
PRIMARY FAILURE:
  Fulfillment READY not observed after 10 s, orderId=...

CLEANUP FAILURE:
  Owned executor termination not observed after 2+2 s
  Worker: test-order-worker-1
~~~

**Both matter.** Never use `catch (Throwable ignored)` to discard either; never call `System.exit`/`Thread.stop` to mask leaks.

### Handling Pattern

- Business assertions in the test method.
- Owned executor cleanup in `finally`/`@AfterEach`.
- Throw clearly naming the pool, thread, and deadline when cleanup fails.
- Save ID, last known business state, task exceptions, and pending registry state before destructive cleanup.
- If catching and rethrowing manually, preserve the original exception and attach cleanup failure via `addSuppressed`.
- Never wait indefinitely in `@AfterEach`, even when the main test fails.

### JUnit @Timeout Is Only an Outer Guard

~~~java
@Test
@Timeout(value = 20, unit = TimeUnit.SECONDS)
void must_finish_before_test_deadline() {
    // Awaitility may use atMost(10s).
    // Owned executor cleanup needs its own deadline.
}
~~~

`@Timeout` does not automatically cancel all work inside Spring executors or databases. Configure per-call HTTP/JDBC timeouts when blocking I/O exists; never expect JUnit's interrupt to abort a blocked network call instantaneously.

### Interruption Mid-Cleanup

If the cleanup thread receives `InterruptedException`, request force shutdown on the owned pool and restore the interrupt flag. If termination was not verified, keep the failure/diagnostic; never log “cleanup complete” merely because `shutdownNow()` was called.

## 26. Parallel Tests and Shared Pools

Suppose Test A and Test B share a cached Spring context:

~~~mermaid
flowchart TD
    A["Test A publishes OrderPlaced(A)"] --> E["Shared Spring executor"]
    B["Test B publishes OrderPlaced(B)"] --> E
    E --> LA["Listener for A"]
    E --> LB["Listener for B"]
    A --> X["Test A @AfterEach shutdown()"]
    X -. "Can cause B to be rejected" .-> E
~~~

**Never close the shared Spring executor after Test A**: it is a context-scoped resource. If Test A misuses `@DirtiesContext`, the context may close while Test B relies on it or while workers are active.

| Resource | Cleanup scope |
| --- | --- |
| Per-method created executor | Method-scoped `@AfterEach` or `finally` |
| Executor created in `@BeforeAll` | `@AfterAll`, after entire class |
| Spring executor in cached context | `ApplicationContext` lifecycle |
| Test-specific latch/gate | Release by correlation ID in `finally` |
| Shared H2/PostgreSQL fixture | Never `deleteAll()` while other workers/tests run |
| Persistent event publication registry | Follow recovery/retention policy; do not wipe blindly |
| External sandbox resource | Tenant/run ID and business compensation if supported |

### Avoid Static Mutable Fields

If a test stores `static Future<?> currentFuture` while methods run in parallel, one cleanup can cancel another test's future. Use per-instance fields, fixture-scoped registries, or synchronization/serialization for shared resources.

Environments lacking strong isolation should reduce parallelism for reliability tests rather than shutting down context-wide executors to “ensure nobody is still running”.

## 27. Testcontainers: Containers and Executors Must Share Valid Lifecycles

When consumer T2 writes to PostgreSQL, teardown errors can occur:

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant W as Fulfillment listener
    participant DB as PostgreSQL container
    participant CL as Teardown

    T->>W: Trigger OrderPlaced
    T-->>T: Await timeout
    T->>CL: End class/context
    CL->>DB: Stop DB
    W->>DB: INSERT/COMMIT
    DB-->>W: Connection closed
~~~

Production-like configuration skeleton:

~~~java
package com.example.shop;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class FulfillmentPostgresIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands + FulfillmentQueries;
    // await READY outcome from T2.
}
~~~

Requires Spring Boot Testcontainers, Testcontainers Jupiter/PostgreSQL, a driver, and container runtime. `@ServiceConnection` is supported from Spring Boot 3.1+; use a compatible stack.

### Distinct Timeouts

- Container image pull/start/readiness budget.
- Spring context/bootstrap and migrations.
- Awaitility waiting for business side effects after T1 commit.
- JUnit method timeout.
- Context/executor/container shutdown budget.
- CI job wall-clock timeout.

**Never fix container lifecycle mismatches by raising Awaitility timeouts**, and never fix listener transactions by calling `shutdownNow()`.

Spring TestContext caching may reuse a context whose class-scoped Testcontainers container already stopped. Align scopes consistently; recovery tests require storage that outlives restarts to verify durable publications.

## 28. Event Publication Registry Differs from an Idle Executor

Spring Modulith supports the Event Publication Registry with persistence adapters to track event processing. When a listener fails:

~~~text
OrderPlaced recorded
  -> executor schedules listener
  -> handler T2 fails
  -> publication may remain pending
  -> executor pool becomes idle
  -> resubmit/recovery may be needed later
~~~

**Idle does not mean the event was handled.** A pool can have an empty queue while a publication remains pending.

| Signal | Can claim | Cannot claim |
| --- | --- | --- |
| `PublishedEvents` contains event | Producer published | Consumer T2 committed |
| `executor.isTerminated()` | Pool shut down and finished | Event registry empty |
| Active count 0 | Few active workers at that instant | No future retries/scheduled work |
| Registry pending | Publication incomplete per adapter | Terminal business FAILED |
| Registry completed | Processed per registry semantics | External async job DONE |
| Fulfillment READY | Task with matching ID visible | All replays/duplicates quiescent |

### Independent Reliability Test

1. Configure registry persistence with matching dependency/version.
2. Commit producer and inject a listener failure.
3. Observe pending publication.
4. Preserve storage across restart/resubmission.
5. Clear the fault and trigger recovery via supported mechanisms.
6. Await terminal business state for the exact ID.
7. Confirm idempotency and final registry state.

Never wipe pending publications just to keep a test suite “clean”; that data may be the exact evidence needed for recovery checks. Never assume infinite retries or exactly-once semantics solely from `@ApplicationModuleListener`.

## 29. Shutdown Ordering and Business State Ownership

An application may need graceful shutdown in deployment, yet the Spring context lifecycle alone does not prove external jobs finished.

### Two Separate Tests

**Business completion test:**

~~~text
Producer T1 commits
  -> @ApplicationModuleListener runs in T2
  -> Public fulfillment query returns READY
  -> Test passes; Spring executor may remain alive/cached
~~~

**Executor shutdown contract test:**

~~~text
Isolated context creates ThreadPoolTaskExecutor
  -> Submit controlled task
  -> Context closes/shuts down
  -> Await pool terminated
  -> Test passes; no need to pretend business delivery was tested
~~~

The second cannot replace the first: a terminated pool may have executed a handler that threw and rolled back. Nor can the first replace the second: a `READY` task does not stop a pool by itself.

### Typical Graceful Shutdown Phases

1. Stop accepting new requests/commands or flip readiness per deployment policy.
2. Stop creating additional work that could be lost per contract.
3. Wait for in-flight listeners to reach safe commit/rollback within a deadline.
4. Preserve pending event publications for recovery when a persistent registry is used.
5. Close executors and the application context per policy.
6. Close `DataSource`/containers once no lifecycle-bound writers remain.
7. Verify resources actually terminated; otherwise report error/diagnostics.

This is a **design outline**, not an ordering guaranteed out of the box across every Spring Boot/Modulith version. Normal test methods should touch only **their own test outcome**, never shutting down the whole application.

### Quiescence Differs from Termination

- **Quiescence** may mean no business tasks for *a given workflow* remain processing or awaiting retry, depending on contract.
- **Termination** means no workers remain running in an executor after shutdown.
- A Spring executor can be quiescent while remaining alive to accept new events.
- A terminated executor can still leave pending publications or unfinished external jobs.

Cleanup intending to delete fixtures must inspect **workflow-level quiescence** when events can replay, rather than checking pool active count at a single instant.

## 30. Architectural Verification Protects Different Boundaries Than Cleanup

Spring Modulith verifies architecture via `ApplicationModules`. Even with clean executor shutdown, a consumer module can break encapsulation by accessing the producer's `internal` repository.

Valid:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

Invalid in default public API design:

~~~java
import com.example.shop.orders.internal.persistence.OrderRepository;
~~~

Architecture test:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifies_module_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` validates rules such as dependency cycles, access outside module APIs, and allowed-dependencies whitelists when declared. It does **not** run listeners to check T2 commits, nor start and shut down executors.

When `fulfillment` may only depend on `orders`, declare it explicitly in `fulfillment/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Never open the whitelist to all modules just to make architecture tests pass. Distinguish Java import direction `fulfillment → orders.OrderPlaced` from business event flow `orders → fulfillment`.

## 31. CI Quality Gates: Functional, Lifecycle, and Architecture

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit + owned executor cleanup"]
    U --> A["ApplicationModules.verify()"]
    A --> PUB["Producer module tests"]
    PUB --> CON["Consumer after-commit tests"]
    CON --> LIFE["Isolated Spring executor lifecycle"]
    LIFE --> REL["Retry / registry / Testcontainers"]
    REL --> HTTP["Critical HTTP E2E"]
    HTTP --> G{"All required gates pass?"}
    G -- "Yes" --> OK["Merge / release"]
    G -- "No" --> ERR["Investigate and fix"]
~~~

| Gate | Claim protected | Oracle |
| --- | --- | --- |
| Unit executor | Owned pool clean on success/failure | `awaitTermination(...) == true` |
| Graceful/forced shutdown | Queue, active workers, and rejection per policy | Future state + pool termination |
| Spring executor lifecycle | Bean cleanup when isolated context closes | `isTerminated()` |
| `ApplicationModules.verify()` | Valid dependencies/public APIs | Architecture verification passes |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer emits expected events | Event type, payload, correlation |
| Consumer integration | Listener T2 creates business effect | Public query READY by ID |
| Retry/idempotency/registry | Events not lost/not duplicated per policy | State + publication registry |
| Testcontainers | Production-like isolation/constraints/transactions | DB assertions, no lifecycle races |
| HTTP E2E | Client receives terminal outcome | Status polling per API contract |

### CI Observability

- Test forks hanging due to non-daemon executor leaks.
- `awaitTermination` timeout rate.
- Thread names and stack traces when shutdown fails to complete.
- Listener exceptions and rejected task counts.
- Pending publications / retry attempts.
- Time-to-READY and business timeout rates.
- Context cache hits/misses; count of cold startups caused by `@DirtiesContext`.
- Container startup/readiness time and DB pool wait time.

**Never treat total CI job wall-clock time as consumer-specific latency.** Likewise, never extend deadlines endlessly to hide leaks.

### Negative Controls

In a controlled practice branch:

1. Remove owned executor cleanup → lifecycle test must detect leak/missing termination.
2. Have a worker swallow interruptions → forced shutdown test must report a bounded failure.
3. Remove `@ApplicationModuleListener` → producer may pass, consumer integration must fail.
4. Remove `publishEvent(...)` → producer module test must fail.
5. Add an `orders.internal` import in consumer → architecture test must fail.
6. Inject a DB constraint error → integration/Testcontainers test must fail.
7. Shut down the shared Spring executor in `@AfterEach` → other tests may see rejections; revert immediately because this is an anti-pattern.

Do not leave negative controls permanently failing on main. Use them to confirm each gate catches its intended failure class.

## 32. Troubleshooting Executor Cleanup by Symptom

| Symptom | Possible cause | Investigation / fix |
| --- | --- | --- |
| Test JVM fork refuses to exit | Unclosed test-owned pool | Trace `Executors.new*` origin, thread names |
| `isShutdown() == true` yet threads remain | Graceful drain running | `awaitTermination` with deadline |
| `shutdownNow()` still does not stop | Worker ignores interrupts or blocks in I/O | Interrupt points, per-call timeouts |
| `Future.isCancelled()` true yet worker still logs | Future state does not represent quiescence | Worker exit signal, pool termination |
| `CompletableFuture.cancel(true)` does not interrupt | Different semantics from `FutureTask` | Cooperative token + termination |
| Queue size 0 yet active tasks remain | Task dequeued and currently running | In-flight count, `awaitTermination` |
| Test B gets `RejectedExecutionException` | Test A shut down shared Spring executor | Fix ownership; never shut down per method |
| Spring context cached while container stopped | Cache/container lifecycle mismatch | Align test fixture lifecycles |
| Producer test green, consumer lacks tasks | `PublishedEvents` does not wait for listener | Run consumer integration |
| Business task READY yet registry pending | Duplicate/retry or registry state error | Reliability tests, idempotency |
| Consumer test always times out | Outer `@Transactional` rolls back T1 | Let producer commit for real |
| Next test sees previous test's row | Cleanup while worker still retrying | Correlation ID, isolation/quiescence |
| Teardown failure masks original assertion | Exception handling loses cause | JUnit reporting / `addSuppressed` |
| `@DirtiesContext` breaks listener | Context closes while tasks use resources | Await completion; review shutdown policy |
| Architecture verification fails despite green E2E | Importing implementation outside API | Fix dependencies, keep `verify()` |

### Investigation Order

1. Who created this executor and who owns shutting it down?
2. Does the task belong to the test or application event infrastructure?
3. Is the pool merely `shutdown` or actually `terminated`?
4. Are there queued tasks, active tasks, or rejections?
5. Did the `Future` complete normally, exceptionally, or get canceled?
6. Does the worker cooperate with interruption?
7. Is the context cached or already closed?
8. Do `DataSource`/containers remain alive until T2 commits?
9. Are there unhandled pending publications or retries?
10. Are both root failure and cleanup failure reported clearly?
11. Are business test claims and architecture checks verified independently?

Never fix these with `Thread.sleep(30_000)` or `Thread.stop()`.

## 33. Practice Exercises

### Exercise A — Per-Method Executor

Create an `ExecutorService` in `@BeforeEach`, submit a task returning `42`, and clean up in `@AfterEach` using `ExecutorCleanup.stopOwned`. Make a test assertion fail; verify cleanup still runs.

### Exercise B — Graceful Shutdown

Use a latch for a running worker. Call `shutdown()`, verify `isShutdown()` is true while `isTerminated()` may be false. Release the latch and call `awaitTermination`. Explain why forced shutdown is unnecessary when tasks cooperate.

### Exercise C — Forced Shutdown

Have a worker wait on an interruptible latch, then call `shutdownNow()` after a grace deadline. Verify it stops and `finally` runs, without relying solely on `shutdownNow()`'s return value.

### Exercise D — Tasks Discarded From Queue

Run `QueuedTaskShutdownTest` and inspect the list of unstarted queued tasks. Explain why queued task `Future`s must be reconciled/canceled. Never replace the `started` latch with `sleep`.

### Exercise E — Future Done While Executor Alive

Get a successful `Future.get` result, then verify `isShutdown()` is false before cleanup. Separate correctness assertions from resource lifecycles.

### Exercise F — CompletableFuture Cancellation

Create `CompletableFuture.runAsync` on a test-owned pool. Request cancellation and observe a separate worker-exit signal. Explain why `isCancelled()` alone does not prove the underlying action stopped.

### Exercise G — Isolated Spring Context

Run `IsolatedSpringExecutorShutdownTest`, vary grace/termination settings, and observe behavior. Never use `@AfterEach` to shut down the executor bean of a shared `@SpringBootTest`.

### Exercise H — Spring Modulith Producer/Consumer

Run `@ApplicationModuleTest` with `PublishedEvents` and full Awaitility integration keyed by `orderId`. Temporarily remove the listener: producer tests can pass while consumer tests must fail.

### Exercise I — Transaction Rollback

Place an outer `@Transactional` on consumer integration and observe why `AFTER_COMMIT` fails to trigger. Restore real service commits.

### Exercise J — Testcontainers and Context Cache

Use PostgreSQL Testcontainers to test constraints/isolation. Ensure container lifecycles do not stop before contexts/workers. Run recovery tests separately with registry storage surviving restarts.

### Exercise K — Parallel Test Ownership

Run multiple methods in parallel, each with its own owned executor and UUID. Confirm no shared Spring executor is shut down and no other test's data is wiped.

### Exercise L — CI Quality Gates

Put owned-executor unit tests, isolated Spring shutdown, producer module tests, consumer integration, architecture checks, and reliability tests into CI. Document separate deadlines for startup, business wait, shutdown, and job limits.

### Self-Assessment Questions

1. How do `shutdown()` and `isTerminated()` differ?
2. Why does `Future.get` succeeding not clean up the pool?
3. When should `shutdownNow()` be used?
4. Does `shutdownNow()` guarantee all threads stop immediately?
5. Why may a queued `Future` need cancellation after removal from the queue?
6. Is `CompletableFuture.cancel(true)` identical to `FutureTask.cancel(true)`?
7. Why should you not shut down a Spring executor from `@AfterEach`?
8. When is `@AfterAll` needed instead of `@AfterEach`?
9. How does Spring TestContext caching affect ownership?
10. Does `@DirtiesContext` automatically ensure workers are quiescent?
11. What does `PublishedEvents` prove?
12. When can a task be `READY` while the registry still shows pending?
13. Why does `getQueue().size() == 0` not prove business completion?
14. How can DB Testcontainers and Spring context caches fall out of lifecycle sync?
15. What does `ApplicationModules.verify()` test differently from consumer integration?
16. What should CI do when a cleanup failure occurs alongside an assertion failure?

## 34. Checklist to Ensure Executors Are Cleaned Up Properly

- [ ] Identified whether the pool is method-, class-, suite-, or Spring-context-owned.
- [ ] Only shut down executors truly owned by the test.
- [ ] Per-method owned pools clean up in `finally` or `@AfterEach`.
- [ ] Per-class owned pools clean up after the entire class, not per method.
- [ ] Graceful `shutdown()` is attempted first when tasks remain.
- [ ] `awaitTermination` has a finite deadline.
- [ ] After grace timeout, `shutdownNow()` runs followed by bounded await.
- [ ] Return value of `shutdownNow()` is not treated as termination proof.
- [ ] Failures occur if the pool fails to terminate; exceptions are never swallowed.
- [ ] Workers have cooperative cancellation/interruption checkpoints.
- [ ] `CompletableFuture.isCancelled()` is not confused with worker exited.
- [ ] Future task exceptions are observed when relevant.
- [ ] Queued tasks returned during forced shutdown are reconciled.
- [ ] Queue/active count snapshots are never used as the sole oracle.
- [ ] Thread names and correlation IDs support leak diagnostics.
- [ ] Spring-managed executors are never shut down in per-method teardown.
- [ ] Spring executor shutdown policy and context lifecycles are reviewed.
- [ ] `@DirtiesContext` is never used as a completion barrier.
- [ ] `@ApplicationModuleTest` tests only producer publication.
- [ ] Consumer integration awaits committed side effects for the exact ID.
- [ ] Outer test transactions do not unintentionally roll back `AFTER_COMMIT` flows.
- [ ] Fixture cleanup never deletes data while workers may still retry.
- [ ] Testcontainers lifecycles align with cached Spring contexts.
- [ ] Pending publications are preserved for recovery when required.
- [ ] Parallel tests never share unsafe mutable executor handles.
- [ ] The `ApplicationModules.verify()` architecture gate still runs.
- [ ] CI reports both business failures and executor cleanup failures.

## 35. Key Takeaways

**Ensuring executors are cleaned up after tests** means verifying an **owned resource lifecycle**, not shutting down every thread visible in the JVM. For test-created pools, use `shutdown()`, `awaitTermination`, escalation to `shutdownNow()` when appropriate, and fail if workers still refuse to stop. `Future.get` succeeding does not shut down a pool; `isShutdown` does not equal `isTerminated`; `CompletableFuture.cancel` does not prove the underlying action stopped.

In Spring Modulith, the executor behind `@ApplicationModuleListener` normally belongs to the Spring `ApplicationContext` and may serve multiple tests via context caching. **Never close it in a method's `@AfterEach`.** Await post-commit business side effects through public module APIs using Awaitility; when testing shutdown semantics themselves, use an isolated Spring context. Combine `@ApplicationModuleTest` + `PublishedEvents`, consumer integration/reliability tests, Testcontainers, and `ApplicationModules.verify()` in CI quality gates to prevent **thread leaks, cleanup races, abandoned events, and illegal module dependencies**.


