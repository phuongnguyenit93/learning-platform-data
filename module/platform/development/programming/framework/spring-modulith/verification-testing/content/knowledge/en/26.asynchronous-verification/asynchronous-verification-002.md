# How Do Event Publication and Listener Execution Differ?

> **Chapter:** Async verification  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Goal:** Distinguish a module publishing an event from another module executing its listener, verify the right transaction phases, side effects, and processing states in Spring Modulith, and put the necessary checks into CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the milestones: **producer publish**, **event dispatched**, **producer commit**, **listener invoked**, **consumer commit**, and **business completion**.
2. Explain the effect of `@EventListener`, `@Async`, `@TransactionalEventListener`, and `@ApplicationModuleListener` on execution timing, threads, and transactions.
3. Write `@ApplicationModuleTest` with `PublishedEvents` to verify the producer's event publication contract.
4. Write integration tests with Awaitility and a database to prove that an after-commit listener actually creates side effects in the consumer module.
5. Test rollback, listener failure, retry, and duplicate delivery without over-inferring beyond what assertions prove.
6. Distinguish the Event Publication Registry, event delivery, and business completion state; choose the right completion oracle.
7. Protect module boundaries with `ApplicationModules.verify()` and organize test layers in CI quality gates.

**Key question:** `orders` calls `publishEvent(new OrderPlaced(id))` and returns the ID. Does that prove `fulfillment` has created the delivery task? **No**, unless the dispatch contract, transactions, and consumer state have been verified with appropriate signals.

## 2. One Publish Call, Many Different Points in Time

Typical order model:

~~~mermaid
sequenceDiagram
    participant T as Test/HTTP client
    participant O as orders
    participant ODB as Orders DB
    participant PUB as Spring Event publisher
    participant L as fulfillment listener
    participant FDB as Fulfillment DB

    T->>O: placeOrder(customerId)
    O->>ODB: INSERT order in transaction T1
    O->>PUB: publishEvent(OrderPlaced)
    Note over O,PUB: Published does not guarantee T1 committed
    O->>ODB: Commit T1
    O-->>T: orderId
    PUB-->>L: Listener triggered per configuration
    L->>FDB: INSERT task in transaction T2
    L->>FDB: Commit T2
    T->>L: Query status by orderId
    L-->>T: Task exists
~~~

There are at least six milestones to distinguish:

| Milestone | Observation | Valid conclusion | Invalid conclusion |
| --- | --- | --- | --- |
| **P — Published** | Producer calls `publishEvent(...)` | Producer emitted the signal | Transaction committed, listener succeeded |
| **D — Dispatched** | Event multicaster delivers or schedules handling | Dispatching/scheduling occurred | Consumer work is finished |
| **C1 — Producer committed** | Order row readable after commit | Producer data is committed | Consumer side effect appeared |
| **L — Listener invoked** | Callback begins | Consumer received the invocation | Consumer transaction committed |
| **C2 — Consumer committed** | Task readable via a fresh query | Specific side effect persisted | Steps outside that task finished |
| **B — Business completed** | Terminal state/receipt per contract | Defined business stage finished | Steps outside the contract |

These are **independent claims**. A test observing P does not implicitly prove L or C2. Conversely, an integration test observing C2 proves the system reached the desired end result for that case, but does not necessarily prove durable event persistence across restarts.

### Completed What?

Suppose delivery has three steps:

~~~text
OrderPlaced
    -> create fulfillment task
    -> generate shipping label
    -> carrier delivers to customer
~~~

“Task created” may complete at C2, while “label ready” requires a carrier callback or receipt. Do not use a single `COMPLETED` label for all three stages when their contracts differ.

## 3. What Does ApplicationEventPublisher Itself Guarantee?

Spring provides `ApplicationEventPublisher`:

~~~java
publisher.publishEvent(new OrderPlaced(orderId));
~~~

This is an API to **publish an event** to the active application events infrastructure. The call itself does not guarantee:

- That the event has been durably persisted to a broker or event publication registry.
- That the current transaction has committed.
- That all listeners run on another thread.
- That all listeners succeeded without error.
- That consumer side effects can be read from another transaction.
- That the event will be delivered once or retried indefinitely.

At the same time, **never assume every listener always runs after `publishEvent` returns**. With a synchronous `@EventListener` and the default multicaster, the listener typically executes **during publication**, before the call returns.

