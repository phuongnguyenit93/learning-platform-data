# Never Let Tests Finish Before Background Tasks

> **Chapter:** Async verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Verifying Spring Modulith applications with valid module boundaries, proper post-commit event handling, and **preventing JUnit from reporting PASS before required background tasks complete**. Practices `@ApplicationModuleTest`, `PublishedEvents`, `@ApplicationModuleListener`, JPA, Awaitility, Testcontainers, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **test method returned**, **producer published event**, **producer transaction committed**, **listener started**, **consumer committed**, and **workflow completed**.
2. Explain why a `@Test` returning without waiting for workers can create **false positives**.
3. Choose the right **completion barrier**: Awaitility on business state, a `Future` truly representing the outcome, or a controlled synchronization primitive.
4. Write integration tests running real `@ApplicationModuleListener`s that pass only when side effects are readable after commit.
5. Avoid mistaking `PublishedEvents`, mock verifications, `listener started` logs, or `Thread.sleep(...)` for evidence of listener success.
6. Manage `@AfterEach`, `@DirtiesContext`, async executors, test transactions, and Testcontainers lifecycles so they do not disrupt in-flight work.
7. Distinguish observation timeouts, terminal failures, retries, duplicate delivery, and multiple background branches that must all complete.
8. Combine `ApplicationModules.verify()` architectural checks with functional tests in CI quality gates.

**Central question:** When `orders.place(...)` returns an `orderId` while the `fulfillment` listener runs in the background, is the test allowed to return immediately?

**No**, if what the test claims to verify is *that the fulfillment task was created*. It may return only after obtaining evidence that **the task for that exact order committed and is observable**, or another terminal outcome recognized by the contract.

## 2. Why Can a Test Pass Before the Worker Finishes?

A misguided test:

~~~java
@Test
void creates_order_and_fulfillment() {
    UUID orderId = orders.place("CUS-001");

    assertThat(orderId).isNotNull();
    // JUnit finishes, even though the background listener may not have run yet.
}
~~~

The producer can publish the event inside transaction T1. Spring Modulith's `@ApplicationModuleListener` in common setups executes **after commit**, **asynchronously**, and in a **new transaction**. It does not necessarily finish before the test receives `orderId`.

~~~mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant O as orders
    participant D1 as Orders DB
    participant E as Event delivery
    participant L as fulfillment listener
    participant D2 as Fulfillment DB

    T->>O: place(customerId)
    O->>D1: INSERT order in T1
    O->>E: publish OrderPlaced
    O->>D1: COMMIT T1
    O-->>T: orderId
    T-->>T: Assert orderId, return, PASS
    Note over T,L: Worker may still be queued on executor
    E-->>L: Listener starts
    L->>D2: Write task in T2
    L->>D2: COMMIT or ROLLBACK T2
~~~

The first test can pass even if:

- The listener lost its annotation and is unregistered.
- The executor has not run yet, has a backed-up queue, or rejected the task.
- The listener throws an exception after the test method returns.
- Repository `save` was called, yet T2 rolls back.
- The task was written with the wrong `orderId`.
- Test teardown deleted data before the listener processed it.
- Duplicate handling caused retry errors after the first task existed.

**Exact meaning:** JUnit only checks exceptions and assertions on the execution path it observes. No default mechanism automatically turns every related background task into part of pass/fail.

## 3. Do Not Confuse Completion Milestones

| Milestone | Commonly observed signal | Can conclude | Cannot yet conclude |
| --- | --- | --- | --- |
| **A — Producer returned** | `orders.place(...)` returns ID | Producer returned synchronously | Consumer has run |
| **B — Event published** | `PublishedEvents` contains `OrderPlaced` | Producer emitted signal | T1 committed, T2 finished |
| **C — Listener invoked** | Callback/log/latch at handler start | Consumer started handling | Side effect committed |
| **D — Consumer commit** | Fresh query reads row/task | T2 persisted result per oracle | External job finished |
| **E — Business terminal** | State `READY`, `FAILED`, or receipt per contract | Defined business stage finished | Steps outside the stage |

**The pass condition must match the milestone you want to prove.** Publisher tests only check B; task-creation tests must observe D; external delivery tests may have to wait for E.

### One Event Can Trigger Multiple Tasks

~~~text
OrderPlaced(orderId)
  ├── fulfillment: create picking task
  ├── billing: create payment reservation
  └── notifications: send email
~~~

If the contract is “fulfillment task available”, waiting for billing or email is unnecessary. If the contract is “order ready to ship” and requires both the picking task and payment reservation, **one branch being READY is not enough**.

## 4. Completion Barrier: Preventing Early Test Return

A **completion barrier** is a condition or synchronization point after which the test has enough evidence to conclude the verified task has finished.

