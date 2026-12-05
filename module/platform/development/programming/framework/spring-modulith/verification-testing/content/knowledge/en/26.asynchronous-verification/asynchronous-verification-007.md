# Canceling or Cleaning Up Tasks When Tests Fail

> **Chapter:** Async verification  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Designing controlled cancellation and cleanup when asynchronous tests fail; distinguishing test-owned tasks from system-managed Spring Modulith listeners, combining transactions, databases, event registries, and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cancel**, **interrupt**, **shutdown**, **quiescence**, **cleanup**, **rollback**, and **compensation**.
2. Identify which tasks are **test-owned** and can be requested to cancel, versus which belong to the event infrastructure and should be awaited, observed, or isolated.
3. Explain why `Awaitility.atMost(...)`, `JUnit @Timeout`, and HTTP client timeouts **do not automatically cancel** listeners or background jobs.
4. Use `ExecutorService`, `Future.cancel(true)`, `CountDownLatch`, and `awaitTermination(...)` in tests with test-owned tasks.
5. Understand the differences and limits of `CompletableFuture.cancel(...)`, interruption, and committed transactions.
6. Write `@ApplicationModuleTest` tests for producer events and integration tests verifying post-commit listeners via the consumer's public API.
7. Design safe `@AfterEach`/`finally` blocks when assertions fail without losing the original error or deleting data under active workers.
8. Verify failure injection, retries, duplicate delivery, Testcontainers lifecycles, and the event publication registry.
9. Protect module boundaries with `ApplicationModules.verify()`, paired with CI quality gates to prevent regressions.

**Principle:** When a test fails, never assume “kill all threads and wipe all data”. First ask **who owns the task, which side effects committed, where cancellation is possible, and whether there is proof workers stopped before cleanup.**

## 2. Why Does a Test Failing Not Mean Background Tasks Have Stopped?

Suppose the `orders` module creates an order and publishes `OrderPlaced`; the `fulfillment` module handles the event after commit to create a task.

~~~mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant O as orders
    participant E as Spring Event dispatcher
    participant W as fulfillment worker
    participant DB as Database
    participant C as Cleanup

    T->>O: place(customerId)
    O->>E: publish OrderPlaced
    O-->>T: orderId, producer T1 committed
    E-->>W: listener scheduled
    T->>T: Await READY
    W->>DB: Processing in T2
    T-->>T: Timeout after 5 seconds
    T->>C: @AfterEach cleanup
    C->>DB: Delete fixture
    W->>DB: Commit or retry after cleanup
~~~

When Awaitility times out:

~~~java
UUID id = orders.place("CUS-001");

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(fulfillment.hasTask(id)).isTrue());
~~~

the test **only knows** the task was not observed within five seconds. It does not prove the listener stopped running, the event was canceled, or the consumer transaction rolled back.

Common possibilities:

- The worker is still in the executor queue and has not started.
- The worker is waiting on a DB connection/lock or making an external API call.
- The worker threw an exception; the publication remains pending for resubmission.
- The consumer committed, yet the test query reads a stale snapshot.
- Test cleanup deletes the order; the late-running worker then fails or recreates data.
- A subsequent test shares the context/DB and observes side effects from the earlier test.

**An observation deadline is not a cancellation signal.** This is the single most important distinction in this lesson.

## 3. Concept Table: Canceling and Cleaning Up Are Not the Same

| Concept | Meaning | Does not guarantee |
| --- | --- | --- |
| Cancellation request | Asks a task to stop | Worker accepts and stops immediately |
| Thread interruption | Sets interrupt flag; can wake blocking operations | Forcibly stopping all I/O |
| `ExecutorService.shutdown()` | Rejects new tasks, lets queued/active ones finish per mechanism | All tasks already finished |
| `ExecutorService.shutdownNow()` | Attempts to interrupt running tasks, returns unstarted tasks | Tasks stopped completely |
| `Future.cancel(true)` | Attempts to cancel future and interrupt worker per implementation | Transactions/side effects rolled back |
| Quiescence | No related work remains that could write further | Achieved merely because an event was published |
| Cleanup | Releases test resources/fixtures | Reverts committed out-of-transaction effects |
| Rollback | Reverts changes of **one** uncommitted transaction | Reverts previously committed transactions |
| Compensation | Business action offsetting a committed side effect | Atomic rollback across all systems |
| Test timeout | Observation deadline expired | Worker canceled itself |

At least three distinct claims must be proved separately:

1. **Cancellation requested** (`cancel` called).
2. **Termination verified** (worker/pool actually stopped).
3. **Safely cleaned up** (no accidental data deletion or late writes).

A test asserting only `future.isCancelled()` does not sufficiently prove claims 2 and 3.

## 4. Classify Ownership Before Touching Workers

| Subject | Owner | Policy on test failure |
| --- | --- | --- |
| `ExecutorService` created by the test | Test | Cancel, shutdown, bounded `awaitTermination` |
| `Future` from test-invoked `executor.submit(...)` | Test | Cancel when safe, verify worker finished |
| Fixture `CountDownLatch`/controlled gateway | Test | Release in `finally`, avoid deadlocks |
| Spring-managed `@ApplicationModuleListener` | Application infrastructure | Await outcome, observe failures, isolate data; never shut down global executor |
| Persistent Event Publication Registry | Application infrastructure | Preserve pending/recovery state per policy |
| Test-dedicated Testcontainers | Fixture/suite | Manage lifecycle after quiescence or dispose isolated env |
| Shared database/schema | Suite/infrastructure | Avoid `deleteAll()` while other workers/tests exist |
| External sandbox service | External provider/contract | Use idempotency and compensation if available |
| HTTP request accepted by server | Client + server | Client cancel does not automatically cancel server work |