**Key difference:** Publication is behavior of the **producer and event infrastructure**. Listener execution is behavior of the **consumer**; its timing depends on listener declarations, threads, transaction phases, and runtime configuration.

## 4. How Do @EventListener, @Async, and @ApplicationModuleListener Differ?

| Mechanism | Typical timing | Thread | Transaction | Testing implication |
| --- | --- | --- | --- | --- |
| `@EventListener` | When multicaster dispatches; usually right at publish | Usually same thread with synchronous multicaster | Does not wait for commit by default | Listener may run before producer transaction commits |
| `@Async @EventListener` | When executor picks up task | Executor thread when async is enabled | `@Async` does not enforce AFTER_COMMIT | Consumer may run before commit and errors do not automatically propagate back |
| `@TransactionalEventListener(AFTER_COMMIT)` | After transaction commit phase | Usually same commit thread unless async | Bound to transaction phase | Does not automatically open a new transaction for DB writes |
| `@ApplicationModuleListener` | Module listener pattern after commit | Typically asynchronous | Typically uses a new transaction for the listener | Suitable for module interaction, yet side effects still need testing |

The table above reflects common usage patterns. `ApplicationEventMulticaster`, executors, transaction managers, and library versions can be customized; always inspect actual configuration before relying on thread or timing details.

### 4.1. Synchronous @EventListener

~~~java
@Component
class AuditListener {

    @EventListener
    void on(OrderPlaced event) {
        // Typically invoked immediately during publishEvent(...)
        // if the multicaster uses the default synchronous mechanism.
    }
}
~~~

If the producer publishes inside transaction T1, this listener can run before commit. Exceptions from a synchronous listener can also affect the producer's call path, depending on the multicaster and error handler. Testing that the listener was called does not prove T1 committed.

### 4.2. @Async @EventListener

~~~java
@Component
class AsyncAuditListener {

    @Async
    @EventListener
    void on(OrderPlaced event) {
        // Runs on an executor when @EnableAsync is enabled.
    }
}
~~~

`@Async` determines **asynchronous execution**, not **transaction phase**. A task can be picked up by the executor before T1 commits. Therefore, never rely on `@Async @EventListener` alone to guarantee the consumer only sees committed producer data.

### 4.3. @TransactionalEventListener(AFTER_COMMIT)

~~~java
@Component
class AfterCommitAuditListener {

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // Handles only in the after-commit phase when an appropriate transaction exists.
    }
}
~~~

This snippet requires importing `org.springframework.transaction.event.TransactionPhase` and `org.springframework.transaction.event.TransactionalEventListener`. When there is no active transaction, such listeners normally **do not fire** unless `fallbackExecution = true` is set.

**Subtlety:** Invoking a callback in the `AFTER_COMMIT` phase does not automatically start a new transaction. Old transaction resources may still be bound to the thread, and database writes inside the callback may not commit as expected. If the consumer needs to write data, you must explicitly design a new transaction.

### 4.4. @ApplicationModuleListener

~~~java
@Component
class FulfillmentListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Handles the event following Spring Modulith's module listener model.
    }
}
~~~