| Barrier | Suitable when | Limitations |
| --- | --- | --- |
| Awaitility on public query API | Event-driven consumer with queryable side effects | Must choose business-accurate predicate |
| `Future.get(timeout)` or `CompletionStage` | Test owns a future covering the **entire** operation | A future representing only enqueue is too weak |
| `CountDownLatch.await` | Test fixture controls a code checkpoint | A latch at listener start only proves started |
| Spring Modulith `Scenario` | Module test needs to wait for events/state per version API | Waiting for an event does not implicitly prove side effect |
| Poll HTTP status/receipt | Verifying client journey | Must distinguish `202 Accepted` from terminal state |
| Event Publication Registry | Testing publication tracking/recovery | Registry completed does not guarantee external job DONE |
| `Thread.sleep(...)` | Intentional delay inside a fake | Not a trustworthy completion barrier |

**Rule:** Call something “complete” only when the barrier is placed **after mandatory side effects** or observes final state from a trustworthy source. Calling `latch.countDown()` as soon as the listener method begins is insufficient.

## 5. Anti-Patterns That Let Tests Finish Improperly

### 5.1. Waiting Only for a Fixed Duration

~~~java
UUID orderId = orders.place("CUS-SLEEP");
Thread.sleep(2_000);
assertThat(fulfillment.hasTask(orderId)).isTrue();
~~~

If the consumer finishes in 40 ms, the test still wastes two seconds. If CI experiences 2,300 ms latency, the test fails despite a valid workflow. If the consumer errors out, the test only reports a missing row with poor root-cause visibility.

### 5.2. Verifying Listener Invocation

~~~java
// Mock/spy example; verifies callback invocation only.
verify(listener, timeout(2_000)).on(any(OrderPlaced.class));
~~~

The assertion can pass **before transaction T2 commits**. If the handler throws an exception at the end or JPA flush fails, the test can still pass. Use spies to diagnose control flow, not as business oracles.

### 5.3. Checking Only Event Publication

~~~java
assertThat(events.ofType(OrderPlaced.class))
        .anySatisfy(event ->
                assertThat(event.orderId()).isEqualTo(orderId));
~~~

`PublishedEvents` verifies the producer emitted an event, not that a consumer exists or committed.

### 5.4. Waiting Only for Any Row

~~~java
// May pick up a row from an earlier test.
await().until(() -> fulfillment.countAllTasks() > 0);
~~~

Wait for the outcome of **the exact `orderId`** from the current run, never relying on an empty database or fixed IDs.

## 6. Case Study: orders → fulfillment in Spring Modulith

Self-contained example with two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/                                  # Producer application module
│   ├── OrderCommands.java                   # Public API
│   ├── OrderPlaced.java                     # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/                             # Consumer application module
    ├── FulfillmentQueries.java              # Public query API
    ├── PreparationState.java                # Public state
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

By default module detection rules, `orders` and `fulfillment` are direct application modules under `com.example.shop`. Default public APIs live in root packages; `internal` holds private implementation.

**Example completion criterion:** Order creation is accepted when the service returns an ID and T1 commits; **fulfillment preparation completes** when the `fulfillment` module creates a task for that `orderId`, T2 commits, and the public API returns `READY`.

`NOT_OBSERVED` only means the task was not seen at query time. It cannot distinguish in-progress, failed, or non-existent order IDs; production systems should provide richer workflow states when needed.

## 7. Producer Code: Event Published Inside Transaction

### 7.1. Spring Boot Application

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

`@EnableAsync` enables async processing via an executor. It does not automatically provide durable queues, retry policies, or exactly-once effects.

### 7.2. Public API of orders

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

Event records hold immutable IDs; do not pass JPA entities or repository implementations to consumer modules.

### 7.3. Orders Persistence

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

This example uses Java 17+, Spring Boot 3.x, and JPA supporting `GenerationType.UUID`. Projects may adapt the ID strategy to their real database.

