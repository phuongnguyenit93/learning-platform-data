# Testing Races Between Events and Transaction Commit

> **Chapter:** Async verification  
> **Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Reproducing and verifying the **time window between publishing an event and the producer transaction committing/rolling back**. The evidence required is not merely “event was emitted” or “test eventually passed”, but that **consumers never read uncommitted data, never create side effects for rolled-back transactions, and still process events after commit**.

## 1. Exact Verification Questions

Suppose the `orders` module saves an order and publishes `OrderPlaced`; the `fulfillment` module reads order data or builds a projection from the event. Reasonable-looking code:

~~~java
@Transactional
public void placeOrder(UUID id) {
    orders.save(new OrderEntity(id));
    events.publishEvent(new OrderPlaced(id));
}
~~~

If the handler uses `@Async @EventListener`, the consumer thread **can run right when `publishEvent(...)` is called**, while producer transaction T1 has not committed yet. A consumer on another transaction/connection will not see T1's row under `READ_COMMITTED` isolation. One run may succeed because T1 commits before the worker reads; another run fails because the worker beats the commit.

This lesson focuses on proving these claims:

1. **P1 — Uncommitted data is not committed-visible:** After `saveAndFlush` and `publishEvent` yet before T1 commits, an independent `READ_COMMITTED` read transaction must not see the order.
2. **P2 — Consumers requiring committed data must not process business work before commit:** An after-commit transactional listener must not initiate side effects while T1 is still open.
3. **P3 — On successful commit:** The relevant event is received and consumer side effects eventually become readable.
4. **P4 — On rollback:** `AFTER_COMMIT` listeners must not trigger for the aborted transaction.
5. **P5 — No false positives:** Tests do not equate `PublishedEvents`, `listener invoked`, or `Thread.sleep` with commit, and never stop before consumer outcomes are verified.

**Crucial academic point:** An immediate negative assertion like `assertThat(taskExists(id)).isFalse()` while T1 is open is only **a single snapshot**. It does not prove every scheduling order is safe; you need a **controlled commit gate**, event phase probes, rollback tests, and post-commit conditions.

## 2. Where Does the Race Sit on the Timeline?

~~~mermaid
sequenceDiagram
    participant C as Test/Caller
    participant T1 as orders T1
    participant DB as PostgreSQL
    participant EV as Event infrastructure
    participant T2 as fulfillment T2

    C->>T1: place(id)
    T1->>DB: INSERT + FLUSH (uncommitted)
    T1->>EV: publish OrderPlaced(id)
    Note over T1,EV: Danger window: event emitted, T1 uncommitted
    opt @Async @EventListener without commit phase
        EV-->>T2: May schedule immediately
        T2->>DB: SELECT order(id) on another connection
        DB-->>T2: Empty under READ_COMMITTED
    end
    T1->>DB: COMMIT
    opt After-commit @ApplicationModuleListener
        EV-->>T2: Dispatch after COMMIT
        T2->>DB: INSERT fulfillment_task
        T2->>DB: COMMIT T2
    end
    T1-->>C: place completes
    C->>DB: Query fulfillment(id) until READY
~~~

There are at least **two distinct timing decisions**:

- **Event publication timing:** When the producer invokes `publishEvent` inside T1.
- **Listener execution timing:** When the handler is allowed to run based on transaction phase and async executor.

Spring Modulith's `@ApplicationModuleListener`, in supporting versions, composes an **`AFTER_COMMIT` transactional listener, asynchronous dispatch, and a new transaction**. That differs from plain `@Async @EventListener`. Always inspect project dependencies, configuration, and versions; never treat an annotation name as sole proof while skipping integration tests.

### Observable State Table

| Moment | Order in T1 | Order read from independent T2 | Fulfillment task | Valid behavior |
| --- | --- | --- | --- | --- |
| Before save | Not present | Not present | Not present | Normal |
| After `saveAndFlush`, before commit | Flushed, uncommitted | Invisible under `READ_COMMITTED` | Absent for after-commit listener | Normal |
| After `publishEvent`, T1 still open | Still uncommitted | Invisible | **Not yet created by AFTER_COMMIT handler** | Window to test |
| After T1 commits, before T2 | Committed | Visible | May not exist yet | Valid eventual lag |
| After T2 commits | Committed | Visible | Matching ID, state | Success |
| T1 rolls back | No committed row | Absent | Not created by T1's AFTER_COMMIT event | Must guard |

**`flush ≠ commit`.** `saveAndFlush` forces JPA to send SQL, ensuring the test genuinely probes a row written inside the transaction yet invisible to other transactions. Calling `save` alone can defer SQL until commit and weaken the experiment.

## 3. A Race-Prone Anti-Pattern: @Async @EventListener

~~~java
@Component
class UnsafeOrderListener {

    private final OrderQueries orders;

    UnsafeOrderListener(OrderQueries orders) {
        this.orders = orders;
    }

    @Async
    @EventListener
    void on(OrderPlaced event) {
        // Another thread does not inherit transaction T1.
        if (!orders.exists(event.orderId())) {
            throw new IllegalStateException(
                    "Order not visible yet: " + event.orderId());
        }
    }
}
~~~

When the producer publishes inside T1:

- `@EventListener` is normally invoked at publication time.
- `@Async` hands execution to an executor; **the new thread does not automatically join transaction T1**.
- If the consumer queries before commit, the authoritative source can return empty.
- If the executor is busy and runs after commit, tests pass “by luck”.

### A Non-Async Anti-Pattern Can Fail Too

~~~java
@EventListener
@Transactional(propagation = Propagation.REQUIRES_NEW)
void on(OrderPlaced event) {
    // T1 is suspended; T2 uses a separate transaction.
    // T2 may not see uncommitted inserts from T1.
    assertOrderCommitted(event.orderId());
}
~~~

With `REQUIRES_NEW` before T1 commits, independent read queries miss the row; on PostgreSQL `READ_COMMITTED`, this is expected behavior. Conversely, a synchronous `@EventListener` running directly inside T1 can read T1's own uncommitted write and create a **false positive** regarding commit.

**Never fix this with `Thread.sleep(500)` inside the handler.** Delays only shift race probabilities; choose **after-commit** semantics and test the actual time window.

## 4. Contract to Protect with Tests

Before writing Java code, define the contract clearly:

~~~text
Given:
  - unique orderId generated by the test
  - orders saves row inside T1
  - publish OrderPlaced inside T1

When:
  - T1 is held open after publish
Then:
  - independent READ_COMMITTED reader does not see the order
  - after-commit phase probe has not been called
  - fulfillment side effect is not visible yet

When:
  - T1 is allowed to commit
Then:
  - orders row is visible
  - AFTER_COMMIT probe has been called
  - fulfillment task eventually becomes visible via public API