`@ApplicationModuleListener` is a common shortcut combining the behavior of `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. It reduces boilerplate for independent after-commit listeners, but it **does not** automatically provide exactly-once delivery, idempotency, infinite retries, or business workflow completion.

## 5. Producer and Consumer Transactions Are Separate Boundaries

Typical pattern:

~~~text
T1 — orders:
    INSERT order
    publish OrderPlaced
    COMMIT

Event hand-off:
    dispatch or schedule listener
    (may wait for a thread)

T2 — fulfillment:
    INSERT fulfillment task
    COMMIT
~~~

If T1 rolls back after publishing, an `AFTER_COMMIT` listener should not run for an uncommitted transaction. If T1 commits but T2 fails, the order may exist while the fulfillment task has not been created.

~~~mermaid
flowchart LR
    P["Publish in T1"] --> C{"T1 committed?"}
    C -- "No" --> X["Do not run<br/>AFTER_COMMIT callback"]
    C -- "Yes" --> L["Trigger listener"]
    L --> T{"T2 committed?"}
    T -- "Yes" --> S["Side effect persisted"]
    T -- "No" --> F["Consumer failure<br/>needs observation and recovery"]
~~~

Therefore, tests must separate:

1. **Publisher contract tests** observing emitted events.
2. **After-commit consumer tests** observing side effects after T2 commits.
3. **Rollback/failure tests** checking what happens when T1 or T2 does not succeed.

A single assertion on events in `PublishedEvents` cannot replace these three checks.

## 6. Case Study: orders Publishes Event, fulfillment Receives Event

Assumed Spring Boot application structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java                   # Public API
│   ├── OrderPlaced.java                    # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java             # Public API
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

Under Spring Modulith's default module detection, `orders` and `fulfillment` are application modules. Types in the root package form the default public API; the `internal` package belongs to private implementation.

In this example:

- `OrderCommands.place(customerId)` creates an order and returns a `UUID`.
- The producer publishes `OrderPlaced(orderId)` inside the order creation transaction.
- The consumer receives the event after commit and saves a fulfillment task.
- `FulfillmentQueries.hasTask(orderId)` confirms the task exists via the consumer's API.
- **Stage completion point** is when the task is committed and readable; no physical delivery promise is implied yet.

## 7. Implementing the Producer and Public Event API

### 7.1. Application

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

`@EnableAsync` enables Spring async execution. Real projects need executor, exception handling, and capacity configuration; enabling async does not mean having a durable queue.

### 7.2. API and Event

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

Events should carry only necessary immutable data, without exposing JPA entities or repository implementations to consumer modules.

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
@Table(name = "shop_orders")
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

The example uses Java 17+ and JPA supporting `GenerationType.UUID`. Projects using another ID type can substitute it without changing publish–listener semantics.

### 7.4. Service Publishing Inside T1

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
        UUID orderId = saved.getId();

        publisher.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
~~~

**Important:** `publishEvent(...)` is called **inside T1**, while transaction commit managed by the Spring proxy happens at the method boundary. `return orderId` does not guarantee `fulfillment` has persisted the task.

## 8. Implementing the Consumer and Side-Effect Observation Point

### 8.1. Public Query API

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    boolean hasTask(UUID orderId);
}
~~~

### 8.2. Task Entity and Repository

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

Choosing `orderId` as the primary key prevents two rows with the same ID in the database. That **does not automatically ensure** the handler behaves safely when two duplicate events arrive concurrently; section 15 covers race risks.

### 8.3. After-Commit Listener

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

The **listener invoked** milestone happens when `on(...)` starts. The **consumer committed** milestone happens after the handling transaction finishes. Even after `tasks.save(...)` returns, transaction T2 can still fail or roll back afterward.

### 8.4. Fulfillment Query Service

**`src/main/java/com/example/shop/fulfillment/internal/FulfillmentQueryService.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.internal.persistence.FulfillmentTaskRepository;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public boolean hasTask(UUID orderId) {
        return tasks.existsById(orderId);
    }
}
~~~

Other modules only need to know `FulfillmentQueries`, without importing JPA repositories under `fulfillment.internal`. Integration tests should also use the public API when observing cross-module outcomes.

## 9. Testing Publication with @ApplicationModuleTest and PublishedEvents

The test lives in the `orders` module package:

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-publish;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_correct_order_placed_event(
            PublishedEvents events) {
        UUID orderId = orders.place("CUS-PUB");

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

`PublishedEvents` observes events published by the producer during the test. This is a **producer contract test**.

**What it proves:**

- The producer service is initialized under Spring's module test support.
- A valid order creation command publishes an `OrderPlaced` with the matching `orderId`.
- Invalid input is rejected before publishing as coded in the example.

**What it does not prove:**

- That the `fulfillment` listener was bootstrapped and executed.
- That transaction T1 committed at the moment the event was observed.
- That the consumer task was saved.
- That the event is durably persisted and replayed after restart.
- That **exactly one** event was published.

`anySatisfy(...)` only checks that **at least one event matches**. If the contract is exactly one event per order, add a cardinality assertion using the `PublishedEvents` API in your version.

### Negative Control for the Producer

In a practice branch, temporarily remove the `publisher.publishEvent(...)` line and run the test above. The test must fail; then restore it. This proves the test is not merely verifying the ID returned by the service.

## 10. Testing Execution with Integration Tests and Awaitility

To prove consumer side effects, load both modules and use real transactions and a real database.

**`src/test/java/com/example/shop/OrdersFulfillmentIntegrationTest.java`**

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

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@TestPropertySource(properties = {
        "spring.datasource.url=jdbc:h2:mem:orders-fulfillment;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver",
        "spring.jpa.hibernate.ddl-auto=create-drop"
})
class OrdersFulfillmentIntegrationTest {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void creates_task_after_producer_commit() {
        UUID orderId = orders.place("CUS-CONSUMER");

        await()
                .atMost(Duration.ofSeconds(10))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(fulfillment.hasTask(orderId))
                                .isTrue());
    }
}
~~~