### 7.4. Transactional Service and Publisher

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

        var saved = orders.save(new OrderEntity(customerId));
        UUID id = saved.getId();

        publisher.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent` is called **inside T1**, while the transaction proxy manages commit at the method boundary when no outer transaction exists. Returning from `place(...)` **does not guarantee** the consumer listener was scheduled or T2 committed.

## 8. Consumer Code: Oracle Reading Committed Data

### 8.1. Public Query API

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

### 8.2. JPA Persistence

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

### 8.3. Consumer Listener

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

`@ApplicationModuleListener` typically combines **AFTER_COMMIT**, async processing, and a new transaction per compatible Spring Modulith version/configuration. When `on(...)` is invoked, work is only beginning. Even `save(...)` returning is not proof of final commit: T2 can roll back at flush/commit time.

`existsById` then `save` illustrates the happy path; concurrent duplicates must be handled safely in production (see section 19).

### 8.4. Consumer Query API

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

Each call to `FulfillmentQueries.statusFor(...)` via the Spring bean performs a fresh read under appropriate transaction/isolation rules. Tests do not need to import JPA repositories from `fulfillment.internal`.

## 9. @ApplicationModuleTest: Protecting Producer Publication

Test placed in package `com.example.shop.orders`:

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
    void publishes_event_with_correct_order_id(
            PublishedEvents events) {
        var orderId = orders.place("CUS-PUBLISH");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId())
                                .isEqualTo(orderId));
    }

    @Test
    void invalid_input_does_not_publish(
            PublishedEvents events) {
        assertThatThrownBy(() -> orders.place(" "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
~~~

**Proven:** Producer publishes an event with the right type and order ID; blank validation does not publish.

**Not proven:** That the consumer module bootstrapped, listener succeeded, T2 committed, event survives restarts, or exactly one publication occurred. `anySatisfy` only requires **at least one** matching event.

Hence a producer-only test **does not replace** a consumer integration test. Do not make an `orders` `@ApplicationModuleTest` wait for a consumer if the test context does not bootstrap that consumer.

## 10. Consumer Integration Test: Mandatory Side-Effect Waiting

**`src/test/java/com/example/shop/OrderFulfillmentCompletionTest.java`**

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
class OrderFulfillmentCompletionTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void waits_until_background_listener_commits() {
        var orderId = orders.place(
                "CUS-" + UUID.randomUUID());

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(orderId))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

### Why Does This Barrier Fit?

1. Runs **both real producer and consumer** in the Spring context.
2. Producer T1 is committed by the service transaction proxy because the test opens no outer transaction.
3. `@ApplicationModuleListener` can execute after commit per executor scheduling.
4. Assertion observes **the task for the exact newly created order**, not an old task.
5. Consumer's public query sees committed data after T2 commits.
6. Test has a **finite deadline**, no fixed sleep, and passes as soon as the task appears.

If the listener loses its annotation, writes the wrong ID, throws an exception, or rolls back, the condition fails and the test turns red. If the worker finishes quickly, the test does not wait the full 10 seconds.

### Scope Limits

This test proves **a `READY` task was observed**; it does not prove single-processing, zero pending publications, or that an external shipping label finished.

**A timeout** only means “READY was not observed within 10 seconds”, not automatically that an event was lost. Use log/registry/transaction diagnostics to investigate.

## 11. Never Wrap After-Commit Tests in an Outer @Transactional

Common mistake:

~~~java
@Transactional
@Test
void incorrectly_waits_for_listener() {
    UUID id = orders.place("CUS-TEST-TX");

    await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() ->
                    assertThat(fulfillment.statusFor(id))
                            .isEqualTo(PreparationState.READY));
}
~~~

Spring Test usually opens a transaction for the test and rolls it back at test end. `orders.place(...)` with `REQUIRED` propagation joins that transaction; the `AFTER_COMMIT` listener has no commit to trigger it. The test times out not because the worker is “too slow”, but because the test prevented T1 from committing.

**Fix:** For consumer after-commit integration tests, omit outer `@Transactional` on the test method, or manage commits intentionally if strictly required. Clean up data via isolated fixtures/namespaces rather than relying on test rollback.

### Rollback Is a Distinct Test Claim

When testing that transaction rollback **triggers no side effects**, use `TransactionTemplate` for an intentional rollback and a strong negative verification; do not confuse it with happy-path integration tests expecting `READY`.

## 12. Wait on Conditions, Not Guessed Durations

An Awaitility completion barrier needs five elements:

- **Oracle:** `statusFor(id) == READY`.
- **Correlation:** `id` produced by this run.
- **Deadline:** `atMost(10s)`.
- **Poll interval:** E.g., `100ms`.
- **Observation boundary:** Fresh query able to read committed state.

~~~mermaid
flowchart TD
    A["Trigger background work"] --> B["Query state by orderId"]
    B --> C{"READY?"}
    C -- "Yes" --> PASS["Test passes"]
    C -- "No" --> D{"Deadline expired?"}
    D -- "Yes" --> FAIL["Test fails: READY not observed"]
    D -- "No" --> WAIT["Wait poll interval"]
    WAIT --> B
~~~

`Thread.sleep(5_000)` does not guarantee the worker finishes before second five, yet **always slows the test by five seconds** when the task finishes early. Awaitility avoids that waste.

### Never Turn Waiting Into an Infinite Loop

~~~java
// Do not use:
while (fulfillment.statusFor(orderId)
        != PreparationState.READY) {
    // No deadline; can hang CI indefinitely.
}
~~~

Every test wait must have a **bound**, a failure message, and a policy for terminal error states if exposed by the application.

## 13. CountDownLatch: Listener Entered Differs from Listener Committed

`CountDownLatch` helps when controlling execution order in tests, yet **latch placement determines what it proves**.

Test-only gateway:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ControlledPreparationGate {

    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    void beforeSave() {
        entered.countDown();

        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Test did not release worker");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted waiting for gate", e);
        }
    }
}
~~~

This is a **test fixture**, not automatically wired into section 8's listener. To use it, refactor the listener to call a port before `tasks.save`, providing a no-op production implementation and a `ControlledPreparationGate` test implementation with appropriate injection precedence.

### Verifying Two Distinct Checkpoints

~~~java
// Pseudocode: requires listener to call gate.beforeSave()
// and test to inject this gate into the listener.
UUID id = orders.place("CUS-CONTROLLED");

try {
    assertThat(gate.entered.await(5, TimeUnit.SECONDS))
            .isTrue();

    // Worker reached gateway but has not persisted the side effect yet.
    assertThat(fulfillment.statusFor(id))
            .isEqualTo(PreparationState.NOT_OBSERVED);
} finally {
    gate.release.countDown();
}

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(fulfillment.statusFor(id))
                        .isEqualTo(PreparationState.READY));
~~~

**Note:** `entered` proves the callback started, while **Awaitility after release** proves the task committed. If the handler throws after the gateway, the latch can still pass while the business oracle fails.

**Always release inside `finally`** so a test failure never strands the worker, starves the executor, and hangs the suite.

## 14. When the Test Owns a CompletableFuture

If an API is designed to return a `CompletionStage`/`CompletableFuture` **representing work through completion**, the test can await that future with a deadline:

~~~java
CompletableFuture<PreparationResult> future =
        preparationService.prepareAsync(orderId);

PreparationResult result =
        future.get(10, TimeUnit.SECONDS);

assertThat(result.status())
        .isEqualTo(PreparationState.READY);
~~~

This illustrates a **different API** where a future represents completion, not the `void @ApplicationModuleListener` signature in section 8.

### A Future Can Complete Too Early

~~~java
CompletableFuture<UUID> accepted =
        CompletableFuture.completedFuture(orderId);

// This future only completed because an ID exists;
// it does not prove the worker's side effect committed.
~~~

For `future.get` to serve as a valid barrier, the future must complete only **after mandatory work**. If the future represents enqueue/request accepted, the test still returns too early.

### Multiple Futures

~~~java
CompletableFuture<Void> both = CompletableFuture.allOf(
        fulfillmentFuture,
        billingFuture
);

both.get(15, TimeUnit.SECONDS);
~~~

Use this when the test genuinely owns the futures and needs both. Do not introduce direct cross-module dependencies just to expose a listener's future; for event-driven modules, public business state is usually more appropriate.

## 15. Wait for All Mandatory Branches, Not Just the Fastest One

Suppose an order requires both a fulfillment task **and** a payment reservation before it is ready to ship.

~~~java
await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            assertThat(fulfillment.statusFor(orderId))
                    .isEqualTo(PreparationState.READY);

            assertThat(billing.hasReservation(orderId))
                    .isTrue();
        });
~~~

`billing.hasReservation(...)` is an **illustrative public API** of a third module, not included in the sample source. The pass condition requires **both** rather than just one.

If states can flip or race concurrently, reading two separate APIs does not guarantee an atomic snapshot. When the business contract demands a unified terminal conclusion, maintain an **orchestrator-owned workflow status resource** updated after required steps, and assert on that status.

**Never use an unrelated branch's event** as a completion marker. Email queued or analytics projection can finish sooner than fulfillment.

## 16. @AfterEach Can Break Unfinished Background Tasks

JUnit runs `@AfterEach` after the test method returns, not after every executor task in the Spring `ApplicationContext` completes.

~~~java
@Test
void bad_test() {
    orders.place("CUS-CLEANUP");
    // Returns immediately.
}

@AfterEach
void cleanup() {
    fixture.deleteAllOrders();
    // Worker may still need the data just deleted.
}
~~~

A hard-to-diagnose failure chain:

1. Producer commits and publishes.
2. Test returns; JUnit begins cleanup.
3. Cleanup deletes source data.
4. Listener runs late and needs to read source data.
5. Listener fails on another thread; the original test still passed.
6. The next test is polluted by pending publications or inconsistent data.

### Right Approach

- Assert required outcomes **inside the test method** before returning.
- For workers directly controlled by the test, manage quiescence/cancellation/cleanup with deadlines.
- Use correlation IDs and isolated fixtures; never wipe whole tables in parallel test environments.
- Never treat teardown exceptions as business assertions; failures belong on the use-case test itself.
- For tests intentionally leaving publications pending to test recovery, design separate storage/lifecycle rather than indiscriminate cleanup.

### Avoid Waiting Only Inside @AfterEach

If every test waits inside teardown, business failures surface as confusing “cleanup failures”. Wait for outcomes in the **test body**, leaving teardown to release resources safely.

## 17. Spring TestContext, @DirtiesContext, and Shutdown

Spring TestContext normally caches application contexts across test classes with identical configuration. There is no rule that “every `@Test` return immediately closes the Spring context”. However, `@DirtiesContext`, end-of-suite, or other shutdowns can close the context/executor while workers are still running.

~~~text
Test returns
    → @DirtiesContext or suite end
    → executor/DataSource/EntityManagerFactory shutdown
    → listener still running
    → DB connection or beans no longer valid
    → errors may appear after the test reported PASS
~~~

**Never use `@DirtiesContext` as a completion barrier.** Resetting the context can mask an abandoned worker instead of verifying it.

### Resource Checks

- Is the context marked dirty?
- Does the async executor have active tasks or queued items?
- Does the `DataSource` stay alive until the worker commits?
- Do Testcontainers shut down after a class while the context stays cached?
- Does the H2 in-memory database match the context lifecycle?
- Does fixture cleanup race with the listener?
- Does an outer test transaction roll back and prevent `AFTER_COMMIT` listeners from running?

Fix lifecycle issues before raising Awaitility timeouts.

## 18. Exceptions on Worker Threads and the FAILED State

Async exceptions can happen **after** the producer/test thread returned. With `void @Async`, errors may route to a configured handler/logger instead of propagating back to the caller.

~~~text
Test thread:
  orders.place -> orderId
  assert orderId != null -> PASS
  return

Worker thread:
  on(OrderPlaced) -> SQL exception
  T2 rollback
  error logged / publication state updated (if present)
~~~

To protect business behavior, tests must observe:

- **Business outcome:** `READY` or `FAILED` per contract.
- **Listener errors:** Logs/metrics/exception recording.
- **Publication state:** Pending, completed, retries when a registry adapter supports it.
- **Correlation ID:** `orderId` of the specific attempt.

### Terminal State and Timeout Are Two Separate Things

| Observation | Meaning | Test action |
| --- | --- | --- |
| `READY` | Stage completed | Pass |
| `PROCESSING` | Still running | Keep polling |
| `RETRY_WAIT` | Retries may occur | Wait per policy |
| Terminal `FAILED` | Confirmed business failure | Fail fast |
| `NOT_OBSERVED` | No evidence of READY yet | Do not infer cause |
| Awaitility timeout | Condition not met before deadline | Fail, log last state |

If the system exposes only `NOT_OBSERVED` as in the minimal example, tests cannot distinguish a not-yet-started worker from a failed worker. Production usually needs proper workflow states/diagnostics for operations and fail-fast checks.

**Never ignore all Awaitility exceptions** and turn schema mismatches, security errors, or JPA failures into “slow worker”.

## 19. Retries, Duplicates, and Idempotency: Waiting for a Task Alone Is Not Enough

The sample handler uses:

~~~java
if (!tasks.existsById(event.orderId())) {
    tasks.save(new FulfillmentTask(event.orderId()));
}
~~~

Two concurrent duplicate events can behave as:

~~~text
Listener A: existsById(id) = false
Listener B: existsById(id) = false
Listener A: INSERT(id) -> commit
Listener B: INSERT(id) -> unique-constraint violation
~~~

The primary key prevents two rows, yet B can fail and keep being retried. An Awaitility test seeing the task from A can pass while unhandled errors remain.

### Two Separate Claims to Test

**Completion:** The order's task committed and is readable.

**Reliability:** Replays/duplicates/failures do not multiply side effects, do not retry infinitely, and registry state satisfies policy.

| Scenario | Appropriate test |
| --- | --- |
| Single event | Integration + Awaitility on task |
| Sequential duplicate events | Consumer idempotency test |
| Concurrent duplicate events | Concurrency + DB constraint/upsert |
| Consumer fails on first try | Failure injection + retry/recovery |
| Out-of-order events | Event revision/version test |
| Restart after failure | Persistent registry/recovery test |

Never call a single task existing “exactly-once delivery”. To achieve an **exactly-once business effect**, build idempotent designs and assert side effects accordingly.

## 20. Event Publication Registry: Listener Done Differs from Business Done

Spring Modulith provides an Event Publication Registry and persistence adapters for tracking publications. With proper dependencies/configuration, publications are recorded and marked processed per registry semantics.

Yet there are at least three outcome levels:

| Outcome | What it confirms |
| --- | --- |
| `PublishedEvents` contains event | Producer emitted event |
| Registry publication completed | Listener finished per registry mechanism |
| Terminal business state | Defined business stage completed |

For example, a listener calls an external shipping provider:

~~~text
Listener receives OrderPlaced
   -> POST create-label
   -> provider returns 202 Accepted + jobId
   -> listener saves jobId and returns
   -> registry may mark publication completed
   -> external job still running
   -> LABEL_READY callback arrives later
   -> business completion is only now reached
~~~

If the test needs **the shipping label created**, waiting for the listener to return or the registry to complete is still premature. Wait for the terminal receipt/state.

Never assume the registry has infinite retries, durable storage, or restart survival solely from `@ApplicationModuleListener`. Those are **separate contracts** requiring dedicated tests.

## 21. Never Use Outer @Transactional When Testing AFTER_COMMIT

Wrong flow:

~~~text
Spring Test opens outer T1
   orders.place -> joins T1
   publish OrderPlaced
   test waits for fulfillment READY
   yet T1 has not committed
   AFTER_COMMIT listener does not run
   test times out
   Spring Test rolls back T1
~~~

When testing after-commit listeners, let the service transaction commit for real; `OrderFulfillmentCompletionTest` in section 10 **does not** place `@Transactional` on the test.

### Intentional Rollback Testing Is a Separate Exercise

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void producer_can_rollback_after_publication() {
    UUID id = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isNotNull();

    // Add orders data query confirming rollback.
}
~~~

This is a **rollback-triggering snippet**, insufficient to prove the consumer will never create a side effect. Asserting `NOT_OBSERVED` once right after rollback could pass before a misconfigured listener executes.

Stronger negative tests verify **transaction phase**, bounded-window absence, and/or controlled event dispatch. Never write `await().until(() -> !hasTask(id))` to claim impossibility, as that predicate can be true immediately.

## 22. HTTP E2E: Accepted Is Not Completed

HTTP may return `202 Accepted` while workers are still running. If the E2E goal is that the client observes the prepared task, poll the status resource by ID.

~~~mermaid
sequenceDiagram
    participant C as Test client
    participant A as Orders API
    participant F as Fulfillment API

    C->>A: POST /api/orders
    A-->>C: 202 + orderId
    loop Until READY or deadline
        C->>F: GET /api/fulfillments/{id}/preparation
        F-->>C: PROCESSING or READY
    end
    Note over C,F: Only READY proves the completion point
~~~

The E2E skeleton below **assumes REST controllers are implemented** (the sources in sections 7–8 cover Java APIs only, not controllers yet):

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class FulfillmentHttpCompletionTest {

    @Autowired
    TestRestTemplate http;

    @Test
    void waits_for_terminal_business_state() {
        var accepted = http.postForEntity(
                "/api/orders",
                Map.of("customerId", "CUS-" + UUID.randomUUID()),
                JsonNode.class);

        assertThat(accepted.getStatusCode())
                .isEqualTo(HttpStatus.ACCEPTED);
        assertThat(accepted.getBody()).isNotNull();

        String id = accepted.getBody()
                .path("orderId").asText();

        await()
                .atMost(Duration.ofSeconds(15))
                .pollInterval(Duration.ofMillis(200))
                .untilAsserted(() -> {
                    var response = http.getForEntity(
                            "/api/fulfillments/{id}/preparation",
                            JsonNode.class, id);

                    assertThat(response.getStatusCode())
                            .isEqualTo(HttpStatus.OK);
                    assertThat(response.getBody()).isNotNull();
                    assertThat(response.getBody()
                            .path("orderId").asText())
                            .isEqualTo(id);
                    assertThat(response.getBody()
                            .path("state").asText())
                            .isEqualTo("READY");
                });
    }
}
~~~

**Note:** HTTP contracts vary between 200/202/404 while pending; production must distinguish non-existent orders from pending ones. Configure per-poll HTTP connect/read timeouts separately, as Awaitility does not guarantee instant cancellation of blocked network requests.

## 23. Testcontainers: Do Not Stop the Database Before the Worker

H2 keeps the examples focused on mechanics. For production-like PostgreSQL and constraint/isolation risks:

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

    // Inject OrderCommands + FulfillmentQueries;
    // await READY state as in section 10.
}
~~~

This is a **configuration skeleton**, not a test method yet. It requires Testcontainers Jupiter/PostgreSQL, Spring Boot Testcontainers, a JDBC driver, and a container runtime. `@ServiceConnection` requires Spring Boot 3.1+; verify compatible versions.

### Critical Lifecycles

- The container must be ready before the app/test opens connections.
- Workers must finish mandatory work before container teardown.
- Spring TestContext cache and Testcontainers lifecycles **do not automatically guarantee identical lifetimes**.
- Restart-recovery tests need persistent storage surviving context restarts.
- Production Flyway/Liquibase migrations should run in key integration tests.

**Never raise Awaitility timeouts to work around stopped containers, bad schemas, or datasources pointing at terminated DBs.** Those are setup/lifecycle bugs, not valid eventual consistency lag.

## 24. Deadlines, JUnit @Timeout, and Consequences of Test Failure

You can organize layered budgets:

~~~text
Awaitility atMost:     10 seconds waiting for READY
JUnit @Timeout:        20 seconds limiting test method
HTTP/DB call timeout:  shorter than or fitting total budget
CI job timeout:        sufficient for full suite and startup
~~~

Example:

~~~java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

@Test
@Timeout(value = 20, unit = TimeUnit.SECONDS)
void verifies_async_completion() {
    // Trigger and Awaitility with atMost under 20 seconds.
}
~~~

Never put `@Timeout(5s)` around `Awaitility.atMost(10s)` expecting Awaitility to always have time for diagnostics.

**A test deadline does not automatically cancel background workflows.** When Awaitility times out, the worker may still be running and writing to the database. On failure paths, maintain fixture isolation, manage controlled tasks, and avoid deleting data before workers can safely stop.

A timeout is also not a production SLO: `atMost(10s)` in an integration test only proves the outcome was observed in that specific test environment. Measure p95/p99 latency separately under purposeful load and environments.

## 25. Architectural Verification: Events Can Work While Dependencies Are Still Wrong

The `fulfillment` module may import `orders`'s public event:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

It must not import internal-package entities:

~~~java
// Violates default module boundaries.
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Architecture check:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void module_boundaries_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` validates Spring Modulith rules such as dependency cycles, access outside module APIs, and allowed dependencies if configured. It does **not** run business listeners or wait for task commits. Therefore, you need both **architecture tests and consumer integration tests**.