### Ownership Rule

**Actively cancel only when the test holds a valid handle and an appropriate cancellation protocol exists.** If a committed `OrderPlaced` event represents valid business work, a test timing out does not justify “deleting all pending publications” as cleanup.

With Spring Modulith, you generally **isolate resources** by `orderId`/test run ID, **await business state**, and **observe registry/retry state**. With a test-owned executor, you can cancel and await termination deterministically.

## 5. Failure Protocol Pattern for an Asynchronous Test

~~~mermaid
flowchart TD
    A["Trigger task"] --> B["Await completion criterion"]
    B --> C{"Outcome known?"}
    C -- "READY" --> P["Assertion passes"]
    C -- "Terminal FAILED" --> F["Assertion fails + reason"]
    C -- "Deadline expired" --> T["Timeout/unknown"]
    P --> D["Normal cleanup"]
    F --> R["Failure handling"]
    T --> R
    R --> O{"Test owns cancellation handle?"}
    O -- "Yes" --> X["Request cancel and await termination"]
    O -- "No" --> I["Do not kill global listener"]
    X --> Q["Verify quiescence"]
    I --> Q
    Q --> S{"Cleanup safe?"}
    S -- "Yes" --> D
    S -- "No" --> Z["Save diagnostics, isolate env,<br/>skip destructive cleanup"]
~~~

Pragmatic order:

1. Trigger with an isolated fixture carrying a correlation ID.
2. Await mandatory outcomes with a deadline.
3. On failure, **capture final state before cleanup**.
4. Identify which tasks are test-owned and cancelable.
5. For owned tasks: request cancel and await worker termination with a deadline.
6. For Spring-managed events: do not cancel indiscriminately; inspect pending/retry/terminal state.
7. Delete fixtures only when no late writers remain or the isolated test environment is disposed.
8. If cleanup fails, **report the failure** instead of swallowing exceptions.

**Never write infinite cleanup loops.** A hanging teardown makes CI far harder to diagnose than a clear timeout error.

## 6. Future.cancel(true) Sends Only a Cancellation Request

Java's `Future.cancel(true)` attempts to interrupt the executing thread, depending on implementation and task state:

~~~java
boolean cancellationRequested = future.cancel(true);
~~~

Returning `true` does not prove the underlying worker stopped or side effects rolled back. The worker needs cooperative checkpoints:

- Check `Thread.currentThread().isInterrupted()` inside long computation loops.
- Use blocking calls supporting `InterruptedException` when appropriate.
- Never swallow interruptions and keep running forever.
- Release resources inside `finally`.
- Provide a worker **exited** signal, not just a cancelled future.
- Keep transaction/commit boundaries safe with respect to side effects.

### Anti-Pattern: Swallowing InterruptedException

~~~java
while (true) {
    try {
        Thread.sleep(100);
        processNextItem();
    } catch (InterruptedException ignored) {
        // Wrong: worker ignores the stop request.
    }
}
~~~

If a task ignores interrupts, `shutdownNow()` may fail to terminate the pool. The test must report a cleanup failure rather than calling `Thread.stop()` or marking cleanup successful.

### Test-Owned Worker with a finally Signal

~~~java
final class BlockingWorker implements Callable<Void> {

    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch exited = new CountDownLatch(1);

    @Override
    public Void call() throws InterruptedException {
        entered.countDown();

        try {
            // Test-only: wait until interrupted.
            new CountDownLatch(1).await();
            return null;
        } finally {
            exited.countDown();
        }
    }
}
~~~

This is a **fixture for testing cancellation**, not a pattern for production workers waiting on a latch that never opens.

## 7. Full Practice Test: Canceling an Owned Worker and awaitTermination

**`src/test/java/com/example/shop/testing/OwnedWorkerCleanupTest.java`**

~~~java
package com.example.shop.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OwnedWorkerCleanupTest {

    private ExecutorService executor;
    private Future<Void> future;
    private BlockingWorker worker;

    @BeforeEach
    void start() {
        executor = Executors.newSingleThreadExecutor();
        worker = new BlockingWorker();
        future = executor.submit(worker);
    }

    @Test
    void owns_a_worker_that_teardown_can_stop()
            throws InterruptedException {

        assertThat(worker.entered.await(2, TimeUnit.SECONDS))
                .isTrue();

        // Even if a subsequent assertion fails,
        // @AfterEach still cleans up the test-owned resource.
    }

    @AfterEach
    void cleanup() throws InterruptedException {
        if (future != null) {
            future.cancel(true); // Request cancellation.
        }

        if (executor != null) {
            executor.shutdownNow(); // Owned executor only.
            assertThat(executor.awaitTermination(
                    3, TimeUnit.SECONDS))
                    .as("Owned worker must terminate")
                    .isTrue();
        }

        if (worker != null
                && worker.entered.getCount() == 0L) {
            assertThat(worker.exited.getCount())
                    .as("Started worker must leave finally")
                    .isZero();
        }
    }

    static final class BlockingWorker implements Callable<Void> {

        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch exited = new CountDownLatch(1);

        @Override
        public Void call() throws InterruptedException {
            entered.countDown();

            try {
                new CountDownLatch(1).await();
                return null;
            } finally {
                exited.countDown();
            }
        }
    }
}
~~~

### Why Is This Design Safer?