When:
  - Another T1 rolls back after publish
Then:
  - orders row is not visible
  - AFTER_COMMIT probe is not called
  - AFTER_ROLLBACK probe records rollback
  - no fulfillment task exists for the rolled-back ID
~~~

Do not treat “consumer invocation did not occur within 200 ms” as absolute proof. Observed absence is bounded; **transaction phases and a test-controlled timeline** are the real foundation.

### Choosing IDs and Observation Points

To keep tests isolated and correlation easy, the example uses a caller-supplied `UUID` as an **idempotency / order request ID**:

~~~java
UUID id = UUID.randomUUID();
orders.place(id, "CUS-" + id);
~~~

Production may generate IDs inside the service; in that case use a safe test hook to capture the ID prior to commit. Caller-supplied UUIDs here simply ensure the test knows exactly which entity sits inside T1 while paused.

## 5. Module Structure for Race Testing

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java             # Public write API
│   ├── OrderQueries.java              # Public committed-read API
│   ├── OrderPlaced.java               # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── OrderQueryService.java
│       ├── CommitWindow.java           # Internal test seam
│       └── persistence/
│           ├── OrderEntity.java
│           └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java        # Public API for oracle
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        └── persistence/
            ├── FulfillmentTask.java
            └── FulfillmentTaskRepository.java
~~~

**Boundary:** `fulfillment` imports only public `orders.OrderPlaced`; it never touches `orders.internal.persistence.OrderRepository`. The race test resides in `com.example.shop.orders.internal` so it can inject a **test-only gate** at the producer's internal seam, while asserting outcomes through `orders.OrderQueries` and `fulfillment.FulfillmentQueries`.

### A Test Seam Is Not a Production Delay

`CommitWindow.afterEventPublished(id)` is an internal port whose production implementation is a **no-op**. In integration tests, override it with a latched gate to hold T1 open right after publishing. This is far more deterministic than putting `Thread.sleep` in production code or altering global delays.

**Never enable the gate in production.** Never use it to alter event contracts; it exists strictly so tests can control scheduling right at the boundary under verification.

## 6. Source Code: Producer Public APIs and Entities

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

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    void place(UUID orderId, String customerId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderQueries.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderQueries {
    boolean exists(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

**`src/main/java/com/example/shop/orders/internal/persistence/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal.persistence;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    public OrderEntity(UUID id, String customerId) {
        this.id = id;
        this.customerId = customerId;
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

### Why Caller-Supplied IDs?

Caller-supplied IDs let tests know the exact `orderId` **before** T1 commits without reading through an invisible JPA entity. Primary/unique keys prevent duplicate creation. If the application already uses server-generated IDs, preserve that design and adapt the test gate to capture the ID; never change business APIs merely to run race tests.

## 7. Placing the Test Gate Precisely Inside T1

**`src/main/java/com/example/shop/orders/internal/CommitWindow.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.stereotype.Component;

interface CommitWindow {
    void afterEventPublished(UUID orderId);
}

@Component
class NoOpCommitWindow implements CommitWindow {

    @Override
    public void afterEventPublished(UUID orderId) {
        // Production: intentionally no-op.
    }
}
~~~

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

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final CommitWindow window;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            CommitWindow window) {
        this.repository = repository;
        this.publisher = publisher;
        this.window = window;
    }

    @Override
    @Transactional
    public void place(UUID id, String customerId) {
        if (id == null || customerId == null
                || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "orderId/customerId required");
        }

        repository.saveAndFlush(new OrderEntity(id, customerId));
        publisher.publishEvent(new OrderPlaced(id));

        // Important: still inside the @Transactional method.
        // Transaction T1 has not committed here yet.
        window.afterEventPublished(id);
    }
}
~~~

**Key detail to preserve:** The Spring transaction interceptor can only complete commit after the `place(...)` body returns normally. While `window.afterEventPublished(id)` blocks, T1 stays open; `saveAndFlush` sent SQL without committing.

If you move the gate **outside the `@Transactional` method** or pause after the proxy returns, the test no longer examines the pre-commit window. If the test carries an outer `@Transactional`, the proxy will not commit T1 on return: avoid outer test transactions here.

### Public Query Opening Its Own Read Transaction