If `fulfillment` may only depend on `orders`, declare it explicitly in `fulfillment/package-info.java`:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Do not add every module to the whitelist just to turn `verify()` green. Business event flow direction `orders → fulfillment` is opposite to the Java type import direction `fulfillment → orders`.

## 26. CI Quality Gates: Report PASS Only When Conditions Truly Hold

~~~mermaid
flowchart LR
    PR["Pull request"] --> U["Unit + slice"]
    U --> A["ApplicationModules.verify()"]
    A --> P["Producer PublishedEvents"]
    P --> C["Consumer completion tests"]
    C --> R["Retry / idempotency / registry"]
    R --> E["Critical HTTP E2E"]
    E --> G{"Required gates green?"}
    G -- "Yes" --> M["Merge / release"]
    G -- "No" --> F["Investigate and fix"]
~~~

| Gate | Evidence |
| --- | --- |
| Unit/slice | Validation, adapter mapping |
| `ApplicationModules.verify()` | Package/dependency boundaries |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer emits expected events |
| Consumer integration + Awaitility | Post-commit side effects observed |
| Concurrency/recovery | Duplicates, retries, restarts, registry state |
| Testcontainers DB | Production-like constraints/isolation |
| HTTP E2E | Client sees terminal outcome by ID |

### Conditions for Stable CI Execution