- The executor is created **for one test**, not a Spring-wide executor bean.
- The worker cooperates with interruption because `CountDownLatch.await()` throws `InterruptedException`.
- `@AfterEach` includes null guards if setup partially fails.
- `awaitTermination(3s)` provides actual proof the pool stopped.
- `exited` confirms `finally` ran if the worker ever started.

**Note:** `future.cancel(true)` may run before the task starts; then `entered` and `exited` might never open. The example only checks `exited` when the worker actually `entered`. If a worker blocks in uninterruptible I/O, `awaitTermination` can return false and the test must fail.

**Never blindly call `shutdownNow()` on the Spring application's shared `TaskExecutor`**: you could kill tasks belonging to other modules or tests.

## 8. CompletableFuture.cancel Does Not Mean Interrupting the Underlying Task

~~~java
CompletableFuture<Void> future =
        CompletableFuture.runAsync(() -> performWork());

future.cancel(true);
~~~

For `CompletableFuture`, the `mayInterruptIfRunning` parameter **is not used to control interruption the way `FutureTask` can**; cancellation primarily records exceptional completion state. The underlying computation can continue running.

| API | Can request worker interrupt? | Proves worker finished? |
| --- | --- | --- |
| `FutureTask.cancel(true)` | Possibly | No |
| `CompletableFuture.cancel(true)` | Do not rely on `true` to interrupt | No |
| `Thread.interrupt()` | Yes | No |
| `ExecutorService.shutdownNow()` | Attempts interrupt | No |
| `ExecutorService.awaitTermination(...)` | Waits for executor termination | Can verify within deadline |
| Public terminal business state | Does not control threads | Verifies business state, not necessarily idle pool |

If `CompletableFuture` is used for a business operation, design a cooperative cancellation token or explicit cancellation API, and separate “completion cancelled” from proof that **the worker is actually quiescent**.

Token example:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class StopToken {

    private final AtomicBoolean stopRequested =
            new AtomicBoolean();

    void requestStop() {
        stopRequested.set(true);
    }

    boolean shouldStop() {
        return stopRequested.get()
                || Thread.currentThread().isInterrupted();
    }
}
~~~

A token helps only if the worker checks it **at safe points** and avoids writing contract-violating side effects after accepting cancellation.

## 9. Cancellation Does Not Roll Back Committed Side Effects

Suppose a worker executes:

~~~text
BEGIN T2
  INSERT fulfillment_task
COMMIT T2
POST external shipping API
Wait for provider response...
~~~

If the test requests cancellation **after COMMIT T2**:

- The committed task row **does not vanish automatically**.
- The provider may already have received the request even if the HTTP client was interrupted.
- Retries after cancellation can duplicate side effects without idempotency.
- An outer `@Transactional` on the test thread does not roll back transaction T2 on the worker thread.

| Cancellation point | Considerations |
| --- | --- |
| Before task is scheduled | Unstarted task may be canceled |
| While worker is inside T2 | Ensure transaction rollback or consistent state |
| After T2 commits | May require test data cleanup or compensation |
| After external request | Must follow provider receipt/cancellation contract |
| During retry wait | Publication may remain pending and be redelivered |

**Cleanup** manages test fixtures/resources. **Compensation** is a business action reversing a committed side effect (e.g., voiding a sandbox shipping label) and can itself fail; it is not a database rollback.

## 10. Do Not Misuse Cancellation Against Spring Modulith Listeners

An order creation command may be valid committed business work even when an integration test exceeds its deadline. `@ApplicationModuleListener` does not return a `Future` directly to `orders.place(...)`; tests have no right to call `cancel(true)` on that individual callback unless the application explicitly provides a cancellation protocol.

Instead of shutting down the global executor:

1. Await consumer outcomes or terminal states by `orderId`.
2. Capture listener errors, DB state, and pending/retry publications if present.
3. Use isolated fixtures/namespaces instead of wiping shared tables.
4. Preserve pending publications for recovery tests when required.
5. If side effects committed, use cleanup/compensation per contract.
6. If shutdown behavior itself is under test, write **a dedicated lifecycle test** owning its context/executor.

**Never build a “cancel all listeners” hack just to turn CI green.** That can destroy business work or break other tests sharing the application context.

## 11. Spring Modulith Case Study: orders → fulfillment

Example structure:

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

Under default module detection, the two direct packages under `com.example.shop` are application modules. Public event `OrderPlaced` sits in `orders`'s root package; JPA implementation in `internal` must not be accessed by other modules.

**Completion criterion:** The consumer created a fulfillment task for the matching order, T2 committed, and the public query returns `READY`. This does not promise an external shipping job finished.

## 12. Producer Java Code and Event Contract

### Application Entry Point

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

### Public Commands and Event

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

### JPA Source Entity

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