### Why Does This Test Have Broader Evidentiary Scope?

- Calls the **real producer bean**.
- Producer T1 commits on its own at the proxy boundary.
- The consumer's `@ApplicationModuleListener` is registered by Spring.
- The consumer has its own repository and transaction.
- Awaitility waits for **readable state** via the consumer module's API.
- The assertion checks the exact `orderId`, avoiding stale tasks from other tests.

If the publisher still emits the event while the listener annotation is removed, `OrderPublicationTest` can still pass; the consumer test above will time out. This directly demonstrates that the two test types prove **two different claims**.

### Why Not Put @Transactional on the Test?

In an integration test calling services directly, if the test method has `@Transactional`, `orders.place(...)` with default propagation can join the test's transaction. Spring Test typically rolls back that transaction after the test; `AFTER_COMMIT` listeners will then not run. Therefore, the test above **omits `@Transactional`** so the service call commits for real.

If a test sends HTTP requests to an embedded server, the server transaction differs from the test client transaction. Understand those boundaries before choosing rollback or cleanup strategies.

### Why Not Use Thread.sleep?

`Thread.sleep(1000)` waits a fixed duration without observing any condition. It can be unnecessarily slow on fast machines and too short in CI. Awaitility with a 10-second deadline succeeds as soon as the task appears and fails if it does not, providing a much clearer signal.

## 11. Verifying Listener Started but Not Yet Completed

A test that only verifies callback invocation can pass while transaction T2 has not yet committed. You can demonstrate this with an execution-ordering test.

### Extracting a Task Creation Port

Refactor the listener to call an internal port:

~~~java
// Illustrates a separate refactor; directly replaces the listener in section 8.
interface TaskCreator {
    void createTask(UUID orderId);
}

@Component
class OrderPlacedListener {

    private final TaskCreator creator;

    OrderPlacedListener(TaskCreator creator) {
        this.creator = creator;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        creator.createTask(event.orderId());
    }
}
~~~

The production implementation performs the database write. A test-only wrapper can use two `CountDownLatch` instances:

- `entered`: signals that the listener reached the port.
- `release`: pauses the listener before writing the side effect, opening only when the test allows.

### Experiment Pseudocode

~~~java
// Pseudocode: test fixture gate exposes the methods below;
// do not copy directly without implementing the test port and delegate.
gate.pauseNextCall();

UUID id = orders.place("CUS-CONTROLLED");
gate.awaitEntered();

assertThat(fulfillment.hasTask(id)).isFalse();
// Callback has started, but the side effect has not committed yet.

gate.release();

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(fulfillment.hasTask(id)).isTrue());
~~~

When implementing this, **always release the latch in a `finally` block** so an assertion failure does not deadlock the executor. The fixture must delegate to the real persistence implementation after release.

**Lesson:** “Listener invoked” and “task committed” are two facts observable at **two different times**. If business completion requires the task to exist, asserting callback invocation is premature.

## 12. Rollback After Publication: Common Inference Error

A transaction can publish an event and then roll back:

~~~text
BEGIN T1
    INSERT order
    publish OrderPlaced
    error occurs
ROLLBACK T1
~~~

With an `AFTER_COMMIT` listener, the consumer should not create a task for an uncommitted order. Yet `PublishedEvents` may already have observed the event before rollback — which is completely consistent with what that collection represents.

### Triggering an Intentional Rollback

Snippet inside an integration test:

~~~java
@Autowired
TransactionTemplate transactions;

@Test
void rollback_after_publication() {
    UUID id = transactions.execute(status -> {
        UUID created = orders.place("CUS-ROLLBACK");
        status.setRollbackOnly();
        return created;
    });

    assertThat(id).isNotNull();

    // Add an appropriate public query API or fixture
    // to prove the orders row was rolled back.
}
~~~

Note: This is a **rollback-triggering snippet**, not a complete test proving the absence of listener side effects. A complete test must:

1. Confirm the producer database **no longer has the order row** after rollback.
2. Verify the listener uses `AFTER_COMMIT` and does not enable out-of-transaction fallback execution unless intended.
3. Observe via an appropriate synchronization mechanism or meaningful publication state.
4. Never conclude “it will never happen later” from a single immediate negative assertion.

### Weak Negative Assertions

~~~java
// Does not prove the listener will not run later:
assertThat(fulfillment.hasTask(id)).isFalse();
~~~

A misconfigured async task might simply not have run when the assertion executed and still insert the row moments later. Reliable negative tests need transaction-phase/lifecycle design, state tracking, or task control to avoid false positives.

## 13. Listener Failure: Producer Returned ID but Consumer Failed

In asynchronous event processing, a consumer exception can occur **after** the producer responds. Consequently:

- Producer commit success does not mean T2 succeeded.
- A listener exception is not necessarily propagated back to the original request.
- Logging, alerting, pending publications, and retry/resubmission mechanisms may be needed.
- Business status must reflect that the consumer has not finished if it is a mandatory step.

~~~mermaid
flowchart TD
    A["Producer commits"] --> B["Listener starts"]
    B --> C{"Consumer succeeds?"}
    C -- "Yes" --> D["T2 commits"]
    D --> E["Task observable"]
    C -- "No" --> F["T2 rollback / error"]
    F --> G{"Recovery mechanism?"}
    G -- "Yes" --> H["Pending / retry / resubmit"]
    G -- "No" --> I["Needs dedicated error handling"]
~~~

**Important:** This diagram shows possible handling paths; it does not promise Spring retries indefinitely out of the box. Retry behavior depends on the event publication registry, adapter, version, resubmission policy, and error configuration.

### Failure Injection Test

A good reliability test can:

1. Make a consumer dependency throw an exception on the first call.
2. Create an order and commit T1.
3. Confirm the order still exists.
4. Confirm the consumer did not commit a broken task; the failure is recorded.
5. When a supporting registry is present, verify the publication is in pending state per adapter semantics.
6. Clear the fault and resubmit via the configured mechanism; wait for the task to appear eventually.
7. Verify idempotency and publication completion as appropriate.

**Do not mock the listener itself and verify a single call** to claim you tested rollback, retries, or durable delivery. Mocks are useful for narrow logic, but they do not run the real transaction/event infrastructure.

## 14. Event Publication Registry Differs from Business Completion

Spring Modulith provides an **Event Publication Registry** and storage adapters to track event publications for eligible listeners. Distinguish:

| Evidence | Layer | What is proven |
| --- | --- | --- |
| `PublishedEvents` contains event | Producer test | Producer published the event |
| Publication recorded | Registry, if present | A tracking record exists for the publication |
| Publication marked completed | Registry | Listener execution path finished per registry semantics |
| Fulfillment task exists after commit | Consumer/database | Task creation step succeeded |
| External job returns terminal receipt | External service | External business step completed |

### Registry Completed While External Job Still Running

~~~text
Listener receives OrderPlaced
   -> POST create-label to shipping provider
   -> provider returns 202 Accepted + jobId
   -> listener saves jobId, returns
   -> registry may mark listener handling completed
   -> external job still running
   -> label-ready callback arrives later
   -> "label ready" business step only now completes
~~~

If the completion criterion is **label ready**, the test must observe the callback/receipt or final business state, not just registry completion.

**Do not assume:** Adding `@ApplicationModuleListener` automatically provides persistent storage across restarts, infinite resubmission, exactly-once delivery, or specific retention rules. Verify the exact dependencies/adapters and operational policies.

## 15. Retry, Duplicate Delivery, and Idempotency

An event can be processed again due to retries, replays, or concurrency. The sample handler in section 8 uses:

~~~java
if (!tasks.existsById(event.orderId())) {
    tasks.save(new FulfillmentTask(event.orderId()));
}
~~~

This illustrates the happy path and is **not sufficient to guarantee safe idempotency under concurrent delivery**.

~~~text
Listener A: existsById(42) -> false
Listener B: existsById(42) -> false
Listener A: INSERT(42) -> commit
Listener B: INSERT(42) -> unique constraint violation
~~~

The primary key prevents duplicate rows, but listener B can fail and keep being retried. **“Only one row exists in the end” does not prove the handler handles duplicates cleanly without errors.**