- Every test uses its own correlation ID, avoiding fixed IDs.
- Never let `@AfterEach` clean up while critical workers are still running.
- Limit parallelism if fixtures/databases/executors share state.
- Enforce finite timeouts, logging last known state and exceptions.
- Never ignore all exceptions and turn bugs into timeouts.
- Never drop consumer integration tests just because producer tests are green and fast.
- Never drop architecture tests just because E2E reached READY.
- Track time-to-READY, timeout rates, and executor queues to catch performance regressions.

**A test that merely “throws no error before returning” is insufficient as a quality gate for async flows.** CI must block changes that prevent critical listeners from completing.

## 27. Troubleshooting When Tests Pass Yet Workers Fail

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Test passes, then listener exception appears | Method returned before worker | Await business state |
| `PublishedEvents` green, consumer has no task | Only tested producer | Add cross-module integration |
| Spy listener called, DB empty | T2 rolled back after invocation | Query post-commit state |
| `@AfterEach` breaks listener | Cleanup ran before worker | Await before teardown; isolate fixtures |
| `@DirtiesContext` causes DataSource closed | Context closed while worker active | Review lifecycle and waiting |
| `entered` latch green, task still missing | Latch placed at handler start | Await final side effect |
| `@Transactional` test times out | Test rolls back; no AFTER_COMMIT | Let producer commit for real |
| Query misses task despite DB row | Stale snapshot/cache or wrong ID | Fresh query, right transaction/UUID |
| Timeout pollutes subsequent test | Worker continues past deadline | Manage failure cleanup, isolation |
| Task exists yet registry pending | Duplicate/retry failure | Test registry and idempotency |
| HTTP 202 treated as completed | Asserted accepted only | Poll terminal READY |
| Testcontainers stops before listener | Wrong resource lifecycle | Wait and scope container properly |
| Integration green yet architecture red | Illegal `internal` import | Keep `verify()` in CI |