### Service Publishing Event Inside T1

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
            throw new IllegalArgumentException("Invalid customerId");
        }

        var saved = orders.save(new OrderEntity(customerId));
        UUID id = saved.getId();
        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent(...)` runs inside transaction T1. When invoked through a Spring transaction proxy with no outer transaction, T1 commit is handled before the call returns successfully. **This does not mean consumer T2 has committed.**
## 13. Spring Modulith Consumer and Side Effects in Transaction T2

### Public Query API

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

`NOT_OBSERVED` only means the task is not visible yet; it does not determine whether the worker is processing, terminally failed, or the event was lost.

### JPA Task and Repository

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

### After-Commit Listener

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

`@ApplicationModuleListener` typically combines an after-commit, async listener with a new transaction per compatible Spring Modulith version/configuration. This is an **application-managed listener**, not a future owned directly by the test. Calling `tasks.save(...)` does not prove T2 committed; JPA flush/constraints can still fail afterward.

**Happy-path limitation:** `existsById` then `save` is not completely safe under concurrent duplicate delivery. One invocation can hit a unique constraint and leave the publication pending.

### Query Service Observing Committed State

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

Querying the consumer through its public module API lets tests verify data visibility without importing repositories inside `fulfillment.internal`.

## 14. Producer Module Tests Do Not Replace Consumer Completion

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
    void publishes_order_event(PublishedEvents events) {
        var id = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void invalid_customer_does_not_publish(PublishedEvents events) {
        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

`PublishedEvents` only proves the producer emitted the event in the test; it does **not** prove T1 had committed when the event was observed, that the listener ran, that T2 committed, or that the publication survives restarts. `anySatisfy` only requires at least one matching event, not exactly one.

Never add listener-shutdown code to producer-only test teardowns: the consumer may not even be bootstrapped in `@ApplicationModuleTest`. Use real integration tests to test consumer processing and failure paths.

## 15. Cross-Module Integration: Awaiting the Business Outcome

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
    void awaits_consumer_commit_before_return() {
        UUID id = orders.place("CUS-" + UUID.randomUUID());

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(id))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

### When the Assertion Passes

The test observed the task for the exact `orderId` after commit. No listener cancellation is needed; the required business step completed. Still, `READY` does not by itself prove there are no pending retries/duplicates or running external jobs.

### When the Assertion Times Out

- **Do not call `shutdownNow()` on the Spring global executor.**
- Record the ID, last state, listener errors, and pending publications if any.
- Do not wipe entire tables in a shared database because workers may still be running.
- Distinguish insufficient time from logic errors, transaction rollbacks, or stale reads.
- When cleanup is needed, use fixture isolation or an application-supported quiescence protocol.

### Never Wrap the Test in an Outer @Transactional

If the test method is wrapped in `@Transactional`, `orders.place(...)` with `REQUIRED` propagation can join the test transaction and be rolled back at test end. `AFTER_COMMIT` listeners then never run, causing misleading timeouts. Let the service commit T1 naturally; clean up data with an independent strategy.

## 16. @AfterEach Can Delete Fixtures Before Workers Finish

An anti-pattern:

~~~java
@Test
void bad_test() {
    orders.place("CUS-CLEANUP");
    // Returns immediately; listener may not be done.
}

@AfterEach
void cleanup() {
    fixture.deleteAllOrders();
    // May delete source data while listener is still reading.
}
~~~

JUnit runs `@AfterEach` after the test method returns, **without waiting for all Spring executor tasks to finish**.

### Rules for Failure-Aware Cleanup

1. Track the `orderId`s created by the test; never delete data outside scope.
2. Wait for completion criteria **inside the test method** when that is the claim under test.
3. On failure, capture diagnostics **before destructive cleanup**.
4. For test-owned tasks, cancel + await termination with a deadline.
5. For application events, do not kill global listeners; maintain isolated fixtures/DBs.
6. Never delete pending publications if recovery tests depend on them.
7. Make cleanup idempotent so it works even after partial setup failure.
8. Report cleanup failures; never ignore exceptions.
9. Never use `Thread.sleep` to guess that late writers are gone.

### Pseudocode When Workflow Status and Worker Tracker Exist

~~~java
// Pseudocode: workflow/tracker/fixture APIs are project-designed
// and not built into Spring Modulith.
@AfterEach
void cleanupOrders() {
    for (UUID id : testOwnedOrderIds) {
        var state = workflow.status(id);

        if (state.isTerminal() && tracker.isQuiescent(id)) {
            fixture.deleteByOrderId(id);
        } else {
            diagnostics.capture(id, state);
            // Skip destructive cleanup while late writes remain possible.
        }
    }
}
~~~

**Do not copy-paste to run as-is:** `workflow`, `tracker`, `fixture`, and `diagnostics` are test hooks. `isQuiescent` requires evidence from the actual consumer/executor/registry, never inferred from a fixed sleep.

## 17. When Cleanup Also Fails: Do Not Mask the Original Assertion

~~~text
TEST FAILURE:
    Expected READY but saw NOT_OBSERVED after 10 s

CLEANUP FAILURE:
    Owned executor did not terminate after 3 s
~~~

Both failures are valuable. If teardown uses `catch(Exception ignored)`, resource leaks are hidden. If `finally` throws a new error and discards the first stack trace, diagnosis also suffers.

Implementation guidelines:

- Keep business assertions in the test body.
- Clean up owned resources in `@AfterEach`/`finally` as appropriate.
- When termination fails, throw an assertion clearly naming the resource and deadline.
- Record `orderId`, last state, listener exceptions, and retry status.
- Let JUnit surface both assertion and lifecycle failures; if catching manually, preserve the root cause (e.g., `addSuppressed`).
- Never use `System.exit`, `Thread.stop`, or infinite retries inside cleanup.

### Suggested Diagnostic Data

~~~text
testName=OrderFulfillmentIntegrationTest
testRunId=...
orderId=...
producerTransaction=COMMITTED
consumerState=NOT_OBSERVED
listenerStarted=UNKNOWN/YES/NO
lastListenerFailure=...
publicationState=PENDING/COMPLETED/UNKNOWN
ownedExecutorTerminated=N/A
cleanupAction=SKIPPED_NOT_QUIESCENT
elapsedWaitMs=...
~~~

These fields are **instrumentation examples**, not verbatim logs auto-emitted by Spring Modulith. Avoid logging unnecessary sensitive information.

## 18. @DirtiesContext and Spring Shutdown Are Not a Cancel API

Spring TestContext can cache application contexts. A test method returning does not necessarily close the context immediately; however, `@DirtiesContext`, suite completion, or explicit shutdown can start closing executors and beans.

~~~text
Test fails/returns
   -> @DirtiesContext or shutdown
   -> executor/DataSource/EntityManagerFactory closes
   -> listener still running
   -> DB connection or beans closed
   -> exception arrives after test result
~~~

`@DirtiesContext` is useful when context state is genuinely non-reusable, **not as a listener cancel button**.

Check:

- Are workers still active/queued when the context closes?
- Which shutdown/wait policy does `ThreadPoolTaskExecutor` use in your version?
- Will pending publications retry when a new context starts?
- Does the TestContext cache point to a stopped container?
- Is the await-termination threshold finite?

Separate **business completion tests** (waiting for READY) from **shutdown semantics tests** (owning and closing context/executor). Do not conflate both goals and bump timeouts when fixture lifecycles are broken.

## 19. Testcontainers: Workers Must Not Write to a Closed Database

~~~mermaid
sequenceDiagram
    participant T as Test
    participant W as Listener
    participant DB as PostgreSQL Testcontainer
    participant TD as Teardown

    T->>W: Trigger event
    T-->>T: Timeout
    T->>TD: End class
    TD->>DB: Stop
    W->>DB: INSERT / COMMIT
    DB-->>W: Connection closed
~~~

Testcontainers skeleton:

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
class FulfillmentPostgresTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and FulfillmentQueries.
    // Test awaits business READY with a production-like database.
}
~~~

This is a skeleton without test methods yet; it needs Testcontainers Jupiter/PostgreSQL, Spring Boot Testcontainers, a JDBC driver, and container runtime. `@ServiceConnection` is available from Spring Boot 3.1+; ensure compatible versions.

**Lifecycle notes:**

- Container startup and business awaits have separate budgets.
- Spring TestContext cache and Testcontainers lifecycles do not synchronize automatically.
- If a context stays cached while the previous class's container stopped, DB connections will fail.
- Recovery tests need persistent storage surviving restarts/resubmission.
- With shared DBs, never stop containers while other tests still use them.
- Run real migrations in key integration tests if production uses Flyway/Liquibase.

Never raise Awaitility timeouts to hide container/schema errors. If workers fail to stop, report the failure and handle isolated test environments per policy.

## 20. Event Publication Registry: Pending Is Not Garbage to Delete

When Spring Modulith's Event Publication Registry is configured with a storage adapter, publications are tracked as incomplete or completed.

~~~text
T1 commits OrderPlaced
   -> publication tracked
   -> consumer T2 fails
   -> publication may remain pending
   -> test times out
   -> @AfterEach deletes publication
   -> evidence needed for recovery is lost
~~~

Deleting pending publications to “clean the DB” can render reliability tests meaningless. In production, it can also mean dropping real business work.

| Observation | What is known | What is unknown |
| --- | --- | --- |
| `PublishedEvents` contains event | Producer published | Consumer ran |
| Registry pending | Per registry, publication is incomplete | Business definitely reached terminal FAILED |
| Registry completed | Listener succeeded per registry semantics | External downstream job finished |
| Task READY | Side effect persisted and readable | All duplicates/retries are quiescent |
| Test timeout | Outcome not observed within deadline | Worker was canceled |

If events are promised to survive restarts, tests must preserve the registry/storage, inject faults, observe pending state, resubmit/restart per adapter, and await the final result. **Do not assume infinite retries or exactly-once** merely from `@ApplicationModuleListener`.

## 21. Replay/Duplicate Can Recreate Tasks After Cleanup

~~~text
Attempt A -> INSERT task -> COMMIT
Test sees READY -> cleanup DELETE task
Attempt B retries -> INSERT task again
Next test sees "ghost" data
~~~

The sample handler `existsById` then `save` has a race if two concurrent invocations both observe non-existence. The primary key can prevent two rows, yet one invocation still throws a unique violation and leaves the publication pending.

To protect reliability, test separately:

- Sequential redelivery creates no duplicate effects.
- Concurrent duplicates cause no infinite retries.
- Older events do not regress state when revisions exist.
- Recovery after failure does not multiply side effects.
- Registry/retry state complies with policy.

A test observing `READY` **does not automatically prove** no late retries remain. Quiescence tracking or fixture isolation is needed before deleting data.

## 22. HTTP Client Cancellation Does Not Automatically Stop the Server

~~~text
POST /api/orders -> 202 Accepted + orderId
GET /api/orders/{id}/status -> PROCESSING
Client times out / cancels
Server may still run listener and commit T2
~~~

Closing an HTTP request on the client does not prove the server canceled the operation. If the business supports cancellation, it needs a dedicated API and state, for example:

~~~http
POST /api/orders/{id}/cancel
202 Accepted
{"orderId":"...", "state":"CANCELLATION_REQUESTED"}
~~~

~~~http
GET /api/orders/{id}/status
200 OK
{"orderId":"...", "state":"CANCELLED"}
~~~

This is a hypothetical API, not endpoints built into Spring Modulith. The server must design cancellation, idempotency, and compensation for committed side effects; tests must await terminal `CANCELLED` rather than treating `202` as already canceled.

Do not invoke business cancellation just to clean up a test verifying task `READY`, as that alters the very business behavior under test.
## 23. Failure Injection: Proving Cleanup Paths When Assertions Fail

A trustworthy cancellation test needs **negative controls** for failure paths, not just happy paths.

### Experiment A — Test-Owned Worker

Using `OwnedWorkerCleanupTest` from section 7:

1. Let the worker start and open `entered`.
2. In a practice branch, add a deliberate failing assertion in the test method.
3. Confirm `@AfterEach` still invokes `future.cancel(true)`.
4. Confirm `executor.awaitTermination(...)` succeeds.
5. Since the worker started, `exited` must count down.
6. Revert the deliberate failure before running normal CI.

The key outcome is proving **cleanup still runs when assertions fail**, not leaving a permanently failing test on the main branch.

### Experiment B — Consumer Listener Fails After Commit

1. Introduce a test-only port in the consumer that can throw an exception on the first attempt.
2. Producer `orders.place(...)` still commits T1 and publishes the event.
3. Consumer may roll back T2, leaving no `READY` task.
4. Integration test must fail with terminal `FAILED` or a bounded timeout.
5. Capture listener failures and pending registry entries if present.
6. If testing recovery, clear the fault, resubmit per adapter, and await the task appearing.
7. Never delete pending publications before observing recovery.

**Do not mock the entire listener** and claim you verified transactions, retries, or cleanup. Integration claims require real listeners and real infrastructure.

### Experiment C — Worker Uncooperative with Interrupts

In an isolated test environment, intentionally make a test-owned worker swallow interruptions in a loop. `awaitTermination` should return false. The test must report a cleanup failure and enforce an outer time budget so CI is not held indefinitely.

**Never use `Thread.stop()` as a workaround.** Fix workers to respond to interrupts or cancellation tokens at consistent checkpoints.

## 24. try/finally with Test-Controlled Gateways

If a test uses a latch to pause a listener before a DB write, release it even when assertions fail:

~~~java
// Pseudocode: gate is a test fixture wired into the listener
// via a test-only port.
gate.pauseNextCall();

UUID id = orders.place("CUS-GATED");

try {
    assertThat(gate.awaitEntered(Duration.ofSeconds(5)))
            .isTrue();

    // Handler started but is paused before DB write.
    assertThat(fulfillment.statusFor(id))
            .isEqualTo(PreparationState.NOT_OBSERVED);
} finally {
    gate.release();
}

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(fulfillment.statusFor(id))
                        .isEqualTo(PreparationState.READY));
~~~

This snippet illustrates control flow only; you must implement `gate` and inject it into the listener. **The `entered` barrier only proves the listener reached the gateway**, while Awaitility after release proves the task committed.

### Avoiding Self-Inflicted Deadlocks

Wrong order:

~~~text
1. Gate blocks consumer before save.
2. Test awaits READY.
3. Test releases gate only after await finishes.
4. Await times out because the consumer is blocked by the test.
~~~

Right order: wait for `entered` → assert intermediate state → release in `finally` → await business outcome.

Never hold a mutex/lock in the test thread while awaiting if the worker needs that same lock to open the latch or commit.

## 25. Negative Assertions: Not Seeing a Task Now Does Not Prove Cancellation Succeeded

A weak test:

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> fulfillment.statusFor(id)
                == PreparationState.NOT_OBSERVED);
~~~

The predicate can be true **immediately** when the consumer has not been scheduled yet. Later the worker can still write the task, giving a false negative pass.

To verify *no side effects occur from a rolled-back producer transaction*:

1. Prove producer T1 actually rolled back via orders data.
2. Check listener `AFTER_COMMIT` phase and fallback policy.
3. Use event/worker synchronization when needed to know decision points have passed.
4. If the contract only says “does not occur within X time”, specify the observation window.
5. Never label a finite window as “never”.

Awaitility provides `during(Duration)` in supporting versions, for example:

~~~java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(2))
        .until(() -> fulfillment.statusFor(id)
                == PreparationState.NOT_OBSERVED);
~~~

This only guards **absence during a 500 ms window**; it does not prove all publications drained or no retries happen afterward.

### Rollback Controlled via TransactionTemplate

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void rolls_back_after_publication() {
    UUID id = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isNotNull();

    // Add a public source query/test fixture confirming
    // the order did not commit; checking the consumer is separate.
}
~~~

This is a **rollback-triggering snippet**, not a complete absence test. Never wrap happy-path `AFTER_COMMIT` tests waiting for `READY` in an outer `@Transactional` test transaction, because test transactions typically roll back and suppress the listener.

## 26. Parallel Tests, Fixture Isolation, and Late Writes

When multiple tests share H2, a PostgreSQL schema, or a Spring application context, improper cleanup can impact other tests.

| Situation | Risk | Mitigation |
| --- | --- | --- |
| Multiple tests share fixed IDs | Unclear which test owns a task | Use UUIDs/correlation IDs |
| `@AfterEach deleteAll()` | Deletes another test's data | Clean up by ID or isolated schema |
| Shared singleton latch | Test A releases test B's worker | Test-scoped gateway keyed by run |
| Global `TaskExecutor.shutdownNow()` | Kills tasks outside test scope | Shut down test-owned executors only |
| Cached Spring context with class-scoped container | Context uses stopped DB container | Align lifecycles |
| Shared registry | Deletes another test's pending events | Namespaced/isolated adapter |
| Worker retries after teardown | Ghost row reappears in next test | Quiescence + isolation |
| Shared external sandbox account | Side effects leak across suites | Test tenant/idempotency/cleanup policy |

**Isolation is not an excuse to skip cleanup**, yet when global workers cannot be guaranteed stopped, a fully isolated and disposable test environment is safer than corrupting shared state with forced cancellation.

### Failure Policy Template

- Tests with owned executors: cancel and await stop; never report PASS if termination fails.
- Tests with Spring events: await terminal state if present, capture diagnostics; never delete mutable shared state while workers remain active.
- Registry/recovery tests: preserve pending publications until verification completes.
- External provider tests: use sandboxes and contract cancellation/compensation APIs.
- Polluted CI environment: fail the gate / quarantine that environment rather than trusting downstream test results.

## 27. Verifying Spring Modulith Architectural Boundaries

Runtime events flow `orders → fulfillment`, while static Java dependencies may run `fulfillment → orders` via the public event `OrderPlaced`.

Allowed:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

Forbidden:

~~~java
// Violates default module boundaries:
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Independent architecture test:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void module_dependencies_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` checks rules such as dependency cycles, access outside module APIs, and declared allowed dependencies. It **does not automatically verify listener commits or cleanup**.