| Risk | Recommended test | Oracle |
| --- | --- | --- |
| Sequential redelivery | Consumer integration | One task; reprocessing causes no uncontrolled errors |
| Concurrent duplicates | Concurrency + real DB | No duplicate business effects; valid retry state |
| Mid-way consumer failure | Failure/retry integration | Already-committed side effects are not repeated |
| Late stale event | Ordering/version test | Newer state is not overwritten erroneously |
| Restart before completion | Persistent registry recovery | Pending publication can recover if promised |
| Client retries order creation | API idempotency test | Same idempotency key does not create two orders |

Designs may use unique constraints, upserts, duplicate-key recovery, event ID/version checks, and deduplication tables. Choices depend on the database and contract. “Exactly-once **business effect**” generally requires idempotency at the point where side effects are written, rather than inferring it from event delivery.

## 16. Correlation IDs and Trustworthy Completion Signals

A weak test might only assert that **some task exists**:

~~~java
// Wrong: could be a task from an earlier test.
assertThat(fulfillment.countTasks()).isGreaterThan(0);
~~~

A targeted test:

~~~java
UUID orderId = orders.place("CUS-" + UUID.randomUUID());

await().untilAsserted(() ->
        assertThat(fulfillment.hasTask(orderId)).isTrue());
~~~

Rules to remember:

- Query by the exact `orderId` just created.
- Use isolated fixtures/test data per run.
- For multi-step workflows, emit a `workflowId` or `correlationId` linking logs/traces/events.
- Never assume the first ID is 1 or that the database is always empty.
- Distinguish correlation ID (tracing) from idempotency key (preventing duplicate creation).
- Control parallel tests, datasources, and transaction isolation.

You can instrument logs like this:

~~~text
orderId=...
producerCommitted=true
eventType=OrderPlaced
listenerStarted=true
consumerCommitted=false
publicationState=PENDING
lastFailure=...
elapsedWaitMs=...
~~~

This is an **application-added logging pattern**, not fields Spring Modulith logs verbatim by default. Avoid logging unnecessary sensitive information.

## 17. Choosing the Test Type for the Evidence You Want

| Claim | Suitable test | Assertion | Unproven |
| --- | --- | --- | --- |
| Producer selects right event per business rules | Unit test | Event factory/decision | Event infrastructure |
| Producer actually publishes `OrderPlaced` | `@ApplicationModuleTest` + `PublishedEvents` | Type, payload | Consumer execution |
| Consumer runs after commit | Integration with transactions and listener | Post-commit side effect | Durable restart |
| Task is truly persisted | DB integration + Awaitility | Public query reads task | External shipping job |
| Duplicate events do not multiply side effects | Concurrency/reliability | Unique effect and failure handling | All production faults |
| Publications recover across restarts | Durable registry/recovery test | Pending → recovered | External broker if untested |
| HTTP client observes outcome | `@SpringBootTest(RANDOM_PORT)` | Response + eventual state | Browser or external services |
| Module dependencies are valid | `ApplicationModules.verify()` | No API violations/cycles | Listener behavior |
| PostgreSQL constraints behave properly | Testcontainers with PostgreSQL | Real transactions/unique constraints | External provider |

Spring Modulith also provides a `Scenario` utility supporting certain event-testing scenarios in module tests. Use the API matching your version and **choose wait conditions matching your claim**. Waiting to observe an event does not substitute for waiting for the consumer's committed side effect.

## 18. Architectural Boundaries of Typed Events Across Modules

Runtime events often flow from `orders` to `fulfillment`, yet the static Java dependency is `fulfillment → orders` because the listener imports `OrderPlaced`.

Allowed:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

Illegal under default boundaries:

~~~java
// Consumer must not import the producer's JPA implementation.
import com.example.shop.orders.internal.persistence.OrderEntity;
~~~