### Investigation Order

1. Did producer T1 commit?
2. Was the event published with the right `orderId`?
3. Was the consumer listener bootstrapped and registered?
4. Did the executor run the task?
5. Did the handler throw an exception or did T2 roll back?
6. Does the public query API read the right order/database?
7. Did the test return or clean up too early?
8. Does the registry show pending/retries?
9. Are there **multiple mandatory tasks** to wait for?
10. Are the deadline and test environment appropriate?

Raising `Thread.sleep` or using infinite deadlines will not fix broken boundaries or workers that cannot finish.

## 28. Practice Exercises

### Exercise A — Create a Controlled False Positive

Write a test that only calls `orders.place(...)`, asserts the ID, and returns. In a practice branch, temporarily remove `@ApplicationModuleListener`. Confirm that the test can still pass. Then run `OrderFulfillmentCompletionTest`; this test must fail because the task can never appear.

### Exercise B — Replace Thread.sleep with Awaitility

Convert a test using `Thread.sleep(2_000)` then asserting the task into Awaitility `atMost` + `pollInterval`. Run with fast and slow listeners; compare wait durations and stability.

### Exercise C — Callback Started Differs from Committed

Use a controlled gate/latch before `tasks.save`. Assert the listener entered the gateway while the task does not exist; release the gate and await the task with Awaitility. Throw an exception after the gate and observe how the `entered` latch can still pass while the outcome fails.