If `fulfillment` may only depend on `orders`, declare:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Never open `allowedDependencies` to every module just to turn `verify()` green. Review APIs and event contracts as real architectural boundaries.

## 28. CI Quality Gates: Failure Cleanup Must Also Be Verified

~~~mermaid
flowchart LR
    PR["Pull request"] --> A["Unit + architecture"]
    A --> P["Publisher module tests"]
    P --> C["Consumer after-commit integration"]
    C --> X["Cancellation / failure cleanup"]
    X --> R["Retry / registry / DB"]
    R --> E["Critical HTTP E2E"]
    E --> G{"Sufficient evidence, no leaks?"}
    G -- "Yes" --> OK["Merge / release"]
    G -- "No" --> FIX["Investigate and fix"]
~~~

| Gate | Evidence |
| --- | --- |
| Unit task cancellation | Test-owned workers respond to interruption and terminate |
| `ApplicationModules.verify()` | Valid package/dependency boundaries |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer publishes right events |
| Consumer integration | Side effect for exact ID committed before test passes |
| Failure injection | Consumer errors observed; cleanup preserves evidence |
| Retry/idempotency/registry | Replays/recovery do not duplicate side effects |
| PostgreSQL Testcontainers | Production-like constraints/isolation/lifecycle |
| HTTP E2E | Client observes terminal business outcome, not just 202 |