Architecture verification test:

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void application_module_dependencies_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ApplicationModules.verify()` detects dependency cycles, references outside module APIs, and `allowedDependencies` whitelist violations if declared. It does **not** verify that listeners ran or DB changes committed.

If `fulfillment` may only depend on `orders`, declare:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Update this boundary through reviewed architectural decisions; never open the whitelist just to make a test pass. If using `@NamedInterface` for a dedicated event package, configure the interface name and corresponding dependency.

## 19. Databases and Testcontainers: When Transaction Semantics Are a Risk

H2 may suffice for illustrative module/integration examples. However, SQL dialects, locking, isolation levels, and unique constraints in PostgreSQL/MySQL can differ from H2.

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
class FulfillmentPostgresIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Inject OrderCommands and FulfillmentQueries;
    // use the same consumer oracle as in section 10.
}
~~~

This is a **configuration skeleton**; it still needs test methods and Spring Boot Testcontainers, Testcontainers Jupiter/PostgreSQL, JDBC driver, and container runtime dependencies. `@ServiceConnection` is supported from Spring Boot 3.1+; verify compatible versions.

If production uses Flyway/Liquibase, key tests should run real migrations. When testing recovery across restarts, persistent storage must outlive stopping and restarting the application.

### Illustrative Dependency Configuration

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.modulith:spring-modulith-starter-core")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
    testRuntimeOnly("com.h2database:h2")

    // When needed:
    // testImplementation("org.awaitility:awaitility")
    // testImplementation("org.springframework.boot:spring-boot-testcontainers")
    // testImplementation("org.testcontainers:junit-jupiter")
    // testImplementation("org.testcontainers:postgresql")
    // runtimeOnly("org.postgresql:postgresql")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This is an illustrative dependency snippet, **not a complete build script**, and does not automatically enable a durable Event Publication Registry adapter.

## 20. Troubleshooting: Event Exists, Consumer Did Not Succeed

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| `PublishedEvents` has event, no task | Consumer not bootstrapped/not registered | Check context and listener annotations |
| Consumer runs before T1 commits | `@Async @EventListener` without AFTER_COMMIT | Inspect transaction phase |
| `@Transactional` test does not trigger listener | Test rolls back; no commit | Let producer transaction commit for real |
| Listener invoked, no task visible | T2 rolled back, SQL error, wrong query ID | Check exceptions, DB, and correlation |
| Plain listener breaks producer | Error raised during synchronous dispatch | Check multicaster/error handling |
| Async listener fails yet HTTP still succeeds | Error does not propagate to producer request | Inspect logs/registry/business state |
| Transactional listener skips outside T1 | No transaction to attach to | Check fallback or create transaction |
| Registry completed, external job still running | Listener only enqueued | Track terminal receipt |
| Duplicate event breaks listener | Unhandled unique conflict | Upsert/duplicate recovery |
| Flaky Awaitility timeouts | Executor, DB, or shared fixture | Wait on exact ID, log details |
| H2 passes, PostgreSQL fails | Different dialect/isolation/constraints | Production-like Testcontainers |
| Integration passes, architecture fails | Import crosses API package | Fix dependency, keep `verify()` |

When a test times out, do not merely increase `atMost`. Confirm T1 committed, the event was published, the listener was registered/invoked, T2 committed, and the query checks the right ID; if a registry is present, inspect pending/completed state per adapter semantics.

## 21. CI Quality Gates by Evidence Boundary

~~~mermaid
flowchart LR
    PR["Pull request"] --> A["Unit + architecture"]
    A --> P["Publisher module tests"]
    P --> C["After-commit consumer integration"]
    C --> R["Retry / idempotency / recovery"]
    R --> E["Critical HTTP E2E"]
    E --> G{"Required gates green?"}
    G -- "Yes" --> M["Merge/release"]
    G -- "No" --> F["Investigate and fix"]
~~~

| Gate | Evidence | When to run |
| --- | --- | --- |
| Unit | Publish decision rules and validation | Every PR |
| `ApplicationModules.verify()` | Valid dependencies/packages | Every PR, mandatory |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer emits expected event/payload | Every PR affecting events |
| Consumer integration | After-commit listener creates real side effects | Critical business flows |
| Reliability/registry | Retries, duplicates, durable recovery | When system promises reliability |
| PostgreSQL/Testcontainers | Production-like transactions/constraints | When database semantics matter |
| HTTP E2E | Client observes flow via entry point | Selected critical journeys |

Separating fast jobs from infrastructure jobs can improve feedback speed, but mandatory tests must actually run before merge/release per policy. Do not use passing producer tests to skip consumer integration tests.

### Criteria for Concluding “Tested”

A good CI report states clearly: **which event was published**, **which listener was triggered**, **which post-commit side effect was observed**, **which ID was correlated**, **which failure modes were exercised**, and **what remains unproven**. Never report “async test passed” when assertions only checked a callback.

## 22. Practice Exercises

### Exercise A — Distinguish the Milestones

Order and describe the relationship between producer publish, dispatch, T1 commit, listener invocation, T2 commit, and business completion. For each milestone, name an observable assertion or data source.

### Exercise B — Compare Annotations

Switch `@ApplicationModuleListener` to synchronous `@EventListener`, then to `@Async @EventListener` in a practice branch. Analyze execution order and whether the listener can run before commit. Restore the mechanism that satisfies business requirements.

### Exercise C — Negative Control for Publisher

Temporarily remove `publisher.publishEvent(...)` and run `OrderPublicationTest`. The test must fail. Restore it, try changing the event payload to the wrong ID, and confirm the assertion catches it.

### Exercise D — Negative Control for Consumer

Temporarily remove `@ApplicationModuleListener` or inject an error inside the listener. The producer test with `PublishedEvents` can still pass, while `OrdersFulfillmentIntegrationTest` must fail to observe the task. Explain why there is no contradiction.

### Exercise E — Controlled Callback Blocking

Use two latches or a controlled port as in section 11. Verify the callback has started while the side effect has not yet committed; release and wait for the task to appear. Never use a fixed `Thread.sleep` guess, and always release in `finally`.

### Exercise F — Rollback After Publish

Use `TransactionTemplate` to start T1, publish the event, and roll back. Confirm the producer row does not commit; then design evidence that the `AFTER_COMMIT` listener does not process an invalid side effect. Explain why an immediate negative assertion is insufficient.

### Exercise G — Redelivery and Recovery

Have the same `OrderPlaced` processed twice sequentially and then concurrently; verify no duplicate side effects occur and the handler does not retry indefinitely on unique violations. If a persistent registry is configured, simulate a consumer failure and test resubmission/restart per adapter.

### Exercise H — Protect Public Event API

Run `ApplicationModules.verify()`. Intentionally import `orders.internal.persistence.OrderEntity` from `fulfillment`, verify the architecture test fails, and fix it to use only `orders.OrderPlaced`.

### Self-Assessment Questions

1. Does `publishEvent(...)` returning always mean listeners have finished?
2. Why can a synchronous `@EventListener` callback run before `publishEvent(...)` returns?
3. Does `@Async` guarantee the listener waits for T1 to commit?
4. Does `@TransactionalEventListener(AFTER_COMMIT)` automatically create a new DB write transaction?
5. Does `@ApplicationModuleListener` automatically guarantee events survive restarts or exactly-once delivery?
6. What two distinct questions do `PublishedEvents` and consumer-side integration tests answer?
7. Why is listener invoked not equivalent to consumer committed?
8. Why is registry completed not necessarily external job completed?
9. Does a unique constraint alone make a handler safe under concurrent duplicate delivery?
10. Why are architecture tests still required even when integration tests pass?

## 23. Checklist Before Concluding a Listener Has Finished Processing

- [ ] Identified whether the claim is published, invoked, committed, or business completed.
- [ ] Explicitly know the listener type, transaction phase, and thread/executor used.
- [ ] Producer publication tests are used only as evidence of publication.
- [ ] Consumer integration tests run the real listener and observe post-commit state.
- [ ] Assertions use the exact correlation ID of the current run.
- [ ] After-commit tests are not wrapped by a default rollback test transaction.
- [ ] Async tests wait on conditions with timeouts rather than fixed `Thread.sleep`.
- [ ] Negative controls exist for forgotten publication and unregistered listeners.
- [ ] Rollback and listener failures are tested in the proper phase.
- [ ] Idempotency/retries are tested if events can be redelivered.
- [ ] Durable publication is claimed only after testing the adapter, storage, and restarts.
- [ ] Registry completion and business completion are not conflated.
- [ ] Public event APIs and allowed dependencies are protected by `ApplicationModules.verify()`.
- [ ] Critical tests run in CI and are not skipped.

## 24. Key Takeaways

**Event publication** is the producer emitting a signal; **listener execution** is the consumer being triggered to process that signal. Synchronous listeners can run right inside the publish call; asynchronous listeners usually run later; after-commit listeners depend on transaction outcome. **No publish signal, scheduling event, or callback-started signal proves on its own that a consumer's side effect has committed.**

In Spring Modulith, use `@ApplicationModuleTest` + `PublishedEvents` to verify the producer, integration tests with `@ApplicationModuleListener`, Awaitility, and the database to verify the consumer, and reliability tests when retries, duplicates, or restart recovery are required. Combine `ApplicationModules.verify()` with CI quality gates to protect **both event behavior and module architectural boundaries**.