### Exercise D — Race Between @AfterEach and Worker

Build cleanup that deletes source orders. Write a flawed early-returning test so the listener tries reading the order after cleanup, then fix it with a completion barrier and isolated test data. Do not disrupt shared infrastructure outside a controlled test environment.

### Exercise E — Multiple Consumers

Assume an added billing module with `BillingQueries.hasReservation(id)`. Write a test requiring **both fulfillment READY and billing reservation**; remove the billing listener to demonstrate one succeeding branch is insufficient.

### Exercise F — CompletableFuture Completing Too Early

Compare a future completed on enqueue with one completed only after output has committed. Explain when `Future.get` is a valid barrier.

### Exercise G — Transaction Rollback

Use `TransactionTemplate` to publish an event and roll back T1. Verify producer data did not commit; explain why `await().until(!hasTask(id))` is a weak negative assertion.

### Exercise H — Duplicates / Replay

Publish the same event twice, try concurrently, and verify the handler is safe against unique constraints. If using a persistent registry, inject a consumer failure and resubmit/restart to check completion/recovery.

### Exercise I — Testcontainers and Teardown

Move consumer integration to PostgreSQL Testcontainers. Separate container startup from business waits, keeping the DB alive until tests finish or recovery scenarios are properly cleaned up.

### Exercise J — Architectural Verification and CI