### CI Quality Rules

- Set **finite deadlines** for Awaitility, `Future.get`, `awaitTermination`, and HTTP/DB requests.
- Distinguish test timeouts, JUnit method timeouts, and CI job timeouts.
- Capture last observed state and worker failures before cleanup.
- Never use `Thread.sleep` to “ensure everything is clean”.
- If cleanup fails, report it explicitly without hiding the initial assertion failure.
- Never shut down shared executors just to force one test to pass.
- Never delete pending event publications when recovery is what is being tested.
- Use correlation IDs/tenants/schemas to avoid cross-test side effects.
- Review parallel test configs when singleton fixtures or shared DBs exist.
- Never disable architecture tests because integration tests pass.
- Track timeout rates, leftover tasks, and time-to-READY to catch regressions.

**Gates must verify both business outcomes and that tests do not leak tasks or resources they own.**

## 29. Troubleshooting When Cleanup Fails or Does Not Finish

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Test times out, yet task appears afterward | Awaitility does not cancel workers | Separate observation timeout from lifecycle |
| `Future.isCancelled()` true, worker still logging | Worker does not stop or cancel did not interrupt | Await termination, check interruption |
| `CompletableFuture.cancel(true)` does not stop action | `CompletableFuture` cancellation semantics | Cooperative token/termination signal |
| `shutdownNow()` yet pool does not terminate | Task ignores interrupts | Blocking I/O, loops, leaks |
| `@AfterEach` deletes row, then task reappears | Retries/replays after cleanup | Quiescence/idempotency/registry |
| Next test sees earlier test's row | Shared fixture and late writes | ID/schema isolation |
| Listener errors during context shutdown | Early `@DirtiesContext`/shutdown | Context/executor lifecycle |
| After-commit integration always times out | Outer `@Transactional` rolls back T1 | Let service commit for real |
| Query misses row despite DB presence | Stale snapshot/cache or wrong ID | Fresh read transaction, correlation |
| Pending publications vanish | Teardown wipes registry | Preserve state for recovery |
| HTTP GET canceled yet server still creates task | Client cancel does not cancel server | Dedicated business cancellation API |
| Cleanup failure masks original error | Poor exception handling | JUnit lifecycle/suppressed exceptions |
| Container stops while worker is committing | Wrong Testcontainers lifecycle | Wait and scope container properly |
| Architecture red despite E2E green | Illegal `internal` import | Fix API, keep `verify()` |