**`src/main/java/com/example/shop/orders/internal/OrderQueryService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderQueries;
import com.example.shop.orders.internal.persistence.OrderRepository;

@Service
class OrderQueryService implements OrderQueries {

    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public boolean exists(UUID orderId) {
        return repository.existsById(orderId);
    }
}
~~~

When the test thread calls `OrderQueries.exists(id)`, it uses a **different** transaction/connection from the producer thread. Under PostgreSQL `READ_COMMITTED`, it does not see the flushed-yet-uncommitted row in T1. This assertion carries a completely different meaning from a query running inside T1.

## 8. Illustrative Consumer: Public Outcome Only

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    boolean taskExists(UUID orderId);
}
~~~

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
    public boolean taskExists(UUID orderId) {
        return tasks.existsById(orderId);
    }
}
~~~

`@ApplicationModuleListener` is an after-commit listener, so no `Thread.sleep` workaround is needed. `FulfillmentQueries.taskExists` serves as the oracle after T2 commits. Concurrent duplicate events can race on check-then-insert; that is a **separate reliability issue** requiring unique constraints/idempotent inserts and concurrency tests.

### Scope of This Check

This consumer only writes a projection rather than reading the authoritative order; this cleanly verifies **post-commit side effects**. If the consumer must read orders via `OrderQueries`, pre-commit bugs surface even more visibly because T2 misses T1's row. The counter-example section shows how to reproduce that bug deliberately.

## 9. Scenario Matrix to Execute

| Case | Timeline control | Primary oracle | Bug caught |
| --- | --- | --- | --- |
| **R1 — Commit held open** | Publish + flush; gate before return | Source invisible to independent reader; `AFTER_COMMIT` probe uncalled | Confusing flush=commit / wrong callback phase |
| **R2 — Release to commit** | Open gate | Source visible; `AFTER_COMMIT` probe, consumer task eventually visible | Unregistered listener, rolled-back/lost task |
| **R3 — Rollback after publish** | Intentional T1 rollback | Source absent; `AFTER_ROLLBACK` probe; `AFTER_COMMIT` probe absent | Event consumed despite rolled-back transaction |
| **R4 — Faulty @Async @EventListener** | Force worker read while T1 open | Consumer sees source absent; test detects | Early dispatch race |
| **R5 — Commit/constraint failure** | Induce rollback/commit failure | No task created from uncommitted T1 event | Ghost side effect |
| **R6 — Retry after T1 commit** | Consumer fails then recovers | Task appears with right ID, idempotent | Lost event / duplicate effect |
| **R7 — Test with outer @Transactional** | Default test rollback | Negative control of test setup only | False timeout from missing commit |

**Do not collapse every case into one AssertJ `isPresent()` after `place`.** Each case probes an independent timing decision that can break separately.

## 10. Distinguishing Evidence Levels Inside the Pre-Commit Window

A trustworthy test must know **exactly where execution is paused**:

~~~text
T1 [saveAndFlush] -- [publishEvent] -- [gate waits] -- [method return] -- [commit]
                                           ^
                                      test thread
                                 queries source/consumer
~~~

- The gate's `CountDownLatch.entered` proves the producer **passed `publishEvent` and has not yet returned from the transactional method**.
- `OrderQueries.exists(id) == false` proves **an independent read transaction does not see the row** at that checkpoint.
- `FulfillmentQueries.taskExists(id) == false` is evidence **no side effect was seen at read time**.
- `AFTER_COMMIT probe uncalled` proves Spring's transaction phase callback has not executed yet; that probe runs synchronously via transaction synchronization upon commit.
- After release, `Future.get` proves the producer call returned / transaction proxy finished; Awaitility afterward proves consumer T2 committed and became visible.

**Scope note:** A buggy `@Async @EventListener` consumer might not yet have been picked up by the scheduler at the exact instant the test checks absence, so immediate absence **does not prove the race is eliminated**. To catch a faulty consumer deterministically, place test-controlled scheduling/latches inside the faulty listener itself (later section).

## 11. Test Gate and Transaction-Phase Probe

We use **two independent observations** to avoid false positives:

1. **Producer gate** holds transaction T1 open after `publishEvent` yet before return/commit.
2. **PhaseRecorder** uses `@TransactionalEventListener(AFTER_COMMIT/AFTER_ROLLBACK)` to record event IDs in thread-safe sets.

The probe only verifies **callback phase**. The real consumer must still be verified through `fulfillment`'s read API after transaction T2.

~~~mermaid
flowchart TD
    A["T1 saveAndFlush(id)"] --> B["publish OrderPlaced(id)"]
    B --> G["CommitWindow holds T1"]
    G --> Q["Test queries source from independent tx"]
    Q --> R["Test checks AFTER_COMMIT not yet recorded"]
    R --> UNLOCK["Release gate"]
    UNLOCK --> OUT{"T1 outcome"}
    OUT -- "COMMIT" --> C["AFTER_COMMIT phase probe"]
    C --> L["After-commit @ApplicationModuleListener"]
    L --> V["Task visible after T2 COMMIT"]
    OUT -- "ROLLBACK" --> X["AFTER_ROLLBACK phase probe"]
    X --> N["No AFTER_COMMIT dispatch"]
~~~

**Self-deadlock prohibition:** Never wait for an after-commit consumer to run while the gate still holds T1. In a proper setup, the listener cannot enter the `AFTER_COMMIT` phase until the gate is released.

## 12. PostgreSQL Integration Test Verifying Commit / Rollback Ordering

This is the centerpiece test, placed in `com.example.shop.orders.internal` so it can implement `CommitWindow` as an internal test seam. The sources in sections 6–8 are real dependencies.

**`src/test/java/com/example/shop/orders/internal/CommitRaceIntegrationTest.java`**

~~~java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.OrderQueries;
import com.example.shop.orders.internal.persistence.OrderEntity;
import com.example.shop.orders.internal.persistence.OrderRepository;
import com.example.shop.fulfillment.FulfillmentQueries;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = {
            "spring.jpa.hibernate.ddl-auto=create-drop",
            "spring.datasource.hikari.maximum-pool-size=5"
        })
@Import(CommitRaceIntegrationTest.RaceSupport.class)
class CommitRaceIntegrationTest {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderCommands commands;
    @Autowired OrderQueries orders;
    @Autowired FulfillmentQueries fulfillment;
    @Autowired PausingCommitWindow gate;
    @Autowired PhaseRecorder phases;

    @Autowired TransactionTemplate transactions;
    @Autowired OrderRepository repository;
    @Autowired ApplicationEventPublisher events;

    @Test
    @Timeout(value = 30, unit = TimeUnit.SECONDS)
    void cannot_observe_uncommitted_order_then_processes_commit()
            throws Exception {

        UUID id = UUID.randomUUID();
        ExecutorService producerThread =
                Executors.newSingleThreadExecutor();

        try {
            Future<?> command = producerThread.submit(
                    () -> commands.place(id, "CUS-" + id));

            // @Transactional body published event, yet T1 remains open.
            assertThat(gate.published.await(
                    5, TimeUnit.SECONDS)).isTrue();

            // From test thread, this is a separate transaction/connection.
            assertThat(orders.exists(id)).isFalse();

            // Consumer snapshot inside pre-commit window.
            assertThat(fulfillment.taskExists(id)).isFalse();

            // AFTER_COMMIT probe has not run yet.
            assertThat(phases.committed.contains(id)).isFalse();

            // Transaction proxy cannot have returned yet.
            assertThat(command.isDone()).isFalse();

            // Allow method return and Spring T1 commit.
            gate.release.countDown();
            command.get(8, TimeUnit.SECONDS);

            assertThat(orders.exists(id)).isTrue();

            // Synchronous phase probe ran when commit completed.
            assertThat(phases.committed.contains(id)).isTrue();

            // Spring Modulith listener runs async in T2.
            await()
                    .atMost(Duration.ofSeconds(10))
                    .pollInterval(Duration.ofMillis(100))
                    .untilAsserted(() ->
                            assertThat(fulfillment.taskExists(id))
                                    .isTrue());

        } finally {
            // Even on assertion failure, never leave T1 stuck forever.
            gate.release.countDown();

            // Shut down only the test-created executor calling producer.
            producerThread.shutdown();
            if (!producerThread.awaitTermination(
                    10, TimeUnit.SECONDS)) {
                producerThread.shutdownNow();
                assertThat(producerThread.awaitTermination(
                        2, TimeUnit.SECONDS)).isTrue();
            }
        }
    }

    @Test
    void rollback_after_publish_does_not_dispatch_after_commit() {
        UUID id = UUID.randomUUID();

        transactions.executeWithoutResult(status -> {
            repository.saveAndFlush(
                    new OrderEntity(id, "CUS-ROLLBACK"));

            events.publishEvent(new OrderPlaced(id));

            // Roll back T1 after publish yet before commit.
            status.setRollbackOnly();
        });

        assertThat(orders.exists(id)).isFalse();

        // PhaseRecorder runs synchronously with transaction sync.
        assertThat(phases.rolledBack.contains(id)).isTrue();
        assertThat(phases.committed.contains(id)).isFalse();

        // Negative check over an observation WINDOW, rather than
        // claiming "never" from a single snapshot.
        await()
                .during(Duration.ofMillis(300))
                .atMost(Duration.ofSeconds(2))
                .untilAsserted(() ->
                        assertThat(fulfillment.taskExists(id))
                                .isFalse());
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class RaceSupport {

        @Bean
        @Primary
        PausingCommitWindow pausingCommitWindow() {
            return new PausingCommitWindow();
        }

        @Bean
        PhaseRecorder phaseRecorder() {
            return new PhaseRecorder();
        }
    }

    static final class PausingCommitWindow
            implements CommitWindow {

        final CountDownLatch published = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);

        @Override
        public void afterEventPublished(UUID orderId) {
            published.countDown();

            try {
                if (!release.await(12, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Commit gate expired for " + orderId);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Producer interrupted before commit", e);
            }
        }
    }

    static final class PhaseRecorder {

        final Set<UUID> committed =
                ConcurrentHashMap.newKeySet();

        final Set<UUID> rolledBack =
                ConcurrentHashMap.newKeySet();

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_COMMIT)
        public void afterCommit(OrderPlaced event) {
            committed.add(event.orderId());
        }

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_ROLLBACK)
        public void afterRollback(OrderPlaced event) {
            rolledBack.add(event.orderId());
        }
    }
}
~~~

### Preconditions for This Test to Be Meaningful

- Java 17+, JUnit 5, Spring Boot 3.1+ for `@ServiceConnection`, compatible Spring Modulith, JPA, and Testcontainers PostgreSQL.
- PostgreSQL defaults to `READ_COMMITTED` isolation. If a project customizes isolation, state expected semantics explicitly.
- `hibernate.ddl-auto=create-drop` is only for self-contained lessons; if production uses Flyway/Liquibase, key tests should run real migrations.
- Hikari pool size is large enough for the producer to **hold one connection** while the test thread **reads on another connection**.
- `@Primary PausingCommitWindow` replaces the no-op bean of the same interface, only within the test context.
- Only **one test** calls `commands.place(...)` through the gate. If multiple tests run concurrently, key gates by `orderId` rather than sharing a single context-wide latch.
- Do not annotate the test method with `@Transactional`; the producer starts T1 on the worker thread via the Spring proxy.

### Why Not Use H2 Alone?

`saveAndFlush` before commit needs visibility checks matching the production database. H2 can differ from PostgreSQL in isolation, locking, and transaction behavior. Using an appropriate database engine is part of the **oracle**, not test ornamentation.

### Why Is PhaseRecorder Not @Async?

A non-async `@TransactionalEventListener(AFTER_COMMIT)` executes inside the producer transaction's synchronization callback. `command.get(...)` waits for the producer method/transaction proxy to complete, letting the test inspect `phases.committed` without guessing worker scheduling.

However, the recorder **only verifies the recorder's callback phase**, not that the fulfillment listener committed. Awaitility against `FulfillmentQueries` remains mandatory.

## 13. Reading Evidence Milestone by Milestone

~~~text
A — Commit gate blocking:
  T1: SQL INSERT flushed
  T1: publishEvent called
  T1: uncommitted
  orders.exists(id) from test thread   = false
  fulfillment.taskExists(id)           = false (snapshot)
  phases.committed.contains(id)        = false
  producer Future.isDone()             = false

B — Release gate:
  T1: method returns
  Transaction interceptor commits
  AFTER_COMMIT probe records id
  producer Future.get() succeeds
  orders.exists(id)                    = true

C — Consumer:
  @ApplicationModuleListener scheduled after commit
  Transaction T2 writes fulfillment_task and commits
  Awaitility observes taskExists(id)   = true

Rollback:
  T1 publishes then rolls back
  AFTER_ROLLBACK probe records id
  AFTER_COMMIT probe does not record id
  orders row does not commit
~~~

### Do Not Force the Consumer to Be “Slow” After Commit

The async listener may finish **before the test thread resumes past `Future.get`**. That is completely valid. The test only requires that the event **is not dispatched for business processing before commit** and **eventually reaches its outcome**; it does not require a window of missing tasks after commit.

### Why Is a Negative Snapshot Insufficient?

A buggy listener using `@Async @EventListener` might simply not have been run by the executor **at the exact moment the test queried the task**. Hence not seeing a task is point-in-time evidence, not permanent proof. You need transaction-phase semantics paired with negative controls governing execution order rather than sleep.

## 14. What Does PublishedEvents Prove Before Transaction Commit?

A producer module test can use:

~~~java
@ApplicationModuleTest
class OrderPublisherTest {

    @Autowired OrderCommands orders;

    @Test
    void publishes_order_placed(PublishedEvents events) {
        UUID id = UUID.randomUUID();
        orders.place(id, "CUS-" + id);

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
~~~

Requires Spring Modulith `@ApplicationModuleTest`, `PublishedEvents`, JUnit `@Test`, `@Autowired`, `UUID`, and AssertJ imports. Producer module tests may need a test datasource depending on JPA setup.

**Proven:** Event type/payload ID was published by the service.

**Not proven:** That consumer T2 committed, registry is durable, delivery is exactly-once, or `AFTER_COMMIT` callbacks ran at capture time. When a producer publishes and rolls back, the publication was emitted in-process, yet `AFTER_COMMIT` transactional listeners **do not process it**. There is no contradiction between those two observations.

Never use a producer-only `@ApplicationModuleTest` to conclude the consumer works if `fulfillment` is not bootstrapped. The cross-module race test in section 12 uses a context with producer, consumer, JPA, and a real database.

### Rollback Must Be Tested Deliberately

- Transaction T1 actually rolls back, not just throwing an exception on the test thread.
- Assert authoritative row is invisible.
- Verify `AFTER_ROLLBACK`/`AFTER_COMMIT` phases behave properly.
- Add negative side-effect observation when required by contract.
- When external brokers or durable registries exist, verify rollback behavior against that exact adapter.

A single `taskExists(id) == false` check right after rollback **does not** prove a misconfigured listener will not run late. Real proof comes from transaction phases and scheduling-controlled integration tests.

## 15. Negative Control: Forcing a Faulty Listener to Read Before Commit

To ensure tests can actually **expose** the race, build a separate `@Async @EventListener` variant unbound to commit phase. **Never put it into production or normal test contexts.**

~~~java
// Test-only faulty listener @Imported in
// a dedicated experimental context/branch.
@Component
class UnsafeEarlyReadListener {

    private final OrderQueries orders;
    private final EarlyReadProbe probe;

    UnsafeEarlyReadListener(
            OrderQueries orders,
            EarlyReadProbe probe) {
        this.orders = orders;
        this.probe = probe;
    }

    @Async
    @EventListener
    void on(OrderPlaced event) {
        probe.entered.countDown();

        try {
            probe.visible.set(orders.exists(event.orderId()));
        } finally {
            probe.observed.countDown();
        }
    }
}
~~~

~~~java
final class EarlyReadProbe {
    final CountDownLatch entered = new CountDownLatch(1);
    final CountDownLatch observed = new CountDownLatch(1);
    final AtomicBoolean visible = new AtomicBoolean(true);
}
~~~

This is **skeleton code**; running it requires injecting `EarlyReadProbe` and importing `Component`, `Async`, `EventListener`, `AtomicBoolean`, and `CountDownLatch`. The faulty consumer calls public `OrderQueries` to get an independent read transaction.

### Test Schedule on the Faulty Variant

1. Producer calls `saveAndFlush`, publishes, and pauses at `CommitWindow`.
2. Test awaits `gate.published`, confirming T1 is still uncommitted.
3. Because `@Async @EventListener` schedules at publish time, test awaits `probe.observed.await(timeout)` **while the gate still holds T1**.
4. `probe.visible == false` proves the faulty consumer can read the source too early.
5. Release the gate in `finally`; never leave the producer deadlocked.
6. Replace the handler with an after-commit listener; then **do not await the probe before release**, since correct semantics mean it has not run yet.

**If the worker fails to start because the executor is saturated**, `probe.observed` will time out — that is a setup issue, not proof the listener is safe. Ensure sufficient executor capacity and report precisely which stage timed out.

### Why Is This Experiment Stronger Than Sleep?

It does not guess “the worker will run within 200 ms”; it **waits for the worker's signal that it completed its read** before letting T1 commit. The empty query result occurs because timing is pinned by latches rather than CPU/CI luck.

### Another Synchronous Anti-Pattern

~~~java
@EventListener
@Transactional(propagation = Propagation.REQUIRES_NEW)
void on(OrderPlaced event) {
    // T1 is suspended; fresh T2 will not see uncommitted rows.
    if (!orders.exists(event.orderId())) {
        throw new IllegalStateException("Missing order");
    }
}
~~~

This code may not have a thread race, yet it still uses the **wrong phase**: invoked right during `publishEvent` before T1 commits; the new transaction misses the source row. Do not “fix” it by dropping `REQUIRES_NEW` so the handler reads T1's dirty state and then falsely assume commit was verified.

## 16. Distinguishing Annotations by Dispatch Timing

| Mechanism | Call / schedule timing | Transaction context | Pre-commit race? |
| --- | --- | --- | --- |
| `@EventListener` | At `publishEvent` under typical synchronous multicaster | May share T1 | Yes, if side effects depend on commit/external systems |
| `@Async @EventListener` | Scheduled at publish, executed per executor | Different thread does not inherit T1 | **Yes** |
| `@TransactionalEventListener(AFTER_COMMIT)` | Phase callback after T1 commits | After commit; new DB writes need proper new tx | Avoids early dispatch |
| `@Async @TransactionalEventListener(AFTER_COMMIT)` | Scheduled after commit | Async thread; separate tx must be configured | Avoids early dispatch; still eventual |
| `@ApplicationModuleListener` | Spring Modulith composed transactional listener | Typically async after-commit and independent T2 | Avoids early dispatch per contract |
| Direct broker send inside T1 | Broker receives immediately without outbox/coordination | DB and broker not atomic | Ghost event on rollback |

### Details of Writing to Database in AFTER_COMMIT

A synchronous `AFTER_COMMIT` callback can still see transaction resources bound to the thread at the completion phase. Never add `@Transactional(REQUIRED)` assuming it gets a second commit for new work. Use an explicit new transaction (such as `REQUIRES_NEW`) or Spring Modulith's appropriate listener mechanism.

### Publishing Outside a Transaction

By default, `@TransactionalEventListener` does not run when **there is no active transaction** and `fallbackExecution=false`. Self-invocation bypassing a `@Transactional` proxy, or publishing from a non-transactional path, can produce **events whose callbacks never fire as expected**. Tests must prove T1 is genuinely active rather than merely spotting the annotation.
## 17. Verifying T1 Is Truly Active at Publication Time

`@Transactional` in source code does not guarantee an active transaction: the proxy might be bypassed, or an outer caller might own the transaction.

In the **test-only** implementation of `CommitWindow.afterEventPublished`, you can add:

~~~java
@Override
public void afterEventPublished(UUID id) {
    if (!TransactionSynchronizationManager
            .isActualTransactionActive()) {
        throw new AssertionError(
                "No active T1 at publication: " + id);
    }

    published.countDown();
    awaitReleaseWithDeadline();
}
~~~

Requires importing `org.springframework.transaction.support.TransactionSynchronizationManager`; `awaitReleaseWithDeadline()` is a test-only latched helper as in section 12. This assertion forces tests to **actually run a transaction** at the exact moment events are emitted.

### Self-Invocation and Proxies

~~~java
@Service
class UnsafeOrderService {

    void outer(UUID id) {
        this.place(id); // Bypasses transaction proxy.
    }

    @Transactional
    public void place(UUID id) {
        // save + publish...
    }
}
~~~

If `outer` has no outer transaction, calling `this.place` bypasses the `@Transactional` interceptor under standard Spring proxy rules. A `@TransactionalEventListener` with `fallbackExecution=false` may receive no callback. A module test asserting only event publication can still pass.

If the caller already opened T0 and `orders.place` joins T0 via `REQUIRED`, **`place` returning is not the commit point**. The listener waits for T0's commit. Identify the transaction owner before designing gates.

## 18. Choosing Synchronization Primitives for the Right Claim

| Mechanism | Proves / controls | Risk |
| --- | --- | --- |
| `CountDownLatch` in producer after publish | T1 stays open during a window | Forgetting release causes deadlock |
| `Phaser` / barrier | Threads met at a test checkpoint | Wrong participants |
| Controlled `TaskExecutor` | Task scheduled/started | Touching global executor |
| `TransactionTemplate` | Explicit commit/rollback | Placing transaction on wrong thread |
| `TransactionalEventListener` phase probe | Spring callback phase | Not business completion |
| Awaitility | Consumer eventually visible | Awaiting while producer holds T1 locked |
| `Thread.sleep` | Adds delay only | Does not enforce event ordering |

**Classic self-deadlock:** Test holds T1 at the gate, then runs Awaitility waiting for the `AFTER_COMMIT` listener before releasing. A properly designed listener **cannot run**; the test causes its own timeout.

Right sequence: *await gate → check uncommitted visibility → release gate → await T1 commit → await T2 visibility*.

Only with the **negative-control faulty `@Async @EventListener`** does the test deliberately wait for the worker to read **before** release to prove early reads.

## 19. Rollback After Publish Differs from Failures Before Publish

~~~text
A: saveAndFlush -> publish -> setRollbackOnly -> ROLLBACK
B: saveAndFlush -> publish -> COMMIT attempt -> DB failure
~~~

Both cases emit an event before T1 completes. If a listener or broker acts early, it can produce side effects for an order that never commits.

### Failure Injection at the Right Point

- `TransactionTemplate` publish then `setRollbackOnly`: clear and deterministic for rollback.
- Constraints **deferred until commit** on supporting databases: trigger commit-time failures after publication.
- Throwing an exception **after publish** inside a transactional method to trigger rollback.
- **Insufficient:** Failing `saveAndFlush` before publish and claiming you tested the event–commit race.

| Oracle | Expectation when T1 fails |
| --- | --- |
| Committed authoritative row | Absent |
| `AFTER_COMMIT` phase probe | ID not recorded |
| `AFTER_ROLLBACK` phase probe | ID recorded when corresponding phase runs |
| Fulfillment task for T1 event | Not created by `AFTER_COMMIT` listener |
| Broker / registry / outbox state | Per adapter and transactional coupling |
| Caller | Receives error or rollback, never false success |

Verify whether T1 committed or rolled back **before** blaming consumer bugs.

## 20. Dual-Write Races When Publishing to External Brokers

### Broker Publish Before T1 Commits

~~~text
T1 INSERT order (uncommitted)
Broker receives OrderPlaced
External consumer processes
T1 ROLLBACK
=> Ghost event
~~~

### Broker Publish After Commit Without an Outbox

~~~text
T1 COMMIT order
Process crashes before broker publish
=> Order exists yet event may be lost
~~~

A transactional outbox can persist **event intent inside T1**, and a dispatcher then delivers per policy. Spring Modulith's Event Publication Registry and persistence adapters can participate in tracking when properly configured; **atomicity/recovery/delivery semantics depend on adapter and version**. Never assume exactly-once by default.

| Claim to prove | Test |
| --- | --- |
| Rollback leaves no durable publication | Roll back then read outbox/registry storage |
| Commit creates durable publication | Commit then query storage |
| Dispatcher failure does not lose events | Failure injection + resubmit/restart |
| No ghost broker events | Broker integration test |
| Replays do not duplicate side effects | Idempotency/concurrency test |
| Crash window handled | Real recovery test |

`@ApplicationModuleListener` solves early **in-process** dispatch, not atomic cross-system delivery on its own.

## 21. Isolation, Flush, and Snapshots

In the integration test:

1. T1 opens on the producer thread.
2. `saveAndFlush` sends SQL without committing.
3. The test thread calls public `OrderQueries.exists(id)` on an independent transaction/connection.
4. PostgreSQL `READ_COMMITTED` hides uncommitted rows.
5. After release and commit, the test queries again in a fresh transaction.

### Sources of False Conclusions

| Setup | Issue |
| --- | --- |
| Mock repository | Does not simulate DB visibility |
| H2 instead of production engine | Locking/isolation may differ |
| Connection pool size 1 | Reader blocks waiting for T1's connection |
| Outer test `@Transactional` | Commit boundary differs from assumptions |
| Long `REPEATABLE_READ` reader tx | Pins old snapshot across commit |
| Cached JPA persistence context | Entities/snapshots do not refresh |
| Read replica / cache | Post-commit lag, distinct from pre-commit race |

**Never raise timeouts to mask wrong isolation or stale snapshots.**

Wrong:

~~~java
boolean snapshot = fulfillment.taskExists(id);
await().until(() -> snapshot);
~~~

Right:

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> fulfillment.taskExists(id));
~~~

Each poll must actually read fresh state through the API.

## 22. T1 Commit and T2 Commit Have Separate Oracles

~~~text
T1 COMMIT orders
  -> AFTER_COMMIT handoff
  -> async executor schedules
  -> T2 BEGIN, INSERT fulfillment_task
  -> T2 COMMIT
~~~

| Check | Evidence |
| --- | --- |
| Producer `Future.get` succeeds | Service/transaction proxy completed |
| `PhaseRecorder.committed` has ID | `AFTER_COMMIT` test probe ran |
| `PublishedEvents` has event | Producer published |
| `FulfillmentQueries.taskExists(id)` true | Consumer side effect visible |
| Registry completed | Handled per registry semantics |
| External terminal receipt | External job finished per contract |

Never assert the task immediately after `Future.get`; the consumer may still be running. Likewise, never treat an `AFTER_COMMIT` callback as full workflow completion.

## 23. Post-Commit Ordering Races Are the Next Risk

~~~text
T1: OrderPlaced(id, version=1) -> COMMIT
T3: OrderPaid(id, version=2) -> COMMIT
~~~

Async scheduling or retries can finish version 2 before version 1. This is a **post-commit ordering race**, distinct from testing T1's commit window.

If events carry full snapshots, PostgreSQL conditional upsert can help:

~~~sql
INSERT INTO order_views
    (order_id, source_version, state)
VALUES
    (:id, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    state = EXCLUDED.state
WHERE order_views.source_version < EXCLUDED.source_version;
~~~

For delta events, you need ordering/continuity or rebuilds rather than merely ignoring older versions. Test duplicates, concurrency, and out-of-order delivery separately so commit-gate tests stay deterministic and easy to diagnose.
## 24. Managing Timeouts and Resources When Tests Hold T1 Open

Gate-based tests open a transaction and hold it waiting. If an assertion fails or the test thread is interrupted, the producer transaction can get stuck holding a DB connection. Therefore, **cleanup is part of race test reliability**, not an afterthought.

~~~java
ExecutorService worker = Executors.newSingleThreadExecutor();

try {
    Future<?> call = worker.submit(
            () -> orders.place(id, "CUS-" + id));

    assertThat(gate.published.await(
            5, TimeUnit.SECONDS)).isTrue();

    // Probe while producer is still blocked...
    assertThat(reads.exists(id)).isFalse();

    gate.release.countDown();

    // Only now wait for T1 to finish.
    call.get(8, TimeUnit.SECONDS);
} finally {
    gate.release.countDown();

    worker.shutdown();
    if (!worker.awaitTermination(10, TimeUnit.SECONDS)) {
        worker.shutdownNow();

        assertThat(worker.awaitTermination(
                2, TimeUnit.SECONDS)).isTrue();
    }
}
~~~

This is a **barrier-order reminder skeleton**; the complete integration test is in section 12.

### Distinct Deadlines

| Deadline | Purpose |
| --- | --- |
| Gate `await(12s)` | Avoid holding T1 forever if test forgets release |
| `gate.published.await(5s)` | Producer must reach publish checkpoint |
| Producer `Future.get(8s)` | Transaction proxy/commit finishes |
| Awaitility `atMost(10s)` | Consumer T2 eventually visible |
| JUnit `@Timeout(30s)` | Whole-method guard |
| JDBC query/connection timeout | Each blocking DB call |
| Container readiness timeout | DB ready before tests |

Numbers are illustrative; tune per environment and keep overall time budgets consistent. Never compensate for forgetting to release a gate by raising Awaitility infinitely.

### Test Timeout Does Not Cancel Consumers

When Awaitility expires, `@ApplicationModuleListener` may still run on Spring's executor. **Never shut down the shared Spring executor from `@AfterEach`.** Use unique correlation IDs, save diagnostics, keep DB/test fixtures alive long enough, or isolate environments to avoid polluting other tests.

### Report Errors at the Exact Layer

- Timeout before `gate.published`: producer never reached publish, test gate bean not wired, or T1 blocked.
- Pre-commit source query blocks: pool exhaustion, locking, or connection issue.
- Producer `Future.get` fails: T1 rollback/commit failure or gate error.
- Phase probe lacks ID after commit: transaction, probe registration, or synchronization issue.
- Consumer Awaitility timeout: listener, T2, registry, or executor issue.
- Cleanup `awaitTermination` fails: test-created producer worker did not stop.

Never lump all six into a generic “async test flaky” message.

## 25. Designing CI Quality Gates Against Race Regressions

~~~mermaid
flowchart LR
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH --> PUB["Producer event contract"]
    PUB --> GATE["Pre-commit gate IT"]
    GATE --> RB["Rollback phase IT"]
    RB --> CON["After-commit consumer IT"]
    CON --> REL["Registry/outbox recovery"]
    REL --> GO{"Required gates pass?"}
    GO -- "Yes" --> MERGE["Merge/release"]
    GO -- "No" --> FIX["Fix timing, transaction, delivery"]
~~~

| Gate | Risk guarded | Evidence |
| --- | --- | --- |
| `ApplicationModules.verify()` | Dependency cycles, illegal `internal` imports | Architecture passes |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer drops event or sends wrong ID | Event type/payload |
| **Commit gate IT** | Consumer reads before T1 commit; flush confused with commit | Source invisible + after-commit probe |
| **Rollback IT** | Ghost events for rolled-back T1 | `AFTER_ROLLBACK` vs `AFTER_COMMIT` |
| Cross-module consumer IT | Listener absent after commit / T2 rollback | Public task state |
| Postgres Testcontainers | Isolation/locking/constraints differ from H2 | Production-like DB behavior |
| Event publication registry/outbox | Durable recovery / dual-write loss | Pending/completed/restart |
| Reliability/concurrency | Duplicates, ordering, retries | Idempotent business effects |

### Negative Controls That Should Fail Tests

In a deliberate test branch:

1. Replace `@ApplicationModuleListener` with `@Async @EventListener` and use the faulty listener probe to catch early reads.
2. Remove `@Transactional` from the producer: test seam active-transaction assertion must fail.
3. Move `publishEvent` outside T1: rollback/phase tests must expose changed semantics.
4. Remove `publishEvent`: producer event-contract test must fail.
5. Remove the listener: producer test may still pass, consumer IT must fail.
6. Import `orders.internal.persistence` from `fulfillment`: architecture test must fail.
7. Keep the reader in an old snapshot: consumer oracle must show a fresh read transaction is needed.

Never leave deliberate negative-control faults on the merge branch. The goal is proving **gates catch the intended bug classes**, then reverting.

### Keeping Tests Deterministic in CI

- Use latches/barriers rather than CPU speed or `Thread.sleep`.
- Log correlation `orderId` and T1 phase in failure reports.
- Avoid shared fixed IDs across jobs.
- Limit parallelism if gate beans or DB fixtures hold mutable state.
- Never pair class-scoped Testcontainers DBs with cached Spring contexts pointing at stopped containers.
- Separate container startup, T1 phase waits, and T2 eventual waits in metrics.
- Never disable race tests just because they occasionally time out; distinguish deadlocks/setup from product bugs.

## 26. Architectural Verification Alongside Transaction Timing

`fulfillment` may depend on `orders`'s public event API:

~~~java
import com.example.shop.orders.OrderPlaced;
~~~

Yet must not access internal JPA implementations:

~~~java
// Violates default module public API:
import com.example.shop.orders.internal.persistence.OrderRepository;
~~~

Architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifies_public_module_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks Spring Modulith constraints such as dependency cycles, access outside public module APIs, and configured allowed dependencies. It does **not** check isolation or event commit ordering, so run it alongside the integration tests in this lesson.

When `fulfillment` may only depend on `orders`:

~~~java
@ApplicationModule(allowedDependencies = "orders")
package com.example.shop.fulfillment;

import org.springframework.modulith.ApplicationModule;
~~~

Public `OrderQueries` can be used if a real consumer needs authoritative data, yet **public APIs do not change pre-commit visibility**. A query respecting module boundaries still reads empty if the consumer runs in the wrong phase.

## 27. Troubleshooting Event / Commit Races

| Symptom | Possible cause | Priority check |
| --- | --- | --- |
| Consumer occasionally misses order | `@Async @EventListener` runs early | Controlled gate + early-read probe |
| Adding sleep makes it pass | Delay masks the race | Remove sleep, check transaction phase |
| `PublishedEvents` green, task missing | Publication is not consumer completion | Await T2 via public API |
| `AFTER_COMMIT` probe never fires | No active tx, rollback, missing listener bean | Verify active T1 / proxy registration |
| Gate never receives published signal | Service skips test hook or T1 blocked | `@Primary` wiring, thread stacks |
| Pre-commit query blocks long | Small DB connection pool / lock contention | Pool size, SQL, isolation |
| Test awaits READY while gate unreleased | Self-deadlock | Release before Awaitility |
| T1 rolls back yet consumer creates task | Early dispatch or external ghost event | `AFTER_COMMIT` phase, broker/outbox |
| T1 commits yet T2 misses row | Async executor/consumer tx error | Listener exceptions, retry/registry |
| T2 commits yet test still reads empty | Stale JPA context/cache/replica | Fresh transaction, routing |
| Source query inside same T1 returns row | Reads own uncommitted write | Use an **independent** test transaction |
| Negative snapshot passes then task appears late | Weak absence assertion | Phase test and controlled scheduler |
| Duplicate tasks created | Duplicate/replay lacks idempotency | Reliability tests |
| Fails only on CI | Timing or shared fixtures | Latches, ID isolation, parallelism |
| Spring architecture test fails | Consumer imports `orders.internal` | Fix module API |

### 10-Question Diagnostic Checklist

1. Is `publishEvent` truly inside an active transaction T1?
2. Was data merely `flush`ed or `commit`ted?
3. Which transaction actually owns commit — the current method or outer T0?
4. Is the listener `@EventListener`, `@Async @EventListener`, or after-commit?
5. Which thread and transaction does the handler run on?
6. Does the reader use an independent connection and proper isolation?
7. Is the producer gate **inside** the transactional method?
8. Does the test release the gate before awaiting after-commit outcomes?
9. Does rollback avoid leaving durable publications per the adapter used?
10. Are T2 side effects and architectural verification asserted separately?

## 28. Evidence-Based Practice Exercises

### Exercise A — Prove Flush Differs from Commit

Start T1, call `saveAndFlush`, and pause at the gate. Have the test call `OrderQueries.exists(id)` from another thread/transaction on PostgreSQL, expecting false. Let T1 commit, re-query expecting true. Explain why repository mocks have no value for this oracle.

### Exercise B — Distinguish Phase Callbacks

Use `PhaseRecorder` from section 12. After publish + commit, assert `AFTER_COMMIT` recorded the ID. After publish + rollback, assert `AFTER_ROLLBACK` recorded the ID while `AFTER_COMMIT` did not. Do not confuse the probe with the fulfillment listener having processed T2.

### Exercise C — Negative Control for @Async @EventListener

Create a test-only faulty listener reading `OrderQueries` in an independent transaction. Hold T1, await `probe.observed` before commit, and prove the source is invisible. Fix it to after-commit and update the test control to release before awaiting the callback.

### Exercise D — Missing Transaction via Dropped @Transactional

Create a self-invocation path and check `TransactionSynchronizationManager.isActualTransactionActive()` at the test seam. Fix via the Spring proxy and verify phase callbacks work.

### Exercise E — Rollback After Publish

Inside `TransactionTemplate`, insert/flush, publish the event, then call `setRollbackOnly`. Check source rollback and phase probes. Explain the limits of an immediate `taskExists == false` assertion.

### Exercise F — T1 Committed While T2 Has Not Committed

Insert a test-controlled gate inside the consumer before `tasks.save`, separate from the producer gate. Let the producer commit, wait for consumer entry, and assert the task is not yet visible; release the consumer gate and await the task with Awaitility. Never hold both gates in an order that deadlocks.

### Exercise G — External Broker Ghost Event

Use a fake broker not enlisted in T1, publish a message before commit, and then roll back. Verify the fake broker received a “ghost” event. Design an outbox saved inside T1 and verify rollback leaves no committed intent.

### Exercise H — DB Pool Starvation

Reduce Hikari pool size to 1 in an isolated test, hold T1, and query from another thread. Observe the connection wait timeout and distinguish it from an invisible row. Restore an appropriate pool size for the suite.

### Exercise I — Consumer Idempotency After Commit

Replay the event or run concurrent consumers for the same ID. Assert a single business effect and proper registry/retry state. Keep this a separate test without changing producer phase.

### Exercise J — Module Boundaries and CI

Intentionally import `orders.internal.persistence.OrderRepository` from `fulfillment` and run `ApplicationModules.verify()`; verify it fails. Configure CI to run architecture, producer, commit-gate, rollback, and consumer ITs.

### Self-Assessment Questions

1. Does `publishEvent` inside T1 mean T1 has committed?
2. How does `saveAndFlush` differ from `commit` regarding visibility?
3. Why does `@Async @EventListener` create a pre-commit race?
4. Why does a synchronous listener reading its own write not prove commit?
5. When is `@ApplicationModuleListener` dispatched?
6. Why must the gate sit inside the `@Transactional` method body?
7. Why must you not await an after-commit listener while the gate is still locked?
8. What does an `AFTER_COMMIT` probe prove, and what does it leave unproven?
9. Can `PublishedEvents` observe an event from a rolled-back T1?
10. Why does a negative snapshot not prove there is no race?
11. When must you use a faulty-listener probe with a latch?
12. How does self-invocation break `@TransactionalEventListener` callbacks?
13. What risks arise when publishing to a broker before vs. after commit?
14. Why can a pool size of 1 cause a test to fail for the wrong reason?
15. Why does `ApplicationModules.verify()` not replace integration tests?

## 29. Checklist Before Merging Commit-Race Verification

- [ ] Event is published inside a genuinely active transaction, not merely annotated.
- [ ] Unique correlation ID per test.
- [ ] Gate sits after `saveAndFlush`/publish yet before commit.
- [ ] Gate has a deadline and always releases in `finally`.
- [ ] Test has no outer `@Transactional` disrupting T1 timing.
- [ ] Source queries read on an independent transaction/connection.
- [ ] DB isolation is defined; production-like engine used when needed.
- [ ] Connection pool accommodates T1 holding a connection plus an independent reader.
- [ ] Flush is never equated with commit.
- [ ] Event publication is distinguished from post-commit dispatch.
- [ ] Phase probes or transaction synchronization evidence exist.
- [ ] “Never” is never inferred from a single negative snapshot.
- [ ] Negative controls verify wrong-phase listeners when at risk.
- [ ] After releasing the gate, await T1 completion and T2 outcome separately.
- [ ] Consumer is asserted via public API using the exact order ID.
- [ ] Rollback **after publish** is explicitly tested.
- [ ] No sleep guessing scheduling order.
- [ ] Producer commit failures are distinguished from consumer T2 failures.
- [ ] Brokers/outboxes/registries are tested separately when external delivery exists.
- [ ] Exactly-once is never claimed from happy-path runs.
- [ ] Test-owned workers/gates clean up within bounds.
- [ ] Spring's executor is never shut down in per-method test cleanup.
- [ ] `ApplicationModules.verify()` is wired into CI.
- [ ] CI records correlation, phase, and last observed state for diagnostics.

## 30. Key Takeaways

**A race between an event and transaction commit** is an **ordering bug**: the producer can emit an event while the row is only `flush`ed and not `commit`ted, and a consumer on another transaction can read too early. `@Async @EventListener` does not bind execution to commit, whereas `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` aligns dispatch timing for flows requiring committed sources.

A trustworthy test must **deliberately hold T1 open after publish**, read authoritative data on an independent transaction, observe callback phases, release the gate, and then await **T1 commit and T2 side effects** using two distinct oracles. Verifying post-publish rollback, faulty-listener negative controls, DB isolation, and registries/outboxes prevents false positives. Combine commit-race integration tests with `@ApplicationModuleTest`, `ApplicationModules.verify()`, and CI quality gates to prevent **early dispatch, ghost events, lost publications, and illegal module dependencies**.