Run `ApplicationModules.verify()`; intentionally import `orders.internal.persistence.OrderEntity` from `fulfillment` and verify the architecture test fails. Put both producer publication tests and consumer completion tests into the quality gate.

### Self-Assessment Questions

1. Does `@Test` returning guarantee `@ApplicationModuleListener` has finished running?
2. What does `PublishedEvents` prove?
3. Why does `verify(listener, timeout(...))` not prove T2 committed?
4. What milestone does a `CountDownLatch` placed at the start of a handler measure?
5. When should you use `Future.get` instead of Awaitility?
6. Why can `@AfterEach` cause a listener to fail?
7. Why should after-commit tests generally omit outer `@Transactional`?
8. Does one `READY` task prove duplicate/retry handling is completely safe?
9. Does HTTP `202 Accepted` mean the workflow completed?
10. Does an Awaitility timeout cancel the worker?
11. Why are both architectural verification and consumer integration required?
12. When there are two mandatory side effects, is waiting for one branch enough?

## 29. Checklist Before Letting a Test Finish

- [ ] Clearly defined the background work / business step that must finish.
- [ ] Completion barrier observes **final business state**, not just callback started.
- [ ] Assertions use the exact `orderId`/correlation ID of the current run.
- [ ] Consumer tests run a context with real listeners and real transactions.
- [ ] Producer T1 commits for real, not unintentionally rolled back by an outer test transaction.
- [ ] Finite timeouts with sensible poll intervals are used.
- [ ] No `Thread.sleep` guessing completion durations.
- [ ] `PublishedEvents` is used strictly as publication evidence.
- [ ] Mock/spy invocations are not mistaken for transaction commits.
- [ ] When contracts require multiple branches, the test awaits all required branches.
- [ ] `@AfterEach` and fixture cleanup never run before required workers finish.
- [ ] `@DirtiesContext`, executor shutdown, and container lifecycles are controlled.
- [ ] Worker exceptions have visibility via state/logs/registry.
- [ ] Tests distinguish business `FAILED` from observation timeouts.
- [ ] Test-controlled `CountDownLatch`/future helpers clean up in `finally` when needed.
- [ ] Duplicates, replays, and recovery have dedicated tests if promised.
- [ ] HTTP `202` is not treated as business completion.
- [ ] `ApplicationModules.verify()` runs in CI.
- [ ] Negative controls make consumer tests fail if the listener is removed.
- [ ] Quality gates actually execute tests and preserve diagnostic logs.

## 30. Key Takeaways

**Never letting tests finish before background tasks** means ensuring JUnit reports pass only after observing the **completion criterion** of mandatory work. An event published, callback invoked, enqueue future completed, or `Thread.sleep` elapsed can all **happen before** the consumer transaction commits. With Spring Modulith, `@ApplicationModuleListener` typically runs asynchronously after commit; the reliable approach is awaiting consumer-side data/state through public APIs using Awaitility, keyed by the exact correlation ID.

At the same time, keep `@AfterEach`, context/executor shutdown, Testcontainers, and failure paths lifecycle-safe. Use `@ApplicationModuleTest` + `PublishedEvents` for producer contracts, integration/reliability tests for consumer outcomes, and `ApplicationModules.verify()` for architectural boundaries. Combine them in CI quality gates to prevent **false positives** and asynchronous regressions.