### Investigation Order

1. Is the task owned by the **test** or the **application**?
2. Worker state: queued, running, done, retry pending?
3. Which side effects already committed?
4. Is there a safe cancellation protocol?
5. Was `cancel` merely requested, or did the worker actually terminate?
6. Are fixtures shared with other tests?
7. Are there pending publications needing recovery?
8. Which cleanup is safe, and which must be skipped in isolated environments?
9. Were the original error, cleanup error, and correlation ID logged?
10. Are module boundaries being violated?

Never raise timeouts indefinitely, shut down global executors, or wipe the entire DB before knowing what active tasks are doing.

## 30. Practice Exercises

### Exercise A — Owned Executor Cleanup After Red Assertion

Use `OwnedWorkerCleanupTest`. In a practice branch, add a deliberate failing assertion, confirm `@AfterEach` cancels, the executor terminates, and worker `finally` runs. Restore the assertion before pushing to CI.

### Exercise B — Worker Ignoring Interruption

Modify the test fixture to swallow `InterruptedException` in a loop. Observe `awaitTermination` timing out; fix the worker to cooperate with interrupts. Never use `Thread.stop()`.

### Exercise C — CompletableFuture Semantics

Run `CompletableFuture.runAsync` on a test-owned executor. Call `cancel(true)` and inspect both future status and the **worker exited signal** separately. Explain why they can differ.

### Exercise D — Event Listener Timeout Followed by Late Commit

Create a test-controlled gate blocking the consumer. Let Awaitility time out, release the gate in `finally`, and observe the worker committing after the timeout. Design isolation so the next test is not polluted.

### Exercise E — Failure-Aware @AfterEach

Design cleanup keyed by correlation ID. If the workflow is non-terminal or the worker is not quiescent, capture diagnostics and skip destructive cleanup instead of deleting whole tables. Fail/quarantine the environment if safe cleanup is impossible.

### Exercise F — Rollback After Publish

Use `TransactionTemplate` to start T1, publish an event, and roll back. Confirm the source did not commit; explain why `until(NOT_OBSERVED)` can pass falsely and why `AFTER_COMMIT`/dispatch evidence is needed.

### Exercise G — Duplicates / Replay and Registry

Deliver the same event twice or concurrently. Check DB unique constraints, idempotency, and registry pending state. Do not delete pending publications before running recovery tests.

### Exercise H — Testcontainers Lifecycle

Run integration tests on PostgreSQL Testcontainers with isolated fixtures. Measure container startup separately from consumer waits; ensure context/cache/container scoping never lets a worker hit a stopped DB.

### Exercise I — HTTP Business Cancellation

Assume a business cancellation endpoint exists. Submit cancel, await terminal `CANCELLED` state; verify idempotency and compensation for committed side effects. Explain why closing the HTTP client is insufficient.

### Exercise J — Architecture and CI

Run `ApplicationModules.verify()`, producer publication tests, and consumer integration. Intentionally import an `orders.internal` entity from `fulfillment` and verify the architecture test fails. Add failure-cleanup tests to CI gates.

### Self-Assessment Questions

1. Does an Awaitility timeout automatically cancel `@ApplicationModuleListener`?
2. Does `Future.cancel(true)` returning true prove the worker terminated?
3. Does `CompletableFuture.cancel(true)` reliably interrupt the underlying thread?
4. When is calling `shutdownNow()` allowed?
5. Why should you not shut down the global Spring executor in `@AfterEach`?
6. How does cleanup differ from compensation and transaction rollback?
7. Why can an outer `@Transactional` suppress `AFTER_COMMIT` events?
8. Once T2 commits, does interrupting the worker roll back T2?
9. What two distinct things do `PublishedEvents` and consumer public state verify?
10. Why should pending registry entries not be deleted just to make tests look clean?
11. Why can a task reappear after cleanup?
12. Does an HTTP client timeout automatically cancel the server operation?
13. How do you preserve the original failure when teardown also fails?
14. When is isolating the test environment safer than forced cancellation?
15. Why is `ApplicationModules.verify()` needed even when integration tests pass?

## 31. Checklist Before Confirming Cleanup Is Complete

- [ ] Task/worker ownership is clearly identified.
- [ ] Global application executors are never canceled/shut down outside contract.
- [ ] Cancellation request is distinguished from verified termination.
- [ ] Test-owned workers have cooperative interruption points.
- [ ] `CompletableFuture.isCancelled()` is not treated as worker quiescence.
- [ ] Cancellation is not confused with rolling back prior commits.
- [ ] Compensation policy exists for external side effects if needed.
- [ ] Finite deadlines exist for waits, shutdowns, and cleanup.
- [ ] Business completion is asserted via public APIs/terminal states.
- [ ] Fixture data carries unique correlation IDs.
- [ ] `@AfterEach` never deletes data while late writers remain active.
- [ ] Test-controlled gateways/latches always release inside `finally`.
- [ ] Context/`@DirtiesContext`/executor shutdowns are reviewed.
- [ ] Container/DB lifecycles accommodate workers and recovery.
- [ ] Outer test transactions do not accidentally roll back `AFTER_COMMIT` flows.
- [ ] Listener errors and pending registry entries are observed per policy.
- [ ] Pending publications are never wiped to hide retry failures.
- [ ] Negative assertions cannot pass falsely before async tasks execute.
- [ ] Not all exceptions are ignored to turn bugs into timeouts.
- [ ] Duplicates/replays have dedicated reliability tests.
- [ ] Diagnostics are captured before destructive cleanup.
- [ ] Cleanup failures are reported alongside the original assertion failure.
- [ ] `ApplicationModules.verify()` runs in CI.
- [ ] Negative controls verify failure paths are actually exercised.

## 32. Key Takeaways

**Canceling or cleaning up tasks when tests fail** begins with **ownership, transactions, and completion evidence**. Awaitility/JUnit timeouts only report that the test did not observe the outcome in time; they **do not cancel Spring Modulith listeners**, roll back committed consumer transactions, or undo external side effects. `Future.cancel(true)` and `shutdownNow()` are merely stop requests; use them only on test-owned resources, then verify quiescence via `awaitTermination` or an appropriate completion signal. `CompletableFuture.cancel` carries different semantics as well.

For event-driven after-commit `@ApplicationModuleListener`s, prefer awaiting business outcomes, preserving registry/retry policies, and isolating fixtures. For test-controlled workers, use cooperative cancellation, `try/finally`, and deadline-bounded `@AfterEach`. Combine `@ApplicationModuleTest` + `PublishedEvents`, consumer integration/reliability tests, and `ApplicationModules.verify()` in CI quality gates to prevent **false positives, resource leaks, data pollution, and illegal module dependencies**.




